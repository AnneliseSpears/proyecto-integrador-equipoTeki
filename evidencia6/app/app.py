import numpy as np
import pandas as pd
from dash import ALL, Dash, Input, Output, State, ctx, dash_table, dcc, html, no_update

import graficas as g
from datos import (ACCION_PERFIL, COMPONENTES, ESTADOS_WA, GRUPOS, JUGADA, ORDEN_COHORTES, ORDEN_NIVELES, PERFILES,
                   cargar_todo, etiqueta_mes, filtrar, metricas_umbral, ordenar_grupos, que_falta)

D = cargar_todo()
BASE, HOY, PRUEBA, CUENTA_MES = D["base"], D["hoy"], D["prueba"], D["cuenta_mes"]
FICHA = D["ficha"]
CORTES = sorted(BASE["corte"].unique())
COHORTES = [int(c) for c in sorted(BASE["anio_alta"].unique())]
PLANES = sorted(BASE["plan"].dropna().unique())
SEGMENTOS = sorted(BASE["segmento"].dropna().unique())
INDUSTRIAS = sorted(BASE["industria"].dropna().unique())
UMBRAL_MODELO = D["umbral_modelo"]
CORTE_RIESGO = float(HOY.loc[HOY["riesgo_alto"], "score"].min() * 100)
REFERENCIA_CHATS = float(BASE.loc[BASE["churn_60d"] == 0, "n_chats"].median())


def tarjeta_kpi(titulo, id_valor, nota="", clase=""):
    return html.Div([
        html.Div(titulo, className="kpi-titulo"),
        html.Div(id=id_valor, className="kpi-valor" + (" kpi-valor-rojo" if "alerta" in clase else "")),
        html.Div(nota, id=f"{id_valor}-nota", className="kpi-nota"),
    ], className=f"tarjeta kpi {clase}")


def grafica(id_grafica, alto="420px"):
    return html.Div(dcc.Graph(id=id_grafica, style={"height": alto}, config={"displaylogo": False}),
                    className="tarjeta-grafica")


def tabla(id_tabla, columnas, **extra):
    return dash_table.DataTable(
        id=id_tabla, columns=[{"name": c, "id": c} for c in columnas], data=[],
        style_table={"overflowX": "auto"},
        style_header={"backgroundColor": g.TINTA, "color": "white", "fontWeight": "600", "whiteSpace": "normal"},
        style_cell={"fontFamily": g.FUENTE, "fontSize": "13px", "color": g.TINTA, "padding": "6px", "textAlign": "left",
                    "border": f"1px solid {g.BORDE}", "whiteSpace": "normal", "height": "auto", "maxWidth": "260px"},
        **extra,
    )


def encabezado(etiqueta, pregunta):
    return html.Div([html.Div(etiqueta, className="subtitulo-seccion"), html.P(pregunta, className="pregunta")])


def nota(texto):
    return html.P(texto, className="nota")


def registros(df):
    return df.astype(object).where(df.notna(), None).to_dict("records")


def control(etiqueta, componente, ayuda="", id_valor=None):
    hijos = [html.Label(etiqueta, className="etiqueta"), componente]
    if id_valor:
        hijos.append(html.Div(id=id_valor, className="valor-control"))
    if ayuda:
        hijos.append(html.Div(ayuda, className="ayuda"))
    return html.Div(hijos)


barra_lateral = html.Div([
    html.Div("leadsales", className="marca-logo"),
    html.Div("Monitor de adopción y riesgo de churn", className="marca-sub"),
    html.Div("FILTROS", className="seccion-barra"),
    control("Periodo (mes de corte)", dcc.RangeSlider(id="f-periodo", min=0, max=len(CORTES) - 1, step=1,
                                                       value=[0, len(CORTES) - 1],
                                                       marks={i: etiqueta_mes(c)[:3] for i, c in enumerate(CORTES)}),
            "Solo mayo a agosto tienen desenlace a 60 días."),
    control("Cohorte (año de alta)", dcc.Dropdown(id="f-cohorte", options=COHORTES, value=[], multi=True,
                                                  placeholder="Todas las cohortes")),
    control("Plan", dcc.Dropdown(id="f-plan", options=PLANES, value=[], multi=True, placeholder="Todos los planes")),
    control("Segmento", dcc.Dropdown(id="f-segmento", options=SEGMENTOS, value=[], multi=True,
                                     placeholder="Todos los segmentos")),
    control("Industria", dcc.Dropdown(id="f-industria", options=INDUSTRIAS, value=[], multi=True,
                                      placeholder="Todas las industrias")),
    control("WhatsApp Web al cierre", dcc.Dropdown(id="f-wa", options=ESTADOS_WA, value=[], multi=True,
                                                   placeholder="Todos los estados")),
    control("Perfil de adopción (K-Means)", dcc.Dropdown(id="f-perfil", options=PERFILES, value=[], multi=True,
                                                         placeholder="Todos los perfiles"),
            "El perfil solo aplica a las cuentas de hoy. Vacío = todos."),
    html.Div("SIMULACIÓN OPERATIVA", className="seccion-barra"),
    control("Capacidad del equipo (cuentas por semana)",
            dcc.Slider(id="s-capacidad", min=10, max=150, step=5, value=50,
                       marks={10: "10", 50: "50", 100: "100", 150: "150"}),
            "Cuántas cuentas puede revisar Customer Success por semana. Define el tamaño de la lista del mes (K).",
            "v-capacidad"),
    control("Umbral de alerta (probabilidad)",
            dcc.Slider(id="s-umbral", min=0.05, max=0.40, step=0.005, value=round(UMBRAL_MODELO, 3),
                       marks={0.05: "5 %", round(UMBRAL_MODELO, 3): "F2", 0.2: "20 %", 0.3: "30 %", 0.4: "40 %"}),
            "Una cuenta queda en alerta si su probabilidad de cancelar en 60 días es igual o mayor al umbral. "
            "F2 = el umbral elegido en validación.", "v-umbral"),
], className="barra")


