"""Sugere quais cartas identificadas parecem foil, olhando o brilho de cada uma no vídeo (ou na foto).

É a etapa opcional "Detectar foil" (`foil`). Ela só sugere: a carta aparece em "Para conferir" com "Marcar como foil" e
"Não é", e quem decide é a pessoa. O acabamento muda o preço, e a precisão medida não chega ao ponto de marcar sozinho.

O modelo é o CLIP (openai/clip-vit-base-patch32) sem treino: cada quadro da carta é comparado com frases sobre uma
carta holográfica e sobre uma carta comum, e a nota da carta é a média dos quadros. Na pipeline #80 (deck de Commander
com 15 foil entre 55 cartas conferidas à mão) o AUC ficou entre 0,81 e 0,90, conforme os quadros sorteados (são poucos
exemplos, então o número é incerto). Com o limiar de 0,025 saíram 6 sugestões, 5 certas (83% de precisão), e 5 das 15
foil foram achadas (33%): o limiar é conservador de propósito, porque o custo de uma sugestão errada é um clique, mas
ela não pode virar uma foil errada no preço. Quando a pessoa confirma ou descarta uma sugestão, a carta guarda `foil_score` e o acabamento
manual: dá o material para ajustar o limiar depois.

Pede o extra `foil` (torch e transformers, só CPU). Sem ele, ou sem o modelo no disco, o passo é pulado com o motivo.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Callable

import numpy as np

MODEL = "openai/clip-vit-base-patch32"
# nota (média dos quadros de foil − média dos de carta comum) a partir da qual a carta vira sugestão
THRESHOLD = 0.025
FRAMES_PER_CARD = 8
SAMPLE_FPS = 8.0  # quadros por segundo lidos do vídeo para recortar as cartas
SHORT_SIDE = 1080
_PROMPTS = {
    "foil": ["a close-up photo of a holographic foil trading card with rainbow reflections",
             "a shiny iridescent card with colorful rainbow glare"],
    "normal": ["a close-up photo of a regular matte trading card", "a plain trading card without any glare"],
}


def unavailable() -> str | None:
    """Por que a detecção de foil não roda neste ambiente (None = roda). Só confere os pacotes: o modelo é baixado na
    primeira vez."""
    import importlib.util

    if any(importlib.util.find_spec(m) is None for m in ("torch", "transformers")):
        return "instale com: uv sync --extra narracao --extra foil"
    return None


class Unavailable(Exception):
    """O passo não pode rodar neste PC (falta o extra `foil` ou o modelo)."""


_model = None


def _load():
    global _model
    if _model is None:
        try:
            import torch
            from transformers import CLIPModel, CLIPProcessor
        except ImportError as e:
            raise Unavailable("falta instalar o extra foil (uv sync --extra narracao --extra foil)") from e
        try:
            model = CLIPModel.from_pretrained(MODEL).eval()
            proc = CLIPProcessor.from_pretrained(MODEL)
        except OSError as e:
            raise Unavailable(f"o modelo {MODEL} não está no disco e não foi possível baixar") from e
        torch.set_num_threads(4)
        texts = proc(text=_PROMPTS["foil"] + _PROMPTS["normal"], return_tensors="pt", padding=True)
        with torch.no_grad():
            te = model.get_text_features(**texts)
        _model = (model, proc, te / te.norm(dim=-1, keepdim=True))
    return _model


def score_images(images: list[np.ndarray]) -> list[float]:
    """A nota de cada imagem RGB: quanto ela se parece mais com foil do que com uma carta comum."""
    import torch
    from PIL import Image

    model, proc, text = _load()
    out: list[float] = []
    for start in range(0, len(images), 32):
        batch = proc(images=[Image.fromarray(im) for im in images[start:start + 32]], return_tensors="pt")
        with torch.no_grad():
            emb = model.get_image_features(**batch)
        emb = emb / emb.norm(dim=-1, keepdim=True)
        sim = emb @ text.T
        out += (sim[:, :2].mean(1) - sim[:, 2:].mean(1)).tolist()
    return out


def _window(card: dict, analysis_fps: float | None) -> tuple[float, float]:
    t = float(card.get("t") or 0.0)
    end = card.get("t_end")
    if end is None:
        end = t + (card.get("frames", 0) / analysis_fps if analysis_fps else 0.5)
    return t, max(float(end), t)


def _crop(frame: np.ndarray, quad) -> np.ndarray:
    h, w = frame.shape[:2]
    pts = np.float32(quad) * [w, h]
    x0, y0 = np.maximum(pts.min(0), 0).astype(int)
    x1, y1 = pts.max(0).astype(int)
    return frame[y0:max(y1, y0 + 1), x0:max(x1, x0 + 1)]


def _pick(items: list, n: int) -> list:
    """Até `n` itens espalhados por toda a lista."""
    if len(items) <= n:
        return items
    return [items[round(i * (len(items) - 1) / (n - 1))] for i in range(n)]


def card_crops(video: Path, scan: dict, progress: Callable[[float | None, str], None] | None = None) -> dict[str, list[np.ndarray]]:
    """Os recortes de cada carta (uid → imagens), em até `FRAMES_PER_CARD` quadros do intervalo em que ela aparece.
    Os quadros que servem são escolhidos antes, para não guardar o vídeo inteiro na memória."""
    from . import photo as photos
    from .collection import card_uid
    from .video import probe, read_frames

    cards = [c for c in scan["cards"] if c.get("quad")]
    out: dict[str, list[np.ndarray]] = {card_uid(c): [] for c in cards}
    if photos.is_photo(video):
        frame, _ = photos.load(video, SHORT_SIDE)
        for c in cards:
            out[card_uid(c)].append(_crop(frame, c["quad"]).copy())
        return out
    info = probe(video)
    wanted: dict[int, list[dict]] = {}  # índice do quadro lido → cartas que recortam dele
    for c in cards:
        start, end = _window(c, scan.get("analysis_fps"))
        inside = list(range(math.ceil(start * SAMPLE_FPS), math.floor(end * SAMPLE_FPS) + 1))
        for i in _pick(inside or [round(start * SAMPLE_FPS)], FRAMES_PER_CARD):  # carta curta demais: o quadro mais próximo
            wanted.setdefault(i, []).append(c)
    last = max(wanted, default=-1)
    for i, frame in enumerate(read_frames(info, SHORT_SIDE, fps=SAMPLE_FPS)):
        for c in wanted.get(i, ()):
            out[card_uid(c)].append(_crop(frame, c["quad"]).copy())
        if progress and i % 8 == 0:
            progress(0.5 * min(1.0, i / max(1, last)), "Recortando as cartas do vídeo")
        if i >= last:
            break
    return out


def score_cards(video: Path, scan: dict, progress: Callable[[float | None, str], None] | None = None) -> dict[str, float]:
    """A nota de cada carta do scan (uid → média das notas dos quadros). Sem recorte, a carta fica de fora."""
    crops = card_crops(video, scan, progress)
    flat = [(uid, im) for uid, ims in crops.items() for im in ims if im.size]
    if progress:
        progress(0.5, "Olhando o brilho de cada carta")
    notes = score_images([im for _, im in flat])
    by_card: dict[str, list[float]] = {}
    for (uid, _), note in zip(flat, notes):
        by_card.setdefault(uid, []).append(note)
    return {uid: float(np.mean(v)) for uid, v in by_card.items()}


def hint(scan: dict, card: dict) -> bool:
    """A carta é uma sugestão de foil: tem nota alta e ninguém (nem o booster, nem a pessoa) disse o acabamento."""
    limit = (scan.get("foil_scan") or {}).get("threshold", THRESHOLD)
    return (card.get("foil_score") is not None and card["foil_score"] >= limit and not card["foil"] and not card.get("foil_reason")
            and card.get("finish") not in ("normal", "holo"))  # a impressão que não tem foil (a holo do Pokémon brilha sem ser reverse)
