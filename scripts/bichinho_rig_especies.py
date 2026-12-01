"""Movimentos de pedra e água para os atlas do Leiteiro e da Bibi."""
import json
import math
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw

from scripts.bichinho_rig import Turn, cut, raster, stencils_for, trim_joint

AGES = ("child", "young", "adult")
STRIKES = {"attack", "critical", "power"}
# Os dois acentos têm o pico de extensão no mesmo quadro de saída do projétil.
PULL = (0, .14, .50, .82, 1, .55, 0, 0, .06, .13, .06, 0)
HIT = (0, 0, 0, 0, 0, .32, 1, .76, .43, .17, .04, 0)
# Progressão de repouso até a pose de maior intensidade, seguida de retorno.
HIT_MASS = {"attack": 1, "critical": 1.13, "power": .86}


def leiteiro_motion(pose, i, n):
    phase = math.tau * i/n
    beat, counter = math.sin(phase), math.cos(phase)
    if pose in STRIKES:
        load, strike = PULL[i], HIT[i]*HIT_MASS[pose]
        return -10*load+11*strike, 0, {
            "body": -4*load+5*strike,
            "armL": 15*load-20*strike, "forearmL": -6*load-9*strike,
            "armR": 11*load-32*strike, "forearmR": 18*load-9*strike,
            "thighL": 8*load-8*strike, "shinL": -13*load+7*strike,
            "thighR": 9*load-4*strike, "shinR": -12*load+12*strike,
            "quartzL": -2*load+2*strike, "quartzR": 3*load-2*strike,
        }
    if pose in ("walk", "run"):
        step = 1.22 if pose == "run" else 1
        return 0, 0, {
            "body": 2*beat,
            "armL": 10*step*counter, "armR": -10*step*counter,
            "forearmL": -5*beat, "forearmR": 5*beat,
            "thighL": -10*step*counter, "thighR": 10*step*counter,
            "shinL": 21*step*max(0,beat), "shinR": 20*step*max(0,-beat),
            "quartzL": -1.4*beat, "quartzR": 1.4*beat,
        }
    stances = {
        "hurt": (-13, 0, {"body": -8, "armL": 10, "armR": 8, "forearmL": 10}),
        "dodge": (-16, 0, {"body": -10, "armR": 14, "thighL": 20, "shinL": -25}),
        "sleep": (0, 0, {"body": 4, "forearmL": -9, "forearmR": 10, "thighR": 9, "shinR": -16}),
        "defeat": (-13, 0, {"body": -15, "armL": -15, "armR": 10, "forearmL": -8, "forearmR": 6, "thighR": 15, "shinR": -27}),
        "eat": (0, 0, {"armL": -12, "forearmL": -25}),
        "guard": (-2, 0, {"body": -4, "armL": -11, "armR": -12, "forearmL": -17, "forearmR": -16}),
        "angry": (3, 0, {"body": 3, "armL": 6, "armR": -6}),
        "sad": (-3, 0, {"body": 3, "armL": -4, "armR": 4}),
        "watch": (0, 0, {"body": 3, "quartzR": -3}),
        "happy": (0, 3, {"body": -3, "armL": -29, "armR": -29, "forearmR": -17}),
        "victory": (0, 3, {"armL": -35, "armR": -40, "forearmL": -33, "forearmR": -16}),
    }
    return stance_motion(stances, pose, i, n, {"body": 1.2*beat, "armL": 1.6*beat, "armR": -1.4*beat})


def bibi_motion(pose, i, n):
    phase = math.tau*i/n
    beat, counter = math.sin(phase), math.cos(phase)
    if pose in STRIKES:
        gather, thrust = PULL[i], HIT[i]*HIT_MASS[pose]
        return -6*gather+14*thrust, 7*thrust, {
            "body": -5*gather-2*thrust, "crestFin": 7*gather-3*thrust,
            "finL": 16*gather-18*thrust, "finR": -10*gather+12*thrust,
            "tailA": 9*gather-4*thrust, "tailB": -15*gather+5*thrust+4*HIT[max(0,i-1)],
            "legFrontL": 14*gather-31*thrust, "legFrontR": 17*gather-26*thrust,
            "legHindL": -10*gather+19*thrust, "legHindR": -9*gather+14*thrust,
        }
    if pose in ("walk", "run"):
        step = 1.27 if pose == "run" else 1
        return 0, 5*abs(beat) if pose == "run" else 0, {
            "body": 2*beat, "crestFin": -2.5*beat,
            "finL": 8*beat, "finR": -7*beat,
            "tailA": 11*beat, "tailB": 15*math.sin(phase-.90),
            "legFrontL": -17*counter*step, "legFrontR": 17*counter*step,
            "legHindL": 18*counter*step, "legHindR": -18*counter*step,
            "footFrontL": -7*max(0,beat), "footFrontR": -7*max(0,-beat),
            "footHindL": 8*max(0,-beat), "footHindR": 8*max(0,beat),
        }
    stances = {
        "hurt": (-12, 0, {"body": -7, "crestFin": 12, "finL": 20, "tailA": 12, "tailB": 12}),
        "dodge": (-19, 8, {"body": -6, "legFrontL": 20, "legHindL": -16, "finL": 22, "tailA": 18}),
        "sleep": (-1, 0, {"crestFin": 9, "finL": 10, "finR": -10, "tailA": 6, "tailB": 22,
                         "legFrontL": -17, "legFrontR": 13, "legHindL": 11}),
        "defeat": (-10, 0, {"body": -12, "crestFin": 16, "finL": 26, "tailA": 13,
                           "tailB": -21, "legFrontL": -19, "legHindL": 22}),
        "eat": (0, 0, {"crestFin": 10, "finL": -6, "legFrontL": -9}),
        "guard": (-1, 0, {"finL": -25, "finR": 17, "crestFin": 5, "tailB": 18}),
        "angry": (1, 0, {"crestFin": 5, "finL": -17, "finR": 15, "tailA": 14}),
        "sad": (0, 0, {"crestFin": 12, "finL": 18, "finR": -16, "tailA": 7, "tailB": 13}),
        "watch": (0, 0, {"crestFin": -7, "finL": 6, "finR": -3, "tailB": -12}),
        "happy": (0, 15, {"body": -4, "crestFin": -6, "finL": -24, "finR": 14, "tailA": 14, "tailB": -18}),
        "victory": (3, 16, {"body": -4, "crestFin": -8, "finL": -27, "finR": 20, "tailA": 14,
                            "tailB": -29, "legFrontL": -22, "legHindL": 18}),
    }
    return stance_motion(stances, pose, i, n, {
        "crestFin": 1.5*beat, "finL": 4.5*beat, "finR": -3*beat, "tailA": 3*beat,
        "tailB": 5*math.sin(phase-.80) if i else 0,
    })


