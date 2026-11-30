"""Gera a comparação do Taku adulto com os mesmos quadros RGBA que a página carrega."""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw


ART = Path(__file__).resolve().parents[1] / "cardline/web/pets/taku"
ANCHORS = {
    "crest": "Crista", "head": "Cabeça", "eyes": "Olhos", "neck": "Pescoço", "torso": "Tronco",
    "back": "Costas", "shoulderLeft": "Ombro próx.", "shoulderRight": "Ombro dist.",
    "handLeft": "Mão próx.", "handRight": "Mão dist.", "footLeft": "Pé próx.",
    "footRight": "Pé dist.", "projectile": "Projétil", "card": "Carta",
}
CASES = {
    "corpo": {}, "sombra": {"element2": "sombra"}, "manoplas": {"slot": "luvas", "grade": "legendary"},
    "sombra-manoplas": {"element2": "sombra", "slot": "luvas", "grade": "legendary"},
    "anchors": {"element2": "sombra", "slot": "luvas", "grade": "legendary"},
    "golpe-com-efeito": {"animation": "attack", "effects": True},
    "conjunto-lendario": {"slots": ("elmo", "oculos", "lenco", "amuleto", "luvas", "botas"),
                         "grade": "legendary", "element2": "sombra", "animation": "attack", "effects": True},
}


def sprite_tile(image, layer, index, plan):
    if not layer.get("atlas"):
        return image
    width = layer.get("frameWidth", plan["frameSize"])
    height = layer.get("frameHeight", plan["frameSize"])
    columns = plan["atlasColumns"]
    x, y = (index % columns) * width, (index // columns) * height
    return image.crop((x, y, x + width, y + height))


def placement(point):
    if isinstance(point, dict):
        return point["x"], point["y"], point.get("rotation", 0)
    return point[0], point[1], 0


def stamp(canvas, tile, xy, pivot, rotation):
    if not rotation:
        canvas.alpha_composite(tile, xy)
        return
    moving = Image.new("RGBA", canvas.size)
    moving.alpha_composite(tile, xy)
    moving = moving.rotate(-rotation, Image.Resampling.NEAREST, center=pivot)
    canvas.alpha_composite(moving)


def comparison(plan, images, option, label):
    pictures = []
    conditions = CASES[option]
    active = sorted((layer for layer in plan["layers"]
                     if all(value in conditions["slots"] if key == "slot" and "slots" in conditions
                            else conditions.get(key) == value for key, value in layer.get("when", {}).items())),
                    key=lambda layer: layer["z"])
    for index in plan["animations"]["attack"]["frames"]:
        points = plan["frames"][index]["anchors"]
        canvas = Image.new("RGBA", (480, 408))
        for layer in active:
            ax, ay, rotation = placement(points.get(layer.get("anchor"), (0, 0)))
            x, y = ax + layer["x"] + 48, ay + layer["y"]
            if layer["op"] == "REPLACE":
                mask = sprite_tile(images[layer["mask"]], layer, index, plan)
                canvas.paste((0, 0, 0, 0), (x, y, x + mask.width, y + mask.height), mask)
            tile = sprite_tile(images[layer["src"]], layer, index, plan)
            stamp(canvas, tile, (x, y), (ax + 48, ay), rotation)
        preview = Image.new("RGB", (640 if label else canvas.width, canvas.height), "#2a2336")
        preview.paste(canvas, mask=canvas.getchannel("A"))
        if label:
            pen = ImageDraw.Draw(preview)
            pen.text((494, 18), f"Quadro {index + 1} de {plan['frameCount']}", fill="#fff1a6")
            for n, (key, title) in enumerate(ANCHORS.items(), 1):
                x, y = points[key]
                x += 48
                pen.ellipse((x-4, y-4, x+4, y+4), fill="#fff9d7", outline="#48223f", width=2)
                pen.text((x+5, y-9), str(n), fill="#fff9d7", stroke_width=2, stroke_fill="#242032")
                pen.text((494, 43 + n*19), f"{n:02}  {title}", fill="#fff9d7")
        pictures.append(preview)
    return pictures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destino", type=Path)
    args = parser.parse_args()
    args.destino.mkdir(parents=True, exist_ok=True)
    plan = json.loads((ART / "manifest.json").read_text())
    names = {layer[key] for layer in plan["layers"] for key in ("src", "mask") if key in layer}
    images = {}
    for name in names:
        with Image.open(ART / name) as image:
            images[name] = image.convert("RGBA")
    for option in CASES:
        pictures = comparison(plan, images, option, option == "anchors")
        pictures[0].save(args.destino / f"taku-{option}.gif", save_all=True, append_images=pictures[1:],
                         loop=0, duration=plan["frameDurationMs"], disposal=2, optimize=True)


if __name__ == "__main__":
    main()
