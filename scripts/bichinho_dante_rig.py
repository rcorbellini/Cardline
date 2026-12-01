"""Articula o Dante com peças de pixel art e encaixes em coordenadas do quadro."""
from dataclasses import dataclass
import json
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageChops, ImageDraw

JIG = Path(__file__).with_name("bichinho_dante_juntas.json")
SIZE = 384
FLOOR = 365
Z = ("armR", "forearmR", "thighR", "shinR", "footR", "tail", "body",
     "thighL", "shinL", "footL", "head", "armL", "forearmL")
LINKS = {
    "armL": ("body", "shoulderL"), "forearmL": ("armL", "elbowL"),
    "armR": ("body", "shoulderR"), "forearmR": ("armR", "elbowR"),
    "thighL": ("body", "hipL"), "shinL": ("thighL", "kneeL"),
    "thighR": ("body", "hipR"), "shinR": ("thighR", "kneeR"),
    "head": ("body", "neck"), "tail": ("body", "tailRoot"),
}

# Ordem dos canais. Ângulos em graus, relativos ao membro anterior na cadeia.
CHANNELS = ("x", "bob", "air", "body", "head", "tail", "armL", "forearmL", "armR", "forearmR",
            "thighL", "shinL", "thighR", "shinR")
REST = (0,) * len(CHANNELS)
# Quatro tempos para antecipar, extensão do punho e recuperação. As três ações têm cadência própria.
ATTACK = (
    (0.00, REST),
    (.27, (-10, 7, 0, -9, 4, 15, -6, -24, 30, -27, 15, -25, -10, 21)),
    (.41, (-7, 10, 0, -5, 1, 10, -7, -16, 23, -18, 20, -35, -9, 19)),
    (.55, (23, 0, 13, 10, -11, -13, 20, -17, -65, 31, -20, 15, -24, 22)),
    (.69, (11, 0, 5, 5, -3, -10, 13, -8, -32, 14, -12, 18, -12, 12)),
    (.82, (3, 6, 0, 2, -2, 3, 2, -6, -2, 6, 12, -20, -3, 12)),
    (1.00, REST),
)
# Os apoios alternam sem mexer no comprimento da perna. O tornozelo gira junto com a canela.
STRIDE = (
    (0.00, (0, 0, 0, 0, 0, 1, -13, 0, 21, -8, -13, 5, 13, -12)),
    (.25, (0, 0, 0, 1, -1, 6, 2, -5, 2, 4, 0, 3, 4, -32)),
    (.50, (0, 0, 0, 0, 1, 0, 19, -13, -16, 3, 12, -12, -17, 3)),
    (.75, (0, 0, 0, -1, 0, -6, 3, -1, 2, 2, 7, -29, 0, 6)),
    (1.00, (0, 0, 0, 0, 0, 1, -13, 0, 21, -8, -13, 5, 13, -12)),
)
STANCES = {
    "guard": (-4, 10, 0, -6, 3, 5, 17, -30, -22, -12, 12, -20, 6, -10),
    "hurt": (-16, 2, 0, -10, -12, 8, -22, 16, 19, -3, 15, -20, -10, 8),
    "dodge": (-23, 5, 0, -8, 3, 12, -16, -7, 20, -8, 28, -30, -25, 24),
    "eat": (0, 1, 0, 3, 11, -3, 2, -45, -6, 5, 0, 0, 0, 0),
    "sleep": (-7, 11, 0, -13, 14, 5, 5, -14, 14, -18, 29, -44, 15, -31),
    "defeat": (-16, 12, 0, -30, 13, 10, -8, 9, 16, -13, 35, -53, 28, -51),
    "happy": (0, 0, 13, -1, -7, -13, 23, -22, -33, 15, 17, -29, -22, 30),
    "victory": (1, 0, 16, 0, -11, -14, 19, -24, -46, -7, 14, -26, -20, 31),
    "watch": (0, 0, 0, 1, -9, -4, 2, 4, 0, 0, 0, 0, 0, 0),
    "sad": (0, 3, 0, -4, 15, 3, -3, 6, 11, 4, 6, -8, 2, -3),
    "angry": (1, 4, 0, 7, -5, -8, 12, -20, -8, -20, 10, -18, -10, 11),
}


def blend(keys, u):
    for (start, before), (end, after) in zip(keys, keys[1:]):
        if u <= end:
            w = (u-start)/(end-start)
            w = w*w*(3-2*w)
            return tuple(a+(b-a)*w for a,b in zip(before,after))
    return keys[-1][1]


