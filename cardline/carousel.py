"""O carrossel de um deck (a saída "carousel" da pipeline deck, "Carrossel" no Exportar): PNGs em retrato 3:4 para postar
como carrossel no Instagram, uma capa e as páginas da lista.

- **Capa:** a arte da carta de destaque (a mais copiada, depois a de maior custo; a pessoa troca em `cover`) numa janela
  de cantos arredondados, sobre a mesma arte desfocada, com o formato em cima do nome do deck e as cores do deck.
- **Primeira página da lista:** a carta especial à esquerda (no Coconut, a do Coconut em tons de cinza; no normal, a de
  destaque); à direita, o formato e as cores numa linha, o nome e a curva de custo em colunas; embaixo, as pílulas cheias
  com a contagem por tipo; depois, as primeiras cartas da grade.
- **Páginas seguintes:** só a grade, com mais cartas.
- **Grade:** 6 colunas, pelo custo e depois pelo nome, uma vez cada carta, com o selo da quantidade ("1X", "4X") no canto
  de baixo, à direita, sempre (o Coconut é quase todo 1X), em preto e branco.
- **Moldura:** em cima, nada (nem a marca nem o @: o carrossel é do dono); embaixo, "01 DE 04" e "ARRASTE →" (a última
  página não tem o arraste). Com `qr`, a última página termina no QR code e no link do deck no cardline.
- **Fundo das páginas da lista:** a ilustração do dono para o jogo (`data/carrossel/fundo-<jogo>.png`, fora do git: a do
  Lorcana tem o castelo e o Mickey), esticada só na faixa lisa do meio (`fit_background`), com o texto escuro. Sem ela, o
  fundo liso do tema.

As opções ficam em `options["carousel"]` (`clean`): o tema (escuro, nas cores do cardline ou nas escolhidas, ou claro,
fundo creme), as pílulas e a curva, a carta da capa, o idioma dos textos fixos, o QR code e a escala (1080×1440 ou
2160×2880). Tudo é desenhado aqui, no servidor, com as imagens do cache do catálogo (`deckart.entries`).
"""

from __future__ import annotations

import math
import zipfile
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

from . import games
from .overlay import FONTS, Theme, font, luminance, mix

BASE = (1080, 1440)  # o retrato 3:4 do feed do Instagram; a escala 2 sai em 2160×2880
SCALES = (1, 2)
THEMES = ("dark", "light")
LANGS = ("pt", "en")
COLS = 6
MARGIN = 48
GAP = 14
TOP = 64  # onde o conteúdo começa (sem marca em cima: o carrossel é do dono)
BOTTOM = 1356  # onde o conteúdo termina, acima da paginação
CARD_RATIO = 88 / 63
SPECIAL_W = 200  # a carta especial da primeira página da lista (a do Coconut ou a de destaque)
PILL_H = 58
# o fundo ilustrado das páginas da lista (do dono, fora do git: a arte tem marca da Disney), por jogo; sem o arquivo, liso
PAGE_BG = "carrossel/fundo-{game}.png"
PAGE_BG_BANDS = (0.24, 0.76)  # o meio liso dele (em fração da altura) é o que estica até o 3:4: em cima e embaixo ficam como são
CURVE_TOP = 7  # a curva vai de 1 a 6 e junta o resto em "7+" (só 14 cartas do Lorcana custam 10 ou mais)
FOLDER = "carrossel"
ZIP_NAME = "carrossel.zip"
CREAM = (246, 240, 226)
INK = (30, 30, 38)
DEFAULTS = {"theme": "dark", "stats": True, "cover": None, "lang": "pt", "qr": False, "scale": 1}

