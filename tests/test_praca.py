"""A pintura do largo tem peças independentes para a profundidade e para as atividades."""
import json
import re
from pathlib import Path

from PIL import Image

ART = Path(__file__).resolve().parents[1] / "cardline/web/praca/largo"


def test_square_has_individual_pieces_and_clear_gates():
    manifest, = ART.glob("cena-*.json")
    plan = json.loads(manifest.read_text())
    with Image.open(ART / plan["ground"]) as ground:
        assert ground.size == (1024, 1536)
    pieces = {part["id"]: part for part in plan["records"]}
    assert len(pieces) == len(plan["records"])
    assert {"largo", "rosa", "lajes", "banco", "agua-canal", "agua-fonte", "chafariz", "arvore-frente"} <= pieces.keys()
    assert pieces["largo"]["foot"] == pieces["rosa"]["foot"] == 0
    assert pieces["agua-fonte"]["foot"] == pieces["chafariz"]["foot"]
    assert pieces["arvore-frente"]["kind"] == "fruittree"
    assert len({fruit["id"] for fruit in plan["fruits"]}) == len(plan["fruits"]) > 1
    with Image.open(ART / plan["atlas"]) as atlas:
        for part in pieces.values():
            x, y, w, h = part["rect"]
            assert 0 <= x < x + w <= atlas.width and 0 <= y < y + h <= atlas.height
        for name, passage in (("portao-alto", 550), ("pilares", 525)):
            for side in ("1", "2"):
                part = pieces[f"{name}-{side}"]
                x, y, w, h = part["rect"]
                column = passage - part["x"]
                if 0 <= column < w:
                    assert not atlas.getchannel("A").crop((x + column, y, x + column + 1, y + h)).getbbox()


def test_square_fighters_keep_the_road_clear_and_the_boss_stands_on_the_compass():
    import shutil
    import subprocess

    import pytest

    node = shutil.which("node")
    if not node:
        pytest.skip("Precisa do Node para conferir os postos do canvas.")
    module = (ART.parents[1] / "petsquare.js").read_text()
    app = (ART.parents[1] / "app.js").read_text()
    block = app[app.index("const PET_PRACA_ROAD = ["):app.index("].map(", app.index("const PET_PRACA_ROAD = ["))]
    road = [(int(x), int(y)) for x, y in re.findall(r"\[(\d+), (\d+)\]", block)]
    road = [((x - 32) / 960, y * 300 / 1536) for x, y in road]  # da pintura para a cena (a largura como fração)

    def road_x(foot: float) -> float:  # o meio do caminho na altura do pé
        return next(x0 + (x1 - x0) * (foot - y0) / (y1 - y0) for (x0, y0), (x1, y1) in zip(road, road[1:]) if y0 <= foot <= y1)

    compass = next(p for p in json.loads(next(ART.glob("cena-*.json")).read_text())["records"] if p["id"] == "rosa")
    for width in (188, 280):
        script = f"""
const PET_S = 24, PET_FLOOR = {{bottom: 254}};
{module}
const places = siege => Array.from({{length: siege ? 16 : 4}}, (_, slot) =>
  petSquare.post({width}, {{slot, row: Math.floor(slot / 8)}}, siege));
console.log(JSON.stringify([places(false), places(true), petSquare.bossFoot]));
"""
        waves, event, foot = json.loads(subprocess.check_output([node, "-e", script], text=True))
        assert compass["y"] < foot * 1536 / 300 < compass["y"] + compass["rect"][3]
        for x, y, aim in waves + event:
            assert 0 <= x <= width - 24 and 0 < y <= 254 and aim == width / 2
        # nas levas, o pé fica fora do caminho na altura dele (lá em cima o caminho faz a curva pela direita do chafariz):
        # meio bichinho e meio monstrinho, com folga (na boca do portão o caminho é estreito); no chefão de evento, fora
        # do meio, onde ele fica
        assert all(abs(x + 12 - road_x(y + 24) * width) > 18 for x, y, _ in waves)
        assert all(abs(x + 12 - width / 2) > 24 for x, _, _ in event)
        assert all(y >= foot - 5 for _, y, _ in event)
        assert len({tuple(pt[:2]) for pt in event}) == len(event)
