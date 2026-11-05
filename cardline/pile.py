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

import math
from collections import deque
from collections.abc import Callable

import cv2
import numpy as np

from . import games, ocr
from .ocr import name_of, norm_name  # noqa: F401  (os buracos comparam o título lido com os nomes do catálogo)

MAX_PAN = 1.0  # a câmera passeou mais que isso (larguras do quadro, `track.travel`): é a mesa, não uma pilha
MIN_CARDS = 8  # cartas achadas para falar em pilha
SHARE = 0.7  # fração delas no mesmo lugar do quadro
SAME_PLACE = 0.5  # IoU das caixas para ser "o mesmo lugar"
ON_PILE = 0.3  # IoU mínimo de um match com o lugar da pilha para contar como a carta de cima
MERGE_GAP_S = 0.3  # a mesma carta que volta em até isso (sem outra no meio) é a mesma cópia
MAX_PAUSE_S = 1.5  # ...e em até isso, se for a mesma ilustração (a mão cobriu a carta, o reconhecimento alternou de impressão)
SAME_LOOK = 40  # pontos entre os recortes de duas cópias de mesmo nome para serem a mesma ilustração
MIN_RUN_S = 0.3  # tempo à vista para a cópia valer (a carta de passagem, ao virar, não conta)
SHORT_RUN_S = 0.2  # ...ou isso em quadros seguidos, se a carta firmou: tirada rápido, com o polegar em cima (o Clifftop Retreat da #88)
TRACE_AWAY = 0.12  # larguras de carta fora do lugar da pilha: a carta de cima está saindo...
TRACE_HOME = 0.08  # ...e no quadro seguinte a mesma arte está no lugar: é a carta de baixo, outra cópia
TRACE_JUMP = 0.12  # larguras de carta de um quadro para o seguinte: o salto de volta (a carta ajeitada volta ~0,04 por quadro)
TRACE_MIN = 7  # pontos de cada quadro do rastro (a carta saindo, borrada, lê pouco)
TRACE_LEAVE = 2  # quadros fora do lugar antes do salto: a carta saindo, não um quadro solto
TRACE_STAY = 3  # quadros no lugar depois do salto: a carta de baixo, parada
TRACE_DIP = 0.5  # o quadro com menos que isso dos pontos do vizinho mais forte (a troca, ou a mão por cima) é olhado de perto
TRACE_MARGIN = 2  # quadros do scan de cada lado da queda: a carta começa a sair antes dela
MOTION_SIDE = 270  # lado menor do quadro em que o movimento da pilha é medido (`motion`): a carta que sai mexe em metade do lugar
MOTION_DIFF = 25  # níveis de cinza de um quadro para o seguinte: o ponto mudou
MOTION_PEAK = 0.35  # fração do lugar da pilha que mudou de um quadro para o seguinte: a carta inteira se mexeu (a troca, ou a mão)
MOTION_JOIN_S = 0.35  # picos mais perto que isso são o mesmo movimento
MOTION_BEFORE_S = 1.0  # a mesma arte parada no lugar até isso antes do pico...
MOTION_AFTER_S = 0.8  # ...e até isso depois, firme (`MOTION_FIRM`) e no lugar: a carta de baixo, igual
MOTION_FIRM = 8
RHYTHM_PEAK = 0.30  # o pico do compasso: com o vídeo inteiro no ritmo, o puxão mais fraco também conta (na #162, 0,35 perdia 1 de 60)
RHYTHM_MIN = 12  # picos para falar em compasso
RHYTHM_BAND = (0.7, 1.4)  # o intervalo entre picos no compasso, em vezes a mediana...
RHYTHM_SHARE = 0.85  # ...em pelo menos esta fração dos intervalos: o vídeo tem compasso
RHYTHM_OFFBEAT = 0.6  # o pico a menos que isso do compasso do pico vizinho está fora do compasso
RHYTHM_EDGE = 0.25  # a ponta do trecho de um buraco a até isso do compasso de um pico começa ou acaba nele
LIKE_WEAK = 0.6  # a leitura fraca do título que ainda conta para a carta igual à vizinha (`_like_neighbor`)
RHYTHM_PIECE = 0.5  # o trecho entre dois picos com pelo menos isso do compasso é uma carta inteira
MOTION_AWAY = 0.15  # larguras de carta: no instante do pico, a arte lida só vale se estiver fora do lugar (a carta saindo)
HOLE_MIN_S = 0.4  # sem carta firme por isso, entre duas cartas da pilha, pode ser uma carta que o reconhecimento não viu
HOLE_FRAMES = 3  # os quadros mais nítidos do buraco: neles o título é lido e a carta candidata é conferida
TITLE_MIN = 0.85  # semelhança mínima do título lido com o nome (o reflexo da foil troca letras: "Fabled Dassage", 0,92)
TITLE_MARGIN = 0.1  # ...e a folga sobre o segundo nome mais parecido
TITLE_HINT = 0.8  # um título lido com menos que TITLE_MIN ainda vira sugestão a partir disso (0,7 trazia lixo: "ective inier" virava Scrivener)
HINT_MARGIN = 0.05  # ...com essa folga sobre o segundo nome
HOLE_SETS = 4  # sets conferidos por buraco no índice completo (os do scan primeiro)
HOLE_THREADS = 4  # trechos de buraco lidos do vídeo ao mesmo tempo (cada um é um ffmpeg que vai ao trecho dele)
IMAGE_HINT = 8  # pontos no índice leve para uma candidata virar sugestão sem confirmar no completo (5 trazia lixo)
LOOK_ALIKE_FRAMES = 3  # quadros de uma cópia longa com a arte da cópia curta vizinha entre as candidatas: é a mesma carta
HOLE_SPREAD = 0.2  # a altura (em fração da carta oficial, do 10º ao 90º percentil) que os pontos casados num buraco têm de cobrir
CHECK_MIN = 20  # pontos no índice completo para a carta candidata valer sozinha (a Path of Ancestry da #88: 45)
NAME_CHECK_MIN = 6  # pontos que confirmam a impressão de um nome lido no título (a Fabled Passage foil da #88: 10)
SUGGESTIONS = 5  # sugestões de uma carta não identificada, a mais provável primeiro
RECOVER_EVERY = 2  # quadros conferidos de novo: 1 a cada tantos dos que ficaram sem carta firme
RECOVER_MIN = 20  # pontos no índice completo para uma carta achada de novo valer sozinha
MORE_MIN = 25  # pontos para valer uma carta achada num set que o scan não olhava (são muitos sets: mais exigente)
NEAR = 2 * RECOVER_EVERY  # quadros: com os sets de cada recorte, a carta achada num recorte também é procurada nos vizinhos
RECOVER_PAIR = 13  # ...ou estes, se o quadro conferido vizinho achou a mesma carta com pelo menos isso
SET_BUDGET = 3_000_000  # descritores por set no índice de conferência (~1,5 GB): um set enorme (The List, 5,7 mil cartas) fica com menos pontos por carta
MIN_PER_CARD = 200
WORKER_BYTES = 3_500_000_000  # memória de cada processo da conferência (o índice completo de um set, no teto de `SET_BUDGET`)
TRACE_WORKERS = 4  # quantos sets as iguais em sequência seguem juntos (cada um no seu processo)
CROP = (420, 588)  # tamanho do lugar da pilha endireitado (largura, altura)
AT_HOME = 0.2  # larguras de carta do lugar da pilha: a carta está na pilha (a de passagem fica de lado, a mais de meia carta)
STILL = 0.05  # larguras de carta de um quadro para o seguinte: a carta está parada (a que passa na mão anda 0,1 a 0,3)
TRANSIT_JOIN_S = 1.0  # a carta em trânsito é a cópia de mesma arte que está a até isso dela
RETURN_S = 3.0  # a carta que volta ao lugar em até isso (com outra no meio) pode ser a mesma
COVERED_MIN = 5  # pontos da carta ainda vista no lugar enquanto a outra chega por cima: ela foi coberta, não saiu
COVERED_FRAMES = 4  # os primeiros quadros da carta que chega, em que a de baixo ainda aparece
RETURN_PLACE = 0.15  # larguras de carta entre onde a carta estava e onde voltou, para a volta ambígua ser marcada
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
            weak: list | None = None, same_name: Callable[[int, int], bool] | None = None,
            cuts: set[int] | frozenset[int] = frozenset()) -> list[dict]:
    """As cópias da pilha, no formato de `scan._segment_grid`. `key` é o grupo de arte da carta (reimpressões com a mesma
    imagem, e a mesma arte em outro idioma, são um grupo só). Uma cópia dura enquanto a mesma arte continua em cima; outra
    arte firmando no lugar abre a seguinte, mesmo de uma carta de mesmo nome (duas Mountain de artes diferentes viradas em
    sequência são duas cartas). A cópia de poucos quadros (ruído, ou a carta virando) é descartada.

    Duas cópias coladas da MESMA ilustração são uma só quando a pausa entre elas é curta (`MERGE_GAP_S`: o brilho) ou de até
    `MAX_PAUSE_S`: a mão cobrindo a carta, e o reconhecimento alternando entre as impressões dela (um Hill Giant da 7ª e da 8ª
    edição). Mesma ilustração = o mesmo grupo de arte ou, sendo a mesma carta (`same_name`) em grupos diferentes, os recortes
    casando forte entre si (`look_alike`). Não dá para separar, só pelo vídeo, duas cópias de mesma ilustração viradas
    uma sobre a outra de uma coberta pela mão: a posição não distingue (medido na #65), então vale a pausa. A não ser pelo
    rastro: `cuts` são os quadros em que a carta de cima saiu e a de baixo, igual, ficou à vista (`trace_cuts`), e ali a
    cópia muda mesmo sem outra arte no meio.
    O `card` de cada cópia é a entrada do índice que mais pontuou nela."""
    runs: list[dict] = []
    cap = round(MERGE_GAP_S * fps)  # a falha curta (brilho, a mão) fica dentro da cópia
    cut_between = lambda a, b: any(a < c <= b for c in cuts)  # noqa: E731
    for i, (art, m) in sorted(labels(records, quad, key, 8).items()):
        frame = {"i": i, "matches": [m], "crop": m["crop"], "sharpness": m["sharpness"]}
        last = runs[-1] if runs else None
        cut = last is not None and last["art"] == art and cut_between(last["frames"][-1]["i"], i)
        if last and last["art"] == art and i - last["frames"][-1]["i"] <= cap and not cut:
            last["frames"].append(frame)
        else:
            runs.append({"art": art, "frames": [frame], "cut": cut})
    min_run = max(2, round(MIN_RUN_S * fps))
    min_short = max(2, round(SHORT_RUN_S * fps))
    firm_in = lambda run: max(f["matches"][0]["inliers"] for f in run["frames"]) >= firm  # noqa: E731
    best_frame = lambda run: max(run["frames"], key=lambda f: f["matches"][0]["inliers"])  # noqa: E731
    best = lambda run: best_frame(run)["matches"][0]["card"]  # noqa: E731
    if same_name is not None:
        runs = _join_printings(runs, same_name, best, cap, min_run)
    if weak is not None:  # parada à vista, mas sem firmar: para conferir
        weak += [{**run, "card": best(run)} for run in runs if seen(run) >= min_run and not firm_in(run)]
    # a carta firme parada pouco tempo vale com menos quadros, desde que seguidos: a que passa borrada (ao virar, saindo) lê em
    # quadros soltos
    short = lambda run: len(run["frames"]) >= min_short and run["frames"][-1]["i"] - run["frames"][0]["i"] == len(run["frames"]) - 1  # noqa: E731
    runs = [run for run in runs if (seen(run) >= min_run or short(run)) and firm_in(run)]
    runs = _drop_look_alikes(runs, records, key, cap, min_run)
    long_ = round(MAX_PAUSE_S * fps)
    merged: list[dict] = []
    for run in runs:
        last = merged[-1] if merged else None
        ok = False
        if last and not run["cut"]:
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


