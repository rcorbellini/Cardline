# cardline: como trabalhar neste projeto

O cardline transforma o vídeo da abertura de um booster (Lorcana, Magic ou Pokémon) num vídeo com o preço de cada
carta, guarda a coleção e mostra quanto ela vale. Roda em cardline.com.br, num PC de casa, atrás de um túnel do
Cloudflare. O uso, a instalação e a API estão no README. Aqui fica o que importa para mexer no código. O resto
das referências está em `docs/` (lista no fim), e a instalação de produção deste PC está em `CLAUDE.local.md`
(fora do git).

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
   Toda função do Bichinho disponível a quem joga pela página também precisa funcionar pelo token do escopo
   `bichinho`. Teste pelo token e documente no OpenAPI junto com a entrega.
3. Rode `uv run -q pytest -q`: todos passando (são ~1.200, levam ~5 min; `--bateria arena` roda uma bateria só, e
   `--bateria todas` lista as 13 de `tests/baterias.py`).
   Mudou um número ou uma fórmula do bichinho (o balanceamento, a economia de qualquer recurso, o que um prêmio paga ou
   o que um item faz no bichinho)? Criou um recurso ou um evento (pedido do dono, 20/12/2026: só com a autorização dele)?
   O teste `tests/numeros/` quebra e diz o que mudou. Se foi de propósito, grave a fotografia nova
   (`uv run python scripts/ci/numeros.py --gravar`) e suba o `petmetrics.BALANCE`: o PR passa a esperar a aprovação do dono.
   Mudou o reconhecimento (`scan`, `matcher`, `pile`, `track`, `footer`, `titlelang`)? Rode a bancada de vídeos-chave
   (`scripts/bench/bancada.py`, num worktree de experimento, pelo `scripts/perf/isolado.sh`) e compare com a rodada anterior
   (`scripts/bench/comparar.py`): nenhuma carta a menos. A detecção não se negocia (`docs/roadmap.md`). A bancada só tem
   vídeos: mudou o caminho da foto? Rode também as fotos do dono (`scripts/bench/fotos.py`, pelo mesmo `isolado.sh`).
4. Faça um commit por funcionalidade, com título e corpo em PT-BR (o que muda para quem usa e o porquê). Termine a
   mensagem com as linhas de atribuição que a sessão indicar. A pasta `data/` nunca entra (veja Segurança).
   **A main só recebe PR** (desde 19/12/2026, pedido do dono): crie um branch, faça o push dele e abra o PR para a `main`.
   A esteira (`.github/workflows/testes.yml`) roda as 13 baterias, cada uma num check, e o merge só sai com o check "Testes"
   verde. O PR que muda a fotografia dos números (`tests/numeros/`), as metas dos chefões e do triângulo ou a própria
   esteira espera a aprovação do dono (`.github/CODEOWNERS`): nesse caso, não faça o merge; avise o dono e deixe com ele.
   O check "Aprovação do dono" (`scripts/ci/dono.py`) fica vermelho até ele pôr a etiqueta `dono-aprovou`, e um push novo a
   tira. **Nunca ponha nem tire essa etiqueta**: ela é a aprovação dele, e as sessões usam a conta dele.
   Nos outros, faça o merge quando o check ficar verde e o dono tiver pedido a entrega. As réguas do jogo (o triângulo,
   a defesa, o covil, os chefões, a Grande Ruptura, a economia e o jeito, `scripts/ci/reguas.py` e `scripts/ci/jeito.py`) também são checks, com a main contra o PR:
   só informam, mas leia a tabela antes de entregar uma mudança no bichinho. No PR que mexe no bichinho, nas réguas ou
   na esteira, cada régua e a fotografia comentam no próprio PR, conforme terminam, só as linhas em que algum número
   mudou (`scripts/ci/comentar.py`); sem mudança, não comentam.
