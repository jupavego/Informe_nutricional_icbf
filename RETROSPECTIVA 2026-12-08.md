# Retrospectiva del tablero nutricional · corte 08-12-2026

Revisión del corte nuevo (`08-112-2026 REP SEG NUTRICIONAL\REPORTES`) contra la
capa que hoy tiene `REPS`, más la evaluación de las fuentes externas propuestas.
Todas las cifras de este documento se midieron sobre los archivos descargados
hoy, no son estimaciones.

---

## 1. Lo que cambió en la fuente · bloqueante

**El reporte de gestantes cambió de esquema y perdió lo que medía.**

| | corte ago-2026 (el que conoce el ETL) | corte dic-2026 |
|---|---|---|
| Columnas GS | 44 | **88** |
| Filas GS | 16.487 | 26.846 |
| Columnas NN | 71 | 71 *(sin cambio)* |
| Filas NN | 194.640 | **351.440** |

El ETL se detiene solo: `extraer()` compara el número de columnas contra
`ALIAS_GS` y hace `sys.exit(2)`. Ese control funcionó como debía.

Lo grave no es el conteo, es el contenido. El reporte nuevo trae el **esquema
general "por toma"** aplicado a gestantes, no el esquema gestacional. Lo que
desapareció:

`Semanas de gestación` · `IMC gestante` · `Est.nutr. gestante` ·
`¿El embarazo es múltiple?` · `El embarazo es de alto Riesgo?` ·
`Est.nutr. lactante` · `IMC lactante` · `Tipo de Complemento Alimentario`

En su lugar llegan las columnas de antropometría infantil, **vacías para esta
población**, como corresponde:

- `Estado IMC` = `_` en el **100 %** de las 26.846 filas.
- `ZScore IMC` distinto de cero en **0,08 %** (22 filas).
- `Grupo edad` = `Grupo3` en el 100 %; edades de 12,2 a 59,2 años (mediana 24,9).

**Consecuencia exacta sobre el tablero:** sin esos campos no se puede construir
la pestaña **Gestantes**, ni el **IRG**, ni las reglas **B4, C9, D5, H6, H7, H8**.
Lo único que sobrevive es que `Peso` y `Talla` vienen al 100 %: se puede
recalcular el IMC crudo, pero **sin semanas de gestación no hay clasificación
Atalah**, que es la que convierte un IMC en un estado nutricional gestacional.

**Decisión tomada (08-12-2026): esto es lo único que el sistema entrega.** No se
espera recuperar el esquema gestacional, así que el tablero se adapta a lo que
hay. Qué implica, en concreto:

1. Reescribir `ALIAS_GS` a las 88 columnas nuevas, y de paso pasar `ALIAS_GS` y
   `ALIAS_NN` de *posición* a *nombre de encabezado*. Hoy el ETL depende de que
   el sistema entregue las columnas en el mismo orden; con mapeo por nombre, el
   próximo cambio degrada un indicador en vez de detener la corrida.
2. **Retirar** del tablero, no esconder: `IMC gestante`, `Est.nutr. gestante`,
   embarazo múltiple, alto riesgo y todo lo de lactantes. Las reglas B4, C9,
   D5, H6, H8 quedan sin insumo y deben aparecer en Calidad del dato como
   "sin dato en la fuente desde el corte 12-2026", que es información de
   supervisión, no un hueco.
3. **Sustituir la clasificación por IMC adulto OMS** (<18,5 bajo peso /
   18,5–24,9 adecuado / 25–29,9 sobrepeso / ≥30 obesidad), calculado desde
   peso y talla, que vienen al 100 %. Declararlo en el encabezado de la
   pestaña: *no es la clasificación gestacional de Atalah, porque la fuente ya
   no entrega semanas de gestación*. Nunca presentarlo como equivalente ni
   compararlo con las series anteriores.
4. **Recomponer el IRG** sin el componente gestacional: queda antropometría
   (IMC adulto), oportunidad (número de controles y rezago) y factores
   asociados (régimen, EPS, carné de vacunación), que sí están. Mientras no se
   recomponga, el IRG no debe publicarse: un índice al que le falta su
   componente clínico principal no se puede comparar contra el del corte
   anterior.
5. **Ganancia de peso entre controles** como indicador de reemplazo parcial.
   Sin semanas de gestación no se puede contrastar contra la curva recomendada,
   pero sí se puede medir los kilos ganados entre el primer y el último control
   de cada gestante y marcar la pérdida de peso, que es señal clínica por sí
   sola. Es un indicador degradado, y hay que rotularlo así.

### 1.b Lo que el GS nuevo sí trae · medido, no supuesto

El esquema nuevo no es solo pérdida. Trae 40 campos que el reporte de 44
columnas no tenía, y conviene saber cuáles están realmente llenos antes de
construir nada sobre ellos. Llenado medido sobre las 26.846 filas (se cuentan
como vacío `''`, `_`, `0` y `-1`):

| campo nuevo | llenado | sirve para |
|---|---|---|
| Grupo étnico | 100 % | estratificar: afro, comunidad negra, indígena, no se autorreconoce |
| Presenta Discapacidad | 100 % | estratificar |
| Régimen de seguridad social | 100 % | estratificar (subsidiado / contributivo / no afiliado) |
| Carné de vacunación | 99,99 % | factor asociado del IRG |
| EPS | 99,08 % | ruta de canalización por asegurador |
| Zona (cabecera / resto) | 99,98 % | brecha urbano-rural |
| Peso y talla | 100 % | IMC adulto |
| Puntaje Sisbén | 13,47 % | solo como marca en listado nominal, no para prevalencias |
| Desplazado | 20,15 % | ídem |
| Familiar víctima del conflicto | 9,43 % | ídem |
| Territorio / resguardo / pueblo indígena / consejo comunitario | 0,7 – 1,8 % | condicional: solo aplica a la subpoblación étnica |
| Latitud y longitud | 1,19 % | inservible, y además en grados-minutos-segundos como texto, con al menos un registro con hemisferio `E` (imposible en Antioquia) |
| Controles Crecimiento y Desarrollo | **0 %** (todo `-1`) | muerto: el IRG perdió este factor |
| Peso y talla al nacer | **0 %** | muerto |
| Medición perímetro braquial | **0 %** | muerto |
| Hijo de mujer gestante atendida en la modalidad | **0 %** | muerto |

**La ganancia real es la estratificación por determinantes sociales**: etnia,
régimen, zona, EPS y discapacidad, los cinco por encima del 99 %, que el
reporte viejo no traía. Para una población donde la desigualdad explica buena
parte del riesgo, eso es más valioso que el campo que se perdió en varios
cortes del análisis.

**Dos trampas del esquema nuevo que hay que codificar:**

- `Numero Toma Beneficiario Frente A La Atencion` **ya no es el número de
  toma**: trae un identificador de ocho dígitos (el mismo `Id Atencion`). El
  conteo de controles por gestante hay que derivarlo contando filas por
  documento y fecha de valoración, no leyendo esa columna.
- `Fecha Medición Perimetro Braquial` llega como `1900-01-01`, el cero de
  Excel. Cualquier lectura de fechas tiene que tratarlo como vacío o va a
  contaminar los rangos.

**CZ LA FLORESTA** es nuevo en el portal: hay que agregarlo a `CZ_ESPERADOS`
(hoy tiene 17). En este corte llega con 0 registros en NN y 2 filas vacías en
GS, así que la regla A1 no debe leerlo como descarga incompleta.

---

## 2. Lo que el corte nuevo habilita · la oportunidad

Al bajar con "Todas las tomas = Sí" quedó **el año completo**, no un corte:

| mes 2026 | 01 | 02 | 03 | 04 | 05 | 06 | 07 | 08 | 09 | 10 | 11 | 12 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| tomas NN | 74 | **66.118** | 22.120 | 12.079 | **73.375** | 13.144 | 8.656 | **60.996** | 29.655 | 10.003 | **53.730** | 1.490 |

Los **cuatro ciclos masivos son febrero, mayo, agosto y noviembre**. El `LEEME`
solo había alcanzado a ver dos (febrero y mayo) y por eso advierte "comparar
ciclo contra ciclo, no mes contra mes". Ahora el patrón trimestral está completo.

- **351.440 tomas** de **110.225 niños y niñas** (antes 194.640 de 97.496).
- **3,19 tomas por niño** en promedio; **40.838 niños con 4 tomas**, es decir
  los cuatro ciclos completos, y 31.624 con 3.

Eso cambia la naturaleza de lo que el tablero puede decir. Hoy responde *cómo
está* la población en un corte. Con cuatro ciclos del mismo niño puede responder
**cómo va**: quién entró y quién salió de desnutrición aguda entre ciclo y ciclo,
a qué velocidad gana peso y talla un niño en recuperación, y qué unidades de
servicio revierten casos y cuáles los acumulan. Para datos que, como dices,
inciden sobre el desarrollo biológico del beneficiario, la trayectoria dice más
que la foto: un niño en "riesgo de desnutrición aguda" que viene bajando es un
caso distinto de uno que viene subiendo, y hoy el tablero los pinta iguales.

**Dos cosas que hay que atender antes de graficar nada de eso:**

- **El 63 % de las filas son `DESVINCULADO`** (221.265 de 351.440), contra el
  8,3 % que registra el `LEEME`. No es un deterioro del dato: es que ahora el
  archivo trae todo el año, y los que se desvincularon en marzo siguen ahí con
  sus tomas. La advertencia #1 del `LEEME` (filtrar por `VINCULADO` antes de
  calcular prevalencias) pasa de recomendación a condición de validez.
- **Cola implausible en el conteo de tomas:** hay documentos con 20, 30 y hasta
  **41 tomas** en un año. Con 4 ciclos anuales eso no es posible. Las reglas F1
  y F2 (documento repetido, mismo documento en varias UDS) van a marcar mucho
  más volumen que en agosto y hay que mirarlas antes de contar niños únicos.

Para referencia, el reparto de `Estado Peso/Talla` sobre **todas** las 351.440
filas (incluye desvinculados, por eso no es comparable con las prevalencias
publicadas del corte de agosto):

| estado | filas | % |
|---|---|---|
| Peso adecuado para la talla | 226.059 | 64,32 % |
| Riesgo de sobrepeso | 59.212 | 16,85 % |
| Riesgo de desnutrición aguda | 25.112 | 7,15 % |
| *(en blanco)* | 16.373 | 4,66 % |
| Sobrepeso | 16.339 | 4,65 % |
| Obesidad | 5.901 | 1,68 % |
| Desnutrición aguda moderada | 1.903 | 0,54 % |
| Desnutrición aguda severa | 320 | 0,09 % |

