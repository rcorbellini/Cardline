"""Confere a barra da Rainha no navegador com uma reprise curta, sem conta nem servidor."""
from pathlib import Path

from playwright.sync_api import sync_playwright


def main():
    web = Path(__file__).resolve().parents[1] / "cardline/web"
    js = (web / "app.js").read_text()
    meter = js[js.index("const PET_BOSS_LAYERS"):js.index("function petAura")]
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        for width in (320, 390, 1200):
            page = browser.new_page(viewport={"width": width, "height": 650})
            page.set_content('<div id="hud"></div>')
            page.add_style_tag(path=web / "app.css")
            page.add_script_tag(content="""
                const PET={}, esc=s=>s, petBossPhase=k=>k>2/3?1:k>1/3?2:3, renderPet=()=>{};
                const boss={starts_at:'inicio',place:'vulcao',label:'Rainha das Doze',art:'a',hp_max:900};
            """ + meter)
            for hp, label, fill in [(900, '×9', 1), (850, '×9', .5), (600, '×6', 1),
                                    (250, '×3', .5), (10, 'Última barra', .1), (0, 'derrotada', 0)]:
                text, fraction = page.evaluate("""hp=>{
                    Object.assign(boss,{hp,down:hp===0,key:hp>600?'dragao':'kraken'});
                    hud.innerHTML=petBossBarHtml({scene:{boss}});
                    const line=hud.querySelector('.petbossline');
                    return [hud.innerText,line.lastChild.getBoundingClientRect().width/line.clientWidth];
                }""", hp)
                assert label in text and abs(fraction - fill) < .001, (width, text, fraction)
            page.close()
        browser.close()


if __name__ == "__main__":
    main()
