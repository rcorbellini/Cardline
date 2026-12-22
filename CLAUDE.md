# cardline: como trabalhar neste projeto

O cardline transforma o vídeo da abertura de um booster (Lorcana, Magic ou Pokémon) num vídeo com o preço de cada
carta, guarda a coleção e mostra quanto ela vale. Roda em cardline.com.br, num PC de casa, atrás de um túnel do
Cloudflare. O uso, a instalação e a API estão no README. Aqui fica o que importa para mexer no código. O resto
das referências está em `docs/` (lista no fim), e a instalação de produção deste PC está em `CLAUDE.local.md`
(fora do git).

**O bichinho não mora mais aqui.** Desde 22/12/2026, o jogo do bichinho (os pets, a arena, os chefões, a caixa de
sugestões, os tokens de acesso e os bots) vive no repositório rcorbellini/aidlepets, em aidlepets.com, com o banco e a
publicação dele. Pedido do dono ao jogo vai para lá, seguindo o `CLAUDE.md` de lá. Aqui ficam só a regra do túnel que leva as
rotas dele no endereço do cardline para o aidlepets (`deploy/cloudflared.yml`), o `aidlepets_url` (os links antigos abrem
lá) e as tabelas paradas no banco, até o dono aprovar tirá-las (`docs/decisoes.md`, "O bichinho mudou para o aidlepets").

## Idioma e tom

- Responda em português do Brasil.
- Também em PT-BR: o que quem usa lê (página, mensagens de erro, overlay, narração, termo, política), comentários,
  docstrings, README, `docs/` e mensagens de commit.
- Os nomes de variáveis, funções, rotas e colunas ficam em inglês.
- Escreva como o código ao redor: frases curtas e diretas, que dizem o porquê. Mensagem de erro diz o que fazer
  ("Espere a pipeline #12 terminar para excluir a conta.").

## Como entregar

1. Entenda o pedido. Se faltar uma decisão que só o dono pode tomar, pergunte uma vez, com uma opção recomendada.
   O resto você decide e conta na resposta.
2. Implemente com testes. O que muda na página segue `docs/design.md` (a skill `layout` traz o roteiro) e você
   confere no navegador, no celular e no computador (`docs/qa.md`, `scripts/qa_shots.py`).
3. Rode `uv run -q pytest -q`: todos passando (a bateria `cartas` de `tests/baterias.py` é a única).
   Mudou o reconhecimento (`scan`, `matcher`, `pile`, `track`, `footer`, `titlelang`)? Rode a bancada de vídeos-chave
   (`scripts/bench/bancada.py`, num worktree de experimento, pelo `scripts/perf/isolado.sh`) e compare com a rodada anterior
   (`scripts/bench/comparar.py`): nenhuma carta a menos. A detecção não se negocia (`docs/roadmap.md`). A bancada só tem
   vídeos: mudou o caminho da foto? Rode também as fotos do dono (`scripts/bench/fotos.py`, pelo mesmo `isolado.sh`).
4. Faça um commit por funcionalidade, com título e corpo em PT-BR (o que muda para quem usa e o porquê). Termine a
   mensagem com as linhas de atribuição que a sessão indicar. A pasta `data/` nunca entra (veja Segurança).
   **A main só recebe PR** (desde 19/12/2026, pedido do dono): crie um branch, faça o push dele e abra o PR para a `main`.
   A esteira (`.github/workflows/testes.yml`) roda a bateria, e o merge só sai com o check "Testes" verde. O PR que
   muda o que o `.github/CODEOWNERS` lista (a esteira, a publicação em `deploy/`, o `scripts/ci/`) espera a aprovação do
   dono: nesse caso, não faça o merge; avise o dono e deixe com ele.
   O check "Aprovação do dono" (`scripts/ci/dono.py`) fica vermelho até ele pôr a etiqueta `dono-aprovou`, e um push novo a
   tira. **Nunca ponha nem tire essa etiqueta**: ela é a aprovação dele, e as sessões usam a conta dele.
   Nos outros, faça o merge quando o check ficar verde e o dono tiver pedido a entrega.
