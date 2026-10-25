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


def test_the_profile_address_comes_from_the_first_name_never_the_email(settings):
    con = db.connect(settings.db_path)
    assert auth.upsert_user(con, "rafael.x@gmail.com", "Rafael Corbellini").handle == "rafael"
    assert auth.upsert_user(con, "outro@gmail.com", "Rafael Souza").handle == "rafael2"
    assert auth.upsert_user(con, "semnome@gmail.com").handle == "colecionador"
    assert auth.upsert_user(con, "a@gmail.com", "Admin").handle == "admin2"  # reservado
    assert auth.upsert_user(con, "jo@gmail.com", "Jô Ângelo").handle == "jo-angelo"
    uid = auth.by_email(con, "semnome@gmail.com").id
    with pytest.raises(ValueError, match="outra pessoa"):
        auth.set_profile(con, uid, handle="Rafael")
    for bad in ("ab", "com espaço", "admin", "-x-"):
        with pytest.raises(ValueError):
            auth.set_profile(con, uid, handle=bad)
    auth.set_profile(con, uid, handle="@Meu_Perfil", public=True)
    me = auth.get_user(con, uid)
    assert me.handle == "meu_perfil" and me.public


def test_public_profile_is_open_to_view_and_private_explains_how_to_get_in(settings):
    con = db.connect(settings.db_path)
    owner = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    auth.set_profile(con, owner.id, public=False)
    video = settings.root / "abertura.mp4"
    video.write_bytes(b"x")
    run_id = pipeline.create_run(settings, video, user_id=owner.id)
    folder = pipeline.run_folder(settings, run_id)
    for name in ("overlay.mp4", "pipeline.log", "abertura.mp4"):
        (folder / name).write_bytes(b"conteudo")
    with TestClient(create_app(settings)) as client:
        view = {"X-Cardline-Owner": str(owner.id)}
        assert client.get("/@dono").text.startswith("<!doctype html>")
        private = client.get("/api/profiles/dono").json()
        assert private == {"handle": "dono", "public": False, "can_view": False, "own": False, "logged_in": False,
                           "follow": None, "follows_me": False}
        assert client.get("/api/runs", headers=view).status_code == 401
        assert client.get(f"/runs/{run_id}/overlay.mp4").status_code == 404
        auth.set_profile(con, owner.id, public=True)
        public = client.get("/api/profiles/DONO").json()
        assert public["can_view"] and public["name"] == "Dono Silva" and "email" not in public
        assert [r["id"] for r in client.get("/api/runs", headers=view).json()] == [run_id]
        detail = client.get(f"/api/runs/{run_id}", headers=view).json()
        assert "log" not in detail and "error_full" not in detail  # o log (caminhos do servidor) é só do dono
        assert client.get("/api/collection", headers=view).status_code == 200
        assert client.get("/api/meta", headers=view).status_code == 200
        assert client.get("/api/cards/nao-existe/prices", headers=view).status_code == 404  # o gráfico da carta abre
        assert client.get("/api/jobs", headers=view).status_code == 401  # só o que a página do perfil usa
        assert client.delete(f"/api/runs/{run_id}", headers=view).status_code == 401
        assert client.get(f"/runs/{run_id}/overlay.mp4").content == b"conteudo"
        assert client.get(f"/runs/{run_id}/pipeline.log").status_code == 404  # o log e o vídeo enviado, não
        assert client.get(f"/runs/{run_id}/abertura.mp4").status_code == 404
        assert client.get("/api/profiles/ninguem").status_code == 404
        # o dono, logado, vê tudo dele (inclusive o log)
        client.cookies.set(auth.COOKIE, auth.new_session(con, owner.id))
        assert client.get("/api/profiles/dono").json()["own"] is True
        assert "log" in client.get(f"/api/runs/{run_id}").json()
        assert client.get(f"/runs/{run_id}/pipeline.log").status_code == 200
        assert client.patch("/api/profile", json={"public": False}).json() == {"handle": "dono", "public": False, "name": "Dono Silva",
                                                                               "ranked": False}
        assert client.patch("/api/profile", json={"handle": "a b"}).status_code == 400


def test_the_profile_page_says_whose_profile_it_is_even_with_an_encoded_at(settings):
    con = db.connect(settings.db_path)
    auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    with TestClient(create_app(settings)) as client:
        for path in ("/@dono", "/%40dono"):  # "@" vira "%40" quando o link passa por alguns aplicativos
            page = client.get(path)
            assert page.status_code == 200 and '<body data-profile="dono">' in page.text
        assert 'data-profile="&lt;x&gt;"' in client.get("/@<x>").text  # escapado
        assert "data-profile" not in client.get("/").text


def test_whoever_is_logged_in_goes_to_their_own_address(settings):
    con = db.connect(settings.db_path)
    owner = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    with TestClient(create_app(settings)) as client:
        entrance = client.get("/")  # sem entrar: a página de entrada
        assert entrance.status_code == 200 and "data-profile" not in entrance.text
        client.cookies.set(auth.COOKIE, auth.new_session(con, owner.id))
        home = client.get("/", follow_redirects=False)
        assert home.status_code == 302 and home.headers["location"] == "/@dono"  # o navegador leva o #/pipelines junto
        assert home.headers["cache-control"] == "private, no-cache"  # nunca num cache compartilhado
        assert client.get("/?login_erro=x", follow_redirects=False).headers["location"] == "/@dono?login_erro=x"
        assert client.head("/", follow_redirects=False).status_code == 302
        page = client.get("/")
        assert page.status_code == 200 and '<body data-profile="dono">' in page.text


