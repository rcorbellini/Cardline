import subprocess

import numpy as np
import pytest
from fastapi.testclient import TestClient

from cardline import db, scan
from cardline.config import Settings
from cardline.index import index_path
from cardline.server import create_app
from cardline.video import ffmpeg_exe


def fake_index(settings, code: str, cards: int, per_card: int) -> None:
    path = index_path(settings, code)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(path, card_ids=np.array([f"{code}-{i}" for i in range(cards)]), counts=np.full(cards, per_card))


def test_many_sets_fit_in_memory_with_fewer_keypoints_and_processes(tmp_path):
    settings = Settings(root=tmp_path, workers=8)
    fake_index(settings, "1", 200, 900)
    for code in ("pkm-sv01", "pkm-sv02", "pkm-sv03", "pkm-sv04", "pkm-sv05"):
        fake_index(settings, code, 500, 900)
    gb = 1 << 30
    # um set: o índice cheio, todos os processos
    assert scan.plan_workers(settings, ["1"], available=25 * gb) == (None, 8)
    # cinco sets (um cadastro de coleção): menos keypoints por carta e só os processos que cabem na memória livre
    per_card, workers = scan.plan_workers(settings, ["pkm-sv01", "pkm-sv02", "pkm-sv03", "pkm-sv04", "pkm-sv05"],
                                          available=25 * gb)
    assert per_card == scan.DESC_BUDGET // 2500 and 1 <= workers < 8
    assert workers * 2500 * per_card * scan.BYTES_PER_DESC <= 25 * gb * 0.6
    # com pouca memória, um processo só (devagar, mas não cai)
    assert scan.plan_workers(settings, ["pkm-sv01", "pkm-sv02"], available=gb)[1] == 1


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    return Settings(root=tmp_path)


def test_a_collection_pipeline_takes_several_sets_and_refuses_unknown_ones(settings):
    for code in ("pkm-sv01", "pkm-sv02"):
        fake_index(settings, code, 2, 10)
    video = settings.root / "colecao.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "testsrc=size=64x64:rate=10:duration=1",
                    "-pix_fmt", "yuv420p", str(video)], check=True)
    with TestClient(create_app(settings)) as client:
        def send(sets):
            return client.post("/api/runs", params={"filename": "colecao.mp4", "kind": "cadastro", "game": "pokemon",
                                                    "set_hint": sets}, content=video.read_bytes())
        bad = send("pkm-sv01,pkm-sv09")
        assert bad.status_code == 400 and "pkm-sv09" in bad.json()["detail"]
        assert send("1").status_code == 400  # um set de Lorcana
        ok = send("pkm-sv01, pkm-sv02,pkm-sv01")
        assert ok.status_code == 201
    con = db.connect(settings.db_path)
    assert con.execute("SELECT set_hint FROM runs WHERE id = ?", (ok.json()["id"],)).fetchone()[0] == "pkm-sv01,pkm-sv02"