Las 16.373 filas sin clasificación (4,66 %) son material directo para la
pestaña Calidad del dato: hoy la regla E1 mide "sin puntaje Z", no "sin estado".

---

## 3. Las fuentes externas propuestas · qué adoptar y qué no

El criterio para aceptar o descartar es uno: **el tablero es un solo archivo
HTML que se abre con doble clic y funciona sin internet** (salvo las teselas del
mapa). Eso no es un detalle técnico, es la razón por la que se usa en los
centros zonales. Todo lo que exija React, Vue, Tailwind o un paso de build
rompe esa propiedad y queda descartado por eso, no por calidad.

### Lo que sí, y primero: OMS Anthro y UNICEF igrowup

Es la fuente más valiosa de la lista y la que mejor responde a tu objetivo.

Hoy el tablero **audita** los puntajes Z que entrega el portal: las reglas C1 y
C2 los contrastan contra los límites OMS y el flag, y D1 verifica que la
clasificación corresponda al Z. Pero no los calcula. Con las tablas LMS de los
Patrones de Crecimiento OMS 2006 el ETL puede **recalcularlos** desde peso,
talla, edad y sexo, y entonces el tablero deja de ser auditor del número ajeno
y pasa a ser calculadora independiente. En ese momento D1 cambia de naturaleza:
ya no es "la clasificación no corresponde al Z que me dieron" sino "el Z que me
dieron no corresponde a la medida que me dieron", que es un hallazgo mucho más
fuerte frente a un operador.

**Qué hay exactamente en esos dos repositorios** (verificado el 08-12-2026,
no supuesto):

- `WorldHealthOrganization/anthro` es un paquete de **R**, licencia GPL-3.0.
  Expone `anthro_zscores()` —ocho indicadores: peso/edad, talla/edad,
  peso/talla, IMC/edad, perímetro cefálico, perímetro braquial y los dos
  pliegues— y `anthro_prevalence()`, que devuelve prevalencias con error
  estándar e intervalos de confianza, con soporte de diseño muestral complejo.
  Sus tablas de referencia viven en `data-raw/growthstandards`.
- `unicef-drp/igrowup_update` son macros de **Stata**, licencia
  CC BY-NC-SA 3.0 IGO (uso no comercial; el nuestro es institucional, pero hay
  que dejarlo citado). Lo valioso para nosotros son las **tablas de referencia,
  que están en la raíz del repositorio como nueve archivos `.dta`**:
  `weianthro`, `lenanthro`, `wflanthro`, `wfhanthro`, `bmianthro`, `hcanthro`,
  `acanthro`, `tsanthro`, `ssanthro`.
- **Ese es el camino práctico para nosotros:** el ETL es Python, y
  `pandas.read_stata()` lee esos `.dta` directamente. No hace falta instalar R
  ni Stata, ni traducir código con licencia GPL: se leen las tablas de la OMS,
  que es el dato normativo, y el cálculo del puntaje Z desde LMS son tres
  líneas. Sus macros piden peso en **kilogramos**, talla en **centímetros**,
  edad en meses o días y sexo como **1 = hombre, 2 = mujer**: las mismas
  unidades en que llega nuestro reporte.
- Ambos cubren **solo 0–59 meses**. Ninguno de los dos incluye la referencia
  OMS 2007 de 5–19 años, y ninguno sirve para gestantes. Esto confirma por
  escrito la precisión que ya traía tu nota.

**Una corrección a lo que escribí antes**, después de revisar los repositorios:
la batería de calidad **no viene en el paquete de R**. El paquete entrega los
puntajes Z y sus columnas de *flag* (`flen`, `fwei`, `fwfl`, `fbmi`…), pero no
documenta ni los umbrales de los flags ni los diagnósticos de calidad. Esos
viven en el **WHO Anthro Survey Analyser**, que produce un "data quality
assessment report" aparte. Es decir: la batería hay que **implementarla**
nosotros, no importarla. Sigue valiendo la pena, porque son métricas
estandarizadas y públicas, pero es trabajo propio y conviene presupuestarlo
como tal:

- desviación estándar de los puntajes Z (se espera ≈ 1,0; por encima de 1,2
  indica medición ruidosa, por debajo de 0,8 indica dato aplanado o inventado),
- asimetría y curtosis de la distribución de Z,
- índice de preferencia de dígito — **esto el tablero ya lo tiene**, en Anatomía
  del dato; se trata de ponerle el umbral estándar,
- *age heaping* (apilamiento en edades redondas),
- porcentaje de registros marcados por flag.

Son cinco indicadores por centro zonal y por operador que hoy no existen y que
convierten el IDO en algo defendible ante un contratista, porque dejan de ser
criterio propio y pasan a ser estándar internacional.

**La precisión de tu nota es correcta y hay que dejarla escrita en el código:**
igrowup cubre 0–59 meses, que es exactamente la población del reporte NN; la
referencia 5–19 años (OMS 2007) **no aplica** y no debe mezclarse; y para
gestantes no sirve ninguna de las dos, va Atalah. El tablero ya tiene esa
frontera bien puesta con las reglas H1 (Grupo 3) y H2 (edad > 59 meses).

### Lo que sí, pero acotado: ECharts

De los tres de visualización es el único viable: **Recharts y Nivo son
componentes de React**, y el tablero no tiene React ni build. ECharts es
JavaScript plano y se puede embeber en el archivo.

Aun así no lo usaría para rehacer lo que ya existe. El `LEEME` documenta 15
tipos de gráfico elegidos uno por uno con su justificación (el mosaico
proporcional contra la barra al 100 %, el gráfico de puntos para categorías
diminutas, la intensidad por columna en el mapa de calor). Sustituir eso por
una librería genérica sería cambiar criterio propio por defaults ajenos, y el
archivo ya pesa 21 MB.

Lo traería **solo para lo que hoy no se puede dibujar**, que es justo lo que
habilita el punto 2:

- **Sankey** de transición entre ciclos (feb → may → ago → nov), para ver el
  flujo de niños entre estados nutricionales. Hoy existe el gráfico de tornado,
  que enfrenta dos sentidos de un tránsito, pero no la cascada completa.
- **Calendar heatmap** de la fecha de valoración, que haría evidente de un
  golpe el patrón trimestral y el rezago de cada operador.
- **Coordenadas paralelas** para ver, en un solo gráfico, un niño como línea a
  través de peso, talla, Z y número de controles.

Embebido en el archivo, nunca por CDN: el tablero tiene que seguir abriendo sin
internet.

### Lo que no: las cinco colecciones de skills de UI/UX

Esta sesión **ya tiene instaladas** skills equivalentes a lo que ofrecen esas
cinco colecciones: `dataviz` (selección de forma, paletas, accesibilidad),
`frontend-design`, `ui-review` / `ui-polish`, `design:accessibility-review`,
`design:design-critique`, `ux-ui-audit` y el juego de `vectorlab-ux-skills`
(espaciado, tipografía, color, estados vacíos, movimiento). Instalar
`ui-ux-pro-max`, SvaraNova, Better Web UI, ind4x y Dashboard Design encima
duplicaría instrucciones sobre el mismo tema, que es exactamente lo que
advierte tu propia nota al final de esa sección.

Lo aprovechable de esa lista no es instalarla, es **usar lo que ya está** en una
pasada concreta sobre el tablero:

- `ui-review` + `accessibility-review` sobre las 13 pestañas: contraste de la
  paleta, anillo de foco, tamaño de los controles táctiles, y lectura con el
  tablero en una pantalla de 1366×768, que es la que de hecho se usa.
- De Dashboard Design, lo único que no está cubierto: **estados vacíos**. Con
  los filtros cruzados encadenados (centro zonal → municipio → contratista) es
  fácil llegar a una combinación sin registros, y hay que ver qué dice el
  tablero en ese caso en cada uno de los 15 gráficos.

---

## 4. Lo que ya tenemos en casa y hay que trasplantar

Esto es lo que más rápido sube el nivel del tablero, y no viene de ningún
repositorio externo: está en el proyecto de **Alerta Pre-Matrícula**, escrito
por nosotros, probado y corriendo. `REPS` no lo tiene.

| ya existe allá | qué haría en nutrición | esfuerzo |
|---|---|---|
| `PowerBI/panel_tablero.py` | `REPS` se regenera hoy con **5 comandos en orden** desde la terminal (`procesar_reportes` → `generar_mapa` → `generar_coordenadas_uds` → `generar_tablero` → `empaquetar`). El mismo panel, con los botones de descarga que ya le pusimos, lo deja en un clic y con registro a la vista. Es lo que convierte el tablero en algo que otra persona puede regenerar sin instrucciones. | medio |
| `PowerBI/generar_infografia.py` + `scripts/captura.js` | Una **infografía de una página** del corte nutricional, en HTML y en PNG a 2x (Chrome sin ventana). El tablero de 21 MB no se manda por WhatsApp ni se pega en un correo; la infografía sí. Hoy no existe nada equivalente en nutrición. | medio |
| `PowerBI/generar_por_centro_zonal.py` | Un **Excel por centro zonal** con su resumen y su listado nominal. La Ruta crítica del tablero ya tiene el listado filtrable, pero el equipo zonal necesita *su* archivo, no un filtro que alguien más tiene que aplicar. Son 17 entregables en una corrida. | bajo |
| `scripts/consultar-documentos.js` | **Pantallazo de soporte** en Cuéntame por documento, en carpeta por fecha. Para los casos críticos del IRN es la evidencia que hoy se arma a mano. | bajo (ya está escrito) |
| `PowerBI/credenciales_rub.py` + el flujo de 2FA | Credenciales cifradas con DPAPI y código de verificación pedido por ventana. Si el panel de nutrición va a descargar, esto entra con él. | ninguno |
| `convertir_xlsb.ps1` / `reducir_excel.py` | Comprimir los entregables para compartir, vaciando columnas sensibles. Aplicable tal cual a los CSV grandes de nutrición. | bajo |

En la otra dirección, lo que `REPS` tiene y el panel de pre-matrícula no:
las **pruebas de humo** (`codigo/pruebas_humo/`). Verifican que el IRN que
calcula el navegador reproduzca exacto el que calculó Python, y que combinar
filtros no pierda ni duplique beneficiarios. Es la pieza de ingeniería más
sólida de los dos proyectos y debería correr también sobre el tablero de
pre-matrícula.

## 5. Orden de trabajo propuesto

**Primero, para poder correr el ETL otra vez** (bloqueantes):

