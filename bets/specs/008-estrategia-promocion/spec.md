# Spec 008 — Estrategia: cómo jugar cada promoción y cuánto deja

## Contexto y objetivo
La spec 007 dice qué promociones valen la pena. Esta dice **cómo jugarlas**: dado
un archivo de fichas, uno de cuotas y un catálogo de promociones fijas, elige la
estrategia de cada promoción, la concreta en apuestas (casa, resultado, importe y
cuota) y estima su beneficio. Trata cada promoción por separado; combinarlas entre
sí es la spec 009. No apuesta ni obtiene cuotas.

## Usuarios / actores
- **Apostador** (el propio usuario): quiere saber qué apostar, dónde, cuánto puede
  ganar y qué arriesga.

## Historias de usuario
- H1: Como apostador quiero los pasos concretos de cada promoción.
- H2: Como apostador quiero ver el beneficio medio, el peor caso, el capital y el
  número de apuestas, para decidir si compensa mi tiempo.
- H3: Como apostador quiero que las promociones fijas de cada casa cuenten en el
  cálculo sin tener que indicarlas cada vez.
- H4: Como apostador quiero que nunca me proponga algo fuera de las condiciones.

## Entradas
- **Fichas** (spec 007), con dos campos opcionales más: `cobertura` (`permitida` o
  `prohibida`) y `cuota_minima_freebet`. En una ficha con `apuesta_minima`,
  `cuota_minima` se refiere a la apuesta que activa la promoción.
- **Cuotas** (Formato A, el mismo de `compare`).
- **Catálogo de promociones fijas**: `casa`, `tipo` (`ventaja_2_goles`),
  `solo_saldo_real`, `hasta` (opcional) y `aviso` (texto opcional con cláusulas).

## Conceptos
- **Probabilidad de mercado** de un resultado: la inversa de su mejor cuota entre
  todas las casas, repartida para que los resultados del partido sumen 1.
- **Coste de cubrir**: lo que se pierde seguro en una apuesta cubierta (spec 004).
- **Aparcar**: apostar el saldo real, cubierto, en un partido lejano para que la
  casa pase a gastar el bono. Las casas gastan siempre antes el saldo real.

## Requisitos funcionales (EARS)

### Selección de estrategia
- RF-1: CUANDO se ejecuta `estrategia`, EL SISTEMA trata solo las fichas con
  veredicto `vale` de la spec 007.
- RF-2: SI varias fichas son la misma oferta de una casa recibida en direcciones
  distintas, ENTONCES EL SISTEMA la planifica una sola vez.
- RF-3: SI el tipo es `freebet`, ENTONCES la estrategia es **freebet cubierta**:
  la apuesta que la activa, si la hay, cubierta al menor coste; y la freebet a un
  resultado, con los demás cubiertos con dinero real en otras casas.
- RF-4: SI es un `deposito` con conversión máxima de 1 vez el bono o menos,
  ENTONCES la estrategia es **tope bajo**: aparcar el saldo real y repartir el bono
  en varias apuestas a la cuota más baja admitida.
- RF-5: SI es un `deposito` sin límite por apuesta, ENTONCES la estrategia es
  **fuerte y cubierta**: todo el saldo, cubierto en otras casas, y repetir si gana
  hasta completar el rollover.
- RF-6: SI es un `deposito` con límite por apuesta y se completa con más de 10
  apuestas, ENTONCES la estrategia es directamente **apertura**, sin cubrir el bono.
  Con 10 o menos, EL SISTEMA calcula las dos estrategias: **límite cubierto** (aparcar y cubrir todas) y **apertura**
  (aparcar y abrir sin cubrir con tantas simples al límite como permita el bono, en
  partidos distintos y a cuota entre 3 y 4; si falla, se abandona, y si sale, se
  sigue a la cuota mínima admitida). Muestra de ambas el beneficio medio, el número
  de apuestas, el capital y la probabilidad de acabar sin beneficio.
