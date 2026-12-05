"""Desenha o Dragão de Rocha a partir do quadro original e das articulações guardadas do dragão."""

import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from scripts.bichinho_atlas_384 import expression
from scripts.bichinho_dante_rig import DanteRig

PETS = Path(__file__).resolve().parents[1] / "cardline/web/pets"
# Uma cor de contorno, cinco planos da pele e o brilho do calcário.
SKIN = ("20212d", "303040", "424356", "595d70", "787e8b", "a1a7a7", "d1d2bf")
BELLY = ("282531", "403740", "615256", "86706a", "b69b82", "dbc6a6", "f4dfb9")
# Da base escura do mineral até a luz do veio. A barriga e o focinho são do mesmo calcário em toda a família.
MINERALS = {
    "rocha": ("292633", "514453", "756471", "98807e", "bca08e", "d9bb9b", "f4e0b7"),
    "brasa": ("312431", "593541", "894345", "ab5546", "d77245", "fcab5b", "ffe4a3"),
    "mare": ("1c2b37", "2c4655", "36646d", "44818a", "69a6aa", "a1cacc", "d2e5d9"),
    "folha": ("252d32", "394940", "52634b", "708152", "96a460", "bbca84", "e5e8b7"),
    "raio": ("302a37", "50414a", "76594b", "a68146", "cca652", "edd478", "fff1ae"),
    "sombra": ("242234", "353147", "49415b", "64536f", "85698c", "b193ad", "d6b7ca"),
}
# Ponta e raiz de cada escama no desenho original, da nuca ao quadril.
DORSUM = {
    "adult": [(127, 122, 217, 40), (99, 187, 195, 36), (90, 246, 170, 31)],
    "young": [(127, 205, 202, 27), (120, 254, 174, 25)],
    "child": [(155, 263, 189, 15)],
}
# Deslocamento da ponta, em fração do comprimento. A deformação se dissipa antes da raiz.
TIP_SHAPE = {
    "rocha": (0, 0),
    "brasa": (-0.06, -0.10),
    "mare": (0.07, 0.08),
    "folha": (-0.08, -0.04),
    "raio": (-0.04, -0.16),
    "sombra": (-0.11, 0.08),
}
# As marcas são sulcos da superfície. As coordenadas locais acompanham o osso que as carrega.
VEINS = {
    "rocha": [[(10, 73), (35, 53), (58, 54), (83, 32)]],
    "brasa": [[(5, 74), (36, 56), (45, 35), (58, 42), (79, 19)], [(36, 56), (50, 68), (64, 58)]],
    "mare": [[(3, 57), (27, 51), (43, 53), (60, 47), (80, 29)], [(16, 74), (39, 68), (55, 69), (74, 56)]],
    "folha": [[(5, 80), (29, 68), (52, 52), (79, 22)], [(29, 68), (31, 43)], [(51, 53), (72, 55)]],
    "raio": [[(4, 72), (41, 51), (35, 67), (71, 40), (61, 43), (80, 20)]],
    "sombra": [[(3, 79), (33, 67), (55, 52), (66, 35), (76, 26)], [(10, 62), (31, 54), (48, 39)]],
}
SCALE = {"adult": 1.0, "young": 0.78, "child": 0.56}


def rgb(values):
    return np.array([tuple(bytes.fromhex(v)) for v in values], dtype=np.uint8)