1. ~~**`ALIAS_GS` a 88 columnas y lectura por nombre de encabezado** (NN y GS).~~ **HECHO 2026-12-08** — ver §7.
2. ~~**`CZ LA FLORESTA` en `CZ_ESPERADOS`**~~ **RESUELTO 2026-12-08: se omite** — ver §9.a.
3. ~~**Módulo de gestantes recompuesto**~~ **HECHO 2026-12-08** — ver §9.b.
4. ~~**Filtro de vinculación explícito y visible**~~ **HECHO 2026-12-08** — ver §9.c.

**Después, el salto analítico** (en este orden):

5. **Vista de trayectorias por ciclo** (feb/may/ago/nov) con matriz de
   transición entre estados nutricionales. Es el mayor salto disponible y ya
   está el dato: `nn_historial.csv` existe. Antes hay que limpiar la cola de
   documentos con más de 4 tomas al año (reglas F1 y F2).
6. **Estratificación por determinantes sociales** en gestantes, con los cinco
   campos nuevos que están al 99 % o más (etnia, régimen, zona, EPS,
   discapacidad). Es lo que compensa, en parte, lo que se perdió.
7. **Recálculo de puntajes Z con las tablas `.dta` de la OMS** leídas desde
   Python, y batería de calidad implementada (SD de los Z, asimetría, dígito
   —ya existe—, *age heaping*, % con flag) por centro zonal y por operador.
8. **Cruce con las fuentes del panel de pre-matrícula**, que ahora se bajan
   automáticas: cupos de UDS (la cobertura por cupo ya existe), coordenadas, y
   sobre todo **niño pre-matriculado sin ninguna toma nutricional en el año**,
   que es un hallazgo que ninguna de las dos bases da por separado.

**En paralelo, los trasplantes de la sección 4**, que no dependen del ETL:
panel de un clic, infografía con PNG, y el Excel por centro zonal.

## 6. Dos restricciones que no hay que perder

- **El tablero prioriza, no diagnostica.** El IRN está diseñado para ordenar
  atención, y el piso clínico existe justamente para que ninguna fórmula
  entierre una desnutrición aguda severa detrás de un puntaje. Ninguna vista
  nueva debería presentar un caso individual como diagnóstico, ni derivar uno
  de una correlación.
- **PII.** El entregable embebe unos 82.000 números de documento porque hacen
  falta para ubicar el caso en el sistema. Cualquier vista nueva que sume
  campos identificables (las 88 columnas de GS traen ahora latitud y longitud
  del beneficiario, Sisbén, desplazamiento y víctima del conflicto) tiene que
  pasar por la misma regla del `README`: hacia afuera se comparte el agregado,
  nunca el registro.

## 7. Bloqueante 1, resuelto (2026-12-08)

`codigo/procesar_reportes.py` ya no lee los reportes por posición de columna.

**Qué cambió.** `ALIAS_NN` y `ALIAS_GS` se reemplazaron por `CAMPOS_NN` (71
pares) y `CAMPOS_GS` (88 pares + 14 sin fuente), cada uno `(alias interno,
encabezado exacto del sistema)`. Los encabezados **no se escribieron a mano**:
se generaron leyendo la primera fila de `Ninos_CZ_ABURRA_NORTE.xlsx` y
`Gestantes_CZ_ABURRA_NORTE.xlsx` del corte de diciembre, porque tres de los
encabezados de NN son frases largas casi idénticas entre sí y una coma de
diferencia habría desplazado todo el resto del reporte en silencio.
`ALIAS_NN`/`ALIAS_GS` siguen existiendo, derivados de esas listas, así que el
resto del programa y el tablero no se tocaron.

**Cómo empareja ahora.** `clave()` normaliza cada encabezado (sin tildes, sin
saltos de línea, minúscula, espacios colapsados) y `mapear()` construye
alias → número de columna por nombre. Una columna nueva, movida o renombrada
en mayúsculas ya no corre el resto de los campos.

**Qué detiene la corrida y qué no.** Solo faltar un campo crítico
(`CRITICOS_NN` = cz, doc, f_valoracion, peso, talla, toma; `CRITICOS_GS` lo
mismo sin toma) hace `sys.exit(2)`. Todo lo demás se escribe vacío y queda
anotado una vez por estructura en el registro de la corrida, con dos líneas:
los alias sin fuente en el reporte y las columnas del reporte sin alias. Esa
segunda línea es la alarma temprana de la próxima vez que el sistema agregue
campos: con el corte actual no aparece, los 71 y los 88 encabezados
emparejaron todos.

**Dos campos repuestos por derivación** (`derivar_gs`), porque el análisis los
necesita y el reporte nuevo ya no los trae:

- `toma` ← mes de `f_valoracion`. Se validó en NN, donde las dos columnas
  existen: el mes coincide con `Toma Mensual` en el 100 % de las filas. En la
  prueba sobre CZ SUR ORIENTE (480 filas de gestantes): 0 discrepancias.
  Con esto vuelven a funcionar las reglas F1, F2, G1 y la selección de
  última toma, que sin `toma` quedaban sin llave.
- `edad_anios` ← `Edad en Meses` entre 12. Llega lleno en el 100 % de las
  filas. Con esto vuelve a funcionar la regla H7.

**Dos conjuntos ampliados.** `TEXTO` suma `nit_eas` y `cod_captura` (son
códigos, conservan ceros a la izquierda). `PII` suma `doc`, `f_nacimiento`,
`latitud`, `longitud` y `sisben`: el reporte nuevo trae **coordenadas de la
vivienda del beneficiario** y puntaje Sisben, que es el dato más identificable
que ha entrado al proyecto. El diccionario de datos ahora los marca.

**Prueba.** Sobre CZ SUR ORIENTE: NN 10.250 filas × 71 campos, GS 480 filas
× 102 campos, todos los críticos al 100 % de llenado, y `analizar_gs()` corre
sin excepción. Sobre CZ LA FLORESTA (archivo de 8 KB, sin filas): tampoco
falla. Falta la corrida completa, que por tamaño va por la cola de
`TRADINGBOT`.

**Lo que esta prueba deja a la vista, y es el bloqueante 3:** la regla H6
(semanas de gestación ausentes) marca 480 de 480 filas, y `est_gest` llega
vacío en el 100 %. Hasta recomponer el módulo, **la pestaña de gestantes y el
IRG no se publican**: mostrarían toda la población como NO EVALUABLE, que es
cierto pero no es un indicador.

## 8. Las dos fuentes nuevas: UDS y beneficiarios (2026-12-08)

### 8.a El reporte de UDS ya lo usábamos, pero por una ruta que no existe

`codigo/generar_coordenadas_uds.py` pedía tres cosas a dos archivos en la
unidad **E:, que hoy no está montada**: las coordenadas y la zona a
`BD ANALISIS COBERTURA v21.xlsm`, y los cupos al reporte de UDS del 06/08/2026.
El reporte `ICBFCUEUnidadesServicio 08122026.xlsx` trae las tres, así que ahora
es **fuente única** y el `.xlsm` salió del proyecto.

Lo medido sobre ese archivo: 59 columnas, encabezado en la fila 16 (antes viene
el membrete del ICBF), **4.066 filas, todas ACTIVA**, 4.065 códigos UDS
distintos, 100 % de llenado en código, centro zonal, zona, municipio, cupos,
servicio y estado.

Las coordenadas venían en **grados, minutos y segundos** (`7°45'12.98" N`), no
en decimales; por eso el script anterior no las usaba. La función `dms()`
nueva convierte **4.066 de 4.066**, y las 4.066 caen dentro del recuadro de
Antioquia. Hubo que tratar un defecto del reporte: 17 longitudes llegan **sin
el cardinal `O`**, con el signo perdido; como Antioquia está entera al oeste de
Greenwich, una longitud positiva dentro del rango del departamento se invierte.
Sin esa regla quedaban 4.049.

También cruza mejor de lo esperado: de los 214 códigos UDS del reporte
nutricional de CZ SUR ORIENTE, **213 (99,5 %)** están en el reporte de UDS.

**Variables de contexto por unidad que antes no teníamos**, y que son el
insumo del paso analítico de determinantes sociales sin tocar dato personal:

| Variable | Llenado | Lo que trae |
|---|---|---|
| Zona Ubicación UDS | 100 % | 2.285 cabecera / 1.781 rural |
| Cupos UDS | 100 % | 112.181 cupos en total |
| Número de beneficiarios activos UDS | 91 % | 93.101 (cuadra con el censo de beneficiarios) |
| Tiene Biblioteca Infantil | 100 % | 3.749 sí / 315 no |
| La Unidad De Servicio Es | 100 % | 1.931 otro / 1.781 HCB tradicional / 354 FAMI |
| Estrato del lugar | 53 % | 900 estrato 1, 1.113 estrato 2, 119 estrato 3, 3 estrato 4 |
| Tipo de vivienda | 53 % | 1.305 propia / 642 arriendo / 188 de un familiar |
| Infraestructura propiedad ICBF | 100 % | 1.851 no aplica, 88 municipio, 48 arriendo, 24 ICBF |

El 53 % no es dato faltante: son exactamente las 2.135 unidades que funcionan
en una vivienda (1.781 HCB + 354 FAMI). En CDI y jardines la pregunta no
aplica. `Servicios Publicos` vale SI en las 4.066 filas: no sirve para
estratificar nada.

De paso salieron las otras tres rutas a la unidad E:, que rompían todo lo que
va después del ETL. Las tres quedaron en Z: y se pueden fijar por variable de
entorno, que es lo que hace falta ahora que `_procesado` ya no vive bajo
`REPS/` sino junto a los reportes descargados:

- `RUB_UDS` — el reporte de unidades (si no, toma el más reciente de
  `FUENTES/4_UDS`, leyendo la fecha `ddmmaaaa` del nombre, que no ordena bien
  alfabéticamente).
- `RUB_PROCESADO` — la carpeta `_procesado` de la corrida (la usan
  `generar_coordenadas_uds.py` y `generar_tablero.py`).
- `RUB_GEOJSON` — `antioquia_con_comunas v5.geojson`, en `generar_mapa.py`.

Comprobado corriendo `generar_coordenadas_uds.py` completo contra el
`_procesado` del corte anterior: lee las 4.066 unidades, cruza, y calcula la
cobertura por cupo del trimestre. Los tres recursos que escribe se
restauraron al valor del corte anterior, porque mezclar nutrición de agosto
con UDS de diciembre da una cifra que no significa nada; se regeneran con la
corrida del ETL nuevo.

### 8.b El censo de beneficiarios es nuevo en este proyecto, y es el denominador que falta

`Consolidado_beneficiarios_2026-12-08.xlsx` **no lo usa REPS hoy**: es fuente
del tablero de pre-matrícula. Pero es justo lo que al tablero nutricional le
falta, porque el reporte de seguimiento solo ve a quien **tiene una toma**:
nunca puede responder a cuántos niños vinculados **no les tomaron nada**.

