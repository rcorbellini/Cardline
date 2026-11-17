"""Foto no lugar do vídeo, no cadastro de coleção (uma página de fichário, as cartas na mesa) e no registro de selados
(os boosters lado a lado).

A foto vira um único quadro para o scan, já virada como a câmera mostrou (a orientação do EXIF) e com a data em que
foi tirada, quando a câmera grava.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Callable, TypeVar

import cv2
import numpy as np

FORMATS = {"JPEG", "MPO", "PNG", "WEBP"}  # MPO: o JPEG com mais de uma imagem de alguns celulares
SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}  # para saber, pelo nome guardado, que a pipeline veio de uma foto
HEIC = {".heic", ".heif"}
KINDS = ("cadastro", "lacrados")  # os tipos de pipeline que aceitam uma foto (a abertura precisa do vídeo)

T = TypeVar("T")


def is_photo(path: Path) -> bool:
    """O arquivo é uma foto que o cadastro lê (pelo conteúdo: o upload chega como `.part`)."""
    from PIL import Image, UnidentifiedImageError

    try:
        with Image.open(path) as im:
            return im.format in FORMATS
    except (UnidentifiedImageError, OSError):
        return False


def load(path: Path, short_side: int) -> tuple[np.ndarray, str | None]:
    """A foto em RGB (uint8, HxWx3), com o lado menor em até `short_side` (nunca amplia), e quando foi tirada."""
    from PIL import Image, ImageOps

    with Image.open(path) as im:
        taken = _taken_at(im)
        rgb = np.asarray(ImageOps.exif_transpose(im).convert("RGB"))
    h, w = rgb.shape[:2]
    k = short_side / min(h, w)
    if k < 1:
        rgb = cv2.resize(rgb, (round(w * k), round(h * k)), interpolation=cv2.INTER_AREA)
    return np.ascontiguousarray(rgb), taken


def _taken_at(im) -> str | None:
    """A data da foto (EXIF DateTimeOriginal, na hora local de quem tirou), como ISO."""
    try:
        raw = im.getexif().get_ifd(0x8769).get(0x9003) or im.getexif().get(0x0132)
        return datetime.strptime(str(raw).strip("\x00 "), "%Y:%m:%d %H:%M:%S").isoformat() if raw else None
    except (ValueError, KeyError, AttributeError):
        return None


def reading_order(items: list[T], quad: Callable[[T], np.ndarray]) -> list[T]:
    """Na ordem de leitura: de cima para baixo e, em cada fileira, da esquerda para a direita. Duas coisas estão na
    mesma fileira quando o centro de uma fica a menos de meia altura da primeira da fileira (a foto pode estar torta)."""
    rows: list[list[T]] = []
    for item in sorted(items, key=lambda x: quad(x)[:, 1].mean()):
        if rows and quad(item)[:, 1].mean() - quad(rows[-1][0])[:, 1].mean() < np.ptp(quad(rows[-1][0])[:, 1]) / 2:
            rows[-1].append(item)
        else:
            rows.append([item])
    return [item for row in rows for item in sorted(row, key=lambda x: quad(x)[:, 0].mean())]


BOX_AREA = (0.6, 1.6)  # o contorno de uma carta sem leitura tem a área entre isso vezes a mediana das cartas lidas
BOX_FILL = 0.85  # e enche o retângulo dele pelo menos isso (uma carta é um retângulo; a sombra e o tecido não)
BOX_ASPECT = (0.62, 0.82)  # a proporção de uma carta (0,72), com folga para a foto tirada de lado
BOX_OVERLAP = 0.3  # o contorno que cobre isso de uma carta já lida é ela mesma


def _overlap(a: np.ndarray, b: np.ndarray) -> float:
    inter, _ = cv2.intersectConvexConvex(np.float32(a), np.float32(b))
    return inter / max(1e-6, min(cv2.contourArea(np.float32(a)), cv2.contourArea(np.float32(b))))


def card_boxes(rgb: np.ndarray, known: list[np.ndarray]) -> list[np.ndarray]:
    """Os retângulos com o tamanho e a forma de uma carta onde nenhuma carta foi lida (`known`: os contornos lidos, em pixels).
    A carta de sleeve brilhante não dá pontos para casar, mas o contorno dela aparece: pelas bordas e pela claridade contra o
    fundo. O tamanho vem das cartas lidas (com menos de 3, não há em que confiar). Devolve os 4 cantos de cada um, em pixels."""
    if len(known) < 3:
        return []
    mid = float(np.median([cv2.contourArea(np.float32(q)) for q in known]))
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    edges = cv2.dilate(cv2.Canny(cv2.GaussianBlur(gray, (5, 5), 0), 30, 90), np.ones((5, 5), np.uint8))
    _, light = cv2.threshold(cv2.GaussianBlur(gray, (9, 9), 0), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    found: list[np.ndarray] = []
    for mask in (edges, light):
        contours, _ = cv2.findContours(mask, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        for c in contours:
            area = cv2.contourArea(c)
            if not BOX_AREA[0] * mid < area < BOX_AREA[1] * mid:
                continue
            rect = cv2.minAreaRect(c)
            box = cv2.boxPoints(rect)
            short, long_ = sorted(rect[1])
            if area < BOX_FILL * cv2.contourArea(box) or not BOX_ASPECT[0] < short / long_ < BOX_ASPECT[1]:
                continue
            if any(_overlap(box, q) > BOX_OVERLAP for q in [*known, *found]):
                continue
            found.append(box)
    return found
