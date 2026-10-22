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
import multiprocessing
import os
from collections import deque
from dataclasses import dataclass, field
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from . import album, ann, db, footer, games, photo as photos, pile, titlelang, titlename, track
from .config import Settings, load_settings
from .foil import assign_foils, missing_rarity
from .index import all_art_groups, index_path, indexed_sets, load_index
from .matcher import FRAME_FEATURES, Matcher, detect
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
PHOTO_SIZE_RATIO = 2.2  # foto: um match com a área tanto assim maior ou menor que a mediana das cartas firmes não é uma carta
SCAN_VERSION = 1
# memória de cada processo de trabalho: os descritores (128 floats) mais as árvores do FLANN, ~2,3 GB por milhão
BYTES_PER_DESC = 128 * 4 * 4.5
DESC_BUDGET = 1_200_000  # acima disso (vários sets juntos), menos keypoints por carta em vez de estourar a memória
MIN_PER_CARD = 200


# --- processo de trabalho -------------------------------------------------------------------

_worker: dict = {}


def _init_worker(root: str, set_codes: list[str], per_card: int | None = None, grid: bool = False,
                 cards: int = GRID_CARDS, full: frozenset | None = None, photo: bool = False) -> None:
    cv2.setNumThreads(1)
    settings = load_settings(Path(root))
    ref = load_index(settings, set_codes, per_card, full=full)
    _worker.update(ref=ref, matcher=Matcher(ref, nfeatures=GRID_FEATURES if grid else FRAME_FEATURES, pool=True), grid=grid,
                   cards=cards, photo=photo)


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


def _best_frame(frames: list[dict]) -> dict:
    """O quadro do recorte da carta: muitos pontos casados, nítido e com a carta inteira à vista. Sem o último critério, a
    primeira passada da câmera pela carta (metade dela fora do quadro, ainda com muitos pontos na parte que aparece)
    ganhava da volta, com a carta inteira: o recorte saía cortado, com a faixa preta de fora do quadro."""
    return max(frames, key=lambda f: f["matches"][0]["inliers"] * np.sqrt(f["sharpness"])
               * _visible(f["matches"][0]["quad"]) ** 3 if f["matches"][0].get("quad") is not None
               else f["matches"][0]["inliers"] * np.sqrt(f["sharpness"]))


def _overlap(a: np.ndarray, b: np.ndarray) -> float:
    """Quanto dois quadriláteros se cobrem, sobre a área do menor."""
    a, b = np.float32(a), np.float32(b)
    inter, _ = cv2.intersectConvexConvex(a, b)
    return inter / max(1e-6, min(cv2.contourArea(a), cv2.contourArea(b)))


def _analyze(job: tuple[int, np.ndarray]) -> dict:
    i, frame = job
    gray = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY)
    grid = _worker["grid"]
    matches = _worker["matcher"].match(gray, candidates=_worker["cards"] if grid else 4)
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


