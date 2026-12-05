import numpy as np
import pandas as pd
import plotly.graph_objects as go

from datos import NOMBRES_VARIABLES, ORDEN_NIVELES, captura, etiqueta_mes

FONDO = "#F5F6FA"
SUPERFICIE = "#FFFFFF"
MARCA = "#4145E3"
MARCA_MEDIA = "#7C7FEA"
MARCA_CLARA = "#B9BCEB"
MARCA_TINTE = "#E4E5FB"
ACENTO = "#E3DE41"
TINTA = "#202B37"
GRIS = "#637083"
GRIS_CLARO = "#9AA0B4"
BORDE = "#E1E4EC"
ROJO = "#DC2626"
NARANJA = "#C2410C"
VERDE = "#16A34A"
FUENTE = "Inter, Segoe UI, Helvetica, Arial, sans-serif"
FUENTE_DATOS = "Fuente: datos v3 de LeadSales, corte 31-oct-2026. Elaboración: Equipo Teky."

COLOR_PERFIL = {"Descenso de actividad": ROJO, "Uso muy bajo o nulo": NARANJA, "Uso estable": MARCA}
COLOR_GRUPO = {"Atender ya": ROJO, "Recuperar": NARANJA, "Cuidar": MARCA, "Monitorear": "#8A93A6"}


def envolver(texto, n):
    renglones, actual = [], ""
    for palabra in texto.split():
        if actual and len(actual) + len(palabra) + 1 > n:
            renglones.append(actual)
            actual = palabra
        else:
            actual = f"{actual} {palabra}".strip()
    return renglones + ([actual] if actual else [])


def estilo(fig, titulo, subtitulo="", fuente=FUENTE_DATOS, alto=None, ancho=60):
    r_titulo, r_sub = envolver(titulo, ancho), envolver(subtitulo, int(ancho * 1.4))
    r_fuente = envolver(fuente, int(ancho * 1.7))
    texto = "<br>".join(f"<b>{r}</b>" for r in r_titulo)
    if r_sub:
        texto += "<br>" + "<br>".join(f"<span style='font-size:12px;color:{GRIS}'>{r}</span>" for r in r_sub)
    arriba = 26 + 22 * len(r_titulo) + 17 * len(r_sub)
    abajo = 60 + 14 * len(r_fuente)
    fig.update_layout(
        title=dict(text=texto, x=0, xanchor="left", y=1, yanchor="top", pad=dict(t=12), font=dict(size=15, color=TINTA)),
        margin=dict(l=10, r=40, t=arriba, b=abajo), showlegend=False,
        plot_bgcolor=SUPERFICIE, paper_bgcolor=SUPERFICIE, font=dict(family=FUENTE, color=TINTA, size=12),
        hoverlabel=dict(bgcolor=SUPERFICIE, font=dict(family=FUENTE, color=TINTA)),
    )
    fig.add_annotation(text="<br>".join(r_fuente), x=0, y=0, xref="paper", yref="paper", yanchor="top", yshift=-46,
                       showarrow=False, xanchor="left", align="left", font=dict(size=11, color=GRIS))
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


def fig_historico_proyectado(df):
    if df.empty:
        return figura_vacia("Churn histórico y proyectado")
    t = df.groupby("corte").agg(real=("churn_60d", "mean"), esperado=("score", "mean"), cuentas=("account_id", "size"))
    meses = [etiqueta_mes(c) for c in t.index]
    reales = t["real"].notna()
    fig = go.Figure()
    fig.add_trace(go.Bar(x=[m for m, r in zip(meses, reales) if r], y=t.loc[reales, "real"] * 100, marker_color=MARCA,
                         text=[f"<b>{v * 100:.1f} %</b>" for v in t.loc[reales, "real"]], textposition="outside",
                         cliponaxis=False, customdata=t.loc[reales, "cuentas"],
                         hovertemplate="%{x}<br>Churn real: %{y:.1f} %<br>Cuentas: %{customdata:,}<extra></extra>"))
    fig.add_trace(go.Scatter(x=meses, y=t["esperado"] * 100, mode="lines+markers", line=dict(color=ROJO, width=3, dash="dot"),
                             marker=dict(size=10, color=[ROJO if not r else SUPERFICIE for r in reales],
                                         line=dict(color=ROJO, width=2)),
                             hovertemplate="%{x}<br>Churn esperado por el modelo: %{y:.1f} %<extra></extra>"))
    ultimo = t.index[-1]
    fig.add_annotation(x=meses[-1], y=float(t.loc[ultimo, "esperado"] * 100), text=f"Proyectado: {t.loc[ultimo, 'esperado'] * 100:.1f} %",
                       showarrow=False, yshift=18, font=dict(color=ROJO, size=12))
    fig.add_annotation(x=meses[0], y=float(t["real"].dropna().iloc[0] * 100) if reales.any() else 0, text="Real",
                       showarrow=False, yshift=30, font=dict(color=MARCA, size=12))
    fig.update_yaxes(title_text="Churn a 60 días (%)", range=[0, max(t["real"].max(skipna=True) or 0, t["esperado"].max()) * 100 * 1.4])
    return estilo(fig, "El modelo sigue de cerca el churn real y proyecta lo que viene para las cuentas de hoy",
                  "Barras = % que canceló en los 60 días siguientes (solo mayo a agosto ya tienen desenlace) · "
                  "línea = probabilidad promedio del modelo; los puntos rellenos son proyección", ancho=80)