def _drop_look_alikes(runs: list[dict], records: list[dict], key: Callable[[int], object], cap: int, min_run: int) -> list[dict]:
    """A cópia curta (que só vale por firmar em quadros seguidos) colada a uma cópia longa em cujos quadros a arte dela já
    aparecia entre as candidatas (`LOOK_ALIKE_FRAMES` quadros ou mais) é a carta longa vista de novo, não outra carta: na
    #125, o Air Balloon de arte inteira era a segunda ou a terceira candidata em 4 quadros da Future Booster Energy Capsule e
    firmou nos 2 quadros em que ela saía."""
    arts = {rec["i"]: {key(m["card"]) for m in rec.get("matches", [])} for rec in records}
    out = []
    for n, run in enumerate(runs):
        if seen(run) < min_run:
            near = [r for r in runs[max(0, n - 1):n] + runs[n + 1:n + 2]
                    if seen(r) >= min_run and min(abs(run["frames"][0]["i"] - r["frames"][-1]["i"]),
                                                  abs(r["frames"][0]["i"] - run["frames"][-1]["i"])) <= cap]
            if any(sum(run["art"] in arts.get(f["i"], ()) for f in r["frames"]) >= LOOK_ALIKE_FRAMES for r in near):
                continue
        out.append(run)
    return out


def merge_phantoms(runs: list[dict], records: list[dict], quad, key: Callable[[int], object], fps: float,
                   cuts: set[int] | frozenset[int] = frozenset()) -> list[dict]:
    """As repetidas fantasma da pilha: a carta que "foi e voltou" contava duas vezes. Só junta com prova física, para não perder a
    cópia de verdade (duas Mountain iguais seguidas são do rastro, `trace_cuts`, e ficam):

    * a carta em trânsito (nunca parada no lugar da pilha), com uma cópia de mesma arte a até `TRANSIT_JOIN_S`, é essa cópia: a
      Reprieve da #88 saiu girando, voltou por cima na mão, e partia em duas a Legion Leadership que estava embaixo;
    * a carta que outra cobriu ao chegar e que volta ao lugar: enquanto a de cima chegava, a de baixo ainda aparecia no lugar
      (`COVERED_MIN` pontos), então ela não saiu (a Seize the Day da #88, com a Sundering Eruption passando por cima, de lado).

    A volta sem essa prova (outra carta mostrada por cima e tirada, e a de antes de novo no mesmo lugar, em até `RETURN_S`) não
    se separa de uma segunda cópia revelada no mesmo lugar: a cópia fica, marcada com `maybe_same` (a cópia anterior), para a
    pessoa conferir. Se a anterior saiu andando à vista (os últimos quadros dela indo embora do lugar), a de agora é outra cópia
    e não leva a marca. Devolve as cópias, na ordem."""
    home, width = _center(quad), _width(quad)
    pos = lambda f: _center(f["matches"][0]["quad"])  # noqa: E731
    away = lambda c: float(np.linalg.norm(c - home)) / width  # noqa: E731

    def still(run: dict) -> bool:
        fr = run["frames"]
        return any(fr[k]["i"] - fr[k - 1]["i"] == 1 and away(pos(fr[k])) < AT_HOME
                   and float(np.linalg.norm(pos(fr[k]) - pos(fr[k - 1]))) / width < STILL for k in range(1, len(fr)))

    def left(run: dict) -> bool:
        """A carta saiu andando à vista: num dos últimos quadros, fora do lugar e em movimento."""
        fr = run["frames"][-3:]
        return any(fr[k]["i"] - fr[k - 1]["i"] == 1 and away(pos(fr[k])) >= AT_HOME
                   and float(np.linalg.norm(pos(fr[k]) - pos(fr[k - 1]))) / width >= STILL for k in range(1, len(fr)))

    def rest(run: dict) -> np.ndarray:
        """Onde a carta ficou parada no lugar da pilha (a mediana dos quadros no lugar)."""
        at = [pos(f) for f in run["frames"] if away(pos(f)) < AT_HOME] or [pos(f) for f in run["frames"]]
        return np.median(at, axis=0)

    first = lambda run: run["frames"][0]["i"]  # noqa: E731
    last = lambda run: run["frames"][-1]["i"]  # noqa: E731
    cut_between = lambda a, b: any(a < c <= b for c in cuts)  # noqa: E731
    out = list(runs)
    # 1. a carta em trânsito é a cópia de mesma arte vizinha
    join = round(TRANSIT_JOIN_S * fps)
    for run in [r for r in out if not still(r)]:
        near = [r for r in out if r is not run and r["art"] == run["art"] and still(r)
                and min(abs(first(run) - last(r)), abs(first(r) - last(run))) <= join]
        if near:
            out.remove(run)
    # 2. e 3. a carta que volta: coberta (junta) ou sem prova (marca)
    by_frame = {rec["i"]: rec for rec in records}
    reach = round(RETURN_S * fps)
    merged: list[dict] = []
    for run in out:
        back = next((k for k in range(len(merged) - 1, max(-1, len(merged) - 3), -1) if merged[k]["art"] == run["art"]), None)
        if back is None or first(run) - last(merged[back]) > reach or cut_between(last(merged[back]), first(run)):
            merged.append(run)
            continue
        prev = merged[back]
        between = merged[back + 1:]
        if not between:  # a mesma arte de novo, sem outra no meio: a pausa curta já foi juntada em `segment`
            if first(run) - last(prev) <= round(MAX_PAUSE_S * fps):
                prev["frames"] += run["frames"]
                continue
            merged.append(run)
            continue
        arriving = [i for i in range(last(prev) + 1, first(between[0]) + COVERED_FRAMES) if i in by_frame]
        covered = any(key(m["card"]) == run["art"] and m["inliers"] >= COVERED_MIN and away(_center(m["quad"])) < AT_HOME
                      for i in arriving for m in by_frame[i].get("grid", []))
        if covered:
            prev["frames"] += run["frames"]
            continue
        if (len(between) == 1 and not left(prev)
                and float(np.linalg.norm(rest(run) - rest(prev))) / width < RETURN_PLACE):
            run["maybe_same"] = prev
        merged.append(run)
    for run in merged:
        run["frames"].sort(key=lambda f: f["i"])
        run["start"] = run["frames"][0]["i"]
        run["card"] = max(run["frames"], key=lambda f: f["matches"][0]["inliers"])["matches"][0]["card"]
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
        if (last and not run.get("cut") and run["frames"][0]["i"] - last["frames"][-1]["i"] <= cap
                and min(seen(last), seen(run)) < min_run and same_name(best(last), best(run))):
            last["frames"] += run["frames"]
            last["count"][run["art"]] = last["count"].get(run["art"], 0) + len(run["frames"])
            last["art"] = max(last["count"], key=last["count"].get)
        else:
            out.append({**run, "count": {run["art"]: len(run["frames"])}})
    for run in out:
        del run["count"]
    return out


