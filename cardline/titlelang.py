"""O idioma de uma carta de Magic pelo título impresso: compara a faixa do título do recorte com a da imagem oficial em
inglês e com a da imagem em português.

O voto do reconhecimento (`scan._lang_of`) soma os pontos de cada imagem, e as duas imagens de uma carta têm a mesma
arte, então o voto quase empata e erra: na #91 (31 cartas, idioma conferido a olho) acertou 22, e 8 cartas em inglês
saíram como português. O título é o que muda de uma imagem para a outra, e a comparação acertou 28 das 31 (a que falta
não tem imagem em português para comparar).

Só vale para Magic (o título fica no alto da carta, no mesmo lugar em todas). Quando o recorte mostra só um pedaço do
título (a carta cortada na borda do quadro), ou a carta não tem as duas imagens, fica o voto.

Antes da comparação das imagens vem o título LIDO (o OCR do extra `ocr`), comparado com o nome em inglês e com os nomes em
português da carta. A comparação das imagens usa as da impressão escolhida, e com a impressão errada (outra moldura) errava:
a Cryptic Serpent em inglês saía em português, e os "Considerar" (parecidos com "Consider") em inglês. Medido com o idioma
conferido a olho: a comparação das imagens errou 3 de 31 cartas na #91; o título lido decidiu 27 delas, todas certas, e
com a comparação das imagens nas outras sobrou 1 erro (a Explosão Hídrica da 5ED, que o OCR não leu).
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

from . import games, ocr
from .config import Settings
from .index import image_path

MIN_VISIBLE = 0.7  # fração do título visível no recorte (o resto é borda preta) abaixo da qual não dá para decidir
MARGIN = 0.05  # quanto a imagem em português tem de passar a em inglês para valer
TEXT_MIN = 0.6  # o título lido tem de parecer pelo menos isso com o nome numa das línguas...
TEXT_MARGIN = 0.1  # ...e passar a outra por essa folga ("Considerar": 1,0 contra 0,89 de "Consider")


def by_text(text: str, name: str, names_pt: list[str]) -> str | None:
    """O idioma pelo título lido: "en" se ele parece o nome em inglês, "pt" se parece um nome em português (as impressões
    podem ter traduções diferentes), None sem folga: o OCR não leu, ou o nome é igual nas duas línguas (Delver of Secrets)."""
    en = ocr.likeness(text, name)
    pt = max((ocr.likeness(text, n) for n in names_pt), default=0.0)
    if max(en, pt) < TEXT_MIN or abs(en - pt) < TEXT_MARGIN:
        return None
    return "en" if en > pt else "pt"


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


def refine(settings: Settings, game: str, set_code: str, card_id: str, crop_jpg: np.ndarray, vote: str,
           read: tuple[np.ndarray, str, list[str]] | None = None) -> str:
    """O idioma ("en" ou "pt") da carta: pelo título lido, quando ele decide; senão pela faixa do título comparada com as
    imagens; senão o `vote` do reconhecimento. `read` é (o recorte inteiro da carta, em JPEG; o nome em inglês; os nomes em
    português das impressões dela)."""
    if game != "magic":
        return vote
    band = games.get(game).title_band
    if read is not None and band is not None:
        color = cv2.imdecode(read[0], cv2.IMREAD_COLOR)
        try:
            lang = by_text(ocr.read_band(cv2.cvtColor(color, cv2.COLOR_BGR2RGB), band), read[1], read[2]) if color is not None else None
        except ocr.Unavailable:
            lang = None
        if lang:
            return lang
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


# Pokémon: as palavras fixas do pé de toda carta de Pokémon, em cada idioma. O nome do Pokémon é o mesmo nas duas línguas
# (Vaporeon, Dolliv), e o título não diz o idioma; o pé diz. A resistência fica de fora: "resistencia" e "resistance" se parecem
# demais para separar.
FIXED_WORDS = {"pt": ("fraqueza", "recuo"), "en": ("weakness", "retreat")}
FIXED_BAND = (0.84, 0.93, 0.03, 0.97)  # o pé da carta de Pokémon, onde ficam essas palavras
WORD_LIKE = 0.75  # a palavra lida parece a fixa (o OCR troca letras: "Fraqueta", "Resistenda")


def by_fixed_words(text: str) -> str | None:
    """O idioma pelas palavras fixas lidas no pé da carta de Pokémon: o de alguma delas, sem nenhuma do outro."""
    import difflib
    import re
    import unicodedata

    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    words = [w for w in re.findall(r"[a-z]+", plain) if len(w) >= 5]
    votes = {lang: sum(any(difflib.SequenceMatcher(None, w, f).ratio() >= WORD_LIKE for w in words) for f in fixed)
             for lang, fixed in FIXED_WORDS.items()}
    winner = max(votes, key=votes.get)
    other = min(votes, key=votes.get)
    return winner if votes[winner] >= 1 and votes[other] == 0 else None