def motion(pose, index, count):
    u = index / (count - 1)
    beat = math.sin(math.tau * index / count)
    if pose in ("attack", "critical", "power"):
        values = dict(zip(CHANNELS, blend(ATTACK, u)))
        if pose == "critical":
            values["armR"] *= 1.11
            values["x"] *= 1.14
        if pose == "power":
            values["air"] *= .55
            values["forearmR"] -= 19 * math.sin(math.pi * u) ** 2
            values["head"] *= .60
        return values
    if pose in ("walk", "run"):
        values = dict(zip(CHANNELS, blend(STRIDE, index / count)))
        if pose == "run":
            values = {k: v*1.2 for k,v in values.items()}
            values["air"] = 4*abs(beat)
        return values
    if pose in STANCES:
        if pose == "defeat":
            weight = u*u*(3-2*u)
        elif pose in ("sleep", "guard", "sad", "angry"):
            weight = .74 + .12*beat
        elif pose in ("victory", "happy"):
            weight = math.sin(math.pi * u) ** 2
        else:
            weight = math.sin(math.pi * u)
        return dict(zip(CHANNELS, (v*weight for v in STANCES[pose])))
    return dict.fromkeys(CHANNELS, 0) | {"head": 1.7*beat, "tail": 3.3*beat, "armL": 1.8*beat}


@dataclass(frozen=True)
class Turn:
    """Matriz rígida acumula a rotação dos pais e conserva o comprimento de cada peça."""
    angle: float = 0
    x: float = 0
    y: float = 0

    def point(self, pt):
        x, y = pt
        c, s = math.cos(self.angle), math.sin(self.angle)
        return self.x+x*c-y*s, self.y+x*s+y*c

    def joint(self, pivot, degrees):
        angle = self.angle + math.radians(degrees)
        ox, oy = self.point(pivot)
        dx, dy = Turn(angle).point(pivot)
        return Turn(angle, ox-dx, oy-dy)



def cut(source, stencil):
    part = source.copy()
    part.putalpha(ImageChops.multiply(source.getchannel("A"), stencil))
    return part


# As formas que o desenho parado esconde ao redor da cintura e sob o ombro.
TORSOS = {
    "adult": ([(221,154),(246,153),(265,172),(263,216),(252,250),(240,267),
               (210,267),(195,249),(194,222),(203,192)],
              [(237,159),(252,161),(262,177),(260,209),(248,243),(238,260),(217,261),
               (229,242),(229,219),(235,204)]),
    "young": ([(211,194),(235,190),(253,204),(255,226),(245,258),(226,284),
               (204,286),(195,273),(193,243),(199,218)],
              [(231,196),(244,200),(252,216),(248,243),(236,268),(223,278),
               (209,281),(220,263),(221,238),(224,222)]),
    "child": ([(194,247),(216,248),(232,262),(233,291),(220,315),
               (199,321),(184,311),(179,278)],
              [(209,251),(223,256),(229,269),(228,290),(218,308),
               (206,314),(196,315),(205,298),(208,271)]),
}


def tidy(image):
    """Retira filetes de recorte soltos após uma rotação de poucos graus."""
    pixels = np.array(image)
    visible = (pixels[:,:,3] != 0).astype("uint8")
    _, labels, stats, _ = cv2.connectedComponentsWithStats(visible, connectivity=8)
    main = int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))+1
    pixels[labels != main] = 0
    return Image.fromarray(pixels)




