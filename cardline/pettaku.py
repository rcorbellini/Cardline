"""O desenho da Bolota de Raio em 48 px, a partir do redesenho do Taku."""

from __future__ import annotations

from pathlib import Path

SPRITES = Path(__file__).with_name("pettaku_art")
ELEMENT = "raio"
BODY = "bolota"
SKIN = ("#694033", "#9d542e", "#d98938", "#ffbb54", "#ffe19a")
BANDS = ("#46344e", "#786087")
AFFINITIES = {
    "brasa": ("#903839", "#ef6c54"),
    "mare": ("#23588d", "#69bded"),
    "folha": ("#365c35", "#92ca68"),
    "sombra": BANDS,
    "rocha": ("#655e59", "#c4b09b"),
}
# Cabeça, olhos, boca, peito, mãos, pés e centros dos olhos, em (linha, coluna).
ANCHORS = {
    "filhote": ((23, 8, 24), (33, 2), 38, 39, (), ((44, 17), (44, 30)), ((33, 20), (33, 29))),
    "jovem": ((19, 9, 24), (31, 3), 36, 34, ((35, 12), (35, 36)), ((44, 16), (44, 31)), ((31, 21), (31, 31))),
    "adulto": ((16, 10, 24), (30, 3), 35, 33, ((36, 9), (36, 39)), ((44, 15), (44, 31)), ((30, 21), (30, 31))),
    "veterano": ((15, 10, 24), (29, 3), 35, 32, ((37, 8), (37, 40)), ((44, 15), (44, 32)), ((29, 21), (29, 32))),
}


def frame_file(stage: str, second: str | None) -> Path:
    name = f"{stage}-sombra" if stage != "filhote" and second in AFFINITIES else stage
    return SPRITES / f"{name}.png"


def accents(color: str | None, row: int, col: int, stage: str, second: str | None) -> str | None:
    if second not in AFFINITIES:
        return color
    if stage == "filhote" and color in SKIN and (col < 16 or col > 32) and (row + col // 2) % 10 < 6:
        return AFFINITIES[second][int(color in SKIN[2:])]
    return AFFINITIES[second][BANDS.index(color)] if color in BANDS else color
