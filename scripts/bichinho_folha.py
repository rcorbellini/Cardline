"""A folha dos sprites do bichinho (petart.py) em PNG, ampliada, com a conferência automática de cada quadro.

É a ferramenta de olhar a arte do bichinho sem abrir a página: cada quadro de 24×24 sai ampliado num fundo da cena,
com o nome embaixo, e a saída de texto aponta os problemas que dá para medir. Olhe o PNG com a ferramenta de leitura.

    uv run python scripts/bichinho_folha.py "$SCRATCH/folha" --modo corpos             # os nove corpos × os elementos
    uv run python scripts/bichinho_folha.py "$SCRATCH/folha" --modo fases --elemento mare
    uv run python scripts/bichinho_folha.py "$SCRATCH/folha" --modo poses --semente 7 --corpo ave
    uv run python scripts/bichinho_folha.py "$SCRATCH/folha" --modo silhuetas          # o teste da silhueta
    uv run python scripts/bichinho_folha.py "$SCRATCH/folha" --modo sementes --corpo golem  # a variedade de uma espécie
    uv run python scripts/bichinho_folha.py "$SCRATCH/folha" --modo raridades --fundo vulcao
    uv run python scripts/bichinho_folha.py "$SCRATCH/folha" --modo regua              # as réguas das silhuetas e da beira

A conferência (em cada quadro):
- **solto:** pixel sem vizinho nenhum (nos quatro lados): vira sujeira quando a cena anda;
- **borda:** desenho na linha ou coluna da beira do quadro: o contorno corta, ou o próximo item não cabe;
- **cores:** quantas cores da paleta o quadro usa (o teto do 16 bits daqui é a paleta de petart.COLORS);
- **silhuetas parecidas:** dois corpos diferentes com mais de 80% da silhueta em comum (o corpo deixa de se ler de longe).

As réguas (`--modo regua`, 19/11/2026; o padrão está na bíblia de arte, seção 2): cada corpo pintado de preto em muitas
sementes e elementos, e cada silhueta vai para o molde (a média) do corpo mais parecido. Acertar o próprio corpo é a
silhueta se ler:
- **a forma:** a silhueta recortada no contorno e reduzida a 8×8 (a forma, sem o tamanho), em cada fase;
- **de relance:** a silhueta inteira reduzida a 6×6 (o que o olho pega de longe; no filhote, o corpo cabe em 2×2 blocos
  e a régua não vale);
- **a beira:** nenhum quadro (corpo, fase, semente, elemento, pose) encosta na linha ou na coluna da beira;
- **a raridade:** quanto cada estrela muda do comum (os pixels), se o corpo continua se lendo pela massa (a silhueta sem
  os traços finos, contra os moldes do comum) e quanto dois lendários se distinguem (contra dois comuns);
- **o equipamento:** quanto do miolo do bichinho (sem o contorno) o conjunto completo pinta de metal, e se o corpo
  continua se lendo pela massa debaixo dele.
"""

from __future__ import annotations

import argparse
import itertools
import sys
from pathlib import Path

import numpy as np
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
    img = Image.new("RGB", (len(rows[0]) * scale, len(rows) * scale), _rgb(ground))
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
    edge = len(rows[0]) - 1
    touch = sorted({side for r, c in m for side, hit in (("alto", r == 0), ("esquerda", c == 0), ("direita", c == edge)) if hit})
    if touch:
        out.append(f"{name}: encosta na borda ({', '.join(touch)})")
    return out


def _shape8(m: np.ndarray) -> np.ndarray:
    """A forma, sem o tamanho: a silhueta recortada no contorno, num quadrado do lado maior (o pé no chão, no meio),
    reduzida a 8×8."""
    rows, cols = np.where(m)
    r0, r1, c0, c1 = rows.min(), rows.max() + 1, cols.min(), cols.max() + 1
    side = max(r1 - r0, c1 - c0)
    sq = np.zeros((side, side), dtype=np.uint8)
    oy, ox = side - (r1 - r0), (side - (c1 - c0)) // 2
    sq[oy:, ox:ox + c1 - c0] = m[r0:r1, c0:c1] * 255
    return np.asarray(Image.fromarray(sq).resize((8, 8), Image.BOX), dtype=np.float32) / 255


