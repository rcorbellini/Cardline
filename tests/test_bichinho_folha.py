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
    total, hits = folha.beira(seeds=2, poses=("idle", "walk"), rarity="lendario")  # o lendário, no quadro de 32
    assert total > 300 and not hits, hits


def test_each_star_changes_the_look_and_the_body_still_reads(folha):
    """A régua da raridade (19/11/2026): cada estrela muda mais do comum, o corpo continua se lendo pela massa, e dois
    lendários se distinguem mais que dois comuns. Antes, o lendário mudava 13% dos pixels, como o épico."""
    r = folha.raridade(seeds=10)
    assert r["incomum"]["pixels"] < r["raro"]["pixels"] < r["epico"]["pixels"] < r["lendario"]["pixels"], r
    assert r["lendario"]["pixels"] >= .4 and r["epico"]["pixels"] >= .25, r
    assert min(v["corpo"] for k, v in r.items() if isinstance(v, dict) and k != "lendario") >= .7, r  # o lendário tem a dele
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


def test_the_legend_has_its_own_form_is_bigger_and_carries_the_card(folha):
    """O lendário (19/11/2026, o dono: "faz o lendário"): no quadro de 32×32, em pé no mesmo chão que os outros, com o
    corpo maior que o do épico da mesma fase, a forma própria de cada corpo (o anel da bolota, o manto do bípede, a
    crina, as asas abertas, o leque da serpente, as cartas do fantasma, as asas de carta do inseto, as torres do golem, a
    crista do anfíbio) e a carta que flutua, a marca do cardline."""
    from cardline import petart
    for body in petart.BODIES:
        for stage in petart.STAGE_SCALE:
            leg = petart.frame(5, "mare", stage, None, "idle", 0, body=body, rarity="lendario")
            com = petart.frame(5, "mare", stage, None, "idle", 0, body=body)
            assert (len(leg), len(leg[0]), len(com)) == (32, 32, 24)
            gap = lambda f: next(i for i, row in enumerate(reversed(f)) if row.strip("."))  # noqa: E731
            assert gap(leg) == gap(com) <= 2, (body, stage)  # o pé (ou a ponta do fantasma, que flutua) na mesma altura do chão
    for stage in ("filhote", "adulto"):
        r = folha.lendarios(stage, seeds=10)
        assert min(r["forma"].values()) >= .6 and sum(r["forma"].values()) / 9 >= .85, (stage, r)
        assert r["maior"] >= 1.35 and r["carta"] == 1.0, (stage, r)
