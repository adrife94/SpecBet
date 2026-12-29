# Visión — Sistema de promociones de apuestas

## Qué es
Un sistema que aprovecha las promociones de las casas de apuestas para sacar el
máximo beneficio esperado con el menor riesgo, dinero parado y tiempo posibles.
SpecBet es su motor de cálculo. El sistema recomienda; no apuesta.

## Dos tipos de promoción
- **Fijas**: siempre activas en una casa, como la ventaja de 2 goles. Mejoran
  cualquier apuesta que se haga allí. Viven en un catálogo.
- **Esporádicas**: llegan por correo y caducan (freebets, bonos de depósito,
  reembolsos). Cada una es una ficha (spec 007).

## Cómo encajan las piezas
1. **Entrada**: Claude lee los correos y rellena las fichas. Las cuotas llegan en
   JSON.
2. **Filtro** (007): qué promociones valen la pena.
3. **Estrategia** (008): cómo jugar cada una, cuánto deja y qué se arriesga.
4. **Planificador** (009): qué promociones hacer a la vez con el capital y los
   plazos disponibles, para pagar el margen una sola vez.
5. **Registro** (010): qué se apostó y cuánto se ganó de verdad. Corrige las
   estimaciones de los pasos anteriores.

## Qué se maximiza
El **beneficio medio neto en euros**. Junto a él se muestran siempre el peor caso,
el capital necesario y el número de apuestas, porque el tiempo también cuesta.

## Principios
- Claude lee y explica; los números los calcula el código.
- Lo asegurado y lo probable se muestran por separado, nunca sumados sin avisar.
- Un dato que falta se dice; no se supone.
- Las condiciones de cada promoción mandan sobre el beneficio.
- **Un solo titular**: se planifica para las cuentas del usuario. La misma oferta
  de una casa recibida en varias direcciones se planifica una sola vez.

## Aparcado
- Combinadas aumentadas: se retoma cuando el registro tenga datos reales.
