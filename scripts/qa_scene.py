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
