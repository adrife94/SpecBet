"""Spec 008: estrategias por promoción."""

import json
from datetime import datetime
from decimal import Decimal
from math import comb

import pytest

from betting import core, estrategia as e
from betting.cli import main
from betting.storage import ErrorDatos, cargar_promos

D = Decimal
HOY = datetime(2026, 12, 29, 12)


def partido(nombre, fecha, bono=("2.00", "3.40", "3.60"), otra=("2.10", "3.50", "3.70"), casa="Bono"):
    def cuotas(c, v):
        return {"casa": c, "1": D(v[0]), "X": D(v[1]), "2": D(v[2])}
    return {"partido": nombre, "fecha": fecha,
            "cuotas": [cuotas(casa, bono), cuotas("Otra", otra)]}


PARTIDOS = [
    partido("A vs B", "2027-01-02"),
    partido("C vs D", "2027-01-03"),
    partido("E vs F", "2027-01-04"),
    partido("G vs H", "2027-01-05"),
    partido("Lejos vs Tarde", "2027-03-01"),
]


def ficha(tipo="freebet", **extra):
    dato = {"casa": "Bono", "tipo": tipo, "recibido_en": "a@example.com",
            "fecha_limite": "2027-01-31", **extra}
    return core.construir_ficha(dato)


def deposito(**extra):
    base = {"importe": 100, "porcentaje": 100, "rollover": 3, "rollover_base": "bono"}
    return ficha("deposito", **{**base, **extra})


def betinia(**extra):
    return deposito(importe=200, rollover=6, rollover_base="deposito_y_bono",
                    cuota_minima=2, apuesta_maxima_rollover=50, conversion_maxima=5, **extra)


def calcula(*fichas, partidos=PARTIDOS, promos=(), **opciones):
    return e.calcular(list(fichas), partidos, [e.construir_promo(p) for p in promos], HOY,
                      e.Opciones(**opciones))


def una(f, **kw):
    r = calcula(f, **kw)
    assert len(r.estrategias) == 1, r
    return r.estrategias[0]


# --- T1 -------------------------------------------------------------------

def test_campos_nuevos_de_la_ficha():
    f = ficha(cobertura="prohibida", cuota_minima_freebet=2)
    assert f.cobertura == "prohibida" and f.cuota_minima_freebet == D(2)
    with pytest.raises(ErrorDatos):
        ficha(cobertura="quizas")


def test_cargar_promos(tmp_path):
    ruta = tmp_path / "p.json"
    ruta.write_text('{"promos": [{"casa": "X", "tipo": "ventaja_2_goles"}]}', encoding="utf-8")
    assert cargar_promos(ruta)[0]["casa"] == "X"
    for malo in ('[]', '{"promos": [{"casa": "X", "tipo": "otra"}]}', '{"promos": [{"tipo": "ventaja_2_goles"}]}'):
        ruta.write_text(malo, encoding="utf-8")
        with pytest.raises(ErrorDatos):
            cargar_promos(ruta)


# --- T2 -------------------------------------------------------------------

def test_reflexion_2_2():
    assert comb(4, 4) / comb(4, 2) == pytest.approx(1 / 6)


def test_probabilidad_de_2_goles_y_no_ganar():
    w1, w2 = e.prob_ventaja_sin_ganar(0.47, 0.31)
    assert 0.02 < w1 < 0.04 and 0.02 < w2 < 0.045


def test_probabilidad_de_mercado_suma_1():
    p = e.probabilidades(PARTIDOS[0])
    assert sum(p.values()) == pytest.approx(1)


# --- T3 -------------------------------------------------------------------

def test_freebet_cubierta_verificada_a_mano():
    # Freebet 100 al 2 @3.70 no existe en la casa del bono; su mejor es X@3.40 o 2@3.60.
    s = una(ficha(importe=100))
    assert s.nombre == "freebet cubierta"
    # 2 @3.60 cubriendo 1@2.10 y X@3.50: 260 * (1 - 1/2.10 - 1/3.50) = 61.90
    assert s.beneficio.quantize(D("0.01")) == D("61.90")
    assert s.peor == s.beneficio and s.prob_sin_beneficio == 0
    assert all("Otra" in paso for paso in s.pasos if paso.startswith("Cubrir"))


def test_freebet_con_apuesta_previa_descuenta_su_coste():
    s = una(ficha(importe=10, porcentaje=100, apuesta_minima=10, cuota_minima=2))
    assert s.apuestas == 2
    assert s.beneficio < una(ficha(importe=10)).beneficio


def test_la_freebet_va_en_un_partido_posterior():
    f = ficha(importe=10, apuesta_minima=10)
    s = una(f)
    previa, gratis = [p for p in s.pasos if p.startswith("Apostar")]
    assert "A vs B" in previa and "A vs B" not in gratis
    solo = una(f, partidos=PARTIDOS[:1])
    assert any("partido posterior" in a for a in solo.avisos)