def _center(quad) -> np.ndarray:
    return np.asarray(quad, np.float32).mean(axis=0)


def _width(quad) -> float:
    q = np.asarray(quad, np.float32)
    return float(np.linalg.norm(q[1] - q[0])) or 1e-3


def trace_windows(records: list[dict], quad, key: Callable[[int], object], fps: float) -> list[dict]:
    """Os trechos em que a carta de cima pode ter saído e deixado à vista outra igual: dentro de um pedaço da mesma arte, um
    quadro que lê bem menos que o vizinho mais forte (`TRACE_DIP`) ou um quadro sem carta. Pode ser a troca de carta ou a mão
    por cima: `trace_cuts` olha cada trecho na taxa cheia do vídeo para saber qual foi. Cada trecho traz o primeiro e o último
    quadro (do scan), a entrada do índice que mais pontuou no pedaço e o lugar e a largura da carta parada (as medianas do
    pedaço, em fração do quadro). O pedaço vai até onde `segment` junta a mesma arte (a pausa de até `MAX_PAUSE_S`): as duas
    Iron Valiant seguidas da #125 tinham falhas de 0,4 s na troca, eram três pedaços aqui (nenhum com queda dentro) e uma
    cópia só lá."""
    cap = round(MAX_PAUSE_S * fps)
    runs: list[list[tuple[int, object, dict]]] = []
    for i, (art, m) in sorted(labels(records, quad, key, 8).items()):
        if runs and runs[-1][-1][1] == art and i - runs[-1][-1][0] <= cap:
            runs[-1].append((i, art, m))
        else:
            runs.append([(i, art, m)])
    out = []
    for run in runs:
        spans: list[list[int]] = []
        for k in range(TRACE_MARGIN, len(run) - TRACE_MARGIN):
            i, _, m = run[k]
            if m["inliers"] < TRACE_DIP * max(run[k - 1][2]["inliers"], run[k + 1][2]["inliers"]) or i - run[k - 1][0] > 1:
                lo, hi = run[k - TRACE_MARGIN][0], run[k + TRACE_MARGIN][0]
                if spans and lo <= spans[-1][1]:
                    spans[-1][1] = max(spans[-1][1], hi)
                else:
                    spans.append([lo, hi])
        if spans:
            entry = max(run, key=lambda f: f[2]["inliers"])[2]["card"]
            home = np.median([_center(m["quad"]) for _, _, m in run], axis=0).tolist()
            width = float(np.median([_width(m["quad"]) for _, _, m in run]))
            out += [{"start": lo, "end": hi, "entry": entry, "home": home, "width": width} for lo, hi in spans]
    return out


def jump_back(track: list[tuple[float, object, float, int]], home, width: float, frame_s: float) -> list[float]:
    """Os instantes em que a carta de cima saiu e a de baixo, com a mesma arte, ficou à vista. `track` é a carta quadro a
    quadro, na taxa cheia do vídeo: (instante, centro, largura, pontos). A carta estava fora do lugar da pilha (`TRACE_AWAY`)
    por `TRACE_LEAVE` quadros e, no quadro seguinte, está no lugar (`TRACE_HOME`, num salto de `TRACE_JUMP`) e fica
    (`TRACE_STAY`). Uma carta não
    salta de volta em um quadro: a mão por cima não a tira do lugar, e a carta ajeitada volta aos poucos. Medido na #88: as
    três trocas de Mountain iguais, nos instantes certos, e nenhum corte em seis cartas com a mão por cima, ajeitadas ou
    saindo da pilha."""
    good = [(t, np.asarray(c, np.float32)) for t, c, _, n in track if n >= TRACE_MIN]
    dist = [float(np.linalg.norm(c - np.asarray(home, np.float32))) / width for _, c in good]
    out = []
    for k in range(TRACE_LEAVE, len(good) - TRACE_STAY + 1):
        if good[k][0] - good[k - 1][0] > 2.5 * frame_s:  # o salto é de um quadro para o seguinte
            continue
        if float(np.linalg.norm(good[k][1] - good[k - 1][1])) / width < TRACE_JUMP:
            continue  # voltou aos poucos: a carta ajeitada
        if dist[k - 1] < TRACE_AWAY or any(d < TRACE_AWAY / 2 for d in dist[k - TRACE_LEAVE:k]):
            continue  # vinha de fora do lugar: a carta saindo, não um quadro solto
        if any(d > TRACE_HOME for d in dist[k:k + TRACE_STAY]):
            continue  # e fica no lugar
        out.append(good[k][0])
    return out


def motion(info, quad, progress: Callable[[float | None, str], None] | None = None) -> list[tuple[float, float]]:
    """O quanto o lugar da pilha muda de um quadro para o seguinte, na taxa cheia do vídeo: (instante, fração do lugar que
    mudou mais de `MOTION_DIFF` níveis). A carta de cima saindo num puxão (a #162: borrada, ~0,1 s) mexe na metade do lugar ou
    mais; a mão parada por cima, quase nada."""
    from .video import read_frames

    q = np.asarray(quad, np.float32)
    out: list[tuple[float, float]] = []
    prev = None
    total = max(1, int(info.duration * info.fps))
    for j, frame in enumerate(read_frames(info, MOTION_SIDE)):
        h, w = frame.shape[:2]
        x0, y0 = np.clip((q.min(axis=0) * [w, h]).astype(int), 0, None)
        x1, y1 = np.minimum((q.max(axis=0) * [w, h]).astype(int), [w, h])
        gray = cv2.GaussianBlur(cv2.cvtColor(frame[y0:y1, x0:x1], cv2.COLOR_RGB2GRAY), (5, 5), 0).astype(np.int16)
        if prev is not None and prev.shape == gray.shape and gray.size:
            out.append((j / info.fps, float((np.abs(gray - prev) > MOTION_DIFF).mean())))
        prev = gray
        if progress is not None and j % 60 == 0:
            progress(min(1.0, j / total), "Medindo o movimento na pilha")
    return out


def motion_peaks(changes: list[tuple[float, float]], level: float = MOTION_PEAK, at_max: bool = False) -> list[float]:
    """Os instantes em que a carta inteira se mexeu: o primeiro quadro de cada movimento acima de `level` (os quadros a até
    `MOTION_JOIN_S` um do outro são o mesmo movimento) ou, com `at_max`, o quadro em que ele foi maior: o instante da troca (o
    começo do movimento pode ser a mão se preparando, e o corte caía 0,4 s antes da troca, com a carta saindo virando outra)."""
    groups: list[list[tuple[float, float]]] = []
    last = -1e9
    for t, f in changes:
        if f >= level:
            if t - last > MOTION_JOIN_S:
                groups.append([])
            groups[-1].append((t, f))
            last = t
    return [max(g, key=lambda tf: tf[1])[0] if at_max else g[0][0] for g in groups]


def motion_cuts(records: list[dict], quad, key: Callable[[int], object], fps: float, peaks: list[float]) -> set[int]:
    """Os quadros (do scan) em que começa outra cópia da mesma arte, pelo movimento: num pico (`motion_peaks`), a mesma arte
    estava parada no lugar da pilha antes (`MOTION_BEFORE_S`), está firme no lugar depois (`MOTION_AFTER_S`) e, no quadro do
    scan mais perto do pico, não se lê no lugar (só saindo, a `MOTION_AWAY` ou mais). É a carta de cima saindo num puxão e a
    de baixo, igual, à vista: na #162 (um deck de Lorcana, 4 cópias seguidas de quase todas as cartas, ~1,1 s por carta) o
    rastro (`jump_back`) via 1 de ~42 trocas, porque a carta que sai fica 3 ou 4 quadros borrada e a pilha anda na mão.

    A mão mexendo por cima de uma carta também dá pico, mas a carta continua lida no lugar: medido nas pilhas da bancada
    (#88, #92 e #105), nenhum corte nas cartas de uma cópia só."""
    labelled = labels(records, quad, key, MOTION_FIRM)
    frames = sorted(labelled)
    home, width = _center(quad), _width(quad)
    away = lambda m: float(np.linalg.norm(_center(m["quad"]) - home)) / width  # noqa: E731
    cuts: set[int] = set()
    for t in peaks:
        at = t * fps
        before = [i for i in frames if at - MOTION_BEFORE_S * fps <= i < at and away(labelled[i][1]) <= AT_HOME]
        after = [i for i in frames if at < i <= at + MOTION_AFTER_S * fps]
        if not before or not after:
            continue
        art = labelled[before[-1]][0]
        if any(labelled[i][0] != art for i in frames if before[-1] < i <= after[-1]):
            continue  # outra arte no meio: a troca já aparece
        if not any(away(labelled[i][1]) <= AT_HOME and labelled[i][1]["inliers"] >= MOTION_FIRM for i in after):
            continue
        if any(abs(i - at) <= 0.5 and away(labelled[i][1]) < MOTION_AWAY for i in frames):
            continue  # lida no lugar no instante do movimento: a mão por cima, a carta ficou
        cuts.add(math.ceil(at - 1e-6))
    return cuts