Medido: 93.271 filas, 42 columnas, **93.079 documentos distintos**, 18 centros
zonales, llenado del 100 % en todo lo estructural. Por tipo: **87.242 niños de
6 meses a 5 años 11 meses, 2.820 menores de 6 meses y 3.198 personas
gestantes**.

Dos cosas que conviene mirar antes de cruzarlo:

1. **La fecha de vinculación confirma los ciclos.** 27.911 vinculaciones en
   febrero y 30.680 en noviembre de 2026; el resto repartido. Son los dos
   arranques de contratación, y explican los cuatro ciclos masivos de toma.
2. **Hay basura en la llave.** De los documentos, 91.946 tienen 10 caracteres,
   pero hay 275 de 37 caracteres, 81 de 36 y 1 de 34 — unas 370 filas con
   texto en el campo del documento. Y 560 de 7 caracteres. Antes de usar el
   censo como denominador hay que decidir qué se hace con esas filas, no
   dejarlas caer en silencio.

El cruce preliminar, contra la muestra de CZ SUR ORIENTE: de los 3.225
documentos con toma nutricional, **2.606 (80,8 %) están en el censo**. El
19,2 % que no está es gente que salió del programa — coherente con el 63 % de
filas DESVINCULADO. **El sentido útil es el contrario** (vinculados sin toma) y
ese número solo se puede calcular con el `nn_completo.csv` de las 18 regionales,
o sea después de la corrida del ETL.

Lo que habilitaría, y hoy el tablero no puede decir:

- **Cobertura real de la valoración**: vinculados sin ninguna toma en el ciclo,
  por UDS y por centro zonal. Es un indicador de gestión, no de nutrición, y es
  el que señala dónde no se está midiendo a los niños.
- **Denominador del módulo de gestantes**: 3.198 gestantes vinculadas. Hoy el
  módulo no sabe cuántas debería haber.
- **Niños recién vinculados**: 30.680 entraron en noviembre. Una primera toma
  que falta en diciembre no es lo mismo que una toma que falta desde febrero.
- **Acudiente y teléfono** (100 % de llenado) permiten operativizar la
  canalización de los casos de desnutrición aguda. Es el dato más sensible del
  conjunto y **no debe entrar al HTML del tablero**: va en el Excel por centro
  zonal, que no se publica.

## 9. Bloqueantes 2, 3 y 4, resueltos (2026-12-08)

### 9.a CZ LA FLORESTA: se omite, y está medido

No se agregó a `CZ_ESPERADOS`. Se comprobó en las tres fuentes del corte:

| Fuente | LA FLORESTA |
|---|---|
| `Ninos_CZ_LA_FLORESTA.xlsx` | 0 filas con dato (archivo de 7,9 KB) |
| `Gestantes_CZ_LA_FLORESTA.xlsx` | 0 filas con dato (8,1 KB) |
| Reporte de UDS (4.066 activas) | no aparece |
| Censo de beneficiarios (93.271) | no aparece |

Las tres coinciden en 17 centros zonales con operación, que son exactamente
los de `CZ_ESPERADOS`. La regla A1 no necesita cambio: cuenta los que faltan
de esa lista, y LA FLORESTA no está en ella, así que no marca. Si algún día
empieza a operar, sus filas apareceran en la línea `?? no estaban en la lista
esperada` del control de cobertura, que es justo la señal para agregarla.

### 9.b El módulo de gestantes, recompuesto sobre lo que sí hay

**Lo que se retiró.** Seis reglas quedaron desactivadas y rotuladas
`SIN FUENTE 12/2026` en el catálogo: **B4, C9, D5, H6, H8 y H9**. Marcaban
cerca del 100 % de las filas, que no es un hallazgo de calidad sino la
ausencia de la columna. El archivo de excepciones de gestantes bajó de lo que
habrían sido ~27.000 marcas a **1.539 hallazgos reales**.

**El IRG no se calcula.** Medido sobre las 26.846 filas del corte, sus tres
componentes se quedaron sin ninguno:

- antropométrico: `est_gest` vacío en el 100 %, `sem_gest` vacío en el 100 %;
  sin edad gestacional no hay Atalah;
- tendencia: se calculaba sobre ese mismo estado nutricional;
- controles: `Controles Crecimiento Desarrollo` llega como **-1 en el 100 %**
  de las filas. Es un centinela, no un dato.

`gs_ultima_toma.csv` conserva las columnas `irg` y `clasificacion_irg` para no
romper nada, pero van vacía y `SIN INDICADOR`.

**Lo que reemplaza al IRG.** Dos descriptores, no un índice de riesgo:

- **IMC crudo de adulto** (`imc_adulto`, `imc_clase`), calculable en el
  **100 %** de las filas. Sobre las 11.340 gestantes, en su última toma:
  0,6 % bajo peso, 23,4 % normal, **41,7 % sobrepeso, 34,3 % obesidad**.
  Va rotulado en el código, en el panel y en el tablero: **NO es Atalah y no
  es un diagnóstico**. Un mismo IMC no significa lo mismo en la semana 10 que
  en la 38. Sirve para decidir a quién visitar primero.
- **Ganancia de peso entre la primera y la última toma** (`gan_kg`,
  `gan_kg_mes`), calculable en el **64,5 %** (7.314 de 11.340 gestantes con
  dos tomas o más en meses distintos). Mediana **+1,40 kg/mes**, que cae
  justo en el rango fisiológico del embarazo (0,35-0,5 kg por semana en el
  segundo y tercer trimestre): el indicador se valida solo. Y deja a la vista
  algo que el tablero nunca pudo mostrar: **502 gestantes (4,4 %) perdieron
  peso** entre sus tomas.

**Tres reglas nuevas**, con umbrales medidos y no inventados:

| Regla | Qué marca | Marcas en el corte |
|---|---|---|
| C10 | IMC recalculado fuera de 13-55 | 21 |
| C11 | ganancia fuera de -2 a +6 kg/mes (p2,5 y p97,5 medidos; p99,9 = +32,9) | 328 |
| C12 | la talla de la gestante cambia entre tomas | 1.063 |

C12 salió de mirar el dato: la estatura de una persona adulta no cambia, y
cambia en el **9,4 %** de las gestantes con dos tomas o más.

**Dos hallazgos que no se convirtieron en regla**, porque marcar el 100 % de
las filas es el error que se estaba corrigiendo. Van como sección medida del
panel, *Campos que el reporte entrega sin dato utilizable*: `est_gest`,
`sem_gest`, `imc_gest`, `multiple`, `est_imc` (= `_`), `rango_imc`, `flag`,
`vac_aldia`, `complemento`, `lme` y `lmt` (= 0), y `controles` (= -1).

**Un hallazgo que cambia el alcance del módulo:** `tipo_benef` vale
`PERSONA GESTANTE` en el 100 % de las 26.846 filas. **No hay lactantes en el
corte.** La mitad del módulo que las medía (`est_lact`, `imc_lact`) no es que
le falte la columna: no tiene población.

**Y uno que impide reactivar H9:** `sexo` llega con tres codificaciones
mezcladas — `M` 46,5 %, `F` 40,9 %, `1` 12,1 % — en un archivo que es 100 %
gestantes. `M` no se puede leer como *masculino* sin suponer, así que H9 queda
desactivada por columna ilegible, no por columna ausente.

**En el tablero.** `generar_tablero.py` publica `meta.gs_atalah`. Cuando es
`false`, dos vistas cambian solas:

- la pestaña **Gestantes** muestra primero una nota que explica por qué no hay
  clasificación gestacional ni IRG, y luego el IMC crudo por centro zonal, por
  municipio, por entidad y por edad, más el histograma de ganancia de peso;
- el **Semáforo** cambia sus tres fichas de Atalah por IMC crudo ≥30,
  IMC crudo <18,5 y *perdió peso*.

Esto importa más de lo que parece: sin el cambio, el Semáforo — lo primero
que ve quien abre el tablero — mostraba **"Bajo peso 0,0 %"** en gestantes.
Cualquiera lo lee como *no hay bajo peso*, cuando lo cierto es que no se midió.
Verificado en el navegador sobre un corte de prueba de 3 centros zonales, y
verificado también que con el corte de junio, que sí trae Atalah,
`gs_atalah` vale `true` y las vistas de siempre siguen iguales.

### 9.c El filtro de vinculación, declarado

El tablero descartaba `estado != VINCULADO` al leer los dos CSV, desde
siempre, sin decirlo en ninguna parte. Con el corte nuevo eso descarta
**15.613 de 97.496 niños y 4.030 de 8.046 gestantes** en el corte de junio, y
en el de diciembre el reporte de gestantes trae **78,5 % de filas
DESVINCULADO**. Ahora:

- `meta` lleva `vinc_nn`, `tot_nn`, `vinc_gs`, `tot_gs`;
- la cabecera dice *"solo vinculados: N de M niñas y niños, N de M gestantes"*;
- el panel lateral — que es la única cabecera que queda al imprimir el PDF —
  lo repite completo;
- el panel de depuración del ETL abre con una sección *Sobre qué población se
  está calculando* que muestra el reparto de los dos reportes, y aclara que un
  beneficiario DESVINCULADO **fue atendido y medido en el periodo**: no es un
  error del dato, es otra población.

### 9.d Un defecto encontrado de paso: el HTML no declaraba su codificación

Al servir el tablero por HTTP para probarlo, todas las tildes y las ñ
aparecieron rotas. La causa: `tpl_head.html` nunca tuvo `<meta charset>`. El
archivo siempre se escribió en UTF-8, pero el HTML no lo decía, y abrirlo como
archivo local funcionaba solo porque Chrome adivina bien. Servido sin cabecera
de charset, o en un navegador que adivine windows-1252, se rompe el tablero
entero — que es casi todo texto en español.

Se agregó `<meta charset="utf-8">` como **primera línea** del archivo, porque
el navegador solo mira los primeros 1024 bytes. A propósito **no** se agregó
`<!DOCTYPE html>`: el CSS se ajustó con el navegador en modo quirks y pasarlo
a modo estándar movería el layout. Son dos problemas distintos.

### 9.e Lo que queda

- La **corrida completa del ETL** sobre el corte de diciembre, que por tamaño
  va por la cola de `TRADINGBOT` con reserva de RAM.
- `generar_coordenadas_uds.py` y `generar_tablero.py` apuntan a `_procesado`
  por `RUB_PROCESADO`; con el corte nuevo esa carpeta queda junto a los
  reportes descargados, no bajo `REPS/`.
- Los pasos analíticos del §5 (trayectorias por ciclo, determinantes
  sociales, z-scores OMS recalculados, cruce con el censo de beneficiarios)
  siguen pendientes y ahora tienen fuente.

