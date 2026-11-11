# A página (index.html, app.js, app.css)

Uma página só, sem build e sem framework: o servidor entrega os arquivos como estão. Mudou o `app.js`, confira a
sintaxe (`node -e "new Function(require('fs').readFileSync('cardline/web/app.js','utf8'))"`) e abra no navegador.
Os testes não rodam o JavaScript da página.

## Estrutura do app.js

- O estado fica todo em `S`:
  - `S.meta` vem de `/api/meta`;
  - `S.me` vem de `/api/auth/me` (inclui `prefs`, as opções da última pipeline);
  - também guarda `S.runs`, `S.col`, `S.run` e `S.game`.
- `S.viewAs` é o perfil de outra pessoa (só ver). Nesse caso `RO()` é verdadeiro, a página esconde as ações
  (`[data-write]`) e o `api()` manda o cabeçalho `X-Cardline-Owner`.
- `PROFILE` é o `@nome` do endereço: vem do `data-profile` que o servidor põe no `<body>` ou, na falta dele, do
  caminho.
- **O endereço:** quem entrou vive no próprio endereço, `/@nome#/rota`. A raiz redireciona para ele, no servidor e
  na página. O próprio perfil é a página completa; o de outra pessoa é só leitura.
- **A marca do topo** troca com o jogo e o tema (`renderBrand()`): `brand/<jogo>-<tema>-icon.png` e `-word.png`,
  gerados por `scripts/make_brand.py` a partir de `docs/marca/`.
- **As rotas ficam no hash**, e `currentView()` decide a tela:
  - `#/inicio` (onde a página abre: a view `resumo`, com `homeTab` = Feed, `#/inicio/rankings`, `#/inicio/bichinho` (o bichinho: `loadPet` e `renderPet`; a cena é um canvas, `petDraw`, com o cenário de cada lugar em `PET_SCENES`, a animação de cada cuidado em `PET_FX`, o desenho de cada comida em `PET_FOODS`, o do equipamento em `PET_GEAR_ART` (o baú é o `petChest`) a defesa dos lugares em `petDefenseDraw` (a rodada vem de `loadDefense`, e os monstrinhos são `PET_MON`) e a vida à toa em `petStep` (as atividades em `PET_ACTS`, os encontros em `PET_PAIRS`, pelos `habits` de cada bichinho); os mini jogos do treino são `PET_GAMES`, no diálogo `petGame`;
    `?luta=ID` abre a reprise de uma luta) e `#/inicio/numeros`, as
    Estatísticas de antes; `#/estatisticas` e `#/resumo` abrem os números). No perfil de outra pessoa, o Início é o perfil
    dela (Atividade e Números). O feed, os rankings, seguir, o rancho e os cuidados do bichinho (`pet/…`) são sempre de quem entrou (`OWN`); o `GET /api/pet` leva o dono, para mostrar o bichinho do perfil; a atividade de outra
    pessoa vem de `/api/activity`, com o `X-Cardline-Owner`. `#/colecao`, `#/pipelines`,
    `#/pipelines/ID`, `#/nova`, `#/admin`, `#/admin/fila` (a view `fila`: a fila do servidor) e `#/admin/sets` (a view `sets`;
    as duas só para o administrador; `#/sets` leva para lá);
  - `#/negociacoes` e `#/negociacoes/ID` são as negociações, sempre no seu endereço (no perfil de outra pessoa, o
    link leva para o seu);
  - `#/atualizacoes/ID` é uma linha de atualização ou de sincronização;
  - `#/colecao/lacrados` é a sub-aba dos selados; `#/colecao/listas` e `#/colecao/listas/ID`, a das listas.
- **O endereço acompanha a navegação** (para mandar o link de onde você está):
  - o resto do estado vai em parâmetros depois do caminho: `jogo`, `busca`, `set`, `raridade`, `acabamento`, `lingua`, `min`,
    `ordem`, `cores`, `lista` (o filtro pelas suas listas: os ids separados por vírgula), `carta` (+ `foil`, `idioma`) e `tipo` (o filtro das pipelines; na nova pipeline, o tipo marcado);
  - `syncUrl()` escreve o estado com `history.replaceState` a cada mudança;
  - `applyUrl()`, no começo de `route()`, lê os parâmetros. Com parâmetros, o endereço manda; sem eles (os links das
    abas), a tela fica como estava;
  - grade ou lista e o tema são preferências de quem olha e não vão no endereço.
- **Polling:** `refresh()` busca as pipelines (a cada 1,5 s com algo rodando, senão a cada 8 s), e `renderAll()`
  redesenha.
- O arquivo é dividido em seções `// ---- assunto ----`: formatação, coleção, pipelines, detalhe da pipeline, nova
  pipeline, gráficos, selados, sets, redes, plano, admin, conta e, no fim, as rotas e a carga.