def regua(stage: str, seeds: int = 40, glance: bool = False) -> dict[str, float]:
    """A parte das silhuetas de cada corpo que cai no molde do próprio corpo (a forma, ou de relance em 6×6)."""
    def shape(body: str, n: int) -> np.ndarray:
        rows = petart.frame(n * 7 + 3, ELEMENTS[n % len(ELEMENTS)], stage, None, "idle", 0, body=body)
        m = np.array([[ch != "." for ch in row] for row in rows])
        return m.reshape(6, 4, 6, 4).mean((1, 3)) if glance else _shape8(m)
    shapes = {b: np.array([shape(b, n) for n in range(seeds)]) for b in petart.BODIES}
    molds = {b: v.mean(0) for b, v in shapes.items()}
    names = list(petart.BODIES)
    out = {}
    for b, v in shapes.items():
        dist = np.stack([((v - molds[o]) ** 2).sum((1, 2)) for o in names], 1)
        out[b] = float((dist.argmin(1) == names.index(b)).mean())
    return out


def _core(m: np.ndarray) -> np.ndarray:
    """A massa do corpo: a silhueta sem os traços de 1 a 2 pixels (a abertura 3×3: erode e dilata), que o olho não
    toma por forma (o penacho, a antena, a ponta do chifre)."""
    pad = np.pad(m, 1)
    win = lambda a: [a[1 + dr:a.shape[0] - 1 + dr, 1 + dc:a.shape[1] - 1 + dc] for dr in (-1, 0, 1) for dc in (-1, 0, 1)]  # noqa: E731
    eroded = np.logical_and.reduce(win(pad))
    opened = np.logical_or.reduce(win(np.pad(eroded, 1)))
    return opened if opened.sum() > 20 else m


def _stand(rows: list[str], size: int = petart.GRAND_SIZE) -> list[str]:
    """O quadro no quadro do lendário, em pé no mesmo chão e no mesmo meio (como a página põe): para comparar o comum
    (24×24) com o lendário (32×32) pixel a pixel."""
    side = (size - len(rows[0])) // 2
    return ["." * size] * (size - len(rows)) + ["." * side + r + "." * (size - len(r) - side) for r in rows]


def _main(m: np.ndarray) -> np.ndarray:
    """A maior mancha ligada da silhueta (pelos quatro lados): o corpo, sem o que flutua solto (a carta do lendário)."""
    seen, best = np.zeros_like(m, bool), []
    for r0, c0 in zip(*np.nonzero(m)):
        if seen[r0, c0]:
            continue
        seen[r0, c0], todo, comp = True, [(r0, c0)], []
        while todo:
            r, c = todo.pop()
            comp.append((r, c))
            for rr, cc in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
                if 0 <= rr < m.shape[0] and 0 <= cc < m.shape[1] and m[rr, cc] and not seen[rr, cc]:
                    seen[rr, cc] = True
                    todo.append((rr, cc))
        best = max(best, comp, key=len)
    out = np.zeros_like(m, bool)
    out[tuple(np.array(best).T)] = True
    return out


def lendarios(stage: str = "adulto", seeds: int = 16) -> dict:
    """A régua do lendário (19/11/2026): a forma própria de cada corpo (a parte dos lendários de cada corpo que cai no
    molde dos lendários do mesmo corpo, pela massa e sem a carta solta), quanto ele é maior que o épico da mesma fase,
    e se todos trazem a carta (o canto dela: o brilho da joia com a borda de ouro em cima e do lado)."""
    def frame(n: int, body: str, rar: str) -> list[str]:
        return _stand(petart.frame(n * 7 + 3, ELEMENTS[n % 6], stage, None, "idle", 0, body=body, rarity=rar))
    mask = lambda rows: np.array([[ch != "." for ch in r] for r in rows])  # noqa: E731
    card = lambda f: any(f[r][c] == petart.ACC_L and f[r - 1][c] == f[r][c - 1] == petart.GLOW_L and f[r + 1][c] == petart.ACC  # noqa: E731
                         for r in range(1, len(f) - 1) for c in range(1, len(f) - 1))
    names = list(petart.BODIES)
    legs = {b: [frame(n, b, "lendario") for n in range(seeds)] for b in names}
    shapes = {b: [_shape8(_core(_main(mask(f)))) for f in v] for b, v in legs.items()}
    molds = {b: np.mean(v, 0) for b, v in shapes.items()}
    own = {b: float(np.mean([min(names, key=lambda o: ((s - molds[o]) ** 2).sum()) == b for s in v])) for b, v in shapes.items()}
    size = np.mean([mask(f).sum() / max(1, mask(frame(n, b, "epico")).sum()) for b in names for n, f in enumerate(legs[b][:6])])
    return {"forma": own, "maior": float(size), "carta": float(np.mean([card(f) for v in legs.values() for f in v]))}


