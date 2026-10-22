"""As etapas de dentro de um passo da pipeline: cada uma com a barra e o tempo dela na página, a barra do passo que não zera, e o
recomeço da identificação num ponto guardado, sem ler o vídeo de novo."""
import json
import sqlite3

import pytest
from fastapi.testclient import TestClient

from cardline import db, pipeline, resume
from cardline.config import Settings
from cardline.pipeline import run_folder


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    return Settings(root=tmp_path)


@pytest.fixture
def run_id(settings, tmp_path):
    video = tmp_path / "pilha.mp4"
    video.write_bytes(b"um video")
    return pipeline.create_run(settings, video, kind="cadastro", game="magic", video_mode="pilha")


@pytest.fixture
def quiet_steps(monkeypatch):
    """Os passos depois da identificação não fazem nada (o teste é dela)."""
    funcs = dict(pipeline.STEP_FUNCS)
    for name in pipeline.STEP_NAMES:
        if name != "scan":
            funcs[name] = lambda ctx: "ok"
    monkeypatch.setattr(pipeline, "STEP_FUNCS", funcs)
    return funcs


def parts_of(settings, run_id, step="scan"):
    row = db.connect(settings.db_path).execute("SELECT parts FROM run_steps WHERE run_id = ? AND name = ?", (run_id, step)).fetchone()
    return json.loads(row["parts"]) if row["parts"] else None


def test_each_part_of_a_step_has_its_own_bar_and_the_step_bar_never_goes_back(settings, run_id, quiet_steps, monkeypatch):
    clock = iter(range(10_000))
    monkeypatch.setattr(pipeline.time, "monotonic", lambda: next(clock))  # sem a espera de 0,33 s entre as gravações
    seen = []

    def bar():
        return db.connect(settings.db_path).execute("SELECT progress FROM runs WHERE id = ?", (run_id,)).fetchone()[0]

    def scan(ctx):
        ctx.plan([("frames", "os quadros"), ("pile_place", "o lugar da pilha"), ("footer_stage", "o rodapé")])
        ctx.start("frames", "os quadros")
        for f in (0.0, 0.5, 1.0):
            ctx.progress(f, f"quadros {f}")
            seen.append(bar())
        assert parts_of(settings, run_id)[0]["progress"] == 1.0
        ctx.start("pile_place", "o lugar da pilha")
        ctx.progress(0.5, "pilha")
        seen.append(bar())
        ctx.skip("footer_stage")
        seen.append(bar())
        ctx.end()
        return "ok"

    quiet_steps["scan"] = scan
    assert pipeline.execute(settings, run_id)
    assert seen == sorted(seen) and seen[-1] < 1.0  # a barra do passo só anda
    assert seen[2] == pytest.approx(50 / 56, abs=1e-3)  # sem histórico (`PART_WEIGHTS`): os quadros pesam 50, o lugar 1 e o rodapé 5
    parts = parts_of(settings, run_id)
    assert [(x["key"], x["status"]) for x in parts] == [("frames", "done"), ("pile_place", "done"), ("footer_stage", "skipped")]
    assert all(x["started_at"] and x["finished_at"] for x in parts if x["status"] == "done")
    # a ligação: as etapas descem na pipeline da página
    from cardline.server import create_app

    with TestClient(create_app(settings)) as client:
        step = next(x for x in client.get(f"/api/runs/{run_id}").json()["steps"] if x["name"] == "scan")
    assert [x["label"] for x in step["parts"]] == ["os quadros", "o lugar da pilha", "o rodapé"]
    # rodar de novo daqui começa as etapas do zero
    quiet_steps["scan"] = lambda ctx: "sem etapas"
    pipeline.execute(settings, run_id, "scan")
    assert parts_of(settings, run_id) is None


def test_the_step_bar_follows_the_time_each_part_took_before(settings, run_id):
    con = db.connect(settings.db_path)
    run = con.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    assert pipeline.part_weights(con, run, "scan", ["frames", "write"]) == {"frames": 50.0, "write": 1.0}  # sem histórico
    old = settings.root / "antes.mp4"
    old.write_bytes(b"outro video")
    before = pipeline.create_run(settings, old, kind="cadastro", game="magic")
    parts = [{"key": "frames", "status": "done", "started_at": "2026-10-22T10:00:00-03:00", "finished_at": "2026-10-22T10:20:00-03:00"},
             {"key": "write", "status": "done", "started_at": "2026-10-22T10:20:00-03:00", "finished_at": "2026-10-22T10:20:02-03:00"}]
    with con:
        con.execute("UPDATE run_steps SET parts = ? WHERE run_id = ? AND name = 'scan'", (json.dumps(parts), before))
    assert pipeline.part_weights(con, run, "scan", ["frames", "write", "ends"]) == {"frames": 1200.0, "write": 2.0, "ends": 1.0}


