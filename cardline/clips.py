"""O clipe de cada carta, tirado do vídeo da pipeline: os segundos em que a carta aparece firme, recortados nela e
endireitados quadro a quadro (a carta fica parada e reta, e só a luz se mexe). É o que mostra o brilho da foil e os riscos
da superfície, e o que identifica o exemplar numa troca. Sem som, e sem o fundo, o rosto ou a mesa: só a carta.

O `track.json` do scan guarda, a cada 1/`analysis_fps` s, o contorno de cada carta no quadro (`quad`, em fração do
quadro). O clipe usa os instantes em que a carta foi vista com pontos suficientes, e o contorno de cada quadro do clipe
é a média dos contornos vistos perto dele (pesada pelos pontos e pela distância no tempo): sem isso, o contorno treme.
Fora desses instantes (a mão trocando a carta, a próxima entrando) não há clipe.

Na abertura, o passo `clips` faz o clipe de cada carta registrada. No cadastro (uma pilha, um fichário), é sob demanda
("Gerar clipe" no exemplar): um fichário de 500 cartas daria centenas de MB, e a página parada quase não mostra reflexo.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from . import media
from .collection import card_uid, load_scan
from .config import Settings

SIZE = (512, 714)  # a carta endireitada (a proporção das cartas, 63×88 mm)
FPS = 30
READ_SHORT = 1080  # o vídeo é lido nessa resolução (o lado menor): a carta ocupa boa parte do quadro
MAX_S = 3.0  # o clipe mais longo
MIN_S = 0.6  # menos que isso não mostra nada
SMOOTH_S = 0.18  # o quanto a média dos contornos olha para os lados, no tempo
GAP_S = 0.25  # sem contorno visto a menos disso, o quadro fica de fora


class NoClip(Exception):
    """A carta não aparece firme o bastante no vídeo para um clipe."""


def _samples(track: list[dict], c: dict) -> list[tuple[float, np.ndarray, float]]:
    """(instante, contorno, pontos) da carta `c` em cada quadro analisado da janela dela. Numa página com cópias iguais, o
    contorno é o mais perto do anterior (começando pelo da própria carta no scan)."""
    t0, t1 = c["t"] - 0.5, (c.get("t_end") or c["t"]) + 0.5
    near = np.array(c["quad"], np.float32).mean(0) if c.get("quad") else None
    out = []
    for f in track:
        if not t0 <= f["t"] <= t1:
            continue
        ms = [m for m in f.get("matches", []) if m["card"] == c["card_id"] and m.get("quad")]
        if not ms:
            continue
        quads = [np.array(m["quad"], np.float32) for m in ms]
        k = 0 if near is None else int(np.argmin([np.linalg.norm(q.mean(0) - near) for q in quads]))
        if near is not None and np.linalg.norm(quads[k].mean(0) - near) > 0.35:
            continue  # outra cópia, longe desta
        near = quads[k].mean(0)
        out.append((f["t"], quads[k], float(ms[k]["inliers"])))
    return out


def window(track: list[dict], c: dict) -> tuple[float, float, list] | None:
    """Os instantes do clipe da carta: o trecho contínuo em que ela aparece firme (o de mais pontos somados), até no
    máximo `MAX_S`, e os contornos desse trecho. A troca de carta (a mão puxando, a próxima chegando por cima) derruba os
    pontos: duas leituras fracas seguidas, ou um buraco no rastro, fecham o trecho. None sem o bastante."""
    samples = _samples(track, c)
    if not samples:
        return None
    floor = max(12.0, max(s[2] for s in samples) * 0.3)
    runs, cur, weak = [], [], 0
    for s in samples:
        if cur and s[0] - cur[-1][0] > GAP_S:
            runs.append(cur)
            cur, weak = [], 0
        if s[2] >= floor:
            cur.append(s)
            weak = 0
        elif cur:
            weak += 1
            if weak >= 2:
                runs.append(cur)
                cur, weak = [], 0
    if cur:
        runs.append(cur)
    if not runs:
        return None
    seg = max(runs, key=lambda r: sum(s[2] for s in r))
    t0 = seg[0][0]
    t1 = min(seg[-1][0] + 0.05, t0 + MAX_S)
    return (t0, t1, seg) if t1 - t0 >= MIN_S else None


def _quad_at(samples: list, t: float) -> np.ndarray | None:
    ts = np.array([s[0] for s in samples])
    if np.abs(ts - t).min() > GAP_S:
        return None
    w = np.array([s[2] for s in samples]) * np.exp(-((ts - t) / SMOOTH_S) ** 2)
    if w.sum() < 1e-6:
        return None
    return (np.stack([s[1] for s in samples]) * w[:, None, None]).sum(0) / w.sum()


def render(video: Path, track: list[dict], c: dict, out: Path, poster: Path) -> tuple[int, int, float]:
    """Grava o clipe da carta `c` em `out` (MP4 mudo) e o quadro mais nítido em `poster`. NoClip se não der."""
    from .video import VideoWriter, probe, read_frames

    win = window(track, c)
    if win is None:
        raise NoClip("a carta não aparece firme o bastante no vídeo")
    t0, t1, samples = win
    info = probe(video)
    w_out, h_out = SIZE
    rect = np.float32([[0, 0], [w_out, 0], [w_out, h_out], [0, h_out]])
    writer = VideoWriter(out, SIZE, FPS, crf=24)
    frames, sharpest, best = 0, -1.0, None
    try:
        for i, frame in enumerate(read_frames(info, min(READ_SHORT, info.width, info.height), fps=FPS, start=t0, duration=t1 - t0)):
            q = _quad_at(samples, t0 + i / FPS)
            if q is None:
                continue
            h, w = frame.shape[:2]
            m = cv2.getPerspectiveTransform((q * [w, h]).astype(np.float32), rect)
            card = cv2.warpPerspective(frame, m, SIZE, flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            writer.write(card)
            frames += 1
            sharp = float(cv2.Laplacian(cv2.cvtColor(card, cv2.COLOR_RGB2GRAY), cv2.CV_32F).var())
            if sharp > sharpest:
                sharpest, best = sharp, card
    finally:
        writer.close()
    if frames < MIN_S * FPS:
        out.unlink(missing_ok=True)
        raise NoClip("a carta aparece pouco tempo no vídeo")
    small = Image.fromarray(best)
    small.thumbnail((media.THUMB, media.THUMB), Image.Resampling.LANCZOS)
    small.save(poster, "JPEG", quality=85, optimize=True)
    return w_out, h_out, frames / FPS


def has_clip(con: sqlite3.Connection, copy_id: int) -> bool:
    return con.execute("SELECT 1 FROM copy_media WHERE collection_id = ? AND source = 'scan' AND kind = 'clip'",
                       (copy_id,)).fetchone() is not None


def available(settings: Settings, con: sqlite3.Connection, copy: sqlite3.Row) -> bool:
    """Dá para tirar o clipe deste exemplar: veio de um vídeo que ainda está aqui, com o rastro das cartas."""
    if not copy["run_id"] or not copy["scan_uid"]:
        return False
    run = con.execute("SELECT dir, video FROM runs WHERE id = ?", (copy["run_id"],)).fetchone()
    if run is None or not run["dir"]:
        return False
    folder = settings.root / run["dir"]
    from .photo import is_photo

    video = settings.root / run["video"]
    return video.is_file() and not is_photo(video) and (folder / "track.json").is_file() and (folder / "scan.json").is_file()


def for_copy(settings: Settings, con: sqlite3.Connection, copy_id: int, user_id: int) -> int:
    """Tira o clipe do exemplar do vídeo da pipeline dele e o guarda na mídia (source = scan). Devolve o número da mídia.
    LookupError: o exemplar não é da conta; NoClip: não dá (sem vídeo, sem rastro, a carta aparece pouco)."""
    copy = con.execute("SELECT * FROM collection WHERE id = ? AND user_id = ?", (copy_id, user_id)).fetchone()
    if copy is None:
        raise LookupError("Esse exemplar não está na sua coleção.")
    if not available(settings, con, copy):
        raise NoClip("o exemplar não veio de um vídeo que ainda esteja no cardline")
    run = con.execute("SELECT dir, video FROM runs WHERE id = ?", (copy["run_id"],)).fetchone()
    folder = settings.root / run["dir"]
    scan = load_scan(folder)
    c = next((x for x in scan["cards"] if card_uid(x) == copy["scan_uid"]), None)
    if c is None or c.get("t") is None:
        raise NoClip("a carta não está mais no scan da pipeline")
    track = json.loads((folder / "track.json").read_text())
    return media.store(settings, con, user_id, copy_id, "clip",
                       lambda out, poster: render(settings.root / run["video"], track, c, out, poster),
                       role="reflexo", source="scan", run_id=copy["run_id"])


def for_run(settings: Settings, con: sqlite3.Connection, run_id: int, progress=None) -> tuple[int, int]:
    """O clipe de cada exemplar registrado pela pipeline que ainda não tem um. Devolve (feitos, sem clipe)."""
    copies = con.execute("SELECT id, user_id FROM collection WHERE run_id = ? AND scan_uid IS NOT NULL ORDER BY pack, slot",
                         (run_id,)).fetchall()
    todo = [r for r in copies if not has_clip(con, r["id"])]
    made = missed = 0
    for k, r in enumerate(todo):
        try:
            for_copy(settings, con, r["id"], r["user_id"])
            made += 1
        except NoClip:
            missed += 1
        if progress:
            progress((k + 1) / len(todo))
    return made, missed
