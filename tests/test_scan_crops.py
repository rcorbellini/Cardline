"""O recorte de cada carta na resolução original do vídeo (a foto do exemplar e o que o rodapé lê)."""
import dataclasses
import subprocess

import cv2
import numpy as np
from PIL import Image

from cardline import db, scan
from cardline.config import Settings
from cardline.index import build_set_index, image_path
from cardline.video import ffmpeg_exe


def test_the_crop_is_cut_again_from_the_video_at_its_own_resolution(tmp_path):
    settings = Settings(root=tmp_path, hd_crops=True)
    rng = np.random.default_rng(8)
    art = np.full((700, 500, 3), 128, np.uint8)
    for _ in range(160):
        x, y = int(rng.integers(0, 460)), int(rng.integers(0, 660))
        cv2.rectangle(art, (x, y), (x + int(rng.integers(8, 60)), y + int(rng.integers(8, 60))), [int(v) for v in rng.integers(0, 256, 3)], -1)
    path = image_path(settings, "mtg-aaa", "mtg-aaa-1")
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(art).save(path, "JPEG", quality=95)
    build_set_index(settings, "mtg-aaa", ["mtg-aaa-1"])
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    con = db.connect(settings.db_path)
    db.upsert_card_rows(con, [{"id": "mtg-aaa-1", "game": "magic", "set_code": "mtg-aaa", "number": "1", "name": "Uma", "rarity": "rare"}],
                        "2026-10-22T00:00:00")
    con.commit()
    frames = tmp_path / "frames"
    frames.mkdir()
    big = cv2.resize(art, (850, 1190), interpolation=cv2.INTER_CUBIC)  # a carta grande no vídeo: 850 px de largura
    for k in range(20):
        canvas = np.full((1400, 1100, 3), 60, np.uint8)
        canvas[100:1290, 120:970] = big
        Image.fromarray(canvas).save(frames / f"{k:03d}.png")
    video = tmp_path / "v.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-framerate", "10", "-i", str(frames / "%03d.png"), "-crf", "10",
                    "-pix_fmt", "yuv420p", str(video)], check=True)
    progress = lambda f, m: None  # noqa: E731
    res = scan.scan_video(settings, video, tmp_path / "r1", ["mtg-aaa"], progress, "cadastro", "magic", mode="pilha")
    crop = cv2.imread(str(tmp_path / "r1" / res["cards"][0]["crop"]))
    assert 800 <= crop.shape[1] <= 860 and abs(crop.shape[0] / crop.shape[1] - 700 / 500) < 0.02  # o tamanho da carta no vídeo
    off = scan.scan_video(dataclasses.replace(settings, hd_crops=False), video, tmp_path / "r2", ["mtg-aaa"], progress, "cadastro", "magic",
                          mode="pilha")
    assert cv2.imread(str(tmp_path / "r2" / off["cards"][0]["crop"])).shape[1] == 500  # o da análise, no tamanho da imagem oficial