resumen = html.Div([
    encabezado("RESUMEN EJECUTIVO", "¿Cómo estamos y qué viene? Lo que ya pasó contra lo que proyecta el modelo."),
    html.Div(id="aviso-resumen"),
    html.Div("Histórico (mayo a agosto, con desenlace)", className="subtitulo-seccion"),
    html.Div([
        tarjeta_kpi("Churn a 60 días", "k-churn", "Cuentas que cancelaron en los 60 días siguientes al cierre"),
        tarjeta_kpi("Tasa mensual de bajas", "k-tasa", "Promedio de bajas del mes / cuentas del mes"),
        tarjeta_kpi("Riesgo con caída de chats", "k-caida", clase="kpi-alerta"),
        tarjeta_kpi("Índice de adopción 5 de 5", "k-indice", "Churn de las cuentas con los 5 componentes"),
    ], className="fila"),
    html.Div("Proyectado (cuentas activas al 31-oct-2026, sin desenlace todavía)", className="subtitulo-seccion"),
    html.Div([
        tarjeta_kpi("Cuentas activas hoy", "k-activas", clase="kpi-proyectado"),
        tarjeta_kpi("Bajas esperadas en 60 días", "k-esperadas", clase="kpi-proyectado"),
        tarjeta_kpi("Cuentas en alerta", "k-alerta", clase="kpi-alerta"),
        tarjeta_kpi("«Atender ya»", "k-atender", "Riesgo alto y cliente valioso", clase="kpi-alerta"),
    ], className="fila"),
    html.Div([grafica("g-hist-proy", "440px")], className="fila"),
    html.Div([
        tarjeta_kpi("Average Precision (prueba)", "k-ap", clase="kpi-proyectado"),
        tarjeta_kpi("ROC-AUC (prueba)", "k-auc"),
        tarjeta_kpi("Bajas detectadas con el umbral", "k-recall"),
        tarjeta_kpi("Calibración (Brier)", "k-brier"),
    ], className="fila"),
    nota("Las métricas del modelo son de la prueba con el corte de agosto (2,079 cuentas, 229 bajas), que el modelo "
         "nunca vio al entrenar. Las del umbral cambian con el control de la barra lateral."),
])

exploracion = html.Div([
    encabezado("EXPLORACIÓN Y DIAGNÓSTICO HISTÓRICO", "Cohortes, uso, fricción en soporte, acompañamiento y "
               "conversaciones. Cada comparación mide la señal al cierre del mes y el churn en los 60 días siguientes."),
    html.Div(id="aviso-exploracion"),
    html.Div([grafica("g-cohortes", "430px"), grafica("g-antiguedad", "430px")], className="fila"),
    html.Div([grafica("g-dias", "400px"), grafica("g-antes", "400px")], className="fila"),
    html.Div([grafica("g-tickets-mes", "380px"), grafica("g-tickets", "380px")], className="fila"),
    html.Div([grafica("g-reuniones-mes", "380px"), grafica("g-reuniones", "380px")], className="fila"),
    html.Div([grafica("g-profundidad", "380px"), grafica("g-motivos", "380px")], className="fila"),
    nota("Tickets = conversaciones de soporte en Intercom ligadas a la cuenta. Reuniones = sesiones de acompañamiento "
         "con el equipo de LeadSales. El equipo elige a quién acompañar, así que la comparación de reuniones no mide si "
         "la reunión retiene."),
])

senales = html.Div([
    encabezado("¿QUÉ ANTICIPA LA BAJA?", "Señales de adopción de funcionalidades (uso) y de canales, medidas ANTES "
               "de la baja, contra las alarmas de contexto (mora y soporte)."),
    html.Div(id="aviso-senales"),
    html.Div([grafica("g-corte", "400px")], className="fila"),
    html.Div([grafica("g-senales", "450px"), grafica("g-indice", "450px")], className="fila"),
    html.Div([grafica("g-canal", "420px")], className="fila"),
    nota("Son asociaciones, no causas. Una caída no garantiza que la cuenta se vaya, pero sí dice a quién mirar primero."),
])

modelo = html.Div([
    encabezado("RESULTADOS DEL MODELO", "Qué tan bien ordena el riesgo, qué tan confiables son sus probabilidades, "
               "qué lo explica y qué perfiles de cuenta encontramos."),
    html.Div([
        html.Div(id="texto-modelo", className="tarjeta texto-largo"),
    ], className="fila"),
    html.Div([grafica("g-captura", "450px")], className="fila"),
    html.Div([grafica("g-calibracion", "400px"), grafica("g-deciles", "400px")], className="fila"),
    html.Div([grafica("g-importancia", "400px"), grafica("g-perfiles", "400px")], className="fila"),
    html.Div([
        html.Div([
            html.Div("Comparación de algoritmos (benchmarks)", className="subtitulo-seccion"),
            nota("Mejor grupo de variables de cada algoritmo · AP = Average Precision · validación con el corte de mayo · "
                 "azar = 0.103. Los dos finalistas también se evaluaron en la prueba de agosto."),
            tabla("t-comparacion", ["Algoritmo", "Variables", "AP entrenamiento", "AP validación", "ROC-AUC validación",
                                    "Brecha", "AP prueba", "ROC-AUC prueba", "Recall prueba"],
                  style_data_conditional=[{"if": {"filter_query": '{Algoritmo} = "Extra Trees"'},
                                           "backgroundColor": g.MARCA_TINTE, "fontWeight": "700"}]),
        ], className="tarjeta", style={"flex": "3", "minWidth": "420px"}),
        html.Div([
            html.Div("¿Se sostiene en otros meses?", className="subtitulo-seccion"),
            nota("Mismo modelo congelado, evaluado en cada corte con desenlace."),
            tabla("t-por-corte", ["Corte", "Cuentas", "Bajas", "AP", "Azar", "ROC-AUC", "Lift top 10 %"]),
            html.Div("Movimiento entre perfiles (mayo → agosto, % de cada fila)", className="subtitulo-seccion",
                     style={"marginTop": "16px"}),
            tabla("t-transicion", ["Perfil en mayo", "Uso estable", "Uso muy bajo o nulo", "Descenso de actividad"]),
        ], className="tarjeta", style={"flex": "2", "minWidth": "320px"}),
    ], className="fila"),
])

COLS_TOPK = ["#", "Grupo", "Account ID", "Plan", "Industria", "Perfil", "Score (%)", "Alerta", "Qué falta",
             "WhatsApp Web", "MRR (USD)", "Ingreso anual en riesgo (USD)"]