def rhythm(peaks: list[float]) -> float | None:
    """O compasso do vídeo (s), quando a pessoa vira as cartas num ritmo: `RHYTHM_SHARE` ou mais dos intervalos entre picos de
    movimento ficam entre `RHYTHM_BAND` vezes a mediana. Aí cada pico é uma troca de carta. Medido: a #162 (um puxão a cada
    1,1 s) tem 98% dos intervalos no compasso; as pilhas de Magic e de Pokémon da bancada (#88, #92, #105, #125), de 50 a 64%
    (a mão ajeitando, a carta mostrada por mais tempo). None: sem compasso, os picos só cortam com a prova de `motion_cuts`."""
    if len(peaks) < RHYTHM_MIN:
        return None
    gaps = np.diff(np.asarray(peaks, np.float64))
    beat = float(np.median(gaps))
    inside = float(np.mean((gaps >= RHYTHM_BAND[0] * beat) & (gaps <= RHYTHM_BAND[1] * beat)))
    return beat if beat > 0 and inside >= RHYTHM_SHARE else None


def on_beat(peaks: list[float], beat: float) -> list[float]:
    """Os picos no compasso: a pelo menos `RHYTHM_OFFBEAT` do compasso do pico de antes e do de depois (o pico fora do compasso
    é a mão ajeitando, não uma troca)."""
    out = []
    for k, t in enumerate(peaks):
        prev = t - peaks[k - 1] if k > 0 else beat
        nxt = peaks[k + 1] - t if k + 1 < len(peaks) else beat
        if min(prev, nxt) >= RHYTHM_OFFBEAT * beat:
            out.append(t)
    return out


def _with_version(read: tuple | None, full: tuple | None) -> tuple | None:
    """O título lido (nome, semelhança, folga) com a versão no fim, quando o nome e a versão foram lidos juntos com firmeza: aí
    vale a leitura deles, que são duas linhas da carta (o nome sozinho pode ser outra carta com o nome parecido)."""
    if full and full[1] >= TITLE_MIN and full[2] >= TITLE_MARGIN:
        name, _, version = full[0].partition("\x1f")
        return (name, full[1], full[2], version)
    return read


def _like_neighbor(piece: dict, events: list[dict], found: list[dict], card_of: Callable[[int], tuple[str, str | None]],
                   name_of_card: Callable[[str], str], beat: float) -> dict | None:
    """A carta inteira do compasso com o nome lido com firmeza (`TITLE_MIN`, em 2 quadros, ou em 1 com o mesmo nome em 2 leituras
    fracas), sem a versão nem a imagem para dizer a
    impressão: é outra cópia da carta vizinha de mesmo nome, colada a ela (a até meio compasso), e fica com a impressão dela (as
    Pete da #162: "PETE" lido em 3 quadros, a linha da versão coberta, e as Pete de antes e de depois Games Referee)."""
    good = [t[0] for t in piece["titles"] if t and t[1] >= TITLE_MIN and t[2] >= TITLE_MARGIN]
    title = max(good, key=good.count) if good else None
    # lido com firmeza em 2 quadros, ou em 1 e o mesmo nome à frente em mais 2 leituras fracas (a segunda Simba da #162, com o
    # polegar no nome: 0,88, 0,67 e 0,60)
    weak = [t[0] for t in piece["titles"] if t and t[1] >= LIKE_WEAK]
    if not title or (good.count(title) < 2 and weak.count(title) < 3):
        return None
    reach = 0.5 * beat
    near = [card_of(ev["card"])[0] for ev in events
            if piece["lo"] - reach <= ev["frames"][-1]["i"] + 1 <= piece["lo"] + reach
            or piece["hi"] - reach <= ev["frames"][0]["i"] - 1 <= piece["hi"] + reach]
    near += [h["card_id"] for h in found if "card_id" in h and abs(h["end"] + 1 - piece["lo"]) <= reach]
    same = [cid for cid in near if name_of_card(cid) == title]
    return {"card_id": same[0], "by": "título", "points": 0} if same else None


def _beat_pieces(a: int, b: int, peaks: list[float], beat: float, last: int, sampled: list[int],
                 sharp: dict[int, float]) -> list[tuple[int, int, list[int]]]:
    """Um buraco (quadros `a` a `b`) partido nos picos do compasso (`peaks` e `beat` em quadros do scan; `last`, o último quadro do
    vídeo). O trecho com uma troca em cada ponta (um pico a até `RHYTHM_EDGE` compasso dela, ou o começo e o fim do vídeo) e de
    pelo menos `RHYTHM_PIECE` compasso é uma carta inteira: decide sem excluir a vizinha (é outra cópia dela). A ponta do buraco
    sem pico é o fim da carta de antes ou o começo da seguinte: não vira nada (o "Charge!" da #162 era o fim de um Mickey). Devolve
    as cartas inteiras: (primeiro, último, quadros a conferir, encosta na ponta do vídeo)."""
    inside = sorted(p for p in peaks if a < p <= b)
    cuts = [a] + [math.ceil(p - 1e-6) for p in inside] + [b + 1]
    edge = edge_s = RHYTHM_EDGE * beat
    whole = []
    for lo, nxt in zip(cuts, cuts[1:]):
        hi = nxt - 1
        # a ponta do vídeo vale como troca (a primeira carta, sem pico antes), mas o que sobra depois da última troca pode ser a mesa:
        # ali só vale carta decidida, não sugestão (`edge`)
        # a troca na ponta: o pico dentro do buraco, ou, na ponta colada a uma carta, um pico entre ela e o buraco (a carta de 2
        # quadros logo depois do pico dividia o compasso com o resto do buraco: uma Strength of a Raging Fire a mais na #162)
        starts = lo == 0 or (any(lo - 1 < p <= lo + edge for p in peaks) if lo == a else True)
        ends = hi >= last or (any(hi + 1 - edge <= p <= hi + 1 for p in peaks) if hi == b else True)
        frames = sorted((i for i in sampled if lo <= i <= hi), key=lambda i: -sharp[i])[:HOLE_FRAMES]
        if starts and ends and hi - lo + 1 >= RHYTHM_PIECE * beat and frames:
            edge = not any(abs(p - lo) <= edge_s for p in peaks) or not any(abs(p - (hi + 1)) <= edge_s for p in peaks)
            whole.append((lo, hi, frames, edge))
    return whole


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


