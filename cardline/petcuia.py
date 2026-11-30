"""Monta os quadros nativos de 48 px e os acessórios de cada bichinho."""

from __future__ import annotations

import functools
from pathlib import Path
from string import ascii_letters, digits, punctuation

from PIL import Image

from . import petleiteiro, pettaku

BODY = "rabo_de_cuia"
LABEL = "Rabo-de-Cuia"
SIZE = 48
INDEX = "123456789abcdefghijklmnopqrstuvwxyz"
INDEX += "".join(ch for ch in digits + ascii_letters + punctuation if ch not in INDEX and ch != ".")
SPRITES = Path(__file__).with_name("petcuia_art")
MODELS = {model.BODY: model for model in (pettaku, petleiteiro)}
ACCENTS = {
    "folha": ("#618845", "#acc84f", "#e3ed96"),
    "brasa": ("#984b3d", "#e37c46", "#ffc17a"),
    "raio": ("#9b7641", "#e6b44e", "#fff0ab"),
    "sombra": ("#574373", "#9868b5", "#ddbcf0"),
    "rocha": ("#74685d", "#baa482", "#ead5a9"),
}
# As âncoras são (linha, coluna). A cabeça tem (linha, meia largura, coluna).
ANCHORS = {
    "filhote": ((16, 8, 34), (26, 5), 31, 35, (), (), ((26, 34),)),
    "jovem": ((19, 8, 35), (26, 5), 32, 36, ((43, 37),), ((44, 19), (44, 37)), ((26, 32), (26, 41))),
    "adulto": ((14, 9, 36), (21, 5), 29, 33, ((41, 36),), ((44, 18), (44, 37)), ((21, 34), (20, 43))),
}


@functools.lru_cache(maxsize=80)
def _image(path: Path) -> tuple[str | None, ...]:
    with Image.open(path) as source:
        pixels = source.convert("RGBA").get_flattened_data()
    return tuple(f"#{r:02x}{g:02x}{b:02x}" if a else None for r, g, b, a in pixels)


