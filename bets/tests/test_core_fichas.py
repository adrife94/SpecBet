"""Spec 007 T2-T4: ficha, veredicto, avisos y orden."""

from datetime import datetime
from decimal import Decimal

import pytest

from betting import core
from betting.storage import ErrorDatos


def dato(tipo="freebet", **extra):
    return {"casa": "CasaA", "tipo": tipo, "recibido_en": "uno@example.com", **extra}


# --- T2: construir_ficha -------------------------------------------------

def test_convierte_a_decimal():
    ficha = core.construir_ficha(dato(importe=50, cuota_minima="2"))
    assert ficha.importe == Decimal("50")
    assert ficha.cuota_minima == Decimal("2")


def test_porcentaje_mayor_que_100_admitido():
    assert core.construir_ficha(dato("deposito", porcentaje=200)).porcentaje == 200


def test_rollover_cero_admitido():
    assert core.construir_ficha(dato("deposito", rollover=0)).rollover == 0


def test_fecha_sin_hora_vale_hasta_el_final_del_dia():
    ficha = core.construir_ficha(dato(fecha_limite="2026-12-31"))
    assert ficha.fecha_limite == datetime(2026, 12, 31, 23, 59, 59, 999999)


def test_fecha_con_hora_se_respeta_y_sin_zona():
    ficha = core.construir_ficha(dato(fecha_limite="2026-12-31T18:00:00+01:00"))
    assert ficha.fecha_limite == datetime(2026, 12, 31, 18, 0)


@pytest.mark.parametrize("extra", [
    {"tipo": "raro"},
    {"importe": 0},
    {"importe": -5},
    {"importe": "abc"},
    {"importe": True},
    {"importe": "NaN"},
    {"porcentaje": 0},
    {"apuesta_minima": 0},
    {"apuesta_maxima_rollover": 0},
    {"conversion_maxima": 0},
    {"rollover": -1},
    {"cuota_minima": 1},
    {"cuota_maxima": Decimal("0.5")},
    {"rollover_base": "todo"},
    {"requiere_dinero": "si"},
    {"restricciones": 3},
    {"fecha_limite": "mañana"},
    {"apuesta_maxima_rollover": 50, "sin_limite_apuesta": True},
])
def test_valores_no_validos(extra):
    with pytest.raises(ErrorDatos):
        core.construir_ficha({**dato(), **extra})


# --- T3: veredicto --------------------------------------------------------

HOY = datetime(2026, 12, 29, 12, 0)


def ver(tipo="freebet", **extra):
    return core.veredicto_ficha(core.construir_ficha(dato(tipo, **extra)), HOY)


def dep(porcentaje=50, **extra):
    return ver("deposito", porcentaje=porcentaje, **extra)


@pytest.mark.parametrize("v, esperado", [
    (ver(importe=50, fecha_limite="2026-12-31"), "vale"),
    (ver(importe=50, fecha_limite="2026-12-28"), "caducada"),
    (ver(importe=50, fecha_limite="2026-12-29"), "vale"),
    (ver("quiniela", importe=100), "no vale"),
    (ver("torneo", importe=1000), "no vale"),
    (ver(importe=2), "no vale"),
    (ver(importe=5), "vale"),
    (ver(importe=Decimal("4.99")), "no vale"),
    (ver(), "pendiente"),
    (ver("reembolso", importe=5, porcentaje=100), "no vale"),
    (ver("reembolso", importe=10, porcentaje=100), "vale"),
    (ver("reembolso", importe=10, porcentaje=50), "no vale"),
    (ver("reembolso", importe=10), "pendiente"),
    (ver("reembolso", porcentaje=100), "pendiente"),
    (dep(25, importe=50), "no vale"),
    (dep(None), "pendiente"),
    (dep(50), "pendiente"),
    (dep(50, rollover=6, rollover_base="bono"), "vale"),
    (dep(50, rollover=7, rollover_base="bono"), "no vale"),
    (dep(100, rollover=6, rollover_base="deposito_y_bono"), "vale"),
    (dep(50, rollover=6, rollover_base="deposito_y_bono"), "no vale"),
    (dep(100, rollover=3, rollover_base="bono", conversion_maxima=1), "vale"),
    (dep(50, rollover=0), "vale"),
    (dep(100, rollover=6), "pendiente"),
    (dep(100, rollover=13), "no vale"),
    (ver("casino", importe=2, requiere_dinero=False), "no vale"),
    (ver("casino", importe=50, requiere_dinero=True), "no vale"),
    (ver("casino", importe=5, requiere_dinero=False), "vale"),
    (ver("casino", importe=5), "pendiente"),
    (ver("otro"), "pendiente"),
])
def test_veredictos(v, esperado):
    assert v.estado == esperado


def test_pendiente_nombra_los_datos_que_faltan():
    motivo = dep(100).motivo
    assert "rollover" in motivo
    motivo = ver("reembolso").motivo
    assert "porcentaje" in motivo and "importe" in motivo


# --- T4: avisos, totales, duplicados y orden -------------------------------

def betinia(**extra):
    return dato(
        "deposito", importe=200, porcentaje=100, rollover=6,
        rollover_base="deposito_y_bono", cuota_minima=2,
        apuesta_maxima_rollover=50, conversion_maxima=5,
        fecha_limite="2027-01-05", **extra,
    )


def texto(v):
    return " | ".join(v.avisos)


def test_total_apuestas_y_por_dia_verificado_a_mano():
    v = core.veredicto_ficha(core.construir_ficha(betinia()), HOY)
    assert v.estado == "vale"
    assert v.total_rollover == Decimal("2400")  # 6 · (200 + 200)
    assert v.apuestas_minimas == 48             # 2400 / 50
    assert v.apuestas_por_dia == 6              # 48 en 8 días (29/12 a 5/01)
    assert "límite de 50 € por apuesta" in texto(v)
    assert "selecciones distintas" in texto(v)
    assert "estrategia distinta" in texto(v) and "5 veces" in texto(v)


def test_sin_limite_por_apuesta():
    v = dep(100, importe=100, rollover=6, rollover_base="bono", sin_limite_apuesta=True)
    assert v.total_rollover == Decimal("600")
    assert v.apuestas_minimas is None
    assert "sin límite por apuesta" in texto(v)
    assert "selecciones distintas" not in texto(v)


def test_limite_desconocido_y_datos_no_comprobados():
    v = dep(100, rollover=3, rollover_base="bono")
    assert v.total_rollover is None
    assert "falta el dato de la apuesta máxima" in texto(v).lower()
    assert "fecha límite" in texto(v) and "conversión máxima" in texto(v)


def test_si_permite_repetir_no_avisa():
    v = core.veredicto_ficha(core.construir_ficha(betinia(permite_repetir=True)), HOY)
    assert "selecciones distintas" not in texto(v)


def test_duplicadas_orden_y_descartadas():
    pendiente = dato("otro")
    vale = dato(importe=50)
    repetida = dato(importe="50.0")
    otra_direccion = dato(importe=50, recibido_en="dos@example.com")
    mala = dato(importe=2)
    r = core.evaluar_fichas(
        [core.construir_ficha(d) for d in (pendiente, vale, repetida, otra_direccion, mala, mala)],
        HOY,
    )
    assert [v.estado for v in r.visibles] == ["vale", "vale", "pendiente"]
    assert r.descartadas == 1
