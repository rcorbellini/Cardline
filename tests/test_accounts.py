import json

import pytest
from fastapi.testclient import TestClient

from cardline import auth, db, pipeline
from cardline.config import Settings
from cardline.server import create_app

pytestmark = pytest.mark.contas


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    return Settings(root=tmp_path, admin_email="dono@teste.dev")


def make_run(settings, user_id, name):
    video = settings.root / name
    video.write_bytes(name.encode())
    run_id = pipeline.create_run(settings, video, user_id=user_id, move=True)
    (pipeline.run_folder(settings, run_id) / "overlay.mp4").write_bytes(b"video")
    return run_id


def test_deleting_the_account_takes_everything_of_it_and_nothing_of_the_others(settings):
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    friend = auth.upsert_user(con, "amigo@teste.dev", "Amigo Souza")
    mine, theirs = make_run(settings, friend.id, "minha.mp4"), make_run(settings, boss.id, "dono.mp4")
    with con:
        con.execute("INSERT INTO cards(id, set_code, number, name) VALUES ('c1', '1', '1', 'Carta')")
        for uid in (friend.id, boss.id):
            con.execute("INSERT INTO collection(card_id, added_at, user_id) VALUES ('c1', ?, ?)", (db.now(), uid))
            con.execute("INSERT INTO sealed(name, added_at, user_id) VALUES ('Booster Pack', ?, ?)", (db.now(), uid))
            con.execute("INSERT INTO jobs(kind, status, started_at, user_id) VALUES ('precos', 'done', ?, ?)", (db.now(), uid))
        con.execute("INSERT INTO posts(run_id, network, url, via, posted_at) VALUES (?, 'tiktok', 'https://x', 'link', ?)",
                    (mine, db.now()))
        con.execute("INSERT INTO partner_runs(run_id, source_id, created_at) VALUES (?, ?, ?)", (theirs, mine, db.now()))
    db.record_value(con, friend.id)
    auth.share(con, friend.id, "outra@teste.dev")
    auth.share(con, boss.id, "amigo@teste.dev")
    for service in ("logos", "fotos", "youtube", "instagram"):
        folder = auth.account_dir(settings, service, friend.id)
        folder.mkdir(parents=True)
        (folder / ("padrao.png" if service == "logos" else "token.json")).write_text(json.dumps({"access_token": "x"}))
    (settings.data_dir / "youtube" / "client.json").write_text("{}")  # o cliente OAuth é do app
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, friend.id))
        assert client.request("DELETE", "/api/account", json={"confirm": "@amigo2"}).status_code == 400
        with con:
            con.execute("UPDATE runs SET status = 'running' WHERE id = ?", (mine,))
        busy = client.request("DELETE", "/api/account", json={"confirm": "@amigo"})
        assert busy.status_code == 409 and "rodando" in busy.json()["detail"]
        with con:
            con.execute("UPDATE runs SET status = 'done' WHERE id = ?", (mine,))
        gone = client.request("DELETE", "/api/account", json={"confirm": "@Amigo"})
        assert gone.status_code == 200 and auth.COOKIE in gone.headers["set-cookie"]
        assert client.get("/api/auth/me").json()["user"] is None
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        refused = client.request("DELETE", "/api/account", json={"confirm": "dono"})
        assert refused.status_code == 403  # o administrador não sai pela página
    assert auth.get_user(con, friend.id) is None
    for table, column in (("runs", "user_id"), ("collection", "user_id"), ("sealed", "user_id"), ("jobs", "user_id"),
                          ("user_values", "user_id"), ("sessions", "user_id"), ("shares", "owner_id")):
        assert con.execute(f"SELECT COUNT(*) FROM {table} WHERE {column} = ?", (friend.id,)).fetchone()[0] == 0, table
    assert con.execute("SELECT COUNT(*) FROM posts").fetchone()[0] == 0
    assert not pipeline.owner_folder(settings, friend.id).exists()
    for service in ("logos", "fotos", "youtube", "instagram"):
        assert not auth.account_dir(settings, service, friend.id).exists()
    # o que é dos outros fica: a pipeline do dono (mesmo a cópia de um vídeo de parceiro), a coleção, o compartilhamento
    assert (pipeline.run_folder(settings, theirs) / "overlay.mp4").exists()
    assert con.execute("SELECT COUNT(*) FROM collection WHERE user_id = ?", (boss.id,)).fetchone()[0] == 1
    assert con.execute("SELECT COUNT(*) FROM partner_runs").fetchone()[0] == 1
    assert auth.shares(con, boss.id) == [{"email": "amigo@teste.dev"}]
    assert (settings.data_dir / "youtube" / "client.json").exists()


def test_deleting_the_account_also_clears_the_old_pet_tables(settings):
    """As tabelas do bichinho ficam paradas no banco do cardline depois da virada: a conta excluída sai delas também."""
    from cardline import accounts

    con = db.connect(settings.db_path)
    con.executescript("""
        CREATE TABLE pets (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id));
        CREATE TABLE pet_gear (id INTEGER PRIMARY KEY, user_id INTEGER, pet_id INTEGER REFERENCES pets(id));
        CREATE TABLE pet_battles (id INTEGER PRIMARY KEY, a_user INTEGER, b_user INTEGER);
        CREATE TABLE idea_votes (idea_id INTEGER, user_id INTEGER);
    """)
    gone = auth.upsert_user(con, "x@teste.dev", "Xis").id
    stays = auth.upsert_user(con, "y@teste.dev", "Ípsilon").id
    for uid in (gone, stays):
        con.execute("INSERT INTO pets (id, user_id) VALUES (?, ?)", (uid, uid))
        con.execute("INSERT INTO pet_gear (user_id, pet_id) VALUES (?, ?)", (uid, uid))
        con.execute("INSERT INTO idea_votes VALUES (1, ?)", (uid,))
    con.execute("INSERT INTO pet_battles (a_user, b_user) VALUES (?, ?)", (gone, stays))
    con.commit()
    accounts.delete(settings, con, gone)
    for table in ("pets", "pet_gear", "idea_votes"):
        assert [r[0] for r in con.execute(f"SELECT user_id FROM {table}")] == [stays], table
    assert con.execute("SELECT COUNT(*) FROM pet_battles").fetchone()[0] == 0
