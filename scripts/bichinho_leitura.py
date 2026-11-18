"""A leitura do bichinho na cena: o quanto ele se destaca do lugar, medido em cada cena, de dia e de noite.

O problema que mede (a bíblia de arte, "Os problemas conhecidos", item 1): o bichinho é o herói, e na cena de verdade
ele some no chão e no fundo. Aqui a página do servidor de teste pinta a cena com o `petDraw` de verdade, põe o
bichinho em vários pontos do chão, e mede em cada quadro:

- **borda:** a diferença de cor (ΔE, no Lab) entre a beira dele e o vizinho de fora, a maior entre o contorno e o
  pixel logo para dentro (o contorno escuro some no chão escuro, e o corpo atrás dele ainda desenha a forma). É o que
  separa a silhueta do fundo. A mediana e a parte da borda que se funde (ΔE abaixo de 15: o olho não separa);
- **coberto:** a parte dele escondida por alguma coisa do cenário (a coisa que passa na frente);
- **ruído:** a diferença média entre vizinhos no fundo em volta dele (até 6 px): fundo cheio de pontilhado e de
  contraste esconde a silhueta mesmo com a borda boa.

    uv run python scripts/qa_server.py "$SCRATCH/qa" > "$SCRATCH/qa.log" 2>&1 &
    uv run -q --with playwright python scripts/bichinho_leitura.py "$SCRATCH/qa"
    uv run -q --with playwright python scripts/bichinho_leitura.py "$SCRATCH/qa" --cenas pico,gruta --noite --tempo

Sai a tabela por lugar (no texto) e a folha com o bichinho recortado em cada lugar e elemento, ampliado
(`<pasta>/leitura/leitura-dia.png`), para olhar com a ferramenta de leitura. O servidor de teste não tem bichinho:
o script choca um na conta de teste se precisar. Os sprites saem do petart.py (o mesmo desenho da página).
"""

from __future__ import annotations

import argparse
import asyncio
import base64
import io
import json
import sys
from datetime import datetime
from pathlib import Path
from statistics import mean, median

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from cardline import petart  # noqa: E402

ELEMENTS = ("brasa", "mare", "folha", "raio", "sombra", "rocha")
FUSED = 15  # ΔE abaixo disto, o olho não separa a borda do fundo
# os pontos do chão onde ele é posto: (x em fração da largura, y do alto do desenho)
SPOTS = [(fx, y) for y in (44, 56, 68, 80) for fx in (.2, .4, .6, .8)]
# o tempo típico de cada lugar, para a rodada com o tempo (--tempo)
WEATHER = {"pico": "neve", "geleira": "neve", "praia": "chuva", "bosque": "chuva", "pantano": "chuva", "vulcao": "calor",
           "dunas": "calor", "gruta": "nublado", "abismo": "tempestade"}