def shared_records(frames, matcher: Matcher, grid: bool, workers: int, progress, cards: int = GRID_CARDS) -> list[dict]:
    """O scan dos frames com UM índice só: os processos fazem o SIFT (sem índice, quase sem memória) e o processo principal
    casa os pontos em threads (o OpenCV solta o GIL na busca). O resultado é o mesmo do `_analyze`, que carrega uma cópia do
    índice por processo: com muitos sets isso limitava o scan a 2 processos pela memória."""
    spawn = multiprocessing.get_context("spawn")
    candidates = cards if grid else 4
    records: list[dict] = []
    sifting: deque = deque()  # (i, frame, futuro do SIFT)
    matching: deque = deque()  # futuros da busca, na ordem dos frames

    def match_job(i: int, frame: np.ndarray, feats) -> dict:
        return _record(i, frame, matcher.match(feats, candidates=candidates), matcher.ref, grid)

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
    sift = cv2.SIFT_create(nfeatures=GRID_FEATURES if every else FRAME_FEATURES)
    feats = []  # os pontos de cada frame: achados uma vez, casados com cada lote
    for n, frame in enumerate(frames if frames is not None else read_frames(info, side, fps=fps), 1):
        progress(0.1 * n / work, f"Detectando os sets das cartas ({n}/{expected})" if every
                 else f"Detectando o set do booster ({n}/{expected})")
        feats.append(detect(sift, cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY), compact=True))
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
        for n, f in enumerate(feats):
            progress(0.1 * (expected * b + n + 1) / work, f"Detectando os sets das cartas (lote {b}/{len(batches)})"
                     if len(batches) > 1 else f"Detectando os sets das cartas ({n + 1}/{expected})" if every
                     else f"Detectando o set do booster ({n + 1}/{expected})")
            for m in matcher.match(f, candidates=(GRID_CARDS if every else 4) * n_cand):
                hits[n].append((m.inliers, ref.card_sets[m.card], int(ref.groups[m.card]), ref.card_ids[m.card]))
        del matcher, ref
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
    for k, (best, code) in enumerate(candidates):
        progress(0.1, f"Conferindo o set {games.short_code(code)} ({k + 1}/{len(candidates)})")
        matcher = Matcher(load_index(settings, [code]), nfeatures=GRID_FEATURES)
        moments = [t for _, t in sorted(seen[code], reverse=True)[:SET_CHECK_FRAMES]]
        hit = 0
        for t in moments:
            frame = cv2.cvtColor(read_frame_at(info, t, GRID_SHORT_SIDE), cv2.COLOR_RGB2GRAY)
            hit = max([hit] + [m.inliers for m in matcher.match(frame, candidates=GRID_CARDS)])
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
    matcher = Matcher(load_index(settings, [code]), nfeatures=GRID_FEATURES)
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
        progress(0.6 * n / len(available), f"Procurando as cartas da foto nos sets ({n}/{len(available)})")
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
                  glimpses: bool = False, art=lambda card: card) -> list[dict]:
    """Cadastro com várias cartas por frame: cada carta vira uma cópia enquanto continua à vista; se ela some por mais
    de `GRID_GAP_S` e volta, é outra cópia (a página seguinte tem a mesma carta). Os eventos saem no formato do
    `_segment` (cada frame com a carta como `matches[0]`), na ordem em que as cartas aparecem.

    `glimpses` (o álbum): a carta vista só de relance (a página virando, a mão na frente) vale se firmou e se ela, nem outra
    impressão com a mesma arte (`art`), não aparece de outro jeito no vídeo: preenche uma falta e nunca vira uma segunda cópia
    da carta que a página parada mostra. A que não firmou vai para conferir com menos frames (`GLIMPSE_WEAK_RUN`)."""
    hits: dict[int, list[dict]] = {}
    for rec in records:
        for m in rec.get("grid", []):
            hits.setdefault(key(m["card"]), []).append(
                {"i": rec["i"], "matches": [m], "crop": m["crop"], "sharpness": m["sharpness"]})
    events = []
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


def _photo_events(rec: dict, key=lambda card: card) -> list[dict]:
    """Foto: cada carta firme do quadro é uma cópia, no formato do `_segment`, na ordem de leitura: de cima para
    baixo, e da esquerda para a direita em cada fileira. O matcher confere cada carta uma vez só, então duas cópias
    iguais na mesma foto costumam contar uma: a outra entra pela edição."""
    events = [{"card": key(m["card"]), "start": 0,
               "frames": [{"i": 0, "matches": [m], "crop": m["crop"], "sharpness": m["sharpness"]}]}
              for m in rec.get("grid", []) if m["inliers"] >= MIN_INLIERS]
    return photos.reading_order(events, lambda ev: np.array(ev["frames"][0]["matches"][0]["quad"]))


