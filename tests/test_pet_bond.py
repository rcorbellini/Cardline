"""O Vínculo (`petbond`): a Confiança, o Afeto, o Respeito e a Autonomia dos últimos dias, a Lealdade e os Costumes. A
Confiança e a Autonomia mexem na obediência; nada vira bônus."""

from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from cardline import auth, db, pet, petbond
from cardline.config import Settings
from cardline.server import create_app

pytestmark = pytest.mark.contas

T0 = datetime(2027, 1, 15, tzinfo=petbond.TZ).timestamp()  # o começo de um dia do jogo
DAY = 86400.0


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-12-19"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-12-19"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    return Settings(root=tmp_path, admin_email="dono@teste.dev")


def raised(days: int, every: int = 1, on_time: bool = False, born_days: int = 14) -> tuple[dict, float]:
    st = {"born": T0, "spoil": 40.0, "respect": 40.0}
    for d in range(days):
        if d % every == 0:
            petbond.note_care(st, "comer", "racao", T0 + d * DAY + 3600, on_time=on_time)
    return st, T0 + (born_days - 1) * DAY + 7200


def test_trust_follows_steady_care_and_falls_with_the_days_alone():
    steady, now = raised(14)
    sparse, _ = raised(14, every=4)
    on_time, _ = raised(14, on_time=True)
    assert petbond.trust(on_time, now) > petbond.trust(steady, now) > petbond.trust(sparse, now)
    assert petbond.trust(sparse, now) < petbond.TRUST_START
    # quem acabou de nascer não perde por dias que não viveu
    young = {"born": now - 3600}
    assert petbond.trust(young, now) == petbond.TRUST_START


def test_autonomy_is_what_he_did_alone_and_it_weighs_on_obedience():
    st, now = raised(14)
    calm = petbond.autonomy(st, now)
    for k in range(40):
        petbond.note_alone(st, now - k * 3600)
    assert petbond.autonomy(st, now) > calm
    trusting, _ = raised(14, on_time=True)
    lonely, _ = raised(14, every=5)
    assert petbond.stubborn_shift(trusting, now) < 0 < petbond.stubborn_shift(lonely, now)
    base = {"respect": 40.0, "spoil": 40.0, "learned": {}, "style": None, "born": T0}
    assert pet.stubborn(base | {"vinculo": trusting["vinculo"]}) < pet.stubborn(base) < pet.stubborn(base | {"vinculo": lonely["vinculo"]})


def test_habits_get_a_name_when_the_pattern_repeats():
    st = {"born": T0}
    for d in range(12):
        petbond.note_care(st, "comer", "racao", T0 + d * DAY + 8 * 3600)
        petbond.note_care(st, "carinho", "cocegas", T0 + d * DAY + 8 * 3600)
        petbond.note_care(st, "treino", "jogo", T0 + d * DAY + 9 * 3600)
    now = T0 + 12 * DAY
    keys = {h["key"] for h in petbond.habits(st, now, {"racao": "Ração"}, {"cocegas": "Cócegas"})}
    assert {"enjoado", "ama_cocegas", "madrugador", "esforcado"} <= keys
    assert "sente_falta" not in keys
    later = now + 5 * DAY  # cinco dias sem ninguém
    assert "sente_falta" in {h["key"] for h in petbond.habits(st, later, {}, {})}


def test_the_sheet_shows_the_bond_and_care_counts(settings):
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    pet.hatch(con, boss.id, None, "Gota", now=T0)
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        before = client.get("/api/pet").json()["pet"]["vinculo"]
        assert [b["key"] for b in before["bars"]] == ["confianca", "afeto", "respeito", "autonomia"]
        assert before["loyalty"]["word"]
        client.post("/api/pet/act", json={"action": "carinho", "arg": "cafune"})
    row = con.execute("SELECT state FROM pets WHERE user_id = ?", (boss.id,)).fetchone()
    import json
    days = json.loads(row["state"])["vinculo"]["days"]
    assert sum(d["care"] for d in days.values()) >= 1 and any(d["pets"].get("cafune") for d in days.values())
