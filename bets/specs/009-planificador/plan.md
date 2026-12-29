# Plan — Spec 009 (Planificador)

- `betting/planificador.py` (nuevo, lógica pura) sobre `betting/estrategia.py`.
- `Estrategia` añade el dinero puesto en la casa de la promoción, las fechas de
  inicio y fin y las apuestas (casa, partido) que usa.
- Dos ofertas de una casa: la segunda se calcula sin los partidos de la primera.
- Cruce: para cada par o trío de freebets, cada partido y cada reparto de
  resultados, se iguala todo al mayor retorno con dinero real en otras casas.
- Selección exacta (búsqueda con poda): máximo beneficio medio sin usar dos veces
  una ficha ni superar el capital ningún día.
- CLI: `plan <fichas> <cuotas> [--capital 1000] [--promos A] [--hoy F] [--json]`.
