# Arquitetura

Como as peças do cardline se encaixam. O README explica o uso. Aqui fica o caminho de uma abertura do envio ao
vídeo pronto, e onde cada coisa mora.

## O caminho de uma abertura

1. **Envio** (página, `uploadVideo` no `app.js`). O vídeo vai em partes de 32 MB, porque o Cloudflare do plano
   grátis recusa requisições com mais de 100 MB:
   - `POST /api/uploads` recebe o nome e o tamanho e devolve um `id`;
   - cada parte vai num `PUT /api/uploads/{id}?offset=…`;
   - uma parte repetida, ou fora de ordem, recebe 409 com o tamanho que já chegou.
2. **Criação** (`POST /api/runs?upload={id}&kind=abertura&…`, em `server.upload`). O servidor confere:
   - o plano: limite do dia, e a liberação para os parceiros, obrigatória no grátis;
   - a conferência com IA (só o administrador);
   - o logo, o selado, a moeda e as cores;
   - se o arquivo é mesmo vídeo (`video.probe`).

   Depois chama `pipeline.create_run`, que:
   - grava a linha em `runs`, com status `queued` (ou `held`, se o limite do dia já foi usado);
   - grava as opções em `runs.options`;
   - cria a pasta `runs/u<dono>/<id>/`, move o vídeo para lá e cria as linhas de `run_steps`;
   - recusa vídeo repetido (`video_sha1` é único).

   As opções usadas viram as `prefs` da conta, e o `Runner` acorda.
3. **Execução** (`server.Runner`, uma thread). Pega a próxima pipeline `queued` e roda
   `python -m cardline run ID` num subprocesso, uma por vez, com o log em `pipeline.log`.
   - **A ordem da fila** é `runs.queue_pos` (`pipeline.QUEUE_ORDER`): quem entra na fila (criar, liberar, reprocessar)
     vai para o fim (`QUEUE_END`), de todas as contas. O Admin → Fila muda a ordem (`pipeline.reorder`), tira uma da
     fila (`Runner.dequeue`: fica `interrupted`, e "Continuar" põe de volta) e para a que está rodando (`Runner.stop`).
   - O subprocesso abre um grupo de processos próprio (`start_new_session`): parar manda SIGTERM ao grupo (o ffmpeg e a
     voz vão junto) e, depois de 10 s, SIGKILL. A pipeline parada fica `interrupted`, com o `resume_from` do ponto guardado.
   - O `Runner` escolhe a próxima e tira uma da fila sob o mesmo lock: a que já saiu da fila só para pelo `stop`.
   - O processo grava o progresso em `runs.progress` e `runs.message` (até ~3 vezes por segundo) e o estado de cada
     passo em `run_steps`.
   - **As etapas de dentro do passo** (`run_steps.parts`, JSON): o "Identificar cartas" avisa cada etapa da receita
     (`scan.Stages`: o plano, o começo de cada uma, as puladas e as que vieram do estado guardado), e o `RunContext` grava a
     fração, a mensagem e os tempos de cada uma. A página mostra as etapas embaixo do passo, cada uma com a barra dela; a barra
     do passo (`runs.progress`) soma as etapas pelo peso de cada uma (a mediana do tempo dela nas últimas pipelines do mesmo
     jogo e tipo, `pipeline.part_weights`), então anda e não zera.
   - Se o servidor cair, a pipeline vira `interrupted` e continua de onde parou. Na identificação, "de onde parou" é o último
     ponto guardado (abaixo), sem ler o vídeo de novo; vale também para o processo que o sistema matou sem memória.
4. **Passos** (`pipeline.STEP_FUNCS`):

   | Passo | O que faz | Grava |
   |---|---|---|
   | `scan` | A receita de etapas (`scan.RECIPE`): as comuns aos três jogos e as de cada jogo e jeito de gravar (a pilha em seis etapas, o álbum, o título e o rodapé de Magic, o idioma de Pokémon). Antes das etapas marcadas com `resume` (as cópias, logo depois de ler o vídeo, e as cartas, depois da pilha), o estado fica guardado em `etapas/` (`scan._save_state`; o que ele depende, em `<etapa>.json`, pelo `resume.py`). "Rodar de novo daqui" num desses pontos (`resume_from = "scan:events"`) recomeça ali; se o vídeo, os sets ou o jeito de gravar mudaram, o guardado não vale e a fila recusa. Lê frames a 10 fps e casa cada um com o índice SIFT dos sets (homografia e RANSAC). Separa a carta do topo da pilha, agrupa em boosters, deduz a foil pela estrutura (Lorcana) e o idioma pela imagem que casou melhor. | `scan.json`, `track.json`, `crops/`, `runs.recorded_at` |
   | | **Reconferência** (no fim do `scan`): a carta que firmou com menos de 60 pontos é comparada de novo, pelo recorte, com o índice completo do set (`scan._recheck`). Se outra carta do set tem bem mais pontos (1,5x e pelo menos 6 a mais), ela toma o lugar e a escolhida vira alternativa (`rechecked` na carta). Corrige a foil com brilho forte lida como outra carta de mesma moldura | |
   | | **Modo de gravação** (`options.video_mode`, só cadastro em vídeo; vazio = automático): `pilha` liga o modo pilha mesmo com a câmera andando, `mesa` fica só no rastreio, `fichario` usa o segmentador de página (`_segment_grid`), sem o rastreio nem a pilha. O modo que valeu (o escolhido ou, no automático, o que o scan decidiu) fica em `scan.json` (`video_mode`) e a página o deixa marcado ao editar | |
