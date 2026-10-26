"""Textos na tela do vídeo editado: quatro estilos prontos (destaque, mangá, placa e arco), cada um com uma cor só.

Uma fala do roteiro (narration.py) que aparece na tela leva {"estilo", "cor", "pos"}. O texto vira um sprite desenhado
uma vez; a animação de entrada e de saída é do estilo e só muda a escala, o giro, o deslocamento e a opacidade. O
contorno e a letra sobre a placa saem da cor, para ficarem sempre legíveis.

As medidas são frações do lado menor do quadro (1080 px no vídeo vertical), então o texto tem o mesmo tamanho em
qualquer resolução. Fontes: Poppins (a do overlay), Bangers (mangá) e Anton (arco), todas OFL (assets/fonts/OFL.txt).
"""

from __future__ import annotations

import colorsys
import hashlib
import io
import math
import random
import subprocess
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .overlay import FONTS, INK, blend_posed, clamp01, ease_out, ease_out_back, luminance, rgba

SS = 2  # supersampling: bordas suaves
STYLES = {"destaque": "Destaque", "manga": "Mangá", "placa": "Placa", "arco": "Arco"}
# o centro do texto, em fração da altura: "topo" fica logo abaixo do painel do topo e "baixo" acima da etiqueta da carta;
# "alto" passa por cima do painel do topo e serve ao resumo, que ocupa o meio do quadro (o desfecho não tapa o total)
POSITIONS = {"alto": 0.12, "topo": 0.25, "meio": 0.5, "baixo": 0.7}
DEFAULT_POS = {"destaque": "meio", "manga": "meio", "placa": "topo", "arco": "topo"}
PALETTE = ["#FFFFFF", "#FFD60A", "#FF9230", "#FF453A", "#FF375F", "#BF5AF2", "#0091FF", "#00DAC3", "#30D158"]
DEFAULT_COLOR = {"destaque": "#FFD60A", "manga": "#FFD60A", "placa": "#FFD60A", "arco": "#FFFFFF"}
MAX_CHARS = 60
FONT_FILES = {"poppins": "Poppins-ExtraBold.ttf", "bangers": "Bangers-Regular.ttf", "anton": "Anton-Regular.ttf"}
OUTLINE = (12, 14, 24, 255)


@lru_cache(maxsize=64)
def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / FONT_FILES[name]), size)


def clean(screen: dict | None) -> dict | None:
    """O estilo de uma fala na tela, com os valores conferidos (None = a fala não aparece na tela)."""
    if not screen:
        return None
    style = screen.get("estilo") if screen.get("estilo") in STYLES else "destaque"
    color = str(screen.get("cor") or DEFAULT_COLOR[style])
    color = "#" + color.lstrip("#").upper()
    if len(color) != 7 or any(c not in "0123456789ABCDEF" for c in color[1:]):
        color = DEFAULT_COLOR[style]
    pos = screen.get("pos") if screen.get("pos") in POSITIONS else DEFAULT_POS[style]
    return {"estilo": style, "cor": color, "pos": pos}


def duration(text: str) -> float:
    """Quanto tempo o texto fica na tela: o suficiente para ler duas vezes, entre 1,8 e 4,5 s."""
    return min(4.5, max(1.8, 1.3 + 0.07 * len(text)))


def _wrap(draw: ImageDraw.ImageDraw, text: str, f: ImageFont.FreeTypeFont, width: float) -> list[str]:
    lines: list[str] = []
    for word in text.split():
        if lines and draw.textlength(lines[-1] + " " + word, font=f) <= width:
            lines[-1] += " " + word
        else:
            lines.append(word)
    return lines or [""]


def _fit(text: str, face: str, size: float, width: float, max_lines: int = 3) -> tuple[ImageFont.FreeTypeFont, list[str]]:
    """A maior fonte (até `size`) em que o texto cabe em `width`, em no máximo `max_lines` linhas."""
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    while True:
        f = font(face, max(8, int(size)))
        lines = _wrap(probe, text, f, width)
        if size <= 8 or (len(lines) <= max_lines and all(probe.textlength(s, font=f) <= width for s in lines)):
            return f, lines
        size *= 0.92


