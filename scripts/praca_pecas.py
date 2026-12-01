"""Trata as peças da Praça que o dono mandou (o zip de 30/11/2026) para a grade de pixel da cena.

As peças foram geradas por IA: o "pixel" tem 1 a 2 px, borrado, e a transparência foi recortada pela cor do fundo.
Aqui cada uma vira pixel art de verdade, na escala da cena (um pixel do desenho = dois ou três do zip):
  1. corta a sobra transparente;
  2. reduz pelo divisor de cada peça, com a cor média só dos pixels opacos, e fica opaco quem cobre a maior parte;
  3. junta as cores parecidas (uma paleta de até 24 por peça), para tirar o borrado que vira ruído;
  4. tira os pixels soltos da borda (opaco sem nenhum vizinho opaco).

Uso: uv run python scripts/praca_pecas.py PASTA_DO_ZIP cardline/web/praca
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

# o nome no jogo ← o arquivo do zip e quanto ele encolhe (2 = metade). As peças do zip têm escalas diferentes entre si
# (o banco vinha com quase o dobro do bichinho): o divisor põe cada uma na proporção da cena, com o bichinho de 24 de altura
PECAS = {
    'arvore-verde': ('vegetation/tree_green.png', 2), 'arvore-rosa': ('vegetation/tree_pink.png', 2.1),
    'arvore-roxa': ('vegetation/tree_purple.png', 2), 'arvore-amarela': ('vegetation/tree_yellow.png', 2),
    'moita': ('vegetation/bush.png', 2.4), 'moita-flor': ('vegetation/bush_flowers.png', 2.4),
    'hortensia': ('vegetation/hydrangea.png', 2.4), 'flores': ('vegetation/flowers.png', 2.6),
    'flores-roxas': ('vegetation/flowers_purple.png', 2.6), 'capim': ('vegetation/grass.png', 2.4),
    'pedra': ('vegetation/rock.png', 2.8), 'pedra-musgo': ('vegetation/rock_moss.png', 2.8),
    'borboleta': ('vegetation/butterfly.png', 3),
    'fonte': ('center/fountain.png', 2.6), 'lago': ('center/pond.png', 2.4), 'rosa-dos-ventos': ('center/emblem.png', 2.8),
    'barraca': ('buildings/shop.png', 3.7), 'mural': ('buildings/board.png', 4.4), 'arco': ('buildings/arch.png', 2.6),
    'santuario': ('buildings/shrine.png', 3), 'ponte': ('buildings/bridge.png', 2.6),
    'banco': ('furniture/bench.png', 3.3), 'banco-flor': ('furniture/bench_flower.png', 3.3),
    'barril': ('furniture/barrel.png', 3), 'caixote': ('furniture/crate.png', 3),
    'lampiao': ('lighting/lamp.png', 2.8), 'lampiao-estandarte': ('lighting/lamp_banner.png', 2.8),
    'estandarte': ('lighting/banner.png', 3.4), 'portao': ('lighting/gate.png', 2.6), 'casas': ('background/houses.png', 3),
}


def treat(im: Image.Image, div: float, colors: int = 24) -> Image.Image:
    im = im.convert('RGBA')
    a = np.asarray(im).copy(); a[..., 3] = np.where(a[..., 3] > 128, 255, 0)  # a borda do recorte: ou é, ou não é
    im = Image.fromarray(a).crop(Image.fromarray(a[..., 3]).getbbox())
    size = (max(1, round(im.width / div)), max(1, round(im.height / div)))
    small = im.convert('RGBa').resize(size, Image.Resampling.BOX).convert('RGBA')  # a média só das cores opacas
    out = np.asarray(small).copy()
    keep = out[..., 3] >= 120
    q = Image.fromarray(out[..., :3]).quantize(colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).convert('RGB')
    out[..., :3] = np.asarray(q); out[..., 3] = keep * 255
    k = keep.astype(int); nb = sum(np.roll(np.roll(k, dy, 0), dx, 1) for dy in (-1, 0, 1) for dx in (-1, 0, 1)) - k
    out[(nb <= 1) & keep, 3] = 0  # os pixels soltos da borda
    keep = out[..., 3] > 0  # os fiapos do recorte: coluna ou linha de 1 px de largura, longe do desenho
    for x in range(out.shape[1]):
        col = keep[:, x]
        if col.sum() > 4 and not (keep[:, max(0, x - 1)] & col).any() and not (keep[:, min(out.shape[1] - 1, x + 1)] & col).any():
            out[:, x, 3] = 0
    im = Image.fromarray(out)
    return im.crop(im.getchannel('A').getbbox())


def main(src: Path, dst: Path):
    dst.mkdir(parents=True, exist_ok=True)
    for name, (f, div) in PECAS.items():
        im = treat(Image.open(src / f), div)
        im.save(dst / f'{name}.png', optimize=True)
        print(f'{name}: {im.size[0]}×{im.size[1]}')


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]))
