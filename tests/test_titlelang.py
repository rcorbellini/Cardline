"""O idioma da carta de Magic pelo título (titlelang)."""

import cv2
import numpy as np

from cardline import titlelang
from cardline.config import Settings
from cardline.index import image_path

W, H = 300, 420


def _card(title: str, seed: int) -> np.ndarray:
    """Uma 'carta' de teste: a mesma arte (pelo `seed`), com o título escrito no lugar do título."""
    rng = np.random.default_rng(seed)
    img = np.full((H, W, 3), 235, np.uint8)
    img[60:250, 20:280] = rng.integers(40, 200, (190, 260, 3), dtype=np.uint8)  # a arte, igual nas duas
    cv2.putText(img, title, (24, 34), cv2.FONT_HERSHEY_DUPLEX, 0.8, (20, 20, 20), 2)
    return img


def _setup(tmp_path):
    settings = Settings(root=tmp_path)
    for lang, title in (("en", "Cryptic Serpent"), ("pt", "Serpente Criptica de Aco")):
        path = image_path(settings, "mtg-cmm", "mtg-x", lang)
        path.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(path), _card(title, 1))
    return settings


def _jpg(img: np.ndarray) -> np.ndarray:
    return cv2.imencode(".jpg", img)[1]


def test_title_in_english_beats_a_wrong_portuguese_vote(tmp_path):
    settings = _setup(tmp_path)
    crop = _jpg(_card("Cryptic Serpent", 1))
    assert titlelang.refine(settings, "magic", "mtg-cmm", "mtg-x", crop, "pt") == "en"


def test_title_in_portuguese_beats_an_english_vote(tmp_path):
    settings = _setup(tmp_path)
    crop = _jpg(_card("Serpente Criptica de Aco", 1))
    assert titlelang.refine(settings, "magic", "mtg-cmm", "mtg-x", crop, "en") == "pt"


def test_keeps_the_vote_without_both_images_or_outside_magic(tmp_path):
    settings = _setup(tmp_path)
    crop = _jpg(_card("Cryptic Serpent", 1))
    assert titlelang.refine(settings, "lorcana", "mtg-cmm", "mtg-x", crop, "pt") == "pt"
    image_path(settings, "mtg-cmm", "mtg-x", "pt").unlink()
    assert titlelang.refine(settings, "magic", "mtg-cmm", "mtg-x", crop, "pt") == "pt"


def test_keeps_the_vote_when_only_a_piece_of_the_title_shows(tmp_path):
    settings = _setup(tmp_path)
    cut = _card("Cryptic Serpent", 1)
    cut[:, :170] = 0  # a carta saiu do quadro: sobra um pedaço do título
    assert titlelang.refine(settings, "magic", "mtg-cmm", "mtg-x", _jpg(cut), "pt") == "pt"
