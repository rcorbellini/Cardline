import json
import re
import subprocess
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from cardline import auth, db, pipeline, plans
from cardline.config import Settings
from cardline.server import create_app
from cardline.video import ffmpeg_exe

pytestmark = pytest.mark.contas  # duas contas de verdade: o administrador e uma grátis


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)  # as pipelines só entram na fila
    return Settings(root=tmp_path, admin_email="dono@teste.dev")


@pytest.fixture
def videos(tmp_path):
    """Vídeos pequenos e diferentes (o mesmo vídeo não pode virar duas pipelines)."""
    def make(n):
        path = tmp_path / f"v{n}.mp4"
        subprocess.run([ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", f"testsrc=size=64x64:rate=10:duration=1",
                        "-pix_fmt", "yuv420p", "-metadata", f"title=v{n}", str(path)], check=True)
        return path.read_bytes()
    return make


def session(client, con, email):
    user = auth.upsert_user(con, email)
    token = auth.new_session(con, user.id)

    class As:
        id = user.id

        def __getattr__(self, method):
            return lambda url, **kw: getattr(client, method)(url, headers={"cookie": f"{auth.COOKIE}={token}"}, **kw)
    return As()


def test_free_plan_has_daily_limits_and_extra_pipelines_wait(settings, videos, monkeypatch):
    con = db.connect(settings.db_path)
    with TestClient(create_app(settings)) as client:
        boss, free = session(client, con, "dono@teste.dev"), session(client, con, "amigo@teste.dev")
        new = lambda who, n, kind="abertura", **q: who.post(  # noqa: E731
            "/api/runs", params={"filename": f"v{n}.mp4", "kind": kind, "partners": "true", **q}, content=videos(n))
        assert free.get("/api/quota").json()["limits"] == {"abertura": 2, "cadastro": 1, "lacrados": 1, "deck": 2, "atualizacao": 2}
        assert boss.get("/api/quota").json()["plan"] == "admin" and boss.get("/api/quota").json()["limits"] is None
        # abertura no grátis: só com a autorização para os parceiros
        r = free.post("/api/runs", params={"filename": "v0.mp4", "kind": "abertura"}, content=videos(0))
        assert r.status_code == 400 and "parceiros" in r.json()["detail"]
        first, second, third = (new(free, n).json() for n in (1, 2, 3))
        assert not first["held"] and not second["held"] and third["held"] and "Libera amanhã" in third["message"]
        assert new(free, 4, "cadastro").json()["held"] is False and new(free, 5, "cadastro").json()["held"] is True
        row = lambda run_id: con.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()  # noqa: E731
        assert row(third["id"])["status"] == "held" and row(third["id"])["released_at"] is None
        assert json.loads(row(first["id"])["options"])["partners"] is True
        assert free.get("/api/quota").json()["used"] == {"abertura": 2, "cadastro": 1, "lacrados": 0, "deck": 0, "atualizacao": 0}
        # aguardando: não roda de novo nem reprocessa; rodar agora só quando o limite liberar
        assert free.post(f"/api/runs/{third['id']}/rerun", json={}).status_code == 409
        assert free.post(f"/api/runs/{third['id']}/release").status_code == 429
        monkeypatch.setattr(plans, "today", lambda: "2099-01-01")  # outro dia
        assert free.post(f"/api/runs/{third['id']}/release").status_code == 200
        assert row(third["id"])["status"] == "queued" and row(third["id"])["released_at"]
        assert free.post(f"/api/runs/{third['id']}/release").status_code == 409  # já está na fila
        # o administrador não tem limite nem precisa autorizar
        monkeypatch.undo()
        for n in (10, 11, 12):
            assert boss.post("/api/runs", params={"filename": f"v{n}.mp4"}, content=videos(n)).json()["held"] is False


def test_the_free_plan_cannot_turn_on_the_ai_check(settings, videos):
    settings.verify_model = "qwen3.5:4b"  # com o modelo configurado, a conferência vem ligada por padrão
    con = db.connect(settings.db_path)
    with TestClient(create_app(settings)) as client:
        boss, free = session(client, con, "dono@teste.dev"), session(client, con, "amigo@teste.dev")
        assert free.get("/api/quota").json()["verify"] is False and boss.get("/api/quota").json()["verify"] is True

        def verify_option(who, n, **params):
            run_id = who.post("/api/runs", params={"filename": f"v{n}.mp4", "partners": "true", **params},
                              content=videos(n)).json()["id"]
            return json.loads(con.execute("SELECT options FROM runs WHERE id = ?", (run_id,)).fetchone()[0])["verify"]

        assert verify_option(free, 1, verify="true") is False  # nem pedindo (uma página antiga, a API)
        assert verify_option(free, 2) is False  # nem pelo padrão do servidor
        assert verify_option(boss, 3, verify="true") is True and verify_option(boss, 4) is True