def raridade(seeds: int = 24, stage: str = "adulto") -> dict:
    """A régua da raridade: por estrela, a parte dos pixels que muda do comum (mesma semente) e a parte dos corpos que
    ainda cai no molde do próprio corpo pela massa; e os pixels diferentes entre dois do mesmo corpo e elemento."""
    def look(n: int, el: str, body: str, rar: str) -> tuple[np.ndarray, np.ndarray]:
        sp = petart.sprite(n * 7 + 3, el, stage, poses=("idle",), body=body, rarity=rar)
        rows, pal = _stand(sp["frames"]["idle"][0]), sp["palette"]
        m = np.array([[ch != "." for ch in r] for r in rows])
        rgb = np.array([[_rgb(pal[int(ch, 36) - 1]) if ch != "." else (0, 0, 0) for ch in r] for r in rows], dtype=float)
        return m, rgb
    def changed(a, b) -> float:
        u = a[0] | b[0]
        return float((((a[0] != b[0]) | (np.abs(a[1] - b[1]).sum(2) > 60)) & u).sum() / max(1, u.sum()))
    names = list(petart.BODIES)
    base = {b: [look(n, ELEMENTS[n % 6], b, "comum") for n in range(seeds)] for b in names}
    molds = {b: np.array([_shape8(_core(x[0])) for x in v]).mean(0) for b, v in base.items()}
    out = {}
    for rar in RARITIES[1:]:
        px, hit = [], []
        for b in names:
            looks = [look(n, ELEMENTS[n % 6], b, rar) for n in range(seeds)]
            px += [changed(a, x) for a, x in zip(base[b], looks)]
            for x in looks:
                s = _shape8(_core(x[0]))
                hit.append(min(names, key=lambda o: ((s - molds[o]) ** 2).sum()) == b)
        out[rar] = {"pixels": float(np.mean(px)), "corpo": float(np.mean(hit))}
    for rar in ("comum", "lendario"):
        d = []
        for b in names:
            looks = [look(n * 3 + 1, ELEMENTS[0], b, rar) for n in range(6)]
            d += [changed(a, x) for a, x in itertools.combinations(looks, 2)]
        out["entre dois comuns" if rar == "comum" else "entre dois lendarios"] = float(np.mean(d))
    return out


def equipamento(seeds: int = 24, stage: str = "veterano", rarity: str = "epico") -> dict:
    """A régua do equipamento: com as seis peças da raridade dada (o desenho de cada uma sorteado), a parte do miolo que
    vira equipamento, por corpo, e a parte dos corpos que ainda cai no molde do próprio corpo pela massa."""
    import random
    kit = lambda n: {"kinds": [(k, random.Random(n).randrange(3), rarity) for k in petart.GEAR_KINDS], "rarity": rarity}  # noqa: E731
    frame = lambda n, b, g=None: petart.frame(n * 7 + 3, ELEMENTS[n % 6], stage, None, "idle", 0, body=b, gear=g)  # noqa: E731
    mask = lambda rows: np.array([[ch != "." for ch in r] for r in rows])  # noqa: E731
    names = list(petart.BODIES)
    molds = {b: np.array([_shape8(_core(mask(frame(n, b)))) for n in range(seeds)]).mean(0) for b in names}
    metal, hit = {}, []
    for b in names:
        px = []
        for n in range(seeds):
            rows = frame(n, b, kit(n))
            inner = [ch for r in rows for ch in r if ch not in ".1f"]  # o miolo: sem o contorno
            px.append(sum(ch in "ghij" for ch in inner) / len(inner))
            s = _shape8(_core(mask(rows)))
            hit.append(min(names, key=lambda o: ((s - molds[o]) ** 2).sum()) == b)
        metal[b] = float(np.mean(px))
    return {"metal": metal, "corpo": float(np.mean(hit))}


