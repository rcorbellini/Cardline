"""Contrato entre a ficha da Bolota, os encaixes por quadro e os atlas que a página usa."""
import json
from math import dist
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
                alpha = im.getchannel("A")
                assert set(alpha.tobytes()) <= {0, 255} and alpha.getbbox()
                if layer.get("atlas"):
                    assert alpha.getextrema() == (0, 255)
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
    assert "modular" not in sprite(element="brasa")
    assert sprite(hat="cartola")["modular"]["hat"] == "cartola"
    for awakening in ("orbes", "asas_raio"):
        assert sprite(rare=awakening)["modular"]["rare"] == awakening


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


def test_species_selection_is_independent_of_name_rarity_and_equipment():
    gear = {"kind": "luvas", "shape": 2, "rarity": "lendario", "colors": ["#342348"]*4}
    for (body, element), model in petart.MODULAR_SPECIES.items():
        for stage, suffix in (("filhote","/child"), ("jovem","/young"), ("adulto",""), ("veterano","")):
            for seed in (17, 45):
                affinity = "mare" if element == "folha" else "folha"
                options = dict(body=body, poses=("idle",), rarity="lendario", hat="laco", element2=affinity)
                bare = petart.sprite(seed, element, stage, **options)
                assert petart.sprite(seed, element, stage, gear=gear, **options) == bare
                assert bare["modular"]["model"] == model + ("/veteran" if model == "jougofix" and stage == "veterano" else suffix)
                assert bare["modular"]["veteran"] == (stage == "veterano")
                assert bare["modular"]["card"] and bare["modular"]["hat"] == "laco"
                assert bare["modular"]["element2"] == affinity
        same_element = petart.sprite(1, element, "adulto", body="ave", poses=("idle",))
        other = "rocha" if element == "sombra" else "sombra"
        other_element = petart.sprite(1, other, "adulto", body=body, poses=("idle",))
        assert "modular" not in same_element and "modular" not in other_element