def test_free_updates_are_limited_and_the_numbers_are_not_read_automatically(settings, monkeypatch):
    monkeypatch.setattr("cardline.server.refresh_prices", lambda s, codes, progress=None: {"sets": []})
    monkeypatch.setattr("cardline.sealed.refresh_prices", lambda *a, **k: 0)
    con = db.connect(settings.db_path)
    with TestClient(create_app(settings)) as client:
        free = session(client, con, "amigo@teste.dev")
        for _ in range(2):
            assert free.post("/api/tasks/prices").status_code == 200
            for _ in range(50):
                if not free.get("/api/tasks").json()["prices"]["running"]:
                    break
        r = free.post("/api/tasks/prices")
        assert r.status_code == 429 and "2 atualizações por dia" in r.json()["detail"]
        assert free.get("/api/quota").json()["used"]["atualizacao"] == 2


def test_admin_panel_and_partner_videos(settings, videos):
    con = db.connect(settings.db_path)
    with TestClient(create_app(settings)) as client:
        boss, free = session(client, con, "dono@teste.dev"), session(client, con, "amigo@teste.dev")
        shared = free.post("/api/runs", params={"filename": "a.mp4", "partners": "true"}, content=videos(1)).json()["id"]
        private = free.post("/api/runs", params={"filename": "b.mp4", "kind": "cadastro"}, content=videos(2)).json()["id"]
        for run_id in (shared, private):
            (pipeline.run_folder(settings, run_id) / "overlay.mp4").write_bytes(b"video")
        assert free.get("/api/admin/stats").status_code == 403  # o grátis não tem os painéis
        stats = boss.get("/api/admin/stats").json()
        assert [v["id"] for v in stats["partner_videos"]] == [shared] and stats["partner_videos"][0]["email"] == "amigo@teste.dev"
        assert {u["email"]: u["plan"] for u in stats["users"]} == {"dono@teste.dev": "admin", "amigo@teste.dev": "free"}
        assert boss.get(f"/runs/{shared}/overlay.mp4").content == b"video"  # liberado para os parceiros
        # o administrador vê qualquer conta como quem recebeu o compartilhamento: o vídeo com overlay, não o enviado
        assert boss.get(f"/runs/{private}/overlay.mp4").content == b"video"
        # o que o termo libera é o vídeo original, sem overlay nem narração
        video = stats["partner_videos"][0]
        assert video["video"] == f"/runs/{shared}/a.mp4" and video["terms"] == plans.terms_version()
        assert boss.get(video["video"]).content == (pipeline.run_folder(settings, shared) / "a.mp4").read_bytes()
        assert boss.get(f"/runs/{private}/b.mp4").status_code == 200  # o administrador abre o original de qualquer pipeline (a política diz)
        # cada conta tem a pasta dela no servidor
        assert pipeline.run_folder(settings, shared) == settings.runs_dir / f"u{free.id}" / str(shared)


def test_the_admin_makes_an_account_premium(settings, videos):
    con = db.connect(settings.db_path)
    with TestClient(create_app(settings)) as client:
        boss, free = session(client, con, "dono@teste.dev"), session(client, con, "amigo@teste.dev")
        assert free.patch(f"/api/admin/users/{free.id}", json={"plan": "premium"}).status_code == 403  # só o administrador
        assert boss.patch(f"/api/admin/users/{free.id}", json={"plan": "premium"}).json() == {"id": free.id, "plan": "premium"}
        quota = free.get("/api/quota").json()
        assert quota["name"] == "Premium" and quota["limits"] is None and quota["lists"] is None
        # por enquanto, o Premium não tem limite por dia: a terceira abertura do dia roda na hora
        held = [free.post("/api/runs", params={"filename": f"v{n}.mp4", "partners": "true"}, content=videos(n)).json()["held"]
                for n in (1, 2, 3)]
        assert held == [False, False, False]
        # a liberação para os parceiros continua obrigatória na abertura, e a página sabe disso pela quota
        assert quota["partners"] is True
        r = free.post("/api/runs", params={"filename": "v4.mp4"}, content=videos(4))
        assert r.status_code == 400 and "plano premium" in r.json()["detail"]
        assert {u["id"]: u["plan"] for u in boss.get("/api/admin/stats").json()["users"]}[free.id] == "premium"
        assert boss.patch(f"/api/admin/users/{free.id}", json={"plan": "free"}).json()["plan"] == "free"
        # o administrador não tem plano, e plano ou conta que não existe vira mensagem
        assert boss.patch(f"/api/admin/users/{boss.id}", json={"plan": "premium"}).status_code == 400
        assert boss.patch(f"/api/admin/users/{free.id}", json={"plan": "ouro"}).status_code == 400
        assert boss.patch("/api/admin/users/999", json={"plan": "premium"}).status_code == 404


