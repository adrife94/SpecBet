# Plan — Spec 008 (Estrategia)

## Módulos
- `betting/estrategia.py` (nuevo, lógica pura): probabilidades, promo de 2 goles,
  las estrategias y la elección. Aparte de `core.py`, que ya es grande.
- `core.Ficha`: dos campos nuevos, `cobertura` y `cuota_minima_freebet`.
- `storage.cargar_promos`: catálogo `{"promos": [...]}`.
- `cli`: `estrategia <fichas> <cuotas> [--promos A] [--hoy F] [--max-apuestas 10]
  [--min-hora 15] [--minutos 5] [--json]`.

## Cálculo
- Probabilidad de mercado: inversa de la mejor cuota, normalizada.
- 2 goles: se ajustan los goles esperados (Poisson) a las probabilidades de 1 y 2;
  la probabilidad de ir 2 arriba y no ganar sale del principio de reflexión.
- Cubierta: cada resultado contrario en otra casa, la de mayor `valor de promo - 1/cuota`.
- Fuerte: todo el saldo en cada ronda hasta completar el rollover; resultado exacto
  según en qué ronda se pierda.
- Apertura: árbol exacto de las simples iniciales y programación dinámica del resto.
- Tope bajo: aproximado (saldo tras perder el margen en el total apostado).
- Probabilidades en `float`; dinero en `Decimal`.
