# Spec 009 — Planificador: qué hacer, en qué orden y con cuánto dinero

## Contexto y objetivo
La spec 008 calcula cada promoción por separado. El planificador las mira juntas:
cuáles hacer, en qué orden y en qué partidos, con el dinero que hay, y cuándo
conviene que dos o tres promociones se cubran entre sí para pagar el margen una
sola vez. No apuesta ni obtiene cuotas.

## Usuarios / actores
- **Apostador** (el propio usuario).

## Historias de usuario
- H1: Como apostador quiero un plan por días: qué apostar, dónde y cuánto.
- H2: Como apostador quiero que no me pida más dinero del que tengo a la vez.
- H3: Como apostador quiero que cruce promociones cuando así gane más.
- H4: Como apostador quiero que no se me pase ningún plazo.

## Entradas
Las de la spec 008 (fichas, cuotas y promociones fijas) más el **capital
disponible** en euros (1.000 € si no se indica).

## Requisitos funcionales (EARS)
- RF-1: CUANDO se ejecuta `plan`, EL SISTEMA parte de las fichas `vale` y de las
  estrategias de la spec 008.
- RF-2: EL SISTEMA usa como mucho una cuenta por casa, y planifica una sola vez la
  misma oferta recibida en varias direcciones.
- RF-3: EL SISTEMA compara jugar cada promoción por separado con cruzar de dos a ocho
  promociones en un mismo partido, repartidas entre los
  resultados (puede haber varias en el mismo), y elige lo que dé más beneficio total.
- RF-13: EL SISTEMA cruza freebets y depósitos; de estos
  apuesta depósito y bono juntos. Si tras esa apuesta queda rollover, valora lo
  ganado descontando el margen del partido sobre lo que falta, y lo avisa.
- RF-4: EL SISTEMA cubre con dinero real, en otras casas, los resultados que el
  cruce deje sin igualar.
- RF-5: EL SISTEMA no supera en ningún momento el capital disponible. El dinero de
  una apuesta vuelve a estar disponible al día siguiente de su partido.
- RF-6: SI no caben todas, ENTONCES EL SISTEMA elige las que den más beneficio
  total y dice cuáles deja fuera y por qué.
- RF-7: EL SISTEMA programa cada apuesta dentro del plazo de su promoción y, a
  igualdad de beneficio, hace antes la que antes caduque.
- RF-8: EL SISTEMA nunca deja a una casa en los tres resultados de un partido.
  DONDE la deje en dos, avisa del riesgo de anulación. (Confirmado por el usuario.)
- RF-15: DONDE el usuario indique un máximo por apuesta en una casa, EL SISTEMA
  parte la cobertura en varias apuestas y avisa.
- RF-16: EL SISTEMA cruza hasta ocho promociones, sin tope de cuota salvo el de
  la ficha; los depósitos con límite por
  apuesta, repitiendo apuestas solo si consta que cuentan.
- RF-9: EL SISTEMA muestra el plan ordenado por fecha, con el capital ocupado en
  cada momento, el beneficio medio total y el peor caso total.
- RF-10: CUANDO el usuario lo pida, EL SISTEMA emite el plan en JSON.
- RF-11: SI una entrada no es válida o el capital no es mayor que 0, ENTONCES EL
  SISTEMA aborta con un mensaje de error y salida distinta de 0.
- RF-12: DONDE un cruce junte ofertas recibidas en direcciones distintas, EL
  SISTEMA avisa de que solo vale si el usuario las tiene todas en sus cuentas.

## Requisitos no funcionales
- Misma entrada, mismo plan. `Decimal` para el dinero; solo biblioteca estándar.

## Fuera de alcance
- Registro de resultados (spec 010) y replanificar según lo que salga.
- Combinadas y apuestas en directo.
- Buscar otros partidos para una promoción cuando no cabe por capital.

## Dudas abiertas
- Ninguna. Confirmado por el usuario: el capital lo indica él; por defecto 1.000 €.
