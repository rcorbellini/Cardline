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


def _fresh_gpu_state(monkeypatch):
    monkeypatch.setattr(ocr, "_local", threading.local())
    monkeypatch.setattr(ocr, "_gpu", {})
    monkeypatch.setattr(ocr, "_on_cpu", threading.Event())
    monkeypatch.setattr(ocr, "DEVICE", "cuda")
    monkeypatch.setattr(ocr, "_free_ollama", lambda: None)


def _text_image() -> np.ndarray:
    img = np.full((60, 360, 3), 255, np.uint8)
    cv2.putText(img, "DMU 0271 EN", (10, 42), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (0, 0, 0), 2)
    return img


def test_without_the_gpu_package_the_ocr_reads_on_the_cpu_and_says_so(monkeypatch, capsys):
    """CARDLINE_OCR=cuda com o onnxruntime de CPU (o extra `ocr`, não o `ocr-gpu`): a pipeline lê na CPU e o log diz. O
    onnxruntime de CPU abriria a sessão "na GPU" na CPU, só com um aviso, e o log diria GPU."""
    pytest.importorskip("rapidocr_onnxruntime")
    import onnxruntime

    _fresh_gpu_state(monkeypatch)
    monkeypatch.setattr(onnxruntime, "get_available_providers", lambda: ["CPUExecutionProvider"])
    eng = ocr.engine("rodapé")
    assert type(eng.text_det.infer.session) is onnxruntime.InferenceSession and ocr._on_cpu.is_set()
    assert "OCR na GPU indisponível" in capsys.readouterr().out
    assert type(ocr.engine().text_det.infer.session) is onnxruntime.InferenceSession  # o outro motor também fica na CPU


def test_a_failure_on_the_gpu_redoes_the_reading_on_the_cpu_for_the_rest_of_the_pipeline(monkeypatch, capsys):
    """A placa que falha no meio (a memória acabou, o driver caiu) não quebra a pipeline: a inferência que falhou é refeita na
    CPU, com as opções que o RapidOCR usa lá, e todos os modelos ficam na CPU dali em diante (a pipeline não alterna)."""
    pytest.importorskip("rapidocr_onnxruntime")
    import onnxruntime

    monkeypatch.setattr(ocr, "_local", threading.local())
    expected = ocr.engine("rodapé")(_text_image(), use_cls=False)[0]
    _fresh_gpu_state(monkeypatch)
    calls = []

    class Broken:  # uma sessão "da placa" que responde as entradas e saídas, mas falha ao rodar
        def __init__(self, path):
            self.real = onnxruntime.InferenceSession(path, providers=["CPUExecutionProvider"])

        def __getattr__(self, name):
            return getattr(self.real, name)

        def run(self, *a):
            calls.append(1)
            raise RuntimeError("Failed to allocate memory for requested buffer")

    real = ocr._Gpu

    def fake_gpu(path):
        g = object.__new__(real)
        g.path, g.lock, g.cpu, g.session = path, threading.Lock(), None, Broken(path)
        return g

    monkeypatch.setattr(onnxruntime, "get_available_providers", lambda: ["CUDAExecutionProvider", "CPUExecutionProvider"])
    monkeypatch.setattr(onnxruntime, "preload_dlls", lambda: None, raising=False)
    monkeypatch.setattr(ocr, "_Gpu", fake_gpu)
    eng = ocr.engine("rodapé")
    assert type(eng.text_det.infer.session).__name__ == "_Gpu"
    assert eng(_text_image(), use_cls=False)[0] == expected
    assert ocr._on_cpu.is_set() and len(calls) == 1  # uma falha só: o resto já foi direto para a CPU
    assert capsys.readouterr().out.count("OCR na GPU falhou") == 1


def test_on_the_gpu_the_text_read_is_the_one_read_on_the_cpu(monkeypatch):
    """A ligação de verdade, só onde há a placa e o onnxruntime-gpu: o mesmo texto nos dois (na bancada de 24/10, os 565
    rodapés e as 11 pipelines saíram iguais campo a campo). A confiança da leitura muda na 6ª casa: as contas da placa."""
    pytest.importorskip("rapidocr_onnxruntime")
    import onnxruntime

    if "CUDAExecutionProvider" not in onnxruntime.get_available_providers():
        pytest.skip("sem o onnxruntime-gpu")
    monkeypatch.setattr(ocr, "_local", threading.local())
    monkeypatch.setattr(ocr, "DEVICE", "cpu")
    on_cpu = ocr.engine("rodapé")(_text_image(), use_cls=False)[0]
    _fresh_gpu_state(monkeypatch)
    eng = ocr.engine("rodapé")
    assert isinstance(eng.text_det.infer.session, ocr._Gpu) and "CUDAExecutionProvider" in eng.text_det.infer.session.get_providers()
    on_gpu = eng(_text_image(), use_cls=False)[0]
    assert on_cpu and [(box, text) for box, text, _ in on_gpu] == [(box, text) for box, text, _ in on_cpu]  # a confiança muda


def test_the_lorcana_title_joins_the_name_and_the_version_read_on_separate_lines():
    """No Lorcana o nome e a versão ficam em linhas próprias, e a faixa lida traz também a linha do tipo. Os recortes da #162:
    "Mr. Smee" com a versão lida errada ("Burnbling") e a Simba com o polegar em cima do nome ainda saem certos."""
    from cardline.ocr import norm_name

    names = {}
    for name, version in [("Mr. Smee", "Bumbling Mate"), ("Mr. Smee", "Steady Hand"), ("Simba", "Fighting Prince"),
                          ("Jafar", "Striking Illusionist"), ("Let the Storm Rage On", None), ("Prince Naveen", "Vigilant First Mate")]:
        names.setdefault(norm_name(name), name)
        if version:
            names.setdefault(norm_name(f"{name} {version}"), name)
    assert ocr.title_of("MR.SMEE 3\nBurnbling Mate\nStoryborn·Ally- Pirate", names)[0] == "Mr. Smee"
    assert ocr.title_of("MBA 5 7\nhting Prince\nDreamborn.Hero· Prince", names)[0] == "Simba"
    assert ocr.title_of("Striking Illusionist\nJAFAR", names)[0] == "Jafar"  # a versão lida antes do nome
    assert ocr.title_of("LET THE STORM RAGE ON", names) == ocr.name_of("LET THE STORM RAGE ON", names)
    assert ocr.title_of("", names) is None
    # o custo na linha do nome e a versão colada à linha do tipo (a Magic Broom da #162); e o começo da versão sozinho não é o
    # nome de outra carta ("Food Fight" do Mickey Mouse - Food Fight Defender não é a Food Fight!)
    for name, version in [("Magic Broom", "Illuminary Keeper"), ("Magic Broom", "Lively Sweeper"), ("Mickey Mouse", "Food Fight Defender"),
                          ("Food Fight!", None)]:
        names.setdefault(norm_name(name), name)
        if version:
            names.setdefault(norm_name(f"{name} {version}"), name)
    versions = {norm_name(f"{n} {v}"): v for n, v in [("Magic Broom", "Illuminary Keeper"), ("Magic Broom", "Lively Sweeper")]}
    assert ocr.title_of("MAGIC BROOM 2\nllluminary Keeper Dreamborn·Broom", versions)[0] == "Illuminary Keeper"
    assert ocr.title_of("MICKEY MOUSE\nFood Fight Defender 2\nStoryborn·Hero", names)[0] == "Mickey Mouse"
