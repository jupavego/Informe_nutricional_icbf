# -*- coding: utf-8 -*-
"""
===============================================================================
 PROCESADOR DE REPORTES DE SEGUIMIENTO NUTRICIONAL  -  ICBF REGIONAL ANTIOQUIA
===============================================================================

 Lee una carpeta de descargas del sistema (Ninos_CZ_* y Gestantes_CZ_*), la
 normaliza, le aplica las reglas de depuracion y calcula los indices. Sirve
 para CUALQUIER descarga futura: basta apuntarlo a la carpeta nueva.

   python procesar_reportes.py "RUTA\\A\\LA\\CARPETA\\REPS"
   python procesar_reportes.py "RUTA" --solo-analisis   (no relee los .xlsx)

 Estructura esperada de la carpeta:
     REPS\\
        NN\\   Ninos_CZ_<CENTRO ZONAL>.xlsx       (uno por CZ)
        GS\\   Gestantes_CZ_<CENTRO ZONAL>.xlsx    (uno por CZ)

 Los nombres de las subcarpetas no importan: se detectan por el patron del
 nombre de archivo. Los .xlsx originales NUNCA se modifican.

 Salidas, en <carpeta>\\_procesado\\ :
     nn_completo.csv          todas las columnas, una fila por toma
     gs_completo.csv          idem para gestantes
     nn_ultima_toma.csv       una fila por nino + marcas + IRN
     gs_ultima_toma.csv       una fila por gestante + marcas + IMC crudo de
                               adulto y ganancia de peso entre tomas (el IRG
                               no se calcula desde 12/2026, ver analizar_gs)
     nn_historial.csv         una fila por (nino, toma): solo los campos que
                               hacen falta para recalcular el IRN por mes en
                               el tablero (filtro "Meses") -- no toca la
                               seleccion de "ultima toma" de arriba, es un
                               insumo aparte para generar_tablero.py
     gs_historial.csv         idem para gestantes
     excepciones.csv          log trazable de cada regla incumplida
     indice_operadores.csv    IDO por entidad contratista
     diccionario_datos.csv    campo, alias, tipo, % llenado, dominio
     PANEL depuracion y calidad.txt
     manifiesto.txt           que se leyo, cuando, y que cambio

 Autor: capa construida sobre el analisis del corte 18-06-2026.
===============================================================================
"""
import openpyxl, glob, os, csv, sys, re, unicodedata, datetime
from collections import Counter, defaultdict

# =============================================================================
# 1. CONFIGURACION - lo unico que hay que tocar si el sistema cambia el reporte
# =============================================================================

# Columnas de cada reporte: (alias interno, encabezado EXACTO que entrega el
# sistema). El emparejamiento se hace por NOMBRE, no por posicion, para que una
# columna nueva o movida no corra todo el resto del reporte (ver extraer()).
# encabezado None = el alias lo sigue usando el analisis pero el reporte ya no
# lo entrega: se escribe vacio y queda anotado en el registro de la corrida.
# El orden de esta lista es el orden de las columnas del CSV extraido.
CAMPOS_NN = [
    ("contrato",       'Numero Contrato'),
    ("regional",       'Regional'),
    ("cz",             'Centro Zonal'),
    ("municipio",      'Municipio'),
    ("eas",            'Nombre Entidad Contratista'),
    ("cod_uds",        'Codigo Unidad'),
    ("uds",            'Nombre Unidad'),
    ("servicio",       'Nombre del Servicio'),
    ("tipo_benef",     'Tipo Beneficiario'),
    ("tipo_doc",       'Tipo Documento Beneficiario'),
    ("doc",            'Numero Documento Beneficiario'),
    ("apellido1",      'Primer Apellido Beneficiario'),
    ("apellido2",      'Segundo Apellido Beneficiario'),
    ("nombre1",        ' Primer Nombre Beneficiario'),
    ("nombre2",        'Segundo Nombre Beneficiario'),
    ("sexo",           'Sexo'),
    ("pais",           'País de Nacimiento'),
    ("f_nacimiento",   'Fecha Nacimiento'),
    ("f_ingreso",      'Fecha Ingreso al programa'),
    ("f_valoracion",   'Fecha Valoración Nuricional'),
    ("municipio_res",  'Municipio Residencia'),
    ("edad_meses",     'Edad en Meses'),
    ("grupo_edad",     'Grupo Edad'),
    ("hijo_gestante",  'Hijo de mujer gestante atendida en la modalidad'),
    ("lme",            'Meses Lactancia Materna Exclusiva'),
    ("lmt",            'Meses Lactancia Materna Total'),
    ("etnia",          'Grupo Étnico'),
    ("ubicacion",      'Ubicación Pertenecia'),
    ("discapacidad",   'Discapacidad'),
    ("dx_discapacidad", 'Diagnóstico Discapacidad'),
    ("grupo_pc",       'Grupo en el Cual se encuentra (Páralisis Cerebral)'),
    ("toma",           'Toma Mensual'),
    ("f_registro",     'Fecha Registro Toma'),
    ("f_modificacion", 'Fecha Ultima Modificacion'),
    ("peso_nacer",     'Peso Al Nacer'),
    ("talla_nacer",    'Talla Al Nacer'),
    ("f_pb",           'Fecha Medicion Perimetro Braquial'),
    ("pb",             ' Perimetro Braquial'),
    ("peso_seco",      'Peso Seco'),
    ("prematuro",      'Antecendente de  Premadurez'),
    ("menor40sem",     'A la fecha de valoración el beneficiario tiene menos de 40 semanas'),
    ("pc",             'Perímetro Cefálico'),
    ("edad_postconcep", 'Edad PostConcepcional'),
    ("peso",           'Peso'),
    ("talla",          'Talla'),
    ("pct_pe",         'Percentil Peso Edad'),
    ("pct_te",         'Percentil Talla Edad'),
    ("pct_imc",        'Percentil IMC'),
    ("pct_pce",        'Percentil PCEdad'),
    ("z_te",           'ZScore Talla Edad'),
    ("z_pe",           'ZScore Peso Edad'),
    ("z_pt",           'ZScore Peso Talla'),
    ("z_imc",          'ZScore IMC'),
    ("flag",           'Flag'),
    ("est_te",         'Estado Talla Edad'),
    ("est_pe",         'Estado Peso Edad'),
    ("est_pt",         'Estado Peso Talla'),
    ("est_imc",        'Estado IMC'),
    ("f_reg_salud",    'Fecha Registro Salud Nutricion'),
    ("regimen",        '¿En el sistema general de seguridad social en salud usted es?'),
    ("eps",            'Nombre de la EPS'),
    ("carnet_vac",     '¿El beneficiario cuenta con el carnet de vacunación?'),
    ("vac_aldia",      '¿El carnet de vacunación se encuentra al día en las vacunas y dosis que corresponden a la edad del niño o niña?'),
    ("carnet_cyd",     'El beneficiario cuenta con Carnet de Crecimiento y Desarrollo'),
    ("n_cyd",          'Si el niño cuenta con el carnet, verifique ¿cuántos controles de crecimiento y desarrollo ha recibido el niño, en los últimos 6 meses?'),
    ("estado",         'Estado'),
    ("n_toma_benef",   'Número de toma del beneficiario frente a la atención'),
    ("talla_inferior", 'Talla inferior última toma'),
    ("canalizado",     'Si el niño o niña presenta desnutrición aguda moderada o severa, ¿fue canalizado a la Entidad Territorial de Salud y/o a la Entidades Administradoras de Planes de Beneficios?'),
    ("ftlc",           'Si el niño o niña presenta desnutrición aguda moderada o severa,\n¿está recibiendo el tratamiento por el sector salud: Fórmula Terapéutica Lista\npara el Consumo – FTLC?'),
    ("criterio",       'Criterio de cumplimiento de nutrición'),
]

