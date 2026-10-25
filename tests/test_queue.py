import sqlite3
import subprocess
import sys
import threading
import time

import pytest
from fastapi.testclient import TestClient

from cardline import auth, db, pipeline
from cardline.config import Settings
from cardline.server import Runner, create_app
from cardline.video import ffmpeg_exe

pytestmark = pytest.mark.contas  # o administrador e uma conta grátis, com sessões de verdade


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)  # as pipelines só entram na fila
    return Settings(root=tmp_path, admin_email="dono@teste.dev")


def video(tmp_path, n):
    path = tmp_path / f"v{n}.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "testsrc=size=64x64:rate=10:duration=1",
                    "-pix_fmt", "yuv420p", "-metadata", f"title=v{n}", str(path)], check=True)
    return path.read_bytes()


def session(client, con, email, name=None):
    user = auth.upsert_user(con, email, name)
    token = auth.new_session(con, user.id)

    class As:
        id = user.id

        def __getattr__(self, method):
            return lambda url, **kw: getattr(client, method)(url, headers={"cookie": f"{auth.COOKIE}={token}"}, **kw)
    return As()


def test_the_admin_reorders_the_queue_and_takes_a_pipeline_out(settings, tmp_path):
    con = db.connect(settings.db_path)
    with TestClient(create_app(settings)) as client:
        boss, friend = session(client, con, "dono@teste.dev", "Dono Silva"), session(client, con, "amigo@teste.dev", "Amigo Souza")
        new = lambda who, n: who.post("/api/runs", params={"filename": f"v{n}.mp4", "kind": "cadastro"},  # noqa: E731
                                      content=video(tmp_path, n)).json()["id"]
        a, b = new(boss, 1), new(friend, 2)
        c = new(boss, 3)
        q = boss.get("/api/admin/queue").json()
        assert [x["id"] for x in q["queued"]] == [a, b, c] and q["running"] == []
        assert q["queued"][1]["user"]["handle"] == "amigo" and "email" not in q["queued"][1]["user"]
        # a fila é do servidor: só o administrador vê e mexe
        assert friend.get("/api/admin/queue").status_code == 403
        assert friend.put("/api/admin/queue", json={"ids": [b, a, c]}).status_code == 403
        # a pessoa vê a vez dela contando as pipelines das outras contas
        assert friend.get(f"/api/runs/{b}").json()["queue_ahead"] == 1

        # a última vai para a frente; a que entra depois fica no fim
        assert [x["id"] for x in boss.put("/api/admin/queue", json={"ids": [c, a, b]}).json()["queued"]] == [c, a, b]
        d = new(boss, 4)  # (a conta grátis já usou o cadastro do dia)
        assert [r["id"] for r in pipeline.queue(con)] == [c, a, b, d]
        assert friend.get(f"/api/runs/{b}").json()["queue_ahead"] == 2
        # o Runner pega a que o administrador pôs na frente
        runner = Runner(settings)
        assert runner._claim(con)["id"] == c and runner.current == c
        assert con.execute("SELECT queue_pos FROM runs WHERE id = ?", (c,)).fetchone()[0] is None  # rodando de novo, entra no fim
        # a que já saiu da fila não sai pelo "tirar": só parando
        assert not runner.dequeue(c, "x")
        with con:  # o processo dela começou
            con.execute("UPDATE runs SET status = 'running' WHERE id = ?", (c,))

        # tirar da fila: fica interrompida, e o dono de outra conta fica sabendo
        assert [x["id"] for x in boss.delete(f"/api/admin/queue/{b}").json()["queued"]] == [a, d]
        run = con.execute("SELECT status, error FROM runs WHERE id = ?", (b,)).fetchone()
        assert tuple(run) == ("interrupted", "Tirada da fila pelo administrador.")
        assert any("tirou a pipeline" in n["text"] for n in friend.get("/api/notifications").json()["items"])
        assert boss.delete(f"/api/admin/queue/{b}").status_code == 409
        # "Continuar" põe de volta, no fim da fila
        assert friend.post(f"/api/runs/{b}/rerun", json={}).status_code == 200
        assert [r["id"] for r in pipeline.queue(con)][-1] == b
        # parar o que não está rodando não faz nada
        assert boss.post(f"/api/admin/queue/{a}/stop").status_code == 409


def test_stopping_the_running_pipeline_kills_its_process_and_leaves_it_interrupted(tmp_path, monkeypatch):
    settings = Settings(root=tmp_path)
    con = db.connect(settings.db_path)
    (tmp_path / "runs" / "1").mkdir(parents=True)
    with con:
        con.execute("INSERT INTO runs(id, kind, video, video_name, video_sha1, dir, status, options, created_at)"
                    " VALUES (1, 'cadastro', 'v.mp4', 'v.mp4', 'x', 'runs/1', 'queued', '{}', '2026-10-01')")
    # no lugar do `cardline run`: um processo que se marca rodando, abre um filho (o ffmpeg) e espera
    child = tmp_path / "child.pid"
    script = (f"import sqlite3, subprocess, sys, time, os\n"
              f"c = sqlite3.connect({str(settings.db_path)!r})\n"
              f"c.execute(\"UPDATE runs SET status = 'running', step = 'scan', pid = ? WHERE id = 1\", (os.getpid(),)); c.commit()\n"
              f"p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
              f"open({str(child)!r}, 'w').write(str(p.pid))\n"
              f"time.sleep(60)\n")
    real = subprocess.Popen
    monkeypatch.setattr("cardline.server.subprocess.Popen",
                        lambda args, **kw: real([sys.executable, "-c", script], **kw))
    runner = Runner(settings)
    threading.Thread(target=runner._loop, daemon=True).start()
    for _ in range(100):
        if child.exists() and child.read_text():
            break
        time.sleep(0.1)
    assert runner.stop(1)
    status, error, step = con.execute("SELECT status, error, resume_from FROM runs WHERE id = 1").fetchone()
    assert (status, error, step) == ("interrupted", "Parada pelo administrador.", "scan")
    # o filho foi junto (o grupo de processos inteiro)
    pid = int(child.read_text())
    for _ in range(50):
        try:
            with open(f"/proc/{pid}/stat") as f:
                if f.read().split()[2] == "Z":
                    break
        except FileNotFoundError:
            break
        time.sleep(0.1)
    else:
        pytest.fail("o processo filho continuou rodando")
    assert not runner.stop(1) and runner.current is None


def test_the_queue_order_is_added_to_an_old_database(tmp_path):
    """Migração 42: o banco de antes ganha a vez na fila escolhida pelo administrador (vazia: pela ordem de entrada)."""
    path = tmp_path / "old.db"
    con = db.connect(path)
    with con:
        con.execute("INSERT INTO runs(id, kind, video, video_name, video_sha1, dir, status, options, created_at)"
                    " VALUES (1, 'cadastro', 'v.mp4', 'v.mp4', 'x', 'runs/1', 'queued', '{}', '2026-10-01')")
    con.execute("ALTER TABLE runs DROP COLUMN queue_pos")
    con.execute("PRAGMA user_version = 41")
    con.commit()
    con.close()
    con = db.connect(path)
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION
    assert [r["id"] for r in pipeline.queue(con)] == [1]
    assert isinstance(con, sqlite3.Connection)
