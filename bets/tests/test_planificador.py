"""Spec 009: planificador."""

import json
from datetime import datetime
from decimal import Decimal

from betting import core, estrategia as e, planificador as p
from betting.cli import main

D = Decimal
HOY = datetime(2026, 12, 29, 12)


def partido(nombre, fecha, casas=("A", "B", "C", "Otra"), cuotas=("2.70", "3.20", "2.70")):
    return {"partido": nombre, "fecha": fecha, "cuotas": [
        {"casa": c, "1": D(cuotas[0]), "X": D(cuotas[1]), "2": D(cuotas[2])} for c in casas
    ]}


PARTIDOS = [partido("M1", "2027-01-02"), partido("M2", "2027-01-03"), partido("M3", "2027-01-09")]


def freebet(casa, importe=100, **extra):
    return core.construir_ficha({"casa": casa, "tipo": "freebet", "recibido_en": "a@example.com",
                                 "importe": importe, "fecha_limite": "2027-01-31", **extra})


def planifica(*fichas, capital=1000, partidos=PARTIDOS):
    return p.planificar(list(fichas), partidos, [], HOY, D(capital))


def test_cruza_freebets_cuando_gana_mas():
    r = planifica(freebet("A"), freebet("B"), freebet("C"))
    assert len(r.acciones) == 1
    cruce = r.acciones[0]
    assert cruce.nombre == "cruce de freebets" and len(cruce.fichas) == 3
    sueltas = e.calcular([freebet(c) for c in "ABC"], PARTIDOS, [], HOY).estrategias
    assert cruce.beneficio > sum(s.beneficio for s in sueltas)
    assert all("Otra" in paso for paso in cruce.pasos if paso.startswith("Cubrir"))


def test_cruce_verificado_a_mano():
    r = planifica(freebet("A"), freebet("B"))
    # retorno 220 (X@3.20) y 170: igualado a 220; el resto, en 'Otra'
    cruce = r.acciones[0]
    cubierto = D(50) / D("2.70") + D(220) / D("2.70")
    assert cruce.beneficio.quantize(D("0.01")) == (D(220) - cubierto).quantize(D("0.01"))


def test_no_cruza_si_la_cobertura_esta_prohibida():
    r = planifica(freebet("A", cobertura="prohibida"), freebet("B"))
    assert all(a.nombre != "cruce de freebets" for a in r.acciones)


def test_respeta_el_capital():
    r = planifica(freebet("A"), freebet("B"), capital=20)
    assert r.capital_maximo <= 20
    assert not r.acciones and len(r.fuera) == 2
    assert "capital" in r.fuera[0][1]


def test_si_no_caben_elige_la_que_mas_gana():
    r = planifica(freebet("A", 100), freebet("A", 10), capital=200, partidos=PARTIDOS[:2])
    assert r.beneficio > 0 and r.capital_maximo <= 200


def test_dos_ofertas_de_una_casa():
    r = planifica(freebet("A", 100), freebet("A", 50))
    assert sum(len(a.fichas) for a in r.acciones) == 2
    for a in r.acciones:
        assert all(len(x) < 3 for x in p._por_casa(a.posiciones).values())


def test_oferta_repetida_una_vez_y_orden_por_fecha():
    repetida = core.construir_ficha({"casa": "a ", "tipo": "freebet", "importe": 100,
                                     "recibido_en": "b@example.com", "fecha_limite": "2027-01-31"})
    r = planifica(freebet("A"), repetida, freebet("B", 10, fecha_limite="2027-01-02"))
    assert sum(len(a.fichas) for a in r.acciones) == 2
    assert [a.inicio for a in r.acciones] == sorted(a.inicio for a in r.acciones)


def test_avisa_si_las_direcciones_son_distintas():
    otra = core.construir_ficha({"casa": "B", "tipo": "freebet", "importe": 100,
                                 "recibido_en": "b@example.com", "fecha_limite": "2027-01-31"})
    r = planifica(freebet("A"), otra)
    assert any("direcciones distintas" in x for x in r.acciones[0].avisos)
    mismo = planifica(freebet("A"), freebet("B"))
    assert not any("direcciones distintas" in x for x in mismo.acciones[0].avisos)


def test_cli(tmp_path, capsys):
    fichas = {"fichas": [{"casa": c, "tipo": "freebet", "recibido_en": "a@example.com",
                          "importe": 100, "fecha_limite": "2027-01-31"} for c in "AB"]}
    partidos = [{**x, "cuotas": [{k: (v if k == "casa" else float(v)) for k, v in c.items()}
                                 for c in x["cuotas"]]} for x in PARTIDOS]
    a, b = tmp_path / "f.json", tmp_path / "c.json"
    a.write_text(json.dumps(fichas), encoding="utf-8")
    b.write_text(json.dumps({"partidos": partidos}), encoding="utf-8")
    args = ["plan", str(a), str(b), "--hoy", "2026-12-29"]
    assert main(args) == 0
    salida = capsys.readouterr().out
    assert "cruce de freebets" in salida and "1000.00 €" in salida
    assert main(args + ["--json"]) == 0
    assert json.loads(capsys.readouterr().out)["capital"] == "1000.00"
    assert main(["plan", str(a), str(tmp_path / "no.json")]) == 1
    try:
        codigo = main(args + ["--capital", "0"])
    except SystemExit as exc:
        codigo = exc.code
    assert codigo != 0