---

## 10. Auditoría final del proyecto (2026-12-08)

Revisión de toda la cadena —descarga, ETL, recursos, generación del tablero,
pruebas de humo y versión pública— con una sola pregunta: **¿lo que el tablero
afirma se sostiene con los reportes que tenemos?**

El método importa, porque explica por qué aparecieron cosas que la lectura del
código no había delatado. Primero se leyó el código buscando qué campos lee
cada vista. Después se **renderizaron las vistas** y se leyó su texto. Lo
segundo encontró el doble de defectos que lo primero: un cero falso no se ve en
el código, se ve en la pantalla.

Como el navegador no pudo abrir el tablero (3,7 MB es más de lo que acepta el
panel, y el servidor local quedó bloqueado), se montó un arnés en Node con un
DOM mínimo que ejecuta las vistas y devuelve su texto. Está en el
*scratchpad* de la sesión, no en el repositorio, pero la idea vale rescatarla:
**rendeizar sin navegador es más rápido y más barato que Playwright para
revisar lo que una pestaña dice.**

### 10.a Lo que se encontró, por gravedad

**BLOQUEANTE 1 — El tablero se rompía con cualquier filtro de Meses.**
`construirVistaGS()` reconstruye la vista de gestantes cuando el usuario
elige meses, y no producía `imca`, `imcc` ni `gan`. Con el corte de 12/2026
todas las vistas de gestantes leen esos tres campos, así que al marcar un mes
el tablero lanzaba `Cannot read properties of undefined` y la pantalla quedaba
en blanco. Reproducido con el filtro `{11}`: excepción en `resumenGSimc`.
No era una cifra equivocada: era la pestaña caída. **Lo habríamos publicado.**

Se arregló llevando el IMC crudo y su clase en el historial por toma —como ya
viajan el peso y la talla—, de modo que la vista filtrada los *tome* del dato
en vez de recalcularlos. Así coincide con el ETL por construcción. La
ganancia sí depende de la selección, y ahí aparecieron dos cosas más:

- `round()` de Python resuelve los empates **al par** y `Math.round` de JS los
  sube: `round(1.625, 2)` da `1.62` en Python y `1.63` en JS. Con pesos
  anotados a `,0` y `,5` sobre un número entero de meses, el empate exacto es
  frecuente: 6 de 240 gestantes discrepaban. Se escribió `redondeoPython()`.
- Quedaron 3 casos de diferencia de último bit, irreducibles sin perseguir
  paridad binaria entre dos lenguajes por 10 gramos al mes. Regla adoptada:
  **si el filtro no recorta el historial, la ganancia del ETL es la
  autoridad**; solo cuando recorta se calcula en el navegador, y ahí no hay
  valor del ETL con el que pueda discrepar.

Verificado: los 13 campos de gestantes coinciden **exactamente** con el ETL,
en el corte de prueba (240) y en el de junio (4.016).

**BLOQUEANTE 2 — Nueve cifras falsas en pantalla, todas ceros.**
La corrección de «no mostrar Atalah cuando no hay fuente» se había aplicado en
2 de las 5 superficies que publican indicadores de gestantes. Faltaban:

| Dónde | Qué decía | Por qué era falso |
|---|---|---|
| Perfil | «Controles prenatales **0,0 %** con 6 o más» | `controles` llega `-1` en el 100 % |
| Perfil | «IMC adecuado **0,0 %**» | `est_gest` vacío |
| Perfil | «Exceso de peso **0,0 %**» | `est_gest` vacío |
| Perfil | «Bajo peso gestacional **0,0 %**» | `est_gest` vacío |
| Perfil | «Riesgo gestacional **0,0 %** adecuado · **0** en alto riesgo» | el IRG no se calcula |
| Perfil | «mediana … **IMC 0,0**» | usaba `imc` reportado, vacío |
| Perfil | «mediana **0 semanas** al momento de la valoración» | `sem_gest` vacío |
| Perfil (cierre) | «Solo **0,0 %** tiene IMC adecuado; el exceso llega al **0,0 %**» | las dos, falsas |
| Histórico | serie de estado nutricional gestacional, plana en **0 %** los once meses | `est_gest` vacío |

Un cero no se lee como «no se midió», se lee como un hallazgo gravísimo.
«0 % de las gestantes alcanza los seis controles prenatales» es una acusación
al operador; «0 % tiene IMC adecuado» es una emergencia nutricional. Ninguna
de las dos estaba en el dato.

Las cinco tarjetas del Perfil se sustituyeron por las que sí tienen fuente
(IMC crudo normal / ≥25 / <18,5 y ganancia de peso), con el rótulo `IMC CRUDO`
y la advertencia de que **con cortes de adulto el exceso queda
sobrerrepresentado** —en el embarazo el aumento de peso es parte de la
gestación normal—. La de controles prenatales quedó en «— sin fuente en este
corte», que es lo que corresponde. El gráfico del Histórico se suprimió y en
su lugar se explica que lo que se grafica arriba es **cargue**, no
clasificación.

**GRAVE 3 — Cuatro reglas de calidad colapsaban en una.**
`generar_tablero.py` leía la tabla de reglas del panel de texto por posiciones
fijas de carácter, con `ln[:2]` para el código. Los códigos nuevos `C10`,
`C11` y `C12` se leían todos como `C1`: la pestaña de Calidad del dato habría
mostrado cuatro filas rotuladas `C1` y el texto que busca una regla por código
habría citado la equivocada. Comprobado: `'C1' ×4`.

Además el panel escribía `desc[:53]` y las descripciones de las reglas
retiradas llegan a 87 caracteres: salían cortadas a mitad de palabra.

Se arregló en el origen. El ETL ahora escribe `_procesado/reglas.csv`, legible
por máquina, con el código y la descripción completos, y el tablero lo lee de
ahí. El parser de texto queda como respaldo para cortes viejos, ya con el
código recortado por columna. Verificado: 39 reglas, **ningún código
repetido**.

**GRAVE 4 — El tablero podía mezclar dos cortes sin avisar.**
`recursos/uds.json` y `recursos/uds_trimestre.json` no se regeneran al
construir el tablero y **no llevaban sello de fecha**. El segundo decía
`{"tmax": 8, "meses": [4,5,6], "lbl": "abril-junio"}` —el trimestre de junio—.
Construir el tablero de diciembre sin volver a correr
`generar_coordenadas_uds.py` compara valoraciones de diciembre contra cupos de
abril-junio **y lo rotula «abril-junio»**, sin que nada avise.

Ahora el recurso se sella con su origen (archivo de UDS, `_procesado`, fecha)
y `generar_tablero.py` compara la toma máxima: si no coincide lo dice en la
consola y lo marca en la propia pantalla del Semáforo. Probado: con el corte
de prueba (toma 12) y el recurso de junio (toma 8) el aviso salió solo.

**MEDIO 5 — Cinco columnas muertas en las tablas de registros, dos de ellas
las que ordenan.** `COLS_GS` mostraba semanas de gestación, IMC, estado
nutricional, controles y riesgo gestacional: las cinco en «—». Peor: las
tablas ordenan por posición (`ordenar: 9 - OFFSET_GS` apunta a «IMC»;
`12 - OFFSET_GS` a «Riesgo gestacional»), de modo que quedaban **sin orden
útil**. Quitar columnas habría corrido los índices y cada tabla habría
ordenado por otra cosa, así que se **sustituyeron en su misma posición** por
mes de la toma, IMC recalculado, IMC crudo y ganancia. Verificado: los dos
`ordenar` apuntan ahora a «IMC recalculado» y «Ganancia (kg/mes)».

**MEDIO 6 — El navegador inventaba un índice que el ETL se negó a calcular.**
El ETL publica `clasificacion_irg = "SIN INDICADOR"`, pero `irgDeSeleccion()`
seguía calculando una clasificación de riesgo gestacional al filtrar: 240 de
240 gestantes discrepaban. No se mostraba hoy, pero era una falsedad latente
esperando que alguien la mostrara. Corregido: si el ETL no lo calculó, el
navegador tampoco lo inventa.

**MEDIO 7 — Las pruebas de humo pasaban sin probar nada.** La prueba de
regresión comparaba `["st","ed","tm","ctl","irg","irc","sg","kg","cm","imc"]`.
Con el corte nuevo, cinco de esos campos llegan vacíos en los dos lados:
comparar vacío contra vacío da 0 diferencias y la prueba sale verde habiendo
cubierto nada del componente de gestantes. Y los tres campos que sí llevan
dato —`imca`, `imcc`, `gan`— no estaban en la lista: **es exactamente la razón
por la que el BLOQUEANTE 1 no se detectó antes**. Agregados a la comparación y
al barrido de valores imposibles.

**MENOR 8 — La nota de exclusiones decía algo que el código no hace.** La
pestaña de Calidad afirmaba que «las reglas C1, C2, C3, C4, C8 y **H1 a H8**
EXCLUYEN la toma de prevalencias, Semáforo e IRN/IRG». El código excluye
`C1, C2, C3, C4, C8, H1, H2, H3, H4, H5`: **H6, H7 y H8 marcan pero no
excluyen**. Era un error previo a este corte. Corregido, y se aclara que esas
tres solo dejan constancia.

**MENOR 9 — Etiquetas colgadas del campo equivocado.** `cat.imca` llevaba las
etiquetas de clase (`Bajo peso`, `Normal`, …) mientras `G.imca` es el **valor**
del IMC y `G.imcc` la clase. Nadie lo consumía todavía; renombrado a
`cat.imcc` antes de que alguien lo usara.

### 10.b Lo que se revisó y está bien

- **La versión pública no filtra datos personales.** `PUBLICO=1` anonimiza
  `doc` y vacía `nombre` en `C`, `G` y `GS_DISC`, y el bloque corre **después**
  de construir `NN_HIST`/`GS_HIST` —que se indexan por posición, no por
  documento—, así que no quedan cédulas en el JSON. Los campos que llegan al
  tablero no incluyen latitud, longitud, SISBÉN ni fecha de nacimiento, que sí
  vienen en el reporte nuevo y se quedan en `PII`. El riesgo de
  reidentificación por combinación (unidad + sexo + edad en unidades
  pequeñas) ya está declarado en el propio tablero.
- **Los 36 archivos del corte tienen estructura idéntica**: 18 de niños con 71
  columnas y 18 de gestantes con 88, una sola firma cada grupo, cero columnas
  sin alias. Los tres trozos de Urabá también. **La corrida completa no se va
  a bloquear por encabezados.**
- **No hay corrupción de codificación**: cero caracteres de reemplazo en
  `uds.json`, `mapa.json` y los CSV. Lo que parecía *mojibake* era el render
  de la consola.
