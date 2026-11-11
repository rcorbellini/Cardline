"""O desenho do bichinho: sprites de 16×16 pixels, gerados da semente dele, do elemento, da fase e das formas.

- **A semente** decide o corpo (uma curva com cinco medidas, não uma lista de modelos), as orelhas, a cauda, os braços,
  os pés, os olhos, a boca, o desenho da pele e o desvio da cor. São milhões de combinações: dois bichinhos iguais são
  raros.
- **O elemento** dá o tom da cor (a brasa é vermelha, a maré é azul) e o enfeite da cabeça; o segundo elemento, a cor
  do destaque. Quando o elemento muda, a cor muda junto.
- **A fase** dá o tamanho e o que já apareceu: o filhote é só o corpo, o jovem ganha as orelhas e a primeira forma, o
  adulto ganha a cauda, os braços e a marca do jeito como foi criado, e o veterano, a segunda forma.
- **As formas** (`form`, `form2`: o que o treino mais puxou) mudam o corpo: braços fortes, a pedra na testa, a cauda
  longa, as asas, o casco, a barriga. O jeito (`style`) deixa uma marca: as bochechas do dengoso, o lenço do
  disciplinado, os espinhos do arisco, a pedra do sereno.

Cada quadro são 16 linhas de 16 caracteres: `.` é vazio e `1` a `5` são as cores da paleta (contorno, corpo, sombra,
claro e destaque). A página só pinta os quadros num canvas e os anima (`app.js`, "o bichinho"); o desenho mora aqui
para ser testado e para o mesmo bichinho sair igual em qualquer tela.

Os bichinhos são criações do cardline: nenhum imita personagem de jogo ou de desenho.
"""

from __future__ import annotations

import colorsys
import functools
import math
import random

SIZE = 16
MID = SIZE // 2  # o corpo é espelhado: a metade esquerda termina na coluna MID - 1
FLOOR = 14  # a linha dos pés
EMPTY, LINE, BODY, SHADE, LIGHT, ACCENT = ".", "1", "2", "3", "4", "5"

# o tom (graus), a saturação e a luz do corpo de cada elemento
TONES = {"brasa": (10, .78, .54), "mare": (212, .66, .55), "folha": (122, .46, .49), "raio": (47, .86, .56),
         "sombra": (272, .48, .57), "rocha": (205, .14, .63), "neutro": (36, .30, .75)}
EARS = ("nenhuma", "ponta", "redonda", "longa", "chifre", "antena", "topete", "barbatana")
TAILS = ("nenhuma", "toco", "longa", "espiral", "chama", "tufo")
ARMS = ("nenhum", "cotoco", "erguido")
FEET = ("dois", "largo", "juntos")
EYES = ("ponto", "alto", "olhao", "brilho", "ciclope")
MOUTHS = ("traco", "presa", "bico")
PATTERNS = ("barriga", "pintas", "listras", "liso", "mascara", "meia", "capuz")
DIMS = {"filhote": (7, 4), "jovem": (9, 5), "adulto": (11, 6), "veterano": (12, 6)}  # altura e meia largura do corpo
POSES = ("idle", "blink", "happy", "eat", "sleep", "angry", "sad", "watch", "walk", "attack", "guard", "hurt")
OLDER = {"filhote": 0, "jovem": 1, "adulto": 2, "veterano": 3}


def _hex(h: float, s: float, l: float) -> str:  # noqa: E741 - h, s, l são os nomes de sempre
    r, g, b = colorsys.hls_to_rgb((h % 360) / 360, max(0.0, min(1.0, l)), max(0.0, min(1.0, s)))
    return f"#{round(r * 255):02x}{round(g * 255):02x}{round(b * 255):02x}"