| | **Pilha** (`pile.py`, só cadastro em vídeo): se quase todas as cartas achadas estão no mesmo lugar do quadro, o scan troca a segmentação de página (uma cópia por carta que some por mais de 3 s) pela de pilha (uma cópia por ilustração, que se junta de volta em até 1,5 s), reconfere os quadros sem carta com o índice completo dos sets do scan e, com `pile_more_sets`, dos outros sets indexados (os que casam com folga entram nos sets do scan) | |
   | `verify` | (opcional, só administrador) um modelo de visão do Ollama lê nome e número de cada recorte e marca divergências | `scan.json` (`check`) |
   | `foil` | (opcional) `foilvision.py`: recorta cada carta em até 8 quadros do intervalo em que aparece, compara com frases sobre foil e carta comum (CLIP, sem treino) e grava a média em `foil_score`. As notas acima de `foil_scan.threshold`, em carta sem acabamento definido, viram sugestões em "Para conferir"; só a confirmação da pessoa muda o `foil`. Não roda na abertura de Lorcana (a estrutura do booster já diz) | `scan.json` (`foil_score`, `foil_scan`) |
   | `prices` | Busca os preços de hoje dos sets (o set já buscado hoje fica como está) e fixa o preço da abertura de cada carta: `price_usd` e `price_key`, que não mudam mais. Sem valor pago, usa o preço de mercado do booster (`paid_market`). | `scan.json`, `price_history`, `runs.paid*` |
   | `commit` | Põe as cartas na coleção, atualizando no lugar as que esta pipeline tinha posto (o id da cópia não muda), sem trazer de volta as que saíram da coleção nem desfazer o acabamento corrigido nela, e grava o valor do dia. Os selados vão para `sealed`. Vídeo de parceiro não registra nada. | `collection`, `sealed`, `user_values` |
   | `clips` | (só abertura) `clips.py`: o clipe de cada carta registrada. Usa o trecho contínuo em que a carta aparece firme no `track.json` (até 3 s; duas leituras fracas seguidas ou um buraco no rastro fecham o trecho), lê o vídeo a 30 fps e endireita a carta em cada quadro (`warpPerspective` com a média dos contornos vistos perto, pesada pelos pontos). Sai um MP4 mudo de 512×714, com o quadro mais nítido de pôster, na mídia do exemplar (`copy_media`, `source = scan`). A carta que já tem clipe não é refeita; a que aparece pouco fica sem. O cadastro faz o clipe sob demanda (`POST /api/collection/{id}/clip`) | `data/media/` |
   | `overlay` | Gera o vídeo com a capa, as etiquetas, o painel do topo, o resumo e o som | `overlay.mp4`, `overlay.jpg` (capa), `overlay.json` (tempos, sons, cartas da capa) |
   | `narrate` | (opcional) Escreve o roteiro (o modo `narration_mode`: voz, texto ou os dois), grava as falas com o XTTS, confere com o Whisper, mistura e, se alguma fala vai na tela, redesenha os quadros com os textos (`captions.py`). A música de fundo (`music.py`, a opção `music`) entra aqui também, então o passo roda com o roteiro ou só com a música | `narrado.mp4`, `narracao/` |

   - O **cadastro** para no `commit`: não tem valor pago nem vídeo. Ele aceita uma foto no lugar do vídeo
     (`photo.py`): o scan lê um quadro só, e cada carta firme nele é uma cópia (`scan._photo_events`). Sem os sets
     escolhidos, `scan.photo_sets` procura a foto em cada set com o índice inteiro dele, porque o índice leve com todos
     os sets, que no vídeo soma dezenas de quadros, num quadro só acha uma carta ou duas. As cartas que essa busca
     casou (`seen_cards`) ficam com todos os pontos no índice do scan: com muitos sets o scan usa o índice leve, e na
     #78 uma carta que casava com 67 pontos no set dela casava com 7 nele e sumia. Com os sets escolhidos e muitos
     deles, a busca roda só nos escolhidos, para achar essas cartas.
     No scan da foto, as reimpressões da mesma arte dividem os votos, então ele casa `PHOTO_CANDIDATES` candidatas
     (não só `PHOTO_CARDS`), e `scan._card_sized` tira o match com um tamanho que nenhuma carta da foto tem (a arte do
     planeswalker num emblema dava uma "carta" com o dobro do tamanho, por cima das vizinhas).
   - Os **selados** trocam `scan`, `prices` e `commit` por versões para boosters fechados (`packs.py` e
     `sealed.py`). Eles também aceitam uma foto: `packs.photo_boosters` acha o booster mais visível, tapa ele de
     cinza e busca de novo, até não sobrar nenhum, porque o matcher acha um booster por set em cada busca. A foto
     não gera vídeo: o `create_run` desliga o overlay, e os passos dele e da narração ficam pulados. Com os
     boosters tapados, `packs.photo_products` compara a foto com as fotos dos outros selados dos sets
     (`product_refs`, índice em `data/cache/index/products-<jogo>.npz`). Entram os sets com a foto do booster e os que
     só têm produtos no TCGplayer: os Illumineer's Quest (o kit é o selado do set) entram pelo grupo do tcgcsv
     (`catalog.sync_quest_sets`), porque o Lorcast só lista o Q3. A proporção do objeto é conferida contra a da foto
     oficial dele (`Matcher(relative_aspect=True)`), senão um kit largo seria descartado como "não é uma carta". O lugar de cada objeto vem dos pontos que
     casaram (`Match.points`), e o que casa com outra parte do mesmo objeto vira mais uma sugestão dele. Cada objeto
     vai para `unsure` (`reason: "product"`); `packs.resolve_product` o transforma num item com `product: true`, que
     `sealed.price_packs` cota pelo produto e `register_packs` registra à parte dos boosters do set.
   - O **carrossel** (`carousel.py`, `options.output = "carousel"`): `deckart.render_carousel` monta o `carousel.Deck` (o
     formato e a carta especial vêm da lista como ela está agora, `lists.deck_format`/`lists.featured`; o link do QR é o
     `public_url` + `/@handle#/colecao/listas/<id>`), baixa a imagem grande da carta da capa (`<id>.large<ext>`, ao lado da do
     catálogo; sem rede, a do catálogo) e grava as páginas, o ZIP e a capa em `deck.jpg` (o feed usa). As opções ficam em
     `options.carousel` (`carousel.clean`: só o que difere de `DEFAULTS`), mudam pelo `PATCH /api/runs/{id}` (`carousel`)
     e vão para `prefs.carousel` sem a capa. `carousel.layout` diz quantas cartas cabem (24 na primeira página da lista,
     30 nas seguintes) e `paginate` reparte, guardando uma linha na última para o QR. O
     formato do deck é `lists.format` (NULL é o normal) e `lists.featured` (a carta do Coconut), esquema 48; as regras do
     formato ficam em `games.Game.deck_formats` e entram em `lists.deck_rules` e nos avisos. O fundo das páginas da lista é
     `data/carrossel/fundo-<jogo>.png` (`carousel.PAGE_BG`, fora do git), quando existe.
   - O **deck** (`deckart.py`, "Exportação" na página) não tem vídeo enviado: `create_deck_run` cria a pipeline a partir de um
     deck ou de uma coleção da aba Listas (o `video` fica vazio e o `video_sha1` é uma marca única), com três passos.
     `options.output` diz o que sai (`image`, `video` ou `carousel`; as de antes da escolha geram os dois) e dá o nome do último passo
     (`pipeline.label` com as opções); `options.background` é o fundo (`deckart.backdrop`: o do site com as cartas a 20%
     (`site_backdrop(cards=)`), liso, a arte da carta mais cara ou o `fundo.jpg` enviado). `update_deck_option` muda os dois
     depois e marca o último passo para gerar de novo. O vídeo no estilo desenho (o padrão) usa as mãos do modelo de desenho
     mais novo (`deckart.drawn_model`: um modelo em chroma key com `"style": "desenho"` no `info.json`), em
     `DrawnChromaDeckVideo`: o mesmo `Model.render` do realista, com `Model.drawn` (a carta sem sleeve, `card_canvas`, com o
     traço escuro em volta; a lateral com a borda clara das cartas, `EDGE_COLOR`; sem o grão da câmera; a luz do verde pela
     metade, `DRAWN_LIGHT`), sobre o fundo do desenho e com o painel do topo e a etiqueta do desenho. O modelo de desenho é
     preparado em duas passadas (`analyze(drawn=True)`): o contorno preto da mão não entra no contorno da pilha (`_near`), a
     carta de cima corrige a pilha em todo quadro sem mão e parado (mesmo com uma puxada aberta) e, onde o rastreio
     escorregou entre dois quadros desses (a mão arrasta a carta de cima devagar e o contorno ia junto), a segunda passada
     usa a pilha em linha reta entre as duas cartas achadas (`_drift_fix`). Sem modelo de desenho (ou se ele não serve), o
     polegar desenhado de antes (`DeckVideo`). O vídeo `options.style = "realista"` sai do modelo escolhido
     (`options.template`; `deckart.video_models` lista os que a conta pode usar, o padrão primeiro, e `pick_model` escolhe):
     - **em chroma key** (`ChromaDeckVideo`, `chroma.py`; os modelos ficam em `data/modelos/m<N>/`, com o vídeo, o
       `info.json` e o `poster.jpg`, e o administrador os envia em Admin): `chroma.analyze` prepara uma vez
       (`preparo/modelo.json`): as cores (`find_keys`: o fundo é o que domina a beirada, as cartas a outra cor forte do meio),
       a carta de cima da pilha em cada quadro (o contorno da pilha inteira dá o movimento da câmera, `track_pile`, pelos
       lados que concordam; nos quadros sem mão perto, a própria carta de cima corrige o lugar), as puxadas (`flicks`: o verde
       que passa da pilha, menos o que fica sempre fora dela, com a carta do tamanho da pilha encaixada nele, `fit_card`, até
       sair da tela; a que volta para a pilha é só uma mexida) e a mão à vista em cada quadro. `chroma.plan` monta o roteiro
       (as puxadas em ordem, emendadas em quadros sem mão), e `Model.render` desenha cada quadro: a pilha é desenhada e fica
       parada (`pile_layer`: as sleeves da lateral e a carta de cima na sleeve, `sleeve_canvas`, com a cor escolhida em
       volta da carta, o fio do plástico e o véu fosco), e cada quadro do modelo é levado até ela por uma homografia (a pilha
       dele cai em cima da desenhada). Do modelo entram só a mão (`Model.layers`: começa na pele com luz que vem de fora da pilha e
       cresce para o que não é carta nem fundo fora dela, como o dedo na sombra; em cima da carta, a mão é tudo o que não é
       verde; o contorno vira uma curva macia (`smooth_outline`); a cor é o brilho do modelo com a cor da pele com luz em
       volta, sem o verde e o rosa que vazam; e onde o vídeo do modelo acaba a mão some aos poucos) e a
       luz macia, também no tempo (a sombra no fundo, tirada do rosa, e na carta de cima, tirada do verde); a carta puxada
       segue a verde do modelo pelo caminho suavizado (`smooth_path`: começa na pilha e só anda para o lado), com o borrão do
       movimento. O fundo
       `options.background` (sem ele, a Mesa, o `playmat_backdrop` visto de cima) e a cor `options.sleeve` valem aqui;
     - **uma filmagem base** (`PlateDeckVideo`):
     a filmagem base (`plate.py`: um modelo, o cadastro em pilha do administrador com `options.base`; `plate.bases` lista os
     que a conta pode usar, sem os `base_private` para as outras, e `options.template` escolhe um) com as cartas da lista no
     lugar das filmadas. `plate.analyze` prepara a base uma vez (em `<pasta da pipeline>/base/`: `base.json` com a pose de
     cada carta em cada quadro, `luz.npz` com a luz delas e `limpas/` com a placa limpa de cada uma): o recorte
     (`base_crop`), as âncoras do `track.json`, o KLT com a carta parada, o ECC com a textura da própria carta na troca, a
     zona do dedo (`finger_zone`), os títulos gravados por cima (`skip`), a filmagem muda (`silent`) e a nota de cada troca
     (`score_cycles`). `plate.plan` monta o roteiro com as trocas de nota maior (a carta parada de cada ciclo e, entre elas,
     um chicote de no máximo `WHIP` quadros feito na hora), `Base.compose` troca a carta com a luz e o borrão do movimento e
     põe por cima o dedo de verdade (`Base.finger`: o que difere da placa limpa, tem a cor de pele do próprio quadro e
     atravessa a borda da carta pela zona do dedo, sólido e com a borda suave). O som é o da filmagem nos mesmos quadros
     (`plate.audio`), e os sons de deslizar dela (`plate.swipes`) entram no vídeo desenhado e na filmagem muda. `scan` ("Ler a lista") escreve o `scan.json`
     com uma entrada por cópia (sem instante, pacote nem recorte) e baixa a imagem que falta. `prices` é o de sempre (o preço
     fica com o `uid` da cópia ao ler de novo). `overlay` gera `deck.jpg` (a grade com o selo da quantidade e o total) e,
     no vídeo, `overlay.mp4` (a pilha desenhada, o modelo em chroma key ou a filmagem base, e a imagem no fim). Não registra
     na coleção, não entra no "pipeline repetida" e não abre o Estúdio (`VIDEO_KINDS`), mas vai para as redes (`POST_KINDS`).
