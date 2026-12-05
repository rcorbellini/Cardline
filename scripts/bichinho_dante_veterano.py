"""Gera os atlas do Dante aprovado no largo, com um corpo animado para cada afinidade.

uv run --with playwright python scripts/bichinho_dante_veterano.py cardline/web/pets/dante-veterano
"""

import argparse
import base64
from io import BytesIO
import json
import math
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

SOURCE = Path(__file__).with_suffix(".js")
ELEMENTS = ("folha", "raio", "mare", "sombra", "rocha")
# Quantidade, intervalo por quadro em milissegundos e repetição da pose.
ACTIONS = {
    "idle": (4, 240, True), "walk": (6, 150, True), "run": (6, 95, True),
    "attack": (4, 92, False), "critical": (6, 88, False), "power": (8, 110, False),
    "hurt": (3, 130, False), "dodge": (4, 90, False), "eat": (4, 180, True),
    "sleep": (4, 340, True), "victory": (6, 150, False), "defeat": (6, 170, False),
    "guard": (4, 170, True), "watch": (4, 230, True), "blink": (4, 110, False),
    "happy": (4, 180, True), "angry": (4, 180, True), "sad": (4, 220, True),
    "drink": (8, 125, False), "pick": (8, 125, False),
}
RELEASE = {"attack": 2, "critical": 4, "power": 6}
SKIN_COLORS = [
    ["#832d32"], ["#ad3f2e"], ["#d6532e"], ["#ef7435"], ["#fa9844"],
]


def image(text):
    with Image.open(BytesIO(base64.b64decode(text))) as source:
        return source.convert("RGBA")


def save_sheet(frames, path, crop=False):
    """O corpo tem a caixa comum. Os efeitos guardam somente a área que usam na ação."""
    width, height = frames[0].size
    box = (0, 0, width, height)
    if crop:
        bounds = [part.getbbox() for part in frames if part.getbbox()]
        if not bounds:
            return None
        box = (min(b[0] for b in bounds), min(b[1] for b in bounds),
               max(b[2] for b in bounds), max(b[3] for b in bounds))
    w, h = box[2] - box[0], box[3] - box[1]
    atlas = Image.new("RGBA", (4 * w, math.ceil(len(frames) / 4) * h))
    for i, frame in enumerate(frames):
        atlas.paste(frame.crop(box), (i % 4 * w, i // 4 * h))
    atlas.save(path)
    return box


def decoration(page, folder, layers, age, part):
    canvas = image(page.evaluate("args => danteArt.decoration(...args)", [age, part]))
    box = canvas.getbbox()
    canvas.crop(box).save(folder / f"{part}.png")
    anchor = "collar" if part == "veteran" else part
    layers.append({"id": part, "src": f"{part}.png", "op": "ADD", "anchor": anchor,
                   "z": 66 if part == "card" else 46, "when": {part: True}, "x": box[0], "y": box[1]})


def build(page, destination, age, subdir):
    folder = destination / subdir
    folder.mkdir(parents=True, exist_ok=True)
    layers = [{"id": "base", "src": "body.png", "op": "RECOLOR", "region": "skin", "atlas": True, "z": 40}]
    animations = {}
    for pose, (count, duration, loop) in ACTIONS.items():
        records = page.evaluate(
            "([age,pose,n]) => Array.from({length:n},(_,i)=>danteArt.render(age,pose,i))",
            [age, pose, count])
        body = "body.png" if pose == "idle" else f"pose-{pose}.png"
        save_sheet([image(r["body"]) for r in records], folder / body)
        seq = {"frames": list(range(count)), "frameDurationMs": duration, "loop": loop}
        if pose != "idle":
            seq["overrides"] = {"base": {"src": body}}
        if pose in RELEASE:
            seq["releaseFrame"] = RELEASE[pose]
        if pose in ("pick", "drink"):
            seq["contactFrame"] = 4
        anchors = [{"anchors": r["anchors"]} for r in records]
        body_layer = layers[0] if pose == "idle" else seq["overrides"]["base"]
        body_layer["elementSources"] = {}
        for element in ELEMENTS:
            variants = page.evaluate(
                "([age,p,n,e]) => Array.from({length:n},(_,i)=>danteArt.render(age,p,i,e))",
                [age, pose, count, element])
            file = f"{pose}-{element}.png"
            save_sheet([image(r["body"]) for r in variants], folder / file)
            body_layer["elementSources"][element] = file
            for frame, variant in zip(anchors, variants):
                changed = {k: v for k, v in variant["anchors"].items() if v != frame["anchors"][k]}
                if changed:
                    frame.setdefault("anchorOverrides", {})[element] = changed
        if pose == "idle":
            idle_frames = anchors
        else:
            seq["frameData"] = anchors
        animations[pose] = seq
        for side, z in enumerate((20, 64)):
            file = f"fx-{pose}-{side}.png"
            box = save_sheet([image(r["effects"][side]) for r in records], folder / file, crop=True)
            if box:
                layers.append({"id": file[:-4], "src": file, "z": z, "atlas": True, "op": "ADD",
                               "x": box[0] - 48, "y": box[1] - 48, "frameWidth": box[2] - box[0],
                               "frameHeight": box[3] - box[1], "when": {"animation": pose, "effects": True}})
    for element in ELEMENTS:
        accents = page.evaluate(
            "([age,element,n]) => Array.from({length:n},(_,i)=>danteArt.powerAccent(age,i,element))",
            [age, element, ACTIONS["power"][0]])
        file = f"fx-power-{element}.png"
        box = save_sheet([image(data) for data in accents], folder / file, crop=True)
        layers.append({"id": file[:-4], "src": file, "z": 21, "op": "ADD", "atlas": True,
                       "x": box[0] - 48, "y": box[1] - 48, "frameWidth": box[2] - box[0],
                       "frameHeight": box[3] - box[1],
                       "when": {"animation": "power", "effects": True, "element2": element}})
    if age == "adult":
        decoration(page, folder, layers, age, "veteran")
    decoration(page, folder, layers, age, "card")
    # As peças compradas e os despertares de Brasa já têm arte por idade.
    archive = SOURCE.parent.parent / "cardline/web/pets/dante" / subdir
    for layer in json.loads((archive / "manifest.json").read_text())["layers"]:
        when = layer.get("when", {})
        if "hat" in when or "rare" in when:
            prefix = "../../dante/" + subdir + "/" if subdir else "../dante/"
            layers.append({**layer, "src": prefix + layer["src"]})
    manifest = {"version": 1, "species": "dante-veterano", "stage": age, "frameSize": 384,
                "origin": [192, 365], "sceneScale": 1.16, "atlasColumns": 4, "frameCount": len(idle_frames),
                "frameDurationMs": 125, "padding": 64, "portraitPad": 36, "showEquipment": False,
                "skinColors": SKIN_COLORS, "frames": idle_frames, "animations": animations, "layers": layers}
    (folder / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, separators=(",", ":")) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        page = browser.new_page()
        page.add_script_tag(path=str(SOURCE))
        for age, subdir in (("adult", ""), ("child", "child"), ("young", "young")):
            build(page, args.destination, age, subdir)
        browser.close()


if __name__ == "__main__":
    main()