def _search(root: str, codes: list[str], crops: list[np.ndarray], features: int, wanted: dict[str, list[int]] | None = None):
    """No processo de trabalho: cada recorte contra o índice COMPLETO de cada set de `codes`, um set por vez (com `wanted`, só os
    recortes que pediram aquele set). Devolve, por recorte, as melhores cartas [(pontos, card_id, idioma)]."""
    from pathlib import Path

    from .config import load_settings
    from .index import index_path
    from .matcher import detect, set_matcher

    cv2.setNumThreads(1)
    settings = load_settings(Path(root))
    best: list[list[tuple[int, str, str]]] = [[] for _ in crops]
    # os pontos de cada recorte uma vez só (o SIFT dá sempre os mesmos): eram refeitos a cada set, 33 vezes por recorte na #88
    sift = cv2.SIFT_create(nfeatures=features)
    todo = {code: wanted[code] if wanted is not None else range(len(crops)) for code in codes}
    feats = {k: detect(sift, crops[k]) for k in sorted({k for ks in todo.values() for k in ks})}
    for code in codes:
        try:
            with np.load(index_path(settings, code)) as z:
                counts = z["counts"]
            per_card = None if counts.sum() <= SET_BUDGET else max(MIN_PER_CARD, SET_BUDGET // len(counts))
            # as árvores do FLANN saem iguais a cada vez, a CADA set: semeado uma vez por processo, o set dependia dos que o
            # processo montou antes, e o resultado, de quantos processos rodavam (na #88, com 3 em vez de 6, a The Misty
            # Mountains Cold virou The Brothers' War)
            matcher = set_matcher(settings, code, per_card, features)
        except (SystemExit, OSError):  # set sem índice
            continue
        for k in todo[code]:
            best[k] += [(m.inliers, matcher.ref.card_ids[m.card], matcher.ref.lang(m.card)) for m in matcher.match(feats[k], candidates=2)]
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


def _search_sets(settings, codes: list[str], gray: list[np.ndarray], features: int, workers: int, progress, message: str,
                 lists: list[list[str]] | None = None) -> list[list[tuple[int, str, str]]]:
    """Cada recorte contra o índice completo de `codes`, em vários processos: as melhores cartas por recorte. Com `lists` (os sets
    de cada recorte), cada recorte só nos sets da lista dele: a conta de cada par recorte × set é a mesma da busca em todos."""
    import multiprocessing
    from concurrent.futures import ProcessPoolExecutor

    from .index import index_path

    def size(code: str) -> int:
        try:
            return index_path(settings, code).stat().st_size
        except OSError:
            return 0

    wanted: dict[str, list[int]] | None = None
    if lists is not None:
        wanted = {}
        for k, chosen in enumerate(lists):
            for code in chosen:
                wanted.setdefault(code, []).append(k)
        codes = [c for c in codes if c in wanted]
        if not codes:
            return [[] for _ in gray]
    workers = max(1, min(workers, int(mem_available() // WORKER_BYTES)))  # cada processo carrega o índice de um set: ~3 GB
    ordered = sorted(codes, key=size, reverse=True)  # os grandes em processos diferentes
    parts = [ordered[k::workers] for k in range(workers) if ordered[k::workers]]
    each = [None if wanted is None else {c: wanted[c] for c in part} for part in parts]
    results: list[list[list[tuple[int, str, str]]]] = []
    with ProcessPoolExecutor(len(parts), multiprocessing.get_context("spawn")) as ex:
        for n, part in enumerate(ex.map(_search, [str(settings.root)] * len(parts), parts, [gray] * len(parts), [features] * len(parts),
                                        each)):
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


def _spread(settings, codes: list[str], ids: list[int], gray: list[np.ndarray], features: int, workers: int, progress,
            lists: list[list[str]], tops: list[list[tuple[int, str, str]]], card_set: Callable[[str], str | None]
            ) -> list[list[tuple[int, str, str]]]:
    """Com os sets escolhidos por recorte: a carta achada num recorte também é procurada, no set dela, nos recortes vizinhos (até
    `NEAR` quadros), e de novo a partir de cada vizinho que a achar. A carta fica à vista em quadros seguidos, e no começo e no
    fim dela o índice HNSW vota pouco: a Dragonhawk da #105 perdia as pontas, e a sobra virava uma carta não identificada. Cada
    par recorte × set é procurado uma vez só, com a mesma conta da busca em todos os sets."""
    searched = [set(chosen) for chosen in lists]
    tops = [list(top) for top in tops]
    frontier = [k for k, top in enumerate(tops) if top and top[0][0] >= MORE_MIN]
    while frontier:
        more: list[list[str]] = [[] for _ in gray]
        for k in frontier:
            code = card_set(tops[k][0][1])
            if code not in codes:
                continue
            for j in range(len(gray)):
                if j != k and abs(ids[j] - ids[k]) <= NEAR and code not in searched[j]:
                    searched[j].add(code)
                    more[j].append(code)
        if not any(more):
            break
        found = _search_sets(settings, codes, gray, features, workers, progress, "Procurando em outros sets", more)
        frontier = []
        for j, hits in enumerate(found):
            if not hits:
                continue
            before = tops[j][0] if tops[j] else None
            tops[j] = sorted(tops[j] + hits, reverse=True)[:3]
            if tops[j][0][0] >= MORE_MIN and tops[j][0] != before:
                frontier.append(j)
    return tops


def discover_sets(settings, info, records: list[dict], quad, labelled: set[int], other_sets: list[str], card_set: Callable[[str], str | None],
                  fps: float, short_side: int, features: int, progress: Callable[[float | None, str], None], workers: int = 4,
                  choose: Callable[[list[np.ndarray]], list[list[str]] | None] | None = None) -> tuple[list[str], tuple]:
    """Para os quadros que continuam sem carta, procura nos sets que o scan NÃO estava olhando (a carta de um set que o
    reconhecimento dos sets não achou). Só vale o que casa com folga (`MORE_MIN` pontos). Devolve os sets onde algo foi achado
    e o que é preciso para guardar as cartas depois que o scan os incluir (`attach_found`). `choose` dá os sets de cada recorte
    (o índice HNSW de todos os sets, `scan._hnsw_lists`); sem ele, ou quando ele devolve None, cada recorte em todos."""
    todo = {rec["i"] for rec in records if rec["i"] not in labelled and rec["i"] % RECOVER_EVERY == 0}
    if not todo or not other_sets:
        return [], ()
    ids, gray, color = _crops(settings, info, quad, todo, fps, short_side, progress)
    lists = choose(gray) if choose is not None else None
    tops = _search_sets(settings, other_sets, gray, features, workers, progress, "Procurando em outros sets", lists)
    if lists is not None:
        tops = _spread(settings, other_sets, ids, gray, features, workers, progress, lists, tops, card_set)
    tops = [[hit for hit in top if hit[0] >= MORE_MIN][:1] for top in tops]
    sets = sorted({card_set(hit[1]) for top in tops for hit in top if card_set(hit[1])})
    return sets, (ids, gray, color, tops, quad)


def attach_found(records: list[dict], found: tuple, entry_of: Callable[[str], int | None]) -> int:
    """Guarda as cartas achadas em outros sets (`discover_sets`), já com os sets no índice do scan."""
    if not found:
        return 0
    ids, gray, color, tops, quad = found
    return _attach(records, ids, gray, color, tops, quad, entry_of, MORE_MIN)


def _trace_set(root: str, code: str, group: list[dict], info, band: tuple[float, float], fps: float, short_side: int,
               features: int) -> set[int]:
    """No processo de trabalho: as janelas de um set seguidas com o índice completo dele (`trace_cuts`), as árvores do FLANN da
    mesma semente de sempre: o resultado é o mesmo de um set por vez no processo principal."""
    import math
    from pathlib import Path

    from .config import load_settings
    from .index import index_path
    from .matcher import set_matcher
    from .video import read_frames

    settings = load_settings(Path(root))
    try:
        with np.load(index_path(settings, code)) as z:
            counts = z["counts"]
        per_card = None if counts.sum() <= SET_BUDGET else max(MIN_PER_CARD, SET_BUDGET // len(counts))
        matcher = set_matcher(settings, code, per_card, features)  # as árvores do FLANN de cada set não dependem dos sets de antes
    except (SystemExit, OSError):  # set sem índice
        return set()
    ref = matcher.ref
    cuts: set[int] = set()
    for w in group:
        arts = {int(ref.groups[e]) for e, cid in enumerate(ref.card_ids) if cid == w["card_id"]}
        t0 = w["start"] / fps
        track = []
        for j, frame in enumerate(read_frames(info, short_side, start=t0, duration=(w["end"] - w["start"]) / fps)):
            h, wd = frame.shape[:2]
            y0, y1 = round(band[0] * h), round(band[1] * h)
            found = [m for m in matcher.match(cv2.cvtColor(frame[y0:y1], cv2.COLOR_RGB2GRAY), candidates=4)
                     if int(ref.groups[m.card]) in arts]
            if found:
                q = (found[0].quad + [0, y0]) / np.float32([wd, h])
                track.append((t0 + j / info.fps, _center(q), _width(q), found[0].inliers))
        cuts |= {math.ceil(t * fps - 1e-6) for t in jump_back(track, w["home"], w["width"], 1 / info.fps)}
    return cuts


def trace_cuts(settings, info, windows: list[dict], quad, card_of: Callable[[int], tuple[str, str | None]], fps: float,
               short_side: int, features: int, progress: Callable[[float | None, str], None]) -> set[int]:
    """Os quadros (do scan) em que começa outra cópia da mesma arte. Cada trecho de `trace_windows` é lido de novo na taxa
    cheia do vídeo (a troca dura uns 0,2 s, dois quadros do scan), e a carta é seguida quadro a quadro com o índice completo
    do set dela (`jump_back`). Só a faixa do quadro em volta da pilha é casada: a carta saindo vai para o lado. Os sets rodam em
    processos separados (`TRACE_WORKERS`, no limite da memória), cada um com as árvores da mesma semente: o resultado não depende
    de quantos rodam juntos."""
    import multiprocessing
    from concurrent.futures import ProcessPoolExecutor, as_completed

    by_set: dict[str, list[dict]] = {}
    for w in windows:
        card_id, code = card_of(w["entry"])
        if code:
            by_set.setdefault(code, []).append({**w, "card_id": card_id})
    ys = [p[1] for p in quad]
    top, bottom = min(ys), max(ys)
    band = (max(0.0, top - 0.25 * (bottom - top)), min(1.0, bottom + 0.25 * (bottom - top)))
    cuts: set[int] = set()
    if not by_set:
        return cuts
    workers = max(1, min(TRACE_WORKERS, len(by_set), int(mem_available() // WORKER_BYTES)))
    done = 0
    with ProcessPoolExecutor(workers, multiprocessing.get_context("spawn")) as ex:
        futures = {ex.submit(_trace_set, str(settings.root), code, group, info, band, fps, short_side, features): len(group)
                   for code, group in by_set.items()}
        for future in as_completed(futures):
            cuts |= future.result()
            done += futures[future]
            progress(done / len(windows), f"Seguindo as cartas iguais na pilha ({done}/{len(windows)})")
    return cuts


def holes(events: list[dict], fps: float, last: int | None = None) -> list[tuple[int, int]]:
    """Os trechos sem carta firme entre duas cartas da pilha (o primeiro e o último quadro do scan), de `HOLE_MIN_S` ou mais:
    uma carta que passou sem o reconhecimento firmar (a foil com o polegar em cima) ou só a troca demorada. Com `last` (o
    último quadro do vídeo), também antes da primeira carta e depois da última: a última carta do deck da #105, mostrada
    por 0,7 s antes do fim, ficava de fora."""
    need = max(2, round(HOLE_MIN_S * fps))
    spans = sorted((ev["frames"][0]["i"], ev["frames"][-1]["i"]) for ev in events)
    out = [(end + 1, start - 1) for (_, end), (start, _) in zip(spans, spans[1:]) if start - end - 1 >= need]
    if last is not None and spans:
        if spans[0][0] >= need:
            out.insert(0, (0, spans[0][0] - 1))
        if last - spans[-1][1] >= need:
            out.append((spans[-1][1] + 1, last))
    return out


def read_title(crop: np.ndarray, band: tuple[float, float, float, float], lines: bool = False) -> str:
    """O título da carta endireitada (RGB), na faixa do jogo (`games.Game.title_band`). Com `lines` (`Game.title_lines`), as
    linhas da faixa separadas por "\n", para `ocr.title_of` juntar o nome e a versão."""
    return "\n".join(ocr.read_lines(crop, band)) if lines else ocr.read_band(crop, band)


def card_points(settings, code: str, crops: list[np.ndarray], features: int, cache: dict | None = None,
                where: dict[str, int] | None = None) -> dict[str, int]:
    """Os pontos de cada carta do set no índice COMPLETO dele, o melhor entre os recortes (em cinza): a reconferência da carta
    candidata, que o índice leve viu com poucos pontos. `cache` guarda os índices montados (os dois últimos), para o próximo
    buraco do mesmo set não montar de novo. `where` recebe, de cada carta, qual recorte deu os pontos dela."""
    from .index import index_path
    from .matcher import set_matcher

    matcher = cache.pop(code, None) if cache is not None else None
    if matcher is None:
        try:
            with np.load(index_path(settings, code)) as z:
                counts = z["counts"]
            per_card = None if counts.sum() <= SET_BUDGET else max(MIN_PER_CARD, SET_BUDGET // len(counts))
            matcher = set_matcher(settings, code, per_card, features)  # as árvores de cada set não dependem dos sets de antes
        except (SystemExit, OSError):  # set sem índice
            return {}
    if cache is not None:
        cache[code] = matcher  # o mais recente por último
        while len(cache) > 2:
            cache.pop(next(iter(cache)))
    out: dict[str, int] = {}
    for k, gray in enumerate(crops):
        for m in matcher.match(gray, candidates=6):
            if spread(m, matcher.ref) < HOLE_SPREAD:
                continue
            cid = matcher.ref.card_ids[m.card]
            if m.inliers > out.get(cid, 0):
                out[cid] = m.inliers
                if where is not None:
                    where[cid] = k
    return out


def spread(m, ref) -> float:
    """A altura da carta oficial que os pontos casados cobrem (do 10º ao 90º percentil, em fração da altura). As cartas do mesmo
    tipo dividem a moldura: os 25 pontos da Cheren no buraco da #125 eram todos a faixa "Você só pode jogar 1 carta de
    Apoiador" (de 0,91 a 0,96 da altura), a metade de baixo da Professor's Research saindo. A carta de verdade casa pela arte,
    o título e o texto, de cima a baixo."""
    if m.points is None or len(m.points) < 2:
        return 0.0
    ys = cv2.perspectiveTransform(np.asarray(m.points, np.float64).reshape(-1, 1, 2), np.linalg.inv(m.H)).reshape(-1, 2)[:, 1]
    lo, hi = np.quantile(ys / float(ref.sizes[m.card][1]), [0.1, 0.9])
    return float(hi - lo)


def _set_points(root: str, code: str, groups: list[list[np.ndarray]], features: int) -> list[tuple[dict[str, int], dict[str, int]]]:
    """No processo de trabalho: `card_points` de um set em cada grupo de recortes que o pediu, com o índice completo montado uma
    vez para todos (as árvores da mesma semente de sempre: os pontos são os de montar o índice para cada grupo)."""
    from pathlib import Path

    from .config import load_settings

    cv2.setNumThreads(1)
    settings = load_settings(Path(root))
    cache: dict = {}
    out = []
    for crops in groups:
        where: dict[str, int] = {}
        out.append((card_points(settings, code, crops, features, cache, where), where))
    return out


def points_by_set(settings, asks: list[tuple[list[str], list[np.ndarray]]], features: int, workers: int = 1,
                  progress: Callable[[int, int], None] | None = None) -> list[dict[str, tuple[dict[str, int], dict[str, int]]]]:
    """`card_points` de cada pedido (os sets dele e os recortes em cinza), agrupado por set: o índice completo de cada set é montado
    uma vez para todos os pedidos que o querem, em até `workers` processos (no limite da memória; com um só, aqui mesmo). Devolve,
    por pedido, set → (os pontos de cada carta, o recorte em que cada uma casou)."""
    import multiprocessing
    from concurrent.futures import ProcessPoolExecutor, as_completed

    from .index import index_path

    by_code: dict[str, list[int]] = {}
    for k, (codes, _) in enumerate(asks):
        for code in codes:
            by_code.setdefault(code, []).append(k)
    out: list[dict] = [{} for _ in asks]
    workers = max(1, min(workers, len(by_code), int(mem_available() // WORKER_BYTES)))
    if workers == 1:
        cache: dict = {}
        for n, (code, ks) in enumerate(by_code.items()):
            for k in ks:
                where: dict[str, int] = {}
                out[k][code] = (card_points(settings, code, asks[k][1], features, cache, where), where)
            if progress is not None:
                progress(n + 1, len(by_code))
        return out

    def size(code: str) -> int:
        try:
            return index_path(settings, code).stat().st_size
        except OSError:
            return 0

    ordered = sorted(by_code, key=size, reverse=True)  # os maiores primeiro, cada um num processo
    with ProcessPoolExecutor(workers, multiprocessing.get_context("spawn")) as ex:
        futures = {ex.submit(_set_points, str(settings.root), code, [asks[k][1] for k in by_code[code]], features): code
                   for code in ordered}
        for n, future in enumerate(as_completed(futures)):
            code = futures[future]
            for k, got in zip(by_code[code], future.result()):
                out[k][code] = got
            if progress is not None:
                progress(n + 1, len(ordered))
    return out


def decide(titles: list[tuple[str, float, float] | None], light: dict[str, int], points: dict[str, int],
           printings_of: Callable[..., list[str]], name_of_card: Callable[[str], str], neighbors: set[str]) -> dict | None:
    """O que um buraco da pilha é. `titles`: o nome lido em cada quadro (nome, semelhança, folga) ou None; `light`: as cartas
    que o índice leve viu ali (card_id → pontos); `points`: as mesmas e as impressões do nome lido no índice completo (a
    reconferência); `printings_of`: nome → impressões, as preferidas primeiro; `neighbors`: os nomes das cartas antes e depois.

    - o mesmo nome lido em 2 quadros ou mais, com folga, e uma impressão dele confirmada pela imagem: a carta, "título";
    - senão, a candidata com `CHECK_MIN` pontos no índice completo: a carta, "reconferência";
    - senão, as sugestões (os nomes lidos e as candidatas, a mais provável primeiro), para a pessoa dizer qual é;
    - o buraco que é a mesma carta de antes ou de depois (a mão por cima), ou sem nada, não vira nada."""
    good = [t[0] for t in titles if t and t[1] >= TITLE_MIN and t[2] >= TITLE_MARGIN]
    title = max(good, key=good.count) if good and max(good.count(n) for n in good) >= 2 else None
    ranked = sorted(set(light) | set(points), key=lambda c: (-points.get(c, 0), -light.get(c, 0)))
    if title in neighbors or (not title and ranked and name_of_card(ranked[0]) in neighbors):
        return None
    # a versão lida junto com o nome (Lorcana: "PETE" e "Games Referee"), em 2 quadros ou mais: a impressão é a dela
    versions = [t[3] for t in titles if t and len(t) > 3 and t[3] and t[0] == title]
    version = max(versions, key=versions.count) if versions and max(versions.count(v) for v in versions) >= 2 else None
    if title and version:
        prints = printings_of(title, version) or printings_of(title)
        best = max(prints, key=lambda c: (points.get(c, 0), light.get(c, 0)), default=None)
        if best is not None:  # o nome e a versão lidos com firmeza são duas linhas da carta: valem sem a imagem (o reflexo)
            return {"card_id": best, "by": "título", "points": max(points.get(best, 0), light.get(best, 0))}
    if title:
        prints = printings_of(title)
        best = max(prints, key=lambda c: (points.get(c, 0), light.get(c, 0)), default=None)
        if best is not None and points.get(best, 0) >= NAME_CHECK_MIN:
            return {"card_id": best, "by": "título", "points": points[best]}
        # o índice completo não confirmou (o reflexo apaga a arte), mas o leve viu ali esta mesma impressão: o título e a imagem
        # concordam (a Let the Storm Rage On da #162: o título lido em 3 quadros e 14 pontos no índice leve, nenhum no completo)
        seen = max(prints, key=lambda c: light.get(c, 0), default=None)
        if seen is not None and light.get(seen, 0) >= IMAGE_HINT:
            return {"card_id": seen, "by": "título", "points": light[seen]}
    # o título lido pela metade (o polegar em cima: "MBA" de Simba, 0,80) em 2 quadros, e a imagem vendo uma impressão dele: os
    # dois sinais concordam
    hinted = [t[0] for t in titles if t and t[1] >= TITLE_HINT and t[2] >= HINT_MARGIN]
    half = max(hinted, key=hinted.count) if hinted and max(hinted.count(n) for n in hinted) >= 2 else None
    if half and half != title and half not in neighbors:
        best = max(printings_of(half), key=lambda c: (points.get(c, 0), light.get(c, 0)), default=None)
        if best is not None and (points.get(best, 0) >= NAME_CHECK_MIN or light.get(best, 0) >= IMAGE_HINT):
            return {"card_id": best, "by": "título", "points": max(points.get(best, 0), light.get(best, 0))}
    if ranked and points.get(ranked[0], 0) >= CHECK_MIN:
        return {"card_id": ranked[0], "by": "reconferência", "points": points[ranked[0]]}
    suggestions: list[dict] = []
    seen_names: set[str] = set()
    hinted = sorted((t for t in titles if t and t[1] >= TITLE_HINT and t[2] >= HINT_MARGIN), key=lambda t: -t[1])
    for name in ([title] if title else []) + [t[0] for t in hinted]:
        read = [t[3] for t in titles if t and len(t) > 3 and t[3] and t[0] == name]  # a versão lida com o nome, se houve
        prints = (printings_of(name, max(read, key=read.count)) if read else []) or printings_of(name)
        if name not in seen_names and name not in neighbors and prints:
            seen_names.add(name)
            suggestions.append({"card_id": max(prints, key=lambda c: points.get(c, 0)), "by": "título"})
    for cid in ranked:
        name = name_of_card(cid)
        if points.get(cid, 0) < NAME_CHECK_MIN and light.get(cid, 0) < IMAGE_HINT:
            continue  # parecida de leve demais para sugerir
        if name not in seen_names and name not in neighbors:
            seen_names.add(name)
            suggestions.append({"card_id": cid, "by": "imagem"})
    return {"suggestions": suggestions[:SUGGESTIONS]} if suggestions else None


def inspect_holes(settings, info, con, game: str, records: list[dict], events: list[dict], quad, card_of: Callable[[int], tuple[str, str | None]],
                  set_codes: list[str], fps: float, short_side: int, features: int, progress: Callable[[float | None, str], None],
                  workers: int = 1, peaks: list[float] | tuple = (), beat: float | None = None) -> list[dict]:
    """Cada buraco da pilha (`holes`) olhado de perto: os quadros mais nítidos dele são endireitados no lugar da pilha, o título
    é lido e comparado com os nomes do catálogo, e as cartas candidatas (as que o índice leve viu ali com poucos pontos e as
    impressões do nome lido) são conferidas no índice completo do set delas (`decide`). Devolve, por buraco que vira algo, o
    resultado de `decide` com o trecho, o melhor quadro e o recorte dele (JPEG).

    Os buracos são lidos do vídeo `HOLE_THREADS` de cada vez, os títulos de todos saem juntos (`ocr.map_cards`) e a conferência
    é por set (`points_by_set`, em até `workers` processos): o índice completo de cada set é montado uma vez para todos os buracos
    que o pedem (eram até `HOLE_SETS` montagens por buraco, um buraco por vez). Cada buraco decide depois, na ordem de sempre e
    com os mesmos pontos.

    `peaks` são os instantes em que a carta inteira se mexeu (`motion_peaks`): o mesmo título lido dos dois lados de um pico, e
    ilegível nele, são duas cópias (a #162: quatro Let the Storm Rage On seguidas, nenhuma firme pela imagem, eram um buraco só).
    Com `beat` (o compasso do vídeo, `rhythm`), o buraco é partido em todos os picos (`_beat_pieces`), e o trecho inteiro entre
    dois picos é uma carta, mesmo com o nome da vizinha: é outra cópia dela."""
    from concurrent.futures import ThreadPoolExecutor

    from .index import index_path

    last = int(info.duration * fps) - 1 if info is not None else None
    spans = holes(events, fps, last)
    if not spans:
        return []
    recs = {r["i"]: r for r in records}
    names: dict[str, str] = {}
    versioned: dict[str, str] = {}  # o nome com a versão → "nome\x1fversão" (Lorcana: a impressão sai da versão lida)
    lines = games.get(game).title_lines
    for name, version in con.execute("SELECT DISTINCT name, version FROM cards WHERE game = ?", (game,)):
        names.setdefault(norm_name(name), name)
        if lines and version:  # o nome com a versão (`ocr.title_of` junta as linhas nas duas ordens)
            names.setdefault(norm_name(f"{name} {version}"), name)
            versioned.setdefault(norm_name(f"{name} {version}"), f"{name}\x1f{version}")
    known: dict[str, str] = {}

    def name_of_card(cid: str) -> str:
        if cid not in known:
            row = con.execute("SELECT name FROM cards WHERE id = ?", (cid,)).fetchone()
            known[cid] = row[0] if row else cid
        return known[cid]

    special = games.get(game).foil_only

    def printings_of(name: str, version: str | None = None) -> list[str]:
        """As impressões do nome (e da versão), as preferidas primeiro: nos sets do scan, com índice, e a de raridade só em foil
        (a encantada, de outra arte) por último. Sem a imagem para desempatar, fica a primeira: a Jafar - Striking Illusionist
        lida pelo título na #162 saía encantada (3/208) em vez da lendária (3/42)."""
        rows = con.execute("SELECT id, set_code, rarity, version FROM cards WHERE game = ? AND name = ?", (game, name)).fetchall()
        if version:  # a versão escrita de outro jeito ('"Giant Fairy"', numa promo) é a mesma
            rows = [r for r in rows if norm_name(r[3] or "") == norm_name(version)]
        return [r[0] for r in sorted(rows, key=lambda r: (r[1] not in set_codes, not index_path(settings, r[1]).exists(), r[2] in special))]

    def look_alikes(ev: dict) -> set[str]:
        """Os nomes que aparecem entre as candidatas em `LOOK_ALIKE_FRAMES` quadros ou mais da cópia: a carta parecida com ela
        (o Air Balloon da #125, nos quadros da Future Booster Energy Capsule) é ela mesma vista de novo no buraco."""
        seen: dict[str, int] = {}
        for f in ev["frames"]:
            for name in {name_of_card(card_of(m["card"])[0]) for m in recs.get(f["i"], {}).get("matches", [])}:
                seen[name] = seen.get(name, 0) + 1
        return {name for name, n in seen.items() if n >= LOOK_ALIKE_FRAMES}

    ordered = sorted(events, key=lambda ev: ev["frames"][0]["i"])
    hole_peaks = [t * fps for t in peaks]  # nos quadros do scan
    band = games.get(game).title_band
    places = [local_place(records, quad, a, b) for a, b in spans]
    looks: list[dict] = []  # por buraco: os quadros onde o título é lido (em cinza, em cores e a nitidez) e os mais nítidos
    with ThreadPoolExecutor(HOLE_THREADS) as pool:
        reading: deque = deque()
        for n in range(len(spans) + HOLE_THREADS):
            if n < len(spans):  # os trechos lidos à frente, no máximo `HOLE_THREADS` por vez (a memória não cresce com os buracos)
                reading.append(pool.submit(_hole_crops, info, places[n], spans[n][0], spans[n][1], fps, short_side))
            if len(reading) <= HOLE_THREADS and n < len(spans):
                continue
            if not reading:
                break
            k = len(looks)
            progress(0.4 * k / len(spans), f"Olhando os buracos da pilha ({k + 1}/{len(spans)})")
            gray, color = reading.popleft().result()
            sharp = {i: sharpness(gray[i]) for i in gray}
            sharpest = sorted(gray, key=lambda i: -sharp[i])[:2 * HOLE_FRAMES]
            # o título nos mais nítidos e ao longo do buraco (um quadro a cada dois): pode ter passado mais de uma carta
            sampled = sorted(set(sharpest) | set(sorted(gray)[::2]))
            looks.append({"sampled": sampled, "sharpest": sharpest, "gray": {i: gray[i] for i in sampled},
                          "color": {i: color[i] for i in sampled}, "sharp": {i: sharp[i] for i in sampled}})
    # o título só onde o jogo diz onde ele fica (`Game.title_band`); sem isso, os buracos ficam só com a reconferência
    jobs = [(look, i) for look in looks for i in look["sampled"]]
    read = ocr.map_cards(lambda job: read_title(job[0]["color"][job[1]], band, lines) if band else "", jobs,
                         lambda f, m: progress(0.4 + 0.1 * f, "Olhando os buracos da pilha"), "Olhando os buracos da pilha")
    for (look, i), text in zip(jobs, read):
        look.setdefault("texts", {})[i] = text
    asks: list[tuple[list[str], list[np.ndarray]]] = []  # por carta possível num buraco: os sets a conferir e os recortes dela
    pieces_of: list[dict] = []  # ...e o que ela precisa para decidir depois da conferência
    for (a, b), place, look in zip(spans, places, looks):
        gray, color, sharp, texts = look["gray"], look["color"], look["sharp"], look.get("texts", {})
        sharpest, sampled = look["sharpest"], look["sampled"]
        before = [ev for ev in ordered if ev["frames"][-1]["i"] < a]
        after = [ev for ev in ordered if ev["frames"][0]["i"] > b]
        neighbors = {name_of_card(card_of(ev["card"])[0]) for ev in before[-1:] + after[:1]}
        neighbors |= {name for ev in before[-1:] + after[:1] for name in look_alikes(ev)}  # e as parecidas delas (`_drop_look_alikes`)
        reads = {i: _with_version(ocr.title_of(texts[i], names), ocr.title_of(texts[i], versioned) if versioned else None)
                 for i in sampled}
        near = [norm_name(n) for n in neighbors]

        def neighbor_read(i: int) -> bool:
            """O quadro mostra a carta de antes ou de depois (a troca): o nome lido é o dela, ou o texto é um pedaço do nome dela
            ("Dragon" de Dragonlord Atarka, na #105)."""
            key = norm_name(texts[i])
            return bool(reads[i] and reads[i][1] >= TITLE_MIN and reads[i][0] in neighbors) or (len(key) >= 4 and any(key in n for n in near))

        def candidates(frames: list[int], lo: int, hi: int, neighbors: set[str] = neighbors) -> tuple[list, dict[str, int], list[str]]:
            """Os títulos lidos, as cartas que o índice leve viu ali e os sets a conferir no índice completo (`HOLE_SETS`)."""
            titles = [reads[i] for i in frames]
            light: dict[str, int] = {}
            sets: dict[str, None] = {}
            for i in range(lo, hi + 1):
                for m in recs.get(i, {}).get("grid", []):
                    if iou(m["quad"], place) >= ON_PILE and m["inliers"] >= 5:
                        cid, code = card_of(m["card"])
                        if name_of_card(cid) not in neighbors:
                            light[cid] = max(light.get(cid, 0), m["inliers"])
                            if code:
                                sets[code] = None
            for t in sorted((t for t in titles if t and t[1] >= TITLE_HINT and t[2] >= HINT_MARGIN), key=lambda t: -t[1]):
                for cid in printings_of(t[0])[:6]:  # as impressões nos sets do scan primeiro
                    code = con.execute("SELECT set_code FROM cards WHERE id = ?", (cid,)).fetchone()[0]
                    if index_path(settings, code).exists():
                        sets[code] = None
            return titles, light, list(sets)[:HOLE_SETS]

        # duas cartas no buraco (a troca rápida de duas, uma atrás da outra): dois nomes lidos com firmeza, cada um em dois quadros
        # ou mais, em trechos seguidos; cada uma decide com os quadros dela (na #105, a Riverpyre Verge e a Cavern of Souls)
        groups: list[tuple[str, list[int]]] = []
        firm_reads = [i for i in sorted(reads) if reads[i] and reads[i][1] >= TITLE_MIN and reads[i][2] >= TITLE_MARGIN and not neighbor_read(i)]
        for i in firm_reads:
            r = reads[i]
            # o mesmo nome dos dois lados de um pico de movimento, sem ser lido perto dele: a de cima saiu e a de baixo é igual
            moved = groups and any(groups[-1][1][-1] < p <= i and not any(abs(j - p) <= 1 for j in firm_reads) for p in hole_peaks)
            if groups and groups[-1][0] == r[0] and not moved:
                groups[-1][1].append(i)
            else:
                groups.append((r[0], [i]))
        named = [g for g in groups if len(g[1]) >= 2]
        whole: list[tuple[int, int, list[int]]] = []  # as cartas inteiras entre dois picos do compasso
        if beat is not None:
            pieces, whole = [], _beat_pieces(a, b, hole_peaks, beat * fps, last if last is not None else 10**9, sampled, sharp)
        elif len(named) >= 2:
            pieces = [(min(f), max(f), sorted(f, key=lambda i: -sharp[i])[:HOLE_FRAMES]) for _, f in named]
        else:
            frames = [i for i in sharpest if not neighbor_read(i)][:HOLE_FRAMES]
            pieces = [(a, b, frames)] if frames else []
        for lo, hi, frames in pieces:
            titles, light, codes = candidates(frames, lo, hi)
            asks.append((codes, [gray[i] for i in frames]))
            pieces_of.append({"lo": lo, "hi": hi, "frames": frames, "titles": titles, "light": light, "neighbors": neighbors,
                              "place": place, "color": {i: color[i] for i in frames}})
        for lo, hi, frames, edge in whole:  # uma carta inteira: pode ser outra cópia da vizinha
            _, light, codes = candidates(frames, lo, hi, set())
            titles = [reads[i] for i in sampled if lo <= i <= hi]  # o título de todos os quadros lidos dela, não só dos 3 mais nítidos
            asks.append((codes, [gray[i] for i in frames]))
            pieces_of.append({"lo": lo, "hi": hi, "frames": frames, "titles": titles, "light": light, "neighbors": set(), "whole": True, "edge": edge,
                              "place": place, "color": {i: color[i] for i in frames}})
    checked = points_by_set(settings, asks, features, workers, lambda k, total: progress(0.5 + 0.5 * k / total, "Olhando os buracos da pilha"))
    out = []
    for piece, (codes, _), by_code in zip(pieces_of, asks, checked):
        points: dict[str, int] = {}
        shown: dict[str, int] = {}  # carta → o quadro em que a reconferência deu os pontos dela
        for code in codes:
            got, where = by_code.get(code, ({}, {}))
            for cid, p in got.items():
                if p > points.get(cid, 0):
                    points[cid] = p
                    shown[cid] = piece["frames"][where.get(cid, 0)]
        result = decide(piece["titles"], piece["light"], points, printings_of, name_of_card, piece["neighbors"])
        if piece.get("whole") and (not result or "card_id" not in result):
            result = _like_neighbor(piece, ordered, out, card_of, name_of_card, beat * fps if beat else 0.0) or result
        if piece.get("edge") and result and "card_id" not in result:
            result = None  # depois da última troca, a sugestão de leve é a mesa (a "Pete" do fim da #162)
        if result:
            # o recorte é o quadro em que a carta decidida casou, não o mais nítido: esse podia mostrar a vizinha (na #105, a
            # Misty Rainforest certa saía com o recorte da Maelstrom seguinte)
            best = shown.get(result.get("card_id"), piece["frames"][0])
            jpg = cv2.imencode(".jpg", cv2.cvtColor(piece["color"][best], cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 90])[1]
            out.append({**result, "start": piece["lo"], "end": piece["hi"], "best": best, "crop": jpg,
                        "quad": np.asarray(piece["place"]).round(4).tolist()})
    return out


def local_place(records: list[dict], quad, a: int, b: int, reach: int = 6) -> list:
    """Onde a carta de cima está perto do buraco: a mediana dos contornos das cartas firmes nos `reach` quadros antes e depois
    dele. O lugar da pilha é a mediana do vídeo inteiro, e a pilha anda: na #88, perto da Fabled Passage, o recorte pelo
    lugar geral começava abaixo do título e pegava a mesa."""
    near = [m["quad"] for r in records if a - reach <= r["i"] < a or b < r["i"] <= b + reach
            for m in r.get("grid", []) if m["inliers"] >= 12 and not m.get("recovered") and iou(m["quad"], quad) >= ON_PILE]
    return np.median(np.float32(near), axis=0).tolist() if near else quad


def _hole_crops(info, place, a: int, b: int, fps: float, short_side: int) -> tuple[dict[int, np.ndarray], dict[int, np.ndarray]]:
    """Os quadros do buraco (só o trecho dele, sem ler o vídeo do começo) endireitados em `place`: em cinza e em cores (RGB)."""
    from .video import read_frames

    gray: dict[int, np.ndarray] = {}
    color: dict[int, np.ndarray] = {}
    for j, frame in enumerate(read_frames(info, short_side, fps=fps, start=a / fps, duration=(b - a + 1) / fps)):
        if a + j > b:
            break
        h, w = frame.shape[:2]
        src = (np.float32(place) * [w, h]).astype(np.float32)
        dst = np.float32([[0, 0], [CROP[0], 0], [CROP[0], CROP[1]], [0, CROP[1]]])
        color[a + j] = cv2.warpPerspective(frame, cv2.getPerspectiveTransform(src, dst), CROP)
        gray[a + j] = cv2.cvtColor(color[a + j], cv2.COLOR_RGB2GRAY)
    return gray, color
