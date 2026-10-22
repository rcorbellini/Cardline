"""O reconhecimento em etapas: cada etapa avisa quando começa (a página mostra), e o estado guardado nos pontos de recomeço
deixa reprocessar dali sem ler o vídeo de novo, com a mesma lista."""
import dataclasses
import subprocess

import cv2
import numpy as np
import pytest
from PIL import Image

from cardline import db, scan
from cardline.config import Settings
from cardline.index import build_set_index, image_path
from cardline.video import ffmpeg_exe


def art(seed: int) -> np.ndarray:
    """Uma "carta" com formas de cantos fortes: os pontos sobrevivem à compressão do vídeo."""
    rng = np.random.default_rng(seed)
    a = np.full((700, 500, 3), 128, np.uint8)
    for _ in range(160):
        x, y = int(rng.integers(0, 460)), int(rng.integers(0, 660))
        cv2.rectangle(a, (x, y), (x + int(rng.integers(8, 60)), y + int(rng.integers(8, 60))), [int(v) for v in rng.integers(0, 256, 3)], -1)
    return a


@pytest.fixture
def pile_video(tmp_path):
    """Uma pilha de verdade: duas cartas viradas no mesmo lugar, 1,5 s cada, e o set delas indexado."""
    settings = Settings(root=tmp_path, hd_crops=True)
    arts = {"mtg-aaa-1": art(8), "mtg-aaa-2": art(9)}
    for cid, a in arts.items():
        path = image_path(settings, "mtg-aaa", cid)
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(a).save(path, "JPEG", quality=95)
    build_set_index(settings, "mtg-aaa", list(arts))
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    con = db.connect(settings.db_path)
    db.upsert_card_rows(con, [{"id": cid, "game": "magic", "set_code": "mtg-aaa", "number": cid[-1], "name": f"Carta {cid[-1]}",
                               "rarity": "rare"} for cid in arts], "2026-10-22T00:00:00")
    con.commit()
    frames = tmp_path / "frames"
    frames.mkdir()
    for k in range(30):
        canvas = np.full((900, 700, 3), 60, np.uint8)
        canvas[100:800, 100:600] = arts["mtg-aaa-1" if k < 15 else "mtg-aaa-2"]
        Image.fromarray(canvas).save(frames / f"{k:03d}.png")
    video = tmp_path / "pilha.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-framerate", "10", "-i", str(frames / "%03d.png"), "-crf", "5",
                    "-pix_fmt", "yuv420p", str(video)], check=True)
    return settings, video


class Seen(scan.Stages):
    """Anota o que o reconhecimento avisou: o plano, as etapas que começaram, as puladas e as que vieram do estado guardado."""

    def __init__(self):
        self.events = []

    def plan(self, items):
        self.events.append(("plan", [k for k, _ in items]))

    def start(self, key, label):
        self.events.append(("start", key))

    def skip(self, key):
        self.events.append(("skip", key))

    def reuse(self, key):
        self.events.append(("reuse", key))

    def end(self):
        self.events.append(("end", None))

    def of(self, kind):
        return [k for e, k in self.events if e == kind]


def same(result: dict) -> dict:
    return {k: v for k, v in result.items() if k != "scanned_at"}


def test_the_scan_starts_again_from_a_saved_point_and_gives_the_same_list(pile_video):
    settings, video = pile_video
    run = settings.root / "r1"
    progress = lambda f, m: None  # noqa: E731
    seen = Seen()
    full = scan.scan_video(settings, video, run, ["mtg-aaa"], progress, "cadastro", "magic", mode="pilha", stages=seen)
    assert [c["card_id"] for c in full["cards"]] == ["mtg-aaa-1", "mtg-aaa-2"]
    plan = seen.of("plan")[0]
    assert plan == [s.key for s in scan.plan_for(settings, "magic", "cadastro", "pilha")]
    assert seen.of("start") == [k for k in plan if k not in seen.of("skip")] and seen.events[-1] == ("end", None)
    assert {"pile_place", "pile_recover", "pile_segment"} <= set(seen.of("start"))  # cada algoritmo da pilha é uma etapa
    assert scan.resume_points(settings, video, run, ["mtg-aaa"], "cadastro", "magic", mode="pilha") == ["events", "assemble"]
    track = (run / "track.json").read_text()
    for key in ("events", "assemble"):
        seen = Seen()
        again = scan.scan_video(settings, video, run, ["mtg-aaa"], progress, "cadastro", "magic", mode="pilha", stages=seen, resume=key)
        assert same(again) == same(full) and (run / "track.json").read_text() == track
        assert all((run / c["crop"]).exists() for c in again["cards"])
        before = plan[:plan.index(key)]
        assert seen.of("reuse") == before and seen.of("start")[0] == key  # o que veio antes não roda de novo
        assert "frames" not in seen.of("start")
    # outro jeito de gravar (ou outro vídeo, outros sets): o guardado não vale, e o reconhecimento pede a leitura inteira
    with pytest.raises(ValueError, match="identificação inteira"):
        scan.scan_video(settings, video, run, ["mtg-aaa"], progress, "cadastro", "magic", mode="mesa", resume="events")
    assert scan.resume_points(settings, video, run, ["mtg-aaa", "mtg-bbb"], "cadastro", "magic", mode="pilha") == []
    # a leitura inteira apaga o guardado de antes; com a chave desligada, nada fica guardado
    off = dataclasses.replace(settings, scan_checkpoints=False)
    scan.scan_video(off, video, run, ["mtg-aaa"], progress, "cadastro", "magic", mode="pilha")
    assert scan.resume_points(off, video, run, ["mtg-aaa"], "cadastro", "magic", mode="pilha") == []
