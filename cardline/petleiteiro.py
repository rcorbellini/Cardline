"""O Golem de Brasa em 48 px, a partir do redesenho do Leiteiro."""

from __future__ import annotations

from pathlib import Path

SPRITES = Path(__file__).with_name("petleiteiro_art")
BODY = "golem"
ELEMENT = "brasa"
SKIN = ("#5d3532", "#874739", "#b56547", "#dd9069", "#f2b688")
MOSS = ("#4b5b40", "#71834b", "#adc16b")
AFFINITIES = {
    "mare": ("#315d73", "#4d94a7", "#a3dabd"),
    "folha": MOSS,
    "raio": ("#8b622c", "#c59b48", "#ffe393"),
    "sombra": ("#4b3b63", "#785b91", "#bc99c9"),
    "rocha": ("#616065", "#97918c", "#d8cbb0"),
}
CARD_AT = (25, 4)
CARD_WIDTH = 9

# Cabeça, olhos, boca, peito, mãos, pés e centros dos olhos, em (linha, coluna).
ANCHORS = {
    "filhote": ((25, 8, 26), (35, 2), 38, 40, (), ((45, 15), (45, 31)), ((36, 25), (36, 32))),
    "jovem": ((26, 8, 25), (30, 2), 34, 37, ((37, 10), (37, 35)), ((45, 16), (45, 30)), ((30, 23), (30, 29))),
    "adulto": ((24, 8, 26), (28, 2), 32, 35, ((37, 8), (37, 38)), ((44, 15), (44, 32)), ((28, 24), (28, 30))),
    "veterano": ((23, 8, 26), (27, 2), 31, 35, ((38, 7), (38, 39)), ((44, 15), (44, 32)), ((27, 24), (27, 30))),
}


def frame_file(stage: str, second: str | None) -> Path:
    name = f"{stage}-folha" if stage != "filhote" and second in AFFINITIES else stage
    return SPRITES / f"{name}.png"


def accents(color: str | None, row: int, col: int, stage: str, second: str | None) -> str | None:
    if second not in AFFINITIES:
        return color
    shades = AFFINITIES[second]
    if stage == "filhote" and color in SKIN and (col <= 19 or col >= 32) and (row + col // 2) % 10 < 6:
        return shades[min(2, SKIN.index(color) // 2)]
    return shades[MOSS.index(color)] if color in MOSS else color