def palette(seed: int, element: str, element2: str | None = None) -> list[str]:
    """As cinco cores do bichinho: o tom do elemento, desviado pela semente, e o destaque no tom do segundo elemento (ou
    num tom vizinho, quando ele só tem um)."""
    rng = random.Random(seed ^ 0xC0105)
    h, s, l = TONES.get(element, TONES["neutro"])  # noqa: E741
    h += rng.uniform(-20, 20)
    s = max(.08, s + rng.uniform(-.1, .1))
    l += rng.uniform(-.06, .06)  # noqa: E741
    turn = rng.choice((150, 180, 210, 40, -40))
    if element2 and element2 in TONES and element2 != element:
        ah, asat, al = TONES[element2]
        accent = _hex(ah, max(.5, asat), min(.68, al + .06))
    else:
        accent = _hex(h + turn, .8, .62)
    return [_hex(h, min(.6, s), .13), _hex(h, s, l), _hex(h - 8, s, l - .17), _hex(h + 10, min(1.0, s + .1), .9), accent]


@functools.lru_cache(maxsize=512)
def _genes(seed: int) -> dict:
    rng = random.Random(seed)
    pinch = rng.choice((0.0, 0.0, rng.uniform(.12, .38)))
    return {
        # o corpo: quanto da altura é a curva de cima, o quão quadrada ela é, a cintura e as larguras de cima e de baixo
        "dome": rng.uniform(.25, .62), "square": rng.uniform(.45, 1.15), "pinch": pinch, "neck": rng.uniform(.38, .6),
        "head": rng.choice((1.0, 1.0, rng.uniform(.68, .95))), "hips": rng.choice((1.0, 1.0, rng.uniform(.62, .95))),
        "taper": rng.choice((0, 1, 1, 2)), "hem": rng.random() < .15,
        "ears": rng.choice(EARS), "tail": rng.choice(TAILS), "arms": rng.choice(ARMS), "feet": rng.choice(FEET),
        "eyes": rng.choice(EYES), "apart": rng.choice((1, 2)), "mouth": rng.choice(MOUTHS), "pattern": rng.choice(PATTERNS),
        "bump": [rng.randrange(100) for _ in range(4)], "spots": [(rng.random(), rng.random()) for _ in range(4)],
    }


def _profile(g: dict, height: int, width: int) -> list[int]:
    """A meia largura de cada linha do corpo, de cima para baixo."""
    rows = []
    for i in range(height):
        t = (i + .5) / height
        cap = math.sqrt(max(0.0, 1 - (1 - min(1.0, t / g["dome"])) ** 2)) ** g["square"]
        waist = 1 - g["pinch"] * math.exp(-((t - g["neck"]) / .13) ** 2)
        part = g["head"] if t < g["neck"] else g["hips"]
        h = width * cap * waist * part + .35
        if i >= height - g["taper"]:
            h -= (i - (height - g["taper"]) + 1) * .8
        rows.append(max(2, min(width, round(h))))
    rows[0] = min(rows[0], max(2, width - 1))  # o topo nunca é reto de ponta a ponta
    return rows


def _put(grid: list[list[str]], row: int, col: int, color: str, mirror: bool = True) -> None:
    for c in ((col, SIZE - 1 - col) if mirror else (col,)):
        if 0 <= row < SIZE and 0 <= c < SIZE:
            grid[row][c] = color


def _tint(grid: list[list[str]], row: int, col: int, color: str, mirror: bool = True) -> None:
    """Pinta só onde já existe corpo (uma marca na pele)."""
    for c in ((col, SIZE - 1 - col) if mirror else (col,)):
        if 0 <= row < SIZE and 0 <= c < SIZE and grid[row][c] != EMPTY:
            grid[row][c] = color