priorizacion = html.Div([
    encabezado("PRIORIZACIÓN: ¿A QUIÉN LLAMAMOS PRIMERO?", "La lista del mes según la capacidad del equipo, las "
               "cuentas que no te puedes dar el lujo de perder y la ficha de cada cuenta con lo que empuja su riesgo."),
    html.Div(id="aviso-prioridad"),
    html.Div([
        tarjeta_kpi("Lista del mes (K)", "k-k"),
        tarjeta_kpi("Bajas esperadas dentro de la lista", "k-k-bajas", clase="kpi-proyectado"),
        tarjeta_kpi("«Atender ya» con WhatsApp Web desconectado", "k-wa", "Arreglo técnico rápido", clase="kpi-alerta"),
        tarjeta_kpi("Ingreso anual en riesgo de la lista", "k-ingreso"),
    ], className="fila"),
    html.Div([
        html.Div([
            html.Div("Atender ya", style={"fontWeight": "700", "fontSize": "16px", "color": g.ROJO}),
            nota("Riesgo alto y cliente valioso, ordenadas por ingreso anual en riesgo. Haz clic para abrir la ficha."),
            html.Div(id="tarjetas-atender", className="tarjetas-atender", style={"marginTop": "10px"}),
        ], className="tarjeta", style={"flex": "2", "minWidth": "340px"}),
        html.Div(dcc.Graph(id="g-mapa", style={"height": "460px"}, config={"displaylogo": False}),
                 className="tarjeta-grafica", style={"flex": "3"}),
    ], className="fila"),
    html.Div([
        html.Div([
            html.Label("Ficha de la cuenta", className="etiqueta", style={"marginTop": "0"}),
            dcc.Dropdown(id="ficha-cuenta", options=[], value=None, clearable=False,
                         placeholder="Haz clic en una tarjeta, un punto o una fila"),
            html.Div(id="ficha-detalle", style={"marginTop": "12px"}),
        ], className="tarjeta", style={"flex": "2", "minWidth": "320px"}),
        html.Div([
            dcc.Graph(id="g-explicacion", style={"height": "300px"}, config={"displaylogo": False}),
            dcc.Graph(id="g-ficha", style={"height": "300px"}, config={"displaylogo": False}),
        ], className="tarjeta-grafica", style={"flex": "3"}),
    ], className="fila"),
    html.Div([
        html.Div(id="texto-topk", style={"fontSize": "14px", "marginBottom": "8px"}),
        tabla("t-topk", COLS_TOPK, page_size=12, sort_action="native", export_format="csv", export_headers="display",
              style_data_conditional=[
                  *[{"if": {"filter_query": f'{{Grupo}} = "{gr}"', "column_id": "Grupo"}, "color": c, "fontWeight": "700"}
                    for gr, c in g.COLOR_GRUPO.items()],
                  {"if": {"filter_query": '{Alerta} = "Sí"', "column_id": "Alerta"}, "color": g.ROJO, "fontWeight": "700"},
                  {"if": {"filter_query": '{WhatsApp Web} = "Desconectado"', "column_id": "WhatsApp Web"},
                   "color": g.ROJO, "fontWeight": "600"},
                  {"if": {"state": "active"}, "backgroundColor": g.MARCA_TINTE, "border": f"1px solid {g.MARCA}"},
              ]),
        nota("Orden: score de mayor a menor; en empates, más componentes faltantes y mayor MRR. «Export» descarga la "
             "lista. El score es una probabilidad, no una certeza."),
    ], className="tarjeta", style={"marginBottom": "16px"}),
])

COLS_COMP = ["Account ID", "Plan", "Industria", "Perfil", "Score (%)", "Decil", "Adopción", "Chats del mes",
             "Días activos (%)", "WhatsApp Web", "MRR (USD)"]
acciones = html.Div([
    encabezado("¿QUÉ HACEMOS?", "Centro de adopción: elige el componente que quieres trabajar y obtén cuántas cuentas "
               "no lo cumplen, cuánto riesgo implica, dónde falta más y la lista de la campaña."),
    html.Div([
        html.Div([
            html.Label("Componente de adopción a trabajar", className="etiqueta", style={"marginTop": "0"}),
            dcc.Dropdown(id="componente", options=[{"label": v[0], "value": k} for k, v in COMPONENTES.items()],
                         value="canal", clearable=False),
            html.Div(id="componente-resumen", style={"marginTop": "14px"}),
        ], className="tarjeta", style={"flex": "2", "minWidth": "320px"}),
        html.Div(grafica("g-donde", "360px"), style={"flex": "3", "minWidth": "360px", "display": "flex"}),
    ], className="fila"),
    html.Div([
        html.Div(id="texto-componente", style={"fontSize": "14px", "marginBottom": "8px"}),
        tabla("t-componente", COLS_COMP, page_size=10, sort_action="native", export_format="csv", export_headers="display",
              style_data_conditional=[{"if": {"filter_query": "{Decil} = 1", "column_id": "Score (%)"},
                                       "color": g.ROJO, "fontWeight": "700"}]),
    ], className="tarjeta", style={"marginBottom": "16px"}),
    html.Div([
        html.Div([
            html.Div("Qué hacer con cada perfil de adopción", style={"fontWeight": "700", "marginBottom": "10px"}),
            *[html.Div([html.Span(p, className="pildora", style={"backgroundColor": g.COLOR_PERFIL[p]}),
                        html.Div(ACCION_PERFIL[p], style={"fontSize": "13px", "margin": "6px 0 14px 0"})])
              for p in PERFILES],
        ], className="tarjeta"),
        html.Div([
            html.Div("Qué hacer con cada grupo de prioridad", style={"fontWeight": "700", "marginBottom": "10px"}),
            *[html.Div([html.Span(gr, className="pildora", style={"backgroundColor": g.COLOR_GRUPO[gr]}),
                        html.Div(GRUPOS[gr], style={"fontSize": "13px", "margin": "6px 0 14px 0"})]) for gr in GRUPOS],
        ], className="tarjeta"),
    ], className="fila"),
])


def lista(*items):
    return html.Ul([html.Li(i) for i in items])


