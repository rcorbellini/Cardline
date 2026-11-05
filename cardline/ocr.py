"""O OCR do cardline (RapidOCR, extra `ocr`), comum a quem lê texto na carta: o rodapé de Magic (`footer`), o título nos
buracos da pilha (`pile`) e o idioma pelo título (`titlelang`). Onde o texto fica na carta é do jogo (`games.Game.title_band`);
aqui fica o motor, a leitura de uma faixa e a comparação do texto lido com os nomes do catálogo.
"""

from __future__ import annotations

import difflib
import os
import threading
import unicodedata

import cv2
import numpy as np

THREADS = 2  # o OCR, sem limite, abre uma thread por núcleo e disputa a CPU com o resto da pipeline
PARALLEL = 4  # quantas leituras de cartas diferentes rodam juntas (cada uma com o seu motor e `THREADS` threads)
# Antes de procurar o texto, o RapidOCR amplia a imagem até 736 px no lado menor (o padrão): a faixa do título (154×936) virava
# ~4500×736, e a leitura levava 1 a 1,3 s. Cada motor amplia de um jeito (`engine`, medido em 23 e 24/10):
# - as faixas (o título, a linha de tipo, as palavras fixas): até 480 px. No tamanho dela (32 ms), o título com o reflexo da
#   foil saía errado ("Eabled Dassaze" em vez de "Fabled Dassage", e a Fabled Passage da #88 sumia); com 480, nas 235 leituras
#   do título ao longo das cartas fracas da #88 e da #92, 10 títulos a mais e 1 a menos que com 736, nenhum trocado, na metade
#   do tempo;
# - o rodapé: como sempre (736). No tamanho dele, 4,7 vezes mais rápido, mas o separador e o número do rodapé, de poucos pixels
#   nos vídeos pequenos, saíam de outro jeito: a #88 perdeu a impressão da Swiftfoot Boots (o "271" do rodapé) e trocou 6 foils
#   (3 certas a mais, 3 certas a menos: a estrela lida como "+", "*", "·" ou nada, nos dois motores).
DETECTION = {"faixa": {"det_limit_type": "min", "det_limit_side_len": 480}, "rodapé": {}}


# O OCR na GPU (CARDLINE_OCR=cuda, com o onnxruntime-gpu): as contas em float da GPU não são as da CPU, então o texto pode mudar
# (a bancada decide). As faixas e o rodapé usam os mesmos três modelos: uma sessão de cada na placa, dividida por todas as
# threads, com uma inferência por vez (a memória da placa fica a de uma leitura; o resto da leitura segue em paralelo na CPU). O
# RapidOCR 1.4.4 abriria a sua com a busca EXHAUSTIVE do cuDNN, refeita a cada tamanho de imagem (cada faixa tem o seu): aqui, a
# heurística, sem o TF32 da Ampere (menos precisão). Se a placa falhar, a pipeline segue inteira na CPU dali em diante (`_Gpu`).
DEVICE = os.environ.get("CARDLINE_OCR", "cpu")
CUDA = {"device_id": 0, "cudnn_conv_algo_search": "HEURISTIC", "use_tf32": 0, "arena_extend_strategy": "kSameAsRequested",
        "gpu_mem_limit": int(os.environ.get("CARDLINE_OCR_MB", "3072")) * 2**20}
_gpu: dict[str, _Gpu] = {}
_gpu_lock = threading.Lock()
_on_cpu = threading.Event()  # a placa falhou: tudo na CPU daqui em diante


def _options():
    """As opções de sessão que o RapidOCR usa na CPU (`OrtInferSession`), com o limite de threads do `engine`."""
    import onnxruntime as ort

    opt = ort.SessionOptions()
    opt.log_severity_level = 4
    opt.enable_cpu_mem_arena = False
    opt.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
    opt.intra_op_num_threads, opt.inter_op_num_threads = THREADS, 1
    return opt


