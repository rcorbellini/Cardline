"""Desenha a Serpente de Sombra e empacota as poses articuladas em atlas RGBA."""
import argparse
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw

from cardline import petlook
from scripts.bichinho_atlas_384 import CLIPS, ORIGIN, SIZE, STRIKES, hat_image, tiles
from scripts.bichinho_rig import Turn, transform_image

INK, SEAM, SHADE, MID, LIT, GLOW = "#221331", "#31204b", "#523079", "#8550ae", "#b378d0", "#e1a9e8"
BG, BELLY, BLOOM, EYE = "#4e2b6d", "#cb94dd", "#efbeef", "#fff6e7"
HOT, PINK = "#ec47b6", "#ffa0e3"

AGES = {
    "child": {
        "head": (28, 29, .76, .70),
        "neck": [(22,40),(25,37),(26,34),(25,31),(26,28),(33,29),(34,33),(32,38),(30,41),(28,43),(23,43)],
        "belly": [(26,41),(28,38),(29,34),(29,31),(32,31),(33,34),(31,39),(29,42)],
        "coil": [(12,40),(15,37),(19,36),(21,38),(25,38),(31,37),(35,38),(38,40),(39,42),
                 (37,44),(33,46),(20,46),(14,44),(11,42)],
        "back": [(14,40),(15,36),(18,34),(22,34),(25,36),(25,39),(22,38),(19,37),(16,39)],
        "crest": (22,28),
        "spine": (18,36),
        "root": (27,37),
        "hinge": (25,39),
        "projectile": (35,30),
    },
    "young": {
        "head": (29, 23.8, .89, .91),
        "neck": [(19,41),(23,37),(26,32),(27,29),(26,25),(33,23),(36,27),(36,32),(34,36),(30,41),
                 (27,43),(21,44)],
        "belly": [(23,42),(27,38),(30,34),(31,29),(31,26),(34,26),(35,31),(33,36),(30,40),(26,43)],
        "coil": [(7,41),(10,37),(14,35),(17,35),(20,37),(25,38),(29,37),(32,36),(36,37),(40,39),
                 (42,42),(40,44),(35,45),(26,45),(22,46),(14,45),(9,44)],
        "back": [(8,40),(10,35),(14,32),(19,31),(23,32),(26,34),(26,36),(24,37),(21,35),(17,35),(13,39),(10,42)],
        "crest": (22,23.5),
        "spine": (17,33),
        "root": (28,34),
        "hinge": (25,39),
        "projectile": (38,24),
    },
    "adult": {
        "head": (30, 18, 1.07, 1.00),
        "neck": [(19,40),(23,36),(26,31),(28,26),(28,23),(26,20),(34,19),(38,21),(39,25),
                 (38,29),(36,33),(33,37),(29,41),(25,43),(20,43)],
        "belly": [(23,41),(27,37),(31,32),(33,28),(34,23),(37,22),(38,26),
                  (36,31),(34,35),(30,39),(26,43)],
        "coil": [(3,41),(6,37),(10,35),(16,34),(19,35),(23,38),(26,38),(31,35),(37,35),(41,36),
                 (44,39),(45,41),(45,43),(42,45),(33,45),(29,46),(16,46),(10,45),(5,44)],
        "back": [(4,40),(7,34),(11,30),(16,29),(22,29),(26,31),(28,34),(28,36),(24,36),(21,34),(17,33),
                 (12,34),(9,37),(7,42)],
        "crest": (22,18),
        "spine": (16,31),
        "root": (28,32),
        "hinge": (27,36),
        "projectile": (41,18),
    },
}

ELEMENTS = {
    "folha": ("Folha", ("#243224","#3f6138","#709651","#b9da79")),
    "raio": ("Raio", ("#3b2437","#934e37","#df9c3c","#ffe77b")),
    "mare": ("Maré", ("#192948","#32588c","#519db7","#a3e5e5")),
    "brasa": ("Brasa", ("#40243d","#853848","#cb633f","#ffae67")),
    "rocha": ("Rocha", ("#272337","#51516b","#85849a","#c5bdbe")),
}