UNSURE_CANDIDATES = 4  # as sugestões de cada item para conferir
MAX_MISSING = 2  # abertura: até quantas cartas faltando o reconhecimento aponta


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
            unsure.append({"uid": uid, "reason": "unknown", "t": t, "crop": f"crops/{uid}.jpg", "quad": h["quad"],
                           "candidates": h["suggestions"]})
    return cards, unsure


HD_MAX_WIDTH = 1000  # o recorte em alta resolução: até essa largura (a carta num vídeo 4K tem uns 1000 px)
HD_MIN_GAIN = 1.2  # só refaz quando a carta no vídeo é pelo menos tantas vezes mais larga que o recorte da análise


def _hd_crops(info: VideoInfo, cards: list[dict], run_dir: Path, progress: Progress) -> int:
    """O recorte de cada carta refeito no quadro do vídeo na resolução original, no tamanho que a carta tem nele (até
    `HD_MAX_WIDTH`): a análise lê o vídeo reduzido (o 4K a 1620 px) e corta no tamanho da imagem oficial (488 px de largura em
    Magic), e o exemplar ficava com uma foto pior que o vídeo. Vem depois da reconferência (que compara o recorte com o
    índice, no tamanho de sempre) e antes do rodapé (que lê melhor com mais pixels). Devolve quantos refez."""
    native = min(info.width, info.height)
    todo = [c for c in cards if c.get("best_quad") is not None and c.get("best_t") is not None and c.get("crop")]
    done = 0
    for k, c in enumerate(sorted(todo, key=lambda c: c["best_t"])):
        progress(None, f"Recortando as cartas na resolução do vídeo ({k + 1}/{len(todo)})")
        path = run_dir / c["crop"]
        old = cv2.imread(str(path))
        if old is None:
            continue
        try:
            frame = read_frame_at(info, c["best_t"], native)
        except StopIteration:
            continue
        h, w = frame.shape[:2]
        q = np.float32(c["best_quad"]) * np.float32([w, h])
        width = (np.linalg.norm(q[1] - q[0]) + np.linalg.norm(q[2] - q[3])) / 2
        out_w = int(min(HD_MAX_WIDTH, width))
        if out_w < HD_MIN_GAIN * old.shape[1]:
            continue
        out_h = round(out_w * old.shape[0] / old.shape[1])
        rect = np.float32([[0, 0], [out_w, 0], [out_w, out_h], [0, out_h]])
        crop = cv2.warpPerspective(frame, cv2.getPerspectiveTransform(q, rect), (out_w, out_h), flags=cv2.INTER_AREA)
        cv2.imwrite(str(path), cv2.cvtColor(crop, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92])
        done += 1
    return done


def _rank_in_set(settings: Settings, set_code: str, crops: list[np.ndarray]) -> list[list[tuple[str, str, int]]]:
    """Para cada recorte (uma carta já endireitada, em cinza), as cartas do set que mais casam com ele no índice
    COMPLETO do set (todos os pontos de cada carta): [(card_id, idioma, pontos)], a mais visível primeiro."""
    cv2.setRNGSeed(0)  # as árvores do FLANN saem iguais a cada vez
    matcher = Matcher(load_index(settings, [set_code]), nfeatures=GRID_FEATURES)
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
        progress(0.97 + 0.02 * k / len(sets), f"Conferindo as cartas com pouca certeza ({code})")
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