class _Gpu:
    """Um modelo do OCR na placa, no lugar da sessão de CPU de cada motor. Uma inferência por vez; a primeira falha (a memória
    da placa, o driver) passa este e os outros modelos para a CPU até o fim do processo, e refaz a inferência lá."""

    def __init__(self, path: str):
        import onnxruntime as ort

        self.path, self.lock, self.cpu = path, threading.Lock(), None
        self.session = ort.InferenceSession(path, _options(), providers=[("CUDAExecutionProvider", CUDA)])
        if "CUDAExecutionProvider" not in self.session.get_providers():  # o onnxruntime de CPU abre na CPU, só com um aviso
            raise RuntimeError(f"sem o provedor CUDA (há {', '.join(ort.get_available_providers())})")

    def __getattr__(self, name):
        return getattr(self.session, name)

    def run(self, names, feed, options=None):
        if not _on_cpu.is_set():
            try:
                with self.lock:
                    return self.session.run(names, feed, options)
            except Exception as e:  # noqa: BLE001 - qualquer falha da placa vira a leitura na CPU, registrada
                if not _on_cpu.is_set():
                    _on_cpu.set()
                    print(f"  OCR na GPU falhou ({str(e).splitlines()[0][:160]}): o resto da pipeline lê na CPU", flush=True)
        with self.lock:
            if self.cpu is None:
                import onnxruntime as ort

                self.cpu = ort.InferenceSession(self.path, _options(), providers=[("CPUExecutionProvider",
                                                                                   {"arena_extend_strategy": "kSameAsRequested"})])
        return self.cpu.run(names, feed, options)


def _free_ollama() -> None:
    """Descarrega os modelos do Ollama da placa (a narração e a conferência com IA o recarregam quando precisarem): a placa de
    8 GB não cabe um modelo de 5 GB e o OCR juntos, e a pipeline tem a prioridade."""
    import json
    import urllib.request

    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/")
    try:
        loaded = json.loads(urllib.request.urlopen(f"{host}/api/ps", timeout=2).read()).get("models", [])
        for m in loaded:
            body = json.dumps({"model": m["name"], "keep_alive": 0}).encode()
            urllib.request.urlopen(urllib.request.Request(f"{host}/api/generate", body, {"Content-Type": "application/json"}),
                                   timeout=10).close()
    except (OSError, ValueError):
        pass


def _on_gpu(eng) -> None:
    """Troca as três sessões de CPU do motor pelas da placa (uma de cada modelo para o processo inteiro). Se a placa não abrir
    (sem o onnxruntime-gpu, sem o driver), o motor fica com as de CPU, e a pipeline inteira também."""
    with _gpu_lock:
        if _on_cpu.is_set():
            return
        holders = ((eng.text_det.infer, "session"), (eng.text_cls.infer, "session"), (eng.text_rec.session, "session"))
        try:
            if not _gpu:
                import onnxruntime

                onnxruntime.set_default_logger_severity(3)  # sem o aviso de "plugin EP" a cada sessão
                if "CUDAExecutionProvider" not in onnxruntime.get_available_providers():
                    raise RuntimeError("o onnxruntime instalado é o de CPU (o extra é o ocr-gpu)")
                _free_ollama()
                onnxruntime.preload_dlls()  # o CUDA e o cuDNN vêm do pip (os pacotes nvidia-*)
            sessions = []
            for holder, attr in holders:
                path = getattr(holder, attr)._model_path
                if path not in _gpu:
                    _gpu[path] = _Gpu(path)
                sessions.append(_gpu[path])
        except Exception as e:  # noqa: BLE001 - a placa que não abre é a pipeline na CPU, registrada
            _on_cpu.set()
            print(f"  OCR na GPU indisponível ({str(e).splitlines()[0][:160]}): a pipeline lê na CPU", flush=True)
            return
        if len(_gpu) == 3 and not getattr(_on_gpu, "told", False):
            _on_gpu.told = True
            print("  OCR na GPU", flush=True)
        for (holder, attr), session in zip(holders, sessions):
            setattr(holder, attr, session)


class Unavailable(RuntimeError):
    """O OCR não está instalado (`uv sync --extra ocr`)."""


_local = threading.local()


def engine(kind: str = "faixa"):
    """O motor do OCR desta thread para `kind` (`DETECTION`): as leituras em paralelo (`map_cards`) não dividem o mesmo."""
    engines = getattr(_local, "engines", None)
    if engines is None:
        engines = _local.engines = {}
    eng = engines.get(kind)
    if eng is None:
        try:
            from rapidocr_onnxruntime import RapidOCR
        except ImportError as e:
            raise Unavailable("o OCR precisa do extra: uv sync --extra ocr") from e
        # o limite vai no global: no RapidOCR 1.4.4, o global (-1, todos os núcleos) passa por cima do `det_`/`rec_`/`cls_`
        # de cada modelo (com os três em 2, o OCR usava 13 núcleos em média; com o global, 2, e o mesmo texto)
        eng = engines[kind] = RapidOCR(intra_op_num_threads=THREADS, inter_op_num_threads=1, **DETECTION[kind])
        if DEVICE == "cuda" and not _on_cpu.is_set():
            _on_gpu(eng)
    return eng


