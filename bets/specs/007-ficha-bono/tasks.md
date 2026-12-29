# Tareas — Spec 007 (Ficha de bono)

- [x] T1. `storage`: `cargar_fichas` y `bets/datos/` en `.gitignore`. (RF-14)
      Hecho cuando: tests de archivo inexistente, JSON corrupto, raíz o lista
      inesperada, campo obligatorio ausente y archivo sin fichas en verde.

- [x] T2. `core`: `Ficha` y `construir_ficha` — tipo conocido, conversión a
      `Decimal`, rangos y fecha sin hora hasta el final del día. (RF-3, RF-14, RF-19, RF-26)
      Hecho cuando: tests de tipo desconocido, valores fuera de rango, porcentaje
      de 200 admitido y fecha con y sin hora en verde.

- [x] T3. `core`: veredicto por ficha. (RF-2..RF-11, RF-16)
      Hecho cuando: todos los casos de la tabla de la spec en verde, más los límites
      exactos: freebet de 5 €, reembolso de 5 €, depósito del 50 %, rollover 6 y
      total de 12 veces el bono.

- [x] T4. `core`: avisos, total a apostar, número de apuestas, duplicados y orden.
      (RF-12, RF-13, RF-17, RF-18, RF-22..RF-25)
      Hecho cuando: test del caso verificado a mano (2.400 € y 48 apuestas),
      apuestas por día, con límite, sin límite y límite desconocido, repetición,
      duplicada contada una vez y `vale` antes que `pendiente` en verde.

- [x] T5. `cli`: subcomando `fichas <archivo> [--hoy FECHA] [--json]`.
      (RF-1, RF-15, RF-20, RF-21)
      Hecho cuando: tests de tabla sin detalle de las descartadas, `--hoy`,
      `--json`, nada que mostrar (0) y entradas no válidas (1) en verde.

- [x] T6. `ejemplos/fichas.json` con direcciones ficticias, README y
      `validacion.md` con cada RF trazado a sus tests y demo manual. (Todos)
      Hecho cuando: `pytest -q` todo en verde y demo OK.