HEAD = [
    (-8,1),(-9,-2),(-7,-5),(-5,-7),(-1,-8),(4,-8),(7,-7),(9,-5),
    (11,-4),(12,-1),(12,3),(10,6),(6,8),(1,8),(-3,7),(-6,5),
]
FACE = [(0,-3),(3,-4),(5,-3),(8,-4),(10,-3),(11,-1),(11,3),(9,5),(6,7),(2,7),(-1,5),(-3,2),(-3,0)]
ANTLERS = (
    [(-6,-5),(-8,-8),(-8,-10),(-11,-10),(-12,-13),(-11,-15),(-8,-15),(-8,-13),(-6,-13),(-5,-10),(-3,-6)],
    [(2,-7),(3,-10),(4,-12),(4,-14),(7,-15),(9,-14),(9,-11),(8,-10),(7,-6)],
)

# Silhuetas da mutação em relação ao dorso. Cada uma tem um plano escuro e outro de luz.
STRUCTURES = {
    "folha": (
        [(-8,1),(-10,-2),(-11,-6),(-11,-11),(-9,-12),(-7,-10),(-1,-8),(2,-6),(4,-2),(4,2),(1,4),(-2,4)],
        [(-9,-10),(-8,-7),(-4,-6),(0,-3),(2,1),(0,2),(-5,0),(-8,-3)],
        [(-9,-9),(-7,-8),(-6,-6),(-3,-4),(-2,-2),(-5,-3),(-8,-6)],
    ),
    "raio": (
        [(-11,-11),(-8,-11),(-7,-10),(1,-8),(-1,-6),(5,-2),(0,-1),(3,4),(-1,4),(-8,-1),(-5,-3),(-12,-9)],
        [(-9,-9),(-2,-8),(-4,-6),(3,-2),(-2,-2),(1,2),(-5,-1),(-2,-3),(-8,-7)],
        [(-10,-9),(-4,-9),(-1,-8),(-4,-7),(-7,-8),(-6,-6),(-3,-5),(0,-3),(-4,-4)],
    ),
    "mare": (
        [(-12,3),(-12,-2),(-10,-7),(-7,-9),(-2,-11),(2,-11),(6,-9),(7,-6),(9,-3),(8,3),
         (5,4),(2,2),(-3,2),(-6,4),(-9,5)],
        [(-10,2),(-9,-4),(-6,-7),(-2,-9),(2,-9),(5,-8),(7,-4),(7,1),(4,1),(1,0),(-3,0),(-7,3)],
        [(-9,-2),(-6,-6),(-2,-8),(2,-9),(5,-8),(6,-6),(2,-7),(-1,-6),(-4,-4),(-6,1),(-8,2)],
    ),
    "brasa": (
        [(-10,4),(-11,0),(-10,-4),(-7,-8),(-7,-12),(-4,-11),(-2,-7),(-2,-4),(0,-6),(2,-10),
         (3,-11),(5,-8),(5,-6),(7,-3),(7,1),(4,4),(-3,5)],
        [(-9,1),(-8,-3),(-6,-6),(-6,-9),(-4,-8),(-3,-5),(-4,-1),(-2,0),(1,-3),(3,-8),(4,-5),(5,-2),(5,1),(2,3),(-5,3)],
        [(-8,0),(-7,-3),(-5,-6),(-5,-4),(-6,-1),(-5,1),(-7,2),(1,2),(3,-1),(4,-3),(4,0),(2,2)],
    ),
    "rocha": (
        [(-12,0),(-10,-5),(-8,-9),(0,-10),(6,-9),(9,-6),(9,0),(6,3),(-3,4),(-9,3)],
        [(-10,0),(-8,-5),(-6,-7),(0,-8),(5,-7),(7,-5),(6,-2),(1,0),(-5,1)],
        [(-8,-5),(-6,-7),(0,-8),(5,-7),(7,-5),(2,-5),(0,-6),(-3,-5),(-6,-3)],
    ),
}


def canvas():
    return Image.new("RGBA", (SIZE, SIZE))


def path(draw, points, color):
    # Degraus de quatro pixels no mestre. Volumes e contornos se mantêm sem interpolação.
    draw.polygon([(round(x*2)*4,min(364,round(y*2)*4-3)) for x,y in points],fill=color)


