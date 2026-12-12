"""Monta os atlas do Inseto de Folha a partir dos 24 corpos aprovados, com o pé na mesma origem."""

import argparse
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw

from scripts.bichinho_jougofix_pixel import body

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "cardline/web/pets/jougofix"
ELEMENTS = ("folha", "brasa", "mare", "rocha", "raio", "sombra")
STAGES = ("child", "young", "adult", "veteran")
# A largura do casco vem do desenho da idade; o cristal e as folhas podem ultrapassá-la.
SCALES = (1.40, 1.47, 1.42, 1.20)
SKIN = ("#073f45", "#087575", "#119995", "#21c4ac", "#6de5c5")
SIZE = 384
GROUND = (192, 365)

# Cada batida desloca o apoio e gira o tronco. A textura das patas tem seu próprio ciclo.
# (deslocamento horizontal, vertical, rotação em graus)
REST = ((0, 0, 0),) * 4
STANCES = {
    "idle": REST,
    "walk": ((0, 0, 0), (1, -2, 1), (0, 0, 0), (-1, -2, -1)),
    "run": ((0, 0, -2), (5, -5, 2), (2, -1, 1), (-2, -5, -1)),
    "attack": ((0, 0, 0), (-8, 0, -5), (15, -5, 6), (0, 0, 0)),
    "critical": ((0, 0, 0), (-12, 0, -8), (22, -8, 10), (0, 0, 0)),
    "power": ((0, 0, 0), (-9, 0, -9), (10, -12, 4), (0, 0, 0)),
    "hurt": ((0, 0, 0), (-11, -5, -7), (-5, -2, -3), (0, 0, 0)),
    "dodge": ((0, 0, 0), (-13, -4, -5), (-19, -6, -6), (0, 0, 0)),
    "guard": ((0, 0, 0), (-2, 0, 2), (-4, 0, 4), (-4, 0, 4)),
    "sleep": ((0, 0, 1), (0, 0, 2), (0, 0, 2), (0, 0, 1)),
    "watch": ((0, 0, 0), (0, 0, -2), (0, 0, -3), (0, 0, 0)),
    "blink": REST,
    "eat": ((0, 0, 0), (1, 0, 4), (3, 0, 5), (0, 0, 0)),
    "drink": ((0, 0, 0), (1, 0, 5), (4, 0, 12), (0, 0, 0)),
    "pick": ((0, 0, 0), (-2, -2, -4), (6, -9, -10), (0, 0, 0)),
    "happy": ((0, 0, 0), (-1, -5, -3), (2, -10, 1), (0, 0, 0)),
    "victory": ((0, 0, 0), (-2, -4, -4), (2, -13, -5), (0, 0, 0)),
    "angry": ((0, 0, 0), (-3, 0, -2), (2, -2, 3), (0, 0, 0)),
    "sad": ((0, 0, 0), (0, 0, 3), (1, 0, 5), (1, 0, 5)),
    "defeat": ((0, 0, 0), (-4, -3, -5), (-6, 0, -11), (-7, 1, -15)),
}
LOOPS = {"idle", "walk", "run", "sleep", "watch", "eat", "blink", "happy", "angry"}
DURATIONS = {
    "idle": 190,
    "walk": 140,
    "run": 85,
    "sleep": 260,
    "pick": 160,
    "drink": 180,
}


def textures(row, folder, element):
    """Conserva o enquadramento da prancha e pinta a animação na grade dos contornos."""
    rest = body(row, element).getbbox()
    # A caixa em repouso permanece fixa; o passo pode passar da borda dela.
    # O pixel quadrado do mestre ocupa um bloco inteiro no atlas.
    # Adulto e veterano chegam a um pixel por célula no retrato de 48 px.
    sx = sy = (4, 6, 8, 8)[row]
    for track in ("idle", "walk", "sleep"):
        atlas = Image.new("RGBA", (SIZE * 4, SIZE))
        for i in range(4):
            stride = (0, 2, 0, -2)[i] if track == "walk" else 0
            breath = (0, 0, 1, 1)[i] if track != "walk" else 0
            source = body(
                row, element, closed=track == "sleep", stride=stride, breath=breath
            )
            box = source.getbbox()
            left = round(GROUND[0] + (box[0] - (rest[0] + rest[2]) / 2) * sx)
            top = round(GROUND[1] + (box[1] - rest[3]) * sy)
            right = round(GROUND[0] + (box[2] - (rest[0] + rest[2]) / 2) * sx)
            bottom = round(GROUND[1] + (box[3] - rest[3]) * sy)
            frame = source.crop(box).resize(
                (right - left, bottom - top), Image.Resampling.NEAREST
            )
            atlas.alpha_composite(frame, (SIZE * i + left, top))
        atlas.save(folder / f"{track}-{element}.webp", lossless=True, method=4)
    return (rest[2] - rest[0]) * sx, (rest[3] - rest[1]) * sy


def frame(row, size, pose, stance):
    w, h = size
    dx, dy, degrees = stance
    angle = math.radians(degrees)
    cosine, sine = math.cos(angle), math.sin(angle)

    def at(x, y):
        return [
            round(192 + dx + x * cosine - y * sine),
            round(365 + dy + x * sine + y * cosine),
        ]

    eye = -(36, 49, 55, 94)[row] * SCALES[row]
    face = at(w * 0.28, eye)
    mouth = at(w * 0.42, eye + w * 0.064)
    front = at(w * 0.43, -w * 0.06)
    anchors = {
        "root": {"x": 192 + dx, "y": 365 + dy, "rotation": degrees},
        "head": face,
        "eyes": face,
        "torso": at(0, -w * 0.34),
        "handLeft": at(w * 0.09, -w * 0.06),
        "handRight": front,
        "mouth": mouth,
        "projectile": at(w * 0.07, -h * 0.91),
        "card": at(-w * 0.31, -h * 0.95),
        "mantle": dict(zip(("x", "y"), at(-w * 0.22, -w * 0.44)), rotation=degrees),
        "contact": front if pose == "pick" else mouth,
    }
    return {"anchors": anchors}


