"""O Nascimento (`petbirth`): os traços de dois lados (nunca bônus), a terra natal, os tempos e onde o jeito rende, travados
no ovo, com os escondidos descobertos jogando. Nada disso muda a luta."""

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


def test_every_trait_helps_somewhere_and_costs_somewhere_and_none_is_a_bonus():
    for key, (label, text, leans, _) in petbirth.TRAITS.items():
        assert {sign for sign, _ in leans.values()} == {1, -1}, key  # o dono: nada de "+25% nos chefões"
        assert set(leans) <= set(petbirth.CONTEXTS) - {"colecao"} and all(why for _, why in leans.values())


def test_the_egg_brings_more_traits_by_rarity_and_never_two_opposites():
    for rarity in pet.MON_RARITIES:
        rolls = [petbirth.roll(s, rarity, "rocha") for s in range(1, 400)]
        assert all(2 <= len(r["traits"]) <= 4 for r in rolls)
        for r in rolls:
            assert not any(len(ex & set(r["traits"])) > 1 for ex in petbirth.EXCLUDES)
            assert r["likes"] != r["hates"] and r["home"] in petbirth.HOMELANDS
    count = {r: statistics.fmean(len(petbirth.roll(s, r, "rocha")["traits"]) for s in range(1, 400)) for r in ("comum", "lendario")}
    assert count["lendario"] > count["comum"]
    # o elemento puxa os traços dele: a rocha traz mais Teimoso que a maré
    stubborn = {el: sum("teimoso" in petbirth.roll(s, "comum", el)["traits"] for s in range(1, 1500)) for el in ("rocha", "mare")}
    assert stubborn["rocha"] > stubborn["mare"] * 1.3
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


def test_hidden_traits_show_up_when_he_lives_a_context_they_weigh_on_and_the_birth_never_changes():
    def arena_only(t):
        return "arena" in petbirth.TRAITS[t][2]
    seed = next(s for s in range(1, 3000) if any(arena_only(t) for t in petbirth.roll(s, "comum", "mare")["traits"][1:]))
    st = born(seed)
    birth = json.loads(json.dumps(st["birth"]))
    hidden = [t for t in st["birth"]["traits"][1:] if t not in st["birth"]["found"]]
    view = petbirth.view(st, pet.PLACES, pet.WEATHERS)
    assert view["traits"][0]["hidden"] is False and view["traits"][0]["leans"]
    assert all("label" not in t and t["reveal"] for t in view["traits"] if t["hidden"])
    st["wins"] = 1  # a primeira luta na arena
    new = petbirth.discover(st, T0 + 60)
    assert {t for t in hidden if arena_only(t)} <= set(new) and all(arena_only(t) for t in new)
    assert petbirth.discover(st, T0 + 120) == []  # cada um aparece uma vez
    # o porquê das estrelas só fala dos traços à vista
    shown = {petbirth.TRAITS[t][0] for t in st["birth"]["found"]}
    assert all(w["trait"] in shown for v in petbirth.view(st, pet.PLACES, pet.WEATHERS)["vocation"] for w in v["why"])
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
    assert first["best_at"] and [v["key"] for v in first["vocation"]] == list(petbirth.CONTEXTS)
    assert all(0 <= v["stars"] <= 5 for v in first["vocation"])
    assert first == again


def test_where_he_does_well_today_follows_his_life_and_says_why():
    from cardline import petmoments
    seed = 21
    st = born(seed)
    st["birth"]["found"] = {t: T0 for t in st["birth"]["traits"]}  # todos à vista, para os nomes no porquê
    apt = pet.aptitude(seed, "comum")
    first = petbirth.today(st, seed, apt)
    assert all(first[c]["stars"] == first[c]["born"] and first[c]["change"] == 0 for c in first)  # no ovo, igual ao nascimento
    assert any(w["from"] == "talento" for w in first["arena"]["why"])
    # a vida muda a nota: o Juramento Andarilho e a Marca Explorador puxam a expedição e tiram da defesa
    petmoments.book(st)["marks"]["explorador"] = {"at": T0, "from": "padrão"}
    petmoments.swear(st, "andarilho", "adulto", T0)
    later = petbirth.today(st, seed, apt)
    assert later["expedicao"]["value"] == pytest.approx(first["expedicao"]["value"] + .2)
    assert later["defesa"]["value"] == pytest.approx(first["defesa"]["value"] - .2)
    assert {w["from"] for w in later["expedicao"]["why"]} >= {"marca", "juramento"}
    # a Marca que sarou deixa de pesar
    st["moments"]["marks"]["explorador"]["healed"] = T0
    assert petbirth.today(st, seed, apt)["expedicao"]["value"] == pytest.approx(first["expedicao"]["value"] + .1)


def test_every_mark_and_oath_helps_somewhere_and_costs_somewhere():
    from cardline import petmoments
    assert set(petbirth.MARK_FIT) == set(petmoments.MARKS) and set(petbirth.OATH_FIT) == set(petmoments.OATHS)
    for fit in list(petbirth.MARK_FIT.values()) + list(petbirth.OATH_FIT.values()):
        signs = {s for s, _ in fit.values()}
        assert signs == {1, -1}