acerca = html.Div([
    encabezado("ACERCA DEL MODELO Y DE LOS DATOS", "Qué mide el tablero, cómo se construyó y qué no puede decir."),
    html.Div([
        html.Div([
            html.H3("Qué mide"),
            lista(html.Span([html.B("Pregunta: "), "¿cómo identificar si la baja adopción de funcionalidades y canales "
                             "anticipa la cancelación?"]),
                  html.Span([html.B("Unidad de análisis: "), FICHA["unidad"].lower(), "."]),
                  html.Span([html.B("Horizonte: "), FICHA["horizonte"].lower(), "."]),
                  html.Span([html.B("Población: "), "cuentas activas al cierre con 3 meses completos de historia antes del "
                             "corte. Las cuentas con menos de 3 meses no tienen score."]),
                  html.Span([html.B("Datos: "), "LeadSales v3, de marzo al 31-oct-2026. Mayo a agosto tienen desenlace; "
                             "septiembre y octubre son las cuentas de hoy."])),
            html.H3("Los dos modelos"),
            lista(html.Span([html.B("Score de riesgo (supervisado): "), f"{FICHA['modelo_score']} con "
                             f"{len(FICHA['variables'])} variables de uso. Entrenado con el corte de mayo y probado con "
                             f"agosto: AP {FICHA['ap_prueba']} (azar {FICHA['prevalencia_prueba']}), ROC-AUC "
                             f"{FICHA['roc_auc_prueba']}. Umbral F2 = {FICHA['umbral_f2']}."]),
                  html.Span([html.B("Perfiles de adopción (no supervisado): "), f"{FICHA['modelo_perfiles']} con 4 "
                             f"variables de uso (silueta {FICHA['silueta_perfiles']}). Se forma sin saber quién se fue."]),
                  html.Span([html.B("Cómo se usan aquí: "), "la app carga los dos modelos ya entrenados (archivos .joblib) "
                             "y solo calcula probabilidades y perfiles; nunca reentrena."])),
            html.H3("Por qué este enfoque"),
            lista("Clasificación y no regresión ni supervivencia: la pregunta del negocio es «¿se va o no en los "
                  "próximos 60 días?» y con 8 meses de datos habría muy pocos eventos por periodo para una curva.",
                  "Extra Trees y no Regresión logística: empataron en validación, pero Extra Trees detecta más bajas "
                  "y solo necesita el uso mensual, la fuente más limpia.",
                  "Top-K y no solo umbral: con el umbral F2 una de cada tres cuentas queda en alerta; ordenar por score "
                  "y revisar lo que alcance el equipo es más útil.",
                  "K-Means y no DBSCAN o Ward: asigna al 100 % de las cuentas, es muy estable y sirve para asignar "
                  "cuentas nuevas cada mes."),
        ], className="tarjeta texto-largo"),
        html.Div([
            html.H3("Supuestos y limitaciones"),
            lista("Son asociaciones, no causas. No sabemos todavía si contactar a una cuenta evita su baja; eso pide un "
                  "piloto con grupo de control.",
                  "Discriminación moderada (ROC-AUC 0.68): el score sirve para ordenar, no para afirmar que una cuenta se va.",
                  "Una sola prueba temporal limpia (agosto). En junio y julio el desempeño se parece, pero sus ventanas "
                  "se enciman con las de entrenamiento.",
                  "Solo usamos WhatsApp Web como canal: Instagram, Facebook y la API tienen desconexiones faltantes y "
                  "borrados masivos.",
                  "Cohorte cerrada: la base se achica mes a mes, por eso comparamos tasas y no conteos.",
                  "En las bajas el MRR y las banderas del perfil cambian o faltan después de cancelar; por eso no entran "
                  "a ningún modelo.",
                  "La capacidad real del equipo no está confirmada: por eso es un control que se puede mover.",
                  "Las acciones sugeridas se basan en las acciones de retención que ya usa el equipo KAM."),
            html.H3("Integridad de los datos"),
            lista("La app solo lee archivos procesados de la carpeta data/ y los modelos de models/.",
                  "Ninguna variable usa información posterior al corte; el estado del canal se reconstruye solo con "
                  "eventos anteriores.",
                  "La fecha de baja no viaja a la app: el desenlace solo existe como churn_60d, y vacío en septiembre y "
                  "octubre.",
                  "Un dato vacío nunca se rellena como «sin uso»."),
            html.H3("Cómo usar el tablero"),
            lista("1. Resumen: cómo estamos y qué viene.",
                  "2. Exploración y Señales: qué pasa antes de la baja.",
                  "3. Modelo: qué tan confiable es el score.",
                  "4. Priorización: mueve la capacidad y el umbral, abre la ficha de cada cuenta y exporta la lista.",
                  "5. Qué hacemos: elige un componente y exporta la campaña."),
        ], className="tarjeta texto-largo"),
    ], className="fila"),
])

app = Dash(__name__, title="LeadSales | Adopción y riesgo de churn")
server = app.server

pestanas = dcc.Tabs(id="pestanas", value="resumen", className="pestanas", children=[
    dcc.Tab(label=nombre, value=valor, children=contenido, className="pestana", selected_className="pestana--seleccionada")
    for nombre, valor, contenido in [("Resumen", "resumen", resumen), ("Exploración", "exploracion", exploracion),
                                     ("Señales", "senales", senales), ("Modelo", "modelo", modelo),
                                     ("Priorización", "priorizacion", priorizacion), ("Qué hacemos", "acciones", acciones),
                                     ("Acerca del modelo", "acerca", acerca)]
])

app.layout = html.Div([
    barra_lateral,
    html.Div([
        html.H1("Monitor de adopción y riesgo de churn", className="titulo-app"),
        html.Div([
            html.Span([html.B("Horizonte: "), "baja en los 60 días siguientes al cierre del mes"], className="chip"),
            html.Span([html.B("Unidad: "), "cuenta al cierre de cada mes"], className="chip"),
            html.Span([html.B("Datos: "), "al 31-oct-2026"], className="chip"),
            html.Span([html.B("Modelo: "), "Extra Trees calibrado + K-Means (3 perfiles)"], className="chip"),
        ], className="banda-alcance"),
        pestanas,
    ], className="contenido"),
], className="pagina")

FILTROS = [Input("f-cohorte", "value"), Input("f-plan", "value"), Input("f-segmento", "value"),
           Input("f-industria", "value"), Input("f-wa", "value")]


def aviso(texto):
    return html.Div(texto, className="aviso")


def periodo(rango):
    return CORTES[rango[0]], CORTES[rango[1]]


def k_mensual(capacidad):
    return int(capacidad) * 4


def hoy_filtrado(cohortes, planes, segmentos, industrias, estados, perfiles):
    hoy = filtrar(HOY, cohortes, planes, segmentos, industrias, estados)
    return hoy[hoy["perfil"].isin(perfiles)] if perfiles else hoy


@app.callback(Output("v-capacidad", "children"), Output("v-umbral", "children"),
              Input("s-capacidad", "value"), Input("s-umbral", "value"))
def mostrar_controles(capacidad, umbral):
    k = k_mensual(capacidad)
    return (f"{capacidad} por semana = {k:,} al mes ({k / len(HOY) * 100:.0f} % de la cartera)",
            f"{umbral * 100:.1f} % de probabilidad")