def _text_block(lines: list[str], f: ImageFont.FreeTypeFont, fill, stroke: int, stroke_fill, leading: float = 1.0,
                inner: tuple[int, tuple] | None = None) -> Image.Image:
    """As linhas centradas numa imagem justa, com contorno (e, se pedido, um segundo contorno por dentro)."""
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    asc, desc = f.getmetrics()
    step = round((asc + desc) * leading)
    widths = [probe.textlength(s, font=f) for s in lines]
    pad = stroke + 4
    w, h = int(max(widths)) + 2 * pad, step * (len(lines) - 1) + asc + desc + 2 * pad
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, s in enumerate(lines):
        xy = (w / 2, pad + i * step)
        d.text(xy, s, font=f, fill=fill, anchor="ma", stroke_width=stroke, stroke_fill=stroke_fill)
        if inner:
            d.text(xy, s, font=f, fill=fill, anchor="ma", stroke_width=inner[0], stroke_fill=inner[1])
    return img.crop(img.getbbox() or (0, 0, 1, 1))


def _shadow(img: Image.Image, blur: float, offset: tuple[float, float] = (0, 0), alpha: float = 0.6,
            margin: int | None = None) -> Image.Image:
    """O sprite com uma sombra suave (cresce para caber a sombra)."""
    m = margin if margin is not None else int(blur * 3 + max(map(abs, offset)))
    out = Image.new("RGBA", (img.width + 2 * m, img.height + 2 * m), (0, 0, 0, 0))
    a = Image.new("L", out.size, 0)
    a.paste(img.getchannel("A"), (m + round(offset[0]), m + round(offset[1])))
    shade = Image.new("RGBA", out.size, (0, 0, 0, 255))
    shade.putalpha(a.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * alpha)))
    out.alpha_composite(shade)
    out.alpha_composite(img, (m, m))
    return out


def _shift_hue(rgb: tuple, degrees: float) -> tuple[int, int, int]:
    h, s, v = colorsys.rgb_to_hsv(*(c / 255 for c in rgb[:3]))
    r, g, b = colorsys.hsv_to_rgb((h + degrees / 360) % 1, max(s, 0.75), max(v, 0.85))
    return round(r * 255), round(g * 255), round(b * 255)


def _destaque(text: str, color: tuple, unit: float) -> Image.Image:
    """Letra grossa e inclinada na cor, com contorno escuro largo e sombra (o preço grande dos vídeos de abertura)."""
    f, lines = _fit(text.upper(), "poppins", 0.135 * unit * SS, 0.84 * unit * SS)
    block = _text_block(lines, f, color, round(f.size * 0.11), OUTLINE, leading=0.92)
    sheared = block.transform((block.width + int(block.height * 0.14), block.height), Image.AFFINE,
                              (1, 0.14, -block.height * 0.14, 0, 1, 0), Image.BICUBIC)  # itálico
    return _shadow(sheared, 6 * SS, (0, 5 * SS), 0.55)


