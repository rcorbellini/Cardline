"""Gera a marca do cardline para a página, a partir das artes em docs/marca/.

- `logos-por-jogo.png`: Magic, Lorcana e Pokémon (colunas), no tema escuro e no claro (linhas), cada um com o ícone
  em cima e o nome embaixo. Viram `web/brand/<jogo>-<tema>-icon.png` e `-word.png`, sem o fundo (o topo da página
  troca conforme o jogo e o tema).
- `icone.png`: o ícone geral (as cartas em leque). Vira o favicon, os ícones do app no celular (os "maskable", que
  o Android recorta no formato dele) e o badge das notificações (a silhueta branca, que o Android pinta).

    uv run python scripts/make_brand.py
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC, WEB = ROOT / "docs" / "marca", ROOT / "cardline" / "web"
GAMES, THEMES = ("magic", "lorcana", "pokemon"), ("dark", "light")
TILE = 512


def unbackground(rgb: np.ndarray, bg: np.ndarray, reach: float = 190) -> Image.Image:
    """Tira o fundo liso: a opacidade de cada pixel é o quanto ele se afasta do fundo, e a cor é desfeita da mistura
    com ele (as bordas suaves continuam suaves sobre qualquer fundo)."""
    diff = rgb - bg
    alpha = np.clip(np.abs(diff).max(axis=2) / reach, 0, 1)
    color = bg + diff / np.maximum(alpha, 1e-3)[..., None]
    rgba = np.dstack([np.clip(color, 0, 255), alpha * 255]).round().astype(np.uint8)
    rgba[alpha < 0.04] = 0
    return Image.fromarray(rgba, "RGBA")


def crop(im: Image.Image, pad: int = 4) -> Image.Image:
    x0, y0, x1, y1 = im.getchannel("A").point(lambda a: 255 if a > 10 else 0).getbbox()
    return im.crop((max(0, x0 - pad), max(0, y0 - pad), min(im.width, x1 + pad), min(im.height, y1 + pad)))


def fit(im: Image.Image, height: int) -> Image.Image:
    return im.resize((round(im.width * height / im.height), height), Image.LANCZOS)


def logos() -> None:
    sheet = np.asarray(Image.open(SRC / "logos-por-jogo.png").convert("RGB")).astype(float)
    out = WEB / "brand"
    out.mkdir(exist_ok=True)
    for row, theme in enumerate(THEMES):
        for col, game in enumerate(GAMES):
            tile = sheet[row * TILE + 10:(row + 1) * TILE - 10, col * TILE + 10:(col + 1) * TILE - 10]
            bg = np.median(tile[5:40, 5:40].reshape(-1, 3), axis=0)
            ink = np.abs(tile - bg).max(axis=2) > 30
            lines = np.where(ink.any(axis=1))[0]
            cut = next(lines[i] for i in range(len(lines) - 1) if lines[i + 1] - lines[i] > 8)  # o vão entre o ícone e o nome
            whole = unbackground(tile, bg, 190 if theme == "dark" else 170)
            icon = crop(whole.crop((0, 0, whole.width, cut + 2)))
            word = crop(whole.crop((0, cut + 2, whole.width, whole.height)))
            fit(icon, 96).save(out / f"{game}-{theme}-icon.png", optimize=True)  # 48 px no topo, em tela 2x
            fit(word, 56).save(out / f"{game}-{theme}-word.png", optimize=True)


def icons() -> None:
    art = Image.open(SRC / "icone.png").convert("RGB")
    rgb = np.asarray(art).astype(float)
    bg = np.median(rgb[5:60, 5:60].reshape(-1, 3), axis=0)
    clear = crop(unbackground(rgb, bg, 170), pad=6)
    side = max(clear.size)
    square = Image.new("RGBA", (side, side))
    square.alpha_composite(clear, ((side - clear.width) // 2, (side - clear.height) // 2))
    for size in (32, 64):
        square.resize((size, size), Image.LANCZOS).save(WEB / f"favicon-{size}.png", optimize=True)
    square.resize((48, 48), Image.LANCZOS).save(WEB / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    square.resize((256, 256), Image.LANCZOS).save(WEB / "brand" / "icon.png", optimize=True)  # a tela de entrada
    for size in (180, 192, 512):  # no celular: o fundo escuro da arte, com respiro para o recorte do sistema
        art.resize((size, size), Image.LANCZOS).save(WEB / f"icon-{size}.png", optimize=True)
    # "maskable" (manifesto): o Android recorta o ícone no formato dele (círculo, gota, quadrado arredondado). Sem
    # isso, ele encolhe o ícone dentro de um círculo branco. O fundo vai até a borda, e as cartas ficam na zona
    # segura, o círculo de 80% do meio: um quadrado de 60% cabe nele com folga.
    fill = tuple(int(v) for v in bg)
    for size in (192, 512):
        canvas = Image.new("RGBA", (size, size), fill + (255,))
        inner = round(size * 0.6)
        mark = square.resize((inner, inner), Image.LANCZOS)
        canvas.alpha_composite(mark, ((size - inner) // 2, (size - inner) // 2))
        canvas.convert("RGB").save(WEB / f"icon-maskable-{size}.png", optimize=True)
    alpha = np.asarray(square.getchannel("A"))
    badge = np.dstack([np.full(alpha.shape + (3,), 255, np.uint8), alpha])
    Image.fromarray(badge, "RGBA").resize((96, 96), Image.LANCZOS).save(WEB / "badge-96.png", optimize=True)


if __name__ == "__main__":
    logos()
    icons()
