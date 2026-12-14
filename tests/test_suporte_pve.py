"""O suporte luta nas levas e nos chefões com a mesma ficha que chega à sala ao vivo."""

import pytest

from cardline import pet, petdefense, petlive, petreunion, petsupport


NOW = 1800000000
FULL = {spec[0]: 5 for spec in petsupport.TALENTS.values()}


def combatant(boss=False):
    row = {"id": 1, "user_id": 1, "name": "A", "element": "mare", "seed": 1}
    state = pet._fresh(dict.fromkeys(pet.STATS, 100), NOW, 1)
    state.update(food=90.0, energy=100.0, joy=90.0, spoil=80.0, respect=80.0, place="bosque")
    if boss:
        return petreunion.brawler(row, state, [], NOW, "bosque") | {"awake": True}
    return petdefense.fighter(row, state, None, NOW, True, "bosque")


def test_support_costs_a_solo_boss_and_heals_other_fighters():
    f = combatant(boss=True)
    spec = petdefense.BOSSES["pedreira"]
    bosses = [dict(k=0, place="pedreira", key=spec["key"], element="rocha", role="escudo", hp=petreunion.HP, alive=True)]
    event = petreunion.solo_event("pedreira", {}, 1, False)

    def run(team):
        n = len(team)
        return petreunion.fight(team, [0] * n, [False] * n, bosses, "bancada", length=59, record=True, event=event)

    solo, original = run([f | FULL]), run([f])
    assert sum(solo["pets"][0]["dealt"]) < sum(original["pets"][0]["dealt"])
    assert solo["pets"][0]["support"] == 0
    pair = run([f | FULL, f | dict(pet=2, user=2)])
    assert pair["pets"][0]["support"] > 0
    assert {e[3] for e in pair["replay"]["support"]} >= {"heal", "cover", "opening"}
    assert all(e[1] != e[2] for e in pair["replay"]["support"])


def test_cover_can_keep_the_party_standing_at_the_wall():
    f = combatant()
    partner = f | dict(pet=2, user=2, owner=False, hp=.5 * f["hp"], taunt=.5)
    without = petdefense.simulate("bosque", 30, [f, partner], seed="bancada")
    with_aid = petdefense.simulate("bosque", 30, [f | FULL, partner], seed="bancada", record=True)
    assert without["lives"] == 0 and not without["passed"]
    assert with_aid["passed"] and with_aid["lives"] > 0
    assert with_aid["post_stats"][0]["apoio"] > 0
    assert with_aid["support"] and all(e[1] != e[2] for e in with_aid["support"])
    silent = petdefense.simulate("bosque", 30, [f | FULL, partner], seed="bancada")
    assert (silent["passed"], silent["post_stats"]) == (with_aid["passed"], with_aid["post_stats"])


def test_call_advances_an_ally_once_per_fall_in_a_live_boss():
    f = combatant(boss=True)
    friend = f | dict(pet=2, user=2, hp_max=f["hp_max"] * .1, taunt=.9)
    support = f | dict(aid_call=1, hp_max=f["hp_max"] * 8, rate=3, reach=100, every=2)
    spec = petdefense.BOSSES["vulcao"]
    bosses = [dict(k=0, place="vulcao", key=spec["key"], element=spec.get("element"), role="golpe", hp=petreunion.HP, alive=True)]
    event = petreunion.solo_event("vulcao", {}, 1, False)
    rep = petreunion.fight([support, friend], [0, 0], [False, False], bosses, "resgate", event=event, record=True)["replay"]
    downs = [t for t, i in rep["downs"] if i == 1]
    ups = [t for t, i in rep["ups"] if i == 1]
    calls = [t for t, i, j, kind, *_ in rep["support"] if i == 0 and j == 1 and kind == "call"]
    assert len(ups) >= 2
    for down, up in zip(downs, ups):
        [call] = [t for t in calls if down <= t < up]
        assert up == pytest.approx(call + .7 * (down + petreunion.DOWN - call), abs=petreunion.DT)


@pytest.mark.parametrize("event", [{}, {"queen": True}, {"ref": {"rounds": 5, "dps": 1.0}}])
def test_support_credit_redistributes_existing_boss_points(event):
    room = {"pets": [{"user": 1}, {"user": 2}], "event": event, "crowd": 2, "hp_max": 100}
    stats = {"net": [1.0], "pets": [{"dealt": [500.]}, {"dealt": [0.]}]}
    previous = petlive.free_points(room, stats, 60.)
    stats["pets"][1]["support"] = 300.
    supported = petlive.free_points(room, stats, 60.)
    assert supported[1] < previous[1] and supported[2] > previous[2]
    assert sum(supported.values()) == pytest.approx(sum(previous.values()))


def test_mantle_stops_the_dragons_fire_only_during_its_window(monkeypatch):
    # o fôlego acaba pela resposta (três sopros em quem provoca, 12/12/2026); aqui se mede só o manto, com o fôlego inteiro
    monkeypatch.setitem(petdefense.MOMENTS["dragao"], "end", {})
    f = combatant(boss=True)
    spec = petdefense.BOSSES["vulcao"]
    bosses = [dict(k=0, place="vulcao", key=spec["key"], element=spec["element"], role="golpe", hp=petreunion.HP, alive=True)]
    support = f | dict(aid_shield=5, aid_mantle=True, aid_range=300, element="brasa", rate=5, reach=100, every=2)
    team = [support | dict(hp_max=f["hp_max"] * 10), f | dict(pet=2, user=2, hp_max=f["hp_max"] * 10, taunt=.5)]
    event = petreunion.solo_event("vulcao", {}, 1, False)
    rep = petreunion.fight(team, [0, 0], [False, False], bosses, "manto", length=95, record=True, event=event)["replay"]
    mantles = [(t, t + duration) for t, _, j, kind, _, duration in rep["support"] if j == 1 and kind == "mantle"]
    flames = [(t, amount) for t, _, kind, targets in rep["hits"] if kind == "sopro" for j, amount in targets if j == 1]
    assert any(amount == 0 and any(a <= t < b for a, b in mantles) for t, amount in flames)
    assert any(amount > 0 and not any(a <= t < b for a, b in mantles) for t, amount in flames)