5. **Acompanhamento:** a página consulta `/api/runs` a cada 1,5 s enquanto algo roda.
   - **Para conferir** (`scan.json`, `unsure`): o que o scan viu sem certeza fica fora das cartas até a pessoa
     escolher. Na abertura, `scan._missing_cards` cria um item por carta que falta para fechar o booster (até 2; mais
     que isso é carta repetida), no maior intervalo entre duas cartas, com as cartas que passaram de leve como
     sugestões e, em Lorcana, a raridade que falta (`foil.missing_rarity`). Na foto, `scan._weak_photo_cards` cria um
     item, com o recorte, para cada carta que casou entre `PHOTO_MIN_INLIERS` (6, o menor match verificado) e `MIN_INLIERS`:
     sem outros quadros para firmar, o que casou de leve vai para conferir em vez de sumir. `collection.resolve_unsure`
     transforma o item na carta escolhida (`manual`, `from_unsure`), e `dismiss_unsure` o descarta para `dismissed`.
     No cadastro em vídeo, `scan._weak_video_cards` cria um item para a carta que ficou `GRID_MIN_RUN` frames à vista
     sem firmar.
   - **Sets do cadastro em vídeo:** `scan.detect_sets` usa um índice leve com todos os sets do jogo, casado em lotes
     de sets (`light_batches`, `LIGHT_BUDGET` descritores por lote): os pontos de cada frame são achados uma vez e
     casados com um lote de cada vez, e os grupos de arte (reimpressões) são calculados com todos os sets juntos
     (`index.all_art_groups`, só pelos hashes). Sem os lotes, os 115 sets de Magic passavam de 26 GB de RAM. Com
     dezenas de sets o índice leve perde cartas. Por isso `_confirm_sets` confere com o índice inteiro cada set visto de leve (a partir de
     `SET_CANDIDATE_INLIERS` pontos), nos frames em que ele apareceu melhor; os que não firmam vão para `weak_sets`
     no `scan.json`. A página muda os sets com `PATCH /api/runs/{id}` (`sets`), que grava o `set_hint` e marca para
     identificar de novo (`pipeline.update_sets`).