CAMPOS_GS = [
    ("regional",              'Regional UDS'),
    ("cz",                    'Centro zonal UDS'),
    ("municipio",             'Municipio UDS'),
    ("eas",                   'Nombre Entidad Contratista'),
    ("nit_eas",               'Numero Documento Entidad Contratista'),
    ("cod_uds",               'Código unidad'),
    ("uds",                   'Nombre unidad'),
    ("servicio",              'Nombre del servicio'),
    ("id_benef",              'IdBeneficiario'),
    ("tipo_benef",            'Tipo beneficiario'),
    ("tipo_doc",              'Tipo dcucumento beneficiario'),
    ("doc",                   'Número documento beneficiario'),
    ("apellido1",             'Primer apellido beneficiario'),
    ("apellido2",             'Segundo apellido beneficiario\n'),
    ("nombre1",               'Primer nombre beneficiario'),
    ("nombre2",               'Segundo nombre beneficiario'),
    ("sexo",                  'Sexo beneficiario'),
    ("f_nacimiento",          'Fecha Nacimiento beneficiario'),
    ("id_atencion",           'Id Atencion\nbeneficiario'),
    ("f_ingreso",             'Fecha Vinculacion beneficiario UDS'),
    ("f_valoracion",          'Fecha valoración nutricional'),
    ("ubicacion",             'Zona ubicacion beneficiario'),
    ("municipio_res",         'Municipio Residencia'),
    ("edad_meses",            'Edad en Meses'),
    ("grupo_edad",            'Grupo edad'),
    ("lme",                   'Meses Lactancia Materna Exclusiva'),
    ("lmt",                   'Meses Lactancia Materna Total'),
    ("etnia",                 'Grupo étnico beneficiario'),
    ("territorio",            'Territorio'),
    ("cod_territorio",        'Código Territorio'),
    ("consejo",               'Consejo Comunitario'),
    ("cod_consejo",           'Código Consejo Comunitario'),
    ("comunidad_consejo",     'Comunidad Consejo Comunitario'),
    ("cod_comunidad_consejo", 'Código Comunidad Consejo Comunitario'),
    ("pueblo_indigena",       'Pueblo Indigena Beneficiario'),
    ("cod_pueblo_indigena",   'Código Pueblo Indigena Beneficiario'),
    ("resguardo",             'Resguardo'),
    ("cod_resguardo",         'Código Resguardo'),
    ("comunidad_indigena",    'Comunidad Indigena'),
    ("cod_comunidad_indigena", 'Código Comunidad Indigena'),
    ("kumpania",              'Kumpania'),
    ("cod_kumpania",          'Código \nKumpania'),
    ("discapacidad",          'Presenta Discapacidad'),
    ("sisben",                'Puntaje Sisben'),
    ("desplazado",            'Desplazado'),
    ("victima",               'Familiar Victima Conflicto Armado '),
    ("peso_nacer",            'Peso Beneficiario Al Nacer'),
    ("talla_nacer",           'Talla Beneficiario Al Nacer'),
    ("f_pb",                  'Fecha Medición Perimetro Braquial'),
    ("pb",                    'Medición Perimetro Braquial'),
    ("prematuro",             'Antecendente Premadurez'),
    ("complemento",           'Complemento Alimentario'),
    ("edad_gest_nacer",       'Edad Gestacionar Al Nacer'),
    ("eps",                   'EPS Beneficiario'),
    ("peso",                  'Peso'),
    ("talla",                 'Talla'),
    ("z_te",                  'ZScore Talla Edad'),
    ("z_pe",                  'ZScore Peso Edad'),
    ("z_pt",                  'ZScore Peso Talla'),
    ("z_imc",                 'ZScore IMC'),
    ("rango_te",              'Rango Talla Edad'),
    ("rango_pe",              'Rango Peso Edad'),
    ("rango_pt",              'Rango Peso Talla'),
    ("rango_imc",             'Rango IMC'),
    ("est_te",                'Estado Talla Edad'),
    ("est_pe",                'Estado Peso Edad'),
    ("est_pt",                'Estado Peso Talla'),
    ("est_imc",               'Estado IMC'),
    ("flag",                  ' Flag'),
    ("f_reg_salud",           'Fecha Registro Salud Nutrición'),
    ("regimen",               'Regimen Seguridad Social'),
    ("carnet_vac",            'Presenta Carne Vacunación'),
    ("controles",             'Controles Crecimiento Desarrollo'),
    ("estado",                'Estado Vinculación Beneficiario'),
    ("talla_inferior",        'Talla Inferior Ultima Toma'),
    ("dx_discapacidad",       'Variable Diagnóstico Discapacidad'),
    ("grupo_pc",              'Clasificación Grado Diagnóstico Parálisis'),
    ("vac_aldia",             'Esquema Completo Vacunación'),
    ("hijo_gestante",         'Hijo Mujer Gestante Atendido Modalidad'),
    ("id_toma_atencion",      'Numero Toma Beneficiario Frente A La Atencion'),
    ("pct_pe",                'Percentil \nPeso Edad'),
    ("pct_te",                'Percentil \nTalla Edad'),
    ("pct_imc",               'Percentil \nIMC'),
    ("latitud",               'Latitud Beneficiario'),
    ("longitud",              'Longitud Beneficiario'),
    ("cod_captura",           'Codigo Captura Beneficiario'),
    ("f_captura",             'Fecha Captura Beneficiario'),
    ("h_captura",             'Hora\n Captura Beneficiario'),
    ("contrato",              None),
    ("pais",                  None),
    ("toma",                  None),
    ("f_registro",            None),
    ("f_modificacion",        None),
    ("sem_gest",              None),
    ("imc_gest",              None),
    ("imc_lact",              None),
    ("est_gest",              None),
    ("est_lact",              None),
    ("multiple",              None),
    ("tipo",                  None),
    ("alto_riesgo",           None),
    ("edad_anios",            None),
]

# Alias en el orden del CSV: lo que consumen el resto del programa y el tablero.
ALIAS_NN = [a for a, _ in CAMPOS_NN]
ALIAS_GS = [a for a, _ in CAMPOS_GS]

# Sin estos campos no hay analisis posible: si falta uno, la corrida se detiene.
CRITICOS_NN = {"cz", "doc", "f_valoracion", "peso", "talla", "toma"}
CRITICOS_GS = {"cz", "doc", "f_valoracion", "peso", "talla"}

PATRON_NN = "Ninos_CZ"
PATRON_GS = "Gestantes_CZ"

# Centros zonales que deben llegar en toda descarga completa de la regional.
CZ_ESPERADOS = [
    "CZ ABURRA NORTE", "CZ ABURRA SUR", "CZ BAJO CAUCA", "CZ INTEGRAL NOROCCIDENTAL",
    "CZ INTEGRAL NORORIENTAL", "CZ LA MESETA", "CZ MAGDALENA MEDIO", "CZ OCCIDENTE",
    "CZ OCCIDENTE MEDIO", "CZ ORIENTE", "CZ ORIENTE MEDIO", "CZ PENDERISCO",
    "CZ PORCE NUS", "CZ ROSALES", "CZ SUR ORIENTE", "CZ SUROESTE", "CZ URABA",
]

TEXTO = {"contrato", "cod_uds", "doc", "tipo_doc", "nit_eas",
         "cod_captura"}                                 # conservan ceros a la izquierda
PII = {"apellido1", "apellido2", "nombre1", "nombre2",  # datos identificables
       "doc", "f_nacimiento", "latitud", "longitud", "sisben"}

# ---- catalogos oficiales, Resolucion 2465 de 2016 ---------------------------
CAT_PT = ["DESNUTRICION AGUDA SEVERA", "DESNUTRICION AGUDA MODERADA",
          "RIESGO DE DESNUTRICION AGUDA", "PESO ADECUADO PARA LA TALLA",
          "RIESGO DE SOBREPESO", "SOBREPESO", "OBESIDAD"]
CAT_TE = ["RETRASO EN TALLA", "RIESGO DE BAJA TALLA", "TALLA ADECUADA PARA LA EDAD"]
CAT_PE = ["DESNUTRICION GLOBAL", "RIESGO DE PESO BAJO PARA LA EDAD",
          "PESO ADECUADO PARA LA EDAD", "NO APLICA"]
CAT_GEST = ["BAJO PESO PARA LA EDAD GESTACIONAL", "IMC ADECUADO PARA LA EDAD GESTACIONAL",
            "SOBREPESO PARA LA EDAD GESTACIONAL", "OBESIDAD PARA LA EDAD GESTACIONAL"]
AGUDA = {"DESNUTRICION AGUDA MODERADA", "DESNUTRICION AGUDA SEVERA"}
# limites OMS de valores biologicamente implausibles
OMS = {"z_pt": (-5, 5), "z_te": (-6, 6), "z_pe": (-6, 5), "z_imc": (-5, 5)}

# ---- puntajes del componente antropometrico del IRN (0 = adecuado) ----------
S_PT = {"PESO ADECUADO PARA LA TALLA": 0, "RIESGO DE SOBREPESO": 25,
        "RIESGO DE DESNUTRICION AGUDA": 40, "SOBREPESO": 50, "OBESIDAD": 70,
        "DESNUTRICION AGUDA MODERADA": 90, "DESNUTRICION AGUDA SEVERA": 100}
S_TE = {"TALLA ADECUADA PARA LA EDAD": 0, "RIESGO DE BAJA TALLA": 30, "RETRASO EN TALLA": 70}
S_PE = {"PESO ADECUADO PARA LA EDAD": 0, "NO APLICA": 0,
        "RIESGO DE PESO BAJO PARA LA EDAD": 30, "DESNUTRICION GLOBAL": 75}
S_GEST = {"IMC ADECUADO PARA LA EDAD GESTACIONAL": 0, "SOBREPESO PARA LA EDAD GESTACIONAL": 40,
          "OBESIDAD PARA LA EDAD GESTACIONAL": 70, "BAJO PESO PARA LA EDAD GESTACIONAL": 80}
ORD_PT = {"PESO ADECUADO PARA LA TALLA": 0, "RIESGO DE SOBREPESO": 1,
          "RIESGO DE DESNUTRICION AGUDA": 1, "SOBREPESO": 2, "OBESIDAD": 3,
          "DESNUTRICION AGUDA MODERADA": 2, "DESNUTRICION AGUDA SEVERA": 3}
