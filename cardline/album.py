"""O álbum: os bolsos vazios da página olhados de perto. A carta holo com reflexo não casa com o índice (na #16, a Blastoise ex
de Stellar Crown: o brilho muda a arte, e o texto, igual em muitas cartas, não passa no teste da razão), e a página mostra onde
ela está: as cartas firmes do quadro dão a grade dos bolsos, e o bolso cercado de cartas sem nenhuma firme nele é recortado.
O título lido no recorte traz as candidatas (as cartas com aquele nome; o nome lido pode vir sem o dono, "Liepard da Marine"),
e a comparação do recorte com a imagem oficial de cada uma decide.

Só preenche falta, e o bolso é a cópia: cada bolso tem a casa dele na grade da página (`page_grid`, que alinha os quadros da
página pelas cartas em comum), e o bolso em que alguma carta firmou em qualquer quadro da página não é buraco. A mesma carta num
bolso vazio é outra cópia (as cinco Moana da #126). Sem a casa (o quadro que não se alinhou à página), vale a regra de antes: a
carta que o vídeo já achou (ou outra impressão com o mesmo nome) não entra de novo.

No Lorcana (#126, 28/10/2026) o título fica no meio da carta, o local guardado deitado é lido com o recorte girado, os bolsos da
borda da página também são olhados (com o tamanho da página, `layout_of`) e cada bolso é olhado nos quadros em que aparece mais
inteiro. A moldura igual em todas as cartas faz a homografia "dobrar" a imagem oficial de outra carta sobre a carta apagada pelo
reflexo: só conta a projeção que cai no bolso como uma carta (`_sane`).

O bolso que mostra uma carta nova e não firma (o título lido não confirma pela imagem oficial, ou o índice leve viu uma carta ali
de leve) vira carta não identificada, com as sugestões, em vez de sumir: as vistas do mesmo bolso em quadros seguidos são um
item só, e o bolso em que alguma carta firmou num quadro perto não vira item.
"""

from __future__ import annotations

from collections import Counter
from typing import Callable

import cv2
import numpy as np

from . import ocr
from .pile import IMAGE_HINT, SUGGESTIONS, sharpness

# onde fica o título, por jogo, no recorte com folga (`MARGIN`): o de Magic é o do `Game`; o de Pokémon pega o estágio
# ("ESTÁGIO 2") e o nome, e as palavras do estágio saem antes de comparar (medido nos 34 recortes da #16: 25 nomes certos e 4
# sem leitura; os 5 "errados" eram o Pokémon sem o dono, que a comparação da imagem resolve)
# O de Lorcana fica no meio da carta, embaixo da arte (o nome do personagem à esquerda dos números, que saem por serem números;
# o da ação, centrado). O do local guardado deitado (`TURNED_BANDS`) é lido com o recorte girado de pé: na imagem oficial o
# local já vem de pé, com o título na vertical, de baixo para cima (#126: The Lamp, Go the Distance, Magic Broom lidos assim)
TITLE_BANDS = {"magic": (0.03, 0.13, 0.04, 0.80), "pokemon": (0.02, 0.13, 0.03, 0.80), "lorcana": (0.50, 0.64, 0.04, 0.96)}
TURNED_BANDS = {"lorcana": (0.47, 0.63, 0.08, 0.92)}
STAGE_WORDS = {"basico", "basic", "estagio", "estagio1", "estagio2", "stage", "stage1", "stage2", "apoiador", "supporter",
               "item", "estadio", "stadium", "treinador", "trainer", "ps", "hp", "evolui", "evolves", "de", "from"}
EVERY = 3  # de quantos em quantos quadros analisados os bolsos são procurados (sem a casa na página; com ela, `POCKET_VIEWS`)
POCKET_VIEWS = 4  # com a casa na página: em quantos quadros cada bolso é olhado (os em que ele aparece mais inteiro)
EDGE_OUT = 0.03  # ...e o quanto o canto do bolso pode passar da borda do quadro (o título, no meio, continua dentro)
MIN_CARDS = 3  # cartas firmes no quadro para a grade valer
LATTICE_TOL = 0.25  # cartas fora da grade por mais que isso (em larguras de carta): não é uma página de bolsos
PITCH = (1.06, 1.06)  # o passo da grade sem duas cartas vizinhas para medir (a carta mais o espaço entre os bolsos)
MARGIN = 0.04  # folga em volta do bolso previsto, para o título não sair cortado
NAME_MIN = 0.8  # o nome lido tem de parecer pelo menos isso com um nome do catálogo
VERIFY_MIN = 25  # pontos da comparação com a imagem oficial para a carta valer
VERIFY_RATIO = 1.3  # ...e quantas vezes os pontos da melhor candidata de outro nome
# a candidata com outro nome que o lido (as candidatas trazem o nome lido sem o dono, "Liepard" de "Marnie's Liepard") precisa
# de tantos pontos: a Mega Absol ex casou 35 com a Absol ex, de outra arte; a mesma arte dá 101 (a Lechonk reimpressa) a 233
OTHER_NAME_MIN = 50
SIDE = 1000  # o recorte do bolso, em pixels de altura
SANE_AREA = (0.45, 1.4)  # a área da carta projetada, em áreas do recorte (a carta com a folga `MARGIN` em volta dá ~0,86)
GROUP_GAP = 15  # quadros analisados entre duas vistas do mesmo bolso sem carta: mais longe que isso (1,5 s), é outra vista da página
SAME_POCKET = 0.3  # IoU dos contornos de duas vistas do mesmo bolso (ou do bolso e da carta firme no lugar dele)
PAGE_MIN = 2  # cartas firmes num quadro para ele mostrar uma página
PAGE_GAP = 4  # quadros seguidos sem página: mais que isso, a página virou
EDGE = 0.05  # fichário virtual: o centro do bolso até isso fora do quadro ainda é a página à vista
PAGE_FRAMES = 5  # quadros (meio segundo) para o trecho ser uma página: menos que isso é o relance de outra, na virada
# o lado da página (`sides`): o quanto as cartas andam por quadro (em larguras do quadro) na passagem para a página do lado; a
# folha virando anda menos que `FLIP_DRIFT` (na #126, de -0,02 a +0,02 nas viradas e 0,03 a 0,07 nas passagens)
PAN_DRIFT = 0.03
FLIP_DRIFT = 0.015


