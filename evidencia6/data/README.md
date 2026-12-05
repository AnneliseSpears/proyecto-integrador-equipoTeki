# Datos procesados

Todos los archivos de esta carpeta los genera el cuaderno indicado a partir de los datos crudos de LeadSales (versión 3, corte 31-oct-2026). Son los únicos datos que lee la aplicación. No contienen nombres, correos ni teléfonos: las cuentas vienen con seudónimo (`WS-00001`).

| Archivo | Lo genera | Una fila es | Filas |
|---|---|---|---|
| `base_cortes.csv` | 01 | Una cuenta activa al cierre de un mes (mayo a octubre) | 12,396 |
| `cuenta_mes.csv` | 01 | Un mes de cliente pagador de una cuenta (marzo a octubre) | 20,831 |
| `uso_antes_baja.csv` | 01 | Un mes de una cuenta que canceló, de 0 a 4 meses antes de su baja | 4,796 |
| `motivos_cancelacion.csv` | 01 | Una cuenta que contestó la encuesta de salida (su última respuesta) | 1,050 |
| `perfil_activas.csv` | 01 | Una cuenta activa al 31-oct (solo contexto de la ficha) | 2,059 |
| `comparacion_modelos.csv` | 03 | Un algoritmo con su mejor grupo de variables | 8 |
| `desempeno_por_corte.csv` | 03 | Un corte evaluado con el modelo congelado | 3 |
| `importancia_variables.csv` | 03 | Una variable del modelo de riesgo | 11 |
| `perfiles_agosto.csv` | 04 | Un perfil de adopción con su churn e intervalo de confianza | 3 |
| `transicion_perfiles.csv` | 04 | Un perfil en mayo y a qué perfil pasó en agosto (%) | 3 |

## `base_cortes.csv`

| Columna | Qué es |
|---|---|
| `account_id`, `corte` | Cuenta y último día del mes del corte |
| `plan`, `segmento`, `industria`, `pais` | Datos de la cuenta al cierre del mes (industria normalizada) |
| `anio_alta`, `cohorte_antiguedad`, `antiguedad_dias` | Cohorte por año de alta y antigüedad al corte |
| `mrr_usd` | Ingreso mensual de la cuenta en el mes (USD) |
| `n_chats`, `n_mensajes`, `dias_activos`, `prop_dias_activos` | Uso del mes |
| `mensajes_por_chat`, `nivel_adopcion` | Profundidad de las conversaciones y nivel de días activos |
| `variacion_chats_pct`, `caida_50` | Cambio contra el promedio de los 2 meses previos; caída ≥ 50 % (vacío si no se puede medir) |
| `uso_bajo_dias_2m` | Menos de 50 % de días activos dos meses seguidos |
| `estado_wa`, `wa_desconectado` | Estado de WhatsApp Web al cierre (solo con eventos anteriores al corte) |
| `mora`, `pct_cierres_en_mora_3m`, `eventos_mora_3m`, `recuperaciones_pago_3m`, `mora_al_corte` | Contexto de cobranza |
| `tickets_3m`, `tickets_panel_3m`, `cambio_tickets_panel` | Fricción en soporte (tickets de Intercom en 3 meses) |
| `reuniones_3m`, `con_reunion_3m` | Acompañamiento (reuniones con el equipo en 3 meses) |
| `chats_ultimo_mes` … `uso_bajo_2m` | Las 11 variables de uso del modelo de riesgo |
| `log_chats_promedio_3m`, `prop_dias_activos_3m`, `cambio_log_chats_3m`, `variabilidad_log_chats_3m` | Las 4 variables de los perfiles (K-Means) |
| `c_frecuente`, `c_volumen`, `c_estable`, `c_profundidad`, `c_canal`, `indice_adopcion` | Los cinco componentes de adopción (1 = cumple) y cuántos cumple |
| `churn_60d` | 1 si canceló en los 60 días siguientes, 0 si no; **vacío en septiembre y octubre** (todavía sin desenlace) |

La fecha de baja no se guarda en ningún archivo que use la app: el desenlace solo existe como `churn_60d`.