def test_the_admin_opens_any_account_only_to_see_even_a_private_one(settings):
    con = db.connect(settings.db_path)
    with TestClient(create_app(settings)) as client:
        boss, free = session(client, con, "dono@teste.dev"), session(client, con, "amigo@teste.dev")
        other = session(client, con, "outro@teste.dev")
        handle = auth.get_user(con, free.id).handle
        auth.set_profile(con, free.id, public=False)
        assert {u["id"]: u["handle"] for u in boss.get("/api/admin/stats").json()["users"]}[free.id] == handle
        assert not auth.get_user(con, free.id).public  # o perfil é privado
        assert boss.get(f"/api/profiles/{handle}").json()["can_view"] is True
        assert other.get(f"/api/profiles/{handle}").json()["can_view"] is False  # os outros continuam de fora
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        view = {"X-Cardline-Owner": str(free.id)}
        assert client.get("/api/collection", headers=view).status_code == 200
        assert client.post("/api/lists", headers=view, json={"name": "x", "game": "lorcana"}).status_code == 403  # só ver
        client.cookies.set(auth.COOKIE, auth.new_session(con, other.id))
        assert client.get("/api/collection", headers=view).status_code == 403


def test_the_admin_runs_a_partner_video_again_in_any_account(settings, videos):
    con = db.connect(settings.db_path)
    with TestClient(create_app(settings)) as client:
        boss, free, partner = (session(client, con, e) for e in ("dono@teste.dev", "amigo@teste.dev", "parceiro@teste.dev"))
        shared = free.post("/api/runs", params={"filename": "minha-abertura.mp4", "partners": "true"},
                           content=videos(1)).json()["id"]
        private = boss.post("/api/runs", params={"filename": "b.mp4"}, content=videos(2)).json()["id"]
        new = lambda who, **body: who.post("/api/admin/partner-runs", json=body)  # noqa: E731
        assert new(free, source=shared).status_code == 403  # só o administrador
        assert new(boss, source=private).status_code == 404  # sem a liberação para os parceiros
        mine = new(boss, source=shared, narration=False).json()
        theirs = new(boss, source=shared, user_id=partner.id).json()
        assert mine["user_id"] == boss.id and theirs["user_id"] == partner.id
        again = new(boss, source=shared, user_id=partner.id)  # o mesmo vídeo entra uma vez em cada conta
        assert again.status_code == 409 and again.json()["detail"]["run_id"] == theirs["id"]
        row = con.execute("SELECT * FROM runs WHERE id = ?", (theirs["id"],)).fetchone()
        options = json.loads(row["options"])
        assert options["partner_video"] is True and options["partners"] is False and row["status"] == "queued"
        copy = pipeline.run_folder(settings, theirs["id"]) / "abertura-parceiro.mp4"
        assert copy.read_bytes() == (pipeline.run_folder(settings, shared) / "minha-abertura.mp4").read_bytes()
        assert partner.get("/api/quota").json()["used"]["abertura"] == 0  # não conta no limite do dia
        copies = boss.get("/api/admin/stats").json()["partner_videos"][0]["copies"]
        assert [(x["id"], x["mine"]) for x in copies] == [(mine["id"], True), (theirs["id"], False)]
        # o parceiro vê a pipeline dele sem nada de quem enviou, e as cartas não entram na coleção dele
        seen = partner.get(f"/api/runs/{theirs['id']}").json()
        assert seen["video_name"] == "abertura-parceiro.mp4" and "minha-abertura" not in json.dumps(seen)
        with pytest.raises(pipeline.Skip):
            pipeline.STEP_FUNCS["commit"](SimpleNamespace(options=options))


