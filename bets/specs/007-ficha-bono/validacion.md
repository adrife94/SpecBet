# Validación — Spec 007 (Ficha de bono)

Tests en `tests/test_storage_fichas.py`, `tests/test_core_fichas.py` y
`tests/test_cli_fichas.py`. `pytest -q`: 290 en verde.

| RF | Test |
|---|---|
| RF-1 | test_tabla_sin_detallar_las_descartadas (cli) |
| RF-2 | test_veredictos |
| RF-3 | test_veredictos, test_fecha_sin_hora_vale_hasta_el_final_del_dia |
| RF-4 | test_veredictos |
| RF-5 | test_veredictos |
| RF-6 | test_veredictos |
| RF-7 | test_veredictos |
| RF-8 | test_veredictos |
| RF-9 | test_veredictos |
| RF-10 | test_veredictos, test_pendiente_nombra_los_datos_que_faltan |
| RF-11 | test_veredictos (caducada) |
| RF-12 | test_duplicadas_orden_y_descartadas |
| RF-13 | test_limite_desconocido_y_datos_no_comprobados |
| RF-14 | test_estructura_no_valida, test_archivo_inexistente (storage), test_valores_no_validos |
| RF-15 | test_json (cli) |
| RF-16 | test_veredictos |
| RF-17 | test_total_apuestas_y_por_dia_verificado_a_mano |
| RF-18 | test_duplicadas_orden_y_descartadas |
| RF-19 | test_valores_no_validos, test_porcentaje_mayor_que_100_admitido |
| RF-20 | test_nada_que_mostrar (cli) |
| RF-21 | test_hoy_cambia_la_caducidad, test_sin_hoy_usa_la_fecha_del_equipo (cli) |
| RF-22 | test_total_apuestas_y_por_dia_verificado_a_mano |
| RF-23 | test_sin_limite_por_apuesta, test_limite_desconocido_y_datos_no_comprobados |
| RF-24 | test_total_apuestas_y_por_dia_verificado_a_mano, test_si_permite_repetir_no_avisa |
| RF-25 | test_tabla_sin_detallar_las_descartadas (cli) |
| RF-26 | test_valores_no_validos |
| RF-27 | test_principales_antes_y_marcadas |
| RF-28 | test_principales_antes_y_marcadas |

## Demo manual
`python -m betting fichas ejemplos/fichas.json --hoy 2026-12-29`: muestra CasaA,
CasaB y CasaC como `vale`, CasaD como `pendiente` y cuenta 4 descartadas. CasaA
da 2400.00 € en 48 apuestas.

## Notas
- Con la base del rollover sin indicar, la ficha es `no vale` solo si falla con
  las dos bases; en otro caso, `pendiente`.
