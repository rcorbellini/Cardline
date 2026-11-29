"""As rodadas especiais mantêm os desafios determinísticos e dentro do tempo da defesa."""

from cardline import petdefense
from scripts.arena_balance import NOW, make


def test_specials_rotate_and_keep_the_boss():
    assert petdefense.special(99) is None
    assert petdefense.next_special(10)["level"] == 100
    assert petdefense.next_special(140)["level"] == 150
    assert petdefense.next_special(140, siege=True)["level"] == 140
    assert [petdefense.special(n)["key"] for n in range(100, 151, 10)] == [
        "horda", "rapidos", "regeneracao", "longa", "escudos", "horda"
    ]
    for place in petdefense.OF:
        for level in (100, 110, 120, 130, 140, 1000, 2000):
            monsters = petdefense.roster(place, level)
            assert monsters == petdefense.roster(place, level)
            assert sum(bool(m.get("boss")) for m in monsters) == 1
            assert all(m["t"] < petdefense.LEVEL_TIME for m in monsters)
            assert [m["t"] for m in monsters] == sorted(m["t"] for m in monsters)


def test_specials_change_the_intended_enemies(monkeypatch):
    special = petdefense.special
    for level in (100, 110, 120, 130, 140):
        changed = petdefense.roster("praca", level)
        with monkeypatch.context() as m:
            m.setattr(petdefense, "special", lambda _: None)
            normal = petdefense.roster("praca", level)
        if level == 100:
            assert len(changed) > len(normal)
        elif level == 110:
            assert len(changed) == len(normal)
            for monster, plain in zip(changed, normal):
                assert (monster["kind"], monster["fly"]) == (plain["kind"], plain["fly"])
                if not plain["fly"] and not plain.get("boss"):
                    assert monster["speed"] == plain["speed"] * 1.8
                    assert monster["rush"]
                else:
                    assert monster == plain
        elif level == 120:
            boss = next(m for m in changed if m.get("boss"))
            assert boss["regen"] >= .01
            assert boss["t"] <= 18 and boss["lives"] == 12 and boss["core_bite"] == 3
        elif level == 130:
            assert len(changed) > len(normal)
            assert max(m["t"] for m in changed if not m.get("boss")) > max(m["t"] for m in normal if not m.get("boss"))
            assert next(m for m in changed if m.get("boss"))["t"] == next(m for m in normal if m.get("boss"))["t"]
        else:
            assert all(m.get("shield") == 2 for m in changed if not m.get("boss"))
    assert petdefense.special is special


def test_shields_are_consumed_and_replay_records_them():
    row, state, gear = make(17, level=60)
    fighter = petdefense.fighter(row, state, gear, NOW, True, "praca")
    replay = petdefense.simulate("praca", 140, [fighter], record=True)
    shields = [m for m in replay["tracks"] if m["shield_hits"] is not None]
    assert shields
    assert any(len(m["shield_hits"]) == 2 for m in shields)
    assert all(len(m["shield_hits"]) <= 2 for m in shields)
    assert any(shot[4] == 10 for shot in replay["shots"])


def test_regenerating_boss_threat_depends_on_map():
    bosque = next(m for m in petdefense.roster("bosque", 120) if m.get("boss"))
    forte = next(m for m in petdefense.roster("forte", 120) if m.get("boss"))
    assert bosque["bite_k"] == 1.5
    assert forte["core_bite"] == 3


def test_strong_hits_interrupt_recovery(monkeypatch):
    boss = next(m for m in petdefense.roster("praca", 120) if m.get("boss"))
    boss.update(t=0, x0=16, speed=0, hp=1000, element="mare", armor=0, skill=None, every=0, regen=.035)
    monkeypatch.setattr(petdefense, "roster", lambda place, level: [boss])
    row, state, gear = make(17, element="mare", level=60)
    fighter = petdefense.fighter(row, state, gear, NOW, True, "praca")
    fighter.update(element2=None, crit=0, miss=0, every=10000)
    heavy = petdefense.simulate("praca", 120, [dict(fighter, dmg=65, rate=1)])["bosses"][0]
    light = petdefense.simulate("praca", 120, [dict(fighter, dmg=32.5, rate=2)])["bosses"][0]
    assert heavy["fate"] == "caiu"
    assert light["healed"] > heavy["healed"]


def test_splinters_do_not_inherit_a_shield(monkeypatch):
    monster = petdefense._monster("cogumelo", petdefense.MONSTERS["cogumelo"], 1, 0, "folha", None)
    monster["shield"] = 2
    monkeypatch.setattr(petdefense, "roster", lambda place, level: [monster])
    row, state, gear = make(17, level=60)
    fighter = petdefense.fighter(row, state, gear, NOW, True, "praca")
    replay = petdefense.simulate("praca", 140, [fighter], record=True)
    children = [m for m in replay["tracks"] if m["kind"] == "cogumelinho"]
    assert children and all(m["shield_hits"] is None for m in children)
