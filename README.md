# SpecBet

Calculadora de decisiones de apuestas deportivas 1X2 —comparador de cuotas,
surebets, freebets y bonos— construida con **Spec-Driven Development (SDD)**.
No apuesta ni obtiene cuotas: lee las cuotas de un archivo JSON y hace los
cálculos.

Tiene tres formas de uso:

| Forma | Para qué | Dónde |
|---|---|---|
| **`/promos`** en Claude Code | Del correo de las casas al plan de apuestas | [`.claude/commands/promos.md`](./.claude/commands/promos.md) |
| **Consola (Python)** | Todos los cálculos y el plan | [`bets/`](./bets/) |
| **App Flutter y web** | Calculadoras con interfaz gráfica | [`betting_app/`](./betting_app/) · [specbet.netlify.app](https://specbet.netlify.app/) (acceso privado) |

Las promociones (fichas, estrategia y plan) están **solo en la consola y en
`/promos`**; la app y la web no las tienen.

## El comando `/promos`

Abre Claude Code en la carpeta del proyecto y escribe `/promos`. También puedes
añadir una promoción que no llegue por correo:

```
/promos Volerbet 80% hasta 300, cuota mínima 1.7, rollover 3 veces depósito más bono
```

1. Lee los correos nuevos de casas de apuestas (solo lectura) y apunta las ofertas.
2. Te dice cuáles valen la pena.
3. Te pide un JSON de cuotas nuevo y cuánto dinero puedes mover.
4. Monta el plan: qué apostar, dónde, cuánto y cuándo. Si una promoción admite
   dos formas de jugarla, eliges tú.

Necesita el conector de Gmail activado en Claude y el entorno de Python de
`bets/`. Tus datos se guardan en `bets/datos/`, que **git ignora**: haz copia si
quieres conservarlos. En una copia nueva del proyecto, crea
`bets/datos/promos.json` a partir de `bets/ejemplos/promos-fijas.json`.

El análisis es teórico y las cifras son estimaciones: revisa cuotas y condiciones
antes de apostar.

## Herramientas

| Herramienta | Qué hace |
|---|---|
| **compare** | Comparador de cuotas y % de pago de mercados 1X2 |
| **surebet** | Arbitraje 1X2: reparto óptimo del stake |
| **freebet** | Cobertura y valor de una o varias freebets |
| **bonus** | Apuesta de menor coste para completar el rollover de un bono |
| **multibonus** | Rollover coordinado de 2–3 bonos |
| **--promo** | Filtro global de promociones (p. ej. "ventaja de 2 goles") |
| **fichas** | Qué promociones valen la pena (solo consola) |
| **estrategia** | Cómo jugar cada promoción y cuánto deja (solo consola) |
| **plan** | Qué hacer, en qué orden y con cuánto dinero, cruzando bonos (solo consola) |

## Estructura

```
SpecBet/
├── .claude/         # El comando /promos
├── bets/            # CLI en Python (núcleo del proyecto, hecho con SDD)
│   ├── betting/     # Código: core, cli, storage
│   ├── specs/       # Una especificación por funcionalidad (001–009)
│   ├── tests/       # Tests (pytest)
│   ├── docs/        # constitution.md (principios) y vision.md (a dónde va)
│   ├── ejemplos/    # JSON de cuotas y fichas de ejemplo
│   └── datos/       # Tus datos reales (ignorado por git)
├── betting_app/     # App Flutter (mismo dominio, frontend gráfico)
├── samples/         # Plantillas del curso de SDD del que partió el repo
└── habits-cli/      # Proyecto de práctica del curso
```

## CLI (Python)

Requiere Python 3.11+. Desde `bets/`:

```
python -m betting compare ejemplos/partidos.json
python -m betting surebet ejemplos/partidos.json
pytest -q
```

Los detalles de cada comando y el formato del JSON de entrada están en el
[README de `bets/`](./bets/README.md).

## App Flutter

Desde `betting_app/`:

```
flutter pub get
flutter run
```

Objetivos disponibles: Android, iOS, web, Windows, macOS y Linux.

## Metodología SDD

Cada funcionalidad se especifica en `bets/specs/` **antes** de implementarse,
siguiendo el flujo: Constitución → Spec → Clarificación → Plan → Tareas →
Implementación (una tarea cada vez, tests primero) → Validación → Cambio
(primero la spec, luego el código). Las reglas del proyecto viven en
`bets/docs/constitution.md` y `bets/AGENTS.md`.

## Origen

SpecBet nació como práctica de un curso de Spec-Driven Development; por eso el
repositorio conserva el material del curso en `samples/` y `habits-cli/`.

## Licencia

Consulta el archivo [`LICENSE`](./LICENSE).
