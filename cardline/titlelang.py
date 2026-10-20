"""O idioma de uma carta de Magic pelo título impresso: compara a faixa do título do recorte com a da imagem oficial em
inglês e com a da imagem em português.

O voto do reconhecimento (`scan._lang_of`) soma os pontos de cada imagem, e as duas imagens de uma carta têm a mesma
arte, então o voto quase empata e erra: na #91 (31 cartas, idioma conferido a olho) acertou 22, e 8 cartas em inglês
saíram como português. O título é o que muda de uma imagem para a outra, e a comparação acertou 28 das 31 (a que falta
não tem imagem em português para comparar).

Só vale para Magic (o título fica no alto da carta, no mesmo lugar em todas). Quando o recorte mostra só um pedaço do
título (a carta cortada na borda do quadro), ou a carta não tem as duas imagens, fica o voto.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from .config import Settings
from .index import image_path

MIN_VISIBLE = 0.7  # fração do título visível no recorte (o resto é borda preta) abaixo da qual não dá para decidir
MARGIN = 0.05  # quanto a imagem em português tem de passar a em inglês para valer


def _band(gray: np.ndarray, x0: float = 0.04, x1: float = 0.80, y0: float = 0.035, y1: float = 0.105) -> np.ndarray:
    h, w = gray.shape[:2]
    return gray[int(h * y0):int(h * y1), int(w * x0):int(w * x1)]


def _gray(path: Path) -> np.ndarray:
    return cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2GRAY)


def _match(crop: np.ndarray, ref: np.ndarray) -> tuple[float, float] | None:
    """A melhor correlação do título do recorte na faixa do título da imagem oficial, e a fração do título que se vê."""
    h, w = crop.shape
    ref = cv2.resize(ref, (w, h), interpolation=cv2.INTER_AREA)
    title = _band(crop)
    cols = np.where((title > 25).mean(axis=0) > 0.8)[0]  # sem as pontas pretas (a carta saiu do quadro)
    if len(cols) < 40:
        return None
    visible = (cols[-1] - cols[0] + 1) / title.shape[1]
    title = cv2.GaussianBlur(title[:, cols[0]:cols[-1] + 1], (3, 3), 0).astype(np.float32)
    area = cv2.GaussianBlur(_band(ref, 0.0, 1.0, 0.02, 0.12), (3, 3), 0).astype(np.float32)  # folga para o recorte deslocado
    if title.shape[0] > area.shape[0] or title.shape[1] > area.shape[1]:
        return None
    return float(cv2.matchTemplate(area, title, cv2.TM_CCOEFF_NORMED).max()), visible


def refine(settings: Settings, game: str, set_code: str, card_id: str, crop_jpg: np.ndarray, vote: str) -> str:
    """O idioma ("en" ou "pt") da carta: pelo título quando dá para ver e comparar, senão o `vote` do reconhecimento."""
    if game != "magic":
        return vote
    en, pt = image_path(settings, set_code, card_id, "en"), image_path(settings, set_code, card_id, "pt")
    if not (en.exists() and pt.exists()):
        return vote
    crop = cv2.imdecode(crop_jpg, cv2.IMREAD_GRAYSCALE)
    if crop is None:
        return vote
    in_en, in_pt = _match(crop, _gray(en)), _match(crop, _gray(pt))
    if not in_en or not in_pt or in_en[1] < MIN_VISIBLE:
        return vote
    return "pt" if in_pt[0] - in_en[0] >= MARGIN else "en"
