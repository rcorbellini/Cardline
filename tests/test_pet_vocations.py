"""As vocações do jeito (20/12/2026): o Caseiro rende mais no rancho e sai menos, o Xereta mexe mais no mapa, e o tempo que
ele adora ou detesta, de nascença, pesa no humor, no descanso e no que ele decide sozinho. Nada disso mexe no dano."""

import pytest

from cardline import pet, petbirth, petintent, petlean, petranch
from tests.test_pet import DAY, HOUR, T0, patch_state, people, row_of, settings, state_of  # noqa: F401  (os fixtures vêm de lá)

pytestmark = pytest.mark.contas


def with_traits(*traits, likes="sol", hates="neve") -> dict:
    return {"birth": {"traits": list(traits), "likes": likes, "hates": hates}}


def test_the_homebody_works_more_at_the_ranch_and_less_away():
    assert "caseiro" in petbirth.TRAITS and any({"caseiro", "inquieto"} == ex for ex in petbirth.EXCLUDES)
    leans = petbirth.TRAITS["caseiro"][2]
    assert any(v > 0 for v, _ in leans.values()) and any(v < 0 for v, _ in leans.values())  # um lado bom e um ruim
    base = petranch.job_rate("folha", "comum", None)
    assert petranch.job_rate("folha", "comum", None, with_traits("caseiro")) == pytest.approx(base * petlean.RANCH["caseiro"])
    assert petranch.job_rate("folha", "comum", None, with_traits("inquieto")) < base
    st = with_traits("caseiro")
    assert petlean.trip(st)["hours"] < 1 and petlean.defense(st)["roam"] > 1


def test_the_nosy_one_moves_the_map_more_often(monkeypatch):
    assert petlean.roams(with_traits("xereta")) == petlean.MAP["xereta"] and petlean.roams(with_traits()) == 1.0
    seen = {"plain": 0, "nosy": 0}
    for key, traits in (("plain", ()), ("nosy", ("xereta",))):
        st = {"food": 50.0, "energy": 50.0, "joy": 50.0, **with_traits(*traits)}
        monkeypatch.setattr(petintent, "_team_states", lambda *a, st=st: {1: ({"id": 1, "seed": 1, "name": "A"}, st)})
        monkeypatch.setattr(pet, "habits", lambda row, state, now: {"acts": {}, "traits": {}})
        for since in range(600):
            seen[key] += petintent._pick(None, 7, float(since), [], 60.0, T0) is not None
    assert 150 < seen["plain"] < 250 and seen["nosy"] > seen["plain"] * 1.3  # ~1 de cada 3, e até metade com o Xereta


def test_the_weather_he_was_born_to_love_or_hate_weighs_on_his_mood():
    st = with_traits(likes="chuva", hates="sol")
    assert pet.weather_feel(st, "raio", "chuva") == 1  # o Raio não liga para a chuva, e ele adora
    assert pet.weather_feel(st, "brasa", "chuva") == 0  # a Brasa não gosta de chuva, e ele adora: fica no meio
    assert pet.weather_feel(st, "folha", "sol") == 0  # a Folha gosta de sol, ele detesta
    assert pet.weather_feel(st, "rocha", "sol") == -1
    assert pet.weather_feel(st, "folha", "chuva") == 1  # nunca passa de um


def test_he_goes_home_alone_when_the_weather_he_hates_comes(settings, people, monkeypatch):
    monkeypatch.setattr(petlean, "is_night", lambda ts: False)  # o teste é de antes do dia e da noite: tudo de dia
    monkeypatch.setattr(petlean, "night_roam", lambda st, ts: 0.0)  # sem passear à toa: o que se mede é a volta pelo tempo
    con, boss, friend, third = people
    mine = pet.hatch(con, boss.id, None, "Bolota", now=T0)
    st = state_of(con, mine)
    monkeypatch.setattr(pet, "weather", lambda place, ts: "chuva")
    st.update(place="pantano", xp=10 ** 6, joy=90.0, food=90.0, energy=90.0, sleep_until=0, will_at=T0)
    st["birth"] = {**(st.get("birth") or {}), "likes": "sol", "hates": "chuva"}
    with con:
        pet.autonomy(con, row_of(con, mine), st, T0 + 24 * HOUR)
    assert st["place"] == "rancho"
    text = con.execute("SELECT text FROM pet_events WHERE pet_id = ? AND kind = 'will' ORDER BY id DESC", (mine,)).fetchone()[0]
    assert "detesta chuva" in text


def test_each_loved_weather_has_a_name():
    assert set(petbirth.WEATHER_NAMES) == set(petbirth.WEATHERS) and petbirth.WEATHER_NAMES["calor"] == "Calorento"
    st = {"birth": {"traits": [], "found": {}, "likes": "calor", "hates": "neve", "home": "praia",
                    "vocation": {c: 2 for c in petbirth.CONTEXTS}}}
    view = petbirth.view(st, {"praia": {"label": "Praia"}}, {"calor": "Calor", "neve": "Neve"})
    assert view["likes"]["name"] == "Calorento"


def test_the_picker_finds_more_and_fights_much_worse():
    leans = petbirth.TRAITS["catador"][2]
    assert leans["expedicao"][0] > 0 and all(leans[c][0] < 0 for c in ("arena", "defesa", "chefoes"))
    st = with_traits("catador")
    assert petlean.loot(st) > 1 and petlean.trip(st)["luck"] > 1
    assert petlean.defense(st)["roam"] > 1.5 and petlean.boss(st)["escape"] < 1
    k = petlean.knobs(st)
    assert "no_revenge" in k["rules"] and k["pain"] > 1 and any(to == "hesita" and p >= .5 for _, _, to, p in k["nudge"])


def test_late_traits_keep_the_old_eggs():
    eggs = [petbirth.roll(s, "comum", "brasa")["traits"] for s in range(2000)]
    late = sum("catador" in t for t in eggs) / len(eggs)
    assert .02 < late < .1  # raro
    plain = {k: v for k, v in petbirth.LATE.items()}
    petbirth.LATE.update({k: 0.0 for k in plain})  # sem o sorteio à parte: o ovo de antes
    try:
        before = [petbirth.roll(s, "comum", "brasa")["traits"] for s in range(2000)]
    finally:
        petbirth.LATE.update(plain)
    changed = [a for a, b in zip(eggs, before) if a != b]
    assert all(a[:-1] == b[:-1] and a[-1] in petbirth.LATE for a, b in zip(eggs, before) if a != b) and changed