- Las menciones a la **Resolución 2465 de 2016** son todas sobre antropometría
  infantil (peso/talla, talla/edad), que sigue vigente; ninguna quedó colgada
  del componente de gestantes.
- `recursos/` es la única fuente de `mapa.json`, `uds.json` y `figuras.json`.
  Las copias en `_procesado/` son residuos que nadie lee.
- **Sin regresión en el corte de junio**: `gs_atalah = true`, la ruta de
  Atalah intacta, los 13 campos coinciden con el ETL en las 4.016 gestantes, y
  las seis vistas renderizan sin excepción, también con filtro de meses.

### 10.c Cruce entre las cuatro fuentes

Primer cruce real de NN (351.440 filas, 110.225 documentos), GS (11.340
documentos), el reporte de UDS y el censo de beneficiarios.

- **Los nombres de centro zonal coinciden exactamente en las cuatro fuentes**:
  17 centros, misma escritura, sin LA FLORESTA en ninguna. Unir por nombre de
  CZ es seguro. (10 filas del censo traen el CZ vacío.)
- **Ningún documento aparece en los dos reportes** (NN ∩ GS = 0): no hay
  contaminación entre componentes.
- **21 % de los niños matriculados no tiene ninguna valoración nutricional**
  en todo el periodo: 18.896 de 89.884. El tablero hoy **no puede decir esto**,
  porque solo conoce a quienes fueron valorados. Es el hallazgo con más
  potencia del cruce y es material para la mesa técnica.
- En gestantes la cobertura es muy distinta: **95,4 %** del censo tiene toma
  (3.047 de 3.195).
- **36 % de los valorados ya no está en el censo** (39.237 de 110.225): se
  desvincularon. Explica por qué la vinculación cae de 84 % en junio a cerca
  de la mitad en diciembre: el corte abarca once meses, no cinco.
- **471 de 4.286 unidades de servicio de NN (11 %) no están en el reporte de
  UDS activas**, y 397 de 1.944 en GS (20 %). La cobertura por cupos se calcula
  solo sobre las que sí están: es consistente (numerador y denominador salen
  del mismo archivo) pero **se mide sobre el 89 % de la operación**, y eso hay
  que declararlo.
- **249 de 4.065 UDS activas (6 %) no tienen ninguna toma nutricional** en el
  periodo. Hallazgo operativo directo.
- **737 documentos (0,67 %) aparecen en dos o más centros zonales.** El total
  regional los cuenta una vez; **las sumas por centro zonal los cuentan en los
  dos**. La diferencia es pequeña pero real, y cualquier tabla por CZ que se
  sume a mano no va a cuadrar con el total por esa razón.

### 10.d Lo que queda

- La **corrida completa del ETL** sobre el corte de diciembre, por la cola de
  `TRADINGBOT` con reserva de RAM. Hasta que no corra, `reglas.csv` no existe y
  el tablero usa el respaldo de texto (que trunca la descripción a 54: el
  panel viejo nunca escribió más).
- **Volver a correr `generar_coordenadas_uds.py`** con el `_procesado` de
  diciembre antes de publicar. Si no, el aviso de desfase sale solo, pero la
  cobertura por cupos seguirá comparando periodos distintos.
- Declarar en el tablero las dos salvedades del cruce: que la cobertura por
  cupos se mide sobre el 89 % de las unidades, y que las sumas por centro
  zonal duplican 737 documentos.
- El **21 % sin valoración** no es visible hoy en ninguna pantalla. Mostrarlo
  exige cruzar el censo con las tomas dentro del ETL, no solo en una auditoría.
- El arnés de render en Node vale meterlo al repositorio junto a las pruebas de
  humo: encontró lo que Playwright no habría encontrado, porque Playwright
  comprueba que no haya excepciones y esto **lee lo que la pantalla dice**.

## 11. La corrida de diciembre (2026-12-09)

### 11.a Correrla costó tres intentos, y ninguno falló por el código

El primer envío a la cola de `TRADINGBOT` esperó **2 h 38 min** sin arrancar:
1.097 líneas de `esperando_margen`. Los dos candados estaban tomados. La RAM
la retenían los servicios del propio `TRADINGBOT` (la API en 3,4 GB, `leaders`
en 1,3 GB), que no se tocan. La CPU la tenía **OBS al 85 %**: medido por
proceso sobre 5 s, `obs-browser-page` 49,3 % + `obs64` 22,8 % +
`obs-browser-page` 13,0 %. Cerrando OBS arrancó al tercer sondeo.

Luego falló dos veces por razones distintas:

| Intento | Qué pasó |
|---|---|
| 1 (08:06–08:50) | Leyó los 378.286 registros, llegó a `[4/4] Escritura`. **La cola lo mató**: `reencolado_por_memoria`, porque la API creció y la RAM libre bajó a 550 MB mientras el trabajo retenía 1.938 MB. La cola no puede saber quién es el culpable, así que reencoló al trabajo que ella controla, pidiendo 3.584 MB. |
| 2 (08:51–09:26) | Arrancó de cero y reventó escribiendo Urabá: `OSError [Errno 22] Invalid argument` en `w.writerow`, línea 512. |

El Errno 22 **no era del dato ni del código**: es `Z:`, que es
`\\DESKTOP-TVD562Q\USB`, un USB **FAT32 servido por SMB desde otro equipo**.
Veinte minutos después el recurso se cayó del todo y dejó la sesión sin
herramientas (`EUNKNOWN` en el directorio de trabajo), lo que confirmó el
diagnóstico sin margen de duda. Escribir `nn_completo.csv` —261 MB en
350.000 `writerow` incrementales— sobre ese recurso es frágil por diseño.

Y `_procesado` quedó **mezclado entre los dos intentos**: `gs_completo.csv`
del intento 1, `nn_completo.csv` truncado a mitad de Urabá (219 MB, con
pinta de archivo completo), `manifiesto.txt` en 0 bytes. Se borró.

**Lo que resolvió la corrida:** copiar los 36 archivos de entrada (212 MB) y
el `codigo/` a disco local, correr toda la cadena ahí, y reservar
**4096 MB** en lugar de 3000. Con el pico real medido en 1.948 MB, arrancar
con 4 GB libres deja ~2,1 GB por encima del piso de 1 GB que disparó el
reencolado. Resultado: **21 minutos** (1.266 s) en vez de 80, una sola pausa
de 95 s, sin reencolado. Los 80 minutos anteriores eran casi todos SMB.

**Para la próxima:** que el ETL escriba en local y copie los resultados al
final en un solo paso. Una copia secuencial de 540 MB es reintentable; 350.000
escrituras incrementales por red no lo son.

### 11.b Lo que el corte confirmó

El camino de gestantes sin Atalah, que se construyó a ciegas el 8 de
diciembre, resultó ser el camino real:

- **`gs_atalah = false`.** Al reporte de gestantes le faltan 14 alias,
  `sem_gest` entre ellos. Sin edad gestacional no hay Atalah. El tablero
  muestra la nota explicativa, oculta el IRG, y publica solo IMC crudo con
  cortes de persona adulta —rotulado **«NO es Atalah»**— y ganancia de peso.
- **`reglas.csv` funciona.** 39 reglas leídas del CSV, sin códigos repetidos,
  descripción más larga de **87 caracteres** (el respaldo de texto truncaba a
  54). Los códigos de 3 caracteres `C10`, `C11`, `C12` se parsean bien: era
  el corte por columna, no por los dos primeros caracteres.
- **`uds_trimestre.json` cuadra.** Regenerado con el `_procesado` de
  diciembre y el reporte de UDS del 08-12-2026: `tmax: 12`, trimestre
  octubre-diciembre. El aviso de desfase **no sale**, que es lo correcto.
- **Igualdad ETL / navegador: 0 diferencias** en 13 campos sobre las 2.730
  gestantes. El `redondeoPython()` y la regla «el ETL manda cuando el filtro
  no recorta» aguantan sobre dato real.
- **7 pestañas renderizadas sin excepción** y **0 caracteres de reemplazo**
  (U+FFFD) en el texto de ninguna. El `??` que apareció en una inspección era
  `fold` partiendo bytes UTF-8 en la consola, no el tablero.

Cifras del corte: tomas 1 a 12, **corte comparable toma 11**, 110.225
beneficiarios NN, 60.987 vinculados, 2.730 gestantes vinculadas. 17 de 17
centros zonales, `faltan: ninguno`.

### 11.c Hallazgo nuevo y grave: el denominador de la cobertura por cupos

El semáforo publica **«Cobertura de toma 77,9 %, cupos UDS»**. Ese número
está medido solo sobre las unidades que **sí reportaron** alguna toma, porque
`uds.json` únicamente contiene las que cruzaron con el reporte nutricional.
Las que no reportaron nada no están, así que **sus cupos tampoco entran al
denominador y su cobertura cero nunca baja el resultado**.

Medido contra el reporte de Unidades de Servicio del 08-12-2026, con el mismo
filtro que usa `generar_coordenadas_uds.py` (Estado = ACTIVA, cupo > 0):

| | Unidades | Cupos |
|---|---|---|
| UDS ACTIVA con cupo | 4.065 | 112.168 |
| Aparecen en el reporte nutricional (`uds.json`) | 3.189 | 72.821 |
| **Sin ninguna toma, fuera del cálculo publicado** | **876 (21,5 %)** | **39.347 (35,1 %)** |

Con 56.749 beneficiarios únicos con toma en el trimestre:

- cobertura como la publica el tablero: **77,9 %**
- cobertura con todas las UDS ACTIVA con cupo: **50,6 %**
- **el tablero sobreestima en 27,3 puntos porcentuales**

Y el pie de la tabla declara la exclusión **equivocada**: dice «las unidades
sin cupo conocido no aparecen en esta lista», cuando `generar_coordenadas_uds.py`
reporta **0 unidades sin cupo o sin cruce**. La exclusión real —876 unidades
sin ninguna toma, con 39.347 cupos— no se menciona en ninguna parte.

No está dicho que 50,6 % sea «la cifra verdadera»: una unidad puede no
aparecer por motivos legítimos (contratada después, cerrada a mitad de
trimestre, servicio no sujeto a seguimiento nutricional). Lo que no se
sostiene es publicar 77,9 % sin decir sobre qué se midió. Las 876 unidades
son además un hallazgo operativo por sí mismas, y más grande que el de junio:
§10.c anotaba 249 unidades sin toma, ahora son 876.

### 11.d CZ LA FLORESTA: reconfirmado, sin cambio

