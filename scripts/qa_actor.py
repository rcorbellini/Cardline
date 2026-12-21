"""Abre um ator no compositor real sem instalar o modelo no jogo."""

import argparse
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright
from qa_shots import COOKIE, session


def check(root, batch):
    token, url = session(root, "boss")
    with TemporaryDirectory() as stage, sync_playwright() as pw:
        dest = Path(stage) / "model"
        subprocess.run(
            ["node", Path(__file__).with_suffix(".mjs"), batch, dest], check=True
        )
        manifest = json.loads((dest / "manifest.json").read_text())
        clip = manifest["animations"]["power"]
        frame = manifest["frames"][clip["frames"][clip["releaseFrame"]]]
        x, y = frame["anchors"]["projectile"]
        dx = (x - manifest["origin"][0]) * 24 / manifest["frameSize"]
        dy = (y - manifest["origin"][1]) * 24 / manifest["frameSize"]
        browser = pw.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page()
        page.context.add_cookies([{"name": COOKIE, "value": token, "url": url}])
        page.route(
            "**/pets/qa-actor/*",
            lambda r: r.fulfill(path=dest / r.request.url.split("/")[-1]),
        )
        page.goto(url + "/#/inicio/bichinho", wait_until="domcontentloaded")
        page.wait_for_function("typeof petLayers !== 'undefined'")
        page.evaluate(
            """ms => {
          const sprite = {modular: {model:'qa-actor', gear:{}}};
          const cv = document.createElement('canvas');
          cv.width = cv.height = 72;
          const ctx = cv.getContext('2d');
          window.checkPose = () => {
            ctx.clearRect(0,0,72,72);
            if (!petLayers.draw(ctx,sprite,'power',ms,24,24,false,0,true)) return false;
            if (!ctx.getImageData(0,0,72,72).data.some(v => v)) return false;
            return [false,true].map(flip => petLayers.projectile(sprite,2,100,100,flip));
          };
        }""",
            clip["releaseFrame"] * manifest["frameDurationMs"],
        )
        points = page.wait_for_function("window.checkPose()").json_value()
        assert points == [[100 + dx, 100 + dy], [100 - dx, 100 + dy]], points
        print("Poder desenhado e origem conferida nos dois sentidos.", points)
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("batch", type=Path)
    args = parser.parse_args()
    check(args.root, args.batch)