def map_cards(fn, items: list, progress=None, message: str = ""):
    """`fn` em cada item, `PARALLEL` de cada vez, na ordem dos itens: as leituras do OCR de cartas diferentes não dependem umas
    das outras, e quem decide depois decide na ordem de sempre (o resultado é o mesmo de uma por vez). Sem o OCR, levanta
    `Unavailable`, como a leitura de uma por vez."""
    from concurrent.futures import ThreadPoolExecutor

    out = []
    with ThreadPoolExecutor(PARALLEL) as pool:
        for k, result in enumerate(pool.map(fn, items)):
            if progress is not None:
                progress(k / max(1, len(items)), f"{message} ({k + 1}/{len(items)})")
            out.append(result)
    return out


def read_band(crop: np.ndarray, band: tuple[float, float, float, float]) -> str:
    """O texto de uma faixa da carta endireitada (RGB): y0, y1, x0, x1 em frações. As palavras saem da esquerda para a direita:
    o OCR ordena as caixas de cima para baixo, e numa linha um pouco torta "Cryptic" vinha depois de "Serpent"."""
    h, w = crop.shape[:2]
    y0, y1, x0, x1 = band
    gray = cv2.cvtColor(crop[int(h * y0):int(h * y1), int(w * x0):int(w * x1)], cv2.COLOR_RGB2GRAY)
    big = cv2.resize(cv2.createCLAHE(2.0, (8, 8)).apply(gray), None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    boxes = engine()(cv2.cvtColor(big, cv2.COLOR_GRAY2BGR), use_cls=False)[0] or []
    return " ".join(r[1] for r in sorted(boxes, key=lambda r: min(p[0] for p in r[0])))


def read_lines(crop: np.ndarray, band: tuple[float, float, float, float]) -> list[str]:
    """As linhas de texto de uma faixa da carta endireitada (RGB), de cima para baixo, cada uma com as palavras da esquerda para a
    direita: numa faixa alta, o título não se mistura com o que está acima e abaixo dele."""
    h, w = crop.shape[:2]
    y0, y1, x0, x1 = band
    gray = cv2.cvtColor(crop[int(h * y0):int(h * y1), int(w * x0):int(w * x1)], cv2.COLOR_RGB2GRAY)
    big = cv2.resize(cv2.createCLAHE(2.0, (8, 8)).apply(gray), None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
    boxes = engine()(cv2.cvtColor(big, cv2.COLOR_GRAY2BGR), use_cls=False)[0] or []
    lines: list[list] = []
    for pts, text, _ in sorted(boxes, key=lambda r: np.mean([p[1] for p in r[0]])):
        cy, height = np.mean([p[1] for p in pts]), max(p[1] for p in pts) - min(p[1] for p in pts)
        if lines and abs(cy - lines[-1][0]) < 0.5 * max(height, 1):
            lines[-1][1].append((min(p[0] for p in pts), text))
        else:
            lines.append([cy, [(min(p[0] for p in pts), text)]])
    return [" ".join(t for _, t in sorted(words)) for _, words in lines]


def title_of(text: str, names: dict[str, str]) -> tuple[str, float, float] | None:
    """`name_of` do título lido. Lido por linha (`read_lines`, as linhas separadas por "\\n"), o nome é procurado em cada linha e
    em cada par de linhas seguidas, nas duas ordens: no Lorcana o nome e a versão ficam em linhas próprias, e a leitura junta
    também a linha do tipo ("Floodborn · Villain"), às vezes na mesma linha da versão. Vale a leitura mais parecida, e na mesma
    semelhança a de mais folga."""
    if "\n" not in text:
        return name_of(text.strip(), names)
    raw = [line.split() for line in text.split("\n") if line.split()]
    # também sem os números soltos (o custo e a força impressos na mesma altura: "MAGIC BROOM 2"); com eles também, porque o nome
    # só é comparado com os de comprimento parecido, e o nome cortado pelo polegar ("MBA 5 7" da Simba) ficava curto demais
    bare = [w for w in ([t for t in words if not t.isdigit()] for words in raw) if w]
    found = [r for r in (_title_tries(raw, names), _title_tries(bare, names)) if r]
    return max(found, key=lambda r: (r[1], r[2])) if found else None


def _title_tries(lines: list[list[str]], names: dict[str, str]) -> tuple[str, float, float] | None:
    if len(lines) <= 1:
        return name_of(" ".join(lines[0]), names) if lines else None
    # cada linha, e cada par de linhas seguidas, nas duas ordens, com o começo da segunda (a versão colada à linha do tipo:
    # "Illuminary Keeper Dreamborn · Broom"); o começo de uma linha sozinho, não ("Food Fight" da versão do Mickey Mouse - Food
    # Fight Defender é o nome de outra carta)
    starts = [[" ".join(words[:k]) for k in range(1, len(words) + 1)] for words in lines]
    tries = [" ".join(words) for words in lines]
    for k in range(len(lines) - 1):
        first = " ".join(lines[k])
        tries += [f"{first} {t}" for t in starts[k + 1]] + [f"{t} {first}" for t in starts[k + 1]]
    found = [r for r in (name_of(t, names) for t in dict.fromkeys(tries)) if r]
    return max(found, key=lambda r: (r[1], r[2])) if found else None


def norm_name(name: str) -> str:
    """O nome para comparar com o texto lido: só letras e números, sem acento, da face da frente."""
    face = name.split(" // ")[0]
    return "".join(ch for ch in unicodedata.normalize("NFKD", face).encode("ascii", "ignore").decode().lower() if ch.isalnum())


def likeness(text: str, name: str) -> float:
    """O quanto o texto lido parece o nome (0 a 1), na ordem das letras: a ordem das palavras também conta ("Cryptic
    Serpent" contra "Serpente Críptica")."""
    key = norm_name(text)
    return difflib.SequenceMatcher(None, key, norm_name(name)).ratio() if key else 0.0


LETTERS = "abcdefghijklmnopqrstuvwxyz0123456789"  # o que sobra de um nome em `norm_name` (o resto cai numa casa só)
_SLOT = {ch: k for k, ch in enumerate(LETTERS)}
_KEPT = 4  # as listas de nomes guardadas com as contagens de letras (cada etapa monta a dela)
_counted: dict[int, tuple] = {}
_counting = threading.Lock()


def _letters(key: str) -> np.ndarray:
    return np.bincount([_SLOT.get(ch, len(LETTERS)) for ch in key], minlength=len(LETTERS) + 1)


def _counts(names: dict[str, str]) -> tuple[list[str], list[str], np.ndarray, np.ndarray]:
    """Os nomes de `names` com o comprimento e as letras de cada um contados, uma vez por lista (a lista fica guardada junto:
    o mesmo id não volta para outra enquanto ela estiver aqui)."""
    with _counting:
        got = _counted.get(id(names))
        if got is not None and got[0] is names and got[1] == len(names):
            return got[2:]
        keys = list(names)
        shown = [names[k] for k in keys]
        lens = np.array([len(k) for k in keys], np.int64)
        counts = np.array([_letters(k) for k in keys], np.int64).reshape(len(keys), len(LETTERS) + 1)
        _counted[id(names)] = (names, len(names), keys, shown, lens, counts)
        while len(_counted) > _KEPT:
            _counted.pop(next(iter(_counted)))
        return keys, shown, lens, counts


def name_of(text: str, names: dict[str, str]) -> tuple[str, float, float] | None:
    """O nome de carta (de `names`, nome normalizado → nome) mais parecido com o texto lido: (nome, semelhança, folga sobre
    o segundo mais parecido).

    A semelhança é a do difflib, só que calculada nos nomes que ainda podem ficar entre os dois primeiros: as letras em comum
    (a `quick_ratio` do difflib, contada de uma vez para a lista inteira) nunca ficam abaixo dela, e os nomes vão do maior teto
    para o menor, até o teto não alcançar o segundo. O resultado é o de comparar com todos (era 0,33 s por leitura nos ~34 mil
    nomes de Magic)."""
    key = norm_name(text)
    if len(key) < 4:
        return None
    keys, shown, lens, counts = _counts(names)
    rows = np.flatnonzero(np.abs(lens - len(key)) <= 4)
    if not len(rows):
        return None
    ceiling = 2.0 * np.minimum(counts[rows], _letters(key)).sum(axis=1) / (len(key) + lens[rows])
    near: list[tuple[float, str]] = []  # os dois primeiros (semelhança, nome), como na ordem de `sorted(..., reverse=True)`
    for j in np.argsort(-ceiling, kind="stable"):
        top = float(ceiling[j])
        if len(near) == 2 and top < near[1][0]:
            break
        name = shown[rows[j]]
        if len(near) == 2 and (top, name) <= near[1]:
            continue
        found = (difflib.SequenceMatcher(None, key, keys[rows[j]]).ratio(), name)
        if len(near) < 2 or found > near[1]:
            near = sorted([*near, found], reverse=True)[:2]
    return near[0][1], near[0][0], near[0][0] - (near[1][0] if len(near) > 1 else 0.0)
