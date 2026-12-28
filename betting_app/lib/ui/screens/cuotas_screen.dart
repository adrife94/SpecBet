import 'package:flutter/material.dart';
import 'package:flutter/services.dart';

import '../../core/money.dart';
import '../../core/odds.dart';
import '../../state/app_state.dart';
import '../theme.dart';
import '../widgets/form_bits.dart';

/// Prompt para pegar en el navegador de Claude, con las webs de cuotas en su
/// grupo de pestañas, y obtener el JSON en Formato A que espera el importador.
const _promptCuotas = '''En el grupo de pestañas tienes abiertas varias casas de apuestas con cuotas 1X2 (o de ganador, si el deporte no tiene empate). Quiero las cuotas de TODAS, no solo de la pestaña que se ve ahora.

Pasos:
1. Lista todas las pestañas del grupo.
2. Entra en cada una, una por una, y baja hasta el final para que carguen todos los partidos de la liga. No hagas apuestas ni inicies sesión.
3. Cuando las hayas recorrido todas, junta los resultados en un único JSON.

Tu respuesta final debe ser SOLO un bloque de código json, sin ningún texto antes ni después, con esta estructura exacta:

```json
[
  {
    "partido": "Local vs Visitante",
    "fecha": "2026-09-12T21:00",
    "cuotas": [
      {"casa": "Bet365", "1": 2.35, "X": 3.15, "2": 3.50},
      {"casa": "Codere", "1": 2.30, "X": 3.20, "2": 3.40}
    ]
  }
]
```

Reglas:
- Incluye SOLO los partidos de la liga que indico abajo. Descarta los de otras competiciones aunque salgan en la página (destacados, en directo, combinadas, banners, barras laterales). Si no la indico, usa la liga que está abierta en las pestañas. Si dudas de que un partido sea de esa liga, déjalo fuera.
- "1" = victoria local, "X" = empate, "2" = victoria visitante.
- En deportes sin empate (baloncesto, tenis...), omite la clave "X" (no la pongas como null) y usa el mercado de ganador del partido, prórroga incluida: {"casa": "Bet365", "1": 1.80, "2": 2.05}.
- Usa punto decimal (2.35, no 2,35). Si una cuota no aparece, pon null.
- Cada partido va en UNA sola entrada con una cuota por casa, aunque las webs escriban los equipos de forma distinta: usa siempre el mismo nombre.
- Si no se ve la fecha, pon null.
- Si no puedes leer alguna pestaña, déjala fuera y no inventes cuotas.

Liga: ''';

/// Prompt para pegar en la app de Claude junto a capturas de las webs de
/// cuotas. El usuario indica al final la casa de cada captura.
const _promptCapturas = '''Te adjunto capturas de pantalla de webs de apuestas con cuotas 1X2 (o de ganador, si el deporte no tiene empate). Extrae los partidos de UNA sola liga, la que indico abajo, y devuélveme SOLO un bloque de código json, sin ningún texto antes ni después, con esta estructura exacta:

```json
[
  {
    "partido": "Local vs Visitante",
    "fecha": "2026-09-12T21:00",
    "cuotas": [
      {"casa": "Bet365", "1": 2.35, "X": 3.15, "2": 3.50}
    ]
  }
]
```

Reglas:
- Incluye SOLO los partidos de esa liga. Descarta los de otras competiciones aunque se vean en la captura (destacados, en directo, combinadas, banners, barras laterales). Si no indico la liga, usa la que tenga más partidos en las capturas. Si dudas de que un partido sea de esa liga, déjalo fuera.
- "1" = victoria local, "X" = empate, "2" = victoria visitante.
- En deportes sin empate (baloncesto, tenis...), omite la clave "X" (no la pongas como null) y usa el mercado de ganador del partido, prórroga incluida: {"casa": "Bet365", "1": 1.80, "2": 2.05}.
- Usa punto decimal (2.35, no 2,35). Si una cuota no aparece o no se lee con claridad, pon null.
- La casa de cada captura es la que indico abajo. Si no la indico, usa el nombre que se vea en la captura; si no se ve, pon "Casa N" (N = número de captura).
- Si el mismo partido aparece en varias capturas, júntalo en UNA sola entrada con una cuota por casa y el mismo nombre de partido.
- Si no se ve la fecha, pon null.
- No inventes cuotas: copia solo las que se vean en las capturas.

Liga: 

Casas de cada captura (en orden):
1.
2. ''';

class CuotasScreen extends StatelessWidget {
  const CuotasScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final state = AppScope.of(context);
    final p = Theme.of(context).extension<AppPalette>()!;
    final casas = state.casas;