6. **Correções:** editar, remover ou restaurar carta e "Sanitizar" mudam o `scan.json` e chamam
   `pipeline.mark_stale`, que marca os passos seguintes como `stale`. "Reprocessar" (`POST /api/runs/{id}/rerun`)
   refaz só o que ficou desatualizado. Mudar uma opção do vídeo (moeda, logo, cores, cartas da capa, narração)
   marca o `overlay` como desatualizado.
7. **Redes:** `POST /api/runs/{id}/posts/{rede}` publica em segundo plano (`PostJobs`).
   - YouTube: upload retomável. O vídeo sai privado até o projeto do Google passar na auditoria.
   - Instagram: o Instagram baixa o Reel por um link assinado do próprio cardline.
   - TikTok: não tem API, então a página só vincula o link e recebe os números à mão.
   - Publicações programadas ficam em `scheduled_posts`; a thread `agenda` publica na hora.

## O banco (SQLite, `data/cardline.db`, esquema 49)

| Tabela | Guarda |
|---|---|
| `sets`, `cards` | catálogo dos três jogos (Lorcana sem prefixo; Magic `mtg-`, Pokémon `pkm-`), com preço de hoje (`usd`, `usd_foil`) |
| `price_history` | preço de cada carta por dia (o "preço na abertura" sai daqui) |
| `runs`, `run_steps` | pipelines (tipo, jogo, dono, valor pago, `options` JSON, status) e o estado de cada passo |
| `collection` | cópias de cartas de cada conta (da pipeline ou à mão), com o preço da abertura e o estado de conservação (`condition`, `condition_by`) (`list_pin` ficou sem uso na 37); a de pipeline guarda a carta do scan (`scan_uid`) e se foi corrigida na coleção (`edited_at`); `tradable` marca a cópia liberada para troca mesmo completando uma lista |
| `lists`, `list_cards` | as listas de cada conta (coleção a completar, pela carta; ou deck, pelo nome), compartilhada ou exclusiva (`exclusive`), na ordem do dono (`position`); e as cartas de cada uma. `live`, `rule` e `public` ficaram sem uso na migração 27 (a lista viva saiu, e a lista tem a visibilidade da conta) |
| `copy_media` | as fotos e os clipes de cada exemplar (`media.py`): tipo (`photo`, `clip`), o que mostra (`role`), de onde veio (`envio`, `scan`, `qualidade`), a capa e as medidas. Os arquivos ficam em `data/media/<id>.jpg|.mp4` e `<id>-poster.jpg`, sem a conta no caminho (a troca move só a linha); `media.purge` apaga os que ficaram sem linha |
| `copy_lists` | a escolha do dono, no exemplar, de cada lista: `pin` 1 fica (a lista pega este antes dos outros; a carta entra na lista, e o deck cheio ganha mais uma cópia), 0 não fica (a lista nunca usa este) |
| `collection_out` | cartas de pipeline que saíram da coleção (removidas ou trocadas): reprocessar não as traz de volta |
| `push_subscriptions` | os aparelhos que recebem os avisos com o site fechado (Web Push): o endereço do serviço de push e as chaves de cada um |
| `notifications` | os avisos de cada conta (pipeline que terminou ou falhou, mudança numa negociação), até 100 por conta; os não lidos da mesma negociação viram um só (`count`); `pushed_at` marca o que já foi para os celulares |
| `trades`, `trade_items` | negociações entre duas contas (uma aberta por par; o aceite de cada um guarda a versão dos itens) e o que entrou nelas: cópias de cartas e unidades de selados (`sealed_id`) |
| `sealed` | selados (produto do TCGplayer, quantidade, quantos já foram abertos, valor pago e de registro) |
| `sealed_prices` | o preço de mercado de cada selado por dia (`product_id`, `day`), gravado ao adicionar e a cada atualização de preços: o gráfico do detalhe do selado |
| `user_values` | valor da coleção por conta, jogo e dia (gráfico "Valor da coleção por data") |
| `posts`, `post_stats`, `scheduled_posts` | vídeos nas redes, os números lidos a cada vez e o que está programado |
| `users`, `sessions`, `shares` | contas (plano, `@nome`, público/privado, `prefs`), sessões (só o hash do cookie) e compartilhamentos por e-mail (ou pela conta, quando vêm de uma negociação: `user_id`) |
| `jobs` | atualizações disparadas na página (preços, números das redes, sincronização de sets, com fila) |
| `partner_runs` | pipelines criadas no Admin com um vídeo liberado para os parceiros |
| `follows` | quem segue quem (`status`: `ok`, ou `pending`, o pedido para seguir um perfil privado); o seguidor aceito vê o perfil (`auth.can_view`) |
| `events` | os cards do feed do Início (`feed.py`): pipeline pronta (`run`, nasce da `runs` em `sync_runs`), troca concluída (`trade`, de `sync_trades`, com a outra pessoa em `data.other`), lista que avançou (`list`) e marcos (`cards`, `value`), um por `ref`; `silent` só marca o que já existia |
| `reactions` | a reação 🔥 de cada conta num card |
| `comments` | os comentários de cada card do feed (até 280 caracteres); apagam quem escreveu, o dono do card e o administrador |
| `pet_defense`, `pet_assists` | a defesa de cada lugar, por conta (`petdefense.py`): o nível de agora, o recorde, o começo da rodada (`since`) e, num JSON, a última falha, as últimas rodadas e o que rendeu; e a ajuda de um bichinho na defesa de outra conta, por dia, que vira moedas para ele |
| `pet_pulls`, `pet_cards` | o gacha (`pet.derive`): cada pipeline que virou monstrinho (as cartas escolhidas, as de fora, a raridade e o brilho) e as cartas travadas de cada conta |
| `pet_gear` | o baú de equipamentos de cada conta (`petgear.py`): o tipo, o desenho, a raridade, o nível, a pedra, quem usa (`pet_id`) e de onde veio |
| `pet_looks` | o visual do bichinho que a conta comprou ou ganhou (`petlook.py`): a tinta, o chapéu, o rastro |
| `pet_bosses`, `pet_boss_hits` | o chefão de evento de cada trecho de seis horas (a vida que sobra, quando caiu) e o que cada conta bateu nele, com os combos e se já recebeu o prêmio |
| `pet_live` | a luta ao vivo (`petlive.py`): cada rodada da Reunião e dos chefões, a mesma para todos no lugar, com a sala de quando ela abriu, as ações ao vivo (quem entrou, saiu ou trocou o foco), quando fechou e a parte de cada bichinho; fica dois dias |
| `pets`, `pet_events`, `pet_battles` | o bichinho de cada conta (`pet.py`): um ativo e os do salão (os que morreram e os aposentados), com o estado num JSON (`state`: as barras, a saúde, as forças, a afinidade com cada elemento, a comida, as moedas e o que a rede aprendeu), o elemento e o lugar (`place`) em colunas, para achar quem está onde; o diário dele (`ref` garante uma vez só: a pipeline, a visita do dia; o boletim da hora, `kind` `report`, `petreport.py`, guarda os números em `data` e se refaz por cima a cada conta); e as lutas, com as jogadas para a reprise |

As migrações ficam em `db.MIGRATIONS` e rodam em `db.connect`. Os backups antes de cada mudança de esquema ficam em
`data/cardline-antes-v<N>.db`.