def fig_tasa_cohortes(cuenta_mes):
    if cuenta_mes.empty:
        return figura_vacia("Bajas por cohorte")
    t = (cuenta_mes.groupby(["mes", "anio_alta"])["estado_en_mes"]
         .agg(tasa=lambda s: (s == "baja_este_mes").mean() * 100, cuentas="size").reset_index())
    colores = {2022: GRIS_CLARO, 2023: MARCA_CLARA, 2024: MARCA, 2025: NARANJA, 2026: ROJO}
    fig = go.Figure()
    for anio, g in t.groupby("anio_alta"):
        g = g[g["cuentas"] >= 20]
        if g.empty:
            continue
        meses = [etiqueta_mes(m) for m in g["mes"]]
        fig.add_trace(go.Scatter(x=meses, y=g["tasa"], mode="lines+markers", line=dict(color=colores.get(anio, GRIS), width=2.5),
                                 customdata=g["cuentas"], name=str(anio),
                                 hovertemplate=f"Alta en {anio}<br>%{{x}}: %{{y:.1f}} %<br>Cuentas: %{{customdata:,}}<extra></extra>"))
        fig.add_annotation(x=meses[-1], y=float(g["tasa"].iloc[-1]), text=f"<b>{anio}</b>", showarrow=False, xanchor="left",
                           xshift=8, font=dict(color=colores.get(anio, GRIS), size=12))
    total = cuenta_mes.groupby("mes")["estado_en_mes"].apply(lambda s: (s == "baja_este_mes").mean() * 100)
    fig.update_yaxes(title_text="Bajas del mes / cuentas del mes (%)", rangemode="tozero")
    return estilo(fig, f"Cada mes se va {total.min():.1f} % a {total.max():.1f} % de las cuentas, y las cohortes nuevas se van más rápido",
                  "Tasa mensual de bajas por año de alta (cohorte cerrada: comparar tasas, no conteos) · cohortes con 20 cuentas o más")


def fig_churn_categoria(df, columna, orden, titulo, subtitulo, colores=None, etiquetas=None, horizontal=False, alto=None):
    d = df[df["churn_60d"].notna()]
    if d.empty:
        return figura_vacia(titulo)
    t = d.groupby(columna)["churn_60d"].agg(["mean", "size"]).reindex(orden).dropna()
    t = t[t["size"] >= 15]
    if t.empty:
        return figura_vacia(titulo)
    nombres = [etiquetas.get(i, i) if etiquetas else str(i) for i in t.index]
    colores = [colores.get(i, MARCA) for i in t.index] if isinstance(colores, dict) else (colores or MARCA)
    textos = [f"<b>{m * 100:.1f} %</b> · {int(n):,} casos" if horizontal else f"<b>{m * 100:.1f} %</b><br>{int(n):,} casos"
              for m, n in zip(t["mean"], t["size"])]
    promedio = d["churn_60d"].mean() * 100
    if horizontal:
        fig = go.Figure(go.Bar(x=t["mean"] * 100, y=nombres, orientation="h", marker_color=colores, text=textos,
                               textposition="outside", cliponaxis=False,
                               hovertemplate="%{y}<br>Churn: %{x:.1f} %<extra></extra>"))
        fig.add_vline(x=promedio, line_dash="dot", line_color=TINTA, line_width=1.5)
        fig.update_xaxes(title_text="Churn a 60 días (%)", range=[0, t["mean"].max() * 100 * 1.5])
        fig.update_yaxes(autorange="reversed")
    else:
        fig = go.Figure(go.Bar(x=nombres, y=t["mean"] * 100, marker_color=colores, text=textos, textposition="outside",
                               cliponaxis=False, hovertemplate="%{x}<br>Churn: %{y:.1f} %<extra></extra>"))
        fig.add_hline(y=promedio, line_dash="dot", line_color=TINTA, line_width=1.5)
        fig.update_yaxes(title_text="Churn a 60 días (%)", range=[0, t["mean"].max() * 100 * 1.4])
    fig.add_annotation(text=f"Promedio {promedio:.1f} %", x=1, y=1, xref="paper", yref="paper", showarrow=False,
                       xanchor="right", yanchor="bottom", font=dict(size=11, color=TINTA))
    return estilo(fig, titulo, subtitulo, alto=alto)


