# Plan técnico — Spec 007 (Ficha de bono)

## Estructura de módulos
- `betting/storage.py` → `cargar_fichas(ruta)`: lee el JSON y valida la estructura
  (raíz objeto, `fichas` lista, campos obligatorios de texto). Números como
  `Decimal` (RF-14).
- `betting/core.py` → lógica pura: construir la ficha, veredicto, duplicados y
  orden (RF-2..RF-13, RF-16..RF-19, RF-22..RF-26). Recibe la fecha de consulta como
  parámetro; no mira el reloj.
- `betting/cli.py` → subcomando `fichas`: fecha de consulta, tabla, `--json` y
  códigos de salida (RF-1, RF-15, RF-20, RF-21).
- `tests/` → pytest, uno o más tests por RF.

## Dataclasses del core
- `Ficha` — los campos de la spec, con `None` en los que el correo no diga.
  Inmutable y comparable, para detectar duplicados. No se llama `Bono` porque ese
  nombre ya es de la spec 003.
- `Veredicto(ficha, estado, motivo, avisos, total_rollover, apuestas_minimas)`.
- `ResultadoFichas(visibles, descartadas)` — `visibles` ordenadas y `descartadas`
  como número.

## Reglas (RF-3..RF-11, RF-16)
Constantes con nombre en `core.py`: mínimo de 5 €, 50 % de depósito, rollover 6 y
total 12. Orden de evaluación:
1. Caducada.
2. Regla del tipo. Primero lo que ya basta para `no vale`; después, los datos que
   faltan (`pendiente`); y por último `vale`. Así, un depósito del 25 % es `no vale`
   aunque no se conozca el rollover.

Con rollover 0 no hace falta `rollover_base`.

**Total a apostar**, con bono `B`, porcentaje `p` y rollover `r`:
- base `bono`: `r · B`
- base `deposito_y_bono`: `r · (B + B · 100 / p)`

**Caso verificable a mano**: `B = 200`, `p = 100`, `r = 6`, base `deposito_y_bono`:
total `6 · (200 + 200) = 2400`, que son 12 veces el bono (`vale`). Con máximo de
50 € por apuesta: `2400 / 50 = 48` apuestas. Por día: 48 entre los días que quedan,
contando hoy, redondeado hacia arriba.

## Fechas (RF-3, RF-21)
- Fecha sin hora → hasta las 23:59:59 de ese día. No sirve `_parse_fecha` tal cual,
  porque la interpreta como medianoche.
- Sin zonas horarias, como en las demás specs.

## Contrato CLI
`python -m betting fichas <fichas.json> [--hoy FECHA] [--json]`
- Resultado por stdout y errores por stderr.
- Salida `0` si todo fue bien, aunque no haya nada que mostrar; `1` ante archivo,
  ficha o fecha no válidos.

## Modelo de datos — entrada
```
{
  "version": 1,
  "fichas": [
    {
      "casa": "CasaA", "tipo": "deposito", "recibido_en": "uno@example.com",
      "importe": 200, "porcentaje": 100,
      "rollover": 6, "rollover_base": "deposito_y_bono",
      "cuota_minima": 2, "apuesta_maxima_rollover": 50,
      "conversion_maxima": 5, "fecha_limite": "2026-12-31"
    }
  ]
}
```
La salida `--json` lleva `fichas` (con `veredicto`, `motivo` y `avisos`) y
`descartadas`; importes y cuotas como string.

## Decisiones técnicas
- Solo biblioteca estándar (constitución nº 1).
- Archivo propio, sin tocar el `bonos.json` de la spec 003.
- El archivo real va en `bets/datos/`, ignorado por git.
- Un `if` por tipo, sin motor de reglas: son siete tipos.