def rare_layers(folder):
    """A casca do guardião e as asas de pétala da fada brotam sobre o casco adulto."""
    result = []
    for name in ("casca", "asas_petala"):
        im = Image.new("RGBA", (105, 83))
        draw = ImageDraw.Draw(im)
        if name == "asas_petala":
            # A asa maior aponta para trás; a curta cobre sua raiz por cima.
            for contour, midrib in (
                (
                    [
                        (92, 69),
                        (67, 56),
                        (30, 36),
                        (11, 16),
                        (9, 5),
                        (33, 7),
                        (59, 21),
                        (81, 41),
                    ],
                    [(14, 9), (45, 28), (83, 58)],
                ),
                (
                    [
                        (94, 69),
                        (72, 72),
                        (46, 68),
                        (23, 59),
                        (17, 49),
                        (32, 44),
                        (59, 48),
                        (84, 58),
                    ],
                    [(21, 51), (51, 58), (87, 65)],
                ),
            ):
                draw.polygon(contour, fill="#cb6894", outline="#402b48", width=3)
                draw.line(midrib, fill="#ffd5c8", width=3)
        else:
            draw.polygon(
                [(15, 52), (33, 40), (63, 42), (95, 59), (81, 72), (49, 77), (20, 67)],
                fill="#795438",
                outline="#382c30",
                width=3,
            )
            draw.line([(22, 59), (46, 51), (58, 55), (82, 58)], fill="#be965c", width=4)
            for x, y in ((22, 50), (43, 44), (67, 46)):
                draw.polygon(
                    [
                        (x + 6, y + 4),
                        (x - 4, y - 6),
                        (x - 7, y - 23),
                        (x + 3, y - 19),
                        (x + 12, y - 7),
                    ],
                    fill="#71a847",
                    outline="#324339",
                    width=3,
                )
                draw.line([(x - 4, y - 18), (x + 5, y - 4)], fill="#c7dc70", width=2)
        path = f"{name}.png"
        im.save(folder / path)
        result.append(
            {
                "id": name,
                "src": path,
                "op": "ADD",
                "anchor": "mantle",
                "x": -78,
                "y": -62,
                "z": 45,
                "when": {"rare": name},
            }
        )
    return result


def manifest(folder, stage, row, sizes):
    def source(track):
        return {
            "src": f"{track}-folha.webp",
            "elementSources": {e: f"{track}-{e}.webp" for e in ELEMENTS[1:]},
        }

    base = dict(
        id="base",
        op="RECOLOR",
        region="skin",
        z=40,
        anchor="root",
        x=-192,
        y=-365,
        atlas=True,
        **source("idle"),
    )
    card = {
        "id": "card",
        "src": ("../" if stage == "adult" else "../../") + "taku/card.png",
        "z": 60,
        "op": "ADD",
        "anchor": "card",
        "x": -12,
        "y": -15,
        "when": {"card": True},
    }
    animations = {}
    for pose, beats in STANCES.items():
        data = []
        for beat in beats:
            entry = frame(row, sizes["folha"], pose, beat)
            # As silhuetas têm larguras e alturas próprias, inclusive a nadadeira alta de Maré.
            entry["anchorOverrides"] = {
                e: frame(row, sizes[e], pose, beat)["anchors"] for e in ELEMENTS[1:]
            }
            data.append(entry)
        seq = {
            "frames": [0, 1, 2, 3],
            "loop": pose in LOOPS,
            "frameDurationMs": DURATIONS.get(pose, 125),
            "frameData": data,
        }
        if pose in {"walk", "run", "attack", "critical", "dodge", "pick"}:
            seq["overrides"] = {"base": source("walk")}
        elif pose in {"sleep", "blink", "defeat"}:
            seq["overrides"] = {"base": source("sleep")}
        if pose in {"attack", "critical", "power"}:
            seq["releaseFrame"] = 2
        if pose in {"drink", "pick"}:
            seq["contactFrame"] = 2
        animations[pose] = seq
    plan = {
        "version": 1,
        "species": "jougofix",
        "stage": stage,
        "frameSize": SIZE,
        "origin": list(GROUND),
        "frameCount": 4,
        "atlasColumns": 4,
        "frameDurationMs": 125,
        "showEquipment": False,
        "sceneScale": 1.15,
        "portraitPad": 0,
        "skinColors": [[c] for c in SKIN],
        "layers": [base, card]
        + (rare_layers(folder) if stage in ("adult", "veteran") else []),
        "animations": animations,
        "frames": animations["idle"]["frameData"],
    }
    (folder / "manifest.json").write_text(
        json.dumps(plan, separators=(",", ":")) + "\n"
    )


def build(target):
    for row, stage in enumerate(STAGES):
        folder = target if stage == "adult" else target / stage
        folder.mkdir(parents=True, exist_ok=True)
        sizes = {element: textures(row, folder, element) for element in ELEMENTS}
        manifest(folder, stage, row, sizes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destino", nargs="?", type=Path, default=TARGET)
    build(parser.parse_args().destino)