def fig_porcentaje_mensual(cuenta_mes, columna, titulo, subtitulo, eje):
    if cuenta_mes.empty:
        return figura_vacia(titulo)
    t = cuenta_mes.groupby("mes")[columna].apply(lambda s: (s > 0).mean() * 100)
    meses = [etiqueta_mes(m) for m in t.index]
    fig = go.Figure(go.Scatter(x=meses, y=t.values, mode="lines+markers+text", line=dict(color=MARCA, width=3),
                               marker=dict(size=8, color=MARCA), text=[f"{v:.0f} %" for v in t.values],
                               textposition="top center", hovertemplate="%{x}: %{y:.1f} %<extra></extra>"))
    fig.update_yaxes(title_text=eje, range=[0, max(t.max() * 1.35, 5)])
    return estilo(fig, titulo.format(minimo=t.min(), maximo=t.max(), inicio=t.iloc[0], fin=t.iloc[-1]), subtitulo)


def fig_uso_antes(bajas, referencia):
    if bajas.empty:
        return figura_vacia("El uso antes de cancelar")
    t = bajas.groupby("meses_antes").agg(chats=("n_chats", "median"), dias=("prop_dias_activos", "median"),
                                         cuentas=("account_id", "nunique")).sort_index(ascending=False)
    etiquetas = ["Mes de la baja" if m == 0 else "1 mes antes" if m == 1 else f"{m} meses antes" for m in t.index]
    fig = go.Figure(go.Scatter(x=etiquetas, y=t["chats"], mode="lines+markers+text", line=dict(color=ROJO, width=3),
                               marker=dict(size=9, color=ROJO), text=[f"<b>{v:,.0f}</b>" for v in t["chats"]],
                               textposition="top center", customdata=np.stack([t["dias"] * 100, t["cuentas"]], axis=-1),
                               hovertemplate="%{x}: %{y:,.0f} chats<br>Días activos: %{customdata[0]:.0f} %"
                                             "<br>Cuentas: %{customdata[1]:,}<extra></extra>"))
    if pd.notna(referencia):
        fig.add_hline(y=referencia, line_dash="dash", line_color=MARCA, line_width=2)
        fig.add_annotation(x=etiquetas[-1], y=referencia, text=f"Cuenta que sigue activa: {referencia:,.0f} chats",
                           showarrow=False, yshift=12, xanchor="right", font=dict(color=MARCA, size=12))
    fig.update_yaxes(title_text="Chats del mes (mediana)", range=[0, max(t["chats"].max(), referencia if pd.notna(referencia) else 0) * 1.3])
    return estilo(fig, "El uso se apaga meses antes de la baja: hay tiempo para actuar",
                  "Mediana de chats por mes de las cuentas que cancelaron, alineadas al mes de su baja (el mes de la baja es parcial)")


def fig_motivos(df, motivos):
    canceladas = df[df["churn_60d"] == 1].sort_values("corte").drop_duplicates("account_id", keep="last")
    total = len(canceladas)
    canceladas = canceladas.merge(motivos, on="account_id", how="inner")
    if canceladas.empty:
        return figura_vacia("¿Qué dicen al irse?")
    t = canceladas["motivo"].value_counts(normalize=True).sort_values() * 100
    colores = [ROJO if m == "Problemas técnicos" else MARCA_MEDIA for m in t.index]
    fig = go.Figure(go.Bar(x=t.values, y=t.index, orientation="h", marker_color=colores,
                           text=[f"<b>{v:.0f} %</b>" for v in t.values], textposition="outside", cliponaxis=False,
                           hovertemplate="%{y}: %{x:.1f} %<extra></extra>"))
    fig.update_xaxes(title_text="% de las respuestas de salida", range=[0, t.max() * 1.25])
    sin_respuesta = (1 - len(canceladas) / total) * 100 if total else 0
    return estilo(fig, f"«{t.index[-1]}» es el motivo más citado; {sin_respuesta:.0f} % se fue sin contestar la encuesta",
                  f"Última respuesta de la encuesta de salida · {len(canceladas):,} de {total:,} cuentas que cancelaron · "
                  "rojo = motivo ligado al canal")


def fig_por_corte(df):
    d = df[df["churn_60d"].notna()].dropna(subset=["caida_50"])
    if d.empty or d["caida_50"].nunique() < 2:
        return figura_vacia("La caída de chats y el churn")
    t = d.groupby(["corte", "caida_50"])["churn_60d"].mean().unstack() * 100
    meses = [etiqueta_mes(c) for c in t.index]
    fig = go.Figure()
    for col, nombre, color in [(1.0, "Con caída ≥50 %", ROJO), (0.0, "Sin caída", MARCA)]:
        textos = [f"{nombre}<br><b>{v:.0f} %</b>" if i == 0 else f"<b>{v:.0f} %</b>" for i, v in enumerate(t[col])]
        fig.add_trace(go.Bar(x=meses, y=t[col], marker_color=color, text=textos, textposition="outside", cliponaxis=False,
                             hovertemplate=f"{nombre}<br>%{{x}}: %{{y:.1f}} %<extra></extra>"))
    veces = t[1.0] / t[0.0]
    fig.update_layout(barmode="group", bargap=0.35)
    fig.update_yaxes(title_text="Churn a 60 días (%)", range=[0, t.max().max() * 1.35])
    return estilo(fig, f"Las cuentas con caída de chats cancelan {veces.min():.1f} a {veces.max():.1f} veces más, todos los meses",
                  "Caída = chats del mes ≤ la mitad del promedio de los 2 meses previos · churn = baja en los 60 días siguientes",
                  ancho=90)


