"""Scan de um vídeo de abertura: identifica cada carta revelada e o instante em que ela aparece.

Fluxo: frames a `analysis_fps` → matching em paralelo → "carta no topo" por frame →
segmentação temporal (cada nova carta no topo da pilha = uma carta revelada) →
recorte retificado e foil (pela estrutura do booster) de cada carta → `<run>/scan.json`.

Num cadastro, o vídeo pode mostrar várias cartas de uma vez (as páginas de um fichário): aí vale toda carta
reconhecida no frame, e cada carta é uma cópia enquanto continuar à vista (`_segment_grid`). O cadastro também aceita
uma foto: ela é um quadro só, e cada carta firme nela é uma cópia (`_photo_events`).
"""

from __future__ import annotations

import json
import math
import multiprocessing
import os
import shutil
import threading
from collections import Counter, deque
from dataclasses import dataclass, field
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from . import album, ann, db, footer, games, photo as photos, pile, resume as resume_mod, titlelang, titlename, titleversion, track
from .config import Settings, load_settings
from .foil import assign_foils, missing_rarity
from .index import all_art_groups, image_path, index_path, indexed_sets, load_index, load_rgb, root_sift
from .matcher import FRAME_FEATURES, MIN_AREA, Features, Matcher, detect, set_matcher
from .video import VideoInfo, probe, read_frame_at, read_frames, read_keyframes

Progress = Callable[[float | None, str], None]  # (fração 0..1 ou None, mensagem)

ANALYSIS_SHORT_SIDE = 1080
MIN_INLIERS = 12  # confiança mínima para um frame contar como "carta X no topo"
MIN_RUN = 3  # frames (na taxa de análise) para uma carta valer como revelada
BACKFILL_S = 2.0  # quanto o início de uma carta pode recuar até os primeiros matches fracos dela
GRID_SHORT_SIDE = 1620  # cadastro: as cartas são menores no frame (4 ou 9 por página), então mais resolução
GRID_FEATURES = 12000
GRID_MIN_INLIERS = 8  # cadastro: um match fraco conta se a carta firmar (MIN_INLIERS) em algum frame da sequência
GRID_CARDS = 9  # cadastro: até quantas cartas por frame (uma página de fichário de 9 bolsos)
VIDEO_MODES = ("pilha", "mesa", "fichario")  # como o cadastro em vídeo foi gravado (sem escolha: o scan decide)
GRID_MIN_RUN = 5  # cadastro: frames para a carta valer (a página parada); de passagem, ao virar a página, não conta
GRID_GAP_S = 3.0  # cadastro: a carta que some por mais que isso e volta é outra cópia (a página virou)
POCKET_MOVE = 0.5  # fichário: quanto (em cartas) a mesma cópia anda entre dois quadros em que aparece; o bolso vizinho fica a uma carta
GLIMPSE_WEAK_RUN = 2  # álbum: frames para a carta que não firmou ir para conferir, quando ela não aparece de outro jeito
RECHECK_BELOW = 60  # a carta que firmou com menos pontos que isso é conferida de novo com o índice completo do set
RECHECK_RATIO = 1.5  # a outra carta só toma o lugar com pelo menos isso vezes os pontos da escolhida...
RECHECK_MARGIN = 6  # ...e pelo menos esta diferença de pontos
RECHECK_MIN = 12  # ...e pontos suficientes para valer sozinha
GRID_OVERLAP = 0.3  # cadastro: dois matches no mesmo lugar do frame são a mesma carta (reimpressão, outra arte)
PHOTO_CARDS = 20  # foto: até quantas cartas (as cartas espalhadas na mesa passam das 9 de uma página)
PHOTO_SET_INLIERS = 15  # foto: o set entra se uma carta dele firmar com folga (sozinho, um set acha parecidas fracas)
PHOTO_MIN_INLIERS = 6  # foto: o menor match verificado vai para conferir (num quadro só, a carta não tem outros frames para firmar)
PHOTO_CANDIDATES = 60  # foto: as candidatas casadas no scan (as reimpressões da mesma arte dividem os votos e tomam as vagas)
PHOTO_MIN_AREA = 0.004  # foto: a menor carta, em fração da foto (a mesa com 40 cartas tem cada uma com 1,4 a 2%; o vídeo pede 2%)
PHOTO_REPEATS = 12  # foto: até quantas cópias da mesma carta (a #192 tem oito Fuga de Mana na mesa, e só uma entrava)
PHOTO_FIRM_INLIERS = 18  # foto: a carta fraca relida pelo recorte no índice completo do set entra com isso (a certa dá 20 a 93)
PHOTO_SIZE_RATIO = 2.2  # foto: um match com a área tanto assim maior ou menor que a mediana das cartas firmes não é uma carta
SCAN_VERSION = 1
# memória de cada processo de trabalho: os descritores (128 floats) mais as árvores do FLANN, ~2,3 GB por milhão
BYTES_PER_DESC = 128 * 4 * 4.5
DESC_BUDGET = 1_200_000  # acima disso (vários sets juntos), menos keypoints por carta em vez de estourar a memória
MIN_PER_CARD = 200


# --- processo de trabalho -------------------------------------------------------------------

_worker: dict = {}


def _init_worker(root: str, set_codes: list[str], per_card: int | None = None, grid: bool = False,
                 cards: int = GRID_CARDS, full: frozenset | None = None, photo: bool = False, repeats: int = 1) -> None:
    cv2.setNumThreads(1)
    settings = load_settings(Path(root))
    ref = load_index(settings, set_codes, per_card, full=full)
    _worker.update(ref=ref, matcher=Matcher(ref, nfeatures=GRID_FEATURES if grid else FRAME_FEATURES, pool=True,
                                            min_area=PHOTO_MIN_AREA if photo else MIN_AREA), grid=grid,
                   cards=cards, photo=photo, repeats=repeats)


def _crop(frame: np.ndarray, m, ref=None) -> tuple[np.ndarray, float]:
    """O recorte retificado da carta (JPEG) e a nitidez dele."""
    size = tuple(int(v) for v in (ref or _worker["ref"]).sizes[m.card])
    crop = cv2.warpPerspective(frame, m.H, size, flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
    jpg = cv2.imencode(".jpg", cv2.cvtColor(crop, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 90])[1]
    return jpg, float(cv2.Laplacian(cv2.cvtColor(crop, cv2.COLOR_RGB2GRAY), cv2.CV_32F).var())


FULL = np.float32([[0, 0], [1, 0], [1, 1], [0, 1]])  # o quadro, nas frações em que os contornos ficam


def _visible(quad) -> float:
    """A parte da carta que está dentro do quadro (0 a 1), pelo contorno dela em fração do quadro."""
    q = np.float32(quad)
    area = abs(cv2.contourArea(q))
    if area <= 1e-6:
        return 0.0
    try:
        inter, _ = cv2.intersectConvexConvex(q, FULL)
    except cv2.error:  # contorno torto (não convexo): vale o que está dentro, pelos cantos
        return float(np.mean([(0 <= x <= 1) and (0 <= y <= 1) for x, y in q]))
    return float(min(1.0, inter / area))


STILL_NOISE = 0.02  # o quadro do exemplar: o contorno da carta parada treme até isso (em tamanhos de carta por quadro)
STILL_SCALE = 0.02  # e o quadro que anda isso além do normal da carta vale a metade


def _best_frame(frames: list[dict]) -> dict:
    """O quadro do recorte da carta: muitos pontos casados, nítido e com a carta inteira à vista. Sem o último critério, a
    primeira passada da câmera pela carta (metade dela fora do quadro, ainda com muitos pontos na parte que aparece)
    ganhava da volta, com a carta inteira: o recorte saía cortado, com a faixa preta de fora do quadro."""
    return max(frames, key=lambda f: f["matches"][0]["inliers"] * np.sqrt(f["sharpness"])
               * _visible(f["matches"][0]["quad"]) ** 3 if f["matches"][0].get("quad") is not None
               else f["matches"][0]["inliers"] * np.sqrt(f["sharpness"]))


def _motion(frames: list[dict]) -> list[float | None]:
    """Quanto a carta anda em cada quadro, em tamanhos de carta por quadro da análise: a menor distância do contorno dele aos
    contornos dos quadros vizinhos (até 2 quadros de distância). None: sem contorno, ou nenhum vizinho com contorno."""
    quads = {f["i"]: np.float32(f["matches"][0]["quad"]) for f in frames if f["matches"][0].get("quad") is not None}
    out: list[float | None] = []
    for f in frames:
        steps = []
        if f["matches"][0].get("quad") is not None:
            q = np.float32(f["matches"][0]["quad"])
            size = np.array([np.linalg.norm(q[1] - q[0]) + np.linalg.norm(q[2] - q[3]),
                             np.linalg.norm(q[3] - q[0]) + np.linalg.norm(q[2] - q[1])]) / 2
            for d in (-2, -1, 1, 2):
                other = quads.get(f["i"] + d)
                if other is not None:
                    steps.append(float(np.linalg.norm((other - q) / np.maximum(size, 1e-6), axis=1).mean()) / abs(d))
        out.append(min(steps) if steps else None)
    return out


def _view_frame(frames: list[dict]) -> dict:
    """O quadro da foto do exemplar: o do `_best_frame`, contra o quadro em que a carta anda bem mais que nos outros dela. Sem
    isso, ganhava o quadro do dedo tirando a carta da pilha, com o contorno torto (o tapete que entra no recorte conta como
    nitidez): a Terramorphic Expanse da #88 saiu deslocada e com o polegar na arte, com o quadro limpo um décimo de segundo
    antes. Pesa só o que o quadro anda além do normal da carta (a mediana dos quadros dela, no mínimo a tremida do contorno):
    pesando o quanto ele anda, a mesa (a câmera anda o tempo todo) escolhia quadros com a carta saindo pela borda. Só a foto:
    o reconhecimento continua no quadro do `_best_frame` (o título e o rodapé lidos em outro quadro mudavam a lista)."""
    moving = _motion(frames)
    known = [m for m in moving if m is not None]
    usual = max(STILL_NOISE, float(np.median(known))) if known else STILL_NOISE

    def score(f: dict, m: float | None) -> float:
        top = f["matches"][0]
        s = top["inliers"] * np.sqrt(f["sharpness"])
        if top.get("quad") is not None:
            s *= _visible(top["quad"]) ** 3
        if m is not None and m > usual:
            s /= 1 + ((m - usual) / STILL_SCALE) ** 2
        return s

    return max(zip(frames, moving), key=lambda fm: score(*fm))[0]


def _overlap(a: np.ndarray, b: np.ndarray) -> float:
    """Quanto dois quadriláteros se cobrem, sobre a área do menor."""
    a, b = np.float32(a), np.float32(b)
    inter, _ = cv2.intersectConvexConvex(a, b)
    return inter / max(1e-6, min(cv2.contourArea(a), cv2.contourArea(b)))


def _analyze(job: tuple[int, np.ndarray]) -> dict:
    i, frame = job
    gray = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY)
    grid = _worker["grid"]
    matches = _worker["matcher"].match(gray, candidates=_worker["cards"] if grid else 4, repeats=_worker.get("repeats", 1))
    if _worker["photo"]:
        return _record(i, frame, _card_sized(matches), _worker["ref"], grid, PHOTO_MIN_INLIERS)
    return _record(i, frame, matches, _worker["ref"], grid)


def _card_sized(matches: list) -> list:
    """Foto: tira os matches com um tamanho que nenhuma carta da foto tem. As cartas de uma foto têm quase o mesmo
    tamanho; a arte de uma carta repetida noutro objeto (o emblema com a arte do planeswalker, na #78) dá uma "carta"
    com o dobro do tamanho, por cima das vizinhas, que tomaria o lugar delas. Com menos de 3 cartas firmes não há
    mediana em que confiar."""
    areas = [cv2.contourArea(np.float32(m.quad)) for m in matches]
    firm = [a for m, a in zip(matches, areas) if m.inliers >= MIN_INLIERS]
    if len(firm) < 3:
        return matches
    mid = float(np.median(firm))
    return [m for m, a in zip(matches, areas) if mid / PHOTO_SIZE_RATIO < a < mid * PHOTO_SIZE_RATIO]


def _record(i: int, frame: np.ndarray, matches: list, ref, grid: bool, floor: int = GRID_MIN_INLIERS) -> dict:
    """O que o scan guarda de um frame: as cartas casadas (e, no cadastro, o recorte de cada uma, a partir de `floor`
    pontos)."""
    h, w = frame.shape[:2]
    rec: dict = {
        "i": i,
        "matches": [
            {"card": m.card, "inliers": m.inliers, "votes": m.votes, "quad": (m.quad / [w, h]).round(4).tolist(),
             **({"langs": m.langs} if m.langs and len(m.langs) > 1 else {})}
            for m in matches[:3]
        ],
    }
    if grid:  # todas as cartas firmes do frame, cada uma num lugar (a mais forte fica com o lugar)
        kept: list = []
        langs: list[dict[str, int]] = []  # a mesma carta na imagem do outro idioma, no mesmo lugar: diz o idioma
        for m in matches:
            if m.inliers < floor:
                continue
            same = next((k for k, x in enumerate(kept) if _overlap(m.quad, x.quad) >= GRID_OVERLAP), None)
            if same is None:
                kept.append(m)
                langs.append(dict(m.langs) if m.langs else {ref.lang(m.card): m.inliers})
            elif ref.card_ids[kept[same].card] == ref.card_ids[m.card]:
                for lang, n in (m.langs or {ref.lang(m.card): m.inliers}).items():
                    langs[same][lang] = max(langs[same].get(lang, 0), n)
        rec["grid"] = []
        for m, lang in zip(kept, langs):
            jpg, sharp = _crop(frame, m, ref)
            rec["grid"].append({"card": m.card, "inliers": m.inliers, "quad": (m.quad / [w, h]).round(4).tolist(),
                                "crop": jpg, "sharpness": sharp, "langs": lang})
    elif matches and matches[0].inliers >= MIN_INLIERS:
        rec["crop"], rec["sharpness"] = _crop(frame, matches[0], ref)
    return rec


def _init_sift(grid: bool) -> None:
    cv2.setNumThreads(1)
    _worker["sift"] = cv2.SIFT_create(nfeatures=GRID_FEATURES if grid else FRAME_FEATURES)


def _sift_job(job: tuple[int, np.ndarray]) -> tuple[int, object]:
    i, frame = job
    return i, detect(_worker["sift"], cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY))


def shared_records(frames, matcher: Matcher, grid: bool, workers: int, progress, cards: int = GRID_CARDS,
                   repeats: int = 1) -> list[dict]:
    """O scan dos frames com UM índice só: os processos fazem o SIFT (sem índice, quase sem memória) e o processo principal
    casa os pontos em threads (o OpenCV solta o GIL na busca). O resultado é o mesmo do `_analyze`, que carrega uma cópia do
    índice por processo: com muitos sets isso limitava o scan a 2 processos pela memória."""
    spawn = multiprocessing.get_context("spawn")
    candidates = cards if grid else 4
    records: list[dict] = []
    sifting: deque = deque()  # (i, frame, futuro do SIFT)
    matching: deque = deque()  # futuros da busca, na ordem dos frames

    def match_job(i: int, frame: np.ndarray, feats) -> dict:
        return _record(i, frame, matcher.match(feats, candidates=candidates, repeats=repeats), matcher.ref, grid)

    with ProcessPoolExecutor(workers, spawn, _init_sift, (grid,)) as procs, ThreadPoolExecutor(workers) as threads:

        def promote(block: bool) -> None:  # SIFT pronto → busca no índice (com `block`, espera o mais antigo)
            while sifting and (block or sifting[0][2].done()):
                i, frame, fut = sifting.popleft()
                matching.append(threads.submit(match_job, i, frame, fut.result()[1]))
                block = False

        def finish(block: bool) -> None:  # busca pronta → registro (com `block`, espera o mais antigo)
            while matching and (block or matching[0].done()):
                records.append(matching.popleft().result())
                progress(len(records))
                block = False

        for i, frame in enumerate(frames):
            sifting.append((i, frame, procs.submit(_sift_job, (i, frame))))
            promote(False)
            finish(False)
            while len(sifting) + len(matching) >= workers * 3:  # limita os frames na memória
                finish(True) if matching else promote(True)
                promote(False)
        while sifting:
            promote(True)
        while matching:
            finish(True)
    return records


# --- orquestração ---------------------------------------------------------------------------


def _mem_available() -> int:
    """A memória livre de agora (MemAvailable), em bytes; sem /proc, um palpite conservador."""
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) * 1024
    except OSError:
        pass
    return 8 << 30