def local(draw, points, color, at, scale=(1,1)):
    x,y = at
    sx,sy = scale
    path(draw,[(x+u*sx,y+v*sy) for u,v in points],color)


def solid(draw, points, color, scale, pivot):
    x,y = pivot
    path(draw,[(x+(u-x)*scale[0],y+(v-y)*scale[1]) for u,v in points],color)


def body_parts(age, d, eyes_open=True, jaw=False):
    coil = canvas()
    draw = ImageDraw.Draw(coil)
    path(draw,d["back"],INK)
    bx, by = d["spine"]
    solid(draw,d["back"],SHADE,(.84,.82),(bx,by+4))
    local(draw,[(-6,1),(-4,-1),(0,-2),(2,-1),(4,0),(3,1),(0,.5),(-3,1),(-5,2)],
          LIT,(bx,by+1),(.7 if age=="child" else 1.1,1))
    path(draw,d["coil"],INK)
    fx,fy = sum(u for u,_ in d["coil"])/len(d["coil"]),42
    solid(draw,d["coil"],SEAM,(.92,.81),(fx,fy))
    solid(draw,d["coil"],MID,(.88,.65),(fx,fy-1.5))
    # A luz larga da volta da frente é diferente da dobra escura da volta de trás.
    local(draw,[(-13,1),(-9,-2),(-5,-3),(-2,-3),(2,-2),(5,-3),(9,-3),(13,-2),
                (15,0),(11,0),(7,-.7),(3,1),(-1,2),(-6,1),(-11,2)],LIT,
          (fx,41),(.71 if age=="child" else .92 if age=="young" else 1.12,1))
    local(draw,[(-10,1),(-7,-1),(-3,-2),(1,-1),(-2,0),(-7,1)],GLOW,(fx-1,41),
          (.60 if age=="child" else 1, .75))
    local(draw,[(0,0),(1.5,-1),(4,-.5),(5,.5),(3,1),(1,1)],SHADE,(fx+5,41),
          (.59 if age=="child" else .8,1))

    neck=canvas()
    draw=ImageDraw.Draw(neck)
    path(draw,d["neck"],INK)
    px,py=d["root"]
    solid(draw,d["neck"],SHADE,(.82,.88),(px,py))
    path(draw,d["belly"],BELLY)
    bx,by=d["head"][:2]
    for i in range({"child":3,"young":4,"adult":5}[age]):
        u=i/(3 if age=="adult" else 3.2)
        dx=bx+(2.2 if age=="child" else 4.5)-u*u*(3 if age=="child" else 10)
        dy=(by+4.2)+(39-by-4.2)*i/(2.7 if age=="child" else 3.5 if age=="young" else 4.5)
        local(draw,[(0,0),(2.2,.5),(2.4,1.1),(.1,.7)],BG,(dx,dy))
        local(draw,[(-.2,-.8),(1.5,-.5),(2,-.2),(.5,-.3)],BLOOM,(dx,dy))

    head=canvas()
    paint_head(ImageDraw.Draw(head),d["head"], eyes_open, jaw)
    return coil,neck,head


