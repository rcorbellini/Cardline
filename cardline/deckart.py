"""A imagem ou o vídeo de uma lista (a pipeline "deck", "Exportar" na página), feitos a partir de um deck ou de uma coleção
da aba Listas, sem vídeo enviado. A pessoa escolhe a imagem ou o vídeo (`options.output`) e o fundo (`options.background`).

- A imagem (`deck.jpg`, 1080x1440, o retrato 3:4 do feed do Instagram): a grade das cartas do deck, uma vez cada, com a
  quantidade num selo no canto, o preço de cada uma (quando a carta é grande o bastante para ler) e o valor total no rodapé.
  Com `options.format = "stories"`, sai em 1080x1920 (9:16), com o conteúdo longe do topo e da base (`STORY_SAFE`).
- O vídeo (`overlay.mp4`, 1080x1920): a pilha do deck tirada carta a carta, como no cadastro em pilha. No desenho, um
  polegar desenhado empurra a carta de cima para um lado e a seguinte para o outro; o painel do topo soma o valor. No
  realista (`options.style`), é uma filmagem de verdade com as cartas da lista no lugar das filmadas (`plate.py`). No fim,
  entra a imagem do deck. O som de cada deslizar é o da filmagem base (o sintetizado, sem ela) mais o "ka-ching" do total.

As cartas vêm das imagens oficiais (o cache do catálogo); a que não tem imagem baixada é baixada no "Ler o deck", e a
que nem assim vem vira uma carta lisa com o nome.
"""

from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path

import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageOps

from . import audio, games
from . import lists as lists_mod
from .collection import load_scan, save_scan
from .config import Settings
from .money import Money
from .overlay import (
    FPS,
    SS,
    Sprite,
    Theme,
    blend,
    blend_posed,
    blend_scaled,
    brand_logo,
    clamp01,
    ease_in_out,
    ease_out,
    ease_out_back,
    font,
    set_backdrop,
    site_backdrop,
    with_shadow,
)
from .video import VideoWriter, ffmpeg_exe

IMAGE_SIZE = (1080, 1440)  # o retrato do feed do Instagram (3:4, como a grade do perfil e as fotos do celular)
STORY_SIZE = (1080, 1920)  # a tela cheia (9:16) de Stories e Reels, e do editor do Instagram com música
STORY_SAFE = (190, 230)  # o que fica livre em cima e embaixo, na tela cheia: os botões e a legenda do Instagram por cima
FORMATS = ("feed", "stories")  # a proporção da imagem: "feed" (3:4, o padrão) ou "stories" (9:16)
VIDEO_SIZE = (1080, 1920)  # o vídeo em pé (Reels, Shorts, TikTok)
CARD_RATIO = 88 / 63  # altura / largura de uma carta
VIDEO_TARGET = 55.0  # segundos que a pilha inteira leva, mais ou menos: o deck de 100 cartas não passa de um minuto
PER_CARD = (0.5, 1.3)  # segundos de cada carta na pilha (o mínimo e o máximo)
INTRO = 1.0  # a pilha parada com o nome do deck, antes da primeira carta sair
FINALE = 4.5  # a imagem do deck no fim
SWIPE_VOLUME = 0.35
OUTPUTS = ("image", "video", "carousel")  # o que a pipeline gera: a imagem (a grade com o valor total), o vídeo da pilha ou o carrossel
# o fundo: o do site com as cartas bem apagadas (o padrão), só as cores do jogo, a arte da carta mais cara, desfocada, ou
# uma imagem enviada pela pessoa (`fundo.jpg` na pasta da pipeline)
BACKGROUNDS = ("padrao", "liso", "carta", "foto", "mesa")  # "mesa": o playmat do estilo realista (o padrão dele)
BG_CARDS = 0.2  # o quanto as cartas do fundo do site aparecem no padrão (no site e nos outros vídeos, 1): não concorrem com as do deck
PHOTO_NAME = "fundo.jpg"


# --- ler o deck ---------------------------------------------------------------------------------


def _order(row) -> tuple:
    """A ordem do deck: pelo custo (as sem custo, como as de Pokémon, no fim), depois o tipo e o nome."""
    return (row["cost"] is None, row["cost"] or 0, (row["type"] or "").split(" —")[0], row["name"] or "", row["id"])


def _ensure_image(settings: Settings, row) -> bool:
    """A imagem oficial da carta no cache; baixa quando falta (o set do deck pode não ter sido baixado inteiro)."""
    from . import lorcast, tcgdex
    from .catalog import download_converted
    from .index import image_path

    path = image_path(settings, row["set_code"], row["id"])
    if path.exists():
        return True
    url = row["image_large"] or row["image_normal"]
    if not url:
        return False
    try:
        (download_converted if tcgdex.is_backup(url) else lorcast.download)(url, path)
    except OSError:
        return False
    return path.exists()


def read_deck(settings: Settings, con, run, folder: Path, progress) -> str:
    """O passo "Ler o deck": as cartas da lista, agora, viram o `scan.json` da pipeline (uma entrada por cópia, como no
    cadastro, para o valor somar certo). Ler de novo pega a lista como ela estiver."""
    options = json.loads(run["options"])
    try:
        lst = lists_mod.get(con, run["user_id"], options["list"])
    except LookupError:
        if (folder / "scan.json").exists():  # a lista foi excluída: fica o deck lido antes
            return "a lista foi excluída: ficam as cartas lidas antes"
        raise RuntimeError("A lista desta pipeline foi excluída.") from None
    want = lists_mod.members(con, lst)
    if not want:
        raise RuntimeError(f"A lista “{lst['name']}” está vazia: ponha as cartas nela e rode de novo.")
    rows = {r["id"]: r for r in con.execute(
        f"SELECT * FROM cards WHERE id IN ({','.join('?' * len(want))})", list(want))}
    order = sorted((rows[cid] for cid in want if cid in rows), key=_order)
    missing = 0
    for i, row in enumerate(order):
        progress(i / len(order), f"Conferindo a imagem de cada carta ({i + 1}/{len(order)})")
        if not _ensure_image(settings, row):
            missing += 1
    foil = bool(lst["foil_only"])
    cards = [{"uid": f"d{row['id'][-8:]}-{k}", "card_id": row["id"], "set": row["set_code"], "foil": foil,
              "pack": None, "slot": None, "t": None}
             for row in order for k in range(want[row["id"]])]
    try:
        before = load_scan(folder)
    except (OSError, ValueError):
        before = {}
    keep = {c["uid"]: c for c in before.get("cards", []) if "price_usd" in c}  # o preço do dia em que o deck foi lido
    for c in cards:
        if c["uid"] in keep and keep[c["uid"]]["card_id"] == c["card_id"]:
            c["price_usd"], c["price_key"] = keep[c["uid"]]["price_usd"], keep[c["uid"]].get("price_key")
    save_scan(folder, {"version": 1, "kind": "deck", "game": run["game"], "video": "", "deck": {"list": lst["id"], "name": lst["name"], "kind": lst["kind"]},
                       "sets": sorted({c["set"] for c in cards}), "cards": cards, "unsure": [], "removed": []})
    with con:  # o nome da pipeline acompanha o da lista
        con.execute("UPDATE runs SET video_name = ? WHERE id = ?", (lst["name"], run["id"]))
    n, kinds = len(cards), len(order)
    msg = f"{n} {'carta' if n == 1 else 'cartas'}, {kinds} {'diferente' if kinds == 1 else 'diferentes'}"
    if skipped := len(want) - len(order):
        msg += f" · {skipped} fora do catálogo"
    if missing:
        msg += f" · {missing} sem imagem (vão lisas)"
    return msg


# --- as cartas do deck ---------------------------------------------------------------------------


def entries(settings: Settings, con, scan: dict) -> list[dict]:
    """As cartas do deck uma vez cada, na ordem dele: o nome, quantas, o preço de uma (o do dia em que o deck foi lido) e a
    imagem (RGBA; None quando não há)."""
    from .index import image_path

    count = Counter(c["card_id"] for c in scan["cards"])
    price = {c["card_id"]: c.get("price_usd") for c in scan["cards"]}
    ids = list(dict.fromkeys(c["card_id"] for c in scan["cards"]))
    rows = {r["id"]: r for r in con.execute(f"SELECT * FROM cards WHERE id IN ({','.join('?' * len(ids))})", ids)} if ids else {}
    out = []
    for cid in ids:
        row = rows.get(cid)
        img = None
        if row is not None:
            try:
                img = Image.open(image_path(settings, row["set_code"], cid)).convert("RGBA")
            except OSError:
                img = None
        name = (row["name"] if row else cid) or cid
        out.append({"card_id": cid, "name": name, "version": row["version"] if row else None, "qty": count[cid],
                    "price_usd": price.get(cid), "image": img, "type": row["type"] if row else None,
                    "cost": row["cost"] if row else None, "ink": row["ink"] if row else None,
                    "set": row["set_code"] if row else None})
    return out