## Ajudantes que você deve usar

- `$('#id')` é o `querySelector`.
- `esc(texto)` escapa HTML. **Sempre** escape o que vem do banco ou de quem usa antes de pôr num template.
- `patch(el, html)` só reescreve o elemento quando o HTML mudou. Isso não reinicia vídeo, foco nem `<details>`
  aberto, e é o que deixa o polling invisível.
- `api(caminho, opts)` faz o `fetch`. As rotas de `OWN` (conta, compartilhamentos, negociações, avisos e pôr uma carta nas suas listas) nunca levam o
  `X-Cardline-Owner`: são sempre de quem entrou, mesmo vendo o perfil de outra pessoa. Ele lança `Error` com a mensagem do servidor (`e.message`, e `e.detail`
  quando ela vem como objeto); com 401, mostra a entrada.
- `json(corpo, 'PATCH')` monta as opções do `fetch` para mandar JSON.
- `money(usd)` formata o valor na moeda escolhida no topo; `sym('BRL')` dá `R$`; `nf` formata número.
- `store.get/set` guarda no `localStorage` só conveniências da página (jogo, moeda, tema). O que precisa valer em
  outro aparelho vai para o servidor (como as `prefs`).
- **Diálogos:**
  - o conteúdo vai em `$('#dlgbody').innerHTML`;
  - a classe se escolhe com `$('#dlg').className = 'dlg narrow'`;
  - abre com `showModal()`, mas só se `!$('#dlg').open`;
  - qualquer `[data-close]` fecha.
- **Ações da página da pipeline:** `data-action="..."` no clique delegado de `#view-run`. Depois da ação, o handler
  chama `refresh()`.

## Formulário da nova pipeline

- O tipo são as cartinhas (`.modecard`, rádio) de `#new-kind`, e o estado fica em `newKindValue` (`newKind()` lê). `data-kinds="abertura lacrados"` diz em
  que tipos o campo ou o grupo aparece, e quem mostra e esconde é o `applyKind()`. `data-video` esconde também quando o
  arquivo é uma foto (`syncDrop()`).
- `prepareNew()` aplica as opções da última pipeline (`S.me.prefs`). A chave dos parceiros sempre começa desligada.
- **As opções do vídeo** ficam no objeto `newVideo` (os nomes de `runs.options`: `overlay`, `colors`, `top_cards`,
  `list_progress`, `logo`, `brand`, `layout`, `mute`, `music`, `music_volume`, `narration`, `narration_mode`), que vem das
  `prefs` e vai no envio. O formulário só mostra a chave "Gerar o vídeo": ele é a etapa de antes (o que a leitura das cartas
  precisa), e o vídeo se ajusta depois.
- **O Estúdio** é a etapa de depois: `openStudio(pipeline, { tool, line })`, aberto pelo **Editar o vídeo** da página da
  pipeline (e pelo "Ajustar no vídeo" de cada fala do roteiro, na ferramenta Textos). O que muda vai sozinho para o
  servidor: as opções por `saveRunVideo` → `saveRunOptions` (um `PATCH` em fila; `withPending` não deixa a atualização da
  página desfazer), e os textos com o roteiro (`scriptPayload()`, `PUT /narration`). O servidor guarda o estilo mexido como
  o da próxima pipeline. Opção nova de vídeo entra no Estúdio (uma ferramenta ou um controle), no resumo (`videoSummary`) e
  no `PATCH`.
- **O quadro do Estúdio** é o `studioStage(caixa, { pieces, bg, aspect, … })`: as peças por cima de um quadro do vídeo, com
  os gestos (um dedo arrasta, dois fazem a pinça e giram), os encaixes e as regras de cada peça. O lugar guardado é só o
  que difere do padrão (`layoutOf`), no formato de `overlay.parse_layout`.
- As cores do overlay usam `setColors(caixa, cores)` e `readColors(caixa)`, na ferramenta Estilo do Estúdio: o seletor muda uma cor
  por vez (quadrado de saturação e brilho, matiz, código, conta-gotas onde o navegador tem), com sugestões, combinações
  prontas (`OV_THEMES`) e o contraste com o fundo. Os valores ficam nos `[data-ovcolor]`.
- O envio vai em partes (`uploadVideo`, 32 MB cada, por causa do limite do Cloudflare) e depois faz o
  `POST /api/runs?…`. As opções vão na query string, e as cores vão como `colors=#RRGGBB,#RRGGBB,#RRGGBB`.

## CSS e layout

As regras do visual (hierarquia dos botões, campos, listas, detalhes, gráficos, tabelas, imagens) e as armadilhas que
já quebraram o layout estão em `docs/design.md`. Leia antes de mexer, e atualize quando criar um padrão novo.

