"""O Nascimento (`petbirth`): os Dons e os Defeitos, a terra natal, os tempos e a Vocação, travados no ovo, com os escondidos
descobertos jogando. Nada disso muda a luta."""

import json
import statistics

import pytest
from fastapi.testclient import TestClient

from cardline import auth, db, pet, petbirth, petidentity
from cardline.config import Settings
from cardline.server import create_app

pytestmark = pytest.mark.contas

T0 = 1_800_000_000.0


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-12-19"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-12-19"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    return Settings(root=tmp_path, admin_email="dono@teste.dev")


def born(seed: int, rarity: str = "comum", element: str = "mare", **extra) -> dict:
    st = {"rarity": rarity, "shiny": False, "quirks": {}, "born": T0, "level": 1, "wins": 0, "losses": 0} | extra
    petidentity.ensure(st, seed)
    petbirth.ensure(st, seed, element, pet.aptitude(seed, rarity), st["identity"]["base"])
    return st


def test_the_egg_brings_gifts_and_flaws_by_rarity_and_never_two_that_cancel():
    for rarity in pet.MON_RARITIES:
        rolls = [petbirth.roll(s, rarity, "rocha") for s in range(1, 400)]
        assert all(1 <= len(r["gifts"]) <= 3 and len(r["flaws"]) <= 2 for r in rolls)
        for r in rolls:
            have = set(r["gifts"]) | set(r["flaws"])
            assert not any(len(ex & have) > 1 for ex in petbirth.EXCLUDES)
            assert r["likes"] != r["hates"] and r["home"] in petbirth.HOMELANDS
    gifts = {r: statistics.fmean(len(petbirth.roll(s, r, "rocha")["gifts"]) for s in range(1, 400)) for r in ("comum", "lendario")}
    flaws = {r: statistics.fmean(len(petbirth.roll(s, r, "rocha")["flaws"]) for s in range(1, 400)) for r in ("comum", "lendario")}
    assert gifts["lendario"] > gifts["comum"] and flaws["lendario"] < flaws["comum"]
    # o elemento puxa os Dons dele: a rocha traz mais Muralha nata que a maré
    wall = {el: sum("muralha_nata" in petbirth.roll(s, "comum", el)["gifts"] for s in range(1, 1500)) for el in ("rocha", "mare")}
    assert wall["rocha"] > wall["mare"] * 1.3
    assert petbirth.roll(7, "raro", "mare") == petbirth.roll(7, "raro", "mare")  # da semente: sempre o mesmo


def test_the_vocation_spreads_the_stars_and_rarity_only_weighs_on_the_collection():
    stars = [born(s)["birth"]["vocation"] for s in range(1, 1500)]
    for context in ("arena", "defesa", "chefoes", "expedicao", "companhia"):
        seen = {v[context] for v in stars}
        assert seen == {0, 1, 2, 3, 4, 5}, context
    legend = [born(s, "lendario")["birth"]["vocation"] for s in range(1, 300)]
    common = stars[:299]
    assert statistics.fmean(v["colecao"] for v in legend) > statistics.fmean(v["colecao"] for v in common) + 2
    # nos contextos de jogo, a raridade não decide (a Vocação é o jeito; a força da raridade já está nas forças)
    assert abs(statistics.fmean(v["arena"] for v in legend) - statistics.fmean(v["arena"] for v in common)) < .8


def test_hidden_gifts_show_up_when_their_context_happens_and_the_birth_never_changes():
    seed = next(s for s in range(1, 3000) if any(petbirth.GIFTS[g][2] == "arena" for g in petbirth.roll(s, "comum", "mare")["gifts"][1:]))
    st = born(seed)
    birth = json.loads(json.dumps(st["birth"]))
    arena = [g for g in st["birth"]["gifts"][1:] if petbirth.GIFTS[g][2] == "arena"]
    assert all(g not in st["birth"]["found"] for g in arena)
    view = petbirth.view(st, pet.PLACES, pet.WEATHERS)
    assert view["gifts"][0]["hidden"] is False and all("label" not in g for g in view["gifts"] if g["hidden"])
    st["wins"] = 1  # a primeira luta na arena
    assert set(arena) <= set(petbirth.discover(st, T0 + 60))
    assert all(st["birth"]["found"][g] == round(T0 + 60) for g in arena)
    assert petbirth.discover(st, T0 + 120) == []  # cada um aparece uma vez
    # o que nasceu não muda: ler de novo não sorteia outra vez
    petbirth.ensure(st, seed, "brasa", pet.aptitude(seed, "comum"), st["identity"]["base"])
    assert {k: v for k, v in st["birth"].items() if k != "found"} == {k: v for k, v in birth.items() if k != "found"}


def test_the_sheet_shows_what_he_was_born_for(settings):
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    pet.hatch(con, boss.id, None, "Gota", now=T0)
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        first = client.get("/api/pet").json()["pet"]["birth"]
        again = client.get("/api/pet").json()["pet"]["birth"]
    assert first["born_for"] and [v["key"] for v in first["vocation"]] == list(petbirth.CONTEXTS)
    assert all(0 <= v["stars"] <= 5 for v in first["vocation"])
    assert first == again
