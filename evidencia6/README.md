# LeadSales · Monitor de adopción y riesgo de churn

**Evidencia 6 · Equipo Teky**

| Integrante | Matrícula |
|---|---|
| Francesco Ruiz Mosso | A01705988 |
| Miguel Ángel Elizalde López | A01707720 |
| Annelise Spears | A01711835 |
| Arlet Velázquez Piña | A01707077 |

Tec de Monterrey, campus Querétaro · Diciembre 2026

---

## 1. El problema de negocio

LeadSales es un CRM conversacional para PyMEs: sus clientes atienden a sus prospectos por WhatsApp, Instagram, Facebook y Leadbot desde una sola plataforma. Entre marzo y octubre de 2026 se dieron de baja **1,467 de 3,526 cuentas pagadoras (41.6 %)**, a un ritmo constante de entre **6.4 % y 7.9 % de las cuentas cada mes**.

El problema no es solo cuántas se van, sino que **se van sin avisar por los canales que hoy se vigilan**: la mayoría no estaba en mora y muchas nunca abrieron un ticket de soporte. Cuando la cuenta pide la baja, ya es tarde. Customer Success necesita saber **a quién atender, cuándo y con qué acción** antes de que el cliente decida irse.

## 2. Alcance que delimitamos

**Pregunta directiva:** ¿cómo identificar si la baja adopción de funcionalidades y canales anticipa la cancelación?

| Pregunta de decisión | Cómo la contesta el proyecto |
|---|---|
| ¿Qué cuentas priorizar para una intervención preventiva? | Score de riesgo (modelo supervisado) y lista top-K según la capacidad del equipo |
| ¿Cuándo contactar a una cuenta que se deteriora? | Señales de trayectoria al cierre de cada mes: caída de chats, días activos, uso bajo |
| ¿Qué tipo de intervención ofrecer? | Perfiles de adopción (modelo no supervisado) y los cinco componentes de adopción |
| ¿Qué cuentas nuevas necesitan seguimiento? | **No lo cubre**: el modelo necesita 3 meses de historia (lo declaramos como limitación) |

| Definición | Lo que elegimos |
|---|---|
| **Unidad de análisis** | Una cuenta (workspace) al cierre de un mes (*corte*) |
| **Horizonte de predicción** | La cuenta cancela en los **60 días siguientes** al corte |
| **Población** | Cuentas activas al corte, con 3 meses completos de historia antes del corte y antes de cualquier baja |
| **Cortes con desenlace** | Mayo, junio, julio y agosto de 2026 (8,245 casos cuenta-mes) |
| **Cuentas de hoy** | 2,059 cuentas activas al 31-oct-2026, todavía sin desenlace |

Elegimos 60 días y no 30 porque, con datos hasta el 31-oct, 60 días nos deja 4 cortes completos para aprender y probar, y le da al equipo tiempo real para actuar.

**Cómo medimos la adopción.** Para que "baja adopción" no fuera una opinión, la medimos con cinco componentes de sí o no al cierre de cada mes:

| Componente | La cuenta lo cumple si… |
|---|---|
| Uso frecuente | entra al menos 3 de cada 4 días del mes |
| Volumen de conversaciones | tiene 100 chats o más en el mes |
| Uso estable | sus chats no cayeron 50 % o más contra los dos meses previos |
| Conversaciones completas | tiene 7 mensajes o más por chat, en promedio |
| Canal conectado | WhatsApp Web no está desconectado al cierre (o la cuenta usa la API) |

## 3. Resultados principales

