"""As ferramentas do agente de design do bichinho (scripts/bichinho_alavancas.py e scripts/bichinho_muro.py): a busca do
que já existe tem de achar as alavancas de verdade, e a régua do muro tem de achar o primeiro nível que não passa."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_lever_search_finds_constants_with_their_comment_without_accents(monkeypatch, capsys):
    alav = load("bichinho_alavancas")
    defense = alav.scan(alav.ROOT / "cardline" / "petdefense.py")
    growth = next(c for c in defense["consts"] if c["name"] == "GROWTH")
    assert growth["value"] == "1.075" and "vida dos monstrinhos" in growth["note"]  # o comentário do fim da linha
    monkeypatch.setattr(sys, "argv", ["bichinho_alavancas.py", "--busca", "guarana"])  # sem acento acha "Guaraná"
    alav.main()
    out = capsys.readouterr().out
    assert "BOOST_DAY" in out and "cardline/pet.py:" in out
    monkeypatch.setattr(sys, "argv", ["bichinho_alavancas.py"])  # o resumo conta todos os módulos do jogo
    alav.main()
    assert "petdefense" in capsys.readouterr().out


def test_the_wall_is_the_first_level_that_does_not_pass_and_the_variants_change_the_pet(monkeypatch):
    muro = load("bichinho_muro")
    # a defesa de mentira: passa enquanto o golpe aguenta o nível (o muro de verdade sobe com a força)
    monkeypatch.setattr(muro.petdefense, "simulate", lambda place, level, fighters: {"passed": level < fighters[0]["dmg"]})
    assert muro.wall("pico", {"dmg": 1}) == 1
    assert muro.wall("pico", {"dmg": 777}) == 777
    assert muro.wall("pico", {"dmg": 10 ** 9}) == muro.TOP + 1  # forte demais: "mais que o teto"
    state = {"stats": {"forca": 100.0, "vida": 50.0}, "talents": ["alvo"], "paths": {"10": "x"}}
    st, items, essence = muro.variant("sem_talentos", state, ["item"])
    assert st["talents"] == [] and st["paths"] == {} and items == ["item"] and essence
    assert state["talents"] == ["alvo"]  # a variante não mexe no bichinho de verdade
    assert muro.variant("sem_itens", state, ["item"])[1] == []
    assert muro.variant("sem_essencia", state, [])[2] is False
    assert muro.variant("forcas:1.1", state, [])[0]["stats"]["forca"] == pytest.approx(110)
    assert muro.variant("forca:vida:2", state, [])[0]["stats"] == {"forca": 100.0, "vida": 100.0}
    with pytest.raises(SystemExit):
        muro.variant("voar", state, [])
