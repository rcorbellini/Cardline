"""Cadastro de uma pilha: as cartas são viradas uma a uma sobre o mesmo lugar do vídeo (uma pilha de cartas na mesa, a de
cima à vista), em vez de ficarem lado a lado numa página de fichário.

O segmentador de página (`scan._segment_grid`) junta a mesma carta que reaparece em até 3 s numa cópia só. Na pilha isso
junta cópias de verdade (cinco Mountain viradas em sequência saíram como uma, de 51 quadros), e a carta que o índice leve
não enxerga (foil com brilho, virada rápido) some. Aqui:

* a pilha é detectada pelos lugares das cartas já achadas (quase todas no mesmo lugar do quadro);
* a cópia muda quando outra carta firma no lugar, e a mesma carta só continua se voltar logo (`MERGE_GAP_S`);
* os quadros sem carta firme são conferidos de novo: o lugar da pilha é endireitado e casado com o índice COMPLETO de cada
  set (o do vídeo é leve, e a carta com brilho perde a arte e sobra a moldura).
"""

from __future__ import annotations

from collections.abc import Callable

import cv2
import numpy as np

MAX_PAN = 1.0  # a câmera passeou mais que isso (larguras do quadro, `track.travel`): é a mesa, não uma pilha
MIN_CARDS = 8  # cartas achadas para falar em pilha
SHARE = 0.7  # fração delas no mesmo lugar do quadro
SAME_PLACE = 0.5  # IoU das caixas para ser "o mesmo lugar"
ON_PILE = 0.3  # IoU mínimo de um match com o lugar da pilha para contar como a carta de cima
MERGE_GAP_S = 0.3  # a mesma carta que volta em até isso (sem outra no meio) é a mesma cópia
MAX_PAUSE_S = 1.5  # ...e em até isso, se for a mesma ilustração (a mão cobriu a carta, o reconhecimento alternou de impressão)
SAME_LOOK = 40  # pontos entre os recortes de duas cópias de mesmo nome para serem a mesma ilustração
MIN_RUN_S = 0.3  # tempo à vista para a cópia valer (a carta de passagem, ao virar, não conta)
RECOVER_EVERY = 2  # quadros conferidos de novo: 1 a cada tantos dos que ficaram sem carta firme
RECOVER_MIN = 20  # pontos no índice completo para uma carta achada de novo valer sozinha
MORE_MIN = 25  # pontos para valer uma carta achada num set que o scan não olhava (são muitos sets: mais exigente)
RECOVER_PAIR = 13  # ...ou estes, se o quadro conferido vizinho achou a mesma carta com pelo menos isso
SET_BUDGET = 3_000_000  # descritores por set no índice de conferência (~1,5 GB): um set enorme (The List, 5,7 mil cartas) fica com menos pontos por carta
MIN_PER_CARD = 200
WORKER_BYTES = 3_500_000_000  # memória de cada processo da conferência (o índice completo de um set, no teto de `SET_BUDGET`)
CROP = (420, 588)  # tamanho do lugar da pilha endireitado (largura, altura)
BLUR_KEEP = 0.25  # o quadro conferido de novo precisa ter pelo menos esta fração da nitidez mediana das cartas firmes


def _bbox(quad) -> tuple[float, float, float, float]:
    q = np.asarray(quad, np.float32)
    return float(q[:, 0].min()), float(q[:, 1].min()), float(q[:, 0].max()), float(q[:, 1].max())


def iou(a, b) -> float:
    """Sobreposição das caixas de dois quadriláteros (normalizados)."""
    ax0, ay0, ax1, ay1 = _bbox(a)
    bx0, by0, bx1, by1 = _bbox(b)
    w, h = min(ax1, bx1) - max(ax0, bx0), min(ay1, by1) - max(ay0, by0)
    if w <= 0 or h <= 0:
        return 0.0
    inter = w * h
    return inter / ((ax1 - ax0) * (ay1 - ay0) + (bx1 - bx0) * (by1 - by0) - inter)