## O servidor (`server.py`)

- **Middlewares, de fora para dentro:**
  - `CanonicalHost`: quem chega pelo Cloudflare vai para https e para o domínio público, com redirecionamento 308.
  - `CacheRules`: define o `Cache-Control` de cada resposta.
    - API: `no-store`.
    - Arquivos com dono, e a raiz (que redireciona por usuário): `private`.
    - Catálogo público (`/img`, `/set-icons`, `/vozes`): cache livre.
    - Página: `no-cache`. O `app.js`, o `app.css` e o `glass.css` pedidos com a versão atual no endereço (`?v=`, o
      começo do md5, que o `page_html` põe no HTML) ficam um ano (`immutable`): no plano grátis o Cloudflare às vezes
      atende o Brasil pelos EUA ou pela Europa, e revalidar cada arquivo era uma ida e volta até o PC de casa.
    - Logos (`/brand/`) e ícones: um dia.
  - `AuthGate`: toda a `/api` exige sessão, menos `/api/auth/*` e `/api/profiles/*`. As negociações
    (`/api/trades`) são sempre em nome de quem entrou: a página nunca manda o `X-Cardline-Owner` para elas.
    - O cabeçalho `X-Cardline-Owner` mostra os dados de outra conta, só com `GET`, se ela for pública ou tiver
      compartilhado.
    - Sem sessão, só as rotas de `PUBLIC_READ` de um perfil público.
    - Com `Authorization: Bearer cl_…`, quem entra é um token de acesso (`with_token`, antes até do `/api/auth`):
      só as rotas do escopo (`auth.TOKEN_SCOPES`, uma lista do que pode), só a conta de quem criou, e o `Viewer` leva o
      `scope`, então `auth.is_admin` responde não. As rotas `/api/tokens` (criar, listar, revogar) só aceitam a sessão.
- **Páginas:**
  - `/` leva quem entrou para `/@nome` (302); sem sessão, é a entrada.
  - `/@nome` é a mesma página com `data-profile`.
  - `/termos` e `/privacidade` são públicas.
  - `/runs/{id}/…` serve os arquivos da pipeline, com a conferência de quem pode ver (`SHOWN_FILES`, link
    assinado para o Instagram).
- **Trabalhos de fundo:**

  | Trabalho | O que faz |
  |---|---|
  | `Runner` | roda as pipelines, uma por vez |
  | `SyncJob` | roda o `cardline sync`, com fila no banco que continua depois de reiniciar |
  | `Task` | atualiza preços e números das redes, por conta e uma de cada vez |
  | `PostJobs` | publica nas redes |
  | `agenda` | publica o que foi programado |
  | `uploads` | guarda na memória os envios em andamento |
- **Configuração:** `Settings` vem de `config.load_settings()`, com o `cardline.toml` e, por cima, o
  `data/config.toml`. `acct(user_id)` é o `Settings` com as credenciais e os logos de uma conta
  (`settings.account`).

## O bichinho (`pet.py`, `petbrain.py`, `petart.py`)

- **O tempo:** o estado fica em `pets.state` e anda quando alguém olha (`pet._open` chama `advance`, em passos de 15
  minutos: as barras, a saúde, o que o lugar dá e a morte). Quem olha o bichinho de outra pessoa não grava nada. A
  agenda do servidor passa a cada 10 minutos (`pet.sweep`): enterra quem morreu e avisa o dono, uma vez por episódio,
  da fome, da doença e da velhice (o sino e o push). Ela só grava se o estado não mudou enquanto fazia a conta.
- **A semente** (`pets.seed`, das cartas da pipeline) decide a aparência (`petart._genes`), o temperamento
  (`petbrain.temperament`), o talento em cada força (`aptitude`), quanto ele vive (`lifespan`) e os gostos (`taste`,
  `fondness`, `sensitivity`). Nada disso fica no estado: sai de novo da semente.
- **A aparência que é dele** (além da semente): `state.quirks` (o jeito, sorteado no nascimento: o lado, a orelha
  caída, a mancha, o dente, os olhos de duas cores; para os de antes, sorteado uma vez do id e da semente),
  `state.origin` (o tom da arte das cartas de origem, `origin_hues`, com as imagens de `ART_DIR`, que o servidor
  aponta para `settings.images_dir`), `state.fed` (a média da barra de comida, em `advance`) e `state.deeds.defense` (o
  recorde dele na defesa, em `petdefense._reward`). `marks(state)` tira daí a história que o desenho mostra (as
  cicatrizes pelas `losses`, a barriga ou o magrinho, a medalha), e `rhythm` o ritmo da cena (vai em `habits`).
- **O elemento** (a natureza) é o de nascimento, na coluna `pets.element`, e não muda (`_element`; só o nascido sem
  elemento desperta, na primeira afinidade que chega a `AFF_MIN`). A afinidade (`state.aff`) decide o segundo
  (`element2`, com folga para não ficar trocando), que entra na paleta, no treino e no tempero do poder. `ELEMENTS` diz a força que cada um puxa e segura e o
  que muda nos sentidos da rede (`tune`); `WHEEL` e `edge` dizem quem vence quem.
- **As formas** (`_grow`): a fase vem da experiência; a forma (jovem), a marca da criação (adulto, `_style`) e a
  segunda forma (veterano) ficam no estado e mudam o desenho.
- **Os cuidados** (`act`): os catálogos `ITEMS`, `PETTING`, `SCOLDS` e `PLAYS`. Cada tipo tem o efeito nas barras e as
  ligações que molda (`petbrain.mold`), na medida do gosto do bichinho.
- **O treino:** `train` roda a rede (obedece ou teima) e, se obedece, guarda `state.game` (o `token`, o rastro da
  decisão e a facilidade) e devolve o mini jogo. A página joga (`PET_GAMES`, no `app.js`) e manda a nota de 0 a 1 para
  `train_finish`, que vale uma vez, em até 10 minutos. A nota vem do navegador e é aceita como veio: nada de valor
  depende dela (`docs/decisoes.md`). `solo` pula o jogo, com a nota tirada do foco.
- **Os lugares** (`PLACES`): o lugar fica no estado e na coluna `pets.place`. `view` devolve em `scene` os bichinhos
  das contas que quem olha pode ver (`feed.visible`) e que estão no mesmo lugar, até 6. No rancho não aparece ninguém.
  O treino é num lugar, o campo (`TRAIN_PLACE`): `train` leva ele até lá antes (com `_travel`, que para a defesa de onde
  ele estava), `train_finish` dá mais com os amigos acordados de lá (`company`), e parado lá `advance` repete o último
  treino sozinho (`drill_stat`, contado em `state.stay.drills`). O campo e o rancho não têm defesa (`petdefense.OF`).
- **Os itens do rancho** (`petranch.py`, tabela `pet_decor`): a máquina (`spin`, `roll`, `give`), os lugares (`arrange`,
  `slots`) e o efeito (`effects`). O que está posto vai para `state.home` (`[[chave, nível], ...]`, posto em dia pela
  leitura do dono, pela troca da reserva e pelo nascimento), e `advance` usa só isso: os multiplicadores do descanso, da
  fome, da alegria, da saúde e do envelhecer, e o que acontece de tempos em tempos (`_home_tick`: colher, a afinidade, a
  prática, a experiência e o costume na rede), com um relógio por item em `state.home_t`.