# os textos fixos, nos dois idiomas
TEXT = {
    "pt": {"page": "{i:02d} DE {n:02d}", "swipe": "ARRASTE", "deck": "DECK DE {game}", "cards": "{n} CARTAS", "link": "Veja o deck no cardline"},
    "en": {"page": "{i:02d} OF {n:02d}", "swipe": "SWIPE", "deck": "{game} DECK", "cards": "{n} CARDS", "link": "See the deck on cardline"},
}
# os tipos das pílulas de cada jogo, na ordem em que aparecem
GROUPS = {
    "lorcana": (("character", "PERSONAGENS", "CHARACTERS"), ("item", "ITENS", "ITEMS"), ("action", "AÇÕES", "ACTIONS"),
                ("location", "LOCAIS", "LOCATIONS")),
    "magic": (("creature", "CRIATURAS", "CREATURES"), ("spell", "MÁGICAS", "SPELLS"), ("permanent", "PERMANENTES", "PERMANENTS"),
              ("land", "TERRENOS", "LANDS")),
    "pokemon": (("pokemon", "POKÉMON", "POKÉMON"), ("trainer", "TREINADORES", "TRAINERS"), ("energy", "ENERGIAS", "ENERGY")),
}
# a tinta (cor, tipo) em inglês, quando a chave do jogo não é o nome (Magic usa a letra)
COLOR_EN = {"W": "White", "U": "Blue", "B": "Black", "R": "Red", "G": "Green", "C": "Colorless"}
# onde fica a arte na carta (x0, y0, x1, y1, em frações): a capa mostra só ela
ART_BOX = {"lorcana": (0.04, 0.035, 0.96, 0.5), "magic": (0.08, 0.11, 0.92, 0.555), "pokemon": (0.08, 0.1, 0.92, 0.47)}
LOCATION_ART = (0.02, 0.03, 0.9, 0.44)  # o local de Lorcana vem deitado na imagem: endireitado, a arte fica em cima


# --- as opções ------------------------------------------------------------------------------------


def clean(value: dict | None) -> dict | None:
    """As opções do carrossel que a página mandou, conferidas; fica só o que é diferente do padrão (None: tudo padrão)."""
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ValueError("As opções do carrossel vão num objeto.")
    out = {}
    for key, v in value.items():
        if key not in DEFAULTS:
            raise ValueError(f"Opção do carrossel desconhecida: {key}.")
        if key == "theme" and v not in THEMES:
            raise ValueError("O tema do carrossel é dark ou light.")
        if key == "lang" and v not in LANGS:
            raise ValueError("O idioma do carrossel é pt ou en.")
        if key == "scale" and v not in SCALES:
            raise ValueError("A escala do carrossel é 1 (1080×1440) ou 2 (2160×2880).")
        if key in ("stats", "qr") and not isinstance(v, bool):
            raise ValueError(f"A opção {key} do carrossel é true ou false.")
        if key == "cover" and v is not None and not (isinstance(v, str) and 0 < len(v) <= 80):
            raise ValueError("A carta da capa vai pelo id dela.")
        if v != DEFAULTS[key]:
            out[key] = v
    return out or None


def opts_of(options: dict) -> dict:
    return {**DEFAULTS, **(options.get("carousel") or {})}


# --- as contas do deck ----------------------------------------------------------------------------


def type_group(game: str | None, type_: str | None) -> str | None:
    """O tipo da carta para as pílulas: o primeiro grupo de `GROUPS` do jogo em que ela entra (None: nenhum)."""
    t = (type_ or "").casefold()
    if game == "magic":
        if "creature" in t:  # a criatura artefato conta como criatura
            return "creature"
        if "land" in t:
            return "land"
        if "instant" in t or "sorcery" in t:
            return "spell"
        return "permanent" if t else None
    if game == "pokemon":
        for key in ("pokemon", "trainer", "energy"):
            if t.startswith(key):
                return key
        return None
    for key in ("character", "item", "action", "location"):  # Lorcana: a canção é uma ação ("Action · Song")
        if t.startswith(key):
            return key
    return None


def type_counts(game: str | None, items: list[dict]) -> list[tuple[str, str, int]]:
    """As pílulas: (chave, rótulo em pt, contagem de cópias) de cada tipo do jogo, na ordem do jogo, com os zeros."""
    count = Counter()
    for x in items:
        count[type_group(game, x.get("type"))] += x["qty"]
    return [(key, pt, count[key]) for key, pt, _ in GROUPS.get(game or "lorcana", GROUPS["lorcana"])]


def group_label(game: str | None, key: str, lang: str) -> str:
    for k, pt, en in GROUPS.get(game or "lorcana", GROUPS["lorcana"]):
        if k == key:
            return pt if lang == "pt" else en
    return key.upper()


def cost_curve(game: str | None, items: list[dict]) -> list[tuple[str, int]] | None:
    """A curva de custo: (rótulo, cópias) de 1 a 6 e "7+"; o custo 0 entra no primeiro, que vira "0-1". Os terrenos de
    Magic ficam fora (não têm custo). None quando o deck não tem custo (Pokémon)."""
    costed = [x for x in items if x.get("cost") is not None and not (game == "magic" and type_group(game, x.get("type")) == "land")]
    if not costed:
        return None
    buckets = Counter()
    for x in costed:
        buckets[min(max(x["cost"], 1), CURVE_TOP)] += x["qty"]
    zero = any(x["cost"] == 0 for x in costed)
    return [("0-1" if c == 1 and zero else f"{c}+" if c == CURVE_TOP else str(c), buckets[c]) for c in range(1, CURVE_TOP + 1)]


