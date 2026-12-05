# Proyecto integrador - Equipo Teki

Nombre del proyecto: LeadSales · Monitor de adopción y riesgo de churn

> **Pregunta directiva:** ¿Cómo identificar si la baja adopción de funcionalidades y canales anticipa la cancelación?

## Evidencia 6 (entrega final)

La entrega final está en la carpeta [`evidencia6/`](evidencia6/README.md): aplicación en Dash, modelos serializados, datos procesados y cuadernos del proceso completo. Para correrla:

```
pip install -r evidencia6/requirements.txt
python evidencia6/app/app.py
```

## Estructura
- docs/ux: entregables de UX
- docs/ui: entregables de UI
- app: tablero en Streamlit (`streamlit run app/app.py`)
- dash: tablero final en Dash (`python dash/app.py`): narrativa en 4 actos, índice de adopción, lista de prioridad con ficha por cuenta y centro de adopción
- modelos: modelos entrenados y serializados con joblib (`modelo_riesgo.joblib`, `modelo_perfiles.joblib`) y su ficha técnica (`metadata.json`)
- datos: archivos que usa el tablero
- evidencia5: notebook de la Evidencia 5 (`Evidencia5_Teky_Dashboard.ipynb`), con el código de todas las visualizaciones del prototipo de Figma
- .streamlit/config.toml: tema de Streamlit con la paleta del prototipo

## Cambio de enfoque del tablero (a partir del Laboratorio 9)

En los primeros laboratorios de Streamlit el tablero solo mostraba las **cancelaciones** y sus motivos. Con la **Evidencia 4** (modelado) ya contamos con los datos v3 de LeadSales (corte 31-oct-2026) y con una respuesta a nuestra pregunta. Por eso reenfocamos el tablero para que la conteste directamente:

- **Antes:** ¿cuántas cuentas cancelan y por qué?
- **Ahora:** ¿las cuentas que bajan su uso o desconectan su canal cancelan más en los 60 días siguientes? ¿Qué señal anticipa mejor la cancelación? ¿Cuáles cuentas debería revisar primero Customer Success?

Las cancelaciones no se eliminan: ahora son la pestaña **"¿Por qué se van?"**. La caída de uso dice *cuándo* actuar y el motivo de cancelación dice *qué* ofrecer.

Este enfoque es también más fiel al wireframe del Dashboard principal en Figma, que ya estaba diseñado alrededor de la adopción y de la tabla "Cuentas con mayor disminución de actividad".

## Datos

| Archivo | Qué contiene |
|---|---|
| `datos/panel_mensual.csv` | Una fila por cuenta y mes: chats, días activos, plan, segmento, industria |
| `datos/perfil_cuentas.csv` | Una fila por cuenta: fecha de alta y de baja (el desenlace) |
| `datos/cancelaciones.csv` | Motivo que dio cada cuenta al cancelar |
| `datos/historial_canales_eventos.csv` | Conexiones y desconexiones de canales (se usa WhatsApp Web) |
| `datos/scores_modelo_hoy.csv` | Score de riesgo (Extra Trees) y perfil de adopción (K-Means) de cada cuenta al 31-oct-2026. Lo genera el notebook de la Evidencia 5 con los modelos guardados en `modelos/` |

## Tablero final en Dash (versión con retroalimentación)

La historia se lee en 4 actos, cada gráfica tiene un título que enuncia la conclusión, subtítulo, fuente y etiquetas directas (sin leyendas):

| Acto | Pregunta de Customer Success | Qué se ve |
|---|---|---|
| 1 | ¿Hay un problema? | Churn a 60 días y riesgo con caída de chats, mes por mes |
| 2 | ¿Qué lo anticipa? | Señales de uso, canal y contexto; **índice de adopción** (0 a 5 componentes); canal × uso; uso antes de la baja |
| 3 | ¿Quién está en riesgo hoy? | Lista de prioridad sin empates arbitrarios (score → componentes faltantes → MRR) y **ficha de cada cuenta** al hacer clic |
| 4 | ¿Qué hacemos? | **Centro de adopción**: eliges un componente y obtienes evidencia, jugada sugerida, dónde falta más y la lista exportable |

**Índice de adopción.** Cinco componentes medidos al cierre de cada mes: uso frecuente (≥ 75 % de los días), volumen (≥ 100 chats), uso estable (sin caída ≥ 50 %), conversaciones completas (≥ 7 mensajes por chat) y canal conectado (WhatsApp Web no desconectado). Con los 5 componentes el churn a 60 días es 5.7 %; con 2 o menos, 26.9 %.

**Filtros:** periodo, plan, segmento, industria, estado de WhatsApp Web y perfil de adopción (K-Means).

**Modelos serializados.** El notebook de la Evidencia 5 entrena el Extra Trees y el K-Means una sola vez y los guarda en `modelos/` con joblib; en las siguientes ejecuciones los carga sin reentrenar. El tablero no entrena nada: lee `datos/scores_modelo_hoy.csv` y `modelos/metadata.json`.

**Por qué Plotly + Dash.** El tablero es para explorar la cartera: detalle al pasar el mouse, zoom, filtros que mueven todo, tablas que se ordenan y exportan, y clic en una cuenta para abrir su ficha. Matplotlib solo produce imágenes fijas; se usa únicamente en el notebook como anexo estático.

## Qué responde el tablero

| Parte de la pregunta | Cómo se mide | Dónde se ve |
|---|---|---|
| Baja adopción de **funcionalidades** (uso) | Caída ≥50% de chats, días activos y uso bajo 2 meses seguidos | Indicadores, gráficas principales y comparación de señales |
| Baja adopción de **canales** | WhatsApp Web desconectado al cierre del mes | Comparación de señales y gráfica "¿El canal suma algo al uso?" |
| **Anticipa** la cancelación | Cuentas activas al cierre de cada mes que cancelan en los 60 días siguientes | Todo el tablero |
| ¿A quién revisar primero? | Cuentas con la señal en el último mes | Tabla "Cuentas con mayor caída" |
| ¿Quién está en riesgo **hoy** y qué hacer? | Score del modelo de la Evidencia 4 y perfil de K-Means | Sección "¿Quién está en riesgo hoy?" |
| ¿Por qué se van? | Motivo de la encuesta de cancelación | Pestaña "¿Por qué se van?" |

## Colores (Evidencia 5)

Streamlit, Dash y el prototipo de Figma usan la misma paleta:

| Rol | Color | Uso |
|---|---|---|
| 60 % · Fondo | `#F5F6FA` / `#FFFFFF` | Página, tarjetas y barra lateral |
| 30 % · Marca | `#4145E3` | Logo, menú activo, filtros y serie de referencia de las gráficas |
| 10 % · Acento | `#E3DE41` | Solo botones de acción en el prototipo (complementario de la marca) |
| Riesgo | `#DC2626` | Cuentas con la señal, decil 1, perfil en descenso |
| Advertencia | `#C2410C` | Avisos y perfil de uso nulo |
| Texto | `#202B37` / `#637083` | Texto principal y secundario |

## Cómo correrlo

```
python -m venv .venv
.venv\Scripts\Activate.ps1        # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
streamlit run app/app.py      # versión Streamlit (desde la raíz, para que tome .streamlit/config.toml)
python dash/app.py            # versión Dash (http://localhost:8050)
```

### Render
https://prueba-render-mwxj.onrender.com/
