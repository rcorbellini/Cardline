"""O desenho do bichinho: sprites de 16×16 pixels, gerados da semente dele (o corpo, os olhos, as manchas), do elemento
(a cor e o enfeite da cabeça), da fase (o tamanho) e da forma de adulto (o que o treino mais puxou).

Cada quadro são 16 linhas de 16 caracteres: `.` é vazio e `1` a `5` são as cores da paleta (contorno, corpo, sombra,
claro e destaque). A página só pinta os quadros num canvas e os anima (`app.js`, "o bichinho"); o desenho mora aqui
para ser testado e para o mesmo bichinho sair igual em qualquer tela.

Os bichinhos são criações do cardline: nenhum imita personagem de jogo ou de desenho.
"""

from __future__ import annotations

import math
import random

SIZE = 16
MID = SIZE // 2  # o corpo é espelhado: a metade esquerda termina na coluna MID - 1
FLOOR = 14  # a linha dos pés
EMPTY, LINE, BODY, SHADE, LIGHT, ACCENT = ".", "1", "2", "3", "4", "5"

# contorno, corpo, sombra, claro, destaque
PALETTES = {
    "brasa": ("#3b1210", "#e8502f", "#a8321f", "#ffd9a0", "#ffb22e"),
    "mare": ("#0e2340", "#3c8dd9", "#2560a8", "#d8f1ff", "#7fe0e6"),
    "folha": ("#12301c", "#4caf50", "#2f7d3a", "#e4f7c8", "#f2c531"),
    "raio": ("#3a2c08", "#f2c531", "#c9951c", "#fff7d1", "#ff8a3d"),
    "sombra": ("#1c1230", "#8e5cc7", "#5f3a94", "#ecdcff", "#ff7ac0"),
    "rocha": ("#20262c", "#97a3ae", "#66727d", "#eef2f5", "#64d2ff"),
    "neutro": ("#2b2520", "#cfc4b0", "#a3977f", "#fffaf0", "#e58fc0"),
}
SHAPES = ("bola", "gota", "cubo", "pera", "fantasma", "cogumelo")
PATTERNS = ("barriga", "pintas", "listras", "liso")
EYES = ("ponto", "alto", "olhao")
DIMS = {"filhote": (7, 4), "jovem": (9, 5), "adulto": (11, 6), "veterano": (12, 7)}  # altura e meia largura do corpo
POSES = ("idle", "blink", "happy", "eat", "sleep", "angry", "sad", "watch", "walk", "attack", "guard", "hurt")


def _profile(shape: str, height: int, width: int) -> list[int]:
    """A meia largura de cada linha do corpo, de cima para baixo."""
    rows = []
    for i in range(height):
        t = (i + .5) / height
        if shape == "bola":
            h = width * math.sqrt(max(0.0, 1 - (2 * t - 1) ** 2)) + .4
        elif shape == "gota":
            h = width * (.3 + .7 * min(1.0, t * 1.5)) - (1 if i == height - 1 else 0)
        elif shape == "cubo":
            h = width - (1 if i in (0, height - 1) else 0)
        elif shape == "pera":
            h = width * (.62 if t < .42 else 1.0) - (1 if i in (0, height - 1) else 0)
        elif shape == "fantasma":
            h = width * math.sqrt(max(0.0, 1 - (1 - min(1.0, t * 2.2)) ** 2)) + .4
        else:  # cogumelo: o chapéu largo e o pé estreito
            h = (width - (1 if i == 0 else 0)) if t < .5 else max(2.0, width * .5)
        rows.append(max(2, min(width, round(h))))
    return rows


def _genes(seed: int) -> dict:
    rng = random.Random(seed)
    return {"shape": rng.choice(SHAPES), "pattern": rng.choice(PATTERNS), "eyes": rng.choice(EYES),
            "apart": rng.choice((1, 2)), "bump": [rng.randrange(100) for _ in range(4)],
            "spots": [(rng.random(), rng.random()) for _ in range(3)]}


def _put(grid: list[list[str]], row: int, col: int, color: str, mirror: bool = True) -> None:
    for c in ((col, SIZE - 1 - col) if mirror else (col,)):
        if 0 <= row < SIZE and 0 <= c < SIZE:
            grid[row][c] = color