LIGHT_PER_CARD = 250  # detecção de sets: keypoints por carta no índice leve (só os da arte)
LIGHT_BUDGET = 1_500_000  # descritores do índice leve por lote (~2,5 GB de memória; Magic inteiro, 15 milhões, passava de 26 GB)


def light_batches(settings: Settings, set_codes: list[str], budget: int | None = None) -> list[list[str]]:
    """Os sets em lotes seguidos, cada um com no máximo `budget` descritores no índice leve (um set grande vai sozinho).
    Só as contagens são lidas: os descritores ficam no disco."""
    budget = LIGHT_BUDGET if budget is None else budget
    batches: list[list[str]] = []
    size = 0
    for code in set_codes:
        with np.load(index_path(settings, code)) as z:
            n = int(np.minimum(z["counts"], LIGHT_PER_CARD).sum())
        if not batches or size + n > budget:
            batches.append([])
            size = 0
        batches[-1].append(code)
        size += n
    return batches


def plan_workers(settings: Settings, set_codes: list[str], available: int | None = None,
                 shared: bool = False, full: frozenset | None = None) -> tuple[int | None, int]:
    """Quantos keypoints por carta e quantos processos cabem na memória. Cada processo carrega o índice inteiro dos
    sets: com muitos sets (um cadastro de coleção), um índice cheio por processo derrubava o scan por falta de
    memória. Devolve (`per_card`, ou None para o índice cheio; processos).

    Com `shared` (o scan com um índice só, no processo principal) a memória é de uma cópia só: o orçamento de descritores
    pode ser bem maior (mais pontos por carta acham mais cartas pequenas ou borradas, como numa gravação de tela) e todos
    os processos de trabalho podem rodar, porque eles só fazem o SIFT. O orçamento do índice único é fixo
    (`shared_index_budget`): tirado da memória livre, a mesma pipeline, com os mesmos sets, achou 60 cartas com o PC ocupado
    e 59 com ele livre. Com pouca memória, o scan espera (`wait_for_memory`) em vez de encolher o índice."""
    budget = DESC_BUDGET
    if shared:
        budget = settings.shared_index_budget
    entries = total = extra = 0
    counts_by_set = []
    for code in set_codes:
        with np.load(index_path(settings, code)) as z:  # só as contagens (e os ids): os descritores ficam no disco
            counts = z["counts"]
            entries += len(counts)
            total += int(counts.sum())
            counts_by_set.append((counts, z["card_ids"] if full else None))
    per_card = None
    if total > budget and entries:
        per_card = max(MIN_PER_CARD, budget // entries)
        total = entries * per_card
        if full:  # as cartas vistas na detecção ficam inteiras: o que passa do teto delas entra na conta
            for counts, ids in counts_by_set:
                extra += int(sum(max(0, int(n) - per_card) for n, cid in zip(counts, ids) if str(cid) in full))
        total += extra
    if shared:
        return per_card, settings.workers
    per_worker = total * BYTES_PER_DESC
    free = (_mem_available() if available is None else available) * 0.6  # o servidor e o resto do PC continuam rodando
    return per_card, max(1, min(settings.workers, int(free // per_worker)))




MEMORY_WAIT_S = 600  # quanto o scan espera a memória livre chegar ao que o índice único precisa, antes de seguir assim mesmo
MEMORY_POLL_S = 10


def shared_index_bytes(settings: Settings, set_codes: list[str], per_card: int | None, full: frozenset | None = None) -> int:
    """A memória do índice único do scan, com os pontos por carta do plano (as cartas de `full` ficam inteiras)."""
    total = 0
    for code in set_codes:
        with np.load(index_path(settings, code)) as z:
            counts, ids = z["counts"], (z["card_ids"] if full else None)
        if per_card is None:
            total += int(counts.sum())
        else:
            total += int(np.minimum(counts, per_card).sum())
            if full:
                total += int(sum(max(0, int(n) - per_card) for n, cid in zip(counts, ids) if str(cid) in full))
    return int(total * BYTES_PER_DESC)


def wait_for_memory(need: int, progress: Progress, sleep=None) -> bool:
    """Espera a memória livre chegar a `need` bytes (mais 1 GB para o resto do scan), até `MEMORY_WAIT_S`. Devolve se chegou:
    o índice não encolhe com o PC ocupado (o resultado mudaria), e passado o tempo o scan segue assim mesmo."""
    import time

    sleep = sleep or time.sleep
    want = need + (1 << 30)
    waited = 0
    while _mem_available() < want:
        if waited >= MEMORY_WAIT_S:
            return False
        progress(None, f"Esperando memória livre para o reconhecimento ({want / 2**30:.0f} GB; livre: {_mem_available() / 2**30:.0f} GB)")
        sleep(MEMORY_POLL_S)
        waited += MEMORY_POLL_S
    return True


GRID_DETECT_FPS = 4.0  # cadastro: frames por segundo na detecção dos sets...
GRID_DETECT_FRAMES = 160  # ...e o máximo de frames do vídeo todo (um vídeo longo analisa menos por segundo)
DETECT_THREADS = 8  # as threads da detecção dos sets (no máximo metade dos núcleos)
SET_CANDIDATE_INLIERS = 6  # cadastro: um set visto com pelo menos isso, no índice leve, é conferido com o índice dele
SET_CANDIDATES = 20  # até quantos sets candidatos conferir (com 6, os sets de um vídeo com muitos sets de poucas cartas ficavam de fora: na #80, 4 sets perdidos)
SET_CHECK_FRAMES = 3  # os frames em que o candidato apareceu melhor


def detect_sets(settings: Settings, info: VideoInfo, progress: Progress, game: str = "lorcana",
                every: bool = False, weak: list | None = None, seen_cards: set | None = None) -> list[str]:
    """Descobre de que set(s) são as cartas usando um índice leve com todos os sets do jogo e ~40 frames. O índice leve
    é casado em lotes de sets (`light_batches`), para a memória não crescer junto com o número de sets.

    Numa abertura, o set do booster é o que domina, e os sets que aparecem pouco são ruído. Com `every` (um cadastro
    de coleção, como um fichário com várias cartas por página), cada set conta: vale toda carta reconhecida no frame,
    com mais frames, e entra todo set visto pelo menos duas vezes.

    No cadastro, o índice leve mistura dezenas de sets e perde cartas: um set que aparece só de leve (a partir de
    SET_CANDIDATE_INLIERS pontos) é conferido com o índice inteiro dele, nos frames em que apareceu melhor. Os que não
    firmarem vão para `weak` (código e pontos), para a pessoa conferir na página."""
    available = indexed_sets(settings, game)
    if not available:
        raise RuntimeError(f"Nenhum set de {games.get(game).short} reconhecido em vídeo ainda: baixe os sets na aba Sets "
                           "(ou `cardline sync`).")
    if len(available) == 1:
        return available
    engine = ann.open_engine(settings, game, available) if settings.matcher_engine == "hnsw" else None
    if engine is not None:  # o índice HNSW de todos os sets: um lote só, as reimpressões já vêm nos grupos dele
        batches = [None]
        groups, entry_set = engine.ref.groups, np.array(engine.ref.card_sets)
    else:
        batches = light_batches(settings, available)
        groups, sizes = all_art_groups(settings, available)  # as reimpressões se reconhecem entre os lotes
        entry_set = np.repeat(np.array(available), sizes)
    n_cand = int(engine.batch_of.max()) + 1 if engine is not None else 1  # cada lote do FLANN dava suas candidatas: o índice único dá o mesmo total
    sets_of_group: dict[int, set[str]] = {}
    for group, code in zip(groups.tolist(), entry_set.tolist()):
        sets_of_group.setdefault(group, set()).add(code)
    fps = min(GRID_DETECT_FPS, GRID_DETECT_FRAMES / max(info.duration, 1)) if every else min(2.0, 40 / max(info.duration, 1))
    side = GRID_SHORT_SIDE if every else ANALYSIS_SHORT_SIDE
    frames = _keyframes(settings, info, side) if settings.detect_keyframes and not every else None
    expected = len(frames) if frames is not None else int(info.duration * fps) + 1
    work = expected * (1 + len(batches))
    # as threads dos pontos e da busca (pouca memória cada: o frame e os pontos dele; o `workers` limita os processos que montam
    # índices inteiros), cada uma num núcleo: na #88, o SIFT de 24 frames levava 16,4 s com o OpenCV em todos os núcleos, 9,4 s
    # em 8 threads de um núcleo e 26,5 s em 3 (os mesmos pontos em todos)
    threads = max(1, min(DETECT_THREADS, (os.cpu_count() or 2) // 2))
    cv_threads = cv2.getNumThreads()
    if threads > 1:
        cv2.setNumThreads(1)
    try:
        local = threading.local()

        def points(frame: np.ndarray) -> Features | None:
            """Os pontos de um frame, cada thread com o seu SIFT (o mesmo resultado de um só: o SIFT não sorteia nada)."""
            if getattr(local, "sift", None) is None:
                local.sift = cv2.SIFT_create(nfeatures=GRID_FEATURES if every else FRAME_FEATURES)
            return detect(local.sift, cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY), compact=True)

        feats = []  # os pontos de cada frame: achados uma vez (em `threads` threads, na ordem dos frames), casados com cada lote

        def take(pending: deque) -> None:
            feats.append(pending.popleft().result())
            progress(0.9 * len(feats) / work, f"Detectando os sets das cartas ({len(feats)}/{expected})" if every
                     else f"Detectando o set do booster ({len(feats)}/{expected})")

        with ThreadPoolExecutor(threads) as pool:
            pending: deque = deque()
            for frame in frames if frames is not None else read_frames(info, side, fps=fps):
                pending.append(pool.submit(points, frame))
                while len(pending) > 2 * threads or (pending and pending[0].done()):  # poucos frames na memória
                    take(pending)
            while pending:
                take(pending)
        # cada lote de sets tem o índice leve na memória só enquanto é casado: todos juntos (115 sets de Magic) passavam de 26 GB
        hits: list[list[tuple[int, str, int, str]]] = [[] for _ in feats]  # por frame: (pontos, set, grupo de arte, carta)
        first = 0  # os lotes são sets seguidos: a fatia dos grupos de arte é a deles
        for b, batch in enumerate(batches, 1):
            if engine is not None:
                ref, matcher = engine.ref, ann.AnnMatcher(engine, GRID_FEATURES if every else FRAME_FEATURES)
            else:
                last = first + sum(sizes[available.index(code)] for code in batch)
                ref = load_index(settings, batch, per_card=LIGHT_PER_CARD, groups=groups[first:last])
                first = last
                matcher = Matcher(ref, nfeatures=GRID_FEATURES if every else FRAME_FEATURES)

            def found(f: Features | None, matcher=matcher, ref=ref) -> list[tuple[int, str, int, str]]:
                return [(m.inliers, ref.card_sets[m.card], int(ref.groups[m.card]), ref.card_ids[m.card])
                        for m in matcher.match(f, candidates=(GRID_CARDS if every else 4) * n_cand)]

            # os frames casados em `threads` threads (cada frame sozinho, e nem a busca nem a homografia sorteiam pelo gerador
            # do OpenCV: o resultado de um por vez; as árvores do FLANN de cada lote são montadas aqui, na sequência de sempre)
            if engine is not None and threads > 1:
                import faiss

                omp = faiss.omp_get_max_threads()
                faiss.omp_set_num_threads(1)
            try:
                with ThreadPoolExecutor(threads) as pool:
                    for n, got in enumerate(pool.map(found, feats)):
                        progress(0.9 * (expected * b + n + 1) / work, f"Detectando os sets das cartas (lote {b}/{len(batches)})"
                                 if len(batches) > 1 else f"Detectando os sets das cartas ({n + 1}/{expected})" if every
                                 else f"Detectando o set do booster ({n + 1}/{expected})")
                        hits[n] += got
            finally:
                if engine is not None and threads > 1:
                    faiss.omp_set_num_threads(omp)
            del matcher, ref
    finally:
        cv2.setNumThreads(cv_threads)
    engine = None
    ann.release()  # a conferência dos sets carrega o índice inteiro de cada candidato (o PLST passa de 8 GB): sem o HNSW junto
    if seen_cards is not None:  # as cartas que apareceram no vídeo (mesmo de leve): o scan guarda todos os pontos delas
        seen_cards.update(card for found in hits for inliers, _, _, card in found if inliers >= SET_CANDIDATE_INLIERS)
    tally: dict[str, int] = {}
    seen: dict[str, list[tuple[int, float]]] = {}  # cadastro: cada set visto, com (pontos, instante)
    for n, found in enumerate(hits):
        found.sort(key=lambda h: -h[0])
        # reimpressões com a mesma arte em outro set não dizem nada sobre o set do booster
        for inliers, code, group, _ in found[: GRID_CARDS if every else 1]:
            if every:
                seen.setdefault(code, []).append((inliers, n / fps))
            if inliers >= MIN_INLIERS and len(sets_of_group[group]) == 1:
                tally[code] = tally.get(code, 0) + 1
    total = sum(tally.values())
    least = 2 if every else max(2, 0.15 * total)
    found_sets = sorted(c for c, n in tally.items() if n >= least)
    if every:
        found_sets += _confirm_sets(settings, info, progress, seen, found_sets, weak)
    if not found_sets and not tally:
        raise RuntimeError(f"Nenhuma carta reconhecida no vídeo. {NO_MATCH_HINT}")
    return sorted(found_sets) or [max(tally, key=tally.get)]


MIN_KEYFRAMES = 12  # com menos quadros-chave que isso (um vídeo com poucos), a detecção lê o vídeo por taxa de frames
MAX_DETECT_FRAMES = 40  # quadros analisados na detecção do set de um booster (como na leitura por taxa de frames)


def _keyframes(settings: Settings, info: VideoInfo, side: int) -> list[np.ndarray] | None:
    """Os quadros da detecção de um booster, só dos quadros-chave; None quando não servem (poucos ou vídeo longo)."""
    frames = read_keyframes(info, side)
    if frames is None or len(frames) < MIN_KEYFRAMES:
        return None
    step = len(frames) / MAX_DETECT_FRAMES
    return [frames[int(i * step)] for i in range(MAX_DETECT_FRAMES)] if step > 1 else frames


NO_MATCH_HINT = ("O reconhecimento só conhece os sets que o cardline já baixou: se a carta é de um set que ele ainda não tem "
                 "(um Commander, uma edição nova), peça para o administrador baixar o set; senão, filme ou fotografe de novo "
                 "com a carta inteira, sem reflexo e sem dedo na frente.")


def _confirm_sets(settings: Settings, info: VideoInfo, progress: Progress, seen: dict[str, list[tuple[int, float]]],
                  found: list[str], weak: list | None) -> list[str]:
    """Cadastro: confere com o índice inteiro de cada set os que o índice leve viu só de leve. Devolve os que firmaram
    (uma carta com MIN_INLIERS pontos); os outros vão para `weak`."""
    candidates = sorted(((max(v)[0], code) for code, v in seen.items() if code not in found
                         and max(v)[0] >= SET_CANDIDATE_INLIERS), reverse=True)[:SET_CANDIDATES]
    confirmed = []
    moments = [[t for _, t in sorted(seen[code], reverse=True)[:SET_CHECK_FRAMES]] for _, code in candidates]
    # os quadros do candidato seguinte são lidos do vídeo enquanto o índice deste é montado (aqui, um por vez: as árvores do
    # FLANN de cada um saem do gerador do OpenCV na mesma sequência de sempre)
    with ThreadPoolExecutor(SET_CHECK_FRAMES) as pool:
        def read(k: int) -> list:
            return [pool.submit(read_frame_at, info, t, GRID_SHORT_SIDE) for t in moments[k]] if k < len(candidates) else []

        ahead = read(0)
        for k, (best, code) in enumerate(candidates):
            progress(0.9 + 0.1 * k / len(candidates), f"Conferindo o set {games.short_code(code)} ({k + 1}/{len(candidates)})")
            frames, ahead = ahead, read(k + 1)
            matcher = Matcher(load_index(settings, [code]), nfeatures=GRID_FEATURES)
            hit = 0
            for frame in frames:
                hit = max([hit] + [m.inliers for m in matcher.match(cv2.cvtColor(frame.result(), cv2.COLOR_RGB2GRAY), candidates=GRID_CARDS)])
                if hit >= MIN_INLIERS:
                    break
            if hit >= MIN_INLIERS:
                confirmed.append(code)
            elif weak is not None:
                weak.append({"code": code, "inliers": int(max(best, hit))})
    return confirmed


_photo: dict = {}


def _init_photo(root: str, gray: np.ndarray) -> None:
    cv2.setNumThreads(1)
    _photo.update(settings=load_settings(Path(root)), gray=gray)


def _photo_hits(code: str, settings: Settings | None = None, gray: np.ndarray | None = None) -> list[tuple[str, int]]:
    """As cartas de um set casadas na foto, com os pontos, pelo índice inteiro só dele (no processo de trabalho, a
    foto e a configuração vêm do `_init_photo`)."""
    settings = settings or _photo["settings"]
    matcher = Matcher(load_index(settings, [code]), nfeatures=GRID_FEATURES, min_area=PHOTO_MIN_AREA)
    found = matcher.match(_photo["gray"] if gray is None else gray, candidates=PHOTO_CARDS)
    return [(matcher.ref.card_ids[m.card], m.inliers) for m in found]


def photo_sets(settings: Settings, still: np.ndarray, progress: Progress, game: str = "lorcana",
               seen_cards: set | None = None, codes: list[str] | None = None) -> list[str]:
    """Os sets das cartas de uma foto. O índice leve com todos os sets, que no vídeo soma dezenas de frames, num
    quadro só acha uma carta ou duas: aqui cada set é procurado com o índice dele, inteiro (~2 s por set).

    `seen_cards` recebe as cartas casadas nos sets que entraram: com muitos sets, o scan usa o índice leve, e a carta
    que aqui casou com 67 pontos lá casava com 7 e sumia (na #78). Com elas inteiras no índice do scan, firmam.
    `codes` limita a busca a esses sets (os escolhidos pela pessoa)."""
    available = indexed_sets(settings, game)
    if codes is not None:
        available = [c for c in available if c in codes]
    if not available:
        raise RuntimeError(f"Nenhum set de {games.get(game).short} reconhecido ainda: baixe os sets na aba Sets "
                           "(ou `cardline sync`).")
    if len(available) == 1:
        return available
    gray = cv2.cvtColor(still, cv2.COLOR_RGB2GRAY)
    found = []

    def take(n: int, code: str, hits: list[tuple[str, int]]) -> None:
        progress(n / len(available), f"Procurando as cartas da foto nos sets ({n}/{len(available)})")
        if any(inliers >= PHOTO_SET_INLIERS for _, inliers in hits):
            found.append(code)
            if seen_cards is not None:
                seen_cards.update(card for card, inliers in hits if inliers >= SET_CANDIDATE_INLIERS)

    if settings.parallel_photo_sets and len(available) > 1:
        # todos os sets, como no varrimento de sempre (um atalho por candidatos perdia os sets fracos de uma página com
        # cartas de vários sets), mas em vários processos, cada um com o índice inteiro de um set por vez
        spawn = multiprocessing.get_context("spawn")
        with ProcessPoolExecutor(min(settings.workers, len(available)), spawn, _init_photo, (str(settings.root), gray)) as ex:
            for n, (code, hits) in enumerate(zip(available, ex.map(_photo_hits, available)), 1):
                take(n, code, hits)
    else:
        for n, code in enumerate(available, 1):
            take(n, code, _photo_hits(code, settings, gray))
    if not found:
        raise RuntimeError(f"Nenhuma carta reconhecida na foto. {NO_MATCH_HINT}")
    return found


def _segment(records: list[dict], fps: float, key=lambda card: card) -> list[dict]:
    """Agrupa os frames em cartas reveladas: cada sequência estável de uma nova carta no topo. `key` junta as entradas
    do índice que são a mesma carta (a imagem em inglês e a em português)."""
    runs: list[dict] = []
    for rec in records:
        top = rec["matches"][0] if rec["matches"] else None
        if not top or top["inliers"] < MIN_INLIERS:
            continue  # frame sem carta confiável (mão na frente, borrão): não quebra a sequência
        if runs and runs[-1]["card"] == key(top["card"]):
            runs[-1]["frames"].append(rec)
        else:
            runs.append({"card": key(top["card"]), "frames": [rec]})
    events: list[dict] = []
    for run in runs:
        if len(run["frames"]) < MIN_RUN:
            continue  # carta de passagem / ruído
        if events and events[-1]["card"] == run["card"]:
            events[-1]["frames"] += run["frames"]
        else:
            events.append(run)
    # a carta costuma entrar borrada/em movimento: recua o início até os primeiros matches (fracos) dela
    prev_end = -1
    for ev in events:
        first = ev["frames"][0]["i"]
        ev["start"] = first
        for j in range(first - 1, max(prev_end, first - int(BACKFILL_S * fps) - 1), -1):
            top = records[j]["matches"][0] if records[j]["matches"] else None
            if top and key(top["card"]) == ev["card"]:
                ev["start"] = j
            elif top and top["inliers"] >= MIN_INLIERS:
                break  # outra carta firme no topo
        prev_end = ev["frames"][-1]["i"]
    return events


def _segment_grid(records: list[dict], fps: float, key=lambda card: card, weak: list | None = None,
                  glimpses: bool = False, art=lambda card: card, name=None) -> list[dict]:
    """Cadastro com várias cartas por frame: cada carta vira uma cópia enquanto continua à vista; se ela some por mais
    de `GRID_GAP_S` e volta, é outra cópia (a página seguinte tem a mesma carta). Os eventos saem no formato do
    `_segment` (cada frame com a carta como `matches[0]`), na ordem em que as cartas aparecem.

    `glimpses` (o álbum): a carta vista só de relance (a página virando, a mão na frente) vale se firmou e se ela, nem outra
    impressão com a mesma arte (`art`), não aparece de outro jeito no vídeo: preenche uma falta e nunca vira uma segunda cópia
    da carta que a página parada mostra. A que não firmou vai para conferir com menos frames (`GLIMPSE_WEAK_RUN`). No álbum,
    a cópia é o bolso da página (`_by_pocket`), não a carta: duas iguais lado a lado são duas cópias, e a reimpressão ou a
    versão encantada que casa no mesmo bolso em alguns quadros é a mesma cópia (`name`: o nome da carta de cada entrada)."""
    hits: dict[int, list[dict]] = {}
    seen_all: list[dict] = []
    for rec in records:
        for m in rec.get("grid", []):
            hit = {"i": rec["i"], "matches": [m], "crop": m["crop"], "sharpness": m["sharpness"]}
            hits.setdefault(key(m["card"]), []).append(hit)
            seen_all.append(hit)
    events = []
    if glimpses:  # o fichário: uma cópia por bolso da página, com a carta que mais casou nele
        pages = album.page_views(records, MIN_INLIERS, key)
        page_of = lambda i: next((n for n, (a, b) in enumerate(pages) if a <= i <= b), None)  # noqa: E731
        events = [{"card": _main_card(run, key), "frames": run} for run in _by_pocket(seen_all, fps, page_of, name or key)]
        hits = {}
    for card, frames in hits.items():
        run = [frames[0]]
        for f in frames[1:]:
            if f["i"] - run[-1]["i"] > GRID_GAP_S * fps:
                events.append({"card": card, "frames": run})
                run = []
            run.append(f)
        events.append({"card": card, "frames": run})
    peak = lambda ev: max(f["matches"][0]["inliers"] for f in ev["frames"])  # noqa: E731
    firm = lambda ev: peak(ev) >= MIN_INLIERS  # noqa: E731
    if weak is not None:  # parada à vista, mas sem firmar (reflexo do holo, carta torta): para conferir
        weak += [ev for ev in events if len(ev["frames"]) >= (GLIMPSE_WEAK_RUN if glimpses else GRID_MIN_RUN) and not firm(ev)]
    kept = [ev for ev in events if len(ev["frames"]) >= GRID_MIN_RUN and firm(ev)]
    if glimpses:
        seen = {art(ev["card"]) for ev in kept}
        at = {}  # arte → os quadros em que uma cópia mantida dela aparece
        for ev in kept:
            at.setdefault(art(ev["card"]), set()).update(f["i"] for f in ev["frames"])
        # a cópia curta que aparece no mesmo quadro que outra da mesma arte é outra cópia (a terceira Moana Self-Taught
        # Sailor da #126, firme em 3 quadros ao lado das outras duas), não um relance dela
        beside = [ev for ev in events if len(ev["frames"]) < GRID_MIN_RUN and firm(ev) and art(ev["card"]) in seen
                  and any(f["i"] in at[art(ev["card"])] for f in ev["frames"])]
        kept += beside
        best: dict = {}  # um relance por arte: dois relances da mesma carta não se separam de uma cópia só
        for ev in events:
            if len(ev["frames"]) < GRID_MIN_RUN and firm(ev) and art(ev["card"]) not in seen:
                if art(ev["card"]) not in best or peak(ev) > peak(best[art(ev["card"])]):
                    best[art(ev["card"])] = ev
        kept += best.values()
    events = kept
    for ev in events:
        ev["start"] = ev["frames"][0]["i"]
    return sorted(events, key=lambda ev: (ev["start"], ev["frames"][0]["matches"][0]["quad"][0][1],
                                          ev["frames"][0]["matches"][0]["quad"][0][0]))  # na página: de cima para baixo


def _by_pocket(frames: list[dict], fps: float, page_of=lambda i: None, name=lambda card: card) -> list[list[dict]]:
    """O fichário: as aparições separadas por lugar, seja qual for a carta casada em cada quadro (a reimpressão, a versão
    encantada e o casamento errado de um quadro caem no mesmo bolso). Cada aparição continua a cópia que estava a menos de
    `POCKET_MOVE` carta dela no quadro anterior em que apareceu (até `GRID_GAP_S` antes), na mesma página (`page_of`: o
    trecho de `album.page_views`; None na virada) e com o mesmo nome (`name`: a reimpressão sim, outra carta não; o casamento
    fraco, abaixo de `MIN_INLIERS`, é ruído e fica no bolso enquanto a carta dele firmou há até `GRID_MIN_RUN` quadros; depois,
    é a carta da página seguinte que não firma, e vira a cópia dela, para conferir). A página que mostra uma carta só não vira trecho, e a carta
    firme de outro nome no bolso diz que ela virou (a Moana Born Leader e a Moana Self-Taught Sailor no meio de duas páginas
    seguidas da #126). Duas no mesmo quadro são duas cópias. Num quadro, os pares mais perto se ligam primeiro."""
    runs: list[list[dict]] = []
    page: dict[int, int | None] = {}  # id da cópia → a página em que ela está
    named: dict[int, str] = {}  # id da cópia → o nome da carta dela: o da primeira que casou (a fraca também)
    firmed: dict[int, int] = {}  # id da cópia → o último quadro em que ela firmou
    by_i: dict[int, list[dict]] = {}
    for f in frames:
        by_i.setdefault(f["i"], []).append(f)
    for i, now in sorted(by_i.items()):
        here = page_of(i)
        open_ = [r for r in runs if i - r[-1]["i"] <= GRID_GAP_S * fps and r[-1]["i"] != i
                 and (here is None or page[id(r)] is None or page[id(r)] == here)]
        pairs = []
        for a, f in enumerate(now):
            q = np.float32(f["matches"][0]["quad"])
            size = np.ptp(q, axis=0)
            firm = f["matches"][0]["inliers"] >= MIN_INLIERS
            mine = name(f["matches"][0]["card"])
            for b, r in enumerate(open_):
                if named[id(r)] != mine and (firm or i - firmed[id(r)] > GRID_MIN_RUN):
                    continue
                d = float(np.max(np.abs(q.mean(axis=0) - np.float32(r[-1]["matches"][0]["quad"]).mean(axis=0)) / np.maximum(size, 1e-6)))
                if d <= POCKET_MOVE:
                    pairs.append((d, a, b))
        joined: dict[int, int] = {}
        for _, a, b in sorted(pairs):
            if a not in joined and b not in joined.values():
                joined[a] = b
        for a, f in enumerate(now):
            r = open_[joined[a]] if a in joined else None
            if r is None:
                runs.append(r := [])
                page[id(r)], named[id(r)], firmed[id(r)] = here, name(f["matches"][0]["card"]), -GRID_GAP_S * fps
            r.append(f)
            page[id(r)] = here if here is not None else page[id(r)]
            if f["matches"][0]["inliers"] >= MIN_INLIERS:
                firmed[id(r)] = i
    return runs


def _main_card(run: list[dict], key) -> int:
    """A impressão de uma cópia do fichário: a que somou mais pontos nos quadros dela (a reimpressão com a mesma arte casa
    no mesmo bolso em alguns quadros)."""
    score: Counter = Counter()
    for f in run:
        score[key(f["matches"][0]["card"])] += f["matches"][0]["inliers"]
    return score.most_common(1)[0][0]


def _photo_events(rec: dict, key=lambda card: card) -> list[dict]:
    """Foto: cada carta firme do quadro é uma cópia, no formato do `_segment`, na ordem de leitura: de cima para
    baixo, e da esquerda para a direita em cada fileira. As cópias iguais na mesa vêm cada uma no seu lugar
    (`PHOTO_REPEATS`)."""
    events = [{"card": key(m["card"]), "start": 0,
               "frames": [{"i": 0, "matches": [m], "crop": m["crop"], "sharpness": m["sharpness"]}]}
              for m in rec.get("grid", []) if m["inliers"] >= MIN_INLIERS]
    return photos.reading_order(events, lambda ev: np.array(ev["frames"][0]["matches"][0]["quad"]))


def _photo_firm(s: "Scan") -> None:
    """Foto: a carta que casou de leve (entre PHOTO_MIN_INLIERS e MIN_INLIERS) relida pelo recorte, já endireitado, no índice
    COMPLETO do set dela. Numa foto de mesa com 50 sets achados, o scan usa o índice leve (poucos pontos por carta), e a cópia
    repetida ou com reflexo casa com 6 a 11 pontos: ia para conferir. No índice completo, a mesma carta dá 20 a 93 (as 22 fracas
    das fotos #186 a #192, todas certas); a carta errada não acha a dela no set. Entra a que firmar com PHOTO_FIRM_INLIERS, se
    for a mesma carta; o resto continua para conferir."""
    weak = [m for m in s.records[0].get("grid", []) if m["inliers"] < MIN_INLIERS]
    sets: dict[str, list[dict]] = {}
    for m in weak:
        sets.setdefault(s.ref.card_sets[s.key(m["card"])], []).append(m)
    for k, (code, group) in enumerate(sorted(sets.items())):
        s.progress(k / len(sets), f"Conferindo as cartas fracas da foto ({games.short_code(code)})")
        crops = [cv2.imdecode(np.asarray(m["crop"]).reshape(-1), cv2.IMREAD_GRAYSCALE) for m in group]
        for m, ranked in zip(group, _rank_in_set(s.settings, code, crops)):
            n = max((n for cid, _, n in ranked if cid == s.card_of(m["card"])), default=0)
            if n >= PHOTO_FIRM_INLIERS and ranked[0][2] == n:
                m["inliers"] = n


PHOTO_BOX_SETS = 3  # foto: a carta sem leitura é procurada nos sets mais votados por ela no índice HNSW de todos os sets
PHOTO_BOX_SIDE = 4000  # foto: o recorte da carta sem leitura sai da foto neste tamanho (o lado menor), não do quadro da análise


def _photo_boxes(s: "Scan") -> None:
    """Foto: a carta que não casou nada (a sleeve brilhante apaga os pontos da arte) tem o contorno de carta. Os retângulos do
    tamanho das cartas lidas, onde nenhuma foi lida (`photos.card_boxes`), são recortados da foto na resolução original e
    procurados no índice HNSW de todos os sets (os mais votados, entre os do scan) e depois no índice completo de cada um: entra a
    carta que firmar com PHOTO_FIRM_INLIERS. Nas fotos #186, #188 e #192, 8 de 9 (a Skullclamp de sleeve, o Lotus Petal)."""
    rec = s.records[0]
    h, w = s.still.shape[:2]
    known = [np.float32(np.array(m["quad"]) * [w, h]) for m in rec.get("grid", [])]
    boxes = photos.card_boxes(s.still, [q for q, m in zip(known, rec.get("grid", [])) if m["inliers"] >= MIN_INLIERS])
    boxes = [b for b in boxes if not any(photos._overlap(b, q) > photos.BOX_OVERLAP for q in known)]
    if not boxes:
        return
    engine = ann.open_engine(s.settings, s.game, indexed_sets(s.settings, s.game))
    if engine is None and len(s.set_codes) > PHOTO_BOX_SETS:
        return  # sem o HNSW (Pokémon), procurar em dezenas de sets custaria minutos por carta
    big, _ = photos.load(s.video, PHOTO_BOX_SIDE)
    scale = big.shape[0] / h
    sift = cv2.SIFT_create(nfeatures=GRID_FEATURES)
    portrait = np.float32([[0, 0], [488, 0], [488, 680], [0, 680]])
    wanted = set(s.set_codes)
    for k, box in enumerate(boxes):
        s.progress(k / len(boxes), f"Olhando as cartas sem leitura da foto ({k + 1}/{len(boxes)})")
        q = box * scale
        if np.linalg.norm(q[1] - q[0]) > np.linalg.norm(q[2] - q[1]):
            q = np.roll(q, 1, axis=0)  # em pé: o lado curto em cima
        to_crop = cv2.getPerspectiveTransform(np.float32(q), portrait)
        crop = cv2.cvtColor(cv2.warpPerspective(big, to_crop, (488, 680)), cv2.COLOR_RGB2GRAY)
        if engine is not None:
            feats = detect(sift, crop)
            if feats is None:
                continue
            by_set, _ = ann.votes(engine, root_sift(feats.desc))
            codes = [c for c, _ in sorted(by_set.items(), key=lambda kv: -kv[1]) if c in wanted][:PHOTO_BOX_SETS]
        else:
            codes = list(s.set_codes)
        best = None
        for code in codes:
            matcher = set_matcher(s.settings, code, nfeatures=GRID_FEATURES)
            for m in matcher.match(crop, candidates=1):
                if best is None or m.inliers > best[1].inliers:
                    best = (code, m, matcher.ref)
        if best is None or best[1].inliers < PHOTO_FIRM_INLIERS:
            continue
        _, m, ref = best
        cid = ref.card_ids[m.card]
        if cid not in s.base:
            continue
        # o contorno da carta como a imagem oficial casou (a orientação certa: o recorte pode ter saído de ponta-cabeça)
        quad = cv2.perspectiveTransform(m.quad.reshape(-1, 1, 2).astype(np.float32), np.linalg.inv(to_crop)).reshape(4, 2) / scale
        size = tuple(int(v) for v in ref.sizes[m.card])
        H = cv2.getPerspectiveTransform(np.float32(quad * scale), np.float32([[0, 0], [size[0], 0], [size[0], size[1]], [0, size[1]]]))
        card = cv2.warpPerspective(big, H, size)
        jpg = cv2.imencode(".jpg", cv2.cvtColor(card, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 90])[1]
        sharp = float(cv2.Laplacian(cv2.cvtColor(card, cv2.COLOR_RGB2GRAY), cv2.CV_32F).var())
        rec.setdefault("grid", []).append({"card": s.base[cid], "inliers": m.inliers, "quad": (quad / [w, h]).round(4).tolist(),
                                            "crop": jpg, "sharpness": sharp, "langs": {ref.lang(m.card): m.inliers}})


UNSURE_CANDIDATES = 4  # as sugestões de cada item para conferir
MAX_MISSING = 2  # abertura: até quantas cartas faltando o reconhecimento aponta
ART_RATIO = 2.0  # abertura: o contorno da carta 2 vezes o das cartas vizinhas, ou mais...
ART_INSIDE = 0.8  # ...e menos que isso dele dentro do quadro: a imagem casou só a arte (a embalagem, a carta de arte)
ART_NEIGHBORS = 6  # as cartas mais perto no tempo, que dão o tamanho de comparação
UNIT_SQUARE = np.float32([[0, 0], [1, 0], [1, 1], [0, 1]])


def _missing_cards(cards: list[dict], records: list[dict], card_of, pack_size: int, game: str,
                   duration: float) -> list[dict]:
    """Abertura: pela contagem, as cartas que o vídeo não deixou reconhecer (um booster tem `pack_size`). Cada falta
    vira um item para conferir, no maior intervalo entre duas cartas, com as sugestões que o reconhecimento viu de
    leve e não firmaram (no topo em 2 frames ou mais). Num booster só de Lorcana, a estrutura diz a raridade."""
    missing = -len(cards) % pack_size
    if not cards or not missing or missing > MAX_MISSING:
        return []  # sobrando mais que isso, o mais provável é carta a mais (repetida), que o Sanitizar resolve
    known = {c["card_id"] for c in cards}
    seen: dict[str, list[int]] = {}
    for rec in records:
        if rec["matches"]:
            top = rec["matches"][0]
            cid = card_of(top["card"])
            if cid not in known:
                seen.setdefault(cid, []).append(top["inliers"])
    weak = sorted(((max(v), cid) for cid, v in seen.items() if len(v) >= 2), reverse=True)[:UNSURE_CANDIDATES]
    starts = [0.0] + [c["t"] for c in cards] + [duration]
    gaps = sorted(range(len(starts) - 1), key=lambda i: starts[i + 1] - starts[i], reverse=True)[:missing]
    rarity = missing_rarity(cards) if game == "lorcana" and len(cards) == pack_size - 1 else None
    return [{"uid": f"f{k + 1}", "reason": "missing", "t": round((starts[i] + starts[i + 1]) / 2, 2), "crop": None,
             "rarity": rarity, "shown": len(cards), "pack_size": pack_size,
             "candidates": [{"card_id": cid, "inliers": n} for n, cid in weak]}
            for k, i in enumerate(sorted(gaps))]


def _weak_photo_cards(rec: dict, card_of, run_dir: Path) -> list[dict]:
    """Foto: as cartas que casaram de leve (entre PHOTO_MIN_INLIERS e MIN_INLIERS pontos). Numa foto não há outros
    quadros para elas firmarem, então vão para conferir, com o recorte, em vez de entrar ou sumir."""
    weak = [m for m in rec.get("grid", []) if m["inliers"] < MIN_INLIERS]
    out = []
    for k, m in enumerate(photos.reading_order(weak, lambda m: np.array(m["quad"])), 1):
        crop = f"crops/f{k:02d}.jpg"
        (run_dir / crop).write_bytes(m["crop"].tobytes())
        out.append({"uid": f"f{k}", "reason": "weak", "t": 0.0, "crop": crop, "quad": m["quad"],
                    "candidates": [{"card_id": card_of(m["card"]), "inliers": m["inliers"]}]})
    return out


def _weak_video_cards(events: list[dict], known: set[str], card_of, fps: float, run_dir: Path) -> list[dict]:
    """Cadastro em vídeo: as cartas que ficaram paradas à vista (GRID_MIN_RUN frames) sem firmar, cada uma com o
    recorte do melhor frame. A carta que já entrou no cadastro não volta (a parte fraca era a mesma cópia)."""
    out = []
    for ev in sorted(events, key=lambda ev: ev["frames"][0]["i"]):
        cid = card_of(ev["card"])
        if cid in known or any(u["candidates"][0]["card_id"] == cid for u in out):
            continue
        best = _best_frame(ev["frames"])
        crop = f"crops/f{len(out) + 1:02d}.jpg"
        (run_dir / crop).write_bytes(best["crop"].tobytes())
        out.append({"uid": f"f{len(out) + 1}", "reason": "weak", "t": round(ev["frames"][0]["i"] / fps, 2), "crop": crop,
                    "best_t": round(best["i"] / fps, 2), "best_quad": best["matches"][0].get("quad"),  # o bolso no fichário virtual
                    "candidates": [{"card_id": cid, "inliers": max(f["matches"][0]["inliers"] for f in ev["frames"])}]})
    return out


def _hole_items(con, found: list[dict], fps: float, run_dir: Path, prefix: str = "h") -> tuple[list[dict], list[dict]]:
    """O que os buracos da pilha revelaram (`pile.inspect_holes`): as cartas achadas, no formato das outras (com `found_by`:
    "título" ou "reconferência"), e as não identificadas, para a pessoa dizer qual é (as sugestões, a mais provável primeiro)."""
    cards: list[dict] = []
    unsure: list[dict] = []
    for h in found:
        t = round(h["start"] / fps, 2)
        row = db.card(con, h["card_id"]) if "card_id" in h else None
        if row is not None:
            uid = f"{prefix}{len(cards) + 1}"
            (run_dir / f"crops/{uid}.jpg").write_bytes(h["crop"].tobytes())
            cards.append({"uid": uid, "slot": 0, "pack": None, "card_id": row["id"], "lang": None, "set": row["set_code"],
                          "number": row["number"], "name": row["name"], "name_pt": row["name_pt"], "version": row["version"],
                          "rarity": row["rarity"], "ink": row["ink"], "foil": False, "foil_reason": None, "t": t,
                          "t_end": max(t, round(h["end"] / fps, 2)),
                          "inliers": h.get("points"), "frames": h["end"] - h["start"] + 1, "quad": h["quad"],
                          # o quadro do recorte e o lugar: o recorte é refeito na resolução do vídeo (`_hd_crops`), como os outros
                          "best_t": round(h["best"] / fps, 2) if "best" in h else None, "best_quad": h["quad"],
                          "crop": f"crops/{uid}.jpg", "alternatives": [], "found_by": h["by"]})
        elif h.get("suggestions"):
            uid = f"u{len(unsure) + 1}"
            (run_dir / f"crops/{uid}.jpg").write_bytes(h["crop"].tobytes())
            unsure.append({"uid": uid, "reason": "unknown", "t": t, "t_end": max(t, round(h["end"] / fps, 2)),
                           "best_t": round(h["best"] / fps, 2) if "best" in h else None, "crop": f"crops/{uid}.jpg", "quad": h["quad"],
                           "candidates": h["suggestions"]})
    return cards, unsure


HD_MAX_WIDTH = 1000  # o recorte em alta resolução: até essa largura (a carta num vídeo 4K tem uns 1000 px)
HD_MIN_GAIN = 1.2  # só refaz quando a carta no vídeo é pelo menos tantas vezes mais larga que o recorte da análise
HD_THREADS = 4  # quantas cartas o recorte em alta resolução lê de cada vez
RECOVER_WORKERS = 6  # pilha: os processos da reconferência dos quadros sem carta (cada set com as árvores da mesma semente; no limite da memória)
REFINE_PAD = 0.25  # o contorno conferido: a carta é procurada com essa folga (em tamanhos de carta) em volta do contorno
REFINE_FEATURES = 3000
REFINE_MIN = 25  # pontos casados com a imagem oficial para o contorno conferido valer
# ...espalhados por essa fração da carta, ou mais (o fecho deles): a impressão de outra arte casa só a moldura e o texto (a Island
# da #105, uma promo da Judge Academy conferida com a de Dominaria United: 19%, e o recorte piorava); a mesma arte, 23 a 95%
REFINE_SPREAD = 0.22
REFINE_MAX_MOVE = 0.35  # e ele anda no máximo isso (em alturas de carta): mais que isso, a conferência casou outra coisa
REFINE_MAX_GROW = 2.0  # e fica com até tantas vezes a área do de antes (a Swiftfoot Boots da #88: o contorno da análise cobria
# só o meio da carta, e o conferido, certo, tinha 1,69 vez a área dele)
REFINE_MIN_MOVE = 0.01  # abaixo disso, fica o contorno de antes (o recorte não muda à toa)


def _refine_quad(frame: np.ndarray, quad: np.ndarray, ref: np.ndarray) -> np.ndarray | None:
    """O contorno da carta conferido com a imagem oficial no próprio quadro (em pixels do quadro): a vizinhança do contorno é
    endireitada com folga, a imagem oficial (RGB, no tamanho do recorte) é casada nela (SIFT e homografia) e os cantos dela voltam
    ao quadro. O contorno do quadro escolhido pode sair torto (a carta passando rápido, o dedo na frente), e o da carta achada num
    buraco da pilha é o lugar da pilha, não a carta (a Fabled Passage da #88 saía com metade dela fora do recorte). A imagem tem
    de ser a da impressão certa: a mesma arte em outra moldura casa só a arte, e os cantos saem extrapolados (a Temur Ascendancy
    da #105, conferida com a de moldura antiga do Time Spiral Remastered antes de o rodapé achar a do Tarkir Dragonstorm
    Commander, ficou 7% deslocada). None: casou pouco, os pontos ficam numa parte só da carta (outra arte) ou o contorno
    conferido não parece uma carta (fica o de antes)."""
    rh, rw = ref.shape[:2]
    px, py = rw * REFINE_PAD, rh * REFINE_PAD
    rect = np.float32([[px, py], [px + rw, py], [px + rw, py + rh], [px, py + rh]])
    to_view = cv2.getPerspectiveTransform(np.float32(quad), rect)
    view = cv2.warpPerspective(frame, to_view, (round(rw + 2 * px), round(rh + 2 * py)), flags=cv2.INTER_AREA)
    sift = cv2.SIFT_create(REFINE_FEATURES)
    kr, dr = sift.detectAndCompute(cv2.cvtColor(ref, cv2.COLOR_RGB2GRAY), None)
    kv, dv = sift.detectAndCompute(cv2.cvtColor(view, cv2.COLOR_RGB2GRAY), None)
    if dr is None or dv is None or len(kr) < 2 or len(kv) < 2:
        return None
    good = [m for m, n in (p for p in cv2.BFMatcher().knnMatch(dr, dv, k=2) if len(p) == 2) if m.distance < 0.75 * n.distance]
    if len(good) < REFINE_MIN:
        return None
    cv2.setRNGSeed(0)  # o RANSAC sorteia: a mesma carta dá o mesmo contorno a cada vez
    H, mask = cv2.findHomography(np.float32([kr[m.queryIdx].pt for m in good]), np.float32([kv[m.trainIdx].pt for m in good]),
                                 cv2.RANSAC, 0.01 * rh)
    if H is None or int(mask.sum()) < REFINE_MIN:
        return None
    inliers = np.float32([kr[m.queryIdx].pt for m, ok in zip(good, mask.ravel()) if ok])
    if cv2.contourArea(cv2.convexHull(inliers)) < REFINE_SPREAD * rw * rh:
        return None
    corners = cv2.perspectiveTransform(np.float32([[0, 0], [rw, 0], [rw, rh], [0, rh]])[None], H)[0]
    if not cv2.isContourConvex(corners) or not 0.6 <= cv2.contourArea(corners) / (rw * rh) <= REFINE_MAX_GROW:
        return None
    if np.linalg.norm(corners - rect, axis=1).mean() / rh > REFINE_MAX_MOVE:
        return None
    return cv2.perspectiveTransform(corners[None], np.linalg.inv(to_view))[0]


def _hd_crops(info: VideoInfo, cards: list[dict], run_dir: Path, progress: Progress,
              ref_of: Callable[[dict], np.ndarray | None] | None = None, views: dict | None = None,
              label: str = "Recortando as cartas na resolução do vídeo") -> int:
    """O recorte de cada carta refeito no quadro do vídeo na resolução original, no tamanho que a carta tem nele (até
    `HD_MAX_WIDTH`): a análise lê o vídeo reduzido (o 4K a 1620 px) e corta no tamanho da imagem oficial (488 px de largura em
    Magic), e o exemplar ficava com uma foto pior que o vídeo. Vem depois da reconferência (que compara o recorte com o
    índice, no tamanho de sempre) e antes do rodapé (que lê melhor com mais pixels). As cartas são lidas `HD_THREADS` de cada vez
    (cada uma é um ffmpeg que vai ao quadro dela; uma de cada vez, era um terço do tempo do álbum da #16).

    A foto do exemplar (`_view_stage`) passa `views` (uid → o quadro e o contorno da carta parada, `_view_frame`) e `ref_of` (a
    imagem oficial da impressão achada, RGB): o contorno é conferido no quadro (`_refine_quad`), e a carta é recortada de novo
    no tamanho do recorte que ela já tem, quando o contorno mudou ou o quadro mudou. O quadro só muda com o contorno conferido
    nele: a Swiftfoot Boots da #88 trocou o recorte certo pelo do quadro parado, em que o contorno da análise cobria só o meio
    da carta e a conferência não valeu. Devolve quantos refez."""
    native = min(info.width, info.height)
    views = views or {}

    def at(c: dict) -> tuple[float | None, list | None]:
        return views.get(c.get("uid")) or (c.get("best_t"), c.get("best_quad"))

    todo = sorted((c for c in cards if c.get("crop") and at(c)[0] is not None and at(c)[1] is not None), key=lambda c: at(c)[0])

    def recut(c: dict) -> bool:
        t, quad = at(c)
        if ref_of is not None and not c["t"] <= t <= c["t_end"]:  # a foto: o título lido ao longo da carta tirou o quadro do trecho dela
            return False
        path = run_dir / c["crop"]
        old = cv2.imread(str(path))
        if old is None:
            return False
        try:
            frame = read_frame_at(info, t, native)
        except StopIteration:
            return False
        h, w = frame.shape[:2]
        q = np.float32(quad) * np.float32([w, h])
        changed = t != c.get("best_t")
        ref = ref_of(c) if ref_of is not None else None
        better = None
        if ref is not None:
            better = _refine_quad(frame, q, cv2.resize(ref, (old.shape[1], old.shape[0]), interpolation=cv2.INTER_AREA))
        if changed and better is None:  # outro quadro só com o contorno conferido nele: o da análise pode ser pior que o do recorte
            return False
        height = (np.linalg.norm(q[3] - q[0]) + np.linalg.norm(q[2] - q[1])) / 2
        if better is not None and np.linalg.norm(better - q, axis=1).mean() / height >= REFINE_MIN_MOVE:
            q, changed = better, True
        width = (np.linalg.norm(q[1] - q[0]) + np.linalg.norm(q[2] - q[3])) / 2
        out_w = int(min(HD_MAX_WIDTH, width))
        if out_w < HD_MIN_GAIN * old.shape[1]:
            if not changed:
                return False
            out_w = old.shape[1]  # o vídeo não tem mais pixels que o recorte de agora, mas o quadro ou o contorno mudou
        out_h = round(out_w * old.shape[0] / old.shape[1])
        rect = np.float32([[0, 0], [out_w, 0], [out_w, out_h], [0, out_h]])
        crop = cv2.warpPerspective(frame, cv2.getPerspectiveTransform(q, rect), (out_w, out_h), flags=cv2.INTER_AREA)
        cv2.imwrite(str(path), cv2.cvtColor(crop, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92])
        return True

    done = 0
    with ThreadPoolExecutor(HD_THREADS) as pool:
        for k, made in enumerate(pool.map(recut, todo)):
            progress(k / len(todo), f"{label} ({k + 1}/{len(todo)})")
            done += made
    return done


def _rank_in_set(settings: Settings, set_code: str, crops: list[np.ndarray]) -> list[list[tuple[str, str, int]]]:
    """Para cada recorte (uma carta já endireitada, em cinza), as cartas do set que mais casam com ele no índice
    COMPLETO do set (todos os pontos de cada carta): [(card_id, idioma, pontos)], a mais visível primeiro."""
    matcher = set_matcher(settings, set_code, nfeatures=GRID_FEATURES)  # as árvores do FLANN saem iguais a cada vez
    ref = matcher.ref
    return [[(ref.card_ids[m.card], ref.lang(m.card), m.inliers) for m in matcher.match(gray, candidates=4)] for gray in crops]


def _recheck(settings: Settings, con, cards: list[dict], run_dir: Path, progress: Progress) -> int:
    """Confere de novo as cartas que firmaram com poucos pontos. No vídeo, o índice é leve (poucos pontos por carta), e uma
    foil com brilho forte perde a arte: o que sobra é a moldura, igual em várias cartas do set (uma Bofur foil saiu como
    "My Precious", 21 pontos). Com o recorte da carta contra o índice completo do set, a certa aparece com folga (22 contra 8)
    e as outras cartas (50 de 51 na #88) continuam as mesmas. Troca só quando a outra carta tem bem mais pontos que a
    escolhida; a escolhida passa a ser alternativa. Devolve quantas trocou."""
    weak = [c for c in cards if c["inliers"] < RECHECK_BELOW and c.get("crop") and (run_dir / c["crop"]).exists()]
    if not weak:
        return 0
    swapped = 0
    sets = sorted({c["set"] for c in weak})
    for k, code in enumerate(sets):
        progress(k / len(sets), f"Conferindo as cartas com pouca certeza ({code})")
        group = [c for c in weak if c["set"] == code]
        crops = [cv2.imread(str(run_dir / c["crop"]), cv2.IMREAD_GRAYSCALE) for c in group]
        for c, ranked in zip(group, _rank_in_set(settings, code, crops)):
            if not ranked:
                continue
            own = max((n for cid, _, n in ranked if cid == c["card_id"]), default=0)
            cid, lang, n = ranked[0]
            if cid == c["card_id"] or n < RECHECK_MIN or n < RECHECK_RATIO * own or n - own < RECHECK_MARGIN:
                continue
            row = db.card(con, cid)
            if row is None:
                continue
            old = c["card_id"]
            c.update(card_id=row["id"], number=row["number"], name=row["name"], name_pt=row["name_pt"], version=row["version"],
                     rarity=row["rarity"], ink=row["ink"], lang=lang if lang != "en" else None, inliers=n,
                     rechecked={"from": old, "inliers": own})
            c["alternatives"] = [{"card_id": old, "inliers": own}] + [a for a in c["alternatives"] if a["card_id"] not in (old, cid)][:2]
            swapped += 1
    return swapped


def _track_events(con, records: list[dict], fps: float, ref, weak_events: list) -> list[dict]:
    """Os rastros das cartas de um cadastro em vídeo (`track.segment`): a identidade é a arte (o grupo do índice) e a posição
    na mesa; a mesma carta em outra impressão, no mesmo lugar, é o mesmo rastro."""
    names: dict[int, tuple[str, str]] = {}

    def ident(entry: int) -> tuple[str, str]:
        if entry not in names:
            row = db.card(con, ref.card_ids[entry])
            names[entry] = ((row["name"] or "").casefold(), (row["version"] or "").casefold()) if row else (str(entry), "")
        return names[entry]

    return track.segment(records, fps, lambda entry: int(ref.groups[entry]), MIN_INLIERS, GRID_MIN_RUN, weak_events,
                         lambda a, b: ident(a) == ident(b))


def recording_mode(chosen: str | None, piled: bool, tracking: bool) -> str:
    """O jeito de ler o cadastro em vídeo que valeu: o que a pessoa escolheu ou, no automático, o que o scan decidiu (pilha se as
    cartas ficaram no mesmo lugar; senão o rastreio pela mesa, ou, sem ele, a segmentação de página do fichário)."""
    return chosen or ("pilha" if piled else "mesa" if tracking else "fichario")


def _lang_of(frames: list[dict], lang_of_entry) -> str:
    """O idioma da carta: o das imagens que mais casaram com os frames dela (no fichário, as duas imagens da mesma
    carta no mesmo lugar contam)."""
    votes: dict[str, int] = {}
    for rec in frames:
        top = rec["matches"][0]
        for lang, inliers in top.get("langs", {lang_of_entry(top["card"]): top["inliers"]}).items():
            votes[lang] = votes.get(lang, 0) + inliers
    return max(votes, key=votes.get)


def _load_media(video: Path, kind: str):
    """O que se analisa: uma foto de cadastro (um quadro só: `still`) ou o vídeo (`probe`)."""
    if kind == "cadastro" and photos.is_photo(video):
        still, taken = photos.load(video, GRID_SHORT_SIDE)
        return still, VideoInfo(video, still.shape[1], still.shape[0], 0.0, 1.0, None, taken, False)
    return None, probe(video)


def _detect(settings: Settings, still, info: VideoInfo, kind: str, game: str, progress: Progress, hint: list[str] | None) -> dict:
    """A detecção dos sets: com a lista escolhida pela pessoa, é ela; senão o reconhecimento acha os sets pelo vídeo (ou pela foto)
    e guarda os sets que apareceram de leve e as cartas que viu (que ficam com todos os pontos no índice do scan)."""
    weak: list[dict] = []
    seen: set[str] = set()
    if hint:
        if still is not None and plan_workers(settings, list(hint))[0] is not None:
            # muitos sets escolhidos: o scan vai usar o índice leve, e as cartas da foto precisam dos pontos todos
            try:
                photo_sets(settings, still, progress, game, seen, codes=list(hint))
            except RuntimeError:
                pass  # nada firme em nenhum set: o scan diz isso com as palavras dele
        return {"auto": False, "sets": list(hint), "weak_sets": [], "seen_cards": sorted(seen)}
    codes = (photo_sets(settings, still, progress, game, seen) if still is not None
             else detect_sets(settings, info, progress, game, every=kind == "cadastro", weak=weak, seen_cards=seen))
    ann.release()  # a detecção dos sets acabou: o índice HNSW sai da memória antes do que vem
    return {"auto": True, "sets": codes, "weak_sets": weak, "seen_cards": sorted(seen)}


def find_sets(settings: Settings, video: Path, progress: Progress, kind: str = "abertura", game: str = "lorcana",
              hint: list[str] | None = None) -> dict:
    """O passo "Detectar coleções": acha os sets do vídeo ou da foto, antes de identificar as cartas. Devolve
    {auto, sets, weak_sets, seen_cards}; o passo seguinte (o scan) usa isso em vez de detectar de novo."""
    still, info = _load_media(video, kind)
    return _detect(settings, still, info, kind, game, progress, hint)


@dataclass
class Scan:
    """Um reconhecimento em andamento: as entradas e o que cada etapa da receita (`RECIPE`) deixa para as seguintes."""

    settings: Settings
    video: Path
    run_dir: Path
    progress: Progress
    kind: str
    game: str
    mode: str | None
    hint: list[str] | None = None
    extra_sets: list[str] | None = None
    skip_sets: list[str] | None = None
    detected: dict | None = None
    still: np.ndarray | None = None  # a foto (um quadro só), ou None no vídeo
    info: VideoInfo | None = None
    pack_size: int = 0
    set_codes: list[str] = field(default_factory=list)
    weak_sets: list[dict] = field(default_factory=list)
    full: frozenset | None = None  # as cartas que a detecção dos sets já viu: ficam com todos os pontos no índice
    per_card: int | None = None
    workers: int = 1
    ref: object = None  # o índice (só os nomes das entradas: os descritores ficam onde casam)
    gray_twins: dict = field(default_factory=dict)  # entrada de um grupo de arte com vários nomes → {nome: entradas} do grupo (`_by_color`)
    split_ref: object = None  # o índice cujos grupos de arte já separam os nomes (`_split_names`)
    base: dict = field(default_factory=dict)  # carta → a 1ª entrada dela no índice (as outras são os outros idiomas)
    fps: float = 10.0
    grid: bool = False  # cadastro: várias cartas por quadro (a página, a mesa, a pilha)
    tracking: bool = False  # o rastreio pela mesa (`track.py`)
    pans: dict = field(default_factory=dict)  # o quanto a imagem andou a cada quadro (com o rastreio)
    records: list[dict] = field(default_factory=list)
    con: object = None
    events: list[dict] = field(default_factory=list)  # as cópias, cada uma com os quadros dela
    weak_events: list[dict] = field(default_factory=list)
    piled: bool = False
    pile_quad: object = None  # o lugar da pilha (`_pile_place`); None: o vídeo não é uma pilha
    pile_cuts: set = field(default_factory=set)  # os quadros em que começa outra cópia igual (`_pile_trace`)
    pile_peaks: list = field(default_factory=list)  # os instantes (s) em que a carta inteira se mexeu na pilha (`_pile_motion`)
    pile_beat: float | None = None  # o compasso (s) das trocas, quando o vídeo tem (`pile.rhythm`): cada pico no compasso é uma carta
    holes_found: list[dict] = field(default_factory=list)  # o que os buracos da pilha revelaram (`pile.inspect_holes`)
    hole_unsure: list[dict] = field(default_factory=list)
    pockets_found: list[dict] = field(default_factory=list)  # o que os bolsos vazios do álbum revelaram (`album.inspect`)
    pocket_unsure: list[dict] = field(default_factory=list)
    cards: list[dict] = field(default_factory=list)
    extra_crops: dict = field(default_factory=dict)  # uid → recortes de outros quadros da carta (o rodapé lê quando o melhor não diz nada)
    views: dict = field(default_factory=dict)  # uid → (o tempo, o contorno) do quadro da foto do exemplar (`_view_frame`)
    unsure: list[dict] = field(default_factory=list)
    result: dict = field(default_factory=dict)

    def key(self, entry: int) -> int:
        """A 1ª entrada da carta de uma entrada do índice (a mesma carta em outro idioma é a mesma cópia)."""
        return self.base[self.ref.card_ids[entry]]

    def card_of(self, entry: int) -> str:
        return self.ref.card_ids[self.key(entry)]


def _prepare(s: Scan) -> None:
    """Os sets (os da detecção, menos os desligados e mais os incluídos pela pessoa) e o plano: quantos pontos por carta e
    quantos processos cabem."""
    s.still, s.info = _load_media(s.video, s.kind)
    (s.run_dir / "crops").mkdir(parents=True, exist_ok=True)
    for old in (s.run_dir / "crops").glob("*.jpg"):  # de uma execução anterior
        old.unlink()
    s.pack_size = games.pack_size(s.settings, games.get(s.game))
    # os sets: os do passo "Detectar coleções" (`detected`), ou, sem ele, a detecção feita aqui mesmo
    detected = s.detected or _detect(s.settings, s.still, s.info, s.kind, s.game, s.progress, s.hint)
    s.set_codes = list(detected["sets"])
    s.weak_sets = detected["weak_sets"]  # sets vistos de leve que não firmaram: para conferir na página
    seen_cards = set(detected["seen_cards"])
    if s.skip_sets and detected["auto"]:  # os achados sozinhos que a pessoa desligou (só vale sem lista escolhida)
        s.set_codes = [c for c in s.set_codes if c not in s.skip_sets] or s.set_codes
    if s.extra_sets:  # sets que a pessoa incluiu além dos achados sozinhos (os que não têm índice ficam de fora)
        have = set(indexed_sets(s.settings, s.game))
        s.set_codes = [*s.set_codes, *(c for c in dict.fromkeys(s.extra_sets) if c not in s.set_codes and c in have)]
    s.full = frozenset(seen_cards) or None
    ann.release()  # (de novo, por garantia) o índice HNSW sai da memória antes de o scan contar com ela
    s.per_card, s.workers = plan_workers(s.settings, s.set_codes, shared=s.settings.shared_scan_index and s.still is None, full=s.full)
    s.ref = load_index(s.settings, s.set_codes, per_card=1)  # aqui só os nomes das entradas: os descritores ficam nos processos
    s.base = {}
    for i, cid in enumerate(s.ref.card_ids):
        s.base.setdefault(cid, i)  # a primeira entrada de cada carta representa as outras (os outros idiomas)
    s.fps = s.settings.analysis_fps
    s.grid = s.kind == "cadastro"
    s.tracking = s.grid and s.mode != "fichario" and (s.settings.track_cards or s.mode == "mesa")


def _copies(s: Scan) -> int:
    """Quantas cópias da mesma carta um quadro pode mostrar: no fichário, a página inteira pode ser da mesma carta."""
    return GRID_CARDS if s.mode == "fichario" else 1


def _frames(s: Scan) -> None:
    """Cada quadro casado com o índice: a foto num quadro só; o vídeo com um índice só no processo principal
    (`shared_scan_index`, os processos só fazem o SIFT) ou com um índice por processo."""
    settings, info, fps, progress = s.settings, s.info, s.fps, s.progress
    expected = int(info.duration * fps) + 1
    if s.still is not None:  # um quadro só: no próprio processo, sem o pool
        progress(0.8, "Lendo as cartas da foto")
        _init_worker(str(settings.root), s.set_codes, s.per_card, grid=True, cards=PHOTO_CANDIDATES, full=s.full, photo=True,
                     repeats=PHOTO_REPEATS)
        s.records = [_analyze((0, s.still))]
        return
    # spawn, não fork: o processo principal já usou o pool de threads do OpenCV (detecção de set),
    # e um fork nesse estado deixa os workers travados num mutex herdado
    spawn = multiprocessing.get_context("spawn")
    if settings.shared_scan_index:
        # O FLANN monta árvores aleatórias com o gerador de números do OpenCV. Um processo de trabalho novo parte sempre do mesmo
        # estado (por isso o scan antigo é repetível); este processo já gastou o gerador montando outros índices (a detecção dos
        # sets), e as árvores saíam diferentes: ~1/3 dos frames com pontos diferentes e cartas limítrofes trocadas. Restaurar o
        # estado inicial dá o mesmo resultado do jeito antigo (medido: 0 de 40 frames diferentes).
        wait_for_memory(shared_index_bytes(settings, s.set_codes, s.per_card, s.full), progress)
        cv2.setRNGSeed(0)
        threads = cv2.getNumThreads()
        cv2.setNumThreads(1)  # a concorrência é das nossas threads de busca, não de dentro do OpenCV
        try:
            matcher = Matcher(load_index(settings, s.set_codes, s.per_card, full=s.full), nfeatures=GRID_FEATURES if s.grid else FRAME_FEATURES,
                              pool=True)  # os quadros com o índice leve: as imagens da mesma carta somam (`Matcher`)
            frames = read_frames(info, GRID_SHORT_SIDE if s.grid else ANALYSIS_SHORT_SIDE, fps=fps)
            s.records = shared_records(
                track.with_pans(frames, s.pans) if s.tracking else frames, matcher, s.grid, settings.workers,
                lambda n: progress(n / expected, f"Analisando frames ({n}/{expected})"), repeats=_copies(s))
        finally:
            cv2.setNumThreads(threads)
        del matcher
        return
    records: list[dict] = []
    pending: deque = deque()
    with ProcessPoolExecutor(s.workers, spawn, _init_worker, (str(settings.root), s.set_codes, s.per_card, s.grid, GRID_CARDS, s.full, False,
                                                       _copies(s))) as ex:
        frames = read_frames(info, GRID_SHORT_SIDE if s.grid else ANALYSIS_SHORT_SIDE, fps=fps)
        for job in enumerate(track.with_pans(frames, s.pans) if s.tracking else frames):
            pending.append(ex.submit(_analyze, job))
            while len(pending) >= s.workers * 3 or (pending and pending[0].done()):  # limita frames em memória
                records.append(pending.popleft().result())
                progress(len(records) / expected, f"Analisando frames ({len(records)}/{expected})")
        while pending:
            records.append(pending.popleft().result())
            progress(len(records) / expected, f"Analisando frames ({len(records)}/{expected})")
    s.records = records


COLOR_REGION = (0.12, 0.25, 0.88, 0.80)  # onde a cor da carta é medida (x0, y0, x1, y1): o fundo da Energia básica, sem a moldura


def _color(rgb: np.ndarray) -> np.ndarray:
    """A cor de uma carta endireitada (RGB): a mediana do a* e do b* do Lab na `COLOR_REGION`. Sem o L*, que muda com a luz."""
    h, w = rgb.shape[:2]
    x0, y0, x1, y1 = COLOR_REGION
    region = np.ascontiguousarray(rgb[int(h * y0):int(h * y1), int(w * x0):int(w * x1)], np.uint8)
    return np.median(cv2.cvtColor(region, cv2.COLOR_RGB2LAB).reshape(-1, 3)[:, 1:].astype(np.float32), axis=0)


def _split_names(s: Scan) -> None:
    """Os grupos de arte com mais de um nome (as Energias básicas do Pokémon: o mesmo redemoinho em cinza) passam a separar os
    nomes, e cada entrada deles guarda os nomes do grupo de origem (`gray_twins`), entre os quais a cor escolhe. Fica preso ao
    índice carregado (`split_ref`): o índice recarregado com as cartas de outros sets volta com os grupos misturados, e a
    Elétrica entre duas Psíquicas da #125 voltava a ser a mesma carta."""
    ref = s.ref
    s.split_ref, s.gray_twins = ref, {}
    name_of: dict[str, str] = {}
    for cid in dict.fromkeys(ref.card_ids):
        row = db.card(s.con, cid)
        name_of[cid] = row["name"] if row else cid
    by_group: dict[int, dict[str, list[int]]] = {}
    for e, cid in enumerate(ref.card_ids):
        by_group.setdefault(int(ref.groups[e]), {}).setdefault(name_of[cid], []).append(e)
    split: dict[str, int] = {}  # nos grupos misturados, o nome é a arte: a Elétrica dourada do 151 e a comum estavam em grupos diferentes
    groups = ref.groups.copy()
    for names in by_group.values():
        if len(names) < 2:
            continue
        for name, entries in names.items():
            for e in entries:
                s.gray_twins[e] = names
                groups[e] = split.setdefault(name, e)
    ref.groups = groups


def _by_color(s: Scan) -> None:
    """As cartas de nomes diferentes com a mesma arte em cinza (as Energias básicas: o mesmo redemoinho, só a cor e o símbolo
    mudam) caem no mesmo grupo de arte, e o índice casa cada quadro ora com uma, ora com outra (a Psíquica da #125 saía
    Luta, Metal ou Elétrica, com ~10 pontos cada). Em cada quadro, a carta desses grupos passa a ser a do nome cuja imagem
    oficial tem a cor mais parecida com a do recorte (`_color`); e o grupo de arte separa os nomes (`_split_names`): a
    Psíquica, a Elétrica e a Psíquica seguidas da #125 eram uma cópia só. O casamento dos quadros continua com os grupos
    de antes (o teste de razão do `Matcher` não descarta o ponto que casa com duas impressões do mesmo grupo). Roda de novo
    depois de cada etapa que acrescenta quadros ou recarrega o índice: a carta que já tem a cor do recorte fica."""
    if s.ref is None:
        return
    if s.split_ref is not s.ref:
        _split_names(s)
    if not s.gray_twins:
        return
    ref = s.ref
    official: dict[str, np.ndarray | None] = {}
    name_of: dict[int, str] = {}

    def name(e: int) -> str:
        if e not in name_of:
            name_of[e] = next(n for n, entries in s.gray_twins[e].items() if e in entries)
        return name_of[e]

    def official_color(e: int) -> np.ndarray | None:
        cid = ref.card_ids[e]
        if cid not in official:
            row = db.card(s.con, cid)
            path = image_path(s.settings, row["set_code"], cid) if row else None
            official[cid] = _color(load_rgb(path)) if path is not None and path.exists() else None
        return official[cid]

    def relabel(m: dict, crop_jpg) -> None:
        twins = s.gray_twins.get(m["card"])
        if twins is None or crop_jpg is None:
            return
        crop = cv2.imdecode(np.frombuffer(crop_jpg, np.uint8) if isinstance(crop_jpg, bytes) else crop_jpg, cv2.IMREAD_COLOR)
        if crop is None:
            return
        seen = _color(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB))
        best: tuple[float, str] | None = None
        for other in sorted(twins):
            dist = [float(np.linalg.norm(seen - c)) for e in twins[other] if (c := official_color(e)) is not None]
            if dist and (best is None or min(dist) < best[0]):
                best = (min(dist), other)
        if best is None or best[1] == name(m["card"]):
            return
        mine = ref.card_sets[m["card"]]
        m["card"] = min(twins[best[1]], key=lambda e: (ref.card_sets[e] != mine, e))  # a do mesmo set, se houver

    for rec in s.records:
        for m in rec.get("grid", []):
            relabel(m, m.get("crop"))
        if rec.get("crop") is not None and rec.get("matches"):
            relabel(rec["matches"][0], rec["crop"])
        for m in rec.get("matches", []):  # o topo do quadro segue a carta do lugar dele na grade
            same = next((g for g in rec.get("grid", []) if g["quad"] == m["quad"]), None)
            if same is not None:
                m["card"] = same["card"]


def _events(s: Scan) -> None:
    """As cópias, pelo jeito de gravar: o rastro pela posição na mesa (a câmera passeando, `track.py`), a foto, a página do
    fichário ou a sequência do booster."""
    s.con = db.connect(s.settings.db_path)
    _by_color(s)
    if s.pans:
        for rec in s.records:
            rec["pan"] = s.pans.get(rec["i"], (0.0, 0.0))
        s.events = _track_events(s.con, s.records, s.fps, s.ref, s.weak_events)
    elif s.still is not None:
        s.events = _photo_events(s.records[0], s.key)
    elif s.grid:
        names: dict[int, str] = {}
        name = lambda card: names.setdefault(card, db.display_name(db.card(s.con, s.ref.card_ids[card])))  # noqa: E731
        s.events = _segment_grid(s.records, s.fps, s.key, s.weak_events, glimpses=s.mode == "fichario",
                                 art=lambda card: int(s.ref.groups[card]), name=name)
    else:
        s.events = _segment(s.records, s.fps, s.key)


def _is_pile(s: Scan) -> bool:
    return s.grid and s.still is None and (s.mode == "pilha" or (s.mode is None and s.settings.pile_mode))


def _piling(s: Scan) -> bool:
    """A pilha achou o lugar das cartas: as outras etapas da pilha valem."""
    return s.pile_quad is not None


def _art(s: Scan) -> Callable[[int], int]:
    """A arte de uma entrada do índice: as reimpressões com a mesma imagem são o mesmo grupo."""
    return lambda entry: int(s.ref.groups[entry])


def _card_and_set(s: Scan) -> Callable[[int], tuple[str, str | None]]:
    """Uma entrada do índice → (a carta, o set dela)."""
    set_of = lambda entry: (db.card(s.con, s.ref.card_ids[entry]) or {"set_code": None})["set_code"]  # noqa: E731
    return lambda entry: (s.ref.card_ids[entry], set_of(entry))


def _pile_place(s: Scan) -> None:
    """O lugar da pilha (`pile.detect`): as cartas viradas sempre no mesmo lugar. No automático, a câmera passeando (cartas
    espalhadas na mesa) não é pilha, e as cópias ficam como estavam; com o modo escolhido ("pilha"), o lugar vale mesmo que a
    câmera tenha andado ou que as cartas não fiquem juntas."""
    if s.mode == "pilha":
        s.pile_quad = pile.detect(s.events, force=True)
    else:
        s.pile_quad = pile.detect(s.events) if track.travel(s.records) < pile.MAX_PAN else None


def _pile_recover(s: Scan) -> None:
    """Os quadros em que nenhuma carta firmou, conferidos de novo com o índice completo dos sets (`pile.recover`)."""
    labelled = set(pile.labels(s.records, s.pile_quad, _art(s), MIN_INLIERS))
    pile.recover(s.settings, s.info, s.records, s.pile_quad, labelled, s.set_codes, s.base.get, s.fps, GRID_SHORT_SIDE, GRID_FEATURES,
                 s.progress, workers=min(RECOVER_WORKERS, s.settings.workers))
    _by_color(s)


HNSW_SETS = 3  # as cartas de outros sets, com o índice HNSW: cada quadro procurado nos sets que mais votaram nele...
HNSW_VOTES = 5  # ...com pelo menos tantos votos (pontos do recorte que casam com a arte de uma carta do set; `ann.votes`)...
HNSW_NAMES = 2  # ...e nos sets com impressões dos nomes mais votados, contando todos os sets (a etapa acha a carta em outro set
HNSW_NAME_VOTES = 3  # pelo texto e pela moldura: o Command Tower da #112 pelo 1º nome; o Sol Ring da #106, coberto, só pelo 2º)


def _hnsw_lists(s: Scan, others: list[str]) -> Callable[[list[np.ndarray]], list[list[str]] | None]:
    """Os sets de cada recorte para as cartas de outros sets (`pile.discover_sets`): os mais votados no índice HNSW de todos os
    sets e os das impressões do nome mais votado. Sem o índice HNSW em dia, None: cada recorte em todos os sets, como sempre.
    Medido em 6 pilhas (23/10), nas 19 cartas da lista que só aquela etapa achou: com os 3 sets mais votados, 17 (1 a 21 sets por
    pipeline); com o nome mais votado, 18 (39 a 129 sets); com os 2 nomes mais votados, as 19 (83 a 159 sets, em vez de ~300). O
    Sol Ring da #106, com outra carta por cima, só entra pelo 2º nome."""

    def choose(gray: list[np.ndarray]) -> list[list[str]] | None:
        import threading

        engine = ann.open_engine(s.settings, s.game, indexed_sets(s.settings, s.game))
        if engine is None:
            return None
        local = threading.local()

        def one(crop: np.ndarray) -> tuple[dict[str, int], dict[str, int]]:
            if getattr(local, "sift", None) is None:
                local.sift = cv2.SIFT_create(nfeatures=GRID_FEATURES)
            feats = detect(local.sift, crop)
            return ann.votes(engine, root_sift(feats.desc)) if feats is not None else ({}, {})

        try:
            with ThreadPoolExecutor(s.settings.workers) as ex:
                votes = list(ex.map(one, gray))
        finally:
            ann.release()  # a busca nos sets carrega o índice completo de cada um: sem o HNSW junto
        allowed = set(others)
        names: dict[str, str] = {}
        printings: dict[str, list[str]] = {}

        def name_of(cid: str) -> str:
            if cid not in names:
                row = db.card(s.con, cid)
                names[cid] = row["name"] if row else cid
            return names[cid]

        def sets_of(name: str) -> list[str]:
            if name not in printings:
                printings[name] = [r[0] for r in s.con.execute(
                    "SELECT DISTINCT set_code FROM cards WHERE game = ? AND name = ? ORDER BY set_code", (s.game, name))]
            return printings[name]

        lists = []
        for by_set, by_card in votes:
            chosen = [c for c, n in sorted(by_set.items(), key=lambda cn: (-cn[1], cn[0])) if c in allowed and n >= HNSW_VOTES][:HNSW_SETS]
            by_name: dict[str, int] = {}
            for cid, n in by_card.items():
                by_name[name_of(cid)] = by_name.get(name_of(cid), 0) + n
            for name, n in sorted(by_name.items(), key=lambda nn: (-nn[1], nn[0]))[:HNSW_NAMES]:
                if n >= HNSW_NAME_VOTES:
                    chosen += [c for c in sets_of(name) if c in allowed and c not in chosen]
            lists.append(chosen)
        return lists

    return choose


def _pile_discover(s: Scan) -> None:
    """Os quadros que continuam sem carta, procurados nos sets que o scan não estava olhando (`pile.discover_sets`): os sets em que
    algo casa com folga entram no scan, no fim (as entradas que os quadros já guardam continuam valendo). Com `pile_more_sets_hnsw`,
    cada quadro só nos sets que o índice HNSW aponta para ele (`_hnsw_lists`)."""
    labelled = set(pile.labels(s.records, s.pile_quad, _art(s), MIN_INLIERS))
    others = [c for c in indexed_sets(s.settings, s.game) if c not in s.set_codes]
    card_set = lambda cid: (db.card(s.con, cid) or {"set_code": None})["set_code"]  # noqa: E731
    choose = _hnsw_lists(s, others) if s.settings.pile_more_sets_hnsw else None
    extra, found = pile.discover_sets(s.settings, s.info, s.records, s.pile_quad, labelled, others, card_set, s.fps, GRID_SHORT_SIDE,
                                      GRID_FEATURES, s.progress, workers=min(6, s.settings.workers), choose=choose)
    if extra:
        s.set_codes = [*s.set_codes, *extra]
        s.ref = load_index(s.settings, s.set_codes, per_card=1)
        s.base = {}
        for i, cid in enumerate(s.ref.card_ids):
            s.base.setdefault(cid, i)
        pile.attach_found(s.records, found, s.base.get)
        _by_color(s)  # o índice recarregado volta com os grupos misturados


def _pile_trace(s: Scan) -> None:
    """Duas cartas iguais em sequência (a de cima saiu e a de baixo, igual, ficou à vista): o trecho lido na taxa cheia do vídeo
    diz onde começa a outra cópia (`pile.trace_cuts`)."""
    s.pile_cuts = pile.trace_cuts(s.settings, s.info, pile.trace_windows(s.records, s.pile_quad, _art(s), s.fps), s.pile_quad,
                                  _card_and_set(s), s.fps, GRID_SHORT_SIDE, GRID_FEATURES, s.progress)


def _pile_motion(s: Scan) -> None:
    """Duas cartas iguais em sequência, pelo movimento: a de cima sai num puxão (borrada, sem leitura) e a de baixo, igual, fica à
    vista no mesmo lugar (`pile.motion_cuts`). Junta-se aos cortes do rastro. No vídeo com compasso (`pile.rhythm`: as cartas
    viradas num ritmo), cada pico no compasso é uma troca: corta a mesma arte e parte os buracos (`pile.inspect_holes`)."""
    changes = pile.motion(s.info, s.pile_quad, s.progress)
    peaks = pile.motion_peaks(changes)
    cuts = set(s.pile_cuts) | pile.motion_cuts(s.records, s.pile_quad, _art(s), s.fps, peaks)
    beats = pile.motion_peaks(changes, pile.RHYTHM_PEAK, at_max=True)
    s.pile_beat = pile.rhythm(beats)
    if s.pile_beat is not None:  # vira as cartas num compasso: cada pico no compasso é uma troca de carta
        peaks = pile.on_beat(beats, s.pile_beat)
        # só os cortes do compasso: o do rastro ou o da prova, a 2 ou 3 quadros de um deles, é a mesma troca e deixava um pedaço
        # de 2 quadros que virava carta (uma Strength of a Raging Fire a mais na #162)
        cuts = {math.ceil(t * s.fps - 1e-6) for t in peaks}
    s.pile_cuts = cuts
    s.pile_peaks = peaks


def _pile_segment(s: Scan) -> None:
    """Uma cópia por troca de carta (`pile.segment`), cortada onde o rastro viu outra cópia igual, e a carta que foi e voltou para
    a tela contada uma vez (`pile.merge_phantoms`). A carta que não firmou vai para conferir (`weak_events`)."""
    names: dict[int, tuple[str, str]] = {}

    def ident(entry: int) -> tuple[str, str]:  # a mesma carta em outra impressão
        if entry not in names:
            row = db.card(s.con, s.ref.card_ids[entry])
            names[entry] = ((row["name"] or "").casefold(), (row["version"] or "").casefold()) if row else (str(entry), "")
        return names[entry]

    art = _art(s)
    s.weak_events.clear()
    piled = pile.segment(s.records, s.fps, art, s.pile_quad, MIN_INLIERS, s.weak_events, lambda a, b: ident(a) == ident(b), s.pile_cuts)
    s.events = pile.merge_phantoms(piled, s.records, s.pile_quad, art, s.fps, s.pile_cuts)
    s.piled = True


def _pile_holes(s: Scan) -> None:
    """O que passou entre duas cartas da pilha sem firmar (a foil com o polegar em cima, a troca rápida): o título e a
    reconferência olham cada buraco (`pile.inspect_holes`, a conferência dos sets em processos, como a reconferência dos quadros
    sem carta); a lista recebe o que eles acharam depois das cartas (`_holes`)."""
    s.holes_found += pile.inspect_holes(s.settings, s.info, s.con, s.game, s.records, s.events, s.pile_quad, _card_and_set(s), s.set_codes,
                                        s.fps, GRID_SHORT_SIDE, GRID_FEATURES, s.progress, workers=min(RECOVER_WORKERS, s.settings.workers),
                                        peaks=s.pile_peaks, beat=s.pile_beat)


def _drop_tokens(s: Scan) -> None:
    """A ficha que vem no booster não é uma das cartas dele (nem conta no tamanho do booster)."""
    s.events = [ev for ev in s.events if db.card(s.con, s.ref.card_ids[ev["card"]])["rarity"] != games.TOKEN]


def _outline(ev: dict) -> tuple[float, float] | None:
    """O contorno da carta de uma cópia: o tamanho (em fração do quadro) e quanto dele cai dentro do quadro, as medianas dos
    quadros dela."""
    quads = [cv2.convexHull(np.float32(f["matches"][0]["quad"])) for f in ev["frames"]
             if f["matches"] and f["matches"][0].get("quad") is not None]
    if not quads:
        return None
    areas = [abs(cv2.contourArea(q)) for q in quads]
    inside = [cv2.intersectConvexConvex(q, UNIT_SQUARE)[0] / a if a > 0 else 0.0 for q, a in zip(quads, areas)]
    return float(np.median(areas)), float(np.median(inside))


def _drop_art(s: Scan) -> None:
    """A arte que não é carta, na abertura: a embalagem do booster (a Stitch da #51) e a carta de arte que vem no booster de
    Magic (a frente da Art Series da Gleaming Splendor, que fecha a #107) mostram só a ilustração de uma carta, e a imagem
    oficial casa nela. Como a arte é cerca de um terço da carta, o contorno projetado sai 2,7 vezes maior que o das cartas
    vizinhas, e metade dele fica fora do quadro. A carta de verdade cabe no quadro, mesmo perto da câmera (nas aberturas da
    bancada: até 1,45 vez as vizinhas, e 83% ou mais dentro do quadro)."""
    sizes = [_outline(ev) for ev in s.events]
    keep = []
    for k, ev in enumerate(s.events):
        near = [size[0] for _, size in sorted((abs(s.events[j]["start"] - ev["start"]), sizes[j]) for j in range(len(s.events))
                                              if j != k and sizes[j])[:ART_NEIGHBORS]]
        if sizes[k] and len(near) >= 3 and sizes[k][0] >= ART_RATIO * float(np.median(near)) and sizes[k][1] < ART_INSIDE:
            continue
        keep.append(ev)
    s.events = keep


def _assemble(s: Scan) -> None:
    """Uma carta por cópia: o quadro do recorte, o idioma, os outros quadros (para o rodapé), as alternativas, o trecho em que
    ela aparece e onde estava."""
    settings, con, ref, fps, game, kind = s.settings, s.con, s.ref, s.fps, s.game, s.kind
    uid_of: dict[int, str] = {}  # id do evento → uid da carta (para `maybe_same_as`)
    for n, ev in enumerate(s.events):
        frames = ev["frames"]
        best = _best_frame(frames)
        view = _view_frame(frames)
        if view["matches"][0].get("quad") is not None:
            s.views[f"{n + 1:02d}"] = (round(view["i"] / fps, 2), np.round(view["matches"][0]["quad"], 4).tolist())
        row = db.card(con, ref.card_ids[ev["card"]])
        # o idioma continua lido no quadro de antes (o de mais pontos e nitidez, mesmo cortado): com o recorte inteiro, o
        # título passa a ser comparado em cartas que antes ficavam com o voto, e um título parecido nas duas línguas
        # ("Considerar" e "Consider") empata e cai para o inglês. O reconhecimento fica como estava; o recorte, inteiro
        legacy = max(frames, key=lambda r: r["matches"][0]["inliers"] * np.sqrt(r["sharpness"]))
        names_pt = [r[0] for r in con.execute("SELECT DISTINCT name_pt FROM cards WHERE game = ? AND name = ? AND name_pt IS NOT NULL",
                                              (game, row["name"]))]
        lang = titlelang.refine(settings, game, row["set_code"], row["id"], legacy["crop"], _lang_of(frames, ref.lang),
                                read=(best["crop"], row["name"], names_pt))
        crop_rel = f"crops/{n + 1:02d}.jpg"
        (s.run_dir / crop_rel).write_bytes(best["crop"].tobytes())
        # outros quadros da carta, para o rodapé: no melhor ele pode estar borrado ou fora do quadro
        others = sorted((f for f in frames if f is not best), key=lambda r: -r["matches"][0]["inliers"] * np.sqrt(r["sharpness"]))
        s.extra_crops[f"{n + 1:02d}"] = [f["crop"] for f in others[:3]]
        alternatives = {}
        for rec in frames:
            for m in rec["matches"][1:]:
                if ref.card_ids[m["card"]] != row["id"]:  # a mesma carta em outro idioma não é alternativa
                    alt = s.base[ref.card_ids[m["card"]]]
                    alternatives[alt] = max(alternatives.get(alt, 0), m["inliers"])
        s.cards.append({
            "uid": f"{n + 1:02d}",
            "slot": n % s.pack_size + 1 if kind == "abertura" else n + 1,
            "pack": n // s.pack_size + 1 if kind == "abertura" else None,
            "card_id": row["id"],
            "lang": lang if lang != "en" else None,
            "set": row["set_code"],
            "number": row["number"],
            "name": row["name"],
            "name_pt": row["name_pt"],
            "version": row["version"],
            "rarity": row["rarity"],
            "ink": row["ink"],
            "foil": False,
            "foil_reason": None,
            "t": round(ev["start"] / fps, 2),
            # o fim é o último quadro em que a carta foi vista (antes era o começo da carta seguinte, errado na mesa e no álbum,
            # com várias cartas à vista juntas); o quadro do recorte e o contorno nele dizem onde ela estava no vídeo
            "t_end": max(round(ev["start"] / fps, 2), round(frames[-1]["i"] / fps, 2)),
            "best_t": round(best["i"] / fps, 2),
            "best_quad": np.round(best["matches"][0]["quad"], 4).tolist() if best["matches"][0].get("quad") is not None else None,
            "inliers": max(r["matches"][0]["inliers"] for r in frames),
            "frames": len(frames),
            "quad": np.median([r["matches"][0]["quad"] for r in frames], axis=0).round(4).tolist(),
            "crop": crop_rel,
            "alternatives": [
                {"card_id": ref.card_ids[c], "inliers": k}
                for c, k in sorted(alternatives.items(), key=lambda kv: -kv[1])[:3]
            ],
        })
        uid_of[id(ev)] = s.cards[-1]["uid"]
        if ev.get("maybe_same") is not None and id(ev["maybe_same"]) in uid_of:  # pode ser a mesma carta que voltou (`pile.merge_phantoms`)
            s.cards[-1]["maybe_same_as"] = uid_of[id(ev["maybe_same"])]


def _recheck_stage(s: Scan) -> None:
    """A carta que firmou com poucos pontos, conferida pelo recorte no índice completo do set (`_recheck`)."""
    _recheck(s.settings, s.con, s.cards, s.run_dir, s.progress)


def _holes(s: Scan) -> None:
    """O que os buracos da pilha revelaram entra na lista, no lugar dele no vídeo; o não identificado vai para conferir."""
    hole_cards, s.hole_unsure = _hole_items(s.con, s.holes_found, s.fps, s.run_dir)
    # o buraco que leu a carta vizinha: os buracos são olhados antes da reconferência, que pode acertar a vizinha para a mesma
    # carta (na #88, a vizinha era "My Precious" até a reconferência, o buraco leu "Bofur" pelo título, e o Bofur saía duas vezes)
    hole_cards = [h for h in hole_cards if not any(c["name"] == h["name"] and c["t"] <= h["t_end"] and h["t"] <= c["t_end"] for c in s.cards)]
    if hole_cards:  # as cartas que passaram entre duas outras sem firmar entram no lugar delas no vídeo
        s.cards = sorted(s.cards + hole_cards, key=lambda c: c["t"])
        for n, c in enumerate(s.cards):
            c["slot"] = n + 1


def _pockets(s: Scan) -> None:
    """O álbum: os bolsos vazios da página olhados de perto (`album.inspect`): a carta que a imagem não firmou em quadro nenhum
    (a holo com reflexo) entra pelo bolso, com o título e a comparação com a imagem oficial; o bolso com carta nova que não
    firma vai para conferir, com as sugestões (antes, sumia sem aviso)."""
    s.pockets_found = album.inspect(s.settings, s.con, s.info, s.records, s.fps, s.game, s.set_codes, {c["name"] for c in s.cards},
                                    GRID_SHORT_SIDE, MIN_INLIERS, s.progress, card_of=s.card_of)
    cards, s.pocket_unsure = _hole_items(s.con, s.pockets_found, s.fps, s.run_dir, prefix="b")
    if cards:
        s.cards = sorted(s.cards + cards, key=lambda c: c["t"])
        for n, c in enumerate(s.cards):
            c["slot"] = n + 1


def _hd_stage(s: Scan) -> None:
    """O que o rodapé lê, com a resolução do vídeo (`_hd_crops`)."""
    _hd_crops(s.info, s.cards, s.run_dir, s.progress)


def _view_stage(s: Scan) -> None:
    """A foto do exemplar: no quadro com a carta parada (`_view_frame`), com o contorno conferido com a imagem oficial da
    impressão achada (`_refine_quad`). Depois de tudo o que decide a lista: o título, o rodapé e a foil leram o recorte do
    `_hd_stage` e o contorno do quadro dele (lidos no recorte novo, a bancada perdeu uma carta e trocou impressões)."""
    def ref_of(c: dict) -> np.ndarray | None:
        for lang in dict.fromkeys((c.get("lang") or "en", "en")):
            path = image_path(s.settings, c["set"], c["card_id"], lang)
            if path.exists():
                try:
                    return load_rgb(path)
                except OSError:
                    return None
        return None

    _hd_crops(s.info, s.cards, s.run_dir, s.progress, ref_of, s.views, "Recortando a foto do exemplar")


def _pokemon_lang(s: Scan) -> None:
    """Pokémon: o idioma pelas palavras fixas do pé da carta (a fraqueza, a resistência, o recuo), que o título não dá (o nome
    do Pokémon é o mesmo nas duas línguas). Sem leitura que decida, fica o idioma de antes."""
    from . import ocr

    for c in s.cards:
        crop = cv2.imread(str(s.run_dir / c["crop"])) if c.get("crop") else None
        if crop is None:
            continue
        try:
            lang = titlelang.by_fixed_words(ocr.read_band(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB), titlelang.FIXED_BAND))
        except ocr.Unavailable:
            return
        if lang:
            c["lang"] = None if lang == "en" else "pt"


def _title_check(s: Scan) -> None:
    """Magic: o nome pelo título lido (`titlename.check`): a carta que a imagem trocou por outra (a certa num set fora do scan, ou
    fora do catálogo). Antes do rodapé, que acerta a impressão da carta trocada. O título cortado no recorte é lido de novo no
    quadro do vídeo, com folga acima (`titlename.top_strip`)."""
    native = min(s.info.width, s.info.height) if s.info is not None and s.still is None else None

    def recut(c: dict):
        if native is None or c.get("best_quad") is None or c.get("best_t") is None:
            return None
        try:
            return titlename.top_strip(read_frame_at(s.info, c["best_t"], native), c["best_quad"])
        except StopIteration:
            return None

    titlename.check(s.con, s.cards, s.run_dir, s.progress, s.set_codes, lambda code: index_path(s.settings, code).exists(), recut=recut)


def _title_version(s: Scan) -> None:
    """Lorcana: a versão pelo título lido (`titleversion.check`): a imagem com reflexo casava outra versão do mesmo nome (as Magic
    Broom - Illuminary Keeper da #162 saíam como Lively Sweeper)."""
    titleversion.check(s.con, s.cards, s.run_dir, s.progress, s.set_codes, lambda code: index_path(s.settings, code).exists())


def _title_trace(s: Scan) -> None:
    """Magic, na pilha: o título lido ao longo da carta fraca separa as duas cartas que a imagem casou como uma (`titlename.split`)."""
    if titlename.split(s.con, s.cards, s.info, s.run_dir, s.progress, s.set_codes, lambda code: index_path(s.settings, code).exists()):
        for n, c in enumerate(s.cards):
            c["slot"] = n + 1


def _basic_type(s: Scan) -> None:
    """Magic: o terreno básico fraco cuja linha de tipo diz outro tipo (`titlename.basic_type`: a Forest de arte inteira que saía
    como Mountain) e o buraco não identificado que é um básico (`titlename.basic_holes`: a Island de arte inteira que ia para
    conferir), que entra na lista no lugar dele, se as cartas de antes e de depois não são o mesmo básico (aí ele pode ser o fim
    de uma delas). Antes do rodapé, que acerta a impressão."""
    indexed = lambda code: index_path(s.settings, code).exists()  # noqa: E731
    titlename.basic_type(s.con, s.cards, s.run_dir, s.progress, s.set_codes, indexed)
    added = 0
    for u, row in titlename.basic_holes(s.con, s.hole_unsure, s.run_dir, s.set_codes, indexed):
        by_time = sorted(s.cards, key=lambda c: c["t"])
        before, after = [c for c in by_time if c["t"] <= u["t"]], [c for c in by_time if c["t"] > u["t"]]
        if row["name"] in {x["name"] for x in before[-1:] + after[:1]}:
            continue
        added += 1
        s.cards.append({"uid": f"k{added}", "slot": 0, "pack": None, "card_id": row["id"], "lang": None, "set": row["set_code"],
                        "number": row["number"], "name": row["name"], "name_pt": row["name_pt"], "version": row["version"],
                        "rarity": row["rarity"], "ink": row["ink"], "foil": False, "foil_reason": None, "t": u["t"],
                        "t_end": u.get("t_end", u["t"]), "inliers": None, "frames": None, "quad": u["quad"], "best_t": u.get("best_t"),
                        "best_quad": u["quad"], "crop": u["crop"], "alternatives": [], "found_by": "tipo"})
        s.hole_unsure.remove(u)
    if added:
        s.cards.sort(key=lambda c: c["t"])
        for n, c in enumerate(s.cards):
            c["slot"] = n + 1


def _footer_stage(s: Scan) -> None:
    """Magic: o rodapé (a impressão exata, a foil pela estrela), as cópias e a imagem quando ele não lê (`footer.py`)."""
    footer.apply(s.con, s.cards, s.run_dir, s.progress, extra=s.extra_crops, settings=s.settings)


def _pokemon_footer(s: Scan) -> None:
    """Pokémon: o rodapé das cartas recentes (a sigla do set, o idioma e o número, "DRI PT 010/182"): a impressão exata e o
    idioma. Vem depois das palavras fixas: o idioma ao lado do set confirmado vale mais (`footer.py`)."""
    footer.apply(s.con, s.cards, s.run_dir, s.progress, extra=s.extra_crops, settings=s.settings, game="pokemon")


def _booster_foils(s: Scan) -> None:
    """Lorcana: a foil de cada booster pela estrutura dele (`foil.assign_foils`)."""
    assign_foils(s.cards, s.pack_size, s.game)


def _catalog_foils(s: Scan) -> None:
    """Fora do booster: o acabamento que o catálogo diz que a impressão tem (`db.finish_of`). A que só existe foil entra foil;
    a que nunca é foil fica com isso anotado (`finish`), e a detecção de foil não a sugere (o brilho da holo do Pokémon não é
    reverse). A foil que o rodapé leu numa impressão que não tem foil fica: o erro ali é a impressão, não a foil. No Magic, o
    rodapé diz a foil (a estrela): a impressão só foil sem ela é quase sempre a impressão errada (a promo escolhida no lugar da
    comum), e marcar foil inflaria o preço do erro; ela fica como o rodapé leu."""
    for c in s.cards:
        row = db.card(s.con, c["card_id"])
        c["finish"] = db.finish(row)
        if db.always_foil(row) and (s.game != "magic" or c["rarity"] in games.get(s.game).foil_only):
            c["foil"], c["foil_reason"] = True, db.foil_reason(row)


def _ends(s: Scan) -> None:
    for i, c in enumerate(s.cards):
        if c.get("t_end") is None:  # a carta sem os quadros dela (não acontece hoje): até a seguinte, como antes
            c["t_end"] = s.cards[i + 1]["t"] if i + 1 < len(s.cards) else round(s.info.duration, 2)


def _unsure_stage(s: Scan) -> None:
    """O que o reconhecimento viu sem certeza: a carta fraca da foto ou do vídeo, o buraco não identificado da pilha e, na
    abertura, a carta que falta para fechar o booster."""
    if s.still is not None:
        s.unsure = _weak_photo_cards(s.records[0], s.card_of, s.run_dir)
    elif s.grid:
        # o pedaço fraco dentro de um buraco já olhado de perto não volta como item à parte
        inside = lambda ev: any(h["start"] <= ev["frames"][0]["i"] <= h["end"] for h in s.holes_found)  # noqa: E731
        # nem o pedaço fraco no lugar de um bolso do álbum que já vai para conferir (com as sugestões dele)
        pocketed = lambda ev: any("suggestions" in p and p["start"] - album.GROUP_GAP <= ev["frames"][0]["i"] <= p["end"] + album.GROUP_GAP  # noqa: E731
                                  and pile.iou(ev["frames"][0]["matches"][0]["quad"], p["quad"]) >= album.SAME_POCKET for p in s.pockets_found)
        weak = [ev for ev in s.weak_events if not inside(ev) and not pocketed(ev)]
        s.unsure = sorted(_weak_video_cards(weak, {c["card_id"] for c in s.cards}, s.card_of, s.fps, s.run_dir) + s.hole_unsure
                          + s.pocket_unsure, key=lambda u: u["t"])
    elif s.kind == "abertura":
        s.unsure = _missing_cards(s.cards, s.records, s.card_of, s.pack_size, s.game, s.info.duration)


def _write(s: Scan) -> None:
    """O scan.json (as cartas, o que conferir, os sets) e o track.json (as cartas casadas em cada quadro)."""
    # o jeito de ler que valeu: o escolhido ou, no automático, o que o scan decidiu (a página o deixa marcado ao editar)
    used = None if not s.grid or s.still is not None else recording_mode(s.mode, s.piled, s.tracking)
    s.result = {
        "version": SCAN_VERSION,
        "kind": s.kind,
        "game": s.game,
        "video": os.path.relpath(s.video.resolve(), s.settings.root),
        "recorded_at": s.info.creation_time,
        "duration": round(s.info.duration, 2),
        "photo": s.still is not None,
        "video_mode": used,  # só no cadastro em vídeo (`VIDEO_MODES`)
        "size": [s.info.width, s.info.height],
        "analysis_fps": s.fps,
        "sets": s.set_codes,
        "scanned_at": db.now(),
        "cards": s.cards,
        "unsure": s.unsure,  # o que o reconhecimento viu sem certeza: fica fora até a pessoa escolher a carta
        "weak_sets": s.weak_sets,  # sets que apareceram de leve e não firmaram: a pessoa pode incluir e reprocessar
    }
    if used == "fichario":  # as páginas que o vídeo mostrou, os bolsos de cada uma e os sem carta identificada
        s.result["album"] = album.page_summary(s.records, MIN_INLIERS, s.fps, s.cards, s.unsure, s.key)
        # o fichário virtual: a página e o bolso de cada carta e de cada item para conferir
        album.places(s.records, MIN_INLIERS, s.fps, [*s.cards, *s.unsure], tuple(s.result["album"]["layout"]) if s.result["album"] else (3, 3),
                     s.key, s.card_of)
        if s.result["album"]:  # o lado de cada página no fichário aberto (esquerda ou direita), para mostrar as duas lado a lado
            s.result["album"]["sides"] = album.sides(s.records, MIN_INLIERS, s.key)
    (s.run_dir / "scan.json").write_text(json.dumps(s.result, indent=2, ensure_ascii=False))
    trail = [
        {"t": round(r["i"] / s.fps, 2), "matches": [{**m, "card": s.ref.card_ids[m["card"]]} for m in r["matches"]]}
        for r in s.records
    ]
    (s.run_dir / "track.json").write_text(json.dumps(trail))


@dataclass(frozen=True)
class Step:
    """Uma etapa do reconhecimento: o que faz, quando vale (`when`, pelo jogo, o tipo, o jeito de gravar e a configuração, que
    se sabem antes de começar) e para quais jogos (`games`; None, os três). `ready` é o que só se sabe no meio do caminho (a
    pilha achou o lugar das cartas?): sem ele, a etapa do plano fica pulada. `resume`: o estado de antes dela fica guardado, e o
    reconhecimento pode recomeçar dali sem refazer o que veio antes (`scan_video(resume=...)`)."""

    name: str
    run: Callable[[Scan], None]
    when: Callable[[Scan], bool] = lambda s: True
    games: frozenset[str] | None = None
    ready: Callable[[Scan], bool] | None = None
    resume: bool = False

    @property
    def key(self) -> str:
        """O nome estável da etapa (o da função, sem o "_"): é o que fica guardado na pipeline."""
        return self.run.__name__.lstrip("_")


def _pile_with(flag: str) -> Callable[[Scan], bool]:
    return lambda s: _is_pile(s) and getattr(s.settings, flag, False)


# A receita do reconhecimento, na ordem. As etapas comuns valem para os três jogos e para todos os jeitos de gravar; as
# exclusivas dizem de quem são (o rodapé é de Magic; a foil pela estrutura do booster, de Lorcana) e quando entram (a pilha só
# no cadastro em vídeo gravado em pilha). Um algoritmo novo de um jogo entra aqui como uma etapa dele, sem `if` no meio das
# outras. `steps_for` diz quais etapas valem para uma combinação. Cada etapa aparece na página, com a barra dela; as marcadas
# com `resume` são os pontos de onde dá para reprocessar sem ler o vídeo de novo.
RECIPE: tuple[Step, ...] = (
    Step("os sets e o plano", _prepare),
    Step("os quadros casados com o índice", _frames),
    Step("as cartas fracas da foto", _photo_firm, when=lambda s: s.still is not None),
    Step("as cartas sem leitura da foto", _photo_boxes, when=lambda s: s.still is not None),
    Step("as cópias pelo jeito de gravar", _events, resume=True),
    Step("o lugar da pilha", _pile_place, when=_is_pile),
    Step("os quadros sem carta, de novo", _pile_recover, when=_is_pile, ready=_piling),
    Step("as cartas de outros sets", _pile_discover, when=_pile_with("pile_more_sets"), ready=_piling),
    Step("as iguais em sequência", _pile_trace, when=_pile_with("pile_trace"), ready=_piling),
    Step("as iguais pelo movimento", _pile_motion, when=_pile_with("pile_motion"), ready=_piling),
    Step("uma cópia por troca de carta", _pile_segment, when=_is_pile, ready=_piling),
    Step("os buracos da pilha", _pile_holes, when=_pile_with("pile_holes"), ready=_piling),
    Step("a ficha do booster fora", _drop_tokens, when=lambda s: s.kind == "abertura"),
    Step("a arte que não é carta", _drop_art, when=lambda s: s.kind == "abertura"),
    Step("as cartas", _assemble, resume=True),
    Step("a reconferência das fracas", _recheck_stage),
    Step("as cartas dos buracos", _holes, when=_pile_with("pile_holes"), ready=lambda s: bool(s.holes_found)),
    Step("os bolsos vazios do álbum", _pockets, when=lambda s: s.mode == "fichario" and s.still is None),
    Step("o recorte na resolução do vídeo", _hd_stage, when=lambda s: s.still is None and s.settings.hd_crops),
    Step("a versão pelo título", _title_version, when=lambda s: s.settings.title_version, games=frozenset({"lorcana"})),
    Step("o nome pelo título", _title_check, when=lambda s: s.settings.footer_ocr, games=frozenset({"magic"})),
    Step("o título ao longo da carta", _title_trace, when=lambda s: s.settings.footer_ocr and _is_pile(s), games=frozenset({"magic"}),
         ready=lambda s: s.piled),
    Step("o tipo do terreno básico", _basic_type, when=lambda s: s.settings.footer_ocr, games=frozenset({"magic"})),
    Step("o rodapé (impressão, foil e idioma)", _footer_stage, when=lambda s: s.settings.footer_ocr, games=frozenset({"magic"})),
    Step("o idioma pelas palavras fixas", _pokemon_lang, when=lambda s: s.settings.footer_ocr, games=frozenset({"pokemon"})),
    Step("o rodapé (impressão e idioma)", _pokemon_footer, when=lambda s: s.settings.footer_ocr, games=frozenset({"pokemon"})),
    Step("a foil pela estrutura do booster", _booster_foils, when=lambda s: s.kind == "abertura", games=frozenset({"lorcana"})),
    Step("a foil pelo catálogo", _catalog_foils, when=lambda s: s.kind != "abertura"),
    Step("o fim de cada carta", _ends),
    Step("o que conferir", _unsure_stage),
    Step("a foto do exemplar", _view_stage, when=lambda s: s.still is None and s.settings.hd_crops),
    Step("o resultado", _write),
)
STEP_BY_KEY = {step.key: step for step in RECIPE}
STATE_SKIP = ("settings", "progress", "con", "video", "run_dir", "still")  # refeitos a cada execução


def _applies(step: Step, s: Scan, planning: bool = False) -> bool:
    """A etapa vale para este reconhecimento. No plano (`planning`), o que só se sabe no meio do caminho (`ready`) ainda não conta."""
    return (step.games is None or s.game in step.games) and step.when(s) and (planning or step.ready is None or step.ready(s))


def plan_for(settings: Settings, game: str, kind: str, mode: str | None = None, photo: bool = False) -> list[Step]:
    """As etapas da receita que valem para um jogo, um tipo de pipeline e um jeito de gravar."""
    s = Scan(settings, Path("."), Path("."), lambda *a: None, kind, game, mode, grid=kind == "cadastro",
             still=np.zeros((1, 1, 3), np.uint8) if photo else None)
    return [step for step in RECIPE if _applies(step, s, planning=True)]


def steps_for(settings: Settings, game: str, kind: str, mode: str | None = None, photo: bool = False) -> list[str]:
    """Os nomes das etapas que valem para uma combinação (para conferir e documentar)."""
    return [step.name for step in plan_for(settings, game, kind, mode, photo)]


def _fingerprint(s: Scan) -> dict:
    return resume_mod.fingerprint(s.video, s.kind, s.game, s.mode, s.hint, s.extra_sets, s.skip_sets, s.detected)


def _save_state(s: Scan, step: Step) -> None:
    """Guarda o estado de antes de `step` (os quadros casados, as cópias, os sets, o índice dos nomes), para recomeçar dali. Ao
    lado, um JSON pequeno com o nome, a ordem e o que ele depende (`resume.py`): a página confere sem abrir o estado."""
    import pickle

    folder = resume_mod.state_dir(s.run_dir)
    folder.mkdir(parents=True, exist_ok=True)
    state = {f: getattr(s, f) for f in s.__dataclass_fields__ if f not in STATE_SKIP}
    tmp = folder / f"{step.key}.pkl.tmp"
    with open(tmp, "wb") as fh:
        pickle.dump(state, fh, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(tmp, folder / f"{step.key}.pkl")
    resume_mod.write_meta(s.run_dir, step.key, step.name, RECIPE.index(step), _fingerprint(s), db.now())


def _load_state(s: Scan, key: str) -> bool:
    """Põe no reconhecimento o estado guardado antes da etapa `key`, se ele vale para estas entradas."""
    import pickle

    if (resume_mod.meta(s.run_dir, key) or {}).get("fingerprint") != _fingerprint(s):
        return False
    try:
        with open(resume_mod.state_dir(s.run_dir) / f"{key}.pkl", "rb") as fh:
            state = pickle.load(fh)
    except (OSError, EOFError, pickle.UnpicklingError, AttributeError, ImportError):
        return False
    for name, value in state.items():
        if name in s.__dataclass_fields__:
            setattr(s, name, value)
    if s.info is not None:
        s.info.path = s.video  # a pasta da pipeline pode ter mudado de lugar (`pipeline.move_to_owner_folders`)
    return True


def resume_points(settings: Settings, video: Path, run_dir: Path, set_codes: list[str] | None, kind: str = "abertura",
                  game: str = "lorcana", extra_sets: list[str] | None = None, skip_sets: list[str] | None = None,
                  detected: dict | None = None, mode: str | None = None) -> list[str]:
    """As etapas de onde este reconhecimento pode recomeçar (o estado de antes delas está guardado e vale), na ordem da receita."""
    fp = resume_mod.fingerprint(video, kind, game, mode, set_codes, extra_sets, skip_sets, detected)
    return [key for key, _ in resume_mod.points(run_dir, fp) if key in STEP_BY_KEY and STEP_BY_KEY[key].resume]


class Stages:
    """Quem acompanha as etapas (a pipeline mostra cada uma na página): o plano, o começo de cada etapa e a que ficou pulada."""

    def plan(self, items: list[tuple[str, str]]) -> None: ...

    def start(self, key: str, label: str) -> None: ...

    def skip(self, key: str) -> None: ...

    def reuse(self, key: str) -> None:
        """A etapa não roda de novo: o que ela fez vem do estado guardado (`resume`)."""

    def end(self) -> None: ...


def scan_video(
    settings: Settings, video: Path, run_dir: Path, set_codes: list[str] | None, progress: Progress,
    kind: str = "abertura", game: str = "lorcana", extra_sets: list[str] | None = None, skip_sets: list[str] | None = None,
    detected: dict | None = None, mode: str | None = None, stages: Stages | None = None, resume: str | None = None,
) -> dict:
    """Identifica as cartas do vídeo; grava `scan.json`, `track.json` e `crops/` em `run_dir`, pelas etapas de `RECIPE`.

    Numa abertura as cartas são agrupadas em boosters e a foil é deduzida pela estrutura do booster (Lorcana);
    num cadastro não há booster: só as raridades que existem apenas em foil já entram como foil. Quando o set tem as
    imagens em inglês e em português, a carta é uma só e o idioma da cópia é o da imagem que casou melhor.

    `mode` é como o cadastro em vídeo foi gravado, escolhido pela pessoa (`VIDEO_MODES`); sem ele (automático) o scan decide:
    rastreio pela mesa e, se as cartas ficaram no mesmo lugar com a câmera parada, o modo pilha.

    `stages` acompanha as etapas (o plano, o começo de cada uma e as puladas). Antes de cada etapa marcada com `resume`, o estado
    fica guardado em `run_dir/etapas/`; com `resume` (a chave da etapa), o reconhecimento recomeça dali, sem ler o vídeo de novo.
    """
    s = Scan(settings, video, run_dir, progress, kind, game, mode, hint=set_codes, extra_sets=extra_sets, skip_sets=skip_sets,
             detected=detected)
    stages = stages or Stages()
    plan = plan_for(settings, game, kind, mode, photo=kind == "cadastro" and photos.is_photo(video))
    stages.plan([(step.key, step.name) for step in plan])
    first = 0
    if resume is not None:
        if resume not in STEP_BY_KEY or not STEP_BY_KEY[resume].resume or not _load_state(s, resume):
            raise ValueError(f"O reconhecimento não tem o ponto guardado para recomeçar de “{STEP_BY_KEY[resume].name if resume in STEP_BY_KEY else resume}”: "
                             "rode a identificação inteira.")
        first = RECIPE.index(STEP_BY_KEY[resume])
        s.con = db.connect(settings.db_path)
        crops = run_dir / "crops"  # os recortes saem das etapas daqui em diante: os da execução de antes não valem
        crops.mkdir(parents=True, exist_ok=True)
        for old in crops.glob("*.jpg"):
            old.unlink()
        for step in RECIPE[:first]:
            if step in plan:
                stages.reuse(step.key)
    else:
        shutil.rmtree(resume_mod.state_dir(run_dir), ignore_errors=True)  # o guardado de uma execução anterior não vale mais
    for step in RECIPE[first:]:
        if not _applies(step, s):
            if step in plan:
                stages.skip(step.key)
            continue
        if step.resume and s.still is None and settings.scan_checkpoints and resume != step.key:
            _save_state(s, step)
        stages.start(step.key, step.name)
        step.run(s)
    stages.end()
    return s.result
