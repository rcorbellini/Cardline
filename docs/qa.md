# Conferir antes de entregar

Os testes automáticos (`uv run -q pytest -q`, convenções em `tests/CLAUDE.md`) cobrem o servidor, as pipelines e o
overlay. O que aparece na página, e como o vídeo fica, se confere olhando, com as receitas abaixo. Nenhuma delas
mexe no cardline de verdade.

Nos exemplos, `$SCRATCH` é uma pasta temporária, fora do projeto. Numa sessão do Claude Code, use o scratchpad
dela.

## Antes de cada commit

- [ ] `uv run -q pytest -q` passou inteiro.
- [ ] Mudou o `app.js`? A sintaxe confere
      (`node -e "new Function(require('fs').readFileSync('cardline/web/app.js','utf8'))"`) e a tela foi vista
      no navegador, no celular (390 px) e no computador, sem rolagem lateral.
- [ ] Mudou o desenho do vídeo? Confira um quadro de verdade e, quando é refatoração, a comparação pixel a pixel.
- [ ] Mudou o esquema do banco? Tem teste de migração (e o backup vai antes de reiniciar o servidor de verdade).
- [ ] Mudou o que é guardado ou mostrado a outras pessoas? A política de privacidade (e o termo, se for o caso)
      acompanha.
- [ ] O README descreve a novidade (seção da tela e, se for o caso, a tabela da API).
- [ ] Mudou o bichinho (rota, corpo, ação do `/api/pet/act`, número do boletim, regra que um programa precisa saber)? O
      contrato das automações acompanha: texto revisado em `cardline/petopenapi.py`, `VERSION` nova e
      `scripts/openapi_bichinho.py` rodado (`docs/operacao.md`, passo 1).
- [ ] Mudou uma regra do bichinho? O manual do jogador acompanha: `scripts/manual_bichinho.py --conferir`, a seção
      revisada em `cardline/petmanual.py`, `VERSION` nova e o `docs/manual-bichinho.md` gerado de novo.
- [ ] Nada de `data/` no `git status`.

## Servidor de teste

`scripts/qa_server.py` cria um cardline numa pasta à parte:

- duas contas: o administrador `@dono` e a conta grátis `@amiga`, que tem uma abertura liberada para os parceiros;
- os sets do banco de verdade, aberto só para leitura, e as cartas dos sets pedidos em `--cartas`;
- as pipelines ficam na fila e a cotação é fixa.

```bash
uv run python scripts/qa_server.py "$SCRATCH/qa" --cartas 10,pkm-sv03.5 > "$SCRATCH/qa.log" 2>&1 &
sleep 6; curl -s -o /dev/null -w "%{http_code}\n" http://127.0.0.1:8765/
# para parar (o $! é o PID do uv, não o do python):
kill $(ss -ltnp | grep 8765 | grep -o 'pid=[0-9]*' | cut -d= -f2)
```

- Mudou o código do servidor? Pare o servidor de teste e suba de novo. A página (`app.js`, `app.css`, `index.html`)
  é lida do disco a cada pedido.
- Para começar do zero, apague a pasta.
- Para simular uma pipeline concluída, mude o banco de teste:
  `UPDATE runs SET status = 'done'` e `UPDATE run_steps SET status = 'done'`.

## Playwright

```python
import asyncio, json, sys
from playwright.async_api import async_playwright

Q = sys.argv[1]  # a pasta do servidor de teste
T = json.load(open(f"{Q}/tokens.json"))
URL = "http://127.0.0.1:8765"


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(channel="chrome", headless=True)  # o Chrome do sistema
        for name, vp in (("celular", {"width": 390, "height": 860}), ("pc", {"width": 1100, "height": 900})):
            c = await b.new_context(viewport=vp)
            await c.add_cookies([{"name": "cardline_sessao", "value": T["boss"], "url": URL}])
            p = await c.new_page()
            p.on("dialog", lambda d: asyncio.ensure_future(d.accept()))  # confirm() e alert()
            await p.goto(URL + "/#/nova"); await p.wait_for_timeout(1500)
            print(name, "rola de lado:", await p.evaluate("document.documentElement.scrollWidth > innerWidth"))
            await p.screenshot(path=f"{Q}/nova-{name}.png")
            await c.close()
        await b.close()

asyncio.run(main())
```

Rode com `uv run -q --with playwright python script.py "$SCRATCH/qa"` e olhe as imagens (a ferramenta de leitura
de arquivos mostra PNG).

Para o caso comum (uma tela em 390, 320 e 1200 px, nos temas escuro e claro, com o aviso de rolagem lateral), use
o pronto:

```bash
uv run -q --with playwright python scripts/qa_shots.py "$SCRATCH/qa" "#/colecao?jogo=lorcana" --nome colecao
uv run -q --with playwright python scripts/qa_shots.py "$SCRATCH/qa" "#/colecao/lacrados" \
    --clicar "[data-sealed-open]" --rolar-ate "#sealed-chart" --nome selado   # um diálogo aberto e rolado
```