def _total(items: list[dict]) -> float:
    return sum((x["price_usd"] or 0) * x["qty"] for x in items)


def card_face(item: dict, w: int, game: str | None) -> Image.Image:
    """A carta no tamanho `w` (RGBA), com os cantos arredondados (o Magic vem com os cantos brancos). Sem imagem, uma
    carta lisa nas cores do jogo com o nome."""
    h = round(w * CARD_RATIO)
    if item.get("image") is not None:
        face = item["image"].resize((w, h), Image.LANCZOS)
    else:
        face = Image.new("RGBA", (w, h), (40, 46, 70, 255))
        d = ImageDraw.Draw(face)
        size = max(10, w // 9)
        words, lines = item["name"].split(), [""]
        for word in words:  # o nome quebra em linhas que cabem na carta
            trial = f"{lines[-1]} {word}".strip()
            if d.textlength(trial, font=font("Bold", size)) > w * 0.84 and lines[-1]:
                lines.append(word)
            else:
                lines[-1] = trial
        for k, line in enumerate(lines[:5]):
            d.text((w / 2, h / 2 + (k - (len(lines[:5]) - 1) / 2) * size * 1.25), line, font=font("Bold", size),
                   fill=(235, 238, 248, 255), anchor="mm")
    mask = Image.new("L", (w * SS, h * SS), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w * SS - 1, h * SS - 1], radius=0.048 * w * SS, fill=255)
    mask = mask.resize((w, h), Image.LANCZOS)
    face.putalpha(Image.fromarray(np.minimum(np.asarray(face.getchannel("A")), np.asarray(mask))))
    return face


def qty_badge(qty: int, d: float, theme: Theme) -> Image.Image:
    """O selo da quantidade: um círculo escuro com o aro na cor do destaque e o número (como o do print do deck)."""
    s = Sprite(d, d)
    s.rrect([1, 1, d - 1, d - 1], d / 2, fill=theme.deep(245), outline=theme.gold(), width=max(2, d * 0.06))
    s.text((d / 2, d / 2 + d * 0.02), str(qty), "ExtraBold", d * 0.56, theme.white, anchor="mm")
    return s.done()


def price_pill(text: str, height: float, theme: Theme, usd: float | None) -> Image.Image:
    size = height * 0.6
    probe = Sprite(1, 1)
    w = probe.textlen(text, "Bold", size) + height * 0.9
    s = Sprite(w, height)
    s.rrect([0, 0, w, height], height / 2, fill=theme.deep(235))
    s.text((w / 2, height / 2 + height * 0.03), text, "Bold", size, theme.price(usd), anchor="mm")
    return s.done()


def _fit(s: Sprite, text: str, weight: str, size: float, width: float) -> float:
    """O maior tamanho de letra (até `size`) em que o texto cabe na largura."""
    while size > 12 and s.textlen(text, weight, size) > width:
        size *= 0.94
    return size


def _ellipsis(s: Sprite, text: str, weight: str, size: float, width: float) -> str:
    if s.textlen(text, weight, size) <= width:
        return text
    while text and s.textlen(text + "…", weight, size) > width:
        text = text[:-1]
    return text.rstrip() + "…"


def grid_layout(n: int, area_w: float, area_h: float, gap: float) -> tuple[int, int, float]:
    """Quantas colunas e linhas e a largura de cada carta para `n` cartas caberem no maior tamanho possível na área."""
    best = (1, n, 0.0)
    for cols in range(1, n + 1):
        rows = math.ceil(n / cols)
        w = min((area_w - gap * (cols - 1)) / cols, ((area_h - gap * (rows - 1)) / rows) / CARD_RATIO)
        if w > best[2]:
            best = (cols, rows, w)
    return best


# --- a imagem ------------------------------------------------------------------------------------


def _cover(img: Image.Image, size: tuple[int, int]) -> np.ndarray:
    """A imagem cobrindo o quadro inteiro (corta o que sobra, no meio), em RGB float32."""
    W, H = size
    img = img.convert("RGB")
    k = max(W / img.width, H / img.height)
    img = img.resize((max(W, round(img.width * k)), max(H, round(img.height * k))), Image.LANCZOS)
    x, y = (img.width - W) // 2, (img.height - H) // 2
    return np.asarray(img.crop((x, y, x + W, y + H)), np.float32)


def _veil(canvas: np.ndarray, theme: Theme, amount: float) -> np.ndarray:
    """Escurece (ou clareia, no painel claro) o fundo, para as cartas e os textos se destacarem dele."""
    base = np.array((231, 234, 243) if theme.light else (6, 9, 20), np.float32)
    return canvas * (1 - amount) + base * amount


def backdrop(size: tuple[int, int], game: str | None, theme: Theme, background: str | None, items: list[dict],
             photo: Path | None = None, top: bool = False) -> np.ndarray:
    """O fundo da imagem e do vídeo (RGB, float32), pelo `background` escolhido (veja `BACKGROUNDS`). Sem a imagem enviada
    ou sem a arte da carta, fica o padrão. `top`: a câmera em cima da mesa (o vídeo realista), e a Mesa é o playmat
    visto de cima."""
    W, H = size
    if background == "liso":
        return site_backdrop(size, game, theme, cards=0)
    if background == "mesa":
        return playmat_backdrop(size, game) if top else table_backdrop(size, game, theme)
    if background == "foto" and photo is not None and photo.exists():
        try:
            with Image.open(photo) as im:
                return _veil(_cover(ImageOps.exif_transpose(im), size), theme, 0.35)
        except OSError:
            pass
    if background == "carta":
        priced = [x for x in items if x["image"] is not None]
        if priced:
            best = max(priced, key=lambda x: x["price_usd"] or 0)["image"]
            art = best.crop((0, round(best.height * 0.08), best.width, round(best.height * 0.55)))  # a arte, sem o texto
            canvas = _cover(art, size)
            canvas = cv2.GaussianBlur(canvas, (0, 0), min(W, H) * 0.025)
            return _veil(canvas, theme, 0.5)
    return site_backdrop(size, game, theme, cards=BG_CARDS)