@app.callback(
    Output("aviso-resumen", "children"),
    Output("k-churn", "children"), Output("k-churn-nota", "children"), Output("k-tasa", "children"),
    Output("k-caida", "children"), Output("k-caida-nota", "children"), Output("k-indice", "children"),
    Output("k-activas", "children"), Output("k-activas-nota", "children"),
    Output("k-esperadas", "children"), Output("k-esperadas-nota", "children"),
    Output("k-alerta", "children"), Output("k-alerta-nota", "children"),
    Output("k-atender", "children"), Output("g-hist-proy", "figure"),
    Output("k-ap", "children"), Output("k-ap-nota", "children"), Output("k-auc", "children"), Output("k-auc-nota", "children"),
    Output("k-recall", "children"), Output("k-recall-nota", "children"), Output("k-brier", "children"),
    Output("k-brier-nota", "children"),
    Input("f-periodo", "value"), *FILTROS, Input("f-perfil", "value"), Input("s-umbral", "value"),
)
def actualizar_resumen(rango, cohortes, planes, segmentos, industrias, estados, perfiles, umbral):
    inicio, fin = periodo(rango)
    datos = filtrar(BASE[BASE["corte"].between(inicio, fin)], cohortes, planes, segmentos, industrias, estados)
    hist = datos[datos["churn_60d"].notna()]
    meses = filtrar(CUENTA_MES, cohortes, planes, segmentos, industrias)
    hoy = hoy_filtrado(cohortes, planes, segmentos, industrias, estados, perfiles)
    av = None
    churn = caida = indice = tasa = "—"
    churn_nota, caida_nota = "Cuentas que cancelaron en los 60 días siguientes al cierre", ""
    if hist.empty:
        av = aviso("El periodo o los filtros no tienen cortes con desenlace (mayo a agosto). Amplía la selección.")
    else:
        churn = f"{hist['churn_60d'].mean() * 100:.1f} %"
        churn_nota = f"{int(hist['churn_60d'].sum()):,} bajas en {len(hist):,} casos cuenta-mes"
        con = hist.loc[hist["caida_50"] == 1, "churn_60d"].mean()
        sin = hist.loc[hist["caida_50"] == 0, "churn_60d"].mean()
        if pd.notna(con) and pd.notna(sin) and sin > 0:
            caida, caida_nota = f"{con / sin:.1f}× más", f"{con * 100:.0f} % con caída ≥50 % vs {sin * 100:.0f} % sin caída"
        cinco = hist.loc[hist["indice_adopcion"] == 5, "churn_60d"]
        indice = f"{cinco.mean() * 100:.1f} %" if len(cinco) else "—"
    if not meses.empty:
        t = meses.groupby("mes")["estado_en_mes"].apply(lambda s: (s == "baja_este_mes").mean())
        tasa = f"{t.mean() * 100:.1f} %"
    activas = f"{len(hoy):,}"
    activas_nota = f"{len(hoy) / len(HOY) * 100:.0f} % de la cartera" if len(hoy) else "Sin cuentas con estos filtros"
    esperadas = f"{hoy['score'].sum():,.0f}" if len(hoy) else "—"
    esperadas_nota = (f"{hoy['score'].mean() * 100:.1f} % de churn proyectado (suma de probabilidades)" if len(hoy) else "")
    en_alerta = int((hoy["score"] >= umbral).sum())
    alerta = f"{en_alerta:,}"
    alerta_nota = f"{en_alerta / len(hoy) * 100:.0f} % de las cuentas con score ≥ {umbral * 100:.1f} %" if len(hoy) else ""
    atender = f"{int((hoy['grupo'] == 'Atender ya').sum()):,}"
    m = metricas_umbral(PRUEBA["churn_60d"], PRUEBA["score"], umbral)
    figura = g.fig_historico_proyectado(datos) if not datos.empty else g.figura_vacia("Churn histórico y proyectado")
    return (av, churn, churn_nota, tasa, caida, caida_nota, indice, activas, activas_nota, esperadas, esperadas_nota,
            alerta, alerta_nota, atender, figura,
            f"{FICHA['ap_prueba']:.3f}", f"Azar = {FICHA['prevalencia_prueba']:.2f} · IC 95 %: {FICHA['ap_ic95'][0]:.2f} a "
                                         f"{FICHA['ap_ic95'][1]:.2f}",
            f"{FICHA['roc_auc_prueba']:.3f}", "Discriminación moderada · azar = 0.50",
            f"{m['recall']:.0f} %", f"{m['bajas_detectadas']} de {int(PRUEBA['churn_60d'].sum())} bajas · precisión "
                                    f"{m['precision']:.0f} % · {m['pct_alertas']:.0f} % en alerta",
            f"{FICHA['brier_prueba']:.3f}", "Más bajo es mejor · el modelo trivial da 0.098")


@app.callback(
    Output("aviso-exploracion", "children"),
    Output("g-cohortes", "figure"), Output("g-antiguedad", "figure"), Output("g-dias", "figure"),
    Output("g-antes", "figure"), Output("g-tickets-mes", "figure"), Output("g-tickets", "figure"),
    Output("g-reuniones-mes", "figure"), Output("g-reuniones", "figure"), Output("g-profundidad", "figure"),
    Output("g-motivos", "figure"),
    Input("f-periodo", "value"), *FILTROS,
)
def actualizar_exploracion(rango, cohortes, planes, segmentos, industrias, estados):
    inicio, fin = periodo(rango)
    datos = filtrar(BASE[BASE["corte"].between(inicio, fin)], cohortes, planes, segmentos, industrias, estados)
    meses = filtrar(CUENTA_MES, cohortes, planes, segmentos, industrias)
    if datos.empty or meses.empty:
        vacia = g.figura_vacia("Sin datos")
        return (aviso("No hay cuentas con esos filtros. Amplía la selección."),) + (vacia,) * 10
    av = None if datos["churn_60d"].notna().any() else aviso(
        "El periodo elegido no tiene desenlace a 60 días: incluye algún mes entre mayo y agosto para ver el churn.")
    d = datos.copy()
    d["tickets_grupo"] = pd.cut(d["tickets_panel_3m"], [-1, 0, 2, 5, 1000], labels=["0", "1 a 2", "3 a 5", "6 o más"]).astype(str)
    d["reunion"] = d["con_reunion_3m"].map({0.0: "Sin reunión", 1.0: "Con reunión"})
    d["profundidad"] = pd.cut(d["mensajes_por_chat"], [0, 4, 7, 12, 1e9],
                              labels=["Menos de 4", "4 a 7", "7 a 12", "12 o más"]).astype(str)
    bajas = filtrar(D["uso_antes"], cohortes, planes, segmentos, industrias)
    bajas = bajas[(bajas["fecha_baja"] > inicio) & (bajas["fecha_baja"] <= fin + pd.Timedelta(days=60))]
    return (
        av,
        g.fig_tasa_cohortes(meses),
        g.fig_churn_categoria(d, "cohorte_antiguedad", ORDEN_COHORTES, "Las cuentas más nuevas cancelan más",
                              "Churn a 60 días por antigüedad de la cuenta al cierre del mes",
                              colores={"3 a 6 meses": g.ROJO, "6 a 12 meses": g.MARCA_MEDIA, "1 a 2 años": g.MARCA_MEDIA,
                                       "Más de 2 años": g.MARCA}),
        g.fig_churn_categoria(d, "nivel_adopcion", list(reversed(ORDEN_NIVELES)),
                              "Usar LeadSales menos de 3 de cada 4 días triplica el riesgo",
                              "Churn a 60 días según la proporción de días activos en el mes",
                              colores={"Alta (>75%)": g.MARCA, "Media (25–75%)": g.ROJO, "Baja (<25% de días)": g.ROJO}),
        g.fig_uso_antes(bajas, REFERENCIA_CHATS),
        g.fig_porcentaje_mensual(meses, "n_tickets_soporte",
                                 "Entre {minimo:.0f} % y {maximo:.0f} % de las cuentas abre tickets de soporte cada mes",
                                 "% de cuentas pagadoras con al menos un ticket de Intercom en el mes", "Cuentas con tickets (%)"),
        g.fig_churn_categoria(d, "tickets_grupo", ["0", "1 a 2", "3 a 5", "6 o más"],
                              "Las cuentas que piden ayuda a soporte se van MENOS",
                              "Churn a 60 días según tickets abiertos en los 3 meses previos: pedir ayuda es compromiso, no queja",
                              colores={"0": g.ROJO, "1 a 2": g.MARCA_MEDIA, "3 a 5": g.MARCA, "6 o más": g.MARCA},
                              etiquetas={"0": "0 tickets"}),
        g.fig_porcentaje_mensual(meses, "n_reuniones",
                                 "El acompañamiento con reuniones bajó de {inicio:.0f} % a {fin:.0f} % de las cuentas",
                                 "% de cuentas pagadoras con al menos una reunión con el equipo en el mes",
                                 "Cuentas con reunión (%)"),
        g.fig_churn_categoria(d, "reunion", ["Sin reunión", "Con reunión"],
                              "Con reunión en los últimos 3 meses el churn es apenas menor",
                              "El equipo elige a quién acompañar: esta comparación no mide si la reunión retiene",
                              colores={"Sin reunión": g.MARCA_MEDIA, "Con reunión": g.MARCA}),
        g.fig_churn_categoria(d, "profundidad", ["Menos de 4", "4 a 7", "7 a 12", "12 o más"],
                              "Conversaciones que se quedan en pocos mensajes, más riesgo",
                              "Churn a 60 días según los mensajes por chat del mes",
                              colores={"Menos de 4": g.ROJO, "4 a 7": g.NARANJA, "7 a 12": g.MARCA, "12 o más": g.MARCA}),
        g.fig_motivos(d, D["motivos"]),
    )


