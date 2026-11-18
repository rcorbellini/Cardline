"""A folha dos sprites do bichinho (petart.py) em PNG, ampliada, com a conferência automática de cada quadro.

É a ferramenta de olhar a arte do bichinho sem abrir a página: cada quadro de 24×24 sai ampliado num fundo da cena,
com o nome embaixo, e a saída de texto aponta os problemas que dá para medir. Olhe o PNG com a ferramenta de leitura.

    uv run python scripts/bichinho_folha.py "$SCRATCH/folha" --modo corpos             # os nove corpos × os elementos
    uv run python scripts/bichinho_folha.py "$SCRATCH/folha" --modo fases --elemento mare
    uv run python scripts/bichinho_folha.py "$SCRATCH/folha" --modo poses --semente 7 --corpo ave
    uv run python scripts/bichinho_folha.py "$SCRATCH/folha" --modo silhuetas          # o teste da silhueta
    uv run python scripts/bichinho_folha.py "$SCRATCH/folha" --modo sementes --corpo golem  # a variedade de uma espécie
    uv run python scripts/bichinho_folha.py "$SCRATCH/folha" --modo raridades --fundo vulcao

A conferência (em cada quadro):
- **solto:** pixel sem vizinho nenhum (nos quatro lados): vira sujeira quando a cena anda;
- **borda:** desenho na linha ou coluna da beira do quadro: o contorno corta, ou o próximo item não cabe;
- **cores:** quantas cores da paleta o quadro usa (o teto do 16 bits daqui é a paleta de petart.COLORS);
- **silhuetas parecidas:** dois corpos diferentes com mais de 80% da silhueta em comum (o corpo deixa de se ler de longe).
"""

from __future__ import annotations

import argparse
import itertools
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from cardline import petart  # noqa: E402

ELEMENTS = ("brasa", "mare", "folha", "raio", "sombra", "rocha")
RARITIES = ("comum", "incomum", "raro", "epico", "lendario")
# o chão de alguns lugares (as mesmas cores de PET_SCENES no app.js): o bichinho tem de se ler em cima de todos
GROUNDS = {"rancho": "#7cb342", "praca": "#c9b98f", "vulcao": "#4e3c46", "praia": "#e6d29c", "bosque": "#4a6b32",
           "pico": "#e8f0f6", "gruta": "#3a3350", "neutro": "#20242c", "claro": "#f4f4f4"}
LABEL = (240, 240, 240)


def _rgb(hexa: str) -> tuple[int, int, int]:
    return int(hexa[1:3], 16), int(hexa[3:5], 16), int(hexa[5:7], 16)


def _cell(rows: list[str], pal: list[str], scale: int, ground: str, silhouette: bool = False) -> Image.Image:
    img = Image.new("RGB", (petart.SIZE * scale, petart.SIZE * scale), _rgb(ground))
    px = ImageDraw.Draw(img)
    for r, row in enumerate(rows):
        for c, ch in enumerate(row):
            if ch == ".":
                continue
            color = (0, 0, 0) if silhouette else _rgb(pal[int(ch, 36) - 1])
            px.rectangle((c * scale, r * scale, (c + 1) * scale - 1, (r + 1) * scale - 1), fill=color)
    return img


def _mask(rows: list[str]) -> set[tuple[int, int]]:
    return {(r, c) for r, row in enumerate(rows) for c, ch in enumerate(row) if ch != "."}


def check(name: str, rows: list[str]) -> list[str]:
    """Os problemas que dá para medir num quadro."""
    m, out = _mask(rows), []
    lonely = [(r, c) for r, c in m if not {(r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)} & m]
    if lonely:
        out.append(f"{name}: {len(lonely)} pixel(s) solto(s) em {sorted(lonely)[:4]}")
    edge = petart.SIZE - 1
    touch = sorted({side for r, c in m for side, hit in (("alto", r == 0), ("esquerda", c == 0), ("direita", c == edge)) if hit})
    if touch:
        out.append(f"{name}: encosta na borda ({', '.join(touch)})")
    return out