def _body(genes: dict, element: str, stage: str, form: str | None, squash: bool) -> tuple[list[list[str]], dict]:
    """O corpo sem rosto, com o enfeite do elemento e a marca da forma de adulto. Devolve a grade e onde ficam o rosto e
    os pés. `squash`: uma linha mais baixo (o quadro da respiração)."""
    height, width = DIMS[stage]
    if squash:
        height -= 1
    prof = _profile(genes["shape"], height, width)
    for k, bump in enumerate(genes["bump"][:2]):  # duas linhas um pixel mais largas ou estreitas: cada um tem o seu jeito
        i = 1 + bump % max(1, height - 2)
        prof[i] = max(2, min(width, prof[i] + (1 if k == 0 else -1)))
    top = FLOOR - height
    grid = [[EMPTY] * SIZE for _ in range(SIZE)]
    for i, h in enumerate(prof):
        for c in range(MID - h, MID):
            _put(grid, top + i, c, BODY)
    bottom = FLOOR - 1
    if genes["shape"] == "fantasma":  # a barra ondulada
        for c in range(MID - prof[-1], MID, 2):
            _put(grid, bottom, c, EMPTY)
    # a sombra embaixo e o desenho da pele
    for i in range(max(1, height * 2 // 3), height):
        _put(grid, top + i, MID - prof[i], SHADE if grid[top + i][MID - prof[i]] == BODY else grid[top + i][MID - prof[i]])
    eye_row = top + max(1, round(height * .36))
    pattern = "barriga" if form == "vida" else genes["pattern"]
    if pattern == "barriga":
        for i in range(height // 2 + 1, height - 1):
            for c in range(MID - max(1, prof[i] - 2), MID):
                _put(grid, top + i, c, LIGHT)
    elif pattern == "pintas":
        for fx, fy in genes["spots"]:
            i = int(fy * (height - 1))
            c = MID - 1 - int(fx * max(1, prof[i] - 1))
            if grid[top + i][c] == BODY and top + i not in (eye_row, eye_row + 1, eye_row + 2):
                _put(grid, top + i, c, SHADE)
    elif pattern == "listras":
        for i in range(0, max(1, eye_row - top - 1)):
            if i % 2 == 0:
                for c in range(MID - prof[i], MID):
                    _put(grid, top + i, c, SHADE)
    # o enfeite do elemento, em cima da cabeça ou dos lados
    h0, mid_row = prof[0], top + height // 2
    if element == "brasa":
        _put(grid, top - 1, MID - 1, ACCENT)
        _put(grid, top - 2, MID - 1, ACCENT, mirror=False)
        _put(grid, top - 3, MID, LIGHT, mirror=False)
    elif element == "mare":
        _put(grid, mid_row, MID - prof[mid_row - top] - 1, ACCENT)
        _put(grid, mid_row - 1, MID - prof[mid_row - top] - 2, ACCENT)
    elif element == "folha":
        _put(grid, top - 1, MID - 1, SHADE)
        _put(grid, top - 2, MID - 2, ACCENT)
        _put(grid, top - 2, MID - 3, ACCENT, mirror=False)
    elif element == "raio":
        _put(grid, top - 1, MID - h0, BODY)
        _put(grid, top - 2, MID - h0, ACCENT)
    elif element == "sombra":
        _put(grid, top - 1, MID - h0, LIGHT)
        _put(grid, top - 2, MID - h0 - 1, LIGHT)
    elif element == "rocha":
        _put(grid, top, MID - h0, ACCENT)
        _put(grid, top + 1, MID - 1, SHADE)
    else:
        _put(grid, top - 1, MID - 1, BODY)
        _put(grid, top - 2, MID - 1, ACCENT)
    # a forma de adulto: o que o treino mais puxou
    side = MID - prof[mid_row - top] - 1
    if form == "forca":  # os braços
        _put(grid, mid_row, side, BODY)
        _put(grid, mid_row - 1, side - 1, BODY)
    elif form == "inteligencia":  # a pedra na testa
        _put(grid, max(top, eye_row - 2), MID - 1, ACCENT)
    elif form == "destreza":  # a cauda
        _put(grid, bottom - 1, SIZE - 1 - side, BODY, mirror=False)
        _put(grid, bottom - 2, SIZE - side, ACCENT, mirror=False)
    elif form == "velocidade":  # as asas
        _put(grid, top + 2, MID - prof[2] - 1, LIGHT)
        _put(grid, top + 1, MID - prof[2] - 2, LIGHT)
    elif form == "defesa":  # o casco
        for i in range(2):
            for c in range(MID - prof[i], MID):
                _put(grid, top + i, c, SHADE)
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
    style = genes["eyes"] if at["width"] > 4 else "ponto"

    def eye(r: int, c: int, color: str) -> None:
        for cc in (c + look, SIZE - 1 - c + look):
            if 0 <= cc < SIZE and grid[r][cc] != EMPTY:
                grid[r][cc] = color

    if pose == "hurt":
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
        else:
            eye(r, col, LINE)
        if pose in ("angry", "attack"):  # as sobrancelhas
            for cc in (col + 1, SIZE - 2 - col):
                if grid[row - 1][cc] != EMPTY:
                    grid[row - 1][cc] = LINE
        if pose == "sad":  # a lágrima
            grid[r + 1][col] = LIGHT if grid[r + 1][col] != EMPTY else EMPTY
    mouth = row + 2
    if pose in ("sleep", "blink", "guard", "watch", "walk") or (pose == "idle"):
        if pose != "sleep":
            grid[mouth][MID - 1] = grid[mouth][MID] = LINE
    elif pose in ("happy", "attack") or (pose == "eat" and frame == 0):
        for r in (mouth, mouth + 1):  # a boca aberta
            grid[r][MID - 1] = grid[r][MID] = LINE
        grid[mouth + 1][MID - 1] = grid[mouth + 1][MID] = ACCENT if pose != "attack" else LINE
    elif pose == "eat":
        grid[mouth][MID - 2] = grid[mouth][MID - 1] = grid[mouth][MID] = grid[mouth][MID + 1] = LINE
    elif pose == "angry":
        grid[mouth][MID - 2] = grid[mouth][MID - 1] = grid[mouth][MID] = grid[mouth][MID + 1] = LINE
    elif pose in ("sad", "hurt"):
        grid[mouth][MID - 1] = grid[mouth][MID] = LINE
        grid[mouth + 1][MID - 2] = grid[mouth + 1][MID + 1] = LINE


def frame(seed: int, element: str, stage: str, form: str | None, pose: str, index: int = 0) -> list[str]:
    """Um quadro do bichinho: 16 linhas de 16 caracteres."""
    genes = _genes(seed)
    squash = (pose in ("idle", "sleep", "eat") and index == 1) or pose == "guard"
    grid, at = _body(genes, element, stage, form, squash)
    _face(grid, genes, at, pose, index)
    lifted = pose == "walk" and index == 1
    for k, c in enumerate((MID - 1 - at["feet"], MID - at["feet"])):  # os pés (no passo, um sobe)
        grid[FLOOR][c] = LINE
        if not lifted:
            grid[FLOOR][SIZE - 1 - c] = LINE
    _outline(grid)
    return ["".join(r) for r in grid]


def egg(seed: int) -> list[list[str]]:
    """O ovo, antes de nascer: dois quadros (ele balança)."""
    rng = random.Random(seed)
    spots = [(rng.randrange(5, 12), rng.randrange(1, 4)) for _ in range(4)]
    frames = []
    for lean in (0, 1):
        grid = [[EMPTY] * SIZE for _ in range(SIZE)]
        for i, h in enumerate(_profile("gota", 10, 5)):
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


def sprite(seed: int, element: str, stage: str, form: str | None = None, poses: tuple[str, ...] = POSES) -> dict:
    """Todos os quadros que a página anima, por pose, e a paleta."""
    two = {"idle", "happy", "eat", "sleep", "watch", "walk"}
    return {"palette": list(PALETTES.get(element, PALETTES["neutro"])),
            "frames": {p: [frame(seed, element, stage, form, p, i) for i in range(2 if p in two else 1)] for p in poses}}


def traits(seed: int) -> dict:
    """O que a semente decide no desenho (para a prévia do nascimento e para os testes)."""
    g = _genes(seed)
    return {"shape": g["shape"], "pattern": g["pattern"], "eyes": g["eyes"]}
