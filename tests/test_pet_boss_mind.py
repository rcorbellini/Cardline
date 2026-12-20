"""A rede nos chefões (20/12/2026, o dono: "a rede precisa aprender também nos chefes, por hora fica a defesa de fora")."""

import json

from cardline import pet, petbrain, petdefense, petmind, petreunion

NOW = 1800000000


def brawler(pid=1, seed=1, **extra):
    row = {"id": pid, "user_id": pid, "name": f"P{pid}", "element": "mare", "seed": seed}
    state = pet._fresh(dict.fromkeys(pet.STATS, 100), NOW, seed)
    state.update(food=90.0, energy=100.0, joy=90.0, spoil=80.0, respect=80.0, place="bosque", **extra)
    return row, state, petreunion.brawler(row, state, [], NOW, "bosque") | {"awake": True}


def solo(team, salt="rede", length=100.0):
    spec = petdefense.BOSSES["pedreira"]
    bosses = [dict(k=0, place="pedreira", key=spec["key"], element="rocha", role="escudo", hp=petreunion.HP, alive=True)]
    event = petreunion.solo_event("pedreira", {}, 1, False)
    n = len(team)
    return petreunion.fight(team, [0] * n, [False] * n, bosses, salt, length=length, event=event)


def test_the_network_chooses_how_to_fight_the_boss_and_the_round_comes_out_the_same_twice():
    _, _, a = brawler(1, 3)
    _, _, b = brawler(2, 7)
    team = json.loads(json.dumps([a, b]))  # como a sala guarda (a reprise sai da sala)
    one, two = solo(team), solo(json.loads(json.dumps([a, b])))
    assert [p["dealt"] for p in one["pets"]] == [p["dealt"] for p in two["pets"]]
    mind = one["pets"][0]["mind"]
    chosen = sum(n for k, n in mind["seen"].items() if k in petbrain.FIGHT)
    assert chosen >= 5  # de `THINK_EVERY` em `THINK_EVERY` segundos
    assert sum(v for k, v in one["log"].items() if k.startswith("rede:")) == sum(
        n for p in one["pets"] for k, n in p["mind"]["seen"].items() if k in petbrain.FIGHT)
    assert mind["acct"] and mind["moves"] and all(m["move"] in petbrain.FIGHT for m in mind["moves"])


def test_what_the_network_learned_changes_how_it_fights_the_boss():
    _, _, plain = brawler(1, 3)
    _, _, bold = brawler(1, 3, learned={f"{s}>ataca": 1.2 for s in petbrain.SENSES} | {f"{s}>hesita": -1.2 for s in petbrain.SENSES})
    seen = [solo([f])["pets"][0]["mind"]["seen"] for f in (plain, bold)]
    assert seen[1].get("ataca", 0) > seen[0].get("ataca", 0)


def test_a_boss_round_teaches_the_same_network_with_its_own_habits():
    row, state, f = brawler(1, 3)
    res = solo([f])
    mind = res["pets"][0]["mind"]
    habits = dict(petmind.habits(state))
    pet.learn_boss(row, state, mind, res["pets"][0]["falls"] == 0, NOW)
    m = state["mind"]
    assert m["draft"]["where"] == {"chefoes": 1} and m["draft"]["links"]  # a lição espera o sono, como a da arena
    assert any(k.split(">")[-1] in petbrain.FIGHT for k in m["draft"]["links"])
    assert m["boss_habits"] and "resultado" in m["boss_habits"]
    assert petmind.habits(state) == habits  # os Hábitos da arena ficam como estavam
    fights = [x for x in m["fights"] if x["where"] == "chefoes"]
    assert len(fights) == 1 and petmind.teach_view(state, NOW + 60)["fights"][0]["moves"][0]["label"] in petmind.BOSS_LABELS.values()
    pet.learn_boss(row, state, mind, True, NOW + 100)  # a rodada seguinte ensina, mas a reprise guarda uma por hora
    assert state["mind"]["draft"]["where"] == {"chefoes": 2}
    assert len([x for x in state["mind"]["fights"] if x["where"] == "chefoes"]) == 1


def test_each_move_changes_the_distance_and_the_combo_escape_on_top_of_the_ones_from_the_traits():
    for move, (d, k) in petreunion.BOSS_MOVES.items():
        assert move in petbrain.FIGHT and -.3 <= d <= .3 and k > 0
    assert petreunion.BOSS_MOVES["ataca"][0] < 0 < petreunion.BOSS_MOVES["defende"][0]  # colar e guardar distância
    assert petreunion.BOSS_MOVES["hesita"][1] > 1 > petreunion.BOSS_MOVES["ataca"][1]  # sair do combo e ficar nele
