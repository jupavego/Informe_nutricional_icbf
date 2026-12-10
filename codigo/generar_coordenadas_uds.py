# -*- coding: utf-8 -*-
"""
Extrae las coordenadas de cada unidad de servicio y las cruza con el reporte
de seguimiento nutricional por Codigo UDS. Tambien cruza los CUPOS de cada
UDS para medir cobertura: beneficiarios unicos con toma nutricional frente
al cupo autorizado de la unidad.

Fuente unica: ICBFCUEUnidadesServicio <ddmmaaaa>.xlsx, el reporte de unidades
de servicio del Cuentame. De ahi salen las tres cosas que antes venian de dos
archivos distintos: coordenadas ('Latitud UDS' / 'Longitud UDS'), zona
('Zona Ubicacion UDS') y cupos ('Cupos UDS'), filtrando Estado de la UDS =
ACTIVA. Se dejo de usar BD ANALISIS COBERTURA v21.xlsm: vivia en una unidad
que no siempre esta montada y traia las coordenadas de una tercera mano.

Las coordenadas del reporte vienen en grados, minutos y segundos (7 45'12.98"
N), no en decimales; dms() las convierte. Medido sobre el corte del 08/12/2026:
las 4.066 unidades activas convierten y las 4.066 caen dentro del recuadro de
Antioquia. Igual se conserva el descarte por recuadro, que es la red de
seguridad para el dia en que el sistema cambie el formato.

Rutas: se pueden fijar con las variables de entorno RUB_UDS (el reporte) y
RUB_PROCESADO (la carpeta _procesado de la corrida del ETL).
"""
import openpyxl, csv, json, io, os, re, glob, datetime, unicodedata
from collections import defaultdict, Counter

# Carpeta donde el usuario guarda los reportes de unidades de servicio.
UDS_CARPETA = r"C:\Users\jo\Desktop\JP\05-10-2026 ALERTA PREMATRICULA\FUENTES\4_UDS"


def uds_mas_reciente(carpeta):
    """El reporte con la fecha mas nueva. El nombre la trae como ddmmaaaa, que
    no ordena bien alfabeticamente; si no se puede leer, manda la fecha del
    archivo."""
    cand = glob.glob(os.path.join(carpeta, "ICBFCUEUnidadesServicio*.xls*"))
    if not cand:
        return None

    def fecha(p):
        m = re.search(r"(\d{2})(\d{2})(\d{4})", os.path.basename(p))
        if m:
            try:
                return datetime.date(int(m.group(3)), int(m.group(2)), int(m.group(1))).toordinal()
            except ValueError:
                pass
        return int(os.path.getmtime(p) / 86400)

    return max(cand, key=fecha)


UDS_XLSX = os.environ.get("RUB_UDS") or uds_mas_reciente(UDS_CARPETA)
PROC = os.environ.get("RUB_PROCESADO") or (
    r"Z:\REGIONAL ANTIOQUIA\GESTION SUPERVISION REGIONAL\VIDEOCONFERENCIAS"
    r"\7. 2026\6. JUNIO\18-06-2026 SEGUIMIENTO NUTRICIONAL\REPS\_procesado")
if not UDS_XLSX or not os.path.exists(UDS_XLSX):
    raise SystemExit("No se encontro el reporte de UDS. Fijar RUB_UDS o revisar " + UDS_CARPETA)
OUT = os.path.dirname(os.path.abspath(__file__))
# la raiz del proyecto es la carpeta que contiene a codigo/; los recursos ya
# procesados viven aparte para no mezclarlos con el codigo
RAIZ = os.path.dirname(OUT)
REC = os.path.join(RAIZ, "recursos")
os.makedirs(REC, exist_ok=True)
OUT = REC

# recuadro de Antioquia con un margen prudente
LAT = (5.2, 9.1)
LON = (-77.3, -73.7)


def clave(c):
    """El codigo UDS aparece con y sin cero a la izquierda."""
    c = str(c or "").strip()
    return c.lstrip("0") or c


NUM = re.compile(r"\d+(?:[.,]\d+)?")