def paint_head(draw, box, eyes_open, jaw):
    x,y,sx,sy=box
    def color(p,ink):
        local(draw,p,ink,(x,y),(sx,sy))
    for p in ANTLERS:
        color(p,INK)
    color([(-7,-6),(-8,-9),(-7,-11),(-6,-10),(-4,-6)],LIT)
    color([(3,-7),(4,-10),(6,-11),(7,-10),(6,-7)],LIT)
    # As pontas magenta são planas e assimétricas, como na imagem avulsa.
    color([(-11,-13),(-10,-14.5),(-8.5,-14.5),(-8.5,-12.5),(-6.6,-12.5),(-6.2,-10.5),(-10.5,-10.5)],HOT)
    color([(-9.8,-14),(-8.5,-14),(-8.5,-12.4),(-9.8,-12.1)],PINK)
    color([(5,-13),(6,-14.3),(8,-13.7),(8,-11),(6,-10.5),(5,-11.5)],HOT)
    color([(6,-13.5),(7.4,-13.4),(7.4,-11.8),(6,-11.8)],PINK)
    color(HEAD,INK)
    color([(-8,-2),(-6,-5),(-2,-7),(4,-7),(7,-6),(10,-3),(11,2),(9,5),(5,7),(1,7),(-3,6),(-6,4),(-7,1)],MID)
    color([(-6,-4),(-2,-6),(3,-6),(6,-5),(7,-4),(4,-4),(1,-4),(-3,-2),(-6,-1)],LIT)
    color([(-5,-4),(-2,-5),(2,-5),(1,-4),(-2,-3),(-4,-3)],GLOW)
    color([(-7,1),(-5,0),(-4,4),(-2,6),(-5,5)],SHADE)
    color(FACE,INK)
    if eyes_open:
        # Os dois olhos se separam por um vão escuro. O do lado distante é mais estreito.
        color([(-.7,-.7),(3.2,-.7),(3.5,.5),(2.8,1.4),(2.8,3),(1.1,3),(.6,2.1),(-.7,2.1)],EYE)
        color([(7.1,-.8),(9.2,-.8),(9.5,.2),(9.1,1.4),(8.4,2),(7.4,1.7)],EYE)
    else:
        color([(-.7,1),(1,1.6),(3.2,.8),(2.7,2),(1,2.6),(-.5,2)],BELLY)
        color([(7.1,.8),(8.2,1.3),(9.4,.6),(9.1,1.9),(8.2,2.2),(7.3,1.8)],BELLY)
    if jaw:
        color([(6.5,4.3),(11,3),(10,5.5),(8,6.2),(6,6)],SHADE)
        color([(8.1,4.9),(10.4,4),(10,5.1),(9,5.4)],PINK)

def add_material(draw, element, colors, at, scale=(1,1)):
    outer, plane, bright = STRUCTURES[element]
    for p,color in zip((outer,plane,bright),(colors[0],colors[2],colors[3])):
        local(draw,p,color,at,scale)


def mutations(age, data, element, colors):
    rear, crest, front = canvas(), canvas(), canvas()
    draw = ImageDraw.Draw(rear)
    x, y = data["spine"]
    width = {"child": .60, "young": .75, "adult": 1.04}[age]
    add_material(draw, element, colors, (x, y), (width, width))
    if age == "adult" and element != "mare":
        add_material(draw, element, colors, (x+5, y), (.68, .66))
    if age != "child":
        cx, cy = data["crest"]
        size = .40 if element == "mare" else .53
        add_material(ImageDraw.Draw(crest), element, colors, (cx+1, cy+3), (size, size))
    pen = ImageDraw.Draw(front)
    # A base da estrutura se funde a uma escama na volta de trás, em cima da anatomia.
    local(pen, [(-3,-1),(1,-2),(4,-1),(3,1),(0,2),(-3,1)], colors[0], (x,y), (width,width))
    local(pen, [(-2,-.4),(1,-1),(3,-.5),(2,.7),(0,1.1),(-2,.6)], colors[1], (x,y), (width,width))
    return rear, crest, front


# Cada entrada gira o pescoço sobre a rodilha e a cabeça sobre a nuca. A rodilha desliza em X.
GESTURES = {
    "attack": ((0,0),(-3,2),(-7,4),(-10,6),(-8,5),(-4,2),
               (17,-10),(16,-9),(10,-6),(5,-4),(2,-1),(0,0)),
    "critical": ((0,0),(-5,3),(-10,6),(-15,9),(-14,8),(-8,5),
                 (19,-11),(17,-10),(11,-7),(6,-4),(2,-1),(0,0)),
    "power": ((0,0),(-4,-2),(-7,-2),(-9,-4),(-10,-6),(-6,-4),
              (18,-21),(16,-18),(10,-12),(5,-7),(2,-3),(0,0)),
    "hurt": ((0,0),(-13,6),(-10,8),(-4,3),(0,0)),
    "dodge": ((0,0),(-4,2),(-14,7),(-18,10),(-13,7),(-7,4),(-3,2),(0,0)),
    "defeat": ((0,0),(-5,4),(-15,11),(-27,19),(-38,26),(-47,32),(-49,34),(-49,34)),
    "victory": ((0,0),(-5,-5),(-8,-5),(-3,-8),(4,-21),(7,-25),(3,-15),(-2,-6),(2,-3),(0,0)),
}
LOOPS = {
    "idle": (2, -1, 0), "walk": (5, -2.5, 7), "run": (9, -4, 11),
    "guard": (1, -1, 0), "watch": (4, -2, 2), "happy": (6, -4, 3),
    "angry": (3, -2, 0), "sad": (2, -1, 0), "eat": (3, 5, 1),
}


