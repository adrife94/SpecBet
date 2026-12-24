import 'package:decimal/decimal.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:betting_app/core/bonus.dart';
import 'package:betting_app/core/compare.dart';
import 'package:betting_app/core/freebet.dart';
import 'package:betting_app/core/multibono.dart';
import 'package:betting_app/core/odds.dart';
import 'package:betting_app/core/promo.dart';
import 'package:betting_app/core/surebet.dart';

void main() {
  Decimal d(String s) => Decimal.parse(s);

  Partido basket() => parsearFormatoA('''
    [{"partido": "A vs B", "cuotas": [
      {"casa": "Uno", "1": 2.10, "2": 1.70},
      {"casa": "Dos", "1": 1.80, "2": 2.10},
      {"casa": "Tres", "1": 1.90, "2": 1.90}
    ]}]''').single;

  test('sin clave X el partido es de 2 resultados', () {
    final p = basket();
    expect(p.mercado, ['1', '2']);
    final ev = evaluarPartido(p);
    expect(ev.incompleto, isFalse);
    expect(ev.payout!.toStringAsFixed(2), '105.00');
  });

  test('X nula sigue siendo 1X2 incompleto', () {
    final p = parsearFormatoA('''
      [{"partido": "A vs B", "cuotas": [
        {"casa": "Uno", "1": 2.10, "X": null, "2": 1.70},
        {"casa": "Dos", "1": 1.80, "2": 2.10}
      ]}]''').single;
    expect(p.mercado, ['1', 'X', '2']);
    expect(evaluarPartido(p).incompleto, isTrue);
  });

  test('forma por objeto sin X', () {
    final p = parsearFormatoA(
            '[{"partido": "A vs B", "cuotas": {"Uno": {"1": 2.1, "2": 1.7}}}]')
        .single;
    expect(p.tieneEmpate, isFalse);
  });

  test('surebet reparte en 2 patas e ignora la promo de goles', () {
    final r = repartirPartido(basket(), d('100'), promo: construirFiltroPromo(['Tres']));
    expect(r.patas!.keys, ['1', '2']);
    expect(r.surebet, isTrue);
    expect(r.beneficio!.toStringAsFixed(2), '5.00');
    expect(r.patas!.values.any((pa) => pa.promo), isFalse);
  });

  test('freebet y bono usan una sola cobertura', () {
    final j = mejorJugada(basket(), casaBono: 'Uno', importe: d('10'))!;
    expect(j.patas.length, 2);
    final ops = opcionesBonus([basket()],
        casaBono: 'Uno', importe: d('20'), cuotaMinima: d('1.5'));
    expect(ops.length, 2);
    expect(ops.every((o) => o.coberturas.length == 1), isTrue);
  });

  test('multibono: 2 bonos sí, 3 no', () {
    final dos = [Bono('Uno', d('100'), d('1.5')), Bono('Dos', d('100'), d('1.5'))];
    final op = opcionDePartidoMulti(basket(), dos)!;
    expect(op.patas.map((l) => l.resultado).toSet(), {'1', '2'});
    expect(opcionDePartidoMulti(basket(), [...dos, Bono('Tres', d('100'), d('1.5'))]), isNull);
  });
}
