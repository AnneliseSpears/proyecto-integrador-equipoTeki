"""Tablero en Dash: Monitor de adopción y riesgo de churn de LeadSales (Equipo Teky).

Responde la pregunta directiva: ¿la baja adopción de funcionalidades y canales anticipa la cancelación?
La historia se cuenta en 4 actos:
    Acto 1 · ¿Hay un problema?        cuántas cuentas cancelan y cuánto pesa la caída de uso
    Acto 2 · ¿Qué lo anticipa?         señales de uso, canal y contexto, e índice de adopción (0 a 5)
    Acto 3 · ¿Quién está en riesgo hoy? lista de prioridad con el score del modelo y ficha de cada cuenta
    Acto 4 · ¿Qué hacemos?             centro de adopción: qué componente trabajar, con quién y cómo

Cómo correrlo (desde la carpeta del proyecto, con el entorno activado):
    python dash/app.py        y abrir http://127.0.0.1:8050

Datos (carpeta datos/):
    panel_mensual.csv, perfil_cuentas.csv, cancelaciones.csv, historial_canales_eventos.csv
    scores_modelo_hoy.csv  score de riesgo y perfil de adopción de cada cuenta al 31-oct-2026
Modelos (carpeta modelos/): modelo de riesgo y perfiles ya entrenados, y su ficha técnica (metadata.json).
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from dash import ALL, Dash, Input, Output, State, ctx, dash_table, dcc, html, no_update

# =============================================================================
# 1. Paleta y estilos (la misma del prototipo de Figma)
#    60 % fondo neutro · 30 % marca · 10 % acento (solo acciones)
#    rojo, naranja y verde solo con su significado (riesgo, atención, éxito)
# =============================================================================
FONDO = "#F5F6FA"
SUPERFICIE = "#FFFFFF"
MARCA = "#4145E3"
MARCA_MEDIA = "#7C7FEA"   # tono intermedio de la marca: visible sobre blanco (no se pierde como un tinte claro)
MARCA_TINTE = "#E4E5FB"
ACENTO = "#E3DE41"
TINTA = "#202B37"         # texto principal y también barras de error / líneas de referencia (alto contraste)
GRIS = "#637083"
BORDE = "#E1E4EC"
ROJO = "#DC2626"
ADVERTENCIA = "#C2410C"
VERDE = "#16A34A"
FUENTE = "Inter, Segoe UI, Helvetica, Arial, sans-serif"

COLOR_PERFIL = {"Descenso de actividad": ROJO, "Uso muy bajo o nulo": ADVERTENCIA, "Uso estable": MARCA}
ACCION_PERFIL = {
    "Descenso de actividad": "Primera prioridad: llamada de diagnóstico y revisar WhatsApp Web.",
    "Uso muy bajo o nulo": "Reactivación o ajuste de plan antes de su renovación.",
    "Uso estable": "Seguimiento normal; atender solo si entra al decil 1 o desconecta el canal.",
}

# Grupos de prioridad: color y qué hacer con cada uno
GRUPOS = {
    "Atender ya": (ROJO, "Riesgo alto y cliente valioso. Llamada del responsable de la cuenta esta semana: "
                         "revisar qué cambió y cerrar un plan de acción con fecha."),
    "Recuperar": (ADVERTENCIA, "Riesgo alto. Trabajar el componente de adopción que le falta (Acto 4)."),
    "Cuidar": (MARCA, "Cliente valioso con riesgo bajo. Seguimiento de relación y oportunidades de crecimiento."),
    "Monitorear": ("#8A93A6", "Riesgo bajo. Revisión mensual en el tablero."),
}
ORDEN_GRUPO = {g: i for i, g in enumerate(GRUPOS)}

ESTILO_PAGINA = {"display": "flex", "fontFamily": FUENTE, "backgroundColor": FONDO, "minHeight": "100vh"}
ESTILO_BARRA = {"width": "260px", "flexShrink": "0", "backgroundColor": SUPERFICIE, "padding": "24px 18px",
                "borderRight": f"1px solid {BORDE}", "position": "sticky", "top": "0", "height": "100vh",
                "overflowY": "auto", "boxSizing": "border-box"}
ESTILO_CONTENIDO = {"flex": "1", "padding": "24px 28px", "minWidth": "0"}
ESTILO_FILA = {"display": "flex", "gap": "16px", "marginBottom": "16px", "flexWrap": "wrap"}
ESTILO_TARJETA = {"backgroundColor": SUPERFICIE, "border": f"1px solid {BORDE}", "borderRadius": "12px",
                  "padding": "16px", "flex": "1", "minWidth": "0"}
ESTILO_ETIQUETA = {"fontWeight": "600", "fontSize": "13px", "color": TINTA, "display": "block",
                   "marginTop": "14px", "marginBottom": "4px"}
ESTILO_AVISO = {"backgroundColor": SUPERFICIE, "color": TINTA, "padding": "12px 16px",
                "border": f"1.5px solid {ADVERTENCIA}", "borderLeft": f"6px solid {ADVERTENCIA}",
                "borderRadius": "8px", "marginBottom": "16px", "fontWeight": "600"}
ESTILO_NAV = {"display": "block", "padding": "8px 10px", "borderRadius": "6px", "color": TINTA,
              "fontSize": "14px", "textDecoration": "none"}

# =============================================================================
# 2. Datos
# =============================================================================
RAIZ = Path(__file__).parent.parent
CARPETA_DATOS = RAIZ / "datos"
CARPETA_MODELOS = RAIZ / "modelos"
CORTE_DATOS = pd.Timestamp("2026-10-31")
HORIZONTE_DIAS = 60
PRIMER_CORTE = pd.Timestamp("2026-05-01")
UMBRAL_MODELO = 0.095   # umbral de alerta del modelo de riesgo (elegido con F2)
FUENTE_DATOS = "Fuente: datos v3 de LeadSales (panel mensual, perfil y canales), corte 31-oct-2026."

MESES_ES = {1: "Ene", 2: "Feb", 3: "Mar", 4: "Abr", 5: "May", 6: "Jun",
            7: "Jul", 8: "Ago", 9: "Sep", 10: "Oct", 11: "Nov", 12: "Dic"}
NOMBRES_MOTIVOS = {"H2_technical_issues": "Problemas técnicos", "H4_lack_of_results": "No ve resultados",
                   "H5_high_pricing": "Precio alto", "H6_plan_fit": "El plan no se ajusta",
                   "H8_business_pause": "Pausa del negocio", "OTHER": "Otro motivo"}
ORDEN_NIVELES = ["Baja (<25% de días)", "Media (25–75%)", "Alta (>75%)"]

# Componentes de adopción: cada uno es una pregunta de sí o no al cierre del mes.
# Los umbrales salen del EDA (cuartiles y quintiles de uso) y se validaron contra el churn a 60 días.
COMPONENTES = {
    "frecuente": ("Uso frecuente", "Usa LeadSales al menos 3 de cada 4 días del mes"),
    "volumen": ("Volumen de conversaciones", "100 chats o más en el mes"),
    "estable": ("Uso estable", "Sin caída ≥50 % de chats contra los 2 meses previos"),
    "profundidad": ("Conversaciones completas", "7 mensajes o más por chat, en promedio"),
    "canal": ("Canal conectado", "WhatsApp Web no está desconectado al cierre (o la cuenta usa la API)"),
}
# Qué hacer cuando falta cada componente (basado en las acciones del equipo KAM de LeadSales)
JUGADA = {
    "frecuente": "Hábito de uso: sesión de 30 min con el equipo de ventas para trabajar sus pendientes en "
                 "LeadSales todos los días, y revisión a las 2 semanas.",
    "volumen": "Más conversaciones: revisar que sus fuentes de leads (Facebook, Instagram, anuncios) estén "
               "conectadas y ofrecer plantillas o Lead Agent para reactivar contactos.",
    "estable": "Diagnóstico de la caída: llamada esta semana («¿qué cambió en tu operación?»). Si es una pausa "
               "del negocio, ofrecer pausar la cuenta en lugar de cancelarla.",
    "profundidad": "Seguimiento completo: capacitación en embudos, respuestas rápidas y Leadbot para que las "
                   "conversaciones no se queden en el primer mensaje.",
    "canal": "Soporte técnico el mismo día: reconectar WhatsApp Web (código QR) y revisar el teléfono vinculado. "
             "Es la acción más rápida y barata.",
}

INDUSTRIAS = {
    "Inmobiliaria": "Inmobiliaria y bienes raíces",
    "realestateeinmobiliaria": "Inmobiliaria y bienes raíces",
    "Real estate e inmobiliaria": "Inmobiliaria y bienes raíces",
    "Real Estate e Inmobiliaria": "Inmobiliaria y bienes raíces",
    "Real state": "Inmobiliaria y bienes raíces",
    "saludymedicina": "Servicios de salud y Bienestar",
    "Salud y medicina": "Servicios de salud y Bienestar",
    "Salud y Medicina": "Servicios de salud y Bienestar",
    "Salud y bienestar": "Servicios de salud y Bienestar",
    "Salones de belleza": "Servicios de salud y Bienestar",
    "ecommerce": "Ecommerce",
    "E-commerce": "Ecommerce",
    "serviciosprofesionales": "Servicios profesionales, técnicos y de consultoría",
    "Servicios profesionales": "Servicios profesionales, técnicos y de consultoría",
    "Servicios Profesionales": "Servicios profesionales, técnicos y de consultoría",
    "automotriz": "Automotriz",
    "educacin": "Servicios educativos",
    "Educación": "Servicios educativos",
    "viajesyturismo": "Hotelería, Turismo y Restaurantes",
    "Viajes y turismo": "Hotelería, Turismo y Restaurantes",
    "Tourism": "Hotelería, Turismo y Restaurantes",
    "Turismo": "Hotelería, Turismo y Restaurantes",
    "Restauración y alimentos": "Hotelería, Turismo y Restaurantes",
    "finanzasybanca": "Servicios financieros y Seguros",
    "Finanzas y banca": "Servicios financieros y Seguros",
    "Finance": "Servicios financieros y Seguros",
    "agenciasyconsultoria": "Agencias y Consultoría",
    "Agencias y consultoria": "Agencias y Consultoría",
    "Tecnología": "Informática y Software",
    "Entretenimiento": "Arte, Cultura, Deportes y Entretenimiento",
    "Otro": "Otra / no declarada",
    "No declarada": "Otra / no declarada",
}


def etiqueta_mes(fecha):
    return f"{MESES_ES[fecha.month]} {fecha.year}"


def estado_whatsapp(eventos, cortes):
    """Estado de WhatsApp Web al cierre de cada mes (mismas reglas del análisis exploratorio):
    solo eventos hasta el corte; una desconexión de menos de 24 h queda como desconocida (parpadeo técnico);
    conecta y desconecta en el mismo instante = desconocido; sin eventos = no usa WhatsApp Web (por ejemplo, API)."""
    wa = eventos[eventos["canal"] == "whatsapp_web"].copy()
    wa["fecha_hora"] = pd.to_datetime(wa["fecha_hora"], utc=True).dt.tz_localize(None).astype("datetime64[ns]")
    wa["valor"] = wa["evento"].map({"conecta": 1, "conectado_al_inicio": 1, "desconecta": 0})
    wa = wa.groupby(["account_id", "fecha_hora"], as_index=False)["valor"].agg(["min", "max"])
    wa["valor"] = np.where(wa["min"] == wa["max"], wa["min"], -1)
    wa = wa.sort_values("fecha_hora")[["account_id", "fecha_hora", "valor"]]

    consulta = cortes.drop_duplicates().copy()
    consulta["limite"] = (consulta["corte"] + pd.Timedelta(days=1)).astype("datetime64[ns]")
    consulta = consulta.sort_values("limite")
    ultimo = pd.merge_asof(consulta, wa, left_on="limite", right_on="fecha_hora", by="account_id")
    reciente = (ultimo["limite"] - ultimo["fecha_hora"]) < pd.Timedelta(hours=24)
    ultimo["estado_wa"] = np.select(
        [ultimo["valor"].isna(), ultimo["valor"] == -1, ultimo["valor"] == 1, reciente],
        ["Sin WhatsApp Web", "Desconocido", "Conectado", "Desconocido"],
        default="Desconectado",
    )
    return ultimo[["account_id", "corte", "estado_wa"]]


def cargar(carpeta):
    """Lee los CSV y arma: base (cuenta × mes de corte), historial de chats, bajas, motivos y foto del perfil.
    Corre una sola vez, al arrancar la aplicación."""
    panel = pd.read_csv(carpeta / "panel_mensual.csv", parse_dates=["mes"])
    perfil = pd.read_csv(carpeta / "perfil_cuentas.csv", parse_dates=["fecha_inicio", "fecha_baja"])
    cancelaciones = pd.read_csv(carpeta / "cancelaciones.csv", parse_dates=["fecha"])
    eventos = pd.read_csv(carpeta / "historial_canales_eventos.csv")

    panel = panel.sort_values(["account_id", "mes"]).reset_index(drop=True)
    panel["industria"] = panel["industria"].replace(INDUSTRIAS).fillna("Otra / no declarada")
    panel = panel.merge(perfil[["account_id", "fecha_inicio", "fecha_baja"]], on="account_id", how="left")

    # Ventana de 3 meses completos y caída de chats contra el promedio de los 2 meses previos
    por_cuenta = panel.groupby("account_id")
    previo_1, previo_2 = por_cuenta["mes"].shift(1), por_cuenta["mes"].shift(2)
    consecutivos = (previo_1 == panel["mes"] - pd.DateOffset(months=1)) & (previo_2 == panel["mes"] - pd.DateOffset(months=2))
    previos_activos = (por_cuenta["estado_en_mes"].shift(1) == "activa") & (por_cuenta["estado_en_mes"].shift(2) == "activa")
    panel["ventana_completa"] = consecutivos & previos_activos & (panel["fecha_inicio"] <= panel["mes"] - pd.DateOffset(months=2))
    panel["chats_base"] = (por_cuenta["n_chats"].shift(1) + por_cuenta["n_chats"].shift(2)) / 2
    medible = panel["ventana_completa"] & (panel["chats_base"] > 0)
    cociente = panel["n_chats"] / panel["chats_base"]
    panel["variacion_chats"] = np.where(medible, (cociente - 1) * 100, np.nan)
    panel["caida_50"] = np.where(medible, (cociente <= 0.5).astype(float), np.nan)

    panel["prop_dias_activos"] = panel["dias_activos"] / panel["mes"].dt.days_in_month
    panel["nivel_adopcion"] = pd.cut(panel["prop_dias_activos"], bins=[-0.01, 0.25, 0.75, 1.01],
                                     labels=ORDEN_NIVELES).astype(str)
    por_cuenta = panel.groupby("account_id")
    dias_previo = por_cuenta["prop_dias_activos"].shift(1)
    panel["uso_bajo_2m"] = np.where(panel["ventana_completa"],
                                    ((panel["prop_dias_activos"] < 0.5) & (dias_previo < 0.5)).astype(float), np.nan)
    panel["mora"] = panel["en_morosidad"].astype(float)
    tickets_3m = panel["n_tickets_soporte"] + por_cuenta["n_tickets_soporte"].shift(1) + por_cuenta["n_tickets_soporte"].shift(2)
    panel["tickets_3m"] = np.where(panel["ventana_completa"], (tickets_3m > 0).astype(float), np.nan)
    panel["mensajes_por_chat"] = panel["n_mensajes"] / panel["n_chats"].replace(0, np.nan)

    # Base: cuentas activas al cierre de cada mes, con 3 meses de historial y antes de su baja
    base = panel[(panel["estado_en_mes"] == "activa") & panel["ventana_completa"] & (panel["mes"] >= PRIMER_CORTE)].copy()
    base["corte"] = base["mes"] + pd.offsets.MonthEnd(0)
    base = base[base["fecha_baja"].isna() | (base["fecha_baja"] > base["corte"])]
    fin_ventana = base["corte"] + pd.Timedelta(days=HORIZONTE_DIAS)
    cancelo = (base["fecha_baja"] > base["corte"]) & (base["fecha_baja"] <= fin_ventana)
    base["churn_60d"] = np.where(fin_ventana <= CORTE_DATOS, cancelo.astype(float), np.nan)

    base = base.merge(estado_whatsapp(eventos, base[["account_id", "corte"]]), on=["account_id", "corte"], how="left")
    base["wa_desconectado"] = base["estado_wa"].map({"Desconectado": 1.0, "Conectado": 0.0})

    # Componentes de adopción (1 = la cuenta lo cumple al cierre del mes)
    base["c_frecuente"] = (base["prop_dias_activos"] >= 0.75).astype(int)
    base["c_volumen"] = (base["n_chats"] >= 100).astype(int)
    base["c_estable"] = (base["caida_50"] == 0).astype(int)          # sin dato de caída (sin chats previos) = no cumple
    base["c_profundidad"] = (base["mensajes_por_chat"] >= 7).astype(int)
    base["c_canal"] = (base["estado_wa"] != "Desconectado").astype(int)
    base["indice_adopcion"] = base[[f"c_{c}" for c in COMPONENTES]].sum(axis=1)
    base["grupo_indice"] = pd.cut(base["indice_adopcion"], bins=[-1, 2, 3, 4, 5],
                                  labels=["0 a 2 de 5", "3 de 5", "4 de 5", "5 de 5"]).astype(str)

    # Historial de chats por mes (para la ficha de cada cuenta)
    historial = panel.loc[panel["estado_en_mes"].isin(["activa", "baja_este_mes"]),
                          ["account_id", "mes", "n_chats", "dias_activos"]]

    # Actividad en los meses previos a la baja
    con_baja = panel[panel["fecha_baja"].notna() & panel["estado_en_mes"].isin(["activa", "baja_este_mes"])].copy()
    mes_baja = con_baja["fecha_baja"].dt.to_period("M")
    con_baja["meses_antes"] = (mes_baja.dt.year - con_baja["mes"].dt.year) * 12 + (mes_baja.dt.month - con_baja["mes"].dt.month)
    antes_baja = con_baja[con_baja["meses_antes"].between(0, 4)]

    motivos = cancelaciones.sort_values("fecha").drop_duplicates("account_id", keep="last")[["account_id", "motivo_normalizado"]]
    motivos["motivo"] = motivos["motivo_normalizado"].map(NOMBRES_MOTIVOS).fillna("Otro motivo")

    # Foto del perfil al 31-oct: SOLO para cuentas activas (en las bajas esos campos vienen vacíos y delatan el
    # desenlace; por eso nunca se usan como predictores, solo como contexto de la ficha).
    foto = perfil.loc[perfil["estado"] == "activa", ["account_id", "leadbot_activo", "usuarios_registrados",
                                                     "usuarios_permitidos", "wapi_conectado", "instagram_conectado",
                                                     "facebook_conectado", "antiguedad_dias"]]
    return base, historial, antes_baja, motivos, foto


def cargar_scores(carpeta, base):
    """Resultados del modelo de riesgo (score y perfil). Si el archivo no existe, la sección del Acto 3 avisa."""
    ruta = carpeta / "scores_modelo_hoy.csv"
    if not ruta.exists():
        return None
    scores = pd.read_csv(ruta, parse_dates=["corte"])
    return scores.rename(columns={"segmento": "perfil"})[["account_id", "score", "decil_riesgo", "perfil"]]


def cargar_ficha_modelo(carpeta):
    """Ficha técnica del modelo de riesgo (archivo modelos/metadata.json)."""
    ruta = carpeta / "metadata.json"
    if not ruta.exists():
        return None
    return json.loads(ruta.read_text(encoding="utf-8"))


base, historial, antes_baja, motivos, foto = cargar(CARPETA_DATOS)
CORTES = sorted(base["corte"].unique())
TODAS_INDUSTRIAS = sorted(base["industria"].unique())
ESTADOS_WA = ["Conectado", "Desconectado", "Sin WhatsApp Web", "Desconocido"]
SCORES = cargar_scores(CARPETA_DATOS, base)
FICHA_MODELO = cargar_ficha_modelo(CARPETA_MODELOS)

# Cuentas de HOY (corte 31-oct): base del último corte + score + foto del perfil
HOY = base[base["corte"] == base["corte"].max()].copy()
if SCORES is not None:
    HOY = HOY.merge(SCORES, on="account_id", how="left")
else:
    HOY = HOY.assign(score=np.nan, decil_riesgo=np.nan, perfil="Sin perfil")
HOY = HOY.merge(foto, on="account_id", how="left")
HOY["faltan"] = len(COMPONENTES) - HOY["indice_adopcion"]

# Prioridad = riesgo × valor del cliente.
#   Valor acumulado = MRR × meses como cliente: junta cuánto paga y cuánto tiempo lleva (fidelidad).
#   Cliente valioso = 25 % de la cartera con mayor valor acumulado. Riesgo alto = deciles 1 y 2 del score.
#   Ingreso anual en riesgo = score × MRR × 12: lo que se espera perder si no se actúa; ordena dentro de cada grupo.
HOY["anios_cliente"] = HOY["antiguedad_dias"] / 365.25
HOY["valor_acumulado"] = HOY["mrr_usd"] * HOY["antiguedad_dias"] / 30.44
UMBRAL_VALOR = float(HOY["valor_acumulado"].quantile(0.75))
HOY["riesgo_alto"] = HOY["decil_riesgo"] <= 2
HOY["valioso"] = HOY["valor_acumulado"] >= UMBRAL_VALOR
HOY["grupo"] = np.select(
    [HOY["riesgo_alto"] & HOY["valioso"], HOY["riesgo_alto"], HOY["valioso"]],
    ["Atender ya", "Recuperar", "Cuidar"], default="Monitorear")
HOY["ingreso_riesgo"] = HOY["score"] * HOY["mrr_usd"] * 12

# Churn histórico (may–ago) con y sin cada componente: respalda la acción de cada componente
CON_DESENLACE = base[base["churn_60d"].notna()]


# =============================================================================
# 3. Gráficas: título que enuncia la conclusión, subtítulo, fuente y etiquetado directo
# =============================================================================
def envolver(texto, n):
    """Parte un texto en renglones de máximo n caracteres (Plotly no ajusta los títulos solo)."""
    renglones, actual = [], ""
    for palabra in texto.split():
        if actual and len(actual) + len(palabra) + 1 > n:
            renglones.append(actual)
            actual = palabra
        else:
            actual = f"{actual} {palabra}".strip()
    return renglones + ([actual] if actual else [])


def estilo(fig, titulo, subtitulo, fuente=FUENTE_DATOS, alto=None, ancho=58):
    """Formato común: la conclusión como título, un subtítulo gris, la fuente abajo y sin leyenda
    (las series se nombran directamente sobre la gráfica). ancho = caracteres por renglón del título."""
    r_titulo, r_sub = envolver(titulo, ancho), envolver(subtitulo, int(ancho * 1.4))
    r_fuente = envolver(fuente, int(ancho * 1.6))
    texto = ("<br>".join(f"<b>{r}</b>" for r in r_titulo) + "<br>"
             + "<br>".join(f"<span style='font-size:12px;color:{GRIS}'>{r}</span>" for r in r_sub))
    arriba = 24 + 22 * len(r_titulo) + 17 * len(r_sub)
    abajo = 62 + 14 * len(r_fuente)
    fig.update_layout(
        title=dict(text=texto, x=0, xanchor="left", y=1, yanchor="top", pad=dict(t=12), font=dict(size=16, color=TINTA)),
        margin=dict(l=10, r=40, t=arriba, b=abajo), showlegend=False,
        plot_bgcolor=SUPERFICIE, paper_bgcolor=SUPERFICIE, font=dict(family=FUENTE, color=TINTA, size=12),
        hoverlabel=dict(bgcolor=SUPERFICIE, font=dict(family=FUENTE, color=TINTA)),
    )
    fig.add_annotation(text="<br>".join(r_fuente), x=0, y=0, xref="paper", yref="paper", yanchor="top",
                       yshift=-48, showarrow=False, xanchor="left", align="left", font=dict(size=11, color=GRIS))
    fig.update_xaxes(gridcolor=BORDE, zeroline=False, automargin=True, linecolor=BORDE)
    fig.update_yaxes(gridcolor=BORDE, zeroline=False, automargin=True, linecolor=BORDE)
    if alto:
        fig.update_layout(height=alto)
    return fig


def figura_vacia(titulo, mensaje="Sin datos para los filtros seleccionados"):
    fig = go.Figure()
    fig.add_annotation(text=mensaje, x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False,
                       font=dict(size=14, color=GRIS))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return estilo(fig, titulo, "Amplía la selección de filtros")


def fig_por_corte(df):
    """Acto 1: churn a 60 días con y sin caída de chats, mes por mes."""
    d = df[df["churn_60d"].notna()].dropna(subset=["caida_50"])
    if d.empty or d["caida_50"].nunique() < 2:
        return figura_vacia("La caída de chats y el churn")
    t = d.groupby(["corte", "caida_50"])["churn_60d"].mean().unstack() * 100
    meses = [etiqueta_mes(c) for c in t.index]
    fig = go.Figure()
    for col, nombre, color in [(1.0, "Con caída ≥50 %", ROJO), (0.0, "Sin caída", MARCA)]:
        textos = [f"{nombre}<br><b>{v:.0f} %</b>" if i == 0 else f"<b>{v:.0f} %</b>" for i, v in enumerate(t[col])]
        fig.add_trace(go.Bar(x=meses, y=t[col], name=nombre, marker_color=color, text=textos,
                             textposition="outside", cliponaxis=False,
                             hovertemplate=f"{nombre}<br>%{{x}}: %{{y:.1f}} %<extra></extra>"))
    veces = t[1.0] / t[0.0]
    fig.update_layout(barmode="group", bargap=0.35)
    fig.update_yaxes(title_text="Churn a 60 días (%)", range=[0, t.max().max() * 1.35])
    return estilo(fig, f"Las cuentas con caída de chats cancelan {veces.min():.1f} a {veces.max():.1f} veces más, todos los meses",
                  "Caída = chats del mes ≤ la mitad del promedio de los 2 meses previos · churn = baja en los 60 días siguientes al cierre",
                  ancho=110)


def comparar_senales(df):
    d0 = df[df["churn_60d"].notna()]
    filas = []
    for tipo, nombre, col in [("Canal", "WhatsApp Web desconectado", "wa_desconectado"),
                              ("Uso", "Caída ≥50 % de chats", "caida_50"),
                              ("Uso", "Uso bajo 2 meses seguidos", "uso_bajo_2m"),
                              ("Contexto", "En mora al cierre", "mora"),
                              ("Contexto", "Abrió tickets de soporte", "tickets_3m")]:
        d = d0.dropna(subset=[col])
        con, sin = d.loc[d[col] == 1, "churn_60d"], d.loc[d[col] == 0, "churn_60d"]
        if len(con) < 20 or len(sin) < 20 or sin.mean() == 0:
            continue
        filas.append({"tipo": tipo, "senal": nombre, "con": con.mean() * 100, "sin": sin.mean() * 100,
                      "veces": con.mean() / sin.mean(), "casos_con": len(con)})
    return pd.DataFrame(filas)


def fig_senales(df):
    """Acto 2: mancuernas con/sin cada señal (etiquetas directas, sin leyenda)."""
    t = comparar_senales(df)
    if t.empty:
        return figura_vacia("¿Qué señal anticipa la baja?")
    t = t.sort_values("veces")
    etiquetas = [f"<b>{r.tipo}</b> · {r.senal}" for r in t.itertuples()]
    fig = go.Figure()
    for y, r in zip(etiquetas, t.itertuples()):
        fig.add_trace(go.Scatter(x=[r.sin, r.con], y=[y, y], mode="lines", line=dict(color=BORDE, width=6),
                                 hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=t["sin"], y=etiquetas, mode="markers+text", marker=dict(size=14, color=MARCA),
                             text=[f"{v:.1f} %" for v in t["sin"]], textposition="bottom center",
                             hovertemplate="Sin la señal: %{x:.1f} %<extra></extra>"))
    fig.add_trace(go.Scatter(x=t["con"], y=etiquetas, mode="markers+text", marker=dict(size=14, color=ROJO),
                             text=[f"{v:.1f} %" for v in t["con"]], textposition="bottom center",
                             customdata=t["casos_con"],
                             hovertemplate="Con la señal: %{x:.1f} %<br>Casos: %{customdata:,}<extra></extra>"))
    xmax = t[["con", "sin"]].max().max() * 1.28
    for y, r in zip(etiquetas, t.itertuples()):
        fig.add_annotation(x=max(r.con, r.sin), y=y, text=f"<b>{r.veces:.1f}×</b>", showarrow=False, xanchor="left",
                           xshift=14, font=dict(size=13, color=ROJO if r.veces >= 2 else GRIS))
    # Etiquetado directo de las dos series sobre la fila superior
    arriba = t.iloc[-1]
    fig.add_annotation(x=arriba["sin"], y=etiquetas[-1], text="Sin la señal", showarrow=False, yshift=20,
                       font=dict(color=MARCA, size=12))
    fig.add_annotation(x=arriba["con"], y=etiquetas[-1], text="Con la señal", showarrow=False, yshift=20,
                       font=dict(color=ROJO, size=12))
    fig.update_xaxes(title_text="Churn a 60 días (%)", range=[0, xmax])
    fig.update_yaxes(showgrid=False)
    mayor = t.iloc[-1]
    return estilo(fig, f"{mayor['senal']} es la señal más fuerte: {mayor['veces']:.1f}× más churn",
                  "Cada fila compara el churn de las cuentas con la señal al cierre del mes contra las que no la tenían")


def fig_indice(df):
    """Acto 2: índice de adopción (0 a 5 componentes) contra el churn a 60 días."""
    d = df[df["churn_60d"].notna()]
    if d.empty:
        return figura_vacia("Índice de adopción y churn")
    orden = ["0 a 2 de 5", "3 de 5", "4 de 5", "5 de 5"]
    t = d.groupby("grupo_indice")["churn_60d"].agg(["mean", "size"]).reindex(orden).dropna()
    colores = {"0 a 2 de 5": ROJO, "3 de 5": ADVERTENCIA, "4 de 5": MARCA_MEDIA, "5 de 5": MARCA}
    fig = go.Figure(go.Bar(
        x=t.index, y=t["mean"] * 100, marker_color=[colores[g] for g in t.index],
        text=[f"<b>{m * 100:.1f} %</b><br>{int(n):,} casos" for m, n in zip(t["mean"], t["size"])],
        textposition="outside", cliponaxis=False,
        hovertemplate="%{x} componentes<br>Churn: %{y:.1f} %<extra></extra>"))
    fig.update_yaxes(title_text="Churn a 60 días (%)", range=[0, t["mean"].max() * 100 * 1.35])
    fig.update_xaxes(title_text="Componentes de adopción que cumple la cuenta al cierre del mes")
    titulo = "Mientras más componentes de adopción usa la cuenta, menos cancela"
    if "5 de 5" in t.index and "0 a 2 de 5" in t.index:
        titulo = (f"Con los 5 componentes de adopción el churn es {t.loc['5 de 5', 'mean'] * 100:.1f} %; "
                  f"con 2 o menos, {t.loc['0 a 2 de 5', 'mean'] * 100:.1f} %")
    return estilo(fig, titulo, "Componentes: uso frecuente, volumen de chats, uso estable, conversaciones completas "
                               "y canal conectado (definiciones en el Acto 4)")


def fig_canal(df):
    """Acto 2: churn por nivel de uso y estado de WhatsApp Web."""
    d = df[df["churn_60d"].notna() & df["estado_wa"].isin(["Conectado", "Desconectado"])]
    if d.empty or d["estado_wa"].nunique() < 2:
        return figura_vacia("El canal y el uso")
    t = d.groupby(["nivel_adopcion", "estado_wa"])["churn_60d"].agg(["mean", "size"]).reset_index()
    nombres = {"Baja (<25% de días)": "Uso bajo", "Media (25–75%)": "Uso medio", "Alta (>75%)": "Uso alto"}
    fig = go.Figure()
    for estado, color in [("Desconectado", ROJO), ("Conectado", MARCA)]:
        s = t[t["estado_wa"] == estado].set_index("nivel_adopcion").reindex(ORDEN_NIVELES).dropna()
        textos = [f"{estado}<br><b>{v * 100:.0f} %</b>" if i == 0 else f"<b>{v * 100:.0f} %</b>"
                  for i, v in enumerate(s["mean"])]
        fig.add_trace(go.Bar(x=[nombres[n] for n in s.index], y=s["mean"] * 100, marker_color=color, text=textos,
                             textposition="outside", cliponaxis=False, customdata=s["size"],
                             hovertemplate=f"WhatsApp Web {estado.lower()}<br>%{{x}}: %{{y:.1f}} %"
                                           "<br>Casos: %{customdata:,}<extra></extra>"))
    fig.update_layout(barmode="group", bargap=0.35)
    fig.update_yaxes(title_text="Churn a 60 días (%)", range=[0, t["mean"].max() * 100 * 1.35])
    alto = t[t["nivel_adopcion"] == "Alta (>75%)"].set_index("estado_wa")["mean"]
    titulo = "El canal desconectado sube el riesgo en todos los niveles de uso"
    if {"Conectado", "Desconectado"} <= set(alto.index):
        titulo = (f"Aun con uso alto, el canal desconectado sube el churn de {alto['Conectado'] * 100:.0f} % "
                  f"a {alto['Desconectado'] * 100:.0f} %")
    return estilo(fig, titulo, "Solo cuentas con WhatsApp Web conectado o desconectado (más de 24 h) al cierre del mes")


def fig_antes_baja(bajas, referencia):
    """Acto 2: días activos (mediana) en los meses previos a la baja."""
    if bajas.empty:
        return figura_vacia("El uso antes de cancelar")
    t = bajas.groupby("meses_antes").agg(dias=("prop_dias_activos", "median"), cuentas=("account_id", "nunique"))
    t = t.sort_index(ascending=False)
    etiquetas = ["Mes de la baja" if m == 0 else "1 mes antes" if m == 1 else f"{m} meses antes" for m in t.index]
    fig = go.Figure(go.Scatter(x=etiquetas, y=t["dias"] * 100, mode="lines+markers+text",
                               line=dict(color=ROJO, width=3), marker=dict(size=9, color=ROJO),
                               text=[f"<b>{v * 100:.0f} %</b>" for v in t["dias"]], textposition="top center",
                               customdata=t["cuentas"],
                               hovertemplate="%{x}: %{y:.0f} % de días activos<br>Cuentas: %{customdata:,}<extra></extra>"))
    fig.add_annotation(x=etiquetas[0], y=float(t["dias"].iloc[0] * 100), text="Cuentas que cancelaron", showarrow=False,
                       yshift=-26, xanchor="left", font=dict(color=ROJO, size=12))
    if pd.notna(referencia):
        fig.add_hline(y=referencia, line_dash="dash", line_color=MARCA, line_width=2)
        fig.add_annotation(x=etiquetas[-1], y=referencia, text=f"Cuentas que se quedan: {referencia:.0f} %",
                           showarrow=False, yshift=12, xanchor="right", font=dict(color=MARCA, size=12))
    fig.update_yaxes(title_text="Días activos del mes (%)", range=[0, 112])
    return estilo(fig, "El uso empieza a caer 1 a 2 meses antes de la baja: hay tiempo para actuar",
                  "Mediana de la proporción de días activos de las cuentas que cancelaron (el mes de la baja es parcial)")


def fig_ficha(cuenta):
    """Acto 3: chats por mes de una cuenta, con la última cifra etiquetada."""
    h = historial[historial["account_id"] == cuenta].sort_values("mes")
    if h.empty:
        return figura_vacia("Chats por mes", "Sin historial para esta cuenta")
    meses = [etiqueta_mes(m) for m in h["mes"]]
    fig = go.Figure(go.Scatter(x=meses, y=h["n_chats"], mode="lines+markers", line=dict(color=MARCA, width=3),
                               marker=dict(size=8, color=MARCA),
                               hovertemplate="%{x}: %{y:,} chats<extra></extra>"))
    fig.add_annotation(x=meses[-1], y=float(h["n_chats"].iloc[-1]), text=f"<b>{int(h['n_chats'].iloc[-1]):,} chats</b>",
                       showarrow=False, xanchor="left", xshift=8, font=dict(color=TINTA))
    pico = h.loc[h["n_chats"].idxmax()]
    fig.add_annotation(x=etiqueta_mes(pico["mes"]), y=float(pico["n_chats"]), text=f"Máximo: {int(pico['n_chats']):,}",
                       showarrow=False, yshift=14, font=dict(color=GRIS, size=11))
    fig.update_yaxes(title_text="Chats del mes", rangemode="tozero")
    maximo, ultimo = int(h["n_chats"].max()), int(h["n_chats"].iloc[-1])
    if maximo > 0 and ultimo < maximo * 0.8:
        titulo = f"{cuenta}: pasó de {maximo:,} chats en su mejor mes a {ultimo:,} en {meses[-1]}"
    else:
        titulo = f"{cuenta}: su uso se mantiene cerca de su máximo ({ultimo:,} chats en {meses[-1]})"
    return estilo(fig, titulo, "Chats por mes, de marzo a octubre de 2026", alto=300)


def fig_mapa_prioridad(hoy):
    """Acto 3: cada punto es una cuenta. Derecha = más riesgo; arriba = más valiosa. Clic = abre su ficha."""
    if hoy.empty or hoy["score"].isna().all():
        return figura_vacia("Mapa de prioridad")
    fig = go.Figure()
    for grupo in reversed(list(GRUPOS)):           # "Atender ya" se dibuja al final, encima de los demás
        d = hoy[hoy["grupo"] == grupo]
        if d.empty:
            continue
        fig.add_trace(go.Scatter(
            x=d["score"] * 100, y=d["valor_acumulado"].clip(lower=50), mode="markers", name=grupo,
            marker=dict(size=9 if grupo == "Atender ya" else 6, color=GRUPOS[grupo][0],
                        opacity=0.95 if grupo == "Atender ya" else 0.55, line=dict(width=0.5, color="white")),
            customdata=np.stack([d["account_id"], d["mrr_usd"].round(0), d["anios_cliente"].round(1)], axis=-1),
            hovertemplate=(f"<b>%{{customdata[0]}}</b> · {grupo}<br>Score: %{{x:.1f}} %<br>MRR: $%{{customdata[1]:,}}"
                           "<br>Años como cliente: %{customdata[2]}<extra>Clic para abrir la ficha</extra>")))
    corte_riesgo = float(HOY.loc[HOY["riesgo_alto"], "score"].min() * 100)
    fig.add_vline(x=corte_riesgo, line_dash="dash", line_color=TINTA, line_width=1.5)
    fig.add_hline(y=UMBRAL_VALOR, line_dash="dash", line_color=TINTA, line_width=1.5)
    # Etiquetado directo de los cuatro cuadrantes
    for texto, x, y, xa, color in [("ATENDER YA", 0.99, 0.98, "right", ROJO), ("CUIDAR", 0.01, 0.98, "left", MARCA),
                                   ("RECUPERAR", 0.99, 0.02, "right", ADVERTENCIA), ("MONITOREAR", 0.01, 0.02, "left", "#5B6475")]:
        fig.add_annotation(text=f"<b>{texto}</b>", x=x, y=y, xref="paper", yref="paper", showarrow=False, xanchor=xa,
                           yanchor="top" if y > 0.5 else "bottom", font=dict(size=12, color=color))
    fig.update_xaxes(title_text="Score de riesgo (%) · la línea marca el 20 % más riesgoso", range=[0, hoy["score"].max() * 105])
    fig.update_yaxes(title_text="Valor del cliente (USD, escala log)", type="log")
    n = int((hoy["grupo"] == "Atender ya").sum())
    return estilo(fig, f"{n:,} cuentas están en riesgo alto y son de las más valiosas: son la prioridad",
                  "Valor del cliente = MRR × meses como cliente (ingreso y fidelidad) · la línea horizontal marca el "
                  "25 % más valioso · haz clic en un punto para abrir su ficha", alto=460)


def tarjetas_atender(hoy, n=8):
    """Tarjetas clicables con las cuentas "Atender ya" de mayor ingreso en riesgo."""
    top = ordenar_prioridad(hoy[hoy["grupo"] == "Atender ya"]).head(n)
    if top.empty:
        return [html.Div("No hay cuentas en «Atender ya» con estos filtros.", style={"color": GRIS, "fontSize": "13px"})]
    tarjetas = []
    for i, f in enumerate(top.itertuples(), start=1):
        falta = [COMPONENTES[c][0] for c in COMPONENTES if getattr(f, f"c_{c}") == 0]
        tarjetas.append(html.Button([
            html.Div([html.Span(f"#{i}", style={"color": ROJO, "fontWeight": "700", "marginRight": "6px"}),
                      html.Span(f.account_id, style={"fontWeight": "700"})], style={"fontSize": "14px"}),
            html.Div(f"{f.industria} · {f.plan}", style={"fontSize": "11px", "color": GRIS, "margin": "2px 0 6px 0"}),
            html.Div([html.B(f"${f.ingreso_riesgo:,.0f}"), " de ingreso anual en riesgo"], style={"fontSize": "12px"}),
            html.Div(f"MRR ${f.mrr_usd:,.0f} · {f.anios_cliente:.1f} años · score {f.score * 100:.0f} %",
                     style={"fontSize": "11px", "color": GRIS}),
            html.Div(f"Le falta: {', '.join(falta) if falta else 'nada (revisar relación)'}",
                     style={"fontSize": "11px", "color": TINTA, "marginTop": "4px"}),
            html.Div("Ver cliente y qué hacer →", style={"fontSize": "12px", "color": MARCA, "fontWeight": "600",
                                                       "marginTop": "6px"}),
        ], id={"type": "tarjeta-atender", "index": f.account_id}, n_clicks=0,
            style={"textAlign": "left", "backgroundColor": SUPERFICIE, "border": f"1px solid {BORDE}",
                   "borderLeft": f"5px solid {ROJO}", "borderRadius": "10px", "padding": "10px 12px",
                   "cursor": "pointer", "fontFamily": FUENTE, "color": TINTA}))
    return tarjetas


def fig_donde_falta(hoy, componente):
    """Acto 4: en qué industrias falta más el componente elegido (cuentas de hoy)."""
    col = f"c_{componente}"
    t = hoy.groupby("industria")[col].agg(["mean", "size"])
    t = t[t["size"] >= 15]
    if t.empty:
        return figura_vacia("¿Dónde falta más?", "Pocas cuentas por industria con estos filtros")
    t["falta"] = (1 - t["mean"]) * 100
    t = t.sort_values("falta").tail(8)
    promedio = (1 - hoy[col].mean()) * 100
    colores = [ADVERTENCIA if v >= promedio else MARCA_MEDIA for v in t["falta"]]
    fig = go.Figure(go.Bar(x=t["falta"], y=t.index, orientation="h", marker_color=colores,
                           text=[f"<b>{v:.0f} %</b> de {int(n)}" for v, n in zip(t["falta"], t["size"])],
                           textposition="outside", cliponaxis=False,
                           hovertemplate="%{y}: %{x:.0f} % no lo cumple<extra></extra>"))
    fig.add_vline(x=promedio, line_dash="dot", line_color=TINTA, line_width=1.5)
    fig.add_annotation(x=promedio, y=1, yref="paper", text=f"Promedio {promedio:.0f} %", showarrow=False,
                       yshift=8, font=dict(color=TINTA, size=11))
    fig.update_xaxes(title_text="% de cuentas activas que NO cumplen el componente", range=[0, max(t["falta"].max() * 1.3, 10)])
    nombre = COMPONENTES[componente][0].lower()
    return estilo(fig, f"{t.index[-1]} es donde más falta {nombre}: {t['falta'].iloc[-1]:.0f} % de sus cuentas",
                  "Industrias con al menos 15 cuentas activas · naranja = por encima del promedio de la selección", alto=360)


def fig_motivos(df):
    """Acto 4: qué dijeron al cancelar las cuentas que se fueron después de los cortes elegidos."""
    canceladas = df[df["churn_60d"] == 1].sort_values("corte").drop_duplicates("account_id", keep="last")
    canceladas = canceladas.merge(motivos, on="account_id", how="inner")
    if canceladas.empty:
        return figura_vacia("¿Qué dicen al irse?")
    t = canceladas["motivo"].value_counts(normalize=True).sort_values() * 100
    colores = [ROJO if m == "Problemas técnicos" else MARCA_MEDIA for m in t.index]
    fig = go.Figure(go.Bar(x=t.values, y=t.index, orientation="h", marker_color=colores,
                           text=[f"<b>{v:.0f} %</b>" for v in t.values], textposition="outside", cliponaxis=False,
                           hovertemplate="%{y}: %{x:.1f} %<extra></extra>"))
    fig.update_xaxes(title_text="% de las respuestas de salida", range=[0, t.max() * 1.25])
    tecnico = t.get("Problemas técnicos", 0)
    return estilo(fig, f"«{t.index[-1]}» es el motivo más citado ({t.iloc[-1]:.0f} %); problemas técnicos, {tecnico:.0f} %",
                  f"Última respuesta de la encuesta de salida · {len(canceladas):,} cuentas que cancelaron · rojo = motivo ligado al canal",
                  fuente="Fuente: cancelaciones.csv (datos v3 de LeadSales).", alto=340)


# =============================================================================
# 4. Tablas
# =============================================================================
COLS_PRIORIDAD = ["Prioridad", "Grupo", "Account ID", "Plan", "Industria", "Score (%)", "Ingreso anual en riesgo (USD)",
                  "MRR (USD)", "Años como cliente", "Adopción", "Qué falta", "WhatsApp Web", "Perfil"]
COLS_COMPONENTE = ["Account ID", "Plan", "Industria", "Perfil", "Score (%)", "Decil", "Adopción",
                   "Chats del mes", "Días activos (%)", "WhatsApp Web", "MRR (USD)"]


def que_falta(fila):
    faltan = [COMPONENTES[c][0] for c in COMPONENTES if fila[f"c_{c}"] == 0]
    return ", ".join(faltan) if faltan else "Nada"


def ordenar_prioridad(hoy):
    """Primero el grupo ("Atender ya" → "Recuperar" → "Cuidar" → "Monitorear"). Dentro de cada grupo, mayor ingreso
    anual en riesgo (score × MRR × 12); así los empates del score se resuelven por lo que está en juego."""
    return (hoy.assign(_g=hoy["grupo"].map(ORDEN_GRUPO))
            .sort_values(["_g", "ingreso_riesgo", "score", "faltan", "account_id"], ascending=[True, False, False, False, True])
            .drop(columns="_g"))


def tabla_prioridad(hoy):
    lista = ordenar_prioridad(hoy).reset_index(drop=True)
    return pd.DataFrame({
        "Prioridad": np.arange(1, len(lista) + 1),
        "Grupo": lista["grupo"],
        "Account ID": lista["account_id"],
        "Plan": lista["plan"],
        "Industria": lista["industria"],
        "Score (%)": (lista["score"] * 100).round(1),
        "Ingreso anual en riesgo (USD)": lista["ingreso_riesgo"].round(0),
        "MRR (USD)": lista["mrr_usd"].round(0),
        "Años como cliente": lista["anios_cliente"].round(1),
        "Adopción": lista["indice_adopcion"].astype(int).astype(str) + " de 5",
        "Qué falta": lista.apply(que_falta, axis=1),
        "WhatsApp Web": lista["estado_wa"],
        "Perfil": lista["perfil"],
    }, columns=COLS_PRIORIDAD)


def tabla_componente(hoy, componente):
    lista = ordenar_prioridad(hoy[hoy[f"c_{componente}"] == 0])
    return pd.DataFrame({
        "Account ID": lista["account_id"], "Plan": lista["plan"], "Industria": lista["industria"],
        "Perfil": lista["perfil"], "Score (%)": (lista["score"] * 100).round(1), "Decil": lista["decil_riesgo"],
        "Adopción": lista["indice_adopcion"].astype(int).astype(str) + " de 5",
        "Chats del mes": lista["n_chats"], "Días activos (%)": (lista["prop_dias_activos"] * 100).round(0),
        "WhatsApp Web": lista["estado_wa"], "MRR (USD)": lista["mrr_usd"].round(0),
    }, columns=COLS_COMPONENTE)


def es_verdadero(valor):
    """True para True, "True" o 1; False para vacíos y cualquier otro valor (el CSV trae booleanos como texto)."""
    return pd.notna(valor) and str(valor).strip().lower() in ("true", "1", "1.0")


def registros(df):
    return df.astype(object).where(df.notna(), None).to_dict("records")


# =============================================================================
# 5. Piezas del layout
# =============================================================================
def tarjeta(titulo, id_valor, nota="", alerta=False):
    estilo_t = {**ESTILO_TARJETA, "minWidth": "180px"}
    if alerta:
        estilo_t["borderTop"] = f"3px solid {ROJO}"
    return html.Div([
        html.Div(titulo, style={"fontSize": "13px", "color": GRIS}),
        html.Div(id=id_valor, style={"fontSize": "26px", "fontWeight": "700", "color": ROJO if alerta else TINTA}),
        html.Div(nota, id=f"{id_valor}-nota", style={"fontSize": "12px", "color": GRIS, "marginTop": "4px"}),
    ], style=estilo_t)


def grafica(id_grafica, alto="420px"):
    return html.Div(dcc.Graph(id=id_grafica, style={"height": alto}, config={"displaylogo": False}),
                    style=ESTILO_TARJETA)


def tabla(id_tabla, columnas, **extra):
    return dash_table.DataTable(
        id=id_tabla, columns=[{"name": c, "id": c} for c in columnas], data=[],
        style_table={"overflowX": "auto"},
        style_header={"backgroundColor": TINTA, "color": "white", "fontWeight": "600", "whiteSpace": "normal"},
        style_cell={"fontFamily": FUENTE, "fontSize": "13px", "color": TINTA, "padding": "6px",
                    "textAlign": "left", "border": f"1px solid {BORDE}", "whiteSpace": "normal", "height": "auto",
                    "maxWidth": "260px"},
        **extra,
    )


def encabezado_acto(numero, titulo, pregunta, ancla):
    return html.Div([
        html.Div(f"ACTO {numero}", style={"fontSize": "12px", "fontWeight": "700", "color": MARCA,
                                         "letterSpacing": "0.08em"}),
        html.H2(titulo, style={"margin": "2px 0 4px 0", "color": TINTA}),
        html.P(pregunta, style={"margin": "0 0 14px 0", "color": GRIS, "fontSize": "14px"}),
    ], id=ancla, style={"borderTop": f"2px solid {BORDE}", "paddingTop": "20px", "marginTop": "8px"})


def nota(texto):
    return html.P(texto, style={"color": GRIS, "fontSize": "12px", "margin": "6px 0 0 0"})


PASOS = [
    ("1", "Dimensiona el problema", "#acto-1", "Elige el periodo y revisa cuántas cuentas cancelan y cuánto pesa la caída de uso.",
     "Churn a 60 días y riesgo con caída"),
    ("2", "Encuentra las señales", "#acto-2", "Compara uso, canal y contexto, y mira cuántos componentes de adopción usa cada cuenta.",
     "Qué señal anticipa más la baja"),
    ("3", "Prioriza las cuentas", "#acto-3", "Abre la lista de hoy, ordénala y haz clic en una cuenta para ver su ficha.",
     "A quién llamar primero y por qué"),
    ("4", "Actúa por componente", "#acto-4", "Elige el componente de adopción que quieres mejorar y exporta la lista.",
     "Con quién trabajar y qué hacer"),
]


def tarjeta_paso(numero, titulo, ancla, que_hacer, resultado):
    return html.Div([
        html.Div(numero, style={"width": "40px", "height": "40px", "borderRadius": "50%", "backgroundColor": MARCA,
                                "color": "white", "fontWeight": "700", "fontSize": "18px", "display": "flex",
                                "alignItems": "center", "justifyContent": "center", "marginBottom": "10px"}),
        html.Div(titulo, style={"fontWeight": "700", "fontSize": "16px", "color": TINTA, "marginBottom": "6px"}),
        html.Div(que_hacer, style={"fontSize": "13px", "color": TINTA, "marginBottom": "10px", "flex": "1"}),
        html.Div([html.Span("Obtienes: ", style={"fontWeight": "700"}), resultado],
                 style={"fontSize": "12px", "color": MARCA, "backgroundColor": MARCA_TINTE, "padding": "6px 8px",
                        "borderRadius": "6px", "marginBottom": "10px"}),
        html.A(f"Ir al acto {numero} ↑", href=ancla, style={"fontSize": "13px", "fontWeight": "600", "color": MARCA,
                                                              "textDecoration": "none"}),
    ], style={**ESTILO_TARJETA, "minWidth": "200px", "display": "flex", "flexDirection": "column",
              "borderTop": f"4px solid {MARCA}"})


def flecha():
    return html.Div("→", style={"alignSelf": "center", "fontSize": "26px", "color": GRIS, "flex": "0 0 auto"})


pasos_visuales = []
for i, paso in enumerate(PASOS):
    if i:
        pasos_visuales.append(flecha())
    pasos_visuales.append(tarjeta_paso(*paso))


# =============================================================================
# 6. Layout
# =============================================================================
app = Dash(__name__, title="LeadSales | Adopción y riesgo de churn")
server = app.server

barra_lateral = html.Div([
    html.Div("leadsales", style={"fontSize": "24px", "fontWeight": "700", "color": MARCA}),
    html.Div("Adoption & Churn Monitor", style={"fontSize": "13px", "color": GRIS, "marginBottom": "16px"}),
    html.A("1 · ¿Hay un problema?", href="#acto-1", style=ESTILO_NAV),
    html.A("2 · ¿Qué lo anticipa?", href="#acto-2", style=ESTILO_NAV),
    html.A("3 · ¿Quién está en riesgo hoy?", href="#acto-3", style=ESTILO_NAV),
    html.A("4 · ¿Qué hacemos?", href="#acto-4", style=ESTILO_NAV),
    html.A("Cómo usar el tablero", href="#acerca", style={**ESTILO_NAV, "color": GRIS}),

    html.Div("FILTROS", style={"fontSize": "12px", "fontWeight": "700", "color": GRIS, "marginTop": "20px",
                               "letterSpacing": "0.06em"}),
    html.Label("Periodo (mes de corte)", style=ESTILO_ETIQUETA),
    dcc.RangeSlider(id="filtro-periodo", min=0, max=len(CORTES) - 1, step=1, value=[0, len(CORTES) - 1],
                    marks={i: MESES_ES[c.month] for i, c in enumerate(CORTES)}),
    html.Label("Plan", style=ESTILO_ETIQUETA),
    dcc.Dropdown(id="filtro-plan", options=sorted(base["plan"].dropna().unique()),
                 value=sorted(base["plan"].dropna().unique()), multi=True),
    html.Label("Segmento", style=ESTILO_ETIQUETA),
    dcc.Dropdown(id="filtro-segmento", options=sorted(base["segmento"].dropna().unique()),
                 value=sorted(base["segmento"].dropna().unique()), multi=True),
    html.Label("Industria", style=ESTILO_ETIQUETA),
    dcc.Dropdown(id="filtro-industria", options=TODAS_INDUSTRIAS, value=[], multi=True,
                 placeholder="Todas las industrias"),
    html.Label("WhatsApp Web al cierre", style=ESTILO_ETIQUETA),
    dcc.Dropdown(id="filtro-wa", options=ESTADOS_WA, value=[], multi=True, placeholder="Todos los estados"),
    html.Label("Perfil de adopción (K-Means)", style=ESTILO_ETIQUETA),
    dcc.Dropdown(id="filtro-perfil", options=list(COLOR_PERFIL), value=[], multi=True, placeholder="Todos los perfiles"),
    html.Div("Vacío = todos. El perfil solo aplica a las listas de hoy.", style={"fontSize": "11px", "color": GRIS,
                                                                                 "marginTop": "6px"}),
], style=ESTILO_BARRA)

contenido = html.Div([
    html.H1("Monitor de adopción y riesgo de churn", style={"color": TINTA, "margin": "0 0 4px 0", "fontSize": "28px"}),
    html.P(id="texto-periodo", style={"color": GRIS, "fontSize": "13px", "marginTop": "0"}),
    html.Div(id="aviso"),

    # ---------------- ACTO 1 ----------------
    encabezado_acto(1, "¿Hay un problema?", "Cuántas cuentas cancelan y cuánto pesa que su uso caiga.", "acto-1"),
    html.Div([
        tarjeta("Cuentas activas", "kpi-activas"),
        tarjeta("Churn a 60 días", "kpi-churn", "Cancelan en los 60 días siguientes al cierre"),
        tarjeta("Con caída ≥50 % de chats", "kpi-caida", "Contra el promedio de los 2 meses previos"),
        tarjeta("Riesgo con caída", "kpi-riesgo", alerta=True),
    ], style=ESTILO_FILA),
    html.Div(grafica("g-corte", "400px"), style=ESTILO_FILA),

    # ---------------- ACTO 2 ----------------
    encabezado_acto(2, "¿Qué lo anticipa?", "Señales de adopción de funcionalidades (uso) y de canales, "
                                            "medidas ANTES de la baja.", "acto-2"),
    html.Div([grafica("g-senales", "430px"), grafica("g-indice", "430px")], style=ESTILO_FILA),
    html.Div([grafica("g-canal", "400px"), grafica("g-antes", "400px")], style=ESTILO_FILA),

    # ---------------- ACTO 3 ----------------
    encabezado_acto(3, "¿Quién está en riesgo hoy?", "Primero las cuentas que no te puedes dar el lujo de perder: riesgo "
                                                     "alto y clientes valiosos. Haz clic en una para ver quién es y qué hacer.",
                    "acto-3"),
    html.Div(id="aviso-score"),
    html.Div([
        tarjeta("Atender ya", "kpi-atender", "Riesgo alto y cliente valioso", alerta=True),
        tarjeta("Ingreso anual en riesgo", "kpi-ingreso", "De las cuentas «Atender ya» (USD)"),
        tarjeta("Riesgo alto", "kpi-riesgo-alto", "20 % de mayor score de la cartera"),
        tarjeta("«Atender ya» con WhatsApp Web desconectado", "kpi-wa", "Arreglo técnico rápido"),
    ], style=ESTILO_FILA),

    # Prioridad: tarjetas clicables + mapa riesgo × valor
    html.Div([
        html.Div([
            html.Div("Atender ya", style={"fontWeight": "700", "fontSize": "16px", "color": ROJO}),
            html.Div("Ordenadas por ingreso anual en riesgo. Haz clic para ver al cliente y qué hacer.",
                     style={"fontSize": "12px", "color": GRIS, "marginBottom": "10px"}),
            html.Div(id="atender-tarjetas", style={"display": "grid", "gridTemplateColumns": "1fr 1fr", "gap": "8px"}),
        ], style={**ESTILO_TARJETA, "flex": "2", "minWidth": "340px"}),
        html.Div(dcc.Graph(id="g-mapa", style={"height": "460px"}, config={"displaylogo": False}),
                 style={**ESTILO_TARJETA, "flex": "3", "minWidth": "380px"}),
    ], style=ESTILO_FILA),

    # Ficha de la cuenta: quién es, por qué es prioridad y qué hacer
    html.Div([
        html.Div([
            html.Label("Ficha del cliente", style={**ESTILO_ETIQUETA, "marginTop": "0"}),
            dcc.Dropdown(id="ficha-cuenta", options=[], value=None, clearable=False,
                         placeholder="Haz clic en una tarjeta, un punto o una fila"),
            html.Div(id="ficha-detalle", style={"marginTop": "12px"}),
        ], style={**ESTILO_TARJETA, "flex": "2", "minWidth": "320px"}),
        html.Div(dcc.Graph(id="g-ficha", style={"height": "300px"}, config={"displaylogo": False}),
                 style={**ESTILO_TARJETA, "flex": "3", "minWidth": "360px"}),
    ], style=ESTILO_FILA),

    # Todas las cuentas (después de las prioritarias)
    html.Div([
        html.Div("Todas las cuentas activas", style={"fontWeight": "700", "fontSize": "16px", "marginBottom": "4px"}),
        html.Div(id="texto-prioridad", style={"fontSize": "13px", "color": TINTA, "marginBottom": "8px"}),
        tabla("tabla-prioridad", COLS_PRIORIDAD, page_size=10, sort_action="native", export_format="csv",
              export_headers="display",
              style_data_conditional=[
                  *[{"if": {"filter_query": f'{{Grupo}} = "{g}"', "column_id": "Grupo"}, "color": c, "fontWeight": "700"}
                    for g, (c, _) in GRUPOS.items()],
                  {"if": {"filter_query": '{Grupo} = "Atender ya"'}, "backgroundColor": "#FDF2F2"},
                  {"if": {"filter_query": '{WhatsApp Web} = "Desconectado"', "column_id": "WhatsApp Web"},
                   "color": ROJO, "fontWeight": "600"},
                  {"if": {"state": "active"}, "backgroundColor": MARCA_TINTE, "border": f"1px solid {MARCA}"},
              ]),
        nota("Export descarga la lista. El score es una probabilidad, no una certeza. Fuente: modelo de riesgo "
             "(Extra Trees), panel mensual y perfil de cuentas al 31-oct-2026."),
    ], style={**ESTILO_TARJETA, "marginBottom": "16px"}),

    # ---------------- ACTO 4 ----------------
    encabezado_acto(4, "¿Qué hacemos?", "Centro de adopción: elige qué componente trabajar y obtén con quién y cómo.",
                    "acto-4"),
    html.Div([
        html.Div([
            html.Label("Componente de adopción a trabajar", style={**ESTILO_ETIQUETA, "marginTop": "0"}),
            dcc.Dropdown(id="componente", options=[{"label": v[0], "value": k} for k, v in COMPONENTES.items()],
                         value="canal", clearable=False),
            html.Div(id="componente-resumen", style={"marginTop": "14px"}),
        ], style={**ESTILO_TARJETA, "flex": "2", "minWidth": "320px"}),
        html.Div(grafica("g-donde", "360px"), style={"flex": "3", "minWidth": "360px", "display": "flex"}),
    ], style=ESTILO_FILA),
    html.Div([
        html.Div(id="texto-componente", style={"fontSize": "14px", "color": TINTA, "marginBottom": "8px"}),
        tabla("tabla-componente", COLS_COMPONENTE, page_size=10, sort_action="native", export_format="csv",
              export_headers="display",
              style_data_conditional=[
                  {"if": {"filter_query": "{Decil} = 1", "column_id": "Score (%)"}, "color": ROJO, "fontWeight": "700"},
              ]),
        nota("Ordenadas por score y, en empates, por componentes faltantes y MRR. Exporta la lista para la campaña."),
    ], style={**ESTILO_TARJETA, "marginBottom": "16px"}),
    html.Div([
        html.Div([
            html.Div("Qué hacer con cada perfil de adopción", style={"fontWeight": "700", "marginBottom": "10px"}),
            *[html.Div([
                html.Span(p, style={"backgroundColor": c, "color": "white", "fontWeight": "600", "fontSize": "12px",
                                    "padding": "3px 10px", "borderRadius": "999px"}),
                html.Div(ACCION_PERFIL[p], style={"fontSize": "13px", "margin": "6px 0 14px 0"}),
            ]) for p, c in COLOR_PERFIL.items()],
            html.Div(id="ficha-modelo", style={"fontSize": "12px", "color": GRIS, "borderTop": f"1px solid {BORDE}",
                                               "paddingTop": "10px"}),
        ], style={**ESTILO_TARJETA, "flex": "2", "minWidth": "300px"}),
        html.Div(grafica("g-motivos", "340px"), style={"flex": "3", "minWidth": "360px", "display": "flex"}),
    ], style=ESTILO_FILA),

    # ---------------- CÓMO USAR EL TABLERO ----------------
    html.Div([
        html.H2("Cómo usar el tablero en 4 pasos", style={"marginTop": "0", "marginBottom": "14px"}),
        html.Div(pasos_visuales, style={"display": "flex", "gap": "10px", "alignItems": "stretch", "flexWrap": "wrap"}),
        html.Div([
            html.Div([html.B("Qué mide: "), "cuentas activas al cierre de cada mes que cancelan en los 60 días "
                      "siguientes, según cómo venían usando LeadSales y si tenían su canal conectado."],
                     style={"flex": "1", "minWidth": "260px"}),
            html.Div([html.B("Ten en cuenta: "), "son asociaciones, no causas. Septiembre y octubre aún no tienen "
                      "desenlace a 60 días, y solo se analiza WhatsApp Web como canal."],
                     style={"flex": "1", "minWidth": "260px"}),
        ], style={"display": "flex", "gap": "24px", "flexWrap": "wrap", "fontSize": "13px", "color": GRIS,
                  "marginTop": "16px", "borderTop": f"1px solid {BORDE}", "paddingTop": "12px"}),
    ], id="acerca", style={**ESTILO_TARJETA, "marginBottom": "24px"}),
], style=ESTILO_CONTENIDO)

app.layout = html.Div([barra_lateral, contenido], style=ESTILO_PAGINA)


# =============================================================================
# 7. Filtros comunes
# =============================================================================
def filtrar(df, planes, segmentos, industrias, estados_wa):
    """Un solo lugar donde se aplican los filtros de plan, segmento, industria y WhatsApp Web."""
    return df[df["plan"].isin(planes or []) & df["segmento"].isin(segmentos or [])
              & df["industria"].isin(industrias or TODAS_INDUSTRIAS) & df["estado_wa"].isin(estados_wa or ESTADOS_WA)]


def filtrar_hoy(planes, segmentos, industrias, estados_wa, perfiles):
    hoy = filtrar(HOY, planes, segmentos, industrias, estados_wa)
    if perfiles:
        hoy = hoy[hoy["perfil"].isin(perfiles)]
    return hoy


FILTROS = [Input("filtro-plan", "value"), Input("filtro-segmento", "value"), Input("filtro-industria", "value"),
           Input("filtro-wa", "value")]


# =============================================================================
# 8. Callbacks
# =============================================================================
@app.callback(
    Output("texto-periodo", "children"), Output("aviso", "children"),
    Output("kpi-activas", "children"), Output("kpi-activas-nota", "children"),
    Output("kpi-churn", "children"), Output("kpi-caida", "children"),
    Output("kpi-riesgo", "children"), Output("kpi-riesgo-nota", "children"),
    Output("g-corte", "figure"), Output("g-senales", "figure"), Output("g-indice", "figure"),
    Output("g-canal", "figure"), Output("g-antes", "figure"), Output("g-motivos", "figure"),
    Input("filtro-periodo", "value"), *FILTROS,
)
def actualizar_historia(rango, planes, segmentos, industrias, estados_wa):
    """Actos 1 y 2 (y motivos del Acto 4): análisis histórico con el periodo elegido."""
    inicio, fin = CORTES[rango[0]], CORTES[rango[1]]
    texto = f"Periodo analizado: {etiqueta_mes(inicio)} a {etiqueta_mes(fin)} · datos al 31-oct-2026"
    datos = filtrar(base[base["corte"].between(inicio, fin)], planes, segmentos, industrias, estados_wa)
    if datos.empty:
        vacia = figura_vacia("Sin datos")
        aviso = html.Div("No hay cuentas con esos filtros. Amplía la selección.", style=ESTILO_AVISO)
        return texto, aviso, "—", "", "—", "—", "—", "", vacia, vacia, vacia, vacia, vacia, vacia

    con_desenlace = datos[datos["churn_60d"].notna()]
    ultimo = datos["corte"].max()
    activas = f"{datos.loc[datos['corte'] == ultimo, 'account_id'].nunique():,}"
    caida = f"{datos['caida_50'].mean() * 100:.1f} %" if datos["caida_50"].notna().any() else "Sin dato"
    aviso, churn, riesgo, riesgo_nota = None, "Sin desenlace", "Sin desenlace", "Elige algún mes entre mayo y agosto"
    if con_desenlace.empty:
        aviso = html.Div("Septiembre y octubre todavía no tienen desenlace a 60 días. Incluye algún mes entre mayo y "
                         "agosto para ver el churn.", style=ESTILO_AVISO)
    else:
        churn = f"{con_desenlace['churn_60d'].mean() * 100:.1f} %"
        con = con_desenlace.loc[con_desenlace["caida_50"] == 1, "churn_60d"].mean()
        sin = con_desenlace.loc[con_desenlace["caida_50"] == 0, "churn_60d"].mean()
        if pd.notna(con) and pd.notna(sin) and sin > 0:
            riesgo, riesgo_nota = f"{con / sin:.1f}× más", f"{con * 100:.0f} % con caída vs {sin * 100:.0f} % sin caída"
        else:
            riesgo, riesgo_nota = "Sin dato", "No hay suficientes cuentas con y sin caída"

    # El estado de WhatsApp Web solo existe al cierre de cada corte; la trayectoria previa a la baja no se filtra por él
    bajas = filtrar(antes_baja.assign(estado_wa="Conectado"), planes, segmentos, industrias, [])
    bajas = bajas[(bajas["fecha_baja"] > inicio) & (bajas["fecha_baja"] <= fin + pd.Timedelta(days=HORIZONTE_DIAS))]
    referencia = con_desenlace.loc[con_desenlace["churn_60d"] == 0, "prop_dias_activos"].median() * 100

    return (texto, aviso, activas, f"Al cierre de {etiqueta_mes(ultimo)}", churn, caida, riesgo, riesgo_nota,
            fig_por_corte(datos), fig_senales(datos), fig_indice(datos), fig_canal(datos),
            fig_antes_baja(bajas, referencia), fig_motivos(datos))


@app.callback(
    Output("aviso-score", "children"), Output("kpi-atender", "children"), Output("kpi-ingreso", "children"),
    Output("kpi-riesgo-alto", "children"), Output("kpi-wa", "children"), Output("atender-tarjetas", "children"),
    Output("g-mapa", "figure"), Output("texto-prioridad", "children"), Output("tabla-prioridad", "data"),
    Output("ficha-cuenta", "options"), Output("ficha-modelo", "children"),
    *FILTROS, Input("filtro-perfil", "value"),
)
def actualizar_prioridad(planes, segmentos, industrias, estados_wa, perfiles):
    """Acto 3: primero las cuentas «Atender ya» (riesgo alto + cliente valioso), luego todas las demás."""
    modelo = "Modelo de riesgo: Extra Trees calibrado. Perfiles de adopción: K-Means con 3 grupos."
    if FICHA_MODELO:
        modelo = (f"Modelo de riesgo: Extra Trees calibrado, entrenado con el corte de mayo y probado con agosto "
                  f"(AP {FICHA_MODELO.get('ap_prueba', '—')} · ROC-AUC {FICHA_MODELO.get('roc_auc_prueba', '—')}). "
                  "Perfiles de adopción: K-Means con 3 grupos.")
    vacia = figura_vacia("Mapa de prioridad")
    if SCORES is None:
        aviso = html.Div("Falta el archivo de scores (datos/scores_modelo_hoy.csv).", style=ESTILO_AVISO)
        return aviso, "—", "—", "—", "—", [], vacia, "", [], [], modelo
    hoy = filtrar_hoy(planes, segmentos, industrias, estados_wa, perfiles)
    if hoy.empty:
        aviso = html.Div("No hay cuentas activas con esos filtros. Amplía la selección.", style=ESTILO_AVISO)
        return aviso, "—", "—", "—", "—", [], vacia, "", [], [], modelo

    atender = hoy[hoy["grupo"] == "Atender ya"]
    texto = [html.B(f"{len(hoy):,} cuentas, "), "primero las de «Atender ya». Dentro de cada grupo se ordenan por "
             "ingreso anual en riesgo (score × MRR × 12), así que dos cuentas con el mismo score no quedan en un orden "
             "al azar: va primero la que más ingreso pone en juego."]
    lista = tabla_prioridad(hoy)
    return (None, f"{len(atender):,}", f"${atender['ingreso_riesgo'].sum():,.0f}", f"{hoy['riesgo_alto'].sum():,}",
            f"{(atender['estado_wa'] == 'Desconectado').sum():,}", tarjetas_atender(hoy), fig_mapa_prioridad(hoy),
            texto, registros(lista), lista["Account ID"].head(400).tolist(), modelo)


@app.callback(
    Output("ficha-cuenta", "value"),
    Input({"type": "tarjeta-atender", "index": ALL}, "n_clicks"), Input("g-mapa", "clickData"),
    Input("tabla-prioridad", "active_cell"), State("tabla-prioridad", "derived_viewport_data"),
    prevent_initial_call=True,
)
def abrir_ficha(_clics, punto, celda, filas_visibles):
    """La ficha se abre desde tres lugares: una tarjeta «Atender ya», un punto del mapa o una fila de la tabla."""
    origen = ctx.triggered_id
    if isinstance(origen, dict) and origen.get("type") == "tarjeta-atender":
        if not ctx.triggered or not ctx.triggered[0]["value"]:      # tarjetas recién dibujadas: aún sin clic
            return no_update
        return origen["index"]
    if origen == "g-mapa" and punto:
        return punto["points"][0]["customdata"][0]
    if origen == "tabla-prioridad" and celda and filas_visibles and celda["row"] < len(filas_visibles):
        return filas_visibles[celda["row"]]["Account ID"]
    return no_update


@app.callback(
    Output("ficha-detalle", "children"), Output("g-ficha", "figure"),
    Input("ficha-cuenta", "value"), Input("ficha-cuenta", "options"),
)
def mostrar_ficha(cuenta, opciones):
    """Perfil 360: componentes de adopción, foto del perfil y acciones para UNA cuenta."""
    if not opciones:
        return nota("Sin cuentas con estos filtros."), figura_vacia("Chats por mes", "Elige una cuenta")
    if cuenta is None:
        cuenta = opciones[0]
    fila = HOY[HOY["account_id"] == cuenta]
    if fila.empty:
        return nota("Cuenta no encontrada."), figura_vacia("Chats por mes", "Elige una cuenta")
    f = fila.iloc[0]

    def renglon(ok, nombre, detalle):
        return html.Div([
            html.Span("Sí" if ok else "No", style={"display": "inline-block", "width": "34px", "fontWeight": "700",
                                                   "color": VERDE if ok else ROJO}),
            html.Span(nombre, style={"fontWeight": "600"}),
            html.Span(f" · {detalle}", style={"color": GRIS}),
        ], style={"fontSize": "13px", "margin": "3px 0"})

    checklist = [renglon(f[f"c_{c}"] == 1, n, d) for c, (n, d) in COMPONENTES.items()]
    faltan = [c for c in COMPONENTES if f[f"c_{c}"] == 0]
    licencias = (f"{int(f['usuarios_registrados'])} de {int(f['usuarios_permitidos'])} licencias usadas"
                 if pd.notna(f.get("usuarios_registrados")) and pd.notna(f.get("usuarios_permitidos")) else "Licencias: sin dato")
    canales = [n for n, c in [("API", "wapi_conectado"), ("Instagram", "instagram_conectado"),
                              ("Facebook", "facebook_conectado")] if es_verdadero(f.get(c))]
    leadbot = ("Leadbot: sin dato" if pd.isna(f.get("leadbot_activo"))
               else "Leadbot activo" if es_verdadero(f.get("leadbot_activo")) else "Leadbot apagado")
    score = f"{f['score'] * 100:.1f} % (decil {int(f['decil_riesgo'])})" if pd.notna(f["score"]) else "sin score"
    jugadas = [html.Li(JUGADA[c], style={"fontSize": "13px", "marginBottom": "4px"}) for c in faltan[:2]]
    if not jugadas:
        jugadas = [html.Li(ACCION_PERFIL.get(f["perfil"], "Seguimiento normal."), style={"fontSize": "13px"})]

    color_grupo, accion_grupo = GRUPOS[f["grupo"]]
    detalle = html.Div([
        html.Span(f["grupo"], style={"backgroundColor": color_grupo, "color": "white", "fontWeight": "700",
                                     "fontSize": "12px", "padding": "3px 10px", "borderRadius": "999px"}),
        html.Div([html.B(cuenta, style={"fontSize": "16px"}), f" · {f['plan']} · {f['industria']}"],
                 style={"fontSize": "14px", "marginTop": "8px"}),
        html.Div([f"MRR ${f['mrr_usd']:,.0f} · cliente desde hace {f['anios_cliente']:.1f} años · ",
                  html.B(f"${f['ingreso_riesgo']:,.0f}"), " de ingreso anual en riesgo"],
                 style={"fontSize": "13px", "margin": "4px 0"}),
        html.Div([html.B("Acción del grupo: "), accion_grupo],
                 style={"fontSize": "13px", "backgroundColor": "#FDF2F2" if f["grupo"] == "Atender ya" else MARCA_TINTE,
                        "borderLeft": f"4px solid {color_grupo}", "padding": "8px 10px", "borderRadius": "6px",
                        "margin": "8px 0"}),
        html.Div([f"Score: ", html.B(score, style={"color": ROJO if f.get("decil_riesgo") == 1 else TINTA}),
                  f" · Perfil: {f['perfil']} · WhatsApp Web: {f['estado_wa']}"], style={"fontSize": "13px", "margin": "4px 0 10px 0"}),
        html.Div(f"Adopción: {int(f['indice_adopcion'])} de 5 componentes", style={"fontWeight": "700", "fontSize": "13px"}),
        *checklist,
        html.Div(f"Foto al 31-oct: {leadbot} · {licencias} · otros canales: {', '.join(canales) or 'ninguno'}",
                 style={"fontSize": "12px", "color": GRIS, "margin": "8px 0"}),
        html.Div("Qué hacer con su adopción", style={"fontWeight": "700", "fontSize": "13px"}),
        html.Ul(jugadas, style={"paddingLeft": "18px", "margin": "4px 0 0 0"}),
    ])
    return detalle, fig_ficha(cuenta)


@app.callback(
    Output("componente-resumen", "children"), Output("g-donde", "figure"),
    Output("texto-componente", "children"), Output("tabla-componente", "data"),
    Input("componente", "value"), *FILTROS, Input("filtro-perfil", "value"),
)
def actualizar_componente(componente, planes, segmentos, industrias, estados_wa, perfiles):
    """Acto 4: centro de adopción. Para el componente elegido: por qué importa, alcance hoy, dónde falta y con quién."""
    nombre, definicion = COMPONENTES[componente]
    col = f"c_{componente}"
    historico = filtrar(CON_DESENLACE, planes, segmentos, industrias, estados_wa)
    sin_c = historico.loc[historico[col] == 0, "churn_60d"].mean() * 100
    con_c = historico.loc[historico[col] == 1, "churn_60d"].mean() * 100
    hoy = filtrar_hoy(planes, segmentos, industrias, estados_wa, perfiles)
    if hoy.empty:
        return nota("No hay cuentas activas con esos filtros."), figura_vacia("¿Dónde falta más?"), "", []

    faltan = hoy[hoy[col] == 0]
    evidencia = (f"Sin este componente, el {sin_c:.1f} % canceló en 60 días; con él, el {con_c:.1f} % "
                 f"({sin_c / con_c:.1f}× más)." if pd.notna(sin_c) and pd.notna(con_c) and con_c > 0
                 else "Sin datos históricos suficientes con estos filtros.")
    resumen = html.Div([
        html.Div(definicion, style={"fontSize": "13px", "color": GRIS}),
        html.Div([html.Span(f"{len(faltan):,}", style={"fontSize": "28px", "fontWeight": "700", "color": ADVERTENCIA}),
                  f" de {len(hoy):,} cuentas activas no lo cumplen hoy ({len(faltan) / len(hoy) * 100:.0f} %)"],
                 style={"margin": "8px 0 4px 0", "fontSize": "14px"}),
        html.Div(f"{(faltan['decil_riesgo'] == 1).sum():,} están en el decil 1 · MRR involucrado: "
                 f"${faltan['mrr_usd'].sum():,.0f} USD", style={"fontSize": "13px"}),
        html.Div([html.B("Por qué importa: "), evidencia], style={"fontSize": "13px", "margin": "10px 0"}),
        html.Div([html.B("Qué hacer: "), JUGADA[componente]],
                 style={"fontSize": "13px", "backgroundColor": MARCA_TINTE, "borderLeft": f"4px solid {MARCA}",
                        "padding": "8px 10px", "borderRadius": "6px"}),
    ])
    texto = [html.B(f"{len(faltan):,} cuentas sin «{nombre}»"), ": la lista de la campaña, de mayor a menor riesgo."]
    return resumen, fig_donde_falta(hoy, componente), texto, registros(tabla_componente(hoy, componente))


if __name__ == "__main__":
    app.run(debug=True, port=8050)