def native(point):
    x, y = point
    return round(x*8), round(y*8-3)


def gesture(pose, index, count):
    if pose in GESTURES:
        neck, head = GESTURES[pose][index]
        if pose in STRIKES:
            slip = (0,-2,-4,-5,-5,-3,6,5,4,2,1,0)[index]
        else:
            slip = -3 if pose == "dodge" and neck < -3 else 0
        return neck, head, slip
    if pose == "sleep":
        breath = math.sin(index * math.tau / count)
        return -36+breath*2, 27-breath, 0
    sway = math.sin(index * math.tau / count)
    neck, head, slip = LOOPS.get(pose, (0, 0, 0))
    offset = {"guard": -9, "angry": 8, "sad": -10, "eat": 2}.get(pose, 0)
    return offset+neck*sway, head*sway, round(slip*sway)


def point(turn, base, rotated=False):
    x, y = map(round, turn.point(base))
    if rotated:
        return {"x": x, "y": y, "rotation": round(math.degrees(turn.angle), 4)}
    return [x, y]


def animate(parts, data, pose, index, count):
    neck_angle, head_angle, slip = gesture(pose, index, count)
    # O filhote tem uma amplitude menor. A cabeça contragira para manter a leitura dos olhos.
    hx, hy, sx, sy = data["head"]
    if sx > 1 and pose in STRIKES and index in (6, 7):
        slip -= 9
    coil = Turn(x=slip)
    nape = native((hx+3*sx, hy+6*sy))
    neck = coil.joint(native(data["hinge"]), neck_angle * sx)
    head = neck.joint(nape, head_angle * sx)
    transforms = (coil, neck, head)
    image = canvas()
    for layer, turn in zip(parts, transforms):
        image.alpha_composite(transform_image(layer, turn) if turn != Turn() else layer)
    image.paste((0, 0, 0, 0), (0, ORIGIN[1], SIZE, SIZE))
    anchors = {
        "spine": point(coil, native(data["spine"])),
        "coil": point(coil, ORIGIN),
        "head": point(head, nape, rotated=True),
        "crest": point(head, native(data["crest"]), rotated=True),
        "mouth": point(head, native(data["projectile"])),
        "neck": point(neck, native(data["hinge"])),
        "hat": point(head, native((hx+sx, hy-7*sy)), rotated=True),
        "eye": point(head, native((hx+5*sx, hy-4*sy)), rotated=True),
        "card": [102, native((0, hy-5))[1]],
    }
    anchors["projectile"] = anchors["mouth"]
    return image, {"anchors": anchors}


def clipped_piece(folder, layers, name, image, reference, depth, anchor, **when):
    box = image.getbbox()
    if not box:
        return
    image.crop(box).save(folder / f"{name}.png", optimize=True)
    x, y = reference
    layers.append(dict(id=name, src=f"{name}.png", z=depth, op="ADD", anchor=anchor,
                       x=box[0]-x, y=box[1]-y, when=when))


def appearance_layers(folder, age, data):
    layers = []
    for element, (_, colors) in ELEMENTS.items():
        behind, on_head, front = mutations(age, data, element, colors)
        for name, image, anchor, depth in (("dorso", behind, "spine", 10), ("crista", on_head, "crest", 20),
                                           ("escama", front, "spine", 45)):
            clipped_piece(folder, layers, f"{element}-{name}", image, native(data[anchor]), depth, anchor, element2=element)

    scale = {"child": .58, "young": .79, "adult": 1}[age]
    for key, look in petlook.LOOKS.items():
        if look["kind"] == "chapeu":
            img, (x, y) = hat_image(key, look["colors"], scale)
            img.save(folder / f"hat-{key}.png", optimize=True)
            layers.append(dict(id=f"hat-{key}", src=f"hat-{key}.png", x=x, y=y, z=58, op="ADD", anchor="hat", when={"hat":key}))
    if age == "adult":
        adult_progression(folder, data, layers)
    card = "../taku/card.png" if age == "adult" else "../../taku/card.png"
    layers.append(dict(id="card", src=card, x=-12, y=-15, z=66, op="ADD", anchor="card", when={"card": True}))
    return layers