def variant_part(part, name, element, stage, anchors):
    """A luz acompanha o relevo da pele original; pintamos as marcas antes de girar os ossos."""
    pixels = np.array(part)
    red, green, blue = pixels[:, :, :3].astype(float).transpose(2, 0, 1)
    light = 0.43 * red + 0.43 * green + 0.14 * blue
    shade = np.digitize(light, [31, 54, 81, 113, 149, 190])
    mineral = rgb(MINERALS[element])
    painted = rgb(SKIN)[shade]
    ochre = (green > 0.40 * red) & (green > blue * 1.24)
    painted[ochre] = rgb(BELLY)[shade[ochre]]
    y, x = np.indices(red.shape)
    s = SCALE[stage]
    if name == "head":
        eye_x, eye_y = anchors["eyes"]
        crest_y = anchors["crest"]["y"]
        on_crest = y < crest_y + (x - anchors["crest"]["x"]) * 0.18 + 12 * s
        painted[on_crest] = mineral[shade[on_crest]]
        # A pupila e o ponto claro devem continuar legíveis na Praça.
        eye = ((x - eye_x) / (22 * s + 3)) ** 2 + ((y - eye_y) / (24 * s + 2)) ** 2 < 1
        bright = eye & (green > 80) & (red > 150)
        painted[bright] = rgb(("523f32", "81633c", "a47d46", "be9150", "ddb66a", "f2d99b", "ffefd1"))[
            shade[bright]
        ]
    elif name == "tail":
        painted[ochre] = mineral[np.minimum(6, shade[ochre] + 1)]
    elif name in ("armL", "thighL"):
        # A luz mineral continua nos planos externos do ombro e do quadril.
        joint = anchors["shoulderLeft" if name == "armL" else "hipLeft"]
        jx, jy = (joint["x"], joint["y"]) if isinstance(joint, dict) else joint
        falloff = ((x - jx + 14 * s) / (40 * s)) ** 2 + ((y - jy - 5 * s) / (35 * s)) ** 2
        coat = (falloff < 1) & (shade >= 2) & ~ochre
        painted[coat] = mineral[shade[coat]]
    out = Image.fromarray(np.dstack((painted, pixels[:, :, 3])))
    areas = {
        "head": ("head", -58, -34, 43, 44),
        "tail": ("tail", -13, -12, 78, 33),
        "thighL": ("hipLeft", -44, 9, 46, 40),
        "armL": ("shoulderLeft", -37, 3, 36, 32),
    }
    if name in areas:
        joint, dx, dy, w, h = areas[name]
        point = anchors[joint]
        px, py = (point["x"], point["y"]) if isinstance(point, dict) else point
        overlay = Image.new("RGBA", part.size)
        pen = ImageDraw.Draw(overlay)
        for line in VEINS[element]:
            knots = [
                (round(px + s * (dx + w * u / 100)), round(py + s * (dy + h * v / 100))) for u, v in line
            ]
            pen.line(knots, fill=tuple(mineral[1]), width=max(2, round(6 * s)), joint="curve")
            pen.line(
                [(a, b - 1) for a, b in knots],
                fill=tuple(mineral[4]),
                width=max(1, round(3 * s)),
                joint="curve",
            )
        out.alpha_composite(overlay)
        out.putalpha(part.getchannel("A"))
    return out


def spine(body, original, stage, element):
    """Conserva a raiz e o relevo da escama original ao mudar seu material e a curva da ponta."""
    result = np.array(body)
    source = np.array(original)
    y, x = np.indices(result.shape[:2])
    colors = rgb(MINERALS[element])
    red, green, blue = source[:, :, :3].astype(float).transpose(2, 0, 1)
    # O relevo do dragão original está sobretudo no canal vermelho.
    value = 0.72 * red + 0.20 * green + 0.08 * blue
    shade = np.digitize(value, [34, 51, 68, 88, 130, 182])
    for tip, center, root, height in DORSUM[stage]:
        width = root - tip
        length = np.clip((root - x) / width, 0, 1)
        band = np.clip(1 - (abs(y - center) / height) ** 2, 0, 1)
        influence = length**1.4 * band
        dx, dy = TIP_SHAPE[element]
        sx = np.clip(np.rint(x - dx * width * influence).astype(int), 0, body.width - 1)
        sy = np.clip(np.rint(y - dy * width * influence).astype(int), 0, body.height - 1)
        # A cor passa do mineral para a pele nos últimos planos da raiz.
        mix = np.clip((root - x + width * 0.06) / (width * 0.30), 0, 1) * np.clip(band * 4, 0, 1)
        mix = np.rint(mix * 3) / 3
        region = (x <= root + width * 0.06) & (band > 0)
        out = result[sy, sx].copy()
        surface = colors[shade[sy, sx]]
        out[:, :, :3] = np.rint(out[:, :, :3] * (1 - mix[:, :, None]) + surface * mix[:, :, None])
        result[region] = out[region]
    return Image.fromarray(result)