- RF-7: Con 10 apuestas o menos, EL SISTEMA recomienda **límite cubierto** solo si su beneficio medio por
  hora alcanza el mínimo del usuario (15 €/h); en otro caso, **apertura**. Las horas
  son el número de apuestas cubiertas por los minutos de cada una (5, estimado).
- RF-8: EL SISTEMA permite cambiar el máximo de apuestas, el mínimo por hora y los minutos por apuesta.
- RF-9: CUANDO sean aplicables varias de RF-4 a RF-6, EL SISTEMA usa la primera.
- RF-10: SI el tipo es `reembolso`, `casino` u `otro`, o no se sabe si hay límite
  por apuesta, ENTONCES EL SISTEMA no calcula la estrategia y dice por qué.

### Condiciones
- RF-11: EL SISTEMA solo propone apuestas dentro de las cuotas mínima y máxima, del
  límite por apuesta y del plazo de la promoción.
- RF-12: SI la ficha indica `cobertura` `prohibida`, ENTONCES EL SISTEMA no propone
  estrategias cubiertas; si no hay otra, lo indica. Si no se sabe, avisa.
- RF-13: EL SISTEMA cubre siempre en casas distintas de la que da la promoción
  (constitución nº 10).
- RF-14: CUANDO haya que aparcar, EL SISTEMA elige la apuesta cubierta que menos
  pierda entre los partidos posteriores a la fecha límite; si no hay ninguno o no
  hay fecha límite, lo avisa y no incluye ese coste.

- RF-30: EL SISTEMA no propone cuotas mayores que 5 en freebets ni en apuestas de
  rollover, porque exigen demasiado capital o casi nunca salen.
- RF-31: DONDE la ficha tenga `restricciones`, EL SISTEMA avisa de que la propuesta
  no las comprueba y las muestra.

- RF-32: En **fuerte y cubierta**, EL SISTEMA elige la apuesta con el mejor peor
  caso y, a igualdad, la que necesite menos capital, no la de mayor beneficio medio.

- RF-33: DONDE una freebet exija una apuesta previa, EL SISTEMA pone la freebet en
  otro partido posterior, porque llega al resolverse esa apuesta; si no lo hay,
  avisa.

### Promociones fijas
- RF-15: DONDE una apuesta a ganar con saldo real se haga en una casa con
  `ventaja_2_goles` vigente, EL SISTEMA estima su valor medio: probabilidad de que
  el equipo vaya 2 goles arriba y no gane, por el retorno de esa apuesta.
- RF-16: EL SISTEMA estima esa probabilidad a partir de las probabilidades de
  mercado del 1X2.
- RF-17: EL SISTEMA elige la casa de cada cobertura por la suma de cuota y valor de
  la promoción fija, no solo por la cuota.
- RF-18: SI `solo_saldo_real` es verdadero, ENTONCES EL SISTEMA no cuenta la
  promoción en apuestas hechas con bono o freebet.
- RF-19: DONDE la casa tenga `aviso` en el catálogo, EL SISTEMA lo muestra en toda
  estrategia que use esa promoción.

### Resultado
- RF-20: EL SISTEMA muestra por promoción: estrategia, pasos, beneficio medio, peor
  caso, probabilidad de acabar sin beneficio, capital en otras casas, número de
  apuestas y avisos.
- RF-21: EL SISTEMA cuenta lo que aporta la promoción fija en el beneficio medio,
  pero no lo muestra por separado: confunde al usuario. (Confirmado por el usuario.)
- RF-22: EL SISTEMA ordena las promociones por beneficio medio, de mayor a menor; a
  igualdad, primero la que necesite menos capital.
- RF-23: SI el beneficio medio es cero o negativo, ENTONCES EL SISTEMA no propone la
  promoción y solo dice cuántas ha dejado fuera.
- RF-24: EL SISTEMA descuenta del beneficio lo que supere la conversión máxima.
- RF-25: CUANDO una estrategia necesite apuestas futuras cuyas cuotas no se
  conocen, EL SISTEMA supone las mismas condiciones que en la primera y lo avisa.
