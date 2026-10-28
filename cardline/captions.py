"""Textos na tela do vídeo editado: quatro estilos prontos (destaque, mangá, placa e arco), cada um com uma cor só.

Uma fala do roteiro (narration.py) que aparece na tela leva {"estilo", "cor", "pos"} (e "x", "y" quando a pessoa arrastou
o texto na prévia; "tamanho" e "giro" quando ela mudou o tamanho ou girou com os dedos). O texto vira um sprite desenhado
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
# "fora da carta" (o padrão): a faixa do quadro que a carta, a etiqueta dela e o painel do topo deixam livre naquele
# trecho (`Layout`); sem carta na tela, ou sem saber onde ela está, fica onde o estilo ficaria (FALLBACK_POS)
AUTO = "auto"
# "livre": onde a pessoa soltou o texto ao arrastar na prévia, com o centro em `x` e `y` (frações da largura e da altura)
FREE = "livre"
PLACES = (AUTO, *POSITIONS, FREE)
DEFAULT_POS = {"destaque": AUTO, "manga": AUTO, "placa": AUTO, "arco": AUTO}
FALLBACK_POS = {"destaque": "meio", "manga": "meio", "placa": "topo", "arco": "topo"}
PALETTE = ["#FFFFFF", "#FFD60A", "#FF9230", "#FF453A", "#FF375F", "#BF5AF2", "#0091FF", "#00DAC3", "#30D158"]
DEFAULT_COLOR = {"destaque": "#FFD60A", "manga": "#FFD60A", "placa": "#FFD60A", "arco": "#FFFFFF"}
MAX_CHARS = 60
SIZES = (40, 150)  # o tamanho do texto, em % do tamanho do estilo (100 = o do estilo, que não fica guardado)
TURN = 180  # o giro do texto, em graus no sentido do relógio (como a página mostra), de -180 a 180 (0 não fica guardado)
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
    pos = screen.get("pos") if screen.get("pos") in PLACES else DEFAULT_POS[style]
    xy = spot(screen) if pos == FREE else None
    if pos == FREE and not xy:  # arrastado sem o lugar: volta ao do estilo
        pos = DEFAULT_POS[style]
    out = {"estilo": style, "cor": color, "pos": pos, **(dict(zip(("x", "y"), xy)) if xy else {})}
    if (size := size_of(screen)) != 100:
        out["tamanho"] = size
    if turn := turn_of(screen):
        out["giro"] = turn
    return out


def size_of(screen: dict) -> int:
    """O tamanho do texto em %, de 5 em 5, entre `SIZES` (sem valor ou inválido: 100)."""
    try:
        size = int(round(float(screen.get("tamanho") or 100) / 5) * 5)
    except (TypeError, ValueError):
        return 100
    return max(SIZES[0], min(SIZES[1], size))


def turn_of(screen: dict) -> int:
    """O giro do texto em graus inteiros, entre -180 e 180 (sem valor ou inválido: 0)."""
    try:
        turn = float(screen.get("giro") or 0)
    except (TypeError, ValueError):
        return 0
    if not math.isfinite(turn):
        return 0
    turn = round(turn) % 360
    return turn - 360 if turn > TURN else turn


def spot(screen: dict) -> tuple[float, float] | None:
    """O centro do texto arrastado (`x`, `y` entre 0 e 1, com três casas), ou None se faltar ou não for número."""
    try:
        x, y = float(screen.get("x")), float(screen.get("y"))
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(x) and math.isfinite(y)):
        return None
    return round(min(1.0, max(0.0, x)), 3), round(min(1.0, max(0.0, y)), 3)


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


class Layout:
    """O que já ocupa o quadro do vídeo com overlay em cada trecho, para o texto "fora da carta" achar onde ficar: a
    carta (o contorno visto pelo scan a cada quadro analisado, no track.json), a etiqueta dela (no lugar que o overlay
    escolhe: abaixo da carta, ou acima se não couber) e o painel do topo, da capa até o resumo.

    `cards` são as cartas do scan.json com os instantes do vídeo com overlay (a capa já somada); `track`, as entradas do
    track.json com os instantes do vídeo original (somam `intro` aqui)."""

    HUD = 246  # o fim do painel do topo, em px de um vídeo 1080 (overlay.Overlay.hud_bottom)
    TAG = 190  # a altura da etiqueta mais alta (com a versão) e o espaço entre ela e a carta
    TAG_GAP = 8
    MIN_INLIERS = 20  # menos pontos que isso costuma ser outra carta da mão, ou nenhuma
    MARGIN = 0.02
    WEIGHTS = {"hud": 3.0, "tag": 2.0, "card": 1.0}  # tapar o total ou o preço é pior que tapar a borda da carta

    def __init__(self, cards: list[dict], track: list[dict], intro: float, summary: float, size: tuple[int, int],
                 spots: dict | None = None):
        self.cards = [c for c in cards if c.get("t") is not None]
        self.track = [{**e, "t": e["t"] + intro} for e in track]
        self.intro, self.summary = intro, summary
        self.W, self.H = size
        self.u = min(size) / 1080
        spots = spots or {}  # o lugar do painel e o tamanho da etiqueta mexidos no Estúdio (overlay.parse_layout)
        hud = (38 + (self.HUD - 38) * spots.get("hud", {}).get("s", 1.0)) * self.u / self.H  # a altura do painel, como no overlay
        self.hud = (1 - hud, 1.0) if spots.get("hud", {}).get("pos") == "baixo" else (0.0, hud)
        self.tag = self.TAG * spots.get("tag", {}).get("s", 1.0)

    def _card_span(self, c: dict, t0: float, t1: float) -> tuple[float, float] | None:
        """De onde a onde a carta vai na altura, no trecho: o lugar típico (sem os 20% mais distantes de cada lado), não
        o de quando ela ainda está entrando ou chegando perto da câmera."""
        spans = [(min(p[1] for p in m["quad"]), max(p[1] for p in m["quad"])) for e in self.track if t0 <= e["t"] <= t1
                 for m in e["matches"] if m["card"] == c["card_id"] and m.get("inliers", 0) >= self.MIN_INLIERS]
        if not spans and c.get("quad"):
            spans = [(min(p[1] for p in c["quad"]), max(p[1] for p in c["quad"]))]
        if not spans:
            return None
        top, bottom = np.quantile([a for a, _ in spans], 0.2), np.quantile([b for _, b in spans], 0.8)
        return max(0.0, float(top)), min(1.0, float(bottom))

    def _tag_span(self, c: dict) -> tuple[float, float]:
        """Onde a etiqueta da carta fica, do mesmo jeito que `Overlay._anchor`."""
        h, gap, pad = self.tag * self.u / self.H, self.TAG_GAP * self.u / self.H, 20 * self.u / self.H
        low = self.hud[0] > 0  # o painel embaixo: a etiqueta não desce até ele
        roof = self.hud[0] - pad if low else 1.0
        floor, bottom = min(1 - 40 * self.u / self.H, roof), min(1 - 60 * self.u / self.H, roof)
        if c.get("quad"):
            ys = [p[1] for p in c["quad"]]
            if max(ys) + gap + h <= floor:
                return max(ys) + gap, max(ys) + gap + h
            if min(ys) - gap - h >= (0.0 if low else self.hud[1]) + pad:
                return min(ys) - gap - h, min(ys) - gap
        return bottom - h, bottom

    def obstacles(self, t0: float, t1: float) -> list[tuple[float, float, float]]:
        """As faixas ocupadas (topo, base, peso), em fração da altura, entre `t0` e `t1`."""
        out = []
        if t1 > self.intro and t0 < self.summary:
            out.append((*self.hud, self.WEIGHTS["hud"]))
        for k, c in enumerate(self.cards):
            end = self.cards[k + 1]["t"] if k + 1 < len(self.cards) else self.summary
            if c["t"] >= t1 or end <= t0 or c["t"] >= self.summary:
                continue
            if span := self._card_span(c, max(t0, c["t"]), min(t1, end)):
                out.append((*span, self.WEIGHTS["card"]))
            out.append((*self._tag_span(c), self.WEIGHTS["tag"]))
        return out

    def place(self, t0: float, dur: float, height: float, fallback: float,
              scales: tuple[float, ...] = (1.0, 0.85, 0.7, 0.6)) -> tuple[float, float]:
        """O centro (fração da altura) e a escala do texto de altura `height` que aparece de `t0` a `t0 + dur`: a faixa
        que menos tapa o que está na tela, encolhendo até 60% se ajudar (`scales`). Sem nada na tela, fica em
        `fallback`."""
        blocks = self.obstacles(t0, t0 + dur)
        if t0 >= self.summary or all(w == self.WEIGHTS["hud"] for *_, w in blocks):
            return fallback, 1.0
        best = None
        for scale in scales:
            h = min(height * scale, 1 - 2 * self.MARGIN)
            for y in np.arange(self.MARGIN + h / 2, 1 - self.MARGIN - h / 2 + 1e-9, 0.005):
                lo, hi = y - h / 2, y + h / 2
                cost = sum(w * max(0.0, min(hi, b) - max(lo, a)) for a, b, w in blocks) / h
                cost += 0.5 * (1 - scale) + 0.05 * abs(y - fallback)  # encolher custa menos que tapar; no empate, perto do lugar do estilo
                if best is None or cost < best[0]:
                    best = (cost, float(y), scale)
        return best[1], best[2]


def resolve(screen: dict, text: str, t0: float, dur: float, layout: Layout | None, size: tuple[int, int]) -> dict:
    """O estilo com o lugar já decidido: "fora da carta" vira um centro (`y`) e uma escala (`escala`) para o trecho."""
    if screen["pos"] == FREE:  # onde a pessoa soltou, no tamanho escolhido
        return {**screen, "escala": 1.0}
    fixed = POSITIONS[screen["pos"] if screen["pos"] in POSITIONS else FALLBACK_POS[screen["estilo"]]]
    if screen["pos"] != AUTO or layout is None:
        return {**screen, "y": fixed, "escala": 1.0}
    W, H = size
    img = sprite(text, screen["estilo"], screen["cor"], round(min(W, H) * size_of(screen) / 100))
    height = img.height * min(1.0, 0.98 * W / img.width) / H  # como em `draw`: o que não cabe na largura encolhe
    y, scale = layout.place(t0, dur, height, fixed, (1.0,) if "tamanho" in screen else (1.0, 0.85, 0.7, 0.6))  # o tamanho escolhido fica
    return {**screen, "y": y, "escala": scale}


def draw(frame: np.ndarray, text: str, screen: dict, age: float, dur: float) -> None:
    """Desenha o texto no quadro RGB, no instante `age` da animação (o lugar vem de `resolve`, ou da posição fixa)."""
    H, W = frame.shape[:2]
    unit = min(W, H)
    img = sprite(text, screen["estilo"], screen["cor"], round(unit * size_of(screen) / 100))  # o tamanho escolhido
    fit = min(1.0, 0.98 * W / img.width)  # grande demais para a largura do quadro: encolhe até caber
    scale, angle, opacity, dx, dy = pose(screen["estilo"], age, dur)
    cx, cy = center(screen, img.size, (W, H))
    blend_posed(frame, img, cx + dx * unit, cy + dy * unit, scale * fit * screen.get("escala", 1.0), angle - turn_of(screen),
                opacity)  # o giro da pessoa é no sentido do relógio; o do Pillow, ao contrário


def center(screen: dict, sprite_size: tuple[int, int], size: tuple[int, int]) -> tuple[float, float]:
    """O centro do texto no quadro, em pixels. O arrastado fica inteiro dentro do quadro (girado, pela caixa que ocupa),
    mesmo solto na borda."""
    W, H = size
    y = screen.get("y", POSITIONS.get(screen["pos"], POSITIONS[FALLBACK_POS[screen["estilo"]]]))
    if screen["pos"] != FREE:
        return W / 2, H * y
    k = min(1.0, 0.98 * W / sprite_size[0]) * screen.get("escala", 1.0)
    a = math.radians(turn_of(screen))
    w, h = sprite_size[0] * k, sprite_size[1] * k
    half_w = min(W, abs(w * math.cos(a)) + abs(h * math.sin(a))) / 2
    half_h = min(H, abs(w * math.sin(a)) + abs(h * math.cos(a))) / 2
    return (min(max(W * screen.get("x", 0.5), half_w), W - half_w),
            min(max(H * y, half_h), H - half_h))


PARTS = ("quadro", "fundo", "texto")


def preview(video: Path, t: float, text: str, screen: dict, width: int = 540, layout: Layout | None = None,
            part: str = "quadro") -> tuple[bytes, dict]:
    """O quadro do vídeo no instante `t` com o texto já inteiro na tela, em JPEG (a prévia da página), e onde o texto
    ficou: o centro (`x`, `y`) e a caixa que ele ocupa (`box`), em frações do quadro, para a página arrastar. As outras
    partes servem ao arraste: o "fundo" é o mesmo quadro sem o texto, e o "texto" é só o texto, num PNG transparente
    do tamanho da caixa."""
    from .video import ffmpeg_exe, probe

    info = probe(video)
    dur = duration(text)
    at = min(max(0.0, t + min(1.0, dur / 2)), max(0.0, info.duration - 0.1))  # o quadro de quando o texto já está inteiro
    png = subprocess.run([ffmpeg_exe(), "-v", "error", "-ss", f"{at:.3f}", "-i", str(video), "-frames:v", "1",
                          "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True, check=True).stdout
    frame = np.asarray(Image.open(io.BytesIO(png)).convert("RGB")).copy()
    H, W = frame.shape[:2]
    screen = resolve(screen, text, t, dur, layout, (W, H))
    cx, cy = center(screen, sprite(text, screen["estilo"], screen["cor"], round(min(W, H) * size_of(screen) / 100)).size, (W, H))
    place = {"x": round(cx / W, 4), "y": round(cy / H, 4)}
    # o texto sozinho: desenhado no preto e no branco, a diferença dá a transparência (e a cor, sem o fundo)
    on_black, on_white, bare = np.zeros_like(frame), np.full_like(frame, 255), frame.copy()
    for f in (on_black, on_white, frame):
        draw(f, text, screen, min(1.0, dur / 2), dur)
    alpha = 1 - (on_white.astype(np.float32) - on_black).mean(axis=2) / 255
    rows, cols = np.nonzero(alpha > 0.004)
    box = (cols.min(), rows.min(), cols.max() + 1, rows.max() + 1) if len(rows) else (0, 0, 1, 1)
    if len(rows):
        place["box"] = [round(box[0] / W, 4), round(box[1] / H, 4), round(box[2] / W, 4), round(box[3] / H, 4)]
    buf = io.BytesIO()
    k = width / W
    if part == "texto":
        a = np.clip(alpha, 1e-3, 1)[..., None]
        rgba = np.dstack([np.clip(on_black / a, 0, 255), alpha * 255]).astype(np.uint8)
        img = Image.fromarray(rgba, "RGBA").crop(box)
        img = img.resize((max(1, round(img.width * k)), max(1, round(img.height * k))), Image.LANCZOS)
        img.save(buf, "PNG")
        return buf.getvalue(), place
    img = Image.fromarray(bare if part == "fundo" else frame).resize((width, round(H * k)), Image.LANCZOS)
    img.save(buf, "JPEG", quality=85)
    return buf.getvalue(), place