`--tabelas` abre os "Ver tabela", `--inteira` captura a página toda e `--conta friend` usa a conta grátis (para o
perfil de outra pessoa, a rota é `/@dono#/colecao`).

## Conferir com dados reais (cópia local)

O servidor de teste tem pouco dado, e certos problemas só aparecem com muito: a legenda com 25 vídeos, a tabela de
8 colunas, nomes longos. `scripts/qa_copia.py` sobe na porta 8766 uma cópia do banco de verdade (copiado pela API de
backup, com o original só para leitura), desarmada: as publicações programadas são apagadas, a fila vira "falhou" e
não há tokens das redes nem chave do push.

```bash
uv run python scripts/qa_copia.py "$SCRATCH/copia" > "$SCRATCH/copia.log" 2>&1 &
uv run -q --with playwright python scripts/qa_shots.py "$SCRATCH/copia" "#/estatisticas" --tabelas --inteira
kill $(ss -ltnp | grep 8766 | grep -o 'pid=[0-9]*' | cut -d= -f2); rm -rf "$SCRATCH/copia"
```

A cópia tem dados pessoais de todas as contas: só para olhar, nunca em testes nem textos, e a pasta é apagada no
fim. Ela não tem as pastas das pipelines nem as fotos de perfil, então o gasto das aberturas e os avatares ficam
vazios.

- Para mudar um `<input type="color">`: `p.evaluate` com `el.value = '#ffffff'` e
  `el.dispatchEvent(new Event('input', {bubbles: true}))`.
- Para enviar um vídeo: `p.set_input_files("#file", caminho)`. Gere o vídeo com o `ffmpeg_exe()`, como nos testes.
- Para achar o elemento que alarga a tela: percorra os elementos e compare o `getBoundingClientRect().right` de
  cada um com a largura do diálogo ou da janela. O culpado costuma ser um `input` numa linha flex, ou um item de
  grid sem `min-width: 0`.

## Gerar um vídeo de verdade sem mexer na produção

Para ver a capa, as cores ou o overlay num vídeo real, monte uma pasta de teste com:

- uma cópia do banco;
- links para o cache e para `runs/`, que só são lidos;
- o `cardline.toml`.

Depois chame o `overlay.render` com a saída nessa pasta:

```bash
R="$SCRATCH/render"; mkdir -p "$R/data"
uv run python -c "
import sqlite3
src = sqlite3.connect('file:data/cardline.db?mode=ro', uri=True); src.backup(sqlite3.connect('$R/data/cardline.db'))"
ln -sfn "$PWD/data/cache" "$R/data/cache"; ln -sfn "$PWD/runs" "$R/runs"; ln -sfn "$PWD/cardline.toml" "$R/cardline.toml"
```

```python
import json, sys
from pathlib import Path
from cardline.config import load_settings
from cardline.money import money_for
from cardline.overlay import render, timing

root = Path(sys.argv[1]); settings = load_settings(root)
scan = json.loads((root / "runs/u1/ID/scan.json").read_text())  # uma abertura que já existe (troque o ID)
out = root / "teste.mp4"
render(settings, scan, out, money_for(settings, "BRL"), lambda f, m=None: None, 9.0, 45.0, "BRL",
       colors={"panel": "#1B1035", "accent": "#FF4FA3", "text": "#FFFFFF"}, top_cards=True)
print(timing(out))
```

Para tirar quadros: `ffmpeg_exe() -ss 1.6 -i teste.mp4 -frames:v 1 quadro.png`. Junte vários lado a lado com o
Pillow para ver a animação de uma vez. Para mostrar ao dono, corte uns segundos
(`-t 6 -vf scale=540:-2 -crf 24 -an`) e mande o arquivo.

## Comparação pixel a pixel (refatorar o desenho sem mudar o vídeo)

Desenhe os mesmos sprites e quadros com o código novo e com o antigo (`git stash`) e compare:

```bash
uv run python desenha.py novo.npz            # salva quadros: np.savez_compressed(saida, *quadros)
git stash -q && uv run python desenha.py antigo.npz; git stash pop -q
uv run python -c "
import numpy as np
a, b = np.load('novo.npz'), np.load('antigo.npz')
print([np.array_equal(a[k], b[k]) for k in a.files])"
```

- No `desenha.py`, monte um `Overlay` com cartas de mentira e um fundo fixo.
- Guarde `intro_frame` em alguns instantes, um `draw`, o `summary()` e uma etiqueta.
- Faça o mesmo com o `SealedOverlay`.

## Conferir o site de verdade

Depois de publicar, confira as rotas novas no servidor de verdade com uma sessão temporária. A receita está em
`docs/operacao.md`. Apague a sessão no fim, sempre num `finally`.