MEASURE = r"""
([sprites, scenes, spots, weather, full]) => {
  const d = S.pet, p = d.pet, cv = $('#pet-scene'), c = cv.getContext('2d', { willReadFrequently: true });
  const W = cv.width, H = PET_H;
  Object.assign(p, { trip: null, asleep: false });
  p.mood = { ...p.mood, pose: 'idle', express: null };
  p.needs = { ...p.needs, health: 100 };
  Object.assign(p.scene, { others: [], boss: null });
  Object.assign(PET, { def: null, fx: null, pose: null, pick: null, levelUp: null, xpPop: null, shake: null, flash: null, banner: null, stale: false, station: null });
  const lab = (r, g, b) => {  // sRGB -> Lab (D65)
    const f = v => { v /= 255; return v <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; };
    const R = f(r), G = f(g), B = f(b);
    const X = (R * .4124 + G * .3576 + B * .1805) / .95047, Y = R * .2126 + G * .7152 + B * .0722, Z = (R * .0193 + G * .1192 + B * .9505) / 1.08883;
    const g3 = t => t > .008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116;
    return [116 * g3(Y) - 16, 500 * (g3(X) - g3(Y)), 200 * (g3(Y) - g3(Z))];
  };
  const dE = (D, i, j) => { const a = lab(D[i], D[i + 1], D[i + 2]), b = lab(D[j], D[j + 1], D[j + 2]); return Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]); };
  const dE2 = (P, Q, o) => { const a = lab(P[o], P[o + 1], P[o + 2]), b = lab(Q[o], Q[o + 1], Q[o + 2]); return Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]); };
  const T = 5, out = [], crops = {};
  const render = (key, sp, x, y) => {
    PET.tick = T; PET.stale = false;
    PET.actors = new Map();
    if (sp) { p.trip = null; PET.actors.set('me', { id: 'me', me: true, sprite: sp, habits: {}, element: 'x', x, y, plan: null, wait: 1e9, flip: false, moving: false, asleep: false }); }
    else p.trip = { place: 'x' };
    petDraw();
    p.trip = null;
    return c.getImageData(0, 0, W, H).data;
  };
  for (const key of scenes) {
    p.scene.place = key; p.scene.weather = weather[key] ? { key: weather[key], label: weather[key] } : null;
    PET.layout = null; PET.ground = null;
    for (const [name, sp] of Object.entries(sprites)) {
      const fr = sp.frames.idle, frame = fr[Math.floor(T / 4) % fr.length];
      for (const [fx, y] of spots) {
        const x = Math.round(fx * W - 12);
        const A = render(key, sp, x, y);
        const shot = fx === .4 && y === 56 && name === full ? cv.toDataURL() : null;
        const B = render(key, null, x, y);
        const M = new Uint8Array(W * H), V = new Uint8Array(W * H);  // o desenho dele e o que dele se vê
        let n = 0, seen = 0;
        frame.forEach((row, j) => [...row].forEach((ch, i) => {
          const px = x + i, py = y + j;
          if (ch === '.' || px < 0 || py < 0 || px >= W || py >= H) return;
          const k = py * W + px; M[k] = 1; n++;
          const o = k * 4;
          if (dE2(A, B, o) >= 6) { V[k] = 1; seen++; }  // o que o olho separa da cena sem ele
        }));
        const edge = [], side = [], bad = [];
        for (let k = 0; k < W * H; k++) {
          if (!V[k]) continue;
          const px = k % W, py = (k / W) | 0;
          for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
            const qx = px + dx, qy = py + dy;
            if (qx < 0 || qy < 0 || qx >= W || qy >= H) continue;
            const q = qy * W + qx;
            if (M[q]) continue;
            // o contorno e o pixel logo para dentro: a silhueta se lê se um dos dois se separa do fundo (o contorno
            // escuro some no chão escuro, e o corpo logo atrás dele desenha a forma)
            const ix = px - dx, iy = py - dy, inner = ix >= 0 && iy >= 0 && ix < W && iy < H && V[iy * W + ix] ? dE(A, (iy * W + ix) * 4, q * 4) : 0;
            const v = Math.max(dE(A, k * 4, q * 4), inner);
            edge.push(v);
            if (dy !== 1) side.push(v);  // sem a borda de baixo (o pé em cima da sombra de contato)
            if (v < 15) bad.push(k);
          }
        }
        edge.sort((a, b) => a - b);
        let noise = 0, nn = 0;  // o fundo em volta (sem ele): até 6 px da silhueta
        for (let py = Math.max(0, y - 6); py < Math.min(H - 1, y + 30); py++) for (let px = Math.max(0, x - 6); px < Math.min(W - 1, x + 30); px++) {
          const k = py * W + px;
          if (M[k]) continue;
          noise += (dE(B, k * 4, (k + 1) * 4) + dE(B, k * 4, (k + W) * 4)) / 2; nn++;
        }
        out.push({ scene: key, sprite: name, fx, y, edge_med: edge.length ? edge[edge.length >> 1] : 0,
                   fused: edge.length ? edge.filter(v => v < 15).length / edge.length : 1, fused_side: side.length ? side.filter(v => v < 15).length / side.length : 1, hidden: n ? 1 - seen / n : 0, noise: nn ? noise / nn : 0 });
        if (shot) crops[`${key}|cena`] = shot;  // a cena inteira, para julgar a luz
        if (fx === .4 && y === 56) {  // o recorte para a folha: 44×36 em volta dele
          const cc = document.createElement('canvas'); cc.width = 44; cc.height = 36;
          const img = new ImageData(new Uint8ClampedArray(A), W, H), tmp = document.createElement('canvas'); tmp.width = W; tmp.height = H;
          tmp.getContext('2d').putImageData(img, 0, 0);
          cc.getContext('2d').drawImage(tmp, x - 10, y - 8, 44, 36, 0, 0, 44, 36);
          crops[`${key}|${name}`] = cc.toDataURL();
          const M2 = new Uint8ClampedArray(A);  // o mesmo recorte com a borda que se funde em magenta
          for (const k of bad) M2.set([255, 0, 255, 255], k * 4);
          tmp.getContext('2d').putImageData(new ImageData(M2, W, H), 0, 0);
          const cm = document.createElement('canvas'); cm.width = 44; cm.height = 36;
          cm.getContext('2d').drawImage(tmp, x - 10, y - 8, 44, 36, 0, 0, 44, 36);
          crops[`${key}|${name}|marca`] = cm.toDataURL();
        }
      }
    }
  }
  return { W, out, crops };
}
"""