def sheet(cells: list[tuple[str, Image.Image]], cols: int, scale: int) -> Image.Image:
    side, label = petart.SIZE * scale, 14
    rows = (len(cells) + cols - 1) // cols
    out = Image.new("RGB", (cols * (side + 4) + 4, rows * (side + label + 4) + 4), (12, 14, 20))
    draw = ImageDraw.Draw(out)
    for i, (name, img) in enumerate(cells):
        x, y = 4 + (i % cols) * (side + 4), 4 + (i // cols) * (side + label + 4)
        out.paste(img, (x, y))
        draw.text((x + 2, y + side + 1), name[: side // 6], fill=LABEL)
    return out


def build(a) -> tuple[list[tuple[str, list[str], list[str]]], int]:
    """Os quadros do modo pedido: (nome, linhas, paleta) e quantas colunas."""
    look = dict(style=a.jeito, rarity=a.raridade, shiny=a.brilhante)
    items = []

    def add(name, seed, element, stage, body, pose="idle", index=0, **kw):
        sp = petart.sprite(seed, element, stage, a.forma, poses=(pose,), body=body, element2=a.elemento2, **(look | kw))
        frames = sp["frames"][pose]
        items.append((name, frames[min(index, len(frames) - 1)], sp["palette"]))

    if a.modo in ("corpos", "silhuetas"):
        for body, el in itertools.product(petart.BODIES, ELEMENTS):
            add(f"{body} {el}", a.semente, el, a.fase, body)
        return items, len(ELEMENTS)
    if a.modo == "fases":
        for body, st in itertools.product(petart.BODIES, petart.STAGE_SCALE):
            add(f"{body} {st}", a.semente, a.elemento, st, body)
        return items, len(petart.STAGE_SCALE)
    if a.modo == "poses":
        body = a.corpo or petart.body_of(a.semente, a.elemento)
        for pose in petart.POSES:
            for i in range(2 if pose in petart.TWO else 1):
                add(f"{pose} {i}", a.semente, a.elemento, a.fase, body, pose, i)
        return items, 6
    if a.modo == "sementes":
        body = a.corpo or "bolota"
        for seed in range(a.semente, a.semente + 24):
            add(f"{body} #{seed}", seed, a.elemento, a.fase, body)
        return items, 6
    if a.modo == "raridades":
        body = a.corpo or petart.body_of(a.semente, a.elemento)
        for rar, shiny in itertools.product(RARITIES, (False, True)):
            add(f"{rar}{' ✦' if shiny else ''}", a.semente, a.elemento, a.fase, body, rarity=rar, shiny=shiny)
        return items, 2
    raise SystemExit(f"modo desconhecido: {a.modo}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("saida", type=Path, help="a pasta do PNG (no scratchpad da sessão)")
    p.add_argument("--modo", default="corpos", choices=("corpos", "fases", "poses", "silhuetas", "sementes", "raridades"))
    p.add_argument("--semente", type=int, default=42)
    p.add_argument("--elemento", default="brasa", choices=ELEMENTS)
    p.add_argument("--elemento2", choices=ELEMENTS)
    p.add_argument("--fase", default="adulto", choices=tuple(petart.STAGE_SCALE))
    p.add_argument("--corpo", choices=tuple(petart.BODIES))
    p.add_argument("--forma", help="a forma do treino (forca, velocidade, destreza, inteligencia, defesa, vida)")
    p.add_argument("--jeito", help="a criação (mimado, disciplinado, selvagem, equilibrado...)")
    p.add_argument("--raridade", default="comum", choices=RARITIES)
    p.add_argument("--brilhante", action="store_true")
    p.add_argument("--fundo", default="neutro", choices=tuple(GROUNDS), help="o chão atrás de cada quadro")
    p.add_argument("--escala", type=int, default=4)
    a = p.parse_args()

    items, cols = build(a)
    silhouette = a.modo == "silhuetas"
    cells = [(name, _cell(rows, pal, a.escala, "#f4f4f4" if silhouette else GROUNDS[a.fundo], silhouette)) for name, rows, pal in items]
    a.saida.mkdir(parents=True, exist_ok=True)
    path = a.saida / f"folha-{a.modo}-{a.elemento}-{a.fase}.png"
    sheet(cells, cols, a.escala).save(path)
    print(path)

    problems = [msg for name, rows, _ in items for msg in check(name, rows)]
    used = [len(set("".join(rows)) - {"."}) for _, rows, _ in items]
    print(f"{len(items)} quadros; cores por quadro: {min(used)} a {max(used)} (a paleta tem {petart.COLORS})")
    if a.modo in ("corpos", "silhuetas"):  # o mesmo elemento, corpos diferentes: a silhueta tem de se distinguir
        masks = {name.split()[0]: _mask(rows) for name, rows, _ in items if name.endswith(f" {a.elemento}")}
        for (b1, m1), (b2, m2) in itertools.combinations(masks.items(), 2):
            iou = len(m1 & m2) / max(1, len(m1 | m2))
            if iou > .8:
                problems.append(f"silhuetas parecidas: {b1} e {b2} ({iou:.0%} em comum)")
    print("\n".join(problems) if problems else "nenhum problema medido")


if __name__ == "__main__":
    main()