Se volvió a verificar con el dato de diciembre, y §9.a sigue en pie. Los dos
archivos existen y traen **solo encabezado**: hoja y 71/88 columnas correctas,
0 filas con dato, 8 KB. No es un fallo de lectura del ETL. Y el centro zonal
no existe en ninguna fuente: el censo de UDS vigente al hacer la comprobación
(el de junio, 3.901 unidades) tiene exactamente los mismos **17** centros
zonales que el corte de diciembre —ni uno de más ni uno de menos—,
`CZ LA FLORESTA` no está entre ellos, y las 5 coincidencias de «FLORESTA» en
ese `uds.json` son unidades de
servicio llamadas así en otros cinco centros zonales (BAJO CAUCA, LA MESETA,
PORCE NUS y SUROESTE ×2).

Vale anotar dónde vive la defensa: el control de cobertura del ETL dice «17 de
17» porque **deduce los esperados del propio dato**, así que un export vacío
le resulta invisible. Lo que sí lo atraparía es `CZ_ESPERADOS` en
`generar_tablero.py`, que es una lista fija de los 17 y reporta `faltan`. Si
un día ROSALES llegara vacío, el ETL diría «16 de 16» sin inmutarse y el aviso
saldría una etapa después, al construir el tablero.

### 11.e Dos cosas revisadas que NO son defectos

- **`REZAG`/«rezagados»** en la salida de consola lista los 16 centros zonales
  que van **adelantados** (los que alcanzan la toma 12, por encima del corte
  comparable 11). El nombre de la variable y el rótulo de consola están al
  revés, pero el texto que ve el usuario dice «van más adelantados», que es lo
  correcto. Solo confunde a quien lea la consola.
- **75,7 % frente a 77,9 %.** `generar_coordenadas_uds.py` imprime el promedio
  **sin ponderar** de la cobertura por unidad; el tablero publica
  `Σ beneficiarios / Σ cupos`, que es **ponderado**. Son dos estadísticas
  distintas y cada una describe lo que dice. Solo la del tablero se publica.
- **`PERIODO` = «febrero a noviembre»** es correcto para este corte, pero por
  accidente de método: `tmin` sale del mínimo de la *última* toma por
  beneficiario, no del primer mes con dato. Acertó porque la toma 1 (enero)
  trae apenas **74 filas** de 351.440 y ningún beneficiario termina ahí. Las
  tomas gruesas son 2, 5, 8 y 11 —66.118, 73.375, 60.996 y 53.730 filas—, el
  pulso trimestral que exige el lineamiento. Si algún beneficiario tuviera su
  última toma en enero, el rótulo diría «enero» sin que el periodo cambie.

### 11.f La cobertura por cupos, corregida (2026-12-09)

Se corrigió **la declaración**, no la métrica. El 77,9 % sigue siendo el
número publicado, porque meter en el denominador unidades que pueden no
estar sujetas a seguimiento nutricional trataría como incumplimiento algo
que no está demostrado. Lo que no se sostenía era publicarlo sin decir
sobre qué estaba medido.

**Dónde estaba la mentira.** El pie de la tabla decía «las unidades sin cupo
conocido en el reporte de Unidades de Servicio no aparecen en esta lista».
Esa exclusión es **vacía**: `generar_coordenadas_uds.py` reporta 0 unidades
sin cupo o sin cruce. La exclusión real —876 unidades activas con cupo que
no aparecen en el reporte nutricional, con 39.347 cupos— no se mencionaba.

**Cómo se arregló, en tres piezas:**

1. `generar_coordenadas_uds.py` escribe un recurso nuevo,
   `recursos/uds_sin_reporte.json`: las UDS ACTIVA con cupo que **no**
   cruzaron con el reporte nutricional, con `{c, n, cz, mu, e, cu}` y
   **sin coordenada**. Eso último es deliberado: `D.uds` alimenta también
   el mapa (marcadores en `vMapa()`, coropleta por municipio y por centro
   zonal, encuadre), así que meterlas ahí habría cambiado el mapa y el
   indicador publicado. En clave aparte no cambian nada; solo permiten
   declarar.
2. `generar_tablero.py` lo carga como `uds_sr` y, si el archivo no existe
   —un corte viejo—, deja la lista vacía y lo dice por consola en lugar de
   callar.
3. `tpl_tail.js` gana `cobSinReporteFiltro()`, que suma esas unidades
   **respetando los mismos filtros** de centro zonal, municipio y entidad
   que `cobUdsFiltro()`, y `notaCobSinReporte()`, que redacta el aviso. El
   aviso sale en el **semáforo**, junto al de desfase, y también en el
   **mapa** cuando la capa activa es la de cobertura, porque los polígonos
   arrastran el mismo sesgo. El pie de la tabla ahora nombra la exclusión
   real y su tamaño.

**Un detalle que había que resolver:** el filtro de entidad del tablero
compara cadenas exactas, y el reporte de UDS escribe la EAS **con tildes**
(«ALCALDÍA DE CÁCERES») mientras el nutricional no siempre. Sin arreglo, el
aviso habría subdeclarado al filtrar por entidad. El generador pasa cada
nombre a la grafía del reporte nutricional cuando existe la misma sin
tildes: **630 de 876** casan exacto. Las otras 246 pertenecen a entidades
**sin ningún dato nutricional**, así que no casan con ningún filtro, que es
lo correcto: si se filtra por una entidad que sí existe, esas no son parte.

**Dos números que ahora coinciden por caminos independientes.** El 876 /
39.347 / 77,9 % / 50,6 % lo midió primero un script de auditoría aparte
(`medir_sesgo_cobertura.py`, releyendo el xlsx de UDS por su cuenta) y
después el propio generador con su propia lectura. Dan lo mismo.

### 11.g La versión pública, regenerada (2026-12-09)

`TABLERO PUBLICO.html` llevaba el corte de julio desde el 27 de agosto, dos
generaciones por detrás del interno. Regenerado con `PUBLICO=1` sobre el
corte de diciembre: 23.808.825 bytes, `meta.publico: true`, corte
`30-11-2026`, con el aviso de cobertura incluido. El de agosto quedó en
`_archivo/TABLERO PUBLICO corte 31-07-2026 (reemplazado 2026-12-09).html`.

**Un defecto del proceso que conviene arreglar.** `generar_tablero.py`
escribe en los **mismos dos archivos** con `PUBLICO=0` y con `PUBLICO=1`:
`codigo/tablero.html` y `_procesado/datos_tablero.json`. No hay nombre
distinto para la versión anonimizada. Consecuencias reales:

- La corrida pública **sobrescribe** el `datos_tablero.json` interno, que es
  el que lleva las cédulas. Si alguien reconstruye en el orden equivocado y
  copia, publica dato personal o archiva dato anonimizado como si fuera el
  interno.
- No hay forma de saber, mirando `codigo/tablero.html`, cuál de los dos
  builds es. Solo el `meta.publico` de dentro lo dice.

Esta vez se respaldó el interno antes de lanzar la pública y se restauró
después, y se verificó que el `datos_tablero.json` de `Z:` siguiera siendo
el interno (24.964.451 bytes). Pero depender de que quien corra esto se
acuerde no es una salvaguarda. **Lo correcto es que `PUBLICO=1` escriba en
`tablero_publico.html` y `datos_tablero_publico.json`.**

**La anonimización se verificó buscando, no leyendo.** `verificar_publico.py`
toma del corte 400 documentos reales de niñas y niños, 400 de gestantes y
200 nombres completos —compuestos igual que `nombre_de()`, apellidos
primero, porque el corte no trae una columna `nombre` sino cuatro— y los
busca dentro del HTML. Y corre la misma búsqueda contra el build interno,
que sí los tiene, para demostrar que es capaz de encontrarlos:

| | público | interno (control) |
|---|---|---|
| documentos NN hallados | **0 de 400** | 218 de 400 |
| documentos GS hallados | **0 de 400** | 87 de 400 |
| nombres completos hallados | **0 de 200** | 119 de 200 |
| `D.nn.doc` todos `A######` | sí | no |
| nombres vacíos | sí | no |
| `gs_disc` (8 registros) anónimos | sí | no |

Los aciertos del control cuadran con la proporción de vinculados —el HTML
solo lleva 60.987 de 110.225 NN y 2.730 de 11.340 GS, así que ~221 y ~96
esperados sobre 400— lo que confirma que la muestra y la búsqueda están
bien planteadas. Una búsqueda que no encuentra nada en ninguno de los dos
no habría probado nada.

**Lo que hay que decidir antes de publicar.** La versión pública ahora
incluye `uds_sr`: las 876 unidades de servicio sin reporte, con nombre,
municipio, centro zonal, entidad contratista y cupos. No hay dato de
ninguna persona, y la pública ya publicaba cobertura por unidad. Pero
señalar nominalmente a 876 unidades y a sus contratistas como «sin
reportar» es una afirmación institucional que no todas merecen —§11.c lo
dice: puede haber contratación posterior o servicios no sujetos a
seguimiento—. Esa revisión es de la entidad, no del código. El archivo
quedó en `REPS` y **no se publicó**.

### 11.h Rutas de salida separadas, con red de seguridad (2026-12-09)

Arreglado el defecto que anotaba §11.g. Antes, `PUBLICO=0` y `PUBLICO=1`
escribían en los mismos dos archivos. Ahora:

| | interno | público |
|---|---|---|
| HTML | `codigo/tablero.html` | `codigo/tablero_publico.html` |
| datos | `_procesado/datos_tablero.json` | `_procesado/datos_tablero_publico.json` |

En `generar_tablero.py` es un sufijo, `SUF = "_publico" if PUBLICO else ""`,
aplicado a las dos escrituras. Y la línea final ya no dice solo «escrito»:
dice **`(INTERNO: lleva documento y nombre reales)`** o **`(ANONIMIZADO:
documento y nombre reemplazados)`**, y a continuación la orden exacta para
empaquetarlo. El modo dejó de ser invisible.

**`empaquetar.py` también hacía falta tocarlo.** Leía `tablero.html` a
ciegas, así que con las rutas separadas habría seguido empaquetando el
interno aunque se le pidiera el público: el mismo error de antes, movido de
sitio. Ahora lee `PUBLICO` del entorno igual que el generador, elige el
archivo que corresponde, y falla con un mensaje claro si no existe.

**La red de seguridad.** No basta elegir bien la ruta: alguien puede dejar
en ella el archivo equivocado. Así que `empaquetar.py` comprueba que el
contenido diga lo mismo que el modo pedido, mirando el `meta.publico` del
propio HTML, y **aborta en los dos sentidos**:

| prueba | resultado |
|---|---|
| dato real en la ruta pública, se pide `PUBLICO=1` | aborta, rc 1, no escribe nada |
| anonimizado en la ruta interna, se pide el interno | aborta, rc 1, no escribe nada |
| cada archivo en su sitio, los dos modos | empaqueta, 24 MB y 22 MB, charset declarado |

