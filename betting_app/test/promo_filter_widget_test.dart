import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:betting_app/main.dart';
import 'package:betting_app/state/app_state.dart';
import 'package:betting_app/ui/widgets/app_sidebar.dart';

void main() {
  testWidgets('promo con solo Winamax lo muestra en las opciones 1 y 2', (tester) async {
    // Viewport alto para que el ListView construya todo sin scroll.
    tester.view.physicalSize = const Size(1400, 10000);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    await tester.pumpWidget(const BettingApp());

    // Surebet es una pestaña con promo.
    await tester.tap(find.text('Surebet').first);
    await tester.pumpAndSettle();

    // Enciende el filtro promo.
    await tester.tap(find.byType(Switch));
    await tester.pumpAndSettle();

    // Marca SOLO Winamax.
    await tester.tap(find.widgetWithText(FilterChip, 'Winamax'));
    await tester.pumpAndSettle();

    // Las patas de ganar (1 y 2) se reposicionan en Winamax: aparece la etiqueta
    // de promo en las tarjetas y Winamax como casa de esas patas.
    expect(find.textContaining('promo · ventaja de 2 goles'), findsWidgets);
    expect(find.text('Winamax'), findsWidgets);
  });

  testWidgets('la fecha máxima oculta los partidos posteriores', (tester) async {
    tester.view.physicalSize = const Size(1400, 10000);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    await tester.pumpWidget(const BettingApp());
    await tester.tap(find.text('Comparador').first);
    await tester.pumpAndSettle();
    expect(find.text('Como vs RB Leipzig'), findsOneWidget);

    final state = AppScope.of(tester.element(find.byType(FechaControls)));
    state.setFechaMax(DateTime(2026, 9, 8));
    await tester.pumpAndSettle();

    expect(find.text('Lille vs Real Betis'), findsOneWidget);
    expect(find.text('Como vs RB Leipzig'), findsNothing);
    expect(find.text('Partidos ocultos: 12 de 18'), findsOneWidget);

    // El selector abre en español.
    await tester.tap(find.text('08/09/2026'));
    await tester.pumpAndSettle();
    expect(find.text('Cancelar'), findsOneWidget);
  });

  testWidgets('elegir un partido oculta el resto', (tester) async {
    tester.view.physicalSize = const Size(1400, 10000);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(tester.view.resetPhysicalSize);
    addTearDown(tester.view.resetDevicePixelRatio);

    await tester.pumpWidget(const BettingApp());
    final state = AppScope.of(tester.element(find.byType(PartidoControls)));
    state.elegirPartido('Lille vs Real Betis');
    await tester.pumpAndSettle();
    expect(find.text('Como vs RB Leipzig'), findsNothing);

    await tester.tap(find.text('Comparador').first);
    await tester.pumpAndSettle();
    expect(find.text('Como vs RB Leipzig'), findsNothing);
    expect(state.partidosEnPlazo.single.nombre, 'Lille vs Real Betis');

    state.elegirPartido(null);
    await tester.pumpAndSettle();
    expect(find.text('Como vs RB Leipzig'), findsOneWidget);
  });
}
