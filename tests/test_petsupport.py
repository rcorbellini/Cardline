"""A ficha de Suporte e o custo que seus efeitos cobram em combate."""

import time

import pytest
from fastapi.testclient import TestClient

from cardline import auth, pet, petpower, petsupport, pettalents
from cardline.server import create_app
from tests.test_pet import patch_state, people, settings, state_of  # noqa: F401


def test_support_tree_is_playable_with_token(settings, people):
    con, user, *_ = people
    now = time.time()
    pid = pet.hatch(con, user.id, None, "Cedro", now=now)
    patch_state(con, pid, xp=pet.xp_for(400), level=400)
    token, _ = auth.new_token(con, user.id, "treinador", "bichinho", 30)
    with TestClient(create_app(settings), headers={"Authorization": f"Bearer {token}"}) as client:
        sheet = client.get("/api/pet").json()["pet"]["talents"]
        branch = next(b for b in sheet["tree"]["branches"] if b["key"] == "suporte")
        assert len(branch["talents"]) == 8
        for action, arg in (("talento", "bolha:1"), ("talento", "bolha:2"), ("atributo_talento", "bolha:1:aid_range"),
                            ("talento", "bolha:3"), ("atributo_talento", "bolha:2:aid_force"), ("talento", "bolha:4"),
                            ("talento", "bolha:5:manto"), ("atributo_talento", "bolha:3:aid_range"),
                            ("atributo_talento", "bolha:4:aid_force"), ("caminho", "dupla_confianca")):
            result = client.post("/api/pet/act", json={"action": action, "arg": arg})
            assert result.status_code == 200, result.text
    st = state_of(con, pid)
    mods = pettalents.learned_mods(st, [])
    assert mods["aid_shield"] == 5 and mods["aid_mantle"] == mods["aid_bond"] == 1
    assert (mods["aid_range"], mods["aid_force"]) == (10, 14)
    assert pettalents.lean(st) == "suporte"
    choices = [key for key, (level, spec) in petpower.PATH_OF.items() if spec.get("build") == "suporte"]
    assert len(choices) == 6
    assert petpower.PATH_OF["ultimo_de_pe"][0] == petpower.PATH_OF["chamado_volta"][0]


def test_aid_shares_charge_once_and_opens_only_for_an_ally():
    aid = petsupport.Support([{"aid_share": 5, "aid_open": 5}, {}, {}])
    charge = [0, 4, 7]
    assert aid.share(0, 2, [1, 2], charge, [8, 8, 8]) == pytest.approx(1.4)
    assert charge == [0, 4, 7.6]
    assert aid.hit(0, 3, 0, 100, [1]) == 50
    assert aid.hit(2, 3, 1, 10, []) == 10
    assert aid.hit(1, 3, 2, 10, [0]) == 85
    assert aid.hit(1, 3, 2, 10, [0]) == 10


def test_mantle_blocks_only_its_portion_and_cannot_be_chained():
    aid = petsupport.Support([{"aid_shield": 5, "aid_mantle": 1, "aid_dome": 1}, {}, {"aid_shield": 5, "aid_mantle": 1}])
    hp = [100, 100, 100]
    for t in (0, 1):
        aid.cast(0, t, [1], 100, "fogo", [], None)
    assert aid.holding(0, 6)
    aid.tick(7)
    assert aid.incoming(0, 7, 20, "fogo", [1], hp) == 20
    assert aid.incoming(1, 7, 20, ("fogo", "agua"), [0], hp) == 10
    for t in (8, 9):
        aid.cast(2, t, [1], 100, "fogo", [], None)
    assert aid.incoming(1, 9, 20, "fogo", [0, 2], hp) == 20


def test_reserve_is_paid_once_and_call_reduces_remaining_wait_once_per_fall():
    aid = petsupport.Support([{"aid_reserve": 5, "aid_last": 1}, {}, {"aid_call": 1}])
    hp = [aid.reserve(0, 100), 30, 20]
    assert hp[0] == 80
    assert aid.incoming(1, 5, 75, None, [0], hp) == 29
    assert hp[0] == 54
    aid.reset_life(0)
    assert aid.incoming(1, 6, 75, None, [0], hp) == 75
    calls = []
    for t in (6, 8):
        aid.cast(2, t, [], 500, "fogo", [1], lambda j, fraction: calls.append((j, fraction)))
    assert calls == [(1, .3)]
    aid.reset_life(1)
    assert aid.cast(2, 20, [], 500, "fogo", [1], lambda *_: None)


def test_shield_replay_stops_at_break_and_mantle_at_end_of_alliance():
    aid = petsupport.Support([{"aid_shield": 5}, {"aid_shield": 5, "aid_mantle": 1}, {}])
    hp = [200, 200, 200]
    for t in (0, 1):
        aid.cast(0, t, [2], 100, "brasa", [], None)
        aid.cast(1, t, [2], 100, "mare", [], None)
    assert aid.incoming(2, 2, 100, None, [0, 1], hp) == 10
    aid.tick(2.5)
    aid.reset_alliances()
    assert [(kind, duration) for _, _, _, kind, _, duration in aid.events] == [("shield", 1), ("mantle", 1.5)]
    assert aid.incoming(2, 2.6, 100, "mare", [0, 1], hp) == 100
