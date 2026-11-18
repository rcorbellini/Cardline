"""O protótipo da vista em três quartos (19/11/2026): os nove corpos virados para um lado, para o dono aprovar a direção.

Não é usado pelo jogo. A direção de arte decidiu trocar a vista de frente (espelhada) pela de três quartos, virada para
o lado em que o bichinho anda: de frente, todo corpo é simétrico e tende ao monte; de lado, o focinho, o pescoço, a
cauda e as asas saem para os lados, e cada corpo ganha uma anatomia que se lê de longe. O protótipo reaproveita do
petart.py a paleta, a luz por volume, o contorno seletivo, os olhos, o enfeite do elemento e as orelhas; muda a forma
e a direção. O membro do lado de lá sai mais escuro (a rampa Q): é o que dá a profundidade.

    uv run python scripts/bichinho_tresquartos.py "$SCRATCH/tq"            # a folha: de frente × três quartos
    uv run python scripts/bichinho_tresquartos.py "$SCRATCH/tq" --json     # os sprites, para pôr na cena da página

A migração do petart.py inteiro (o equipamento, os chapéus, as formas, a raridade, as poses) vem depois da aprovação.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cardline import petart  # noqa: E402
from cardline.petart import CX, FLOOR, SIZE, _Sheet  # noqa: E402

ELEMENTS = ("brasa", "mare", "folha", "raio", "sombra", "rocha")


def _legs(sh: _Sheet, near: list[tuple[int, int, int]], far: list[tuple[int, int, int]], step: int) -> None:
    """As pernas: (coluna, largura, linha de cima). As de lá primeiro, mais escuras; no passo, um par sobe."""
    for i, group in enumerate((far, near)):
        for j, (c, w, top) in enumerate(group):
            up = 1 if step and (j % 2 == 0) == (step > 0) else 0
            for dc in range(w):
                for r in range(top, FLOOR + 1 - up):
                    sh.set(r, c + dc, "S", "Q" if i == 0 else "L")


def _bolota(sh, g, s, step):
    ry = max(3.4, (5.6 + 1.6 * g["tall"]) * s)
    rx = ry * (1.0 + .12 * g["wide"])
    cx, cy = 11.0, FLOOR - ry + .1
    _legs(sh, [(round(cx + rx * .35), 2, FLOOR)], [(round(cx - rx * .45), 2, FLOOR)], step)
    sh.oval(cy, cx, ry, rx, "B", fat=1.0)
    sh.set(round(cy + ry * .3), round(cx - rx) - 1, "S", "L")  # o toco de cauda, atrás
    top = round(cy - ry)
    return {"head": (top, max(2, round(rx * .5)), cx + .8), "eye": round(cy - ry * .25), "near": cx + rx * .45,
            "far": cx - rx * .1, "mouth": (round(cy + ry * .2), cx + rx * .35)}


def _bipede(sh, g, s, step):
    height = min(FLOOR + 1 - 7, round((15 + 4 * g["tall"]) * s))
    legs = max(3, round((3.6 + 2.2 * g["leg"]) * s))
    hry, hrx = max(2.6, (3.5 + .9 * g["head"]) * s), max(3.2, (4.1 + 1.0 * g["head"]) * s)
    top = FLOOR + 1 - height
    hx, hcy, tx = 12.6, top + hry, 11.4
    t_top, t_bot = hcy + hry - .6, FLOOR + 1 - legs + .5
    trx = max(2.0, hrx * .55)
    _legs(sh, [(round(tx) + 1, 2, FLOOR + 1 - legs)], [(round(tx) - 2, 2, FLOOR + 1 - legs)], step)
    sh.set(FLOOR, round(tx) + 3, "S", "L")  # o pé de cá aponta para a frente
    shoulder = round(t_top) + 1
    sh.line(shoulder, round(tx - trx) - 1, shoulder + 2, round(tx - trx) - 2, "S", "Q")  # o braço de lá, atrás
    sh.oval((t_top + t_bot) / 2, tx, max(1.6, (t_bot - t_top) / 2), trx, "C")
    sh.oval(hcy, hx, hry, hrx, "B")
    sh.oval(hcy + hry * .3, hx + hrx * .85, 1.3, 1.4, "B")  # o focinho, para a frente
    sh.line(shoulder, round(tx + trx) + 1, shoulder + 3, round(tx + trx) + 2, "S", "L")  # o braço de cá, na frente
    return {"head": (top, round(hrx * .55), hx), "eye": round(hcy - hry * .05 + g["eye_y"] * .8), "near": hx + hrx * .45,
            "far": hx - hrx * .2, "mouth": (round(hcy + hry * .45), hx + hrx * .7)}


def _quadrupede(sh, g, s, step):
    legs = max(3, round((3.9 + 1.8 * g["leg"]) * s))
    brx, bry = min(8.2, max(5.0, (6.6 + 1.6 * g["wide"]) * s)), max(2.2, (2.9 + 1.0 * g["tall"]) * s)
    bx, bcy = 10.4, FLOOR + 1 - legs - bry + .4
    front, back = round(bx + brx * .55), round(bx - brx * .7)
    _legs(sh, [(front, 2, round(bcy)), (back, 2, round(bcy))], [(front - 2, 2, round(bcy)), (back + 2, 2, round(bcy))], step)
    sh.oval(bcy, bx, bry, brx, "C")
    for k in range(3 + (s >= .85)):  # a cauda, subindo atrás
        sh.set(round(bcy - bry * .4) - k, round(bx - brx) - (k + 1) // 2, "S", "L")
    hrx, hry = max(3.0, (3.6 + 1.1 * g["head"]) * s), max(2.6, (3.2 + .9 * g["head"]) * s)
    hx, hcy = bx + brx * .7, bcy - bry * .6 - hry * .5
    top = round(hcy - hry)
    sh.oval(hcy, hx, hry, hrx, "B")
    sh.oval(hcy + hry * .35, hx + hrx * .85, max(1.1, hry * .4), max(1.6, hrx * .45), "B", "P")  # o focinho
    back_r = round(bcy - bry) - 1
    return {"head": (top, round(hrx * .55), hx - .5), "eye": round(hcy - hry * .2 + g["eye_y"] * .6), "near": hx + hrx * .25,
            "far": hx - hrx * .35, "mouth": None, "nose": (round(hcy + hry * .2), round(hx + hrx * 1.25)),
            "back": [(back_r + 2, round(bx - brx * .95), 6), (back_r + 2, round(bx - brx * .95) + 5, 7)],
            "tail_card": (round(bcy - bry * .4) - 3, round(bx - brx) - 3)}


def _ave(sh, g, s, step):
    legs = max(2, round(2.4 + 1.6 * g["leg"] * s))
    bry, brx = max(3.4, (5.0 + 1.4 * g["tall"]) * s), max(3.2, (4.3 + 1.0 * g["wide"]) * s)
    bx, bcy = 11.0, FLOOR + 1 - legs - bry
    _legs(sh, [(round(bx) + 1, 1, FLOOR + 1 - legs)], [(round(bx) - 1, 1, FLOOR + 1 - legs)], step)
    sh.set(FLOOR, round(bx) + 2, "S", "H")
    sh.set(FLOOR, round(bx) - 2, "S", "Q")
    for k in range(4 + (s >= .85)):  # as penas da cauda, para trás e para cima
        sh.set(round(bcy + bry * .2) - k // 2, round(bx - brx) - k, "S", "W")
        sh.set(round(bcy + bry * .2) - k // 2 + 1, round(bx - brx) - k, "S", "W")
    sh.oval(bcy, bx, bry, brx, "B")
    sh.oval(bcy + bry * .35, bx + brx * .25, bry * .5, brx * .55, "B", "P")  # o peito claro
    hr = max(2.4, (2.9 + .7 * g["head"]) * s)
    hx, hcy = bx + brx * .45, bcy - bry * .7
    sh.oval(hcy, hx, hr, hr * 1.05, "B")
    for k in range(2 + (s >= .85)):  # o bico, para a frente
        sh.set(round(hcy) + 1, round(hx + hr) + k, "S", "A")
        if k == 0:
            sh.set(round(hcy) + 2, round(hx + hr) + k, "S", "A")
    for r in range(round(bcy - bry * .2), round(bcy + bry * .65)):  # a asa dobrada, do lado de cá
        span = round(brx * .7 * math.sin(math.pi * (r - (bcy - bry * .2)) / (bry * .85)) + .5)
        for c in range(round(bx - brx * .55), round(bx - brx * .55) + max(1, span)):
            sh.set(r, c, "S", "W")
    top = round(hcy - hr)
    for dc, hgt in ((-1, 2), (0, 3)):  # a crista
        for k in range(hgt):
            sh.set(top - 1 - k, round(hx) + dc - (k >= 2), "S", "A")
    return {"head": (top, max(2, round(hr * .6)), hx), "eye": round(hcy - .3), "near": hx + hr * .35, "far": None,
            "mouth": None}


def _serpente(sh, g, s, step):
    crx, cry = min(8.5, max(4.6, (7.0 + 1.6 * g["wide"]) * s)), max(1.8, (2.2 + .5 * g["tall"]) * s)
    c1y = FLOOR + .6 - cry
    sh.oval(c1y, 10.5, cry, crx, "C")  # a rodilha deitada
    sh.oval(c1y - cry * 1.1, 9.5, cry * .85, crx * .6, "B")
    for k in range(3):  # a ponta da cauda, atrás
        sh.set(round(c1y) - k, round(10.5 - crx) - 1 + k // 2 * 0, "S", "L")
    height = min(FLOOR + 1 - 7, round((16 + 4 * g["tall"]) * max(s, .8)))
    top = FLOOR + 1 - height
    hrx, hry = max(3.0, (3.4 + 1.0 * g["head"]) * s), max(2.2, (2.6 + .7 * g["head"]) * s)
    hcy, base = top + hry, round(c1y - cry * 1.4)
    for r in range(round(hcy), base + 1):  # o pescoço em S, para a frente
        u = (base - r) / max(1, base - hcy)
        c = round(12.0 + 2.2 * math.sin(math.pi * 1.1 * u + .4 * step) + 1.5 * u)
        sh.set(r, c, "B")
        sh.set(r, c + 1, "B")
        sh.tint(r, c + 1, "P")
    hx = round(12.0 + 2.2 * math.sin(math.pi * 1.1) + 1.5) + 1.0
    if g["hood"]:
        sh.oval(hcy + hry * .5, hx - .5, hry * .9, hrx * .9, "C")
    sh.oval(hcy, hx, hry, hrx, "B")
    sh.oval(hcy + .4, hx + hrx * .8, hry * .55, 1.5, "B")  # o focinho comprido
    return {"head": (top, round(hrx * .5), hx), "eye": round(hcy - .4), "near": hx + hrx * .2, "far": None,
            "mouth": (round(hcy + hry * .5), hx + hrx * .9)}


def _fantasma(sh, g, s, step):
    lift = 1 + (1 if step else 0)
    bottom = FLOOR - lift
    height = min(bottom + 1 - 7, max(8, round((15 + 4 * g["tall"]) * s)))
    width = max(3.4, (4.4 + 1.8 * g["wide"]) * s)
    top = bottom - height + 1
    head = height * .52
    for i in range(height):
        y = i + .5
        if y < head * .5:
            h = width * math.sqrt(max(0.0, 1 - ((head * .5 - y) / (head * .5)) ** 2))
            shift = 1
        elif y < head:
            h, shift = width, 1
        else:
            u = (y - head) / max(1.0, height - head)
            h = width * (1 - u) ** 1.15 + .4
            shift = round(1 - u * (2.6 * s + 1.5) - (step > 0) * u)  # a cauda enrola para trás
        for c in range(CX - max(1, round(h)), CX + max(1, round(h))):
            sh.set(top + i, c + shift, "B")
    mid = top + round(height * .4)
    sh.line(mid, CX + round(width) + 1, mid + 2, CX + round(width) + 2, "S", "L")  # o bracinho de cá, para a frente
    return {"head": (top, max(2, round(width * .6)), CX + 1), "eye": top + max(2, round(height * .28)),
            "near": CX + 1 + width * .45, "far": CX + 1 - width * .2, "mouth": (top + max(2, round(height * .28)) + 3, CX + 1 + width * .3)}


def _inseto(sh, g, s, step):
    arx, ary = max(3.4, (4.4 + 1.6 * g["wide"]) * s), max(2.6, (3.2 + 1.2 * g["tall"]) * s)
    ax, acy = 8.6, FLOOR - ary - 1.2
    tx, tcy = ax + arx * .95, acy - ary * .35
    hr = max(2.4, (2.8 + .8 * g["head"]) * s)
    hx, hcy = tx + 2.8 * s + hr * .6, tcy - hr * .5
    rows = (round(tcy + 1.5), round(acy + ary * .3), round(acy + ary * .6))
    cols = (round(tx), round(ax + arx * .35), round(ax - arx * .3))
    for k, (r, c) in enumerate(zip(rows, cols)):  # as pernas de lá (atrás, escuras) e as de cá
        up = 1 if step and (k % 2 == 0) == (step > 0) else 0
        sh.line(r, c - 1, FLOOR - up, c - 2, "S", "Q")
    if g["wings"]:
        sh.oval(acy - ary * .7, ax, ary * .5, arx * .8, "S", "W")
    sh.oval(acy, ax, ary, arx, "C")
    for i, r in enumerate(range(round(acy - ary * .4), round(acy + ary * .8), 2)):  # os gomos
        for c in range(round(ax - arx), round(ax + arx)):
            if i % 2 == 0:
                sh.tint(r, c, "Q")
    sh.oval(tcy, tx, max(1.6, 1.9 * s), max(1.8, 2.2 * s), "C")
    sh.oval(hcy, hx, hr, hr, "B")
    for k, (r, c) in enumerate(zip(rows, cols)):
        up = 1 if step and (k % 2 == 1) == (step > 0) else 0
        sh.line(r, c + 1, FLOOR - up, c + 2, "S", "L")
    top = round(hcy - hr)
    for dr, dc in ((-1, 0), (-2, 1), (-3, 2), (-3, 3)):  # as antenas, para a frente
        sh.set(top + dr, round(hx) + dc, "S", "A")
        sh.set(top + dr + 1, round(hx) + dc - 2, "S", "A")
    return {"head": (top, max(2, round(hr * .6)), hx), "eye": round(hcy - .2), "near": hx + hr * .3, "far": hx - hr * .5,
            "mouth": (round(hcy + hr * .55), hx + hr * .5)}


def _golem(sh, g, s, step):
    legs = max(2, round((2 + 1.5 * g["leg"]) * s))
    tw, th = min(6, max(4, round((5.4 + 1.6 * g["wide"]) * s))), max(5, round((6.8 + 2.2 * g["tall"]) * s))
    tx, tb = 10.5, FLOOR + 1 - legs
    tt = tb - th
    _legs(sh, [(round(tx) + 1, 3, tb)], [(round(tx) - 3, 3, tb)], step)
    for r in range(tt + 1, FLOOR - 1):  # o braço de lá, atrás
        for k in range(2):
            sh.set(r, round(tx - tw) - 1 + k, "S", "Q")
    for r in range(tt, tb):  # o tronco: o bloco de cantos cortados, um pouco virado
        cut = 2 if r == tt else 1 if r in (tt + 1, tb - 1) else 0
        for c in range(round(tx - tw) + cut, round(tx + tw) - cut):
            sh.set(r, c, "C")
    hw, hh = max(3, round((3.2 + 1.0 * g["head"]) * s)), max(3, round((3.8 + 1.0 * g["head"]) * s))
    hx, ht = tx + tw * .45, tt - hh + 2
    for r in range(ht, tt + 2):  # a cabeça, afundada na frente do tronco
        cut = 1 if r in (ht, tt + 1) else 0
        for c in range(round(hx - hw) + cut, round(hx + hw) - cut):
            sh.set(r, c, "B")
    for r in range(tt + 1, FLOOR):  # o braço de cá, grosso, na frente, até o chão
        for k in range(3):
            sh.set(r, round(tx + tw) - 1 + k, "S", "L")
    for k in range(4):
        sh.set(FLOOR - 1, round(tx + tw) - 1 + k, "S", "L")
    for dr, dc in ((-1, 0), (-2, 0), (-1, 1)):  # os cristais do ombro de lá
        sh.set(tt + dr, round(tx - tw) + 1 + dc, "S", "A")
    return {"head": (ht, hw - 1, hx), "eye": ht + max(1, round(hh * .45)), "near": hx + hw * .35, "far": hx - hw * .35,
            "mouth": (ht + max(1, round(hh * .45)) + 2, hx + hw * .3)}


def _anfibio(sh, g, s, step):
    brx = min(8.5, max(4.6, (6.6 + 1.6 * g["wide"]) * s))
    bry = max(2.4, brx * (.55 + .1 * g["tall"]))
    bx, bcy = 11.0, FLOOR + .6 - bry - (1 if step else 0)
    sh.oval(FLOOR - 1.4, bx - brx * .6, 2.0 * max(s, .7), 2.6 * max(s, .7), "C")  # a coxa dobrada, atrás
    for c in range(round(bx - brx * .6) - 3, round(bx - brx * .6) + 1):  # o pé de trás, comprido
        sh.set(FLOOR, c, "S", "L")
    sh.oval(bcy, bx, bry, brx, "B")
    sh.oval(bcy + bry * .45, bx + brx * .15, bry * .5, brx * .7, "B", "P")
    bump = max(1.8, 2.4 * s)
    for cx_, ramp in ((bx + brx * .15, "Q"), (bx + brx * .5, None)):  # os calombos dos olhos: o de lá e o de cá
        sh.oval(bcy - bry * .8, cx_, bump, bump, "C") if ramp is None else sh.oval(bcy - bry * .75, cx_, bump * .85, bump * .85, "C")
    for k in range(2):  # a pata da frente
        sh.set(FLOOR - k, round(bx + brx * .65), "S", "L")
    sh.set(FLOOR, round(bx + brx * .65) + 1, "S", "L")
    top = round(bcy - bry * .8 - bump)
    return {"head": (top, round(brx * .4), bx + brx * .3), "eye": round(bcy - bry * .8), "near": bx + brx * .5,
            "far": bx + brx * .15, "mouth": None, "wide_mouth": (round(bcy + bry * .1), round(bx + brx * .2), round(bx + brx))}


BUILDERS = {"bolota": _bolota, "bipede": _bipede, "quadrupede": _quadrupede, "ave": _ave, "serpente": _serpente,
            "fantasma": _fantasma, "inseto": _inseto, "golem": _golem, "anfibio": _anfibio}


def _face(sh: _Sheet, g: dict, at: dict, stage: str) -> None:
    """O rosto de três quartos: o olho de cá inteiro, o de lá estreito (virando), e a boca do lado do focinho."""
    stamp = petart._eye_stamp(g["eyes"] if g["eyes"] != "ciclope" else "olhao", stage)
    eye = at["eye"][0]
    near = petart._mirror_stamp(stamp)
    h = len(stamp)
    for c0, st in ((at.get("far"), tuple(row[1:] for row in stamp)), (at["near"], near)):
        if c0 is None:
            continue
        left = round(c0) - len(st[0]) // 2
        for dr, row in enumerate(st):
            for dc, ch in enumerate(row):
                sh.mark(eye - h // 2 + dr, left + dc, petart.STAMP_COLOR[ch])
    if at.get("mouth"):
        r, c = at["mouth"]
        sh.mark(r, round(c), petart.LINE)
        sh.mark(r, round(c) + 1, petart.LINE)
    if at.get("nose"):
        sh.mark(*at["nose"], petart.LINE, over=True)
    if at.get("wide_mouth"):
        r, c0, c1 = at["wide_mouth"]
        for c in range(c0, c1):
            sh.mark(r, c, petart.LINE)


def _cartas(sh: _Sheet, at: dict, body: str) -> None:
    """O conceito do lendário (19/11/2026): ele carrega cartas no corpo, o motivo que é só do cardline. Duas cartas em
    leque nas costas, como uma crista: o retângulo nítido, com o vão entre elas, a borda de ouro (a cor da raridade), a
    face branca e o naipe na cor da joia; e a carta pequena na ponta da cauda."""
    def card(r0, c0, w, h, lean):
        for dr in range(h):
            shift = lean if dr >= h - 2 else 0  # a carta inclinada: o alto pende para o lado do leque
            for dc in range(w):
                rr, cc = r0 - dr, c0 + dc + shift
                if 1 < rr < SIZE - 1 and 1 < cc < SIZE - 2 and not sh.filled(rr, cc):  # atrás do corpo e da cabeça
                    edge = dr in (0, h - 1) or dc in (0, w - 1)
                    sh.set(rr, cc, "S", "R")
                    sh.mark(rr, cc, petart.GLOW if edge else petart.WHITE, over=True)
        mid_r, mid_c = r0 - h // 2, c0 + w // 2
        if sh.ink[mid_r][mid_c] == petart.WHITE:
            sh.mark(mid_r, mid_c, petart.ACC, over=True)  # o naipe
    top = at["head"][0]
    head_l = round(at["head"][2]) - at["head"][1] - 2
    r0 = max(7, top + 4)  # a carta que flutua: inteira, solta, inclinada, acima das costas (o alto do quadro é livre)
    c0 = max(3, min(head_l - 5, 8))
    card(r0, c0, 4, 6, 1)


def frame(seed: int, element: str, stage: str, body: str, pose: str = "idle", index: int = 0, rarity: str = "comum") -> list[str]:
    g = petart._genes(seed)
    s = petart.STAGE_SCALE[stage]
    step = (1 if index == 0 else -1) if pose == "walk" else 0
    sh = _Sheet()
    at = BUILDERS[body](sh, g, s, step)
    at["eye"] = (at["eye"], 1)  # (a linha, a distância): o formato do petart, que o enfeite usa
    at["side"] = (at["eye"][0] + 3, 4)
    if petart.OLDER[stage] >= 1 and body in ("bolota", "bipede", "quadrupede", "golem"):
        ears = petart._ears(sh, g, at, body, s)
    else:
        ears = "nenhuma"
    petart._ornament(sh, element, ears, at, body, s)
    if rarity == "lendario":
        _cartas(sh, at, body)
        sh.rim = petart.GLOW_D  # a borda de ouro do lendário
    _face(sh, g, at, stage)
    return list(petart._render(sh))


def sprite(seed: int, element: str, stage: str, body: str, rarity: str = "comum") -> dict:
    pal = petart.palette(seed, element, rarity=rarity)
    poses = {"idle": [frame(seed, element, stage, body, rarity=rarity)],
             "walk": [frame(seed, element, stage, body, "walk", i, rarity=rarity) for i in (0, 1)]}
    poses["blink"] = poses["idle"]
    return {"palette": pal, "frames": poses, "body": body, "rarity": rarity, "shiny": False, "aura": None, "trail": None}


def _tile(rows: list[str], pal: list[str], z: int, black: bool = False) -> Image.Image:
    im = Image.new("RGB", (SIZE, SIZE), "#e8e6ee" if black else "#2a2d3a")
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch != ".":
                im.putpixel((x, y), (16, 16, 20) if black else tuple(int(pal[int(ch, 36) - 1][k:k + 2], 16) for k in (1, 3, 5)))
    return im.resize((SIZE * z, SIZE * z), Image.NEAREST)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("saida", type=Path)
    p.add_argument("--fase", default="adulto", choices=tuple(petart.STAGE_SCALE))
    p.add_argument("--json", action="store_true", help="grava os sprites (um por corpo) para pôr na cena")
    p.add_argument("--escala", type=int, default=4)
    a = p.parse_args()
    a.saida.mkdir(parents=True, exist_ok=True)
    seeds = [(171, "brasa"), (290, "mare"), (52, "folha")]
    if a.json:
        out = [sprite(sd + 7 * i, ELEMENTS[i % 6], a.fase, b) for i, b in enumerate(petart.BODIES) for sd, _ in seeds[:1]]
        out.append(sprite(300, "mare", a.fase, "quadrupede", "lendario"))  # o conceito do lendário: as cartas no corpo
        path = a.saida / f"tresquartos-{a.fase}.json"
        path.write_text(json.dumps(out))
        print(path)
        return
    z = a.escala
    cw = SIZE * z + 2
    cols = ["de frente", "três quartos", "três quartos", "três quartos", "silhueta de frente", "silhueta de lado"]
    sheet = Image.new("RGB", (90 + cw * len(cols), 18 + len(petart.BODIES) * cw), "#14161c")
    d = ImageDraw.Draw(sheet)
    for i, c in enumerate(cols):
        d.text((90 + i * cw + 2, 4), c, fill="#c8ccd6")
    for j, body in enumerate(petart.BODIES):
        y = 18 + j * cw
        d.text((4, y + cw // 2 - 6), body, fill="#c8ccd6")
        sd, el = seeds[0][0] + j, ELEMENTS[j % 6]
        front = petart.sprite(sd, el, a.fase, poses=("idle",), body=body)
        sheet.paste(_tile(front["frames"]["idle"][0], front["palette"], z), (90, y))
        for i, (sd2, el2) in enumerate(seeds):
            sp = sprite(sd2 + j, ELEMENTS[(j + i) % 6], a.fase, body)
            sheet.paste(_tile(sp["frames"]["idle"][0], sp["palette"], z), (90 + (1 + i) * cw, y))
        sheet.paste(_tile(front["frames"]["idle"][0], front["palette"], z, True), (90 + 4 * cw, y))
        side = sprite(sd, el, a.fase, body)
        sheet.paste(_tile(side["frames"]["idle"][0], side["palette"], z, True), (90 + 5 * cw, y))
    path = a.saida / f"tresquartos-{a.fase}.png"
    sheet.save(path)
    print(path)


if __name__ == "__main__":
    main()