Las dos primeras se probaron de verdad —poniendo a mano el archivo
equivocado en cada ruta— y se comprobó que el archivo de destino **no se
crea** y que el código de salida es 1, para que falle también dentro de un
script y no solo en pantalla.

Los dos builds se regeneraron desde cero, después de borrar las cuatro
salidas, para comprobar que ya no se pisan: conviven
`tablero.html` (25.556.892 b, `publico:false`) y `tablero_publico.html`
(23.808.825 b, `publico:true`), con sus dos JSON. Ambos HTML salieron
byte a byte del mismo tamaño que los que ya estaban publicados en `REPS`.

**Nota sobre `REPS/codigo/`:** los `tablero*.html` que viven ahí son
artefactos de trabajo del generador, y el que hay quedó del corte de
julio. Se regeneran en la siguiente corrida. Los entregables son los dos
de `REPS`: `TABLERO NUTRICIONAL.html` y `TABLERO PUBLICO.html`.

### 11.i Todos los registros entran al análisis (2026-12-09)

Decisión del usuario, que revierte el filtro que §9.c había declarado:
**cuentan todos los beneficiarios con toma nutricional**, estén vinculados
o no, y sin importar si su unidad de servicio ya cerró. El tablero medía
sobre la población vinculada al corte; ahora mide sobre la población
medida en el periodo.

| | antes | ahora |
|---|---|---|
| niñas y niños | 60.987 | **110.225** |
| gestantes | 2.730 | **11.340** |
| filas del histórico NN | 228.601 | 351.440 |
| filas del histórico GS | 7.035 | 26.846 |
| municipios | 112 | 125 |
| entidades contratistas | 129 | 160 |
| unidades en el mapa | 3.189 | 3.811 |
| periodo | febrero a noviembre | enero a noviembre |
| HTML | 25,6 MB | **42,2 MB** |

Se quitaron cinco filtros: los dos de `generar_tablero.py` al leer los
cortes, el del cruce con el censo de unidades y el del numerador del
trimestre en `generar_coordenadas_uds.py`, y el de `Estado de la UDS`.

**Las prevalencias casi no se mueven.** Es el dato que importa para la
mesa técnica: la población casi se dobla y los indicadores quedan donde
estaban.

| | antes | ahora | dif |
|---|---|---|---|
| Retraso en talla | 10,98 % | 11,89 % | +0,90 pp |
| Riesgo de baja talla | 26,98 % | 26,93 % | −0,05 pp |
| Desnutrición aguda severa | 0,09 % | 0,07 % | −0,01 pp |
| Desnutrición aguda moderada | 0,22 % | 0,20 % | −0,02 pp |
| Riesgo de desnutrición aguda | 3,19 % | 3,19 % | 0,00 pp |
| Peso adecuado para la talla | 60,01 % | 63,54 % | +3,53 pp |
| Sobrepeso | 4,82 % | 4,77 % | −0,05 pp |
| Obesidad | 1,69 % | 1,71 % | +0,02 pp |

El único movimiento apreciable, el peso adecuado, es el espejo del «sin
dato» de peso/talla, que baja del 13,05 % al 9,31 %: los registros que
antes se descartaban traen **mejor** diligenciamiento, no peor. Dicho de
otro modo, el filtro no estaba sesgando las prevalencias — pero tampoco
estaba midiendo a la mitad de la población atendida.

**La cobertura por cupos sí cambia mucho: del 77,9 % al 64,7 %.** No es
ruido, es la corrección de lo que §11.c encontró. Antes, una unidad cuyos
beneficiarios estaban todos desvinculados no aparecía en el cruce, así que
sus cupos no entraban al denominador y su baja actividad no bajaba el
resultado. Ahora entran 622 unidades más, con cupo y con poca actividad
reciente, y el porcentaje cae. Las unidades con cupo que no reportan nada
pasan de 876 (39.347 cupos, 35,1 %) a **254 (21.551 cupos, 19,2 %)**, y la
cobertura contra todo el cupo contratado sube del 50,6 % al 52,3 %.

50 unidades quedan por encima del 100 %: un cupo puede ser ocupado por
beneficiarios distintos a lo largo del trimestre. Es rotación, no exceso.

**Lo que no se pudo hacer, y por qué.** La parte de «aunque la UDS ya haya
cerrado» no cambia nada, porque **el censo de unidades no trae unidades
cerradas**: las 4.066 filas de `ICBFCUEUnidadesServicio 08122026.xlsx`
tienen `Estado de la UDS = ACTIVA`, sin una sola excepción. No había nada
que incluir. El generador ahora imprime el reparto de ese campo y avisa
cuando solo hay ACTIVA, para que el día que la fuente traiga unidades
cerradas se note.

Lo que sí existe es el espejo: **464 unidades entregaron valoraciones y no
figuran en el censo activo** —probablemente porque cerraron—, con **13.935
beneficiarios, el 12,6 % del total**. Esos registros ya cuentan en todas
las cifras; lo que no tienen es cupo ni coordenada, así que no se dibujan
en el mapa ni entran en la cobertura por cupo. El tablero lo declara con
una nota propia, *Qué falta en el mapa*, en el semáforo y en el mapa.

**Un fallo que el cambio sacó a la luz.** Al contar todos los registros
aparece un municipio cuyos beneficiarios están **todos** en unidades fuera
del censo: `cobPct()` devuelve `null` y el ranking del mapa reventaba la
pestaña entera con *Cannot read properties of null*. El `null` ya estaba
previsto en el coropleta —se pinta gris y se declara— pero no en el texto.
Arreglado en tres sitios: `p1`, `p2` y `fnum` responden «sin dato» en vez
de romperse, y el ranking separa los territorios sin denominador y los
declara, porque contarlos como cobertura cero sería inventar un
incumplimiento. Es un defecto que estaba latente desde antes; el filtro lo
tapaba.

**El peso del archivo.** 42,2 MB de HTML, 41,6 MB de JSON. Medido: 0,14 s
en leer, **0,67 s en `JSON.parse`**, 238 MB de heap y 358 MB de RSS. Se
abre, pero ya no es un archivo ligero: conviene no abrirlo en equipos con
poca memoria y tenerlo presente si el periodo sigue creciendo.

**La declaración, corregida.** La cabecera decía «solo vinculados: 60.987
de 110.225». Ahora dice la verdad nueva: *toda la población medida:
110.225 niñas y niños (49.238 ya desvinculados), 11.340 gestantes (8.610
desvinculadas)*, y el panel lateral —la única cabecera que sobrevive al
PDF— lo repite completo. El estado de cada registro se guarda en `vi`,
así que el reparto es auditable desde el archivo publicado y se puede
separar el día que se quiera.

**Verificación de la versión pública.** Con todos los registros dentro, el
control de la prueba de anonimización queda perfecto: el build interno
devuelve **400 de 400** documentos de niñas y niños, **400 de 400** de
gestantes y **200 de 200** nombres completos; el público, **0 de 0 de 0**.
La búsqueda encuentra el 100 % de lo que busca cuando el dato está. Ningún
archivo se publicó.

### 11.j Filtro de vinculación en la barra (2026-12-09)

Con `vi` ya en el dato (§11.i), el cuarto selector de la barra: **Toda la
población medida** (por defecto), **Solo vinculados**, **Solo
desvinculados**. Se puebla como los otros tres —contando lo que sobrevive
a los demás filtros, así que el número entre paréntesis es el de lo que de
verdad se va a ver— y se suma a *Limpiar filtros* y al pie que solo
aparece al imprimir, porque un informe filtrado y uno regional no pueden
verse iguales en papel.

La partición es exacta, comprobada en el arnés de render:

| | toda la población | solo vinculados | solo desvinculados |
|---|---|---|---|
| niñas y niños | 110.225 | 60.987 | 49.238 |
| gestantes | 11.340 | 2.730 | 8.610 |

60.987 + 49.238 = 110.225 y 2.730 + 8.610 = 11.340: nadie se pierde y
nadie se cuenta dos veces. Los dos totales coinciden con el reparto que
`procesar_reportes.py` imprime en `estado_nn` / `estado_gs`, que es otra
fuente.

**Lo que costó más que el filtro.** Las 13 pestañas pasan por `idxNN()` y
`idxGS()`, así que todas respondían con tres líneas. La cobertura por
cupos **no**: su numerador viene precalculado por unidad en
`uds.json`. Filtrar por vinculación habría cambiado todo el tablero menos
esa cifra, que seguiría mostrando el total — justo el tipo de
incoherencia silenciosa que este tablero existe para no tener. Así que
`generar_coordenadas_uds.py` ahora parte el numerador: `bt` (todos los
beneficiarios únicos del trimestre) y `btv` (solo los que siguen
vinculados en su última toma, **con la misma definición que `N.vi`**, para
que el filtro y la cobertura hablen de lo mismo). En la plantilla,
`btDe(u)` y `cbDe(u)` eligen el numerador según el filtro, y reemplazan a
`u.bt` y `u.cb` en los seis sitios que los usaban: el total, los grupos
por municipio y por centro zonal, el tooltip del mapa y las dos columnas
de la lista de unidades.

| cobertura, trimestre octubre-diciembre | sobre lo reportado | sobre todo el cupo |
|---|---|---|
| toda la población medida | 64,7 % | 52,3 % |
| solo vinculados | 62,6 % | 50,6 % |
| solo desvinculados | 2,1 % | 1,7 % |

56.765 + 1.873 = 58.638: el numerador también cuadra. Que los
desvinculados aporten solo 1.873 de los 58.638 beneficiarios del
trimestre tiene sentido — la mayoría salió del programa antes de
octubre.

**Y una nota, porque el número se puede leer mal.** Con el filtro puesto
el numerador se parte pero el **denominador no**: un cupo contratado no es
«de vinculados» ni «de desvinculados». Entonces el 62,6 % no es «la
cobertura del programa entre los vinculados», sino **qué parte del cupo
contratado ocupa ese grupo**. El tablero lo dice con una nota propia,
*Cómo leer esta cobertura con el filtro puesto*, que aparece en el
semáforo y en el mapa solo cuando el filtro está activo, y que remite a
quitarlo para la cobertura del programa.

Se retiraron dos campos que había añadido y que al final no usa nadie
(`bv`, `nv`): un campo sin uso en el dato publicado invita a creerlo
significativo.

El arnés de render creció con cinco vistas nuevas —`vinc`, `desvinc`,
`mapavinc`, `mapadesvinc` y `fvin`, esta última la comprobación de la
partición y de los rótulos del selector— y las 12 vistas renderizan en
las tres posiciones del filtro sin excepciones ni mojibake.
