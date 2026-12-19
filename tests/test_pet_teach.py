"""O ensino pela reprise (`petmind.teach`, a proposta, seção 6.3): o elogio ou a bronca numa jogada de uma luta recente.
Ensina, não programa: entra no rascunho do dia, poucas vezes por dia, cada vez menos na mesma situação."""

import json

import pytest
from fastapi.testclient import TestClient

from cardline import auth, db, pet, petmind
from cardline.config import Settings
from cardline.server import create_app

pytestmark = pytest.mark.contas

T0 = 1_800_000_000.0


def fighter_with_moves() -> dict:
    f = {"hp": 100.0, "hp_max": 100.0, "dealt_sum": 0.0, "taken_sum": 0.0, "seg": None, "acct": {}, "acct_e": {}, "trace": {}}
    petmind.segment(f, 0.0, "ataca", {"vantagem>ataca": .8, "rival>ataca": .4}, False)
    petmind.segment(f, 1.6, "ataca", {"vantagem>ataca": .8}, False)  # a mesma jogada na mesma situação: uma só
    f["hp"] = 20.0
    petmind.segment(f, 3.2, "hesita", {"dor>hesita": .9}, True)
    return f


def test_the_fight_keeps_the_first_of_each_move_and_situation():
    f = fighter_with_moves()
    assert [(m["move"], m["sit"]) for m in f["moves"]] == [("ataca", "solto"), ("hesita", "ferido")]


def test_teaching_goes_to_the_draft_once_per_move_and_less_each_time():
    st = {"learned": {}}
    petmind.remember(st, fighter_with_moves(), "desafio", T0, "O desafio")
    fid = st["mind"]["fights"][0]["id"]
    first = petmind.teach(st, fid, 1, "elogio", T0 + 60, "jovem")
    assert first["delta"]["dor>hesita"] > 0 and st["mind"]["draft"]["links"]["dor>hesita"] > 0 and not st["learned"]
    with pytest.raises(ValueError):
        petmind.teach(st, fid, 1, "bronca", T0 + 120, "jovem")  # uma vez por jogada
    petmind.remember(st, fighter_with_moves(), "arena", T0 + 600, "A rodada da arena")
    fid2 = st["mind"]["fights"][-1]["id"]
    again = petmind.teach(st, fid2, 1, "elogio", T0 + 700, "jovem")
    assert again["size"] == pytest.approx(first["size"] * petmind.TEACH_REPEAT)  # o mesmo ensino vale menos
    petmind.teach(st, fid2, 0, "bronca", T0 + 800, "jovem")
    with pytest.raises(ValueError):  # três por dia
        petmind.teach(st, fid, 0, "elogio", T0 + 900, "jovem")
    with pytest.raises(ValueError):  # depois de 48 horas, a luta passou
        petmind.teach(st, fid, 0, "elogio", T0 + petmind.TEACH_WINDOW + 1, "jovem")
    view = petmind.teach_view(st, T0 + 1000)
    assert view["left_today"] == 0 and view["fights"][0]["moves"][1]["taught"]


def test_the_owner_teaches_on_the_api(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-12-19"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-12-19"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    settings = Settings(root=tmp_path, admin_email="dono@teste.dev")
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    pet.hatch(con, boss.id, None, "Gota", now=T0)
    row = con.execute("SELECT * FROM pets WHERE user_id = ?", (boss.id,)).fetchone()
    import time
    now = time.time()
    st = json.loads(row["state"])
    petmind.remember(st, fighter_with_moves(), "desafio", now - 60, "O desafio")
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), row["id"]))
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        teach = client.get("/api/pet").json()["pet"]["mind_day"]["teach"]
        fid = teach["fights"][0]["id"]
        done = client.post("/api/pet/ensinar", json={"fight": fid, "move": 1, "verdict": "elogio"})
        assert done.status_code == 200 and "Ele vai firmar isso quando dormir" in done.json()["result"]["text"]
        assert done.json()["pet"]["mind_day"]["draft"]["where"] == {"reprise": 1}
        assert client.post("/api/pet/ensinar", json={"fight": fid, "move": 1, "verdict": "bronca"}).status_code == 400