ORD_GEST = {"IMC ADECUADO PARA LA EDAD GESTACIONAL": 0, "SOBREPESO PARA LA EDAD GESTACIONAL": 1,
            "OBESIDAD PARA LA EDAD GESTACIONAL": 2, "BAJO PESO PARA LA EDAD GESTACIONAL": 2}

# ---- catalogo de reglas ------------------------------------------------------
# Cada regla lleva su ORIGEN, para que Calidad del dato en el tablero pueda
# segmentar que es normativa oficial y que es diseno propio del equipo:
#   GUIA    la Guia ICBF G44.PP v1 (Tablas 1-14), su Anexo 1, o la
#           Resolucion 2465 de 2016 que la Guia adopta como catalogo oficial
#   OMS     limites o convenciones de organismos internacionales (OMS/OPS)
#           que la Guia usa pero no transcribe como tabla propia
#   PROPIA  diseno del equipo del tablero: no esta en la Guia ni en Res. 2465
REGLAS = [
    ("A1", "NN", "Falta el archivo de un centro zonal esperado", "Volver a descargar", "PROPIA"),
    ("A2", "NN", "Fila completamente vacia arrastrada del consolidado", "Descartar", "PROPIA"),
    ("B1", "NN", "Estado Peso/Talla fuera del catalogo Res. 2465", "Reasignar a 'Sin clasificar'", "GUIA"),
    ("B2", "NN", "Estado Talla/Edad fuera del catalogo", "Reasignar a 'Sin clasificar'", "GUIA"),
    ("B3", "NN", "Estado Peso/Edad fuera del catalogo", "Reasignar a 'Sin clasificar'", "GUIA"),
    ("B4", "GS", "SIN FUENTE 12/2026 - Estado nutricional gestante fuera del catalogo", "No se evalua", "GUIA"),
    ("C1", "NN", "Puntaje Z fuera de los limites de plausibilidad (Guia Tabla 9)", "EXCLUIR salvo lo que el flag 1 explica", "GUIA"),
    ("C2", "NN", "Flag de la OMS distinto de cero (flag 1 SI se evalua, Guia Tabla 13)", "EXCLUIR salvo flag 1", "GUIA"),
    ("C3", "AMB", "Peso fuera del rango fisico por grupo etario (Guia Tabla 10)", "EXCLUIR", "GUIA"),
    ("C4", "AMB", "Talla fuera del rango fisico por grupo etario (Guia Tabla 10)", "EXCLUIR", "GUIA"),
    ("C5", "NN", "IMC recalculado desde peso y talla fuera de 8-30", "Revisar medicion", "PROPIA"),
    ("C6", "NN", "La talla disminuye respecto de la toma anterior (proxy simple de la Tabla 11)", "Reinduccion a la UDS", "PROPIA"),
    ("C7", "NN", "Salto de mas de 3 DE en Z peso/talla entre tomas", "Revisar medicion", "PROPIA"),
    ("C8", "NN", "Talla inferior a la ultima toma (Guia Tabla 13/14)", "EXCLUIR de prevalencias", "GUIA"),
    ("C9", "GS", "SIN FUENTE 12/2026 - Edad gestacional fuera de 4-42 semanas (Guia Tabla 10)", "No se evalua", "GUIA"),
    ("D1", "NN", "La clasificacion no corresponde a su puntaje Z", "Recalcular desde Z", "PROPIA"),
    ("D2", "NN", "Canalizacion 'NO' en nino SIN desnutricion aguda", "No contar como no canalizado", "PROPIA"),
    ("D3", "NN", "Nino CON desnutricion aguda sin dato de canalizacion", "ALERTA a supervision", "PROPIA"),
    ("D4", "NN", "Nino CON desnutricion aguda sin dato de FTLC", "ALERTA a supervision", "PROPIA"),
    ("D5", "GS", "SIN FUENTE 12/2026 - IMC gestante incoherente con peso y talla (Guia, consistencia P/T)", "No se evalua", "GUIA"),
    ("E1", "NN", "Sin puntaje Z de peso/talla", "Excluir de ese indicador", "PROPIA"),
    ("E2", "AMB", "Sin EPS registrada", "Solicitar al operador", "PROPIA"),
    ("E3", "NN", "Lactancia materna exclusiva con el valor por defecto 6", "Verificar captura", "PROPIA"),
    ("F1", "AMB", "Documento repetido dentro de la misma toma", "Deduplicar", "PROPIA"),
    ("F2", "AMB", "Mismo documento en mas de una unidad de servicio", "Verificar traslado", "PROPIA"),
    ("G1", "AMB", "Beneficiario con una sola toma en el periodo", "Revisar cumplimiento", "PROPIA"),
    ("G2", "AMB", "Ultima toma con dos periodos o mas de rezago", "Revisar cumplimiento", "PROPIA"),
    # ---- criterios de depuracion de la Guia ICBF (Tabla 13 y 14, G44.PP v1) ----
    ("H1", "NN", "Grupo de Edad = Grupo 3 (Guia Tabla 13/14)", "EXCLUIR de prevalencias", "GUIA"),
    ("H2", "NN", "Edad negativa o mayor a 59 meses (Guia Tabla 13/14)", "EXCLUIR de prevalencias", "GUIA"),
    ("H3", "NN", "Sexo = Intersexual (Guia Tabla 13/14)", "EXCLUIR de prevalencias", "GUIA"),
    ("H4", "NN", "Discapacidad Down/Acondroplasia/Paralisis cerebral (Guia)", "EXCLUIR (necesita otro patron)", "GUIA"),
    ("H5", "NN", "Al momento de la valoracion, menor de 40 semanas (Guia)", "EXCLUIR de prevalencias", "GUIA"),
    ("H6", "GS", "SIN FUENTE 12/2026 - Semanas de gestacion en blanco, 0 o menores a 6 (Guia)", "No se evalua", "GUIA"),
    ("H7", "GS", "Edad de la gestante menor a 10 o mayor a 60 anios (Guia)", "EXCLUIR de prevalencias", "GUIA"),
    ("H8", "GS", "SIN FUENTE 12/2026 - Embarazo multiple (Guia Tabla 13)", "No se evalua", "GUIA"),
    ("H9", "GS", "SIN FUENTE 12/2026 - Sexo = Hombre (Guia Tabla 13)", "No se evalua: columna ilegible", "GUIA"),
    ("C10", "GS", "IMC recalculado desde peso y talla fuera de 13-55", "Revisar medicion", "PROPIA"),
    ("C11", "GS", "Ganancia de peso entre tomas fuera de -2 a +6 kg/mes", "Revisar medicion", "PROPIA"),
    ("C12", "GS", "La talla de la gestante cambia entre tomas", "Revisar medicion", "PROPIA"),
]

# =============================================================================
# 2. UTILIDADES
# =============================================================================

def norm(v, campo):
    """Texto -> MAYUSCULA sin tildes y sin espacios sobrantes. Numeros intactos."""
    if v is None:
        return None
    if campo in TEXTO:
        s = str(v).strip()
        return s or None
    if not isinstance(v, str):
        return v
    v = " ".join(v.split())
    if not v:
        return None
    d = unicodedata.normalize("NFKD", v)
    return "".join(c for c in d if not unicodedata.combining(c)).upper()

def F(v):
    try: return float(str(v).replace(",", "."))
    except (ValueError, TypeError, AttributeError): return None

def I(v):
    try: return int(float(str(v).replace(",", ".")))
    except (ValueError, TypeError, AttributeError): return None

def clasificar_pt(z):
    """Puntos de corte de la Resolucion 2465 de 2016 para peso/talla."""
    return ("DESNUTRICION AGUDA SEVERA" if z < -3 else
            "DESNUTRICION AGUDA MODERADA" if z < -2 else
            "RIESGO DE DESNUTRICION AGUDA" if z < -1 else
            "PESO ADECUADO PARA LA TALLA" if z <= 1 else
            "RIESGO DE SOBREPESO" if z <= 2 else
            "SOBREPESO" if z <= 3 else "OBESIDAD")

def clasificar_imc_adulto(imc):
    """Puntos de corte de IMC en personas adultas (OMS).

    ESTO NO ES ATALAH. Atalah clasifica el IMC CONTRA LA EDAD GESTACIONAL, y
    el reporte dejo de traer las semanas de gestacion en 12/2026. Un mismo IMC
    significa cosas distintas en la semana 10 y en la semana 38, asi que lo de
    abajo NO es un diagnostico nutricional de la gestante: es la descripcion
    de su IMC crudo. Sirve para priorizar a quien visitar primero, no para
    decir que una mujer esta obesa ni para calcular prevalencias.
    """
    return ("BAJO PESO" if imc < 18.5 else "NORMAL" if imc < 25.0 else
            "SOBREPESO" if imc < 30.0 else "OBESIDAD")


CAT_IMC_ADULTO = ["BAJO PESO", "NORMAL", "SOBREPESO", "OBESIDAD"]

# Limites de la ganancia de peso entre tomas, en kg por mes. Medidos sobre los
# 7.314 documentos del corte de 12/2026 con dos o mas tomas en meses distintos:
# p2.5 = -1.80 y p97.5 = +6.00, con mediana +1.40, que cae justo en el rango
# fisiologico del embarazo (0,35-0,5 kg por semana en el segundo y tercer
# trimestre). Fuera de [-2, +6] queda el 4,5 % y ahi ya hay valores imposibles
# (p99.9 = +32,9 kg/mes): es error de medicion o de transcripcion, no biologia.
GAN_MIN, GAN_MAX = -2.0, 6.0

