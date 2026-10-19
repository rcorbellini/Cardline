"""Detectar foil: o passo opcional que sugere, pelo brilho no vídeo, quais cartas parecem foil. Só sugere: a pessoa confirma."""
import json
import subprocess

import numpy as np
import pytest
from fastapi.testclient import TestClient

from cardline import db, foilvision, pipeline
from cardline.collection import foil_hints, load_scan, save_scan
from cardline.config import Settings
from cardline.pipeline import RunContext, run_folder
from cardline.server import create_app
from cardline.video import ffmpeg_exe

QUAD = [[0.1, 0.1], [0.6, 0.1], [0.6, 0.9], [0.1, 0.9]]


def card(n: int, t: float, **extra) -> dict:
    return {"uid": f"{n:02d}", "card_id": f"crd_{n}", "set": "1", "number": str(n), "name": f"Carta {n}", "version": None,
            "rarity": "rare", "foil": False, "foil_reason": None, "t": t, "t_end": t + 1.0, "quad": QUAD, "crop": None,
            "pack": None, "slot": n, **extra}


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-19"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-19"))
    return Settings(root=tmp_path)


@pytest.fixture
def video(tmp_path):
    path = tmp_path / "mesa.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "testsrc=size=128x96:rate=10:duration=4",
                    "-pix_fmt", "yuv420p", str(path)], check=True)
    return path


def other_video(settings, video, tail: bytes):
    """O mesmo vídeo com outro sha1 (o cardline não aceita o mesmo vídeo duas vezes)."""
    other = settings.root / f"v{tail.hex()}.mp4"
    other.write_bytes(video.read_bytes() + tail)
    return other


def new_run(settings, video, **kw):
    run_id = pipeline.create_run(settings, video, kind="cadastro", game="magic", detect_foil=True, **kw)
    cards = [card(1, 0.5), card(2, 2.0), card(3, 3.0, foil=True, foil_reason="manual")]
    save_scan(run_folder(settings, run_id), {"kind": "cadastro", "game": "magic", "duration": 4.0, "sets": ["1"],
                                             "scanned_at": "2026-10-19T12:00:00-03:00", "analysis_fps": 10, "cards": cards})
    con = db.connect(settings.db_path)
    with con:
        con.executemany("INSERT INTO cards(id, set_code, number, name, rarity, usd, usd_foil) VALUES (?, '1', ?, ?, 'rare', 1.0, 5.0)",
                        [(c["card_id"], c["number"], c["name"]) for c in cards])
        con.execute("UPDATE runs SET status = 'done' WHERE id = ?", (run_id,))
        con.execute("UPDATE run_steps SET status = 'done' WHERE run_id = ?", (run_id,))
    return run_id


def test_each_card_is_cropped_from_a_few_frames_of_its_own_interval(video):
    scan = {"analysis_fps": 10, "cards": [card(1, 0.5), card(2, 2.0, t_end=2.05)]}  # a 2ª passa rápido demais
    crops = foilvision.card_crops(video, scan)
    assert set(crops) == {"01", "02"}
    assert 1 < len(crops["01"]) <= foilvision.FRAMES_PER_CARD and len(crops["02"]) == 1  # o quadro mais próximo
    h, w = crops["01"][0].shape[:2]
    assert abs(w / h - (0.5 * 128) / (0.8 * 96)) < 0.02  # a caixa do quadrilátero (0,5 x 0,8 do quadro de 128 x 96)


def test_the_score_of_a_card_is_the_mean_of_its_frames(video, monkeypatch):
    monkeypatch.setattr(foilvision, "score_images", lambda images: [float(i) for i in range(len(images))])
    scores = foilvision.score_cards(video, {"analysis_fps": 10, "cards": [card(1, 0.5), card(2, 2.0)]})
    assert set(scores) == {"01", "02"} and scores["01"] != scores["02"]


def test_the_step_scores_the_cards_and_only_suggests_those_without_a_finish(settings, video, monkeypatch):
    run_id = new_run(settings, video)
    monkeypatch.setattr(foilvision, "score_cards", lambda path, scan, progress=None: {"01": 0.04, "02": 0.001, "03": 0.05})
    con = db.connect(settings.db_path)
    message = pipeline._foil(RunContext(settings, con, run_id))
    assert message.startswith("1 parece foil")
    scan = load_scan(run_folder(settings, run_id))
    assert [c["foil_score"] for c in scan["cards"]] == [0.04, 0.001, 0.05]
    # a 3ª tem nota alta, mas a pessoa já disse o acabamento: não vira sugestão; e nada muda sozinho
    assert [c["uid"] for c in foil_hints(scan)] == ["01"]
    assert not any(c["foil"] for c in scan["cards"][:2])