def beira(seeds: int = 60, poses: tuple[str, ...] = ("idle", "walk", "happy", "attack"), rarity: str = "comum") -> tuple[int, dict]:
    """Quantos quadros encostam na beira (o alto, a esquerda ou a direita), de cada corpo; e quantos quadros olhou."""
    hits: dict[str, int] = {}
    total = 0
    for body, stage, n, el, pose in itertools.product(petart.BODIES, petart.STAGE_SCALE, range(seeds), ELEMENTS, poses):
        for i in range(2 if pose in petart.TWO else 1):
            rows = petart.frame(n * 7 + 3, el, stage, None, pose, i, body=body, rarity=rarity)
            total += 1
            if rows[0].strip(".") or any(r[0] != "." or r[-1] != "." for r in rows):
                hits[body] = hits.get(body, 0) + 1
    return total, hits


def sheet(cells: list[tuple[str, Image.Image]], cols: int, scale: int) -> Image.Image:
    side, label = cells[0][1].width, 14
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
    if a.modo == "regua":  # as silhuetas de cada corpo nas quatro fases (a folha); as réguas vão no texto
        for body, st in itertools.product(petart.BODIES, petart.STAGE_SCALE):
            add(f"{body} {st}", a.semente, a.elemento, st, body)
        return items, len(petart.STAGE_SCALE)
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
    p.add_argument("--modo", default="corpos", choices=("corpos", "fases", "poses", "silhuetas", "sementes", "raridades", "regua"))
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
    if any(len(rows) > petart.SIZE for _, rows, _ in items):  # com o lendário (32×32), todos no quadro dele, no mesmo chão
        items = [(name, _stand(rows), pal) for name, rows, pal in items]
    silhouette = a.modo in ("silhuetas", "regua")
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
    if a.modo == "regua":
        for kind, stages in (("a forma (8×8)", tuple(petart.STAGE_SCALE)), ("de relance (6×6)", ("adulto", "veterano"))):
            for st in stages:
                acc = regua(st, glance=kind.startswith("de relance"))
                print(f"{kind}, {st}: {np.mean(list(acc.values())):.0%}  " + "  ".join(f"{b} {v:.0%}" for b, v in acc.items()))
        for rar in ("comum", "lendario"):
            total, hits = beira(seeds=60 if rar == "comum" else 12, rarity=rar)
            print(f"a beira, {rar}: {sum(hits.values())} de {total} quadros encostam" + (f" ({hits})" if hits else ""))
        rr = raridade()
        for rar in RARITIES[1:-1]:
            print(f"a raridade, {rar}: muda {rr[rar]['pixels']:.0%} dos pixels do comum; o corpo se lê pela massa em {rr[rar]['corpo']:.0%}")
        print(f"a raridade, lendario: muda {rr['lendario']['pixels']:.0%} dos pixels do comum (ele tem a forma dele, não a do comum)")
        for st in petart.STAGE_SCALE:
            lg = lendarios(st)
            print(f"o lendário, {st}: a forma própria se lê em {np.mean(list(lg['forma'].values())):.0%} ("
                  + " ".join(f"{b} {v:.0%}" for b, v in lg["forma"].items()) + f"); {lg['maior']:.2f} vezes o épico; "
                  f"a carta em {lg['carta']:.0%}")
        print(f"dois do mesmo corpo e elemento: comuns diferem em {rr['entre dois comuns']:.0%}, lendários em {rr['entre dois lendarios']:.0%}")
        for rar in ("raro", "epico", "lendario"):
            eq = equipamento(rarity=rar)
            print(f"as seis peças {rar}s pintam {min(eq['metal'].values()):.0%} a {max(eq['metal'].values()):.0%} do miolo;"
                  f" o corpo se lê debaixo delas em {eq['corpo']:.0%}")


if __name__ == "__main__":
    main()
