"""Contrato entre a ficha da Bolota, os encaixes por quadro e os atlas que a página usa."""
import json
from pathlib import Path

from PIL import Image

from cardline import petart

ART = Path(petart.__file__).parent / "web/pets/taku"


def test_manifest_and_geometry():
    manifest = json.loads((ART / "manifest.json").read_text())
    size = manifest["frameSize"]
    assert size == 384
    assert manifest["animations"]["attack"]["frames"] == list(range(12))
    assert len(manifest["frames"]) == manifest["frameCount"] == 12
    hands = [frame["anchors"]["handLeft"] for frame in manifest["frames"]]
    assert len(set(map(tuple, hands))) > 6
    for layer in manifest["layers"]:
        for name in ("src", "mask") if layer["op"] == "REPLACE" else ("src",):
            with Image.open(ART / layer[name]) as im:
                assert im.mode == "RGBA"
                assert im.getchannel("A").getextrema() == (0, 255)
                if layer.get("atlas"):
                    assert im.size == (layer.get("frameWidth", size) * 4, layer.get("frameHeight", size) * 3)
        if "anchor" in layer:
            for frame in manifest["frames"]:
                point = frame["anchors"][layer["anchor"]]
                if isinstance(point, dict):
                    assert all(type(point[key]) is int for key in ("x", "y", "rotation"))
                else:
                    assert all(type(v) is int for v in point)
    with Image.open(ART / manifest["skinMask"]) as mask, Image.open(ART / "body.png") as body:
        assert mask.size == body.size
        for i in manifest["animations"]["idle"]["frames"]:
            x, y = i % 4 * size, i // 4 * size
            box = body.crop((x, y, x + size, y + size)).getbbox()
            assert box[3] == manifest["origin"][1]


def test_selection_preserves_other_appearances():
    def sprite(stage="adulto", element="raio", **options):
        return petart.sprite(12, element, stage, poses=("idle",), body="bolota", **options)
    bare = sprite()
    equipped = sprite(element2="sombra", gear={"kind": "luvas", "shape": 2, "rarity": "epico"})
    assert bare["modular"]["gear"] == {}
    assert equipped["modular"]["model"] == bare["modular"]["model"]
    assert equipped == sprite(element2="sombra")
    assert equipped["modular"]["element2"] == "sombra"
    assert sprite("filhote")["modular"]["model"] == "taku/child"
    assert sprite("jovem", element2="mare")["modular"]["model"] == "taku/young"
    veteran = sprite("veterano", rarity="lendario", talents=["riscos"], marks={"medal": "ouro"})["modular"]
    assert veteran["veteran"] and veteran["card"] and veteran["details"]
    item = {"kind": "elmo", "shape": 1, "rarity": "lendario", "colors": ["#121212"] * 4}
    for stage in ("filhote", "jovem", "adulto", "veterano"):
        for style in ({}, {"hat": "coroa"}, {"rare": "asas"}):
            assert sprite(stage, gear=item, **style) == sprite(stage, **style)
    assert sprite(gear={"kind":"luvas","shape":0,"rarity":"epico"})["modular"]["gear"] == equipped["modular"]["gear"]
    for other in (sprite(element="brasa"), sprite(hat="coroa"), sprite(rare="asas")):
        assert "modular" not in other
        assert other["frames"]["idle"]


def test_all_stage_clips_and_equipment_are_loadable():
    from cardline import petgear, pettaku

    for folder in (ART, ART / "child", ART / "young"):
        m = json.loads((folder / "manifest.json").read_text())
        assert m["showEquipment"] is False
        assert m["frameSize"] == 384 and m["origin"] == [192, 365]
        assert set(petart.POSES) <= m["animations"].keys()
        assert {l["when"]["element2"] for l in m["layers"] if "element2" in l.get("when", {})} == pettaku.AFFINITIES.keys()
        slots = {(l["when"]["slot"], l["when"]["grade"]) for l in m["layers"] if "slot" in l.get("when", {})}
        assert slots == {(part, grade) for part in petgear.KINDS for grade in ("simple", "epic", "legendary")}
        for seq in m["animations"].values():
            points = seq.get("frameData", m["frames"])
            for idx in seq["frames"]:
                assert len(points[idx]["anchors"]) >= 14
            for piece in m["layers"]:
                override = seq.get("overrides", {}).get(piece["id"])
                layer = piece | (override or {})
                with Image.open(folder / layer["src"]) as image:
                    assert image.mode == "RGBA"
                    if layer.get("atlas"):
                        indices = seq["frames"] if override or "indices" not in seq else seq["indices"]
                        cols = seq.get("atlasColumns", m["atlasColumns"])
                        assert image.width == cols * layer.get("frameWidth", 384)
                        assert image.height >= (max(indices) // cols + 1) * layer.get("frameHeight", 384)
            with Image.open(folder / seq.get("skinMask", m["skinMask"])) as mask:
                assert mask.mode == "RGBA"


def test_armor_tiers_have_distinct_outlines_and_crisp_transparency():
    # A silhueta continua identificável quando a gema e os rebites perdem a cor.
    for folder in (ART, ART / "young", ART / "child"):
        for slot, side in (("elmo", "center"), ("amuleto", "center"), ("luvas", "left"), ("botas", "left")):
            silhouettes = set()
            for grade in ("simple", "epic", "legendary"):
                with Image.open(folder / f"{slot}-{grade}-{side}.png") as item:
                    alpha = item.getchannel("A")
                    assert set(alpha.tobytes()) == {0, 255}
                    silhouettes.add(alpha.resize((48, 48), Image.Resampling.NEAREST).tobytes())
            assert len(silhouettes) == 3


def test_strike_equipment_tracks_the_extended_limbs():
    plan = json.loads((ART / "manifest.json").read_text())
    layers = {layer["id"]: layer for layer in plan["layers"]}
    for slot, joint in (("botas", "boot"), ("luvas", "fist")):
        for side in ("left", "right"):
            layer = layers[f"{slot}-legendary-{side}"]
            assert layer["anchor"] == joint + side.title()
            poses = [frame["anchors"][layer["anchor"]] for frame in plan["frames"]]
            assert poses[0]["rotation"] == poses[-1]["rotation"] == 0
            assert any(abs(point["rotation"]) >= 12 for point in poses[4:7])
            assert len({(point["x"], point["y"]) for point in poses}) == 12