def badge_text(qty: int) -> str:
    return f"{qty}X"


def ordered(items: list[dict]) -> list[dict]:
    """A ordem da grade: pelo custo (as sem custo no fim), depois o nome e o subtítulo."""
    return sorted(items, key=lambda x: (x.get("cost") is None, x.get("cost") or 0, (x["name"] or "").casefold(),
                                        (x.get("version") or "").casefold(), x["card_id"]))


def featured_default(items: list[dict]) -> str:
    """A carta de destaque: a mais copiada, depois a de maior custo, depois a mais cara."""
    return max(items, key=lambda x: (x["qty"], x.get("cost") or 0, x.get("price_usd") or 0))["card_id"]


def deck_colors(game: str | None, items: list[dict]) -> list[str]:
    """As cores (tintas, tipos) do deck, na ordem do jogo."""
    seen = {i for x in items for i in (x.get("ink") or "").split("/") if i}
    order = list(games.get(game).colors)
    return sorted(seen, key=lambda k: (order.index(k) if k in order else len(order), k))


def color_name(game: str | None, key: str, lang: str) -> str:
    if lang == "pt":
        return games.get(game).colors.get(key, (key,))[0]
    return COLOR_EN.get(key, key) if game == "magic" else key


def subtitle(game: str | None, fmt: dict | None, lang: str) -> str:
    """O que vem em cima do nome: o formato e a regra dele (COCONUT · 25 LORE) ou o deck do jogo."""
    if fmt:
        return " · ".join(p for p in (fmt["name"], fmt.get("rule")) if p).upper()
    return TEXT[lang]["deck"].format(game=games.get(game).short.upper())


# --- as páginas -----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Layout:
    """As medidas na escala 1: a carta da grade e o que cabe em cada página."""

    card_w: float
    card_h: float
    header_h: float  # o bloco de topo da primeira página (o nome, a carta especial, as pílulas e a curva)
    first: int  # cartas na primeira página da lista
    rest: int  # cartas nas seguintes
    tail: int  # cartas a menos na última, para caber o QR code


