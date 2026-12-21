# Cardline
Pipeline de cartas, abra seu booster e acompanhe o resultado.

Para **Disney Lorcana**, **Magic: The Gathering** e **Pokémon TCG** (cartas em inglês e em português): você envia o
vídeo abrindo o booster e o cardline

1. identifica cada carta revelada, o instante em que ela aparece e o idioma da cópia;
2. busca o preço de mercado atual (TCGplayer, via [Lorcast](https://lorcast.com), [Scryfall](https://scryfall.com) e
   [TCGdex](https://tcgdex.dev));
3. registra as cartas na sua coleção, vinculadas à pipeline que as abriu;
4. compara com o valor pago pelo booster (resultado da abertura);
5. renderiza o vídeo de volta com overlay: uma capa com o booster e o valor pago, o preço de cada carta quando
   ela aparece e o total do booster somando, num painel com o ícone do set;
6. (opcional) o roteiro do vídeo: um narrador de trailer comenta a abertura sem dar spoiler, com voz em português,
   e/ou textos aparecem na tela (destaque, mangá, placa ou arco, na cor que você escolher);
7. (opcional) posta no YouTube, Instagram e TikTok e acompanha visualizações e reações de cada abertura.

Também dá para **cadastrar cartas que você já tem**: grave as cartas uma por uma e o cardline identifica,
precifica e registra na coleção, sem valor pago e sem vídeo de saída.

<p align="center">
  <img src="docs/demo.gif" width="360" alt="Abertura de um booster com o overlay do cardline: capa com o booster e o valor pago, o booster voando para o painel do topo, etiqueta com raridade e preço em cada carta revelada, total do booster somando e resumo final com todas as cartas">
</p>
<p align="center"><sub>Vídeo de exemplo processado pelo cardline (as cartas aceleradas; o valor pago é ilustrativo).</sub></p>

## Instalação

Requer [uv](https://docs.astral.sh/uv/). O ffmpeg vem embutido (imageio-ffmpeg), não precisa instalar.

```bash
uv sync
uv run cardline sync          # catálogo + preços + imagens + índices (~2 min na primeira vez, ~500 MB em data/cache)
```

Para a **narração** (opcional), instale o extra da voz. Ele é pesado: torch (só CPU) e, na primeira narração,
a voz XTTS-v2 (1,9 GB), que usa a [licença CPML](https://coqui.ai/cpml), só para uso não comercial:

```bash
uv sync --extra narracao --extra foil --extra ocr
COQUI_TOS_AGREED=1 uv run cardline voz   # aceita a licença, baixa a voz e lista as 58 vozes disponíveis
```

Depois disso, rode sempre `uv sync --extra narracao --extra foil --extra ocr`: um `uv sync` sem os extras desinstala a voz. O
extra `foil` (torch e transformers, só CPU) é o da **detecção de foil**; ele reaproveita o torch da narração e, na primeira vez,
baixa o modelo CLIP (~600 MB). O extra `ocr` (~16 MB de modelo, CPU) lê o **rodapé** das cartas de Magic: a impressão exata (set
e número) e a foil (a estrela no lugar do ponto). No Pokémon de 2023 em diante, o rodapé dá a impressão exata (a sigla do
set e o número) e o idioma.
`uv run cardline voz --amostras` grava uma amostra de cada voz (~6 min), para ouvir e escolher na página. As piadas do
roteiro são escritas por um modelo do Ollama (`gemma3:4b` por padrão); sem Ollama, o roteiro sai sem elas. Com uma placa da NVIDIA, use o extra `ocr-gpu` no lugar do `ocr`, com `CARDLINE_OCR=cuda` (`docs/operacao.md`).

`uv run cardline sync --sets 1,2` indexa só os sets que você abre. Os preços das cartas de cada pipeline
são atualizados no próprio passo de preços, então o `sync` só precisa rodar de novo quando sair um set novo
(também dá pela página: botão **Sincronizar** em **Admin → Sets**).

## Uso

```bash
uv run cardline google        # uma vez: o cliente OAuth do Google (veja "Contas" abaixo)
uv run cardline serve         # abre a página em http://localhost:8000
```

Sem a página, pelo terminal: `uv run cardline process videos/abertura.mp4 --paid 34.90` para uma abertura,
`uv run cardline process videos/colecao.mp4 --cadastro` para um cadastro, e `cardline list` para ver as pipelines.

### Como gravar

O formato do vídeo de exemplo funciona bem: câmera de cima, cartas colocadas **uma por vez numa pilha**,
cada uma parada por ~1 s. Luz boa e sem reflexo forte ajudam. Pode abrir vários boosters no mesmo vídeo
(agrupados de `pack_size` em `pack_size` cartas). O set é detectado sozinho, ou pode ser escolhido no upload.

## Página web

A página fica em `cardline/web/` (HTML, CSS e JavaScript puros, sem build) e é servida pelo
`cardline/server.py` (FastAPI). O mesmo servidor expõe a API, recebe os uploads e roda as pipelines em fila,
uma por vez, cada uma num processo próprio.

A página tem as abas **Início** (onde ela abre), **Coleção**, **Negociações**, **Pipelines** e, para o administrador,
**Admin** (com os **Sets** dentro). No topo ficam a marca, com o jogo numa pílula embaixo dela (toque
para trocar entre Lorcana, Magic e Pokémon), o botão **+ Nova pipeline**, o sino dos avisos e a sua foto. A moeda (US$ ou R$, pela cotação do dia) e o tema (automático, claro ou escuro) ficam no menu
da foto, em **Preferências**, e valem neste aparelho. Quem visita um perfil sem entrar tem os dois no topo (veja
[Contas](#contas-entrar-com-o-google-e-compartilhar)). As capturas abaixo são do booster de exemplo.

O endereço acompanha a navegação, então dá para mandar o link de onde você está. Ele guarda a aba, o jogo, a sub-aba
da coleção, a busca e os filtros, o tipo de pipeline e a carta aberta no detalhe. Por exemplo,
`cardline.com.br/@nome#/colecao/lacrados?jogo=pokemon` abre os selados de Pokémon, e
`…#/colecao?jogo=lorcana&busca=elsa&carta=…` abre o detalhe da carta (com `&exemplar=ID`, já num exemplar). Quem recebe o link vê a mesma tela (se o
perfil é público ou foi compartilhado com a pessoa). Se a pessoa precisar entrar para negociar, ela volta para o
mesmo lugar depois de entrar.

### Coleção

![Coleção: grade de cartas com quantidade, selo foil, raridade e preço, e filtros por busca, set, raridade, acabamento, idioma, preço mínimo e tinta](docs/pagina-colecao.jpg)

Busca por nome, subtítulo ou número (`1/169`), várias ordenações e visualização em grade ou lista ficam sempre à
vista. O funil mostra os outros filtros (set, raridade, foil, idioma, preço mínimo e tinta) e, fechado, conta quantos
estão valendo. A tinta é escolhida pelo ícone de cada uma, desenhado a partir do símbolo oficial: escudo (Âmbar),
vórtice (Ametista), onda (Esmeralda), fogo (Rubi), olho (Safira) e fortaleza (Aço). Clicar numa carta abre a
imagem grande, o ano do set e o idioma da cópia, os preços normal e foil, o link do TCGplayer, o gráfico **Valor da carta** e cada cópia: de qual
pipeline veio (com link) e quanto valia na abertura e hoje. O gráfico, no estilo dos das Estatísticas, mostra o
preço de mercado da carta (no acabamento da cópia) em cada coleta de preços, até hoje, e um marcador com o valor
de cada cópia no dia em que você pegou (abertura, cadastro, troca ou adicionada à mão).

A coleção é editável pelo dono:

- **+ Adicionar carta** (ao lado do total) busca no catálogo do jogo por nome ou número e adiciona cópias avulsas
  (compra, troca fora do cardline), com acabamento, idioma (Magic e Pokémon) e quantidade, pelo preço de hoje. Para
  muitas cartas, o link **Tente pela pipeline de cadastro** abre a nova pipeline já no cadastro de coleção
  (`#/nova?tipo=cadastro`).
- No detalhe da carta, **+ Mais um** (no título **Exemplares**) repete a carta, e cada exemplar tem **Editar** (foil ou
  não, idioma, ou trocar por outra carta) e **Remover**. O link do TCGplayer fica no título **Preço de hoje**.
- Corrigir ou remover uma cópia de pipeline muda só a coleção: a pipeline e o vídeo continuam como foram
  identificados, e reprocessar a pipeline não desfaz a correção nem traz de volta a carta removida (na lista da
  pipeline, ela aparece como "fora da coleção"). O preço de quando a cópia entrou passa a ser o do acabamento certo
  no dia da abertura.

O funil dos filtros da Coleção tem também **Lista**: um botão que abre a escolha de listas, e mostra só as cartas que estão em alguma das **suas** listas marcadas (pode ser mais de uma). Na
coleção de outra pessoa, ele usa as suas listas também, para ver o que ela tem do que você procura.

**Selados** (ao lado de **Cartas**, no topo da Coleção) guarda boosters, caixas, decks, boxes e outros produtos
fechados. **+ Adicionar** abre um menu com duas opções. **Adicionar único** abre um diálogo (cadastro manual): escolha o set e o produto (a lista vem do TCGplayer, via tcgcsv.com, já com o
preço de mercado), a quantidade e, se quiser, quanto pagou por unidade. **Adicionar múltiplos** leva à pipeline de registro de selados (foto ou vídeo). A lista junta o mesmo produto numa linha,
com a foto, a quantidade, o valor de hoje e o resultado sobre o pago. Tocar abre o detalhe: o valor de hoje, o
link do TCGplayer, o gráfico do preço de mercado (com o pago por unidade de cada compra, no dia em que ela entrou) e as
**Compras**, cada uma com a quantidade e o pago por unidade (**Editar**, **Remover**).
Comprou outra leva por outro preço? **+ Nova compra** registra a quantidade e o valor dela. Um booster aberto
numa pipeline sai do estoque, mas continua registrado nela. Os preços dos selados são
atualizados junto com os das cartas (**↻ Atualizar preços**), e as Estatísticas têm um painel próprio para eles.

**Listas** (a terceira aba da Coleção) junta as cartas que você quer ter, de dois jeitos:

- **Coleção para completar** ("todas as épicas de Lorcana", "as lendárias do The First Chapter"): vale a carta exata,
  uma de cada. **Só cópias foil completam** pede a versão foil.
- **Deck** ("o deck do Jafar"): vale o nome da carta, em qualquer impressão (a reimpressão e a encantada contam), com
  1 a 99 cópias de cada. **Copiar a lista** devolve o texto como os sites de deck leem ("4 Jafar - Wicked Sorcerer").
  As regras do jogo (60 cartas, até 4 cópias, até 2 tintas no Lorcana; exatamente 60 no Pokémon) viram avisos, sem
  travar.
- **Sideboard (só o deck de Magic):** o deck tem duas listas, **Deck** e **Side**, cada uma com a sua barra e o que
  falta. A página da lista troca entre as duas. Em **Adicionar cartas**, o resultado tem dois botões, **Adicionar
  todas ao deck** e **Adicionar todas ao side**, e uma lista colada com `SIDEBOARD:` aparece separada: cada botão põe
  só a sua seção (sem a seção, os dois põem todas; o que vem depois da linha em branco, como o comandante, volta para
  o deck). Na coleção o botão é **+ Adicionar à coleção**, e no deck de Lorcana e Pokémon, **+ Adicionar ao deck**. No
  detalhe aberto pela página do deck, o grupo "Na lista" vale para o board que está na tela (deck ou side). As cópias do side também ficam
  reservadas, e são outras cópias que as do deck. Nos outros jogos, a seção do sideboard colada é avisada e fica de
  fora.

**Exportar** (na página de um deck ou de uma coleção) abre um menu: **Imagem**, **Vídeo**, **Carrossel** ou **Escolher o
fundo**. As três primeiras criam na hora uma pipeline **Exportação** (o tipo interno é `deck`); a última abre a Nova pipeline
no tipo **Exportar**, já com a lista marcada, onde se escolhe a lista, o formato (imagem, vídeo ou carrossel) e o fundo. A
pipeline lê as cartas da lista na hora e gera uma das três:

- **a imagem** (1080×1440, o retrato 3:4 do feed do Instagram): a grade das cartas, uma vez cada, com a quantidade num selo no canto, o
  preço de cada uma (quando a carta é grande o bastante para ler) e o **valor do deck** no rodapé, com a data do preço. Na
  **Proporção**, "Stories 9:16" faz a imagem em 1080×1920, para Stories e para o editor de tela cheia do Instagram, com o
  conteúdo longe dos botões dele. A última proporção escolhida fica lembrada;
- **o vídeo** (1080×1920): a pilha do deck tirada carta a carta, como no cadastro em pilha. Um polegar desenhado empurra
  a carta de cima para um lado e a seguinte para o outro. O painel do topo soma o valor e a etiqueta mostra o nome e o
  preço de cada carta. No fim, entra a imagem do deck. A pilha leva de 0,5 s a 1,3 s por carta: um deck de 100 cartas
  fica em pouco mais de um minuto.
- **o carrossel** (PNGs 1080×1440, ou 2160×2880, para postar em sequência no feed): uma capa com a arte da carta de
  destaque (a mais copiada, depois a de maior custo), o formato, o nome do deck e as cores; a primeira página da lista
  com a carta especial à esquerda (no Coconut, a carta do Coconut em tons de cinza), o formato, as cores, o nome e a
  curva de custo em colunas, as pílulas com a contagem por tipo (Lorcana: personagens, itens, ações e locais; Magic: criaturas, mágicas, permanentes e terrenos;
  Pokémon: Pokémon, treinadores e energias), a curva de custo (1 a 6 e 7+, sem os terrenos de Magic; Pokémon não tem) e
  a grade; as páginas seguintes, só a grade. A grade tem 6 colunas, pelo custo e depois pelo nome, com o selo da
  quantidade ("1X", "4X", em preto e branco) em cada carta. Em cima, nada (nem a marca nem o @); embaixo, "01 DE 04" e
  "ARRASTE →". Da segunda página em diante, o fundo é a ilustração do jogo em `data/carrossel/fundo-<jogo>.png`
  (fora do git; hoje só a do Lorcana), esticada só no meio liso; sem ela, o fundo liso do tema.
  Na página da exportação: as páginas (cada uma com Baixar) e **Baixar todas (ZIP)**, e as opções **Tema** (escuro ou
  claro, creme), **Capa** (a carta da capa), **Tipos e curva de custo**, **Textos** (português ou inglês), **QR code do
  deck no fim** (o endereço do deck no seu perfil; desligado por padrão) e **Tamanho**. As escolhas, menos a capa, ficam
  para o próximo carrossel.

**O formato do deck:** no Lorcana, **Editar a lista** tem o **Formato**, Normal ou **Coconut**. O Coconut é singleton (uma
cópia de cada carta), aceita até 3 tintas e tem a **carta do Coconut**, escolhida entre as do deck, com até 4 cópias; os
avisos da lista seguem essas regras, e o carrossel mostra "COCONUT · 25 LORE" e a carta do Coconut.

**O estilo do vídeo:** **Desenho** ou **Realista**. O desenho tem as mãos de um **modelo de desenho** (um vídeo em chroma
key de mãos de desenho animado, enviado em Admin com o estilo **Desenho**): elas tiram as cartas da lista, sem sleeve e com a
borda clara das cartas na lateral da pilha, sobre o fundo do desenho, com o painel do topo e a etiqueta de cada carta. Sem
modelo de desenho, um polegar desenhado empurra as cartas. O realista sai de um **modelo**, de um destes dois jeitos:

- **Em chroma key (o padrão):** um vídeo curto de mãos tirando cartas de uma pilha, com as cartas de uma cor só (verde) num
  fundo liso de outra (rosa), feito com IA ou gravado. O administrador envia em **Admin → Modelos do vídeo**
  ("+ Enviar modelo", até 90 s e 80 MB, com o estilo Realista), dá o nome e pode deixar "Só para mim"; o primeiro da lista é o padrão. Do modelo só
  ficam as mãos, a sombra delas e o movimento da carta puxada: a pilha é desenhada, parada no meio (60% da largura, para a mão aparecer inteira), com as
  sleeves opacas da cor escolhida (**Sleeve**, Preta sem escolher) e a frente de cada carta dentro, sobre o **Fundo**
  escolhido (sem escolher, a **Mesa**, um playmat visto de cima). O zoom e o balanço da câmera do vídeo da IA saem, e o
  verde dele não aparece (ampliado, ele trazia os blocos da compressão em volta da carta). Entre uma puxada e outra, o vídeo emenda num quadro sem mão na tela, e as
  puxadas do modelo se repetem até a última carta. O som de cada puxada é o deslizar de verdade de uma filmagem base. Na
  primeira exportação com o modelo, o cardline o prepara (uns segundos);
- **Uma filmagem base:** um cadastro
em pilha em vídeo de quem administra o cardline, marcado como **filmagem base** (um **modelo**; a chave fica na página dele,
em "Como foi gravado", com o nome do modelo e "Só para mim"), em que as cartas da lista entram no lugar das filmadas. A
mão, o polegar inteiro por cima da carta, o movimento, a luz (a faixa de sol, a sombra, o brilho do plástico), a sleeve, a
câmera e o som de cada deslizar são os da filmagem. Entre uma carta e outra fica um puxão rápido (4 quadros). Com mais de
um modelo, quem exporta escolhe o **Modelo**. Na preparação (uns 5 minutos, na primeira exportação com ele), o cardline dá
nota a cada troca de carta da filmagem (o recorte do dedo sai limpo?) e o vídeo usa as melhores; as cartas com um título
gravado por cima (o "Creatures" de um Reel) ficam de fora, e a gravação de tela muda usa o som de outra filmagem. Com a
filmagem base, o realista não usa o fundo nem a sleeve (são os da filmagem).

O vídeo desenhado também usa o som de deslizar de verdade de uma filmagem base.

**O fundo:** **Padrão** (as cores do jogo com as cartas do fundo do site, bem apagadas para não concorrer com as do deck),
**Liso** (só as cores do jogo), **Mesa** (um playmat, com as luzes desfocadas atrás), **Arte da carta mais cara** (a ilustração dela, desfocada e escurecida) ou **Minha imagem**
(uma imagem enviada, guardada sem EXIF na pasta da pipeline como `fundo.jpg`, que só o dono abre). Na página da pipeline,
o **Formato** e o **Fundo** mudam depois; ela fica desatualizada até **Gerar a imagem** (ou o vídeo) de novo. Na coleção, o
rodapé diz "Valor da coleção" e cada carta vem uma vez.

O estilo e a moeda são os da última pipeline. A carta sem imagem baixada é baixada; a que nem assim vem sai lisa,
com o nome. Mudou a lista? Rode a pipeline de novo a partir de "Ler a lista": as cópias que já estavam mantêm o preço
do dia em que foram lidas, e as cartas novas pegam o preço de hoje. O sideboard do Magic fica de fora. O deck não
entra na coleção, e o vídeo vai para as redes como os outros.

Ao criar (ou em **Editar a lista**), a lista ganha mais uma escolha:

- **Cópias: Compartilhadas ou Exclusivas.** A cópia de uma lista compartilhada completa também as outras
  compartilhadas. A de uma exclusiva é só dela (o deck nasce assim: a mesma carta não fica em dois decks montados).
  Na aba **Listas**, arraste a lista pelo ⠿ (no teclado, as setas) para mudar a ordem: entre as exclusivas, a de cima
  pega as cartas primeiro.

  Cada carta da lista tem **três estados**: **tem** (a cópia completa a lista), **em outra lista** (você tem a carta, mas a
  cópia ficou com uma lista exclusiva que vem antes na ordem: aparece colorida, com contorno tracejado e a pílula "🔒 em
  Moxfield") e **falta**. A barra de progresso mostra os três (azul, laranja listrado e vazio), e a lista avisa quantas cartas
  estão com outra lista e como mudar a ordem. "Falta" só conta o que você realmente não tem.

A página da lista funciona como um carrinho. Ela mostra as cartas da lista, coloridas as que você tem e apagadas as
que faltam (no deck, com **2/4**; **em outra lista** quando a sua cópia está reservada numa lista exclusiva), com os
mesmos filtros e a mesma visualização da coleção (**Grade | Lista**, a mesma escolha da coleção). **+ Adicionar
cartas** abre a busca no catálogo dos sets, com os mesmos filtros: o texto (nome, subtítulo ou o texto da carta), a
ordem e, no funil, o set, a raridade, **Tenho e falta**, as tintas, as cópias que entram no deck (1 a 4) e um campo
para **colar uma lista** em texto (as linhas não reconhecidas são avisadas; a seção `SIDEBOARD:` ou `Maybeboard` fica de fora, até a linha em branco, e o que vem depois dela, como o comandante, volta para o deck). Ali, as cartas que você tem aparecem
coloridas, e as que já estão na lista têm o ✓. O catálogo só aparece com uma busca ou um filtro.

**Tocar numa carta abre o detalhe**, e lá o grupo **Na lista “…”** muda a quantidade dela nesta lista (− e +, no deck) ou a tira.
Em qual lista cada exemplar fica é no próprio exemplar (abaixo). **Adicionar todas (N)** (na
busca) e **Remover todas (N)** (na lista) valem para o que o filtro mostra, sempre com a quantidade. A lista nova abre
já em **Adicionar cartas**. Quem vê a sua coleção vê também as listas: elas têm a mesma visibilidade da conta. No
perfil de outra pessoa, **Copiar para as minhas listas** cria uma lista sua com as mesmas cartas (conta no limite do
plano). Na aba **Listas**, a lixeira de cada linha exclui a lista (as cartas ficam na coleção).

Cada lista mostra o que você tem, o que falta e quanto custa completar pelo preço de hoje. O detalhe de qualquer carta
(da sua coleção, de uma lista ou da coleção de outra pessoa) tem o grupo **Listas**: cada uma das suas listas com uma
chave para pôr ou tirar a carta (no deck, com − e + para as cópias). Na pipeline, uma linha diz quantas cartas dela
entram em cada lista.

- **Reserva:** as cópias que completam uma lista ganham um cadeado e ficam fora das negociações: ninguém pede, e
  você não oferece. Nas listas compartilhadas, a mesma cópia serve a todas em que a carta aparece (uma épica do Jafar
  conta na coleção de épicas e num deck compartilhado). Quer trocar mesmo assim? **Liberar**, na linha Troca do exemplar no detalhe da carta (e
  **Reservar** desfaz). A cópia liberada continua contando na lista.
- **Procura:** quem vê a sua coleção vê as suas listas e o que falta nelas. No fim
  da sua lista, **@fulano tem N cartas que faltam** mostra as cópias livres de quem você vê (perfis públicos e quem
  compartilha com você), com **Pedir**, que põe a carta na negociação. Na lista de outra pessoa, **Você tem** mostra
  as suas cartas que ela procura, com **Oferecer**.
- **Plano:** o grátis tem até 3 listas, somando todos os jogos; o Premium e o administrador, sem limite.

### Negociações

Na coleção de outro colecionador (o perfil público dele, ou compartilhado com você), cada carta da listagem tem o
botão **Tenho interesse**, na grade e na lista, sem precisar abrir a carta; no detalhe, ele fica ao lado do **Ver no
TCGplayer**. Depois de clicar, o botão vira **✓ Na negociação**, com o link para ela. Isso abre uma negociação entre vocês dois, ou põe a carta na que já está aberta: há uma por
par, e tudo o que um pede ao outro cai nela. A aba **Negociações** lista as suas em três grupos: **Sua vez** (falta o
seu aceite), **Esperando** (falta o da outra pessoa) e **Encerradas**. Cada linha tem a foto e o nome da pessoa, o que
você recebe e entrega (quantos e quanto valem), a situação e, à direita, os três itens que mais valem, dos dois lados.
O perfil da outra pessoa mostra a negociação aberta com ela.

Para negociar, cada um precisa poder ver a coleção do outro. Se o seu perfil é privado, a primeira carta que você põe
numa negociação pede a confirmação para compartilhar a sua conta com a outra pessoa (só para ver). Esse
compartilhamento aparece no menu da sua foto como "pela negociação", com o nome dela e sem o e-mail, e sai dali com
**Remover**.

Na negociação:

- **Você recebe** e **Você entrega** mostram as cartas, quem pôs cada uma (interesse ou oferta) e o preço de hoje,
  com os totais e a diferença;
- **Ver a coleção de @nome** abre a coleção da outra pessoa, para conferir as cartas dela antes de pedir;
- **+ Pedir** escolhe cartas e selados na coleção do outro (se você pode vê-la) e **+ Oferecer**, na sua;
- quem pôs a carta pode **Tirar**; o dono da carta pode marcar **Não negocio** (ela fica riscada, fora da troca);
- **Aceitar a troca**: ela só sai com o aceite dos dois, e qualquer mudança nas cartas pede o aceite de novo;
- **Encerrar negociação**, por qualquer um, termina sem troca.

Com os dois aceites, as cartas mudam de coleção na hora: saem de quem entrega e entram na de quem recebe, pelo preço
de mercado do dia ("Recebida na negociação com @nome" no detalhe da carta). A entrega das cartas é entre vocês.

Os **selados** também entram: na aba Selados da coleção de outra pessoa, cada item tem **Tenho interesse** (e
**+ Mais um**, enquanto houver unidade fechada). Cada item da negociação é uma unidade. Na troca, ela sai do estoque
de quem entrega e vira um selado de quem recebe, pelo preço de mercado do dia (sem valor pago). Se o dono abrir o
booster antes, a unidade fica indisponível e o aceite é pedido de novo.

### Início: feed, rankings, bichinho e seus números

No Bosque, a cachoeira e a vegetação se movem na clareira. As copas deixam ver quem passa atrás delas. Na Praia, a maré avança sobre a areia e as folhas do coqueiro se movem sobre os bichinhos. Consulte [como importar cenários do Asset Factory](docs/cenas-modulares.md).

O Início tem quatro partes, num seletor ao lado do título: **Feed**, **Rankings**, **Bichinho** e **Seus números**
(`#/inicio`, `#/inicio/rankings`, `#/inicio/bichinho`, `#/inicio/numeros`).

- **Feed:** um card por acontecimento de quem você segue, de todos os jogos. A abertura, o cadastro e o registro de
  selados são um story em pé: um carrossel das cartas, da que mais vale para a que menos vale, em 2,5D, com "Tenho
  interesse" em cada uma, e por cima quem, o título e os números (o pago e o que saiu). O cadastro direto numa lista diz o
  nome dela ("Cadastrou o deck “Charizard” com 60 cartas"). A exportação de uma lista ("A imagem do deck “Aladin”") abre
  na imagem (ou no vídeo, que toca ali mesmo) e depois passa as cartas uma vez cada, com a quantidade no canto. Tocar na carta abre ali mesmo o detalhe da coleção da pessoa, com o leque dos
  exemplares, já no exemplar daquela abertura. O 💬 abre os comentários,
  e uma bolinha com a foto de quem comentou e a fala passa pelos comentários por cima do story (arraste para o lado que
  preferir); o 🔥 acende no toque. O marco da coleção ("passou de US$ 2.500") é um story com a
  linha do valor por cima das cartas da pessoa. Também entram a lista que chegou a 25, 50, 75 ou 100%, os marcos da
  coleção (100, 500, 1.000 cartas; US$ 100, 500, 1.000) e a troca concluída, com o que cada pessoa entregou (só para
  quem vê as duas). A abertura publicada no YouTube, no Instagram ou no TikTok toca ali mesmo: a capa com o play carrega o
  player da rede só no toque, e a visualização vai para o vídeo de lá. Na página da pipeline, "Onde assistir" escolhe
  entre o vídeo daqui e o das redes. Toque em 🔥 para reagir: a pessoa recebe um aviso. "Todos" mostra
  os perfis que você pode ver, mesmo sem seguir. No topo ficam os pedidos para seguir o seu perfil (se ele é privado), o
  cartão **Você** (quem você segue, quem segue você e a sua posição no valor entre quem você segue) e, enquanto você segue pouca gente, sugestões de quem seguir. "N seguidores · N seguindo" abre a lista,
  com a busca pelo @ e quem acessou nos últimos 30 dias.
- **Seguir:** num perfil público, segue na hora. Num perfil privado, o link dele oferece **Pedir para seguir**: aceito o
  pedido, você vê o perfil. Quem aceita tira o seguidor quando quiser, e ele deixa de ver.
- **Rankings** do jogo, entre quem você segue ou todos: valor da coleção, sorte nas aberturas do mês (o valor das cartas
  na abertura ÷ o pago, a partir de 3 boosters), maior puxada do mês, valorização da semana (só o preço, nas cartas que
  você já tinha) e set mais completo. A chave **Aparecer nos rankings** vem ligada e fica no menu da foto, em Perfil;
  desligada, só você vê onde ficaria. Quem fica em primeiro num ranking do mês ganha um selo no perfil.
- **Seus números:** no topo, o valor da coleção do jogo (cartas e selados), a mudança em 7 dias e a linha dos últimos
  dias; embaixo, as estatísticas de antes.
- **No perfil de outra pessoa**, o Início é o perfil dela: a foto, quem segue, os selos, o botão **Seguir**, o valor da
  coleção com a linha dos últimos dias e os cards dela (**Atividade**), e os **Números** dela.

### O bichinho

A Bolota de Raio, os Bípedes de Brasa e de Rocha, o Golem de Brasa, a Bolota de Maré e a Serpente de Sombra têm três corpos de 384×384 pixels. A afinidade modifica a anatomia. No Bípede de Brasa, o Dante, ela muda o desenho da cabeça e dos membros desde a fase de filhote. Na Praça ele abaixa o focinho para beber e estende a mão para colher. O Inseto de Folha também usa quadros de 384×384. O cristal cresce a cada fase, e o veterano ganha mechas claras sob a viseira. O Bípede de Rocha herdou o dragão de placas nas costas e cauda articulada. Essas espécies mantêm o corpo à vista quando equipam itens de combate. [Padrão de personagens e animação](docs/bichinho-personagens.md)

Cada conta tem um bichinho no estilo dos jogos de 16 bits, que anda solto num cenário visto de cima, no Início (`#/inicio/bichinho`). Ele
nasce de uma pipeline, cresce com o cuidado e o treino, reage às suas pipelines, viaja por lugares onde encontra os
bichinhos dos outros e, sem cuidado, **morre**.

- **O gacha:** um monstrinho novo nasce de uma pipeline sua de abertura ou de cadastro. O cardline escolhe as cartas
  mais marcantes dela (uma até cinco cartas, duas num booster, três a partir de trinta): a mais rara que ainda não virou
  monstrinho (no empate, a mais valiosa) e as seguintes de preferência de outra cor. São elas que decidem o monstrinho:
  as mesmas cartas dão sempre o mesmo, em qualquer conta e em qualquer pipeline. As que ficam de fora puxam a sorte: a raridade (comum ★, incomum, raro, épico, lendário ★★★★★, que dá mais
  forças no começo, mais talento no treino, mais força a cada nível (+1 no comum, +2 no épico, +2,5 no lendário) e mais
  dias de vida) e o brilho (só a aparência). Uma carta escaneada sozinha sai comum; uma abertura grande ou
  um cadastro grande dão chance de lendário. O diálogo mostra a chance de cada raridade em cada pipeline. Cada
  pipeline vira um monstrinho uma vez, e a carta escolhida fica travada na conta (se sair de novo em outra pipeline,
  o cardline pula ela). A revelação é o ovo balançando, rachando e o clarão na cor da raridade.
- **A reserva:** com um bichinho no rancho, o novo vai para a reserva (até 12), onde o tempo não passa: ele não come,
  não cresce e não envelhece. Trazer um da reserva guarda o do rancho no lugar dele; soltar leva para o salão e deixa
  moedas para o do rancho. Sem nenhuma pipeline e sem monstrinho, existe o ovo do rancho, sempre comum.
- **Chocar o ovo:** escolha uma pipeline sua (abertura ou cadastro). As cartas dela decidem a aparência (um de nove
  corpos: bolota, bípede, quadrúpede, ave, serpente, fantasma, inseto, golem ou anfíbio; as medidas, as orelhas, a cauda,
  a estampa, os olhos, as cores), o elemento e as forças do começo. O elemento com que ele nasce pesa no corpo (o da
  Maré sai mais anfíbio, o da Sombra mais fantasma), e o corpo não muda depois. Um em cada quarenta nasce **brilhante**
  (outra cor e faíscas em volta; um em vinte quando a pipeline teve carta rara). A semente decide também o que não se vê: o
  talento em cada força, o temperamento, o gosto por cada comida, carinho e brincadeira e quanto ele vive (de 45 a 80
  dias). Dois ovos quase nunca saem iguais. Sem pipeline, sai o "ovo do rancho", sem elemento.
- **Cada um com a sua cara:** a raridade aparece no corpo, na cor dela (as pontas e as pintinhas verdes do incomum, os
  espinhos azuis do raro, os olhos acesos roxos do épico e dourados do lendário, que ganha a auréola); a cor da arte da
  carta de origem vai para o enfeite (ou para a barriga). O jeito é sorteado no nascimento, não vem da espécie: a
  orelha caída, a mancha num olho, o dente torto e, raro, os olhos de duas cores, então dois iguais das mesmas cartas se
  distinguem. O corpo conta a história: uma cicatriz a cada tanto de lutas perdidas, a barriga de quem come bem (ou o
  magrinho), os pelos brancos do veterano e a medalha (bronze, prata, ouro) do recorde dele na defesa. Na cena, cada um
  pisca, respira, anda e quica no seu ritmo, puxado pela personalidade (o dorminhoco devagar, o arisco agitado).
- **Personalidade:** os traços fortes do temperamento (curioso, guloso, carinhoso, valente, dorminhoco, sensível), a
  teimosia que a criação deu e a marca do jeito como foi criado (disciplinado, mimado, arisco, sereno). Ela age sozinha
  conforme ele cresce: nada no filhote, de vez em quando no jovem, de verdade no adulto. O teimoso às vezes treina a
  força que quer em vez da que você pediu e empaca na hora de viajar; o curioso e o arisco saem sozinhos do lugar onde
  você o deixou (e o sino avisa); o guloso com fome come da sacola, às vezes a comida rara; o dorminhoco cochila onde
  estiver; o sensível volta para casa quando a defesa vai mal; o carinhoso faz carinho nos bichinhos que encontra; o
  disciplinado treina sozinho; o valente bate mais forte na defesa e o dorminhoco, mais devagar; o sereno fica onde
  está e rende mais segurando a defesa; o mimado entristece mais depressa sem carinho. O diário conta o que ele fez por
  conta própria. À toa na cena, o que ele faz (e com quem) também sai do jeito dele.
- **Equipamento:** seis lugares no corpo (cabeça, olhos, pescoço, peito, mãos e pés), um item de cada tipo (elmo,
  óculos, lenço, amuleto, luvas e botas, com três desenhos cada), cinco raridades (comum, incomum, raro, épico e
  lendário: o material, de couro a ouro) e um nível. Todos aparecem no corpo, no material do mais forte, e ampliam o
  treino: cada um soma uma porcentagem das forças treinadas, pela raridade (comum 10%, incomum 15%, raro 25%, épico 40%,
  lendário 60%) na principal do tipo e a metade nas outras sorteadas; o refino soma 5% disso a cada +. O nível do item
  vale na defesa (o multiplicador do golpe), até o teto pelo nível do bichinho. Na defesa, o item mais forte multiplica o golpe e cada
  um dos outros soma um pouco. O épico traz um **efeito único** geral (Fúria, Passo leve, Mira, Eco…). O lendário,
  a raridade mais alta, é um **item único** (desde 17/11/2026): nome, história, cores, desenho e marca de elemento
  próprios, e um efeito que vale sempre, outro em cada contexto (na defesa, contra os chefões, na arena) e a
  ressonância no bichinho do elemento dele. Começam doze, dois de cada elemento e de cada lugar do corpo (Punhos de
  Magma, Coroa das Cinzas, Capa do Kraken, Grevas do Trovão, Véu da Lua sem Nome, Elmo da Montanha…). Os lendários de
  antes guardam o efeito de antes, e trocar o efeito (3 cristais) os transforma num único. Na ficha,
  cada lugar abre o baú já nele. Vem das pipelines (às vezes; com carta rara, sempre), da defesa (o chefão de dez em
  dez níveis e, segurando o muro, um item a cada umas sete horas), do covil, das expedições e do ferreiro da feira. Desde
  19/11/2026, o item nasce no máximo em 12 × o nível do bichinho: o teto sobe com ele, e o muro
  da defesa anda com o nível dele em vez de fugir. A forja refina (+1 a +15) com pó e moedas; **elevar** leva o item ao
  nível de um comum, incomum ou raro mais alto do baú, que vira o combustível e some, com o refino e o efeito de antes
  (o épico refinado não fica para trás quando cai um item mais alto); o **cubo** junta três do mesmo tipo e
  raridade, mais cristais de memória, e o primeiro sobe de raridade, no nível do mais alto; desmontar vira moedas e pó.
  A defesa e o covil de um lugar com elemento puxam o tipo da força dele (metade das vezes): o Vulcão, as luvas; a
  Praia, os óculos. O ferreiro vende do teto do item, e a moeda por nível da defesa para de crescer no nível 300. O baú é da conta
  (até 60 itens) e fica quando o bichinho se vai; o primeiro item vem de presente. Na ficha de recompensa, desmarque as
  peças que quer guardar e use **Desmanchar selecionados** para trocar as demais por moedas e pó.
- **O golpe de todo dia é do elemento:** a Brasa atira bolas de fogo que chamuscam, a Maré gotas que molham (mais
  devagar), a Folha folhas que às vezes enroscam, o Raio um raio que solta faísca no vizinho, a Sombra bolas de sombra
  que marcam de leve e a Rocha pedras em arco que lascam a casca; cada uma com o seu acerto.
- **Poderes:** cada elemento tem o seu, grande, com o desenho dele (ele junta a força antes, e a cena treme e clareia): a Labareda (Brasa) explode e queima, a Onda (Maré) empurra
  para trás e molha, o Cipó (Folha) prende no chão, a Corrente (Raio) salta de um monstrinho para outro, a Maldição
  (Sombra) marca quem vai levar mais dano e o Tremor (Rocha) atordoa e racha a casca; o sem elemento solta a Estrela.
  Na defesa ele sai de tantos em tantos golpes, e o efeito fica desenhado em cada monstrinho (o fogo, a água, o cipó, as
  estrelas, a marca, a rachadura). **Combos:** quando um solta o poder, o amigo do time que já está com o poder pela
  metade e alcança o mesmo ponto solta junto: o combo soma a força dos dois e tem o efeito do par (Vapor, Incêndio,
  Plasma, Magma, Pântano, Choque d'água, Eclipse, Ímã, Cripta...; dois iguais fazem a Ressonância), ainda maior. O nome aparece
  embaixo da cena, o primeiro de cada tipo vai para o diário e a ficha conta quantos ele já fez. À toa, ele treina o poder
  sozinho e, com outro bichinho perto, os dois soltam juntos; na luta, o golpe especial é o poder dele.
  **Tempero:** o poder é da natureza; quem pende para o arcano (mais talentos e escolhas de arcano que de tanque ou de
  golpe) leva, na defesa, metade do efeito do poder do segundo elemento (a Labareda de quem tem Raio em segundo também
  salta). Na arena, não: lá ele desequilibrava os arquétipos.
- **A defesa dos lugares** (fora do rancho): os monstrinhos vêm atrás do Primeiro Ovo. Na caça, os bichinhos perseguem
  a leva e aguentam as mordidas. No Forte, o time luta em postos pelos quatro caminhos do Ovo. A força dá o golpe, a
  velocidade o ritmo, a destreza o alcance e o crítico, e a inteligência o poder do elemento (acerta todos em volta e
  atravessa a casca). A Defesa desacelera os monstrinhos por perto. O elemento pesa como na luta, e o equipamento
  multiplica. **Os níveis não acabam:** a vida dos monstrinhos cresce 7,5% por nível, vêm mais deles, os tipos novos
  chegam aos poucos (gosma, morcego, besouro, assombração, cogumelo, lesma de cristal), um chefão a cada dez níveis, e do
  50 em diante as levas ganham jeitos (veloz, blindado, gigante, esquivo, furioso). **Anda sozinha**, como os jogos
  idle: uma rodada a cada 100 segundos enquanto ele está lá, até 12 horas sem você olhar. Passou, o próximo nível (com
  moedas, às vezes comida e equipamento; o chefão sempre dá equipamento e comida rara); não passou, ele segura o último
  e rende um pouco a cada dez rodadas. **Os amigos ajudam:** na caça, todos os bichinhos acordados no lugar lutam na
  mesma sala. Quem ajuda ganha uma moeda por nível (até dez por dia em cada lugar de cada amigo). Cada lugar tem o seu
  nível e o seu recorde, por conta, e eles ficam quando o bichinho se vai.
  Nas caças do mapa, a sala passa se terminar com alguém de pé e respeitar o limite de monstros vivos mostrado na cena.
  A maior Defesa equipada entre os bichinhos de pé aumenta esse limite por faixas, até metade da leva prevista.
  No Forte, as vidas são do Primeiro Ovo, e ele precisa terminar com pelo menos uma.
- **Elemento:** Brasa, Folha, Rocha, Raio, Maré ou Sombra. O primeiro é a **natureza**: vem das cores das cartas de que
  ele nasceu e não muda (quem nasce sem elemento desperta na primeira afinidade que chega a 6, e daí fica). Ela decide o
  poder, a força que ele puxa, contra quem é forte e as formas raras. O **segundo** vem da afinidade, que sobe com as
  cartas das pipelines, a comida e o rancho (ficar num lugar não dá): aparece na cor, dá um bônus menor no treino e o
  tempero do poder, e só troca quando outro passa o atual com folga. Cada elemento puxa uma força no treino e segura outra, muda o que ele sente (o de Brasa liga menos para
  a bronca, o de Folha sente menos fome) e é forte contra dois e fraco contra outros dois.
- **Níveis:** a experiência conta em níveis, e cada nível pede um pouco mais que o anterior. Ela sobe com o treino
  (+6 completo, +3 sem completar), as brincadeiras (+2), as pipelines (+8), as lutas (+6, +3 perdendo) e cada nível
  novo da defesa (+1). Cada nível dá +1 em todas as forças. A barra fica embaixo das outras quatro, com o nível, o que
  falta e quando vem a próxima fase; o "+3 XP" sobe do bichinho na cena, e o nível novo solta estrelas.
- **Talentos:** um ponto a cada cinco níveis até o 400, num total de 80. Na Ficha, Golpe, Tanque e Arcano
  dividem o saldo. Cada talento tem cinco graus e quatro atributos com ganhos fixos em combate. Golpe Firme,
  Espinhos e Vastidão têm duas especializações no grau V. Dá para completar oito talentos e sobram oito pontos.
- **Escolhas únicas:** complete o grau V e os dois atributos depois dele para liberar a próxima das seis escolhas,
  com três opções por vez. A Ficha mostra as escolhas ativas e as guardadas. Refazer a árvore de graça guarda as
  decisões e elas voltam a valer conforme você recompõe os caminhos. O refazer pago também libera escolher de novo
  conforme você completa os caminhos.
- **O caminho:** na ficha, os próximos marcos nível a nível (a fase nova, o talento, a escolha única, o lugar que abre),
  para ter sempre um objetivo à vista.
- **O humor na defesa:** o humor que a rede tira do que ele sente, na hora, muda o posto dele (foco: crítico; alerta:
  ritmo; curioso: alcance; brincalhão: o poder antes; calmo: lentidão; frustrado: mais força e mais erro; cansado e
  triste: menos). Cada cuidado diz o que mudou na cabeça dele, e a aba Cabeça mostra o humor de agora e o que ele dá.
- **O Forte:** um lugar do mapa com um cristal no meio e quatro caminhos chegando nele. Os monstrinhos vêm de todos os
  lados, param no cristal e mordem até cair (cada mordida tira uma vida; a do chefão, duas). O bichinho do dono fica
  colado no cristal e alcança os quatro lados de perto; os amigos ficam nas diagonais e seguram dois lados cada um, mais
  longe. Sozinho, ele segura os primeiros níveis; com o time cheio, chega perto de onde chegaria nos outros lugares. Não
  recebe o chefão de evento.
- **O covil dos chefões** (Lugares, Covil): o chefão de cada lugar de defesa em graus sem fim, com a vida fixa pelo
  grau. Cada chamado custa comida, sem energia e sem limite por dia: 8 da comida comum do lugar e a rara do elemento do
  chefão, que cresce devagar com o grau (1 no I, 7 no X, 12 no L); a Gosmatriz come biscoito e qualquer rara. A
  chave "Completar com bolo", ao lado do custo, troca cada rara que falta por dois Bolos de festa, inclusive num salto. Duas
  mecânicas por semana (blindado, espelho, furioso, curandeiro, imune a um elemento). A primeira vitória da semana nos
  graus perto do melhor (ele, o seguinte e os dois abaixo) dá o item do grau, pó, às vezes a pedra de proteção, a
  **relíquia** do chefão (o sétimo lugar no corpo, que sobe de estrela com os fragmentos dele) e um ovo do elemento
  do chefão (3%); abaixo disso, só fragmentos. Vencer de novo o melhor grau dá o item, o pó, as moedas e a experiência.
  O grau novo sempre dá fragmentos; num grau já vencido, eles saem nos três primeiros chamados do dia de cada chefão.
- **Conjuntos:** o item que cai na defesa ou no covil de um lugar é do conjunto dele; duas, quatro e seis peças do mesmo
  lugar dão bônus no estilo do lugar (tanque, golpe ou arcano).
- **Chefões de evento:** a cada seis horas, um chefão aparece num lugar (a Gosmatriz na Praça, o Dragão de Brasa no
  Vulcão, o Kraken na Praia, o Ent Ancião no Bosque, a Ave-trovão Gigante no Pico, a Sombra Faminta na Gruta, o Golem
  Colossal na Pedreira, e os cinco da fronteira) por três horas, com a vida dividida por todo mundo. Os lugares vêm em
  ciclos de três dias: cada chefão uma vez, e o mesmo nunca volta nos três seguintes. Enquanto ele está no lugar, as levas param (o
  nível espera) e o time inteiro bate nele: o golpe e o poder chegam com 15% da força, e o combo, que pede amigos no
  lugar, chega inteiro. Ele fica grande no fundo da cena, com a vida em cima, e cada combo manda um raio até
  ele. Quando cai, quem bateu ganha moedas pela parte do dano, experiência, um bolo e o visual
  do chefão (a coroa ou o rastro), que não se vende. O prêmio sai 20 minutos depois da queda, quando o dano de todo
  mundo já entrou na conta (a defesa de cada bichinho só anda quando alguém olha ou na varredura), e a tela mostra a
  parte de cada um como porcentagem do dano total. Quem chega tão perto da queda que a primeira rodada (100 s depois da
  chegada) vem depois dela fica sem dano, e a tela diz isso. O painel do evento fica no alto da aba Lugares.
- **Clima:** cada lugar tem o seu tempo (sol, nublado, chuva, tempestade, neve, névoa, calor, vento), que muda a cada
  três horas e é o mesmo para todo mundo, e cada elemento gosta de uns e não de outros (a Maré adora a chuva, a Brasa
  murcha nela; o Raio se anima na tempestade; a Sombra gosta da névoa). Gostando, a alegria cai mais devagar, ele
  descansa mais e bate mais forte na defesa; não gostando, o contrário. À toa, quem não gosta se esconde e cochila, e
  quem gosta brinca e corre; o curioso explora a névoa. O tempo fica no alto da cena, junto do lugar.
- **Expedições:** na beira do mapa da aba Lugares, mande ele para a Trilha da mata (2 horas), as Ruínas antigas (4) ou
  a Ilha distante (8), gastando energia; o mapa mostra a rota até lá. Longe, ele some da cena e não come, não treina nem defende; volta com moedas, experiência,
  comida, às vezes equipamento, comida rara e, nas de longe, o visual que não se vende (o rastro
  de pegadas). A personalidade muda a viagem: o curioso explora mais e acha mais coisa rara, o sensível volta mais cedo
  e traz menos, o dorminhoco demora, o guloso come metade no caminho, o valente enfrenta monstrinhos, o carinhoso faz
  amizade e o disciplinado treina. O diário conta, e o sino avisa quando ele volta.
- **Laços:** quem faz combo junto na defesa cria laço com o seu (conhecidos com 3 combos, parceiros com 12,
  inseparáveis com 40): o combo dos dois sai mais forte e, de parceiros em diante, leva o nome dos dois ("Vapor de Katu
  e Xotaku"); na cena, aparece um coração entre eles. Quem vence o seu numa luta vira rival: quando se encontram, eles
  se provocam, e vencer o rival é a revanche (o diário conta). Os laços ficam na ficha, só para o dono.
- **Itens do rancho:** a máquina de cápsulas do rancho (na aba Lugares, com o Rancho escolhido no mapa) dá um de 22
  itens por 80 moedas, ou de graça: a primeira, os chefões de evento, às vezes os chefões da defesa e as expedições de
  longe. Raridades: comum 50%, incomum 30%, raro 14%, épico 5%, lendário 1%; o que você ainda não tem sai mais, e o
  repetido sobe de nível (★★ com 2 cópias, ★★★ com 4) e depois vira moedas. O rancho tem 4 lugares (5 com 6 itens
  diferentes, 6 com 12), e cada item posto faz alguma coisa **com ele em casa**: a cama, a rede e a cama de nuvem fazem
  a energia voltar mais depressa; o comedouro segura a fome; a bola, a caixa de brinquedos, o balanço e a caixa de
  música seguram a alegria; a fonte o faz sarar; o forninho, o canteiro de ervas, a horta e a árvore encantada dão
  biscoito, remédio, a comida do elemento dele e a comida rara; um item de cada elemento (braseiro, aquário, bonsai,
  para-raios, lanterna roxa, jardim de pedras) puxa a afinidade; o boneco de treino dá prática; o observatório,
  experiência; a fonte da juventude o faz envelhecer mais devagar. Vários mudam aos poucos a cabeça dele. Na cena, os
  itens ficam nos lugares deles e ele os usa à toa (dorme na cama, brinca com a bola, se molha na fonte).
- **Caixa de sugestões:** no rancho, qualquer conta com login manda uma ideia de melhoria para o cardline (até 5 por dia, de 10 a 400 letras) e vê as das outras. Dá para dizer gostei ou não gostei em cada uma, uma vez por pessoa. A equipe responde com a decisão ("Na fila", "Em análise", "Vamos fazer", "Feita" ou "Não vamos fazer"), e a resposta fica na ideia; quem mandou recebe um aviso no sino. Quem mandou só apaga a ideia enquanto a equipe não respondeu.
- **Estilo:** o ateliê da feira vende com as moedas o que fica em volta dele, sem mudar o corpo (um de cada vez: a Brasa
  mansa, o Anel de bolhas, o Pó de estrela, as Asas de fumaça e de luz, os Tentáculos de sombra e da maré, as Raízes vivas,
  o Vagalume, o Orbe guardião e o Halo de luz), e sete rastros que aparecem quando ele anda (bolhas, folhas, corações,
  notas, fagulhas, estrelas, arco-íris); o ícone de cada um é o próprio rastro. O que a conta compra fica com ela, para os
  próximos. Não muda as forças. A tinta e o chapéu saíram em 03/12/2026 (não combinavam com os bichinhos novos): quem tinha
  comprado recebeu cinco vezes o preço, uma vez, no bichinho ativo, com o aviso no sino.
- **Formas raras:** doze combinações escondidas de elemento, forma do treino e jeito da criação despertam, no adulto,
  uma forma rara com desenho próprio (Fênix, Vulcânico, Leviatã, Sereia, Guardião da mata, Fada, Pássaro-trovão,
  Arcano, Espectro, Oráculo, Colosso, Titã) e +10 em todas as forças. Ninguém conta a combinação: o álbum, na aba
  Álbum, separa por elemento as que um bichinho seu já despertou (com quem e como), quantas faltam, a combinação de
  quem ainda cresce (o que já saiu e o que ele seria hoje, com o aviso quando ela já foi tentada) e o histórico das
  combinações já tentadas, com quem tentou e se deu forma rara.
- **Formas:** ele passa de Filhote a Jovem no nível 25 (ganha a forma da força que mais treinou: Robusto,
  Brutamontes, Sábio, Acrobata, Alado ou Couraçado), a Adulto no 100 (a marca do jeito como foi criado: Dengoso,
  Disciplinado, Arisco ou Sereno) e a Veterano no 200 (a segunda forma).
- **Cuidar:** os cinco botões redondos abrem os tipos de cada cuidado. **Comer:** ração (de graça), biscoito, a comida
  de cada elemento (pimenta, alga, fruta, mel, amora, castanha), a iguaria (épica, 25 mil moedas: dá um dia de vida, e dia de vida é raro), remédio e o guaraná (+35 de energia na hora;
  um atrás do outro rende menos, o dorminhoco crescido aproveita menos e o do Raio, mais; tira 6 de saúde, o açaí 12, e
  com a saúde abaixo de 20 tira um dia de vida; o boticário vende 3 por dia, cada um o dobro). A saúde abaixo de 70
  tira 25% da experiência e 10% da força; abaixo de 30, metade da experiência. O Boticário vende dois remédios comuns por dia e tem outra cota de duas compras para o remédio forte e o tônico juntos. **Carinho:** cafuné, elogio, cócegas
  e abraço. As comidas raras não se vendem: a de cada elemento (pimenta-dragão, alga-lunar, fruta-estrela,
  mel-trovão, amora-da-noite, castanha-de-ferro: muita afinidade e uma força), o açaí (raro: enche a energia), o bolo
  de festa (épico) e o néctar dourado (lendário: saúde cheia e dias de vida, 3, 2 e 1 nos três primeiros de cada
  bichinho; depois, só a saúde). Vêm da sorte das pipelines, dos lugares e da defesa. O néctar é o mais raro: só a
  pipeline com carta rara (2%), o chefão de cem em cem níveis num recorde novo (10%) e a divisão Diamante da
  liga. Ele fica guardado na conta, passa de um bichinho para o outro e não vai de presente. Toda pipeline que termina dá um guaraná, e a defesa dá guaraná nos níveis novos e açaí nos chefões. **Bronca:** olhar sério,
  voz firme e castigo. **Brincar:** bola, cabo de guerra, esconde-esconde, enigma,
  dança e guerra de almofadas. Cada bichinho gosta mais de uns do que de outros (o temperamento e o elemento), e cada
  tipo molda as ligações da rede dele: a bronca forte ensina o cabeça-dura e machuca o sensível. Cada tipo tem a cena
  dele: a comida aparece na boca e some a cada mordida, a bola quica e ele corre atrás, a mão faz cafuné, a nuvem de
  chuva fica em cima no castigo, e no fim um balão diz o que ele achou.
- **Vida e morte:** a comida e a alegria caem (dois dias e um dia e meio da barra cheia até o zero). Com a comida no
  zero a saúde cai (acaba em cinco dias); a tristeza adoece já abaixo de 20 de alegria, mais devagar; e o lugar do
  elemento que vence o dele o desgasta (a Folha no Vulcão), mesmo bem cuidado. Ele sara com a comida e a alegria acima
  de 40, mais depressa em casa e no lugar do elemento dele. O mesmo carinho ou a mesma brincadeira em seguida enjoa por
  umas duas horas. Com a saúde no zero
  ele morre, e morre de velhice quando a vida dele acaba. O sino avisa antes: a fome, a doença e a velhice. Quem morre
  ou se aposenta vai para o salão, e o próximo ovo herda parte das forças.
- **Herança** (aba Mais, Salão): quem vai para o salão deixa **cristais de memória**, pela raridade (comum 1, incomum
  2, raro 4, épico 8, lendário 16) vezes 1 + nível ÷ 50; o solto da reserva, só do raro para cima. Quem chega a
  adulto deixa 1 ponto de **linhagem**; veterano, 2; o nível 100, mais 1. Cada ponto (até 30) dá 1% nas forças de
  quem nasce depois e mais 1% na herança das forças do último (de 10% até 25%). O bichinho novo ganha o dobro de
  experiência até 70% do maior nível que a conta já teve (a **volta rápida**). A **fusão** junta dois do salão ou da
  reserva num ovo: o filho herda o talento mais forte de cada um, o elemento do mais velho e o "+" (o maior dos dois,
  mais um, ou menos um: quanto maior o "+", mais chance de ele voltar, até metade das vezes; cada um dá 3% nas forças).
  A chance de a raridade subir cai a cada raridade (30%, 20%, 12% e 6%, mais 1% por "+", até o dobro): do comum ao
  lendário são umas 21 fusões, e a última subida é a mais difícil. Os dois viram ele, e a fusão custa 2 cristais
  por estrela dos dois. Os cristais também trocam o efeito único de um item épico ou lendário (3) e vão de presente
  para os amigos.
- **Treino:** seis forças, cada uma com o seu **mini jogo**: Quebra-pedra (força), Corrida (velocidade), Pega-fruta
  (destreza), Memória (inteligência), Escudo (defesa) e Fôlego (vida). Quem decide se ele treina é a rede neural:
  obedece ou teima, conforme a fome, o sono, o humor e o vínculo. Se obedece, a nota do jogo decide o resultado:
  completar rende a força cheia, moedas e reforça a obediência; ir pela metade rende menos; falhar rende quase nada e
  o deixa frustrado. O jogo fica mais fácil conforme ele pratica (e com a brincadeira da mesma força). O **elogio**
  depois de obedecer e a **bronca** depois de teimar ensinam a rede. "Sozinho" treina sem o jogo: a nota sai do foco dele.
  O treino é onde ele está: não leva mais ao **Campo de treino** (desde 03/12/2026). O campo, por escolha, rende mais.
  Cada força tem o seu canto no campo (a pedra de quebrar, a pista, a árvore das frutas, as placas da memória, o muro do
  escudo, o laguinho do fôlego); com amigos acordados por lá, o treino rende 10% a mais por amigo (até dois), e parado
  lá ele repete sozinho o último treino, um ponto a cada três horas (até quatro por visita).
- **Lugares:** num mapa do mundo visto de cima, na aba Lugares: o Rancho (a casa: ele descansa e sara mais rápido,
  sozinho), a Praça (onde os bichinhos se encontram), o Campo de treino (onde ele treina), a Feira (onde se compra) e um lugar de cada elemento (Vulcão, Praia, Bosque, Pico, Gruta e Pedreira), que dá, de tempos em tempos, a
  comida de lá (ficar lá não dá afinidade: ela só vem do que se escolhe, a comida, as cartas e o rancho). Ir de um lugar para outro não gasta energia. No mapa, cada lugar mostra o tempo de agora, quantos
  bichinhos dos outros estão lá e o chefão de evento; tocar num lugar abre o cartão dele (o que ele ganha lá, a defesa,
  quem está lá) com o botão de ir. As expedições ficam na beira do mapa. Todas podem trazer comida rara, e a Trilha da mata também pode trazer um remédio comum. Fora do rancho aparecem na cena os bichinhos das contas que
  você pode ver e que estão no mesmo lugar. **Tocar num deles troca o card para ele**: o nome, as barras, o nível, o
  equipamento, as forças e os talentos, e os botões redondos viram o que o seu pode fazer com ele: **Carinho** (um por
  dia), **Brincar** (os dois no mesmo lugar: alegra os dois e cansa um pouco o seu, uma vez por dia em cada par),
  **Presente** (uma comida da sua sacola vai para a dele, um por dia), **Desafiar** e o **Perfil**. Quando não dá, o
  motivo aparece embaixo; **Voltar** traz o seu de volta.
- **A fronteira:** o segundo mapa da aba Lugares (o seletor **O vale** | **A fronteira**). Cinco lugares que abrem com o
  nível dele: o **Pântano** (nível 12: sapos-saltadores e vagalumes, o Sapo-rei), a **Geleira** (20: pinguins e iétis, o
  Mamute de gelo), as **Dunas** (30: escaravelhos e múmias, o Escorpião-rei), a **Cidadela do céu** (45: harpias e
  nuvenzinhas, o Grifo da tempestade) e o **Abismo** (60: sombras-vivas e devoradores, o Devorador do abismo). Fechados,
  ficam na névoa, com o cadeado e o nível; o cartão diz o que tem lá e quanto falta. Cada um tem a cena, os monstrinhos e
  o chefão dele, e a defesa de lá começa mais forte e rende mais (moedas e equipamento de nível mais alto); a comida rara
  do elemento de lá aparece mais. A primeira ida a cada um é uma descoberta (+10 de experiência). O chefão de evento também
  visita a fronteira: enquanto ele está lá, o lugar abre para quem ainda não tem o nível, e o bichinho volta sozinho para
  onde estava quando o chefão cai ou vai embora.
- **Moedas e a feira:** as moedas vêm das pipelines, dos treinos completos, das lutas, da defesa e do carinho nos
  bichinhos dos outros. São de brinquedo: não se compram nem valem dinheiro. A loja é a **Feira**, um lugar do mapa
  (perto da praça): comprar pede levar o bichinho até lá. Na cena, cada barraca é um botão: a **Quitanda** (as comidas
  de todo dia e as de cada elemento; do nível 3, ela compra de volta as comidas que vende, por 30% do preço, e no 7 por
  70%), o **Boticário** (remédio e guaraná), o **Ateliê** (o estilo; sobe de nível só com moedas, e no nível 3 vende o baú de 80 lugares, no 5 o de 100, no 7 o de 120
  e no 9 o de 140, cada um uma vez por conta) e o **Ferreiro**
  (equipamento novo todo dia, do nível dele, que vai para o baú). Toda peça do ferreiro tem conjunto. A vitrine mostra
  qual é antes da compra, a encomenda permite escolher e a aposta revela o conjunto no resultado. No ferreiro, o
  lendário só sai na aposta. As moedas no topo da cena
  abrem a feira de qualquer lugar, para ver o que tem; longe dela, o botão leva até lá. A quitanda, o boticário e o
  ferreiro crescem com o nível de cada um (de 1 a 10), e a cena mostra: o toldo maior, as prateleiras, a placa nova, as
  lanternas, o telhado e o ouro, e o que o nível abre (a vitrine das comidas raras e o bolo; o remédio forte, o tônico,
  o açaí e o alambique; a fornalha da encomenda, a bandeja das pedras, a pedra de proteção e o baú da aposta). Quando a
  barraca sobe, a obra toca no diálogo e na cena: o andaime, as marteladas, a placa nova e a festa de quem atende.
- **Pipelines:** cada pipeline sua que termina vira biscoito, a comida da cor das cartas, moedas e afinidade; a que traz
  carta rara (a partir de US$ 10 ou das raridades altas), às vezes (5%) uma iguaria, que fortalece e dá mais um dia de vida. Enquanto
  uma pipeline roda, ele fica olhando; a que falha o deixa emburrado. A rede decide o que ele faz com as cartas que
  chegam: bem cuidado, estuda as cartas (o dobro de experiência e de afinidade) ou festeja a carta rara (metade a mais
  de moedas e alegria); com fome, pede um petisco a mais; cansado ou triste, não aproveita. E a pipeline volta para a
  rede: a carta rara ensina a festejar, a comum ensina a prestar atenção, e a que falha ensina a frustração.
- **Cabeça:** na aba Treino, o monitor da rede (354 neurônios que disparam): os sentidos, o humor e a ação, com a taxa
  de cada grupo e os disparos no tempo, e "O que aprendeu" (as ligações que os cuidados mudaram).
- **Liga da semana** (em cima da Turma): desafiar e vencer vale 3 pontos, perder vale 1 e segurar quem desafia vale 1. A
  divisão é pelos pontos (Bronze 10, Prata 30, Ouro 60, Diamante 90), e o prêmio dela chega na segunda; a tabela mostra
  quem você pode ver.
- **Lutas:** um carinho por dia em cada bichinho dos outros (o dono recebe um aviso) e os desafios. Desafiar leva o seu
  para a **Arena** (ir não gasta energia), o desafiado é chamado para lá, e quem mais estiver acordado na arena entra
  na luta, até seis, todos contra todos. A luta é em tempo real, como a defesa: cada um anda pela areia e troca golpes
  de longe (o golpe do elemento, com o efeito dele: queima, molha, prende, atordoa, marca, racha), e de tantos em tantos
  golpes sai o poder. A rede de cada um escolhe o jeito a cada 1,6 s, com o que ele sente na hora (o rival, a vantagem,
  a dor, o parceiro perto): avançar, guardar (segura metade do golpe; o poder passa), cercar (o poder sai antes) ou
  recuar. Contam as forças com o equipamento, o elemento, os talentos, as escolhas únicas e o efeito único dos itens.
  Quem tem laço luta do mesmo lado, vai no alvo do parceiro e faz o combo do par (e o laço cresce). A luta fica guardada
  para a reprise de quem entrou. São 5 desafios por dia, até 3 contra o mesmo bichinho. Quem desafia gasta energia; os outros nunca
  perdem nada e ganham o troféu se vencerem. A **revanche** contra o rival que venceu ele mais vezes do que perdeu não
  gasta o desafio do dia, e vencer vale o dobro na liga. A reprise diz **por que perdeu** (o triângulo dos jeitos, o
  elemento, os itens, o treino) e o que tentar. Os **equipamentos salvos** (até 3, no painel do equipamento) vestem
  tudo de uma vez: um de tanque, um de golpe, para trocar de jeito sem refazer os talentos.
- **Manual** (Mais → Manual): as regras do jogo por seção (o começo, as barras, o elemento, o treino, os talentos, os
  lugares e a defesa, o equipamento, a feira, os chefões, a Reunião, a Arena, o rancho, os ovos, os objetivos, os
  amigos e os recursos), cada uma um recolhível. Os números vêm das constantes do jogo, então acompanham o balanço. É o
  mesmo texto que os programas leem em `GET /api/pet/manual` (veja os tokens de acesso), e a cópia revisada fica em
  `docs/manual-bichinho.md`.
- **Berrantes:** no muro da Defesa, chame até três amigos com o **Berrante de reforço**. Eles voltam após cinco níveis
  vencidos, 30 minutos ou retirada antecipada. O **Berrante de comando** põe o grupo inteiro no mesmo alvo na
  Reunião dos Filhos, até o alvo cair ou quem tocou trocar ou liberar. O Ferreiro vende os dois.
- **Diário e salão:** o diário guarda o que aconteceu (só você vê), incluindo as idas e voltas por Berrante. Os avisos
  de Sistema aparecem ali durante a sessão do navegador. O salão mostra os bichinhos que morreram ou se aposentaram. Cada
  hora da defesa, da caça, do chefão e da Arena vira um **boletim** (uma linha que se refaz enquanto a hora corre): na
  defesa, as rodadas passadas e perdidas e em que nível, os monstrinhos abatidos, os que passaram e as vidas que eles
  tiraram, os chefões da defesa vencidos e o que rendeu; na caça (Bosque e Abismo), em quantas rodadas ele caiu e quantos
  monstrinhos ficaram de pé; contra o chefão, quantas vezes ele caiu e quanto do dano do time foi dele; na Arena, os
  ciclos, os pontos e de onde vieram (abate, ajuda, time, último em pé) e quantas vezes caiu. Quando **outra conta
  chama o covil** (ou a Rainha) no lugar onde o seu está, o diário dele conta quem chamou, o chefão, o grau e até que
  horas ele fica (quem não pode ver a conta de quem chamou lê "Alguém"). O `GET /api/pet` manda os
  mesmos números em `diary[].data`, para um programa ler sem interpretar o texto.
- **No perfil de outra pessoa** aparecem o bichinho dela, o lugar onde está, as forças e o jeito, com **Fazer carinho**
  e **Desafiar**.

A rede é uma implementação própria (`cardline/petbrain.py`, em numpy), inspirada nas ideias documentadas do projeto
[pestinha](https://github.com/mille-okws/pestinha) (GPL-3.0): nenhum código dele foi copiado.

### Seus números (as Estatísticas)

![Aba Estatísticas: valor da coleção, cartas, únicas, foils, investido em boosters e resultado, com o gráfico de gasto vs valor das cartas](docs/pagina-resumo.jpg)

A aba tem quatro tipos, num seletor ao lado do título: **Coleção**, **Selados**, **Aberturas** e **Redes**, cada
um com um card que explica o que ele mostra e a mesma barra de atualizar (**↻ Atualizar preços** nos três primeiros,
**↻ Atualizar números** em Redes). O tipo escolhido fica lembrado e vai no endereço (`#/inicio/numeros?tipo=redes`; o `#/estatisticas` de antes abre aqui).

Na Coleção, o valor das cartas (com o detalhe de quanto vem de aberturas, de cadastros e de cartas avulsas);
nas Aberturas,
o total investido em boosters e o resultado das aberturas. O gráfico **Gasto vs valor das cartas** acumula,
abertura por abertura, quanto foi pago e quanto as cartas valiam na abertura e valem hoje. Ele tem tooltip
(também pelo teclado, com as setas) e uma tabela com os mesmos números em "Ver tabela".

O gráfico **Valor da coleção por data** ganha um ponto por dia sempre que os preços são atualizados (botão ou
sincronização) ou a coleção muda (pipeline registrada ou excluída, carta avulsa, selado); várias atualizações
no mesmo dia viram um ponto só, o da última. Com selados, eles aparecem como uma segunda linha. O painel
**Selados** mostra o valor de hoje, os itens, o pago e o resultado, e os itens de maior valor. Os dias de antes do gráfico existir vieram do histórico de preços que o
cardline já guardava.

O gráfico **Valor médio do booster por coleção** mostra, para cada set, quanto vale em média um booster aberto
pelo valor das suas cartas (não pelo preço de compra), na abertura e hoje. Cada pacote do vídeo conta como um
booster, e a coleção dele é a da maioria das cartas; embaixo de cada set aparece quantos boosters entraram na média.

Cadastros de coleção **não entram** no investido, no resultado nem nesses gráficos: são cartas que você já tinha,
sem custo, e entrariam como valor sem gasto, inflando o resultado das aberturas.

**↻ Atualizar preços**, no topo, ao lado da data dos preços, busca os preços de mercado de hoje das cartas da
coleção. Roda em segundo plano (dá para navegar enquanto isso) e as Estatísticas mostram em que set está: é uma
consulta ao Lorcast por set, que traz todas as cartas do set de uma vez, então o tempo depende de quantos sets a
coleção tem, não de quantas cartas. O valor de cada carta **no momento da abertura** fica guardado e não muda,
nem com esse botão nem ao reprocessar uma pipeline. É ele que aparece no vídeo e em "Na abertura".

### Nova pipeline

![Formulário de nova pipeline: o tipo em cartinhas, o vídeo, o booster (set e valor pago), as linhas do vídeo com os preços e a conferência](docs/pagina-nova.jpg)

- **Várias mídias de uma vez:** "Escolher os vídeos" aceita mais de um arquivo (e dá para somar mais depois, ou arrastar
  vários). Cada mídia vira uma pipeline com as mesmas opções do formulário (o valor pago vale para cada uma); elas sobem uma
  de cada vez, e a que falhar (o vídeo repetido, por exemplo) fica na lista com o motivo, sem parar as outras. A lista nova do
  cadastro nasce no primeiro envio e recebe as cartas de todos.
- **Gravar agora:** grava pela câmera do aparelho, sem sair do cardline (precisa do https: pela rede de casa, não abre). Na
  abertura e nos selados, quando o aparelho deixa abrir as duas câmeras juntas (parte dos Android; o iPhone não deixa pelo
  navegador), grava a traseira e a frontal ao mesmo tempo: a frontal aparece pequena no canto, e o botão **2 câmeras** troca
  para uma só. Cada câmera vira um arquivo; a traseira é o vídeo da pipeline, e a frontal vira a camada **Câmera** do
  Estúdio: no canto (arraste para outro lugar, faça a pinça ou use o Tamanho), **Tela dividida** (em pé, o meio do vídeo em
  cima e a câmera embaixo; deitado, lado a lado, com as etiquetas acompanhando as cartas) ou **Fora do vídeo**.

1. Clique em **+ Nova pipeline** e escolha o tipo nas cartinhas do alto (**Abertura**, **Cadastro** ou **Selados**; a frase
   embaixo diz o que cada um faz):
   - **Abertura de booster**: identifica, precifica e registra as cartas abertas, compara com o valor pago e
     gera o vídeo com overlay.
   - **Listas na abertura:** cada carta que faz parte de uma das suas listas (do jogo) e que a sua coleção ainda
     não tinha (ela ainda falta na lista) aparece marcada "Nova na lista: …" na identificação das cartas. A marca é
     editável: no editar da carta, as listas viram chaves (desligue para tirar a marca, ligue outra), e "Voltar às
     automáticas" refaz o que o cardline achou. Uma lista exclusiva fica com a cópia sozinha. Só você vê as marcas.
   - **Logo do cardline no vídeo:** o ícone da marca (na cor do jogo) fica no canto de cima à esquerda, da capa ao
     resumo, semitransparente como o seu logo, que fica à direita (se o seu logo era para a esquerda, ele vai para a
     direita). A chave **Logo do cardline no vídeo** (nova pipeline e página da pipeline) vem ligada, e só os planos
     pagos e o administrador a desligam: no plano grátis o logo fica sempre (a chave aparece travada).
   - **Estilo do overlay:** além das três cores (fundo dos painéis, destaque e texto) e das combinações prontas (as de
     Lorcana, Magic e Pokémon são as do site), há os **Painéis**: **Caixa** (os sólidos de sempre), **Vidro**
     (translúcidos, com o que passa atrás borrado, como o site) ou **Sem caixa** (só os valores, com contorno: o total
     no topo e o preço de cada carta, que aparece solto perto dela e voa até o total, que vai somando), e a chave
     **Fundo de cartas do site** (a capa e o resumo com o fundo do site, nas cores do jogo, no lugar do vídeo
     desfocado). Na API, `colors` aceita `"fundo,destaque,texto,vidro,fundo"` (as palavras `vidro` ou `simples` e
     `fundo` depois das cores) e `{"glass": true, "backdrop": "site"}` ou `{"minimal": true}` no `PATCH`.
   - **Evolução das listas no vídeo:** a chave **Evolução das listas no vídeo** (na nova pipeline e na página da
     abertura, desligada por padrão) faz o overlay mostrar, logo depois da etiqueta de cada carta marcada, um cartão
     com cada lista dela: o leque das cartas dela, a barra subindo ("4/10"; "COMPLETA" quando a última carta fecha a lista) e o valor que falta para completar. O ponto de
     partida é a coleção de antes da abertura, e vale a marca que você editou.
   - **Cadastro de coleção**: para cartas que você já tem. Identifica, precifica e registra na coleção, sem
     valor pago e sem vídeo. Como não há booster, a foil não é deduzida: marque as foils pela edição. Vale
     mostrar uma carta por vez ou folhear um fichário: cada carta à vista na página conta (até 9 por página), e
     as cartas podem ser de vários sets. No fichário, a pipeline conta as páginas que o vídeo mostrou e os bolsos de cada
     uma, e diz quantos bolsos ficaram sem carta identificada e em que páginas (em "Como foi gravado"); o bolso com uma
     carta que ela não identificou vai para **Para conferir**, com as sugestões. No lugar do vídeo, vale uma **foto** (JPEG, PNG ou WebP) de uma página
     do fichário ou das cartas na mesa (até 20): cada carta firme na foto é uma cópia, na ordem de leitura (duas cópias iguais na mesma
     foto contam uma: a outra entra pela edição). Sem os
     sets escolhidos, o scan procura a foto set por set (~2 s por set baixado). Numa foto não há outros quadros
     para compensar: tire com as cartas inteiras, sem dedo na frente e sem reflexo. O cadastro também pode pôr
     as cartas em **listas**: ao criar, escolha uma ou mais listas do jogo (ou uma nova, que só nasce com o envio);
     as cartas entram nelas além da coleção (na coleção, a carta exata uma vez; no deck, as cópias somam). Uma lista
     exclusiva fica sozinha; várias, só compartilhadas. Dá para mudar as listas na página da pipeline (reprocessa
     o registro), e **excluir a pipeline devolve cada lista como estava** (o que já estava nela fica).
   - **Registro de selados**: para boosters fechados. Filme de cima, colocando um booster por vez na pilha e
     deixando cada um parado por ~1 s. O cardline reconhece o set de cada booster pela foto oficial dele
     (TCGplayer), registra nos **selados** com o preço de mercado do dia (o valor pago, se informado, é
     dividido igualmente) e gera o vídeo com o painel de valor: a capa com os sets, a etiqueta de cada
     booster, o total da pilha e o resumo por set. Logo, narração e redes funcionam como na abertura. Dois
     boosters seguidos do mesmo set são separados pela arte ou por pararem em lugares diferentes. No detalhe,
     cada booster desliza como as cartas: para a **direita**, **Editar** (o set e o **valor**: vazio usa o preço de
     mercado do TCGplayer; um valor informado fica fixo para aquele booster, no vídeo, nos selados e no valor de
     hoje); para a **esquerda**, **Remover**. "Faltou um booster?" inclui o que escapou (no segundo do vídeo).
     No lugar do vídeo, vale uma **foto** dos boosters lado a lado na mesa, sem um cobrir o outro: o cardline
     acha cada um (dois do mesmo set contam dois), na ordem de leitura, e registra nos selados. Com a foto não há
     vídeo com overlay, narração nem redes. Caixas, decks e kits na foto vão para **Para conferir** ("Selado que
     não é booster"), com o recorte e os produtos que casaram como sugestões, porque a foto oficial deles no
     TCGplayer costuma mostrar o produto aberto e a arte se repete entre produtos. **Escolher** abre as sugestões e,
     embaixo, o set e o produto (como no **Adicionar único**); o escolhido entra nos selados ao reprocessar,
     num item à parte dos boosters.
2. **Escolher o vídeo** (MP4 ou MOV, do jeito que sai do celular; no computador, dá para arrastar). Escolhido, ele
   aparece com a miniatura, a duração, o tamanho e **Trocar**.
3. **O booster** (abertura e selados), em linhas: **Origem** (só com boosters fechados nos selados), **Set** e **Pago**.
   A moeda (R$ ou US$) fica na linha do valor pago e vale também para os preços no vídeo. O valor pago é opcional: em
   branco, a abertura fica com o **preço de mercado do booster** no
   TCGplayer (o último carregado; sem conexão, o da última vez), um por booster do vídeo, convertido para a moeda
   escolhida. Ele entra no passo "Atualizar preços", depois de identificar o set de cada booster, e a pipeline mostra
   "Preço de mercado do booster" embaixo do valor; com o set escolhido no formulário, a página já mostra quanto é.
   Editar o valor depois tira essa marca (apagar deixa em branco de vez). Se o booster estava nos **selados**,
   escolha-o em **Origem** (e quantos, se tiver mais de um): o valor pago vem do valor de registro
   dele (o pago informado ou, sem ele, o preço de mercado quando foi registrado) e o set também; ele sai do
   estoque ao enviar e volta se a pipeline for excluída.
   **Set**: deixe em "Automático" ou escolha o set. No cadastro, **Sets das cartas**
   soma quantos sets você quiser; sem nenhum, o scan acha sozinho todos os sets do vídeo ou da foto (demora um pouco
   mais). No vídeo, um set que aparece só de leve é conferido com o índice inteiro dele, e o que não firmar fica para
   conferir na página da pipeline. Na página, **Sets das cartas** mostra em que sets o scan procurou: dá para tirar
   um (✕), pôr outro (**+ Adicionar set**; na abertura, **Trocar o set**) ou **Incluir** um dos que apareceram de
   leve. Identificar as cartas de novo ("Rodar de novo daqui" no passo de identificar) mantém o que você editou (a carta removida ou trocada, o acabamento marcado à mão e as listas marcadas) quando os sets são os mesmos; mudar os sets identifica as cartas de novo ao reprocessar, e as correções feitas nas cartas se perdem (a
   página avisa antes).
4. **O vídeo com os preços** (abertura e selados): só a chave **Gerar o vídeo**. A nova pipeline é a etapa de antes:
   ela pede só o que a leitura das cartas precisa, e o vídeo sai no estilo da sua última pipeline (as cores, o painel, os
   logos, o som e o roteiro). Depois que as cartas forem identificadas, você ajusta tudo no **Estúdio**, na página da
   pipeline, em cima do seu vídeo e das suas cartas (veja **Pipelines**).
5. **Conferência** (beta; abertura e cadastro): **Conferir cada carta com IA local** e **Sugerir quais cartas são
   foil** (não aparece na abertura de Lorcana, em que a foil vem da estrutura do booster). Na abertura, a última linha é
   **Liberar o vídeo para os perfis parceiros**, sempre desligada.

   A nova pipeline já começa com as opções da **última que você criou ou ajustou no Estúdio** (guardadas na conta,
   valem em qualquer aparelho): a moeda, as chaves ligadas ou desligadas, o logo, as cores e o som. A única que não fica guardada é
   **Liberar o vídeo para os perfis parceiros**: a autorização vale por vídeo e precisa ser ligada a cada envio (um
   consentimento já marcado não vale como consentimento na LGPD).
   **As 3 cartas mais valiosas na capa** (só na abertura, com o overlay) põe na capa as cartas do set que valem
   mais e podem sair no booster, com o preço, balançando de leve em 3D; liga e desliga no Estúdio, em **Estilo**.
   **Som original** desligado (no Estúdio, em **Som**; abertura e selados, com o overlay) deixa o vídeo só com os efeitos (o
   som de cada etiqueta e os aplausos) e, se ligada, a narração.
   **Música de fundo** (abertura e selados, com o overlay): uma das 13 faixas livres que vêm com o cardline, no menu
   por clima: Animadas, Piratas e aventura, Magia e mistério e Épicas (CC0, do OpenGameArt; a lista está em
   `cardline/assets/music/LICENSE.md`) ou uma sua (**Enviar uma música…**: MP3, M4A,
   OGG ou WAV, até 30 MB; fica guardada para as próximas e **Apagar esta música** a tira). ▶ toca a escolhida. Ela
   fica ~15 dB abaixo da fala, abaixa mais quando alguém fala, repete se for curta e entra e sai suave. Trocar a música
   no Estúdio refaz só a mistura (o último passo), sem o overlay. O **volume** (5% a 100%; 50% é o padrão) fica logo abaixo,
   e **Ouvir** toca 10 s do vídeo com a música naquele volume, sem refazer nada. Música com direitos autorais pode ser bloqueada ou silenciada pelo YouTube e pelo Instagram.
6. Na pipeline, **Original enviado** mostra o vídeo ou a foto que você mandou, para saber qual pipeline é qual (só o dono e o
   administrador abrem). O administrador também pode, em qualquer pipeline, corrigir, mudar as opções, reprocessar e excluir
   (o dono recebe um aviso); postar nas redes continua de quem é dono.
   **Conferência no original:** enquanto o vídeo toca (ou ao arrastar), o contorno de cada carta que o cardline viu naquele
   quadro aparece por cima dele, com o nome e os pontos casados: em amarelo a carta identificada ali, tracejadas as outras
   que ele viu. Embaixo, **Neste momento** mostra a carta identificada no instante, com o recorte e a imagem oficial, e a
   linha dela na lista fica marcada (tocar leva até ela). Em cada carta da lista, o tempo (**▶ 12,4s**) leva o vídeo àquele
   instante. **Ampliar o vídeo** abre a conferência grande, com "Neste momento" ao lado. Em cima de "Neste momento", o
   contador diz quantas cartas o vídeo já mostrou até ali ("12 de 31 cartas identificadas até aqui"), com uma barra.
6. O **detalhe de uma carta** é da impressão e junta todos os seus exemplares, de qualquer idioma ou acabamento (5 Jafar,
   cada um num idioma ou foil, aparecem juntos). O topo é um leque: a imagem oficial na frente e cada exemplar atrás, com a foto
   dele (o recorte do vídeo ou da foto, ou a capa escolhida; sem mídia, uma carta modelo "Sem foto deste exemplar", com o atalho **+ Foto ou clipe**). As setas (ou o teclado, ou arrastar) trazem o
   próximo para a frente, e tocar no da frente o abre ampliado. **O painel ao lado troca junto:** com a imagem oficial, a
   referência (set, número, raridade, o preço de hoje, as outras impressões, as suas listas e a lista dos exemplares); com um
   exemplar, o que é só dele (idioma, acabamento, de onde veio, o valor na entrada e hoje, a reserva e a troca, Editar e
   Remover). O endereço guarda o exemplar aberto (`&exemplar=ID`).
   **Estado de conservação:** cada exemplar pode ter o estado, na escala do TCGplayer (NM quase nova, LP pouco usada, que é o
   SP da LigaMagic, MP usada, HP muito usada, DMG danificada), em Editar ou já ao adicionar. O preço do TCGplayer é o de uma
   quase nova; nos outros estados, o exemplar vale uma estimativa (LP 85%, MP 70%, HP 50%, DMG 35% do mercado), que entra no
   valor da coleção, nas Estatísticas e na negociação. Sem estado, vale como NM. A valorização ("Na abertura … +23%") compara
   o mercado de hoje com o da entrada. Na negociação, o estado aparece em cada carta, vai junto para quem recebe, e mudar o
   estado pede o aceite de novo.
   **Fotos e clipes:** cada exemplar tem o grupo "Fotos e clipes", com o recorte do scan e o que você mandar em
   **+ Adicionar**: fotos (frente, verso, um detalhe) e clipes curtos da carta inclinando, que mostram o brilho da foil e os
   riscos com a luz. A foto sai sem a localização e os dados da câmera; o vídeo vira um clipe MP4 mudo de até 15 segundos.
   Tocar numa miniatura amplia (o clipe, no player do navegador), e ali ficam **Usar como capa** (a capa aparece no leque e
   na lista dos exemplares; o clipe da capa toca sozinho só na frente do leque, com o botão de pausar, e fica parado com o
   "reduzir movimento") e **Remover**. Quem vê a sua coleção vê a mídia, e numa troca ela vai junto com a carta.
   **As listas são do exemplar:** a referência não mostra listas. Em cada exemplar, o grupo **Listas** tem uma chave por lista
   sua: ligada, a lista fica com este exemplar (a carta entra nela, se faltar; no deck cheio, mais uma cópia; na coleção a
   completar, ele toma o lugar do outro). Desligada, a lista não usa este exemplar: continua pedindo a carta e pega outro,
   se houver. Numa lista exclusiva (a chave roxa, com "exclusiva" ao lado dela) o exemplar fica só nela: ligar uma desliga as outras
   na hora, e vale o último toque. As chaves mudam
   na hora e vão juntas para o servidor um pouco depois do último toque ("Salvando…", "Salvo"). A quantidade de cada carta numa lista muda na página da lista.
   **Interesse por exemplar:** no perfil de outra pessoa, o interesse vai sempre para um exemplar escolhido. O botão do card
   põe direto quando só há um exemplar livre; com mais de um, ele vira **Escolher exemplar** e abre o detalhe no primeiro
   livre. A imagem oficial não tem botão: diz "Para negociar, escolha o exemplar" e leva até ele. No **+ Pedir** e no
   **+ Oferecer** da negociação, a carta com mais de um exemplar livre abre os exemplares (estado, fotos e valor de cada um)
   para escolher. Depois da troca, a negociação concluída continua mostrando as fotos do exemplar, e o recorte do scan vira
   uma foto dele na coleção de quem recebeu. No perfil de outra
   pessoa, **Tenho interesse neste** põe na negociação aquele exemplar, com o estado e as fotos dele, e a negociação mostra
   a capa de cada cópia (tocar abre as fotos e os clipes dela). A negociação também mostra a foto de cada cópia.
7. No **cadastro** de uma pilha de cartas viradas uma a uma no mesmo lugar (um Reel "todas as cartas do meu deck"), o cardline
   detecta a pilha sozinho, conta uma cópia por carta virada e procura também nos sets que a detecção não achou. Na pipeline,
   Os sets ficam num editor como o das listas: a linha **Automático** e uma linha com chave por set (os achados no vídeo entram
   ligados; o campo acima da lista põe outro, já ligado). Desligar o Automático faz o scan procurar só nos sets ligados.
8. **Sugerir quais cartas são foil** (abertura de Magic e Pokémon, e cadastro) olha o brilho de cada carta no vídeo e põe
   em **Para conferir** as que parecem foil, com **Marcar como foil** e **Não é**. Só sugere: o acabamento (e o preço) muda
   quando você confirma, e a nota da carta fica guardada. Acerta ~3 de cada 4 sugestões e acha só uma parte das foil (o
   limiar é conservador). Na pipeline, a seção **Foil** liga ou desliga depois (vale ao reprocessar). Na abertura de
   Lorcana a foil vem da estrutura do booster, então a opção não aparece. Precisa do extra `foil`.
9. **Conferir com IA local** só fica habilitado com o Ollama rodando, e não faz parte do plano grátis. Com
   `verify_model` no `cardline.toml`, ele já vem marcado.
10. **Enviar e processar** (ou **Enviar e cadastrar**): a barra mostra o envio. Ao terminar, a página abre a
   pipeline e acompanha o progresso sozinha.

**Pelo "Compartilhar" do celular:** com o cardline instalado na tela de início (Android, Chrome), abra um vídeo na
galeria, toque em **Compartilhar** e escolha **Cardline**: o app abre na Nova pipeline com o vídeo já escolhido, e
você só confere as opções e envia. Vale um vídeo por vez. Quem ainda não entrou vê a entrada primeiro, e o vídeo
espera no aparelho (por até 6 h). Se o app foi instalado antes dessa função, o Chrome atualiza o ícone sozinho em
até um dia; reinstalar adianta. O iPhone não tem esse recurso.

Um vídeo que já foi processado é recusado, com um link para a pipeline original.

### Pipelines

![Lista de pipelines: cada abertura com as cartas que mais valem, o valor de hoje e o resultado](docs/pagina-pipelines.jpg)

A lista agrupa as pipelines por mês. Cada linha mostra as três cartas que mais valem hoje (num registro de selados,
os boosters), o tipo com o número, os sets, as redes onde já saiu, a data e o valor pago (ou, num cadastro, o valor
no cadastro). À direita ficam o valor de hoje e o resultado; no celular, o resultado aparece só em %. O status só
aparece quando pede atenção: na fila (com quantas há na frente, contando as de todas as contas), rodando (com a barra e o passo), falhou,
interrompida ou desatualizada. O filtro no topo separa **Todas**, **Aberturas**, **Cadastros** e **Selados** (e **Exportações**, quando há).

O link **Atualizações** (só do dono) abre a lista das atualizações: cada **↻ Atualizar preços**, **↻ Atualizar
números** e **Sincronizar** (Admin → Sets) disparado na página vira uma linha, com o andamento enquanto roda e,
depois, o que mudou (valor das cartas antes e depois, visualizações antes e depois, sets sincronizados). Em
**Todas**, só aparece a atualização que está rodando, para as sincronizações não afogarem as pipelines. Clicar abre
o detalhe, com o log da sincronização.
A leitura automática dos números ao abrir as Estatísticas não vira linha.
O detalhe de um cadastro tem o mesmo editar/remover por deslize e o mesmo reprocessar, mas sem vídeo.

**⚠ Repetida** marca a pipeline cujas cartas identificadas são as mesmas de outra pipeline (aberturas e
cadastros), sem contar a ordem, o foil nem as cartas repetidas dentro dela. Vale também depois de editar:
remover uma carta lida errado pode deixar a pipeline igual a outra, e restaurar desfaz o aviso. No detalhe, o
aviso tem o link da outra pipeline. O mesmo arquivo de vídeo enviado de novo já é recusado no envio; o aviso
pega o mesmo booster gravado de novo.

![Detalhe de uma pipeline: valor pago, valor das cartas e resultado; cartas com o recorte do vídeo ao lado da imagem oficial; passos com tempo de cada um; vídeo com overlay](docs/pagina-pipeline.jpg)

No detalhe de uma pipeline:

- **Valor pago** (com "editar"), **cartas na abertura**, **valor hoje** e **resultado** sobre o valor pago.
- **Cartas**: o recorte tirado do vídeo ao lado da imagem oficial, para conferir a identificação. A melhor
  carta fica destacada, e ⚠ marca uma divergência apontada pela IA local. Clicar abre os detalhes da carta.
- **Corrigir cartas**: deslize a carta para a **direita** para **Editar** ou para a **esquerda** para
  **Remover** (com o mouse, clique e arraste; pelo teclado, Tab chega nos dois botões).
  - **Editar** abre a carta com **É outra carta? Trocar** e a chave **Foil**. A troca mostra primeiro as
    sugestões, a mais provável em cima e cada uma com o porquê (o número que a IA leu, a mesma carta em outra
    versão ou em outro set, outra parecida no vídeo), e embaixo a busca no catálogo. **Voltar à reconhecida**
    desfaz a troca. Como um booster tem uma foil, marcar uma carta tira a marcação que o sistema tinha deduzido em
    outra do mesmo booster. Encantada, Épica e Icônica são sempre foil.
  - **Remover** tira uma carta identificada errada ou duplicada; ela vai para "Removidas", de onde pode ser
    restaurada.
  - **Carta não identificada**, na lista de cartas, no lugar dela no vídeo: num cadastro (vídeo ou foto), a carta que o
    reconhecimento viu sem firmar fica fora da coleção até você dizer qual é. A linha mostra o recorte e "Pode ser" a
    sugestão mais provável. **Identificar** (ou deslizar para a direita) abre as sugestões, a mais provável primeiro e
    com o porquê ("Pelo título lido do vídeo"), e a busca; a carta escolhida entra na pipeline como corrigida, e vale
    ao reprocessar. Deslizar para a esquerda descarta. Numa pilha, antes disso o scan olha de perto o trecho sem carta
    firme entre duas cartas: lê o título e confere as candidatas no índice completo do set delas, e o que firma já
    entra na lista.
  - **Para conferir**, no topo das cartas: o resto do que pede a sua confirmação. Numa abertura, quando a contagem
    não fecha o booster ("Falta uma carta comum": em Lorcana a estrutura diz a raridade); a sugestão de foil; o
    selado da foto que não é booster. **Escolher** abre as sugestões e a busca; **Descartar** tira o item, que fica em
    "Descartados" para restaurar. A lista de pipelines e o aviso do fim mostram quantos itens há para conferir,
    contando as cartas não identificadas.
  - **Sanitizar**, no topo das cartas, fica disponível quando a mesma carta aparece mais de uma vez (foil ou
    não; "↺ repete a #N" marca as que saem). Tira as repetidas de uma vez, deixando a primeira aparição de cada
    carta no vídeo; as tiradas também vão para "Removidas".
  - As edições ficam pendentes até **Reprocessar com as edições**, no fim da lista: preços, coleção e vídeo
    são refeitos. Cartas que não mudaram mantêm o preço da abertura, e uma carta que mudou de acabamento recebe
    o preço daquele acabamento no dia da abertura.

  <img src="docs/pagina-editar.jpg" width="560" alt="No celular: carta deslizada para a direita mostrando Editar, outra deslizada para a esquerda mostrando Remover, e a janela de edição com a chave Foil">
- **Passos** com status, mensagem e tempo de cada um. O passo em andamento mostra a barra de progresso. Os que não
  rodaram (desligados, ou que não existiam quando a pipeline rodou) saem da lista e ficam numa linha embaixo dela,
  "Não rodaram: …", com o motivo quando não é só "desligado".
- **O vídeo** para assistir ou baixar (com narração, **Com/Sem** escolhe a versão) e, embaixo do player, **Editar o
  vídeo**, com o resumo do que está escolhido. Ele abre o **Estúdio**, a etapa de depois de enviar, em tela inteira, como
  um editor de vídeo: o quadro do seu vídeo com o painel do total, a etiqueta, os logos e os textos do roteiro por cima; o
  **↶**/**↷** e a **linha do tempo** embaixo (uma pílula por carta e uma por texto na tela, que levam o quadro àquele
  instante); e a barra de ferramentas no pé. **Estilo**: a **Moeda** (US$ ou R$), as cores do overlay, os painéis e o fundo
  (veja **Estilo do overlay** acima) e, na abertura, **As 3 cartas mais valiosas na capa** e **Evolução das listas no
  vídeo**. **Painel**: no alto ou embaixo (embaixo, a etiqueta que não cabe abaixo da carta vai para cima dela) e o tamanho
  (80% a 125%). **Etiqueta**: o tamanho (80% a 130%). **Logos**: **O seu logo** (vem com o logo padrão,
  `data/logos/padrao.png`; **Trocar o seu logo** usa outra imagem, PNG com fundo transparente fica melhor) e **Logo do
  cardline**, com o lugar, o **Tamanho**, o **Giro** e a **Transparência** (o do cardline encolhe até 70% e fica no máximo
  60% transparente). **Textos**: o texto de cada fala que aparece na tela, o estilo, o lugar, a cor, o tamanho e o giro.
  **Som**: **Som original**, a **Música** de fundo (▶ toca; **Enviar uma música…** usa a sua), o **Volume** e o **Ouvir**
  (10 s do vídeo com a música). No quadro, tocar escolhe a peça (e abre a ferramenta dela), um dedo arrasta e dois fazem a
  pinça (o tamanho) e giram. O painel, a etiqueta e os textos vêm desenhados pelo mesmo código do vídeo: o que aparece é o
  que sai. Tudo se guarda sozinho, em segundo plano (em cima, "Guardando…" e depois "Guardado"), e o que você mudou vira o
  estilo da próxima pipeline. **Gerar o vídeo** refaz o vídeo com o que está guardado, sem identificar as cartas de novo
  (com edições nas cartas pendentes, o aviso **Vídeo desatualizado** do card oferece **Reprocessar**). O **log** da
  execução é só do administrador.
- **Roteiro**: **Editar este vídeo** liga o roteiro numa pipeline já feita, no modo escolhido (Narrador, Texto na
  tela ou Os dois). O painel tem **Todas as falas** (Narrador e texto, Só o narrador ou Só o texto, em todas de uma vez),
  a **voz do narrador** (as 58 do XTTS-v2, agrupadas em graves, médias e agudas pelo tom; ▶ toca uma amostra) e as falas.
  Cada fala fica presa na capa, numa carta ou no resumo (o menu), com o instante em segundos para o ajuste fino (▶ leva o
  vídeo àquele momento). Cada fala responde duas perguntas: **Quem fala** (**Narrador**, **Você** ou **Ninguém**) e
  **Na tela** (a chave), e uma frase embaixo diz o que vai acontecer. Na tela, escolha o **estilo** (Destaque, Mangá, Placa ou Arco),
  a **posição** (fora da carta, o padrão, que procura a faixa livre do quadro naquele trecho; ou no alto, em cima, no
  meio ou embaixo) e a **cor**; **Ajustar no vídeo** abre o Estúdio naquele texto, para **arrastar** para onde quiser e,
  com dois dedos, fazer a **pinça** (o tamanho) e **girar** (também pelos controles Tamanho e Giro; a posição vira
  "Arrastado"). Em **Você**, **Gravar** grava a sua voz para a fala (até 1 minuto; o navegador pede o microfone, e só funciona em
  cardline.com.br, com https): ela entra no lugar do narrador, no mesmo volume, e o texto vira opcional. Depois,
  **▶ Ouvir** ou **Gravar de novo**; escolher Narrador ou Ninguém tira a gravação da fala. **Salvar e refazer o vídeo** grava de novo só as falas que mudaram
  (e espera enquanto alguma fala não sai no vídeo); **Escrever outro roteiro** troca por um novo, no modo escolhido no
  menu; **Desligar** apaga o vídeo editado (as falas gravadas ficam guardadas).

  <img src="docs/pagina-narracao.jpg" width="360" alt="Painel do roteiro: a voz e as falas, cada uma presa numa carta, com quem fala, a chave Na tela e, na tela, o estilo, a posição e a cor">
- Os passos, com o tempo de cada um. O **Identificar cartas** mostra embaixo as etapas do reconhecimento (os quadros casados,
  as etapas da pilha, as cartas, o rodapé...), cada uma com a barra e o tempo dela; a barra do passo soma as etapas e não
  zera. Abertas enquanto ele roda; depois, o triângulo recolhe e expande.
- Ações: **Continuar** (depois de falha ou interrupção; na identificação, do último ponto guardado), **Rodar de novo daqui**
  (a partir de qualquer passo e, embaixo de "Identificar cartas", dos pontos guardados dele: "As cópias pelo jeito de gravar"
  e "As cartas", sem ler o vídeo de novo) e **Excluir** (remove a pipeline e as cartas que ela registrou na coleção).

### Avisos

O sino no topo, ao lado da foto, mostra os avisos da conta, com o número dos não lidos (também no título da aba):

- a pipeline que **terminou** (com quantas cartas ou boosters registrou) ou que **falhou** (com o motivo);
- o que a outra pessoa fez numa **negociação**: pediu ou ofereceu uma carta ou selado, tirou, marcou que não
  negocia, aceitou, concluiu a troca ou encerrou. Mudanças seguidas na mesma negociação, antes de você ler, viram um
  aviso só ("e mais 2 mudanças");
- **só para o administrador:** uma **conta nova** que entrou ("Nova conta: Nome (@endereço)", sem o e-mail) e uma
  pipeline de **outra conta** que **falhou** (com o motivo). Tocar abre a página dela, só para ver. O aviso também
  vai para o celular, como os outros. A pipeline do próprio administrador que falha só avisa uma vez.

**Reprocessar a pipeline de outra conta (administrador):** na página dela (aberta pelo aviso ou pelo perfil), o
administrador vê **Reprocessar como administrador**, com o passo inicial. A pipeline fica anotada ("reprocessada por um
administrador em…", e quantas vezes) e o dono recebe um aviso. `POST /api/runs/{id}/admin-rerun {"from_step"}`.

**Corrigir uma carta de outra conta (administrador):** na mesma página, o administrador desliza uma carta para a
direita e corrige **qual é a carta** ou **se é foil** (por exemplo, o foil de Magic, que o cardline ainda não deduz).
As listas e a remoção de carta continuam só do dono. A pipeline fica "desatualizada" e anotada ("uma carta corrigida
por um administrador em…"); **Reprocessar com as edições** refaz o registro na coleção do dono, que recebe um aviso
com o número de correções. `PATCH /api/runs/{id}/cards/{uid} {"foil", "card"}`.

Abrir o sino marca os avisos como lidos, e tocar num aviso abre a pipeline ou a negociação.

**No celular, com o cardline fechado:** no sino, **Ativar** faz este aparelho receber cada aviso como notificação
(Web Push), e **Testar** manda um aviso de teste. Tocar na notificação abre a tela do aviso. Cada aparelho ativa à
parte, e **Desativar** ou sair da conta para de receber nele.

- **Android** (Chrome): é só ativar no site.
- **iPhone** (iOS 16.4 ou mais novo): primeiro instale o cardline. No Safari, toque em **Compartilhar** →
  **Adicionar à Tela de Início**, abra pelo ícone e ative no sino.

### Jogos: Lorcana, Magic e Pokémon

O seletor no topo da página escolhe o jogo, e tudo segue ele: Coleção, Estatísticas, Pipelines, Sets e a nova
pipeline. Cada jogo tem as raridades e as "cores" dele (as tintas de Lorcana, as cores de Magic, os tipos de
Pokémon) nos filtros e no vídeo, e o tamanho do booster (Lorcana 12 cartas, Magic 14 no Play Booster, Pokémon 10).

| Jogo | Catálogo e imagens | Preços | Idiomas |
|---|---|---|---|
| Lorcana | [Lorcast](https://lorcast.com) | TCGplayer (normal e foil) | inglês |
| Magic | [Scryfall](https://scryfall.com) | TCGplayer (normal e foil) | inglês; português até Modern Horizons 3 (2024), quando a Wizards parou de imprimir em português |
| Pokémon | [TCGdex](https://tcgdex.dev) | TCGplayer (normal, ou holo nas raras que só saem holo, e reverse holo) | inglês e português |

**Duas línguas:** quando o set saiu em português, o reconhecimento compara com as duas imagens de cada carta. A
carta é uma só (o mesmo número no set), e a cópia fica marcada com o idioma da imagem que casou melhor: na coleção
ela aparece com o selo **PT**, o nome e a imagem em português. O preço é o do TCGplayer, que cota a versão em
inglês. No Pokémon, o "foil" é o **reverse holo**.

**Fichas e emblemas (Magic):** entram no set de origem (as do `tbfz` no BFZ), com a raridade **Ficha** e o número
com um T na frente (`T6`). O cadastro as reconhece e elas entram na coleção com o preço delas. Ficam fora do total
do set na aba Sets, das coleções para completar (a não ser que o filtro peça a raridade Ficha) e da abertura: a
ficha que vem no booster não é uma das 14 cartas.

**Ainda sem dedução:** em Lorcana a foil de cada booster é deduzida pela estrutura dele. Em Magic e Pokémon, o
booster tem mais de um slot especial e a ordem varia; por enquanto a foil (reverse holo) é marcada na edição da
carta, até haver vídeos de verdade para calibrar.

### Admin: Sets

![Admin → Sets: cada set com a foto do booster, data de lançamento, cartas no catálogo e na coleção, se já é reconhecido em vídeo, e o botão Sincronizar](docs/pagina-sets.jpg)

Só o administrador vê os sets: ficam dentro da aba **Admin**, ao lado do **Painel**. A base de sets que o cardline
conhece é uma só para todas as contas. Cada set mostra o ícone, a data de lançamento, quantas cartas tem no
catálogo e na sua coleção, e se já é **reconhecido em vídeo** (imagens baixadas e índice pronto). As cartas de
Lorcana não têm símbolo de expansão (o símbolo embaixo é a raridade), então o ícone de cada set é a **foto
oficial do booster** no TCGplayer, com o fundo branco removido. Sets sem booster avulso (promos, quests)
ficam com um selo hexagonal com o código do set.

- **Sincronizar** roda o `cardline sync` em segundo plano: sets novos, cartas, preços, imagens, índices e
  ícones. Saiu um set novo, é só clicar; a página mostra o andamento e se atualiza no fim. Roda uma
  sincronização por vez: com outra rodando, **Sincronizar** e **Baixar** continuam liberados, e o pedido entra
  na fila (aparece como "Na fila" na aba Pipelines) e começa sozinho quando a anterior termina. **Tirar da fila**
  cancela um pedido que ainda não começou, e a fila continua depois de reiniciar o servidor.
- **Magic e Pokémon:** a aba lista os sets de booster e os baixados (com busca; digitar 2 letras ou mais procura também os outros: promos,
  Commander, Signature Spellbook...), e **Baixar** traz as cartas, os preços, as
  imagens nas duas línguas e o reconhecimento de um set (1 a 3 minutos). Só os sets baixados aparecem na nova
  pipeline e nos selados; Sincronizar mantém os baixados em dia. Pela linha de comando:
  `uv run cardline sync --game magic --sets fra,blb` ou `--game pokemon --sets sv01`.
- **Trocar ícone** põe uma imagem sua (o logo do set, por exemplo) no lugar da foto do booster. A
  sincronização não troca um ícone escolhido por você, e **Usar a foto do booster** desfaz a troca.

O ícone aparece na capa e no painel do vídeo que vai somando o booster, na lista e no detalhe das pipelines e no
detalhe de cada carta. A foto é guardada em resolução cheia (até 1000 px) para a capa, e a página usa uma
miniatura leve; ícones guardados pela versão anterior, menores, são baixados de novo na próxima sincronização.

### Admin: Chefões

Também dentro da aba **Admin**, só para o administrador, para testar e calibrar os chefões do bichinho. Ele chama o
**chefão de evento** (o que vem de tempo em tempo), a **Reunião dos Filhos** (os três juntos) ou a **Rainha das Doze**,
escolhe o lugar, a duração e se começa **agora** ou numa hora marcada. A **potência** vale só para aquela sessão e mexe
nos dois lados: com 2, o chefão aguenta o dobro e bate o dobro; com 0,5, metade dos dois; com 1, é a luta de sempre. O
prêmio não muda. O evento comum cuja janela cruza a da sessão não vem, e a Rainha chamada por aqui não gasta relíquias.
A lista mostra cada sessão com o estado e a vida de cada chefão; a agendada pode ser cancelada, e a que está
acontecendo, encerrada. As rotas são `GET`/`POST /api/admin/chefoes` e `DELETE /api/admin/chefoes/{id}`
(`cardline/petsessions.py`).

### Contas: entrar com o Google e compartilhar

A página pede login com a conta do Google. Cada pipeline, carta, selado, atualização e histórico de valor tem
dono: cada um vê e mexe só no que é seu, e as redes (YouTube, Instagram) e os logos também são de cada conta.

- **Entrar:** no endereço público (https, `public_url`), **Fazer login com o Google** leva à escolha da conta no
  Google, que volta logada para a página. Pelo IP da rede de casa (http) o Google não aceita esse retorno, então lá
  **Entrar com o Google** mostra um código: abra google.com/device, entre com a conta e digite o código (o mesmo
  fluxo da conexão do YouTube). A sessão dura 30 dias, se renova enquanto a página é usada e vale só no endereço
  em que você entrou.
- **Tokens de acesso** (menu da foto → Tokens de acesso): para um programa seu (um agente, um script) jogar o bichinho
  por você. Dê um nome e a validade (30 dias, 90 dias ou 1 ano) e copie o token na hora: ele começa com `cl_` e não
  aparece de novo (o banco guarda só o sha256). O programa manda `Authorization: Bearer <token>` e alcança só o escopo
  `bichinho`: `/api/pet…` e o sino (`/api/notifications`). A coleção, as pipelines, a conta, o compartilhamento, o
  admin e os próprios tokens respondem 403, o administrador não tem os poderes dele por um token, e o token age só na
  conta de quem o criou (sem `X-Cardline-Owner`). Ele não se renova com o uso, e revogar vale na hora. Até 10 por conta.
  No diário do bichinho, o que uma ação do token gravou (POST, PATCH…; olhar não conta) ganha um terminal pequeno antes
  da hora. Só nos seus bichinhos: a torcida ou o presente que o seu programa dá a outra conta aparece no diário dela
  sem a marca. **O contrato** (OpenAPI 3.1) está em `GET /api/pet/openapi`, alcançável pelo próprio token: as rotas do
  escopo, o que cada uma faz e quando usar, o catálogo das ações do `/api/pet/act` com o formato do `arg`, os erros e
  os números do boletim. Quando `info.version` muda, o programa relê. **As regras** estão no manual do jogador, também
  alcançável pelo token: `GET /api/pet/manual` (as seções em JSON, cada uma com o que um programa precisa saber em
  `api`) ou `GET /api/pet/manual?formato=md` (o texto inteiro). O `/openapi.json` e o `/docs` automáticos do
  FastAPI não existem mais (mostravam a todos as rotas do administrador). O que o tempo jogou sozinho (o boletim da hora, a defesa, a volta da viagem) nunca leva a marca, mesmo
  quando foi a chamada do token que fez a conta andar.
- **Quem entra:** qualquer conta do Google, no plano grátis. Para fechar a entrada, liste os e-mails em
  `allowed_emails` (aí entram só eles, o administrador e quem recebeu um compartilhamento). O administrador
  (`admin_email`) fica com tudo o que existia antes das contas (e com o que a linha de comando cria) e é quem
  sincroniza os sets, troca os ícones e configura o cliente OAuth. Sem `admin_email`, o primeiro a entrar vira o
  administrador.
- **Planos:** o administrador não tem limite e vê a aba **Admin** (vídeos publicados pelo cardline, cartas
  registradas, pipelines executadas, as contas com o uso do dia e os vídeos liberados para os parceiros). O
  **grátis** tem, por dia: 2 aberturas de booster, 1 cadastro de coleção, 1 registro de selados, 2 exportações de lista e 2 atualizações
  (preços ou números das redes; a leitura automática dos números é só do administrador). Passou do limite, a
  pipeline é criada do mesmo jeito, mas fica **aguardando**: quando o limite liberar (o dia vira à meia-noite),
  **Rodar agora** coloca ela na fila. Reprocessar uma pipeline que já rodou não conta. A conferência das cartas
  com IA (o modelo de visão roda no servidor) não faz parte do grátis: a chave fica desligada e travada. O
  administrador torna uma conta **Premium** (ou a volta para o grátis) na lista de contas do Admin, e o `@nome` de
  cada linha abre a conta só para ver, mesmo com o perfil privado. O grátis tem até
  3 listas de cartas. O Premium, por enquanto, não tem limite de pipelines, de atualizações nem de listas (as regras
  dele ainda vão ser definidas); como o grátis, ele não tem a conferência com IA, e a abertura precisa liberar o
  vídeo para os parceiros.
- **Perfil:** cada conta tem um endereço, `cardline.com.br/@nome` (o primeiro nome, nunca o e-mail; dá para mudar
  no menu da foto). É nele que a página de quem entrou fica: a raiz leva para lá, com o resto do endereço junto
  (`cardline.com.br/#/pipelines` vira `cardline.com.br/@nome#/pipelines`), e sem entrar a raiz é a página de
  entrada. Com **Perfil público** ligado (o padrão de toda conta nova), qualquer pessoa com o link vê a coleção, os selados, as estatísticas
  e as pipelines, sem entrar e sem nenhuma ação. Privado, o link mostra como pedir acesso: o dono torna o perfil
  público ou compartilha com o e-mail da pessoa, que entra com a conta do Google e vê pelo mesmo endereço.
  O menu da foto junta tudo isso em grupos, como os Ajustes do iPhone: **Perfil** (o endereço, com **Mudar**, a
  chave **Perfil público** e **Copiar o link**), **Compartilhado com** (os e-mails e as contas das negociações, com
  **Remover**, e o campo para compartilhar), **Compartilhados com você**, **Preferências** (moeda e tema) e
  **Conta** (o plano, o painel Admin no celular e **Sair**), com **Excluir minha conta** por último. Quem
  visita não recebe o log das pipelines nem o vídeo enviado (só o vídeo com overlay e os recortes).
- **Vídeo para os parceiros:** na abertura de booster, **Liberar o vídeo para os perfis parceiros do cardline**
  autoriza o cardline e os perfis parceiros a editar o vídeo original (sem overlay nem narração) e a publicá-lo com
  a marca d'água, a narração e o conteúdo de cada perfil. As regras estão no termo de uso, em
  `cardline.com.br/termos` (**Ler o termo de uso**, ao lado da chave, abre o mesmo texto num popup). É obrigatório
  no plano grátis e não muda depois do envio; quem quiser que o vídeo deixe de ser usado pede pelo contato do termo.
  Cada pipeline liberada guarda a versão do termo que valia no envio. Na aba Admin, **Baixar original** baixa o
  vídeo como foi enviado, e **Nova pipeline** roda o original de novo numa conta escolhida (a sua ou a de um
  parceiro), com o logo, a narração e as redes dela: as cartas não entram na coleção dessa conta (a pipeline
  aparece como "Vídeo de parceiro" e fica fora das Estatísticas), não conta no limite do dia, e cada vídeo entra uma vez
  em cada conta. A pipeline nova não leva nada de quem enviou (nem o nome do arquivo). O termo é o arquivo
  `cardline/web/termos.html`: ao mudar o texto, mude também a data em `<meta name="versao">` e no "Versão de...".
- **Privacidade:** a política de privacidade fica em `cardline.com.br/privacidade` (arquivo
  `cardline/web/privacidade.html`), com link na tela de entrada e no rodapé, ao lado do termo de uso dos vídeos.
  É o endereço a informar ao Google (tela de consentimento do OAuth e auditoria da API do YouTube) e à Meta (as
  instruções de exclusão de dados ficam em `/privacidade#excluir`). O contato das duas páginas é
  contato@cardline.com.br.
- **Excluir a conta:** no menu da foto, **Excluir minha conta** (confirmando com o endereço do perfil) apaga na hora
  a conta, as sessões, as pipelines com as pastas e os vídeos, a coleção, os selados, o histórico de valor, as
  atualizações, os compartilhamentos que ela fez, os logos e o acesso ao YouTube (revogado no Google) e ao
  Instagram. Com uma pipeline rodando ou um vídeo sendo publicado, espera terminar. O que foi publicado nas redes
  fica lá, e as cópias dos vídeos liberados para os parceiros (as pipelines feitas no Admin) seguem o termo. A
  conta do administrador não sai pela página.
- **Compartilhar:** no menu da conta (a foto, no topo), **Compartilhar a minha coleção** com um e-mail. A pessoa
  entra com a conta do Google dela e, em **Ver a coleção de**, escolhe a sua: vê as pipelines, os vídeos, a
  coleção, os selados e as estatísticas, sem nenhuma ação (uma faixa avisa que é só visualização). **Remover** tira o
  acesso na hora.

A entrada por código usa o mesmo cliente OAuth do YouTube (tipo "TVs e dispositivos de entrada limitada"; o passo
a passo está em [Redes](#redes-youtube-instagram-e-tiktok)); para configurar sem a página, rode
`uv run cardline google` (a chave secreta é pedida sem aparecer na tela). O botão precisa de outro cliente, do tipo
**Aplicativo da Web**, no mesmo projeto: em **Google Auth Platform → Clientes → Criar cliente**, cadastre o URI de
redirecionamento `https://seu-dominio.com.br/api/auth/google/callback` e salve o ID e a chave com
`uv run cardline google --web` (ficam em `data/google/`, fora do git). Enquanto o app do Google Cloud estiver em **Teste**, só entram
as contas cadastradas como **usuários de teste** (Público-alvo): adicione o e-mail de quem você convidar, ou
publique o app. Com só as permissões de login (e-mail e nome) o Google não exige verificação; com o YouTube junto,
aparece o aviso de "app não verificado" na autorização.

Os e-mails ficam em `data/config.toml`, fora do git (o repositório é público):

```toml
admin_email = "voce@gmail.com"
allowed_emails = ["amigo@gmail.com"]   # opcional: fecha a entrada (o padrão, "*", deixa qualquer conta entrar)
```

### Redes: YouTube, Instagram e TikTok

O painel **Postar nas redes**, no detalhe de uma abertura, posta o vídeo e vincula cada post à pipeline. O
A aba **Estatísticas** ganha o gráfico **visualizações e reações por dia de publicação**: as visualizações num
gráfico e as reações (curtidas + comentários) no outro. Há uma barra por dia em que algum vídeo saiu, empilhando os
vídeos do dia com uma cor para cada vídeo (somando as redes). A data fica embaixo da barra. Ao passar o dedo ou o
mouse numa barra aparecem, com a cor de cada um, a pipeline, o horário de publicação (o programado no YouTube, ou o
da publicação), os números e o resultado do booster. Vídeo programado que ainda não saiu fica fora das barras até o
dia dele. A tabela faz de legenda: cada post tem o ponto com a cor do vídeo, a data e a hora, e vem do mais visto
para o menos visto.

- **Compartilhar o vídeo** funciona com qualquer rede e sem configurar nada. No celular, copia a legenda e abre
  o compartilhamento com o vídeo (escolha YouTube, Instagram ou TikTok); no computador, baixa o vídeo.
- **Já postou?** Cole o link do vídeo no YouTube, do Reel ou do TikTok: o cardline reconhece a rede e vincula.
  Com o YouTube conectado, a lista dos últimos vídeos do canal já aparece para vincular com um toque.
- **Números:** YouTube e Instagram conectados são lidos pela API ao abrir as Estatísticas (quando algum vídeo está com a
  leitura de mais de 30 min) e em **↻ Atualizar números**, no gráfico de redes das Estatísticas, que lê todos os vídeos
  vinculados de uma vez, em segundo plano, e mostra quando foi a leitura. **Atualizar números** no painel de uma pipeline lê só os
  vídeos dela. No TikTok, sem API, use **Informar números**. Cada leitura fica guardada.
- **Programar:** preencha **Programar a publicação** e os botões viram **Programar no YouTube / no Instagram**.
  No YouTube, o vídeo sobe na hora, fica privado e o próprio YouTube publica na data, mesmo com o PC desligado
  (sem a auditoria do Google, porém, o vídeo fica travado como privado e a data não vale). O Instagram não programa
  pela API: o cardline guarda o pedido e publica na hora marcada, então o PC precisa estar ligado e o túnel
  aberto. Se não der (túnel fechado, Instagram desconectado), tenta de novo a cada 30 s e, 1 h depois da hora,
  desiste e avisa na página. No TikTok, use o agendamento do próprio app. Na lista de pipelines, a rede
  programada aparece com o ícone apagado.

**YouTube (postar pela API e ler os números):**

1. No [Google Cloud](https://console.cloud.google.com), crie um projeto e ative a **YouTube Data API v3**.
2. Configure a **tela de consentimento OAuth** (tipo externo). Em **Público-alvo**, adicione a conta do canal
   como **usuário de teste**: sem isso, o Google bloqueia a conexão com "Erro 403: access_denied" (o app está em
   teste). Com o app em "Teste", a autorização vence a cada 7 dias; publicar o app (mesmo sem verificação)
   evita as duas coisas, com um aviso de "app não verificado" na hora de autorizar.
3. Em **Credenciais**, crie um **ID do cliente OAuth** do tipo **"TVs e dispositivos de entrada limitada"** e
   configure com `uv run cardline google` (ou cole o ID e a chave na página). Ficam em `data/youtube/`, fora do
   git, e o mesmo cliente serve para entrar na página.
4. **Conectar o canal do YouTube**: abra google.com/device (no celular ou no computador) e digite o código.

O vídeo vai com as **tags** de `youtube_tags` (lorcana, disney lorcana, booster, abertura de booster, tcg, br,
brasil) mais o nome do set; dá para editar no painel antes de postar.

Atenção: o YouTube trava como **privado** todo vídeo enviado por um projeto de API que não passou pela
[auditoria do Google](https://support.google.com/youtube/answer/7300965), e não dá para mudar depois. Até lá,
poste pelo app e vincule o link.

**Instagram (Reels pela API e os números):**

1. A conta do Instagram precisa ser **profissional** (Criador de conteúdo ou Comercial).
2. Em [Meta for Developers](https://developers.facebook.com/apps), crie um app com o caso de uso **"Gerenciar
   mensagens e conteúdo no Instagram"**. Em Funções do app → **Testadores do Instagram**, adicione a conta e aceite
   o convite no Instagram (Configurações → Apps e sites).
3. Em **Configuração da API com login do Instagram**, gere o token de acesso da conta com as permissões
   `instagram_business_basic`, `instagram_business_content_publish` e `instagram_business_manage_insights`, e cole
   na página (**Conectar o Instagram**). O token vale 60 dias e o cardline renova antes de vencer.

O gráfico **Visualizações por data**, nas Estatísticas, soma as visualizações dos vídeos vinculados por rede em cada
dia em que os números foram lidos (a última leitura do dia de cada vídeo; o TikTok entra pelos números informados).

Publicar na própria conta não precisa de revisão da Meta, e o Reel sai público. O Instagram baixa o vídeo de um
endereço público: o cardline oferece o arquivo pelo túnel (ngrok) durante a publicação, então abra a página pelo
túnel ou configure `public_url`.

**TikTok:** a API do TikTok só publica em modo privado até o app passar pela auditoria deles (2 a 6 semanas), e
até para mandar aos rascunhos ou ler os números o app precisa ser aprovado. Por isso o TikTok vai pelo
compartilhamento, e os números são informados à mão.

Cada conta conecta o próprio canal e o próprio Instagram: quem você convidar não posta nas suas redes, e quem
só vê a sua coleção não vê o painel de postar.

### No celular e acesso remoto

<img src="docs/pagina-celular.jpg" width="400" alt="Página no celular: aba Estatísticas e detalhe de uma pipeline">

A página funciona no celular. Por padrão o servidor só aceita conexões da própria máquina. Para acessar de
outro aparelho:

- na rede local: `uv run cardline serve --host 0.0.0.0` e abra `http://IP-da-máquina:8000`;
- de qualquer lugar: um domínio próprio pelo túnel do Cloudflare (abaixo) ou um túnel rápido, como `ngrok http 8000`.

Sem entrar com o Google, a API responde 401 e os arquivos das pipelines (vídeos, recortes) não abrem. O Instagram
baixa o vídeo por um link assinado, que só serve para aquele arquivo.

### Domínio próprio, sem IP fixo (túnel do Cloudflare)

O cardline continua rodando no seu PC; o Cloudflare é só a porta de entrada. O `cloudflared` abre uma conexão de
saída até ele, então não precisa de IP fixo nem de abrir porta no roteador, a troca de IP da operadora não
atrapalha (funciona até atrás de CGNAT) e o https vem pronto. O PC precisa ficar ligado: desligado, o domínio
mostra um erro do Cloudflare até ele voltar.

1. No [Cloudflare](https://dash.cloudflare.com) (plano Free), adicione o domínio e troque os servidores DNS dele
   pelos dois que o Cloudflare indicar (no Registro.br: o domínio → DNS → **Alterar servidores DNS**).
2. Instale o [cloudflared](https://github.com/cloudflare/cloudflared/releases) (o binário `cloudflared-linux-amd64`
   em `~/.local/bin/cloudflared` basta) e crie o túnel:
   ```bash
   cloudflared tunnel login                 # autoriza o domínio no navegador
   cloudflared tunnel create cardline
   cloudflared tunnel route dns cardline seu-dominio.com.br
   ```
3. Copie `deploy/cloudflared.yml` para `~/.cloudflared/config.yml`, com o ID do túnel e o domínio.
4. Serviços do usuário, que ligam junto com o PC e voltam sozinhos se caírem:
   ```bash
   cp deploy/cardline.service deploy/cloudflared.service ~/.config/systemd/user/
   systemctl --user enable --now cardline cloudflared
   loginctl enable-linger      # ligam no boot, mesmo sem ninguém entrar no PC
   ```
   O log do servidor fica em `data/servidor.log`; `systemctl --user restart cardline` reinicia (espere as
   pipelines da fila terminarem).
5. Em `data/config.toml`: `public_url = "https://seu-dominio.com.br"` (de onde o Instagram baixa o vídeo).

O plano grátis recusa requisições com mais de 100 MB, então a página envia o vídeo em partes de 32 MB. Os arquivos
com dono saem com `Cache-Control: private` (o Cloudflare guarda imagens e vídeos por padrão; esses nunca ficam no
cache dele) e a página revalida a cada abertura, então uma atualização aparece na hora. O Cloudflare não permite
usar o plano grátis para servir muito vídeo; para você e alguns convidados assistirem às aberturas não é problema,
mas um site de vídeos com muito acesso precisaria de outro caminho.

### API

Toda a API, menos `/api/auth/*` e `/api/profiles/*`, exige a sessão (o cookie `cardline_sessao`) e responde só com
os dados de quem entrou. Um token de acesso (`Authorization: Bearer cl_…`, criado no menu da foto) vale no lugar da
sessão, só nas rotas do escopo dele (`bichinho`: `/api/pet…` e `/api/notifications…`); fora delas, inclusive no
`/api/auth`, a resposta é 403. Com o cabeçalho `X-Cardline-Owner: <id>`, mostra os dados de quem compartilhou com você ou
tem o perfil público, e aí só `GET` (sem sessão, só as rotas que a página do perfil usa).

| Método | Rota | Para quê |
|---|---|---|
| GET | `/api/auth/me` | quem entrou (ou `{"user": null}`), se é o administrador, com quem compartilhou e quem compartilhou com ele |
| GET | `/api/auth/google` | entrar pelo botão (no endereço público): vai para a escolha da conta no Google, que volta para `/api/auth/google/callback` e abre a sessão |
| POST | `/api/auth/start`, `/api/auth/poll` | entrar pelo código: pede o código para google.com/device; `{"id": "…"}` pergunta se já foi digitado e, quando foi, abre a sessão |
| POST | `/api/auth/logout` | sai (encerra a sessão) |
| GET / POST / DELETE | `/api/tokens`, `/api/tokens/{id}` | os tokens de acesso (só com a sessão da página): a lista sem o valor; `{"name": "…", "days": 90, "scope": "bichinho"}` cria e devolve o `token` uma vez; `DELETE` revoga na hora |
| GET / POST / DELETE | `/api/shares`, `/api/shares/{email}`, `/api/shares/user/{id}` | com quem você compartilha (`{"email": "…"}` adiciona; o que veio de uma negociação vem como `{"user": {…}}`, sem o e-mail, e sai por `user/{id}`) e quem compartilha com você |
| GET | `/api/profiles/{handle}` | o perfil de um endereço: se quem abriu pode ver (dono, público ou compartilhado), sem o e-mail |
| PATCH | `/api/profile` | `{"handle": "rafael", "name": "Rafael", "public": true, "ranked": true}`: o endereço, o nome que aparece, se o perfil é público e se aparece nos rankings |
| GET | `/api/feed?scope=seguindo&offset=0` | o feed do Início: os cards de você e de quem você segue (`todos`: das contas que você pode ver), 20 por vez, com `next` para continuar |
| GET | `/api/activity` | os cards de uma conta só (com o `X-Cardline-Owner`: o perfil de outra pessoa) |
| POST | `/api/events/{id}/reaction` | `{"on": true}`: a reação 🔥 num card de quem você pode ver (a primeira avisa o dono) |
| GET | `/api/follows` | quem segue você, quem você segue, os pedidos esperando o seu aceite e os seus pedidos (nunca o e-mail) |
| POST / DELETE | `/api/follow/{handle}` | seguir (perfil público: `ok`; privado: `pending`, o pedido) e deixar de seguir ou cancelar o pedido |
| POST | `/api/followers/{id}/accept` | aceita o pedido para seguir |
| DELETE | `/api/followers/{id}` | recusa o pedido ou tira o seguidor (no perfil privado, ele deixa de ver) |
| GET | `/api/people/suggested` | quem seguir: perfis públicos que você ainda não segue, dos que têm mais cartas |
| GET / POST | `/api/events/{id}/comments` | os comentários do card (com `can_delete`) e `{"text": "…"}` para comentar (até 280 caracteres, dez por minuto; avisa o dono) |
| DELETE | `/api/comments/{id}` | apaga o comentário (quem escreveu, o dono do card ou o administrador) |
| GET | `/api/people/recent` | quem acessou nos últimos 30 dias, entre os perfis que você pode ver (sem a hora), com quantas cartas tem e se você segue |
| GET | `/api/rankings?game=lorcana&scope=todos` | os rankings do jogo (`&board=valor` para um só), com a sua posição (`hidden`: só você vê) |
| GET | `/api/pet/manual` | o manual do jogador do bichinho (o mesmo de Mais → Manual): as seções com o texto em Markdown e em HTML e o que um programa precisa saber (`api`); `?formato=md` devolve o manual inteiro em Markdown |
| GET | `/api/pet/eventos` | a agenda e a Grande Ruptura, com as cinco frentes, o relógio, a corrupção e o relatório |
| POST | `/api/pet/ruptura/segurar` | vota para adiar a última leva da frente indicada em `place` |
| GET | `/api/pet/openapi` | o contrato das automações do bichinho (OpenAPI 3.1, recortado para o escopo `bichinho` dos tokens): as rotas, o que fazer, as ações do `/api/pet/act` e o boletim; a cópia revisada fica em `docs/openapi-bichinho.json` (`scripts/openapi_bichinho.py`) |
| GET | `/api/pet` | o bichinho da conta mostrada (com o `X-Cardline-Owner`: o de outra pessoa, sem o diário): as barras, as forças, o elemento e as afinidades, o lugar com os bichinhos que estão lá (na feira, o nível de cada barraca, `scene.stalls`), os tipos de cada cuidado, os quadros do desenho, a atividade da rede e, sem bichinho, as pipelines que chocam um ovo (`discs`) |
| POST / PATCH | `/api/pet` | `{"run_id": 12, "name": "Fagulha"}`: o gacha (o cardline escolhe as cartas da pipeline e elas viram o monstrinho; com um ativo, ele vai para a reserva; `result` traz as cartas, a raridade, as estrelas, o brilho e o desenho da revelação; a lista das pipelines, com a chance de cada raridade, vem em `pulls` no `GET`); sem `run_id`, o ovo do rancho; `{"name": "…"}` muda o nome (até 16 caracteres) |
| POST | `/api/pet/act` | `{"action": "comer", "arg": "biscoito"}`: um cuidado com o tipo em `arg` (`comer`, `carinho`, `bronca`, `brincar`), `descansar`, `acordar`, `ir` (o lugar), `comprar` (a comida da quitanda e do boticário, só com ele na feira), `vender` (uma comida para a quitanda, do nível 3 dela, só na feira), `bau` (o baú maior do ateliê, `80` ou `100`, só na feira), `ferreiro` (o item do estoque do dia, pelo índice em `arg`, só na feira), `talento` (`chave:grau`, com `:variante` quando o V tem escolha), `atributo_talento` (`chave:nó:atributo`), `refazer` (`livre` ou `pago`), `caminho` (a escolha única da vez) ou o equipamento (`vestir`, `tirar`, `forjar`, `elevar`, `desmontar`, com o id do item em `arg`). Devolve a tela e, em `result`, o que aconteceu (`fx`: o que a cena anima) |
| POST | `/api/pet/swap`, `/api/pet/release` | `{"pet_id": 4}`: traz o monstrinho da reserva para o rancho (o ativo vai para a reserva) ou o solta (vai para o salão e deixa moedas) |
| GET | `/api/pet/defense` | a defesa de onde o bichinho de quem entrou está: o nível, o recorde, o time (os postos), as últimas rodadas, o que rendeu enquanto a pessoa estava fora (`away`, uma vez), os monstrinhos de cada nível e a rodada de agora (`replay`: o caminho de cada monstrinho e cada golpe, a partir de `since`) |
| GET | `/api/pet/gear` | o baú de equipamentos da conta: cada item com o nome, o lugar no corpo, a raridade, o nível, os bônus, o poder, o efeito único (épico e lendário), as cores do ícone e os preços da forja, do elevar (`elevate`: o combustível, o nível de destino, o pó e as moedas) e do desmonte; `top` é o teto do item para o bichinho; `worn` são os vestidos (`tirar` leva o id do item em `arg`) |
| GET | `/api/pet/defense` | (também) o chefão de evento de agora (`boss`): onde, até quando, a vida, quem mais bateu e quanto a conta bateu |
| GET | `/api/pet/{id}` | o bichinho de outra conta, tocado na cena: as barras, o nível, as forças, o equipamento, os talentos e o poder, e o que o seu pode fazer com ele (`actions`, com o motivo quando não pode) e a sua sacola (`bag`) para o presente |
| POST | `/api/pet/{id}/play` | brincar junto com o bichinho de outra conta (no mesmo lugar, uma vez por dia em cada par; 429 depois). Devolve a tela dele e `result` |
| POST | `/api/pet/{id}/gift` | `{"item": "pimenta_dragao"}`: uma comida da sua sacola para a dele (um presente por dia em cada um; 429 depois) |
| GET | `/api/pet/chamado` | a prévia do chamado de amigos no chefão do evento (só leitura): o chefão, o custo (o Berrante), cada amigo de laço (quem vem, quem não pode e por quê, o que larga, quanto ajuda) e se o time derruba; `?pets=1,2` são os marcados. `?defense=true` mostra a prévia de reforços no muro da Defesa |
| POST | `/api/pet/chamado` | toca o Berrante: `{pets, ver, understood}`, tudo ou nada; 409 com a prévia nova se algo mudou desde a prévia (nada é gasto). O "Tirar de lá" vai pelo `/api/pet/act` (`voltar_chamado`) e o Berrante se compra pelo mesmo (`berrante`, na Feira). Envie `defense: true` para chamar reforços. Na Feira, compre com `berrante_reforco` ou `berrante_comando`. Use `dispensar_reforcos` para mandá-los de volta |
| POST | `/api/pet/reuniao/comando` | `{"focus": "cura"}` mira nesse irmão pelo grupo inteiro e gasta um Berrante de comando na primeira ordem. Quem tocou pode trocar para outro irmão vivo ou liberar com `auto` |
| GET | `/api/pet/feira` | a feira: as barracas (quem atende e o que cada uma vende, com quantos ele tem e o gosto), o estoque do dia do ferreiro (o item, o preço e se já foi vendido) e se ele está lá para comprar |
| GET | `/api/pet/looks` | a vitrine do estilo: o que fica em volta (as auras e as asas) e os rastros, o que a conta tem e o que ele usa (comprar, usar e tirar vão pelo `/api/pet/act`, com `estilo`) |
| POST | `/api/pet/train` | `{"stat": "forca", "solo": false}`: manda treinar. Se ele obedece, `result.game` traz o mini jogo (o jogo, a facilidade e o `token`); com `solo`, o treino sai sem jogo |
| POST | `/api/pet/train/finish` | `{"token": "…", "score": 0.8}`: o fim do mini jogo (a nota de 0 a 1 decide o quanto a força sobe e o que a rede aprende; vale uma vez, em até 10 minutos) |
| POST | `/api/pet/spar` | `{"mode": "ataque"}` ou `"defesa"`: a rodada de 30 s com o treinador do campo (ele vai até lá). `result` traz a reprise, a medida de segundo em segundo (`meter`: o dano por segundo, os críticos, o golpe, o arcano, o efeito; na defesa, a vida, as esquivas, o guardado, o devolvido e o curado) e a ficha. Não gasta nem rende nada |
| POST | `/api/pet/retire` | aposenta o bichinho (vai para o salão, como o que morre) |
| POST | `/api/pet/fuse` | `{"a": 4, "b": 9, "name": "Nome"}`: a fusão de dois do salão ou da reserva num ovo, por cristais de memória; devolve a tela e, em `result`, quem nasceu |
| GET | `/api/pet/ranch` | os bichinhos das contas que você pode ver, com o que dá para fazer com cada um (`can_cheer`, `can_fight`, `fight_block`) |
| POST | `/api/pet/{id}/cheer` | o carinho no bichinho de outra conta (um por dia em cada um; 429 depois) |
| POST | `/api/pet/{id}/battle` | desafia o bichinho de outra conta: devolve a luta, jogada a jogada (429 com o motivo quando não dá: o limite do dia, o sono, a saúde) |
| GET | `/api/pet/battles/{id}` | a reprise de uma luta (só as duas contas dela) |
| DELETE | `/api/account` | `{"confirm": "rafael"}` (o endereço do perfil): exclui a conta de quem entrou e tudo o que é dela |
| GET | `/api/quota` | o plano de quem entrou, os limites por dia e o que já foi usado hoje |
| POST | `/api/runs/{id}/release` | coloca na fila a pipeline que aguardava o limite do dia (429 se o limite de hoje já foi usado) |
| GET | `/api/admin/stats` | só o administrador: vídeos publicados, cartas registradas, pipelines executadas, contas e vídeos liberados para os parceiros |
| GET | `/api/admin/video-models` | só o administrador: os modelos do vídeo em chroma key (`id`, `name`, `private`, `ready`, `poster`, `style`: `realista` ou `desenho`), com os limites do envio |
| POST | `/api/admin/video-models?name=…&ext=mp4&style=desenho` | só o administrador: o corpo é o vídeo do modelo (MP4, MOV ou WebM, até 90 s e 80 MB); `style=desenho` para as mãos de desenho animado do estilo desenho. 400 com o que falta quando não há as duas cores ou a pilha no meio do primeiro quadro. Devolve o modelo (`id` como `m1`) |
| PATCH | `/api/admin/video-models/{id}` com `{"name": "…", "private": true, "style": "desenho"}` | só o administrador: o nome, "Só para mim" e o estilo (mudar o estilo prepara o modelo de novo) |
| DELETE | `/api/admin/video-models/{id}` | só o administrador: apaga o modelo (409 com uma exportação dele na fila) |
| GET | `/api/admin/queue` | só o administrador: a pipeline rodando e as da fila (todas as contas), na ordem em que vão rodar |
| PUT | `/api/admin/queue` | só o administrador: a ordem nova da fila (`{"ids": [...]}`); as que não vierem continuam depois |
| DELETE | `/api/admin/queue/{id}` | só o administrador: tira da fila (fica interrompida; o dono recebe um aviso) |
| POST | `/api/admin/queue/{id}/stop` | só o administrador: para a pipeline que está rodando (fica interrompida, continua do ponto guardado) |
| GET | `/api/meta` | moedas e cotação, passos, sets, raridades e se o Ollama está disponível |
| GET | `/api/collection` | cartas da coleção, agrupadas por carta e acabamento, com as cópias (cada uma com o `id` e o `condition`) |
| POST | `/api/collection` | `{"card": "crd_…", "foil": false, "lang": "pt", "condition": "LP", "qty": 2}`: cópias avulsas, pelo preço de hoje |
| PATCH / DELETE | `/api/collection/{id}` | `{"foil": true}`, `{"lang": "en"}`, `{"condition": "MP"}` (`""` tira o estado) e/ou `{"card": "crd_…"}` corrigem a cópia; DELETE tira da coleção |
| POST | `/api/collection/{id}/media` | `{"upload": "…", "role": "frente"}`: uma foto ou um clipe do exemplar, enviado antes em partes (`/api/uploads`); a foto sai sem EXIF e o clipe sem som, com até 15 s |
| POST | `/api/collection/{id}/clip` | tira o clipe do exemplar do vídeo da pipeline dele (o cadastro e as aberturas de antes do passo "Clipe de cada carta"); 409 quando a carta aparece pouco ou o vídeo não está mais aqui |
| PUT | `/api/collection/{id}/lists` | `{"changes": [{"list": 7, "inside": true}]}`: as chaves das listas do exemplar, juntas (vale a última de cada lista, na ordem). `true` põe o exemplar na lista (a carta entra nela, se faltar; no deck cheio, mais uma cópia; numa exclusiva, ele sai das outras); `false` tira só este exemplar (a lista continua pedindo a carta) |
| PUT | `/api/collection/{id}/cover` | `{"media": 12}` escolhe a capa do exemplar; `null` volta ao recorte do scan (ou à primeira mídia) |
| DELETE | `/api/media/{id}` | tira a foto ou o clipe (o arquivo sai) |
| GET | `/media/{arquivo}` | a foto, o clipe ou a miniatura, para quem vê a coleção do dono |
| PUT | `/api/collection/{id}/tradable` | `{"tradable": true}` libera para troca a cópia que completa uma lista; `false` reserva de novo |
| GET / POST | `/api/lists?game=lorcana` | as listas do dono da página, na ordem dele (têm a visibilidade da conta), cada uma com as cartas (`qty` e `have`), `exclusive`, o progresso, `missing_usd` e os avisos do deck; `limit` e `count` do plano. POST `{"game", "name", "kind": "colecao" \| "deck", "exclusive", "foil_only", "text"}` cria no fim da ordem (403 passou do limite do plano; o deck nasce exclusivo); devolve as linhas do `text` não reconhecidas em `unknown` |
| GET | `/api/my-lists?game=lorcana` | as suas listas, mesmo vendo o perfil de outra pessoa (o filtro "Lista" da coleção) |
| PATCH / DELETE | `/api/lists/{id}` | `{"name", "foil_only", "exclusive", "format", "featured"}` muda a lista (no deck, `format` é `normal` ou um formato do jogo, como `coconut`, e `featured` a carta do Coconut, uma do deck; `""` tira); DELETE exclui (as cartas ficam na coleção) |
| PUT | `/api/lists/order` | `{"ids": [3, 1, 2]}`: a nova ordem das listas de um jogo (entre as exclusivas, a de cima pega as cópias primeiro) |
| GET | `/api/lists/{id}/browse?q=&sets=&rarities=&inks=&text=&show=all\|in\|out&have=all\|have\|missing&sort=value\|name\|number&qty=4&limit=240` | a página da lista: as cartas do catálogo que o filtro (ou a lista colada em `text`) pega, cada uma com `member` (a carta da lista que ela é), `qty`, `have` e `own`; `count`, `add` e `remove` (o que "Adicionar todas" e "Remover todas" pegariam), `usd`, `unknown`, `ignored` e as fotos (`side=true` olha o sideboard; `both=true`, no deck de Magic, traz o deck e o side juntos, com `add` e `add_side`) em `cards`. Abre também na lista de outra pessoa (de quem você vê a coleção) |
| POST | `/api/lists/{id}/deck-run?output=image&background=padrao&currency=BRL` | cria a **Exportação** de um deck ou de uma coleção: `output` é `image` (a grade com o valor total), `video` (a pilha) ou `carousel` (as páginas em PNG, com as opções do último carrossel); `background` é `padrao`, `liso`, `carta`, `mesa` ou `foto` (com `foto`, o corpo é a imagem de fundo, até 15 MB); no vídeo, `style=realista`, `template` (o modelo: `m1`, em chroma key, ou o número da filmagem base; sem ele, o padrão) e `sleeve` (a cor da sleeve, `#RRGGBB`, com um modelo em chroma key; sem ela, a preta). Usa as cores da última pipeline; 400 se a lista está vazia ou a opção não existe, 404 se a lista é de outra conta. Passou do limite do dia, a pipeline fica aguardando (`held` e `message`). Devolve `id` |
| PUT | `/api/runs/{id}/background` | a imagem de fundo da exportação (o corpo é a imagem; fica sem EXIF): o fundo vira **Minha imagem** e a pipeline fica para gerar de novo. 404 se a pipeline é de outra conta |
| PATCH | `/api/runs/{id}` com `{"base": true}` | só o administrador: marca o cadastro em pilha em vídeo dele como um modelo do vídeo realista (`false` desmarca e apaga a base preparada); `base_name` dá o nome, `base_private` deixa só para ele (a filmagem de outra pessoa) e `base_crop` ([x0, y0, x1, y1] em fração) recorta a parte que aparece. 400 se não é um cadastro em vídeo com o rastro das cartas |
| POST | `/api/lists/{id}/copy` | copia para as suas listas uma lista que você vê (a de outra pessoa, sem o cabeçalho `X-Cardline-Owner`): o nome, o tipo, o acabamento e as cartas, no fim da ordem; 404 se você não vê a coleção, 403 passou do limite do plano. Devolve `id` |
| POST | `/api/lists/{id}/bulk` | `{"action": "add" \| "remove", "filter": {...}, "text", "show", "have", "qty", "side"}`: "Adicionar todas" ou "Remover todas" com o filtro da página (`side`: no sideboard do deck de Magic). Devolve `n` |
| PUT | `/api/lists/{id}/cards/{card}` | `{"qty": 2}` põe a carta com a quantidade (0 tira; no deck, outra impressão soma na que já está). Vale também no perfil de outra pessoa, nas suas listas |
| POST | `/api/lists/{id}/import` | `{"text": "4 Jafar - Wicked Sorcerer"}` soma as cartas da lista colada; devolve `added`, `unknown` e `ignored` (o sideboard) |
| GET | `/api/lists/{id}/offers` | quem tem as cartas que faltam, com as cópias livres: na sua lista, as contas que você vê; na lista de outra pessoa, você |
| GET / POST | `/api/storages?game=lorcana` | onde as cartas ficam guardadas (o terceiro tipo da aba Listas): os lugares do dono da página, cada um com `container` (`fichario`, `caixa`, `deckbox` ou `outro`), `color`, `photo`, `copies`, `pages`, `value` e `cover`. POST `{"game", "name", "container", "color", "run"}` cria (com `run`, já guarda os exemplares daquela pipeline do fichário, na página e no bolso de cada um). `/api/my-storages` traz os seus, mesmo vendo outra pessoa |
| GET / PATCH / DELETE | `/api/storages/{id}` | o lugar com os exemplares (`items`: a carta, a página, o bolso, o recorte e a capa da mídia) e a grade do fichário (`layout`: colunas, fileiras e o lado de cada página); PATCH `{"name", "container", "color"}` (`color: ""` volta a do tipo); DELETE exclui (os exemplares ficam na coleção, sem lugar) |
| PUT | `/api/storages/{id}/photo` | `{"upload": id}` (o envio em partes de `/api/uploads`) põe a foto do lugar, sem EXIF; `{"upload": null}` tira. A foto abre em `/guardados/<arquivo>` para quem vê a coleção do dono |
| POST | `/api/storages/{id}/copies` | `{"copies": [ids]}`, `{"run": id}` (os exemplares da pipeline do fichário, cada um na página e no bolso do vídeo; a pipeline fica ligada e reprocessar acerta as páginas) ou `{"from_list": id}` (os exemplares que completam a lista). Um exemplar fica num lugar só. Devolve `added` |
| PUT | `/api/collection/{id}/storage` | `{"storage": id}` guarda o exemplar ali (sai do lugar de antes); `{"storage": null}` tira |
| GET | `/api/cards?game=magic&q=…` | busca no catálogo por nome, subtítulo ou `SET/NÚMERO` |
| GET | `/api/cards/{id}/prices?foil=true` | o preço de mercado da carta em cada dia de coleta de preços, com o de hoje no fim (o gráfico do detalhe da carta) |
| GET / POST | `/api/push`, `/api/push/remove`, `/api/push/test` | a chave pública VAPID e quantos aparelhos recebem os avisos; POST com a `PushSubscription` do navegador ativa este aparelho; `remove` desativa; `test` manda um aviso de teste |
| GET / POST | `/api/notifications`, `/api/notifications/read` | os avisos de quem entrou (`unread` e `items`, do mais novo); POST marca todos como lidos |
| GET | `/api/people?q=ana` | a busca de @ da nova negociação: quem tem o endereço começando por `q` (duas letras ou mais, até seis) e é público ou compartilhado com você: `handle`, `name`, `picture`, `cards`, `sealed` (nunca o e-mail) |
| POST | `/api/trades` | `{"handle": "ana"}`: abre uma negociação sem cartas com essa pessoa, ou devolve a que já está aberta (`{"trade": 7, "created": true}`); 404 para quem não existe ou não está aberto para você |
| GET | `/api/trades`, `/api/trades/{id}` | as negociações de quem entrou (com quem, totais, de quem é a vez) e o detalhe, com os itens e a `version` |
| POST | `/api/trades/items` | `{"owner": 7, "card": "crd_…", "foil": false, "lang": null}`: uma cópia da carta na negociação aberta com o dono (interesse); com `owner` = você e `"partner": 7`, oferta. Com `"copy_id": 31`, aquele exemplar (sem, a primeira cópia livre). Com `"sealed": 12` no lugar de `card`, uma unidade do selado. Se o outro não vê a sua coleção, responde 428 (`{"share": true}`) até vir `"share": true`, que compartilha a sua conta com essa conta |
| PATCH / DELETE | `/api/trades/{id}/items/{item}` | `{"refused": true}`: o dono não negocia a carta; DELETE: quem pôs tira |
| POST | `/api/trades/{id}/agree`, `/api/trades/{id}/refuse` | `{"version": "…"}` aceita a versão que estava na tela (409 se mudou); com os dois aceites, as cartas mudam de coleção. `refuse` encerra sem troca |
| GET | `/api/runs` | pipelines com status, progresso e valores; `duplicates` lista as pipelines com as mesmas cartas e `repeated` conta as cartas repetidas |
| GET | `/api/runs/{id}` | detalhe: passos, cartas (com `t` e `t_end`, quando a carta aparece) e log |
| GET | `/api/runs/{id}/track` | o que o scan viu em cada quadro analisado (`frames`: [t, [[carta, pontos, [x1, y1, … x4, y4]]]], em fração do quadro; `names`): a conferência no player do original. Só o dono e o administrador |
| POST | `/api/runs?filename=…&kind=abertura&game=magic&paid=…&paid_currency=BRL&narration=true&logo=padrao.png` | cria a pipeline (`kind`: `abertura`, `cadastro` ou `lacrados`; `game`: `lorcana`, `magic` ou `pokemon`; `logo` vazio = sem logo; `colors=#0C1126,#F2C14E,#FFFFFF`: fundo, destaque e texto do overlay; `layout={"logo":{"x":0.5,"y":0.9,"s":1.5,"r":10,"o":0.4},"hud":{"pos":"baixo","s":1.1},"tag":{"s":1.2}}`: o lugar das peças (`logo` e `brand`: o centro em frações do quadro, o tamanho, o giro em graus no sentido do relógio e a opacidade; `hud`: o painel do total no alto ou embaixo e o tamanho; `tag`: o tamanho da etiqueta); `top_cards=true`: as 3 cartas mais valiosas na capa; `detect_foil=true`: sugere as cartas que parecem foil; `mute=true`: sem o som original; no cadastro, `collection=false`: as cartas ficam só na pipeline e nas listas, fora da coleção, e não fica guardado para a próxima); o corpo da requisição é o vídeo (no cadastro e nos selados, também uma foto JPEG, PNG ou WebP), ou `upload={id}` usa o que chegou em partes; `camera2={id}` (outro envio em partes) é a câmera frontal gravada junto, e `camera2_offset` quantos segundos ela começou depois (só abertura e selados). As opções usadas ficam guardadas na conta (`prefs` no `/api/auth/me`) para a próxima. A resposta traz `lists`, as listas em que o cadastro entrou (com a nova, para os próximos envios usarem `lists=`) |
| POST / PUT / DELETE | `/api/uploads`, `/api/uploads/{id}?offset=…` | envio em partes: `{"filename", "size"}` começa (devolve `id` e o tamanho da parte); cada `PUT` leva uma parte (uma parte repetida ou fora de ordem recebe 409 com o tamanho que já chegou); `DELETE` desiste |
| POST | `/api/logos` | o corpo é a imagem: guarda o logo (PNG, até 600 px) e devolve o nome para `logo=` na criação |
| POST | `/api/music?filename=x.mp3` | o corpo é o áudio (até 30 MB): guarda a música de fundo na conta (AAC, sem os dados do arquivo) e devolve `{"id", "name", "url"}` para `music=` na criação ou o `PATCH` |
| GET | `/api/runs/{id}/music/preview?volume=40&t=12.5` | 10 s do som do vídeo editado a partir de `t`, com a música no volume escolhido (AAC), para ouvir antes de refazer |
| GET / DELETE | `/api/music/{id}` | ouvir ou apagar uma música enviada (só a conta que enviou); as faixas livres ficam em `/musicas/<arquivo>` e a lista das duas vem no `/api/meta` (`music`) |
| POST | `/api/runs/{id}/rerun` | `{"from_step": "prices"}`, ou `null` para continuar de onde parou; `"scan:events"` ou `"scan:assemble"` recomeça a identificação num ponto guardado (os de `resume_points` no detalhe da pipeline), sem ler o vídeo de novo |
| PATCH | `/api/runs/{id}` | `{"paid": 34.9, "paid_currency": "BRL"}`, `{"currency": "BRL"}` (moeda do vídeo), `{"narration": true}` e `{"narration_mode": "texto"}` (o que o roteiro automático escreve: `voz`, `texto` ou `ambos`), `{"music": "upbeat-loop"}` (a música de fundo; `null` tira), `{"music_volume": 30}` (o volume dela, de 5 a 100; `null` volta aos 50), `{"logo": "padrao.png"}` (`null` tira), `{"colors": {"panel": "#0C1126", "accent": "#F2C14E", "text": "#FFFFFF"}}` (`null` volta às padrão), `{"layout": {"brand": {"x": 0.5, "y": 0.95}}}` (o lugar dos logos; `{"hud": {"off": true}}` e `{"tag": {"off": true}}` tiram o painel do total e as etiquetas do vídeo; `null` volta ao padrão), `{"timeline": {"intro": 5, "outro": 3, "segments": [{"de": 12.5, "ate": 20, "vel": 2}, {"de": 31, "ate": 34.2, "fora": true}]}}` (quanto duram a capa e o resumo, esticados na linha do tempo do Estúdio, com `0` para tirar um deles, e os trechos do vídeo enviado acelerados em 2× ou 4× e tirados, nos segundos do vídeo enviado; a leitura das cartas não muda; `null` volta ao padrão), `{"turn": 90}` (gira o vídeo enviado 90, 180 ou 270 graus no sentido do relógio, para o celular que gravou deitado; `0` tira), `{"top_cards": true}` (as cartas mais valiosas na capa) e/ou `{"mute": true}` (sem o som original) e `{"detect_foil": true}` (sugerir as cartas foil) e `{"scan_sets": {"auto": true, "sets": [], "more": ["mtg-ecl"], "skip": ["mtg-hob"]}}` (os sets do cadastro: automático, a lista escolhida, os a mais e os desligados) e `{"video_mode": "pilha"}` (como o cadastro em vídeo foi gravado: `pilha`, `mesa` ou `fichario`; `""` volta ao automático) e `{"collection": false}` (no cadastro: as cartas saem da coleção e ficam na pipeline e nas listas; `true` traz de volta; o registro fica para reprocessar) e, na exportação em carrossel, `{"carousel": {"theme": "light", "stats": false, "cover": "<id da carta>", "lang": "en", "qr": true, "scale": 2}}` (o tema, as pílulas e a curva, a carta da capa, o idioma dos textos fixos, o QR code e a escala; o que falta volta ao padrão, e o resto, sem a capa, fica para o próximo carrossel); só o que for enviado muda |
| POST | `/api/prices/refresh` | atualiza os preços de hoje dos sets da coleção; o set já atualizado hoje fica como está (o preço na abertura não muda) |
| GET / POST | `/api/sealed` | selados com valor de hoje e pago; `{"set_code": "1", "product_id": 482406, "qty": 2, "paid": 35, "paid_currency": "BRL"}` adiciona |
| PATCH / DELETE | `/api/sealed/{id}` | `{"qty": 3}` e/ou `{"paid": 30}` (`null` apaga o pago); DELETE remove |
| GET | `/api/sealed/boosters` | os boosters fechados, para escolher numa abertura (`sealed_id` e `sealed_qty` na criação) |
| GET | `/api/sealed/products?set=1` | os selados do set no TCGplayer, com o preço de mercado de hoje |
| GET | `/api/sealed/booster?set=1` | o booster avulso do set com o preço de mercado (o de agora ou o último carregado): o valor pago de uma abertura criada sem ele |
| GET | `/api/history?game=magic` | séries por dia das Estatísticas do jogo: `value` (valor da coleção) e `views` (visualizações por rede) |
| GET | `/api/jobs`, `/api/jobs/{id}` | as atualizações disparadas na página (preços, números das redes, sincronização), com o resultado e o log |
| GET | `/api/tasks` | tarefas de fundo das Estatísticas (`prices`, `social`): rodando, progresso e a mensagem do fim |
| POST | `/api/tasks/prices`, `/api/tasks/social?max_age=1800` | atualiza os preços / os números das redes em segundo plano (uma de cada vez) |
| PATCH | `/api/runs/{id}/cards/{uid}` | `{"foil": true}`: edita a carta (por enquanto, só o acabamento); fica pendente até reprocessar |
| DELETE | `/api/runs/{id}/cards/{uid}` | tira uma carta da identificação (fica pendente até reprocessar) |
| POST | `/api/runs/{id}/sanitize` | tira as cartas repetidas, deixando a primeira aparição de cada uma (pendente até reprocessar) |
| POST | `/api/runs/{id}/cards/{uid}/restore` | devolve uma carta removida |
| DELETE | `/api/runs/{id}` | exclui a pipeline e as cartas dela |
| PUT | `/api/runs/{id}/narration` | `{"lines": [{"t": 6.2, "texto": "Hakuna matata... sei."}, {"t": 9, "texto": "Lendária!", "voz": false, "tela": {"estilo": "manga", "cor": "#FFD60A", "pos": "meio"}}]}`: salva o roteiro editado (vale na próxima narração). `voz` vem ligada se faltar; `tela` põe a fala escrita no vídeo (`estilo`: `destaque`, `manga`, `placa` ou `arco`; `pos`: `alto`, `topo`, `meio` ou `baixo`), com até 60 letras |
| POST | `/api/runs/{id}/narration/recording` | o corpo é o áudio gravado na página (webm, ogg, m4a; até 1 minuto): guarda em `narracao/gravacoes/` (mono, sem o silêncio das pontas) e devolve `{"gravacao": "….wav", "dur": 1.6}` para a fala (`"gravacao"` no `PUT` do roteiro) |
| GET | `/api/runs/{id}/narration/recording/{nome}` | ouvir uma gravação (só o dono) |
| GET | `/api/runs/{id}/studio?t=9&colors=…&layout={…}&currency=BRL` | o quadro do Estúdio: o quadro do vídeo enviado no instante `t` (sem `t`, o da carta mais valiosa), o painel do total e a etiqueta desenhados pelo código do vídeo, com as cores, o lugar e a moeda pedidos (sem vir, os da pipeline), cada um com o centro e a caixa em frações do quadro, os momentos (cada carta ou booster) e o plano dos tempos (`plan`: a capa, cada carta, o último quadro, o resumo, o fim e os aplausos, com os tempos mexidos na linha do tempo); com o giro da pipeline (`turn`) o quadro e as peças vêm girados, e `turn_hint` é o giro que deixa as cartas de pé (pelo contorno delas; 0 quando já estão); `frame=false` não manda o quadro; só o dono |
| GET / POST | `/api/templates` | os modelos de estilo do vídeo da conta e o limite do plano; POST `{"name": "Lorcana escuro", "style": {…}}` guarda (o estilo no formato das preferências; o mesmo nome substitui; os cortes não entram) |
| PATCH / DELETE | `/api/templates/{id}` | `{"name": "…"}` renomeia; DELETE apaga |
| GET | `/api/runs/{id}/studio/camera` | a cópia leve da câmera frontal (`previa-camera2.mp4`), para a prévia do Estúdio; só o dono. No `PATCH /api/runs/{id}`, `camera2={"mode":"canto"|"dividir","x","y","s","hidden","offset"}` muda a camada (o arquivo não muda; `null` volta ao canto padrão) |
| GET | `/api/runs/{id}/studio/video` | a cópia leve do vídeo enviado (540p), para a prévia do Estúdio tocar a linha do tempo; a primeira vez converte e guarda `previa.mp4` na pasta da pipeline; só o dono |
| GET | `/api/runs/{id}/studio/text?t=9&texto=Lendária!&estilo=manga&cor=%23FFD60A&pos=meio&tamanho=70` | um texto do roteiro como peça do Estúdio: o desenho (PNG em data URL, sem o giro, que a página aplica) e onde ele fica no instante `t` do vídeo editado (`x`, `y`, `w`, `h`, em frações do quadro); `pos=livre&x=0.5&y=0.8` põe o centro onde a pessoa arrastou; só o dono |
| POST | `/api/runs/{id}/narration/new` | descarta o roteiro: a próxima narração escreve outro |
| GET | `/api/youtube` | cliente configurado, canal conectado e a espera do código de conexão |
| POST | `/api/youtube/client` | `{"client_id": "…", "client_secret": "…"}`: salva o cliente OAuth |
| POST | `/api/youtube/connect` | pede o código para google.com/device; `/api/youtube/disconnect` revoga e esquece o canal |
| GET | `/api/youtube/recent` | últimos vídeos do canal (para vincular o que foi postado pelo app) |
| GET / POST | `/api/instagram`, `/api/instagram/token` | situação do Instagram; `{"token": "IG…"}` conecta (`/api/instagram/disconnect` esquece) |
| POST | `/api/social/stats?max_age=1800` | atualiza os números dos posts no YouTube e no Instagram |
| POST | `/api/runs/{id}/posts/{rede}` | `{"title", "caption", "privacy", "variant", "tags"}`: posta pela API (`youtube` ou `instagram`, em segundo plano); com `"publish_at": "2026-10-08T21:30:00Z"`, programa |
| DELETE | `/api/runs/{id}/scheduled/{rede}` | cancela a publicação que o cardline faria na hora marcada (ou descarta a que falhou) |
| GET | `/api/runs/{id}/share?variant=narrado` | o vídeo para o compartilhamento do celular: o próprio até 45 MB; acima, uma cópia guardada que cabe (o Chrome do Android recusa arquivo acima de 50 MB) |
| PUT | `/api/runs/{id}/posts` | `{"url": "…"}`: vincula um post já feito (YouTube, Instagram ou TikTok, reconhecido pelo link) |
| PATCH / DELETE | `/api/runs/{id}/packs/{uid}` | registro de selados: `{"set": "9"}` corrige o set e `{"value": 40, "currency": "BRL"}` fixa o valor do booster (`null` volta ao mercado); DELETE tira (`/restore` devolve) |
| POST | `/api/runs/{id}/packs` | `{"set": "9", "t": 48.5}`: inclui um booster que a identificação não pegou |
| PATCH / DELETE | `/api/runs/{id}/posts/{rede}` | `{"views": 1500, "likes": 120, …}` informa os números à mão; DELETE desvincula |
| GET | `/api/sets?game=pokemon` | sets do jogo com ícone, cartas no catálogo e na coleção (sem as fichas, que vêm à parte em `tokens`), e se já são reconhecidos em vídeo (Magic e Pokémon: os de booster e os já baixados) |
| POST | `/api/sets/{code}/download` | baixa um set de Magic ou Pokémon (cartas, preços, imagens e reconhecimento), em segundo plano |
| POST | `/api/sets/sync` | inicia o `cardline sync` em segundo plano (um por vez); `GET` na mesma rota mostra o andamento e o log |
| POST | `/api/sets/{code}/icon` | troca o ícone do set; o corpo da requisição é a imagem |
| DELETE | `/api/sets/{code}/icon` | volta ao ícone automático (a foto do booster) |

## Pipeline

### Passos

| Passo | Faz | Artefato em `runs/<id>/` |
|---|---|---|
| Identificar cartas | casa os frames com as imagens oficiais e acha quando cada carta aparece | `scan.json`, `crops/` |
| Conferir com IA local | (opcional) um modelo de visão do Ollama lê nome e número de cada recorte | `scan.json` |
| Atualizar preços | busca os preços de hoje do set (no mesmo dia, usa os que já tem) e fixa o preço da abertura de cada carta (foil ou não); ao reprocessar, o preço da abertura é mantido, e uma carta nova recebe o preço do dia da abertura | `scan.json` |
| Registrar na coleção | substitui as cartas que esta pipeline tinha registrado | banco |
| Clipe de cada carta | os segundos em que cada carta aparece firme, recortados nela e endireitados quadro a quadro (MP4 mudo, até 3 s), na mídia do exemplar; a carta que aparece pouco fica sem | `data/media/` |
| Gerar vídeo com overlay | vídeo 1080×1920: capa (o primeiro frame parado, com o booster e o valor pago, e, se pedido, as 3 cartas mais valiosas do set), etiquetas com um "ka-ching" de caixa registradora a cada carta, aplausos quando a soma alcança o valor pago, painel do booster (ícone do set e total animado) e resumo (com valor pago e resultado) | `overlay.mp4`, `overlay.jpg` (a capa), `overlay.json` (tempos) |
| Roteiro: voz e textos | (opcional) escreve o roteiro, grava cada fala com a voz, mistura com o som do vídeo e põe os textos na tela | `narrado.mp4`, `narracao/` |

Uma abertura passa pelos passos; um **cadastro** para em "Registrar na coleção" (não tem vídeo, e o clipe de uma carta
sai sob demanda, em **Tirar o clipe da carta do vídeo**, no exemplar). Um
**registro de selados** troca os três primeiros por "Identificar boosters" (cada booster colocado na pilha,
contra as fotos dos boosters de cada set), "Preço dos boosters" (o preço de mercado do booster avulso do set no
TCGplayer, fixado no registro) e "Registrar nos selados" (um item por set, com a quantidade; os já abertos numa
abertura continuam abertos ao reprocessar); vídeo e narração seguem iguais. Um **deck** (sem vídeo enviado) tem três
passos: "Ler o deck" (as cartas da lista viram o `scan.json`, uma entrada por cópia), "Preço das cartas" e "Gerar a
imagem e o vídeo" (`deck.jpg`, `overlay.mp4` e a capa `overlay.jpg`, em `deckart.py`) ou "Gerar o carrossel"
(`carrossel/01.png`…, `carrossel.zip` e a capa em `deck.jpg`, em `carousel.py`).

Cada passo grava seu estado. Se algo falhar ou o servidor cair, a pipeline pode **continuar de onde parou**,
e qualquer pipeline pode **rodar de novo a partir de um passo** (na página ou com `cardline run ID --from passo`).

### Correções

Na página, a lixeira de cada carta resolve cartas erradas ou duplicadas. Pelo terminal dá para fazer
também, e mais (trocar a carta, marcar foil, inserir uma que faltou):

```bash
uv run cardline edit 4 3 --card 1/24          # na pipeline 4, a carta #3 é a 1/24 (também aceita nome)
uv run cardline edit 4 12 --foil              # a #12 é foil (--no-foil desfaz)
uv run cardline edit 4 5 --remove             # a #5 não é uma carta aberta
uv run cardline edit 4 --card 1/55 --at 9.2   # faltou uma carta aos 9,2 s
```

A correção muda só o resultado da identificação. Preço, coleção e vídeo ficam marcados como
desatualizados até você clicar **Reprocessar com as edições** na página (ou rodar `cardline run 4`). Aí só esses passos
rodam de novo, e as cartas registradas na coleção mudam junto.

Cartas obtidas fora de vídeo: `uv run cardline add 1/169 --foil --qty 2`.

## Configuração

`cardline.toml` (todas as chaves são opcionais e estão documentadas no arquivo): moeda padrão do vídeo
(`USD` ou `BRL`), cartas por booster, fps da análise, resolução de saída, duração do resumo, e o modelo do
Ollama para conferência. Com `verify_model` preenchido, a opção já vem marcada no upload. Para a narração,
`narration_voice` (a voz do XTTS-v2) e `narration_writer` (o modelo do Ollama que escreve as piadas).
`intro_seconds` é a duração da capa no começo do vídeo (3 s; 0 tira a capa). `logo_corner` e `logo_opacity` são o canto do logo
(`top-right`, padrão; `top-left`, `bottom-right` ou `bottom-left`) e a opacidade (0,6). `card_sound_volume` e
`celebration_volume` são os volumes do "ka-ching" de cada carta e dos aplausos (0,25 e 0,3), relativos à voz do
narrador: 1 é tão alto quanto ela, 0,25 fica ~12 dB abaixo e 0 tira o efeito. `youtube_tags` são as tags dos
vídeos postados no YouTube (o nome do set entra junto). `admin_email` e `allowed_emails` são das
[contas](#contas-entrar-com-o-google-e-compartilhar); `data/config.toml` (fora do git) vale por cima do
`cardline.toml`, para o que é só desta instalação.

## Como funciona

- **Identificação** (`index.py`, `matcher.py`): as imagens oficiais de cada set viram um índice de features
  SIFT. A arte tem um orçamento próprio de features, porque as mais fortes de uma carta ficam no texto,
  que usa a mesma fonte em todas as cartas. Cada frame (10 fps) é casado contra o índice com FLANN, teste
  de razão e votação por carta, e o resultado é verificado por homografia (RANSAC). A homografia diz *qual*
  carta é e *onde* ela está, e é dela que saem o recorte retificado e a posição da etiqueta no overlay.
- **Segmentação** (`scan.py`): a carta com mais pontos casados é a do topo da pilha. Cada sequência estável
  de uma nova carta no topo é uma carta revelada.
- **Foil** (`foil.py`): o brilho foil não é confiável no vídeo, então ele é inferido pela estrutura do booster.
  Um booster tem 6 comuns, 3 incomuns, 2 raras+ e 1 foil. A classe de raridade que sobra contém a foil, e
  ela fica na ponta do booster. Enchanted, Epic e Iconic são sempre foil.
- **Pipeline** (`pipeline.py`): passos com estado no banco (`runs`, `run_steps`) e artefatos na pasta do run.
  O servidor (`server.py`, FastAPI) roda uma pipeline por vez, cada uma num processo próprio
  (`cardline run ID`), e a página acompanha o progresso por polling.
- **Overlay** (`overlay.py`): o ffmpeg decodifica (com a conversão HDR→SDR para os vídeos HLG do Pixel: o pico de 1000 nits, sem comprimir, `video.tone_chain`), o
  Pillow desenha e o x264 codifica mantendo o áudio original. A capa congela o primeiro frame, escurecido e
  desfocado. O booster entra com um pop e um reflexo passando pelo pacote, e o painel com o set e o valor pago
  sobe logo depois. Com **As 3 cartas mais valiosas na capa**, as cartas do set que valem mais e podem sair no
  booster (cada uma uma vez, pelo acabamento que vale mais; sem promos e, no Magic, sem o que o Scryfall diz que
  não sai em booster) entram uma depois da outra entre o booster e o painel (em paisagem, ao lado do booster), a
  mais valiosa no meio e um pouco maior, cada uma com o preço embaixo, e a capa ganha 1 s. Elas são desenhadas em
  2,5D (`cards3d.py`): um cartão com espessura, o meio mais claro e um relevo nas bordas (estufado), que balança
  devagar em perspectiva e flutua, com um reflexo que passa pela carta conforme ela vira (arco-íris na foil). Na
  saída, as cartas somem, o booster voa até o lugar do ícone no painel do topo, o frame volta ao normal e o
  vídeo começa sem corte. O som original entra atrasado pelo tempo da capa, e a capa vira a imagem do vídeo
  na página, sem spoiler. Os efeitos (`audio.py`) são de fundo: o "ka-ching" bate quando a etiqueta de cada
  carta aparece, e os aplausos entram no instante em que a soma das cartas alcança o valor pago (no meio da
  contagem animada do total; booster que não se paga não tem aplausos). Os arquivos estão no nível da fala do
  narrador (-20 LUFS, medido com EBU R128) e o volume é relativo a ela; na narração, o som original abaixa 14 dB
  durante a fala e os efeitos, 4 dB. Sons: um trecho de
  [Cash register.ogg](https://commons.wikimedia.org/wiki/File:Cash_register.ogg) (domínio público) e um de
  [277021 sandermotions applause-2.wav](https://commons.wikimedia.org/wiki/File:277021_sandermotions_applause-2.wav) (CC0).
- **Ícones dos sets** (`catalog.py`): o [tcgcsv](https://tcgcsv.com) espelha o catálogo do TCGplayer, e o
  grupo de cada set de Lorcana lá tem a mesma sigla do código do set no Lorcast. Do grupo sai o produto
  "Booster Pack" avulso (não o sleeved nem a caixa). Na foto em 1000×1000 só sai o branco ligado à borda (o
  branco da arte fica), e o resultado é recortado no booster.
- **Narração** (`narration.py`): o roteiro tem estrutura fixa, que garante o tempo e que o resultado só
  apareça no fim. A aposta (valor pago) abre, as raras ganham reação, a falsa esperança vem no meio e o
  desfecho ("Eu avisei.") só depois do resumo. As piadas das cartas vêm de um banco de falas aprovadas ou do
  modelo do Ollama, com exemplos; piada com número, spoiler ou o inglês da carta é descartada. A voz é o XTTS-v2
  na CPU (~1,7 s por segundo de fala). Como ele às vezes troca palavras, o Whisper transcreve cada tomada, e só
  vale a que diz o texto certo, comparando pela pronúncia ("atiçar" = "atissar"). Até 3 tomadas; piada que a voz
  não acerta sai. O som original abaixa enquanto o narrador fala, e o áudio sai em -16 LUFS.
- **Textos na tela** (`captions.py`): quatro estilos prontos, cada um com uma cor só (o contorno e a letra sobre a
  placa saem dela): **Destaque** (letra grossa inclinada, contorno escuro), **Mangá** (explosão com raios, fonte
  Bangers), **Placa** (faixa inclinada com sombra dura) e **Arco** (letra estreita Anton, curvada). Cada estilo tem a
  sua entrada (pula, chega tremendo, desliza, sobe) e todos saem sumindo; o tempo na tela vem do tamanho do texto
  (1,8 a 4,5 s). No modo texto o roteiro automático escreve a aposta, o nome das raridades altas (a mais alta em
  mangá, na cor dela), uma falsa esperança e o desfecho acima do resumo, sem dois textos ao mesmo tempo. Pôr os
  textos recodifica a imagem (~25 s num vídeo de 40 s em 1080×1920).
- **Conferência com IA local** (`verify.py`): no vídeo de exemplo o `qwen3.5:4b` acertou 12/12 nomes e
  números (~1 s por carta). Ele só **sinaliza** divergências, nunca troca a carta, porque pode alucinar.

## Dados

- `data/cardline.db`: catálogo, preços, pipelines e **a sua coleção**. Fica fora do git (o repositório é
  público e o banco muda a cada atualização de preço), então faça backup desse arquivo.
- `runs/u<conta>/<id>/`: cada pipeline na pasta da conta dona dela: vídeo enviado, recortes, `scan.json`,
  `overlay.mp4` (+ capa `overlay.jpg` e tempos `overlay.json`),
  `narrado.mp4` (+ o roteiro e as falas gravadas em `narracao/`) e `pipeline.log` de cada pipeline.
- `data/youtube/` e `data/instagram/`: o cliente OAuth e, em `u<id>/`, os tokens das redes de cada conta (só o seu
  usuário lê; fora do git). `data/google/web.json`: o cliente web do botão de login.
- `data/logos/u<id>/`: o logo padrão do vídeo de cada conta (`padrao.png`) e os enviados na criação das
  pipelines (fora do git).
- `data/config.toml`: os e-mails das contas e o `public_url`; `data/segredo.key`: a chave dos links assinados; `data/push/vapid.pem`: a chave do Web Push (avisos no celular);
  `data/servidor.log`: o log do serviço (fora do git).
- `data/cache/`: imagens (a impressão em português ao lado, com `@pt` no nome), índices e ícones dos sets (`sets/`),
  regeneráveis com `cardline sync`. Só um ícone
  que você enviou não volta: sem o arquivo, o set volta para a foto do booster.

## Testes e desenvolvimento

```bash
uv run pytest
```

Para mexer no código: as convenções e o jeito de trabalhar estão no [CLAUDE.md](CLAUDE.md) (e nos de
`cardline/web/` e `tests/`). As referências ficam em `docs/`:

- [arquitetura](docs/arquitetura.md): o caminho de uma abertura, o banco, o servidor e o overlay;
- [conferência](docs/qa.md): o servidor de teste (`scripts/qa_server.py`), o Playwright, um vídeo de teste e a
  comparação pixel a pixel;
- [operação](docs/operacao.md): publicar, fazer backup, migrar e os problemas comuns;
- [decisões](docs/decisoes.md): as regras de produto e as jurídicas, com o porquê.