def rare_art(folder, stage):
    """Os punhos crescem em volta da mão fechada; a couraça ocupa o peito, sob o braço."""
    outlines = {
        "punhos": [
            (-18, -7),
            (-14, -18),
            (-5, -22),
            (1, -17),
            (12, -18),
            (20, -8),
            (18, 5),
            (9, 15),
            (-4, 16),
            (-14, 10),
        ],
        "placas": [
            (-19, -26),
            (-4, -29),
            (14, -19),
            (19, -8),
            (16, 8),
            (3, 23),
            (-12, 25),
            (-22, 13),
            (-23, -12),
        ],
    }
    layers = []
    for key, joints in (
        ("punhos", ("handLeft", "handRight")),
        ("placas", ("torso", "shoulderLeft", "hipLeft")),
    ):
        for i, joint in enumerate(joints):
            size = SCALE[stage] * (0.7 if key == "placas" and i else 1)
            pts = [(round(32 + x * size), round(32 + y * size)) for x, y in outlines[key]]
            im = Image.new("RGBA", (64, 64))
            d = ImageDraw.Draw(im)
            colors = ("#272b3b", "#4a5364", "#708391", "#acbac0", "#e8d5ae")
            d.polygon(pts, fill=colors[0])
            inner = [(round(32 + (x - 32) * 0.85), round(32 + (y - 32) * 0.85)) for x, y in pts]
            d.polygon(inner, fill=colors[1])
            for k in range(1, 5):
                d.polygon([(32, 32), inner[k - 1], inner[k]], fill=colors[min(3, 1 + k % 3)])
            d.line(inner[1:3], fill=colors[4], width=max(1, round(2 * size)))
            box = im.getbbox()
            path = f"{key}-{i}.png"
            im.crop(box).save(folder / path)
            layers.append(
                dict(
                    id=f"{key}-{i}",
                    src=path,
                    anchor=joint,
                    x=box[0] - 32,
                    y=box[1] - 32,
                    z=44 + i,
                    op="ADD",
                    when={"rare": key},
                )
            )
    return layers


def veteran_wear(folder):
    """As duas ranhuras do veterano expõem o mineral claro da primeira placa dorsal."""
    sources = {}
    for element, palette in MINERALS.items():
        wear = Image.new("RGBA", (34, 20))
        draw = ImageDraw.Draw(wear)
        for line in ([(2, 13), (11, 7), (17, 7), (26, 2)], [(12, 17), (21, 11), (27, 10), (31, 7)]):
            draw.line([(x, y + 2) for x, y in line], fill="#" + palette[1], width=3)
            draw.line(line, fill="#" + palette[5], width=2)
        name = f"veterano-{element}.png"
        wear.save(folder / name)
        sources[element] = name
    return dict(
        id="veteran",
        src=sources.pop("rocha"),
        elementSources=sources,
        x=-17,
        y=-18,
        anchor="plate1",
        z=46,
        op="ADD",
        when={"veteran": True},
    )


def base_rig(source, stage, element, anchors):
    rig = DanteRig(source, stage)
    rig.parts = {name: variant_part(part, name, element, stage, anchors) for name, part in rig.parts.items()}
    rig.parts["body"] = spine(rig.parts["body"], source, stage, element)
    return rig


def source_files(stage):
    relative = Path() if stage == "adult" else Path(stage)
    return PETS / "dante" / relative, PETS / "dragao-rocha" / relative


