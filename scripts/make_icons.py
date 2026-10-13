"""Gera os ícones do cardline para a tela de início e as notificações (cardline/web/icon-*.png e badge-96.png).

O mesmo desenho do favicon: o hexágono dourado com o C. O badge é só a silhueta branca (o Android pinta).

    uv run python scripts/make_icons.py
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WEB = Path(__file__).resolve().parent.parent / "cardline" / "web"
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
GOLD, INK, BG = (242, 193, 78, 255), (26, 20, 5, 255), (26, 20, 5, 255)


def hexagon(size: int, scale: float) -> list[tuple[float, float]]:
    c, r = size / 2, size / 2 * scale
    return [(c + r * math.cos(math.radians(90 + 60 * i)), c + r * math.sin(math.radians(90 + 60 * i))) for i in range(6)]


def icon(size: int, bg: tuple | None, fill: tuple, letter: tuple | None, scale: float) -> Image.Image:
    big = size * 4  # desenha grande e reduz: bordas lisas
    im = Image.new("RGBA", (big, big), bg or (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.polygon(hexagon(big, scale), fill=fill)
    if letter:
        font = ImageFont.truetype(FONT, int(big * scale * 0.62))
        d.text((big / 2, big / 2), "C", font=font, fill=letter, anchor="mm")
    else:  # badge: o C recortado do hexágono
        font = ImageFont.truetype(FONT, int(big * scale * 0.62))
        d.text((big / 2, big / 2), "C", font=font, fill=(0, 0, 0, 0), anchor="mm")
    return im.resize((size, size), Image.LANCZOS)


def main() -> None:
    for size in (192, 512):
        icon(size, BG, GOLD, INK, 0.78).save(WEB / f"icon-{size}.png")
    icon(96, None, (255, 255, 255, 255), None, 0.96).save(WEB / "badge-96.png")


if __name__ == "__main__":
    main()
