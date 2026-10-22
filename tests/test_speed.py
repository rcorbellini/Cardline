"""A velocidade sem mudar o resultado: o que passa a rodar em paralelo dá os mesmos arquivos e as mesmas decisões que antes."""
import subprocess

import cv2
import numpy as np

from cardline import scan
from cardline.video import ffmpeg_exe, probe


def test_the_high_resolution_crops_are_the_same_read_four_at_a_time(tmp_path, monkeypatch):
    frames = tmp_path / "frames"
    frames.mkdir()
    rng = np.random.default_rng(5)
    for k in range(30):  # 3 s, cada quadro diferente (formas que mudam de lugar)
        img = np.full((720, 1280, 3), 40, np.uint8)
        for _ in range(40):
            x, y = int(rng.integers(0, 1200)), int(rng.integers(0, 660))
            cv2.rectangle(img, (x, y), (x + 60, y + 50), [int(v) for v in rng.integers(0, 256, 3)], -1)
        cv2.imwrite(str(frames / f"{k:03d}.png"), img)
    video = tmp_path / "v.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-framerate", "10", "-i", str(frames / "%03d.png"), "-pix_fmt", "yuv420p", str(video)],
                   check=True)
    info = probe(video)

    def run(threads: int) -> list[bytes]:
        out = tmp_path / f"r{threads}"
        (out / "crops").mkdir(parents=True)
        cards = []
        for n in range(6):
            cv2.imwrite(str(out / f"crops/{n}.jpg"), np.zeros((70, 50, 3), np.uint8))  # o recorte da análise, pequeno
            x = 0.05 + 0.15 * n
            cards.append({"uid": str(n), "crop": f"crops/{n}.jpg", "best_t": round(0.4 * n + 0.2, 2),
                          "best_quad": [[x, 0.1], [x + 0.12, 0.1], [x + 0.12, 0.8], [x, 0.8]]})
        monkeypatch.setattr(scan, "HD_THREADS", threads)
        assert scan._hd_crops(info, cards, out, lambda *a: None) == 6
        return [(out / f"crops/{n}.jpg").read_bytes() for n in range(6)]

    assert run(1) == run(4)