def _pile_events(settings: Settings, con, info: VideoInfo, records: list[dict], events: list[dict], weak_events: list,
                 ref, base: dict, set_codes: list[str], game: str, fps: float, progress: Progress,
                 force: bool = False, holes_out: list | None = None) -> tuple[list[dict], list[str], object, dict]:
    """Se o vídeo é uma pilha de cartas viradas no mesmo lugar (`pile.detect`), troca a segmentação de página pela de pilha: uma
    cópia por troca de carta, e os quadros sem carta firme são conferidos de novo com o índice completo dos sets e, com
    `pile_more_sets`, também com os sets que o scan não estava olhando (os que acharem carta entram nos sets do scan). Devolve
    os eventos, os sets, o índice de nomes e o mapa carta → entrada (os mesmos, se o vídeo não é uma pilha). Com `force` (a
    pessoa escolheu "pilha"), o lugar da pilha vale mesmo que a câmera tenha andado ou que as cartas não fiquem juntas."""
    # câmera passeando: cartas espalhadas na mesa
    quad = pile.detect(events, force=True) if force else pile.detect(events) if track.travel(records) < pile.MAX_PAN else None
    if quad is None:
        return events, set_codes, ref, base
    names: dict[int, tuple[str, str]] = {}

    def ident(entry: int) -> tuple[str, str]:  # a mesma carta em outra impressão
        if entry not in names:
            row = db.card(con, ref.card_ids[entry])
            names[entry] = ((row["name"] or "").casefold(), (row["version"] or "").casefold()) if row else (str(entry), "")
        return names[entry]

    art = lambda entry: int(ref.groups[entry])  # noqa: E731  (a arte: reimpressões com a mesma imagem são o mesmo grupo)
    labelled = set(pile.labels(records, quad, art, MIN_INLIERS))
    pile.recover(settings, info, records, quad, labelled, set_codes, base.get, fps, GRID_SHORT_SIDE, GRID_FEATURES, progress,
                 workers=min(4, settings.workers))
    if settings.pile_more_sets:
        labelled = set(pile.labels(records, quad, art, MIN_INLIERS))
        others = [c for c in indexed_sets(settings, game) if c not in set_codes]
        card_set = lambda cid: (db.card(con, cid) or {"set_code": None})["set_code"]  # noqa: E731
        extra, found = pile.discover_sets(settings, info, records, quad, labelled, others, card_set, fps, GRID_SHORT_SIDE, GRID_FEATURES,
                                          progress, workers=min(6, settings.workers))
        if extra:  # os sets entram no fim: as entradas que os quadros já guardam continuam valendo
            set_codes = [*set_codes, *extra]
            ref = load_index(settings, set_codes, per_card=1)
            base = {}
            for i, cid in enumerate(ref.card_ids):
                base.setdefault(cid, i)
            pile.attach_found(records, found, base.get)
    weak_events.clear()
    same_name = lambda a, b: ident(a) == ident(b)  # noqa: E731
    set_of = lambda entry: (db.card(con, ref.card_ids[entry]) or {"set_code": None})["set_code"]  # noqa: E731
    card_of = lambda entry: (ref.card_ids[entry], set_of(entry))  # noqa: E731
    cuts: set[int] = set()
    if settings.pile_trace:  # duas cartas iguais em sequência: a de cima saiu e a de baixo, igual, ficou à vista
        cuts = pile.trace_cuts(settings, info, pile.trace_windows(records, quad, art, fps), quad, card_of, fps, GRID_SHORT_SIDE,
                               GRID_FEATURES, progress)
    piled = pile.segment(records, fps, art, quad, MIN_INLIERS, weak_events, same_name, cuts)
    piled = pile.merge_phantoms(piled, records, quad, art, fps, cuts)  # a carta que foi e voltou não conta duas vezes
    if holes_out is not None and settings.pile_holes:  # o que passou entre duas cartas sem firmar: o título e a reconferência
        holes_out += pile.inspect_holes(settings, info, con, game, records, piled, quad, card_of, set_codes, fps, GRID_SHORT_SIDE,
                                        GRID_FEATURES, progress)
    return piled, set_codes, ref, base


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
    holes_found: list[dict] = field(default_factory=list)  # o que os buracos da pilha revelaram (`pile.inspect_holes`)
    hole_unsure: list[dict] = field(default_factory=list)
    cards: list[dict] = field(default_factory=list)
    extra_crops: dict = field(default_factory=dict)  # uid → recortes de outros quadros da carta (o rodapé lê quando o melhor não diz nada)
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


