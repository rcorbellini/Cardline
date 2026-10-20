import json

import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

from cardline import auth, clips, db, media, pipeline
from cardline.collection import register, save_scan
from cardline.config import Settings
from cardline.server import create_app
from cardline.video import VideoWriter, probe, read_frames

W, H, FPS = 480, 640, 30


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)
    return Settings(root=tmp_path)


def art() -> np.ndarray:
    """A "carta": quatro quadrantes de cores diferentes, para ver se ela sai reta e no lugar."""
    a = np.zeros((714, 512, 3), np.uint8)
    a[:357, :256], a[:357, 256:], a[357:, :256], a[357:, 256:] = (220, 40, 40), (40, 200, 40), (40, 40, 220), (230, 230, 40)
    return a


def quad_at(t: float) -> np.ndarray:
    """A carta passeia e gira um pouco no quadro (a mão segurando)."""
    cx, cy, ang = 240 + 40 * np.sin(t * 2), 320 + 20 * t, 0.12 * np.sin(t * 3)
    w, h = 220, 307
    pts = np.array([[-w / 2, -h / 2], [w / 2, -h / 2], [w / 2, h / 2], [-w / 2, h / 2]])
    rot = np.array([[np.cos(ang), -np.sin(ang)], [np.sin(ang), np.cos(ang)]])
    return (pts @ rot.T + [cx, cy]).astype(np.float32)


@pytest.fixture
def run(settings):
    """Uma abertura de 3 s: a carta aparece firme de 0,5 s a 2,5 s; o track.json tem o contorno dela a cada 0,1 s."""
    video = settings.root / "abertura.mp4"
    writer = VideoWriter(video, (W, H), FPS)
    src = np.float32([[0, 0], [512, 0], [512, 714], [0, 714]])
    for i in range(3 * FPS):
        frame = np.full((H, W, 3), 90, np.uint8)
        t = i / FPS
        if 0.5 <= t <= 2.5:
            m = cv2.getPerspectiveTransform(src, quad_at(t))
            card = cv2.warpPerspective(art(), m, (W, H))
            mask = cv2.warpPerspective(np.full((714, 512), 255, np.uint8), m, (W, H)) > 0
            frame[mask] = card[mask]
        writer.write(frame)
    writer.close()
    owner = auth.upsert_user(db.connect(settings.db_path), "dono@teste.dev", "Dono Silva")
    run_id = pipeline.create_run(settings, video, user_id=owner.id)
    folder = pipeline.run_folder(settings, run_id)
    norm = lambda t: (quad_at(t) / [W, H]).round(4).tolist()  # noqa: E731
    track = [{"t": round(k / 10, 1), "matches": [{"card": "crd_1", "inliers": 60, "votes": 60, "quad": norm(k / 10)}]
              if 0.5 <= k / 10 <= 2.5 else []} for k in range(30)]
    (folder / "track.json").write_text(json.dumps(track))
    cards = [{"uid": "01", "card_id": "crd_1", "foil": False, "t": 0.5, "t_end": 2.5, "pack": 1, "slot": 1, "quad": norm(0.5),
              "price_usd": 1.0},
             {"uid": "02", "card_id": "crd_2", "foil": False, "t": 2.9, "t_end": 3.0, "pack": 1, "slot": 2, "quad": None,
              "price_usd": 1.0}]  # esta não aparece no rastro: fica sem clipe
    scan = {"duration": 3.0, "sets": ["1"], "scanned_at": "2026-10-20T12:00:00-03:00", "cards": cards}
    save_scan(folder, scan)
    con = db.connect(settings.db_path)
    with con:
        con.executemany("INSERT INTO cards(id, set_code, number, name, rarity, usd) VALUES (?, '1', ?, ?, 'Common', 1)",
                        [("crd_1", "1", "Elsa"), ("crd_2", "2", "Stitch")])
    register(con, run_id, scan)
    return run_id