def frame_pack(pictures, destination):
    """O índice zero reserva a transparência. As cores exatas também servem à tinta do jogador."""
    width, height = pictures[0].size
    sheet = Image.new("RGBA", (4 * width, ((len(pictures) + 3) // 4) * height))
    for i, picture in enumerate(pictures):
        sheet.paste(picture, (i % 4 * width, i // 4 * height))
    rgba = np.array(sheet)
    packed = rgba.view("<u4").reshape(rgba.shape[:2]).copy()
    packed[rgba[:, :, 3] == 0] = 0
    colors, indices = np.unique(packed, return_inverse=True)
    if len(colors) > 256:
        raise ValueError(f"A paleta de {destination} passou de 256 cores.")
    pal = colors.view(np.uint8).reshape(-1, 4)[:, :3].flatten().tolist()
    result = Image.frombytes("P", sheet.size, indices.astype(np.uint8).tobytes())
    result.putpalette(pal)
    result.save(destination, transparency=0, compress_level=8)


def generate(job):
    stage, element, only_idle = job
    origin, folder = source_files(stage)
    folder.mkdir(parents=True, exist_ok=True)
    plan = json.loads((origin / "manifest.json").read_text())
    source = Image.open(origin / "pose-idle.png").convert("RGBA").crop((0, 0, 384, 384))
    anchors = plan["animations"]["idle"]["frameData"][0]["anchors"]
    points = {k: (p["x"], p["y"]) if isinstance(p, dict) else p for k, p in anchors.items()}
    rig = base_rig(source, stage, element, anchors)
    closed = expression(source, points, "dante", stage, "sleep", 1)
    head_closed = variant_part(closed, "head", element, stage, anchors)
    for pose, seq in plan["animations"].items():
        if only_idle and pose != "idle":
            continue
        pictures = []
        for i in seq["frames"]:
            face = head_closed if pose == "sleep" or pose == "blink" and i in (1, 2) else rig.parts["head"]
            im, _ = rig.draw(face, {}, pose, i, len(seq["frames"]))
            pictures.append(im)
        frame_pack(pictures, folder / f"{pose}-{element}.png")


def manifest(stage):
    origin, folder = source_files(stage)
    plan = json.loads((origin / "manifest.json").read_text())
    plan["species"] = "dragao-rocha"
    # A tinta só alcança a pele. Mineral, ventre, pupila e garras conservam seus contrastes.
    plan["skinColors"] = [
        ["#" + v for v in group] for group in (SKIN[1:2], SKIN[2:3], SKIN[3:4], SKIN[4:5], SKIN[5:])
    ]
    base = plan["layers"][0]

    def files(pose):
        return dict(
            src=f"{pose}-rocha.png", elementSources={v: f"{pose}-{v}.png" for v in MINERALS if v != "rocha"}
        )

    base.update(files("attack"))
    layers = [base]
    for layer in plan["layers"][1:]:
        when = layer["when"]
        if "element2" in when or "rare" in when:
            continue
        if layer["id"] == "veteran":
            layers.append(veteran_wear(folder))
            continue
        if layer["id"] != "card":
            relative = "../dante/" if stage == "adult" else f"../../dante/{stage}/"
            layer["src"] = relative + layer["src"]
        layers.append(layer)
    plan["layers"] = layers + rare_art(folder, stage)
    for pose, seq in plan["animations"].items():
        if pose != "attack":
            seq["overrides"]["base"] = files(pose)
    (folder / "manifest.json").write_text(json.dumps(plan, ensure_ascii=False, separators=(",", ":")) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previa", action="store_true", help="gera somente os quadros de repouso")
    parser.add_argument("--processos", type=int, default=3)
    args = parser.parse_args()
    jobs = [(stage, el, args.previa) for stage in ("adult", "young", "child") for el in MINERALS]
    with ProcessPoolExecutor(max_workers=args.processos) as executor:
        list(executor.map(generate, jobs))
    if not args.previa:
        for stage in ("adult", "young", "child"):
            manifest(stage)
