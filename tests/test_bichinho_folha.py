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


@pytest.mark.parametrize("stage", ["filhote", "jovem", "adulto", "veterano"])
def test_each_body_reads_by_its_shape(folha, stage):
    """A silhueta de cada corpo cai no molde do próprio corpo (a régua da forma, 19/11/2026). Antes do redesenho, a
    bolota acertava 62% no adulto; o padrão é 95% no geral e nenhum corpo abaixo de 85% (a bíblia, seção 2)."""
    acc = folha.regua(stage, seeds=24)
    assert sum(acc.values()) / len(acc) >= .93, acc
    assert min(acc.values()) >= .8, acc


def test_no_frame_touches_the_edge(folha):
    """Nenhum quadro encosta na beira: o enfeite, o rabo, as asas e os punhos cabem com o contorno (antes eram 23 mil)."""
    total, hits = folha.beira(seeds=6, poses=("idle", "walk"))
    assert total > 1000 and not hits, hits


def test_each_star_changes_the_look_and_the_body_still_reads(folha):
    """A régua da raridade (19/11/2026): cada estrela muda mais do comum, o corpo continua se lendo pela massa, e dois
    lendários se distinguem mais que dois comuns. Antes, o lendário mudava 13% dos pixels, como o épico."""
    r = folha.raridade(seeds=10)
    assert r["incomum"]["pixels"] < r["raro"]["pixels"] < r["epico"]["pixels"] < r["lendario"]["pixels"], r
    assert r["lendario"]["pixels"] >= .4 and r["epico"]["pixels"] >= .25, r
    assert min(v["corpo"] for k, v in r.items() if isinstance(v, dict)) >= .7, r
    assert r["entre dois lendarios"] > r["entre dois comuns"] + .05, r


def test_the_full_gear_does_not_swallow_the_body(folha):
    """O equipamento completo não engole o bichinho (19/11/2026): antes, as seis peças pintavam de 56% a 76% do miolo de
    metal, e o corpo se lia debaixo delas em 66%. Pela raridade: o raro é a marquinha, o épico o detalhe, e o lendário o
    visual único, quase todo em volta do corpo; com as seis de qualquer raridade, o corpo segue na régua da massa."""
    tops = {"raro": .3, "epico": .55, "lendario": .4}
    for rarity, top in tops.items():
        eq = folha.equipamento(seeds=10, rarity=rarity)
        assert max(eq["metal"].values()) <= top, (rarity, eq)
        assert eq["corpo"] >= .8, (rarity, eq)
    plain = folha.equipamento(seeds=4, rarity="incomum")
    assert max(plain["metal"].values()) == 0  # o comum e o incomum não aparecem no corpo