def render_image(items: list[dict], name: str, game: str | None, money: Money, theme: Theme, brand: bool,
                 day: str | None, bg: np.ndarray | None = None, noun: str = "do deck",
                 size: tuple[int, int] = IMAGE_SIZE) -> Image.Image:
    """A imagem do deck: o nome em cima, a grade das cartas com a quantidade e o preço, e o valor total no rodapé. `bg` é o
    fundo (o de `backdrop`, do tamanho `size`); `noun` diz de quem é o valor ("do deck", "da coleção")."""
    W, H = size
    if bg is None:
        bg = backdrop((W, H), game, theme, None, items)
    canvas = bg.clip(0, 255).astype(np.uint8)
    margin, top, foot = 40, 150, 226
    n_cards = sum(x["qty"] for x in items)
    head = Sprite(W, top)
    size = _fit(head, name, "ExtraBold", 58, W - 2 * margin)
    head.text((W / 2, 70), name, "ExtraBold", size, theme.white, anchor="mm")
    sub = f"{n_cards} {'carta' if n_cards == 1 else 'cartas'} · {len(items)} {'diferente' if len(items) == 1 else 'diferentes'}"
    if g := games.GAMES.get(game or ""):
        sub = f"{g.name} · {sub}"
    head.text((W / 2, 122), sub, "Medium", 28, theme.muted, anchor="mm")
    blend(canvas, np.asarray(head.done()), 0, 0)

    gap = 14
    area = (margin, top, W - margin, H - foot - 26)
    cols, rows, cw = grid_layout(len(items), area[2] - area[0], area[3] - area[1], gap)
    cw = math.floor(cw)
    ch = round(cw * CARD_RATIO)
    used_w = cols * cw + (cols - 1) * gap
    used_h = rows * ch + (rows - 1) * gap
    x0 = (W - used_w) / 2
    y0 = area[1] + (area[3] - area[1] - used_h) / 2
    shadow = max(3, round(cw * 0.05))
    badge_d = max(22, round(cw * 0.27))
    show_price = cw >= 120
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for k, item in enumerate(items):
        r, c = divmod(k, cols)
        last_row = r == rows - 1
        if last_row:  # a última linha incompleta fica no meio
            left = len(items) - r * cols
            x = (W - (left * cw + (left - 1) * gap)) / 2 + c * (cw + gap)
        else:
            x = x0 + c * (cw + gap)
        y = y0 + r * (ch + gap)
        face = card_face(item, cw, game)
        pad = shadow * 2
        framed = Image.new("RGBA", (cw + 2 * pad, ch + 2 * pad), (0, 0, 0, 0))
        framed.alpha_composite(face, (pad, pad))
        layer.alpha_composite(with_shadow(framed, shadow), (round(x) - pad, round(y) - pad))
        badge = qty_badge(item["qty"], badge_d, theme)
        layer.alpha_composite(badge, (round(x + cw - badge_d * 0.82), round(y - badge_d * 0.18)))
        if show_price and item["price_usd"] is not None:
            pill = price_pill(money.fmt(item["price_usd"]), max(22, round(cw * 0.16)), theme, item["price_usd"])
            layer.alpha_composite(pill, (round(x + (cw - pill.width) / 2), round(y + ch - pill.height - cw * 0.05)))
    blend(canvas, np.asarray(layer), 0, 0)

    total = _total(items)
    panel = Sprite(W - 2 * margin, foot - 30)
    pw, ph = panel.w, panel.h
    set_backdrop(bg if theme.glass else None)
    panel.body([0, 0, pw, ph], 34, theme, fill=theme.deep(238), outline=theme.gold(90), width=2)
    panel.text((40, 40), f"Valor {noun}", "SemiBold", 30, theme.muted, anchor="lm")
    value = money.fmt(total)
    panel.text((38, 100), value, "ExtraBold", _fit(panel, value, "ExtraBold", 76, pw - 330), theme.gold(), anchor="lm")
    if day:
        panel.text((40, ph - 30), f"Preço de mercado (TCGplayer) em {day[8:10]}/{day[5:7]}/{day[:4]}", "Medium", 21,
                   theme.muted, anchor="lm")
    logo = brand_logo(game) if brand else None
    if logo is not None:
        lw = 92
        logo = logo.resize((lw, round(logo.height * lw / logo.width)), Image.LANCZOS)
        panel.paste(logo, (pw - 40 - lw, ph / 2 - logo.height / 2 - 14))
        panel.text((pw - 34 - lw / 2 - 20, ph / 2 + logo.height / 2 + 6), "cardline.com.br", "SemiBold", 19, theme.muted, anchor="mt")
    sprite = panel.done(shadow=8)
    blend_scaled(canvas, sprite, W / 2, H - 30 - ph / 2 - 4, 1.0, 1.0)
    set_backdrop(None)
    return Image.fromarray(canvas)


def render_story(items: list[dict], name: str, game: str | None, money: Money, theme: Theme, brand: bool,
                 day: str | None, bg: np.ndarray, noun: str = "do deck") -> Image.Image:
    """A imagem em 9:16 (`STORY_SIZE`): a mesma da `render_image`, mais alta, desenhada entre as faixas de `STORY_SAFE` (os
    botões do Instagram ficam por cima delas) sobre o fundo inteiro, que continua sem emenda."""
    W, H = STORY_SIZE
    top, bottom = STORY_SAFE
    inner = render_image(items, name, game, money, theme, brand, day, bg[top:H - bottom].copy(), noun, (W, H - top - bottom))
    canvas = Image.fromarray(bg.clip(0, 255).astype(np.uint8))
    canvas.paste(inner, (0, top))
    return canvas


def format_of(options: dict) -> str:
    """A proporção da imagem: "stories" (9:16) só quando escolhida e a pipeline gera a imagem; o vídeo termina na de 3:4."""
    return "stories" if options.get("format") == "stories" and output_of(options) == "image" else "feed"


# --- o polegar -----------------------------------------------------------------------------------


def thumb_sprite(width: float = 150, length: float = 560) -> tuple[Image.Image, float]:
    """O polegar desenhado, apontando para cima (RGBA), e a altura da ponta dele no sprite. A pele tem o sombreado de um
    cilindro e a unha fica perto da ponta, como o polegar que empurra a carta da pilha."""
    pad = 24
    W, H = round(width + 2 * pad), round(length + pad)
    k = SS
    shape = Image.new("L", (W * k, H * k), 0)
    ImageDraw.Draw(shape).rounded_rectangle([pad * k, pad * k, (pad + width) * k, (H + width) * k], radius=width / 2 * k, fill=255)
    xs = (np.arange(W * k, dtype=np.float32) / k - pad - width / 2) / (width / 2)
    shade = np.sqrt(np.clip(1 - xs ** 2, 0, 1))  # o cilindro: claro no meio, escuro nas bordas
    light, dark = np.array((236, 186, 152), np.float32), np.array((170, 110, 82), np.float32)
    rgb = dark + (light - dark) * (0.25 + 0.75 * shade[None, :, None])
    yy = np.arange(H * k, dtype=np.float32)[:, None, None] / k
    rgb = rgb * (1 - 0.12 * np.clip((yy - pad) / length, 0, 1))  # um pouco mais escuro para baixo (sai do quadro)
    img = Image.fromarray(np.dstack([np.broadcast_to(rgb, (H * k, W * k, 3)).clip(0, 255).astype(np.uint8), np.asarray(shape)]), "RGBA")
    d = ImageDraw.Draw(img)
    nw, nh = width * 0.6, width * 0.78
    nx, ny = pad + (width - nw) / 2, pad + width * 0.1
    nail = Image.new("RGBA", img.size, (0, 0, 0, 0))
    nd = ImageDraw.Draw(nail)
    nd.rounded_rectangle([nx * k, ny * k, (nx + nw) * k, (ny + nh) * k], radius=nw * 0.42 * k, fill=(246, 206, 192, 255),
                         outline=(200, 140, 118, 255), width=max(1, round(2 * k)))
    nd.rounded_rectangle([(nx + nw * 0.18) * k, (ny + nh * 0.12) * k, (nx + nw * 0.36) * k, (ny + nh * 0.62) * k],
                         radius=nw * 0.1 * k, fill=(255, 240, 234, 150))  # o brilho da unha
    nd.arc([(nx - nw * 0.05) * k, (ny + nh * 0.72) * k, (nx + nw * 1.05) * k, (ny + nh * 1.05) * k], 20, 160,
           fill=(214, 156, 132, 255), width=max(1, round(2 * k)))  # a pele em volta da base da unha
    img.alpha_composite(nail)
    for j, yk in enumerate((1.55, 1.68)):  # as dobras da junta
        y = pad + width * yk
        d.arc([(pad + width * 0.22) * k, (y - width * 0.08) * k, (pad + width * 0.78) * k, (y + width * 0.08) * k], 200, 340,
              fill=(178, 120, 92, 160 - 40 * j), width=max(1, round(2.4 * k)))
    img = img.resize((W, H), Image.LANCZOS)
    return with_shadow(img, 9), pad


def posed_thumb(side: int) -> tuple[Image.Image, tuple[float, float]]:
    """O polegar já girado para o lado (`side` 1: vem de baixo, à direita, apontando para cima e para a esquerda; -1: o
    espelho) e onde fica a ponta, a partir do centro do sprite girado."""
    img, pad = thumb_sprite()
    angle = 32.0
    if side < 0:
        img = img.transpose(Image.FLIP_LEFT_RIGHT)
    a = math.radians(angle * side)
    dx, dy = 0.0, pad + 6 - img.height / 2  # a ponta, a partir do centro, antes de girar
    tip = (dx * math.cos(a) + dy * math.sin(a), -dx * math.sin(a) + dy * math.cos(a))
    return img.rotate(angle * side, resample=Image.BICUBIC, expand=True), tip


# --- o som ---------------------------------------------------------------------------------------


def swipe_sound(sr: int = audio.SR) -> np.ndarray:
    """O deslizar de uma carta: um chiado curto (ruído filtrado) que sobe e some, sintetizado aqui (sem arquivo de fora)."""
    n = int(0.24 * sr)
    rng = np.random.default_rng(7)
    noise = rng.standard_normal(n).astype(np.float32)
    spec = np.fft.rfft(noise)
    f = np.fft.rfftfreq(n, 1 / sr)
    spec *= np.exp(-((np.log(f + 1) - np.log(2600)) ** 2) / (2 * 0.55 ** 2))  # a faixa do papel raspando
    sound = np.fft.irfft(spec, n).astype(np.float32)
    t = np.arange(n, dtype=np.float32) / n
    env = np.minimum(t / 0.25, 1) * (1 - t) ** 2
    sound *= env
    return sound / (np.abs(sound).max() + 1e-9)