def _manga(text: str, color: tuple, unit: float) -> Image.Image:
    """A explosão de mangá: estrela de pontas irregulares na cor, raios em volta e a letra branca com dois contornos."""
    f, lines = _fit(text.upper(), "bangers", 0.135 * unit * SS, 0.62 * unit * SS)
    bolt = _shift_hue(color, -45) if luminance(color) > 0.3 else (255, 214, 10)
    block = _text_block(lines, f, (255, 255, 255, 255), round(f.size * 0.13), OUTLINE,
                        inner=(round(f.size * 0.06), (*bolt, 255)))
    rng = random.Random(int(hashlib.sha1(text.encode()).hexdigest()[:8], 16))  # a mesma explosão para o mesmo texto
    rx, ry = block.width * 0.66 + 0.04 * unit * SS, block.height * 0.82 + 0.04 * unit * SS
    w, h = int(rx * 2.5), int(ry * 2.9)
    cx, cy = w / 2, h / 2
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    line = max(2, round(0.008 * unit * SS))
    for k in range(5):  # os raios saem de trás da explosão
        a = (k / 5 + rng.uniform(-0.05, 0.05)) * 2 * math.pi + 0.5
        r0, r1 = 0.75, rng.uniform(1.18, 1.32)
        pts = []
        for j, r in enumerate(np.linspace(r0, r1, 4)):
            side = (-1) ** j * 0.07
            pts.append((cx + math.cos(a + side) * rx * r, cy + math.sin(a + side) * ry * r))
        tip = (cx + math.cos(a) * rx * (r1 + 0.12), cy + math.sin(a) * ry * (r1 + 0.12))
        back = [(x + math.cos(a + math.pi / 2) * line * 9, y + math.sin(a + math.pi / 2) * line * 9) for x, y in reversed(pts)]
        d.polygon(pts + [tip] + back, fill=(*bolt, 255), outline=OUTLINE, width=line)
    n = 16
    star = []
    for i in range(n * 2):
        a = i / (n * 2) * 2 * math.pi
        r = (1.0 + rng.uniform(0, 0.16)) if i % 2 == 0 else rng.uniform(0.78, 0.86)
        star.append((cx + math.cos(a) * rx * r, cy + math.sin(a) * ry * r))
    d.polygon(star, fill=(*color[:3], 255), outline=OUTLINE, width=line * 2)
    img.alpha_composite(block, (round(cx - block.width / 2), round(cy - block.height / 2)))
    return _shadow(img.crop(img.getbbox()), 5 * SS, (0, 4 * SS), 0.45)