def comparar_senales(df):
    d0 = df[df["churn_60d"].notna()]
    filas = []
    for tipo, nombre, col in [("Canal", "WhatsApp Web desconectado", "wa_desconectado"),
                              ("Uso", "Caída ≥50 % de chats", "caida_50"),
                              ("Uso", "Uso bajo 2 meses seguidos", "uso_bajo_dias_2m"),
                              ("Contexto", "En mora al cierre", "mora"),
                              ("Contexto", "Tuvo reunión con el equipo (3 meses)", "con_reunion_3m"),
                              ("Contexto", "Abrió tickets de soporte (3 meses)", "tickets_3m")]:
        d = d0.dropna(subset=[col])
        con, sin = d.loc[d[col] == 1, "churn_60d"], d.loc[d[col] == 0, "churn_60d"]
        if len(con) < 20 or len(sin) < 20 or sin.mean() == 0:
            continue
        filas.append({"tipo": tipo, "senal": nombre, "con": con.mean() * 100, "sin": sin.mean() * 100,
                      "veces": con.mean() / sin.mean(), "casos_con": len(con), "pct_casos": len(con) / len(d) * 100})
    return pd.DataFrame(filas)


def fig_senales(df):
    t = comparar_senales(df)
    if t.empty:
        return figura_vacia("¿Qué señal anticipa la baja?")
    t = t.sort_values("veces")
    etiquetas = [f"<b>{r.tipo}</b> · {r.senal}" for r in t.itertuples()]
    fig = go.Figure()
    for y, r in zip(etiquetas, t.itertuples()):
        fig.add_trace(go.Scatter(x=[r.sin, r.con], y=[y, y], mode="lines", line=dict(color=BORDE, width=6), hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=t["sin"], y=etiquetas, mode="markers+text", marker=dict(size=14, color=MARCA),
                             text=[f"{v:.1f} %" for v in t["sin"]], textposition="bottom center",
                             hovertemplate="Sin la señal: %{x:.1f} %<extra></extra>"))
    fig.add_trace(go.Scatter(x=t["con"], y=etiquetas, mode="markers+text",
                             marker=dict(size=14, color=[ROJO if v >= 1 else VERDE for v in t["veces"]]),
                             text=[f"{v:.1f} %" for v in t["con"]], textposition="bottom center",
                             customdata=np.stack([t["casos_con"], t["pct_casos"]], axis=-1),
                             hovertemplate="Con la señal: %{x:.1f} %<br>Casos con la señal: %{customdata[0]:,} "
                                           "(%{customdata[1]:.1f} %)<extra></extra>"))
    for y, r in zip(etiquetas, t.itertuples()):
        fig.add_annotation(x=max(r.con, r.sin), y=y, text=f"<b>{r.veces:.1f}×</b>", showarrow=False, xanchor="left",
                           xshift=14, font=dict(size=13, color=ROJO if r.veces >= 2 else GRIS))
    arriba = t.iloc[-1]
    fig.add_annotation(x=arriba["sin"], y=etiquetas[-1], text="Sin la señal", showarrow=False, yshift=20,
                       font=dict(color=MARCA, size=12))
    fig.add_annotation(x=arriba["con"], y=etiquetas[-1], text="Con la señal", showarrow=False, yshift=20,
                       font=dict(color=ROJO, size=12))
    fig.update_xaxes(title_text="Churn a 60 días (%)", range=[0, t[["con", "sin"]].max().max() * 1.3])
    fig.update_yaxes(showgrid=False)
    return estilo(fig, "Uso y canal anticipan la baja; mora y soporte cuentan menos de lo que parece",
                  "Cada fila compara el churn de las cuentas con la señal al cierre del mes contra las que no la tenían. "
                  "Verde = con la señal se van menos")