    return ListView(
      padding: const EdgeInsets.all(18),
      children: [
        Row(
          children: [
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text('Cuotas', style: TextStyle(fontSize: 22, fontWeight: FontWeight.w600)),
                  Text(
                    'Fuente única compartida por las herramientas. Importa el JSON del navegador.',
                    style: TextStyle(color: p.ink2, fontSize: 12.5),
                  ),
                ],
              ),
            ),
            FilledButton(
              onPressed: () => _importar(context, state),
              child: const Text('Importar JSON'),
            ),
          ],
        ),
        const SizedBox(height: 14),
        Wrap(spacing: 8, runSpacing: 8, children: [
          _badge(p, 'Partidos', '${state.partidos.length}'),
          _badge(p, 'Casas', '${casas.length}'),
        ]),
        const SizedBox(height: 14),
        Card(
          margin: EdgeInsets.zero,
          color: p.panel,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(10),
            side: BorderSide(color: p.line),
          ),
          child: SingleChildScrollView(
            scrollDirection: Axis.horizontal,
            child: DataTable(
              headingRowColor: WidgetStatePropertyAll(p.panel2),
              columns: [
                const DataColumn(label: Text('Partido')),
                for (final c in casas) DataColumn(label: Text(c)),
              ],
              rows: [
                for (final partido in state.partidosElegidos)
                  DataRow(cells: [
                    DataCell(Column(
                      mainAxisAlignment: MainAxisAlignment.center,
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(partido.nombre, style: const TextStyle(fontWeight: FontWeight.w600)),
                        Text(partido.fecha ?? 'sin fecha', style: mono.copyWith(fontSize: 10.5, color: p.ink3)),
                      ],
                    )),
                    for (final c in casas) DataCell(_celdaCuotas(partido, partido.casa(c))),
                  ]),
              ],
            ),
          ),
        ),
        pieAviso(context),
      ],
    );
  }

  Widget _celdaCuotas(Partido partido, CuotaCasa? c) => Text(
        partido.mercado.map((r) => cuotaStr(c?[r])).join(' / '),
        style: mono.copyWith(fontSize: 12),
      );

  Widget _badge(AppPalette p, String label, String value) => Container(
        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
        decoration: BoxDecoration(color: p.grayBg, borderRadius: BorderRadius.circular(7)),
        child: Text('$label  $value', style: TextStyle(color: p.grayFg, fontSize: 11.5, fontWeight: FontWeight.w600)),
      );

  void _importar(BuildContext context, AppState state) {
    final ctrl = TextEditingController();
    String? error;
    var copiado = false;
    var capturas = false;
    showDialog<void>(
      context: context,
      builder: (context) {
        final p = Theme.of(context).extension<AppPalette>()!;
        return StatefulBuilder(
          builder: (context, setLocal) => AlertDialog(
          title: const Text('Importar cuotas'),
          content: SizedBox(
            width: 560,
            child: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  SegmentedButton<bool>(
                    segments: const [
                      ButtonSegment(value: false, icon: Icon(Icons.public, size: 16), label: Text('Navegador')),
                      ButtonSegment(value: true, icon: Icon(Icons.image_outlined, size: 16), label: Text('Capturas')),
                    ],
                    selected: {capturas},
                    onSelectionChanged: (s) => setLocal(() {
                      capturas = s.first;
                      copiado = false;
                    }),
                  ),
                  const SizedBox(height: 12),
                  Text(
                      capturas
                          ? '1. Copia este prompt, pégalo en la app de Claude, adjunta las capturas y completa la liga y la casa de cada una:'
                          : '1. Abre las casas en el grupo de pestañas de Claude, copia este prompt, pégalo en su navegador y completa la liga:',
                      style: TextStyle(fontSize: 12.5, color: p.ink2)),
                  const SizedBox(height: 8),
                  Container(
                    width: double.infinity,
                    constraints: const BoxConstraints(maxHeight: 150),
                    decoration: BoxDecoration(
                      color: p.panel2,
                      borderRadius: BorderRadius.circular(8),
                      border: Border.all(color: p.line),
                    ),
                    padding: const EdgeInsets.all(10),
                    child: SingleChildScrollView(
                      child: SelectableText(capturas ? _promptCapturas : _promptCuotas, style: mono.copyWith(fontSize: 11, height: 1.35)),
                    ),
                  ),
                  const SizedBox(height: 8),
                  Align(
                    alignment: Alignment.centerLeft,
                    child: OutlinedButton.icon(
                      onPressed: () async {
                        await Clipboard.setData(ClipboardData(text: capturas ? _promptCapturas : _promptCuotas));
                        setLocal(() => copiado = true);
                      },
                      icon: Icon(copiado ? Icons.check : Icons.copy, size: 16),
                      label: Text(copiado ? 'Copiado' : (capturas ? 'Copiar prompt para capturas' : 'Copiar prompt')),
                    ),
                  ),
                  const SizedBox(height: 16),
                  Text('2. Pega aquí el JSON que te devuelva. Nada sale de este dispositivo.',
                      style: TextStyle(fontSize: 12.5, color: p.ink2)),
                  const SizedBox(height: 8),
                  TextField(
                    controller: ctrl,
                    minLines: 6,
                    maxLines: 12,
                    style: mono.copyWith(fontSize: 12),
                    decoration: const InputDecoration(border: OutlineInputBorder(), isDense: true),
                  ),
                  if (error != null) ...[
                    const SizedBox(height: 8),
                    Text(error!, style: const TextStyle(color: Colors.red)),
                  ],
                ],
              ),
            ),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(context), child: const Text('Cancelar')),
            FilledButton(
              onPressed: () {
                try {
                  state.importar(ctrl.text);
                  Navigator.pop(context);
                } on ErrorDatos catch (e) {
                  setLocal(() => error = e.mensaje);
                }
              },
              child: const Text('Importar'),
            ),
          ],
        ),
      );
      },
    );
  }
}