- RF-26: SI ninguna cuota del archivo sirve para una promoción, ENTONCES EL SISTEMA
  lo indica con el motivo.
- RF-27: CUANDO el usuario lo pida, EL SISTEMA emite el resultado en JSON.
- RF-28: SI un archivo no existe o no es válido, ENTONCES EL SISTEMA aborta con un
  mensaje de error y salida distinta de 0.
- RF-29: EL SISTEMA recuerda verificar las cuotas antes de apostar, y apostar
  primero en la casa de la promoción (constitución nº 9).
- RF-34: El máximo por apuesta limita lo que cuenta para el rollover, no lo que se
  puede apostar. DONDE la ficha diga `limite_en_saldo_real`, EL SISTEMA aparca el
  saldo real en varias apuestas, cada una en un partido distinto, y avisa si
  faltan partidos. (Confirmado por el usuario: Volerbet es así.)
- RF-35: DONDE la ficha diga `cubrir_por_horas`, EL SISTEMA no aplica el máximo de
  apuestas y decide cubrir o abrir por el beneficio por hora. (Confirmado por el
  usuario para Volerbet.)
- RF-36: SI no consta que la casa permita repetir apuesta, ENTONCES EL SISTEMA pone
  cada apuesta del rollover en un partido distinto y las lista con fecha, casa e
  importe. Si el rollover cuenta solo sobre el bono, el saldo real se aparca
  aparte (RF-14). (Confirmado por el usuario.)
- RF-37: En ese caso EL SISTEMA elige cuánto depositar, hasta el máximo de la
  oferta: cada apuesta de más debe dejar al menos lo que vale su tiempo.
- RF-38: El capital en otras casas es el del día que más pide, porque el dinero
  vuelve al acabar cada partido.
- RF-39: DONDE la ficha diga `cubrir_por_horas`, EL SISTEMA muestra las dos formas
  (cubrir todo, o asegurar el depósito y jugar el bono) y solo mete una en el plan
  cuando el usuario la elige con `--jugar`. SI no hay partidos para asegurar el
  depósito, ENTONCES no ofrece esa forma y lo dice. (Sustituye a la decisión de RF-35.)

## Requisitos no funcionales
- Cálculo exacto, sin simulaciones al azar: la misma entrada da la misma salida.
- Importes y cuotas con `Decimal`; solo biblioteca estándar.
- Las probabilidades son estimaciones y se presentan como tales.

## Casos de prueba de partida
| Caso | Esperado |
|---|---|
| Freebet de 100 € | freebet cubierta |
| Depósito 100 % hasta 100 €, sin límite por apuesta | fuerte y cubierta |
| Depósito 100 % hasta 200 €, total 2.400 €, máx. 50 € por apuesta (48 apuestas) | apertura, 4 simples, sin cubrir |
| Depósito con límite, 8 apuestas, cubierto da menos de 15 €/h | apertura |
| Depósito con límite, 8 apuestas, cubierto da 15 €/h o más | límite cubierto |
| Depósito con conversión máxima 1 | tope bajo |
| Depósito sin saber si hay límite por apuesta | sin calcular, con motivo |
| Cobertura prohibida en una freebet | no se propone cubierta |
| Marcador final 2-2 | el local fue 2 arriba en 1 de cada 6 órdenes de goles |

## Fuera de alcance
- Combinar varias promociones y repartir el capital entre ellas (spec 009).
- Registro de resultados (spec 010).
- Combinadas aumentadas y apuestas en directo.
- Reembolsos.

## Dudas abiertas
- Ninguna. Confirmado por el usuario: una hora de apuestas compensa a partir de
  15 € (RF-7); y los bonos de muchas apuestas, como el de Betinia, no se cubren:
  demasiadas apuestas, mucho dinero que mover y casas que a veces no pagan (RF-6).
  El corte en 10 apuestas es ajustable. Por comprobar con el uso: los 5 minutos por apuesta cubierta.
