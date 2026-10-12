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
        assert private == {"handle": "dono", "public": False, "can_view": False, "own": False, "logged_in": False}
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
        assert client.patch("/api/profile", json={"public": False}).json() == {"handle": "dono", "public": False}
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
