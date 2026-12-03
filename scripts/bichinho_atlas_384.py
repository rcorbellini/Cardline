"""Empacota as bases autorais das três espécies em atlas, com poses e peças independentes."""
import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFilter

from cardline import petart, petlook
from scripts.bichinho_dante_rig import DanteRig
from scripts.bichinho_rig_especies import SpeciesRig

SIZE = 384
ORIGIN = (192, 365)
# O tamanho na cena por espécie e fase (o dono, 02/12/2026: o Taku é a régua; o Leiteiro, a Bibi e o Dante cresceram até o
# peso dele, um pouco acima, porque espalham a massa e pareciam menores). Sem entrada, 1.
SCENE_SCALE = {
    "leiteiro": {"child": 1.22, "young": 1.12, "adult": 1.12},
    "bibi": {"child": 1.14, "young": 1.29, "adult": 1.32},
    "dante": {"child": 1.2, "young": 1.2, "adult": 1.08},
}
NEAREST = Image.Resampling.NEAREST
AGES = ("child", "young", "adult")
# Cada sequência guarda duração em ms e indicação de repetição.
CLIPS = {
    "idle": (8, 150, True), "walk": (8, 100, True), "run": (8, 72, True),
    "attack": (12, 95, False), "critical": (12, 85, False), "power": (12, 104, False),
    "hurt": (5, 82, False), "dodge": (8, 78, False), "eat": (8, 115, True),
    "sleep": (6, 240, True), "blink": (4, 72, False), "victory": (10, 110, False),
    "defeat": (8, 130, False), "guard": (6, 132, True), "watch": (6, 142, True),
    "happy": (8, 110, True), "angry": (6, 110, True), "sad": (6, 145, True),
}
STRIKES = ("attack", "critical", "power")
PRIMARY = {"dante": "brasa", "leiteiro": "brasa", "bibi": "mare"}
PALETTES = {
    "folha": ("#182a28", "#47633e", "#799d46", "#c7e575"),
    "raio": ("#422442", "#984d29", "#e99b2a", "#fff182"),
    "sombra": ("#211a35", "#403057", "#775193", "#ba8dcc"),
    "mare": ("#162c47", "#215f77", "#419bab", "#9ee1d5"),
    "rocha": ("#292538", "#615763", "#9d8b85", "#dec5a5"),
    "brasa": ("#381e33", "#813136", "#d85c37", "#ffb648"),
}
# Raiz em (0, 0). Cada anatomia tem outro perfil e outro ponto de encaixe.
SHAPES = {
    "sprig": [(-12,9),(-13,-4),(-38,-23),(-43,-44),(-22,-40),(-8,-27),(-4,-50),(18,-67),(21,-43),(7,-20),(15,-2),(7,13)],
    "conductor": [(-18,12),(-16,-7),(-31,-29),(-26,-47),(-5,-30),(4,-62),(24,-48),(16,-11),(27,1),(8,18)],
    "horn": [(-18,15),(-25,2),(-32,-30),(-35,-55),(-14,-44),(-8,-25),(16,-20),(22,-1),(9,16)],
    "fin": [(-11,10),(-15,1),(-36,-18),(-43,-49),(-17,-39),(6,-57),(7,-35),(32,-31),(16,-13),(9,6)],
    "slab": [(-22,-13),(-12,-37),(14,-45),(30,-24),(23,7),(8,22),(-16,17)],
    "scoria": [(-18,18),(-31,-7),(-24,-25),(-4,-21),(13,-48),(18,-25),(27,-7),(11,17)],
    "leaf": [(-10,12),(-26,2),(-28,-18),(-21,-43),(5,-37),(21,-21),(13,-5),(-1,4)],
    "spike": [(-20,12),(-25,-5),(-31,-36),(-32,-59),(-14,-52),(1,-24),(20,-19),(18,10),(1,18)],
    "sail": [(-13,8),(-33,-6),(-48,-42),(-31,-36),(-24,-60),(-9,-42),(8,-56),(16,-29),(9,-5)],
    "wing": [(-9,19),(-39,10),(-73,-9),(-96,-57),(-71,-48),(-79,-82),(-62,-67),(-56,-103),
             (-39,-84),(-27,-53),(-8,-34),(12,-17)],
    "tail": [(5,20),(-21,15),(-45,-2),(-74,-4),(-95,-47),(-58,-38),(-76,-62),
             (-47,-61),(-27,-35),(-7,-12),(13,-3)],
}
# Os pares indicam encaixe, recorte, direção e ordem de desenho.
MUTATIONS = {
    "leiteiro": {
        "folha": (("shoulderLeft","sprig",1,44),("shoulderRight","sprig",-1,30)),
        "raio": (("shoulderLeft","conductor",1,30),("shoulderRight","conductor",-1,45)),
        "sombra": (("shoulderLeft","slab",1,45),("shoulderRight","spike",-1,30)),
        "mare": (("shoulderLeft","slab",1,45),("back","sail",-1,28)),
        "rocha": (("handLeft","slab",1,45),("handRight","slab",-1,45)),
    },
    "bibi": {
        "folha": (("crest","leaf",1,45),("back","sprig",1,28)),
        "raio": (("crest","spike",1,28),("handRight","conductor",-1,45)),
        "sombra": (("crest","horn",1,45),("back","sail",1,28)),
        "brasa": (("crest","scoria",1,44),("handLeft","scoria",1,45)),
        "rocha": (("crest","slab",1,45),("handRight","slab",-1,45)),
    },
}
RARE = {
    "dante": (("asas_chama","back","wing","brasa"),("magma","shoulderLeft","slab","brasa")),
    "leiteiro": (("asas_chama","back","wing","brasa"),("magma","shoulderLeft","scoria","brasa")),
    "bibi": (("barbatanas","crest","sail","mare"),("cauda_peixe","back","tail","mare")),
}