5. Publique no servidor de verdade, com a fila vazia, fazendo o backup do banco antes se o esquema mudou
   (`docs/operacao.md` e `CLAUDE.local.md`). **Toda publicação passa pelo GitHub** (21/12/2026, o dono: "A main não pode
   ficar divergente, toda publicação local precisa ser feita passando pelo Github, o projeto tá se encaminhando a ficar
   inner source"): só se publica um commit que já está na `origin/main` (o merge do PR), nunca um branch nem um commit
   local. A `main` deste PC nunca fica à frente nem divergente da `origin/main`: nada de commit direto nela, e ela só anda
   com `git pull --ff-only`.
6. A resposta final é curta e organizada: o que mudou para quem usa, o que depende do dono (contas externas,
   decisões) e os commits.

## Comandos

| Para | Comando |
|---|---|
| Rodar os testes | `uv run -q pytest -q` (um arquivo: `uv run -q pytest -q tests/test_overlay.py -k cover`) |
| Instalar | `uv sync --extra narracao --extra foil --extra ocr` (sem os extras, o `uv sync` **remove** as dependências da narração, da detecção de foil e do OCR do rodapé). Na produção, com a placa da NVIDIA, é `--extra ocr-gpu` no lugar do `ocr` (`docs/operacao.md`): com o `ocr`, o sync tira o `onnxruntime-gpu` |
| Servidor local | `uv run cardline serve` (127.0.0.1:8000; `--host 0.0.0.0` libera a rede de casa) |
| Servidor de teste para o navegador | `uv run python scripts/qa_server.py /tmp/qa --cartas 10` (`docs/qa.md`) |
| Catálogo e preços | `uv run cardline sync` (ou `--game magic --sets fra`) |
| Rodar uma pipeline | `uv run cardline run ID [--from overlay]`; `cardline list`, `cardline edit`, `cardline add` |
| Conferir a sintaxe do app.js | `node -e "new Function(require('fs').readFileSync('cardline/web/app.js','utf8'))"` |
| Playwright | `uv run -q --with playwright python script.py`, com `chromium.launch(channel="chrome")` |
| Capturas de uma tela (390, 320, 1200 px; escuro e claro) | `uv run -q --with playwright python scripts/qa_shots.py PASTA "#/rota"` |
| Cópia com dados reais, para olhar (porta 8766) | `uv run python scripts/qa_copia.py PASTA` (apague a pasta no fim) |

- Não existe ffmpeg no sistema: use `from cardline.video import ffmpeg_exe`.
- O `python3` do sistema não abre as imagens AVIF das cartas de Lorcana: rode tudo com `uv run python`.

## Mapa do código

- `cardline/server.py`: a aplicação FastAPI. Tem:
  - as rotas `/api/*`;
  - os arquivos das pipelines, com conferência de quem pode ver;
  - as páginas `/`, `/@nome`, `/termos` e `/privacidade`;
  - os middlewares `AuthGate` (sessão e perfil de outra pessoa só para ver), `CacheRules` e `CanonicalHost`;
  - os trabalhos de fundo: `Runner` (uma pipeline por vez, num subprocesso), `SyncJob` (fila de sincronização
    de sets, guardada no banco), `Task` (preços e números das redes, por conta), `PostJobs` (publicação nas
    redes) e a agenda das publicações programadas.
- `cardline/pipeline.py`: cria e executa as pipelines. Os passos, com estado em `run_steps`, são:
  `scan → verify → foil → prices → commit → clips → overlay → narrate`.
  - O passo pode ter etapas dentro (`run_steps.parts`): o `RunContext` é o `scan.Stages` do reconhecimento e grava cada
    etapa com a barra e o tempo dela; `resume_from = "scan:<etapa>"` recomeça a identificação num ponto guardado
    (`resume.py`, `scan.RECIPE` com `resume`).
  - As opções de cada pipeline ficam em `runs.options` (JSON).
  - `update_*` muda uma opção depois de criada e marca o resto como desatualizado (`mark_stale`).
  - Há quatro tipos: `abertura`, `cadastro` (sem vídeo nem valor pago), `lacrados` (boosters selados; o nome interno do tipo e das rotas continua `lacrados`, e na página é "Selados") e `deck` (o Exportar: a imagem, o vídeo ou o carrossel de um deck ou de uma coleção da aba Listas, sem vídeo enviado: `deckart.py` e `carousel.py`).
- Reconhecimento: `index.py` (SIFT das imagens oficiais), `matcher.py`, `scan.py` (a receita de etapas `RECIPE`, cada uma
  para os jogos e os jeitos de gravar dela), `foil.py` (a foil é deduzida
  pela estrutura do booster), `packs.py` (selados) e `verify.py` (conferência com IA via Ollama). Os modos do cadastro em
  vídeo: `pile.py` (pilha) e `track.py` (mesa); o fichário é o `scan._segment_grid`. A impressão e o idioma de Magic:
  `footer.py` (rodapé) e `titlelang.py` (título), com o OCR comum em `ocr.py`.
- Vídeo: `clips.py` (o clipe de cada carta, tirado do vídeo da pipeline e endireitado, para a mídia do exemplar), `overlay.py`, com o tema de cores, a capa, o painel do topo, as etiquetas e o resumo. `deckart.py` faz a imagem e o vídeo da pipeline deck, e `carousel.py` o carrossel (as páginas em PNG). O realista sai de um modelo: `chroma.py` (o padrão: as mãos de um vídeo em chroma key, cartas verdes no fundo rosa, com o fundo, a sleeve e as cartas da lista desenhados por cima; os modelos ficam em `data/modelos/`) ou `plate.py` (a filmagem base: as cartas da lista no lugar das filmadas num cadastro em pilha). `cards3d.py`
  desenha as cartas em 2,5D da capa. Completam `audio.py`, `video.py` (ffmpeg), `narration.py` (roteiro, voz
  XTTS e conferência das falas com o Whisper) e `foilvision.py` (o passo opcional `foil`: CLIP sugere quais cartas parecem foil;
  a pessoa confirma em "Para conferir").
- Catálogo e preços:
  - `catalog.py`, `lorcast.py`, `scryfall.py` e `tcgdex.py`: as cartas e o preço de mercado do TCGplayer;
  - `sealed.py`: os selados e o booster avulso, pelo tcgcsv;
  - `money.py`: a cotação do dólar, guardada por dia.
- Coleção e negociação: `collection.py` (registrar as cartas de uma pipeline e as edições do dono na coleção), `media.py`
  (as fotos e os clipes de cada exemplar, em `data/media/`, sem EXIF nem som) e
  `trades.py` (a negociação entre duas contas, até os dois aceitarem). O Início: `follows.py` (seguir, com o pedido no
  perfil privado), `feed.py` (os cards do feed, os marcos e as reações) e `rankings.py`. `lists.py` guarda as listas (coleções para
  completar e decks), a reserva das cópias que as completam e quem tem o que falta. `storages.py` guarda onde as cartas ficam (o
  fichário, a caixa: o terceiro tipo da aba Listas), com a página e o bolso de cada exemplar no fichário. `notify.py` guarda os avisos do sino
  (pipeline que terminou, mudança numa negociação), e `push.py` os manda para o celular (Web Push, com `web/sw.js`).
- Contas:
  - `auth.py`: entrar com o Google, sessões, perfis `@nome`, compartilhamento e `prefs`;
  - `accounts.py`: excluir a conta;
  - `plans.py`: planos, limites do dia e a versão do termo.
- Dados: `db.py` (esquema e migrações), `jobs.py`, `games.py` (tudo o que muda por jogo),
  `rarity.py`, `config.py` e `logo.py`.
- Redes: `social.py`, `youtube.py` e `instagram.py`.
- A página: `cardline/web/index.html`, `app.js` e `app.css`, sem build e sem framework (veja
  `cardline/web/CLAUDE.md`). `termos.html` e `privacidade.html` são páginas públicas.

Os detalhes e o fluxo completo estão em `docs/arquitetura.md`.

## Convenções do backend

- **Configuração:** `config.Settings` lê o `cardline.toml` (no git) e, por cima, o `data/config.toml`, que fica
  fora do git (e-mails, `public_url`). Chave nova no `Settings` também ganha comentário no `cardline.toml`.
- **Banco:** `db.connect` abre e migra. Para mudar o esquema:
  - suba o `SCHEMA_VERSION`;
  - ponha a coluna no texto do `SCHEMA` (banco novo nasce no esquema atual);
  - acrescente a migração em `MIGRATIONS`, com `_add_column`, que pode rodar duas vezes;
  - escreva um teste que cria um banco antigo à mão (`PRAGMA user_version = N`) e confere a migração.
- **Dono:** tudo tem dono (`user_id`). Nas rotas, `me()` é quem age e `owner()` é de quem são os dados mostrados
  (só leitura quando é de outra pessoa). Pipeline de outra conta responde 404, nunca 403 com detalhes.
- **Preço da abertura:** nunca muda. Os campos `price_usd` e `price_key` do `scan.json` ficam como estão;
  atualizar preços e reprocessar só mexem no valor de hoje. Uma carta que entra depois ganha o preço do dia da
  abertura (`db.price_on`).
- **Opção nova de vídeo:**
  - entra em `create_run`, em `runs.options`, no `POST /api/runs`, nas `prefs`, no formulário e na página da
    pipeline;
  - para mudar depois, use `pipeline.update_video_option` e `PATCH /api/runs/{id}`;
  - com a opção padrão, o vídeo tem de sair igual ao de antes (compare pixel a pixel, `docs/qa.md`).
- **Valores:** os preços estão em USD (TCGplayer). R$ usa a cotação do dia, e `Money.fmt` formata. O valor pago é
  guardado na moeda informada e em `paid_usd`.
- **Rede externa:** no servidor, chamada que pode falhar vira mensagem (`HTTPException` 502 com o que aconteceu).
  Nos testes, nunca use a rede (veja `tests/CLAUDE.md`).

## Segurança e privacidade (o repositório é público no GitHub)

- **Nunca commite** `data/`, `runs/` e `videos/` (estão no `.gitignore`). Ficam lá:
  - o banco e os backups `cardline-antes-v*.db`;
  - os tokens (`data/youtube/client.json`, `data/youtube/u*/`, `data/instagram/u*/`, `data/google/web.json`);
  - `data/segredo.key`, `data/push/vapid.pem` (a chave do Web Push) e `data/config.toml`;
  - os logos (`data/logos/`, que podem ter imagens pessoais), as fotos e os clipes dos exemplares (`data/media/`),
    `data/avatars/`, `data/narracao/` e o log.
- **O PC da produção roda só a esteira Publicar** (pedido do dono, 21/12/2026). A trava `deploy/runner-guard.sh` barra
  no runner qualquer outro job. Sessão neste PC: se ela falta ou a issue de publicação avisa que está desatualizada,
  instale como diz o `docs/operacao.md` (Publicar pela issue) e confira com `deploy/runner-guard.sh --conferir` e uma
  issue `[publicar]`. Nunca afrouxe a trava, nunca tire o hook do serviço do runner e nunca ponha `runs-on: self-hosted`
  noutra esteira; mudar `deploy/` ou a `.github/` é PR com a aprovação do dono.
- As credenciais do túnel ficam em `~/.cloudflared/` e nunca vêm para o projeto. Nunca mostre na conversa o
  conteúdo de tokens, chaves ou do `data/config.toml`.
- **E-mail:** nenhuma página, perfil público, commit ou documento mostra o e-mail de alguém.
  - O endereço do perfil sai do primeiro nome.
  - O contato público é contato@cardline.com.br.
  - O responsável que aparece no termo e na política é "Rafael Corbellini".
- Documento, endereço ou telefone que o dono colar na conversa não vai para arquivo nenhum.
- **Consentimento:** a chave "Liberar o vídeo para os perfis parceiros" vale por vídeo e nunca vem marcada (pela
  LGPD, consentimento já marcado é fraco).
- **Termo e política:**
  - Mudou o texto do termo (`web/termos.html`)? Mude a data no `<meta name="versao">` e no "Versão de…". Um teste
    confere as duas.
  - Mudou o que o cardline guarda ou faz com dados? Atualize `web/privacidade.html` na mesma entrega.
- **Arquivos de uma pipeline:** quem não é o dono só vê `SHOWN_FILES` (o vídeo com overlay, o narrado, a capa e os
  recortes). O vídeo enviado e o log são só do dono. O original liberado para os parceiros abre também para o
  administrador.
- **Cache:** resposta que muda por usuário nunca fica em cache compartilhado (`CacheRules`), porque o Cloudflare
  está na frente.

## Armadilhas conhecidas

- **Matar processos:** `pkill -f padrão` mata o seu próprio shell quando o padrão aparece na linha de comando. O
  `$!` de um `uv run` em segundo plano é o PID do uv, não o do python. Para achar um servidor, use
  `ss -ltnp | grep PORTA` e mate pelo PID.
- **Banco de produção:** nunca rode código novo contra `data/cardline.db` sem backup, porque `db.connect` migra o
  esquema na hora. Para só olhar, use `sqlite3.connect("file:data/cardline.db?mode=ro", uri=True)`.
- **Copiar linhas entre bancos:** liste as colunas pelo nome, porque a ordem delas num banco migrado é outra
  (`scripts/qa_server.py` faz assim).
- **Imagens das cartas** (`data/cache/images/<set>/`):
  - Lorcana: `.avif` RGBA, com cantos transparentes;
  - Pokémon: `.webp` RGBA;
  - Magic: `.jpg` RGB, com cantos brancos (`cards3d.py` arredonda).
- **Cloudflare:** ele responde 403 ao user agent do `urllib` do Python. Para testar o site público use `curl`; no
  próprio PC, use `http://127.0.0.1:8000`.
- **Corridas em trabalhos de fundo:** o status precisa dizer "rodando" até o resultado ficar gravado, não só até o
  processo sair (veja `SyncJob.active`). Teste que falha de vez em quando quase sempre é isso.
- **CSS:** `.switchrow` é declarado depois de muita coisa, então para mudar o layout de uma linha específica use
  dois seletores (`.runsets .switchrow`). Campo dentro de linha flex precisa de `min-width: 0` (e `width: 0` no
  `input`), senão alarga o diálogo no celular.
- **Arquivos enormes:** `grep` em arquivos gigantes (transcrições de sessão) pode travar. Use `head`, `tail` e
  `sed -n` em trechos.

## Referências

- `README.md`: uso, telas, API, configuração e dados.
- `docs/arquitetura.md`: o fluxo de uma pipeline, o banco, o servidor, a página e o overlay.
- `docs/design.md`: o visual da página (vidro líquido): princípios, padrões de cada componente, armadilhas e o
  checklist. Atualize junto com cada mudança de layout.
- `docs/qa.md`: testes, servidor de teste, capturas, cópia com dados reais, vídeo de teste e comparação pixel a
  pixel.
- `docs/operacao.md`: publicar, backup, migração, fila, logs e problemas comuns.
- `docs/decisoes.md`: decisões de produto e jurídicas, com o porquê, e o que ainda está em aberto.
- `docs/aprendizados-cadastro-video.md`: o que deu certo e o que não deu no rastreio do cadastro em vídeo (pilha, mesa, fichário), com os números.
- `docs/roadmap.md`: o roadmap do núcleo (todas as cartas, as repetidas, a versão certa), o estado de cada objetivo e as prioridades.
- `cardline/web/CLAUDE.md` e `tests/CLAUDE.md`: as convenções da página e dos testes.
- `CLAUDE.local.md` (fora do git): o servidor de produção deste PC, as contas e as pendências do dono.