def fig_indice(df):
    d = df[df["churn_60d"].notna()]
    if d.empty:
        return figura_vacia("Índice de adopción y churn")
    orden = ["0 a 2 de 5", "3 de 5", "4 de 5", "5 de 5"]
    t = d.groupby("grupo_indice")["churn_60d"].agg(["mean", "size"]).reindex(orden).dropna()
    colores = {"0 a 2 de 5": ROJO, "3 de 5": NARANJA, "4 de 5": MARCA_MEDIA, "5 de 5": MARCA}
    fig = go.Figure(go.Bar(x=t.index, y=t["mean"] * 100, marker_color=[colores[g] for g in t.index],
                           text=[f"<b>{m * 100:.1f} %</b><br>{int(n):,} casos" for m, n in zip(t["mean"], t["size"])],
                           textposition="outside", cliponaxis=False,
                           hovertemplate="%{x} componentes<br>Churn: %{y:.1f} %<extra></extra>"))
    fig.update_yaxes(title_text="Churn a 60 días (%)", range=[0, t["mean"].max() * 100 * 1.35])
    fig.update_xaxes(title_text="Componentes de adopción que cumple la cuenta al cierre del mes")
    titulo = "Mientras más componentes de adopción cumple la cuenta, menos cancela"
    if {"5 de 5", "0 a 2 de 5"} <= set(t.index):
        titulo = (f"Con los 5 componentes de adopción el churn es {t.loc['5 de 5', 'mean'] * 100:.1f} %; "
                  f"con 2 o menos, {t.loc['0 a 2 de 5', 'mean'] * 100:.1f} %")
    return estilo(fig, titulo, "Componentes: uso frecuente, volumen de chats, uso estable, conversaciones completas y "
                               "canal conectado (definiciones en «Qué hacemos»)")


def fig_canal(df):
    d = df[df["churn_60d"].notna() & df["estado_wa"].isin(["Conectado", "Desconectado"])]
    if d.empty or d["estado_wa"].nunique() < 2:
        return figura_vacia("El canal y el uso")
    t = d.groupby(["nivel_adopcion", "estado_wa"])["churn_60d"].agg(["mean", "size"]).reset_index()
    nombres = {"Baja (<25% de días)": "Uso bajo", "Media (25–75%)": "Uso medio", "Alta (>75%)": "Uso alto"}
    fig = go.Figure()
    for estado, color in [("Desconectado", ROJO), ("Conectado", MARCA)]:
        s = t[t["estado_wa"] == estado].set_index("nivel_adopcion").reindex(ORDEN_NIVELES).dropna()
        textos = [f"{estado}<br><b>{v * 100:.0f} %</b>" if i == 0 else f"<b>{v * 100:.0f} %</b>" for i, v in enumerate(s["mean"])]
        fig.add_trace(go.Bar(x=[nombres[n] for n in s.index], y=s["mean"] * 100, marker_color=color, text=textos,
                             textposition="outside", cliponaxis=False, customdata=s["size"],
                             hovertemplate=f"WhatsApp Web {estado.lower()}<br>%{{x}}: %{{y:.1f}} %"
                                           "<br>Casos: %{customdata:,}<extra></extra>"))
    fig.update_layout(barmode="group", bargap=0.35)
    fig.update_yaxes(title_text="Churn a 60 días (%)", range=[0, t["mean"].max() * 100 * 1.35])
    bajo = t[(t["nivel_adopcion"] == "Baja (<25% de días)")].set_index("estado_wa")["size"]
    sub = "Solo cuentas con WhatsApp Web conectado o desconectado (más de 24 h) al cierre del mes"
    if {"Conectado", "Desconectado"} <= set(bajo.index):
        sub += f" · entre las de uso bajo, {int(bajo['Desconectado']):,} de {int(bajo.sum()):,} ya tenían el canal desconectado"
    return estilo(fig, "El canal desconectado sube el riesgo, pero se apaga junto con el uso", sub)


def fig_captura(prueba, fraccion_k, umbral):
    y = prueba["churn_60d"].astype(int).to_numpy()
    n = len(y)
    x = np.arange(1, n + 1) / n * 100
    modelo = captura(y, prueba["score"], prueba["account_id"]) * 100
    caida = prueba["caida_50"]
    grupos = [prueba[caida == 1], prueba[caida == 0], prueba[caida.isna()]]
    regla = np.concatenate([np.full(len(g), g["churn_60d"].mean()) for g in grupos if len(g)]).cumsum() / y.sum() * 100
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=[0, 100], y=[0, 100], mode="lines", line=dict(color=GRIS_CLARO, dash="dot"), hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=x, y=regla, mode="lines", line=dict(color=NARANJA, width=2, dash="dash"),
                             hovertemplate="Regla simple · %{x:.0f} % revisado: %{y:.0f} % de las bajas<extra></extra>"))
    fig.add_trace(go.Scatter(x=x, y=modelo, mode="lines", line=dict(color=MARCA, width=3),
                             hovertemplate="Modelo · %{x:.0f} % revisado: %{y:.0f} % de las bajas<extra></extra>"))
    k = max(1, int(np.ceil(fraccion_k * n)))
    encontradas = modelo[k - 1]
    fig.add_vline(x=fraccion_k * 100, line_dash="dash", line_color=TINTA, line_width=1.5)
    fig.add_annotation(x=fraccion_k * 100, y=encontradas, text=f"<b>Tu capacidad: {encontradas:.0f} % de las bajas</b><br>"
                       f"({int(round(encontradas * y.sum() / 100))} de {y.sum()}; al azar {fraccion_k * y.sum():.0f})",
                       showarrow=True, arrowhead=2, ax=70, ay=40, xanchor="left", font=dict(color=TINTA, size=12),
                       bgcolor=SUPERFICIE, bordercolor=BORDE)
    alertas = (prueba["score"] >= umbral).mean() * 100
    fig.add_vline(x=alertas, line_dash="dot", line_color=ROJO, line_width=1.5)
    fig.add_annotation(x=alertas, y=8, text=f"Umbral {umbral:.3f}", showarrow=False, xanchor="left", xshift=4,
                       font=dict(color=ROJO, size=11))
    fig.add_annotation(x=35, y=modelo[int(0.35 * n)], text="Modelo", showarrow=False, yshift=14, font=dict(color=MARCA, size=12))
    fig.add_annotation(x=70, y=regla[int(0.7 * n)], text="Regla: caída ≥50 % primero", showarrow=False, yshift=-16,
                       font=dict(color=NARANJA, size=12))
    fig.add_annotation(x=80, y=80, text="Al azar", showarrow=False, yshift=12, font=dict(color=GRIS, size=12))
    fig.update_xaxes(title_text="% de cuentas revisadas (de mayor a menor score)", range=[0, 100])
    fig.update_yaxes(title_text="% de las bajas encontradas", range=[0, 105])
    return estilo(fig, f"Con la capacidad elegida se encuentra el {encontradas:.0f} % de las bajas revisando el "
                       f"{fraccion_k * 100:.0f} % de la cartera",
                  f"Prueba con el corte de agosto ({n:,} cuentas, {y.sum()} bajas), que el modelo nunca vio al entrenar", alto=430)