def _frames(s: Scan) -> None:
    """Cada quadro casado com o índice: a foto num quadro só; o vídeo com um índice só no processo principal
    (`shared_scan_index`, os processos só fazem o SIFT) ou com um índice por processo."""
    settings, info, fps, progress = s.settings, s.info, s.fps, s.progress
    expected = int(info.duration * fps) + 1
    if s.still is not None:  # um quadro só: no próprio processo, sem o pool
        progress(0.8, "Lendo as cartas da foto")
        _init_worker(str(settings.root), s.set_codes, s.per_card, grid=True, cards=PHOTO_CANDIDATES, full=s.full, photo=True)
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
                lambda n: progress(0.1 + 0.9 * n / expected, f"Analisando frames ({n}/{expected})"))
        finally:
            cv2.setNumThreads(threads)
        del matcher
        return
    records: list[dict] = []
    pending: deque = deque()
    with ProcessPoolExecutor(s.workers, spawn, _init_worker, (str(settings.root), s.set_codes, s.per_card, s.grid, GRID_CARDS, s.full)) as ex:
        frames = read_frames(info, GRID_SHORT_SIDE if s.grid else ANALYSIS_SHORT_SIDE, fps=fps)
        for job in enumerate(track.with_pans(frames, s.pans) if s.tracking else frames):
            pending.append(ex.submit(_analyze, job))
            while len(pending) >= s.workers * 3 or (pending and pending[0].done()):  # limita frames em memória
                records.append(pending.popleft().result())
                progress(0.1 + 0.9 * len(records) / expected, f"Analisando frames ({len(records)}/{expected})")
        while pending:
            records.append(pending.popleft().result())
            progress(0.1 + 0.9 * len(records) / expected, f"Analisando frames ({len(records)}/{expected})")
    s.records = records


def _events(s: Scan) -> None:
    """As cópias, pelo jeito de gravar: o rastro pela posição na mesa (a câmera passeando, `track.py`), a foto, a página do
    fichário ou a sequência do booster."""
    s.con = db.connect(s.settings.db_path)
    if s.pans:
        for rec in s.records:
            rec["pan"] = s.pans.get(rec["i"], (0.0, 0.0))
        s.events = _track_events(s.con, s.records, s.fps, s.ref, s.weak_events)
    elif s.still is not None:
        s.events = _photo_events(s.records[0], s.key)
    elif s.grid:
        s.events = _segment_grid(s.records, s.fps, s.key, s.weak_events, glimpses=s.mode == "fichario",
                                 art=lambda card: int(s.ref.groups[card]))
    else:
        s.events = _segment(s.records, s.fps, s.key)


def _is_pile(s: Scan) -> bool:
    return s.grid and s.still is None and (s.mode == "pilha" or (s.mode is None and s.settings.pile_mode))


def _pile_stage(s: Scan) -> None:
    """A pilha (`pile.py`): uma cópia por troca de carta, os quadros sem carta conferidos de novo, as iguais em sequência, as
    repetidas fantasma e os buracos. Sem pilha (o automático viu a câmera andar), as cópias ficam como estavam."""
    before = s.events
    s.events, s.set_codes, s.ref, s.base = _pile_events(s.settings, s.con, s.info, s.records, s.events, s.weak_events, s.ref, s.base,
                                                       s.set_codes, s.game, s.fps, s.progress, force=s.mode == "pilha",
                                                       holes_out=s.holes_found)
    s.piled = s.events is not before  # sem pilha, o `_pile_events` devolve os mesmos eventos


def _drop_tokens(s: Scan) -> None:
    """A ficha que vem no booster não é uma das cartas dele (nem conta no tamanho do booster)."""
    s.events = [ev for ev in s.events if db.card(s.con, s.ref.card_ids[ev["card"]])["rarity"] != games.TOKEN]