- **As pipelines** entram pela leitura do dono (`pet.absorb`, em `GET /api/pet`): as `runs` que terminaram ou falharam
  desde o nascimento, uma vez cada (`pet_events`, `UNIQUE (pet_id, kind, ref)`), até 20 por leitura. Vale também para
  as pipelines da linha de comando, e o `pipeline.py` não sabe do bichinho.
- **A rede** (`petbrain.py`): 354 neurônios de integrar e disparar com vazamento, em numpy, em populações: os sentidos
  (`SENSES`, Poisson na taxa do que ele sente), o humor (`MOODS`) e os motores (`EXPRESS`, `DECIDE`, `FIGHT`), com
  inibição lateral dentro de cada grupo. A decisão é de quem disparou mais (`Activity.winner`). O temperamento sai da
  semente; o hábito enfraquece o estímulo repetido; o elogio, a bronca e a nota do jogo mexem só nas ligações que
  chegam nos motores (`trace` e `learn`), e o costume de cada cuidado nas que ele molda (`mold`), então o aprendizado
  cabe no JSON. A mesma semente, o mesmo estado e o mesmo `salt` dão os mesmos disparos, e os testes dependem disso.
- **O desenho** (`petart.py`): quadros de 24×24 em texto (cada caractere é o índice de uma das vinte cores, em base
  36), gerados da semente, do corpo (nove famílias, sorteadas no nascimento com o peso do elemento e guardadas em
  `state.body`), dos elementos, da fase, das formas e da criação. A luz é de 16 bits: cada parte grande é um volume, e a
  distância até a borda dá a curva (`_levels`); o contorno é escuro embaixo e da cor do corpo em cima (`_render`). O
  desenho do bichinho mora no servidor para ser testado e sair igual em toda tela. A página pinta cada quadro uma vez
  numa tela pequena (`petBlit`), desenha o cenário de cada lugar (`PET_SCENES`, `petLayout`, `petDraw`; as coisas paradas
  também ficam guardadas em tela, `petPropCanvas`) e a animação de cada cuidado (`PET_FX`, pelo `fx` que o servidor
  devolve em cada resposta: o tipo, o gosto, o quanto ele gostou).
- **O equipamento** (`petgear.py`, tabela `pet_gear`): o baú é da conta, e um item por bichinho (`pet_id`). O item é
  o tipo, o desenho, a raridade, o nível, a pedra e a semente; o nome, o material, os bônus e o poder saem disso
  (`describe`). O desenho do bichinho recebe o tipo, o desenho e as cores (`petart.sprite(gear=...)`). Morrer ou se
  aposentar devolve o item ao baú (`release`); o baú cheio desmonta o pior comum para caber o novo.
- **A defesa** (`petdefense.py`, tabelas `pet_defense` e `pet_assists`): cada conta tem um nível e um recorde por lugar.
  A rodada é uma simulação de 0,2 em 0,2 segundo num caminho de 100 unidades (`simulate`): os monstrinhos do nível
  (`roster`, sempre os mesmos para o lugar e o nível) andam, cada posto bate no mais adiantado que está no alcance
  dele, e quem chega na casa tira vidas. O resultado depende só do lugar, do nível e do time (`signature`), então a
  conta guarda a última falha e não simula de novo o que já falhou (`state.fail`). O andamento (`advance`) é como o
  tempo do bichinho: anda quando o dono olha, na viagem (`leave` e `arrive`) e na varredura da agenda (`pet.sweep`),
  rodada a rodada desde `since`, até 12 horas. O que rende vai para o estado do bichinho (moedas, comida, experiência) e
  para o baú (equipamento); a ajuda dos outros bichinhos vira crédito em `pet_assists`, que o dono do ajudante recebe na
  leitura dele (`collect`). A página busca a rodada de agora (`GET /api/pet/defense`, com o caminho de cada
  monstrinho e cada golpe) e só reprisa (`petDefenseDraw`), no tempo do servidor.
- **Os talentos** (`petpower.TALENTS`, `mods`, `offer`, `preferred`): `state.talents` (os aprendidos) e `state.offers`
  (as escolhas que esperam: o nível e as três opções). `_grow` abre uma oferta a cada cinco níveis; `_settle` resolve
  as do teimoso e do arisco (e as que não têm mais o que ensinar viram força); `act("talento")` ensina a mais antiga.
  `petdefense.fighter` aplica os `mods` (e a assinatura do time leva os talentos), e `_talent_marks` manda as marcas
  para o desenho.
- **Os chefões de evento** (`petdefense.boss_at`, `_boss_hit`, `collect_boss`, `boss_view`; tabelas `pet_bosses` e
  `pet_boss_hits`): o horário e o lugar saem do trecho de seis horas, sem nada guardado; a vida e quando caiu ficam em
  `pet_bosses`, e o que cada conta bateu, em `pet_boss_hits`. Cada rodada da defesa (também as de segurar o muro, com
  o dano do último combo guardado em `state.fail_combo`) bate no chefão do lugar se ele estava lá naquela hora. O
  prêmio é pago na leitura do dono e na varredura.
- **O clima** (`pet.CLIMATE`, `weather`, `LIKES`, `weather_like`): o tempo sai do lugar e do trecho de três horas, sem
  nada guardado. `advance` aplica o gosto do elemento na alegria e no descanso, passo a passo; `petdefense.fighter`, no
  golpe; `habits`, nas atividades à toa (e manda o gosto para a página). `view` põe o tempo em `scene.weather`.
- **As expedições** (`pet.TRIPS`, `trip_length`, `_trip_go`, `_trip_back`): `state.trip` guarda o destino, a saída, a
  volta, o porquê do tempo (a personalidade) e a semente da sorte. `act("expedicao")` manda; a leitura do dono e a
  varredura (`sweep`) trazem de volta quando dá a hora. Longe, a defesa de lá espera (`petdefense.advance`), ele não
  ajuda os outros (`team`) e a personalidade não age (`autonomy`).
- **Os laços** (`pet.BONDS`, `bond_level`, `_rivalry`): `state.bonds` (os combos com cada bichinho, por id) e
  `state.rivals` (quem venceu ele, o placar). A simulação conta os combos do dono com cada um (`mates`) e aplica o laço
  no combo (`bonds` no lutador, que entra na assinatura); `petdefense._combos` grava. `_others` diz, de cada bichinho
  da cena, o laço e a rivalidade com o de quem olha.
- **O visual comprado** (`petlook.py`, tabela `pet_looks`): o catálogo (`LOOKS`), comprar, usar e tirar (`act`, pela
  ação `estilo`), o que o desenho precisa (`sprite_args`: a tinta, o chapéu e as cores dele, o rastro) e a vitrine
  com a prévia (`pet.wardrobe`, `GET /api/pet/looks`). `state.look` guarda o que ele usa.