def sprites(stage: str, seed: int, body: str | None) -> dict:
    """Um bichinho de cada elemento (a mesma semente e o mesmo corpo), mais o de dois elementos (raio e sombra)."""
    out = {el: petart.sprite(seed, el, stage, poses=("idle",), body=body) for el in ELEMENTS}
    out["raio+sombra"] = petart.sprite(seed, "raio", stage, poses=("idle",), body=body, element2="sombra")
    return out


async def run(a) -> None:
    from playwright.async_api import async_playwright  # aqui dentro: os testes rodam sem o navegador
    from qa_shots import COOKIE, session

    token, url = session(a.root, "boss")
    out = a.root / "leitura"
    out.mkdir(exist_ok=True)
    sp = sprites(a.fase, a.semente, a.corpo)
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(channel="chrome")
        for night in ([False, True] if a.noite else [False]):
            ctx = await browser.new_context(viewport={"width": a.largura, "height": 900}, device_scale_factor=1)
            await ctx.add_cookies([{"name": COOKIE, "value": token, "url": url}])
            page = await ctx.new_page()
            await page.clock.set_fixed_time(datetime(2026, 11, 18, 22 if night else 10, 0))
            await page.goto(f"{url}/#/inicio/bichinho")
            await page.wait_for_function("typeof S !== 'undefined' && S.pet !== undefined && S.pet !== null", timeout=20000)
            if not await page.evaluate("!!(S.pet && S.pet.pet)"):  # o servidor de teste não tem bichinho: choca um
                await page.evaluate("api('/api/pet', json({ name: 'Teste', run_id: null }))")
                await page.reload()
            await page.wait_for_function("typeof S !== 'undefined' && S.pet && S.pet.pet && document.querySelector('#pet-scene')", timeout=20000)
            scenes = a.cenas.split(",") if a.cenas else await page.evaluate("Object.keys(PET_SCENES)")
            if a.ajuste:  # para afinar: um trecho de JS rodado antes de medir (ex.: mudar a força da luz)
                await page.evaluate(a.ajuste)
            res = await page.evaluate(MEASURE, [sp, scenes, SPOTS, WEATHER if a.tempo else {}, a.inteira])
            await ctx.close()
            report(res, scenes, list(sp), out, "noite" if night else "dia", a.escala, a.marcar)
        await browser.close()