def fig_calibracion(prueba):
    t = pd.DataFrame({"p": prueba["score"], "y": prueba["churn_60d"]})
    t["quintil"] = pd.qcut(t["p"], 5, labels=["Q1", "Q2", "Q3", "Q4", "Q5"])
    c = t.groupby("quintil", observed=True).agg(esperado=("p", "mean"), real=("y", "mean"), cuentas=("y", "size"))
    fig = go.Figure()
    fig.add_trace(go.Bar(x=c.index, y=c["esperado"] * 100, marker_color=MARCA_CLARA,
                         text=[f"{v * 100:.1f} %" for v in c["esperado"]], textposition="outside", cliponaxis=False,
                         hovertemplate="%{x} · esperado: %{y:.1f} %<extra></extra>"))
    fig.add_trace(go.Bar(x=c.index, y=c["real"] * 100, marker_color=MARCA,
                         text=[f"<b>{v * 100:.1f} %</b>" for v in c["real"]], textposition="outside", cliponaxis=False,
                         hovertemplate="%{x} · real: %{y:.1f} %<extra></extra>"))
    fig.add_annotation(x="Q1", y=float(c["esperado"].iloc[0] * 100), text="Esperado", showarrow=False, yshift=30,
                       xshift=-18, font=dict(color=GRIS, size=11))
    fig.add_annotation(x="Q1", y=float(c["real"].iloc[0] * 100), text="Real", showarrow=False, yshift=30, xshift=18,
                       font=dict(color=MARCA, size=11))
    fig.update_layout(barmode="group", bargap=0.3)
    fig.update_xaxes(title_text="Quintil del score (Q5 = 20 % más riesgoso)")
    fig.update_yaxes(title_text="Churn a 60 días (%)", range=[0, max(c["real"].max(), c["esperado"].max()) * 100 * 1.35])
    return estilo(fig, f"Las probabilidades están calibradas: en el quintil más riesgoso se esperaba "
                       f"{c['esperado'].iloc[-1] * 100:.1f} % y canceló {c['real'].iloc[-1] * 100:.1f} %",
                  "Probabilidad promedio del modelo contra el churn real, prueba de agosto")


def fig_deciles(prueba):
    d = prueba.assign(decil=pd.qcut(prueba["score"].rank(method="first", ascending=False), 10, labels=range(1, 11)).astype(int))
    t = d.groupby("decil")["churn_60d"].agg(["mean", "size"])
    promedio = prueba["churn_60d"].mean() * 100
    colores = [ROJO] + [MARCA] * 2 + [MARCA_MEDIA] * 3 + [MARCA_CLARA] * 4
    fig = go.Figure(go.Bar(x=[str(i) for i in t.index], y=t["mean"] * 100, marker_color=colores,
                           text=[f"<b>{v * 100:.0f} %</b>" for v in t["mean"]], textposition="outside", cliponaxis=False,
                           hovertemplate="Decil %{x}: %{y:.1f} %<extra></extra>"))
    fig.add_hline(y=promedio, line_dash="dot", line_color=TINTA, line_width=1.5)
    fig.add_annotation(x="10", y=promedio, text=f"Promedio {promedio:.1f} %", showarrow=False, yshift=12, xanchor="right",
                       font=dict(color=TINTA, size=11))
    fig.update_xaxes(title_text="Decil de riesgo (1 = 10 % con mayor score)")
    fig.update_yaxes(title_text="Churn real a 60 días (%)", range=[0, t["mean"].max() * 100 * 1.3])
    return estilo(fig, f"El decil 1 canceló {t['mean'].iloc[0] * 100 / promedio:.1f} veces más que el promedio",
                  "El score sí ordena el riesgo · prueba de agosto")