def test_each_card_of_an_opening_gets_a_steady_silent_clip_cut_from_the_video(settings, run):
    con = db.connect(settings.db_path)
    ctx = pipeline.RunContext(settings, con, run)
    assert pipeline._clips(ctx) == "1 clipe · 1 carta aparece pouco no vídeo, sem clipe"
    row = con.execute("SELECT * FROM copy_media").fetchone()
    assert (row["kind"], row["source"], row["role"], row["run_id"]) == ("clip", "scan", "reflexo", run)
    assert 1.9 <= row["duration"] <= 2.1
    clip = media.media_dir(settings) / row["file"]
    info = probe(clip)
    assert not info.has_audio and (info.width, info.height) == clips.SIZE
    # a carta fica parada e reta: cada quadro do clipe é a arte de volta, mesmo com ela andando e girando no vídeo
    frames = list(read_frames(info, info.width, fps=10))
    for f in frames[2:-2]:
        assert np.abs(f.astype(int) - art().astype(int)).mean() < 22
    assert (media.media_dir(settings) / row["poster"]).is_file()
    # rodar de novo não refaz o clipe (a capa e o que a pessoa escolheu ficam)
    assert pipeline._clips(ctx) == "1 carta aparece pouco no vídeo, sem clipe"
    assert con.execute("SELECT COUNT(*) FROM copy_media").fetchone()[0] == 1


def test_the_clip_can_be_made_on_demand_and_the_collection_says_when(settings, run):
    con = db.connect(settings.db_path)
    with TestClient(create_app(settings)) as client:
        copies = {c["id"]: c for o in client.get("/api/collection").json()["owned"] for c in o["copies"]}
        assert sorted(c["clip_ok"] for c in copies.values()) == [True, True]
        # a carta de cada cópia no scan: o link do exemplar abre o original parado nela
        assert sorted(c["uid"] for c in copies.values()) == ["01", "02"]
        elsa = con.execute("SELECT id FROM collection WHERE card_id = 'crd_1'").fetchone()[0]
        stitch = con.execute("SELECT id FROM collection WHERE card_id = 'crd_2'").fetchone()[0]
        r = client.post(f"/api/collection/{elsa}/clip")
        assert r.status_code == 201 and r.json()["kind"] == "clip"
        miss = client.post(f"/api/collection/{stitch}/clip")
        assert miss.status_code == 409 and "firme" in miss.json()["detail"]
        copies = {c["id"]: c for o in client.get("/api/collection").json()["owned"] for c in o["copies"]}
        assert copies[elsa]["clip_ok"] is False  # já tem
        # a carta posta à mão não veio de vídeo
        hand = client.post("/api/collection", json={"card": "crd_1"}).json()["ids"][0]
        assert client.post(f"/api/collection/{hand}/clip").status_code == 409


@pytest.mark.contas
def test_the_original_player_gets_the_track_of_the_cards_for_the_check(settings, run):
    """O player do original desenha a carta reconhecida em cada quadro: o rastro vem compacto, com o nome das cartas, só
    para o dono (e o administrador)."""
    con = db.connect(settings.db_path)
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, 1))
        got = client.get(f"/api/runs/{run}/track").json()
        assert got["names"] == {"crd_1": "Elsa"}
        first = got["frames"][0]
        assert first[0] == 0.5 and first[1][0][0] == "crd_1" and len(first[1][0][2]) == 8  # [x1, y1, … x4, y4]
        assert all(0 < v < 1 for v in first[1][0][2])
        assert len(got["frames"]) == 21  # só os quadros com carta (0,5 a 2,5 s)
        detail = client.get(f"/api/runs/{run}").json()
        assert [(c["t"], c["t_end"]) for c in detail["cards"]] == [(0.5, 2.5), (2.9, 3.0)]
        # outra conta não vê o rastro (como o vídeo original)
        other = auth.upsert_user(con, "outra@teste.dev", "Outra Lima")
        client.cookies.set(auth.COOKIE, auth.new_session(con, other.id))
        assert client.get(f"/api/runs/{run}/track").status_code == 404
