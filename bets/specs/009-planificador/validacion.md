# Validación — Spec 009 (Planificador)

Tests en `tests/test_planificador.py`. `pytest -q`: 332 en verde.

| RF | Test |
|---|---|
| RF-1 | test_cli |
| RF-2 | test_oferta_repetida_una_vez_y_orden_por_fecha |
| RF-3 | test_cruza_freebets_cuando_gana_mas, test_no_cruza_si_la_cobertura_esta_prohibida |
| RF-4 | test_cruce_verificado_a_mano |
| RF-5 | test_respeta_el_capital |
| RF-6 | test_respeta_el_capital, test_si_no_caben_elige_la_que_mas_gana |
| RF-7 | test_oferta_repetida_una_vez_y_orden_por_fecha |
| RF-8 | test_nunca_una_casa_en_los_tres_resultados, test_segundo_ejemplo_del_usuario_misma_casa_en_dos_resultados |
| RF-15 | test_parte_la_cobertura_por_el_limite_de_la_casa |
| RF-16 | test_cruza_mas_de_cinco |
| RF-9 | test_cli, demo |
| RF-10, RF-11 | test_cli |
| RF-12 | test_avisa_si_las_direcciones_son_distintas |
| RF-13 | test_cruce_con_deposito_como_el_ejemplo_del_usuario, test_deposito_con_rollover_pendiente_vale_menos |

## Demo manual
`python -m betting plan ejemplos/fichas-plan.json ejemplos/cuotas-estrategia.json
--promos ejemplos/promos-fijas.json --hoy 2026-12-29`: cruza CasaA y CasaB y juega
CasaC suelta; 168.32 € de media con 174.44 € ocupados como máximo.

## Limitaciones conocidas
- Como mucho ocho promociones por cruce (con diez tardaba unos 50 s).
- Si una promoción no cabe por capital, no busca otro partido para ella.
- El dinero ocupado se cuenta entero desde la primera apuesta: es prudente.
