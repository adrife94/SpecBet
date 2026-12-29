"""Spec 007 T1: carga del archivo de fichas (RF-14)."""

from decimal import Decimal

import pytest

from betting.storage import ErrorDatos, cargar_fichas


def _escribe(tmp_path, texto):
    ruta = tmp_path / "fichas.json"
    ruta.write_text(texto, encoding="utf-8")
    return ruta


def test_carga_con_decimales(tmp_path):
    ruta = _escribe(tmp_path, '{"fichas": [{"casa": "A", "tipo": "freebet", '
                              '"recibido_en": "a@example.com", "importe": 5.5}]}')
    assert cargar_fichas(ruta)[0]["importe"] == Decimal("5.5")


def test_sin_fichas(tmp_path):
    assert cargar_fichas(_escribe(tmp_path, '{"fichas": []}')) == []


def test_archivo_inexistente(tmp_path):
    with pytest.raises(ErrorDatos):
        cargar_fichas(tmp_path / "no.json")


@pytest.mark.parametrize("texto", [
    "{roto",
    "[]",
    '{"otra": []}',
    '{"fichas": {}}',
    '{"fichas": [1]}',
    '{"fichas": [{"tipo": "freebet", "recibido_en": "a@example.com"}]}',
    '{"fichas": [{"casa": "A", "recibido_en": "a@example.com"}]}',
    '{"fichas": [{"casa": "A", "tipo": "freebet"}]}',
    '{"fichas": [{"casa": " ", "tipo": "freebet", "recibido_en": "a@example.com"}]}',
])
def test_estructura_no_valida(tmp_path, texto):
    with pytest.raises(ErrorDatos):
        cargar_fichas(_escribe(tmp_path, texto))
