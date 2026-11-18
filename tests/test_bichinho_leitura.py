"""A leitura do bichinho na cena (scripts/bichinho_leitura.py): a parte que não precisa do navegador (os sprites que
ele mede e o relatório com a folha) não pode quebrar quando o petart.py muda."""

from __future__ import annotations

import base64
import importlib.util
import io
from pathlib import Path

import pytest
from PIL import Image

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "bichinho_leitura.py"


@pytest.fixture(scope="module")
def leitura():
    spec = importlib.util.spec_from_file_location("bichinho_leitura", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def png(w: int, h: int, color: str) -> str:
    buf = io.BytesIO()
    Image.new("RGB", (w, h), color).save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def test_one_sprite_per_element_and_the_two_element_one(leitura):
    sp = leitura.sprites("adulto", 42, "bipede")
    assert list(sp) == [*leitura.ELEMENTS, "raio+sombra"]
    for s in sp.values():
        frame = s["frames"]["idle"][0]
        assert len(frame) == 24 and all(len(row) == 24 for row in frame)
        assert s["palette"][1].startswith("#")  # o contorno do lado da luz


def test_the_report_prints_each_place_and_draws_the_sheets(leitura, tmp_path, capsys):
    names = ["brasa", "rocha"]
    rows = [{"scene": sc, "sprite": n, "fx": fx, "y": y, "edge_med": 40.0, "fused": .2 if n == "rocha" else 0,
             "fused_side": .1 if n == "rocha" else 0, "hidden": .3 if fx == .2 else 0, "noise": 5.0}
            for sc in ("rancho", "abismo") for n in names for fx, y in leitura.SPOTS]
    crops = {f"{sc}|{n}": png(44, 36, "#335") for sc in ("rancho", "abismo") for n in names}
    crops |= {f"{sc}|cena": png(162, 108, "#553") for sc in ("rancho", "abismo")}
    leitura.report({"W": 162, "out": rows, "crops": crops}, ["rancho", "abismo"], names, tmp_path, "dia", 2)
    out = capsys.readouterr().out
    assert "abismo" in out and "rocha  10%" in out  # o pior de cada lugar, sem a borda do pé
    assert "pior lugar  10%" in out and "25%*" in out  # um quarto dos pontos com mais de um quarto dele coberto
    sheet = Image.open(tmp_path / "leitura-dia.png")
    assert sheet.size == (92 + 44 * 2 * 2, 16 + 36 * 2 * 2)
    assert Image.open(tmp_path / "leitura-cenas-dia.png").size == (2 * (324 + 4), 216 + 4)