def test_cuota_maxima_de_la_ficha_y_tope_de_5():
    largo = [partido("A vs B", "2027-01-02", bono=("1.20", "6.00", "9.00"),
                     otra=("1.22", "6.20", "9.50"))]
    s = una(ficha(importe=10), partidos=largo)
    assert "@1.20" in s.pasos[0]
    assert calcula(ficha(importe=10, cuota_minima=2, cuota_maxima=3), partidos=largo).sin_calcular


def test_cobertura_prohibida_no_cubre():
    s = una(ficha(importe=100, cobertura="prohibida"))
    assert s.nombre == "freebet sin cubrir"
    assert not any(p.startswith("Cubrir") for p in s.pasos)
    assert s.peor == 0 and 0 < s.prob_sin_beneficio < 1


def test_promo_2_goles_suma_aparte():
    promo = {"casa": "Otra", "tipo": "ventaja_2_goles", "solo_saldo_real": True, "aviso": "Ojo"}
    s = una(ficha(importe=100), promos=[promo])
    assert s.promo > 0
    assert s.beneficio == s.peor + s.promo
    assert any("Ojo" in a for a in s.avisos)


def test_promo_caducada_o_solo_real_en_la_freebet_no_cuenta():
    vieja = {"casa": "Otra", "tipo": "ventaja_2_goles", "hasta": "2026-12-31"}
    assert una(ficha(importe=100), promos=[vieja]).promo == 0
    propia = {"casa": "Bono", "tipo": "ventaja_2_goles", "solo_saldo_real": True}
    assert una(ficha(importe=100), promos=[propia]).promo == 0


# --- T4 -------------------------------------------------------------------

def test_sin_limite_es_fuerte_y_cubierta():
    s = una(deposito(sin_limite_apuesta=True, cuota_minima=2))
    assert s.nombre == "fuerte y cubierta"
    assert s.peor <= s.beneficio and s.capital > 0


def test_muchas_apuestas_apertura_sin_cubrir():
    s = una(betinia())
    assert s.nombre == "apertura"
    assert sum(p.startswith("Abrir") for p in s.pasos) == 4
    assert all("50.00 €" in p for p in s.pasos if p.startswith("Abrir"))
    assert s.peor < 0 < s.beneficio
    assert 0.4 < s.prob_sin_beneficio < 0.95


def test_pocas_apuestas_cubre_solo_si_compensa_la_hora():
    f = deposito(apuesta_maxima_rollover=50, cuota_minima=2)  # 6 apuestas
    assert una(f, min_hora=D(1)).nombre == "límite cubierto"
    assert una(f, min_hora=D(1000)).nombre == "apertura"
    assert una(f, min_hora=D(1), max_apuestas=5).nombre == "apertura"
    assert una(f, min_hora=D(1)).alternativa


def test_tope_bajo():
    s = una(deposito(conversion_maxima=1, apuesta_maxima_rollover=50))
    assert s.nombre == "tope bajo"
    assert s.beneficio < 100 and s.prob_sin_beneficio is None


def test_limite_desconocido_y_tipos_sin_estrategia():
    r = calcula(deposito(), ficha("casino", importe=10, requiere_dinero=False))
    assert not r.estrategias and len(r.sin_calcular) == 2
    assert "límite" in r.sin_calcular[0][1]


def test_sin_partido_para_aparcar_avisa():
    s = una(deposito(sin_limite_apuesta=False, apuesta_maxima_rollover=50), partidos=PARTIDOS[:4])
    assert any("aparcar" in a for a in s.avisos)


def test_deposito_con_cobertura_prohibida():
    r = calcula(deposito(sin_limite_apuesta=True, cobertura="prohibida"))
    assert r.sin_calcular and "cubrir" in r.sin_calcular[0][1]


def test_conversion_maxima_recorta():
    libre = una(deposito(sin_limite_apuesta=True, cuota_minima=2))
    tope = una(deposito(sin_limite_apuesta=True, cuota_minima=2, conversion_maxima=5))
    assert tope.beneficio < libre.beneficio


def test_fuerte_prefiere_el_mejor_peor_caso():
    mixtos = [
        partido("Seguro", "2027-01-02", bono=("2.00", "1.50", "1.50"), otra=("2.00", "2.02", "200")),
        partido("Largo", "2027-01-03", bono=("5.00", "1.50", "1.50"), otra=("5.00", "2.20", "2.20")),
    ]
    s = una(deposito(sin_limite_apuesta=True, cuota_minima=2), partidos=mixtos)
    assert "Seguro" in s.pasos[0]


# --- T5 -------------------------------------------------------------------