5. Publique no servidor de verdade, com a fila vazia, fazendo o backup do banco antes se o esquema mudou
   (`docs/operacao.md` e `CLAUDE.local.md`). **Toda publicação passa pelo GitHub** (21/12/2026, o dono: "A main não pode
   ficar divergente, toda publicação local precisa ser feita passando pelo Github, o projeto tá se encaminhando a ficar
   inner source"): só se publica um commit que já está na `origin/main` (o merge do PR), nunca um branch nem um commit
   local. A `main` deste PC nunca fica à frente nem divergente da `origin/main`: nada de commit direto nela, e ela só anda
   com `git pull --ff-only`. Mexeu no bichinho? Antes de publicar, revise o **contrato das
   automações** (`cardline/petopenapi.py`, servido em `GET /api/pet/openapi`): o texto ainda é verdade, a `VERSION`
   subiu e o `docs/openapi-bichinho.json` foi gerado de novo (`scripts/openapi_bichinho.py`, `docs/operacao.md`). E o
   **manual do jogador** (`cardline/petmanual.py`, Mais → Manual e `GET /api/pet/manual`): `scripts/manual_bichinho.py
   --conferir` aponta as seções cujo código mudou; revise, suba a `VERSION` e gere o `docs/manual-bichinho.md`.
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
| Jogo do bichinho: o que já existe, o muro, a arena, a economia | `uv run python scripts/bichinho_alavancas.py --busca TERMO`, `scripts/bichinho_muro.py`, `scripts/arena_balance.py`, `scripts/economia_bichinho.py` (o muro e a economia leem o banco só para ler) |
| O equilíbrio medido no jogo de verdade (a curva da defesa, as builds, quem é carregado, as torneiras e os ralos, o estoque, o uso) | `uv run python scripts/bichinho_painel.py --dias 7` (`--parte defesa`, `--versao` para comparar o antes e o depois) |
| As contas sintéticas do bichinho (tanque, arcano, golpe) | `uv run python scripts/bichinho_contas.py` (cria; as sessões ficam em `data/bots/`) e `uv run python scripts/bichinho_jogar.py painel tanque` (o painel e as ações, só pelas rotas do jogo); quem joga é o agente `bichinho-jogador` |
| Arte do bichinho em PNG | `uv run python scripts/bichinho_folha.py PASTA --modo corpos` (os sprites) e `uv run -q --with playwright python scripts/bichinho_vitrine.py PASTA_DO_QA --parte todas` (os desenhos da página, com o servidor de teste no ar) |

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
- Para trazer cenários do Asset Factory, use a skill `receber-cena` e [docs/cenas-modulares.md](docs/cenas-modulares.md).
  A arte segue a Clareira do Ent. O layout da página orienta só o encaixe e a conferência no navegador.
- Para preparar movimentos, poses e efeitos de atores da fábrica, use a skill `receber-ator` e os scripts `qa_actor.mjs` e `qa_actor.py`.
- O bichinho (a aba Bichinho do Início): `pet.py` (as regras e o banco: nascer de uma pipeline, os tipos de cada cuidado, o
  elemento que muda, as formas, o treino com mini jogo, os lugares, as lutas e a morte; o tempo anda quando alguém olha e
  na varredura da agenda, `sweep`), `petbrain.py` (a rede de neurônios que disparam, em numpy, que decide o que ele faz e
  aprende com cada cuidado; o gacha das pipelines e a reserva ficam no `pet.py`, em `derive`) e `petart.py` (os sprites de 24×24 no estilo dos 16 bits, com nove corpos), `petgear.py` (o equipamento e o baú
  da conta), `petdefense.py` (a defesa dos lugares: o tower defense sem fim, que anda sozinho como os jogos idle), `petreport.py` (o boletim da hora no diário: a defesa, a caça, o chefão e a Arena, com os números em `pet_events.data`), `petmetrics.py` (as métricas do equilíbrio: o fluxo de tudo o que entra e sai, as rodadas da defesa com o placar de cada bichinho, a foto do dia e o uso; a leitura é o `scripts/bichinho_painel.py`; suba o `BALANCE` a cada mudança de número ou de regra), `petopenapi.py` (o contrato das automações, em `GET /api/pet/openapi`: revise a cada mudança no bichinho), `petbirth.py` (o Nascimento: os traços de dois lados do ovo, nunca bônus, a terra natal, os tempos e onde o jeito rende em estrelas; a
  régua em `scripts/bichinho_vocacao.py`), `petmoments.py` (os Momentos Formadores: o detector no desafio e no ciclo da
  Arena, a escolha sem volta que move os eixos e deixa uma Marca de dois lados, e ele decidindo sozinho quando o prazo acaba), `petlean.py` (o motor
  das inclinações: os traços e as Marcas mudam a decisão na arena, no desafio, na defesa, nos chefões e na expedição, nunca
  o dano; a régua em
  `scripts/bichinho_jeitos.py`), `petbond.py` (o Vínculo: a Confiança, o Afeto, o Respeito e a Autonomia dos últimos
  dias, a Lealdade e os Costumes; a Confiança e a Autonomia pesam na obediência), `petmind.py` (a Mente: a luta ensina pelo
  crédito de cada jogada e pelos Instintos dele, pela vantagem sobre os Hábitos, com o resultado pesando pouco, as lições
  do dia firmando no sono, a fase no tamanho da lição e no esquecimento, o ensino pela reprise e o esquecimento lento; a régua D compara com
  `--mente velha`), `petsignature.py` (a Assinatura: a Constelação, o Lema e a biografia, só leitura da ficha), `petidentity.py` (quem ele é, a ficha v2: os seis eixos de dois lados, o corpo e a plasticidade; a rede e a
  `pet.personality` leem dela), `petbehavior.py` (o comportamento à vista, a etapa 1 da Rede Neural v2: o mapa do que pesa nas decisões em cada lugar, a sonda da
  rede em três camadas e as decisões de luta e o ensino dos últimos dias, em `GET /api/pet/comportamento`; a régua D em
  `scripts/bichinho_regua_d.py`, `docs/bichinho-rede-v2.md`), `petmanual.py`
  (o manual do jogador, por seção, com os números tirados das constantes: Mais → Manual na página e `GET /api/pet/manual`
  para os programas; revise a cada mudança de regra) e `petpower.py`
  (o poder de cada elemento, os combos de quando dois soltam juntos e os talentos), `petfighter.py` (o lutador, o motor único
  do jogador: do kit para os números da luta, com um perfil por contexto; desde 14/12/2026 é o único, e a defesa, a arena e os
  chefões montam o bichinho por ele, `docs/bichinho-motor-unico.md`. **Número do bichinho na luta** (o golpe, o poder, a
  garra, o ritmo, o alcance, o crítico, a vida, a guarda) **entra só no `petfighter`**; o campo de luta só lê a ficha, e o
  que muda por contexto é campo do perfil, `Profile`), `petarena.py` (a luta da arena, em tempo real, com o kit da
  defesa, `petdefense.kit`; a balança em `scripts/arena_balance.py`), `petlook.py` (o visual comprado: tinta, chapéu, rastro), `petlegacy.py`
  (o que fica de quem se vai: os cristais de memória, a linhagem, a volta rápida e a fusão) `petunique.py` (os itens únicos:
  o catálogo, o efeito por contexto, PvE, PvM e PvP, e a ressonância) `petshop.py` (a feira que cresce: o nível das barracas, a
  encomenda, a pedra e a aposta do ferreiro) `petdex.py` (o Monstrodex: as 63 espécies, a pesquisa e os marcos), `petreunion.py` (a Reunião dos Filhos: três
  chefões juntos toda terça, os papéis, o foco e o prêmio) e `petlive.py` (a luta ao vivo da defesa, da Reunião e dos chefões: uma
  rodada só por lugar, a mesma para todos, em `pet_live`, com as ações no segundo exato e o aviso por SSE em
  `GET /api/pet/ao-vivo`) e `petsessions.py` (as sessões de chefão do Admin → Chefões: o evento, a Reunião e a Rainha na hora
  ou marcadas, com a potência só da sessão; a agenda as lê da memória do processo, `refresh` no começo, a cada mudança e na
  varredura) e `pethora.py` (a Hora dos Chefes: todo domingo das 21h à meia-noite, os chefões de evento todos ao mesmo tempo, um
  em cada lugar, com a rota do ativo e o baú da Hora; `petdefense.boss_here` dá o chefão de evento de um lugar e `event_bosses`
  todos os de agora, porque `boss_at` sozinho vê um só). Os mini jogos, os
  cenários e a animação de cada cuidado são desenhados na página (`PET_GAMES`, `PET_SCENES`, `PET_FX`).
  - A caixa de sugestões do rancho (`ideas.py`, tabelas `ideas` e `idea_votes`): quem joga manda ideias, vota gostei ou não
    gostei, e a equipe responde com a decisão (`PATCH /api/ideas/{id}`, só o administrador). A tela fica no rancho, em `app.js`
    (`ideasHtml`). **Cada sugestão segue `docs/bichinho-sugestoes/README.md`** (pedido do dono, 20/11/2026): a triagem, a
    medida nos pontos sensíveis (a economia, o começo, o meio e o fim, a arena, os chefões, a defesa, as builds), a proposta
    com o dono e o status trocado a cada passo, com resposta (`scripts/sugestoes.py`). Mecânica vai ao `bichinho-design`,
    arte ao `bichinho-arte`, e "Vamos fazer" não quer dizer fazer exatamente o que foi pedido.
  - **Mecânica nova no bichinho passa antes pelo agente `bichinho-design`.** Isso vale para sistema, recurso, moeda, loja,
    chefão, sorteio, coleção ou regra, e também para mexer em números de equilíbrio. Ele sobe a escada do
    reaproveitamento (`docs/bichinho-mecanicas.md`: ajustar → ligar → recontextualizar → estender → criar) e mede antes
    e depois. Pedido do dono (18/11/2026): parar de criar algo 100% novo para cada problema.
  - **O visual do bichinho passa pelo agente `bichinho-arte`** (`docs/bichinho-arte.md`).
  - **Mudança em chefão passa pelo agente `bichinho-chefoes`** (`docs/bichinho-chefoes-identidade.md`): cada chefão leva o
    jeito dele, com todos os golpes, para a defesa, o evento (nivelado), o covil (no nível do grau), a Reunião (o tipo
    potencializado pela fúria) e a Rainha (a versão difícil). Pedido do dono (08/12/2026).
- Contas:
  - `auth.py`: entrar com o Google, sessões, perfis `@nome`, compartilhamento, `prefs` e os tokens de acesso (`TOKEN_SCOPES`:
    a lista das rotas que cada escopo alcança; o `AuthGate.with_token` confere);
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
- `docs/manual-bichinho.md`: o manual do jogador (gerado do `cardline/petmanual.py`; é o que quem joga e os agentes
  jogadores leem).
- `docs/bichinho-mecanicas.md`: o mapa das mecânicas do bichinho (os sistemas, os recursos, as famílias, a escada do
  reaproveitamento, as travas do dono e as réguas). As mecânicas e o equilíbrio passam pelo agente `bichinho-design`.
- `docs/bichinho-rede-v2.md`: a Rede Neural v2 (a identidade, o aprendizado e os Momentos Formadores): a auditoria do que
  hoje muda as decisões, o baseline da régua D e as etapas que faltam, com os portões de decisão.
- `docs/bichinho-sugestoes/`: como se analisa cada sugestão da caixa do rancho (o processo e o registro, no `README.md`)
  e a análise de cada uma.
- `docs/bichinho-arte.md`: a bíblia de arte do bichinho (o estilo, as medidas, as paletas, a animação, os efeitos, a
  conferência e as fontes). O visual do bichinho passa pelo agente `bichinho-arte` (`.claude/agents/`).
- `docs/bichinho-chefoes-identidade.md`: a ficha de cada chefão (o jeito, as peças, como aparece em cada contexto e os
  pontos de melhoria). Quem guarda é o agente `bichinho-chefoes`.
- `docs/bichinho-lore/`: a lore de cada coisa do bichinho que tem nome (o bichinho, os lugares, os chefões, os
  monstrinhos, os personagens): o ponto inicial, a identidade e as âncoras, escritos antes do desenho e mudados junto com
  ele.
- `docs/roadmap.md`: o roadmap do núcleo (todas as cartas, as repetidas, a versão certa), o estado de cada objetivo e as prioridades.
- `cardline/web/CLAUDE.md` e `tests/CLAUDE.md`: as convenções da página e dos testes.
- `CLAUDE.local.md` (fora do git): o servidor de produção deste PC, as contas e as pendências do dono.