- **Estilo vidro (teste):** `glass.css`, carregado depois do `app.css`, refaz os tokens e as superfícies em vidro
  translúcido sobre um fundo vivo com as cores do jogo (`html[data-game]`): o `#bgfx` do `index.html` tem oito
  cartas sem desenho, em 3D, que só sobem e descem devagar (CSS puro, parado com o "reduzir movimento"; a paralaxe
  com a rolagem e o mouse saiu porque falhava). Os botões são lentes de vidro claro (`--lens`, `--lens-rim`,
  `--lens-glow` e o reflexo no `::before`); o de destaque ganha só um véu e o texto na cor do destaque (`--tint`).
  Nada colorido fica atrás de uma superfície de vidro, porque o desfoque espalha a cor: ao deslizar a carta, os botões
  Editar e Remover são lentes que surgem com o arraste (`--swl`/`--swr`, postos pelo `setSwipe`).
  Nos seletores (`.seg`), nas abas e no menu de baixo, a opção marcada fica numa lente só (`.glider`, do `glide()`), que
  escorre de uma opção para a outra seguindo o `aria-pressed`/`aria-current`: grupo novo com esses atributos já ganha o
  efeito, sem código.
  **Hierarquia (como o Liquid Glass da Apple):** a cor do destaque vai só na ação principal da tela (`.btn`; uma, no
  máximo duas por tela). A secundária é `.btn.ghost` (lente clara) e a terciária é `.linkbtn` (texto). Botão que se
  repete em cada linha ou cartão é sempre `ghost`. Opção marcada (seletor, chip, filtro aberto) é uma lente mais cheia,
  sem cor. Os campos (`input`, `select`) não são lentes: são um poço raso no vidro, sem desfoque próprio.
  Para voltar ao estilo de antes, tire o `<link>` do `index.html`. Superfície nova usa os tokens e já entra no vidro.

- As cores são tokens em `:root` (`--bg`, `--panel`, `--text`, `--muted`, `--accent`, `--up`, `--down`...),
  redefinidos para o tema escuro em dois lugares: `@media (prefers-color-scheme: dark)` e
  `:root[data-theme="dark"]`. Use os tokens, nunca cor solta (a exceção é a prévia das cores do overlay, que imita
  o vídeo).
- `[hidden]` tem `display: none !important`, então ganha das regras com `display: flex`/`grid`.
- **Celular primeiro:** confira em 390 px de largura, sem rolagem lateral
  (`document.documentElement.scrollWidth > innerWidth` tem de dar `false`).
  - Item de flex ou de grid com texto longo precisa de `min-width: 0`.
  - Um `input` dentro de linha flex precisa de `width: 0; flex: 1`, senão o tamanho mínimo dele alarga o diálogo.
- **Especificidade:** regras como `.switchrow` são declaradas depois de muita coisa. Para mudar uma linha
  específica, use dois seletores (`.runsets .switchrow`).
- **Detalhes** (carta, selado): chave e valor com `kv(rótulo, valor)` dentro de `<dl class="kv">`, e o título do
  grupo com `kvHead(título, ação)` (a ação do grupo fica à direita do título, como o "+ Mais uma" das cópias).
- **Selados:** cada linha de `sealed` é uma compra (quantidade e pago por unidade). A lista junta as compras do mesmo
  produto (`sealedGroups()`, por set e nome), e o detalhe (`openSealed`) mostra as compras uma a uma.
  A foto do selado sai sempre por `sealedImg(src)`: ela troca a foto do TCGplayer (fundo branco) pela recortada no
  servidor (`/lacrados/<produto>_<largura>.webp`, `sealed.cutout`), com a original de reserva.
- **Gráficos:** os de linha usam `timeChart()` (a área sob a linha principal vem de `areaUnder()`, com id fixo por
  gráfico, senão o `patch()` redesenharia a cada atualização). Legenda só com poucos itens: o que é de cada barra ou
  ponto vai no toque (tooltip) e na tabela. Tabela larga demais para o celular ganha `class="stack"` (cada linha vira
  um item de lista, com `data-label` em cada número e uma `td.brk` onde a linha quebra).
- Botão de ação destrutiva usa `.btn.danger`; link com cara de texto usa `.linkbtn`; chave liga/desliga é
  `<input type="checkbox" role="switch" class="switch">` dentro de `.switchrow`.

## Textos

- Tudo em PT-BR, curto e dizendo o que acontece ("Sai do estoque ao enviar (volta se a pipeline for excluída).").
- Nunca mostre e-mail de outra pessoa nem em perfil de outra pessoa. Use `userName(u)` e o `@nome`.
- `termos.html` e `privacidade.html` são públicas e entram também no popup do termo (`showTerms` pega o
  `#termo`). Não as transforme em partes do app.