@app.callback(
    Output("aviso-senales", "children"), Output("g-corte", "figure"), Output("g-senales", "figure"),
    Output("g-indice", "figure"), Output("g-canal", "figure"),
    Input("f-periodo", "value"), *FILTROS,
)
def actualizar_senales(rango, cohortes, planes, segmentos, industrias, estados):
    inicio, fin = periodo(rango)
    datos = filtrar(BASE[BASE["corte"].between(inicio, fin)], cohortes, planes, segmentos, industrias, estados)
    if datos.empty or datos["churn_60d"].isna().all():
        vacia = g.figura_vacia("Sin desenlace")
        return aviso("Incluye algún mes entre mayo y agosto y revisa los filtros: sin desenlace no hay churn que comparar."), \
            vacia, vacia, vacia, vacia
    return None, g.fig_por_corte(datos), g.fig_senales(datos), g.fig_indice(datos), g.fig_canal(datos)


@app.callback(
    Output("texto-modelo", "children"), Output("g-captura", "figure"), Output("g-calibracion", "figure"),
    Output("g-deciles", "figure"), Output("g-importancia", "figure"), Output("g-perfiles", "figure"),
    Output("t-comparacion", "data"), Output("t-por-corte", "data"), Output("t-transicion", "data"),
    Input("s-capacidad", "value"), Input("s-umbral", "value"),
)
def actualizar_modelo(capacidad, umbral):
    fraccion = min(k_mensual(capacidad) / len(HOY), 1.0)
    m = metricas_umbral(PRUEBA["churn_60d"], PRUEBA["score"], umbral)
    texto = [
        html.B("Cómo leer esta sección. "),
        f"El score es la probabilidad calibrada de que la cuenta cancele en los 60 días siguientes al cierre del mes. "
        f"Lo probamos con el corte de agosto, que el modelo nunca vio: con el umbral de {umbral * 100:.1f} % quedan en "
        f"alerta {m['pct_alertas']:.0f} % de las cuentas y se detectan {m['bajas_detectadas']} de "
        f"{int(PRUEBA['churn_60d'].sum())} bajas (recall {m['recall']:.0f} %, precisión {m['precision']:.0f} %). Como el umbral "
        f"marca a muchas cuentas, recomendamos trabajar con la lista ordenada (top-K) según la capacidad del equipo: "
        f"la curva de abajo muestra cuántas bajas se encuentran con la capacidad que elegiste.",
    ]
    comp = D["comparacion"].rename(columns={
        "algoritmo": "Algoritmo", "bloque": "Variables", "AP_entrenamiento": "AP entrenamiento",
        "AP_validacion": "AP validación", "ROC_AUC_validacion": "ROC-AUC validación", "brecha": "Brecha",
        "AP_prueba": "AP prueba", "ROC_AUC_prueba": "ROC-AUC prueba", "recall_prueba": "Recall prueba"})
    nombres_bloque = {"U": "Uso", "UM": "Uso + mora", "UMC": "Uso + mora + conexión", "UMCS": "Uso + mora + conexión + soporte"}
    comp["Variables"] = comp["Variables"].map(nombres_bloque)
    comp = comp.drop(columns=["n_variables"]).round(3)
    por_corte = D["por_corte"].rename(columns={"corte": "Corte", "cuentas": "Cuentas", "bajas": "Bajas", "azar": "Azar",
                                                "ROC_AUC": "ROC-AUC", "lift top 10 %": "Lift top 10 %"}).round(3)
    transicion = D["transicion"].rename(columns={"perfil en mayo": "Perfil en mayo"})
    return (texto, g.fig_captura(PRUEBA, fraccion, umbral), g.fig_calibracion(PRUEBA), g.fig_deciles(PRUEBA),
            g.fig_importancia(D["importancia"]), g.fig_perfiles(D["perfiles_agosto"]),
            registros(comp), registros(por_corte), registros(transicion))


def tarjetas_atender(hoy, n=8):
    top = ordenar_grupos(hoy[hoy["grupo"] == "Atender ya"]).head(n)
    if top.empty:
        return [html.Div("No hay cuentas en «Atender ya» con estos filtros.", className="nota")]
    tarjetas = []
    for i, f in enumerate(top.itertuples(), start=1):
        falta = [COMPONENTES[c][0] for c in COMPONENTES if getattr(f, f"c_{c}") == 0]
        tarjetas.append(html.Button([
            html.Div([html.Span(f"#{i} ", style={"color": g.ROJO, "fontWeight": "700"}),
                      html.Span(f.account_id, style={"fontWeight": "700"})], style={"fontSize": "14px"}),
            html.Div(f"{f.industria} · {f.plan}", style={"fontSize": "11px", "color": g.GRIS, "margin": "2px 0 6px 0"}),
            html.Div([html.B(f"${f.ingreso_riesgo:,.0f}"), " de ingreso anual en riesgo"], style={"fontSize": "12px"}),
            html.Div(f"MRR ${f.mrr_usd:,.0f} · {f.anios_cliente:.1f} años · score {f.score * 100:.0f} %",
                     style={"fontSize": "11px", "color": g.GRIS}),
            html.Div(f"Le falta: {', '.join(falta) if falta else 'nada (revisar relación)'}",
                     style={"fontSize": "11px", "marginTop": "4px"}),
        ], id={"type": "tarjeta-atender", "index": f.account_id}, n_clicks=0, className="tarjeta-cuenta"))
    return tarjetas