def mil(x):
    return f"{x:,}".replace(",", ".")

def clave(h):
    """Encabezado -> llave comparable: sin tildes, sin saltos, en minuscula."""
    if h is None:
        return ""
    s = " ".join(str(h).split())
    d = unicodedata.normalize("NFKD", s)
    return "".join(c for c in d if not unicodedata.combining(c)).lower()

def mapear(cabecera, campos, criticos, src, log):
    """Empareja alias -> numero de columna por NOMBRE de encabezado.

    Devuelve (posiciones, alias sin fuente, encabezados sin alias). Solo
    detiene la corrida si falta un campo critico; lo demas se escribe vacio.
    """
    disponibles = {}
    for j, h in enumerate(cabecera):
        k = clave(h)
        if k and k not in disponibles:
            disponibles[k] = j
    pos = {}; faltan = []
    for a, enc in campos:
        j = disponibles.pop(clave(enc), None) if enc else None
        if j is None:
            faltan.append(a)
        else:
            pos[a] = j
    criticos_sin_fuente = [a for a in faltan if a in criticos]
    if criticos_sin_fuente:
        log(f"  !! {src}: faltan columnas criticas: {', '.join(criticos_sin_fuente)}")
        log("     La estructura del reporte cambio. Revisar CAMPOS_* antes de continuar.")
        sys.exit(2)
    return pos, faltan, sorted(disponibles)

def derivar_gs(d):
    """Repone dos campos que el reporte nuevo de gestantes ya no entrega.

    - toma: el sistema dejo de numerar la toma mensual. Se usa el mes de la
      fecha de valoracion; en el reporte de NN, donde las dos columnas
      existen, el mes coincide con 'Toma Mensual' en el 100% de las filas.
    - edad_anios: se deriva de 'Edad en Meses', que llega lleno siempre.
    """
    if not d.get("toma"):
        m = re.match(r"^\s*\d{1,2}/(\d{1,2})/\d{4}", str(d.get("f_valoracion") or ""))
        if m:
            d["toma"] = int(m.group(1))
    if not d.get("edad_anios"):
        em = I(d.get("edad_meses"))
        if em is not None:
            d["edad_anios"] = em // 12

# =============================================================================
# 3. EXTRACCION
# =============================================================================

def buscar(base, patron):
    """Encuentra los .xlsx del reporte sin depender del nombre de la subcarpeta."""
    hits = []
    for r, _, fs in os.walk(base):
        if os.path.basename(r).startswith("_"):
            continue
        for f in fs:
            # "~$..." es el archivo de bloqueo temporal que Excel/Office crea
            # mientras alguien tiene el libro abierto -- unos bytes, no un
            # xlsx real. Sin este filtro, el patron por subcadena SI lo
            # encuentra (trae el mismo nombre) y openpyxl truena al
            # intentar abrirlo. Encontrado en vivo: ~$Gestantes_CZ_ABURRA_
            # NORTE.xlsx en la carpeta GS mientras se auditaba el pipeline.
            if f.startswith("~$"):
                continue
            if f.lower().endswith((".xlsx", ".xlsm")) and patron.lower() in f.lower():
                if "consolidado" in f.lower():
                    continue
                hits.append(os.path.join(r, f))
    return sorted(hits)

def extraer(files, campos, destino, log, criticos=(), derivar=None):
    alias = [a for a, _ in campos]
    n = 0
    vacias = 0
    avisados = set()
    with open(destino, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["archivo"] + alias)
        for f in files:
            wb = openpyxl.load_workbook(f, data_only=True, read_only=True)
            ws = wb.active
            it = ws.iter_rows(values_only=True)
            h = list(next(it))
            src = os.path.basename(f)
            pos, faltan, sobran = mapear(h, campos, criticos, src, log)
            firma = (tuple(faltan), tuple(sobran))
            if firma not in avisados:          # se avisa una vez por estructura
                avisados.add(firma)
                if faltan:
                    log(f"  -- {len(faltan)} alias sin fuente en el reporte: "
                        f"{', '.join(faltan)}")
                if sobran:
                    log(f"  -- {len(sobran)} columnas del reporte sin alias: "
                        f"{' | '.join(x[:38] for x in sobran)}")
            k = 0
            for row in it:
                if all(v is None or v == "" for v in row):
                    vacias += 1
                    continue
                d = {}
                for a in alias:
                    j = pos.get(a)
                    d[a] = norm(row[j] if j is not None and j < len(row) else None, a)
                if derivar:
                    derivar(d)
                w.writerow([src] + [d[a] for a in alias])
                k += 1; n += 1
            wb.close()
            log(f"  {src[:56]:<58}{mil(k):>10}")
    return n, vacias

# =============================================================================
# 4. DEPURACION E INDICES
# =============================================================================

