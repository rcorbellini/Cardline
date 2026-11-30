"""Mede a composição do Taku em uma janela móvel no Chrome local, com os desenhos da Defesa."""
import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

from qa_shots import COOKIE, session


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pasta", type=Path, help="pasta usada pelo servidor de QA")
    args = parser.parse_args()
    token, url = session(args.pasta, "boss")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        page = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2, is_mobile=True, has_touch=True)
        page.context.add_cookies([{"name": COOKIE, "value": token, "url": url}])
        page.goto(url)
        result = page.evaluate("""async () => {
          const cv = document.createElement('canvas');
          cv.width = 390; cv.height = 660;
          document.body.appendChild(cv);
          const ctx = cv.getContext('2d');
          const base = {model:'taku', element2:null, gear:{}, skin:[]};
          const slots = ['elmo','amuleto','luvas','botas','lenco','oculos'];
          const cast = [null, 'comum', 'epico', 'lendario'].map(rarity => ({modular: rarity ? {
            ...base, element2:'sombra', gear:Object.fromEntries(slots.map(slot => [slot,{rarity}]))
          } : base}));
          const elapsed = [], costs = [], start = performance.now();
          while (!cast.every((s,i) => petLayers.draw(ctx,s,'attack',660,i*30,30,false,0,true))) {
            if (performance.now()-start > 15000) throw Error('O Taku demorou mais de 15 segundos para abrir.');
            await new Promise(r=>setTimeout(r,10));
          }
          const ready = performance.now()-start;
          let previous = performance.now();
          for (let k=0;k<240;k++) {
            await new Promise(requestAnimationFrame);
            const now=performance.now(); elapsed.push(now-previous); previous=now;
            ctx.clearRect(0,0,390,660);
            for (let i=0;i<12;i++) petLayers.draw(ctx,cast[i%cast.length],'attack',((k+i)%12)*110,22+i%4*90,65+Math.floor(i/4)*190,i%2,0,true);
            for (let i=0;i<20;i++) {
              const kind=['gosma','besouro','morcego','tatu'][i%4];
              ctx.drawImage(petMonster(kind,'brasa',null,k>>3&1),15+i%5*76,120+Math.floor(i/5)*128);
            }
            for (let i=0;i<40;i++) {
              const x=i%5*76,y=58+Math.floor(i/5)*75,phase=((i+k)%24)/24;
              PET_SHOT_FX.raio(ctx,x,y,x+60,y+48,phase,k,i%4===0);
            }
            costs.push(performance.now()-now);
          }
          const pct=xs=>[...xs].sort((a,b)=>a-b)[Math.floor(xs.length*.95)];
          return {quadros:elapsed.length,fps:1000*elapsed.length/elapsed.reduce((a,b)=>a+b),
            quadroP95Ms:pct(elapsed),desenhoP95Ms:pct(costs),primeiraComposicaoMs:ready,
            heapJSMiB:performance.memory?.usedJSHeapSize/1048576,
            bytesPNG:performance.getEntriesByType('resource').filter(r=>r.name.includes('/pets/')&&r.name.endsWith('.png'))
              .reduce((sum,r)=>sum+r.encodedBodySize,0)};
        }""")
        print(json.dumps(result, indent=2, ensure_ascii=False))
        browser.close()


if __name__ == "__main__":
    main()