def dms(v):
    """Grados, minutos y segundos -> grados decimales.

    '7°45\'12.98" N' -> 7.753606. El cardinal S u O invierte el signo. Si el
    valor ya viene en decimales se devuelve tal cual. None si no se entiende.
    """
    if v is None:
        return None
    s = str(v).strip()
    if not s:
        return None
    neg = s.startswith("-")
    card = ""
    for c in reversed(s.upper()):
        if c in "NSEWO":
            card = c
            break
        if c.isdigit():
            break
    partes = [float(x.replace(",", ".")) for x in NUM.findall(s)]
    if not partes:
        return None
    if len(partes) == 1 and not card:
        return round(-partes[0] if neg else partes[0], 6)
    d = partes[0]
    if len(partes) > 1: d += partes[1] / 60.0
    if len(partes) > 2: d += partes[2] / 3600.0
    if neg or card in ("S", "W", "O"):
        d = -d
    return round(d, 6)


print(f"leyendo unidades de servicio: {os.path.basename(UDS_XLSX)}", flush=True)
wb = openpyxl.load_workbook(UDS_XLSX, data_only=True, read_only=True)
ws = wb.active
it = ws.iter_rows(values_only=True)
h = None
for r in it:                      # el reporte trae membrete antes del encabezado
    if r and r[0] == "Tipo de Unidad":
        h = list(r)
        break
if h is None:
    raise SystemExit("No se encontro la fila de encabezado ('Tipo de Unidad') en " + UDS_XLSX)
i_cod = h.index("Código UDS")
i_zona = h.index("Zona Ubicación UDS")
i_lat = h.index("Latitud UDS")
i_lon = h.index("Longitud UDS")
i_cupos = h.index("Cupos UDS")
i_estado = h.index("Estado de la UDS")
# para poder nombrar las UDS que NO aparecen en el reporte nutricional
i_nom = h.index("Unidad De Servicio (UDS)")
i_cz = h.index("Centro Zonal UDS")
i_mu = h.index("Municipio UDS")
i_eas = h.index("Nombre Entidad Contratista")

coord = {}; zona = {}; cupos = {}; info = {}; activa = {}
est_cuenta = Counter()   # reparto de "Estado de la UDS" en el censo
n = inactivas = fuera = sin_coord = 0
for r in it:
    if not r or r[i_cod] in (None, ""):
        continue
    # Las unidades que ya cerraron NO se descartan (decision del usuario,
    # 2026-12-09): sus beneficiarios fueron medidos y deben aparecer, con su
    # punto en el mapa. Se marcan con "ac" para poder declararlo y para que
    # la cobertura por cupo pueda separarlas si hace falta.
    est_cuenta[(r[i_estado] or "").strip().upper() or "(vacio)"] += 1
    es_act = (r[i_estado] or "").strip().upper() == "ACTIVA"
    if not es_act:
        inactivas += 1
    n += 1
    k = clave(r[i_cod])
    zona[k] = str(r[i_zona] or "").strip()
    activa[k] = es_act
    info[k] = {"nom": str(r[i_nom] or "").strip(), "ac": 1 if es_act else 0,
               "cz": str(r[i_cz] or "").strip(),
               "mu": str(r[i_mu] or "").strip(),
               "eas": str(r[i_eas] or "").strip()}
    try:
        c = int(float(r[i_cupos]))
        if c > 0:
            cupos[k] = c
    except (TypeError, ValueError):
        pass
    la, lo = dms(r[i_lat]), dms(r[i_lon])
    # El reporte pierde el cardinal en algunas longitudes. Antioquia esta
    # entera al oeste de Greenwich: una longitud positiva dentro del rango
    # del departamento es un signo perdido, no una coordenada en Asia.
    if lo is not None and -LON[1] <= lo <= -LON[0]:
        lo = -lo
    if la is None or lo is None:
        sin_coord += 1
    elif not (LAT[0] <= la <= LAT[1] and LON[0] <= lo <= LON[1]):
        fuera += 1
    else:
        coord[k] = (round(la, 5), round(lo, 5))