class DanteRig:
    def __init__(self, source, age):
        layout = json.loads(JIG.read_text())[age]
        self.joints = layout["joints"]
        self.stencils = {}
        removed = Image.new("L", source.size)
        for name, points in layout["masks"].items():
            stencil = Image.new("L", source.size)
            ImageDraw.Draw(stencil).polygon(points, fill=255)
            self.stencils[name] = stencil
            removed = ImageChops.lighter(removed, stencil)
        # Cada sola pertence ao pé. A canela conserva apenas a área de contato no tornozelo.
        for side in ("L", "R"):
            x, y = self.joints["ankle"+side]
            radius = {"child": 8, "young": 10, "adult": 13}[age]
            contact = Image.new("L", source.size)
            ImageDraw.Draw(contact).ellipse((x-radius,y-radius,x+radius,y+radius), fill=255)
            distal = ImageChops.subtract(self.stencils["foot"+side], contact)
            self.stencils["shin"+side] = ImageChops.subtract(self.stencils["shin"+side], distal)
        self.parts = {name: cut(source, stencil) for name, stencil in self.stencils.items()}
        body = cut(source, ImageChops.invert(removed))
        # Desenha o volume que fica sob o ombro, a cintura e a base do pescoço quando a junta abre.
        hidden = Image.new("RGBA", source.size)
        pen = ImageDraw.Draw(hidden)
        trunk, belly = TORSOS[age]
        pen.polygon(trunk, fill="#8f302d")
        pen.polygon(belly, fill="#d8532a")
        pen.line(belly[1:6], fill="#ea762f", width=3)
        fill = {
            "adult": (26, 19, 22), "young": (21, 15, 15), "child": (15, 11, 10),
        }[age]
        for joint, rad in zip(("neck", "hipL", "shoulderL"), fill):
            x, y = self.joints[joint]
            pen.ellipse((x-rad,y-rad,x+rad,y+rad), fill="#6c2428")
            pen.ellipse((x-rad+4,y-rad+3,x+rad-3,y+rad-5), fill="#9d352d")
        hidden.putalpha(ImageChops.multiply(hidden.getchannel("A"), source.getchannel("A")))
        hidden.alpha_composite(body)
        self.parts["body"] = hidden
        self.factor = {"adult":1, "young":.83, "child":.64}[age]

    def draw(self, source, points, pose, index, count):
        values = motion(pose, index, count)
        for side in ("L", "R"):
            values["thigh"+side] += .4*values["bob"]
            values["shin"+side] -= .7*values["bob"]
        graph = {"body": Turn(x=values["x"]*self.factor).joint(self.joints["pelvis"], values["body"])}
        for name, (parent, pivot) in LINKS.items():
            graph[name] = graph[parent].joint(self.joints[pivot], values[name])
        for side in ("L", "R"):
            shin = graph["shin"+side]
            roll = max(-13, min(13, math.degrees(shin.angle))) if values["air"] > 4 else 0
            graph["foot"+side] = shin.joint(self.joints["ankle"+side], roll-math.degrees(shin.angle))
        parts = self.parts
        if pose in ("blink", "sleep"):
            parts = parts | {"head": cut(source, self.stencils["head"])}

        # Os quadros intermediários podem ultrapassar a área nativa antes de alinhar a origem.
        margin = 64
        frame = Image.new("RGBA", (SIZE+2*margin,SIZE+2*margin))
        for name in Z:
            t = graph[name]
            if parts[name].getbbox():
                # Transforma numa área maior e recorta após fixar os pés no plano.
                ink = Image.new("RGBA", frame.size)
                ink.paste(parts[name], (margin, margin))
                dx, dy = Turn(t.angle).point((margin, margin))
                transform = Turn(t.angle, t.x+margin-dx, t.y+margin-dy)
                frame.alpha_composite(transform_image(ink, transform))
        frame = tidy(frame)
        x0,y0,x1,y1 = frame.getbbox()
        dx = max(margin+2-x0, 0) - max(x1-(margin+SIZE-2), 0)
        lift = round(values["air"]*self.factor)
        dy = max(margin+FLOOR-lift-y1, margin+2-y0)
        image = frame.crop((margin-dx,margin-dy,margin-dx+SIZE,margin-dy+SIZE))

        owners = {"head":"head","crest":"head","eyes":"head","hat":"head",
                  "tail":"tail","handLeft":"forearmL","handRight":"forearmR",
                  "footLeft":"footL","footRight":"footR","projectile":"forearmR"}
        anchors = {}
        for key, point in points.items():
            t = graph[owners.get(key,"body")]
            x,y = t.point(point)
            x, y = round(x+dx), round(y+dy)
            if key in ("crest","head","hat","tail","tailRoot","back","plate1","plate2","plate3"):
                anchors[key] = {"x": x, "y": y, "rotation": round(math.degrees(t.angle), 2)}
            else:
                anchors[key] = [x, y]
        for key, (t, joint) in {
            "shoulderLeft": ("body","shoulderL"), "shoulderRight": ("body","shoulderR"),
            "elbowLeft": ("armL","elbowL"), "elbowRight": ("armR","elbowR"),
            "kneeLeft": ("thighL","kneeL"), "kneeRight": ("thighR","kneeR"),
            "hipLeft": ("body","hipL"), "hipRight": ("body","hipR"),
            "wristLeft": ("forearmL","wristL"), "wristRight": ("forearmR","wristR"),
            "ankleLeft": ("footL","ankleL"), "ankleRight": ("footR","ankleR"),
        }.items():
            x,y = graph[t].point(self.joints[joint])
            anchors[key] = [round(x+dx), round(y+dy)]
        return image, {"anchors": anchors}


def transform_image(image, turn):
    c, s = math.cos(turn.angle), math.sin(turn.angle)
    return image.transform(image.size, Image.Transform.AFFINE,
                           (c,s,-turn.x*c-turn.y*s,-s,c,turn.x*s-turn.y*c),
                           resample=Image.Resampling.NEAREST)
