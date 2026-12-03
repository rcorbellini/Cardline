"""A vitrine dos desenhos do bichinho que moram na página (app.js), em PNG, ampliados e com o nome de cada um.

O petart.py tem a folha dele (scripts/bichinho_folha.py). O resto da arte (as cenas, os monstrinhos, os chefões, as
coisas do cenário, os itens do rancho, as comidas, o equipamento, os ícones e os mapas) é desenhado pelo app.js num
canvas: aqui a página do servidor de teste pinta cada desenho sozinho, parado (quadro 0), e o script monta a folha.
Desenho que dá erro aparece na saída de texto, com a mensagem.

    uv run python scripts/qa_server.py "$SCRATCH/qa" > "$SCRATCH/qa.log" 2>&1 &
    uv run -q --with playwright python scripts/bichinho_vitrine.py "$SCRATCH/qa" --parte monstros
    uv run -q --with playwright python scripts/bichinho_vitrine.py "$SCRATCH/qa" --parte cenas --largura 195
    uv run -q --with playwright python scripts/bichinho_vitrine.py "$SCRATCH/qa" --parte todas

As partes que andam, poderes (o poder de cada elemento) e combos (os 28 pares), saem em folha (um quadro por coluna) e em
GIF, a 24 quadros por segundo, como a camada dos efeitos.

As partes: cenas, salas (as salas das expedições, cada uma nas três variantes, sem ele), monstros, especies, chefoes, rainha (a Rainha das Doze com cada uma das 11 cabeças na frente, nas três fases), coisas, rancho, comidas, equipamento, icones, mapas, barracas (cada barraca da
feira nos níveis de 1 a 10, lado a lado) e obra (os quadros da animação de quando a barraca sobe). A cena sai sem os
bichinhos, o tempo e a noite: é o cenário parado, do jeito que a página guarda. O PNG se olha com a ferramenta de
leitura.
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import io
import sys
from pathlib import Path

from PIL import Image, ImageDraw
from playwright.async_api import async_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qa_shots import COOKIE, session  # noqa: E402

from cardline import petunique  # noqa: E402

PARTS = ("cenas", "salas", "monstros", "especies", "chefoes", "rainha", "coisas", "rancho", "comidas", "equipamento", "unicos", "icones", "mapas", "barracas", "obra",
         "poderes", "combos", "rastros", "emvolta")
ANIM = {"poderes": 32, "combos": 39, "rastros": 24, "emvolta": 24}  # os efeitos que andam: quantos quadros a 24 por segundo, como a camada dos efeitos (o poder dura 1,3 s; o combo, 1,6)
# o que a página pinta para cada parte: uma lista de {name, url} (ou {name, error})
PAINT = r"""
([part, W, fundo, uniq]) => {
  const ANIM_JS = { poderes: 32, combos: 39 };
  const out = [], els = ['brasa', 'mare', 'folha', 'raio', 'sombra', 'rocha'];
  const mk = (w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; };
  const add = (name, fn) => { try { const c = fn(); if (c) out.push({ name, url: c.toDataURL() }); } catch (e) { out.push({ name, error: String(e && e.message || e) }); } };
  const glyph = rows => { const c = mk(rows[0].length, rows.length), x = c.getContext('2d'); x.fillStyle = '#f4f4f4';
    rows.forEach((r, j) => [...r].forEach((ch, i) => { if (ch === '#') x.fillRect(i, j, 1, 1); })); return c; };
  if (part === 'emvolta') for (const key of Object.keys(PET_VEIL_FX)) for (let t = 0; t < 24; t++) add(`${key} ${t}`, () => {  // a aura e as asas em volta de um bichinho parado (a silhueta dá a escala)
    const D = 3, c = mk(60 * D, 44 * D), x = c.getContext('2d');
    x.setTransform(D, 0, 0, D, 0, 0); x.imageSmoothingEnabled = false;
    x.fillStyle = fundo === 'escuro' ? '#2a3a2a' : '#6f9c48'; x.fillRect(0, 0, 60, 44); petSnap(x);
    const px = 18, py = 14, top = py + 3;
    x.globalAlpha = .25; petDisc(x, '#000', px + 12, py + 23, 7, 1); x.globalAlpha = 1;
    PET_VEIL_FX[key](x, px + 12, py + 24, top, t, 'back');
    petPx(x, '#2a2430', px + 5, top, 14, 24 - 3); petPx(x, '#5a5068', px + 6, top + 1, 12, 24 - 5);
    PET_VEIL_FX[key](x, px + 12, py + 24, top, t, 'front');
    return c;
  });
  if (part === 'rastros') for (const key of Object.keys(PET_TRAIL_FX)) {  // o rastro andando: o bichinho (a sombra dele) atravessa o chão, na densidade 3 da cena
    const a = { sprite: { trail: key }, moving: true, flip: false };
    for (let t = 0; t < 24; t++) add(`${key} ${t}`, () => {
      const D = 3, c = mk(80 * D, 40 * D), x = c.getContext('2d');
      x.setTransform(D, 0, 0, D, 0, 0); x.imageSmoothingEnabled = false;
      x.fillStyle = fundo === 'escuro' ? '#2a3a2a' : '#6f9c48'; x.fillRect(0, 0, 80, 40);
      const px = 4 + t * 2, py = 12;
      petTrail(x, a, px, py, t);
      x.globalAlpha = .25; petDisc(x, '#000', px + 12, py + 23, 7, 1); x.globalAlpha = 1;
      petPx(x, '#2a2430', px + 6, py + 6, 12, 17); petPx(x, '#5a5068', px + 7, py + 7, 10, 15);  // o bichinho, só o volume (a escala)
      return c;
    });
  }
  if (part === 'cenas') for (const key of Object.keys(PET_SCENES)) add(key, () => {
    const c = mk(W, PET_H), x = c.getContext('2d'), s = PET_SCENES[key];
    PET.ground = null;
    x.drawImage(petGround(key, W), 0, 0);
    for (const o of petLayout(key, W).sort((a, b) => a.y - b.y)) {
      if (o.decor) PET_DECOR_ART[o.kind](x, o.x, o.y, null);
      else if (PET_LIVE.has(o.kind)) PET_PROPS[o.kind](x, o.x, o.y, s, o.r, 0);
      else x.drawImage(petPropCanvas(o.kind, key, s, o.r), o.x - 32, o.y - 60);
    }
    if (s.front) x.drawImage(petFront(key, W), 0, 0);
    return c;
  });
  if (part === 'salas') for (const [to, types] of Object.entries(PET_TRIP_TYPES)) for (const type of types) for (let v = 0; v < 3; v++)
    add(`${to}.${type} ${v}`, () => petTripStill(to, type, v, W, PET_TRIP_SEA.has(type) ? 1 + ((v + types.indexOf(type)) % 4) : 0));
  if (part === 'monstros') for (const kind of Object.keys(PET_MON)) for (const el of els) add(`${kind} ${el}`, () => petMonster(kind, el, '', 0));
  if (part === 'especies') for (const [place, kinds] of Object.entries(PET_SKINS)) for (const kind of Object.keys(kinds)) add(`${place}.${kind}`, () => petMonster(kind, 'rocha', '', 0, `${place}.${kind}`));
  if (part === 'chefoes') for (const key of Object.keys(PET_BOSS_ART)) add(key, () => petBossCv(key, 1, 0, 1, 1, false, false, 0));
  if (part === 'rainha') PET_QUEEN_FORMS.forEach((key, i) => {  // a Rainha das Doze com cada cabeça na frente, nas três fases (a de trás cansada a partir da 2), no tamanho do evento
    const next = [PET_QUEEN_FORMS[(i + 1) % 11], PET_QUEEN_FORMS[(i + 2) % 11]];
    for (const ph of [1, 2, 3]) add(`${key} ${ph}`, () => petQueenCv(key, next.map((k, j) => [k, j < ph - 1 ? 1 : 0]), 2, 0, ph, 1, false));
  });
  if (part === 'coisas') for (const kind of Object.keys(PET_PROPS)) add(kind, () => {
    const c = mk(64, 64); PET_PROPS[kind](c.getContext('2d'), 32, 60, PET_SCENES.rancho, .35, 0); return c; });
  if (part === 'rancho') for (const key of Object.keys(PET_DECOR_ART)) add(key, () => {
    const c = mk(40, 40); PET_DECOR_ART[key](c.getContext('2d'), 20, 37, null); return c; });
  if (part === 'comidas') for (const key of Object.keys(PET_FOODS)) add(key, () => petFoodCanvas(key));
  if (part === 'equipamento') for (const [kind, shapes] of Object.entries(PET_GEAR_ART)) shapes.forEach((draw, i) => add(`${kind} ${i}`, () => {
    const c = mk(12, 12); draw(c.getContext('2d'), ['#7a4e1a', '#c8902e', '#f2d27a', '#3ac0f0']); return c; }));
  if (part === 'unicos') for (const u of uniq) add(u.key, () => {  // os únicos como no baú: os vinte em 24×24 (um único novo sem desenho cai no 12×12 ampliado)
    const c = mk(24, 24), x = c.getContext('2d');
    if (PET_UNIQ_ART[u.key]) { x.drawImage(petUniqCanvas(u.key), 0, 0); return c; }
    const s = mk(12, 12), sx = s.getContext('2d'), mark = PET_UNIQ_MARK[u.element];
    PET_GEAR_ART[u.kind][u.shape](sx, u.colors);
    mark.forEach((row, y) => [...row].forEach((ch, i) => { if (ch === '#') { petPx(sx, u.colors[0], 8 + i - 1, y); petPx(sx, u.colors[3], 8 + i, y); } }));
    x.imageSmoothingEnabled = false; x.drawImage(s, 0, 0, 24, 24); return c;
  });
  if (part === 'icones') {
    for (const [k, rows] of Object.entries(PET_ICONS)) add(`menu ${k}`, () => glyph(rows));
    for (const [k, rows] of Object.entries(PET_SKILL_ICONS)) add(`talento ${k}`, () => glyph(rows));
  }
  if (part === 'mapas') { add('o vale', () => petMapPaint(W)); add('a fronteira', () => petMap2Paint(W)); }
  const stall = (draw) => { const c = mk(64, 60); draw(c.getContext('2d')); return c; };
  if (part === 'barracas') for (const key of ['quitanda', 'boticario', 'ferreiro', 'atelie']) for (let lv = 1; lv <= 10; lv++)
    add(`${key} ${lv}`, () => stall(c => petStall(c, 32, 56, key, 0, lv)));
  if (part === 'obra') for (const [key, from] of [['quitanda', 7], ['boticario', 2], ['ferreiro', 2], ['atelie', 2]]) for (let k = 0; k < PET_BUILD_LEN; k += 3)
    add(`${key} ${from}>${from + 1} q${k}`, () => stall(c => petStallBuild(c, 32, 56, key, k, { from, to: from + 1, k })));
  if (part in ANIM_JS) {  // cada quadro do efeito, a 8 por segundo, num chão de grama com dois monstrinhos de escala
    const F = ANIM_JS[part], rows = part === 'poderes' ? ['neutro', ...els].map(e => [e, e]) : [];
    if (part === 'combos') { const o = PET_COMBO_ORDER; for (let i = 0; i < o.length; i++) for (let j = i; j < o.length; j++) rows.push([o[i] + '+' + o[j], o[i], o[j]]); }
    for (const [name, e1, e2] of rows) for (let k = 0; k < F; k++) add(`${name} ${k}`, () => {
      const c = mk(120, 100), x = c.getContext('2d');
      const night = fundo === 'escuro';  // de noite: o céu e o chão escuros, onde a luz do efeito aparece
      if (night) { x.fillStyle = '#141626'; x.fillRect(0, 0, 120, 62); }
      x.fillStyle = night ? '#2a3a2a' : '#5f8a3e'; x.fillRect(0, 62, 120, 38); x.fillStyle = night ? '#34463a' : '#6f9c48'; x.fillRect(0, 62, 120, 2);
      x.drawImage(petMonster('gosma', 'rocha', '', 0), 60 - 30 - 14, 84 - 26); x.drawImage(petMonster('gosma', 'rocha', '', 0), 60 + 28 - 14, 80 - 26);
      if (part === 'poderes') petPowerFx(e1)(x, 60, 84, k / (F - 1), k / 3 | 0, 1, null, e1 === 'raio' ? [[88, 80]] : []);
      else petComboFx(x, 60, 84, k / (F - 1), k / 3 | 0, e1, e2, 1.3);
      return c;
    });
  }
  return out;
}
"""
BIG = {"cenas", "mapas", "salas"}  # as partes de desenho largo: uma por linha (as salas, três por linha: as variantes)
GROUNDS = {"neutro": (32, 36, 44), "claro": (244, 244, 244), "grama": (124, 179, 66), "escuro": (12, 14, 20), "feira": (205, 182, 138)}
STALLS = {"barracas", "obra"}  # as barracas da feira: dez colunas (um nível ou um quadro da obra em cada), no chão da feira


def compose(items: list[tuple[str, Image.Image]], scale: int, cols: int, ground: tuple[int, int, int]) -> Image.Image:
    cw = max(im.width for _, im in items) * scale
    ch = max(im.height for _, im in items) * scale
    label, gap = 14, 4
    rows = (len(items) + cols - 1) // cols
    out = Image.new("RGB", (cols * (cw + gap) + gap, rows * (ch + label + gap) + gap), (12, 14, 20))
    draw = ImageDraw.Draw(out)
    for i, (name, im) in enumerate(items):
        x, y = gap + (i % cols) * (cw + gap), gap + (i // cols) * (ch + label + gap)
        cell = Image.new("RGBA", (cw, ch), ground + (255,))
        big = im.resize((im.width * scale, im.height * scale), Image.NEAREST)
        cell.alpha_composite(big, ((cw - big.width) // 2, ch - big.height))  # o pé embaixo, no meio
        out.paste(cell.convert("RGB"), (x, y))
        draw.text((x + 2, y + ch + 1), name[: max(6, cw // 6)], fill=(240, 240, 240))
    return out


def save_anim(items: list[tuple[str, Image.Image]], frames: int, base: Path, scale: int) -> None:
    """O efeito que anda: a folha (uma linha por efeito, um quadro em cada três) e o GIF a 24 quadros por segundo."""
    ground = GROUNDS["escuro"]
    compose([it for i, it in enumerate(items) if i % frames % 3 == 0], scale, (frames + 2) // 3, ground).save(f"{base}.png")
    rows = [items[i : i + frames] for i in range(0, len(items), frames)]
    cols = 4 if len(rows) <= 8 else 7
    shots = [compose([(r[k][0].rsplit(" ", 1)[0], r[k][1]) for r in rows], 2, cols, ground) for k in range(frames)]
    shots[0].save(f"{base}.gif", save_all=True, append_images=shots[1:], duration=42, loop=0)
    print(f"{base}.png", f"{base}.gif", f"({len(rows)} efeitos, {frames} quadros)")


# os únicos do petunique, para a parte "unicos" (a página só recebe os do baú de quem joga)
UNIQ = [{"key": k, "kind": u["kind"], "shape": u["shape"], "colors": list(u["colors"]), "element": u["element"], "novo": k in petunique.NEW}
        for k, u in petunique.UNIQUES.items()]


async def run(a) -> None:
    token, url = session(a.root, a.conta)
    out = a.saida or a.root / "vitrine"
    out.mkdir(parents=True, exist_ok=True)
    parts = PARTS if a.parte == "todas" else (a.parte,)
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(channel="chrome", headless=True)
        ctx = await browser.new_context()
        await ctx.add_cookies([{"name": COOKIE, "value": token, "url": url}])
        page = await ctx.new_page()
        page.on("pageerror", lambda e: print("erro de JavaScript:", e))
        await page.goto(url + "/")
        await page.wait_for_function("typeof PET_SCENES !== 'undefined'")
        for part in parts:
            got = await page.evaluate(PAINT, [part, a.largura, a.fundo, UNIQ])
            items = []
            for it in got:
                if "error" in it:
                    print(f"{part} / {it['name']}: {it['error']}")
                    continue
                items.append((it["name"], Image.open(io.BytesIO(base64.b64decode(it["url"].split(",", 1)[1]))).convert("RGBA")))
            if not items:
                print(f"{part}: nada para mostrar")
                continue
            if part in ("rastros", "emvolta"):  # a folha (um quadro em cada dois) e o GIF a 8 quadros por segundo, o ritmo da cena
                base = out / f"vitrine-{part}"
                compose([it for i, it in enumerate(items) if i % 24 % 3 == 0], 1, 8, GROUNDS["escuro"]).save(f"{base}.png")
                rows = [items[i : i + 24] for i in range(0, len(items), 24)]
                shots = [compose([(r[k][0].rsplit(" ", 1)[0], r[k][1]) for r in rows], 1, 4, GROUNDS["escuro"]) for k in range(24)]
                shots[0].save(f"{base}.gif", save_all=True, append_images=shots[1:], duration=125, loop=0)
                print(f"{base}.png", f"{base}.gif")
                continue
            if part in ANIM:  # a folha com cada quadro na linha, e o GIF com todos andando juntos
                save_anim(items, ANIM[part], out / f"vitrine-{part}{'-noite' if a.fundo == 'escuro' else ''}", a.escala or 3)
                continue
            scale = a.escala or (2 if part in BIG else 3 if part == "rainha" else 4 if part in ("chefoes", "coisas") else 6 if part in ("comidas", "equipamento", "icones") else 4)
            cols = 4 if part == "unicos" else 3 if part in ("salas", "rainha") else 1 if part in BIG else 10 if part in STALLS else 6
            ground = GROUNDS["feira" if part in STALLS and a.fundo == "neutro" else a.fundo]
            path = out / f"vitrine-{part}.png"
            compose(items, scale, cols, ground).save(path)
            print(path, f"({len(items)} desenhos)")
        await browser.close()


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("root", type=Path, help="pasta do servidor de teste ou da cópia")
    p.add_argument("--parte", default="monstros", choices=PARTS + ("todas",))
    p.add_argument("--largura", type=int, default=195, help="a largura da cena e do mapa, em pixels do desenho (390 px de tela ÷ 2)")
    p.add_argument("--escala", type=int, help="quantas vezes ampliar (o padrão depende da parte)")
    p.add_argument("--fundo", default="neutro", choices=tuple(GROUNDS))
    p.add_argument("--conta", default="boss")
    p.add_argument("--saida", type=Path, help="pasta das folhas (padrão: <pasta>/vitrine)")
    asyncio.run(run(p.parse_args()))


if __name__ == "__main__":
    main()