wb.close()
print(f"  unidades del censo: {n}  ·  de ellas ya no ACTIVA: {inactivas} "
      f"(se conservan)", flush=True)
print("  estado de la UDS en el censo: "
      + "  ".join(f"{k}={v}" for k, v in est_cuenta.most_common()), flush=True)
if len(est_cuenta) == 1 and "ACTIVA" in est_cuenta:
    print("    OJO: el censo solo trae unidades ACTIVA, asi que las unidades "
          "ya cerradas no estan en esta fuente y no hay nada que incluir. "
          "Los beneficiarios de una UDS cerrada si cuentan en el analisis, "
          "pero su unidad no tiene cupo ni coordenada.", flush=True)
print(f"  coordenadas validas: {len(coord)}  ·  fuera del recuadro: {fuera}"
      f"  ·  sin coordenada legible: {sin_coord}", flush=True)
print(f"  zona: {len(zona)} unidades  ·  cupos: {len(cupos)} unidades", flush=True)

# --- cruce con el reporte nutricional ---
print("cruzando con el reporte ...", flush=True)
uds = {}
sin = defaultdict(int)
# doc -> 1 si esta VINCULADO en su ULTIMA toma, 0 si no. Es la misma
# definicion que usa el tablero en su arreglo "vi", para que el filtro de
# vinculacion y la cobertura por cupo hablen de lo mismo.
vi_de = {}
eas_nut = set()   # como escribe el reporte nutricional el nombre de la EAS
with io.open(os.path.join(PROC, "nn_ultima_toma.csv"), encoding="utf-8-sig") as fh:
    for r in csv.DictReader(fh):
        # Cuentan todos los registros con toma, vinculados o no: una unidad
        # que solo atendio a gente ya desvinculada SI reporto.
        eas_nut.add(r["eas"][:46])
        vi_de[r["doc"]] = 1 if r["estado"] == "VINCULADO" else 0
        k = clave(r["cod_uds"])
        if k not in uds:
            cu = cupos.get(k)
            uds[k] = {"nom": r["uds"], "cz": r["cz"], "mun": r["municipio"],
                      "eas": r["eas"], "serv": r["servicio"], "n": 0,
                      "xy": coord.get(k), "z": zona.get(k, ""), "cupos": cu,
                      "ac": 1 if activa.get(k, True) else 0}
        uds[k]["n"] += 1
        if k not in coord:
            sin[r["cz"]] += 1