def soundtrack(swipes: list[float], ka_ching: float | None, duration: float, volume: float,
               samples: list[np.ndarray] | None = None) -> np.ndarray:
    """O som do vídeo desenhado: o deslizar de cada carta (os de verdade da filmagem base, `samples`, quando há; senão o
    sintetizado) e o "ka-ching" do total."""
    n = round(duration * audio.SR)
    track = np.zeros(n, np.float32)
    synth = swipe_sound() * SWIPE_VOLUME
    for j, t in enumerate(swipes):
        clip = samples[j % len(samples)] * SWIPE_VOLUME * 1.6 if samples else synth
        a = round(t * audio.SR)
        lo, hi = max(0, a), min(n, a + len(clip))
        if lo < hi:
            track[lo:hi] += clip[lo - a:hi - a]
    if ka_ching is not None:
        track += audio.card_sounds([ka_ching], n, volume)
    return np.repeat(track[:, None], 2, axis=1)


# --- o vídeo -------------------------------------------------------------------------------------


class DeckVideo:
    """Os quadros do vídeo da pilha: o fundo, a pilha (as bordas das cartas que faltam), a carta de cima saindo com o
    polegar, o painel do topo com o total e, embaixo, o nome e o preço da carta."""

    def __init__(self, items: list[dict], name: str, game: str | None, money: Money, theme: Theme, brand: bool, image: Image.Image,
                 bg: np.ndarray | None = None, noun: str = "no deck"):
        self.items, self.name, self.game, self.money, self.theme, self.noun = items, name, game, money, theme, noun
        W, H = self.W, self.H = VIDEO_SIZE
        self.per = min(PER_CARD[1], max(PER_CARD[0], VIDEO_TARGET / max(1, len(items))))
        self.cw = 700
        self.ch = round(self.cw * CARD_RATIO)
        self.cx, self.cy = W / 2, 1000
        if bg is None:
            bg = backdrop((W, H), game, theme, None, items)
        self.bg = bg.clip(0, 255).astype(np.uint8)
        set_backdrop(self.bg.astype(np.float32) if theme.glass else None)
        self._setup()
        self.labels = [self._label(x) for x in items]
        self.header = self._header()
        self.brand = None
        if brand and (logo := brand_logo(game)) is not None:
            lw = 84
            self.brand = np.asarray(logo.resize((lw, round(logo.height * lw / logo.width)), Image.LANCZOS))
        fw = W - 80
        self.image = image.resize((fw, round(image.height * fw / image.width)), Image.LANCZOS).convert("RGBA")
        r = Image.new("L", self.image.size, 0)
        ImageDraw.Draw(r).rounded_rectangle([0, 0, self.image.width - 1, self.image.height - 1], radius=36, fill=255)
        self.image.putalpha(r)
        self.image = with_shadow_margin(self.image, 18)
        self.totals = np.cumsum([(x["price_usd"] or 0) * x["qty"] for x in items]).tolist()
        self._num_cache: dict = {}

    # as peças paradas

    def _setup(self) -> None:
        """O polegar, a carta (com a sombra, uma vez cada) e a borda da pilha."""
        self.thumbs = {s: posed_thumb(s) for s in (1, -1)}
        pad = 26
        self.faces = []
        for item in self.items:
            framed = Image.new("RGBA", (self.cw + 2 * pad, self.ch + 2 * pad), (0, 0, 0, 0))
            framed.alpha_composite(card_face(item, self.cw, self.game), (pad, pad))
            self.faces.append(with_shadow(framed, 14))
        self.edge = self._edge()

    def _edge(self) -> Image.Image:
        """A borda de uma carta da pilha, vista por baixo da de cima (o miolo branco do papel, com o contorno escuro)."""
        s = Sprite(self.cw, self.ch)
        s.rrect([0, 0, self.cw, self.ch], 0.048 * self.cw, fill=(214, 210, 200, 255), outline=(120, 112, 100, 255), width=2)
        return s.done()

    def _header(self) -> Image.Image:
        th, W = self.theme, self.W - 80
        s = Sprite(W, 190)
        s.body([0, 0, W, 190], 40, th, fill=th.deep(232), outline=th.gold(80), width=2)
        size = max(32, _fit(s, self.name, "ExtraBold", 46, W - 400))
        s.text((44, 62), _ellipsis(s, self.name, "ExtraBold", size, W - 400), "ExtraBold", size, th.white, anchor="lm")
        n = sum(x["qty"] for x in self.items)
        s.text((44, 128), f"{n} {'carta' if n == 1 else 'cartas'} {self.noun}", "Medium", 30, th.muted, anchor="lm")
        s.text((W - 44, 54), "Total", "SemiBold", 28, th.muted, anchor="rm")
        return s.done(shadow=8)

    def _label(self, item: dict) -> Image.Image:
        th, W = self.theme, self.W - 120
        s = Sprite(W, 170)
        s.body([0, 0, W, 170], 36, th, fill=th.deep(232), outline=th.gold(70), width=2)
        name = item["name"] + (f" · {item['version']}" if item.get("version") else "")
        s.text((W / 2, 56), _ellipsis(s, name, "Bold", 40, W - 70), "Bold", 40, th.white, anchor="mm")
        unit = item["price_usd"]
        line = f"{item['qty']}× {self.money.fmt(unit)}" if item["qty"] > 1 else self.money.fmt(unit)
        if item["qty"] > 1 and unit is not None:
            line += f" = {self.money.fmt(unit * item['qty'])}"
        s.text((W / 2, 118), line if unit is not None else f"{item['qty']}× · sem preço", "ExtraBold", 44,
               th.price((unit or 0) * item["qty"] if unit is not None else None), anchor="mm")
        return s.done(shadow=8)

    def _number(self, usd: float) -> np.ndarray:
        key = round(usd, 2)
        if key not in self._num_cache:
            s = Sprite(420, 80)
            text = self.money.fmt(usd)
            s.text((418, 40), text, "ExtraBold", _fit(s, text, "ExtraBold", 60, 410), self.theme.gold(), anchor="rm")
            self._num_cache = {key: np.asarray(s.done())}  # só o último: o total muda a cada carta
        return self._num_cache[key]

    # o tempo

    @property
    def start(self) -> float:
        return INTRO

    def leave_at(self, i: int) -> float:
        """Quando a carta `i` começa a sair (o polegar já chegou)."""
        return self.start + i * self.per + 0.5 * self.per

    @property
    def pile_end(self) -> float:
        return self.start + len(self.items) * self.per

    @property
    def duration(self) -> float:
        return self.pile_end + FINALE

    # o quadro

    def _pile(self, canvas: np.ndarray, below: int) -> None:
        """As cartas de baixo: `below` cartas debaixo da carta de cima (as bordas aparecem embaixo e à direita)."""
        layers = min(below, 14)
        for j in range(layers, 0, -1):
            blend(canvas, np.asarray(self.edge), round(self.cx - self.cw / 2 + j * 1.2), round(self.cy - self.ch / 2 + j * 3.2))

    def _face(self, canvas: np.ndarray, i: int, dx: float = 0, dy: float = 0, angle: float = 0) -> None:
        face = self.faces[i]
        if abs(angle) < 0.05:
            blend(canvas, np.asarray(face), round(self.cx + dx - face.width / 2), round(self.cy + dy - face.height / 2))
        else:
            blend_posed(canvas, face, self.cx + dx, self.cy + dy, 1.0, angle, 1.0)

    def frame(self, t: float, base_cache: dict) -> np.ndarray:
        n = len(self.items)
        i = min(n - 1, int(max(0.0, t - self.start) // self.per)) if t >= self.start else 0
        u = (t - self.start - i * self.per) / self.per if t >= self.start else -1.0
        side = 1 if i % 2 == 0 else -1
        if t >= self.pile_end:
            return self._finale(t - self.pile_end, base_cache)
        # o fundo com a pilha debaixo da carta de cima (e a seguinte já à vista), guardado por carta
        if base_cache.get("under") != i:
            under = self.bg.copy()
            self._pile(under, n - i - 1)
            if i + 1 < n:
                self._face(under, i + 1)
            base_cache["under"], base_cache["under_img"] = i, under
            rest = under.copy()
            self._face(rest, i)
            base_cache["rest_img"] = rest
        moving = u >= 0.5
        if not moving:
            canvas = base_cache["rest_img"].copy()
        else:
            canvas = base_cache["under_img"].copy()
            p = ease_in_out(clamp01((u - 0.5) / 0.42))
            dx = side * p * (self.W * 0.95)
            dy = -p * 70
            self._face(canvas, i, dx, dy, -side * 16 * p)
        # o polegar: chega na borda da carta, empurra e sai junto com ela
        if u >= 0.18:
            arrive = ease_out(clamp01((u - 0.18) / 0.3))
            p = ease_in_out(clamp01((u - 0.5) / 0.42))
            tip_x = self.cx + side * (self.cw * 0.30) + side * p * (self.W * 0.95)
            tip_y = self.cy + self.ch * 0.22 - p * 70
            img, (ox, oy) = self.thumbs[side]
            off = (1 - arrive) * 520
            cx, cy = tip_x - ox + side * off * 0.55, tip_y - oy + off
            fade = 1.0 - clamp01((u - 0.86) / 0.14)
            blend(canvas, np.asarray(img), round(cx - img.width / 2), round(cy - img.height / 2), fade)
        self._chrome(canvas, t, i, u)
        return canvas

    def _chrome(self, canvas: np.ndarray, t: float, i: int, u: float) -> None:
        """O painel do topo (com o total somando) e a etiqueta da carta de cima."""
        intro = ease_out_back(clamp01(t / 0.5))
        blend_scaled(canvas, self.header, self.W / 2, 64 + 95 + (1 - intro) * -60, 1.0, clamp01(t / 0.35))
        shown = 0.0
        if t >= self.start:
            before = self.totals[i - 1] if i else 0.0
            shown = before + (self.totals[i] - before) * ease_out(clamp01((u - 0.05) / 0.3))
        num = self._number(shown)
        blend(canvas, num, round(self.W - 40 - 44 - num.shape[1] + 2), 64 + 116 - num.shape[0] // 2)
        if t >= self.start:
            label = self.labels[i]
            k = clamp01(u / 0.12) * (1 - clamp01((u - 0.5) / 0.12))  # sai junto com a carta: a de baixo já aparece
            blend_scaled(canvas, label, self.W / 2, self.cy + self.ch / 2 + 140, 0.96 + 0.04 * k, k)
        if self.brand is not None:
            blend(canvas, self.brand, self.W - 40 - self.brand.shape[1], self.H - 40 - self.brand.shape[0], 0.85)

    def _finale(self, t: float, base_cache: dict) -> np.ndarray:
        if "end" not in base_cache:
            base_cache["end"] = self.bg.copy()
        canvas = base_cache["end"].copy()
        x = clamp01(t / 0.55)
        e = ease_out_back(x)
        blend_scaled(canvas, self.image, self.W / 2, self.H / 2 + (1 - e) * 80, 0.9 + 0.1 * e, clamp01(x * 1.5))
        return canvas


# --- o estilo realista ----------------------------------------------------------------------------
# Uma filmagem de verdade de uma pilha (a filmagem base, `plate.py`: um cadastro em pilha de quem administra o cardline),
# com as cartas da lista no lugar das filmadas: a mão, o polegar, o movimento, a luz, a câmera e o som são os da filmagem.
# Por cima, como a legenda dos Reels, o nome do deck e o total somando, e embaixo o nome e o preço de cada carta.

STYLES = ("desenho", "realista")


def table_backdrop(size: tuple[int, int], game: str | None, theme: Theme) -> np.ndarray:
    """A mesa (RGB, float32): o playmat embaixo, com a trama do tecido e a luz caindo no meio, e atrás o quarto desfocado
    (as luzes viram bolas de bokeh). Sintetizado aqui, sem foto de ninguém."""
    W, H = size
    rng = np.random.default_rng(11)
    from .overlay import GAME_COLORS, rgba

    colors = [np.array(rgba(c)[:3], np.float32) for c in GAME_COLORS.get(game or "lorcana", GAME_COLORS["lorcana"])]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    horizon = H * 0.36
    # o quarto: escuro e quente, com as luzes desfocadas
    room = np.empty((H, W, 3), np.float32)
    room[:] = (24, 20, 26)
    room += (np.clip(1 - yy / horizon, 0, 1)[..., None] * np.array((18, 14, 10), np.float32))
    bokeh = np.zeros((H, W), np.float32)
    tint = np.zeros((H, W, 3), np.float32)
    for _ in range(26):
        bx, by, br = rng.uniform(0, W), rng.uniform(0, horizon * 1.1), rng.uniform(26, 80)
        c = rng.choice([np.array((255, 196, 120), np.float32), np.array((255, 230, 190), np.float32), colors[rng.integers(len(colors))]])
        disc = np.clip((br - np.sqrt((xx - bx) ** 2 + (yy - by) ** 2)) / 6, 0, 1) * rng.uniform(0.10, 0.32)
        bokeh += disc
        tint += disc[..., None] * c
    room = room * (1 - np.clip(bokeh, 0, 0.8)[..., None]) + tint
    # o playmat: a cor do jogo bem escura, com a trama e a luz no meio, mais nítido perto da câmera
    mat = colors[1] * 0.22 + np.array((10, 10, 16), np.float32)
    weave = rng.standard_normal((H // 2, W // 2)).astype(np.float32)
    weave = cv2.resize(cv2.GaussianBlur(weave, (0, 0), 0.8), (W, H), interpolation=cv2.INTER_LINEAR) * 5
    light = np.exp(-(((xx - W * 0.5) / (W * 0.55)) ** 2 + ((yy - H * 0.58) / (H * 0.38)) ** 2))
    table = mat[None, None] * (0.55 + 0.75 * light[..., None]) + weave[..., None]
    # um arco do desenho do playmat (como os círculos dos tapetes), apagado
    ring = np.abs(np.sqrt(((xx - W * 0.5) / 1.0) ** 2 + ((yy - H * 0.95) / 0.55) ** 2) - W * 0.62)
    table += (np.clip(1 - ring / 5, 0, 1) * 0.35)[..., None] * (colors[0] * 0.6)
    k = np.clip((yy - horizon) / 60, 0, 1)[..., None]  # a beirada da mesa, suave
    canvas = room * (1 - k) + table * k
    far = cv2.GaussianBlur(canvas, (0, 0), 9)  # a profundidade: longe (em cima) desfocado, perto nítido
    d = np.clip((yy - horizon * 0.8) / (H * 0.5), 0, 1)[..., None]
    canvas = far * (1 - d) + canvas * d
    return np.clip(canvas, 0, 255)


def playmat_backdrop(size: tuple[int, int], game: str | None, seed: int = 11) -> np.ndarray:
    """O playmat visto de cima (RGB, float32), para o vídeo realista com a câmera em cima da pilha: o tecido escuro com a
    trama, um véu das cores do jogo e a luz vindo de cima à esquerda (como a das mãos do modelo). Sintetizado aqui."""
    W, H = size
    rng = np.random.default_rng(seed)
    from .overlay import GAME_COLORS, rgba

    colors = [np.array(rgba(c)[:3], np.float32) for c in GAME_COLORS.get(game or "lorcana", GAME_COLORS["lorcana"])]
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    base = np.array((17, 18, 26), np.float32) + colors[2] * 0.07
    tint = colors[0] * 0.10
    glow = np.exp(-(((xx - W * 0.2) / (W * 0.95)) ** 2 + ((yy - H * 0.15) / (H * 0.75)) ** 2))
    canvas = base * (0.7 + 0.55 * glow[..., None]) + tint * glow[..., None]
    # a trama do tecido: um ruído fino, um pouco esticado em cada direção (os fios)
    n1 = cv2.GaussianBlur(rng.standard_normal((H, W)).astype(np.float32), (0, 0), sigmaX=1.4, sigmaY=0.5)
    n2 = cv2.GaussianBlur(rng.standard_normal((H, W)).astype(np.float32), (0, 0), sigmaX=0.5, sigmaY=1.4)
    canvas += ((n1 + n2) * 3.2)[..., None]
    # manchas largas e suaves (o tecido não é liso) e a beirada mais escura
    blot = cv2.resize(rng.standard_normal((8, 5)).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    canvas *= (1 + 0.05 * blot)[..., None]
    vig = 1 - 0.32 * np.clip(np.sqrt(((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2) - 0.45, 0, 1)
    return np.clip(canvas * vig[..., None], 0, 255)


def _hex(c: str) -> tuple[int, int, int]:
    c = c.lstrip("#")
    return int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)


class PlateDeckVideo(DeckVideo):
    """Os quadros do estilo realista: a filmagem base com as cartas trocadas (`plate.Base.render`, na ordem do roteiro
    `plate.plan`), a legenda de cima e a etiqueta de cada carta. No fim, a imagem do deck sobre o último quadro desfocado."""

    def __init__(self, items: list[dict], name: str, game: str | None, money: Money, theme: Theme, brand: bool,
                 image: Image.Image, base, noun: str = "no deck", samples: list[np.ndarray] | None = None):
        from . import plate as plate_mod

        self.base = base
        self.samples = samples  # os sons de deslizar de outra filmagem, para a filmagem muda
        self.plan = plate_mod.plan(base.meta, len(items))
        W, H = VIDEO_SIZE
        super().__init__(items, name, game, money, theme, brand, image, np.zeros((H, W, 3), np.float32), noun)
        set_backdrop(None)  # o vidro dos painéis borra a própria filmagem atrás dele
        self.first: dict[int, int] = {}
        for k, e in enumerate(self.plan):
            self.first.setdefault(e["item"], k)
        self.per = self.pile_end / max(1, len(items))
        self.caption = self._caption()
        self._frames = None
        self._last: np.ndarray | None = None

    def _setup(self) -> None:
        from . import plate as plate_mod

        self.faces = [plate_mod.card_rgba(x["image"]) for x in self.items]
        self.edge = None
        self.thumbs = {}

    def _caption(self) -> Image.Image:
        """O nome do deck em cima, em letra grande com contorno, como a legenda dos Reels."""
        W = self.W - 80
        s = Sprite(W, 110)
        s.stroke = True
        size = max(40, _fit(s, self.name, "ExtraBold", 72, W - 20))
        s.text((W / 2, 56), _ellipsis(s, self.name, "ExtraBold", size, W - 20), "ExtraBold", size, self.theme.white, anchor="mm")
        return s.done(shadow=10)

    @property
    def start(self) -> float:
        return 0.0

    def leave_at(self, i: int) -> float:
        return self.first.get(i + 1, len(self.plan)) / FPS

    @property
    def pile_end(self) -> float:
        return len(self.plan) / FPS

    def frame(self, t: float, base_cache: dict) -> np.ndarray:
        if t >= self.pile_end:
            if "end" not in base_cache:
                last = self._last if self._last is not None else np.zeros((self.H, self.W, 3), np.uint8)
                base_cache["end"] = (cv2.GaussianBlur(last, (0, 0), 22).astype(np.float32) * 0.55).astype(np.uint8)
            return self._finale(t - self.pile_end, base_cache)
        if self._frames is None:
            self._frames = self.base.render(self.plan, self.faces)
        img = next(self._frames, None)
        if img is None:
            img = self._last
        self._last = img
        canvas = img.copy()
        k = min(len(self.plan) - 1, int(t * FPS))
        self._chrome_real(canvas, t, self.plan[k]["item"], k)
        return canvas

    def _chrome_real(self, canvas: np.ndarray, t: float, i: int, k: int) -> None:
        intro = ease_out_back(clamp01(t / 0.5))
        blend_scaled(canvas, self.caption, self.W / 2, 60 + 55 + (1 - intro) * -40, 1.0, clamp01(t / 0.35))
        since = (k - self.first.get(i, k)) / FPS
        before = self.totals[i - 1] if i else 0.0
        shown = before + (self.totals[i] - before) * ease_out(clamp01((since - 0.05) / 0.35))
        num = self._number(shown)
        blend(canvas, num, round(self.W / 2 + 210 - num.shape[1]), 170)
        label = self.labels[i]
        a = clamp01(since / 0.15)
        blend_scaled(canvas, label, self.W / 2, self.H - 250, 0.96 + 0.04 * a, a)
        if self.brand is not None:
            blend(canvas, self.brand, self.W - 40 - self.brand.shape[1], self.H - 40 - self.brand.shape[0], 0.85)

    def soundtrack(self, duration: float, volume: float) -> np.ndarray:
        """O som da filmagem (o deslizar de cada carta, de verdade) e o "ka-ching" do total no fim."""
        from . import plate as plate_mod

        n = round(duration * audio.SR)
        real = plate_mod.audio(self.base, self.plan, audio.SR)
        if not len(real) or np.abs(real).max() < 0.01:  # a filmagem muda (a gravação de tela): um deslizar em cada troca
            swipes = [i / FPS for i, e in enumerate(self.plan) if e.get("whip") and (i == 0 or not self.plan[i - 1].get("whip"))]
            return soundtrack(swipes, round(self.pile_end + 0.3, 3), duration, volume, self.samples)
        track = np.zeros(n, np.float32)
        track[:min(n, len(real))] += real[:n]
        track += audio.card_sounds([round(self.pile_end + 0.3, 3)], n, volume)
        return np.repeat(track[:, None], 2, axis=1)


class ChromaDeckVideo(PlateDeckVideo):
    """O estilo realista com um modelo em chroma key (`chroma.py`): as mãos do modelo tirando as cartas, sobre o fundo
    escolhido, com a sleeve da cor escolhida e a frente de cada carta da lista; por cima, a legenda, o total e a etiqueta
    de cada carta, como no realista da filmagem. O som é o deslizar de verdade (de uma filmagem base) em cada puxada."""

    PANELS = False  # o painel do topo e a etiqueta do desenho (em vez da legenda do realista)

    def __init__(self, items: list[dict], name: str, game: str | None, money: Money, theme: Theme, brand: bool,
                 image: Image.Image, model, table: np.ndarray, sleeve: tuple[int, int, int], noun: str = "no deck",
                 samples: list[np.ndarray] | None = None):
        from . import chroma

        self.model = model
        self.samples = samples
        self.sleeve = sleeve
        self.table = table.astype(np.float32)
        self.plan = chroma.plan(model.meta, len(items))
        for e in self.plan:
            e["item"] = e["top"]
        W, H = VIDEO_SIZE
        # o vidro dos painéis do desenho borra o fundo de verdade; no realista, eles ficam sobre o escuro
        DeckVideo.__init__(self, items, name, game, money, theme, brand, image,
                           self.table if self.PANELS else np.zeros((H, W, 3), np.float32), noun)
        set_backdrop(None)
        self.first: dict[int, int] = {}
        for k, e in enumerate(self.plan):
            self.first.setdefault(e["item"], k)
        self.per = self.pile_end / max(1, len(items))
        self.caption = self._caption()
        self._frames = None
        self._last: np.ndarray | None = None

    def leave_at(self, i: int) -> float:
        return next((k for k, e in enumerate(self.plan) if e.get("move") == i), len(self.plan)) / FPS

    def frame(self, t: float, base_cache: dict) -> np.ndarray:
        if t >= self.pile_end:
            if "end" not in base_cache:
                last = self._last if self._last is not None else np.zeros((self.H, self.W, 3), np.uint8)
                base_cache["end"] = (cv2.GaussianBlur(last, (0, 0), 22).astype(np.float32) * 0.55).astype(np.uint8)
            return self._finale(t - self.pile_end, base_cache)
        if self._frames is None:
            self._frames = self.model.render(self.plan, self.faces, self.sleeve, self.table)
        img = next(self._frames, None)
        if img is None:
            img = self._last
        self._last = img
        canvas = img.copy()
        k = min(len(self.plan) - 1, int(t * FPS))
        self._chrome_real(canvas, t, self.plan[k]["item"], k)
        return canvas

    def soundtrack(self, duration: float, volume: float) -> np.ndarray:
        """O deslizar de verdade no começo de cada puxada (a carta começa a andar) e o "ka-ching" do total."""
        starts = [k / FPS for k, e in enumerate(self.plan)
                  if e.get("move") is not None and (k == 0 or self.plan[k - 1].get("move") is None)]
        return soundtrack(starts, round(self.pile_end + 0.3, 3), duration, volume, self.samples)


class DrawnChromaDeckVideo(ChromaDeckVideo):
    """O estilo desenho com as mãos de um modelo de desenho animado (`chroma.py`, estilo "desenho"): as mãos tirando as
    cartas da lista (sem sleeve, com a borda das cartas na lateral da pilha) sobre o fundo do desenho, com o painel do
    topo (o nome e o total somando) e a etiqueta de cada carta embaixo da pilha, como no desenho de antes."""

    PANELS = True

    def __init__(self, items: list[dict], name: str, game: str | None, money: Money, theme: Theme, brand: bool,
                 image: Image.Image, model, table: np.ndarray, noun: str = "no deck", samples: list[np.ndarray] | None = None):
        super().__init__(items, name, game, money, theme, brand, image, model, table, (0, 0, 0), noun, samples)
        from . import chroma

        hgt = chroma.quad_size(model.pile)[1]
        bottom = float(model.pile[:, 1].max()) + hgt * chroma.STACK
        self.label_y = min(self.H - 120, bottom + 40 + 85)

    def _chrome_real(self, canvas: np.ndarray, t: float, i: int, k: int) -> None:
        intro = ease_out_back(clamp01(t / 0.5))
        blend_scaled(canvas, self.header, self.W / 2, 64 + 95 + (1 - intro) * -60, 1.0, clamp01(t / 0.35))
        since = (k - self.first.get(i, k)) / FPS
        before = self.totals[i - 1] if i else 0.0
        shown = before + (self.totals[i] - before) * ease_out(clamp01((since - 0.05) / 0.35))
        num = self._number(shown)
        blend(canvas, num, round(self.W - 40 - 44 - num.shape[1] + 2), 64 + 116 - num.shape[0] // 2)
        a = clamp01(since / 0.15)
        blend_scaled(canvas, self.labels[i], self.W / 2, self.label_y, 0.96 + 0.04 * a, a)
        if self.brand is not None:
            blend(canvas, self.brand, self.W - 40 - self.brand.shape[1], self.H - 40 - self.brand.shape[0], 0.85)


def drawn_model(settings: Settings, con, user_id: int | None) -> Path | None:
    """A pasta do modelo de desenho do estilo desenho (o mais novo que a conta pode usar), ou None sem nenhum."""
    from . import auth, chroma

    boss = auth.admin(con, settings, create=False)
    found = chroma.list_models(settings, admin=boss is not None and user_id == boss.id, style="desenho")
    return chroma.model_dir(settings, found[0]["id"]) if found else None


def video_models(settings: Settings, con, user_id: int | None = None) -> list[dict]:
    """Os modelos do vídeo realista que a conta `user_id` pode usar, o padrão primeiro: os em chroma key (as mãos de um
    vídeo feito com IA, do mais novo para o mais antigo) e depois as filmagens base (cadastros em pilha do
    administrador). Cada um: {"id", "name", "private", "kind" ("chroma" ou "filmagem")}; o "só para mim" só aparece para o
    administrador."""
    from . import auth, chroma
    from . import plate as plate_mod

    boss = auth.admin(con, settings, create=False)
    admin = boss is not None and user_id == boss.id
    out = [{"id": m["id"], "name": m["name"], "private": m["private"], "kind": "chroma"}
           for m in chroma.list_models(settings, admin=admin, style="realista")]
    out += [{"id": r["id"], "name": plate_mod.base_name(r), "private": bool(json.loads(r["options"] or "{}").get("base_private")),
             "kind": "filmagem"} for r in plate_mod.bases(settings, con, user_id)]
    return out


def template_id(value) -> str | int | None:
    """O modelo como vem da página: "m3" (chroma key) ou o número de uma filmagem base ("125" vira 125)."""
    if value in (None, "", 0):
        return None
    if isinstance(value, int):
        return value
    text = str(value).strip()
    return int(text) if text.isdigit() else text


def pick_model(settings: Settings, con, template, user_id: int | None) -> dict | None:
    """O modelo de uma exportação: o escolhido (`template`), se a conta ainda pode usá-lo, ou o padrão (o primeiro de
    `video_models`). {"kind": "chroma", "id"} ou {"kind": "filmagem", "run": a linha da pipeline}; None sem nenhum."""
    from . import plate as plate_mod

    choices = video_models(settings, con, user_id)
    want = template_id(template)
    got = next((m for m in choices if m["id"] == want), choices[0] if choices else None)
    if got is None:
        return None
    if got["kind"] == "chroma":
        return {"kind": "chroma", "id": got["id"]}
    return {"kind": "filmagem", "run": plate_mod.pick(settings, con, got["id"], user_id)}


def with_shadow_margin(img: Image.Image, blur: float) -> Image.Image:
    pad = round(blur * 2)
    framed = Image.new("RGBA", (img.width + 2 * pad, img.height + 2 * pad), (0, 0, 0, 0))
    framed.alpha_composite(img, (pad, pad))
    return with_shadow(framed, blur)


def render_video(dv: DeckVideo, out: Path, progress, card_volume: float, samples: list[np.ndarray] | None = None) -> dict:
    """Grava o vídeo (`overlay.mp4`, com a capa e os tempos). `samples`: os sons de deslizar de verdade para o desenhado."""
    tmp = out.with_name(out.stem + ".imagem.part.mp4")
    # a filmagem tem o grão do sensor, que pesa no arquivo: um pouco mais de compressão (o olho não vê no celular)
    writer = VideoWriter(tmp, VIDEO_SIZE, FPS, crf=20 if isinstance(dv, PlateDeckVideo) else 18)
    frames = round(dv.duration * FPS)
    cache: dict = {}
    poster = None
    try:
        for k in range(frames):
            canvas = dv.frame(k / FPS, cache)
            writer.write(canvas)
            if k == round(0.7 * FPS):
                poster = canvas
            if k % 10 == 0:
                progress(0.1 + 0.85 * k / frames, f"Renderizando o vídeo ({k}/{frames} quadros)")
    finally:
        writer.close()
    progress(0.96, "Misturando o som")
    swipes = [round(dv.leave_at(i) + 0.05, 3) for i in range(len(dv.items))]
    ka_ching = round(dv.pile_end + 0.3, 3)
    track = out.with_name(out.stem + ".som.wav")
    try:
        sound = (dv.soundtrack(frames / FPS, card_volume) if isinstance(dv, PlateDeckVideo)
                 else soundtrack(swipes, ka_ching, frames / FPS, card_volume, samples))
        audio.write_wav(track, sound)
        mixed = out.with_suffix(".part.mp4")
        import subprocess

        subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-i", str(tmp), "-i", str(track), "-map", "0:v", "-map", "1:a",
                        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(mixed)],
                       check=True, capture_output=True)
        mixed.replace(out)
    finally:
        tmp.unlink(missing_ok=True)
        track.unlink(missing_ok=True)
    if poster is not None:
        image = Image.fromarray(poster)
        image.thumbnail((720, 720))
        image.save(out.with_suffix(".jpg"), quality=85)
    timing = {"intro": 0.0, "summary": round(dv.pile_end, 3), "end": round(frames / FPS, 3), "per_card": round(dv.per, 3),
              "sounds": [ka_ching], "deck": True}
    out.with_suffix(".json").write_text(json.dumps(timing))
    return timing


PHOTO_MAX_BYTES = 15 * 1024 * 1024


def read_photo(data: bytes) -> Image.Image:
    """Abre a imagem de fundo enviada pela pessoa: girada pelo EXIF e sem ele (nem o lugar nem o aparelho da foto ficam
    guardados), com no máximo 2160 px no lado maior."""
    import io

    if not data:
        raise ValueError("Escolha a imagem de fundo.")
    if len(data) > PHOTO_MAX_BYTES:
        raise ValueError("Imagem grande demais (máximo 15 MB).")
    try:
        with Image.open(io.BytesIO(data)) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")
    except (OSError, ValueError, Image.DecompressionBombError):
        raise ValueError("Não deu para abrir a imagem: envie um JPEG, PNG ou WebP.") from None
    im.thumbnail((2160, 2160), Image.LANCZOS)
    return im


def write_photo(folder: Path, im: Image.Image) -> None:
    """Guarda a imagem de fundo como `fundo.jpg` na pasta da pipeline (só o dono abre o arquivo)."""
    tmp = folder / "fundo.part.jpg"
    im.save(tmp, "JPEG", quality=90)
    tmp.replace(folder / PHOTO_NAME)


def output_of(options: dict) -> str:
    """O que a pipeline gera: "image" ou "video" (as pipelines de antes da escolha geram os dois: "both")."""
    out = options.get("output")
    return out if out in OUTPUTS else "both"


def noun_of(scan: dict) -> tuple[str, str]:
    """De quem é o valor, pelo tipo da lista: ("do deck", "no deck") ou ("da coleção", "na coleção")."""
    if (scan.get("deck") or {}).get("kind") == "colecao":
        return "da coleção", "na coleção"
    return "do deck", "no deck"


def _large_art(settings: Settings, con, card_id: str) -> Image.Image | None:
    """A imagem grande da carta (a capa do carrossel mostra a arte em tamanho grande), guardada ao lado da do catálogo
    (`<id>.large<ext>`); sem rede ou sem o endereço, None (a capa usa a do catálogo)."""
    from . import lorcast, tcgdex
    from .catalog import download_converted
    from .index import image_path

    row = con.execute("SELECT * FROM cards WHERE id = ?", (card_id,)).fetchone()
    if row is None or not row["image_large"]:
        return None
    small = image_path(settings, row["set_code"], card_id)
    path = small.with_name(f"{small.stem}.large{small.suffix}")
    if not path.exists():
        try:
            (download_converted if tcgdex.is_backup(row["image_large"]) else lorcast.download)(row["image_large"], path)
        except OSError:
            return None
    try:
        return Image.open(path).convert("RGBA")
    except OSError:
        return None


def carousel_deck(settings: Settings, con, run, scan: dict, items: list[dict], name: str) -> "carousel.Deck":
    """O deck para o carrossel: o formato e a carta especial vêm da lista como ela está agora (o dono pode ter escolhido o
    Coconut depois de ler o deck), e o endereço do deck no cardline sai do @ do dono."""
    from . import carousel

    list_id = (scan.get("deck") or {}).get("list") or json.loads(run["options"]).get("list")
    lst = con.execute("SELECT * FROM lists WHERE id = ? AND user_id = ?", (list_id, run["user_id"])).fetchone() if list_id else None
    user = con.execute("SELECT handle FROM users WHERE id = ?", (run["user_id"],)).fetchone() if run["user_id"] else None
    handle = user["handle"] if user else None
    link = (f"{settings.public_url.rstrip('/')}/@{handle}#/colecao/listas/{list_id}" if handle and list_id and settings.public_url
            else None)
    bg = settings.data_dir / carousel.PAGE_BG.format(game=run["game"] or "lorcana")
    try:
        page_bg = Image.open(bg) if bg.exists() else None
    except OSError:
        page_bg = None
    return carousel.Deck(name, run["game"], items, lists_mod.deck_format(lst) if lst else None,
                         lists_mod.featured(lst) if lst else None, handle, link, page_bg)


def render_carousel(settings: Settings, con, run, folder: Path, scan: dict, items: list[dict], name: str, options: dict,
                    progress) -> str:
    """O carrossel: as páginas em PNG (`carrossel/01.png`…), o ZIP com todas e a capa em `deck.jpg` (a do feed)."""
    from . import carousel

    for old in ("overlay.mp4", "overlay.jpg", "overlay.json"):  # trocou do vídeo para o carrossel: o vídeo de antes sai
        (folder / old).unlink(missing_ok=True)
    opts = carousel.opts_of(options)
    deck = carousel_deck(settings, con, run, scan, items, name)
    cover = next((x for x in items if x["card_id"] == opts["cover"]), None) or next(
        x for x in items if x["card_id"] == carousel.featured_default(items))
    progress(0.05, "Baixando a arte da capa")
    cover["art"] = _large_art(settings, con, cover["card_id"])
    progress(0.15, "Montando as páginas")
    pages = carousel.render(deck, Theme.of(options.get("colors")), opts)
    progress(0.85, "Gravando as páginas")
    carousel.write(folder, pages)
    first = pages[0] if pages[0].width == carousel.BASE[0] else pages[0].resize(carousel.BASE, Image.LANCZOS)
    tmp = folder / "deck.part.jpg"
    first.save(tmp, quality=92)
    tmp.replace(folder / "deck.jpg")
    w, h = pages[0].size
    return f"{len(pages)} páginas ({w}×{h}) · {len(items)} cartas diferentes"


def render_deck(settings: Settings, con, run, folder: Path, money: Money, progress, brand: bool) -> str:
    """O passo "Gerar a imagem" (ou "o vídeo") da pipeline deck: `deck.jpg` e, com o vídeo, `overlay.mp4` (com a capa
    `overlay.jpg`). O vídeo termina na imagem, então ela sai sempre; só a escolhida aparece na página."""
    from .pipeline import opening_day

    scan = load_scan(folder)
    items = entries(settings, con, scan)
    if not items:
        raise RuntimeError("A lista não tem cartas: rode “Ler a lista” de novo.")
    options = json.loads(run["options"])
    output = output_of(options)
    theme = Theme.of(options.get("colors"))
    background = options.get("background")
    photo = folder / PHOTO_NAME
    noun, noun_in = noun_of(scan)
    name = (scan.get("deck") or {}).get("name") or run["video_name"] or "Deck"
    if output == "carousel":
        return render_carousel(settings, con, run, folder, scan, items, name, options, progress)
    from . import carousel

    carousel.remove(folder)  # trocou do carrossel para a imagem ou o vídeo: as páginas de antes saem
    progress(0.02, "Montando a imagem")
    if format_of(options) == "stories":
        image = render_story(items, name, run["game"], money, theme, brand, opening_day(run),
                             backdrop(STORY_SIZE, run["game"], theme, background, items, photo), noun)
    else:
        image = render_image(items, name, run["game"], money, theme, brand, opening_day(run),
                             backdrop(IMAGE_SIZE, run["game"], theme, background, items, photo), noun)
    tmp = folder / "deck.part.jpg"
    image.save(tmp, quality=92)
    tmp.replace(folder / "deck.jpg")
    total = _total(items)
    if output == "image":
        for old in ("overlay.mp4", "overlay.jpg", "overlay.json"):  # trocou do vídeo para a imagem: o vídeo de antes sai
            (folder / old).unlink(missing_ok=True)
        return f"deck.jpg pronta · {len(items)} cartas diferentes · total {money.fmt(total)}"
    from . import chroma
    from . import plate as plate_mod

    progress(0.08, "Preparando a pilha")
    samples = None
    if options.get("style") == "realista":  # as mãos de um modelo (ou uma filmagem de verdade) com as cartas da lista
        model = pick_model(settings, con, options.get("template"), run["user_id"])
        if model is None:
            raise RuntimeError("O vídeo realista precisa de um modelo: o administrador envia um (Admin) ou marca um "
                               "cadastro em pilha como filmagem base. Ou escolha o estilo desenho.")
        if model["kind"] == "chroma":
            where = chroma.model_dir(settings, model["id"])
            if not chroma.ready(where):
                chroma.prepare(where, lambda p, m="": progress(0.08 + 0.2 * p, f"Preparando o modelo (só na primeira vez): {m}"))
            table = backdrop(VIDEO_SIZE, run["game"], theme, background or "mesa", items, photo, top=True)
            try:
                dv = ChromaDeckVideo(items, name, run["game"], money, theme, brand, image, chroma.Model(where), table,
                                     chroma.hex_rgb(options.get("sleeve")), noun_in, plate_mod.swipe_samples(settings, con))
            except ValueError as e:  # o modelo não tem uma puxada que dê para usar
                raise RuntimeError(f"{e} Escolha outro modelo do vídeo realista ou o estilo desenho.") from e
        else:
            base_run = model["run"]
            if not plate_mod.ready(settings, base_run):
                plate_mod.analyze(settings, base_run, lambda p, m="": progress(0.08 + 0.25 * p, f"Preparando a filmagem base (só na primeira vez): {m}"))
            base = plate_mod.Base(settings, base_run)
            dv = PlateDeckVideo(items, name, run["game"], money, theme, brand, image, base, noun_in,
                                plate_mod.swipe_samples(settings, con, base_run["id"]) if base.meta.get("silent") else None)
    else:
        samples = plate_mod.swipe_samples(settings, con)  # o som de deslizar de verdade de uma filmagem base com som
        table = backdrop(VIDEO_SIZE, run["game"], theme, background, items, photo)
        dv = None
        where = drawn_model(settings, con, run["user_id"])
        if where is not None:  # as mãos de um desenho animado tirando as cartas
            try:
                if not chroma.ready(where):
                    chroma.prepare(where, lambda p, m="": progress(0.08 + 0.2 * p, f"Preparando as mãos (só na primeira vez): {m}"))
                dv = DrawnChromaDeckVideo(items, name, run["game"], money, theme, brand, image, chroma.Model(where), table,
                                          noun_in, samples)
            except (ValueError, LookupError) as e:  # o modelo não serve: o desenho de antes, com o polegar desenhado
                print(f"\n  o modelo de desenho {where.name} não serviu ({e}): o polegar desenhado", flush=True)
        if dv is None:
            dv = DeckVideo(items, name, run["game"], money, theme, brand, image, table, noun_in)
    try:
        meta = render_video(dv, folder / "overlay.mp4", progress, settings.card_sound_volume, samples)
    finally:
        set_backdrop(None)
    return f"overlay.mp4 pronto · {len(items)} cartas na pilha, {meta['end']:.0f}s · total {money.fmt(total)}"
