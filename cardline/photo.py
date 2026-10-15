"""Foto no lugar do vídeo, só no cadastro de coleção: uma página de fichário ou as cartas na mesa.

A foto vira um único quadro para o scan, já virada como a câmera mostrou (a orientação do EXIF) e com a data em que
foi tirada, quando a câmera grava.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

FORMATS = {"JPEG", "MPO", "PNG", "WEBP"}  # MPO: o JPEG com mais de uma imagem de alguns celulares
SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}  # para saber, pelo nome guardado, que a pipeline veio de uma foto
HEIC = {".heic", ".heif"}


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