def adult_progression(folder, data, layers):
    hx, hy, sx, sy = data["head"]
    eye_pos = (hx+5*sx, hy-4*sy)
    eye = canvas()
    pen = ImageDraw.Draw(eye)
    local(pen,[(-2,-1),(0,-2),(2,-1),(1,1),(-1,1)], INK, eye_pos)
    local(pen,[(-1,0),(0,-1),(1,0),(0,.7)], PINK, eye_pos)
    clipped_piece(folder,layers,"terceiro_olho",eye,native(eye_pos),52,"eye",rare="terceiro_olho")
    mantle = canvas()
    pen = ImageDraw.Draw(mantle)
    at = data["crest"]
    local(pen,[(-1,-4),(-5,-2),(-8,5),(-8,9),(-6,14),(-4,11),(-1,13),(2,10),(2,3)],INK,at)
    local(pen,[(-.5,-3),(-4,-1),(-6,5),(-6,10),(-4,8),(-1,11),(1,8),(1,3)],SHADE,at)
    local(pen,[(-2,-2),(-4,1),(-5,6),(-4,8),(-3,5),(-3,2)],LIT,at)
    clipped_piece(folder,layers,"manto",mantle,native(at),23,"crest",rare="manto")
    stripe = canvas()
    pen = ImageDraw.Draw(stripe)
    at = (hx+sx,hy-7*sy)
    local(pen,[(-8,2),(-6,0),(-3,-.5),(-3,.5),(-5,1),(-6,2)],GLOW,at)
    clipped_piece(folder,layers,"veterano",stripe,native(at),46,"hat",veteran=True)


def build(destination, age, data):
    folder = destination / age if age != "adult" else destination
    folder.mkdir(parents=True, exist_ok=True)
    layers = [dict(id="base", src="body.png", z=40, op="RECOLOR", region="skin", atlas=True)]
    layers.extend(appearance_layers(folder, age, data))
    plan = dict(version=1, species="silvao", stage=age, frameSize=SIZE, atlasColumns=4, frameCount=12,
                frameDurationMs=95, showEquipment=False, portraitPad=16, origin=ORIGIN, animations={}, layers=layers,
                skinColors=[[SEAM],[SHADE],[MID],[LIT],[GLOW]])
    variants = {
        "open": body_parts(age, data),
        "closed": body_parts(age, data, eyes_open=False),
        "jaw": body_parts(age, data, jaw=True),
    }
    for pose, (count, ms, loop) in CLIPS.items():
        images, anchors = [], []
        for i in range(count):
            expression = "open"
            if pose in ("sleep", "defeat") or (pose == "blink" and i in (1,2)) or (pose == "hurt" and i in (1,2)):
                expression = "closed"
            elif (pose in STRIKES and i in (6,7)) or (pose == "eat" and i in (2,3,6)):
                expression = "jaw"
            image, frame = animate(variants[expression], data, pose, i, count)
            images.append(image)
            anchors.append(frame)
        source = "body.png" if pose == "attack" else f"pose-{pose}.png"
        tiles(folder / source, images)
        seq = dict(frames=list(range(count)), frameDurationMs=ms, loop=loop)
        if pose in STRIKES:
            seq["releaseFrame"] = 6
        if pose == "attack":
            plan["frames"] = anchors
        else:
            seq.update(frameData=anchors, overrides={"base": {"src": source}})
        plan["animations"][pose] = seq
    (folder / "manifest.json").write_text(json.dumps(plan, ensure_ascii=False, separators=(",", ":"))+"\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="Pasta da espécie ao lado dos outros modelos")
    dest = parser.parse_args().destination
    for age, data in AGES.items():
        build(dest, age, data)


if __name__ == "__main__":
    main()