def layout(stats: bool, qr: bool) -> Layout:
    cw = (BASE[0] - 2 * MARGIN - (COLS - 1) * GAP) / COLS
    ch = cw * CARD_RATIO
    special_h = SPECIAL_W * CARD_RATIO
    header = special_h + (24 + PILL_H if stats else 0) + 24  # a carta especial, as pílulas embaixo dela e o respiro
    rows = lambda h: max(1, int((h + GAP) // (ch + GAP)))  # noqa: E731
    return Layout(cw, ch, header, rows(BOTTOM - TOP - header) * COLS, rows(BOTTOM - TOP) * COLS, COLS if qr else 0)


def paginate(n: int, first: int, rest: int, tail: int = 0) -> list[range]:
    """As cartas de cada página da lista (sem a capa). A última deixa `tail` lugares vazios (o QR code): se não sobrar,
    as últimas cartas passam para uma página nova."""
    pages, start = [], 0
    while start < n or not pages:
        cap = first if not pages else rest
        left = n - start
        if left <= cap - tail:
            take = left
        elif left <= cap:
            take = cap - tail  # cabe tudo, mas sem o espaço do QR: o resto vai para a última
        else:
            take = cap
        pages.append(range(start, start + take))
        start += take
    return pages


# --- o desenho ------------------------------------------------------------------------------------


@lru_cache(maxsize=None)
def anton(size: int) -> ImageFont.FreeTypeFont:
    """A fonte condensada e pesada dos títulos (OFL, como a Poppins)."""
    return ImageFont.truetype(str(FONTS / "Anton-Regular.ttf"), size)


@dataclass(frozen=True)
class Palette:
    bg: tuple[int, int, int]
    text: tuple[int, int, int]
    muted: tuple[int, int, int]
    accent: tuple[int, int, int]
    line: tuple[int, int, int]  # o contorno das pílulas e as barras vazias
    light: bool


def palette(theme: Theme, name: str) -> Palette:
    """O tema escuro sai das cores do cardline (ou das escolhidas para o vídeo); o claro é creme, com o destaque escurecido
    o bastante para ler."""
    if name == "light":
        accent = theme.accent
        while luminance(accent) > 0.22:
            accent = mix(accent, (0, 0, 0), 0.15)
        return Palette(CREAM, INK, mix(INK, CREAM, 0.42), accent, mix(INK, CREAM, 0.72), True)
    bg = tuple(round(v * 0.84) for v in theme.panel) if not theme.light else theme.panel
    return Palette(bg, theme.text, theme.muted_rgb, theme.accent, mix(theme.text, bg, 0.7), theme.light)


def fit_background(img: Image.Image, size: tuple[int, int], bands: tuple[float, float] = PAGE_BG_BANDS) -> Image.Image:
    """O fundo ilustrado no tamanho da página sem deformar: na largura da página, a parte de cima e a de baixo ficam como
    são e só a faixa lisa do meio estica até a altura (a moldura e os enfeites não esticam). Se ele for mais alto que a
    página, é cortado no meio."""
    W, H = size
    img = img.convert("RGB")
    h = round(img.height * W / img.width)
    img = img.resize((W, h), Image.LANCZOS)
    if h >= H:
        return ImageOps.fit(img, size, Image.LANCZOS)
    top, bottom = round(h * bands[0]), round(h * bands[1])
    out = Image.new("RGB", size)
    out.paste(img.crop((0, 0, W, top)), (0, 0))
    out.paste(img.crop((0, top, W, bottom)).resize((W, H - top - (h - bottom)), Image.LANCZOS), (0, top))
    out.paste(img.crop((0, bottom, W, h)), (0, H - (h - bottom)))
    return out


def page_palette(bg: Image.Image) -> Palette:
    """O texto sobre o fundo ilustrado (claro): escuro, sem cor de destaque (o fundo já tem a dele)."""
    paper = tuple(int(v) for v in np.asarray(bg.convert("RGB"))[bg.height // 2, bg.width // 2])
    return Palette(paper, INK, mix(INK, paper, 0.45), INK, mix(INK, paper, 0.8), True)


class Page:
    """Uma página do carrossel, desenhada direto no tamanho final (`k` é a escala), no fundo liso da paleta ou em `bg`."""

    def __init__(self, pal: Palette, k: int, bg: Image.Image | None = None):
        self.k, self.pal = k, pal
        self.W, self.H = BASE[0] * k, BASE[1] * k
        self.im = bg.convert("RGBA") if bg is not None else Image.new("RGBA", (self.W, self.H), (*pal.bg, 255))
        self.d = ImageDraw.Draw(self.im)

    def px(self, v: float) -> int:
        return round(v * self.k)

    def text(self, xy, s: str, size: float, fill, weight: str = "SemiBold", anchor: str = "la", title: bool = False):
        f = anton(self.px(size)) if title else font(weight, self.px(size))
        self.d.text((self.px(xy[0]), self.px(xy[1])), s, font=f, fill=(*fill[:3], 255), anchor=anchor)

    def width(self, s: str, size: float, weight: str = "SemiBold", title: bool = False) -> float:
        f = anton(self.px(size)) if title else font(weight, self.px(size))
        return self.d.textlength(s, font=f) / self.k

    def line(self, points, fill, width: float):
        self.d.line([(self.px(x), self.px(y)) for x, y in points], fill=(*fill[:3], 255), width=max(1, self.px(width)), joint="curve")

    def paste(self, img: Image.Image, xy):
        self.im.alpha_composite(img, (self.px(xy[0]), self.px(xy[1])))

    def shape(self, box, radius: float, fill=None, outline=None, width: float = 0):
        """Um retângulo arredondado (ou círculo) com a borda suave: desenhado em 4x e reduzido."""
        x0, y0, x1, y1 = (self.px(v) for v in box)
        w, h, s = x1 - x0, y1 - y0, 4
        layer = Image.new("RGBA", (w * s, h * s), (0, 0, 0, 0))
        ImageDraw.Draw(layer).rounded_rectangle([0, 0, w * s - 1, h * s - 1], radius=self.px(radius) * s,
                                                fill=fill and (*fill[:3], fill[3] if len(fill) > 3 else 255),
                                                outline=outline and (*outline[:3], 255), width=round(self.px(width) * s))
        self.im.alpha_composite(layer.resize((w, h), Image.LANCZOS), (x0, y0))


def rounded(img: Image.Image, radius: int) -> Image.Image:
    """A imagem com os cantos arredondados (a máscara em 4x, para a borda suave)."""
    w, h = img.size
    mask = Image.new("L", (w * 4, h * 4), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w * 4 - 1, h * 4 - 1], radius=radius * 4, fill=255)
    out = img.convert("RGBA")
    out.putalpha(Image.fromarray(np.minimum(np.asarray(out.getchannel("A")), np.asarray(mask.resize((w, h), Image.LANCZOS)))))
    return out


def fill_crop(img: Image.Image, size: tuple[int, int]) -> Image.Image:
    """A imagem cortada no meio para cobrir `size`, sem deformar."""
    return ImageOps.fit(img.convert("RGBA"), size, Image.LANCZOS)


def art_of(item: dict, game: str | None) -> Image.Image | None:
    img = item.get("art") or item.get("image")
    if img is None:
        return None
    x0, y0, x1, y1 = ART_BOX.get(game or "lorcana", ART_BOX["lorcana"])
    if (game or "lorcana") == "lorcana" and type_group(game, item.get("type")) == "location" and img.height > img.width:
        img = img.rotate(-90, expand=True)
        x0, y0, x1, y1 = LOCATION_ART
    return img.crop((round(img.width * x0), round(img.height * y0), round(img.width * x1), round(img.height * y1)))


BADGE_FILL = (18, 18, 20)
BADGE_TEXT = (255, 255, 255)


def badge(page: Page, qty: int, d: float, cx: float, cy: float):
    """O selo da quantidade: preto e branco em qualquer tema (um círculo preto com o aro e o "4X" brancos), para ler
    sobre qualquer carta."""
    page.shape([cx - d / 2, cy - d / 2, cx + d / 2, cy + d / 2], d / 2, fill=(*BADGE_FILL, 255), outline=BADGE_TEXT, width=max(2, d * 0.06))
    label = badge_text(qty)
    size = d * 0.42
    while size > 8 and page.width(label, size, "ExtraBold") > d * 0.78:
        size *= 0.92
    page.text((cx, cy + d * 0.02), label, size, BADGE_TEXT, "ExtraBold", anchor="mm")


def frame(page: Page, index: int, total: int, lang: str):
    """O rodapé de todas as páginas: a paginação e o arraste (em cima não vai nada: nem a marca nem o @)."""
    pal = page.pal
    t = TEXT[lang]
    page.text((MARGIN, BASE[1] - 44), t["page"].format(i=index, n=total), 22, pal.muted, "SemiBold", anchor="lm")
    if index < total:  # "ARRASTE →": a seta é desenhada (a Poppins não tem o caractere)
        y, aw = BASE[1] - 44, 26
        x1 = BASE[0] - MARGIN
        page.line([(x1 - aw, y), (x1, y)], pal.accent, 3)
        page.line([(x1 - 9, y - 8), (x1, y), (x1 - 9, y + 8)], pal.accent, 3)
        page.text((x1 - aw - 12, y), t["swipe"], 22, pal.accent, "Bold", anchor="rm")


def color_line(page: Page, game: str | None, colors: list[str], lang: str, x: float, y: float, size: float, max_w: float):
    """As cores do deck: um ponto na cor de cada uma e o nome em caixa alta."""
    g = games.get(game)
    for key in colors:
        name = color_name(game, key, lang).upper()
        w = size * 0.8 + 8 + page.width(name, size, "Bold")
        if x + w > MARGIN + max_w:
            break
        hexc = g.colors.get(key, ("", "#999999"))[1].lstrip("#")
        page.shape([x, y - size * 0.4, x + size * 0.8, y + size * 0.4], size * 0.4, fill=tuple(int(hexc[i:i + 2], 16) for i in (0, 2, 4)))
        page.text((x + size * 0.8 + 8, y), name, size, page.pal.text, "Bold", anchor="lm")
        x += w + size * 1.1


def fit_title(page: Page, text: str, width: float, big: float, small: float) -> tuple[float, list[str]]:
    """O nome no maior tamanho (até `big`) em uma linha; se não couber nem em `small`, em duas."""
    size = big
    while size > small and page.width(text, size, title=True) > width:
        size *= 0.95
    if page.width(text, size, title=True) <= width:
        return size, [text]
    words, lines = text.split(), ["", ""]
    for i in range(1, len(words)):  # o corte que deixa as duas linhas mais parecidas
        a, b = " ".join(words[:i]), " ".join(words[i:])
        if not lines[0] or abs(len(a) - len(b)) < abs(len(lines[0]) - len(lines[1])):
            lines = [a, b]
    if not lines[0]:
        lines = [text, ""]
    while size > 24 and max(page.width(s, size, title=True) for s in lines) > width:
        size *= 0.95
    return size, [s for s in lines if s]


def card_image(item: dict, w: int, game: str | None, gray: bool = False) -> Image.Image:
    from .deckart import card_face

    face = card_face(item, w, game)
    if gray:
        alpha = face.getchannel("A")
        face = ImageOps.grayscale(face.convert("RGB")).convert("RGBA")
        face.putalpha(alpha)
    return face


def shadowed(img: Image.Image, blur: int) -> tuple[Image.Image, int]:
    """A carta com uma sombra suave em volta; devolve a imagem e a margem que a sombra ganhou."""
    pad = blur * 2
    out = Image.new("RGBA", (img.width + 2 * pad, img.height + 2 * pad), (0, 0, 0, 0))
    alpha = np.zeros((out.height, out.width), np.uint8)
    alpha[pad:pad + img.height, pad:pad + img.width] = np.asarray(img.getchannel("A"))
    alpha = cv2.GaussianBlur(alpha, (0, 0), blur) * 0.45
    out.putalpha(Image.fromarray(alpha.astype(np.uint8)))
    out.alpha_composite(img, (pad, pad + max(1, blur // 3)))
    return out, pad


def grid(page: Page, items: list[dict], game: str | None, lay: Layout, y0: float):
    k = page.k
    cw = math.floor(lay.card_w * k)
    for n, item in enumerate(items):
        r, c = divmod(n, COLS)
        x = MARGIN + c * (lay.card_w + GAP)
        y = y0 + r * (lay.card_h + GAP)
        face, pad = shadowed(card_image(item, cw, game), max(2, round(3 * k)))
        page.im.alpha_composite(face, (page.px(x) - pad, page.px(y) - pad))
        d = lay.card_w * 0.36
        badge(page, item["qty"], d, x + lay.card_w - d * 0.38, y + lay.card_h - d * 0.38)


def cover_page(page: Page, item: dict, game: str | None, name: str, sub: str, colors: list[str], lang: str, n_cards: int):
    """A capa: a arte desfocada na página toda, a arte nítida numa janela arredondada e, embaixo, o formato, o nome e as
    cores. O texto fica preso ao rodapé, e a janela ocupa o que sobra."""
    pal = page.pal
    size, lines = fit_title(page, name.upper(), BASE[0] - 2 * MARGIN, 150, 92)
    colors_y = BOTTOM - 16
    title_y = colors_y - 52  # a linha de base da última linha do nome
    sub_y = title_y - size * 1.08 * len(lines) - 10
    win = (MARGIN, TOP, BASE[0] - MARGIN, sub_y - 34 - 28)
    art = art_of(item, game)
    if art is not None:
        back = np.asarray(fill_crop(art, (page.W, page.H)).convert("RGB"), np.float32)
        back = cv2.GaussianBlur(back, (0, 0), 36 * page.k)
        tint = 0.16 if pal.light else 0.35  # a arte só tinge o fundo: o texto continua legível (no creme, bem de leve)
        back = back * tint + np.array(pal.bg, np.float32) * (1 - tint)
        page.im = Image.fromarray(back.clip(0, 255).astype(np.uint8)).convert("RGBA")
        page.d = ImageDraw.Draw(page.im)
        w, h = page.px(win[2] - win[0]), page.px(win[3] - win[1])
        sharp, pad = shadowed(rounded(fill_crop(art, (w, h)), page.px(36)), page.px(10))
        page.im.alpha_composite(sharp, (page.px(win[0]) - pad, page.px(win[1]) - pad))
    else:  # sem a imagem: a janela vazia na cor do destaque
        page.shape(win, 36, fill=(*mix(pal.accent, pal.bg, 0.6), 255))
    page.text((MARGIN, sub_y), sub, 28, pal.accent, "Bold", anchor="ls")
    y = sub_y
    for line in lines:
        y += size * 1.08
        page.text((MARGIN, y), line, size, pal.text, anchor="ls", title=True)
    color_line(page, game, colors, lang, MARGIN, colors_y, 26, BASE[0] - 2 * MARGIN - 220)
    page.text((BASE[0] - MARGIN, colors_y), TEXT[lang]["cards"].format(n=n_cards), 24, pal.muted, "SemiBold", anchor="rm")


def header(page: Page, items: list[dict], game: str | None, name: str, special: dict, gray: bool, colors: list[str],
           sub: str, lang: str, stats: bool) -> None:
    """O bloco de topo da primeira página da lista: a carta especial à esquerda; à direita, o formato e as cores numa
    linha, o nome e, com `stats`, a curva de custo em colunas; embaixo, as pílulas por tipo, preenchidas."""
    pal = page.pal
    sh = SPECIAL_W * CARD_RATIO
    face, pad = shadowed(card_image(special, page.px(SPECIAL_W), game, gray), page.px(6))
    page.im.alpha_composite(face, (page.px(MARGIN) - pad, page.px(TOP) - pad))
    x0 = MARGIN + SPECIAL_W + 32
    width = BASE[0] - MARGIN - x0
    page.text((x0, TOP + 14), sub, 20, pal.muted, "Bold", anchor="lm")
    cw = sum(22 * 0.8 + 8 + page.width(color_name(game, c, lang).upper(), 18, "Bold") + 22 * 1.1 for c in colors)
    if cw < width - page.width(sub, 20, "Bold") - 24:  # as cores na mesma linha, à direita; senão, embaixo do nome
        color_line(page, game, colors, lang, BASE[0] - MARGIN - cw + 22 * 1.1, TOP + 14, 18, BASE[0] - 2 * MARGIN)
        under = False
    else:
        under = True
    size, lines = fit_title(page, name.upper(), width, 96, 60)
    y = TOP + 30
    for line in lines:
        y += size * 1.04
        page.text((x0, y), line, size, pal.text, anchor="ls", title=True)
    if under:
        y += 30
        color_line(page, game, colors, lang, x0, y, 18, x0 - MARGIN + width)
    if not stats:
        return
    curve = cost_curve(game, items)
    if curve:  # as colunas: a contagem em cima, a barra fina e o custo embaixo (sem título: os custos dizem o que é)
        bottom = TOP + sh
        slot = width / len(curve)
        bar_w = min(22, slot * 0.3)
        bar_top, bar_bottom = y + 44, bottom - 26
        most = max(1, max(n for _, n in curve))
        for i, (label, n) in enumerate(curve):
            cx = x0 + slot * (i + 0.5)
            page.shape([cx - bar_w / 2, bar_top, cx + bar_w / 2, bar_bottom], bar_w / 2, fill=(*pal.line, 255))
            if n:
                h = max(bar_w, (bar_bottom - bar_top) * n / most)
                page.shape([cx - bar_w / 2, bar_bottom - h, cx + bar_w / 2, bar_bottom], bar_w / 2, fill=(*pal.accent, 255))
            page.text((cx, bar_top - 6), str(n), 16, pal.text, "Bold", anchor="ms")
            page.text((cx, bottom), label, 16, pal.muted, "Bold", anchor="ms")
    pills = type_counts(game, items)
    py = TOP + sh + 24
    pw = (BASE[0] - 2 * MARGIN - (len(pills) - 1) * 12) / len(pills)
    for i, (key, _, n) in enumerate(pills):  # a contagem grande à esquerda e o tipo pequeno, num fundo cheio
        px = MARGIN + i * (pw + 12)
        page.shape([px, py, px + pw, py + PILL_H], 16, fill=(*pal.text, 22 if pal.light else 34))
        label, count = group_label(game, key, lang), str(n)
        size = 17
        while size > 10 and page.width(label, size, "Bold") + page.width(count, 30, "ExtraBold") + 12 > pw - 32:
            size *= 0.93
        page.text((px + 18, py + PILL_H / 2 + 2), count, 30, pal.text, "ExtraBold", anchor="lm")
        page.text((px + 18 + page.width(count, 30, "ExtraBold") + 10, py + PILL_H / 2 + 1), label, size, pal.muted, "Bold", anchor="lm")


def qr_block(page: Page, link: str, lang: str, y: float):
    """O fim da última página: o QR code do deck no cardline, o convite e o endereço."""
    import segno

    pal = page.pal
    size = 170
    qr = segno.make(link, error="m")
    n = qr.symbol_size(scale=1, border=2)[0]
    mat = np.array([[0] * n] * n, np.uint8)
    for r, row in enumerate(qr.matrix_iter(scale=1, border=2)):
        mat[r] = [1 if v else 0 for v in row]
    ink, paper = (INK, CREAM) if pal.light else (pal.bg, (250, 250, 250))
    rgb = np.where(mat[..., None] == 1, np.array(ink, np.uint8), np.array(paper, np.uint8)).astype(np.uint8)
    img = Image.fromarray(rgb).resize((page.px(size), page.px(size)), Image.NEAREST)
    x = MARGIN
    page.paste(rounded(img, page.px(14)), (x, y))
    page.text((x + size + 32, y + size / 2 - 22), TEXT[lang]["link"], 30, pal.text, "Bold", anchor="lm")
    shown = link.split("://", 1)[-1]
    while len(shown) > 12 and page.width(shown, 20, "Medium") > BASE[0] - MARGIN - (x + size + 32):
        shown = shown[:-2]
    page.text((x + size + 32, y + size / 2 + 22), shown if shown == link.split("://", 1)[-1] else shown + "…", 20, pal.muted,
              "Medium", anchor="lm")


@dataclass
class Deck:
    """O que o carrossel precisa do deck."""

    name: str
    game: str | None
    items: list[dict]  # de `deckart.entries`, com o tipo, o custo e a tinta
    fmt: dict | None = None  # o formato (`lists.deck_format`), None no normal
    featured: str | None = None  # a carta especial do formato (a do Coconut)
    handle: str | None = None
    link: str | None = None  # o endereço do deck no cardline (o QR code)
    page_bg: Image.Image | None = None  # o fundo ilustrado das páginas da lista (`PAGE_BG`), sem ele o liso do tema


def render(deck: Deck, theme: Theme, options: dict) -> list[Image.Image]:
    """As páginas do carrossel (RGB), a capa primeiro."""
    o = {**DEFAULTS, **(options or {})}
    k, lang, stats = o["scale"], o["lang"], o["stats"]
    pal = palette(theme, o["theme"])
    items = ordered(deck.items)
    by_id = {x["card_id"]: x for x in items}
    cover = by_id.get(o["cover"] or "") or by_id[featured_default(items)]
    special_id = deck.featured if deck.featured in by_id else None
    special = by_id[special_id] if special_id else cover
    colors = deck_colors(deck.game, items)
    sub = subtitle(deck.game, deck.fmt, lang)
    qr = bool(o["qr"] and deck.link)
    lay = layout(stats, qr)
    chunks = paginate(len(items), lay.first, lay.rest, lay.tail)
    total = 1 + len(chunks)
    n_cards = sum(x["qty"] for x in items)

    pages = []
    p = Page(pal, k)
    cover_page(p, cover, deck.game, deck.name, sub, colors, lang, n_cards)
    frame(p, 1, total, lang)
    pages.append(p)
    bg = fit_background(deck.page_bg, (BASE[0] * k, BASE[1] * k)) if deck.page_bg is not None else None
    list_pal = page_palette(bg) if bg is not None else pal  # sobre o fundo ilustrado, o texto escuro
    for i, chunk in enumerate(chunks):
        p = Page(list_pal, k, bg.copy() if bg is not None else None)
        y0 = TOP
        if i == 0:
            header(p, items, deck.game, deck.name, special, bool(special_id), colors, sub, lang, stats)
            y0 = TOP + lay.header_h
        grid(p, [items[j] for j in chunk], deck.game, lay, y0)
        if qr and i == len(chunks) - 1:
            rows = math.ceil(len(chunk) / COLS)
            y = y0 + rows * (lay.card_h + GAP) + 20
            qr_block(p, deck.link, lang, min(y, BOTTOM - 170))
        frame(p, i + 2, total, lang)
        pages.append(p)
    return [x.im.convert("RGB") for x in pages]


def write(folder: Path, pages: list[Image.Image]) -> list[Path]:
    """Grava as páginas (`carrossel/01.png`…) e o ZIP com todas, no lugar das de antes."""
    out = folder / FOLDER
    out.mkdir(exist_ok=True)
    for old in out.glob("*.png"):
        old.unlink()
    paths = []
    for i, im in enumerate(pages, 1):
        path = out / f"{i:02d}.png"
        tmp = path.with_suffix(".part.png")
        im.save(tmp, optimize=False, compress_level=6)
        tmp.replace(path)
        paths.append(path)
    tmp = folder / (ZIP_NAME + ".part")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as z:  # o PNG já vem comprimido
        for path in paths:
            z.write(path, path.name)
    tmp.replace(folder / ZIP_NAME)
    return paths


def files(folder: Path) -> list[str]:
    """As páginas gravadas, em ordem (os caminhos dentro da pasta da pipeline)."""
    out = folder / FOLDER
    return [f"{FOLDER}/{p.name}" for p in sorted(out.glob("[0-9][0-9].png"))] if out.is_dir() else []


def remove(folder: Path) -> None:
    """Tira o carrossel (a pipeline passou a gerar a imagem ou o vídeo)."""
    for p in (folder / FOLDER).glob("*.png") if (folder / FOLDER).is_dir() else []:
        p.unlink()
    (folder / ZIP_NAME).unlink(missing_ok=True)