def test_species_use_five_anatomical_affinities_and_frame_specific_anchors():
    from cardline import petpower

    for (_, element), model in petart.MODULAR_SPECIES.items():
        stages = [("adult", ""), ("child", "child"), ("young", "young")]
        if model == "jougofix":
            stages.append(("veteran", "veteran"))
        for age, subdir in stages:
            folder = ART.parent / model / subdir
            plan = json.loads((folder / "manifest.json").read_text())
            assert plan["origin"] == [192,365] and plan["frameSize"] == 384
            assert plan["showEquipment"] is False and plan["stage"] == age
            layers = plan["layers"]
            base = next(layer for layer in layers if layer["id"] == "base")
            attached = {layer["when"]["element2"] for layer in layers if "element2" in layer.get("when", {})}
            assert attached | set(base.get("elementSources", {})) == set(petpower.ELEMENTS) - {element}
            assert set(petart.POSES) <= plan["animations"].keys()
            used_anchors = {layer["anchor"] for layer in layers if "anchor" in layer}
            for name, seq in plan["animations"].items():
                frames = seq.get("frameData", plan["frames"])
                assert all(used_anchors <= frames[i]["anchors"].keys() for i in seq["frames"])
                source = seq.get("overrides", {}).get("base", {}).get("src", base["src"])
                with Image.open(folder / source) as sheet:
                    assert sheet.has_transparency_data and sheet.width == 384 * 4
                    assert sheet.height == 384 * ((max(seq["frames"]) // 4) + 1)
                    if name == "idle":
                        assert sheet.crop((0,0,384,384)).convert("RGBA").getbbox()[3] == 365
                if name in ("attack", "power", "critical"):
                    release = seq["releaseFrame"]
                    assert frames[release]["anchors"]["projectile"] != frames[0]["anchors"]["projectile"]
            for layer in layers:
                with Image.open(folder / layer["src"]) as source:
                    assert source.has_transparency_data


def test_appearance_variant_coverage():
    from cardline import pet, petlook, petpower

    for species, primary in (("taku", "raio"), ("bibi", "mare"), ("leiteiro", "brasa"), ("silvao", "sombra")):
        for age, subdir in (("adult", ""), ("young", "young"), ("child", "child")):
            folder = ART.parent / species / subdir
            manifest = json.loads((folder / "manifest.json").read_text())
            conditions = [layer.get("when", {}) for layer in manifest["layers"]]
            assert {when["element2"] for when in conditions if "element2" in when} == (
                set(petpower.ELEMENTS) - {primary}
            )
            # os chapéus saíram do ateliê (03/12/2026): as camadas que sobraram são de chapéus aposentados, e nenhum se usa mais
            assert {when["hat"] for when in conditions if "hat" in when} <= set(petlook.RETIRED)
            if age == "adult":
                assert {when["rare"] for when in conditions if "rare" in when} == {
                    spec["look"] for spec in pet.RARE_FORMS.values() if spec["element"] == primary
                }
            else:
                assert all("rare" not in when for when in conditions) or species != "taku"

def test_scene_scale_matches_the_atlas_table():
    """O tamanho na cena de cada espécie e fase sai da tabela do gerador (o Taku é a régua, em 1)."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("atlas384", ART.parents[3] / "scripts" / "bichinho_atlas_384.py")
    atlas = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(atlas)
    for species in ("taku", "bibi", "leiteiro", "dante", "silvao"):
        for age, subdir in (("adult", ""), ("young", "young"), ("child", "child")):
            manifest = json.loads((ART.parent / species / subdir / "manifest.json").read_text())
            assert manifest.get("sceneScale", 1) == atlas.SCENE_SCALE.get(species, {}).get(age, 1)


def test_dante_affinities_grow_from_existing_anatomical_plates():
    for count, subdir in enumerate(("child", "young", ""), 1):
        folder = ART.parent / "dante" / subdir
        manifest = json.loads((folder / "manifest.json").read_text())
        parts = [layer for layer in manifest["layers"] if layer.get("when", {}).get("element2")]
        for element in ("folha", "raio", "sombra", "mare", "rocha"):
            attached = {layer["anchor"] for layer in parts if layer["when"]["element2"] == element}
            assert {a for a in attached if a.startswith("plate")} == {
                "plate"+str(i) for i in range(1, count+1)
            }
            assert attached <= {"crest", "tail", "back", "plate1", "plate2", "plate3"}
            assert ("tail" in attached) == (count > 1)


def test_dante_body_preserves_joint_lengths_during_motion():
    for subdir in ("child", "young", ""):
        folder = ART.parent / "dante" / subdir
        plan = json.loads((folder / "manifest.json").read_text())
        for pose in ("attack", "walk", "run", "defeat"):
            clip = plan["animations"][pose]
            frames = [frame["anchors"] for frame in clip.get("frameData", plan["frames"])]
            for side in ("Left", "Right"):
                joints = [("shoulder", "elbow"), ("elbow", "wrist"), ("hip", "knee"), ("knee", "ankle")]
                for start, end in joints:
                    lengths = [dist(p[start+side], p[end+side]) for p in frames]
                    assert max(lengths) - min(lengths) < 2.9
            assert any(abs(p["tail"]["rotation"]) > 4 for p in frames)
        release = plan["animations"]["attack"]["releaseFrame"]
        frames = plan["frames"]
        assert frames[release]["anchors"]["wristRight"][0] > frames[3]["anchors"]["wristRight"][0]


def test_leiteiro_and_bibi_keep_the_length_of_their_articulations():
    def point(value):
        return (value["x"], value["y"]) if isinstance(value, dict) else value

    for species in ("leiteiro", "bibi"):
        for subdir in ("child", "young", ""):
            folder = ART.parent / species / subdir
            manifest = json.loads((folder / "manifest.json").read_text())
            for action in ("attack", "walk", "run"):
                sequence = manifest["animations"][action]
                frames = [frame["anchors"] for frame in sequence.get("frameData", manifest["frames"])]
                if species == "leiteiro":
                    links = ([("shoulder"+side, "wrist"+side) for side in "LR"] if subdir == "child" else
                             [(start+side, end+side) for side in "LR" for start, end in
                              (("shoulder","elbow"), ("elbow","wrist"), ("hip","knee"), ("knee","ankle"))])
                else:
                    links = [("finRootL", "finTipL"), ("finRootR", "finTipR")]
                    if subdir != "child":
                        links += [("tailRoot", "tailMid"), ("tailMid", "tailTip"),
                                  ("hipFrontL", "ankleFrontL"), ("hipHindL", "ankleHindL")]
                for proximal, distal in links:
                    lengths = [dist(point(anchors[proximal]), point(anchors[distal])) for anchors in frames]
                    assert max(lengths) - min(lengths) < 2.9, (species, subdir, action, proximal, distal)
                assert any(frames[0][tip] != p[tip] for p in frames[1:] for _, tip in links)
            release = manifest["animations"]["attack"]["releaseFrame"]
            assert manifest["frames"][release]["anchors"]["projectile"] != manifest["frames"][0]["anchors"]["projectile"]


def test_serpente_slithers_and_releases_from_the_focinho_with_linked_mutations():
    for subdir in ("child", "young", ""):
        folder = ART.parent / "silvao" / subdir
        manifest = json.loads((folder / "manifest.json").read_text())
        layers = manifest["layers"]
        for layer in layers:
            if "element2" in layer.get("when", {}):
                anchor, depth = {"dorso": ("spine", 10), "crista": ("crest", 20), "escama": ("spine", 45)}[layer["id"].split("-")[-1]]
                assert (layer["anchor"], layer["z"]) == (anchor, depth)
                with Image.open(folder / layer["src"]) as png:
                    assert png.getbbox() == (0, 0, png.width, png.height)
        for pose in ("attack", "critical", "power"):
            sequence = manifest["animations"][pose]
            frames = sequence.get("frameData", manifest["frames"])
            points = [f["anchors"] for f in frames]
            release = sequence["releaseFrame"]
            assert [p["projectile"][0] for p in points].index(max(p["projectile"][0] for p in points)) == release
            assert points[release]["projectile"] == points[release]["mouth"]
            assert points[release]["crest"]["rotation"] != points[0]["crest"]["rotation"]
            assert {p["coil"][1] for p in points} == {365}
        for pose, sequence in manifest["animations"].items():
            texture = sequence.get("overrides", {}).get("base", {}).get("src", "body.png")
            with Image.open(folder / texture) as sheet:
                for i in sequence["frames"]:
                    x, y = (i % 4) * 384, (i // 4) * 384
                    left, top, right, floor = sheet.crop((x, y, x + 384, y + 384)).getbbox()
                    assert 0 < left < right < 384 and 0 < top < floor == 365, (subdir, pose, i)


def test_dante_reaches_the_square_with_the_drawn_hand_and_mouth_at_each_age():
    for age in ("child", "young", ""):
        folder = ART.parent / "dante-veterano" / age
        manifest = json.loads((folder / "manifest.json").read_text())
        assert manifest["species"] == "dante-veterano"
        for pose, joint in (("pick", "handRight"), ("drink", "mouth")):
            clip = manifest["animations"][pose]
            at = clip["contactFrame"]
            assert at * clip.get("frameDurationMs", manifest["frameDurationMs"]) == 500
            frames = [clip["frameData"][i]["anchors"] for i in clip["frames"]]
            assert frames[at]["contact"] == frames[at][joint] == frames[at+1]["contact"]
            assert frames[at]["contact"] != frames[0]["contact"]
            if pose == "pick":
                assert frames[at][joint][1] < frames[0][joint][1]
            else:
                assert frames[at][joint][1] > frames[0][joint][1]
        # A arte de origem do dragão continua disponível para reconstruir o Bípede de Rocha.
        assert (ART.parent / "dante" / age / "body.png").is_file()
    assert petart.MODULAR_SPECIES[("bipede", "brasa")] == "dante-veterano"


def test_dante_affinities_replace_the_body_in_motion():
    from PIL import ImageChops
    from cardline import petpower

    affinities = set(petpower.ELEMENTS) - {"brasa"}
    for age in ("child", "young", ""):
        folder = ART.parent / "dante-veterano" / age
        plan = json.loads((folder / "manifest.json").read_text())
        base = next(layer for layer in plan["layers"] if layer["id"] == "base")
        for pose, clip in plan["animations"].items():
            body = base | clip.get("overrides", {}).get("base", {})
            assert set(body["elementSources"]) == affinities
            with Image.open(folder / body["src"]) as neutral:
                for element, src in body["elementSources"].items():
                    with Image.open(folder / src) as variant:
                        assert variant.mode == "RGBA" and variant.size == neutral.size
                        if pose in ("idle", "walk", "drink", "pick", "defeat"):
                            # Uma afinidade muda a silhueta por dentro e por fora, inclusive quando a cabeça gira.
                            a, b = neutral.getchannel("A"), variant.getchannel("A")
                            assert ImageChops.subtract(a, b).getbbox(), (age, pose, element)
                            assert ImageChops.subtract(b, a).getbbox(), (age, pose, element)


def test_rock_dragon_keeps_affinities_in_the_body_throughout_each_animation():
    from PIL import ImageChops
    from cardline import petpower

    assert petart.MODULAR_SPECIES[("bipede", "rocha")] == "dragao-rocha"
    for age in ("child", "young", ""):
        folder = ART.parent / "dragao-rocha" / age
        plan = json.loads((folder / "manifest.json").read_text())
        assert plan["species"] == "dragao-rocha"
        base = next(layer for layer in plan["layers"] if layer["id"] == "base")
        conditions = [layer.get("when", {}) for layer in plan["layers"]]
        assert all("element2" not in condition for condition in conditions)
        assert {c["rare"] for c in conditions if "rare" in c} == {"placas", "punhos"}
        if not age:
            veteran = next(layer for layer in plan["layers"] if layer["id"] == "veteran")
            assert veteran["anchor"] == "plate1"
            assert set(veteran["elementSources"]) == set(petpower.ELEMENTS) - {"rocha"}
            assert all((folder / src).is_file() for src in veteran["elementSources"].values())
        for pose, seq in plan["animations"].items():
            body = base | seq.get("overrides", {}).get("base", {})
            assert set(body["elementSources"]) == set(petpower.ELEMENTS) - {"rocha"}
            with Image.open(folder / body["src"]) as sheet:
                size = sheet.size
                if pose in ("idle", "run", "attack"):
                    neutral = sheet.convert("RGBA").getchannel("A")
            for element, src in body["elementSources"].items():
                with Image.open(folder / src) as variant:
                    assert variant.size == size and variant.has_transparency_data
                    if pose in ("idle", "run", "attack"):
                        silhouette = variant.convert("RGBA").getchannel("A")
                        assert ImageChops.difference(neutral, silhouette).getbbox(), (age, pose, element)


def test_jougofix_portrait_preserves_the_authored_pixels():
    from scripts.bichinho_jougofix_pixel import body

    # Um pixel no retrato adulto corresponde a uma célula inteira do desenho.
    for row, folder in ((2, ART.parent / "jougofix"), (3, ART.parent / "jougofix/veteran")):
        for element in ("folha", "mare", "brasa", "raio", "rocha", "sombra"):
            model = body(row, element)
            with Image.open(folder / f"idle-{element}.webp") as atlas:
                tile = atlas.crop((0, 0, 384, 384)).resize((48, 48), Image.Resampling.NEAREST)
            assert tile.crop(tile.getbbox()).tobytes() == model.crop(model.getbbox()).tobytes()