- **Sí, la baja adopción anticipa la cancelación, pero la que avisa es la del uso.** Con una caída de 50 % o más en los chats el churn a 60 días es **3.3 veces mayor** (26 % contra 8 %), y el patrón se repite en los cuatro cortes. Con los 5 componentes de adopción el churn es **5.7 %**; con 2 o menos, **26.9 %**.
- **El canal acompaña, pero no adelanta.** Con WhatsApp Web desconectado el churn es 22.0 % contra 6.2 % (3.6 veces), pero agregar el canal **no mejora la predicción**: se apaga junto con el uso. Lo usamos como **diagnóstico** (qué hacer primero), no como predictor.
- **Las alarmas actuales cuentan menos de lo que parece.** La mora duplica el riesgo pero solo aparece en 3.4 % de los casos, y las cuentas que abren tickets se van **menos**: pedir ayuda es una señal de compromiso.
- **El modelo ordena el riesgo.** Extra Trees calibrado, probado con el corte de agosto que nunca vio: AP **0.199** (azar 0.11), ROC-AUC **0.676**, detecta **56 %** de las bajas con su umbral. Revisando el **10 %** de mayor score se encuentran **53 bajas contra 23 al azar (2.3 veces)**; con el 30 %, más de la mitad.
- **Tres perfiles de adopción, tres acciones.** Las cuentas que **van cayendo** cancelan **37.7 %**, casi el doble que las que ya no usan nada (19.5 %) y más de 4 veces que las estables (8.7 %).
- **Para hoy:** de 2,059 cuentas activas se esperan cerca de **217 bajas** en los próximos 60 días. **68 cuentas** son "Atender ya" (riesgo alto y clientes valiosos), y **31 de ellas** empiezan por reconectar WhatsApp Web.

## 4. Estructura de la carpeta

```
evidencia6/
├── README.md                         este documento
├── requirements.txt                  dependencias con versiones exactas
├── data/                             datos limpios y procesados que consume la app
│   ├── README.md                     diccionario de cada archivo
│   ├── base_cortes.csv               una fila por cuenta activa al cierre de cada mes (may–oct)
│   ├── cuenta_mes.csv                meses de cliente pagador (mar–oct) para la exploración
│   ├── uso_antes_baja.csv            uso de las cuentas que cancelaron, alineado al mes de su baja
│   ├── motivos_cancelacion.csv       último motivo de la encuesta de salida por cuenta
│   ├── perfil_activas.csv            foto del perfil de las cuentas activas (solo contexto de la ficha)
│   ├── comparacion_modelos.csv       comparación de los 8 algoritmos
│   ├── desempeno_por_corte.csv       desempeño del modelo congelado en junio, julio y agosto
│   ├── importancia_variables.csv     importancia por permutación
│   ├── perfiles_agosto.csv           churn de cada perfil con su intervalo de confianza
│   └── transicion_perfiles.csv       movimiento entre perfiles de mayo a agosto
├── models/                           artefactos serializados (no se reentrenan en la app)
│   ├── modelo_riesgo.joblib          Extra Trees calibrado + umbral + lista de variables
│   ├── modelo_perfiles.joblib        escalador + K-Means + nombres de los perfiles
│   └── metadata.json                 ficha técnica: horizonte, unidad, métricas e intervalos
├── notebooks/                        proceso analítico reproducible (con salidas)
│   ├── 01_limpieza_y_variables.ipynb
│   ├── 02_eda.ipynb
│   ├── 03_modelo_supervisado.ipynb
│   └── 04_perfiles_kmeans.ipynb
└── app/                              código fuente de la aplicación web
    ├── app.py                        layout y callbacks de Dash
    ├── datos.py                      carga de datos y modelos, inferencia y explicaciones
    ├── graficas.py                   todas las gráficas (Plotly)
    └── assets/estilos.css            hoja de estilos con la paleta de LeadSales
```

Los archivos crudos de LeadSales (versión 3) viven en la carpeta `datos/` de la raíz del repositorio. Solo el cuaderno 01 (y el 03, para las variables de conexión) los lee; **la app nunca los toca**.

## 5. Datos y preparación

| Fuente cruda | Una fila es | Para qué la usamos |
|---|---|---|
| `panel_mensual.csv` | Una cuenta en un mes | Uso (chats, mensajes, días activos), plan, mora, tickets de soporte (Intercom) y reuniones de acompañamiento |
| `perfil_cuentas.csv` | Una cuenta | Fecha de alta y de baja (el desenlace) |
| `cancelaciones.csv` | Una respuesta de la encuesta de salida | Motivo de cancelación |
| `historial_canales_eventos.csv` | Un evento de conexión o desconexión | Estado de WhatsApp Web al cierre de cada mes |

**Reglas de limpieza que seguimos:**

