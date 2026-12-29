# Spec 007 — Ficha de bono: qué promoción vale la pena y por qué

## Contexto y objetivo
Las casas envían muchas promociones por correo y la mayoría no compensa. Claude
lee cada correo y rellena una **ficha** con sus condiciones; la herramienta lee
las fichas, aplica los criterios del usuario y dice cuáles **valen la pena**,
y cuáles están pendientes, con el motivo. Las que no compensan no se detallan. La herramienta no
lee correos ni accede a la red: su única entrada es el archivo de fichas. No
calcula apuestas (eso es `bonus`, `freebet` y `multibonus`).

## Usuarios / actores
- **Apostador** (el propio usuario): quiere saber qué promociones merecen su
  tiempo.
- **Claude**: rellena las fichas a partir de los correos, sin inventar datos.

## Historias de usuario
- H1: Como apostador quiero ver solo las promociones que merecen la pena o están
  pendientes, con su motivo.
- H2: Como apostador quiero saber qué dato falta cuando no se puede decidir.
- H3: Como apostador quiero conservar la dirección a la que llegó cada promoción.
- H4: Como apostador quiero que no me ofrezca promociones caducadas.

## La ficha
| Campo | Contenido | Obligatorio |
|---|---|---|
| `casa` | Casa que ofrece la promoción | sí |
| `tipo` | `freebet`, `deposito`, `reembolso`, `casino`, `torneo`, `quiniela`, `otro` | sí |
| `recibido_en` | Dirección a la que llegó el correo original | sí |
| `importe` | Máximo que se puede recibir, en euros | no |
| `porcentaje` | % del bono de depósito o de la devolución | no |
| `apuesta_minima` | Importe mínimo que la activa | no |
| `requiere_dinero` | Si hay que depositar o apostar dinero propio | no |
| `cuota_minima` / `cuota_maxima` | Cuotas admitidas | no |
| `rollover` | Veces que hay que apostar la base | no |
| `rollover_base` | `bono` o `deposito_y_bono` | no |
| `apuesta_maxima_rollover` | Importe máximo por apuesta que cuenta para el rollover | no |
| `sin_limite_apuesta` | `true` si el correo dice que no hay máximo por apuesta | no |
| `permite_repetir` | Si cuentan varias apuestas a la misma selección | no |
| `titulo` | Nombre corto de la oferta | no |
| `cubrir_por_horas` | Cubrir aunque sean muchas apuestas, si compensa por hora | no |
| `limite_en_saldo_real` | El máximo por apuesta vale también para el saldo real | no |
| `principal` | `false` si es una oferta secundaria del correo, no la del asunto | no |
| `restricciones` | Texto libre: deportes, mercados, solo simples… | no |
| `conversion_maxima` | Tope de lo retirable, en veces el bono | no |
| `fecha_limite` | Caducidad (ISO 8601) | no |

Un dato que el correo no diga se **omite**; no se supone.

Al rellenar las fichas:
- Un correo con varias ofertas da una ficha por oferta. La del asunto es la
  principal; las demás se marcan con `principal: false`. No se mezclan sus datos.
- Un plazo relativo ("válida 48 h") se cuenta desde el envío original de la casa,
  no desde el reenvío, y se guarda ya como `fecha_limite`.
- Lo que solo se recibe si la apuesta pierde es `reembolso`, aunque se pague en
  freebet; lo que se recibe por apostar, gane o pierda, o por depositar, es `freebet`.

## Requisitos funcionales (EARS)
- RF-1: CUANDO se ejecuta `fichas` con un archivo de fichas, EL SISTEMA muestra
  casa, tipo, `recibido_en`, veredicto y motivo de cada ficha `vale` o
  `pendiente`; de las demás solo indica cuántas se han descartado.
- RF-2: EL SISTEMA da uno de estos veredictos: `vale`, `no vale`, `pendiente`
  o `caducada`.
- RF-3: SI la fecha límite es anterior a la fecha de consulta, ENTONCES el
  veredicto es `caducada`. Una fecha sin hora vale hasta el final de ese día.
- RF-4: SI el tipo es `torneo` o `quiniela`, ENTONCES el veredicto es `no vale`.
- RF-5: SI el tipo es `freebet`: con importe menor que 5 € es `no vale`; con 5 €
  o más es `vale`.
  Es `freebet` también la que se recibe por apostar o por depositar (p. ej.
  "50 % en freebet hasta 100 €").
- RF-6: SI el tipo es `reembolso`: es `vale` solo con porcentaje 100 e importe
  mayor que 5 €; en otro caso, `no vale`.
- RF-7: SI el tipo es `deposito` con porcentaje menor que 50, ENTONCES es
  `no vale`.
- RF-8: SI el tipo es `deposito` con porcentaje de 50 o más, ENTONCES es `vale`
  si el rollover no supera el máximo y `no vale` si lo supera. El máximo es 6
  veces el bono con base `bono`. Con base `deposito_y_bono`, el total a apostar
  se expresa en veces el bono, `rollover × (1 + 100 / porcentaje)`, y el máximo
  es 12.
- RF-9: SI el tipo es `casino`: es `no vale` cuando requiere dinero propio o su
  importe es menor que 5 €, y `vale` en otro caso.
- RF-10: SI falta un dato necesario para aplicar una regla, ENTONCES el veredicto
  es `pendiente` y el motivo nombra los datos que faltan.
- RF-11: CUANDO varias reglas son aplicables, EL SISTEMA usa este orden:
  `caducada`, reglas por tipo.