def saved_point(settings, run_id, key="events", label="as cópias pelo jeito de gravar"):
    """Um ponto de recomeço guardado para as entradas de agora da pipeline (o estado em si não importa aqui)."""
    con = db.connect(settings.db_path)
    run = con.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    given = pipeline.scan_inputs(settings, run)
    folder = resume.state_dir(given["run_dir"])
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{key}.pkl").write_bytes(b"estado")
    fp = resume.fingerprint(given["video"], given["kind"], given["game"], given["mode"], given["set_codes"], given["extra_sets"],
                            given["skip_sets"], given["detected"])
    resume.write_meta(given["run_dir"], key, label, 2, fp, "2026-10-22T12:00:00-03:00")


def test_the_scan_starts_again_from_a_saved_point_only_when_it_holds(settings, run_id, quiet_steps, monkeypatch):
    from cardline import scan

    asked = {}

    def fake_scan_video(settings, video, run_dir, set_codes, progress, kind, game, **kw):
        asked.update(kw)
        result = {"recorded_at": None, "cards": [], "sets": ["mtg-aaa"], "unsure": []}
        (run_dir / "scan.json").write_text(json.dumps({**result, "scanned_at": "x", "duration": 1.0}))
        return result

    monkeypatch.setattr(scan, "scan_video", fake_scan_video)
    with db.connect(settings.db_path) as con:
        con.execute("UPDATE runs SET status = 'done' WHERE id = ?", (run_id,))
    with pytest.raises(ValueError, match="identificação inteira"):  # nada guardado ainda
        pipeline.enqueue(settings, run_id, "scan:events")
    saved_point(settings, run_id)
    assert pipeline.scan_resume_points(settings, db.connect(settings.db_path).execute("SELECT * FROM runs WHERE id = ?", (run_id,)
                                                                                       ).fetchone()) == [("events", "as cópias pelo jeito de gravar")]
    with pytest.raises(ValueError, match="identificação inteira"):  # só os pontos guardados
        pipeline.enqueue(settings, run_id, "scan:assemble")
    pipeline.enqueue(settings, run_id, "scan:events")
    assert pipeline.execute(settings, run_id)
    assert asked["resume"] == "events" and asked["stages"] is not None and asked["mode"] == "pilha"
    # outro jeito de gravar: o guardado não vale mais
    pipeline.update_video_mode(settings, run_id, "mesa")
    with pytest.raises(ValueError, match="identificação inteira"):
        pipeline.enqueue(settings, run_id, "scan:events")
    # a página mostra os pontos de onde dá para recomeçar
    pipeline.update_video_mode(settings, run_id, "pilha")
    from cardline.server import create_app

    with TestClient(create_app(settings)) as client:
        got = client.get(f"/api/runs/{run_id}").json()
    assert got["resume_points"] == [{"value": "scan:events", "label": "as cópias pelo jeito de gravar"}]


def test_a_scan_that_breaks_after_a_saved_point_continues_from_it(settings, run_id, quiet_steps, monkeypatch):
    from cardline import scan

    def broken(*a, **kw):
        raise RuntimeError("sem memória")

    monkeypatch.setattr(scan, "scan_video", broken)
    saved_point(settings, run_id)
    assert not pipeline.execute(settings, run_id)
    run = db.connect(settings.db_path).execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    assert run["resume_from"] == "scan:events"  # "Continuar" não lê o vídeo de novo
    # sem o ponto guardado, a identificação recomeça inteira
    (resume.state_dir(run_folder(settings, run_id)) / "events.json").unlink()
    assert not pipeline.execute(settings, run_id, "scan")
    assert db.connect(settings.db_path).execute("SELECT resume_from FROM runs WHERE id = ?", (run_id,)).fetchone()[0] == "scan"


def test_the_parts_of_each_step_are_kept_in_an_old_database(tmp_path):
    """Migração 41: o banco de antes ganha as etapas de dentro de cada passo (vazias nos passos de antes)."""
    path = tmp_path / "old.db"
    con = db.connect(path)
    with con:
        con.execute("INSERT INTO runs(id, kind, video, video_name, video_sha1, dir, status, options, created_at)"
                    " VALUES (1, 'cadastro', 'v.mp4', 'v.mp4', 'x', 'runs/1', 'done', '{}', '2026-10-01')")
        con.execute("INSERT INTO run_steps(run_id, name, status) VALUES (1, 'scan', 'done')")
    con.execute("ALTER TABLE run_steps DROP COLUMN parts")
    con.execute("PRAGMA user_version = 40")
    con.commit()
    con.close()
    con = db.connect(path)
    assert con.execute("PRAGMA user_version").fetchone()[0] == db.SCHEMA_VERSION
    assert tuple(con.execute("SELECT status, parts FROM run_steps").fetchone()) == ("done", None)
    assert isinstance(con, sqlite3.Connection)
