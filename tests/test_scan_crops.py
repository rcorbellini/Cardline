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


def big_card_video(tmp_path):
    """Uma carta grande no vídeo (850 px de largura), parada, e o set dela indexado."""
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
    return settings, video


def test_the_crop_is_cut_again_from_the_video_at_its_own_resolution(tmp_path):
    settings, video = big_card_video(tmp_path)
    progress = lambda f, m: None  # noqa: E731
    res = scan.scan_video(settings, video, tmp_path / "r1", ["mtg-aaa"], progress, "cadastro", "magic", mode="pilha")
    crop = cv2.imread(str(tmp_path / "r1" / res["cards"][0]["crop"]))
    assert 800 <= crop.shape[1] <= 860 and abs(crop.shape[0] / crop.shape[1] - 700 / 500) < 0.02  # o tamanho da carta no vídeo
    off = scan.scan_video(dataclasses.replace(settings, hd_crops=False), video, tmp_path / "r2", ["mtg-aaa"], progress, "cadastro", "magic",
                          mode="pilha")
    assert cv2.imread(str(tmp_path / "r2" / off["cards"][0]["crop"])).shape[1] == 500  # o da análise, no tamanho da imagem oficial


def test_the_photo_of_the_exemplar_is_cut_last_from_the_frame_kept_for_each_card(tmp_path, monkeypatch):
    """A ligação: a montagem das cartas guarda o quadro da foto de cada uma (`_view_frame`, em `Scan.views`), e a foto do exemplar
    é a última etapa antes de gravar, depois do rodapé, com a imagem oficial: o recorte do rodapé não confere o contorno."""
    settings, video = big_card_video(tmp_path)
    calls = []
    cut = scan._hd_crops

    def spy(info, cards, run_dir, progress, ref_of=None, views=None, *rest):
        calls.append({"checked": ref_of is not None, "views": dict(views or {})})
        return cut(info, cards, run_dir, progress, ref_of, views, *rest)

    monkeypatch.setattr(scan, "_hd_crops", spy)
    stages = []

    class Seen(scan.Stages):
        def start(self, key, label):
            stages.append(key)

    res = scan.scan_video(dataclasses.replace(settings, footer_ocr=True), video, tmp_path / "r1", ["mtg-aaa"], lambda f, m: None,
                          "cadastro", "magic", mode="pilha", stages=Seen())
    assert [c["checked"] for c in calls] == [False, True]
    card = res["cards"][0]
    t, quad = calls[1]["views"][card["uid"]]
    assert card["t"] <= t <= card["t_end"] and len(quad) == 4
    assert stages.index("footer_stage") < stages.index("view_stage") == len(stages) - 2  # antes só de gravar o resultado