def fig_importancia(importancia):
    t = importancia.head(8).iloc[::-1]
    uso = ~t["variable"].isin(["plan", "antiguedad_dias"])
    fig = go.Figure(go.Bar(x=t["caida_AP"], y=t["nombre"], orientation="h",
                           marker_color=[MARCA if u else GRIS_CLARO for u in uso],
                           error_x=dict(type="data", array=t["desviacion"], color=TINTA, thickness=1.5, width=4),
                           hovertemplate="%{y}: %{x:.3f}<extra></extra>"))
    fig.update_xaxes(title_text="Cuánto baja el AP si se desordena la variable")
    return estilo(fig, "Lo que más pesa: si el uso cae y cada cuánto se usa",
                  "Importancia por permutación en validación · azul = uso, gris = contexto · línea = ± 1 desviación en "
                  "10 repeticiones · es importancia predictiva, no causal")


def fig_perfiles(perfiles):
    t = perfiles.set_index("perfil").reindex(["Uso estable", "Uso muy bajo o nulo", "Descenso de actividad"])
    fig = go.Figure(go.Bar(
        x=t["churn_60d_pct"], y=t.index, orientation="h", marker_color=[COLOR_PERFIL[p] for p in t.index],
        error_x=dict(type="data", symmetric=False, array=t["IC95_sup_pct"] - t["churn_60d_pct"],
                     arrayminus=t["churn_60d_pct"] - t["IC95_inf_pct"], color=TINTA, thickness=1.5, width=5),
        text=[f"<b>{v:.1f} %</b> · {int(n):,} cuentas" for v, n in zip(t["churn_60d_pct"], t["cuentas"])],
        textposition="outside", cliponaxis=False, hovertemplate="%{y}: %{x:.1f} %<extra></extra>"))
    fig.update_xaxes(title_text="Churn a 60 días (%) · intervalo de confianza 95 %", range=[0, t["IC95_sup_pct"].max() * 1.45])
    return estilo(fig, "Las cuentas que van cayendo se van el doble que las que ya no usan LeadSales",
                  "Perfiles formados con K-Means SIN usar el churn (nivel de uso, días activos, cambio y variabilidad de chats) · "
                  "cuentas de agosto", alto=330)


def fig_mapa_prioridad(hoy, umbral_valor, corte_riesgo):
    if hoy.empty:
        return figura_vacia("Mapa de prioridad")
    fig = go.Figure()
    for grupo in ["Monitorear", "Cuidar", "Recuperar", "Atender ya"]:
        d = hoy[hoy["grupo"] == grupo]
        if d.empty:
            continue
        fig.add_trace(go.Scatter(
            x=d["score"] * 100, y=d["valor_acumulado"].clip(lower=50), mode="markers",
            marker=dict(size=9 if grupo == "Atender ya" else 6, color=COLOR_GRUPO[grupo],
                        opacity=0.95 if grupo == "Atender ya" else 0.55, line=dict(width=0.5, color="white")),
            customdata=np.stack([d["account_id"], d["mrr_usd"].round(0), d["anios_cliente"].round(1)], axis=-1),
            hovertemplate=(f"<b>%{{customdata[0]}}</b> · {grupo}<br>Score: %{{x:.1f}} %<br>MRR: $%{{customdata[1]:,}}"
                           "<br>Años como cliente: %{customdata[2]}<extra>Clic para abrir la ficha</extra>")))
    fig.add_vline(x=corte_riesgo, line_dash="dash", line_color=TINTA, line_width=1.5)
    fig.add_hline(y=umbral_valor, line_dash="dash", line_color=TINTA, line_width=1.5)
    for texto, x, y, xa, color in [("ATENDER YA", 0.99, 0.98, "right", ROJO), ("CUIDAR", 0.01, 0.98, "left", MARCA),
                                   ("RECUPERAR", 0.99, 0.02, "right", NARANJA), ("MONITOREAR", 0.01, 0.02, "left", "#5B6475")]:
        fig.add_annotation(text=f"<b>{texto}</b>", x=x, y=y, xref="paper", yref="paper", showarrow=False, xanchor=xa,
                           yanchor="top" if y > 0.5 else "bottom", font=dict(size=12, color=color))
    fig.update_xaxes(title_text="Score de riesgo (%) · la línea marca el 20 % más riesgoso", range=[0, hoy["score"].max() * 105])
    fig.update_yaxes(title_text="Valor del cliente (USD, escala log)", type="log")
    n = int((hoy["grupo"] == "Atender ya").sum())
    return estilo(fig, f"{n:,} cuentas están en riesgo alto y son de las más valiosas: son la prioridad",
                  "Valor del cliente = MRR × meses como cliente · la línea horizontal marca el 25 % más valioso · "
                  "haz clic en un punto para abrir su ficha", alto=460)