def detect(events: list[dict], force: bool = False) -> list | None:
    """O lugar da pilha (quadrilátero normalizado), se as cartas achadas ficaram quase todas nele; senão None. Com `force`
    (a pessoa disse que é uma pilha), vale o lugar mediano de qualquer quantidade de cartas."""
    quads = [ev["frames"][len(ev["frames"]) // 2]["matches"][0]["quad"] for ev in events]
    if not quads or (len(quads) < MIN_CARDS and not force):
        return None
    median = np.median(np.float32(quads), axis=0).tolist()
    if force:
        return median
    share = sum(iou(q, median) >= SAME_PLACE for q in quads) / len(quads)
    return median if share >= SHARE else None


def labels(records: list[dict], quad, key: Callable[[int], object], firm: int) -> dict[int, tuple[object, dict]]:
    """A carta de cima em cada quadro: (identidade, match), a mais forte entre as que ocupam o lugar da pilha e firmam (`firm`
    pontos; as achadas de novo no índice completo, `RECOVER_MIN`, ou `RECOVER_PAIR` se o quadro conferido vizinho achou a
    mesma carta). Quadro sem carta firme fica de fora."""
    again: dict[int, tuple[object, int]] = {}  # quadro → (identidade, pontos) do que a reconferência achou
    for rec in records:
        for m in rec.get("grid", []):
            if m.get("recovered") and (rec["i"] not in again or m["inliers"] > again[rec["i"]][1]):
                again[rec["i"]] = (key(m["card"]), m["inliers"])

    def pair(i: int, m: dict) -> bool:
        return any(again.get(i + d, (None, 0))[0] == key(m["card"]) and again[i + d][1] >= RECOVER_PAIR
                   for d in (-RECOVER_EVERY, RECOVER_EVERY))

    out: dict[int, tuple[object, dict]] = {}
    for rec in records:
        on = []
        for m in rec.get("grid", []):
            if iou(m["quad"], quad) < ON_PILE:
                continue
            need = firm if not m.get("recovered") else RECOVER_PAIR if pair(rec["i"], m) else RECOVER_MIN
            if m["inliers"] >= need:
                on.append(m)
        if on:
            m = max(on, key=lambda m: m["inliers"])
            out[rec["i"]] = (key(m["card"]), m)
    return out


def segment(records: list[dict], fps: float, key: Callable[[int], object], quad, firm: int,
            weak: list | None = None, same_name: Callable[[int, int], bool] | None = None) -> list[dict]:
    """As cópias da pilha, no formato de `scan._segment_grid`. `key` é o grupo de arte da carta (reimpressões com a mesma
    imagem, e a mesma arte em outro idioma, são um grupo só). Uma cópia dura enquanto a mesma arte continua em cima; outra
    arte firmando no lugar abre a seguinte, mesmo de uma carta de mesmo nome (duas Mountain de artes diferentes viradas em
    sequência são duas cartas). A cópia de poucos quadros (ruído, ou a carta virando) é descartada.

    Duas cópias coladas da MESMA ilustração são uma só quando a pausa entre elas é curta (`MERGE_GAP_S`: o brilho) ou de até
    `MAX_PAUSE_S`: a mão cobrindo a carta, e o reconhecimento alternando entre as impressões dela (um Hill Giant da 7ª e da 8ª
    edição). Mesma ilustração = o mesmo grupo de arte ou, sendo a mesma carta (`same_name`) em grupos diferentes, os recortes
    casando forte entre si (`look_alike`). Não dá para separar, só pelo vídeo, duas cópias de mesma ilustração viradas
    uma sobre a outra de uma coberta pela mão: a posição não distingue (medido na #65), então vale a pausa.
    O `card` de cada cópia é a entrada do índice que mais pontuou nela."""
    runs: list[dict] = []
    cap = round(MERGE_GAP_S * fps)  # a falha curta (brilho, a mão) fica dentro da cópia
    for i, (art, m) in sorted(labels(records, quad, key, 8).items()):
        frame = {"i": i, "matches": [m], "crop": m["crop"], "sharpness": m["sharpness"]}
        if runs and runs[-1]["art"] == art and i - runs[-1]["frames"][-1]["i"] <= cap:
            runs[-1]["frames"].append(frame)
        else:
            runs.append({"art": art, "frames": [frame]})
    min_run = max(2, round(MIN_RUN_S * fps))
    firm_in = lambda run: max(f["matches"][0]["inliers"] for f in run["frames"]) >= firm  # noqa: E731
    best_frame = lambda run: max(run["frames"], key=lambda f: f["matches"][0]["inliers"])  # noqa: E731
    best = lambda run: best_frame(run)["matches"][0]["card"]  # noqa: E731
    if same_name is not None:
        runs = _join_printings(runs, same_name, best, cap, min_run)
    if weak is not None:  # parada à vista, mas sem firmar: para conferir
        weak += [{**run, "card": best(run)} for run in runs if seen(run) >= min_run and not firm_in(run)]
    runs = [run for run in runs if seen(run) >= min_run and firm_in(run)]
    long_ = round(MAX_PAUSE_S * fps)
    merged: list[dict] = []
    for run in runs:
        last = merged[-1] if merged else None
        ok = False
        if last:
            gap = run["frames"][0]["i"] - last["frames"][-1]["i"]
            if last["art"] == run["art"]:
                ok = gap <= long_
            elif same_name is not None and gap <= long_ and same_name(best(last), best(run)):
                ok = look_alike(best_frame(last)["crop"], best_frame(run)["crop"]) >= SAME_LOOK
        if ok:
            last["frames"] += run["frames"]
        else:
            merged.append(run)
    for run in merged:
        run["start"] = run["frames"][0]["i"]
        run["card"] = best(run)
    return merged


def seen(run: dict) -> int:
    """Os quadros em que a carta ficou à vista. O quadro achado na reconferência vale `RECOVER_EVERY`: só 1 a cada tantos
    é conferido, então ele responde também pelos vizinhos que ficaram sem conferir. Na #88, a Shared Animosity (de um set
    achado em "outros sets") firmou em 2 quadros conferidos, 0,4 s à vista, e caía no mínimo de 3 quadros."""
    return sum(RECOVER_EVERY if f["matches"][0].get("recovered") else 1 for f in run["frames"])


def _join_printings(runs: list[dict], same_name: Callable[[int, int], bool], best: Callable[[dict], int], cap: int,
                    min_run: int) -> list[dict]:
    """Pedaços colados da mesma carta em grupos de arte diferentes, com pelo menos um curto (`seen` abaixo de `min_run`),
    são um pedaço só. É o reconhecimento alternando quadro a quadro entre impressões: a carta da pilha é de um set que o
    scan não tem (o Path to Exile da NCC, na #88), e cada quadro casa com a MM3 ou com a TSR. Sozinho, nenhum pedaço chega a
    `min_run` e a carta some. Dois pedaços longos continuam separados (duas Mountain de artes diferentes, uma após a outra).
    O pedaço fica com a arte que somou mais quadros."""
    out: list[dict] = []
    for run in runs:
        last = out[-1] if out else None
        if (last and run["frames"][0]["i"] - last["frames"][-1]["i"] <= cap
                and min(seen(last), seen(run)) < min_run and same_name(best(last), best(run))):
            last["frames"] += run["frames"]
            last["count"][run["art"]] = last["count"].get(run["art"], 0) + len(run["frames"])
            last["art"] = max(last["count"], key=last["count"].get)
        else:
            out.append({**run, "count": {run["art"]: len(run["frames"])}})
    for run in out:
        del run["count"]
    return out


def look_alike(jpg_a, jpg_b) -> int:
    """Quantos pontos dois recortes (JPEG) da pilha casam entre si: a mesma ilustração casa dezenas, e duas ilustrações
    diferentes (duas Mountain de artes diferentes) quase nada."""
    sift = cv2.SIFT_create(nfeatures=1200)
    found = []
    for jpg in (jpg_a, jpg_b):
        gray = cv2.imdecode(np.asarray(jpg, np.uint8), cv2.IMREAD_GRAYSCALE)
        if gray is None:
            return 0
        gray = cv2.resize(gray, (300, 420), interpolation=cv2.INTER_AREA)
        # só a ilustração: a moldura, o texto e o símbolo de mana são iguais em cartas diferentes (duas Mountain de artes
        # diferentes casariam pela moldura)
        found.append(sift.detectAndCompute(gray[42:231, 21:279], None))
    (k1, d1), (k2, d2) = found
    if d1 is None or d2 is None or len(k1) < 8 or len(k2) < 8:
        return 0
    good = [m for m, n in cv2.BFMatcher().knnMatch(d1, d2, k=2) if m.distance < 0.75 * n.distance]
    if len(good) < 8:
        return len(good) // 2
    src = np.float32([k1[m.queryIdx].pt for m in good])
    dst = np.float32([k2[m.trainIdx].pt for m in good])
    _, mask = cv2.findHomography(src, dst, cv2.RANSAC, 6.0)
    return int(mask.sum()) if mask is not None else 0


def straighten(frame: np.ndarray, quad) -> np.ndarray:
    """O lugar da pilha no quadro, endireitado, em cinza."""
    h, w = frame.shape[:2]
    src = (np.float32(quad) * [w, h]).astype(np.float32)
    dst = np.float32([[0, 0], [CROP[0], 0], [CROP[0], CROP[1]], [0, CROP[1]]])
    return cv2.cvtColor(cv2.warpPerspective(frame, cv2.getPerspectiveTransform(src, dst), CROP), cv2.COLOR_RGB2GRAY)


def sharpness(gray: np.ndarray) -> float:
    return float(cv2.Laplacian(gray, cv2.CV_32F).var())


def mem_available() -> int:
    """A memória livre de agora (MemAvailable), em bytes; sem /proc, um palpite conservador. Uma reconstrução do índice HNSW
    (~8 GB) ou outra pipeline rodando ao mesmo tempo deixa menos processos de conferência, em vez de estourar a memória."""
    try:
        for line in open("/proc/meminfo"):
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) * 1024
    except OSError:
        pass
    return 8 << 30


def _search(root: str, codes: list[str], crops: list[np.ndarray], features: int):
    """No processo de trabalho: cada recorte contra o índice COMPLETO de cada set de `codes`, um set por vez. Devolve, por
    recorte, as melhores cartas [(pontos, card_id, idioma)]."""
    from pathlib import Path

    from .config import load_settings
    from .index import index_path, load_index
    from .matcher import Matcher

    cv2.setNumThreads(1)
    settings = load_settings(Path(root))
    best: list[list[tuple[int, str, str]]] = [[] for _ in crops]
    for code in codes:
        try:
            with np.load(index_path(settings, code)) as z:
                counts = z["counts"]
            per_card = None if counts.sum() <= SET_BUDGET else max(MIN_PER_CARD, SET_BUDGET // len(counts))
            # as árvores do FLANN saem iguais a cada vez, a CADA set: semeado uma vez por processo, o set dependia dos que o
            # processo montou antes, e o resultado, de quantos processos rodavam (na #88, com 3 em vez de 6, a The Misty
            # Mountains Cold virou The Brothers' War)
            cv2.setRNGSeed(0)
            matcher = Matcher(load_index(settings, [code], per_card=per_card), nfeatures=features)
        except (SystemExit, OSError):  # set sem índice
            continue
        for k, gray in enumerate(crops):
            best[k] += [(m.inliers, matcher.ref.card_ids[m.card], matcher.ref.lang(m.card)) for m in matcher.match(gray, candidates=2)]
        del matcher
    return [sorted(b, reverse=True)[:3] for b in best]


def _crops(settings, info, quad, wanted: set[int], fps: float, short_side: int, progress) -> tuple[list[int], list[np.ndarray], dict[int, np.ndarray]]:
    """O lugar da pilha endireitado nos quadros `wanted`: índices, os recortes em cinza e em cores."""
    from .video import read_frames

    crops: dict[int, np.ndarray] = {}
    color: dict[int, np.ndarray] = {}
    last = max(wanted)
    for i, frame in enumerate(read_frames(info, short_side, fps=fps)):
        if i in wanted:
            h, w = frame.shape[:2]
            src = (np.float32(quad) * [w, h]).astype(np.float32)
            dst = np.float32([[0, 0], [CROP[0], 0], [CROP[0], CROP[1]], [0, CROP[1]]])
            color[i] = cv2.warpPerspective(frame, cv2.getPerspectiveTransform(src, dst), CROP)
            crops[i] = cv2.cvtColor(color[i], cv2.COLOR_RGB2GRAY)
        if i >= last:
            break
        progress(0.05 * i / max(1, last), "Lendo os quadros sem carta")
    ids = sorted(crops)
    return ids, [crops[i] for i in ids], color


def _search_sets(settings, codes: list[str], gray: list[np.ndarray], features: int, workers: int, progress, message: str
                 ) -> list[list[tuple[int, str, str]]]:
    """Cada recorte contra o índice completo de `codes`, em vários processos: as melhores cartas por recorte."""
    import multiprocessing
    from concurrent.futures import ProcessPoolExecutor

    from .index import index_path

    def size(code: str) -> int:
        try:
            return index_path(settings, code).stat().st_size
        except OSError:
            return 0

    workers = max(1, min(workers, int(mem_available() // WORKER_BYTES)))  # cada processo carrega o índice de um set: ~3 GB
    ordered = sorted(codes, key=size, reverse=True)  # os grandes em processos diferentes
    parts = [ordered[k::workers] for k in range(workers) if ordered[k::workers]]
    results: list[list[list[tuple[int, str, str]]]] = []
    with ProcessPoolExecutor(len(parts), multiprocessing.get_context("spawn")) as ex:
        for n, part in enumerate(ex.map(_search, [str(settings.root)] * len(parts), parts, [gray] * len(parts), [features] * len(parts))):
            results.append(part)
            progress(0.05 + 0.9 * (n + 1) / len(parts), message)
    return [sorted((hit for part in results for hit in part[k]), reverse=True)[:3] for k in range(len(gray))]


def _attach(records: list[dict], ids: list[int], gray: list[np.ndarray], color: dict[int, np.ndarray], tops, quad,
            entry_of: Callable[[str], int | None], need: int) -> int:
    """A melhor carta de cada quadro conferido entra no registro dele como um match (`recovered`)."""
    by_i = {rec["i"]: rec for rec in records}
    found = 0
    for k, i in enumerate(ids):
        if not tops[k] or tops[k][0][0] < need:
            continue
        n, card_id, lang = tops[k][0]
        entry = entry_of(card_id)
        if entry is None:
            continue
        jpg = cv2.imencode(".jpg", cv2.cvtColor(color[i], cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 90])[1]
        by_i[i].setdefault("grid", []).append({"card": entry, "inliers": n, "quad": np.asarray(quad).round(4).tolist(), "crop": jpg,
                                               "sharpness": sharpness(gray[k]), "langs": {lang: n}, "recovered": True})
        found += 1
    return found


def recover(settings, info, records: list[dict], quad, labelled: set[int], set_codes: list[str], entry_of: Callable[[str], int | None],
            fps: float, short_side: int, features: int, progress: Callable[[float | None, str], None], workers: int = 4) -> int:
    """Confere de novo os quadros em que nenhuma carta firmou (a foil que perde a arte no índice leve, a carta virada rápido):
    o lugar da pilha é endireitado e casado com o índice completo de cada set. A carta achada entra no registro do quadro
    como um match (`recovered`), e `segment` decide se ela vale. Devolve quantos quadros ganharam carta."""
    todo = {rec["i"] for rec in records if rec["i"] not in labelled and rec["i"] % RECOVER_EVERY == 0}
    if not todo:
        return 0
    ids, gray, color = _crops(settings, info, quad, todo, fps, short_side, progress)
    tops = _search_sets(settings, set_codes, gray, features, workers, progress, "Conferindo os quadros sem carta com o índice completo")
    return _attach(records, ids, gray, color, tops, quad, entry_of, 8)


def discover_sets(settings, info, records: list[dict], quad, labelled: set[int], other_sets: list[str], card_set: Callable[[str], str | None],
                  fps: float, short_side: int, features: int, progress: Callable[[float | None, str], None], workers: int = 4
                  ) -> tuple[list[str], tuple]:
    """Para os quadros que continuam sem carta, procura nos sets que o scan NÃO estava olhando (a carta de um set que o
    reconhecimento dos sets não achou). Só vale o que casa com folga (`MORE_MIN` pontos). Devolve os sets onde algo foi achado
    e o que é preciso para guardar as cartas depois que o scan os incluir (`attach_found`)."""
    todo = {rec["i"] for rec in records if rec["i"] not in labelled and rec["i"] % RECOVER_EVERY == 0}
    if not todo or not other_sets:
        return [], ()
    ids, gray, color = _crops(settings, info, quad, todo, fps, short_side, progress)
    tops = _search_sets(settings, other_sets, gray, features, workers, progress, "Procurando em outros sets")
    tops = [[hit for hit in top if hit[0] >= MORE_MIN][:1] for top in tops]
    sets = sorted({card_set(hit[1]) for top in tops for hit in top if card_set(hit[1])})
    return sets, (ids, gray, color, tops, quad)


def attach_found(records: list[dict], found: tuple, entry_of: Callable[[str], int | None]) -> int:
    """Guarda as cartas achadas em outros sets (`discover_sets`), já com os sets no índice do scan."""
    if not found:
        return 0
    ids, gray, color, tops, quad = found
    return _attach(records, ids, gray, color, tops, quad, entry_of, MORE_MIN)