def tabla_topk(lista, umbral):
    return pd.DataFrame({
        "#": lista["posicion"], "Grupo": lista["grupo"], "Account ID": lista["account_id"], "Plan": lista["plan"],
        "Industria": lista["industria"], "Perfil": lista["perfil"], "Score (%)": (lista["score"] * 100).round(1),
        "Alerta": np.where(lista["score"] >= umbral, "Sí", "No"), "Qué falta": lista.apply(que_falta, axis=1),
        "WhatsApp Web": lista["estado_wa"], "MRR (USD)": lista["mrr_usd"].round(0),
        "Ingreso anual en riesgo (USD)": lista["ingreso_riesgo"].round(0),
    }, columns=COLS_TOPK)


@app.callback(
    Output("aviso-prioridad", "children"), Output("k-k", "children"), Output("k-k-nota", "children"),
    Output("k-k-bajas", "children"), Output("k-k-bajas-nota", "children"), Output("k-wa", "children"),
    Output("k-ingreso", "children"), Output("k-ingreso-nota", "children"), Output("tarjetas-atender", "children"),
    Output("g-mapa", "figure"), Output("texto-topk", "children"), Output("t-topk", "data"),
    Output("ficha-cuenta", "options"),
    *FILTROS, Input("f-perfil", "value"), Input("s-capacidad", "value"), Input("s-umbral", "value"),
)
def actualizar_prioridad(cohortes, planes, segmentos, industrias, estados, perfiles, capacidad, umbral):
    hoy = hoy_filtrado(cohortes, planes, segmentos, industrias, estados, perfiles)
    if hoy.empty:
        vacia = g.figura_vacia("Mapa de prioridad")
        return aviso("No hay cuentas activas con esos filtros. Amplía la selección."), "—", "", "—", "", "—", "—", "", \
            [], vacia, "", [], []
    k = k_mensual(capacidad)
    lista = hoy.sort_values("posicion").head(k)
    esperadas_total = hoy["score"].sum()
    fraccion = min(k / len(HOY), 1.0)
    encontradas_prueba = np.cumsum(PRUEBA.sort_values(["score", "account_id"], ascending=[False, True])["churn_60d"].to_numpy())
    en_prueba = int(encontradas_prueba[max(1, int(np.ceil(fraccion * len(PRUEBA)))) - 1])
    atender = hoy[hoy["grupo"] == "Atender ya"]
    texto = [html.B(f"Lista del mes: {len(lista):,} cuentas "), f"de {len(hoy):,} con estos filtros, de mayor a menor riesgo. ",
             f"{int((lista['score'] >= umbral).sum()):,} están en alerta con el umbral actual. Haz clic en una fila para "
             "abrir su ficha."]
    opciones = pd.concat([atender["account_id"], lista["account_id"], hoy["account_id"]]).drop_duplicates().head(600).tolist()
    return (
        None, f"{len(lista):,}", f"{capacidad} por semana × 4 semanas",
        f"{lista['score'].sum():,.0f}",
        f"{lista['score'].sum() / esperadas_total * 100:.0f} % de las {esperadas_total:,.0f} esperadas · en la prueba de "
        f"agosto una lista así encontró {en_prueba} de {int(PRUEBA['churn_60d'].sum())}",
        f"{int((atender['estado_wa'] == 'Desconectado').sum()):,} de {len(atender):,}",
        f"${lista['ingreso_riesgo'].sum():,.0f}", "Score × MRR × 12 de las cuentas de la lista (USD)",
        tarjetas_atender(hoy), g.fig_mapa_prioridad(hoy, D["umbral_valor"], CORTE_RIESGO), texto,
        registros(tabla_topk(lista, umbral)), opciones,
    )


@app.callback(
    Output("ficha-cuenta", "value"),
    Input({"type": "tarjeta-atender", "index": ALL}, "n_clicks"), Input("g-mapa", "clickData"),
    Input("t-topk", "active_cell"), State("t-topk", "derived_viewport_data"),
    prevent_initial_call=True,
)
def abrir_ficha(_clics, punto, celda, filas_visibles):
    origen = ctx.triggered_id
    if isinstance(origen, dict) and origen.get("type") == "tarjeta-atender":
        if not ctx.triggered or not ctx.triggered[0]["value"]:
            return no_update
        return origen["index"]
    if origen == "g-mapa" and punto:
        return punto["points"][0]["customdata"][0]
    if origen == "t-topk" and celda and filas_visibles and celda["row"] < len(filas_visibles):
        return filas_visibles[celda["row"]]["Account ID"]
    return no_update


def es_verdadero(valor):
    return pd.notna(valor) and str(valor).strip().lower() in ("true", "1", "1.0")