def test_solo_vale_duplicados_orden_y_restricciones():
    grande = ficha(importe=100, restricciones="solo fútbol")
    repetida = core.construir_ficha({"casa": "bono ", "tipo": "freebet", "importe": 100,
                                     "recibido_en": "b@example.com", "fecha_limite": "2027-01-31",
                                     "restricciones": "solo fútbol"})
    pequena = ficha(importe=10)
    mala = ficha(importe=2)
    r = calcula(pequena, mala, grande, repetida)
    assert [s.ficha.importe for s in r.estrategias] == [D(100), D(10)]
    assert any("solo fútbol" in a for a in r.estrategias[0].avisos)
    assert any("permite cubrir" in a for a in r.estrategias[0].avisos)


def test_beneficio_no_positivo_no_se_propone():
    caro = [partido("A vs B", "2027-01-02", bono=("1.50", "3.00", "4.00"),
                    otra=("1.40", "2.80", "3.80"))]
    r = calcula(ficha(importe=5, apuesta_minima=500), partidos=caro)
    assert not r.estrategias and r.sin_beneficio == 1


def test_sin_cuotas_de_la_casa():
    r = calcula(ficha(importe=10), partidos=[partido("A vs B", "2027-01-02", casa="Ajena")])
    assert "Bono" in r.sin_calcular[0][1]


# --- T6 -------------------------------------------------------------------

def _archivos(tmp_path):
    fichas = {"fichas": [{"casa": "Bono", "tipo": "freebet", "recibido_en": "a@example.com",
                          "importe": 100, "fecha_limite": "2027-01-31"}]}
    partidos = [{**p, "cuotas": [{k: (v if k == "casa" else float(v)) for k, v in c.items()}
                                 for c in p["cuotas"]]} for p in PARTIDOS]
    a, b = tmp_path / "f.json", tmp_path / "c.json"
    a.write_text(json.dumps(fichas), encoding="utf-8")
    b.write_text(json.dumps({"partidos": partidos}), encoding="utf-8")
    return str(a), str(b)


def test_cli_tabla_y_json(tmp_path, capsys):
    f, c = _archivos(tmp_path)
    assert main(["estrategia", f, c, "--hoy", "2026-12-29"]) == 0
    salida = capsys.readouterr().out
    assert "freebet cubierta" in salida and "61.90 €" in salida and "cuotas" in salida
    assert main(["estrategia", f, c, "--hoy", "2026-12-29", "--json"]) == 0
    datos = json.loads(capsys.readouterr().out)
    assert datos["estrategias"][0]["beneficio"] == "61.90"


def test_cli_entradas_no_validas(tmp_path, capsys):
    f, c = _archivos(tmp_path)
    assert main(["estrategia", f, str(tmp_path / "no.json")]) == 1
    assert main(["estrategia", f, c, "--promos", str(tmp_path / "no.json")]) == 1
    assert "Error" in capsys.readouterr().err


def test_aparca_en_varias_apuestas_por_el_limite():
    from betting import storage
    ficha = core.construir_ficha({
        "casa": "Bet365", "tipo": "deposito", "recibido_en": "a@example.com", "importe": 100,
        "porcentaje": 80, "rollover": 3, "rollover_base": "deposito_y_bono",
        "cuota_minima": "1.7", "apuesta_maxima_rollover": 50, "fecha_limite": "2027-01-05",
        "limite_en_saldo_real": True})
    r = e.calcular([ficha], storage.cargar("ejemplos/cuotas-estrategia.json"), [],
                            datetime(2026, 12, 29, 12))
    aparcadas = [p for p in r.estrategias[0].pasos if p.startswith("Aparcar")]
    assert [p.split(" de ")[0] for p in aparcadas] == [
        "Aparcar: apostar 50.00 €", "Aparcar: apostar 50.00 €", "Aparcar: apostar 25.00 €"]
    assert len({p.split(" al ")[1].split(" en ")[0] for p in aparcadas}) == 3


def test_sin_marca_el_saldo_real_va_en_una_apuesta():
    from betting import storage
    ficha = core.construir_ficha({
        "casa": "Bet365", "tipo": "deposito", "recibido_en": "a@example.com", "importe": 100,
        "porcentaje": 80, "rollover": 3, "rollover_base": "deposito_y_bono",
        "cuota_minima": "1.7", "apuesta_maxima_rollover": 50, "fecha_limite": "2027-01-05"})
    r = e.calcular([ficha], storage.cargar("ejemplos/cuotas-estrategia.json"), [],
                   datetime(2026, 12, 29, 12))
    aparcadas = [p for p in r.estrategias[0].pasos if p.startswith("Aparcar")]
    assert len(aparcadas) == 1 and "125.00 €" in aparcadas[0]


