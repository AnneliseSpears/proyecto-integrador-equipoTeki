import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
CARPETA_DATOS = RAIZ / "data"
CARPETA_MODELOS = RAIZ / "models"

CORTE_HOY = "2026-10-31"
CORTE_PRUEBA = "2026-08-31"
MESES_ES = {1: "Ene", 2: "Feb", 3: "Mar", 4: "Abr", 5: "May", 6: "Jun", 7: "Jul", 8: "Ago", 9: "Sep", 10: "Oct",
            11: "Nov", 12: "Dic"}
ORDEN_NIVELES = ["Baja (<25% de días)", "Media (25–75%)", "Alta (>75%)"]
ORDEN_COHORTES = ["3 a 6 meses", "6 a 12 meses", "1 a 2 años", "Más de 2 años"]
ESTADOS_WA = ["Conectado", "Desconectado", "Sin WhatsApp Web", "Desconocido"]
PERFILES = ["Descenso de actividad", "Uso muy bajo o nulo", "Uso estable"]

COMPONENTES = {
    "frecuente": ("Uso frecuente", "Usa LeadSales al menos 3 de cada 4 días del mes"),
    "volumen": ("Volumen de conversaciones", "100 chats o más en el mes"),
    "estable": ("Uso estable", "Sin caída ≥50 % de chats contra los 2 meses previos"),
    "profundidad": ("Conversaciones completas", "7 mensajes o más por chat, en promedio"),
    "canal": ("Canal conectado", "WhatsApp Web no está desconectado al cierre (o la cuenta usa la API)"),
}
JUGADA = {
    "frecuente": "Hábito de uso: sesión de 30 min con el equipo de ventas para trabajar sus pendientes en LeadSales "
                 "todos los días, y revisión a las 2 semanas.",
    "volumen": "Más conversaciones: revisar que sus fuentes de leads (Facebook, Instagram, anuncios) estén conectadas "
               "y ofrecer plantillas o Lead Agent para reactivar contactos.",
    "estable": "Diagnóstico de la caída: llamada esta semana («¿qué cambió en tu operación?»). Si es una pausa del "
               "negocio, ofrecer pausar la cuenta en lugar de cancelarla.",
    "profundidad": "Seguimiento completo: capacitación en embudos, respuestas rápidas y Leadbot para que las "
                   "conversaciones no se queden en el primer mensaje.",
    "canal": "Soporte técnico el mismo día: reconectar WhatsApp Web (código QR) y revisar el teléfono vinculado. Es la "
             "acción más rápida y barata.",
}
ACCION_PERFIL = {
    "Descenso de actividad": "Primera prioridad: llamada de diagnóstico y revisar WhatsApp Web.",
    "Uso muy bajo o nulo": "Reactivación o ajuste de plan antes de su renovación.",
    "Uso estable": "Seguimiento normal; atender solo si entra al riesgo alto o desconecta el canal.",
}
GRUPOS = {
    "Atender ya": "Riesgo alto y cliente valioso. Llamada del responsable de la cuenta esta semana: revisar qué cambió "
                  "y cerrar un plan de acción con fecha.",
    "Recuperar": "Riesgo alto. Trabajar el componente de adopción que le falta (sección «Qué hacemos»).",
    "Cuidar": "Cliente valioso con riesgo bajo. Seguimiento de la relación y oportunidades de crecimiento.",
    "Monitorear": "Riesgo bajo. Revisión mensual en el tablero.",
}
ORDEN_GRUPO = {g: i for i, g in enumerate(GRUPOS)}
NOMBRES_VARIABLES = {
    "caida_chats_50pct": "Caída ≥50 % de chats", "prop_dias_activos": "Días activos del mes", "plan": "Plan",
    "uso_bajo_2m": "Menos de 10 chats 2 meses", "cambio_relativo_chats": "Cambio de chats vs mes previo",
    "antiguedad_dias": "Antigüedad", "tendencia_chats_3m": "Tendencia de chats 3 meses",
    "volatilidad_chats_3m": "Volatilidad de chats", "media_chats_3m": "Chats promedio 3 meses",
    "mensajes_ultimo_mes": "Mensajes del mes", "chats_ultimo_mes": "Chats del mes",
}


def etiqueta_mes(fecha):
    fecha = pd.Timestamp(fecha)
    return f"{MESES_ES[fecha.month]} {fecha.year}"


def cargar_modelos():
    riesgo = joblib.load(CARPETA_MODELOS / "modelo_riesgo.joblib")
    perfiles = joblib.load(CARPETA_MODELOS / "modelo_perfiles.joblib")
    ficha = json.loads((CARPETA_MODELOS / "metadata.json").read_text(encoding="utf-8"))
    return riesgo, perfiles, ficha


def asignar_perfil(df, perfiles):
    grupos = perfiles["kmeans"].predict(perfiles["escalador"].transform(df[perfiles["variables"]]))
    nombres = {int(k): v for k, v in perfiles["nombres"].items()}
    return [nombres[perfiles["mapa_grupo"][int(g)]] for g in grupos]


def explicar(df, modelo, variables, referencia):
    base_score = modelo.predict_proba(df[variables])[:, 1]
    aportes = {}
    for v in variables:
        cambiado = df[variables].copy()
        cambiado[v] = referencia[v]
        aportes[v] = base_score - modelo.predict_proba(cambiado)[:, 1]
    return pd.DataFrame(aportes, index=df.index)


