"""O OCR comum (`ocr.py`): o motor, a faixa lida e o idioma pelo título lido (`titlelang.by_text`)."""
import threading

import cv2
import numpy as np
import pytest

from cardline import footer, games, ocr, titlelang


def test_the_ocr_runs_on_the_threads_it_was_given(monkeypatch):
    """O OCR divide a CPU com o resto da pipeline: os três modelos (detecção, orientação, leitura) ficam no limite."""
    pytest.importorskip("rapidocr_onnxruntime")
    monkeypatch.setattr(ocr, "_local", threading.local())
    eng = ocr.engine()
    for model in (eng.text_det, eng.text_cls, eng.text_rec):
        opts = (getattr(model, "infer", None) or model.session).session.get_session_options()
        assert (opts.intra_op_num_threads, opts.inter_op_num_threads) == (ocr.THREADS, 1)


def test_each_reading_enlarges_the_band_its_own_way_before_looking_for_the_text(monkeypatch):
    """No padrão, o RapidOCR amplia a imagem até 736 px no lado menor antes de procurar o texto: a faixa do título (154×936)
    virava ~4500×736, e cada leitura levava 1 a 1,3 s. As faixas (o título) vão até 480 px; o rodapé fica como sempre (no
    tamanho dele, a #88 perdia uma impressão e trocava foils). As medidas saem arredondadas aos múltiplos de 32 que o modelo
    pede."""
    pytest.importorskip("rapidocr_onnxruntime")
    monkeypatch.setattr(ocr, "_local", threading.local())
    band = np.zeros((154, 936, 3), np.uint8)
    assert ocr.engine().text_det.get_preprocess(936)(band).shape == (1, 3, 480, 2912)
    assert ocr.engine("rodapé").text_det.get_preprocess(936)(band).shape == (1, 3, 736, 4480)
    assert footer._ocr() is ocr.engine("rodapé") and ocr.engine() is not ocr.engine("rodapé")


def test_each_thread_reads_with_its_own_engine_and_the_results_keep_the_order(monkeypatch):
    """As leituras de cartas diferentes saem em paralelo (`map_cards`), cada thread com o seu motor (o RapidOCR não é para dividir
    entre threads), e quem decide recebe os resultados na ordem das cartas."""
    import time

    made = []
    monkeypatch.setattr(ocr, "_local", threading.local())

    class Fake:
        def __init__(self, *a, **k):
            made.append(threading.get_ident())

    import types
    monkeypatch.setitem(__import__("sys").modules, "rapidocr_onnxruntime", types.SimpleNamespace(RapidOCR=Fake))

    def work(n):
        ocr.engine()
        ocr.engine()  # a mesma thread reaproveita o motor dela
        time.sleep(0.01 * (5 - n))  # as primeiras terminam por último
        return n * n

    assert ocr.map_cards(work, list(range(6))) == [0, 1, 4, 9, 16, 25]
    assert len(made) == len(set(made)) <= ocr.PARALLEL  # um motor por thread, nunca dois na mesma


def test_the_words_of_a_band_come_from_left_to_right(monkeypatch):
    """Numa linha um pouco torta, o OCR devolvia "Serpent" antes de "Cryptic" (ordena de cima para baixo)."""
    boxes = [([[60, 2], [99, 2], [99, 12], [60, 12]], "Serpent", 0.9), ([[5, 4], [50, 4], [50, 14], [5, 14]], "Cryptic", 0.9)]
    monkeypatch.setattr(ocr, "engine", lambda: (lambda img, use_cls=False: (boxes, None)))
    assert ocr.read_band(np.zeros((100, 70, 3), np.uint8), (0.0, 0.2, 0.0, 1.0)) == "Cryptic Serpent"


def test_the_name_search_gives_what_comparing_with_every_name_gives():
    """A busca do nome só calcula a semelhança dos nomes que ainda podem ficar entre os dois primeiros (`name_of`): o resultado
    (o nome, a semelhança e a folga) tem de ser o da comparação com todos, também com o mesmo nome em duas chaves (o inglês e o
    português) e com empates."""
    import difflib
    import random

    def every(text, names):
        key = ocr.norm_name(text)
        if len(key) < 4:
            return None
        near = sorted(((difflib.SequenceMatcher(None, key, k).ratio(), n) for k, n in names.items() if abs(len(k) - len(key)) <= 4),
                      reverse=True)[:2]
        return (near[0][1], near[0][0], near[0][0] - (near[1][0] if len(near) > 1 else 0.0)) if near else None

    rng = random.Random(3)
    words = ["dragon", "storm", "of the", "angel", "serpent", "elf", "tower", "ring", "bolt", "ancestry", "path", "sol", "mox"]
    names: dict[str, str] = {}
    for _ in range(400):
        name = " ".join(rng.choice(words) for _ in range(rng.randint(1, 4))).title()
        names.setdefault(ocr.norm_name(name), name)
        if rng.random() < 0.2:  # o nome em português aponta para o inglês
            names.setdefault(ocr.norm_name(name[::-1]), name)
    names[ocr.norm_name("Mox Ruby")], names[ocr.norm_name("Mox Rubi")] = "Mox Ruby", "Mox Rubi"  # empate a um passo
    pool = list(names.values())
    texts = ["Mox Rub", "Moxruby", "x", "", "Elf Tower Ring"]
    for _ in range(300):
        s = list(rng.choice(pool))
        for _ in range(rng.randint(0, 3)):
            s.insert(rng.randrange(len(s) + 1), rng.choice("aeiou rst|,."))
        texts.append("".join(s)[rng.randrange(3):])
    assert [ocr.name_of(t, names) for t in texts] == [every(t, names) for t in texts]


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