@functools.lru_cache(maxsize=72)
def _base(body: str, stage: str, second: str | None) -> tuple[tuple[str | None, ...], ...]:
    name = second if stage == "adulto" and second in ACCENTS else stage
    model = MODELS.get(body)
    colors = _image(model.frame_file(stage, second) if model else SPRITES / f"{name}.png")
    if model and second in model.AFFINITIES:
        colors = tuple(model.accents(color, pos // SIZE, pos % SIZE, stage, second) for pos, color in enumerate(colors))
    elif stage != "adulto" and second in ACCENTS:
        dark, mid, light = ACCENTS[second]
        # A afinidade já aparece nas faixas da nadadeira; a cabeça continua de Maré.
        colors = tuple(
            (dark, mid, light)[min(2, sum(bytes.fromhex(color[1:])) // 190)]
            if color and pos % SIZE < 24 and color not in ("#182837", "#172837")
            and (pos // SIZE + (pos % SIZE) // 2) % 9 < 4 else color
            for pos, color in enumerate(colors)
        )
    return tuple(colors[start:start + SIZE] for start in range(0, len(colors), SIZE))


def _motion(pose: str, index: int) -> tuple[int, int]:
    if pose == "attack":
        return 1, -1
    if pose == "hurt":
        return -1, 0
    if pose in ("happy", "walk") and index:
        return 0, -2
    if pose in ("idle", "watch", "eat", "sleep") and index:
        return 0, -1
    return 0, 0


def _overlay(art, sheet, at: dict, stage: str, pose: str, index: int, seed: int, gear: tuple,
             tier: int, quirks: tuple, marks: tuple, talents: tuple, rare: str, hat: str, family: str) -> None:
    if stage == "veterano" and family == "anfibio":
        art._elder(sheet, at, pose)
    temperament, life = art._parse(quirks), art._parse(marks)
    if life.get("scar"):
        art._scars(sheet, min(3, int(life["scar"])), int(temperament.get("side", 0) == 0), at)
    if life.get("medal"):
        art._medal(sheet, at)
    if stage != "filhote":
        art._talents(sheet, talents, at, pose)
    if stage in ("adulto", "veterano") and rare:
        art._rare(sheet, rare if rare != "cauda_peixe" else "barbatanas", at, index)
        art._rare_face(sheet, rare, at, pose)
    if tier in (1, 2):
        art._marks(sheet, at, seed % 3)
    if tier == 4 and (family != petleiteiro.BODY or stage != "veterano"):
        art._legend_card(sheet, at, index, 1.0)
    if hat and not any(item[0] == "elmo" and item[2] >= 2 for item in gear):
        art._hat(sheet, hat, at)
    for item in gear:
        if stage == "filhote" and family != petleiteiro.BODY and item[0] in ("luvas", "botas"):
            continue
        anchors = at
        if family == petleiteiro.BODY and item == ("elmo", 1, 4):
            top, _, center = at["head"]
            anchors = at | {"head": (top, 3, center)}  # as pontas da joia ficam no vão entre os cristais
        art._gear(sheet, item, anchors, family, 1.0, index)
        if anchors is not at:
            top, _, center = anchors["head"]
            for col in range(center - 2, center + 3):
                sheet.mark(top, col, art.GEAR_L, over=True)
            sheet.mark(top - 1, center, art.GEM, over=True)


@functools.lru_cache(maxsize=384)
def _paint(art, body: str, stage: str, second: str | None, pose: str, index: int, seed: int,
           gear: tuple, tier: int, quirks: tuple, marks: tuple, talents: tuple, rare: str, hat: str,
           base_colors: tuple[str, ...], tinted: bool) -> tuple[tuple[str | None, ...], ...]:
    model = MODELS.get(body)
    golem = body == petleiteiro.BODY
    source_stage = "adulto" if stage == "veterano" and not model else stage
    source = _base(body, source_stage, second)
    sheet = art._Sheet()
    for r, row in enumerate(source):
        for c, color in enumerate(row):
            if color is not None:
                sheet.set(r, c, "B")
    head, eye, mouth, chest, hands, feet, eyes = (model.ANCHORS if model else ANCHORS)[source_stage]
    at = {"head": head, "eye": eye, "cx": head[2], "mouth": mouth, "neck": mouth + 1, "chest": chest,
          "hands": list(hands), "feet": list(feet), "tail": (31, 13), "side": (chest, 15), "tail_dir": -1,
          "top": head[0], "bottom": 46 if model else 45, "turn": True}
    if model:
        at.update(gap=eye[1], eye_w=3 if golem else 5, eye_h=2 if golem else 4, neck=mouth + 2, side=(chest, 9))
        if golem and stage == "filhote":
            at["side"] = (38, 13)  # a luva se prende à lateral do seixo
        if any(item[0] == "oculos" and item[2] >= 2 for item in gear):
            for row, col in eyes:
                for r in range(row - 4, row + 4):
                    for c in range(col - 4, col + 4):
                        if source[r][c] == ("#ffd163" if golem else "#fff3c9"):
                            sheet.mark(r, c, art.WHITE)
    for i, (row, col) in enumerate(eyes):
        if pose in ("blink", "sleep"):
            for dr in (-2, -1, 0, 1):
                for dc in range(-2, 3):
                    sheet.mark(row + dr, col + dc, art.LINE if dr == 0 else art.BASE)
        elif tier >= 3:
            sheet.mark(row, col, art.GLOW)
            sheet.mark(row - 1, col - 1, art.GLOW_L)
        elif i == 1 and "odd" in quirks:
            sheet.mark(row, col, art.ODD)
    if pose in ("eat", "attack", "happy"):
        for dc in range(4):
            sheet.mark(mouth, head[2] + dc, art.LINE)
            if pose == "attack" or index:
                sheet.mark(mouth + 1, head[2] + dc, art.CHEEK)
    _overlay(art, sheet, at, stage, pose, index, seed, gear, tier, quirks, marks, talents, rare, hat, body if model else "anfibio")
    drawing = art._render(sheet)
    colors = dict(zip(INDEX, base_colors))
    skin = model.SKIN if model else ("#254957", "#36706c", "#4e9876", "#81bc82", "#b2d38f")
    recolor = dict(zip(skin, base_colors[1:6])) if tinted else {}
    dx, dy = _motion(pose, index)
    if source_stage == "filhote" and not model:
        dy += 6  # aproxima o girino do chão e da sombra nos lugares secos
    out: list[list[str | None]] = [[None] * SIZE for _ in range(SIZE)]
    for r, row in enumerate(source):
        for c, color in enumerate(row):
            if not (0 < r + dy < SIZE - 1 and 0 < c + dx < SIZE - 1):
                continue
            if sheet.ink[r][c] or sheet.ramp[r][c] not in (None, "B") or (color is None and sheet.filled(r, c)):
                color = colors.get(drawing[r][c], color)
            out[r + dy][c + dx] = recolor.get(color, color)
    if golem and stage == "veterano" and tier == 4:
        # A carta da arte aprovada ocupa o vão entre as torres. O equipamento pode encobrir a base.
        x, y = petleiteiro.CARD_AT
        for pos, color in enumerate(_image(petleiteiro.SPRITES / "carta.png")):
            r, c = y + pos // petleiteiro.CARD_WIDTH + dy, x + pos % petleiteiro.CARD_WIDTH + dx
            if color and out[r][c] is None:
                out[r][c] = color
    return tuple(tuple(row) for row in out)


@functools.lru_cache(maxsize=128)
def _details(art, stage, seed, tier, quirks, marks, talents, palette):
    """Transfere apenas a tinta das marcas que o jogador conquistou, presa à região anatômica mais próxima."""
    if not (marks or talents or tier in (1, 2, 3) or "odd" in quirks):
        return {}
    head, eye, _, chest, hands, _, _ = pettaku.ANCHORS[stage]
    regions = {"head": (head[0], head[2]), "eyes": (eye[0], head[2]), "torso": (chest, head[2])}
    regions.update(dict(zip(("handLeft", "handRight"), hands)))
    args = (art, pettaku.BODY, stage, None, "idle", 0, seed, ())
    # A carta tem uma peça própria. Aqui interessam só a pele, a medalha, os talentos e os olhos.
    plain = _paint(*args, 0, (), (), (), "", "", palette, False)
    detail = _paint(*args, min(tier, 3), quirks, marks, talents, "", "", palette, False)
    stamps = {}
    for row, (before, after) in enumerate(zip(plain, detail)):
        for col, (old, new) in enumerate(zip(before, after)):
            if new and new != old:
                anchor = min(regions, key=lambda k: (row - regions[k][0]) ** 2 + (col - regions[k][1]) ** 2)
                y, x = regions[anchor]
                stamps.setdefault(anchor, []).append([col - x, row - y, new])
    return stamps


def sprite(art, seed, stage, poses, second, shiny, gear, rarity, quirks, marks, talents, rare, paint, hat, hat_colors, trail,
           *, body=BODY, element="mare"):
    """Monta as poses no mesmo formato dos demais bichinhos, conservando as cores dos efeitos."""
    stage = stage if stage in art.STAGE_SCALE else "filhote"
    model = MODELS.get(body)
    worn = art._gear_key(gear)
    # Os chapéus da loja e as formas raras com silhueta própria conservam o desenho que foi comprado ou descoberto.
    modular = body == pettaku.BODY and not rare and (not hat or any(k == "elmo" and t >= 2 for k, _, t in worn))
    if second not in (model.AFFINITIES if model else ACCENTS):
        second = None
    gear_colors = tuple(gear["colors"]) if isinstance(gear, dict) and gear.get("colors") else None
    palette = art.palette(seed, element, second, shiny, gear_colors, rarity, (),
                          (marks or {}).get("medal"), tuple(paint) if paint else None,
                          tuple(hat_colors) if hat_colors else None)
    indexes = {color: INDEX[i] for i, color in enumerate(palette)}
    indexes[None] = "."
    key = worn, art.RARITY_TIER.get(rarity, 0), art._key(quirks), art._key(marks)
    styling = tuple(sorted(set(talents or ()))), rare or "", hat or "", tuple(palette), bool(paint or shiny)
    frames = {}
    for pose in poses:
        frames[pose] = []
        for index in range(2 if pose in art.TWO else 1):
            pixels = _paint(art, body, stage, second, pose, index, seed, *key, *styling)
            for row in pixels:
                for color in row:
                    if color not in indexes:
                        indexes[color] = INDEX[len(palette)]
                        palette.append(color)
            frames[pose].append(["".join(indexes[color] for color in row) for row in pixels])
    appearance = {}
    if modular:
        rarity_names = ("comum", "incomum", "raro", "epico", "lendario")
        appearance["modular"] = {
            "model": {"filhote": "taku/child", "jovem": "taku/young"}.get(stage, "taku"),
            "veteran": stage == "veterano", "card": rarity == "lendario", "element2": second, "skin": list(palette[1:6]) if paint or shiny else [],
            "details": _details(art, stage, seed, art.RARITY_TIER.get(rarity, 0), art._key(quirks), art._key(marks),
                                tuple(sorted(set(talents or ()))), styling[-2]),
            "gear": {kind: {"rarity": rarity_names[tier]} for kind, _, tier in worn},
        }
    return {**appearance, "body": body, "palette": palette, "frames": frames, "shiny": bool(shiny),
            "rarity": rarity, "trail": trail,
            "aura": gear_colors[3] if gear_colors and gear.get("rarity") in ("epico", "lendario") else None}