- RF-12: EL SISTEMA muestra primero las `vale` y después las `pendiente`.
- RF-13: DONDE una ficha `vale` no tenga fecha límite o conversión máxima, EL
  SISTEMA avisa de que no se ha podido comprobar.
- RF-14: SI el archivo no existe, no es JSON válido o una ficha no trae un campo
  obligatorio o trae un tipo desconocido, ENTONCES EL SISTEMA aborta con un
  mensaje de error y salida distinta de 0.
- RF-15: CUANDO el usuario lo pida, EL SISTEMA emite el resultado en JSON.
- RF-16: SI el tipo es `otro`, ENTONCES el veredicto es `pendiente`, para que lo
  revise el usuario.
- RF-17: DONDE un `deposito` que `vale` tenga conversión máxima, EL SISTEMA avisa
  de que se juega con una estrategia distinta (spec aparte) y muestra el tope.
- RF-18: SI dos fichas coinciden en todos sus campos, ENTONCES EL SISTEMA muestra
  y cuenta solo una.
- RF-19: SI un importe, porcentaje, apuesta mínima, apuesta máxima o conversión
  máxima no es mayor que 0, un rollover es negativo o una cuota no es mayor que 1, ENTONCES EL SISTEMA aborta con un
  mensaje de error y salida distinta de 0. Un porcentaje mayor que 100 es válido.
- RF-20: CUANDO no haya ninguna ficha que mostrar, EL SISTEMA lo indica, da el
  número de descartadas y termina con salida 0.
- RF-21: EL SISTEMA usa como fecha de consulta la del equipo, salvo que el usuario
  indique otra.
- RF-22: DONDE una ficha `vale` tenga rollover, EL SISTEMA muestra el total a
  apostar en euros si conoce el importe y, si además hay apuesta máxima que
  cuenta, el número mínimo de apuestas y, con fecha límite, cuántas por día.
- RF-23: DONDE una ficha `vale` tenga rollover, EL SISTEMA indica cómo limita la
  apuesta máxima: "límite de N € por apuesta", "sin límite por apuesta" o, si no se
  sabe, un aviso de que falta ese dato, porque cambia la forma de jugar el bono.
- RF-24: DONDE haya apuesta máxima que cuenta y `permite_repetir` no sea
  verdadero, EL SISTEMA avisa de que hacen falta selecciones distintas.
- RF-25: DONDE una ficha visible tenga `restricciones`, EL SISTEMA las muestra.
- RF-26: SI una ficha indica a la vez `apuesta_maxima_rollover` y
  `sin_limite_apuesta` verdadero, ENTONCES EL SISTEMA aborta con un mensaje de
  error y salida distinta de 0.
- RF-27: CUANDO muestre fichas con el mismo veredicto, EL SISTEMA pone antes las
  principales que las secundarias.
- RF-28: DONDE una ficha tenga `titulo` o sea secundaria, EL SISTEMA lo indica.

## Requisitos no funcionales
- Importes, porcentajes y cuotas con `Decimal` (constitución nº 8).
- Mensajes en español (constitución nº 6).
- Sin red ni lectura de correo (constituciones nº 5 y 7).
- El archivo real de fichas contiene datos personales y no se guarda en git; los
  ejemplos usan direcciones ficticias.

## Casos de prueba de partida
| Promoción | Veredicto esperado |
|---|---|
| Freebet hasta 50 €, vigente | `vale` |
| La misma, pasada su fecha | `caducada` |
| Quiniela con premio en freebet | `no vale` |
| Freebet de 2 € | `no vale` |
| Reembolso de 5 € | `no vale` |
| 25 % de depósito hasta 50 € | `no vale` |
| 50 % en freebet hasta 100 € en directo, sin más condiciones | `vale`, con aviso |
| 50 % de depósito sin rollover indicado | `pendiente` |
| 50 % de depósito, rollover 6 sobre el bono | `vale` |
| 50 % de depósito, rollover 7 sobre el bono | `no vale` |
| 100 % de depósito, rollover 6 sobre depósito y bono (12 veces el bono) | `vale` |
| 50 % de depósito, rollover 6 sobre depósito y bono (18 veces el bono) | `no vale` |
| 100 % de depósito, rollover 3 sobre el bono, conversión máxima 1 | `vale`, con aviso |
| 10 € en freebet solo si pierde, devolución del 100 % | `vale` |
| Casino gratis, 20 tiradas de 0,10 € (2 €) | `no vale` |
| Cuota mejorada | `pendiente` |
| Depósito 100 % hasta 200 €, rollover 6 sobre depósito y bono, cuota 2, máx. 50 € por apuesta, conversión 5 | `vale`: 2.400 €, 48 apuestas |
| Depósito 100 % hasta 100 €, rollover 6 sobre el bono, sin límite por apuesta | `vale`, "sin límite por apuesta" |
| 5 € en freebet por apostar 20 € a cuota 1,80 | `vale` |
| 100 € en freebet por depositar 100 € | `vale` |
| Torneo con 1.000 € en premios | `no vale` |
| Casino que exige jugar dinero | `no vale` |

## Fuera de alcance
- Leer los correos (lo hace Claude fuera de la herramienta).
- Estimar el valor en euros de cada promoción.
- Calcular apuestas y coberturas.
- La estrategia de los bonos con conversión máxima (spec aparte).
- Seguimiento del rollover y del beneficio.

## Dudas abiertas
- Ninguna. Confirmado por el usuario: máximo de 12 veces el bono en total cuando el
  rollover cuenta depósito y bono (RF-8); lo que solo llega al perder es
  `reembolso`; las casas gastan siempre antes el saldo real.