def cargar_todo():
    riesgo, perfiles, ficha = cargar_modelos()
    modelo, variables = riesgo["modelo"], riesgo["variables"]

    base = pd.read_csv(CARPETA_DATOS / "base_cortes.csv", parse_dates=["corte"])
    base["score"] = modelo.predict_proba(base[variables])[:, 1]
    base["grupo_indice"] = pd.cut(base["indice_adopcion"], bins=[-1, 2, 3, 4, 5],
                                  labels=["0 a 2 de 5", "3 de 5", "4 de 5", "5 de 5"]).astype(str)
    base["anio_alta"] = base["anio_alta"].astype(int)

    cuenta_mes = pd.read_csv(CARPETA_DATOS / "cuenta_mes.csv", parse_dates=["mes"])
    uso_antes = pd.read_csv(CARPETA_DATOS / "uso_antes_baja.csv", parse_dates=["mes", "fecha_baja"])
    uso_antes = uso_antes.merge(cuenta_mes[["account_id", "anio_alta"]].drop_duplicates("account_id"),
                                on="account_id", how="left")
    motivos = pd.read_csv(CARPETA_DATOS / "motivos_cancelacion.csv")
    perfil_activas = pd.read_csv(CARPETA_DATOS / "perfil_activas.csv")

    prueba = base[base["corte"] == CORTE_PRUEBA].copy()
    prueba["perfil"] = asignar_perfil(prueba, perfiles)

    hoy = base[base["corte"] == CORTE_HOY].copy()
    hoy["perfil"] = asignar_perfil(hoy, perfiles)
    hoy["decil_riesgo"] = pd.qcut(hoy["score"].rank(method="first", ascending=False), 10, labels=range(1, 11)).astype(int)
    hoy = hoy.merge(perfil_activas, on="account_id", how="left")
    hoy["faltan"] = len(COMPONENTES) - hoy["indice_adopcion"]
    hoy["anios_cliente"] = hoy["antiguedad_dias"] / 365.25
    hoy["valor_acumulado"] = hoy["mrr_usd"] * hoy["antiguedad_dias"] / 30.44
    umbral_valor = float(hoy["valor_acumulado"].quantile(0.75))
    hoy["riesgo_alto"] = hoy["decil_riesgo"] <= 2
    hoy["valioso"] = hoy["valor_acumulado"] >= umbral_valor
    hoy["grupo"] = np.select([hoy["riesgo_alto"] & hoy["valioso"], hoy["riesgo_alto"], hoy["valioso"]],
                             ["Atender ya", "Recuperar", "Cuidar"], default="Monitorear")
    hoy["ingreso_riesgo"] = hoy["score"] * hoy["mrr_usd"] * 12
    hoy = hoy.sort_values(["score", "faltan", "mrr_usd", "account_id"], ascending=[False, False, False, True])
    hoy["posicion"] = np.arange(1, len(hoy) + 1)
    hoy = hoy.reset_index(drop=True)

    referencia = {v: (hoy[v].mode().iloc[0] if v == "plan" else hoy[v].median()) for v in variables}
    aportes = explicar(hoy, modelo, variables, referencia)

    historial = cuenta_mes[["account_id", "mes", "n_chats", "dias_activos"]]
    return {
        "base": base, "hoy": hoy, "prueba": prueba, "cuenta_mes": cuenta_mes, "uso_antes": uso_antes,
        "motivos": motivos, "historial": historial, "aportes": aportes, "referencia": referencia,
        "ficha": ficha, "umbral_modelo": float(riesgo["umbral"]), "umbral_valor": umbral_valor,
        "variables": variables,
        "importancia": pd.read_csv(CARPETA_DATOS / "importancia_variables.csv"),
        "comparacion": pd.read_csv(CARPETA_DATOS / "comparacion_modelos.csv"),
        "por_corte": pd.read_csv(CARPETA_DATOS / "desempeno_por_corte.csv"),
        "perfiles_agosto": pd.read_csv(CARPETA_DATOS / "perfiles_agosto.csv"),
        "transicion": pd.read_csv(CARPETA_DATOS / "transicion_perfiles.csv"),
    }


def filtrar(df, cohortes=None, planes=None, segmentos=None, industrias=None, estados_wa=None):
    m = pd.Series(True, index=df.index)
    if cohortes:
        m &= df["anio_alta"].isin(cohortes)
    if planes:
        m &= df["plan"].isin(planes)
    if segmentos:
        m &= df["segmento"].isin(segmentos)
    if industrias:
        m &= df["industria"].isin(industrias)
    if estados_wa and "estado_wa" in df.columns:
        m &= df["estado_wa"].isin(estados_wa)
    return df[m]


def captura(y, score, ids=None):
    y = np.asarray(y)
    ids = np.arange(len(y)) if ids is None else np.asarray(ids)
    orden = np.lexsort((ids, -np.asarray(score)))
    return np.cumsum(y[orden]) / max(y.sum(), 1)


def metricas_umbral(y, score, umbral):
    y, pred = np.asarray(y), (np.asarray(score) >= umbral).astype(int)
    tp = int(((pred == 1) & (y == 1)).sum())
    alertas = int(pred.sum())
    return {"alertas": alertas, "pct_alertas": alertas / len(y) * 100, "bajas_detectadas": tp,
            "recall": tp / max(y.sum(), 1) * 100, "precision": tp / alertas * 100 if alertas else 0.0}


def que_falta(fila):
    faltan = [COMPONENTES[c][0] for c in COMPONENTES if fila[f"c_{c}"] == 0]
    return ", ".join(faltan) if faltan else "Nada"


def ordenar_grupos(df):
    return (df.assign(_g=df["grupo"].map(ORDEN_GRUPO))
            .sort_values(["_g", "ingreso_riesgo", "score", "faltan", "account_id"], ascending=[True, False, False, False, True])
            .drop(columns="_g"))
