"""A árvore v2 na página e na API (o checklist dos talentos v2, X1, L4 e L5): escolher a habilidade da build, as pedras-chave com o
custo e os pontos que pedem no galho, e o que a ficha mostra. A chave liga no teste (`chave`, o mesmo do teste da migração)."""

import json

import pytest

from cardline import pet, petskills, pettalents
from test_pet import T0, WELL, people, settings, state_of  # noqa: F401  (os fixtures)
from test_pet_talentos_v2_migracao import L100, L400, chave, tree  # noqa: F401


def _golpe(con, user_id, talents, gates=None, level=L100) -> int:
    pid = pet.hatch(con, user_id, None, "Golpe", now=T0)
    st = state_of(con, pid) | WELL | level
    st["talents"] = list(talents)
    st["talent_tree"] = tree(version=6, gates=gates or {})
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), pid))
    return pid


FOUR = {"1": "forca", "2": "forca", "3": "forca", "4": "forca"}


def test_choosing_the_ability_keeps_the_training_and_waits_for_the_branch(settings, people, chave):
    con, boss, *_ = people
    pid = _golpe(con, boss.id, ["firme"] * 2)
    chave.liga()
    trained = state_of(con, pid)["skill"]
    view = pet.view(con, boss.id, boss, now=T0 + 1)["pet"]["talents"]["ability"]
    assert view["build"] == "golpe" and not view["unlocked"] and "10 pontos" in view["reason"]
    assert [o["key"] for o in view["options"]] == list(petskills.MENU["golpe"]) and view["options"][0]["chosen"]
    out = pet.act(con, boss.id, "habilidade", "tiro", now=T0 + 2)
    st = state_of(con, pid)
    assert st["ability"] == "tiro" and st["skill"] == trained  # o treino fica (era o mesmo campo)
    assert "quando o galho tiver 10 pontos" in out["text"]
    assert petskills.chosen(st, "golpe") is None
    with pytest.raises(ValueError, match="galho golpe"):
        pet.act(con, boss.id, "habilidade", "meteoro", now=T0 + 3)  # do arcano


def test_the_ability_counts_once_the_branch_has_the_points(settings, people, chave):
    con, boss, *_ = people
    pid = _golpe(con, boss.id, ["firme"] * 5 + ["letal"] * 1, gates={"firme": FOUR})  # 5 + 4 + 1 = 10 no galho
    chave.liga()
    out = pet.act(con, boss.id, "habilidade", "cambalhota", now=T0 + 1)
    assert out["text"].endswith("vai lutar com Cambalhota.")
    view = pet.view(con, boss.id, boss, now=T0 + 2)["pet"]["talents"]["ability"]
    assert view["unlocked"] and view["active"] == "cambalhota" and view["reason"] is None
    assert petskills.chosen(state_of(con, pid), "golpe") == "cambalhota"


def test_without_the_new_tree_there_is_no_ability(settings, people, chave):
    con, boss, *_ = people  # a chave começa desligada: a volta atrás
    _golpe(con, boss.id, ["firme"] * 5)
    assert pet.view(con, boss.id, boss, now=T0 + 1)["pet"]["talents"]["ability"] is None
    with pytest.raises(ValueError, match="árvore nova"):
        pet.act(con, boss.id, "habilidade", "furia", now=T0 + 2)


def test_a_keystone_costs_its_points_asks_for_the_branch_and_has_one_rank(settings, people, chave):
    con, boss, *_ = people
    pid = _golpe(con, boss.id, ["firme"] * 5 + ["letal"] * 5, gates={"firme": FOUR, "letal": FOUR}, level=L400)  # 18 no galho
    chave.liga()
    branch = next(b for b in pet.view(con, boss.id, boss, now=T0 + 1)["pet"]["talents"]["tree"]["branches"] if b["key"] == "golpe")
    stone = next(t for t in branch["talents"] if t["key"] == "atirador")
    assert stone["tier"] == "pedra" and stone["cost"] == petskills.STONE_COST and stone["need"] == 20 and not stone["gates"]
    assert not stone["next"]["can_buy"] and "18 de 20" in stone["next"]["reason"]
    with pytest.raises(ValueError, match="18 de 20"):
        pet.act(con, boss.id, "talento", "atirador:1", now=T0 + 2)
    with con:  # mais dois graus no galho: 20
        st = state_of(con, pid)
        st["talents"] += ["impeto"] * 2
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), pid))
    free = pettalents.available(state_of(con, pid), 400)
    pet.act(con, boss.id, "talento", "atirador:1", now=T0 + 3)
    assert pettalents.available(state_of(con, pid), 400) == free - petskills.STONE_COST
    with pytest.raises(ValueError, match="um grau só"):
        pet.act(con, boss.id, "talento", "atirador:2", now=T0 + 4)


def test_a_keystone_needs_all_its_points_free(settings, people, chave):
    con, boss, *_ = people
    st_talents = ["firme"] * 5 + ["letal"] * 5 + ["impeto"] * 5 + ["certeiro"] * 1
    pid = _golpe(con, boss.id, st_talents, gates={"firme": FOUR, "letal": FOUR, "impeto": FOUR})
    chave.liga()
    st = state_of(con, pid)
    points = pettalents.available(st, 100)  # o 100 dá 20 pontos; 16 graus + 12 nós passam disso: zero livres
    assert "custa 4 pontos" in pettalents.stone_reason(st, "atirador", 1, min(points, 3))


def test_the_ability_and_the_keystone_work_with_the_bichinho_token(settings, people):
    """Pelo token do escopo `bichinho` (a regra do projeto: o que a página faz, o programa faz): ler a habilidade, escolher e
    comprar a pedra-chave."""
    import time

    from fastapi.testclient import TestClient

    from cardline import auth
    from cardline.server import create_app
    con, boss, *_ = people
    pid = _golpe(con, boss.id, ["firme"] * 5 + ["letal"] * 5 + ["impeto"] * 2, gates={"firme": FOUR, "letal": FOUR}, level=L400)
    with con:  # o relógio do servidor é o de agora: o bichinho de teste acorda e come agora
        st = state_of(con, pid) | {"at": time.time()}
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), pid))
    token, _ = auth.new_token(con, boss.id, "jogador", "bichinho", 30)
    with TestClient(create_app(settings), headers={"Authorization": f"Bearer {token}"}) as client:
        ability = client.get("/api/pet").json()["pet"]["talents"]["ability"]
        assert ability["unlocked"] and ability["active"] == "furia"
        r = client.post("/api/pet/act", json={"action": "habilidade", "arg": "cambalhota"})
        assert r.status_code == 200, r.text
        r = client.post("/api/pet/act", json={"action": "talento", "arg": "atirador:1"})
        assert r.status_code == 200, r.text
    st = state_of(con, pid)
    assert st["ability"] == "cambalhota" and "atirador" in st["talents"]