1. **Vacío no es cero.** Si una caída de chats no se puede medir (la cuenta no tenía chats antes), queda vacía; los modelos la imputan con la mediana más un indicador de "faltaba".
2. **Solo meses de cliente pagador.** Quitamos los meses antes del alta y los posteriores a la baja, aunque la cuenta regrese.
3. **Fechas incoherentes fuera.** Tres cuentas tienen la baja antes del alta y no entran a la población.
4. **Extremos se quedan.** Hay cuentas con muchísimos chats (el máximo es casi 10 veces el percentil 99). Son reales, así que usamos árboles y logaritmos en lugar de borrarlas.
5. **Industrias normalizadas.** De 52 escrituras distintas a 21 categorías.

**Control de fuga de información.** Toda variable tiene que existir el día del corte:

| Lo que excluimos | Por qué |
|---|---|
| `estado` y `fecha_baja` | Son el desenlace; solo sirven para crear la etiqueta. La fecha de baja no viaja a la app |
| Banderas de canales y licencias del perfil | Faltan en 94 % de las bajas y en 3 % de las activas: el dato vacío delata la baja |
| MRR del perfil y MRR perdido | Cambian después de cancelar |
| Motivos de cancelación | Se registran después de cancelar |
| Tiempos de respuesta de tickets | Son una foto tomada unas 14 h después de abrir el ticket |
| Eventos de canales posteriores al corte | El estado de WhatsApp Web se reconstruye solo con eventos anteriores (lo comprobamos borrando el futuro y recalculando) |

## 6. Enfoque de modelado

### 6.1 Score de riesgo (supervisado)

**Por qué clasificación.** La decisión del negocio es binaria ("¿se va o no en los próximos 60 días?"). No usamos supervivencia (por ejemplo con `lifelines`) porque con 8 meses de datos y 4 cortes con desenlace habría muy pocos eventos por periodo, y lo que necesita Customer Success es una lista ordenada al cierre de cada mes.

**Validación temporal.** Entrenamos con el corte de **mayo** (60 % entrenamiento, 20 % validación, 20 % calibración) y probamos **una sola vez** con el corte de **agosto**, cuyo desenlace ocurrió después de todo lo usado para construir el modelo. Además hicimos **validación cruzada estratificada de 5 pliegues** dentro del entrenamiento para revisar los hiperparámetros.

**Métrica principal: Average Precision (AP).** Solo ~11 % cancela: un modelo que diga "nadie se va" tiene 89 % de accuracy y no detecta ninguna baja. AP mide qué tan arriba de la lista quedan las cuentas que sí se van, que es justo lo que necesita el equipo.

**Comparación de algoritmos (benchmarks).** Probamos 8 algoritmos con 4 grupos de variables (uso, + mora, + conexión de WhatsApp Web, + soporte). El mejor grupo de cada uno:

| Algoritmo | Variables | AP validación | ROC-AUC validación | Brecha entrenamiento − validación |
|---|---|---|---|---|
| Regresión logística | Uso + mora + conexión + soporte | 0.279 | 0.680 | −0.059 |
| **Extra Trees** | **Solo uso (11)** | **0.278** | 0.660 | 0.023 |
| SVM (RBF) | Solo uso | 0.257 | 0.680 | 0.039 |
| KNN | Todas | 0.245 | 0.682 | 0.755 |
| Random Forest | Todas | 0.238 | 0.678 | 0.313 |
| Bagging | Todas | 0.234 | 0.699 | 0.247 |
| HistGradientBoosting | Todas | 0.221 | 0.692 | 0.331 |
| Árbol de decisión | Uso + mora + conexión | 0.182 | 0.678 | 0.104 |
| *Azar (prevalencia)* | | *0.103* | *0.500* | |

**Por qué Extra Trees.** Quedó empatado con la Regresión logística (la diferencia de AP en la prueba tiene un intervalo de confianza que incluye el 0), así que desempatamos con criterios de operación:

| Criterio | Regresión logística | Extra Trees |
|---|---|---|
| Bajas detectadas en la prueba | 53.7 % | **55.9 %** |
| ROC-AUC en la prueba | 0.659 | **0.676** |
| Datos que necesita | Uso, mora, conexión y soporte | **Solo el uso mensual** |
| Sobreajuste (brecha) | Ninguno | Bajo (0.02), mucho menor que Random Forest o Boosting |