def test_the_step_is_skipped_when_off_or_when_the_model_is_missing(settings, video, monkeypatch):
    off = pipeline.create_run(settings, video, kind="cadastro", game="magic")
    con = db.connect(settings.db_path)
    with pytest.raises(pipeline.Skip, match="desligada"):
        pipeline._foil(RunContext(settings, con, off))

    def missing(path, scan, progress=None):
        raise foilvision.Unavailable("falta instalar o extra foil")

    monkeypatch.setattr(foilvision, "score_cards", missing)
    run_id = new_run(settings, other_video(settings, video, b"\0"))
    with pytest.raises(pipeline.Skip, match="extra foil"):
        pipeline._foil(RunContext(settings, con, run_id))


def test_lorcana_openings_and_sealed_runs_have_no_foil_step(settings, video):
    assert "foil" not in pipeline.steps_for("lacrados") and "foil" in pipeline.steps_for("cadastro")
    run_id = pipeline.create_run(settings, other_video(settings, video, b"\2"), kind="abertura", game="lorcana",
                                 detect_foil=True)
    con = db.connect(settings.db_path)
    with pytest.raises(pipeline.Skip, match="estrutura"):
        pipeline._foil(RunContext(settings, con, run_id))
    with pytest.raises(ValueError, match="estrutura"):
        pipeline.update_detect_foil(settings, run_id, True)


def test_the_page_lists_the_suggestions_and_the_answer_decides_the_finish(settings, video, monkeypatch):
    run_id = new_run(settings, video)
    monkeypatch.setattr(foilvision, "score_cards", lambda path, scan, progress=None: {"01": 0.04, "02": 0.04, "03": 0.0})
    pipeline._foil(RunContext(settings, db.connect(settings.db_path), run_id))
    with TestClient(create_app(settings)) as client:
        detail = client.get(f"/api/runs/{run_id}").json()
        assert [h["uid"] for h in detail["foil_hints"]] == ["01", "02"] and detail["unsure"] == 2
        assert client.get("/api/runs").json()[0]["unsure"] == 2  # a lista de pipelines avisa
        # "Marcar como foil": vira foil, o preço muda e a pipeline fica para reprocessar
        assert client.patch(f"/api/runs/{run_id}/cards/01", json={"foil": True}).status_code == 200
        # "Não é": fica sem foil, e a sugestão não volta
        assert client.patch(f"/api/runs/{run_id}/cards/02", json={"foil": False}).status_code == 200
        detail = client.get(f"/api/runs/{run_id}").json()
        assert detail["foil_hints"] == [] and detail["unsure"] == 0 and detail["status"] == "stale"
        scan = load_scan(run_folder(settings, run_id))
        assert [(c["foil"], c["foil_reason"]) for c in scan["cards"][:2]] == [(True, "manual"), (False, "manual")]
        assert scan["cards"][1]["foil_score"] == 0.04  # a nota fica: é o dado para ajustar o limiar depois


def test_turning_it_on_later_goes_stale_and_turning_it_off_clears_the_suggestions(settings, video, monkeypatch):
    run_id = pipeline.create_run(settings, video, kind="cadastro", game="magic")
    folder = run_folder(settings, run_id)
    save_scan(folder, {"kind": "cadastro", "game": "magic", "duration": 4.0, "sets": ["1"], "analysis_fps": 10,
                       "scanned_at": "2026-10-19T12:00:00-03:00", "cards": [card(1, 0.5, foil_score=0.09)],
                       "foil_scan": {"threshold": 0.025}})
    con = db.connect(settings.db_path)
    with con:
        con.execute("INSERT INTO cards(id, set_code, number, name, rarity, usd, usd_foil) VALUES ('crd_1', '1', '1', 'Carta 1', 'rare', 1.0, 5.0)")
        con.execute("UPDATE runs SET status = 'done' WHERE id = ?", (run_id,))
        con.execute("UPDATE run_steps SET status = 'done' WHERE run_id = ?", (run_id,))
    with TestClient(create_app(settings)) as client:
        assert client.patch(f"/api/runs/{run_id}", json={"detect_foil": True}).status_code == 200
        detail = client.get(f"/api/runs/{run_id}").json()
        assert detail["options"]["detect_foil"] is True and detail["status"] == "stale" and detail["resume_from"] == "foil"
        assert client.patch(f"/api/runs/{run_id}", json={"detect_foil": False}).status_code == 200
        detail = client.get(f"/api/runs/{run_id}").json()
        assert detail["foil_hints"] == [] and "foil_score" not in load_scan(folder)["cards"][0]
        assert detail["status"] == "done" and next(s for s in detail["steps"] if s["name"] == "foil")["status"] == "skipped"
        sealed = pipeline.create_run(settings, other_video(settings, video, b"\1"), kind="lacrados")
        with con:
            con.execute("UPDATE runs SET status = 'done' WHERE id = ?", (sealed,))
        assert client.patch(f"/api/runs/{sealed}", json={"detect_foil": True}).status_code == 400  # selados não têm cartas


def test_the_option_is_kept_for_the_next_pipeline(settings, video):
    options = json.loads(db.connect(settings.db_path).execute(
        "SELECT options FROM runs WHERE id = ?", (new_run(settings, video),)).fetchone()[0])
    assert options["detect_foil"] is True
