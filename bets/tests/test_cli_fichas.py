"""Spec 007 T5: comando `fichas` (RF-1, RF-15, RF-20, RF-21)."""

import json

from betting.cli import main

FICHAS = {
    "version": 1,
    "fichas": [
        {"casa": "Pendiente", "tipo": "otro", "recibido_en": "uno@example.com"},
        {"casa": "Buena", "tipo": "freebet", "recibido_en": "uno@example.com",
         "importe": 50, "fecha_limite": "2026-12-31", "restricciones": "solo fútbol"},
        {"casa": "Mala", "tipo": "torneo", "recibido_en": "dos@example.com"},
        {"casa": "Depo", "tipo": "deposito", "recibido_en": "dos@example.com",
         "importe": 200, "porcentaje": 100, "rollover": 6,
         "rollover_base": "deposito_y_bono", "apuesta_maxima_rollover": 50,
         "fecha_limite": "2027-01-05"},
    ],
}


def _archivo(tmp_path, datos=FICHAS):
    ruta = tmp_path / "fichas.json"
    ruta.write_text(json.dumps(datos), encoding="utf-8")
    return str(ruta)


def test_tabla_sin_detallar_las_descartadas(tmp_path, capsys):
    assert main(["fichas", _archivo(tmp_path), "--hoy", "2026-12-29"]) == 0
    salida = capsys.readouterr().out
    assert salida.index("Buena") < salida.index("Pendiente")
    assert "uno@example.com" in salida and "solo fútbol" in salida
    assert "2400.00 €" in salida and "48 apuestas" in salida and "6 por día" in salida
    assert "Mala" not in salida
    assert "Descartadas: 1" in salida


def test_hoy_cambia_la_caducidad(tmp_path, capsys):
    assert main(["fichas", _archivo(tmp_path), "--hoy", "2027-01-02"]) == 0
    salida = capsys.readouterr().out
    assert "Buena" not in salida
    assert "Descartadas: 2" in salida


def test_sin_hoy_usa_la_fecha_del_equipo(tmp_path, capsys):
    datos = {"fichas": [{"casa": "Vieja", "tipo": "freebet", "recibido_en": "a@example.com",
                         "importe": 50, "fecha_limite": "2000-01-01"}]}
    assert main(["fichas", _archivo(tmp_path, datos)]) == 0
    assert "Descartadas: 1" in capsys.readouterr().out


def test_json(tmp_path, capsys):
    assert main(["fichas", _archivo(tmp_path), "--hoy", "2026-12-29", "--json"]) == 0
    salida = json.loads(capsys.readouterr().out)
    assert salida["descartadas"] == 1
    assert [f["casa"] for f in salida["fichas"]] == ["Buena", "Depo", "Pendiente"]
    depo = salida["fichas"][1]
    assert depo["veredicto"] == "vale"
    assert depo["total_rollover"] == "2400.00"
    assert depo["apuestas_minimas"] == 48
    assert depo["importe"] == "200.00"


def test_nada_que_mostrar(tmp_path, capsys):
    assert main(["fichas", _archivo(tmp_path, {"fichas": []})]) == 0
    salida = capsys.readouterr().out
    assert "No hay ninguna promoción" in salida and "Descartadas: 0" in salida


def test_entradas_no_validas(tmp_path, capsys):
    assert main(["fichas", str(tmp_path / "no.json")]) == 1
    mala = {"fichas": [{"casa": "A", "tipo": "raro", "recibido_en": "a@example.com"}]}
    assert main(["fichas", _archivo(tmp_path, mala)]) == 1
    assert main(["fichas", _archivo(tmp_path), "--hoy", "ayer"]) == 1
    assert "Error" in capsys.readouterr().err


def test_principales_antes_y_marcadas(tmp_path, capsys):
    base = {"casa": "A", "tipo": "freebet", "recibido_en": "a@example.com"}
    datos = {"fichas": [
        {**base, "importe": 20, "titulo": "Club", "principal": False},
        {**base, "importe": 5, "titulo": "La Liga"},
    ]}
    assert main(["fichas", _archivo(tmp_path, datos)]) == 0
    salida = capsys.readouterr().out
    assert salida.index("A · La Liga") < salida.index("A · Club · (secundaria)")