Una baja sin alerta es un cliente que se pierde sin llamada, y depender solo del panel de uso hace al modelo más fácil de mantener si falla el registro de canales, tickets o mora.

**Configuración:** 250 árboles, profundidad máxima 8, hoja mínima 10, pesos de clase balanceados (en lugar de SMOTE, para no inventar cuentas), **calibración sigmoid** (para que un score de 20 % signifique "de cada 100 cuentas así, unas 20 se van") y **umbral por F2** (0.095), que pesa el recall el doble que la precisión.

**Resultados en la prueba de agosto (2,079 cuentas, 229 bajas):**

| Métrica | Valor | Intervalo 95 % (bootstrap) |
|---|---|---|
| Average Precision | 0.199 | 0.165 a 0.244 |
| ROC-AUC | 0.676 | 0.641 a 0.719 |
| Recall con umbral F2 | 55.9 % | 49 % a 63 % |
| Precisión con umbral F2 | 19.3 % | 16 % a 22 % |
| Brier | 0.094 | (el modelo trivial da 0.098) |
| Bajas en el top 10 % | 53 de 229 | al azar: 23 |

El modelo congelado también se sostiene en junio (AP 0.215) y julio (AP 0.202), siempre con el top 10 % concentrando más del doble de bajas que el promedio.

**Explicabilidad.** A nivel general usamos **importancia por permutación**: lo que más pesa es la **caída ≥ 50 % de chats** y la **proporción de días activos**, seguidas del plan y del uso bajo dos meses; el volumen de chats casi no importa. A nivel de cada cuenta, la app recalcula su score cambiando una variable a la vez por el valor típico de la cartera y muestra cuántos puntos de riesgo aporta cada una.

### 6.2 Perfiles de adopción (no supervisado)

Agrupamos las 2,079 cuentas de agosto con 4 variables de uso estandarizadas (nivel, frecuencia, trayectoria y estabilidad de los chats), **sin usar el churn**. Comparamos K-Means (K = 2 a 8), Ward y DBSCAN con reglas fijadas antes de ver el churn: grupo más chico ≥ 5 %, estabilidad (ARI) ≥ 0.60 y mayor silueta.

Elegimos **K-Means con K = 3** (silueta 0.73, ARI 0.99): asigna al 100 % de las cuentas, es el más estable y permite asignar cuentas nuevas cada mes con los mismos centros. DBSCAN tuvo mejor silueta pero dejó 29 % de las cuentas como ruido.

| Perfil | Cuentas (ago) | Cómo usa LeadSales | Churn a 60 días | Acción |
|---|---|---|---|---|
| Uso estable | 1,809 | ~712 chats al mes, activo casi todos los días | 8.7 % | Seguimiento normal |
| Uso muy bajo o nulo | 164 | 0 chats, cuentas antiguas, la mayoría Legacy | 19.5 % | Reactivación o ajuste de plan antes de la renovación |
| Descenso de actividad | 106 | ~144 chats, la mitad de los días, caída fuerte | 37.7 % | Llamada de diagnóstico ya y revisar WhatsApp Web |

## 7. La aplicación

La app está hecha en **Dash** y se organiza en pestañas. Arriba siempre se ve el horizonte (60 días), la unidad (cuenta al cierre del mes), la fecha de los datos y los modelos que usa.

