"""Primitivas de autoria dos atlas articulados no quadro de 384 px."""
from dataclasses import dataclass
import math

import cv2
import numpy as np
from PIL import Image, ImageChops, ImageDraw

SIZE = 384
FLOOR = 365
MARGIN = 64


@dataclass(frozen=True)
class Turn:
    """Acumula as rotações das juntas sem alterar o comprimento das peças."""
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


def stencils_for(source, masks):
    stencils = {}
    removed = Image.new("L", source.size)
    for name, points in masks.items():
        stencil = Image.new("L", source.size)
        ImageDraw.Draw(stencil).polygon(points, fill=255)
        stencils[name] = stencil
        removed = ImageChops.lighter(removed, stencil)
    return stencils, removed


def trim_joint(stencils, proximal, distal, pivot, radius):
    """A peça longa só conserva a região de contato da mão ou do pé."""
    x, y = pivot
    overlap = Image.new("L", stencils[proximal].size)
    ImageDraw.Draw(overlap).ellipse((x-radius, y-radius, x+radius, y+radius), fill=255)
    covered = ImageChops.subtract(stencils[distal], overlap)
    stencils[proximal] = ImageChops.subtract(stencils[proximal], covered)


def transform_image(image, turn):
    c, s = math.cos(turn.angle), math.sin(turn.angle)
    return image.transform(image.size, Image.Transform.AFFINE,
                           (c,s,-turn.x*c-turn.y*s,-s,c,turn.x*s-turn.y*c),
                           resample=Image.Resampling.NEAREST)


def clean_edges(image, minimum):
    """Limpa filetes de recorte. Algumas espécies têm apêndices naturalmente separados."""
    pixels = np.array(image)
    visible = (pixels[:,:,3] != 0).astype("uint8")
    _, labels, stats, _ = cv2.connectedComponentsWithStats(visible, connectivity=8)
    if minimum is None:
        main = int(np.argmax(stats[1:, cv2.CC_STAT_AREA])) + 1
        pixels[labels != main] = 0
    else:
        small = stats[:,cv2.CC_STAT_AREA] < minimum
        small[0] = False
        pixels[small[labels]] = 0
    return Image.fromarray(pixels)


def raster(parts, graph, order, lift, *, minimum=None, feet=()):
    """Gira cada peça em uma margem temporária e devolve os inteiros do alinhamento final."""
    frame = Image.new("RGBA", (SIZE+2*MARGIN,SIZE+2*MARGIN))
    support = Image.new("L", frame.size) if feet else None
    for name in order:
        part = parts[name]
        if not part.getbbox():
            continue
        turn = graph[name]
        ink = Image.new("RGBA", frame.size)
        ink.paste(part, (MARGIN, MARGIN))
        dx, dy = Turn(turn.angle).point((MARGIN, MARGIN))
        t = Turn(turn.angle, turn.x+MARGIN-dx, turn.y+MARGIN-dy)
        painted = transform_image(ink, t)
        frame.alpha_composite(painted)
        if support is not None and name in feet:
            support = ImageChops.lighter(support, painted.getchannel("A"))
    frame = clean_edges(frame, minimum)
    x0,y0,x1,y1 = frame.getbbox()
    dx = max(MARGIN+2-x0, 0) - max(x1-(MARGIN+SIZE-2), 0)
    contact = ImageChops.multiply(support, frame.getchannel("A")).getbbox() if support is not None else None
    bottom = contact[3] if contact else y1
    dy = max(MARGIN+FLOOR-lift-bottom, MARGIN+2-y0)
    image = frame.crop((MARGIN-dx,MARGIN-dy,MARGIN-dx+SIZE,MARGIN-dy+SIZE))
    return image, dx, dy
