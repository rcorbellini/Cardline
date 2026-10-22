"""O OCR comum (`ocr.py`): o motor, a faixa lida e o idioma pelo título lido (`titlelang.by_text`)."""
import cv2
import numpy as np
import pytest

from cardline import games, ocr, titlelang


def test_the_ocr_runs_on_the_threads_it_was_given(monkeypatch):
    """O OCR divide a CPU com o resto da pipeline: os três modelos (detecção, orientação, leitura) ficam no limite."""
    pytest.importorskip("rapidocr_onnxruntime")
    monkeypatch.setattr(ocr, "_engine", None)
    eng = ocr.engine()
    for model in (eng.text_det, eng.text_cls, eng.text_rec):
        opts = (getattr(model, "infer", None) or model.session).session.get_session_options()
        assert (opts.intra_op_num_threads, opts.inter_op_num_threads) == (ocr.THREADS, 1)


def test_the_words_of_a_band_come_from_left_to_right(monkeypatch):
    """Numa linha um pouco torta, o OCR devolvia "Serpent" antes de "Cryptic" (ordena de cima para baixo)."""
    boxes = [([[60, 2], [99, 2], [99, 12], [60, 12]], "Serpent", 0.9), ([[5, 4], [50, 4], [50, 14], [5, 14]], "Cryptic", 0.9)]
    monkeypatch.setattr(ocr, "engine", lambda: (lambda img, use_cls=False: (boxes, None)))
    assert ocr.read_band(np.zeros((100, 70, 3), np.uint8), (0.0, 0.2, 0.0, 1.0)) == "Cryptic Serpent"


def test_the_language_comes_from_the_title_read():
    serpent = ("Cryptic Serpent", ["Serpente Críptica"])
    assert titlelang.by_text("Cryptic Serpent", *serpent) == "en"
    assert titlelang.by_text("Serpente Criptica", *serpent) == "pt"
    assert titlelang.by_text("Considerar", "Consider", ["Considerar"]) == "pt"  # parecido com o inglês, mas é o português
    assert titlelang.by_text("Consider", "Consider", ["Considerar"]) == "en"
    assert titlelang.by_text("Delver of Secrets", "Delver of Secrets", ["Delver of Secrets"]) is None  # igual nas duas
    assert titlelang.by_text("", *serpent) is None  # o OCR não leu
    assert titlelang.by_text("plosao hidrica", "Hydroblast", ["Explosão Hídrica"]) == "pt"  # o começo cortado ainda serve


def test_the_title_read_decides_the_language_before_the_pictures(tmp_path, monkeypatch):
    """A ligação: o título lido vale antes da comparação das imagens (que, com a impressão errada, errava); sem leitura que
    decida, ou sem o OCR, vale o caminho de antes (aqui, sem as imagens, o voto)."""
    from cardline.config import Settings

    settings = Settings(root=tmp_path)
    jpg = cv2.imencode(".jpg", np.full((680, 488, 3), 120, np.uint8))[1]
    seen = []

    def read(crop, band):
        seen.append(band)
        return "Cryptic Serpent"

    monkeypatch.setattr(ocr, "read_band", read)
    names = (jpg, "Cryptic Serpent", ["Serpente Críptica"])
    assert titlelang.refine(settings, "magic", "mtg-akh", "x", jpg, "pt", read=names) == "en"
    assert seen == [games.MAGIC.title_band]
    assert titlelang.refine(settings, "magic", "mtg-akh", "x", jpg, "pt") == "pt"  # sem o recorte para ler: o voto
    monkeypatch.setattr(ocr, "read_band", lambda crop, band: "Delver of Secrets")
    assert titlelang.refine(settings, "magic", "mtg-isd", "x", jpg, "pt", read=(jpg, "Delver of Secrets", ["Delver of Secrets"])) == "pt"

    def missing(crop, band):
        raise ocr.Unavailable("sem o extra")

    monkeypatch.setattr(ocr, "read_band", missing)
    assert titlelang.refine(settings, "magic", "mtg-akh", "x", jpg, "pt", read=names) == "pt"
    assert titlelang.refine(settings, "lorcana", "1", "x", jpg, "pt", read=names) == "pt"  # só Magic


def test_the_fixed_words_at_the_foot_of_a_pokemon_card_tell_the_language():
    """O nome do Pokémon é o mesmo nas duas línguas; o pé (fraqueza, resistência, recuo) não. Leituras de verdade do OCR."""
    assert titlelang.by_fixed_words("Fraqueza llust.riko 4x2 Resistencia Recuo") == "pt"
    assert titlelang.by_fixed_words("Fraqueta HUSL MNAMUrLAAU Tak 4x2 Resstenca Ubrrarn") == "pt"  # letras trocadas
    assert titlelang.by_fixed_words("weakness x2 resistance retreat") == "en"
    assert titlelang.by_fixed_words("Voce so pode Jogar carta de Apoiador") is None  # a carta de Apoiador não tem o pé
    assert titlelang.by_fixed_words("lotcalingmusak cquea 7x2 Recuo") == "pt"  # uma basta
    assert titlelang.by_fixed_words("x2 Resistencia") is None  # "resistencia" e "resistance" se parecem demais
