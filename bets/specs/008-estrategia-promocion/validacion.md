# Validación — Spec 008 (Estrategia)

Tests en `tests/test_estrategia.py`. `pytest -q`: 316 en verde.

| RF | Test |
|---|---|
| RF-1 | test_solo_vale_duplicados_orden_y_restricciones |
| RF-2 | test_solo_vale_duplicados_orden_y_restricciones |
| RF-3 | test_freebet_cubierta_verificada_a_mano, test_freebet_con_apuesta_previa_descuenta_su_coste |
| RF-4 | test_tope_bajo |
| RF-5 | test_sin_limite_es_fuerte_y_cubierta |
| RF-6 | test_muchas_apuestas_apertura_sin_cubrir, test_pocas_apuestas_cubre_solo_si_compensa_la_hora |
| RF-7 | test_pocas_apuestas_cubre_solo_si_compensa_la_hora |
| RF-8 | test_pocas_apuestas_cubre_solo_si_compensa_la_hora (máximo y mínimo por hora; los minutos, sin test propio) |
| RF-9 | test_tope_bajo (prioridad sobre el límite) |
| RF-10 | test_limite_desconocido_y_tipos_sin_estrategia |
| RF-11 | test_cuota_maxima_de_la_ficha_y_tope_de_5 |
| RF-12 | test_cobertura_prohibida_no_cubre, test_deposito_con_cobertura_prohibida |
| RF-13 | test_freebet_cubierta_verificada_a_mano |
| RF-14 | test_sin_partido_para_aparcar_avisa (la elección del partido, en la demo) |
| RF-15 | test_promo_2_goles_suma_aparte |
| RF-16 | test_probabilidad_de_2_goles_y_no_ganar, test_reflexion_2_2 |
| RF-17 | sin test propio: revisado en la demo |
| RF-18 | test_promo_caducada_o_solo_real_en_la_freebet_no_cuenta |
| RF-19 | test_promo_2_goles_suma_aparte |
| RF-20 | test_cli_tabla_y_json |
| RF-21 | test_promo_2_goles_suma_aparte, test_no_muestra_aparte_lo_de_la_promo_fija |
| RF-22 | test_solo_vale_duplicados_orden_y_restricciones |
| RF-23 | test_beneficio_no_positivo_no_se_propone |
| RF-24 | test_conversion_maxima_recorta |
| RF-25 | sin test propio: revisado en la demo |
| RF-26 | test_sin_cuotas_de_la_casa |
| RF-27 | test_cli_tabla_y_json |
| RF-28 | test_cli_entradas_no_validas, test_cargar_promos |
| RF-29 | test_cli_tabla_y_json |
| RF-30 | test_cuota_maxima_de_la_ficha_y_tope_de_5 |
| RF-31 | test_solo_vale_duplicados_orden_y_restricciones |
| RF-32 | test_fuerte_prefiere_el_mejor_peor_caso |
| RF-34 | test_aparca_en_varias_apuestas_por_el_limite, test_sin_marca_el_saldo_real_va_en_una_apuesta |
| RF-35 | test_cubrir_por_horas_no_aplica_el_maximo |
| RF-36 | test_un_partido_por_apuesta |
| RF-37 | test_elige_cuanto_depositar |
| RF-38 | test_capital_del_dia_que_mas_pide |
| RF-39 | test_las_dos_formas_y_elige_el_usuario |
| RF-33 | test_la_freebet_va_en_un_partido_posterior |

## Demo manual
`python -m betting estrategia ejemplos/fichas.json ejemplos/cuotas-estrategia.json
--promos ejemplos/promos-fijas.json --hoy 2026-12-29`: CasaA apertura con 4 simples,
CasaC fuerte y cubierta, CasaB freebet cubierta.

## Limitaciones conocidas
- La probabilidad de la ventaja de 2 goles sale de un modelo, sin contrastar con datos.
- El tope bajo es una aproximación.
- En la fuerte, el tope de conversión limita lo retirable a depósito más tope.
- Las restricciones de texto (p. ej. «3 combinadas») no se interpretan.