def _assemble(s: Scan) -> None:
    """Uma carta por cópia: o quadro do recorte, o idioma, os outros quadros (para o rodapé), as alternativas, o trecho em que
    ela aparece e onde estava."""
    settings, con, ref, fps, game, kind = s.settings, s.con, s.ref, s.fps, s.game, s.kind
    uid_of: dict[int, str] = {}  # id do evento → uid da carta (para `maybe_same_as`)
    for n, ev in enumerate(s.events):
        frames = ev["frames"]
        best = _best_frame(frames)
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
    (a holo com reflexo) entra pelo bolso, com o título e a comparação com a imagem oficial."""
    found = album.inspect(s.settings, s.con, s.info, s.records, s.fps, s.game, s.set_codes, {c["name"] for c in s.cards},
                          GRID_SHORT_SIDE, MIN_INLIERS, s.progress)
    cards, _ = _hole_items(s.con, found, s.fps, s.run_dir, prefix="b")
    if cards:
        s.cards = sorted(s.cards + cards, key=lambda c: c["t"])
        for n, c in enumerate(s.cards):
            c["slot"] = n + 1


def _hd_stage(s: Scan) -> None:
    """A foto do exemplar e o que o rodapé lê, com a resolução do vídeo (`_hd_crops`)."""
    _hd_crops(s.info, s.cards, s.run_dir, s.progress)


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


def _title_stage(s: Scan) -> None:
    """Magic: o nome pelo título lido (`titlename.py`): a carta que a imagem trocou por outra (a certa num set fora do scan,
    ou fora do catálogo) e, na pilha, as duas cartas que a imagem casou como uma. Antes do rodapé, que acerta a impressão da
    carta trocada."""
    indexed = lambda code: index_path(s.settings, code).exists()  # noqa: E731
    titlename.check(s.con, s.cards, s.run_dir, s.progress, s.set_codes, indexed)
    if s.piled and titlename.split(s.con, s.cards, s.info, s.run_dir, s.progress, s.set_codes, indexed):
        for n, c in enumerate(s.cards):
            c["slot"] = n + 1


def _footer_stage(s: Scan) -> None:
    """Magic: o rodapé (a impressão exata, a foil pela estrela), as cópias e a imagem quando ele não lê (`footer.py`)."""
    footer.apply(s.con, s.cards, s.run_dir, s.progress, extra=s.extra_crops, settings=s.settings)


def _booster_foils(s: Scan) -> None:
    """Lorcana: a foil de cada booster pela estrutura dele (`foil.assign_foils`)."""
    assign_foils(s.cards, s.pack_size, s.game)


def _rarity_foils(s: Scan) -> None:
    """Fora do booster: só as raridades que existem apenas em foil já entram como foil."""
    foil_only = games.get(s.game).foil_only
    for c in s.cards:
        if c["rarity"] in foil_only:
            c["foil"], c["foil_reason"] = True, "raridade"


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
        s.unsure = sorted(_weak_video_cards([ev for ev in s.weak_events if not inside(ev)], {c["card_id"] for c in s.cards}, s.card_of,
                                            s.fps, s.run_dir) + s.hole_unsure, key=lambda u: u["t"])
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
    (s.run_dir / "scan.json").write_text(json.dumps(s.result, indent=2, ensure_ascii=False))
    trail = [
        {"t": round(r["i"] / s.fps, 2), "matches": [{**m, "card": s.ref.card_ids[m["card"]]} for m in r["matches"]]}
        for r in s.records
    ]
    (s.run_dir / "track.json").write_text(json.dumps(trail))


@dataclass(frozen=True)
class Step:
    """Uma etapa do reconhecimento: o que faz, quando vale (`when`) e para quais jogos (`games`; None, os três)."""

    name: str
    run: Callable[[Scan], None]
    when: Callable[[Scan], bool] = lambda s: True
    games: frozenset[str] | None = None


# A receita do reconhecimento, na ordem. As etapas comuns valem para os três jogos e para todos os jeitos de gravar; as
# exclusivas dizem de quem são (o rodapé é de Magic; a foil pela estrutura do booster, de Lorcana) e quando entram (a pilha só
# no cadastro em vídeo gravado em pilha). Um algoritmo novo de um jogo entra aqui como uma etapa dele, sem `if` no meio das
# outras. `steps_for` diz quais etapas valem para uma combinação.
RECIPE: tuple[Step, ...] = (
    Step("os sets e o plano", _prepare),
    Step("os quadros casados com o índice", _frames),
    Step("as cópias pelo jeito de gravar", _events),
    Step("a pilha", _pile_stage, when=_is_pile),
    Step("a ficha do booster fora", _drop_tokens, when=lambda s: s.kind == "abertura"),
    Step("as cartas", _assemble),
    Step("a reconferência das fracas", _recheck_stage),
    Step("os buracos da pilha", _holes),
    Step("os bolsos vazios do álbum", _pockets, when=lambda s: s.mode == "fichario" and s.still is None),
    Step("o recorte na resolução do vídeo", _hd_stage, when=lambda s: s.still is None and s.settings.hd_crops),
    Step("o nome pelo título", _title_stage, when=lambda s: s.settings.footer_ocr, games=frozenset({"magic"})),
    Step("o rodapé (impressão, foil e idioma)", _footer_stage, when=lambda s: s.settings.footer_ocr, games=frozenset({"magic"})),
    Step("o idioma pelas palavras fixas", _pokemon_lang, when=lambda s: s.settings.footer_ocr, games=frozenset({"pokemon"})),
    Step("a foil pela estrutura do booster", _booster_foils, when=lambda s: s.kind == "abertura", games=frozenset({"lorcana"})),
    Step("a foil pela raridade", _rarity_foils, when=lambda s: s.kind != "abertura"),
    Step("o fim de cada carta", _ends),
    Step("o que conferir", _unsure_stage),
    Step("o scan.json", _write),
)


def _applies(step: Step, s: Scan) -> bool:
    return (step.games is None or s.game in step.games) and step.when(s)


def steps_for(settings: Settings, game: str, kind: str, mode: str | None = None, photo: bool = False) -> list[str]:
    """As etapas da receita que valem para um jogo, um tipo de pipeline e um jeito de gravar (para conferir e documentar)."""
    s = Scan(settings, Path("."), Path("."), lambda *a: None, kind, game, mode, grid=kind == "cadastro",
             still=np.zeros((1, 1, 3), np.uint8) if photo else None)
    return [step.name for step in RECIPE if _applies(step, s)]


def scan_video(
    settings: Settings, video: Path, run_dir: Path, set_codes: list[str] | None, progress: Progress,
    kind: str = "abertura", game: str = "lorcana", extra_sets: list[str] | None = None, skip_sets: list[str] | None = None,
    detected: dict | None = None, mode: str | None = None,
) -> dict:
    """Identifica as cartas do vídeo; grava `scan.json`, `track.json` e `crops/` em `run_dir`, pelas etapas de `RECIPE`.

    Numa abertura as cartas são agrupadas em boosters e a foil é deduzida pela estrutura do booster (Lorcana);
    num cadastro não há booster: só as raridades que existem apenas em foil já entram como foil. Quando o set tem as
    imagens em inglês e em português, a carta é uma só e o idioma da cópia é o da imagem que casou melhor.

    `mode` é como o cadastro em vídeo foi gravado, escolhido pela pessoa (`VIDEO_MODES`); sem ele (automático) o scan decide:
    rastreio pela mesa e, se as cartas ficaram no mesmo lugar com a câmera parada, o modo pilha.
    """
    s = Scan(settings, video, run_dir, progress, kind, game, mode, hint=set_codes, extra_sets=extra_sets, skip_sets=skip_sets,
             detected=detected)
    for step in RECIPE:
        if _applies(step, s):
            step.run(s)
    return s.result