- **As formas raras** (`pet.RARE_FORMS`, `_awaken`, `album`): `state.rare_form` guarda a que despertou; `_awaken` roda ao
  crescer e na leitura do dono; o álbum lê todos os bichinhos da conta e separa por elemento: as formas achadas, as
  combinações já tentadas (a forma e o jeito de quem cresceu, com quem e se deu forma rara) e a dos que ainda crescem
  (o que já saiu e o que seria hoje: `_ranked` para a forma, `_style` para o jeito). O desenho é `petart._rare`.
- **Os poderes e os combos** (`petpower.py`): o golpe de todo dia de cada elemento (`BASIC`, um efeito pequeno a cada
  acerto; a faísca do Raio entra em `shots` com o tipo 6), o poder de cada elemento e o combo de cada par são dados
  (`POWERS`, `combo`), e quem os aplica é a simulação da defesa: o poder sai a cada `every` golpes, com o estouro e o efeito
  (`fx`: queimar, molhar, prender, atordoar, marcar, rachar, empurrar, puxar, saltar), e o elemento pesa no tempo do
  efeito como pesa no dano. Quem do time está com o poder pela metade e alcança o ponto solta junto, e dois ou mais
  juntos fazem o combo. No chefão de evento, todos alcançam (o golpe e o combo): até 19/11/2026 o combo olhava a
  distância, e o 1º posto, o do dono, a 34 do meio, ficava fora dos combos na própria conta. A rodada gravada leva `powers_log`, `combos_log` e, em cada monstrinho, `fx` (os efeitos e
  quando duram); o fogo entra em `shots` (tipo 4) e o combo também (tipo 5), para a barrinha de vida acompanhar.
  `simulate` devolve a conta dos combos e quem fez o primeiro de cada tipo, e `advance` guarda em `state.combos` do
  bichinho do dono (`_combos`, com o diário). A assinatura do time começa com "poderes;": a falha guardada antes deles
  não vale mais, e a conta simula de novo. A página recebe a tabela (`petpower.table`, em `view` como `powers`) e só
  desenha (`PET_POWER_FX`, `PET_STATUS_FX`, `petComboFx`).
- **O gacha** (`pet.derive`, tabelas `pet_pulls` e `pet_cards`, coluna `pets.stash`): `choose` escolhe as cartas (as
  mais marcantes que ainda não viraram monstrinho na conta; quantas, pelo tamanho da pipeline), `species` tira a semente
  só dos ids das cartas escolhidas (as mesmas cartas, o mesmo monstrinho em qualquer conta), e as cartas dão o elemento e as forças
  do começo. `_roll` sorteia a raridade e o brilho com `secrets` e as chances de `odds`/`shiny_odds`, que crescem com as
  cartas de fora (`luck`). `pet_pulls` guarda a pipeline usada (uma vez cada) e o que saiu; `pet_cards`, as cartas
  travadas na conta. Com um ativo, o novo nasce na reserva (`stash`): o tempo dele não passa, e `swap` move as horas do
  estado o tanto que ele ficou parado (`_thaw`). As consultas do bichinho vivo usam `pet.LIVE` (nem no salão, nem na
  reserva).
- **A personalidade** (`pet.personality`, `pet.autonomy`): a força de cada traço sai do temperamento (a semente), da
  teimosia (o respeito, a criação e o que a rede aprendeu a favor de teimar) e da marca da criação. `autonomy` decide,
  hora a hora desde `state.will_at`, o que ele faz sozinho (comer, cochilar, sair do lugar, voltar para casa, fazer
  carinho, treinar), com a sorte da semente e da hora; roda na leitura do dono e na varredura, antes da defesa, para a
  defesa do lugar antigo andar até a hora em que ele saiu. A teimosia também age no `train` (troca a força) e no `ir`
  (empaca). Na cena, os `habits` de cada bichinho (`pet.habits`) dão os pesos das atividades à toa.
- **A luta** (`pet.simulate`): acontece inteira no `POST`, sem o outro dono, e o `log` guarda as jogadas, o lugar e
  quem o elemento favoreceu. A página só reprisa.
- **A luta ao vivo** (`petlive.py`, 05/12/2026): a Reunião, o chefão de evento, o chamado do covil e a Rainha andam em
  rodadas de todos (`pet_live`), não mais uma por conta. A rodada abre com a sala do lugar; quem chega, quem sai e a troca
  de foco entram como ações no passo seguinte (`join`, `leave`, `focus`, chamados por `petdefense.arrive`/`leave` e
  `petreunion.set_focus`), e os dois motores (`petreunion.fight` e `petdefense.simulate` com `shared`) refazem a rodada
  sem mudar o que veio antes. A rodada fecha uma vez só (`_close`), na primeira conta, página ou varredura que passar do
  fim dela; o que é de cada bichinho entra quando a conta dele anda (`credit`, em `petdefense._advance`). A página escuta
  `GET /api/pet/ao-vivo` (SSE, assíncrono, com um comentário a cada 25 s para o Cloudflare) e busca a defesa de novo a
  cada versão (`petlive.bump`, na memória do servidor). A Arena segue o mesmo jeito no `pet.py`: o ciclo abre com a luta
  guardada (`_round`), quem chega ou sai no meio entra como ação 2 s à frente (`arena_join`, `arena_leave`, com
  `petarena.brawl` refazendo a luta), e o placar sai no fim (`close_cycles`, na agenda); a página escuta
  `/api/pet/ao-vivo?lugar=arena`.

## A página

Uma página só (`cardline/web/`), sem build. As rotas ficam no hash, o estado em `S` e o polling em `refresh()`.
Veja `cardline/web/CLAUDE.md`.

## O vídeo com overlay (`overlay.py`)

1. `render()` faz a preparação:
   - mede o vídeo (`video.probe`) e escolhe o tamanho de saída (lado menor = `output_short_side`);
   - carrega os ícones e os nomes dos sets, o tema de cores (`Theme.of(options.colors)`) e, se pedido, as cartas
     da capa (`chase_cards`);
   - escolhe o `Overlay` ou o `SealedOverlay`.
2. **Capa** (`intro_seconds`, mais 1 s com as cartas): é o primeiro frame parado, escurecido e desfocado
   (`intro_frame`).
   - O booster entra com pop e reflexo, e o painel do valor sobe logo depois. O painel tem o set e o valor pago,
     sem a palavra "BOOSTER".
   - As cartas mais valiosas entram em 2,5D (`_draw_chase` e `cards3d.Card3D`). Cada quadro gira e projeta o
     cartão, desenha a borda com espessura, a frente estufada, a luz, o reflexo e a sombra.
   - Na saída, as cartas somem e o booster voa até o ícone do painel do topo.
   - Um quadro do começo da capa, com as cartas já na tela quando elas existem, vira a `overlay.jpg`.
3. **Vídeo** (`draw`): o painel do topo com o ícone do set, as cartas reveladas e o total animado. Cada carta
   ganha uma etiqueta (raridade, foil, nome e preço) e o "+R$" voa até o total.