def test_the_partner_terms_are_public_and_each_run_keeps_the_version_it_accepted(settings, videos):
    con = db.connect(settings.db_path)
    with TestClient(create_app(settings)) as client:
        page = client.get("/termos")  # sem entrar: o termo é público
        version = plans.terms_version()
        assert page.status_code == 200 and "Termo de uso dos vídeos pelos perfis parceiros" in page.text
        year, month, day = map(int, re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", version).groups())
        months = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
                  "novembro", "dezembro"]
        assert f"Versão de {day} de {months[month - 1]} de {year}" in page.text  # a data do texto e a da versão
        boss, free = session(client, con, "dono@teste.dev"), session(client, con, "amigo@teste.dev")
        options = lambda r: json.loads(con.execute(  # noqa: E731
            "SELECT options FROM runs WHERE id = ?", (r.json()["id"],)).fetchone()[0])
        shared = options(free.post("/api/runs", params={"filename": "a.mp4", "partners": "true"}, content=videos(1)))
        assert shared["partners"] is True and shared["partners_terms"] == version
        mine = options(boss.post("/api/runs", params={"filename": "b.mp4"}, content=videos(2)))
        assert mine["partners"] is False and "partners_terms" not in mine


def test_the_privacy_policy_is_public_and_linked_from_the_entrance(settings):
    with TestClient(create_app(settings)) as client:
        page = client.get("/privacidade")  # sem entrar
        assert page.status_code == 200 and "Política de privacidade" in page.text
        assert "contato@cardline.com.br" in page.text and 'id="excluir"' in page.text  # como excluir os dados (a Meta pede)
        home = client.get("/").text  # a tela de entrada: o Google pede o link da política na página inicial
        assert 'href="/privacidade"' in home and 'href="/termos"' in home


def test_old_runs_move_to_the_owner_folder(settings, tmp_path):
    con = db.connect(settings.db_path)
    user = auth.upsert_user(con, "dono@teste.dev")
    video = tmp_path / "abertura.mp4"
    video.write_bytes(b"x")
    run_id = pipeline.create_run(settings, video, move=True)
    old = settings.runs_dir / str(run_id)  # como era antes das pastas por conta: runs/<id>
    pipeline.run_folder(settings, run_id).rename(old)
    (old / "scan.json").write_text(json.dumps({"video": f"runs/{run_id}/abertura.mp4", "cards": []}))
    with con:
        con.execute("UPDATE runs SET user_id = ?, dir = ?, video = ? WHERE id = ?",
                    (user.id, f"runs/{run_id}", f"runs/{run_id}/abertura.mp4", run_id))
    assert pipeline.move_to_owner_folders(settings) == 1
    new = settings.runs_dir / f"u{user.id}" / str(run_id)
    row = con.execute("SELECT dir, video FROM runs WHERE id = ?", (run_id,)).fetchone()
    assert not old.exists() and (new / "abertura.mp4").exists()
    assert row["dir"] == f"runs/u{user.id}/{run_id}" and row["video"] == f"runs/u{user.id}/{run_id}/abertura.mp4"
    assert json.loads((new / "scan.json").read_text())["video"] == row["video"]
    assert pipeline.move_to_owner_folders(settings) == 0  # de novo: nada a mover


def test_the_quota_tells_how_many_lists_the_account_has(settings):
    from cardline import lists
    con = db.connect(settings.db_path)
    user = auth.upsert_user(con, "amigo@teste.dev")
    assert plans.quota(con, settings, user)["lists_used"] == 0
    lists.create(con, user.id, "lorcana", "Uma", "colecao")
    assert plans.quota(con, settings, user)["lists_used"] == 1


def test_the_cardline_logo_in_the_video_only_comes_off_in_the_paid_plans(settings, videos):
    con = db.connect(settings.db_path)
    with TestClient(create_app(settings)) as client:
        boss, free = session(client, con, "dono@teste.dev"), session(client, con, "amigo@teste.dev")
        assert free.get("/api/quota").json()["brand_removable"] is False and boss.get("/api/quota").json()["brand_removable"] is True
        row = lambda run_id: json.loads(con.execute("SELECT options FROM runs WHERE id = ?", (run_id,)).fetchone()[0])  # noqa: E731
        # no grátis, pedir sem o logo não vale: ele fica
        made = free.post("/api/runs", params={"filename": "v1.mp4", "partners": "true", "brand": "false"}, content=videos(1)).json()["id"]
        assert "brand" not in row(made)
        assert free.patch(f"/api/runs/{made}", json={"brand": False}).status_code == 400
        # o administrador (e o premium) tiram, e a opção volta com "Com"
        ok = boss.post("/api/runs", params={"filename": "v2.mp4", "partners": "true", "brand": "false"}, content=videos(2)).json()["id"]
        assert row(ok)["brand"] is False
        with con:
            con.execute("UPDATE runs SET status = 'done' WHERE id = ?", (ok,))  # fora da fila, dá para editar
        assert boss.patch(f"/api/runs/{ok}", json={"brand": True}).status_code == 200 and "brand" not in row(ok)
