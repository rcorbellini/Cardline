"""Confere uma cena em seis telas no servidor de QA com o bichinho já no local."""

import argparse
from pathlib import Path

from playwright.sync_api import sync_playwright
from qa_shots import COOKIE, session

# Compara o cenário isolado, para os golpes e o relógio da defesa não falsearem a prova.
CHECK = """() => {
  const { scene, props, W } = PET.layout;
  const draw = (t, moving) => {
    const cv = document.createElement('canvas');
    cv.width = W * 2; cv.height = 600;
    const ctx = cv.getContext('2d');
    ctx.scale(2,2); ctx.imageSmoothingEnabled = false;
    scene.ground(ctx,t,moving);
    for (const o of props) if (o.obj) scene.draw(ctx,o,t,moving);
    return cv.toDataURL();
  };
  return {
    still: draw(3,false) === draw(9,false),
    live: draw(3,true) !== draw(9,true),
    fits: document.documentElement.scrollWidth <= innerWidth,
    canvas: PET_DRAW_ERR.size === 0,
    walk: scene.path({x:75,y:125},{x:15,y:105}).length > 0,
  };
}"""


# Na Praia, a rota até a espuma deve terminar nos dois contatos, sem atravessar a tela.
BATH = """() => {
  const tick = PET.tick, random = Math.random;
  const ponds = PET.layout.props.filter(p => p.kind === 'pond');
  try {
    return ponds.length === 2 && ponds.every((o, i) => {
      const a = {x: 85, y: 140, habits: {acts: {agua: 1}}};
      // Força a escolha da margem e o banho só neste quadro de QA.
      const rolls = [0, .5, .5, (i+.5)/ponds.length, 0];
      Math.random = () => rolls.shift() ?? 0;
      petPlan(a, PET.layout.W);
      if (!a.plan.swim || a.plan.prop !== o) return false;
      for (let k=0; k<600 && a.plan.phase === 'go'; k++) {
        PET.tick++;
        petStep(a, PET.layout.W, true);
      }
      return a.plan.phase === 'do' && a.x === o.x-12 && a.y === o.y-24;
    });
  } finally { PET.tick = tick; Math.random = random; }
}"""


# No meio da viagem, a primeira bola cruza o topo do arco. Só depois vem a mancha.
INK = """() => {
  const cv = document.createElement('canvas');
  cv.width = 160; cv.height = 100;
  const c = cv.getContext('2d');
  const o = {key:'kraken', src:[20,60], s:1, k:petBossK('kraken')};
  const targets = [{x:120,y:60,m:[120,60],at:.5}];
  const alpha = (x,y) => c.getImageData(x,y,1,1).data[3];
  petBossMoveDraw(c,o,targets,.35,0,'air');
  const arc = alpha(70,50) && !alpha(120,60);
  c.clearRect(0,0,160,100);
  petBossMoveDraw(c,o,targets,.5,0,'air');
  return !!arc && !!alpha(120,60);
}"""


def run(root: Path, place: str):
    token, url = session(root, "boss")
    out = root / "scenes" / place
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        for width in (390, 320, 1200):
            for theme in ("light", "dark"):
                context = browser.new_context(
                    viewport={"width": width, "height": 970},
                    color_scheme=theme,
                    reduced_motion="reduce" if width == 320 else "no-preference",
                )
                context.add_cookies([{"name": COOKIE, "value": token, "url": url}])
                page = context.new_page()
                errors = []
                page.on("pageerror", lambda e, log=errors: log.append(str(e)))
                page.goto(url + "/#/inicio/bichinho", wait_until="domcontentloaded")
                page.wait_for_function(
                    "key => PET.layout?.key === key && !!PET.layout.scene",
                    arg=place,
                    timeout=15000,
                )
                result = page.evaluate(CHECK)
                if place == "praia" and width == 390:
                    result["bath"] = page.evaluate(BATH)
                    result["ink"] = page.evaluate(INK)
                page.locator("#pet-scene").screenshot(path=out / f"{width}-{theme}.png")
                assert all(result.values()) and not errors, (
                    width,
                    theme,
                    result,
                    errors,
                )
                print(width, theme, "ok")
                context.close()
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--place", default="bosque")
    opt = parser.parse_args()
    run(opt.root, opt.place)