# --- cobertura POR TRIMESTRE: el lineamiento exige una toma por trimestre
# por beneficiario, no una ventana fija de meses sobre un corte que ademas
# varia segun que zonal vaya mas atrasado. Se toma el ultimo trimestre
# (ene-mar / abr-jun / jul-sep / oct-dic) que ya quedo COMPLETO en el
# corte actual, y se cuentan beneficiarios UNICOS con una toma ahi, por
# UDS, frente al cupo autorizado de esa UDS. ----------------------------
MESES_LARGO = ["", "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
               "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def trimestre_completo(mes_max):
    q = (mes_max - 1) // 3 + 1
    if mes_max % 3 != 0:
        q -= 1
    return None if q < 1 else [3 * q - 2, 3 * q - 1, 3 * q]


print("calculando cobertura del ultimo trimestre completo ...", flush=True)
NN_COMPLETO = os.path.join(PROC, "nn_completo.csv")
tmax_nn = 0
with io.open(NN_COMPLETO, encoding="utf-8-sig") as fh:
    for r in csv.DictReader(fh):
        try:
            tmax_nn = max(tmax_nn, int(r["toma"]))
        except (TypeError, ValueError):
            pass
TRIM = trimestre_completo(tmax_nn)
tri_docs = defaultdict(set)
if TRIM:
    TRIM_LBL = MESES_LARGO[TRIM[0]] + "-" + MESES_LARGO[TRIM[-1]]
    with io.open(NN_COMPLETO, encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            try:
                t = int(r["toma"])
            except (TypeError, ValueError):
                continue
            if t in TRIM:
                tri_docs[clave(r["cod_uds"])].add(r["doc"])
    print(f"  trimestre completo mas reciente: {TRIM_LBL} (meses {TRIM}, toma maxima {tmax_nn})", flush=True)
else:
    TRIM_LBL = None
    print(f"  aun no hay un trimestre completo (toma maxima {tmax_nn}); cobertura queda sin dato", flush=True)

for k, v in uds.items():
    docs_t = tri_docs.get(k, ())
    v["n_trim"] = len(docs_t)
    # mismo trimestre, contando solo a quien sigue vinculado en su ultima
    # toma: es lo que necesita el filtro de vinculacion del tablero para no
    # mostrar una cobertura que ignore el filtro activo.
    v["n_trim_v"] = sum(1 for d in docs_t if vi_de.get(d) == 1)
    v["cobertura"] = round(100.0 * v["n_trim"] / v["cupos"], 1) if v["cupos"] else None

con = sum(1 for v in uds.values() if v["xy"])
benef_con = sum(v["n"] for v in uds.values() if v["xy"])
benef_tot = sum(v["n"] for v in uds.values())
print(f"\nUDS en el reporte : {len(uds)}")
print(f"  con coordenada  : {con}  ({100.0*con/len(uds):.1f} %)")
print(f"  beneficiarios cubiertos: {benef_con:,} de {benef_tot:,}".replace(",", ".")
      + f"  ({100.0*benef_con/benef_tot:.1f} %)")
if sin:
    print("\nBeneficiarios en UDS sin coordenada, por centro zonal:")
    for k, v in sorted(sin.items(), key=lambda x: -x[1]):
        print(f"   {k:<28}{v:>7,}".replace(",", "."))

# --- cobertura por cupos: beneficiarios unicos del trimestre / cupo autorizado ---
con_cupo = [v for v in uds.values() if v["cupos"]]
sin_cupo = len(uds) - len(con_cupo)
if con_cupo and TRIM:
    prom = sum(v["cobertura"] for v in con_cupo) / len(con_cupo)
    sobre = sum(1 for v in con_cupo if v["cobertura"] > 100)
    print(f"\nCobertura por cupo UDS, trimestre {TRIM_LBL}  "
          f"({len(con_cupo)} unidades con cupo, {sin_cupo} sin cupo o sin cruce):")
    print(f"  cobertura promedio: {prom:.1f} %  ·  unidades por encima del cupo: {sobre}")

cupos_csv = os.path.join(PROC, "cobertura_uds.csv")
with io.open(cupos_csv, "w", newline="", encoding="utf-8-sig") as fh:
    w = csv.writer(fh)
    w.writerow(["cod_uds", "uds", "cz", "municipio", "eas", "servicio", "cupos",
                "beneficiarios_con_toma_historico", "beneficiarios_con_toma_trimestre",
                "cobertura_trimestre_pct"])
    filas = sorted(uds.items(), key=lambda kv: (kv[1]["cobertura"] is None, kv[1]["cobertura"] or 0))
    for k, v in filas:
        w.writerow([k, v["nom"], v["cz"], v["mun"], v["eas"], v["serv"],
                    v["cupos"] or "", v["n"], v["n_trim"],
                    v["cobertura"] if v["cobertura"] is not None else ""])
print(f"escrito {cupos_csv}  ·  {len(uds)} unidades")

salida = [{"c": k, "n": v["nom"][:44], "cz": v["cz"], "mu": v["mun"],
           "e": v["eas"][:46], "s": v["serv"][:44], "b": v["n"],
           "y": v["xy"][0], "x": v["xy"][1], "z": v["z"],
           "cu": v["cupos"], "bt": v["n_trim"], "cb": v["cobertura"],
           "ac": v["ac"], "btv": v["n_trim_v"]}
          for k, v in uds.items() if v["xy"]]
p = os.path.join(OUT, "uds.json")
json.dump(salida, io.open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(f"\nescrito {p}  {os.path.getsize(p)//1024} KB  ·  {len(salida)} unidades")

# --- UDS ACTIVA con cupo que NO aparecen en el reporte nutricional --------
# uds.json solo tiene las unidades que cruzaron. Si estas no se nombran en
# ninguna parte, la cobertura por cupos del tablero sale medida solo sobre
# las que reportaron: sus cupos no entran al denominador y su cobertura cero
# nunca baja el resultado. Van en archivo aparte, sin coordenada, para que
# el mapa y el indicador publicado NO cambien: el tablero las usa solo para
# declarar cuanto se quedo fuera.
#
# El nombre de la EAS se pasa a la grafia del reporte nutricional cuando
# existe la misma sin tildes, porque el filtro de entidad del tablero
# compara cadenas exactas. Las que no existen alli se dejan como vienen:
# son entidades sin ningun dato nutricional, y no deben casar con ningun
# filtro.
def _sin_tildes(s):
    return "".join(c for c in unicodedata.normalize("NFD", s)
                   if unicodedata.category(c) != "Mn").upper().strip()


_eas_nrm = {_sin_tildes(e): e for e in eas_nut}
sin_rep = []
for k, cu in cupos.items():
    if k in uds:
        continue
    d = info.get(k, {})
    e = d.get("eas", "")[:46]
    sin_rep.append({"c": k, "n": d.get("nom", "")[:44], "cz": d.get("cz", ""),
                    "mu": d.get("mu", ""), "e": _eas_nrm.get(_sin_tildes(e), e),
                    "cu": cu, "ac": d.get("ac", 1)})

p_sr = os.path.join(OUT, "uds_sin_reporte.json")
json.dump(sin_rep, io.open(p_sr, "w", encoding="utf-8"),
          ensure_ascii=False, separators=(",", ":"))
_cu_sr = sum(x["cu"] for x in sin_rep)
_cu_si = sum(v["cupos"] for v in uds.values() if v["cupos"])
_bt = sum(v["n_trim"] for v in uds.values() if v["cupos"])
_sr_cerr = sum(1 for x in sin_rep if not x.get("ac"))
print(f"escrito {p_sr}  ·  {len(sin_rep)} unidades con cupo SIN ningun "
      f"registro en el reporte nutricional  ·  "
      f"{format(_cu_sr, ',').replace(',', '.')} cupos "
      f"({_sr_cerr} de ellas ya cerradas)")
if _cu_si and _cu_sr:
    print(f"  cobertura publicada (solo las que reportaron): "
          f"{100.0*_bt/_cu_si:.1f} %")
    print(f"  cobertura con todas las unidades con cupo    : "
          f"{100.0*_bt/(_cu_si+_cu_sr):.1f} %")

meta_p = os.path.join(OUT, "uds_trimestre.json")
# El sello dice de que corte salio este recurso. generar_tablero.py compara
# "tmax" con la toma maxima del dato nutricional: si no coinciden, es que se
# esta construyendo un tablero con cupos de otro periodo.
# sc_uds / sc_benef: unidades que SI reportaron dato nutricional pero no
# estan en el censo de unidades activas -- tipicamente porque ya cerraron.
# Sus beneficiarios cuentan en todo el analisis; lo que no tienen es cupo
# ni coordenada, asi que no salen en el mapa ni en la cobertura por cupo.
# El tablero lo declara para que esa ausencia no pase por cero.
json.dump({"tmax": tmax_nn, "meses": TRIM, "lbl": TRIM_LBL,
           "sc_uds": len(uds) - con, "sc_benef": benef_tot - benef_con,
           "benef_tot": benef_tot,
           "estados_censo": dict(est_cuenta),
           # Solo el NOMBRE del archivo fuente, nunca la ruta de donde
           # salio: este recurso se versiona en un repositorio publico y la
           # ruta de _procesado lleva el perfil de usuario de quien corrio
           # el ETL (y, si corrio en una carpeta temporal, una que ya no
           # existe). Para saber de que corte vino basta el archivo y la
           # fecha.
           "uds_fuente": os.path.basename(UDS_XLSX),
           "generado": datetime.datetime.now().strftime("%Y-%m-%d %H:%M")},
          io.open(meta_p, "w", encoding="utf-8"), ensure_ascii=False)
print(f"escrito {meta_p}")
