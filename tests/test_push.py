import json

import pytest
from fastapi.testclient import TestClient
from pywebpush import WebPushException

from cardline import auth, db, notify, push
from cardline.config import Settings
from cardline.server import create_app

pytestmark = pytest.mark.contas


class FakeResponse:
    def __init__(self, status):
        self.status_code = status


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    return Settings(root=tmp_path, admin_email="dono@teste.dev")


@pytest.fixture
def sent(monkeypatch):
    """Os avisos que iriam para os serviços de push (nada sai para a rede); o aparelho "sumiu" responde 410."""
    out = []

    def fake(info, data, **kw):
        if "sumiu" in info["endpoint"]:
            raise WebPushException("gone", response=FakeResponse(410))
        out.append((info["endpoint"], json.loads(data), kw["vapid_claims"]))
    monkeypatch.setattr("cardline.push.webpush", fake)
    return out


def test_a_phone_subscribes_and_gets_each_new_notice_once(settings, sent):
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    notify.add(con, boss.id, "pipeline", "Antigo.", "#/pipelines/1")  # de antes de ativar: o envio não manda atrasado
    with con:
        con.execute("UPDATE notifications SET created_at = '2026-01-01T00:00:00-03:00'")
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        info = client.get("/api/push").json()
        assert len(info["key"]) > 80 and info["devices"] == 0  # a chave pública VAPID, criada na primeira vez
        assert (settings.data_dir / "push" / "vapid.pem").exists()
        phone = {"endpoint": "https://push.example/celular", "keys": {"p256dh": "chave", "auth": "segredo"}}
        assert client.post("/api/push", json=phone).json() == {"devices": 1}
        assert client.post("/api/push", json={"endpoint": "https://push.example/x"}).status_code == 400
        assert client.post("/api/push", json={**phone, "endpoint": "http://inseguro"}).status_code == 400

        notify.add(con, boss.id, "trade", "@amiga pediu Elsa.", "#/negociacoes/3", trade_id=3)
        assert push.send_pending(settings, con) == 1
        assert push.send_pending(settings, con) == 0  # cada aviso sai uma vez
        endpoint, payload, claims = sent[-1]
        assert endpoint == phone["endpoint"] and claims == {"sub": push.CONTACT}
        assert payload == {"title": "Cardline", "body": "@amiga pediu Elsa.", "tag": "trade-3", "url": "/@dono#/negociacoes/3"}

        assert client.post("/api/push/test").json() == {"sent": 1}
        assert sent[-1][1]["tag"] == "test"
        assert client.post("/api/push/remove", json=phone).json() == {"devices": 0}
        assert client.post("/api/push/test").status_code == 502  # sem aparelho, o teste não sai


def test_a_phone_that_left_is_dropped(settings, sent):
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    push.subscribe(con, boss.id, "https://push.example/sumiu", "chave", "segredo", "Chrome")
    notify.add(con, boss.id, "pipeline", "A abertura #1 terminou.", "#/pipelines/1", run_id=1)
    assert push.send_pending(settings, con) == 0
    assert push.devices(con, boss.id) == 0


def test_old_database_gets_the_push(tmp_path):
    import sqlite3

    path = tmp_path / "antigo.db"
    old = sqlite3.connect(path)
    old.execute("CREATE TABLE notifications (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, kind TEXT NOT NULL,"
                " text TEXT NOT NULL, link TEXT, run_id INTEGER, trade_id INTEGER, count INTEGER NOT NULL DEFAULT 1,"
                " created_at TEXT NOT NULL, read_at TEXT)")
    old.execute("INSERT INTO notifications(user_id, kind, text, created_at) VALUES (1, 'pipeline', 'x', '2026-10-13')")
    old.execute("PRAGMA user_version = 21")
    old.commit()
    old.close()
    con = db.connect(path)
    assert con.execute("SELECT pushed_at FROM notifications").fetchone()[0] == "2026-10-13"  # o antigo não sai atrasado
    assert con.execute("SELECT COUNT(*) FROM push_subscriptions").fetchone()[0] == 0
