"""La ayuda de la CLI se puede mostrar en todas las órdenes."""

import pytest

from betting.cli import main


@pytest.mark.parametrize(
    "orden",
    [[], ["compare"], ["surebet"], ["freebet"], ["bonus"], ["multibonus"],
     ["fichas"], ["estrategia"], ["plan"]],
)
def test_ayuda_sin_errores(orden: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as salida:
        main([*orden, "--help"])

    assert salida.value.code == 0
    assert "usage:" in capsys.readouterr().out