| Pestaña | Qué responde | Qué muestra |
|---|---|---|
| **Resumen** | ¿Cómo estamos y qué viene? | KPIs históricos (churn a 60 días, tasa mensual de bajas, riesgo con caída, índice 5 de 5) contra los proyectados (cuentas activas, bajas esperadas, cuentas en alerta, "Atender ya"), gráfica de churn real contra esperado por el modelo y métricas del modelo (AP, ROC-AUC, recall y Brier) |
| **Exploración** | ¿Qué pasa antes de la baja? | Tasa de bajas por cohorte, churn por antigüedad y por días activos, uso antes de la baja, fricción en soporte (tickets), acompañamiento (reuniones), profundidad de las conversaciones y motivos de cancelación |
| **Señales** | ¿Qué anticipa la baja? | Caída de chats mes a mes, señales de uso, canal y contexto lado a lado, índice de adopción y canal contra uso |
| **Modelo** | ¿Qué tan confiable es el score? | Curva de captura (modelo contra regla simple y azar) con la capacidad elegida, calibración, churn por decil, importancia de variables, perfiles con intervalo de confianza, tabla de benchmarks, desempeño por corte y movimiento entre perfiles |
| **Priorización** | ¿A quién llamamos primero? | Lista top-K del mes, tarjetas "Atender ya", mapa riesgo × valor, y **ficha de cada cuenta** (drill-down): componentes que cumple, qué empuja su riesgo, historial de chats y qué hacer |
| **Qué hacemos** | ¿Con quién y cómo? | Centro de adopción: eliges un componente y obtienes cuántas cuentas no lo cumplen, el riesgo que implica, dónde falta más y la lista exportable de la campaña |
| **Acerca del modelo** | ¿Qué puede y qué no puede decir? | Alcance, enfoque, supuestos, limitaciones e integridad de los datos |

**Controles y por qué existen:**

| Control | Decisión que apoya |
|---|---|
| **Capacidad del equipo (cuentas por semana)** | LeadSales no ha confirmado cuántas cuentas puede revisar Customer Success. Con el slider el equipo ve cuántas entran a la lista del mes (K = capacidad × 4) y cuántas bajas encontraría con esa capacidad |
| **Umbral de alerta** | Con el umbral F2 una de cada tres cuentas queda en alerta. El slider deja ver el intercambio entre detectar más bajas y generar más falsas alarmas |
| **Periodo** | Comparar meses y ver si una señal se repite; septiembre y octubre no tienen desenlace y la app lo avisa |
| **Cohorte (año de alta), plan, segmento e industria** | Ver si una señal se sostiene en un grupo de clientes y armar campañas por tipo de cliente |
| **WhatsApp Web al cierre** | Separar las cuentas cuyo primer paso es técnico (reconectar el canal) |
| **Perfil de adopción** | Elegir el tipo de acción (diagnóstico, reactivación o seguimiento) |
| **Clic en tarjeta, punto o fila** | Abrir la ficha de una cuenta antes de llamarla |
| **Exportar** | Descargar la lista de revisión o de la campaña en CSV |

**Integridad.** La app solo lee los archivos de `data/` y `models/`. Al arrancar carga los dos modelos con `joblib.load` y solo calcula probabilidades (`predict_proba`) y perfiles (`predict`); **nunca reentrena**.

## 8. Tecnologías y por qué las elegimos

| Herramienta | Para qué | Por qué esta y qué cedemos |
|---|---|---|
| **Dash** | Aplicación web | Primero hicimos el tablero en Streamlit y después en Dash. Nos quedamos con Dash porque nos deja acomodar la pantalla como la diseñamos (menú lateral fijo, tarjetas, pestañas) y porque cada callback dice qué filtros (Input) cambian qué parte de la pantalla (Output), así que la app solo recalcula lo necesario. También permite abrir la ficha de una cuenta con un clic y exportar tablas. Lo que cedemos: Dash pide más código que Streamlit para lo mismo |
| **Plotly** | Gráficas interactivas | Detalle al pasar el mouse, zoom y clic en un punto para abrir la ficha; se integra directo con Dash. Altair y Bokeh también son interactivos, pero Plotly es el que Dash usa de forma nativa |
| **Matplotlib** | Gráficas de los cuadernos | Imágenes fijas para documentar el análisis; no se usa en la app porque no permite interacción |
| **pandas / NumPy** | Manipulación de datos | Las mismas funciones construyen las variables en los cuadernos y en la app |
| **scikit-learn** | Modelos, calibración y métricas | Tiene los 8 algoritmos que comparamos, pipelines que aprenden la imputación solo con entrenamiento, calibración (`CalibratedClassifierCV`) e importancia por permutación. No usamos XGBoost ni LightGBM: el boosting de scikit-learn (`HistGradientBoosting`) ya estaba en la comparación, sobreajustó más que Extra Trees y nos ahorra dependencias |
| **SciPy** | Clustering jerárquico (Ward) | Para comparar K-Means contra Ward y ver el dendrograma |
| **joblib** | Serializar los modelos | Guarda el pipeline completo (preparación + modelo + calibración) en un archivo; la app lo carga sin reentrenar. El modelo depende de la versión de scikit-learn, por eso va fija en `requirements.txt` |
| **gunicorn** | Publicar la app en un servidor | Servidor para correr Dash en la nube (por ejemplo en Render) |