def _axes(quad: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Centro, vetor da largura e vetor da altura de uma carta (cantos: sup-esq, sup-dir, inf-dir, inf-esq)."""
    q = np.asarray(quad, np.float64)
    return q.mean(axis=0), ((q[1] - q[0]) + (q[2] - q[3])) / 2, ((q[3] - q[0]) + (q[2] - q[1])) / 2


def lattice(quads: list, least: int = MIN_CARDS):
    """A grade da página pelas cartas firmes do quadro: (a casa de cada carta na grade, o centro e os eixos da primeira carta, o
    passo). O passo é medido entre vizinhas, nos eixos da carta. Sem grade (menos de `least` cartas, ou cartas fora dela), None."""
    if len(quads) < least:
        return None
    axes = [_axes(q) for q in quads]
    u = np.median([a[1] for a in axes], axis=0)
    v = np.median([a[2] for a in axes], axis=0)
    basis = np.column_stack([u, v])
    if abs(np.linalg.det(basis)) < 1e-9:
        return None
    inv = np.linalg.inv(basis)
    pos = np.array([inv @ (a[0] - axes[0][0]) for a in axes])  # em larguras e alturas de carta
    pitch = []
    for k in (0, 1):
        steps = [abs(p[k] - r[k]) for i, p in enumerate(pos) for r in pos[i + 1:] if abs(p[1 - k] - r[1 - k]) < 0.5 and 0.9 < abs(p[k] - r[k]) < 1.4]
        pitch.append(float(np.median(steps)) if steps else PITCH[k])
    cells = np.rint(pos / pitch)
    if np.abs(pos - cells * pitch).max() > LATTICE_TOL:
        return None
    return cells, axes[0][0], u, v, basis, pitch


def holes(quads: list, layout: tuple[int, int] | None = None) -> list[np.ndarray]:
    """Os bolsos sem carta da página (`lattice`): os cercados por cartas achadas (dentro do retângulo das posições delas na
    grade) e, com o tamanho da página (`layout`: colunas e fileiras), também os da borda que ainda cabem nela (a coluna da
    esquerda inteira apagada pelo reflexo, na #126: a Ariel e o Magic Broom). Sem grade, nada."""
    grid = lattice(quads)
    if grid is None:
        return []
    cells, origin, u, v, basis, pitch = grid
    taken = {(int(a), int(b)) for a, b in cells}
    lo, hi = cells.min(axis=0).astype(int), cells.max(axis=0).astype(int)
    if layout is not None:
        lo, hi = np.minimum(lo, hi - np.array(layout) + 1), np.maximum(hi, lo + np.array(layout) - 1)
    out = []
    for a in range(int(lo[0]), int(hi[0]) + 1):
        for b in range(int(lo[1]), int(hi[1]) + 1):
            if (a, b) in taken:
                continue
            c = origin + basis @ (a * pitch[0], b * pitch[1])
            out.append(np.float32([c - u / 2 - v / 2, c + u / 2 - v / 2, c + u / 2 + v / 2, c - u / 2 + v / 2]))
    return out


def _page_spans(records: list[dict], firm: int, key: Callable, min_cards: int, gap: int) -> list[list]:
    spans: list[list] = []
    for r in sorted(records, key=lambda r: r["i"]):
        firm_ = [key(m["card"]) for m in r.get("grid", []) if m["inliers"] >= firm]
        cards = set(firm_)
        if len(firm_) < min_cards:  # duas iguais lado a lado são duas cartas (a página das Moana da #126)
            continue
        if spans and r["i"] - spans[-1][1] <= gap and cards & spans[-1][2]:
            spans[-1][1] = r["i"]
            spans[-1][2] |= cards
        else:
            spans.append([r["i"], r["i"], cards])
    return spans


def page_views(records: list[dict], firm: int, key: Callable = lambda entry: entry, min_cards: int = PAGE_MIN, gap: int = PAGE_GAP,
               frames: int = PAGE_FRAMES) -> list[tuple[int, int]]:
    """Os trechos (o primeiro e o último quadro) em que uma página fica à vista: os quadros com `min_cards` cartas firmes ou mais,
    juntados quando a falta entre eles é de até `gap` quadros (a mão passa, um quadro tremido) e eles têm alguma carta em comum
    (`key`: a carta de uma entrada do índice); a página virando deixa mais que isso sem carta firme, ou mostra outras cartas. O
    trecho com menos de `frames` quadros é o relance de outra página na virada (na #16, as cartas da página 3 entre a 1 e a 2)
    e não conta. A página vazia, sem carta nenhuma, não aparece."""
    return [(a, b) for a, b, _ in _page_spans(records, firm, key, min_cards, gap) if b - a + 1 >= frames]


def sides(records: list[dict], firm: int, key: Callable = lambda entry: entry) -> list[str]:
    """O lado de cada página (`page_views`) no fichário aberto: "L" (esquerda) ou "R" (direita), pelo movimento das cartas na
    passagem de uma página para a seguinte (`_drift`: no fim de uma e no começo da outra). Virar a folha deixa a câmera onde
    está: a página nova fica do mesmo lado (virada a folha da direita, a da direita mostra a seguinte, e a da esquerda, o verso
    da que virou), e as cartas quase não andam. Passar para a página do lado anda as cartas: para a esquerda quando a câmera vai
    para a página da direita, e para a direita no contrário. Os lados saem da sequência que menos contraria as medidas (Viterbi,
    com a primeira página de preferência à direita, a primeira depois da capa). Vale para quem filma da esquerda para a direita
    e para quem volta da direita para a esquerda (o zigue-zague da #126: D, D, E, E, D, D...)."""
    views = page_views(records, firm, key)
    if not views:
        return []
    drift = _drift(records, firm, key)
    cost = {"L": 0.001, "R": 0.0}  # o custo da melhor sequência que termina em cada lado
    back: list[dict] = []
    for (_, b0), (a1, _) in zip(views, views[1:]):
        d = np.mean([v for v in (drift.get(b0 - 1), drift.get(b0), drift.get(a1 + 1), drift.get(a1 + 2)) if v is not None] or [0.0])
        step = {("L", "L"): max(0.0, abs(d) - FLIP_DRIFT), ("R", "R"): max(0.0, abs(d) - FLIP_DRIFT),
                ("L", "R"): max(0.0, d + PAN_DRIFT), ("R", "L"): max(0.0, PAN_DRIFT - d)}
        new, came = {}, {}
        for to in ("L", "R"):
            came[to] = min(("L", "R"), key=lambda fr: cost[fr] + step[fr, to])
            new[to] = cost[came[to]] + step[came[to], to]
        cost = new
        back.append(came)
    side = [min(cost, key=cost.get)]
    for came in reversed(back):
        side.append(came[side[-1]])
    return side[::-1]


def _drift(records: list[dict], firm: int, key: Callable) -> dict[int, float]:
    """O quanto as cartas firmes andaram na horizontal de um quadro para o seguinte (a mediana, em larguras do quadro), por quadro."""
    by_i = {r["i"]: r for r in records}
    cx = lambda m: float(np.mean(np.asarray(m["quad"])[:, 0]))  # noqa: E731
    out = {}
    for i, rec in by_i.items():
        before = [m for m in by_i.get(i - 1, {}).get("grid", []) if m["inliers"] >= firm]
        moves = []
        for m in (m for m in rec.get("grid", []) if m["inliers"] >= firm):
            same = [cx(o) for o in before if key(o["card"]) == key(m["card"])]
            if same:
                x = min(same, key=lambda v: abs(v - cx(m)))
                if abs(x - cx(m)) < 0.3:  # mais longe que isso é a outra cópia igual, não a mesma andando
                    moves.append(cx(m) - x)
        if moves:
            out[i] = float(np.median(moves))
    return out


def page_grid(records: list[dict], firm: int, key: Callable = lambda entry: entry) -> tuple[list, dict, list[set]]:
    """A grade de cada página do vídeo: os trechos de `page_views`, por quadro (a grade dele, o deslocamento dela na grade da
    página, a página) e, por página, as casas em que alguma carta firmou. A câmera anda pela página, e cada quadro só mostra
    parte dela: a grade do quadro (`lattice`) põe as cartas firmes dele em casas relativas, e os quadros da página se alinham
    pelas cartas em comum (a casa que mais cartas repetem)."""
    views = page_views(records, firm, key)
    by_i = {r["i"]: r for r in records}
    frames: dict[int, tuple] = {}  # quadro → (a grade dele, o deslocamento dela na grade da página, a página)
    cells_of: list[set] = []  # página → as casas em que alguma carta firmou
    for k, (a, b) in enumerate(views):
        placed: dict = {}  # carta → as casas da página em que ela já firmou
        # os quadros da página e os da beira dela (a carta firme um pouco antes ou depois do trecho), estes só com carta já posta
        for i in [*range(a, b + 1), *range(b + 1, b + PAGE_GAP + 1), *range(a - 1, a - PAGE_GAP - 1, -1)]:
            marks = [m for m in by_i.get(i, {}).get("grid", []) if m["inliers"] >= firm]
            lat = lattice([np.float32(m["quad"]) for m in marks], least=2) if i not in frames else None
            if lat is None:
                continue
            cells = [tuple(int(v) for v in c) for c in lat[0]]
            votes = Counter((p[0] - c[0], p[1] - c[1]) for m, c in zip(marks, cells) for p in placed.get(key(m["card"]), ()))
            if not votes and (placed or not a <= i <= b):
                continue  # duas cartas sem nenhuma já posta: não se sabe onde ficam na página
            # o quadro vizinho já posto desempata: de um quadro para o seguinte a carta anda bem menos que meio bolso, e a casa
            # dela na grade do vizinho é a da página. Sem isso, a página só de cópias iguais (as três Aurora de uma fileira, na
            # #124) empata os votos, e um quadro desalinhado dava à página uma quarta coluna
            near = next((frames[j] for j in (i - 1, i + 1, i - 2, i + 2) if j in frames and frames[j][2] == k), None)
            if near is not None:
                seen_at = [(page_cell({0: near}, 0, m["quad"]), c) for m, c in zip(marks, cells)]
                guess = Counter((g[1][0] - c[0], g[1][1] - c[1]) for g, c in seen_at if g is not None)
                if guess and (not votes or votes.get(guess.most_common(1)[0][0], 0) >= max(votes.values()) - 1):
                    votes = guess
            shift = votes.most_common(1)[0][0] if votes else (0, 0)
            frames[i] = (lat, shift, k)
            for m, c in zip(marks, cells):
                placed.setdefault(key(m["card"]), set()).add((c[0] + shift[0], c[1] + shift[1]))
        cells_of.append(set().union(*placed.values()))
    return views, frames, cells_of


def page_cell(frames: dict, i: int, quad) -> tuple[int, tuple[int, int]] | None:
    """A página e a casa na grade dela (`page_grid`) de um contorno no quadro `i`. Quadro sem grade, None."""
    if i not in frames or quad is None:
        return None
    (_, origin, _, _, basis, pitch), shift, k = frames[i]
    pos = np.linalg.inv(basis) @ (np.float64(quad).mean(axis=0) - origin)
    return k, (int(np.rint(pos[0] / pitch[0])) + shift[0], int(np.rint(pos[1] / pitch[1])) + shift[1])


def places(records: list[dict], firm: int, fps: float, items: list[dict], layout: tuple[int, int] = (3, 3),
           key: Callable = lambda entry: entry, card_of: Callable = lambda entry: entry) -> None:
    """O fichário virtual: a página (1, 2, ... na ordem do vídeo, os trechos de `page_views`) e o bolso ([fileira, coluna], a
    partir de 1, de cima para baixo e da esquerda para a direita) de cada carta e de cada item para conferir. A câmera anda
    pela página, e cada quadro só mostra parte dela: a grade de cada quadro (`lattice`) põe as cartas firmes dele em casas
    relativas, e os quadros da página se alinham pelas cartas em comum (a casa que mais cartas repetem). O bolso é a casa na
    grade da página, contada do canto de cima à esquerda das cartas vistas nela; a fileira ou a coluna da borda sem carta vista
    fica do lado em que os bolsos da página cabem nos quadros (a câmera mostra a página, e o bolso de fora dela cai fora). Cada item é posto pelo quadro dele (o do recorte, ou os da carta no trecho dela). Sem página, ou sem grade
    em quadro nenhum dela, fica sem bolso (`pocket` None). `layout`: as colunas e as fileiras da página (`page_summary`)."""
    views, frames, cells_of = page_grid(records, firm, key)
    by_i = {r["i"]: r for r in records}
    cell = lambda i, quad: page_cell(frames, i, quad)  # noqa: E731

    def page_of(t: float) -> int | None:
        return next((k for k, (a, b) in enumerate(views) if a / fps <= t <= (b + 1) / fps), None)

    found: dict[int, list] = {}
    for item in items:
        t, best_t = item.get("t") or 0.0, item.get("best_t")
        at = cell(int(round(best_t * fps)), item.get("best_quad")) if best_t is not None else None
        if at is None:  # o quadro do recorte sem grade: os quadros em que a carta firmou no trecho dela
            first, last = int(round(t * fps)) - PAGE_GAP, int(round((item.get("t_end") or t) * fps)) + PAGE_GAP
            seen = Counter(cell(i, m["quad"]) for i in range(first, last + 1) for m in by_i.get(i, {}).get("grid", [])
                           if m["inliers"] >= firm and card_of(m["card"]) == item.get("card_id"))
            seen.pop(None, None)
            at = seen.most_common(1)[0][0] if seen else cell(int(round(t * fps)), item.get("quad"))
        k = at[0] if at is not None else page_of(best_t if best_t is not None else t)
        item["page"], item["pocket"] = (k + 1 if k is not None else None), None
        if at is not None:
            found.setdefault(k, []).append((item, at[1]))
    for k, got in found.items():
        used = cells_of[k] | {at for _, at in got}  # as casas das cartas firmes da página e as dos itens
        col0, row0 = min(c for c, _ in used), min(r for _, r in used)
        cols, rows = max(c for c, _ in used) - col0 + 1, max(r for _, r in used) - row0 + 1
        shown = [f for f in frames.values() if f[2] == k]

        def inside(dc: int, dr: int) -> int:  # os bolsos da página, posta assim, que caem dentro dos quadros dela
            n = 0
            for (_, origin, _, _, basis, pitch), shift, _ in shown:
                for c in range(col0 - dc, col0 - dc + layout[0]):
                    for r in range(row0 - dr, row0 - dr + layout[1]):
                        x, y = origin + basis @ ((c - shift[0]) * pitch[0], (r - shift[1]) * pitch[1])
                        n += -EDGE <= x <= 1 + EDGE and -EDGE <= y <= 1 + EDGE
            return n

        # no empate, a página começa nas cartas vistas
        options = [(dc, dr) for dc in range(max(layout[0] - cols, 0) + 1) for dr in range(max(layout[1] - rows, 0) + 1)]
        dc, dr = max(options, key=lambda o: (inside(*o), -o[0], -o[1]))
        for item, (c, r) in got:
            item["pocket"] = [r - row0 + dr + 1, c - col0 + dc + 1]


def layout_of(records: list[dict], firm: int, views: list[tuple[int, int]]) -> tuple[int, int] | None:
    """Quantos bolsos tem a página (colunas, fileiras): a extensão maior da grade das cartas firmes em cada página, e a que mais
    páginas mostram vale para o álbum (3 × 3 num fichário de 9 bolsos). Sem grade em página nenhuma, None."""
    by_i = {r["i"]: r for r in records}
    extents = []
    for a, b in views:
        best = None
        for i in range(a, b + 1):
            grid = lattice([np.float32(m["quad"]) for m in by_i.get(i, {}).get("grid", []) if m["inliers"] >= firm])
            if grid is not None:
                cells = grid[0]
                ext = (int(cells[:, 0].max() - cells[:, 0].min()) + 1, int(cells[:, 1].max() - cells[:, 1].min()) + 1)
                if best is None or ext[0] * ext[1] > best[0] * best[1]:
                    best = ext
        extents.append(best)
    counts = Counter(e for e in extents if e)
    return max(counts, key=lambda e: (counts[e], e[0] * e[1])) if counts else None


def page_summary(records: list[dict], firm: int, fps: float, cards: list[dict], unsure: list[dict],
                 key: Callable = lambda entry: entry) -> dict | None:
    """A conta das páginas do álbum: quantas o vídeo mostrou (`page_views`), quantos bolsos tem a página (a grade das cartas
    firmes: a extensão maior de cada página, e a que mais páginas mostram vale para o álbum, 3 × 3 num fichário de 9 bolsos) e,
    por página, quantos lugares têm carta: os lugares distintos (`SAME_POCKET`) em que alguma carta firmou nos quadros dela, mais
    os das cartas e dos itens para conferir daquele trecho que não estão num desses lugares (o bolso olhado de perto; o item sem
    lugar, como o pedaço fraco, conta um). A página com menos lugares que bolsos tem bolsos sem carta identificada: vazios, fora
    do quadro ou sem leitura. Sem grade em página nenhuma, None."""
    views = page_views(records, firm, key)
    by_i = {r["i"]: r for r in records}
    places = []
    for a, b in views:
        seen = []
        for i in range(a, b + 1):
            quads = [np.float32(m["quad"]) for m in by_i.get(i, {}).get("grid", []) if m["inliers"] >= firm]
            seen += [q for q in quads if not any(_iou(q, o) >= SAME_POCKET for o in seen)]
        places.append(seen)
    layout = layout_of(records, firm, views)
    if layout is None:
        return None
    pockets = layout[0] * layout[1]
    loose = [0] * len(views)
    for c in [*cards, *unsure]:
        t = c.get("t") or 0.0
        k = next((k for k, (a, b) in enumerate(views) if a / fps <= t <= (b + 1) / fps), None)
        if k is None:
            continue  # a carta de relance na virada da página: fora das páginas
        quad = c.get("quad")
        if quad is None:
            loose[k] += 1
        elif not any(_iou(np.float32(quad), o) >= SAME_POCKET for o in places[k]):
            places[k].append(np.float32(quad))
    filled = [len(p) + n for p, n in zip(places, loose)]
    short = [{"t": round(a / fps, 1), "t_end": round((b + 1) / fps, 1), "missing": pockets - f}
             for (a, b), f in zip(views, filled) if f < pockets]
    return {"pages": len(views), "layout": list(layout), "pockets": pockets, "blank": sum(p["missing"] for p in short),
            "short_pages": short}


def crop(frame: np.ndarray, quad: np.ndarray) -> np.ndarray:
    """O bolso endireitado, com `MARGIN` de folga em volta (o bolso previsto pela grade pode sair um pouco deslocado)."""
    h, w = frame.shape[:2]
    c, u, v = _axes(quad)
    big = np.float32([c - u * (0.5 + MARGIN) - v * (0.5 + MARGIN), c + u * (0.5 + MARGIN) - v * (0.5 + MARGIN),
                      c + u * (0.5 + MARGIN) + v * (0.5 + MARGIN), c - u * (0.5 + MARGIN) + v * (0.5 + MARGIN)])
    out_w = round(SIDE * float(np.linalg.norm(u)) * w / max(float(np.linalg.norm(v)) * h, 1e-6))
    rect = np.float32([[0, 0], [out_w, 0], [out_w, SIDE], [0, SIDE]])
    return cv2.warpPerspective(frame, cv2.getPerspectiveTransform(big * np.float32([w, h]), rect), (out_w, SIDE), flags=cv2.INTER_AREA)


def _margin(quad: np.ndarray) -> float:
    """O quanto o contorno cabe no quadro: a menor distância de um canto à borda (negativa: o canto passa dela)."""
    q = np.asarray(quad)
    return float(min(q.min(), (1 - q).min()))


def inside(quad: np.ndarray, edge: float = 0.01) -> bool:
    return bool((np.asarray(quad) >= edge).all() and (np.asarray(quad) <= 1 - edge).all())


def read_name(rgb: np.ndarray, band, names: dict[str, str]) -> tuple[str, float] | None:
    """O nome de carta mais parecido com algum trecho do título lido (sem as palavras do estágio): (nome, semelhança)."""
    words = [w for w in (ocr.norm_name(x) for x in ocr.read_band(rgb, band).split()) if w and w not in STAGE_WORDS and not w.isdigit()]
    best = None
    for i in range(len(words)):
        for j in range(i + 1, min(len(words), i + 4) + 1):
            got = ocr.name_of(" ".join(words[i:j]), names)
            # no empate, o nome mais comprido ("Blastoise ex" e não "Blastoise", os dois lidos inteiros)
            if got and (best is None or (got[1], len(got[0])) > (best[1], len(best[0]))):
                best = got[:2]
    return best if best and best[1] >= NAME_MIN else None


def verify(gray: np.ndarray, images: list[tuple[str, np.ndarray]], sift=None) -> list[tuple[int, str]]:
    """Os pontos de cada imagem oficial (card_id, imagem em cinza) casados com o recorte: SIFT com o teste da razão no recorte
    e a homografia (RANSAC). Da mais casada para a menos."""
    sift = sift or cv2.SIFT_create(4000)
    kc, dc = sift.detectAndCompute(gray, None)
    if dc is None or len(kc) < 8:
        return []
    matcher = cv2.BFMatcher()
    out = []
    for cid, ref in images:
        ref = cv2.resize(ref, (gray.shape[1], gray.shape[0]), interpolation=cv2.INTER_AREA)
        kr, dr = sift.detectAndCompute(ref, None)
        if dr is None or len(kr) < 8:
            continue
        good = [m for m, n in (p for p in matcher.knnMatch(dr, dc, k=2) if len(p) == 2) if m.distance < 0.75 * n.distance]
        if len(good) < 8:
            out.append((0, cid))
            continue
        H, mask = cv2.findHomography(np.float32([kr[m.queryIdx].pt for m in good]), np.float32([kc[m.trainIdx].pt for m in good]),
                                     cv2.RANSAC, 6.0)
        out.append((int(mask.sum()) if H is not None and _sane(H, gray.shape[1], gray.shape[0]) else 0, cid))
    return sorted(out, reverse=True)


def _sane(H: np.ndarray, w: int, h: int) -> bool:
    """A imagem oficial projetada pela homografia cai no bolso como uma carta: um quadrilátero convexo, sem espelhar, com a
    área do bolso (`SANE_AREA`). A homografia degenerada junta pontos da moldura, igual em todas as cartas do Lorcana: na #126,
    a Wreck-It Ralph Ham Hands encantada casou 86 pontos com a Admiral Underpants apagada pelo reflexo, "dobrando" a carta
    (escala negativa); a certa dava 59, quase sem mudar de tamanho."""
    corners = cv2.perspectiveTransform(np.float32([[[0, 0]], [[w, 0]], [[w, h]], [[0, h]]]), H).reshape(4, 2)
    signed = 0.5 * sum(corners[i, 0] * corners[(i + 1) % 4, 1] - corners[(i + 1) % 4, 0] * corners[i, 1] for i in range(4))
    return bool(cv2.isContourConvex(corners.astype(np.float32))) and SANE_AREA[0] <= signed / (w * h) <= SANE_AREA[1]


def decide(scores: list[tuple[int, str]], name_of: Callable[[str], str], read: str | None = None,
           twin: Callable[[str], str] | None = None) -> tuple[str, int] | None:
    """A carta do bolso: a imagem mais casada, com `VERIFY_MIN` pontos e `VERIFY_RATIO` vezes a melhor de outra carta (`twin`,
    por padrão o nome: outra impressão do mesmo nome pode empatar, e o rodapé escolhe depois; no Lorcana, o nome e a versão,
    porque a outra versão é outra carta: a Wreck-It Ralph Ham Hands casou 86 pontos com a Admiral Underpants apagada da #126).
    Com o nome lido (`read`), a carta de outro nome precisa de `OTHER_NAME_MIN` pontos."""
    if not scores or scores[0][0] < VERIFY_MIN:
        return None
    best, cid = scores[0]
    if read is not None and name_of(cid) != read and best < OTHER_NAME_MIN:
        return None
    twin = twin or name_of
    other = max((n for n, c in scores[1:] if twin(c) != twin(cid)), default=0)
    return (cid, best) if best >= VERIFY_RATIO * other else None


def group_views(views: list[dict], gap: int = GROUP_GAP) -> list[list[dict]]:
    """As vistas dos bolsos que não firmaram (`i`, `quad`, `name`) juntadas por bolso: o mesmo lugar no quadro (`SAME_POCKET`) em
    vistas seguidas, até `gap` quadros uma da outra, sem dois nomes diferentes lidos no título (a página virou, e outra carta
    ocupa o lugar)."""
    groups: list[list[dict]] = []
    for v in sorted(views, key=lambda v: v["i"]):
        for g in reversed(groups):
            names = {x["name"] for x in g if x["name"]}
            if v["i"] - g[-1]["i"] <= gap and _iou(v["quad"], g[-1]["quad"]) >= SAME_POCKET and not (v["name"] and names and v["name"] not in names):
                g.append(v)
                break
        else:
            groups.append([v])
    return groups


def suggest(group: list[dict], printings_of: Callable[[str], list[str]], name_of: Callable[[str], str | None]) -> list[dict]:
    """As sugestões de um bolso que não firmou, a mais provável primeiro: os nomes lidos no título (o mais lido primeiro), cada um
    na impressão que a imagem oficial mais casou (sem comparação, a primeira de `printings_of`: as dos sets do scan); depois as
    cartas que o índice leve viu ali (`light`: card_id → pontos), as mais casadas primeiro, um nome uma vez."""
    points: dict[str, int] = {}
    light: dict[str, int] = {}
    for v in group:
        for p, cid in v["scores"]:
            points[cid] = max(points.get(cid, 0), p)
        for cid, p in v["light"].items():
            light[cid] = max(light.get(cid, 0), p)
    names = [v["name"] for v in group if v["name"]]
    out: list[dict] = []
    seen: set[str] = set()
    for name in sorted(set(names), key=lambda n: (-names.count(n), n)):
        prints = printings_of(name)
        if prints:
            seen.add(name)
            out.append({"card_id": max(prints, key=lambda c: points.get(c, 0)), "by": "título"})
    for cid in sorted(light, key=lambda c: -light[c]):
        name = name_of(cid)
        if name and name not in seen:
            seen.add(name)
            out.append({"card_id": cid, "by": "imagem"})
    return out[:SUGGESTIONS]


def inspect(settings, con, info, records: list[dict], fps: float, game: str, set_codes: list[str], known: set[str],
            short_side: int, firm: int, progress: Callable[[float | None, str], None],
            card_of: Callable[[int], str] | None = None) -> list[dict]:
    """Os bolsos vazios do vídeo do álbum, olhados de perto (`holes`, o título, `verify`). `known` são os nomes das cartas já
    achadas: sem a casa na página, só entra carta nova (com a casa, o bolso vazio é outra cópia). Devolve, no formato dos buracos da pilha (`scan._hole_items`), por carta achada: card_id,
    pontos, o trecho (quadros), o recorte (JPEG) e o contorno do bolso; e, por bolso que mostra carta nova sem firmar, as
    sugestões no lugar do card_id (`suggest`). `card_of` (entrada do índice → card_id) traz as cartas que o índice leve viu de
    leve no bolso."""
    from PIL import Image

    from .index import image_path
    from .video import read_frames

    band = TITLE_BANDS.get(game)
    if band is None:
        return []
    # a casa de cada bolso na página (`page_grid`): o bolso em que alguma carta firmou em outro quadro da página não é buraco, e
    # as vistas do mesmo bolso são um item só, mesmo com a câmera andando (o contorno no quadro muda; a casa, não)
    pages, frames, cells_of = page_grid(records, firm, card_of or (lambda entry: entry))
    layout = layout_of(records, firm, pages)
    plan: dict[int, list[tuple[np.ndarray, tuple | None]]] = {}
    seen: dict[tuple, list[tuple[float, int, np.ndarray]]] = {}  # o bolso da página → (o quanto cabe no quadro, quadro, contorno)
    for n, rec in enumerate(r for r in records if sum(m["inliers"] >= firm for m in r.get("grid", [])) >= MIN_CARDS):
        cards = [np.float32(m["quad"]) for m in rec["grid"] if m["inliers"] >= firm]
        for q in holes(cards, layout):
            if any(_iou(q, c) >= 0.3 for c in cards):
                continue
            at = page_cell(frames, rec["i"], q)
            if at is None:  # sem a casa na página: de `EVERY` em `EVERY` quadros, como antes
                if not n % EVERY and inside(q):
                    plan.setdefault(rec["i"], []).append((q, None))
            elif at[1] not in cells_of[at[0]] and _margin(q) >= -EDGE_OUT:
                seen.setdefault(at, []).append((_margin(q), rec["i"], q))
    # com a casa, os quadros em que o bolso aparece mais inteiro (o rente à borda sai cortado: a The Lamp da #126 só cabia
    # inteira em dois quadros, e o sorteio de 3 em 3 pegava os outros), afastados uns dos outros
    for at, views_ in seen.items():
        picked: list[int] = []
        for _, i, q in sorted(views_, key=lambda v: -v[0]):
            if all(abs(i - j) >= EVERY for j in picked):
                picked.append(i)
                plan.setdefault(i, []).append((q, at))
            if len(picked) == POCKET_VIEWS:
                break
    if not plan:
        return []
    rows = con.execute("SELECT id, name, name_pt, set_code, version FROM cards WHERE game = ?", (game,)).fetchall()
    names: dict[str, str] = {}
    for _, name, pt, _, _ in rows:
        names.setdefault(ocr.norm_name(name), name)
        if pt:
            names.setdefault(ocr.norm_name(pt), name)
    known_keys = {ocr.norm_name(n) for n in known}
    name_by_id = {r[0]: r[1] for r in rows}
    twin_of = {r[0]: (r[1], r[4] or "") for r in rows}.get if game == "lorcana" else None  # no Lorcana, a versão é outra carta
    images: dict[str, list[tuple[str, np.ndarray]]] = {}

    def candidates(base: str) -> list[tuple[str, np.ndarray]]:
        key = ocr.norm_name(base)
        if key not in images:
            found = [r for r in rows if key in ocr.norm_name(r[1]) or (r[2] and key in ocr.norm_name(r[2]))]
            found.sort(key=lambda r: r[3] not in set_codes)
            out = []
            for cid, _, _, code, _ in found:
                for lang in ("en", "pt"):
                    path = image_path(settings, code, cid, lang)
                    if path.exists():
                        out.append((cid, np.asarray(Image.open(path).convert("L"))))
                if len(out) >= 24:
                    break
            images[key] = out
        return images[key]

    by_name_rows: dict[str, list[tuple[str, str]]] = {}
    for cid, name, _, code, _ in rows:
        by_name_rows.setdefault(name, []).append((cid, code))
    printings_of = lambda name: [c for c, code in sorted(by_name_rows.get(name, []), key=lambda r: r[1] not in set_codes)]  # noqa: E731
    recs = {r["i"]: r for r in records}

    def light(i: int, quad) -> dict[str, int]:
        """As cartas novas que o índice leve viu de leve no bolso, naquele quadro (card_id → pontos)."""
        out: dict[str, int] = {}
        for m in recs.get(i, {}).get("grid", []) if card_of else []:
            if IMAGE_HINT <= m["inliers"] < firm and _iou(m["quad"], quad) >= SAME_POCKET:
                cid = card_of(m["card"])
                if ocr.norm_name(name_by_id.get(cid, "")) not in known_keys:
                    out[cid] = max(out.get(cid, 0), m["inliers"])
        return out

    turned = TURNED_BANDS.get(game)

    def title(pocket: np.ndarray) -> tuple[str, float] | None:
        """O nome lido no título do bolso; sem leitura, o do local guardado deitado (o recorte girado nos dois sentidos)."""
        got = read_name(pocket, band, names)
        for k in (-1, 1) if got is None and turned else ():
            got = read_name(np.ascontiguousarray(np.rot90(pocket, k)), turned, names)
            if got is not None:
                break
        return got

    sift = cv2.SIFT_create(4000)
    best: dict = {}  # o bolso da página (ou, sem a casa, a carta) → a carta achada nele
    views: list[dict] = []  # os bolsos com carta nova que não firmou, cada vista com o que se leu e se viu nela
    todo = sorted(plan)
    for i, frame in enumerate(read_frames(info, short_side, fps=fps)):
        if i > todo[-1]:
            break
        if i not in plan:
            continue
        progress(todo.index(i) / len(todo), f"Olhando os bolsos vazios do álbum ({todo.index(i) + 1}/{len(todo)})")
        for quad, at in plan[i]:
            pocket = crop(frame, quad)
            read = title(pocket)
            # com a casa na página, o bolso é a cópia: a mesma carta em outro bolso é outra cópia (as cinco Moana da #126)
            if read is not None and at is None and ocr.norm_name(read[0]) in known_keys:
                continue
            gray = cv2.cvtColor(pocket, cv2.COLOR_RGB2GRAY)
            scores = verify(gray, candidates(read[0]), sift) if read else []
            got = decide(scores, name_by_id.get, read[0] if read else None, twin_of)
            if got is None:
                seen_here = light(i, quad)
                if read is not None or seen_here:  # sem título nem imagem: o bolso vazio, ou nada que dê para sugerir
                    views.append({"i": i, "quad": quad, "at": at, "name": read[0] if read else None, "scores": scores, "light": seen_here,
                                  "sharp": sharpness(gray),
                                  "crop": cv2.imencode(".jpg", cv2.cvtColor(pocket, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 90])[1]})
                continue
            if at is None and ocr.norm_name(name_by_id[got[0]]) in known_keys:
                continue
            cid, points = got
            seen = best.get(at or cid)
            if seen is None or points > seen["points"]:
                jpg = cv2.imencode(".jpg", cv2.cvtColor(pocket, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 90])[1]
                best[at or cid] = {"card_id": cid, "points": points, "start": min(i, seen["start"]) if seen else i,
                                   "end": max(i, seen["end"]) if seen else i, "best": i, "crop": jpg, "at": at,
                                   "quad": np.asarray(quad).round(4).tolist(), "by": "bolso"}
            else:
                seen["start"], seen["end"] = min(i, seen["start"]), max(i, seen["end"])
    # sem a casa, duas impressões do mesmo nome no mesmo bolso: fica a mais casada (o rodapé acerta a impressão depois); e o
    # bolso sem casa com o nome de um bolso com casa é o mesmo bolso, num quadro em que a grade não se alinhou à página
    by_name: dict[str, dict] = {}
    pocketed = {ocr.norm_name(name_by_id[f["card_id"]]) for f in best.values() if f["at"] is not None}
    for found in best.values():
        key = ocr.norm_name(name_by_id[found["card_id"]])
        if found["at"] is not None or key in pocketed:
            continue
        if key not in by_name or found["points"] > by_name[key]["points"]:
            by_name[key] = found
    found = [f for f in best.values() if f["at"] is not None] + list(by_name.values())
    taken = {f["at"] for f in found if f["at"] is not None}
    unknown = []
    for group in group_views([v for v in views if v["at"] is None]) + _by_cell(views):
        lo, hi = group[0]["i"], group[-1]["i"]
        quad = np.median(np.float32([v["quad"] for v in group]), axis=0)
        if group[0]["at"] is not None:
            if group[0]["at"] in taken:
                continue  # o bolso em que a carta firmou num quadro: as outras vistas dele não viram item
        else:
            # a página das vistas: no mesmo lugar da mesma página, a carta é a mesma (na virada, o relance de outra não conta)
            a, b = next(((a, b) for a, b in pages if a <= lo <= b), (lo, hi))
            near = [m["quad"] for r in records if a <= r["i"] <= max(b, hi) for m in r.get("grid", []) if m["inliers"] >= firm]
            near += [f["quad"] for f in found if f["start"] <= max(b, hi) and a <= f["end"]]
            if any(_iou(q, quad) >= SAME_POCKET for q in near):
                continue  # alguma carta firmou nesse lugar da página: o bolso é dela, só não firmou nessas vistas
        suggestions = suggest(group, printings_of, name_by_id.get)
        if suggestions:
            top = max(group, key=lambda v: v["sharp"])
            unknown.append({"suggestions": suggestions, "start": lo, "end": hi, "best": top["i"], "crop": top["crop"],
                            "quad": quad.round(4).tolist(), "by": "bolso"})
    for f in found:
        f.pop("at")
    return sorted(found + unknown, key=lambda f: f["start"])


def _by_cell(views: list[dict]) -> list[list[dict]]:
    """As vistas com casa na página juntadas por bolso (a página e a casa), na ordem do vídeo."""
    groups: dict[tuple, list[dict]] = {}
    for v in sorted(views, key=lambda v: v["i"]):
        if v["at"] is not None:
            groups.setdefault(v["at"], []).append(v)
    return list(groups.values())


def _iou(a: np.ndarray, b: np.ndarray) -> float:
    a, b = np.asarray(a, np.float32), np.asarray(b, np.float32)
    inter, _ = cv2.intersectConvexConvex(a, b)
    union = cv2.contourArea(a) + cv2.contourArea(b) - inter
    return float(inter / union) if union > 0 else 0.0