def _ejemplo():
    from betting import storage
    fichas = [core.construir_ficha(d) for d in storage.cargar_fichas("ejemplos/fichas-cruce.json")]
    promos = [e.construir_promo({"casa": "Volerbet", "tipo": "ventaja_2_goles"})]
    return p.planificar(fichas, storage.cargar("ejemplos/cuotas-cruce.json"), promos, HOY, D(1000))


def test_cruce_con_deposito_como_el_ejemplo_del_usuario():
    r = _ejemplo()
    assert len(r.acciones) == 1
    cruce = r.acciones[0]
    assert cruce.nombre == "cruce de bonos" and len(cruce.fichas) == 4
    texto = " | ".join(cruce.pasos)
    assert "150.00 € de depósito y bono al '2'" in texto
    assert "Cubrir '2': 117.88 € en Volerbet" in texto
    assert "Cubrir 'X': 47.38 € en OlyBet" in texto
    assert "Retorno igualado: 439.00 €" in texto
    # 439 menos las coberturas (165.26) y el depósito (75)
    assert cruce.peor.quantize(D("0.01")) == D("198.74")
    assert cruce.beneficio > cruce.peor  # ventaja de 2 goles en Volerbet


def test_segundo_ejemplo_del_usuario_misma_casa_en_dos_resultados():
    def cuotas(casa, **k):
        return {"casa": casa, **{r.strip("_"): D(v) for r, v in k.items()}}
    partidos = [{"partido": "M", "fecha": "2027-01-02", "cuotas": [
        cuotas("Bassbet", _1="8.9"), cuotas("888sport", _1="7.5", X="4.6"),
        cuotas("Interwetten", X="4.9"), cuotas("Speedy", _1="8.5"), cuotas("Volerbet", _2="1.41")]}]
    fichas = [freebet("Bassbet", 50), freebet("888sport", 5), freebet("Interwetten", 50),
              freebet("888sport", 100, titulo="otra")]
    cruce = list(p._cruces(fichas, e.Contexto(partidos, [], HOY), HOY))[-1][1]
    texto = " | ".join(cruce.pasos)
    assert "Retorno igualado: 555.00 €" in texto
    assert "14.33 € en Bassbet" in texto and "393.62 € en Volerbet" in texto
    assert any(a.startswith("888sport: apuestas en dos resultados") for a in cruce.avisos)
    assert cruce.peor.quantize(D("0.01")) == D("147.06")
    assert all(len(r) < 3 for r in p._por_casa(cruce.posiciones).values())


def test_nunca_una_casa_en_los_tres_resultados():
    partidos = [partido("M", "2027-01-02", casas=("A",))]
    fichas = [freebet("A", 100), freebet("A", 50)]
    assert not list(p._cruces(fichas, e.Contexto(partidos, [], HOY), HOY))


def test_parte_la_cobertura_por_el_limite_de_la_casa():
    r = p.planificar([freebet("A"), freebet("B")], PARTIDOS, [], HOY, limites={"otra": D(5), "c": D(5)})
    paso = next(x for x in r.acciones[0].pasos if x.startswith("Cubrir"))
    assert "apuestas (5.00 + " in paso


def test_cruza_mas_de_cinco():
    fichas = [freebet(c, 10) for c in "ABCDEF"]
    partidos = [partido("M", "2027-01-02", casas=(*"ABCDEF", "Otra"))]
    assert max(len(g) for g, _ in p._cruces(fichas, e.Contexto(partidos, [], HOY), HOY)) == 6


def test_deposito_con_rollover_pendiente_vale_menos():
    def cruce(rollover):
        dato = {"casa": "Interwetten", "tipo": "deposito", "recibido_en": "a@example.com",
                "importe": 75, "porcentaje": 100, "rollover": rollover, "rollover_base": "bono",
                "sin_limite_apuesta": True, "fecha_limite": "2027-01-31"}
        partidos = [partido("M", "2027-01-02", casas=("Interwetten", "B", "Otra"))]
        fichas = [core.construir_ficha(dato), freebet("B")]
        return list(p._cruces(fichas, e.Contexto(partidos, [], HOY), HOY))[0][1]

    assert cruce(8).beneficio < cruce(2).beneficio
    assert any("de rollover" in x for x in cruce(8).avisos)