No usamos `statsmodels` ni `lifelines`: los intervalos de confianza los sacamos con bootstrap y Wilson, y el enfoque de supervivencia no cabía con tan pocos cortes.

## 9. Supuestos y limitaciones

- **Asociación, no causa.** El modelo dice a quién mirar primero, no que contactar a la cuenta evite la baja. Para saberlo hace falta un piloto con grupo de control.
- **Discriminación moderada** (ROC-AUC 0.68): el score sirve para ordenar, no para afirmar que una cuenta se va.
- **Una sola prueba temporal limpia** (agosto). Junio y julio dan resultados parecidos, pero sus ventanas se enciman con las de entrenamiento.
- **Cuentas nuevas sin score:** el modelo necesita 3 meses de historia.
- **Solo WhatsApp Web como canal:** Instagram, Facebook y la API tienen desconexiones faltantes y borrados masivos.
- **Cohorte cerrada:** la base se achica mes a mes; comparamos tasas, no conteos.
- **Sin MRR confiable en las bajas:** por eso el valor del cliente solo se calcula para las cuentas activas (MRR × meses como cliente).
- **Capacidad real no confirmada:** por eso es un control y no un número fijo.
- **Reuniones con selección:** el equipo elige a quién acompañar, así que esa comparación no mide si la reunión retiene.
- **Datos mensuales:** las alertas son al cierre de cada mes, no diarias.

## 10. Instalación y ejecución local

Requiere Python 3.13 o más reciente. Desde la raíz del repositorio:

```bash
python -m venv .venv
.venv\Scripts\Activate.ps1                  # Windows (PowerShell)
source .venv/bin/activate                   # macOS / Linux
pip install -r evidencia6/requirements.txt
python evidencia6/app/app.py
```

Después abrir **http://127.0.0.1:8050** en el navegador.

**Volver a generar datos y modelos (opcional).** Los archivos de `data/` y `models/` ya vienen listos. Para reproducirlos, abrir los cuadernos de `evidencia6/notebooks/` y correrlos **en orden** (01 → 02 → 03 → 04) desde esa carpeta. En VS Code hace falta el kernel de Jupyter (`pip install ipykernel` si lo pide). Con la misma versión de scikit-learn el modelo sale idéntico.

**Publicarla en la nube (por ejemplo Render).** Comando de construcción `pip install -r evidencia6/requirements.txt` y comando de inicio:

```bash
gunicorn --chdir evidencia6/app app:server
```

## 11. Recomendaciones para LeadSales

1. **Medir la adopción cada cierre de mes** con los cinco componentes, no solo contando canales conectados.
2. **Atender primero las 68 cuentas "Atender ya"** con su ficha del tablero; 31 empiezan por reconectar WhatsApp Web, que es lo más rápido y barato.
3. **Trabajar el componente que le falta a cada cuenta** con la lista exportable del centro de adopción.
4. **Hacer un piloto con grupo de control:** dividir al azar el top de riesgo de cada mes y comparar la retención a 60 días. Es la única forma de pasar de "podemos detectar" a "podemos retener".
5. **Vigilar el modelo:** si el AP o las bajas encontradas en el top 10 % bajan dos meses seguidos, hay que reentrenar con los cortes nuevos.
6. **Mejorar el registro de canales** (Instagram, Facebook y API) y de las acciones del equipo KAM para poder probar si suman a la predicción.

## 12. Cómo trabajamos como equipo

- Cada tarea se trabaja en una rama con prefijo de área (`ux/`, `ui/`, `app/`, `docs/`) y entra a `main` con un Pull Request revisado por otro integrante.
- Los mensajes de commit empiezan con un verbo en presente y dicen qué cambió (por ejemplo: `Agrega cuaderno de perfiles de adopción`).
- Antes de trabajar siempre hacemos `git pull`.