4. **Resumo:** o último frame desfocado com o painel das cartas por valor, o valor pago e o resultado.
5. **Som** (`audio.py`): o original começa depois da capa. Entram ainda o "ka-ching" de cada carta e os aplausos
   quando a soma alcança o valor pago.
6. **A linha do tempo do Estúdio** (`options.timeline`, `parse_timeline`): quanto a capa e o resumo duram e os trechos do
   vídeo enviado tirados ou acelerados (`segments`, nos segundos do vídeo enviado). O `render` pula os quadros tirados e deixa
   um a cada 2 ou 4 nos acelerados (`kept_frame`); as cartas e os efeitos vão para o instante delas no vídeo que sai
   (`out_of`), e o `overlay.json` guarda os trechos, que o som original (`audio.decode_edited`: 2× acelera sem mudar o tom,
   4× fica mudo) e a narração (`narration.timeline` e `scene`) seguem. O `plan()` faz a mesma conta sem desenhar, para o
   Estúdio. A leitura das cartas não muda: o `scan.json` continua com os instantes do vídeo enviado.
   **O giro** (`options.turn`, `parse_turn`): o vídeo enviado sai girado 90, 180 ou 270 graus (`VideoInfo.turned`, que troca a
   largura e a altura e põe o `transpose` no filtro de leitura), e o contorno das cartas gira junto (`turned_scan`), para a
   etiqueta ficar embaixo da carta de pé. O `overlay.json` guarda o giro, e a narração gira o rastro com ele (`scene`).
   `upright_turn` sugere o giro pelo alto das cartas casadas no `track.json`. O scan e o `track.json` continuam no quadro do
   vídeo enviado.
   **A câmera frontal** (`options.camera2`, `parse_camera`): a gravação feita pelo cardline com as duas câmeras guarda a
   frontal como `camera2.<ext>` na pasta da pipeline, com o atraso dela (`offset`). O `render` passa os quadros do vídeo por
   `with_camera`, que põe a câmera no canto (`camera_box`, de cantos redondos) ou divide a tela (`split_side`: em pé, o meio
   do vídeo em cima e a câmera embaixo; deitado, lado a lado). Dividida, o contorno das cartas vai para a metade do vídeo
   (`split_scan`), e o `overlay.json` guarda `split` para a narração mover o rastro junto. O WebM gravado no navegador chega
   sem a duração; `video.fix_recording` copia as trilhas para escrevê-la.
7. **Cores** (`Theme`): o fundo dos painéis, o destaque e o texto. Raridades, foil e faixas de preço não mudam; num
   painel claro, os preços escurecem. Com as cores padrão, o resultado é idêntico ao de antes do tema.

## Contas, planos e perfis

- **Entrar** (`auth.py`):
  - no domínio público, pelo botão do Google (cliente web, PKCE);
  - pelo IP da rede de casa, pelo código em google.com/device;
  - a sessão é um cookie de 30 dias, e o banco guarda só o hash dele.
- **Perfil:**
  - o endereço `@nome` sai do primeiro nome, nunca do e-mail;
  - privado por padrão, ou público;
  - também dá para compartilhar com um e-mail, só para ver.
- **Planos** (`plans.py`):
  - administrador: sem limite (é o `admin_email`);
  - grátis: 2 aberturas, 1 cadastro, 1 selados, 2 exportações de lista e 2 atualizações por dia. Passou do limite, a pipeline fica
    `held` até "Rodar agora";
  - grátis: até 3 listas de cartas; premium e administrador, sem limite;
  - premium, por enquanto: sem limite por dia (`LIMITS["premium"] = None`), sem a conferência com IA e com a
    liberação para os parceiros obrigatória na abertura (`partners_required`, que a página lê em `quota.partners`).
- **Listas** (`lists.py`): `plan()` distribui as cópias da conta entre as listas: primeiro as exclusivas, na ordem
  (`position`), cada cópia só para uma; depois as compartilhadas, com o que sobrou (uma cópia serve a todas). As
  liberadas contam, mas não ficam reservadas. `browse()` é a página da lista (o catálogo com o filtro, e em cada carta
  se está na lista e quanto o dono tem) e `bulk()` o "Adicionar todas" / "Remover todas". As reservadas não entram em
  `trades.add_item`, e `offers()` acha as cópias livres de quem a pessoa vê para o que falta.
- **Armazenamento** (`storages.py`): onde as cartas ficam guardadas (o fichário, a caixa, o deck box), o terceiro tipo da aba
  Listas. Um exemplar fica num lugar só (`storage_copies.collection_id` é a chave), com a página e o bolso no fichário. O lugar
  criado de uma pipeline do fichário (`from_run`) leva a página e o bolso de cada carta do `scan.json` e a grade (`layout`,
  com o lado de cada página de `album.sides`); a pipeline fica ligada (`storages.run_id`), e o passo "Registrar na coleção"
  acerta as páginas depois de reprocessar (`sync_run`). A foto do lugar fica em `data/media/storages/`, sem EXIF.
- **Liberação para os parceiros:** a chave da abertura, com o termo versionado em `options.partners_terms`. O
  Admin baixa o original e roda "Nova pipeline" numa conta escolhida (`partner_runs`, `options.partner_video`).
- **Seguir, feed e rankings** (`follows.py`, `feed.py`, `rankings.py`): seguir é de mão única; no perfil privado vira
  pedido. O feed junta os cards (`events`) das contas que quem vê pode ver (`feed.visible`, sem o acesso do
  administrador). `db.record_value` confere os marcos da coleção e o avanço das listas a cada mudança. Os rankings são
  calculados na hora, por jogo, com quem está com `users.ranked` ligado (vem ligado; mais quem vê, marcado como só dele).
- **Excluir a conta** (`accounts.py`): apaga tudo o que é dela. A conta do administrador não sai por ali.
- **`users.prefs`:** as opções da última pipeline criada, menos a liberação para os parceiros.

## Preços e cotação

- **Cartas:** o Lorcast (Lorcana), o Scryfall (Magic) e o TCGdex (Pokémon), com o preço de mercado do
  TCGplayer.
  - O passo `prices` e o botão "Atualizar preços" gravam o dia em `price_history`.
  - Magic e Pokémon só têm no catálogo os sets já baixados (Admin → Sets).
- **Selados e booster avulso:** vêm do tcgcsv (espelho do TCGplayer), pelo grupo do set (`sets.tcg_group_id`).
  - A lista de produtos fica em cache por 12 h; o preço é buscado na hora.
  - `stale_ok` usa o último carregado quando não há conexão.
- **Cotação:** o dólar em reais vem da AwesomeAPI, guardado por dia em `data/cache/fx.json`.

## Jogos (`games.py`)

Tudo o que muda por jogo está num `Game`:

- raridades (rótulo e cor) e as raridades que só existem em foil;
- as "cores" (tintas, cores ou tipos);
- o tamanho do booster (Lorcana 12, Magic 14, Pokémon 10);
- a categoria no TCGplayer e os idiomas das imagens;
- o rótulo da foil ("REVERSE HOLO" no Pokémon);
- as tags, as hashtags e as falas da narração.

Para um jogo novo, comece por aqui e pela fonte de catálogo.