def tiles(path, pictures):
    w, h = pictures[0].size
    sheet = Image.new("RGBA", (4 * w, math.ceil(len(pictures) / 4) * h))
    for i, img in enumerate(pictures):
        sheet.paste(img, (i % 4 * w, i // 4 * h))
    sheet.save(path, optimize=True)


def expression(picture, points, species, age, pose, index):
    if pose not in ("sleep", "blink") or (pose == "blink" and index in (0, 3)):
        return picture
    result = picture.copy()
    pen = ImageDraw.Draw(result)
    x, y = points["eyes"]
    dist = {"child": 1., "young": .97, "adult": .98}[age]
    if species == "leiteiro":
        # Fecha as duas fendas claras sobre a pedra escura da face.
        for dx in (-14, 14):
            pen.rectangle((x+dx-6, y-15, x+dx+6, y+15), fill="#3b201d")
            pen.line((x+dx-5, y+2, x+dx+5, y+2), fill="#efad6d", width=3)
    elif species == "dante":
        pen.polygon([(x-23,y-10),(x-14,y-20),(x+4,y-20),(x+15,y-7),
                     (x+15,y+13),(x+3,y+17),(x-19,y+13)], fill="#a53829")
        pen.line([(x-20,y+7),(x-3,y+4),(x+12,y+8)], fill="#3a1821", width=5)
    else:
        for dx, w in ((-22, 21), (39 if age == "child" else 48, 11)):
            cx = x + round(dx*dist)
            pen.ellipse((cx-w, y-23, cx+w, y+19), fill="#31b2b2")
            pen.line([(cx-w+3,y+5),(cx,y+9),(cx+w-4,y+4)], fill="#132d42", width=4)
        result.putalpha(picture.getchannel("A"))
    return result


def anatomy(shape, palette, scale, direction):
    dark, shade, mid, light = palette
    # A autoria da borda usa blocos de dois pixels para evitar contornos subpixel.
    def point(x, y):
        return round(64 + x*scale*direction/2), round(72 + y*scale/2)

    outline = SHAPES[shape]
    image = Image.new("RGBA", (128, 128))
    d = ImageDraw.Draw(image)
    d.polygon([point(*p) for p in outline], fill=shade, outline=dark, width=2)
    root = (5, 1)
    for i in range(1, len(outline) - 1):
        if i % 3 == 0:
            a, b = outline[i-1:i+1]
            d.polygon([point(*root), point(*a), point(*b)], fill=mid)
            tip = ((a[0]+b[0])*.4, (a[1]+b[1])*.43)
            d.line((point(*a), point(*tip)), fill=light, width=2)
    d.line([point(*p) for p in outline + outline[:1]], fill=dark, width=2)
    box = image.getbbox()
    return image.crop(box).resize((2*(box[2]-box[0]), 2*(box[3]-box[1])), NEAREST), (2*box[0]-128, 2*box[1]-144)


def contour(image, species):
    """Reforça a borda interna sem alterar a forma nem a posição dos pés."""
    edge = {"dante": ("#2b1822", "#5e2930"), "leiteiro": ("#30202c", "#64413e"),
            "bibi": ("#14223c", "#225263")}
    dark, light = (ImageColor.getrgb(color) for color in edge[species])
    rgba = np.array(image)
    alpha = rgba[:, :, 3]
    eroded = np.asarray(image.getchannel("A").filter(ImageFilter.MinFilter(11)))
    border = (alpha > 0) & (eroded == 0)
    pixels = rgba[:, :, :3]
    lit = pixels.astype(int).sum(axis=2) > 350
    pixels[border & ~lit] = dark
    pixels[border & lit] = light
    return Image.fromarray(rgba)


def skin(image, species):
    c = np.array(image)
    r, g, b, a = c.astype(int).transpose(2, 0, 1)
    mask = (b > r*1.25) & (g > r*1.30) if species == "bibi" else (r > b*1.4) & (r > g*1.20)
    return (a > 0) & mask


def hat_image(key, colors, factor):
    art = petart._canvas(48)
    sheet = art._Sheet()
    art._hat(sheet, key, {"head": (24, 7, 24)})
    colors = dict(zip((art.HAT_D, art.HAT, art.HAT_L, art.SPARK), (*colors, "#fff2ab")))
    im = Image.new("RGBA", (48, 48))
    for y, row in enumerate(sheet.ink):
        for x, color in enumerate(row):
            if color:
                im.putpixel((x, y), ImageColor.getcolor(colors[color], "RGBA"))
    box = im.getbbox()
    zoom = round(8*factor)
    return im.crop(box).resize(((box[2]-box[0])*zoom,(box[3]-box[1])*zoom), NEAREST), ((box[0]-24)*zoom,(box[1]-24)*zoom)


# Os dorsais nascem das placas naturais. Cada receita tem perfil, facetas e nervuras próprios.
DANTE_DORSALS = {
    "folha": {
        "colors": ("#172c27", "#32523a", "#59864d", "#85b95e", "#c9e179"),
        "outline": [(-51,-5),(-56,-27),(-41,-25),(-46,-40),(-21,-37),(-14,-45),
                    (11,-29),(32,-13),(44,6),(33,19),(12,20),(-14,11),(-38,9)],
        "facets": [
            (2,[(-51,-21),(-23,-17),(10,-4),(36,13),(4,16),(-35,6)]),
            (3,[(-42,-36),(-21,-32),(-13,-38),(10,-25),(29,-12),(38,8),(10,-4),(-20,-17)]),
            (4,[(-33,-31),(-15,-29),(7,-17),(30,3),(14,-4),(-4,-15)]),
        ],
        "lines": [(4,(-43,-26),(-13,-10),(13,1),(35,13)), (2,(-21,-30),(-21,-15),(-31,-7)),
                  (4,(1,-27),(2,-4),(-10,5)), (2,(17,-17),(16,3),(8,13))],
    },
    "raio": {
        "colors": ("#39233b", "#63422e", "#ab6c2e", "#edb345", "#fff5a5"),
        "outline": [(-53,-28),(-32,-28),(-36,-49),(0,-34),(9,-41),(26,-19),
                    (29,-11),(46,2),(42,18),(20,22),(1,13),(-11,4),(-26,6)],
        "facets": [
            (2,[(-47,-25),(-24,-18),(-27,-37),(-3,-26),(10,-35),(27,-13),(40,6),(28,18),(6,9),(-14,-1)]),
            (3,[(-50,-27),(-29,-26),(-34,-46),(0,-31),(9,-37),(27,-15),(27,-6),(11,-12),(8,-24),(-9,-19),(-20,-28),(-16,-12)]),
            (4,[(-32,-45),(-7,-34),(-13,-27),(-24,-32),(-21,-17),(-27,-20)]),
            (3,[(9,-9),(23,0),(37,3),(39,12),(21,13),(15,7)]),
        ],
        "lines": [(4,(-45,-24),(-17,-12),(-21,-27),(-3,-16),(8,-22),(18,-6),(35,7)),
                  (2,(3,4),(16,6),(20,15),(32,14))],
    },
    "sombra": {
        "colors": ("#20162d", "#33203f", "#563460", "#7d4c89", "#ba81bd"),
        "outline": [(-64,-47),(-43,-39),(-31,-29),(-20,-38),(-19,-24),
                    (1,-22),(24,-13),(45,1),(37,17),(21,23),(-1,16),(-29,-1),(-42,-16)],
        "facets": [
            (2,[(-59,-44),(-42,-35),(-24,-14),(2,-2),(30,10),(36,16),(19,21),(-6,13),(-33,-5)]),
            (3,[(-56,-43),(-38,-34),(-20,-24),(-11,-10),(9,-6),(22,0),(31,9),(-5,-3),(-28,-15)]),
            (4,[(-44,-35),(-29,-29),(-19,-20),(-4,-13),(-14,-12),(-30,-21)]),
        ],
        "lines": [(0,(-31,-13),(-16,-10),(-18,0),(-4,1),(6,13)), (3,(-12,11),(1,15),(16,16))],
    },
    "mare": {
        "colors": ("#142c45", "#1d536e", "#2f839a", "#61c4c6", "#c9efe1"),
        "outline": [(-54,-26),(-37,-31),(-49,-45),(-29,-41),(-16,-52),(-5,-40),
                    (12,-42),(17,-29),(31,-25),(36,-13),(47,6),(37,18),(19,19),(-10,14),(-40,7),(-50,-3),(-37,-11)],
        "facets": [
            (2,[(-50,-25),(-29,-27),(2,-20),(38,9),(18,17),(-10,11),(-43,4),(-28,-12)]),
            (3,[(-46,-42),(-29,-38),(-15,-49),(-5,-37),(11,-39),(15,-28),(30,-22),(41,7),(22,-2),(1,-21),(-20,-29)]),
            (4,[(-35,-38),(-29,-36),(-15,-47),(-7,-37),(-4,-33),(-16,-37),(-22,-32)]),
        ],
        "lines": [(3,(-47,-24),(-17,-20),(12,-7),(38,11)), (4,(-39,-42),(-18,-28),(14,-11),(39,10)),
                  (4,(-15,-47),(-3,-28),(18,-12),(39,10)), (3,(9,-36),(17,-22),(39,10)),
                  (3,(-38,4),(-12,0),(17,5),(38,11))],
    },
    "rocha": {
        "colors": ("#312835", "#64555a", "#89746a", "#b59d81", "#ecd3a6"),
        "outline": [(-48,-11),(-49,-28),(-30,-40),(-12,-40),(-5,-33),(11,-36),
                    (35,-26),(47,-6),(43,12),(27,23),(2,22),(-20,15),(-39,10)],
        "facets": [
            (2,[(-47,-27),(-29,-36),(-8,-34),(-1,-26),(-11,-9),(-28,-5),(-44,-12)]),
            (3,[(-44,-27),(-29,-37),(-12,-37),(-8,-31),(-17,-24),(-31,-20)]),
            (2,[(1,-24),(13,-32),(32,-22),(42,-5),(37,8),(22,15),(6,12),(-10,5)]),
            (3,[(2,-25),(13,-32),(32,-22),(37,-11),(24,-12),(17,-16),(7,-15)]),
            (1,[(-43,-9),(-27,-3),(-13,-6),(-14,2),(-3,12),(23,18),(39,10),(27,21),(2,20),(-21,13),(-37,8)]),
        ],
        "lines": [(0,(-4,-28),(-13,-15),(-10,-8),(-20,1)), (4,(-44,-27),(-29,-36),(-16,-37)),
                  (4,(13,-30),(30,-22),(33,-16)), (2,(-38,4),(-21,11),(-3,13),(13,19))],
    },
}

# Uma continuação pequena na cauda faz a mesma matéria aparecer longe do rosto.
DANTE_TAILS = {"folha": "leaf", "raio": "conductor", "sombra": "horn", "mare": "fin", "rocha": "slab"}


def dorsal(element, scale):
    design = DANTE_DORSALS[element]
    colors = design["colors"]
    image = Image.new("RGBA", (124, 100))
    pen = ImageDraw.Draw(image)

    def points(vertices):
        return [(round(66+x*scale/2),round(59+y*scale/2)) for x,y in vertices]

    outline = points(design["outline"])
    pen.polygon(outline, fill=colors[1])
    for tone, facet in design["facets"]:
        pen.polygon(points(facet), fill=colors[tone])
    for tone, *line in design["lines"]:
        pen.line(points(line), fill=colors[tone], width=2)
    pen.line(outline+outline[:1], fill=colors[0], width=2)
    box = image.getbbox()
    tile = image.crop(box).resize((2*(box[2]-box[0]), 2*(box[3]-box[1])), NEAREST)
    return tile, (2*box[0]-132, 2*box[1]-118)


def dante_membrane(age):
    """Une os raios do dorso aquático por uma faixa flexível atrás das placas."""
    image = Image.new("RGBA", (48, 72))
    pen = ImageDraw.Draw(image)
    y = 58 if age == "adult" else 46
    points = [(5,8),(17,12),(32,20),(44,32),(42,y-9),(29,y),(20,y-5),(9,y+1),(3,y-7),(14,y-29)]
    pen.polygon(points, fill="#1d4c69", outline="#142c45", width=2)
    pen.polygon([(8,12),(21,18),(31,23),(38,31),(37,y-10),(28,y-5),(21,y-10),(11,y-6),(17,y-29)],
                fill="#3299aa")
    pen.line([(10,15),(25,23),(35,33),(30,y-10)], fill="#76cbd0", width=2)
    tile = image.resize((96,144), NEAREST)
    return tile, (-55,-58 if age == "adult" else -46)


def dante_mutations(age, piece):
    count = AGES.index(age) + 1
    scale = (.71, .86, 1.11)[count-1]
    for element, shape in DANTE_TAILS.items():
        for i in range(count):
            # A última placa é menor e termina onde começa a cauda.
            piece(f"{element}-{i}", dorsal(element, scale*(1-.10*i)), f"plate{i+1}", 44+i, element2=element)
        if count >= 2:
            if element == "mare":
                piece("mare-membrana", dante_membrane(age), "back", 32, element2=element)
            piece(f"{element}-cauda", anatomy(shape, PALETTES[element], scale*.75, 1),
                  "tail", 43, element2=element)
        if element == "raio":
            # As pontas claras perfuram a raiz da crista. O punho fica com a anatomia de Brasa.
            piece("raio-crista", anatomy("conductor", ("#4a2939","#925530","#db9740","#fff3a5"), scale*.61, -1),
                  "crest", 28, element2=element)

def extras(folder, species, age):
    factor = {"child": .58, "young": .79, "adult": 1}[age]
    layers = []
    def piece(name, texture, anchor, z, **when):
        image, (x, y) = texture
        image.save(folder / (name + ".png"), optimize=True)
        layers.append(dict(id=name, src=name+".png", anchor=anchor, x=x, y=y, z=z, op="ADD", when=when))
    if species == "dante":
        dante_mutations(age, piece)
    for element, forms in MUTATIONS.get(species, {}).items():
        for j, (anchor, shape, direction, depth) in enumerate(forms):
            scale = factor*({"leiteiro": 1.39, "bibi": 1.20}[species])
            name = f"{element}-{j}"
            texture = anatomy(shape, PALETTES[element], scale, direction)
            if species == "bibi" and anchor == "crest":
                # A estrutura elemental toma o lugar da ponta da nadadeira dorsal.
                image, (x, y) = texture
                extent = max(image.height, 40-y)
                width = max(image.width, 27-x)
                replaced = Image.new("RGBA", (width, extent))
                pen = ImageDraw.Draw(replaced)
                pen.ellipse((-25-x,-46-y,24-x,1-y), fill="white")
                replaced.save(folder / (name+"-mask.png"), optimize=True)
                piece(name, texture, anchor, 45, element2=element)
                layers[-1].update(op="REPLACE", mask=name+"-mask.png")
            else:
                piece(name, texture, anchor, depth, element2=element)
    for rare, anchor, shape, element in RARE[species]:
        piece(rare, anatomy(shape, PALETTES[element], factor*1.17, 1), anchor, 24, rare=rare)
    if age == "adult":
        streak = {
            "dante": ("back", "slab", ("#491c2b","#653444","#955462","#deab8c"), .50, 46),
            "leiteiro": ("shoulderLeft", "slab", ("#5d3337","#8d665b","#b48a75","#ffead0"), .54, 46),
            "bibi": ("backFin", "fin", ("#182f51","#35557d","#548895","#b9efe0"), .42, 46),
        }
        anchor, shape, colors, scale, depth = streak[species]
        piece("veteran", anatomy(shape, colors, scale, 1), anchor, depth, veteran=True)
    for key, look in petlook.LOOKS.items():
        if look["kind"] == "chapeu":
            piece("hat-"+key, hat_image(key, look["colors"], factor), "hat", 58, hat=key)
    return layers


def build(source, dest, species, age, points):
    with Image.open(source) as image:
        picture = image.convert("RGBA")
    assert picture.size == (SIZE, SIZE) and picture.getbbox()[3] == ORIGIN[1], source
    folder = dest / species
    if age != "adult":
        folder /= age
    folder.mkdir(parents=True, exist_ok=True)
    points = points.copy()
    hx, _ = points["head"]
    points["hat"] = hx, picture.getbbox()[1] + 10
    layers = [dict(id="base", src="body.png", x=0, y=0, z=40, op="RECOLOR", region="skin", atlas=True)]
    layers.extend(extras(folder, species, age))
    shared = dest / "taku"
    # Relativa ao modelo, tanto nas subpastas das idades quanto no adulto.
    card = "../taku/card.png" if age == "adult" else "../../taku/card.png"
    if (shared / "card.png").exists():
        layers.append(dict(id="card", src=card, anchor="card", x=-12, y=-15, z=66, op="ADD", when={"card": True}))
    rig = DanteRig(picture, age) if species == "dante" else SpeciesRig(picture, age, species)
    colors = [[] for _ in range(5)]
    color_sources = [picture] if species == "dante" else [picture, rig.hidden]
    skin_pixels = [np.asarray(im)[:,:,:3][skin(im,species)] for im in color_sources]
    for rgb in np.unique(np.concatenate(skin_pixels), axis=0):
        light = (2*int(rgb[0])+3*int(rgb[1])+int(rgb[2]))//6
        bucket = min(4, max(0, (light-26)//36))
        colors[bucket].append("#%02x%02x%02x" % tuple(rgb))
    plan = dict(version=1, species=species, stage=age, frameSize=SIZE, atlasColumns=4, frameCount=12,
                frameDurationMs=95, showEquipment=False, portraitPad=32, origin=ORIGIN, animations={}, layers=layers, skinColors=colors)
    if SCENE_SCALE.get(species, {}).get(age, 1) != 1:
        plan["sceneScale"] = SCENE_SCALE[species][age]
    for pose, (count, ms, loop) in CLIPS.items():
        frames = []
        for i in range(count):
            face = expression(picture, points, species, age, pose, i)
            frames.append(rig.draw(face, points, pose, i, count))
        imgs, anchors = zip(*frames)
        body = "body.png" if pose == "attack" else f"pose-{pose}.png"
        tiles(folder/body, [contour(im, species) for im in imgs])
        seq = dict(frames=list(range(count)), frameDurationMs=ms, loop=loop)
        if pose in STRIKES:
            seq["releaseFrame"] = 6
        if pose == "attack":
            plan["frames"] = anchors
        else:
            seq.update(frameData=anchors, overrides={"base": {"src": body}})
        plan["animations"][pose] = seq
    (folder / "manifest.json").write_text(json.dumps(plan, ensure_ascii=False, separators=(",",":"))+"\n")


def taku_cosmetics(dest):
    """Mantém os visuais do Taku nos mesmos quadros de 384 px."""
    for age in AGES:
        factor = {"child": .58, "young": .79, "adult": 1}[age]
        folder = dest / "taku"
        if age != "adult":
            folder /= age
        path = folder / "manifest.json"
        plan = json.loads(path.read_text())
        plan["layers"] = [layer for layer in plan["layers"]
                          if not ({"hat", "rare"} & layer.get("when", {}).keys())]

        def cosmetic(name, texture, anchor, depth, **when):
            image, (x, y) = texture
            image.save(folder / (name + ".png"), optimize=True)
            plan["layers"].append(dict(id=name, src=name+".png", anchor=anchor, x=x, y=y,
                                       z=depth, op="ADD", when=when))

        for key, look in petlook.LOOKS.items():
            if look["kind"] == "chapeu":
                cosmetic("hat-"+key, hat_image(key, look["colors"], factor), "crest", 58, hat=key)
        if age == "adult":
            wing = anatomy("wing", ("#463053", "#72418a", "#d78937", "#fff6ac"), 1.13, 1)
            cosmetic("asas-raio-esq", wing, "shoulderLeft", 29, rare="asas_raio")
            mirrored = anatomy("wing", ("#463053", "#72418a", "#d78937", "#fff6ac"), .91, -1)
            cosmetic("asas-raio-dir", mirrored, "shoulderRight", 28, rare="asas_raio")
            orb = Image.new("RGBA", (44, 46))
            pen = ImageDraw.Draw(orb)
            pen.polygon([(14,0),(30,0),(43,15),(43,31),(29,45),(13,45),(0,31),(0,15)], fill="#46295d")
            pen.polygon([(14,5),(27,5),(38,17),(38,28),(26,39),(14,39),(5,29),(5,16)], fill="#e3a035")
            pen.polygon([(16,9),(27,9),(34,17),(33,25),(25,32),(13,30),(9,20)], fill="#ffc955")
            pen.polygon([(17,12),(25,12),(27,17),(20,22),(14,19)], fill="#fff3ab")
            cosmetic("orbe-esq", (orb, (-48, -43)), "shoulderLeft", 59, rare="orbes")
            cosmetic("orbe-dir", (orb, (17, -38)), "shoulderRight", 59, rare="orbes")
        path.write_text(json.dumps(plan, ensure_ascii=False, separators=(",", ":"))+"\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bases", type=Path)
    parser.add_argument("destino", type=Path)
    parser.add_argument("--species", choices=tuple(PRIMARY), help="regenera apenas uma espécie")
    args = parser.parse_args()
    anchors = json.loads((args.bases / "anchors.json").read_text())
    if not args.species and (args.destino / "taku/manifest.json").exists():
        taku_cosmetics(args.destino)
    for species in (args.species,) if args.species else PRIMARY:
        for age in AGES:
            build(args.bases/species/(age+".png"), args.destino, species, age, anchors[species][age]["anchors"])


if __name__ == "__main__":
    main()