def test_cubrir_por_horas_no_aplica_el_maximo():
    from betting import storage
    dato = {"casa": "Bet365", "tipo": "deposito", "recibido_en": "a@example.com", "importe": 300,
            "porcentaje": 80, "rollover": 3, "rollover_base": "deposito_y_bono",
            "cuota_minima": "1.7", "apuesta_maxima_rollover": 50, "fecha_limite": "2027-01-05"}
    cuotas = storage.cargar("ejemplos/cuotas-estrategia.json")
    def una(**extra):
        r = e.calcular([core.construir_ficha({**dato, **extra})], cuotas, [], datetime(2026, 12, 29, 12),
                       e.Opciones(min_hora=D(1)))
        return r.estrategias[0]
    assert una().nombre == "apertura"
    r = e.calcular([core.construir_ficha({**dato, "cubrir_por_horas": True})], cuotas, [],
                   datetime(2026, 12, 29, 12))
    assert "límite cubierto" in [x.nombre for x in r.estrategias]


def test_no_muestra_aparte_lo_de_la_promo_fija(capsys):
    args = ["estrategia", "ejemplos/fichas.json", "ejemplos/cuotas-estrategia.json",
            "--promos", "ejemplos/promos-fijas.json", "--hoy", "2026-12-29"]
    for extra in ([], ["--json"]):
        assert main(args + extra) == 0
        salida = capsys.readouterr().out
        assert "promo fija" not in salida.lower() and "promo_fija" not in salida


def _recarga(partidos, **extra):
    dato = {"casa": "Bono", "tipo": "deposito", "recibido_en": "a@example.com", "importe": 300,
            "porcentaje": 80, "rollover": 3, "rollover_base": "deposito_y_bono",
            "cuota_minima": "1.7", "apuesta_maxima_rollover": 50, "cubrir_por_horas": True,
            "conversion_maxima": 5, "fecha_limite": "2027-01-31", **extra}
    return e.calcular([core.construir_ficha(dato)], partidos, [], HOY,
                      e.Opciones(jugar=(("bono", "cubrir"),))).estrategias[0]


def _apuestas(s):
    return [p for p in s.pasos if p.startswith("Apostar")]


def test_un_partido_por_apuesta():
    s = _recarga([partido(f"M{i}", "2027-01-02") for i in range(8)])
    usados = [p.split(" de ")[2].split(" en ")[0] for p in _apuestas(s)]
    assert len(usados) == 8 and len(set(usados)) == 8
    assert any("se retiran como mucho" in a for a in s.avisos)


def test_elige_cuanto_depositar():
    buenos = [partido(f"M{i}", "2027-01-02") for i in range(5)]
    malos = [partido(f"N{i}", "2027-01-02", otra=("1.40", "2.20", "2.30")) for i in range(5)]
    s = _recarga(buenos + malos)
    assert len(_apuestas(s)) == 5 and s.pasos[0].startswith("Depositar 46.00 €")
    assert any("no compensa" in a for a in s.avisos)


def test_capital_del_dia_que_mas_pide():
    juntos = _recarga([partido(f"M{i}", "2027-01-02") for i in range(4)])
    repartidos = _recarga([partido(f"M{i}", f"2027-01-0{i + 2}") for i in range(4)])
    assert repartidos.capital < juntos.capital


def test_las_dos_formas_y_elige_el_usuario():
    ficha = core.construir_ficha({
        "casa": "Bono", "tipo": "deposito", "recibido_en": "a@example.com", "importe": 300,
        "porcentaje": 80, "rollover": 3, "rollover_base": "deposito_y_bono", "cuota_minima": "1.7",
        "apuesta_maxima_rollover": 50, "cubrir_por_horas": True, "fecha_limite": "2027-01-31"})
    partidos = [partido(f"M{i}", "2027-01-02", bono=("3.50", "3.60", "2.10"),
                        otra=("3.40", "3.50", "2.05")) for i in range(8)]
    partidos.append(partido("Tarde", "2027-02-10", bono=("3.50", "3.60", "2.10"),
                            otra=("3.40", "3.50", "2.05")))
    sin = e.calcular([ficha], partidos, [], HOY)
    assert sorted(x.nombre for x in sin.estrategias) == ["apertura", "límite cubierto"]
    for modo, nombre in (("cubrir", "límite cubierto"), ("asegurar", "apertura")):
        r = e.calcular([ficha], partidos, [], HOY, e.Opciones(jugar=(("bono", modo),)))
        assert [x.nombre for x in r.estrategias] == [nombre]
    sin_partido = e.calcular([ficha], partidos[:-1], [], HOY, e.Opciones(jugar=(("bono", "asegurar"),)))
    assert not sin_partido.estrategias
    assert "No se puede asegurar" in sin_partido.sin_calcular[0][1]