def report(res: dict, scenes: list[str], names: list[str], out: Path, tag: str, z: int, mark: bool = False) -> None:
    rows = res["out"]
    print(f"\n== {tag} (cena de {res['W']} px de largura; {len(SPOTS)} pontos por lugar)")
    print(f"{'lugar':10} {'borda':>6} {'funde':>6} {'sem o pé':>9} {'pior (sem o pé)':>18} {'coberto':>8} {'ruído':>6}")
    worst_all = []
    for key in scenes:
        r = [x for x in rows if x["scene"] == key]
        by = {n: mean(x["fused_side"] for x in r if x["sprite"] == n) for n in names}
        wn = max(by, key=by.get)
        worst_all.append(by[wn])
        print(f"{key:10} {median(x['edge_med'] for x in r):6.1f} {mean(x['fused'] for x in r) * 100:5.0f}% "
              f"{mean(x['fused_side'] for x in r) * 100:8.0f}% {wn:>13} {by[wn] * 100:3.0f}% "
              f"{max(x['hidden'] for x in r) * 100:7.0f}% {mean(x['noise'] for x in r):6.1f}")
    print(f"{'todos':10} {median(x['edge_med'] for x in rows):6.1f} {mean(x['fused'] for x in rows) * 100:5.0f}% "
          f"{mean(x['fused_side'] for x in rows) * 100:8.0f}%   pior lugar {max(worst_all) * 100:3.0f}%"
          f" {mean(x['hidden'] > .25 for x in rows) * 100:6.0f}%* {mean(x['noise'] for x in rows):6.1f}")
    print("* a parte dos pontos com mais de um quarto dele coberto")
    # a folha: uma linha por lugar, uma coluna por bichinho
    cw, ch, lab = 44 * z, 36 * z, 92
    sheet = Image.new("RGB", (lab + cw * len(names), 16 + ch * len(scenes)), "#14161c")
    draw = ImageDraw.Draw(sheet)
    for i, n in enumerate(names):
        draw.text((lab + i * cw + 4, 3), n, fill="#c8ccd6")
    for j, key in enumerate(scenes):
        draw.text((4, 16 + j * ch + ch // 2 - 6), key, fill="#c8ccd6")
        for i, n in enumerate(names):
            url = res["crops"].get(f"{key}|{n}|marca" if mark else f"{key}|{n}")
            if url:
                im = Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1]))).convert("RGB").resize((cw, ch), Image.NEAREST)
                sheet.paste(im, (lab + i * cw, 16 + j * ch))
    full = [res["crops"].get(f"{key}|cena") for key in scenes]  # as cenas inteiras, em duas colunas, ampliadas 2 vezes
    full = [Image.open(io.BytesIO(base64.b64decode(u.split(",", 1)[1]))).convert("RGB") for u in full if u]
    if full:
        fw, fh = full[0].width * 2, full[0].height * 2
        cols = 2
        grid = Image.new("RGB", (cols * (fw + 4), ((len(full) + cols - 1) // cols) * (fh + 4)), "#14161c")
        for i, im in enumerate(full):
            grid.paste(im.resize((fw, fh), Image.NEAREST), ((i % cols) * (fw + 4), (i // cols) * (fh + 4)))
        grid.save(out / f"leitura-cenas-{tag}.png")
    path = out / f"leitura-{tag}.png"
    sheet.save(path)
    (out / f"leitura-{tag}.json").write_text(json.dumps(rows))
    print(path)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("root", type=Path, help="a pasta do servidor de teste")
    p.add_argument("--cenas", help="os lugares, separados por vírgula (padrão: todos)")
    p.add_argument("--noite", action="store_true", help="mede também de noite (das 19h às 6h a cena escurece)")
    p.add_argument("--tempo", action="store_true", help="com o tempo típico de cada lugar (a neve no Pico, a chuva no Bosque)")
    p.add_argument("--fase", default="adulto", choices=list(petart.STAGE_SCALE))
    p.add_argument("--corpo", default="bipede", choices=list(petart.BODIES))
    p.add_argument("--semente", type=int, default=42)
    p.add_argument("--largura", type=int, default=390, help="a largura da página (390: o celular)")
    p.add_argument("--escala", type=int, default=3, help="a ampliação da folha")
    p.add_argument("--ajuste", help="JS rodado na página antes de medir, para comparar uma afinação sem mexer no app.js")
    p.add_argument("--inteira", default="raio+sombra", help="o bichinho das cenas inteiras (leitura-cenas-<dia|noite>.png)")
    p.add_argument("--marcar", action="store_true", help="na folha, a borda que se funde com o fundo em magenta")
    asyncio.run(run(p.parse_args()))


if __name__ == "__main__":
    main()