@app.callback(
    Output("ficha-detalle", "children"), Output("g-ficha", "figure"), Output("g-explicacion", "figure"),
    Input("ficha-cuenta", "value"), Input("ficha-cuenta", "options"), Input("s-umbral", "value"),
)
def mostrar_ficha(cuenta, opciones, umbral):
    vacia = g.figura_vacia("Chats por mes", "Elige una cuenta")
    if not opciones:
        return nota("Sin cuentas con estos filtros."), vacia, g.figura_vacia("¿Qué empuja su riesgo?", "Elige una cuenta")
    if cuenta is None:
        cuenta = opciones[0]
    fila = HOY[HOY["account_id"] == cuenta]
    if fila.empty:
        return nota("Cuenta no encontrada."), vacia, g.figura_vacia("¿Qué empuja su riesgo?", "Elige una cuenta")
    f = fila.iloc[0]
    indice = fila.index[0]

    def renglon(ok, nombre, detalle):
        return html.Div([
            html.Span("Sí" if ok else "No", style={"display": "inline-block", "width": "32px", "fontWeight": "700",
                                                   "color": g.VERDE if ok else g.ROJO}),
            html.Span(nombre, style={"fontWeight": "600"}), html.Span(f" · {detalle}", style={"color": g.GRIS}),
        ], className="renglon-check")

    faltan = [c for c in COMPONENTES if f[f"c_{c}"] == 0]
    licencias = (f"{int(f['usuarios_registrados'])} de {int(f['usuarios_permitidos'])} licencias usadas"
                 if pd.notna(f.get("usuarios_registrados")) and pd.notna(f.get("usuarios_permitidos")) else "Licencias: sin dato")
    otros = [n for n, c in [("API", "wapi_conectado"), ("Instagram", "instagram_conectado"),
                            ("Facebook", "facebook_conectado")] if es_verdadero(f.get(c))]
    leadbot = ("Leadbot: sin dato" if pd.isna(f.get("leadbot_activo"))
               else "Leadbot activo" if es_verdadero(f.get("leadbot_activo")) else "Leadbot apagado")
    jugadas = [html.Li(JUGADA[c], style={"fontSize": "13px", "marginBottom": "4px"}) for c in faltan[:2]]
    if not jugadas:
        jugadas = [html.Li(ACCION_PERFIL.get(f["perfil"], "Seguimiento normal."), style={"fontSize": "13px"})]
    urgente = f["grupo"] == "Atender ya"
    detalle = html.Div([
        html.Span(f["grupo"], className="pildora", style={"backgroundColor": g.COLOR_GRUPO[f["grupo"]]}),
        html.Div([html.B(cuenta, style={"fontSize": "16px"}), f" · {f['plan']} · {f['industria']} · alta en {int(f['anio_alta'])}"],
                 style={"fontSize": "14px", "marginTop": "8px"}),
        html.Div([f"Posición {int(f['posicion']):,} de {len(HOY):,} · score ",
                  html.B(f"{f['score'] * 100:.1f} %", style={"color": g.ROJO if f["score"] >= umbral else g.TINTA}),
                  f" (decil {int(f['decil_riesgo'])}) · {'en alerta' if f['score'] >= umbral else 'sin alerta'}"],
                 style={"fontSize": "13px", "margin": "4px 0"}),
        html.Div([f"MRR ${f['mrr_usd']:,.0f} · cliente hace {f['anios_cliente']:.1f} años · ",
                  html.B(f"${f['ingreso_riesgo']:,.0f}"), " de ingreso anual en riesgo"], style={"fontSize": "13px"}),
        html.Div([html.B("Acción del grupo: "), GRUPOS[f["grupo"]]], className="caja-accion" + (" caja-urgente" if urgente else "")),
        html.Div(f"Perfil: {f['perfil']} · WhatsApp Web: {f['estado_wa']}", style={"fontSize": "13px", "margin": "4px 0 8px 0"}),
        html.Div(f"Adopción: {int(f['indice_adopcion'])} de 5 componentes", style={"fontWeight": "700", "fontSize": "13px"}),
        *[renglon(f[f"c_{c}"] == 1, n, d) for c, (n, d) in COMPONENTES.items()],
        html.Div(f"Foto al 31-oct: {leadbot} · {licencias} · otros canales: {', '.join(otros) or 'ninguno'}",
                 className="nota", style={"margin": "8px 0"}),
        html.Div("Qué hacer con su adopción", style={"fontWeight": "700", "fontSize": "13px"}),
        html.Ul(jugadas, style={"paddingLeft": "18px", "margin": "4px 0 0 0"}),
    ])
    explicacion = g.fig_explicacion(D["aportes"].loc[indice], f, D["referencia"])
    return detalle, g.fig_ficha(D["historial"], cuenta), explicacion


@app.callback(
    Output("componente-resumen", "children"), Output("g-donde", "figure"), Output("texto-componente", "children"),
    Output("t-componente", "data"),
    Input("componente", "value"), *FILTROS, Input("f-perfil", "value"),
)
def actualizar_componente(componente, cohortes, planes, segmentos, industrias, estados, perfiles):
    nombre, definicion = COMPONENTES[componente]
    col = f"c_{componente}"
    historico = filtrar(BASE[BASE["churn_60d"].notna()], cohortes, planes, segmentos, industrias, estados)
    sin_c = historico.loc[historico[col] == 0, "churn_60d"].mean() * 100
    con_c = historico.loc[historico[col] == 1, "churn_60d"].mean() * 100
    hoy = hoy_filtrado(cohortes, planes, segmentos, industrias, estados, perfiles)
    if hoy.empty:
        return nota("No hay cuentas activas con esos filtros."), g.figura_vacia("¿Dónde falta más?"), "", []
    faltan = hoy[hoy[col] == 0]
    evidencia = (f"Sin este componente, el {sin_c:.1f} % canceló en 60 días; con él, el {con_c:.1f} % "
                 f"({sin_c / con_c:.1f}× más)." if pd.notna(sin_c) and pd.notna(con_c) and con_c > 0
                 else "Sin datos históricos suficientes con estos filtros.")
    resumen_c = html.Div([
        html.Div(definicion, className="nota", style={"fontSize": "13px"}),
        html.Div([html.Span(f"{len(faltan):,}", style={"fontSize": "28px", "fontWeight": "700", "color": g.NARANJA}),
                  f" de {len(hoy):,} cuentas activas no lo cumplen hoy ({len(faltan) / len(hoy) * 100:.0f} %)"],
                 style={"margin": "8px 0 4px 0", "fontSize": "14px"}),
        html.Div(f"{int((faltan['decil_riesgo'] == 1).sum()):,} están en el 10 % de mayor riesgo · "
                 f"{faltan['score'].sum():,.0f} bajas esperadas · MRR involucrado: ${faltan['mrr_usd'].sum():,.0f} USD",
                 style={"fontSize": "13px"}),
        html.Div([html.B("Por qué importa: "), evidencia], style={"fontSize": "13px", "margin": "10px 0"}),
        html.Div([html.B("Qué hacer: "), JUGADA[componente]], className="caja-accion"),
    ])
    lista = faltan.sort_values("posicion")
    tabla_c = pd.DataFrame({
        "Account ID": lista["account_id"], "Plan": lista["plan"], "Industria": lista["industria"], "Perfil": lista["perfil"],
        "Score (%)": (lista["score"] * 100).round(1), "Decil": lista["decil_riesgo"],
        "Adopción": lista["indice_adopcion"].astype(int).astype(str) + " de 5", "Chats del mes": lista["n_chats"],
        "Días activos (%)": (lista["prop_dias_activos"] * 100).round(0), "WhatsApp Web": lista["estado_wa"],
        "MRR (USD)": lista["mrr_usd"].round(0),
    }, columns=COLS_COMP)
    texto = [html.B(f"{len(faltan):,} cuentas sin «{nombre}»"), ": la lista de la campaña, de mayor a menor riesgo."]
    return resumen_c, g.fig_donde_falta(hoy, componente, nombre), texto, registros(tabla_c)


if __name__ == "__main__":
    app.run(debug=False, port=8050)