def stance_motion(stances, pose, i, n, idle):
    if pose not in stances:
        return 0, 0, idle
    x, lift, angles = stances[pose]
    u = i/(n-1)
    if pose == "defeat":
        weight = u*u*(3-2*u)
    elif pose in ("sleep", "guard", "sad", "angry"):
        weight = .78 + .12*math.sin(math.tau*i/n)
    elif pose in ("happy", "victory"):
        weight = math.sin(math.pi*u)**2
    else:
        weight = math.sin(math.pi*u)
    return x*weight, lift*weight, {k:v*weight for k,v in angles.items()}


MOTIONS = {"leiteiro": leiteiro_motion, "bibi": bibi_motion}
COLORS = {
    "leiteiro": ("#6b332b","#874537","#ad6045"),
    "bibi": ("#125268","#21859a","#47bdbc"),
}


class SpeciesRig:
    def __init__(self, source, age, species):
        layout = json.loads(Path(__file__).with_name(f"bichinho_{species}_juntas.json").read_text())[age]
        self.stencils, removed = stencils_for(source, layout["masks"])
        self.core = ImageChops.invert(removed)
        self.joints = layout["joints"]
        self.links = layout["links"]
        self.order = layout["order"]
        self.feet = {name for name in self.order if name.startswith("foot")}
        self.owners = {pivot: parent for parent, pivot in self.links.values()} | layout["owners"]
        self.rotation_anchors = set(layout.get("rotating", self.owners))
        self.caps = layout["caps"]
        self.support = layout.get("support", ())
        self.motion = MOTIONS[species]
        self.species = species
        self.age = age
        self.factor = (.66, .84, 1)[AGES.index(age)]
        self.clean_minimum = 20 if species == "leiteiro" and age == "child" else 36
        self.source = source
        for distal, radius in layout.get("trim", {}).items():
            proximal, pivot = self.links[distal]
            trim_joint(self.stencils, proximal, distal, self.joints[pivot], radius)
        self.parts = {name: cut(source, stencil) for name, stencil in self.stencils.items()}
        self.hidden = self.draw_caps(source, COLORS[species])
        self.parts["body"] = self.body(source)

    def draw_caps(self, source, colors):
        cover = Image.new("RGBA", source.size)
        pen = ImageDraw.Draw(cover)
        for joint, rx, ry in self.caps:
            x,y = self.joints[joint]
            pen.ellipse((x-rx,y-ry,x+rx,y+ry), fill=colors[0])
            pen.ellipse((x-rx+3,y-ry+2,x+rx-2,y+ry-2), fill=colors[1])
            pen.line((x-rx//2,y-ry//2,x+rx//3,y-ry//2-2), fill=colors[2], width=3)
        cover.putalpha(ImageChops.multiply(cover.getchannel("A"), source.getchannel("A")))
        return cover

    def body(self, source):
        body = self.hidden.copy()
        body.alpha_composite(cut(source,self.core))
        return body

    def draw(self, source, points, pose, index, count):
        x, air, angles = self.motion(pose,index,count)
        if self.age == "child":
            for side in ("L", "R"):
                if self.species == "leiteiro":
                    hand, foot = "forearm"+side, "foot"+side
                    angles[hand] = .56*angles.get("arm"+side,0) + .54*angles.get(hand,0)
                    angles[foot] = .9*angles.get("thigh"+side,0) + .34*angles.get("shin"+side,0)
                else:
                    foot = "footFront"+side
                    angles[foot] = angles.get(foot,0) + .87*angles.get("legFront"+side,0)
        graph = {"body": Turn(x=x*self.factor).joint(self.joints["root"], angles.get("body",0))}
        self.turn_children(graph, angles, air)
        parts = self.parts if source is self.source else self.parts | {"body": self.body(source)}
        image,dx,dy = raster(parts, graph, self.order, round(air*self.factor),
                             minimum=self.clean_minimum, feet=self.feet)
        anchors = {}
        all_points = points | self.joints
        for name, xy in all_points.items():
            turn = graph[self.owners.get(name,"body")]
            x,y = turn.point(xy)
            x,y = round(x+dx), round(y+dy)
            anchors[name] = ({"x":x, "y":y, "rotation":round(math.degrees(turn.angle),2)}
                             if name in self.rotation_anchors else [x,y])
        return image, {"anchors":anchors}

    def turn_children(self, graph, angles, lift):
        for name,(parent,pivot) in self.links.items():
            previous = graph[parent]
            angle = angles.get(name,0)
            if name in self.support and lift < 4:
                angle -= math.degrees(previous.angle)
            graph[name] = previous.joint(self.joints[pivot], angle)