def png(size, color="red", mode="RGB") -> bytes:
    import io

    from PIL import Image

    out = io.BytesIO()
    Image.new(mode, size, color).save(out, "PNG")
    return out.getvalue()


def test_the_profile_photo_sent_in_cardline_takes_the_place_of_the_google_one(settings):
    import io

    from PIL import Image

    con = db.connect(settings.db_path)
    owner = auth.upsert_user(con, "dono@teste.dev", "Dono Silva", "https://google/foto.jpg")
    other = auth.upsert_user(con, "amigo@teste.dev", "Amigo Souza")
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, owner.id))
        assert client.put("/api/profile/photo", content=b"nao e imagem").status_code == 400
        assert client.put("/api/profile/photo", content=b"x" * (8 * 1024 * 1024 + 1)).status_code == 413
        sent = client.put("/api/profile/photo", content=png((600, 300), (0, 0, 0, 0), "RGBA")).json()
        assert sent["photo"] and sent["picture"].startswith(f"/fotos/{owner.id}/")
        me = client.get("/api/auth/me").json()["user"]
        assert me["picture"] == sent["picture"] and me["photo"]
        img = client.get(sent["picture"])  # aberta (aparece no perfil público), em cache: o nome muda a cada foto
        assert img.status_code == 200 and "immutable" in img.headers["cache-control"]
        photo = Image.open(io.BytesIO(img.content))
        assert photo.size == (auth.PHOTO_SIDE, auth.PHOTO_SIDE) and photo.getpixel((200, 200)) == (255, 255, 255)
        # entrar de novo com o Google não troca a foto enviada
        auth.upsert_user(con, "dono@teste.dev", "Dono Silva", "https://google/outra.jpg")
        assert auth.get_user(con, owner.id).picture == sent["picture"]
        newer = client.put("/api/profile/photo", content=png((100, 100))).json()["picture"]
        assert client.get(sent["picture"]).status_code == 404  # só a foto atual fica guardada
        assert len(list(auth.account_dir(settings, "fotos", owner.id).iterdir())) == 1
        assert client.get(f"/fotos/{other.id}/{newer.rsplit('/', 1)[1]}").status_code == 404
        assert client.get(f"/fotos/{owner.id}/..%2F..%2Fcardline.db").status_code == 404
        back = client.delete("/api/profile/photo").json()
        assert back == {"picture": "https://google/outra.jpg", "photo": False}
        assert client.get(newer).status_code == 404


def test_old_database_gets_the_profile_photo_column(tmp_path):
    import sqlite3

    path = tmp_path / "antigo.db"
    old = sqlite3.connect(path)
    old.execute("CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL UNIQUE, plan TEXT NOT NULL"
                " DEFAULT 'free', handle TEXT, public INTEGER NOT NULL DEFAULT 0, name TEXT, picture TEXT,"
                " created_at TEXT NOT NULL, last_login TEXT, prefs TEXT)")
    old.execute("INSERT INTO users(email, name, picture, created_at) VALUES ('a@teste.dev', 'A', 'https://g/a.jpg', '2026-10-13')")
    old.execute("PRAGMA user_version = 22")
    old.commit()
    old.close()
    con = db.connect(path)
    user = auth.by_email(con, "a@teste.dev")
    assert user.picture == "https://g/a.jpg" and not user.photo


def test_the_visible_name_is_edited_and_the_google_login_does_not_undo_it(settings):
    con = db.connect(settings.db_path)
    owner = auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, owner.id))
        assert client.patch("/api/profile", json={"name": "  Rafa   Colecionador "}).json()["name"] == "Rafa Colecionador"
        assert client.patch("/api/profile", json={"name": "   "}).status_code == 400
        assert client.patch("/api/profile", json={"name": "x" * 61}).status_code == 400
    assert auth.upsert_user(con, "dono@teste.dev", "Dono Silva").name == "Rafa Colecionador"  # entrar de novo não troca


def test_the_admin_sees_the_last_access_and_the_schema_29_migrates(settings):
    con = db.connect(settings.db_path)
    boss = auth.upsert_user(con, "dono@teste.dev", "Dono")
    with con:
        con.execute("UPDATE users SET last_seen = '2026-01-01T10:00:00' WHERE id = ?", (boss.id,))
    token = auth.new_session(con, boss.id)
    auth.session_user(con, token)  # usar o site renova o último acesso
    assert con.execute("SELECT last_seen FROM users WHERE id = ?", (boss.id,)).fetchone()[0] > "2026-01-01T10:00:00"
    # um banco do esquema 28: sem as colunas novas, o último acesso parte do último login
    with con:
        con.execute("ALTER TABLE users DROP COLUMN last_seen")
        con.execute("ALTER TABLE users DROP COLUMN name_edited")
        con.execute("PRAGMA user_version = 28")
    con = db.connect(settings.db_path)
    row = con.execute("SELECT last_seen, last_login, name_edited FROM users WHERE id = ?", (boss.id,)).fetchone()
    assert row["last_seen"] == row["last_login"] and row["name_edited"] == 0


def test_a_new_account_is_public_even_in_a_migrated_database(settings):
    con = db.connect(settings.db_path)
    # o banco que passou pela migração 14 tem a coluna com DEFAULT 0 (o SQLite não troca o padrão depois)
    with con:
        con.execute("ALTER TABLE users DROP COLUMN public")
        con.execute("ALTER TABLE users ADD COLUMN public INTEGER NOT NULL DEFAULT 0")
    user = auth.upsert_user(con, "novo@teste.dev", "Novo")
    assert user.public and auth.is_public(con, user.id)
