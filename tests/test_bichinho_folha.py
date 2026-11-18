"""A folha dos sprites (scripts/bichinho_folha.py): a ferramenta da conferência da arte não pode quebrar quando o
petart.py muda, e a conferência acha o que promete."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest
from PIL import Image

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "bichinho_folha.py"


@pytest.fixture(scope="module")
def folha():
    spec = importlib.util.spec_from_file_location("bichinho_folha", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("modo", ["corpos", "fases", "poses", "silhuetas", "sementes", "raridades"])
def test_every_mode_draws_a_sheet(folha, tmp_path, monkeypatch, capsys, modo):
    monkeypatch.setattr(sys, "argv", ["bichinho_folha.py", str(tmp_path), "--modo", modo, "--escala", "2"])
    folha.main()
    out = capsys.readouterr().out
    path = Path(out.splitlines()[0])
    assert path.exists() and Image.open(path).size[0] > 48
    assert "quadros; cores por quadro" in out


def test_the_check_finds_lonely_pixels_and_the_edge(folha):
    rows = ["." * 24 for _ in range(24)]
    rows[0] = "4" + "." * 23  # na borda e sozinho
    rows[10] = "." * 5 + "44" + "." * 17  # dois juntos: não é solto
    found = folha.check("teste", rows)
    assert any("1 pixel(s) solto(s)" in m for m in found)
    assert any("encosta na borda (alto, esquerda)" in m for m in found)
    assert folha.check("vazio", ["." * 24] * 24) == []