def fig_ficha(historial, cuenta):
    h = historial[historial["account_id"] == cuenta].sort_values("mes")
    if h.empty:
        return figura_vacia("Chats por mes", "Sin historial para esta cuenta")
    meses = [etiqueta_mes(m) for m in h["mes"]]
    fig = go.Figure(go.Scatter(x=meses, y=h["n_chats"], mode="lines+markers", line=dict(color=MARCA, width=3),
                               marker=dict(size=8, color=MARCA), customdata=h["dias_activos"],
                               hovertemplate="%{x}: %{y:,} chats · %{customdata} días activos<extra></extra>"))
    fig.add_annotation(x=meses[-1], y=float(h["n_chats"].iloc[-1]), text=f"<b>{int(h['n_chats'].iloc[-1]):,}</b>",
                       showarrow=False, xanchor="left", xshift=8, font=dict(color=TINTA))
    fig.update_yaxes(title_text="Chats del mes", rangemode="tozero")
    maximo, ultimo = int(h["n_chats"].max()), int(h["n_chats"].iloc[-1])
    if maximo > 0 and ultimo < maximo * 0.8:
        titulo = f"{cuenta}: pasó de {maximo:,} chats en su mejor mes a {ultimo:,} en {meses[-1]}"
    else:
        titulo = f"{cuenta}: su uso se mantiene cerca de su máximo ({ultimo:,} chats en {meses[-1]})"
    return estilo(fig, titulo, "Chats por mes, de marzo a octubre de 2026", alto=300)


def fig_explicacion(aportes, valores, referencia):
    t = pd.DataFrame({"aporte": aportes * 100}).sort_values("aporte")
    t = pd.concat([t.head(2), t.tail(4)]).drop_duplicates()
    t = t[t["aporte"].abs() >= 0.1]
    if t.empty:
        return figura_vacia("¿Qué empuja su riesgo?", "Ninguna variable cambia su score de forma notable")

    def formato(v, x):
        if pd.isna(x):
            return "sin dato"
        if v == "plan":
            return str(x)
        if v in ("prop_dias_activos",):
            return f"{x * 100:.0f} %"
        if v in ("caida_chats_50pct", "uso_bajo_2m"):
            return "sí" if x == 1 else "no"
        if v == "cambio_relativo_chats":
            return f"{x * 100:+.0f} %"
        return f"{x:,.0f}"

    etiquetas = [f"{NOMBRES_VARIABLES[v]}: {formato(v, valores[v])} (típico {formato(v, referencia[v])})" for v in t.index]
    fig = go.Figure(go.Bar(x=t["aporte"], y=etiquetas, orientation="h",
                           marker_color=[ROJO if a > 0 else VERDE for a in t["aporte"]],
                           text=[f"<b>{a:+.1f} pts</b>" for a in t["aporte"]], textposition="outside", cliponaxis=False,
                           hovertemplate="%{y}<br>%{x:+.1f} puntos de score<extra></extra>"))
    fig.add_vline(x=0, line_color=TINTA, line_width=1)
    rango = max(t["aporte"].abs().max() * 1.6, 2)
    fig.update_xaxes(title_text="Puntos de score que aporta (rojo = sube el riesgo)", range=[-rango, rango])
    return estilo(fig, "¿Qué empuja el riesgo de esta cuenta?",
                  "Cuánto bajaría su score si esa variable tuviera el valor típico de la cartera (las demás se quedan igual)",
                  alto=300)


def fig_donde_falta(hoy, componente, nombre):
    col = f"c_{componente}"
    t = hoy.groupby("industria")[col].agg(["mean", "size"])
    t = t[t["size"] >= 15]
    if t.empty:
        return figura_vacia("¿Dónde falta más?", "Pocas cuentas por industria con estos filtros")
    t["falta"] = (1 - t["mean"]) * 100
    t = t.sort_values("falta").tail(8)
    promedio = (1 - hoy[col].mean()) * 100
    fig = go.Figure(go.Bar(x=t["falta"], y=t.index, orientation="h",
                           marker_color=[NARANJA if v >= promedio else MARCA_MEDIA for v in t["falta"]],
                           text=[f"<b>{v:.0f} %</b> de {int(n)}" for v, n in zip(t["falta"], t["size"])],
                           textposition="outside", cliponaxis=False,
                           hovertemplate="%{y}: %{x:.0f} % no lo cumple<extra></extra>"))
    fig.add_vline(x=promedio, line_dash="dot", line_color=TINTA, line_width=1.5)
    fig.add_annotation(x=promedio, y=1, yref="paper", text=f"Promedio {promedio:.0f} %", showarrow=False, yshift=8,
                       font=dict(color=TINTA, size=11))
    fig.update_xaxes(title_text="% de cuentas activas que NO cumplen el componente", range=[0, max(t["falta"].max() * 1.3, 10)])
    return estilo(fig, f"{t.index[-1]} es donde más falta «{nombre.lower()}»: {t['falta'].iloc[-1]:.0f} % de sus cuentas",
                  "Industrias con al menos 15 cuentas activas · naranja = por encima del promedio", alto=360)
