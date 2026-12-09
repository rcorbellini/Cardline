"""As métricas do equilíbrio (09/12/2026, o dono: "nem todos materiais de entrada e saída conseguimos acompanhar, nem
quantidade de quedas por lvl ou dps"): o fluxo de tudo o que o bichinho ganha e gasta, com a origem; o placar de cada
bichinho numa rodada da defesa; e a foto do dia."""

import json

import pytest

from cardline import auth, db, pet, petdefense, petgear, petmetrics
from cardline.config import Settings

pytestmark = pytest.mark.contas

T0 = 1_800_000_000.0


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.petgoals.picks", lambda user_id, now, travel=True: ([], []))
    settings = Settings(root=tmp_path, admin_email="dono@teste.dev")
    con = db.connect(settings.db_path)
    a = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    return con, a


def flow(con, user_id: int) -> dict[tuple[str, str], tuple[int, int]]:
    return {(r["res"], r["src"]): (r["gain"], r["spend"]) for r in
            con.execute("SELECT res, src, SUM(gain) AS gain, SUM(spend) AS spend FROM pet_flow WHERE user_id = ? GROUP BY res, src", (user_id,))}


def test_every_item_and_the_experience_flow_with_the_source_of_the_change(world):
    """Cada gravação do bichinho anota a diferença de cada item da sacola, da experiência e das cápsulas, com a origem de
    agora; a mesma conta somada duas vezes no dia vira uma linha só. Sem origem, é "outro"."""
    con, owner = world
    pid = pet.hatch(con, owner.id, None, "Bolota", now=T0)
    row = con.execute("SELECT * FROM pets WHERE id = ?", (pid,)).fetchone()
    state = json.loads(row["state"])
    with petmetrics.source("feira"), con:
        state["items"] = dict(state.get("items") or {}, guarana=3, fruta=2)
        state["xp"] = state["xp"] + 40
        state["capsules"] = state.get("capsules", 0) + 1
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(state), pid))
    with petmetrics.source("treino"), con:
        state["items"]["guarana"] -= 1
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(state), pid))
    with con:  # sem origem
        state["items"]["fruta"] -= 2
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(state), pid))
    got = flow(con, owner.id)
    assert got[("item:guarana", "feira")][0] >= 3
    assert got[("item:guarana", "treino")] == (0, 1)
    assert got[("item:fruta", "outro")] == (0, 2)
    assert got[("xp", "feira")] == (40, 0)
    assert got[("capsulas", "feira")] == (1, 0)


def test_the_stored_materials_enter_the_flow_and_the_counters_stay_out(world):
    """A pedra, o néctar, os fragmentos e os berrantes entram no fluxo pela origem; os contadores guardados na mesma
    tabela (a semana, a garantia) não são recurso e ficam de fora."""
    con, owner = world
    with con:
        petgear.give(con, owner.id, "pedra", 2, "covil")
        petgear.give(con, owner.id, "frag:dragao", 5, "covil")
        petgear.give(con, owner.id, "pity", 3, "covil")
        assert petgear.take(con, owner.id, "pedra", 1, "refino")
    got = flow(con, owner.id)
    assert got[("pedra", "covil")] == (2, 0) and got[("pedra", "refino")] == (0, 1)
    assert got[("frag:dragao", "covil")] == (5, 0)
    assert not any(res == "pity" for res, _ in got)


def test_each_pet_in_a_round_has_its_own_score(world):
    """O placar de cada posto numa rodada: o dano por canal, quem abateu e o que levou de mordida (na sobrevivência). Ele
    só soma: a luta com o placar é a mesma de antes."""
    con, owner = world
    pid = pet.hatch(con, owner.id, None, "Bolota", now=T0)
    row = con.execute("SELECT * FROM pets WHERE id = ?", (pid,)).fetchone()
    state = pet._open(row, T0)
    f = petdefense.fighter(row, state, [], T0, True, "bosque")
    res = petdefense.simulate("bosque", 3, [f, dict(f, pet=-1)])
    assert len(res["post_stats"]) == 2
    dealt = sum(v for c in res["post_stats"] for k, v in c.items() if k in ("golpe", "critico", "poder", "combo", "salto", "fogo", "sangria", "espinhos"))
    assert dealt > 0
    assert sum(c.get("abatidos", 0) for c in res["post_stats"]) <= res["kills"]
    again = petdefense.simulate("bosque", 3, [f, dict(f, pet=-1)])
    assert again["passed"] == res["passed"] and again["kills"] == res["kills"] and again["post_stats"] == res["post_stats"]


def test_the_photo_of_the_day_is_taken_once_per_pet(world):
    """A foto do dia: uma por bichinho vivo, com a força, o estoque e os níveis da conta em cada lugar, e a versão do
    equilíbrio. A segunda varredura do dia não tira outra."""
    con, owner = world
    pid = pet.hatch(con, owner.id, None, "Bolota", now=T0)
    with con:
        assert petmetrics.snapshot(con, T0) == 1
        assert petmetrics.snapshot(con, T0 + 60) == 0
    r = con.execute("SELECT * FROM pet_snapshots WHERE pet_id = ?", (pid,)).fetchone()
    data = json.loads(r["data"])
    assert r["ver"] == petmetrics.BALANCE
    assert {"level", "stats", "power", "defense", "coins", "items", "mats", "lean", "element"} <= set(data)