def analizar_nn(ruta, R, det, exc, log):
    hist = defaultdict(list); docs_uds = defaultdict(set); par = Counter()
    filas = []; n = 0; tmax = 0
    tmax_cz = {}
    with open(ruta, encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            n += 1; m = []
            doc = row["doc"]; toma = I(row["toma"])
            if toma:
                tmax = max(tmax, toma)
                cz_ = row["cz"] or ""
                tmax_cz[cz_] = max(tmax_cz.get(cz_, 0), toma)
            pt = (row["est_pt"] or "").strip(); te = (row["est_te"] or "").strip()
            pe = (row["est_pe"] or "").strip()
            zpt = F(row["z_pt"]); peso = F(row["peso"]); talla = F(row["talla"])

            if pt and pt not in CAT_PT: R["B1"] += 1; m.append("B1"); det["B1"][pt] += 1
            if te and te not in CAT_TE: R["B2"] += 1; m.append("B2"); det["B2"][te] += 1
            if pe and pe not in CAT_PE: R["B3"] += 1; m.append("B3"); det["B3"][pe] += 1
            for zc, (lo, hi) in OMS.items():
                z = F(row[zc])
                if z is not None and not (lo <= z <= hi):
                    R["C1"] += 1; m.append("C1"); det["C1"][zc] += 1; break
            if I(row["flag"]) not in (0, None):
                R["C2"] += 1; m.append("C2"); det["C2"][row["flag"]] += 1
            # rangos de la Guia Tabla 10 para ninas y ninos 0-72 meses (antes 1.5-40 / 40-135, propios)
            if peso is not None and not (0.5 <= peso <= 45): R["C3"] += 1; m.append("C3")
            if talla is not None and not (30 <= talla <= 130): R["C4"] += 1; m.append("C4")
            if peso and talla and talla > 0 and not (8 <= peso/((talla/100.0)**2) <= 30):
                R["C5"] += 1; m.append("C5")
            if (row["talla_inferior"] or "").strip() == "SI": R["C8"] += 1; m.append("C8")
            # ---- criterios de depuracion de la Guia ICBF (Tabla 13/14) --------
            if (row["grupo_edad"] or "").strip() == "GRUPO3": R["H1"] += 1; m.append("H1")
            em = I(row["edad_meses"])
            if em is not None and (em < 0 or em > 59): R["H2"] += 1; m.append("H2")
            if (row["sexo"] or "").strip() == "INTERSEX": R["H3"] += 1; m.append("H3")
            if (row["dx_discapacidad"] or "").strip() in ("SINDROME DE DOWN", "ACONDROPLASIA", "PARALISIS CEREBRAL"):
                R["H4"] += 1; m.append("H4")
            if (row["menor40sem"] or "").strip() == "SI": R["H5"] += 1; m.append("H5")
            if pt in CAT_PT and zpt is not None and clasificar_pt(zpt) != pt:
                R["D1"] += 1; m.append("D1"); det["D1"][f"{pt} -> {clasificar_pt(zpt)}"] += 1
            can = (row["canalizado"] or "").strip(); ftlc = (row["ftlc"] or "").strip()
            if pt not in AGUDA and can == "NO": R["D2"] += 1; m.append("D2")
            if pt in AGUDA and can not in ("SI", "NO"): R["D3"] += 1; m.append("D3")
            if pt in AGUDA and ftlc not in ("SI", "NO"): R["D4"] += 1; m.append("D4")
            if zpt is None: R["E1"] += 1; m.append("E1")
            if not (row["eps"] or "").strip(): R["E2"] += 1; m.append("E2")
            if I(row["lme"]) == 6: R["E3"] += 1; m.append("E3")

            if toma is not None: par[(doc, toma)] += 1
            docs_uds[doc].add(row["cod_uds"])
            hist[doc].append((toma, talla, zpt, pt))
            filas.append((row, m))
            if m: exc.append((row["archivo"], row["cz"], row["municipio"], row["eas"],
                              row["uds"], doc, toma, ";".join(sorted(set(m)))))
    for doc, v in hist.items():
        v = sorted((x for x in v if x[0] is not None), key=lambda x: x[0])
        for a, b in zip(v, v[1:]):
            if a[1] and b[1] and b[1] < a[1] - 1.0: R["C6"] += 1
            if a[2] is not None and b[2] is not None and abs(b[2] - a[2]) > 3: R["C7"] += 1
    R["F1"] += sum(c - 1 for c in par.values() if c > 1)
    R["F2"] += sum(1 for d, u in docs_uds.items() if len(u) > 1)
    R["G1"] += sum(1 for d, v in hist.items() if len(v) == 1)
    # corte comparable: la ultima toma que TODOS los centros zonales alcanzan
    tcom = min(tmax_cz.values()) if tmax_cz else tmax
    if tcom < tmax:
        rezag = sorted(k for k, v in tmax_cz.items() if v > tcom)
        log(f"  !! Corte desigual: {', '.join(rezag)} trae(n) tomas hasta la {tmax},")
        log(f"     el resto llega a la {tcom}. La cobertura se mide contra la toma {tcom}")
        log("     para que los centros zonales sean comparables.")
    return filas, hist, n, tcom, tmax


def indices_nn(filas, hist, tmax):
    ultima = {}
    for row, m in filas:
        d = row["doc"]; t = I(row["toma"]) or 0
        if d not in ultima or t >= (I(ultima[d][0]["toma"]) or 0):
            ultima[d] = (row, m)

    def antro(pt, te, pe, zte, zpe):
        s = [S_PT.get(pt), S_TE.get(te), S_PE.get(pe)]
        if te == "RETRASO EN TALLA" and zte is not None and zte < -3: s[1] = 90
        if pe == "DESNUTRICION GLOBAL" and zpe is not None and zpe < -3: s[2] = 90
        s = [x for x in s if x is not None]
        return max(s) if s else None

    def tend(doc):
        v = sorted((x for x in hist[doc] if x[0] is not None), key=lambda x: x[0])
        v = [x for x in v if x[3] in ORD_PT]
        if len(v) < 2: return None
        ini, fin = ORD_PT[v[0][3]], ORD_PT[v[-1][3]]
        d = fin - ini
        # 'sin cambio' no significa lo mismo estando bien que estando mal: si la
        # ultima toma esta en el estado adecuado no hay nada que mejorar
        if d == 0 and fin == 0: return 0
        return 0 if d <= -2 else 20 if d == -1 else 40 if d == 0 else 75 if d == 1 else 100

    def fact(row, pt):
        p = []
        c = I(row["n_cyd"])
        p.append(0 if (row["n_cyd"] or "").strip() == "NO APLICA" else
                 30 if c is None else 0 if c >= 2 else 30 if c == 1 else 60)
        va = (row["vac_aldia"] or "").strip()
        p.append(0 if va in ("S", "SI") else 40 if va in ("N", "NO") else 20)
        base = sum(p) / len(p)
        if pt in AGUDA:
            return max(base, 0 if (row["canalizado"] or "").strip() == "SI" else 100,
                       0 if (row["ftlc"] or "").strip() == "SI" else 60)
        return base

    # ---- piso clinico ----------------------------------------------------
    # El componente antropometrico pesa 65 % (antes 50 %, ver commit que
    # quito Oportunidad). Su techo (90 puntos) pesa 58,5 -- por debajo de
    # CRITICO (75) siempre, y por debajo de ALTO RIESGO (50) para retraso
    # en talla, desnutricion global y obesidad en su forma NO severa (70,
    # 75 y 70 puntos base -> 45,5 / 48,75 / 45,5 ponderados). El piso
    # sigue siendo necesario para las siete condiciones de abajo; solo
    # cambia cuanto tiene que subir en cada caso. El piso solo SUBE.
    ORDEN_CLASE = {"ADECUADO": 0, "PREVENTIVO": 1, "ALTO RIESGO": 2, "CRITICO": 3}

    def piso_clinico(pt, te, pe, zte, zpe, canal):
        """Clase minima que impone el hecho clinico, sin mirar el puntaje."""
        p = None
        def sube(x):
            nonlocal p
            if p is None or ORDEN_CLASE[x] > ORDEN_CLASE[p]: p = x
        # desnutricion aguda: como estaba
        if pt == "DESNUTRICION AGUDA SEVERA": sube("CRITICO")
        elif pt == "DESNUTRICION AGUDA MODERADA":
            sube("CRITICO" if canal != "SI" else "ALTO RIESGO")
        # condiciones establecidas: -2 DE es la condicion, -3 DE su forma severa
        if te == "RETRASO EN TALLA":
            sube("CRITICO" if (zte is not None and zte < -3) else "ALTO RIESGO")
        if pe == "DESNUTRICION GLOBAL":
            sube("CRITICO" if (zpe is not None and zpe < -3) else "ALTO RIESGO")
        if pt == "OBESIDAD": sube("ALTO RIESGO")
        return p

    res = []; cat = Counter(); noeval = 0; por_piso = Counter()
    ido = defaultdict(Counter)
    for doc, (row, m) in ultima.items():
        pt = (row["est_pt"] or "").strip(); te = (row["est_te"] or "").strip()
        pe = (row["est_pe"] or "").strip()
        e = ido[row["eas"]]; e["n"] += 1
        if (I(row["toma"]) or 0) >= tmax - 1: e["reciente"] += 1
        if len(hist[doc]) == 1: e["una_toma"] += 1
        if (row["criterio"] or "").strip() == "NO CUMPLE": e["no_cumple"] += 1
        if any(x in m for x in ("C1", "C2", "C5", "C8", "D1")): e["marcas"] += 1
        if pt in AGUDA:
            e["aguda"] += 1
            if (row["canalizado"] or "").strip() != "SI": e["sin_canalizar"] += 1
        flg = I(row["flag"])
        excluye_flag = flg is not None and flg not in (0, 1)   # Guia Tabla 13: el flag 1 SI se evalua
        # Flag 1 (Tabla 9) significa exactamente "z_te fuera de rango": si C1 se
        # disparo SOLO por eso, el flag 1 ya lo explica y no debe excluir -- si
        # no, la excepcion de la Guia para flag 1 quedaria anulada por C1.
        excluye_c1 = "C1" in m and flg != 1
        if any(x in m for x in ("C3", "C4", "C8", "H1", "H2", "H3", "H4", "H5")) or excluye_flag or excluye_c1:
            noeval += 1; res.append((row, m, None, "NO EVALUABLE")); continue
        A = antro(pt, te, pe, F(row["z_te"]), F(row["z_pe"]))
        if A is None:
            noeval += 1; res.append((row, m, None, "NO EVALUABLE")); continue
        T = tend(doc); Fx = fact(row, pt)
        # Se quito Oportunidad (rezago de meses desde la ultima toma): con
        # una toma esperada por TRIMESTRE, no por mes, y beneficiarios que
        # entran a mitad de año o cambian de UDS, ese rezago mensual median
        # mal a quien esta al dia y penalizaba a quien no tiene la culpa.
        # Su 15 % pasa completo a Antropometrico (50 %->65 %): el IRN queda
        # anclado mas en la medida clinica real y menos en un proxy fragil
        # de puntualidad del registro.
        #
        # 2026-08-24: se confirmo con los .xlsx que el sistema SI trae una
        # toma por MES (columna "Toma Mensual"), no por trimestre -- la
        # premisa de arriba estaba mal en la unidad de medida. Aun asi, NO
        # se reinstauro: el problema de fondo no es la unidad, es que no
        # hay una linea base limpia de "cuando debia empezar/dejar de
        # contar" por beneficiario (entra a mitad de año, se desvincula,
        # cambia de UDS).
        #
        # 2026-08-25: DECISION DEL USUARIO -- Oportunidad queda excluida del
        # IRN/IRG de forma deliberada, no es un pendiente. Si se retoma en el
        # futuro, f_ingreso y estado (VINCULADO/DESVINCULADO) son el punto de
        # partida para anclar una linea base por beneficiario, pero el umbral
        # de "cuanto rezago es aceptable" sigue siendo una decision de
        # politica del programa, no tecnica -- no inventarla aqui.
        irn = (A*.65/.80 + Fx*.15/.80) if T is None else (A*.65 + T*.20 + Fx*.15)
        irn = round(irn, 1)
        c = ("ADECUADO" if irn < 25 else "PREVENTIVO" if irn < 50
             else "ALTO RIESGO" if irn < 75 else "CRITICO")
        pc = piso_clinico(pt, te, pe, F(row["z_te"]), F(row["z_pe"]),
                          (row["canalizado"] or "").strip())
        if pc is not None and ORDEN_CLASE[pc] > ORDEN_CLASE[c]:
            por_piso[(c, pc)] += 1     # queda el rastro de cuanto movio el piso
            c = pc
        cat[c] += 1
        res.append((row, m, irn, c))
    return res, cat, noeval, ido, por_piso


def analizar_gs(ruta, R, det, exc):
    """Gestantes, recompuesto para el reporte de 12/2026.

    El sistema dejo de entregar semanas de gestacion, IMC de la gestante,
    estado nutricional gestacional y embarazo multiple, y manda 'Controles
    Crecimiento Desarrollo' como -1 en el 100 % de las filas. Con eso el IRG
    se quedo sin ninguno de sus tres componentes -- antropometrico (Atalah),
    tendencia entre tomas y controles -- asi que NO SE CALCULA. Las reglas
    B4, C9, D5, H6, H8 y H9 tampoco se evaluan: marcaban el 100 % de las
    filas, que no es un hallazgo de calidad sino la ausencia de la columna.

    Lo que si se puede medir con peso, talla y fecha de valoracion queda en
    dos descriptores, no en un indice de riesgo:

      imc_adulto / imc_clase   IMC crudo con los cortes de adulto de la OMS.
                               NO es Atalah (ver clasificar_imc_adulto).
      gan_kg / gan_kg_mes      peso ganado entre la primera y la ultima toma
                               del periodo, y su tasa mensual.
    """
    hist = defaultdict(list); docs_uds = defaultdict(set); par = Counter()
    filas = []; n = 0
    # Campos que el reporte entrega pero sin dato utilizable: se miden para
    # poder decirlo con cifra en el panel, en vez de marcar 26.846 filas.
    VIGILADOS = ("est_gest", "sem_gest", "imc_gest", "multiple", "controles",
                 "est_imc", "rango_imc", "flag", "vac_aldia", "complemento",
                 "lme", "lmt", "sexo", "tipo_benef")
    sin_info = {c: Counter() for c in VIGILADOS}

    with open(ruta, encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            n += 1; m = []
            doc = row["doc"]; toma = I(row["toma"])
            peso = F(row["peso"]); talla = F(row["talla"])
            for c in VIGILADOS:
                sin_info[c][(row.get(c) or "(vacio)")[:28]] += 1
            # rangos de la Guia Tabla 10 para gestantes
            if peso is not None and not (25 <= peso <= 160): R["C3"] += 1; m.append("C3")
            if talla is not None and not (120 <= talla <= 190): R["C4"] += 1; m.append("C4")
            imc = None
            if peso and talla and talla > 0:
                imc = round(peso / ((talla / 100.0) ** 2), 1)
                if not (13.0 <= imc <= 55.0):
                    R["C10"] += 1; m.append("C10"); det["C10"][imc] += 1
                    imc = None
            if not (row["eps"] or "").strip(): R["E2"] += 1; m.append("E2")
            ea = I(row["edad_anios"])
            if ea is not None and (ea < 10 or ea > 60): R["H7"] += 1; m.append("H7")
            if toma is not None: par[(doc, toma)] += 1
            docs_uds[doc].add(row["cod_uds"])
            hist[doc].append((toma, peso, talla, imc))
            filas.append((row, m, imc))
    R["F1"] += sum(c - 1 for c in par.values() if c > 1)
    R["F2"] += sum(1 for d, u in docs_uds.items() if len(u) > 1)
    R["G1"] += sum(1 for d, v in hist.items() if len(v) == 1)

    # --- hallazgos por documento, no por fila ---------------------------------
    # La ganancia de peso y el cambio de talla solo existen comparando tomas,
    # asi que se calculan aqui y la marca se le cuelga a la ultima toma.
    gan = {}
    talla_cambia = set()
    for d, v in hist.items():
        alturas = {x[2] for x in v if x[2] is not None}
        if len(alturas) > 1:
            talla_cambia.add(d)
        s = sorted((x for x in v if x[0] is not None and x[1] is not None), key=lambda x: x[0])
        if len(s) < 2:
            continue
        meses = s[-1][0] - s[0][0]
        if meses <= 0:                      # dos tomas en el mismo mes
            continue
        kg = round(s[-1][1] - s[0][1], 1)
        gan[d] = (kg, round(kg / meses, 2), meses, len(s))
    R["C12"] += len(talla_cambia)
    R["C11"] += sum(1 for d, g in gan.items() if not (GAN_MIN <= g[1] <= GAN_MAX))

    # --- una fila por gestante: la ultima toma --------------------------------
    ultima = {}
    for row, m, imc in filas:
        d = row["doc"]; t = I(row["toma"]) or 0
        if d not in ultima or t >= (I(ultima[d][0]["toma"]) or 0):
            ultima[d] = (row, m, imc)

    res = []; cat = Counter(); cat_gan = Counter()
    for doc, (row, m, imc) in ultima.items():
        # m es la MISMA lista que esta en filas: las marcas por documento se
        # agregan ahi para que tambien salgan en el archivo de excepciones.
        if doc in talla_cambia: m.append("C12")
        g = gan.get(doc)
        if g and not (GAN_MIN <= g[1] <= GAN_MAX): m.append("C11")
        clase = clasificar_imc_adulto(imc) if imc is not None else "SIN DATO"
        cat[clase] += 1
        if g:
            cat_gan["PIERDE PESO" if g[1] < 0 else
                    "GANA MENOS DE 1 KG/MES" if g[1] < 1.0 else
                    "GANA 1 A 2 KG/MES" if g[1] <= 2.0 else
                    "GANA MAS DE 2 KG/MES"] += 1
        else:
            cat_gan["SIN SEGUNDA TOMA"] += 1
        # El IRG no se calcula: no quedo ninguno de sus tres componentes.
        res.append((row, m, imc, clase, g))

    # Todas las filas marcadas, no solo la ultima toma de cada gestante: una
    # medicion mala en marzo tiene que quedar en el archivo igual que una de
    # noviembre.
    for row, m, imc in filas:
        if m:
            exc.append((row["archivo"], row["cz"], row["municipio"], row["eas"],
                        row["uds"], row["doc"], I(row["toma"]), ";".join(sorted(set(m)))))
    return res, cat, n, filas, cat_gan, gan, sin_info


# =============================================================================
# 5. DICCIONARIO DE DATOS
# =============================================================================

def diccionario(ruta, alias, origen, destino):
    ll = Counter(); dom = defaultdict(Counter); tipo = defaultdict(Counter); n = 0
    with open(ruta, encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            n += 1
            for a in alias:
                v = row.get(a)
                if v in ("", None): continue
                ll[a] += 1
                if len(dom[a]) < 60: dom[a][v] += 1
                tipo[a]["num" if F(v) is not None else "txt"] += 1
    filas = []
    for i, a in enumerate(alias, 1):
        t = ("texto" if a in TEXTO else
             "numero" if tipo[a].get("num", 0) > tipo[a].get("txt", 0) else
             "fecha" if a.startswith("f_") else "texto")
        card = len(dom[a])
        ej = " | ".join(str(k)[:24] for k, _ in dom[a].most_common(4))
        filas.append([origen, i, a, t, ll[a], round(100.0*ll[a]/max(n, 1), 1),
                      ">60" if card >= 60 else card, "SI" if a in PII else "",
                      ej])
    modo = "a" if os.path.exists(destino) else "w"
    with open(destino, modo, newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        if modo == "w":
            w.writerow(["reporte", "posicion", "alias", "tipo", "registros_con_dato",
                        "pct_llenado", "valores_distintos", "dato_personal", "ejemplos"])
        w.writerows(filas)
    return filas


# =============================================================================
# 6. PROGRAMA PRINCIPAL
# =============================================================================

def main():
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(1)
    base = os.path.abspath(sys.argv[1])
    solo = "--solo-analisis" in sys.argv
    if not os.path.isdir(base):
        sys.exit(f"No existe la carpeta: {base}")
    dst = os.path.join(base, "_procesado")
    os.makedirs(dst, exist_ok=True)

    man = open(os.path.join(dst, "manifiesto.txt"), "w", encoding="utf-8")
    def log(*a):
        s = " ".join(str(x) for x in a)
        print(s, flush=True); man.write(s + "\n")

    log("=" * 78)
    log(" PROCESAMIENTO DE REPORTES DE SEGUIMIENTO NUTRICIONAL")
    log(" Carpeta : " + base)
    log(" Ejecutado: " + datetime.datetime.now().strftime("%d/%m/%Y %H:%M"))
    log("=" * 78)

    fn = buscar(base, PATRON_NN)
    fg = buscar(base, PATRON_GS)
    log(f"\nArchivos encontrados: {len(fn)} de ninas y ninos, {len(fg)} de gestantes")

    nn_csv = os.path.join(dst, "nn_completo.csv")
    gs_csv = os.path.join(dst, "gs_completo.csv")
    R = Counter(); det = defaultdict(Counter); exc = []

    if solo and os.path.exists(nn_csv):
        log("\n--solo-analisis: se reutilizan los CSV ya extraidos.")
        nnn = sum(1 for _ in open(nn_csv, encoding="utf-8-sig")) - 1
        ngs = sum(1 for _ in open(gs_csv, encoding="utf-8-sig")) - 1 if os.path.exists(gs_csv) else 0
    else:
        log("\n[1/4] Extraccion NN")
        nnn, v1 = extraer(fn, CAMPOS_NN, nn_csv, log, CRITICOS_NN)
        log("\n[1/4] Extraccion GS")
        ngs, v2 = extraer(fg, CAMPOS_GS, gs_csv, log, CRITICOS_GS, derivar_gs)
        R["A2"] = v1 + v2
    log(f"\n  NN: {mil(nnn)} filas x {len(ALIAS_NN)} campos")
    log(f"  GS: {mil(ngs)} filas x {len(ALIAS_GS)} campos")

    # --- control de cobertura de centros zonales
    log("\n[2/4] Control de cobertura")
    for etiqueta, ruta in (("NN", nn_csv), ("GS", gs_csv)):
        vistos = set()
        with open(ruta, encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                if row["cz"]: vistos.add(row["cz"])
        faltan = [c for c in CZ_ESPERADOS if c not in vistos]
        extra = sorted(vistos - set(CZ_ESPERADOS))
        log(f"  {etiqueta}: {len(vistos)} de {len(CZ_ESPERADOS)} centros zonales")
        if faltan:
            R["A1"] += len(faltan)
            log(f"     !! FALTAN: {', '.join(faltan)}")
        if extra:
            log(f"     ?? no estaban en la lista esperada: {', '.join(extra)}")

    log("\n[3/4] Depuracion e indices")
    filas, hist, nnn2, tmax, tmax_real = analizar_nn(nn_csv, R, det, exc, log)
    res_nn, cat_nn, noeval, ido, piso_nn = indices_nn(filas, hist, tmax)
    (res_gs, cat_gs, ngs2, filas_gs,
     cat_gan_gs, gan_gs, sin_info_gs) = analizar_gs(gs_csv, R, det, exc)
    log(f"  Periodo detectado: tomas 1 a {tmax_real}  ·  corte comparable: toma {tmax}"
        f"  ·  beneficiarios NN: {mil(len(hist))}")

    log("\n[4/4] Escritura de resultados")
    campos = list(filas[0][0].keys())
    with open(os.path.join(dst, "nn_ultima_toma.csv"), "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh); w.writerow(campos + ["marcas_calidad", "irn", "clasificacion_irn"])
        for row, m, v, c in res_nn:
            w.writerow([row[k] for k in campos] + [";".join(sorted(set(m))), v, c])
    campos_gs = list(filas_gs[0][0].keys())
    with open(os.path.join(dst, "gs_ultima_toma.csv"), "w", newline="", encoding="utf-8-sig") as fh:
        # irg y clasificacion_irg se conservan como columnas para no romper al
        # tablero, pero van vacias y con SIN INDICADOR: el IRG no se calcula
        # desde 12/2026 (ver analizar_gs). En su lugar van el IMC crudo de
        # adulto, su clase y la ganancia de peso entre tomas.
        w = csv.writer(fh)
        w.writerow(campos_gs + ["marcas_calidad", "irg", "clasificacion_irg",
                                "imc_adulto", "imc_clase", "gan_kg", "gan_kg_mes",
                                "gan_meses", "gan_tomas"])
        for row, m, imc, clase, g in res_gs:
            w.writerow([row[k] for k in campos_gs] + [";".join(sorted(set(m))), "",
                        "SIN INDICADOR", "" if imc is None else imc, clase,
                        "" if g is None else g[0], "" if g is None else g[1],
                        "" if g is None else g[2], "" if g is None else g[3]])
    with open(os.path.join(dst, "excepciones.csv"), "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["archivo", "centro_zonal", "municipio", "eas", "uds", "documento", "toma", "reglas"])
        w.writerows(exc)

    # historial compacto por toma (no solo la ultima): insumo para que el
    # tablero recalcule el IRN/IRG con el subconjunto de meses que el
    # usuario filtre, sin reimplementar las reglas de depuracion en JS --
    # "no_eval" ya trae el mismo criterio C1-C4 que usa indices_nn() arriba
    # para decidir "NO EVALUABLE", calculado sobre las marcas `m` de CADA
    # fila (no solo la ultima), asi que no hay logica duplicada.
    with open(os.path.join(dst, "nn_historial.csv"), "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["doc", "toma", "cz", "municipio", "eas", "servicio", "uds", "cod_uds",
                    "edad_meses", "est_pt", "est_te", "est_pe", "z_te", "z_pe", "z_pt",
                    "peso", "talla", "pb", "pc", "flag", "canalizado", "ftlc", "criterio",
                    "fact_cyd", "fact_vac", "marcas"])
        for row, m in filas:
            # mismas dos piezas que fact() (arriba, linea ~316-323) calcula
            # para el factor de oportunidad del IRN -- se precalculan aqui,
            # UNA VEZ por toma, para no duplicar el "NO APLICA"/umbrales en
            # JS: el tablero solo suma estas dos piezas (ver fact() para el
            # tercer termino, canalizado/ftlc, que si depende de pt y se
            # evalua en JS porque pt puede cambiar segun la toma elegida).
            c_cyd = I(row["n_cyd"])
            fact_cyd = (0 if (row["n_cyd"] or "").strip() == "NO APLICA" else
                        30 if c_cyd is None else 0 if c_cyd >= 2 else 30 if c_cyd == 1 else 60)
            va = (row["vac_aldia"] or "").strip()
            fact_vac = 0 if va in ("S", "SI") else 40 if va in ("N", "NO") else 20
            # "marcas" = las mismas reglas por fila que ya trae marcas_calidad
            # en nn_ultima_toma.csv (linea ~564), calculadas para ESTA toma en
            # vez de solo la ultima -- el tablero deriva NO EVALUABLE (C3/C4/
            # C8/H1-H5, mas el flag salvo el 1, ver antroDeToma en tpl_tail.js)
            # de este mismo string, sin reimplementar ningun umbral aparte.
            w.writerow([row["doc"], row["toma"], row["cz"], row["municipio"], row["eas"],
                        row["servicio"], row["uds"], row["cod_uds"], row["edad_meses"],
                        row["est_pt"], row["est_te"], row["est_pe"], row["z_te"], row["z_pe"],
                        row["z_pt"], row["peso"], row["talla"], row["pb"], row["pc"],
                        row["flag"], row["canalizado"], row["ftlc"], row["criterio"],
                        fact_cyd, fact_vac, ";".join(sorted(set(m)))])
    with open(os.path.join(dst, "gs_historial.csv"), "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        # est_gest, imc_gest, controles y sem_gest se conservan vacias para no
        # romper al tablero; imc_adulto es la columna que si trae dato.
        w.writerow(["doc", "toma", "cz", "municipio", "eas", "uds", "edad_anios", "est_gest",
                    "peso", "talla", "imc_gest", "controles", "sem_gest", "imc_adulto",
                    "estado", "marcas"])
        for row, m, imc in filas_gs:
            w.writerow([row["doc"], row["toma"], row["cz"], row["municipio"], row["eas"],
                        row["uds"], row["edad_anios"], row["est_gest"], row["peso"], row["talla"],
                        row["imc_gest"], row["controles"], row["sem_gest"],
                        "" if imc is None else imc, row["estado"],
                        ";".join(sorted(set(m)))])

    filas_ido = []
    for eas, e in ido.items():
        if e["n"] < 300: continue
        cob = 100.0*(1 - e["reciente"]/e["n"]); seg = 100.0*e["una_toma"]/e["n"]
        cum = 100.0*e["no_cumple"]/e["n"]; cal = 100.0*e["marcas"]/e["n"]
        cli = 100.0*e["sin_canalizar"]/e["aguda"] if e["aguda"] else 0.0
        filas_ido.append((round(cob*.30+seg*.20+cum*.20+cal*.15+cli*.15, 1), e["n"],
                          cob, seg, cum, cal, cli, eas))
    filas_ido.sort(reverse=True)
    with open(os.path.join(dst, "indice_operadores.csv"), "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["eas", "beneficiarios", "ido", "cobertura", "una_toma", "no_cumple",
                    "marcas", "sin_canalizar"])
        for v, k, a, b, c, d, e_, eas in filas_ido:
            w.writerow([eas, k, v, round(a, 1), round(b, 1), round(c, 1), round(d, 1), round(e_, 1)])

    dic = os.path.join(dst, "diccionario_datos.csv")
    if os.path.exists(dic): os.remove(dic)
    diccionario(nn_csv, ALIAS_NN, "NN", dic)
    diccionario(gs_csv, ALIAS_GS, "GS", dic)

    # --------------------------- reglas.csv ---------------------------------
    # El tablero necesita las reglas con su codigo y su descripcion COMPLETOS.
    # Antes las sacaba del panel de texto por posiciones fijas de caracter, y
    # con ello: (a) los codigos de tres caracteres (C10, C11, C12) se leian
    # como "C1", colapsando cuatro reglas en una, y (b) la descripcion venia
    # ya truncada. Se escribe aqui, legible por maquina, y es la fuente
    # autorizada para la pestana de Calidad del dato.
    with open(os.path.join(dst, "reglas.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["cod", "ambito", "descripcion", "accion", "origen",
                    "marcados", "base", "pct"])
        for cod, amb, desc, acc, origen in REGLAS:
            v = R[cod]
            base_ = len(hist) if cod in ("F2", "G1") else (ngs if amb == "GS" else nnn)
            w.writerow([cod, amb, desc, acc, origen, v, base_,
                        round(100.0 * v / base_, 4) if base_ else 0])

    # ------------------------------- panel ----------------------------------
    p = os.path.join(dst, "PANEL depuracion y calidad.txt")
    with open(p, "w", encoding="utf-8") as fh:
        def W(*a): fh.write(" ".join(str(x) for x in a) + "\n")
        W("=" * 104)
        W(f"PANEL DE DEPURACION Y CALIDAD   ·   {datetime.datetime.now():%d/%m/%Y %H:%M}")
        W(f"NN {mil(nnn)} filas de toma  ·  GS {mil(ngs)}  ·  periodo: tomas 1 a {tmax_real}"  + (f"  ·  corte comparable: toma {tmax}" if tmax < tmax_real else ""))
        W("=" * 104)
        # la descripcion mas larga llega a 87 caracteres: con 53 salian
        # cortadas a mitad de palabra. Esta tabla la lee una persona; la
        # que lee el tablero es reglas.csv, que se escribe mas abajo.
        W(f"{'REGLA':<6}{'':<4}{'DESCRIPCION':<90}{'MARCADOS':>10}{'%':>8}  ACCION")
        W("-" * 128)
        for cod, amb, desc, acc, origen in REGLAS:
            v = R[cod]
            base_ = len(hist) if cod in ("F2", "G1") else (ngs if amb == "GS" else nnn)
            pct = 100.0*v/base_ if base_ else 0
            sev = "!!" if pct > 5 else ("!" if v else "  ")
            W(f"{cod:<6}{amb:<4}{desc[:89]:<90}{mil(v):>10}{pct:>7.2f}% {sev} {acc}  [{origen}]")
        W("-" * 104)
        W(f"Filas con al menos una marca: {mil(len(exc))}")
        for r in ("B1", "B2", "B3", "B4", "C1", "C2", "D1"):
            if det[r]:
                W(f"\nDETALLE {r}")
                for v, c in det[r].most_common(8):
                    W(f"   {str(v)[:66]:<68}{mil(c):>8}")
        W("")
        W("=" * 104); W("SOBRE QUE POBLACION SE ESTA CALCULANDO"); W("=" * 104)
        W("  El tablero solo cuenta a quien tiene estado = VINCULADO. Este archivo, en")
        W("  cambio, evalua las reglas sobre TODAS las filas. La diferencia importa:")
        for et, rr in (("ninas y ninos", res_nn), ("gestantes", res_gs)):
            ev = Counter((f[0]["estado"] or "(sin dato)").strip() for f in rr)
            tt = max(sum(ev.values()), 1)
            W(f"    {et}:")
            for k, v in ev.most_common(4):
                W(f"      {k:<16}{mil(v):>9}{100.0*v/tt:>8.2f}%")
        W("  Un beneficiario DESVINCULADO fue atendido y medido en el periodo; salio del")
        W("  programa despues. No es un error del dato: es otra poblacion.")
        W("")
        W("=" * 104); W("INDICE DE RIESGO NUTRICIONAL - NINAS Y NINOS (IRN)"); W("=" * 104)
        W("")
        W("  El puntaje ordena por prioridad; la CLASE la fija el piso clinico cuando la")
        W("  norma no admite ambiguedad. El piso solo sube la clase, nunca la baja.")
        W("     aguda severa            -> CRITICO")
        W("     aguda moderada          -> CRITICO si no esta canalizada, si no ALTO RIESGO")
        W("     retraso en talla        -> ALTO RIESGO   (CRITICO si Z < -3)")
        W("     desnutricion global     -> ALTO RIESGO   (CRITICO si Z < -3)")
        W("     obesidad                -> ALTO RIESGO")
        if piso_nn:
            W("")
            W("  Casos que subieron de clase por el piso clinico:")
            for (de, a), n in sorted(piso_nn.items(), key=lambda x: -x[1]):
                W("     %-12s -> %-12s %7d" % (de, a, n))
            W("     %-12s    %-12s %7d" % ("TOTAL", "", sum(piso_nn.values())))
        t = sum(cat_nn.values())
        for k in ("ADECUADO", "PREVENTIVO", "ALTO RIESGO", "CRITICO"):
            W(f"  {k:<14}{mil(cat_nn[k]):>9}{100.0*cat_nn[k]/t:>8.2f}%   " + "#"*int(100.0*cat_nn[k]/t/2))
        W(f"  {'NO EVALUABLE':<14}{mil(noeval):>9}{100.0*noeval/(t+noeval):>8.2f}%   (excluidos por implausibilidad)")
        W("")
        W("=" * 104); W("GESTANTES"); W("=" * 104)
        W("  El INDICE DE RIESGO GESTACIONAL (IRG) NO SE CALCULA en este corte.")
        W("  Sus tres componentes se quedaron sin fuente en el reporte de 12/2026:")
        W("    - antropometrico: el sistema ya no entrega 'Est.nutr. gestante' ni")
        W("      'Semanas de gestacion', y sin edad gestacional no hay Atalah;")
        W("    - tendencia: se calculaba sobre ese mismo estado nutricional;")
        W("    - controles: 'Controles Crecimiento Desarrollo' llega como -1 siempre.")
        W("  Las reglas B4, C9, D5, H6, H8 y H9 quedaron desactivadas por lo mismo.")
        W("")
        W("  IMC CRUDO DE LA GESTANTE (cortes de adulto de la OMS)")
        W("  OJO: NO es Atalah y NO es un diagnostico nutricional. Atalah clasifica el")
        W("  IMC contra la edad gestacional, que ya no llega. Un IMC alto en la semana")
        W("  38 no significa lo mismo que en la semana 10. Sirve para priorizar visitas.")
        t2 = max(sum(cat_gs.values()), 1)
        for k in CAT_IMC_ADULTO + ["SIN DATO"]:
            W(f"  {k:<14}{mil(cat_gs[k]):>9}{100.0*cat_gs[k]/t2:>8.2f}%   " + "#"*int(100.0*cat_gs[k]/t2/2))
        W("")
        W(f"  GANANCIA DE PESO ENTRE LA PRIMERA Y LA ULTIMA TOMA  (umbral {GAN_MIN:+.0f} a {GAN_MAX:+.0f} kg/mes)")
        t3 = max(sum(cat_gan_gs.values()), 1)
        for k in ("PIERDE PESO", "GANA MENOS DE 1 KG/MES", "GANA 1 A 2 KG/MES",
                  "GANA MAS DE 2 KG/MES", "SIN SEGUNDA TOMA"):
            W(f"  {k:<24}{mil(cat_gan_gs[k]):>9}{100.0*cat_gan_gs[k]/t3:>8.2f}%   " + "#"*int(100.0*cat_gan_gs[k]/t3/2))
        if gan_gs:
            tasas = sorted(g[1] for g in gan_gs.values())
            W(f"  tasa mensual: p25 {tasas[len(tasas)//4]:+.2f}  mediana "
              f"{tasas[len(tasas)//2]:+.2f}  p75 {tasas[3*len(tasas)//4]:+.2f} kg/mes")
        W("")
        tb = sin_info_gs.get("tipo_benef", Counter())
        if tb:
            W("  QUIEN ESTA EN EL REPORTE")
            for k, v in tb.most_common(4):
                W(f"    {str(k)[:40]:<42}{mil(v):>9}{100.0*v/max(ngs2,1):>8.2f}%")
            if len(tb) == 1 and "GESTANTE" in str(tb.most_common(1)[0][0]).upper():
                W("    No hay lactantes en el corte: la mitad del modulo que las median")
                W("    (est_lact, imc_lact) no tiene poblacion, no solo le falta la columna.")
            W("")
        W("  CAMPOS QUE EL REPORTE ENTREGA SIN DATO UTILIZABLE")
        W("  (un solo valor en todas las filas, o vacio: no sirven para analizar)")
        for c, cu in sorted(sin_info_gs.items()):
            if c == "tipo_benef":
                continue                      # ese no es un defecto, es la poblacion
            top, cuantos = cu.most_common(1)[0]
            pct = 100.0 * cuantos / max(ngs2, 1)
            if len(cu) <= 2 and pct >= 95.0:
                W(f"    {c:<14} {pct:5.1f}% con el valor  {str(top)[:34]!r}")
        W("")
        W("=" * 104); W("INDICE DE DESEMPENO DEL OPERADOR (IDO)   0 = mejor, 100 = peor"); W("=" * 104)
        W(f"  {'IDO':>6}{'n':>8}{'Cobert':>8}{'1 toma':>8}{'NoCumpl':>9}{'Marcas':>8}{'SinCanal':>10}  ENTIDAD")
        for v, k, a, b, c, d, e_, eas in filas_ido[:12]:
            W(f"  {v:>6.1f}{mil(k):>8}{a:>7.1f}%{b:>7.1f}%{c:>8.1f}%{d:>7.1f}%{e_:>9.1f}%  {eas[:46]}")
        W("  ...")
        for v, k, a, b, c, d, e_, eas in filas_ido[-5:]:
            W(f"  {v:>6.1f}{mil(k):>8}{a:>7.1f}%{b:>7.1f}%{c:>8.1f}%{d:>7.1f}%{e_:>9.1f}%  {eas[:46]}")

    log("\n  nn_completo.csv · gs_completo.csv")
    log("  nn_ultima_toma.csv · gs_ultima_toma.csv")
    log("  excepciones.csv · indice_operadores.csv · diccionario_datos.csv")
    log("  PANEL depuracion y calidad.txt")
    log("\nLISTO.")
    man.close()


if __name__ == "__main__":
    main()