def _placa(text: str, color: tuple, unit: float) -> Image.Image:
    """A placa: faixa da cor com borda escura, a letra que contrasta com ela e a sombra dura deslocada."""
    f, lines = _fit(text.upper(), "poppins", 0.095 * unit * SS, 0.8 * unit * SS)
    ink = INK if luminance(color) > 0.19 else (255, 255, 255, 255)
    block = _text_block(lines, f, ink, 0, ink, leading=0.95)
    px, py = round(f.size * 0.42), round(f.size * 0.26)
    border, drop = max(2, round(0.006 * unit * SS)), round(0.016 * unit * SS)
    w, h = block.width + 2 * px, block.height + 2 * py
    img = Image.new("RGBA", (w + drop, h + drop), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle([drop, drop, w + drop - 1, h + drop - 1], fill=OUTLINE)
    d.rectangle([0, 0, w - 1, h - 1], fill=(*color[:3], 255), outline=OUTLINE, width=border)
    img.alpha_composite(block, (px, py))
    return _shadow(img, 4 * SS, (0, 3 * SS), 0.4)


def _arch(img: Image.Image, sag: float, bulge: float) -> Image.Image:
    """Curva o bloco num arco: o meio sobe e cresce um pouco, as pontas descem (o título dos vídeos de lista)."""
    w, h = img.size
    drop = sag * h
    out_h = int(h * (1 + bulge) + drop) + 2
    mesh, slices = [], 48

    def top(x: float) -> float:
        u = 2 * x / w - 1
        return drop * u * u

    def scale(x: float) -> float:
        u = 2 * x / w - 1
        return 1 + bulge * (1 - u * u)

    for i in range(slices):
        x0, x1 = w * i / slices, w * (i + 1) / slices
        quad = (x0, -top(x0) / scale(x0), x0, (out_h - top(x0)) / scale(x0),
                x1, (out_h - top(x1)) / scale(x1), x1, -top(x1) / scale(x1))
        mesh.append(((round(x0), 0, round(x1), out_h), quad))
    return img.transform((w, out_h), Image.MESH, mesh, Image.BICUBIC)


def _arco(text: str, color: tuple, unit: float) -> Image.Image:
    """Letra estreita e alta na cor, contorno escuro e sombra, curvada em arco."""
    f, lines = _fit(text, "anton", 0.12 * unit * SS, 0.82 * unit * SS)
    block = _text_block(lines, f, color, round(f.size * 0.07), OUTLINE, leading=1.0)
    return _shadow(_arch(block, 0.45 + 0.15 * (len(lines) == 1), 0.16), 6 * SS, (0, 5 * SS), 0.6)


DRAW = {"destaque": _destaque, "manga": _manga, "placa": _placa, "arco": _arco}


@lru_cache(maxsize=32)
def sprite(text: str, style: str, color: str, unit: int) -> Image.Image:
    """O texto desenhado no estilo, em pixels finais; `unit` é o lado menor do quadro."""
    rgb = rgba(color)
    img = DRAW[style](text, rgb, unit)
    return img.resize((max(1, img.width // SS), max(1, img.height // SS)), Image.LANCZOS)


def pose(style: str, age: float, dur: float) -> tuple[float, float, float, float, float]:
    """A animação do estilo `age` segundos depois de entrar: escala, giro (graus), opacidade e deslocamento (dx, dy, em
    fração do lado menor). Cada estilo entra do seu jeito e todos saem sumindo."""
    out = clamp01((dur - age) / 0.25)
    if style == "manga":  # chega grande e treme
        k = clamp01(age / 0.22)
        shake = max(0.0, 1 - age / 0.6)
        return (1.7 - 0.7 * ease_out(k) + 0.12 * (1 - out), 3 * math.sin(age * 41) * shake, min(1.0, age / 0.08) * out,
                0.012 * math.sin(age * 63) * shake, 0.008 * math.cos(age * 57) * shake)
    if style == "placa":  # entra deslizando da esquerda, girando até ficar torta
        k = ease_out_back(clamp01(age / 0.4))
        return 1.0, 4 + 10 * (1 - k), min(1.0, age / 0.1) * out, -1.1 * (1 - k) + 0.06 * (1 - out), 0.0
    if style == "arco":  # sobe crescendo
        k = ease_out(clamp01(age / 0.4))
        return 0.6 + 0.4 * k, 0.0, k * out, 0.0, 0.05 * (1 - k)
    k = clamp01(age / 0.35)  # destaque: pula
    return 0.3 + 0.7 * ease_out_back(k) + 0.08 * (1 - out), 0.0, min(1.0, age / 0.12) * out, 0.0, 0.0


def draw(frame: np.ndarray, text: str, screen: dict, age: float, dur: float) -> None:
    """Desenha o texto no quadro RGB, no instante `age` da animação."""
    H, W = frame.shape[:2]
    unit = min(W, H)
    img = sprite(text, screen["estilo"], screen["cor"], unit)
    scale, angle, opacity, dx, dy = pose(screen["estilo"], age, dur)
    blend_posed(frame, img, W / 2 + dx * unit, H * POSITIONS[screen["pos"]] + dy * unit, scale, angle, opacity)


def preview(video: Path, t: float, text: str, screen: dict, width: int = 540) -> bytes:
    """O quadro do vídeo no instante `t` com o texto já inteiro na tela, em JPEG (a prévia da página)."""
    from .video import ffmpeg_exe, probe

    info = probe(video)
    t = min(max(0.0, t), max(0.0, info.duration - 0.1))  # depois do fim, o último quadro (o vídeo editado o repete)
    png = subprocess.run([ffmpeg_exe(), "-v", "error", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1",
                          "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, check=True).stdout
    frame = np.asarray(Image.open(io.BytesIO(png)).convert("RGB")).copy()
    dur = duration(text)
    draw(frame, text, screen, min(1.0, dur / 2), dur)
    img = Image.fromarray(frame)
    img = img.resize((width, round(img.height * width / img.width)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=85)
    return buf.getvalue()
