"""A pintura do largo tem peças independentes para a profundidade e para as atividades."""
import json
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
