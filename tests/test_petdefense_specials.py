"""As rodadas especiais mantêm os desafios determinísticos e dentro do tempo da defesa."""

import pytest

from cardline import petdefense
from scripts.arena_balance import NOW, make


def test_specials_rotate_and_keep_the_boss():
    assert petdefense.special(99) is None
    assert petdefense.next_special(10)["level"] == 100
    assert petdefense.next_special(140)["level"] == 150
    assert petdefense.next_special(140, paused=True)["level"] == 140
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


def test_shields_are_consumed_and_replay_records_them(monkeypatch):
    monkeypatch.setattr(petdefense, "SURVIVAL", ("bosque", "abismo"))  # a mecânica no mapa de caminho (o motor ainda o tem)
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
    monkeypatch.setattr(petdefense, "SURVIVAL", ("bosque", "abismo"))  # a mecânica no mapa de caminho (o motor ainda o tem)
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


def test_grades_start_at_the_milestones_and_harden_the_level(monkeypatch):
    assert [start for start, _ in petdefense.GRADES] == list(petdefense.MILESTONES)  # o grau vem junto com o prêmio
    assert [petdefense.grade(n) for n in (1999, 2000, 3999, 4000, 6000, 9000)] == [0, 1, 1, 2, 3, 3]
    assert [petdefense.grade_hp(n) for n in (1999, 2000, 4000, 6000)] == [0, 250, 550, 900]
    hard = petdefense.roster("praca", 2000)
    monkeypatch.setattr(petdefense, "GRADES", tuple((start, 0) for start, _ in petdefense.GRADES))
    soft = petdefense.roster("praca", 2000)  # o mesmo sorteio: só a vida muda, pela de 250 níveis acima
    assert [m["kind"] for m in hard] == [m["kind"] for m in soft]
    assert all(h["hp"] == pytest.approx(s["hp"] * petdefense.GROWTH ** 250) for h, s in zip(hard, soft))
    monkeypatch.undo()
    assert petdefense.grade_view(500) is None
    assert petdefense.grade_view(1500)["next"] == 2000 and petdefense.grade_view(1500)["n"] == 0
    assert petdefense.grade_view(4100) == {"n": 2, "label": "Grau II", "hp": 550, "challenges": 3, "next": 6000,
                                           "next_label": "Grau III"}


def test_each_grade_brings_one_more_challenge_per_boss(monkeypatch):
    assert petdefense.special(1990)["keys"] == ["escudos"]
    assert petdefense.special(2000)["keys"] == ["horda", "rapidos"]
    assert petdefense.special(4010)["keys"] == ["rapidos", "regeneracao", "longa"]
    assert petdefense.special(6040)["keys"] == ["escudos", "horda", "rapidos", "regeneracao"]
    assert petdefense.special(2000)["label"] == "Horda numerosa + Investida rápida"
    assert petdefense.special(2001) is None
    stacked = petdefense.roster("praca", 2000)
    with monkeypatch.context() as m:  # os dois juntos: a horda dobra e a investida acelera
        m.setattr(petdefense, "special", lambda _: {"key": "horda", "keys": ["horda"]})
        horde = petdefense.roster("praca", 2000)
    assert len(stacked) == len(horde)
    assert any(x.get("rush") for x in stacked) and not any(x.get("rush") for x in horde)
