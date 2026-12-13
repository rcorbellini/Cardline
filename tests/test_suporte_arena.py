"""Os aliados, os custos e o relógio real do suporte na arena."""

from cardline import pet, petarena

NOW = 1_800_000_000


def combatant(i, **kit):
    row = {"id": i + 1, "user_id": i + 1, "name": "Arena", "element": "neutro", "seed": i + 1}
    state = pet._fresh(dict.fromkeys(pet.STATS, 44), NOW, i + 1)
    fighter = petarena.fighter(row, state, [], NOW)
    return fighter | {"puppet": True, "still": True, "spot": (30 + i * 7, 16), "reach": 100,
                      "every": 5, "rate": 2.5, "gain": 1, "hp_max": 600, "dex": 500,
                      "regen": 0, "splash": 45, "dmg": 40} | kit


def test_support_heals_and_shields_only_its_own_team():
    team = [combatant(0, aid_heal=5, aid_shield=5, aid_share=5, aid_open=5, aid_cover=5, aid_reserve=5),
            combatant(1, hp_max=420), combatant(2, hp_max=2000, dmg=45)]
    _, replay = petarena.brawl(team, [0, 0, 1], NOW, 8, limit=20)
    events = replay["support"]
    assert {"heal", "shield", "cover", "opening"} <= {e[3] for e in events}
    assert all((e[1], e[2]) == (0, 1) for e in events)
    assert replay["hp_max"][0] < 600
    assert petarena.combat(replay, 3)[0]["support"] > 0


def test_caller_spends_a_power_to_bring_back_an_ally_before_normal_respawn():
    team = [combatant(0, aid_call=1, endless=True), combatant(1, hp_max=1),
            combatant(2, dmg=400, hp_max=30000), combatant(3, dmg=400, hp_max=30000)]
    _, replay = petarena.brawl(team, [0, 0, 2, 3], NOW, 8, limit=23, respawn=10)
    called, = [e for e in replay["support"] if e[3] == "call"]
    assert called[1:3] == [0, 1]
    fallen = next(t for t, i in replay["downs"] if i == 1)
    returned = next(t for t, i in replay["ups"] if i == 1)
    scheduled = called[0] + .7 * (fallen + 10 - called[0])
    assert scheduled - 1e-6 <= returned < scheduled + petarena.DT
    assert all(p[:2] != called[:2] for p in replay["powers"])


def test_solitary_support_spends_its_own_strikes_and_powers():
    def duel(**skills):
        team = [combatant(0, **skills), combatant(1, hp_max=100000, passive=True)]
        return petarena.brawl(team, [0, 1], NOW, 3, limit=11)[1]

    bare, aided = duel(), duel(aid_heal=5, aid_shield=5, aid_reserve=5)
    assert aided["support"] == []
    assert len(aided["powers"]) < len(bare["powers"])
    assert len(aided["shots"]) < len(bare["shots"])
    assert aided["hp_max"][0] < bare["hp_max"][0]


def test_rescue_interrupts_a_moving_support_to_reach_the_wounded_ally():
    team = [combatant(0, aid_step=5, aid_front=1, aid_heal=5, still=False, spot=(10, 16), speed=20),
            combatant(1, spot=(50, 15), hp_max=450, passive=True),
            combatant(2, spot=(60, 15), hp_max=10000, dmg=70, every=100)]
    _, replay = petarena.brawl(team, [1, 1, 2], NOW, 0, limit=12)
    rescue, = [e for e in replay["support"] if e[3] == "step"]
    assert rescue[1:3] == [0, 1]
    assert all(shot[0] != rescue[0] or shot[1] != 0 for shot in replay["shots"])