def _body(genes: dict, element: str, stage: str, forms: tuple[str, ...], style: str | None,
          squash: bool) -> tuple[list[list[str]], dict]:
    """O corpo sem rosto, com as partes da fase, o enfeite do elemento e as marcas das formas. Devolve a grade e onde
    ficam o rosto e os pés. `squash`: uma linha mais baixo (o quadro da respiração)."""
    age = OLDER[stage]
    height, width = DIMS[stage]
    if "forca" in forms:
        width = min(7, width + 1)
    if "vida" in forms:
        height += 1
    if "velocidade" in forms and "forca" not in forms and width > 4:
        width -= 1
    if squash:
        height -= 1
    prof = _profile(genes, height, width)
    for k, bump in enumerate(genes["bump"][:2]):  # duas linhas um pixel mais largas ou estreitas: cada um tem o seu jeito
        i = 1 + bump % max(1, height - 2)
        prof[i] = max(2, min(width, prof[i] + (1 if k == 0 else -1)))
    top = FLOOR - height
    grid = [[EMPTY] * SIZE for _ in range(SIZE)]
    for i, h in enumerate(prof):
        for c in range(MID - h, MID):
            _put(grid, top + i, c, BODY)
    bottom = FLOOR - 1
    if genes["hem"]:  # a barra ondulada
        for c in range(MID - prof[-1], MID, 2):
            _put(grid, bottom, c, EMPTY)
    for i in range(max(1, height * 2 // 3), height):  # a sombra embaixo
        _tint(grid, top + i, MID - prof[i], SHADE)
    eye_row = top + max(1, round(height * .36))
    mid_row = top + height // 2
    side = MID - prof[mid_row - top] - 1  # a coluna logo fora do corpo, no meio
    right = SIZE - 1 - (MID - prof[-2])  # a última coluna do corpo, perto do chão (a cauda sai dali)

    pattern = "barriga" if "vida" in forms else genes["pattern"]
    if pattern == "barriga":
        for i in range(height // 2 + 1, height - 1):
            for c in range(MID - max(1, prof[i] - 2), MID):
                _tint(grid, top + i, c, LIGHT)
    elif pattern == "pintas":
        for fx, fy in genes["spots"]:
            i = int(fy * (height - 1))
            c = MID - 1 - int(fx * max(1, prof[i] - 1))
            if top + i not in (eye_row, eye_row + 1, eye_row + 2):
                _tint(grid, top + i, c, SHADE)
    elif pattern == "listras":
        for i in range(0, max(1, eye_row - top - 1), 2):
            for c in range(MID - prof[i], MID):
                _tint(grid, top + i, c, SHADE)
    elif pattern == "mascara":
        for c in range(MID - prof[eye_row - top], MID):
            _tint(grid, eye_row, c, SHADE)
    elif pattern == "meia":
        for i in range(height - 2, height):
            for c in range(MID - prof[i], MID):
                _tint(grid, top + i, c, LIGHT)
    elif pattern == "capuz":
        for i in range(0, max(1, eye_row - top - 1)):
            for c in range(MID - prof[i], MID):
                _tint(grid, top + i, c, SHADE)

    # as orelhas (do jovem em diante); as do meio da cabeça ocupam o lugar do enfeite do elemento
    ears = genes["ears"] if age >= 1 else "nenhuma"
    ec = MID - max(2, prof[0] - (0 if prof[0] <= 3 else 1))
    if ears == "ponta":
        _put(grid, top - 1, ec, BODY)
        _put(grid, top - 2, ec, BODY)
    elif ears == "redonda":
        for r, c in ((top - 1, ec), (top - 1, ec - 1), (top - 2, ec), (top - 2, ec - 1)):
            _put(grid, r, c, BODY)
        _put(grid, top - 1, ec, LIGHT)
    elif ears == "longa":
        for r in (top - 1, top - 2, top - 3):
            _put(grid, r, ec, BODY)
        _put(grid, top - 2, ec, LIGHT)
    elif ears == "chifre":
        _put(grid, top - 1, ec, LIGHT)
        _put(grid, top - 2, ec - 1, LIGHT)
    elif ears == "antena":
        _put(grid, top - 1, MID - 2, SHADE)
        _put(grid, top - 2, MID - 3, ACCENT)
    elif ears == "topete":
        _put(grid, top - 1, MID - 1, BODY)
        _put(grid, top - 2, MID - 1, BODY, mirror=False)
        _put(grid, top - 3, MID, SHADE, mirror=False)
    elif ears == "barbatana":
        _put(grid, top - 1, MID - 1, ACCENT)
        _put(grid, top - 2, MID, ACCENT, mirror=False)

    # o enfeite do elemento, em cima da cabeça ou dos lados
    h0 = prof[0]
    center_free = ears not in ("topete", "barbatana", "antena")
    if element == "brasa" and center_free:
        _put(grid, top - 1, MID - 1, ACCENT)
        _put(grid, top - 2, MID - 1, ACCENT, mirror=False)
        _put(grid, top - 3, MID, LIGHT, mirror=False)
    elif element == "mare":
        _put(grid, mid_row, side, ACCENT)
        _put(grid, mid_row - 1, side - 1, ACCENT)
    elif element == "folha" and center_free:
        _put(grid, top - 1, MID - 1, SHADE)
        _put(grid, top - 2, MID - 2, ACCENT)
        _put(grid, top - 2, MID - 3, ACCENT, mirror=False)
    elif element == "raio" and ears in ("nenhuma", "antena", "topete", "barbatana"):
        _put(grid, top - 1, MID - h0, BODY)
        _put(grid, top - 2, MID - h0, ACCENT)
    elif element == "sombra" and ears in ("nenhuma", "antena", "topete", "barbatana"):
        _put(grid, top - 1, MID - h0, LIGHT)
        _put(grid, top - 2, MID - h0 - 1, LIGHT)
    elif element == "rocha":
        _tint(grid, top, MID - h0, ACCENT)
        _tint(grid, top + 1, MID - 1, SHADE)
    elif element == "neutro" and center_free:
        _put(grid, top - 1, MID - 1, BODY)
        _put(grid, top - 2, MID - 1, ACCENT)
    if element in ("brasa", "folha", "raio", "sombra") and not (center_free if element in ("brasa", "folha") else
                                                               ears in ("nenhuma", "antena", "topete", "barbatana")):
        _tint(grid, max(top, eye_row - 2), MID - 1, ACCENT)  # sem lugar na cabeça, o elemento vira a marca na testa

    # a cauda e os braços (do adulto em diante, ou antes, quando a forma pede)
    tail = "longa" if "destreza" in forms else (genes["tail"] if age >= 2 else "nenhuma")
    if tail == "toco":
        _put(grid, bottom - 1, right + 1, BODY, mirror=False)
    elif tail == "longa":
        _put(grid, bottom - 1, right + 1, BODY, mirror=False)
        _put(grid, bottom - 2, right + 2, BODY, mirror=False)
        _put(grid, bottom - 3, right + 2, ACCENT, mirror=False)
    elif tail == "espiral":
        _put(grid, bottom - 1, right + 1, BODY, mirror=False)
        _put(grid, bottom - 2, right + 2, BODY, mirror=False)
        _put(grid, bottom - 3, right + 1, SHADE, mirror=False)
    elif tail == "chama":
        _put(grid, bottom - 1, right + 1, BODY, mirror=False)
        _put(grid, bottom - 2, right + 2, ACCENT, mirror=False)
        _put(grid, bottom - 3, right + 2, LIGHT, mirror=False)
    elif tail == "tufo":
        _put(grid, bottom - 1, right + 1, SHADE, mirror=False)
        _put(grid, bottom - 2, right + 1, LIGHT, mirror=False)
    arms = "erguido" if "forca" in forms else (genes["arms"] if age >= 2 else "nenhum")
    if arms != "nenhum":
        _put(grid, mid_row, side, BODY)
        if arms == "erguido":
            _put(grid, mid_row - 1, side - 1, BODY)
            if "forca" in forms:
                _put(grid, mid_row - 2, side - 1, SHADE)

    # as formas: o que o treino mais puxou
    if "inteligencia" in forms:  # a pedra na testa
        _tint(grid, max(top, eye_row - 2), MID - 1, ACCENT)
        _put(grid, top - 1, MID - 1, LIGHT) if center_free and element in ("mare", "rocha", "raio", "sombra") else None
    if "velocidade" in forms:  # as asas
        _put(grid, top + 2, MID - prof[2] - 1, LIGHT)
        _put(grid, top + 1, MID - prof[2] - 2, LIGHT)
        _put(grid, top + 3, MID - prof[3] - 1, LIGHT) if height > 8 else None
    if "defesa" in forms:  # o casco
        for i in range(2):
            for c in range(MID - prof[i], MID):
                _tint(grid, top + i, c, SHADE)
        _tint(grid, top, MID - 1, LIGHT)
    # o jeito como foi criado
    if style == "mimado":  # as bochechas
        _tint(grid, eye_row + 1, MID - 2 - genes["apart"], ACCENT)
    elif style == "disciplinado":  # o lenço
        for c in range(MID - 2, MID):
            _tint(grid, min(bottom - 1, eye_row + 4), c, ACCENT)
    elif style == "selvagem":  # os espinhos nas costas
        for i in (1, 3):
            if i < height - 2:
                _put(grid, top + i, MID - prof[i] - 1, SHADE)
    elif style == "equilibrado":  # a pedra no peito
        _tint(grid, min(bottom - 1, eye_row + 4), MID - 1, LIGHT, mirror=False)
    return grid, {"top": top, "eye_row": eye_row, "feet": max(1, prof[-1] - 2), "width": width}


def _outline(grid: list[list[str]]) -> None:
    filled = [(r, c) for r in range(SIZE) for c in range(SIZE) if grid[r][c] != EMPTY]
    for r, c in filled:
        for rr, cc in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
            if 0 <= rr < SIZE and 0 <= cc < SIZE and grid[rr][cc] == EMPTY:
                grid[rr][cc] = LINE


def _face(grid: list[list[str]], genes: dict, at: dict, pose: str, frame: int) -> None:
    row, apart = at["eye_row"], (1 if at["width"] <= 4 else genes["apart"])
    col = MID - 1 - apart  # o olho da esquerda (o outro é o espelho)
    look = 1 if pose == "watch" and frame == 0 else 0
    closed = pose in ("blink", "sleep", "guard") or (pose == "happy" and frame == 1)
    style = genes["eyes"] if at["width"] > 4 else ("ciclope" if genes["eyes"] == "ciclope" else "ponto")

    def eye(r: int, c: int, color: str) -> None:
        for cc in (c + look, SIZE - 1 - c + look):
            if 0 <= cc < SIZE and grid[r][cc] != EMPTY:
                grid[r][cc] = color

    if style == "ciclope":  # um olho só, no meio
        if pose == "hurt":
            grid[row][MID - 1] = grid[row][MID] = LIGHT
        elif closed:
            for cc in (MID - 2, MID - 1, MID, MID + 1):
                if grid[row][cc] != EMPTY:
                    grid[row][cc] = LINE
        else:
            r = row + (1 if pose == "sad" else 0)
            grid[r - 1][MID - 1] = grid[r - 1][MID] = LIGHT
            grid[r][MID - 1 + look] = LINE
            grid[r][MID - look] = LIGHT
            if pose in ("angry", "attack"):
                grid[r - 1][MID - 1] = grid[r - 1][MID] = LINE
    elif pose == "hurt":
        eye(row, col, LIGHT)
    elif closed:
        eye(row, col, LINE)
        if pose != "happy":
            for cc in (col - 1, SIZE - col):  # o olho fechado é um traço
                if grid[row][cc] != EMPTY:
                    grid[row][cc] = LINE
    else:
        r = row + (1 if pose == "sad" else 0)
        if style == "olhao":
            eye(r - 1, col, LIGHT)
            eye(r, col, LINE)
        elif style == "alto":
            eye(r - 1, col, LINE)
            eye(r, col, LINE)
        elif style == "brilho":
            eye(r, col, LINE)
            eye(r - 1, col, LINE)
            eye(r - 1, col - 1, LIGHT)
        else:
            eye(r, col, LINE)
        if pose in ("angry", "attack"):  # as sobrancelhas
            for cc in (col + 1, SIZE - 2 - col):
                if grid[row - 1][cc] != EMPTY:
                    grid[row - 1][cc] = LINE
        if pose == "sad":  # a lágrima
            grid[r + 1][col] = LIGHT if grid[r + 1][col] != EMPTY else EMPTY
    mouth = row + 2
    if pose in ("sleep", "blink", "guard", "watch", "walk", "idle"):
        if pose != "sleep":
            grid[mouth][MID - 1] = grid[mouth][MID] = ACCENT if genes["mouth"] == "bico" else LINE
            if genes["mouth"] == "presa" and grid[mouth + 1][MID - 1] != EMPTY:
                grid[mouth + 1][MID - 1] = LIGHT
    elif pose in ("happy", "attack") or (pose == "eat" and frame == 0):
        for r in (mouth, mouth + 1):  # a boca aberta
            grid[r][MID - 1] = grid[r][MID] = LINE
        grid[mouth + 1][MID - 1] = grid[mouth + 1][MID] = ACCENT if pose != "attack" else LINE
    elif pose in ("eat", "angry"):
        grid[mouth][MID - 2] = grid[mouth][MID - 1] = grid[mouth][MID] = grid[mouth][MID + 1] = LINE
    elif pose in ("sad", "hurt"):
        grid[mouth][MID - 1] = grid[mouth][MID] = LINE
        grid[mouth + 1][MID - 2] = grid[mouth + 1][MID + 1] = LINE


def _forms(form: str | None, form2: str | None) -> tuple[str, ...]:
    return tuple(f for f in (form, form2) if f)


@functools.lru_cache(maxsize=4096)
def _frame(seed: int, element: str, stage: str, forms: tuple[str, ...], style: str | None, pose: str, index: int) -> tuple[str, ...]:
    genes = _genes(seed)
    squash = (pose in ("idle", "sleep", "eat") and index == 1) or pose == "guard"
    grid, at = _body(genes, element, stage, forms, style, squash)
    _face(grid, genes, at, pose, index)
    lifted = pose == "walk" and index == 1
    feet = [MID - 1 - at["feet"], MID - at["feet"]]  # os pés (no passo, um sobe)
    if genes["feet"] == "largo":
        feet.insert(0, feet[0] - 1)
    elif genes["feet"] == "juntos":
        feet = [MID - 2, MID - 1]
    for c in feet:
        if 0 <= c < SIZE:
            grid[FLOOR][c] = LINE
            if not lifted:
                grid[FLOOR][SIZE - 1 - c] = LINE
    _outline(grid)
    return tuple("".join(r) for r in grid)


def frame(seed: int, element: str, stage: str, form: str | None, pose: str, index: int = 0, style: str | None = None,
          form2: str | None = None) -> list[str]:
    """Um quadro do bichinho: 16 linhas de 16 caracteres."""
    return list(_frame(seed, element, stage if stage in DIMS else "filhote", _forms(form, form2), style, pose, index))


def egg(seed: int) -> list[list[str]]:
    """O ovo, antes de nascer: dois quadros (ele balança)."""
    rng = random.Random(seed)
    spots = [(rng.randrange(5, 12), rng.randrange(1, 4)) for _ in range(4)]
    frames = []
    for lean in (0, 1):
        grid = [[EMPTY] * SIZE for _ in range(SIZE)]
        for i in range(10):
            h = (2, 3, 4, 4, 5, 5, 5, 5, 4, 3)[i]
            for c in range(MID - h, MID):
                _put(grid, 4 + i, c, LIGHT)
        for r, c in spots:
            if grid[r][MID - c] != EMPTY:
                _put(grid, r, MID - c, ACCENT, mirror=(r + c) % 2 == 0)
        if lean:
            grid = [row[1:] + [EMPTY] if r < 8 else row for r, row in enumerate(grid)]
        _outline(grid)
        frames.append(["".join(r) for r in grid])
    return frames


def sprite(seed: int, element: str, stage: str, form: str | None = None, poses: tuple[str, ...] = POSES,
           style: str | None = None, form2: str | None = None, element2: str | None = None) -> dict:
    """Todos os quadros que a página anima, por pose, e a paleta."""
    two = {"idle", "happy", "eat", "sleep", "watch", "walk"}
    return {"palette": palette(seed, element, element2),
            "frames": {p: [frame(seed, element, stage, form, p, i, style, form2) for i in range(2 if p in two else 1)]
                       for p in poses}}


def traits(seed: int) -> dict:
    """O que a semente decide no desenho (para os testes e para quem quer entender por que ele saiu assim)."""
    g = _genes(seed)
    return {k: g[k] for k in ("ears", "tail", "arms", "feet", "eyes", "mouth", "pattern")}
