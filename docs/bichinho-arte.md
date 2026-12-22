# A arte do bichinho (a bíblia de arte)

O padrão visual da aba Bichinho: o que todo desenho novo segue e o que a conferência cobra. É o documento que o agente
`bichinho-arte` (`.claude/agents/bichinho-arte.md`) lê antes de desenhar e atualiza depois. A história de cada tela,
com o pedido do dono e o porquê, continua em `docs/design.md` ("O bichinho"). Aqui fica a regra.

Quando a regra muda, mude aqui no mesmo commit, com a data e o motivo. Proposta que o dono ainda não aprovou fica
marcada como **proposta**.

## Paisagem modular do Bosque, 18/12/2026

A Clareira do Ent abre a nova família de cenários naturalistas. O carvalho de raízes abertas domina o alto à esquerda, a cascata corre pela direita até o poço e a clareira mantém contraste baixo para a luta. Agulhas azul-petróleo, copas âmbar, relva de musgo e pedras ocre recebem luz quebrada de cima à esquerda. A referência artística da fábrica está em art/bosque/clareira.png, fora deste repositório. A interface fica fora das referências de geração.

Desenhe o terreno completo sob cada objeto. Separe base, volumes de folhagem e cachos. As flores têm grupos próprios, a água tem quadros e as pedras têm contato e sombra. Planeje a parte escondida e confira o que aparece no afastamento máximo. As peças da fábrica continuam individuais dentro do atlas. Consulte [o contrato e a conferência](cenas-modulares.md).

## 1. Direção de arte

- **O estilo:** pixel art de 16 bits, com luz e volume. Os corpos são lidos de longe, e os detalhes ficam para perto.
  A primeira versão era de 8 bits e foi trocada (11/11/2026, o dono: "tudo visualmente tá muito igual… pode puxar o
  visual pra 16bit").
- **A câmera:** vista de cima e um pouco de frente (três quartos). O fundo de cada lugar (`PET_BACKDROPS`) é uma faixa
  no alto que dá profundidade. Nada tem ponto de fuga: a perspectiva é ortográfica.
- **Os bichos em três quartos, virados para o lado em que andam** (decidido pela direção de arte em 19/11/2026, a
  pedido do dono, que mandou como referência uma página de lendários de um jogo famoso de criaturas: "talvez essa ideia
  de ser sempre de frente costa é algo que precise ser trabalhado junto com um isométrico ou não"). De frente e
  espelhado, todo corpo é simétrico e tende ao monte, e o bichinho que anda para os lados desliza como um adesivo; em
  três quartos, o focinho, o pescoço, a cauda e as asas saem para os lados, cada corpo ganha uma anatomia que se lê de
  longe, e ele anda de verdade. Isométrico não: é a câmera do cenário, e os bichos dos jogos isométricos também são
  desenhados em três quartos. Da referência saem só os princípios (a vista de lado, a anatomia própria de cada um, o
  raro maior e mais elaborado), nunca as formas. **Aplicado em 19/11/2026** (o dono: "pode aplicar"), em
  `petart.py`, com as regras da vista:
  - o tronco fica no meio do quadro, e cada par de membros é simétrico em volta dele (o de lá à esquerda, o de cá à
    direita): as luvas, as botas e os braços acham os dois lados pelo espelho do quadro; a cabeça e o focinho vão para a
    frente (`_legs34`);
  - o membro de lá sai mais escuro (a rampa `Q`): é o que dá a profundidade;
  - o rosto tem o centro à frente do centro da cabeça (`cx`), e o olho de lá sai um pixel mais estreito (`turn`); a
    boca vai para o lado do focinho (`mouth_dx`), e os óculos seguem o rosto, não a cabeça;
  - as orelhas espelham em volta do centro da cabeça (`_Axis`); a cauda, a cauda do lendário, a de peixe e a estola saem
    para trás (`tail_dir`, `_Flip`); o pingente e a medalha se penduram no meio do peito (`_chest_col`), que em três
    quartos não fica embaixo da cabeça.
  As réguas em três quartos (`bichinho_folha.py --modo regua`): a forma de 97% a 99% em cada fase, de relance de 98% a
  100%, e nenhum quadro na beira. O que fica para depois: as poses próprias de cada corpo de lado (o item 4).
- **O lendário é maior e tem a sua identidade** (o pedido: "pode criar novos bichinhos pra raridades diferentes mas
  sempre respeitando a identidade visual mais elaborada para bichos mais raros"; **aplicado em 19/11/2026**, o dono:
  "faz o lendário"). Nos jogos de criaturas, o lendário ocupa mais espaço que os outros, e 24×24 era pouco para um
  desenho elaborado. As regras:
  - **O quadro é de 32×32, no pixel nativo, nunca ampliado.** É o mesmo `petart.py`, carregado de novo com o quadro
    maior (`_grand`, `_SIZE`): o meio, o chão (`FLOOR`), o `ROOM` (10) e o `ZOOM` (1,2: o corpo é 20% maior que o dos
    outros na mesma fase) saem do tamanho, e as fases continuam as mesmas (o filhote lendário ainda tem cara de filhote).
    `sprite` e `frame` mandam o lendário para lá sozinhos. A página põe o quadro maior em pé no mesmo chão e no mesmo
    meio (`petBlit`, `petTopRow`, `petShadowR`, o retrato e a miniatura recortada): quem chama continua passando o alto
    do quadro de 24.
  - **A carta é a marca do cardline** (`_card`, `_legend_card`): a borda de ouro claro com os cantos redondos, a janela
    da arte na cor da joia (com o brilho no canto) e a caixa do texto em ouro, em pé e inteira, flutuando atrás da cabeça
    (nunca na frente do rosto), com um pixel de vão entre o contorno dela e o do corpo, e subindo e descendo um pixel com
    o quadro. O tamanho vai com a fase (8×5, 7×5, 6×4). Testado e descartado: o leque de cartas inclinadas (vira crista,
    pena ou moeda), a mão de três cartas atrás da cabeça (parece uma luva), a carta de baralho com o naipe branco (parece
    uma bateria) e qualquer carta deitada, girada ou cortada (vira escudo).
  - **Cada corpo tem a forma dele** (`_legend_form`), a peça grande que muda o contorno, no corpo dele:
    | Corpo | A forma do lendário |
    |---|---|
    | bolota | o anel de planeta: a metade de trás atrás do corpo, a da frente por cima |
    | bípede | o manto, dos ombros ao chão, abrindo atrás, com a barra de ouro |
    | quadrúpede | a crina, da nuca ao meio das costas, alta perto da cabeça |
    | ave | as asas abertas para cima e para trás, pena a pena (sobem quando ela bate) |
    | serpente | o leque do pescoço atrás da cabeça, com as varetas em ouro |
    | fantasma | o espírito do baralho: mais duas cartas pequenas girando embaixo, na frente e atrás |
    | inseto | as asas são duas cartas em pé nas costas (a de lá mais escura); ele não leva a carta solta |
    | golem | as torres de cristal nos ombros |
    | anfíbio | a crista ondulada das costas, da nuca à cauda |
    A coroa (5 tipos) e a cauda (3) continuam sorteadas pela semente (`legend`), com a joia (7 pedras) e o elemento:
    dois lendários quase nunca saem iguais. Saíram as costas sorteadas (a forma ficou no lugar delas), as marcas na
    pele (viravam confete perto do resto), a auréola da página (a carta já é o que flutua) e o topázio (no ouro da
    raridade, a carta e as peças viravam uma mancha dourada; no lugar dele, o peridoto).
  - **A régua do lendário** (`bichinho_folha.py --modo regua`, `folha.lendarios`): a forma própria de cada corpo se lê
    entre os lendários (a massa sem a carta solta, contra os moldes dos lendários) em 94% a 97% por fase; ele tem de 1,5
    a 1,6 vezes a massa do épico da mesma fase; todos trazem a carta, e nenhum quadro encosta na beira. Contra os moldes
    do comum ele cai menos (a forma muda o contorno de propósito), então a conferência de que cada um ainda é do tipo
    dele (o quadrúpede de quatro, a ave de bico e asa) é de olho, na folha das fases.
- **A luz:** vem de cima e da esquerda, sempre (`petart.LIGHT_DIR`, `petVol`, `petRockCv`). A sombra fica embaixo e à
  direita. Peça com a luz do outro lado é defeito.
- **A cor puxa o tom (hue shifting):** na sombra, a cor gira para o azul ou o roxo, e na luz para o amarelo ou o quente
  (`petart._toward`, `PET_RAMPS`). Rampa que só escurece e clareia (do preto ao branco) é defeito.
- **O contorno:** escuro embaixo e da cor do corpo em cima (o contorno seletivo, `SELOUT` e `LIT_LINE`). Onde o pé
  toca o chão, ele vem com a sombra de contato (o disco escuro e transparente).
- **O pixel é inteiro:** a cena amplia 2 vezes (3 a partir de 640 px) com `image-rendering: pixelated`. Nunca use meio
  pixel, rotação livre nem escala quebrada num desenho de pixel, porque daí saem pixels de tamanhos diferentes na mesma
  tela (os *mixels*).
- **A cena é mídia:** as cores dela não usam os tokens da página, e ela é igual nos dois temas. De noite (das 19h às 6h)
  ela escurece sozinha, o que brilha ganha o halo (`petGlow`) e cada bichinho leva a luz dele (seção 4, "O herói se
  lê em todo lugar").
- **O original:** os bichos, os lugares e os nomes são do cardline. Nada imita personagem, monstro ou marca de outro
  jogo, nem com outro nome. O pestinha (GPL-3.0) só foi lido na documentação, e nenhum desenho ou código veio dele.
- **Nada do bichinho vai para a pipeline** (o vídeo, o overlay): ele vive no Início.
- **A identidade vem antes do desenho, em tudo** (19/11/2026). O dono, ao aprovar a Gosmatriz: "não tire a identidade
  do boss, antes ele era o rei gosma, agora ele é um gosma sem referência a rei. Antes de pensar na arte do boss pense
  na identidade dele, se for preciso monte uma lore e deixe anotada em .md pro chefe que estiver trabalhando. A
  identidade visual precisa nascer de um ponto inicial e então ser trabalhada"; e logo depois: "Isso vale pra mais
  coisa, bichinho, áreas do mapa, chefes, eu tendo a generalizar pra tudo". Vale para o bichinho (os corpos, os
  elementos, as formas raras, as fases), os lugares e as áreas do mapa, os chefões, os monstrinhos e as espécies, os
  personagens (quem atende na feira, os moradores do rancho) e as coisas do mundo que têm nome. A ordem:
  1. **O ponto inicial:** o que a coisa já é, antes de qualquer ideia nova: o nome, o lugar, o que ela faz na regra, o
     desenho de hoje e o que o dono e quem joga já conhecem dela. O nome costuma dizer a identidade (o Rei Gosma é um
     rei; o Ent Ancião, um velho; a Praça, onde os bichinhos se encontram), e o redesenho a mantém.
  2. **A identidade e a lore**, num arquivo dela em `docs/bichinho-lore/`, na pasta do tipo (o modelo e o índice estão
     no `README.md` de lá; o exemplo completo é `chefoes/gosmatriz.md`): quem ela é, a história curta, a regra contada
     pela lore, de onde sai cada parte do desenho e as âncoras, o que não pode mudar sem o dono. A lore se escreve
     quando a coisa for trabalhada, não toda de uma vez.
  3. **Só então a arte:** cada peça do desenho responde a algo da identidade. Quando o jeito de hoje está errado (a
     coroa copiada, um desenho que não se lê), troca-se o jeito e fica a identidade: no Rei Gosma, outra marca de rei,
     nunca outro bicho.
  Trocar a identidade (o nome, o papel, o bicho, o clima de um lugar) é decisão do dono, com a proposta antes do
  desenho. A regra nasceu da Gosmatriz (seção 2), que trocou a identidade em vez de só trocar a coroa.

### O Rabo-de-Cuia

O Rabo-de-Cuia tem quadros de 48×48 nativos em `cardline/petcuia_art/`. A cabeça redonda e a cauda nadadora
do filhote dão lugar às patas curtas e à cuia rasa do jovem. O adulto ganha o corpo erguido e a cuia cheia.
O segundo elemento aparece em faixas largas e muda a borda da cuia, com a abertura e a água visíveis. O rosto e
o olho dourado ligam as fases à natureza de Maré. A ficha amplia o quadro inteiro e os visores baixos usam meia
escala. A origem e as cinco variações aprovadas estão na lore de `bichinhos/rabo-de-cuia.md`.

### A Bolota de Raio

A Bolota de Raio usa quadros nativos de 48×48 em `cardline/pettaku_art/`. A crista em V desigual, o corpo
arredondado e os punhos apoiados vêm do Taku. Os braços se formam à medida que cresce, e as mechas surgem no
veterano. O segundo elemento colore os rajados nas laterais. Chapéus cosméticos se apoiam acima dos olhos,
na altura em que começam os penachos. A lore e as fases estão em `bichinhos/taku.md`.

### O Golem de Brasa

O Golem de Brasa tem quadros nativos de 48×48 em `cardline/petleiteiro_art/`. O desenho parte do Leiteiro.
O filhote é um seixo com uma fenda em brasa. Os cristais crescem nos ombros, em duas alturas, e se separam do
rosto à medida que o golem cresce. As faixas laterais mostram o segundo elemento. A carta do veterano lendário
ocupa o vão entre as torres. A lore está em `bichinhos/leiteiro.md`.

### As medidas

| O quê | Tela | Onde fica o pé | Mora em |
|---|---|---|---|
| Bichinho | 24×24 | linha 22 (a 23 é do contorno) | `petart.py` (`SIZE`, `FLOOR`) |
| Bolota de Raio, Rabo-de-Cuia e Golem de Brasa | 48×48 nativos numa caixa de 24×24 na cena | alinhado ao mesmo chão | `pettaku_art/`, `petcuia_art/`, `petleiteiro_art/` e `petFrameScale` |
| Fases do bichinho | filhote 0,62 · jovem 0,76 · adulto 0,9 · veterano 1,0 | | `petart.STAGE_SCALE` |
| Monstrinho | 28×28 | (14, 26) | `PET_MON`, `petMonster` |
| Monstrinho gigante | o mesmo, ×1,3 | | `petMonster(…, 'gigante')` |
| Chefão | 56×40 vezes `z` | embaixo, no meio | `PET_BOSS_ART`, `petBossCv`. Na luta, 1,3 vez maior (`PET_BOSS_GROW`, 10/12/2026): no caminho da defesa `z` 1,3 (`PET_TRACK_Z`; a barra de vida a 43 px do pé, 2 acima da cabeça da Ave-trovão, que tem 41), na luta solta 1,43 em pé e 1,365 na cena baixa do celular (1,5 na do computador, com o campo começando em 48: com 1,625 a Ave e a Rainha passavam do alto). As quedas (`pet*Fall`) recebem o `z` de quem cai. O retrato, o pino e o cartão não mudam |
| A Rainha das Doze | 68×33 vezes `z` (o desenho tem 52×33) | embaixo, 5 unidades atrás do meio | `petQueen`, `petQueenCv` (na luta solta, o `z` dos filhos, 1,1 × 1,3 desde 10/12/2026: uns 78 a 90 px de caixa, contra 68 do Devorador) |
| Coisa do cenário | 64×64 | (32, 60) | `PET_PROPS`, `petPropCanvas` |
| Barraca da feira | 64×60 por camada; de 31×42 no nível 1 a 43×44 no 10, com o que fica do lado | (32, 56) | `petStall`, `petStallLayer` |
| Item do rancho | comum de 12 a 16 px de largura, incomum até 18, raro até 22, épico até 24 e lendário até 27 (±15 e até 31 de altura) | (16, 31) numa tela de 32, mostrada em 2 vezes (64 px) | `PET_DECOR_ART`, `petDecorImg` |
| Comida | 12×12 (2 vezes na lista) | | `PET_FOODS` |
| Ícone do equipamento | 12×12 (4 vezes na lista) | | `PET_GEAR_ART` |
| Ícone dos únicos (os vinte, desde 02/12/2026) | 24×24 (2 vezes na lista: o mesmo quadradinho de 48 px, com o dobro de pixels) | a marca do elemento e a aura dentro do desenho | `PET_UNIQ_ART`, `petUniqCanvas` |
| Item da feira que não é comida (os três elixires do boticário) | 12×12 (4 vezes na lista, como o equipamento) | a rolha e o anel em ouro e as três faíscas nos três; cada um com a sua silhueta de frasco | `PET_FOODS.elixir`, `.molde`, `.esquecimento`, `petFoodImg(key, 48, …)` |
| Item da conta (os quatro berrantes e a Trombeta do Desafiante) | 12×12 (4 vezes na lista, 2 vezes no botão) | o mesmo chifre curvo nos berrantes, com a paleta e um enfeite de cada um; a trombeta, da mesma família, reta na diagonal, com a boca larga de ouro e a fita | `PET_ITEM_ART`, `petItemCanvas`, `petItemImg` |
| O bilhete da encomenda do ferreiro | 16×16 (4 vezes: 64 px) | o papel, o risco do tipo em 12×12 em (2, 1) e o lacre no canto de baixo | `petOrderCanvas`, `petOrderImg` |
| Ícone da relíquia | 12×12 (4 vezes na lista) | cada uma é o objeto que o chefão deixa na queda, com a paleta dele (a sugestão #9 da caixa, 23/11/2026) | `PET_RELIC_ART`, `petRelicPaint` |
| Ícone do baú do ateliê (os quatro, desde 03/12/2026) | 24×24 (2 vezes na lista, o quadradinho de 48 px dos únicos); o baú cresce com os lugares: 16, 18, 20 e 22 de largura | o pé na linha 21, com a sombra embaixo | `PET_CHEST_ART`, `petChestPaint`, `petChestImg` |
| Ícone do rastro (desde 03/12/2026) | 48×48: o pixel da cena em 4 vezes, a meia-grade em 2; três marcas do próprio rastro, de idades diferentes | o pé em (·, 10,5) da cena | `petTrailImg` (pinta com `PET_TRAIL_FX`) |
| Rastro na cena (desde 03/12/2026) | a meia-grade: cada pixel do desenho mede meio pixel da cena, o pixel dos personagens de 48 numa caixa de 24 | o meio em x, o pé em y | `PET_TRAIL_ART`, `petTrailDraw` |
| Ícone do menu | 9×8 | | `PET_ICONS` (vira SVG, `petIcon`) |
| Ícone de talento | 9×9 | | `PET_SKILL_ICONS` |
| Cena | 108 de altura, a largura da caixa | o chão anda de 44 a 82 | `PET_H`, `PET_FLOOR` |
| Cena em pé (todos os lugares da defesa, a Praça e a Arena; o rancho, o campo e a feira seguem baixos) | 300 de altura, 188 de largura (ampliada até 480 px no celular e 540 no computador) | o chão anda de 22 (a Praça, do muro de cima) ou 44 (os outros, do pé da mata do fundo) até 254; o meio fica em 150 | `PET_TALL`, `petFit(cv, H)`, `petMidY` |
| Mapa | 120 de altura | | `PET_MAP_H` |
| Sala da expedição | 108 de altura, a largura da cena | o caminho na linha 72 (6 para cada lado); o pé dele na 73 | `PET_TRIP_PY`, `PET_TRIP_FOOT`, `petTripRoom` |
| Mini jogo | 88×60 | | `PET_GW`, `PET_GH` |

### As paletas

- **O bichinho** tem 35 cores (`petart.COLORS`), em índices de base 36 (de `1` a `z`, o fim do `PET_IDX` da página).
  São a rampa do corpo (`DEEP`, `SHADE`, `BASE`, `LIGHT` e `SHINE`, mais o `LINE`), o enfeite (`ACC_D`, `ACC`, `ACC_L`),
  a barriga, os olhos, as quatro do equipamento, as da raridade (`GLOW`, `GLOW_L` e o escuro `GLOW_D`, de 19/11/2026,
  que dá volume às peças da raridade), do jeito, da história, dos talentos e do chapéu. Cor nova entra no fim, sobe o
  `COLORS` e o `PET_IDX` da página (que hoje vai até `z`: a 36ª cor pede mudar a página), e o teste confere.
- **O tom de cada elemento** fica em `petart.TONES`, o do enfeite em `ACCENTS`, e o dos monstrinhos em `PET_EL` (o
  contorno, a sombra, a cor e o claro). O brilhante gira o tom do corpo e ganha o enfeite dourado.
- **As pedras e o chão** usam `PET_RAMPS`, de 7 tons, do contorno ao mais claro (basalto, pedra, praia, gruta, areia,
  musgo, gelo), e a lava, `PET_LAVA`.
- **A raridade** tem uma cor só, a mesma em toda parte: comum cinza-claro, incomum verde, raro azul, épico roxo e
  lendário dourado (`PET_RARITY_GLOW`, e `petart.GLOWS` no corpo). É a única cor que sai da cena para a página (a
  moldura, a pílula `petRarChip`, o medalhão do talento).
- **O elemento é uma palavra fora da cena:** nenhum botão, texto ou fundo da página ganha a cor do elemento.
- **Como montar uma rampa nova** (Slynyrd, Pixelblog 1): de 5 a 9 tons, o tom girando até uns 20° por passo (mais
  quente para o claro), a saturação mais alta no meio e mais baixa nas pontas, nunca 0% nem 100%, e o contraste entre
  vizinhos parecido. Superfície dura pede mais giro, e a macia, menos.

## 2. Criaturas (o bichinho e os monstrinhos)

- **A silhueta vem primeiro.** Pintado de preto, cada corpo tem de ser reconhecido em um segundo. Base de duas ou três
  formas simples, e o detalhe por dentro. Confira com `bichinho_folha.py --modo silhuetas` e meça com `--modo regua`.
- **Os nove corpos do bichinho** (`petart.BODIES`): bolota, bípede, quadrúpede, ave, serpente, fantasma, inseto, golem e
  anfíbio. O corpo vem do sorteio no nascimento (o elemento pesa, `BODY_WEIGHTS`) e não muda. O elemento muda a cor e o
  enfeite, não o corpo.
- **A forma-assinatura de cada corpo** (19/11/2026, o redesenho dos corpos; antes, cinco deles eram o mesmo monte com
  um enfeite em cima). A vista é de frente e espelhada (o rosto, o equipamento e os chapéus se penduram nas âncoras de
  cada corpo: `head`, `eye`, `neck`, `chest`, `hands`, `feet`, `tail`, `side`), e a forma é o que diz o corpo:
  | Corpo | A silhueta |
  |---|---|
  | bolota | a bola: tão alta quanto larga, com os pezinhos embaixo dela (não dos lados) |
  | bípede | o boneco: a cabeça grande em cima do corpo estreito, o pescoço marcado, as pernas compridas com o vão entre elas e os braços soltos do corpo (no filhote, chibi: o cabeção e as perninhas) |
  | quadrúpede | a mesa: o corpo largo no alto das quatro patas, com os vãos entre elas (as de trás na beira, as da frente embaixo do peito), e a cabeça em cima, na frente |
  | ave | o T: o corpo de ovo, estreito, e as asas abertas para os lados, afinando para a ponta, com as penas da ponta embaixo |
  | serpente | o S num prato: a rodilha larga no chão, o pescoço fino que sobe curvando para um lado e a cabeça bem mais larga que ele (com o capuz, mais) |
  | fantasma | a vírgula solta do chão: o alto redondo e largo, o corpo que afina para baixo e a ponta que enrola para um lado. O fantasma de lençol (o arco de barra em pontas) ficou de fora: lembra um jogo famoso |
  | inseto | as antenas, o corpo em gomos e as seis patas abertas |
  | golem | o bloco: o tronco alto de cantos cortados, a cabeça afundada nele e os braços grossos até o chão |
  | anfíbio | o M chato: a altura presa à largura (sempre mais largo que alto) e os calombos dos olhos saltados por cima |
- **O quadro cabe tudo** (`ROOM`, `WIDE` no petart): o corpo mais alto deixa 7 linhas livres em cima (a chama de 5 do
  enfeite, o contorno e a linha vazia da beira), o mais largo deixa 3 colunas de cada lado, e o rabo, as asas e os punhos
  encolhem antes da beira. Nenhum quadro encosta na beira (antes do redesenho, 23 mil em 104 mil).
- **A régua das silhuetas** (`bichinho_folha.py --modo regua` e `tests/test_bichinho_folha.py`): cada corpo pintado de
  preto em 40 sementes, e cada silhueta vai para o molde (a média) do corpo mais parecido. O padrão: pela forma (a
  silhueta recortada e reduzida a 8×8), 95% ou mais no geral em cada fase e nenhum corpo abaixo de 85%; de relance (a
  silhueta inteira em 6×6, no adulto e no veterano), 95% no geral. No filhote, o corpo cabe em 2×2 blocos de 6×6 e só a
  régua da forma vale. Antes do redesenho, a forma dava de 82% a 89% (a bolota, 62%); depois, de 96% a 98%.
- **A semente faz o indivíduo:** as medidas, as orelhas, a cauda, os olhos, a boca e o desenho da pele (`_genes`). Dois
  da mesma espécie se distinguem pelo jeito (`quirks`: a orelha caída, a mancha, o dente, os olhos de duas cores).
- **A fase é o que já apareceu:** o filhote é pequeno e sem orelhas; o jovem ganha as orelhas e a primeira forma; o
  adulto, a cauda, os braços e a marca da criação; o veterano, a segunda forma e os pelos brancos. O enfeite do elemento
  também cresce: no filhote ele é um broto (a chama de 2, o broto de duas folhas, a pontinha do cristal, o raio curto, a
  barbatana de 1), para não engolir a forma do corpo, que no filhote tem 8 a 10 pixels.
- **Cada estrela muda o desenho, e o lendário é único** (o dono, 19/11/2026: "os bichinhos ainda se parecem bastante,
  principalmente os de raridade mais alta precisavam ser algo único mesmo"; antes, do comum ao lendário mudavam 13% dos
  pixels, e o lendário era o épico de olho dourado). Na cor da raridade (`GLOWS`, a rampa `R`), em `petart._rarity`:
  | Raridade | O que ganha |
  |---|---|
  | incomum | as marcas na pele (listras, manchas ou divisas, sorteadas) e as pontas das orelhas e da cauda |
  | raro | as marcas e a peça do corpo (`_raro`), na cor do corpo com a ponta na da raridade: a crista da bolota, o rabo de leão do bípede, a crina do quadrúpede, o penacho longo da ave, a barbatana da cabeça da serpente, as fitas do fantasma, as antenas de pena do inseto, os cristais do golem, as guelras do anfíbio |
  | épico | a peça do corpo, a coroa do elemento na cabeça (`_epico`: as três chamas, o leque de barbatanas, a galhada de folhas, os chifres de raio, os chifres de lua, a coroa de cristais), o enfeite do elemento no tamanho cheio, os olhos acesos e a borda roxa (o contorno do lado da luz na cor da raridade) |
  | lendário | o quadro de 32×32 com o corpo maior, a forma própria de cada corpo, a coroa e a cauda sorteadas (`legend`), a carta que flutua, a borda de ouro, a joia (o enfeite, a barriga e a carta numa pedra sorteada: o rubi, a safira, a esmeralda...) e os olhos de ouro (seção 1, "O lendário é maior") |
- **A peça da raridade não enche os vãos nem engorda os lados** (19/11/2026): ela sobe do alto (a crista, a coroa, as
  asas recolhidas atrás dos ombros) ou segue um contorno que já existe (o rabo, as antenas). Os tufos dos lados faziam a
  bolota virar sapo, a gola fechava o vão dos braços do bípede, e as asas abertas faziam de todo lendário uma ave. Traço
  de um pixel sozinho para fora lê como perna de aranha: a peça é um tufo (a base de dois e a ponta de um, `_tuft`). E o
  que é padrão por cima do corpo (a pele do elemento, que foi testada) vira chuvisco a 24 pixels: um detalhe forte vale
  mais que cinco fracos. Quem tem asas (a ave, a forma rara, o Alado) ganha as asas em ouro no lendário. O lendário é a
  exceção que muda o contorno de propósito, no quadro maior (seção 1).
- **A régua da raridade** (`bichinho_folha.py --modo regua`, `tests/test_bichinho_folha.py`): cada estrela muda mais
  pixels do comum (o incomum 9%, o raro 20%, o épico 34%; o lendário, no quadro maior, 86%), o corpo continua se lendo
  pela massa até o épico (a silhueta sem os traços finos, contra os moldes do comum: de 84% a 94%), e dois lendários do
  mesmo corpo e elemento se distinguem mais que dois comuns (70% contra 59%). O lendário tem a régua dele (seção 1).
- **A história fica no corpo:** as cicatrizes, a barriga ou o magrinho, a medalha.
- **O equipamento aparece pela raridade do item** (o dono, 19/11/2026: "o que precisa ser perceptível são itens de
  raridade maior e eles precisam ter um visual mais único, mas vai haver momento onde vão tá com todos slot com essa
  raridade"; antes, as seis peças pintavam de 56% a 76% do miolo de metal, e o bichinho de quem joga há mais tempo
  parecia um robô ou um baú). Cada item leva a raridade dele até o desenho (`pet._art`, `petart._gear`):
  | Raridade do item | No corpo |
  |---|---|
  | comum e incomum | nada: ficam na Ficha e no baú (o chapéu comprado aparece no lugar do elmo) |
  | raro | a marquinha na cor do item, sobre o corpo, sem mudar a forma (`_gear_raro`): a faixa no alto da cabeça, o aro e a lente nos olhos, a faixa no pescoço, o pingente, a mão e o pé |
  | épico | o detalhe que muda o contorno num ponto (`_gear_epico`): a calota do elmo, a meia-armação, a faixa e a capinha, o pingente, o punho, a bota |
  | lendário | o visual único, em cor de joia (`_gear_lendario`): o diadema, os chifres ou a coroa de joia, o olhar de joia, a estola que esvoaça, a joia que flutua na frente do peito, as mãos de joia e as asinhas nos pés |
  O lendário tem um elemento forte numa zona só de cada peça e no máximo um brilho por peça: seis brilhos espalhados
  viraram chuvisco (testado e corrigido). Com as seis peças de uma raridade (`bichinho_folha.py --modo regua`): as
  raras pintam de 15% a 25% do miolo, as épicas de 37% a 50% e as lendárias de 19% a 28%, quase todas em volta do corpo,
  e o corpo se lê debaixo delas em 86% a 95%. O elmo raro e o lendário não cobrem a cabeça: as orelhas e o enfeite do
  elemento ficam à vista.
- **Os lendários de 02/12/2026 têm a estética dos personagens novos** (o dono, 02/12/2026: "algo visualmente diferente,
  já combinando com a nova estética do jogo — olha os personagens novos, como estão: Taku, Leiteiro, Bibi, Dante"). Os
  oito únicos que mudam o jeito de lutar (`petunique.NEW`) não seguem os três desenhos do tipo:
  | Onde | Como |
  |---|---|
  | O ícone (`PET_UNIQ_ART`) | 24×24 em 2 vezes, no mesmo quadradinho de 48 px dos outros: o contorno quase preto puxando o tom do item, as rampas de cinco tons com a luz de cima e da esquerda, um brilho só, a marca do elemento (5×5, com contorno) dentro do desenho e um pixel de aura do elemento, transparente, abraçando o contorno. Os de antes ficam em 12×12 ampliados, e a diferença é de propósito: o lendário que muda o jogo se vê de longe no baú |
  | O desenho de cada um | sai da lore (`docs/bichinho-lore/itens/unicos.md`): as lentes de vidro de tempestade com a pena do Grifo; a faixa de vidro escuro com o reflexo roxo; a bota de placas da casca com as frestas em brasa e a espora de ferrão; a sandália de madrepérola com a corda azul em V, a concha e a água que sobe; o punho de pedra com a rachadura turquesa; o gorro de copa azul com o pelo do Mamute, a presa de marfim e os pingentes de gelo; o cachecol de musgo dobrado, listrado, com as franjas e as folhinhas; o cordão com as três lascas, a do meio acesa |
  | No corpo de 24×24 (`petart._gear_unico`) | o traço dele no lugar do lendário genérico do tipo: a pena subindo da haste, a viseira escura com o olho roxo por trás, as placas e o ferrão no pé, a poça colada no pé, o punho de pedra com a racha, o gorro branco com a faixa azul e os pingentes, o cachecol listrado com a ponta e o broto, a lasca em pé no cordão em V. O desenho passa como o número `petart.unique_shape(chave)` (de `UNIQUE_SHAPE` em diante) pelo `pet._look`; os doze de 17/11/2026 entraram no mesmo caminho (abaixo) |
  | Nos de 384 px (o Taku, o Dante, o Leiteiro, a Bibi) | o corpo fica livre, como todo equipamento (desde 01/12/2026, "Deixa o corpo do Taku à vista com qualquer equipamento"): o lendário aparece pelo ícone e pelo momento dele na cena |
  | O momento na cena | as Sandálias da Maré Cheia deixam o rastro `mare_cheia` (`PET_TRAIL_FX`, por `pet.ITEM_TRAILS`): a poça onde ele pisou e a gota que sobe dela e some. Vale para toda espécie, inclusive as de 384 px, e o rastro comprado no ateliê vem antes. Os outros momentos (a viseira devolvendo o poder, o cachecol brotando na cura, o colar acendendo depois de apanhar) pedem a reprise marcar o golpe de cada regra e estão em "Os problemas conhecidos" |
  **Os doze de 17/11/2026 entraram no mesmo padrão em 02/12/2026** (o dono: "Ajusta o visual dos lendários antigos pra
  ficarem no novo padrão"). Cada um saiu da lore (`unicos.md`, "O desenho dos de 17/11/2026"), com a mesma régua: o
  ícone em `PET_UNIQ_ART`, o traço em `_gear_unico` e o número em `UNIQUE_LOOKS` (os oito novos primeiro, os doze
  depois, para o número de nenhum mudar quando a lista cresce). As regras que saíram desse trabalho:
  - **Dois do mesmo tipo nunca se parecem**, no ícone (a silhueta) e no corpo (o teste confere os quatro de cada tipo em
    cada corpo). As luvas: o soco de lado com o magma, o punho de frente com a racha, o bracelete de blocos e a luva
    de pedra rachada; as botas: a bota de placas de lado, a sandália de frente com a água, a sandália de lado com a asa
    e a greva de lado com a crista.
  - **O que lê como outra coisa muda de forma, não de cor.** Testado e descartado: o monóculo com a corrente reta para
    baixo (vira lupa: a corrente frouxa em U por baixo resolve), a capa em sino (vira água-viva; a calça, com o forro em
    V: o capuz com a abertura escura resolve), a braçadeira com espinhos do lado (vira caneca) e na diagonal (vira cano):
    em pé, com a boca rasa, as juntas desencontradas e a beira quebrada, ela lê como peça de armadura.
  - **No corpo, a peça da cabeça pinta por cima do enfeite do elemento** só na linha das pontas (a coroa, o pico):
    senão as orelhas e as folhas escondem o desenho.
  - **O rastro de bota é o momento barato na cena** (não depende da reprise): as Sandálias do Vento Verde (`vento_verde`)
    e as Grevas do Trovão (`trovao`, o estalo e o eco seis quadros depois) entraram com a Maré Cheia em `pet.ITEM_TRAILS`,
    só no lendário, e o rastro comprado vem antes. As outras peças não têm momento próprio: o lugar delas é o golpe, e
    isso fica com as pendências da reprise.
  Para conferir: `bichinho_vitrine.py --parte unicos` (os 20 lado a lado) e, no corpo, `tests/test_petunique_arte.py`.
  - **A pedra trocada na forja muda só a pedra** (05/12/2026; o dono: "o item também deveria ao menos mudar a cor pra
    ficar coerente com o novo elemento"). Quem o único é não muda: o corpo, o material e o brilho do material ficam (os
    Punhos de Magma continuam com o magma nas frestas, a bota da carapaça com as frestas em brasa). Testado e descartado:
    trocar o `X`/`Y` da paleta inteira, que pintava o magma de azul e a grama das Sandálias do Vento de vermelho. O que
    segue a pedra (`g.element`, e não `g.unique.element`): a marca do canto de cima à direita, trocada pelo desenho do
    elemento novo (`petUniqMark` acha a marca, `PET_GEM_GLYPH` diz de qual único vem cada uma e ela entra alinhada pela
    direita e pelo alto da antiga, sem pintar por cima do corpo), e a aura (`H`, na cor de `PET_GEM_TINT`), que é o que
    se lê no celular. O desenho fica em cache por único e por pedra (`petUniqCanvas(chave, pedra)`). No corpo de 24×24, a
    pedra já vinha do `petgear.colors` (a quarta cor, `GEM`): os três pixels de joia do traço seguem a pedra nova.
- **A forma rara** é uma peça que só ela tem e que se lê de longe (as asas de fogo, a cauda de peixe, o terceiro olho).
- **Os monstrinhos de cada lugar** são o corpo do tipo (`PET_MON`: gosma, morcego, besouro, fantasma, cogumelo,
  cogumelinho, lesma, curandeira, tatu) com as peças do lugar por cima (`PET_SKINS`, `PET_PARTS`), que mudam a
  silhueta: as placas e a chama no Vulcão, as pinças na Praia, a neve no Pico, os cristais na Gruta. O monstrinho tem de
  ler como inimigo ao lado do bichinho: o contorno mais escuro, os olhos bravos (`petMonFace`).
- **Os monstrinhos no traço dos personagens novos, a começar pela Gosma** (aplicado em 03/12/2026, a opção A; o dono: "A
  pode fazer, e depois já vamos pro próximo da praça"; o pedido:
  "Escolha um monstrinho e traz uma proposta de melhoria visual pra ele, pra se encaixar melhor na nova identidade visual
  do jogo (taku, leiteiro, Bibi, Dante, cena da praça)"). A lore está em `docs/bichinho-lore/monstrinhos/gosma.md`. O que
  separa os monstrinhos do resto hoje é a **densidade do pixel**: na Praça, a pintura tem uns 5 pixels por unidade da
  cena, e os personagens de 384 px, uns 16 (reduzidos na tela); a Gosma tem 1. No celular (2 px de tela por unidade, com a
  densidade 3), cada pixel dela mede 6 pixels do aparelho, e o Taku ao lado tem detalhe de 1: são os *mixels* da seção 1,
  na mesma cena. A proposta:
  | O quê | Hoje | Na proposta |
  |---|---|---|
  | A densidade | 1 pixel por unidade (28×28) | 3 por unidade (84×84 na mesma caixa de 28, pé em (14, 26)), desenhada no canvas como hoje e copiada (`petMonster`) |
  | A vista | de frente | três quartos, virada para onde anda (a regra dos bichos desde 19/11/2026) |
  | O contorno | fino, igual em volta | grosso do lado da sombra (como o do Taku), da cor da sombra em cima e à esquerda |
  | O volume | `petVol` (elipse) | a luz pela forma (a distância até a borda), cinco tons das rampas da mãe (`PET_GOSMA_RAMPS`), a luz que atravessa embaixo |
  | A identidade | uma gosma qualquer | a cria da Gosmatriz: a gelatina da mãe, o caroço turvo por dentro, a ponta de gel caindo para trás |
  | O rosto | o sorriso | os olhos em três quartos, teimosos, e o sorriso torto com o dentinho; calma, brava e machucada |
  | O movimento | 2 quadros | o pulinho de 8 quadros a 8 por segundo (parado, achata, estica, no ar, no ar, estica, achata, parado) |
  **Como ficou no código** (`petGosmaCria`, `PET_GOSMA_HOP`, `petMonHD`, `petMonBlit`):
  - **A densidade é a da cena**, não fixa: a Gosma é pintada com D pixels por unidade (`petSceneDensity`, de 2 a 5: 2 nos
    lugares baixos, até 5 na Praça em pé), então cada pixel dela é um pixel do aparelho e nada é ampliado nem reduzido.
    Toda a forma é medida em unidades (o corpo, a ponta, a poça, o caroço, as bolhas, o brilho, os olhos e a boca), e só
    o tamanho do pixel muda. O volume sai da distância até a borda (a chanfrada, suavizada), que serve para qualquer forma.
  - **O monstrinho cabe sempre na caixa de 28:** quem desenha usa `petMonBlit(c, cv, x, y)` (ou a largura e a altura 28),
    porque o do traço novo tem 28·D pixels. `petSeal` mede a caixa em unidades, `petGosmaBirth` recorta pela escala, e a
    miniatura da lista (`petMonImg`) é de 48 com 2 pixels por unidade.
  - **O pulinho:** 8 quadros (`(tick + id·3) % 8`, cada gosma no seu tempo); com "reduzir movimento", o quadro parado.
    Quem só passa 0 e 1 (a expedição, a vitrine) tem o parado e o achatado.
  - **Só a Gosma da Praça** (a espécie `gosma` sem lugar, que também aparece no Forte e nas levas da fronteira) está no
    traço novo. As peles dos outros lugares (o Magmazinho, a Água-viva…) continuam no corpo antigo, porque as peças delas
    (`PET_SKINS`) são de 28×28.
  - **O blindado** é a placa de ferro afundada no alto dela, e **o furioso**, as três chamas, os dois na altura do corpo
    de cada quadro (`petGosmaTop`).
  - **A memória:** de 3 KB por quadro para até 78 KB na densidade 5; os quadros são pintados uma vez e guardados.
- **O Morcego da Praça no traço novo, da prancha do dono** (04/12/2026; o dono, sobre a primeira proposta: "Ficou feio,
  trabalhe em cima dessa referência"). A lore em `docs/bichinho-lore/monstrinhos/morcego.md`. No código, `petMorcegoCria`,
  `PET_MORCEGO_EL` (o corpo, a membrana e o osso de cada elemento) e `petMaskLight` (a luz pela distância até a borda, de
  qualquer máscara: o pintor de um monstrinho novo começa por ela). Os do traço novo ficam em `PET_MON_HD` (o pintor e
  quantos quadros tem o movimento), e `petMonHD` liga só a espécie de sempre. As regras que saíram dele:
  - **A referência do dono manda na forma**, e a regra da bíblia, no traço: a prancha deu a bola de pelo, as orelhas, os
    olhos e as asas por elemento; a bíblia deu a densidade da cena, a luz de cima e da esquerda e o contorno seletivo.
  - **Nada cobre a boca:** o tufo do peito, de primeira, virou uma grade de dentes no adulto e escondia os caninos no
    filhote. Ficou só no gigante, abaixo da boca, com as pontas do pelo para baixo.
  - **A chama é uma língua que afina e se inclina, com o miolo claro**, várias ao longo da beira: uma chama só, reta e de
    cor chapada, lê como vela.
  - **O gigante cresce em volta da cabeça e a asa cresce menos que o corpo** (`span`), para caber na caixa de 28.
  - Os pontinhos de pelo espalhados no corpo viraram ruído: o pelo se lê pela beira serrilhada.
- **O Besouro da Praça** (13/12/2026) parte da prancha do dono. A pose é quase frontal, com mandíbulas separadas
  e os olhos dourados dentro da cavidade escura. A carapaça de placas sobrepostas mostra o material pelo contraste
  entre as fendas profundas e os reflexos curtos nas quinas. O primeiro estudo, desenhado em planos num canvas,
  foi recusado porque repetia a silhueta antiga e ficava aquém da pintura da prancha.
  A pintura original veio do ImageGen e entra por `web/monstrinhos/besouro-v1.webp`. A caixa de 28 unidades serve
  para colocar o desenho no caminho. `petBesouroPraca` pinta na densidade da cena, colore as placas de acordo com
  o elemento e inclina o corpo de um lado para o outro em quatro quadros. O blindado leva a placa na carapaça
  e o furioso leva três chamas. A identidade está em `bichinho-lore/monstrinhos/besouro.md`.
- **Recusada (03/12/2026; o dono: "Ficou feio, trabalhe em cima dessa referência"): a proposta do Morcego da Praça no traço novo.** O que vale agora é a prancha do Morceguinho que ele mandou, descrita em `monstrinhos/morcego.md` ("O que mudou"). A proposta recusada, para registro: A lore em
  `docs/bichinho-lore/monstrinhos/morcego.md`: o ladrão de cereja das cerejeiras da Praça. Duas opções, no mesmo
  caminho da Gosma (a densidade da cena, três quartos, o contorno seletivo grosso, a luz pela forma):
  | | A (recomendada) | B |
  |---|---|---|
  | O corpo | o pelo marrom de morcego, o focinho de morcego de fruta, as orelhas grandes, o olho amarelo | o mesmo desenho, todo na cor do elemento |
  | O elemento | na membrana das asas | no corpo e nas asas |
  | A identidade | as duas cerejas agarradas nos pés | nenhuma peça própria |
  Na A, o elemento ainda se lê de longe (a asa é a maior parte da silhueta), e o pelo neutro separa o Morcego dos
  bichinhos de quem joga, que são todos da cor do elemento. Os olhos vermelhos e os caninos de hoje saem (lembram o
  vampiro).
- **Os chefões** (`PET_BOSS_ART`) são uma silhueta grande e única por lugar, com fases (ferido, furioso) que mudam os
  olhos e a pose, e o clarão branco do golpe (`petBossCv` com `flash`). O modelo para os outros é a Gosmatriz (abaixo):
  a fase se lê na silhueta, a mecânica está desenhada no corpo e a habilidade tem a cena dela, com os três tempos.
- **A Gosmatriz, o chefão da Praça** (19/11/2026; o dono: "escolha um chefe e trabalhe no visual até ficar o que você
  considera impecável, trabalhe não só a arte mas trabalhe o que for necessário"). Antes era o Rei Gosma: a gosma verde
  de coroa de ouro com o rubi, que copiava o rei das gosmas de jogos famosos, sempre verde embora o elemento dele seja
  sorteado em cada vez, e com a divisão num anel de oito pixels. Aprovada pelo dono no mesmo dia ("gostei bastante do
  trabalho vamos dar ele com ok"), com a ressalva de que o redesenho trocou a identidade (o rei virou a mãe) em vez de
  só trocar a coroa: foi daí que saiu a regra da identidade (seção 1). A lore dela está em
  `docs/bichinho-lore/chefoes/gosmatriz.md`. As regras dela:
  | O quê | Como |
  |---|---|
  | A ideia | a gosma-mãe: as crias moram em duas bolsas translúcidas nas costas. O nome junta gosma e matriz (a mãe, e a Praça da Matriz das cidades do interior). A chave continua `reigosma`, porque o servidor, os fragmentos e a relíquia (a Geleia da Gosmatriz) usam ela |
  | A silhueta | a gota pesada que cede embaixo (o bojo a um quinto da altura e a base que recolhe), o alto redondo que vai para a frente (em três quartos, virada para onde anda) e as duas bolsas nas costas. Nada de coroa, ponta ou chifre |
  | As fases | são a mesma conta da divisão (`petBossPhase`: dois terços e um terço da vida). A bolsa de trás estoura na primeira, e a de cima, que se vê melhor, na segunda; ela encolhe (90% e 82%) e cede, e onde a bolsa estava fica a pele rasgada. A silhueta conta quantas divisões faltam |
  | O rosto | na calma, a pálpebra pesada e o sorriso de canto (a mãe que não se impressiona); na brava, a pálpebra na diagonal, os olhos vermelhos e os dentes; na ferida, o olho fechado de dor e a gota de suor; e o grito na pose de ataque, quando ela se divide ou arremessa. No tamanho pequeno (a defesa, `z` abaixo de 1,4), o rosto e as crias são desenhados à mão (`PET_GOSMA_FACE`), e a miniatura tem o rosto mínimo |
  | A cor | a do elemento sorteado, em sete tons mais a luz que atravessa (`PET_GOSMA_RAMPS`, com o tom girando: a sombra para o frio, a luz para o quente). Sem elemento (o evento, o covil e as listas), ela é perolada, que não é a cor de elemento nenhum |
  | A gelatina | a forma sai de uma conta (`petGosmatriz`: a cúpula e as esferas das bolsas), e a luz de cada pixel vem da inclinação dela (de cima, da esquerda e de frente), então ela sai igual em qualquer tamanho. A luz que atravessa clareia o fundo por dentro e acende a borda de baixo e da frente; o reflexo é um risco branco; o contorno é seletivo, nunca preto. As crias aparecem escuras através da bolsa clara, e o brilho da bolsa fica longe delas |
  | As cenas | a divisão: o grito, a bolsa que estoura (o clarão, o anel e os pingos) e as três crias voando em arco até onde as gosmas nascem. No evento, ela cospe duas por cima da cabeça até a entrada. A cria pousa achatada e se levanta da poça, recortada no chão, sem esticar o pixel (`petGosmaBirth`). No evento, a bolsa estoura quando a fase muda na frente de quem olha, e ferida ela pinga. A queda: o clarão do corpo, ela afundando na poça, os pingos e a poça que seca (`petGosmaFall`). Com "reduzir movimento", nada disso anda: as gosmas aparecem direto e a queda fica na poça |
  | As medidas | na defesa, de 31 a 39 px de largura e de 18 a 32 de altura, com 4 px de folga até a barra de vida. Na miniatura, `z` 0,56 (os outros chefões usam 0,62), porque as bolsas a deixam mais larga para trás. Nenhum quadro encosta na beira |
  | As bolsas na luta solta | desde 08/12/2026 (proposta), três estados (`o.sac`, o último parâmetro de `petBossCv`, que entra na chave da tela): cheias (2, o desenho de sempre, com a cria de olhos dentro), enchendo (1: 94% do raio, sem olhos, só o caroço escuro da cria nova no lugar onde ela aparece) e murchas (0: 86% do raio, caídas um pouco, a pele escura e opaca nos tons 2 e 3 da rampa, a dobra escura e sem o brilho). A silhueta das bolsas fica (é a âncora dela): murcha só cede, não some, para não confundir com a bolsa que estoura na fase. Fora da luta solta, sempre cheias. A regra de quando cada uma vale está na seção 8, "A ninhada que guarda a Gosmatriz na luta solta" |
  | O nome | leva o artigo dele (`BOSSES.art`, `petdefense.boss_the`): a Gosmatriz, a Sombra Faminta e a Ave-trovão são "a", e as frases do covil e do evento seguem ("A Gosmatriz caiu", "furiosa", "nela") |
- **A Ave-trovão Gigante, a chefona do Pico** (19/11/2026; o dono: "vamos trabalhar no próximo chefe, escolhe um e
  atua"). Escolhida pelo que o dono mais vê: a defesa dele no Pico passa do nível 1.300 (uns 130 encontros com ela) e o
  covil dela é o mais lutado. A primeira feita pela regra da identidade (seção 1): o ponto inicial, a identidade e a lore
  estão em `docs/bichinho-lore/chefoes/ave-trovao.md`, escritos antes do primeiro rascunho, e o nome, o azul, o raio
  amarelo, a crista, o voo e as habilidades ficaram. Antes, ela era uma bola de frente com duas asas em triângulo, um ovo
  amarelo na barriga e riscos amarelos soltos em volta das asas, e as três fases eram quase iguais. As regras dela:
  | O quê | Como |
  |---|---|
  | A silhueta | a ave de rapina em voo, em três quartos e virada para onde voa: a envergadura maior que a de qualquer chefão, as asas em V separadas (a de lá à frente e mais escura) e as penas da ponta abertas como dedos |
  | O raio | só nas pontas das penas grandes, mergulhadas em amarelo (as da asa de lá, menores e mais apagadas), e na crista, um raio deitado para trás. Um detalhe forte em vez dos riscos soltos |
  | As poses | as asas para cima e planando (os dois quadros do voo), o mergulho da arrancada na defesa e, no evento (tamanho grande), a carga do raio. As asas e a cauda são polígonos por pose (`PET_AVE_POSE`), crescidos e girados em volta do ombro, e o corpo e a cabeça têm a luz pela inclinação, como a Gosmatriz |
  | As fases | furiosa, o olho branco, o bico aberto no grito e o raio estalando entre as asas e a crista; ferida, a pena que falta na asa, a crista caída, o raio apagado, o voo mais baixo e a pena que cai de tempos em tempos (`petAveLive`, por cima da tela guardada) |
  | As cenas | a arrancada (um salto de 45 px em 0,1 s, menos que um quadro) vira os rastros dela ao longo do salto e o raio no caminho (`petAveDash`; o Grifo tem a dele, `petGrifoDash`, com o vento); o raio do evento sai da crista dela, e não do alto da tela (`petAveStrike`, pelo `petAvePoint`); na queda, o clarão, ela despenca batendo as asas e as penas se espalham na neve, uma delas de ouro, a pena da relíquia (`petAveFall`) |
  | As medidas | na defesa, até 31 px acima do pé, com folga até a barra de vida; no evento ela voa alto, no fundo, e só a ponta das asas encosta nas pílulas do topo na batida para cima (voar mais baixo cobria o meio do campo). Na miniatura, `z` 0,55 e o modo mínimo: planando, sem a asa de lá e sem os contornos de dentro, com a crista, o olho e o bico desenhados à mão |
- **O Dragão de Brasa, o chefão do Vulcão** (19/11/2026; o dono: "Faz o do vulcão agora"). O segundo lugar que o dono
  mais joga (a defesa dele no Vulcão passa do nível 500) e o covil dele é o melhor do dono (grau 6). A lore está em
  `docs/bichinho-lore/chefoes/dragao-de-brasa.md`, escrita antes do primeiro rascunho: o dragão que é uma brasa viva,
  com a casca de carvão por fora e o fogo guardado por dentro. Ficaram o nome, o vermelho, os chifres, as asas que batem
  e o fogo pela boca. Antes, era um lagarto laranja de lado, com a barriga creme e uma chama na ponta do rabo (a marca de
  um lagarto de fogo famoso), que sumia no chão aceso do Vulcão, e as três fases eram iguais. As regras dele:
  | O quê | Como |
  |---|---|
  | A silhueta | o dragão pesado de quatro patas, em três quartos: o peito largo, o pescoço curvo, a cabeça alta com a sobrancelha pesada, o rabo comprido que arrasta e a asa de morcego levantada, com o cotovelo, o pulso e três dedos de vãos fundos. Na defesa, só a asa de cá (a de lá embolava com ela); no tamanho grande, as duas |
  | A cor | a casca vermelho-escura, mais escura que o chão do Vulcão, com a cinza clara assentada em cima (o contorno de cima é cinza, e não preto, e separa ele do fundo escuro) e o fogo de dentro acendendo a borda de baixo (`PET_DRAGAO`). Os chifres de obsidiana e as garras claras. Contra a lava, ele é a silhueta escura |
  | As fases | calmo, poucas rachaduras, a borda da asa quase apagada e um fio de fumaça na narina; bravo, as rachaduras se espalham e acendem, o coração aparece no peito, o olho fica branco, a pele da asa acende perto da borda e as brasas sobem; ferido, duas placas caíram (o fogo à vista onde estavam, com a chama que escapa), as asas furadas com a borda queimando e a cabeça mais baixa (`petDragaoLive`) |
  | O sopro | na defesa, a puxada (as brasas entram na boca e o fogo junta nela, antes da hora), o jato da boca até o bichinho no quadro em que a regra o atordoa, e as chamas e a fumaça nele (`petDragaoBreath`). No evento, a bola de fogo em arco, que sai da boca dele no fundo e pega na hora certa (`petDragaoFireball`). Na luta solta, o fogo triplo é maior e mais quente, e o tanque que provoca o segura no escudo (seção 8, "O fogo triplo do Dragão na luta solta"). O bichinho chamuscado solta fumaça ao lado da cabeça, em vez das estrelas (em cima fica o balão) |
  | A queda | o clarão, o fogo que apaga (o corpo quente some devagar sobre o frio, de cinza), ele desmorona de cima para baixo, e no monte de cinza sobra a brasa do coração, a relíquia, piscando (`petDragaoFall`). Com "reduzir movimento", o monte com a brasa direto |
  | As medidas | na defesa, até 30 px acima do pé (5 de folga até a barra) e de 50 a 52 de largura, dentro da tela de 56. No evento, ele olha para a esquerda (`PET_EVENT_DIR`), porque a tocha do Vulcão ficava na frente da cabeça. Na miniatura, `z` 0,46 e o modo mínimo: o rabo enrolado para cima, a cabeça maior e o chifre em pé, com um pixel de folga de cada lado |
- **O Kraken, o chefão da Praia** (19/11/2026; o dono: "Faz o próximo"). O terceiro lugar que o dono mais joga (a defesa
  dele na Praia passa do nível 460). A lore está em `docs/bichinho-lore/chefoes/kraken.md`, escrita antes do primeiro
  rascunho: o polvo gigante, velho e esperto, que traz o mar com ele e se defende como todo polvo (a tinta, a cor que
  muda, o braço que larga para fugir). Ficaram o nome, o roxo, o olho de pupila deitada, as manchas do manto e a tinta.
  Antes, era um ovo roxo de frente com os tentáculos de quadradinhos soltos dos dois lados, e as fases só mudavam a cor
  do olho. As regras dele:
  | O quê | Como |
  |---|---|
  | A silhueta | o manto grande, inclinado para trás, em três quartos e virado para onde vai; a cabeça com o olho saltado na frente; os braços saindo de baixo do manto, grossos na base e finos na ponta (tubos, `petSculpt`), dois deles levantados e enrolados, emoldurando a silhueta. Os braços de lá ficam atrás, mais escuros (na miniatura, saem) |
  | A cor e as fases | a cor é o humor, como no polvo de verdade (`PET_KRAKEN`): calmo, roxo do anil ao lilás, com as manchas claras; bravo, vermelho-escuro, com as manchas escuras pulsando nos dois quadros e a pálpebra em diagonal; ferido, desbotado (ainda mais escuro que a areia), a pálpebra quase fechada e a ponta de um braço largada, com o toco rosado |
  | O olho | saltado e dourado, com a pupila deitada e a pálpebra da cor do corpo; as cracas claras no manto contam a idade |
  | A poça | ele anda numa poça do próprio mar, com a espuma em volta e as bolhas que sobem (`petKrakenLive`): é por isso que a lentidão pega nele pela metade. Ela é meio transparente, e o clarão do golpe não a pinta |
  | A tinta | na defesa, o manto enche e a tinta junta na boca do sifão (antes da hora), três bolas saem em arco e estouram no bichinho, e a mancha escorre e some (`petKrakenInk`); no evento, duas bolas por bichinho, do sifão dele no fundo. Ferido, a tinta vaza do sifão |
  | A queda | a fuga: o clarão, a maior nuvem de tinta dele, que o cobre e se desfaz, e na poça que seca fica o braço largado, se mexendo, o Tentáculo do Kraken (`petKrakenFall`). Com "reduzir movimento", a poça com o braço direto |
  | O anti-golpe (03/12/2026; o dono: "a onda que ele joga dá dano e deveria empurrar pra longe todos e deixar bem lento", "eles precisam voltar pro posto pra atacar novamente; a onda já é o golpe em volta dele, talvez só precise fazer ela ir mais longe") | a onda dele vai além dos postos (`R` = o mais longe + `PET_KICK` + 22, os outros param 18 depois do último). Quando a beira passa por um bichinho, ele vai junto (`petWaveKick`, o `push` da reprise): de costas para o Kraken, num pulinho de 6 px com a pose machucada, 28 px para fora (na distância achatada da onda, com 0,6 em vez de 0,42 no alto, para o empurrão para baixo também se ver), e volta andando com o passo na metade até o posto, chegando no fim do segundo. O enroscado dos 4 s (o `slow` que vem com o `push`) não é a geada da Nevasca: a onda deixa uma poça no pé dele, e dela sai a ponta de um braço do Kraken enrolada no tornozelo, que sobe por fora e dobra em gancho, com as ventosas claras (`petKrakenCoil`): o Tentáculo da relíquia, "que agarra quem bate". O laço pega quando ele cai do empurrão e some no pontilhado no fim. Com "reduzir movimento", a reprise não anda. **Saiu em 08/12/2026** com o empurrão e o enrosco da regra (a linha de baixo): o `petWaveKick` e o `petKrakenCoil` só desenham se o `push` voltar ao `BOSS_TUNE` |
  | Preso nos braços (08/12/2026; o dono: "ele é anti golpe devido ao poder que, quando solta, fica o tempo recebendo quase nada de dano de golpe") | na luta solta (o evento, o covil, a Reunião e a Rainha), quem a tinta grossa pega fica preso pelos braços dele, dentro dela, enquanto ela dura (o `grab` da reprise, `[t, i, "grab", até]`, os mesmos 6 s do `blind`). Embaixo do bichinho, a poça de tinta (`PET_INK_POOL`: escura e lisa, o brilho à esquerda e a beira de lá atrás do pé), com 25 px, mais larga que o anel do foco (raio 10), que vai por cima dela sem sumir. Da poça, do lado do Kraken, sobe o tronco de um braço (largo onde sai da tinta, inclinando para o pé), que dá a volta no tornozelo e sobe por fora em gancho, com as ventosas claras: o laço do enroscado do cerco (`petKrakenArm`), com 13 colunas em vez de 17 e dois pixels acima (`PET_GRAB`; rente ao chão, ele lia como um braço deitado na poça), e a metade de lá do laço atrás do pé (`petKrakenBack`, aparece entre as pernas). A cor é a do humor dele (calmo roxo, bravo vermelho, ferido desbotado; `petKrakenMood`) e a ponta sobe do lado de fora, longe dele. Os três tempos: a poça abre em 0,15 s e o braço enrola em 0,3 s, do tronco à ponta; segurando, a ponta balança; no fim, ele solta (volta da ponta para a poça, 0,35 s) e a poça some no pontilhado (0,3 s). A poça vai embaixo dele e do anel do foco, e o laço logo na frente dele, na ordem da cena (`PET_REU_UNDER`, `PET_REU_FX.grab`, `petKrakenGrab`). Com "reduzir movimento", o braço já enrolado e parado |
  | Onde se bate nele | no meio do manto (`petKrakenPoint(…, 'mantle')`, no `petDefEventPoint`): o golpe, o poder e o combo caíam 27 px abaixo, nos braços e na poça (o dono, 03/12/2026: "parece que os combos tão acertando fora dele visualmente") |
  | As medidas | na defesa, até 30 px acima do pé (5 de folga até a barra) e de 6 a 52 na tela de 56. No evento ele olha para a direita: virado, uma pedra da Praia caía no olho. Na miniatura, `z` 0,55, a poça menor e sem os braços de lá |
- **O Golem Colossal, o chefão da Pedreira** (19/11/2026; o dono: "Próximo"). O quarto lugar que o dono mais joga (a
  defesa dele na Pedreira passa do nível 270). A lore está em `docs/bichinho-lore/chefoes/golem-colossal.md`, escrita
  antes do primeiro rascunho: o guardião que a Pedreira fez com os blocos que ninguém quis, preso por um núcleo, pelas
  runas e por braçadeiras de ferro. Ficaram o nome, o cinza, as runas e os olhos acesos (verde-água; bravo, laranja), o
  musgo nos ombros e o pisão. Antes, era uma pilha de bolas de frente com a sombra de travesseiro em cada uma, e a runa
  saía embaixo dos pés. As regras dele:
  | O quê | Como |
  |---|---|
  | A silhueta | o colosso em três quartos: o tronco em V (largo nos ombros, fino na cintura), a cabeça pequena afundada entre os ombros, os braços longos afastados do corpo com os punhos grandes perto do chão e as pernas curtas e separadas. Os vãos entre os braços, o tronco e as pernas é que tiram a cara de caixa |
  | A pedra | cada parte é um bloco lavrado de cantos cortados (`petGolem`, pelo `petSculpt`): o topo claro, a frente no meio-tom (mais clara do lado da luz, com a quina acesa em cima) e o lado escuro. O vão de um pixel que os cantos deixam entre dois blocos vira junta escura, e não buraco (no chão de areia, o buraco virava pinta bege) |
  | Os detalhes | a runa da guarda em losango no peito e os dois olhos acesos, as braçadeiras de ferro com os rebites em cada antebraço e o musgo no topo dos ombros e da cabeça |
  | As fases | bravo, as runas e os olhos laranja, as rachaduras no tronco e a poeira caindo; ferido, a rachadura larga de cima a baixo com o núcleo aceso nela (no lugar da runa), o pedaço do ombro que caiu, a cabeça mais baixa, as pedrinhas caindo e o núcleo pulsando (`petGolemLive`) |
  | O pisão | os dois tempos no próprio corpo: antes da hora, os punhos no alto (`o.atk` 1); na hora, os punhos no chão e ele agachado (`o.atk` 2). O chão racha em ziguezague do punho até cada bichinho, a poeira abre em volta e as pedrinhas pulam (`petGolemStomp`); no evento, a rachadura vem do fundo |
  | A queda | o clarão, ele desaba em faixas (a de cima cai mais), vira um monte de blocos e o núcleo rola para o lado, aceso, a relíquia (`petGolemFall`). Com "reduzir movimento", o monte com o núcleo direto |
  | As medidas | na defesa, de 26 px acima do pé (30 com os punhos no alto) e 31 de largura. Na miniatura, `z` 0,7, sem o braço e a perna de lá |
- **A Sombra Faminta, a chefona da Gruta** (19/11/2026; o dono: "Estamos trabalhando em refactory dos chefes, já fizemos
  alguns, análise e faça o próximo"). O quinto lugar que o dono mais joga (a defesa dele na Gruta passa do nível 260). A
  lore está em `docs/bichinho-lore/chefoes/sombra-faminta.md`, escrita antes do primeiro rascunho: a sombra que ficou sem
  dono, o escuro do fundo da Gruta que se levanta do chão, com fome de luz (cada olho é um brilho que ela comeu). Ficaram
  o nome, o escuro, os muitos olhos amarelos (brava, vermelhos), os dentes, o sumir e o comer. Antes, era a bola roxa de
  frente com espinhos na cabeça e o sorriso de dentes de orelha a orelha, a silhueta de um fantasma famoso de outro
  jogo, e roxa na Gruta roxa. As regras dela:
  | O quê | Como |
  |---|---|
  | A silhueta | a sombra curvada para a frente, como uma onda que vai quebrar, em três quartos: sobe da própria sombra no chão (sem pés), a beirada da cabeça cobre o rosto, as línguas de sombra escorrem para trás do alto e das costas, e as duas mãos compridas se apoiam no chão à frente, com os dedos abertos (`petSombraShape`, pelo `petSculpt`). Atrás, o véu meio transparente que ela arrasta |
  | A cor | a coisa mais escura da Gruta: o anil quase preto, chapado (três tons, e não a rampa inteira: com a rampa, ela virava borracha), com o lilás dos cristais só no alto da cabeça e das línguas (`PET_SOMBRA`). Contra o chão da Gruta, ela é a silhueta escura. A sombra no chão é uma elipse só, a 45%: duas, uma por cima da outra, passavam do limite do clarão e ficavam brancas no golpe |
  | O rosto | no escuro debaixo da beirada (um tom abaixo do corpo), os olhos amarelos, cada um de um tamanho, e a boca torta de lado, com os dentes de cima de dois tamanhos (iguais, viravam um pente) e o fundo aceso da luz engolida quando abre. Nada de sorriso de orelha a orelha |
  | As fases | calma, três olhos de pálpebra pesada e a boca entreaberta; brava, cinco olhos vermelhos, a pálpebra em diagonal, a boca aberta, ela mais alta, e o olho grande pulsando; ferida, dois olhos apagados (só a fenda), os rasgos compridos no corpo por onde se vê o fundo, as línguas de cima perdidas, a cabeça caída e os brilhos que escapam pelos rasgos e sobem (`petSombraLive`). Calma, ela pisca um olho de cada vez |
  | O sumir | ela afunda na própria sombra: em 0,3 s o corpo desce recortado no chão, escondida anda só a sombra com três olhos achatados piscando, e nos últimos 0,3 s sobe de novo (`petSombraSunk`, `petSombraSink`). O Devorador do abismo, que também some, apaga a lanterna em vez de afundar (a sua seção, abaixo) |
  | O comer | a mão de sombra sobe do chão debaixo de quem caiu e fecha os dedos, o rastro no chão a liga a ela, o brilho de quem caiu (na cor do elemento dele) voa em arco até a boca, e o gole acende a boca e solta a cura (`petSombraCome`, `petSombraComeAt`, que acha quem caiu no mesmo instante). O rastro sozinho, preto, sumia nos tijolos do caminho: a mão em pé, com as pontas lilás, é que se lê. Na luta solta, desde 09/12/2026, ela sai do escuro para comer, à vista, e o poder a espanta (seção 8, "A refeição e o susto da Sombra na luta solta") |
  | O evento | antes da hora, ela abre a boca e o brilho de cada bichinho corre até ela (`petSombraBreath`, pela `PET_BOSS_SKILL`); na hora, o escuro desce na cena inteira e só os olhos dela brilham nele (`petSombraDark`); o bichinho cego fica com a faixa de sombra sobre os olhos, com os fiapos nas pontas (`petSombraBlind`), no lugar das gotas da tinta |
  | A queda | o clarão, ela some subindo em fiapos, os brilhos que ela comeu fogem para os lados, de volta para os cristais, e o véu cai ondulando e fica deitado no chão, com a beira lilás e o brilho da relíquia (`petSombraFall`, `petSombraVeil`). Com "reduzir movimento", o véu no chão direto |
  | As medidas | na defesa, até 28 px acima do pé (6 de folga até a barra) e de 1 a 48 na tela de 56; a tela guardada não depende mais do quadro da cena (antes, os olhos piscavam dentro dela e cada quadro gerava uma tela nova). Na miniatura, `z` 0,62, o corpo 4 unidades para trás, sem o véu, a mão de lá e as línguas de baixo |
- **O Ent Ancião, o chefão do Bosque** (19/11/2026; o dono: "Próximo"). O sexto lugar que o dono mais joga (a defesa
  dele no Bosque passa do nível 150). A lore está em `docs/bichinho-lore/chefoes/ent-anciao.md`, escrita antes do
  primeiro rascunho: a árvore mais velha do Bosque, que arrancou as raízes e saiu andando, e volta para a clareira onde
  ficava. Ficaram o nome, a copa verde, os olhos acesos quando bravo, a copa de outono quando ferido, a lentidão e a cura.
  Antes, era um ovo de frente com o rosto de retângulos, os braços de graveto com bolas verdes na ponta (a árvore de
  mentira de outro jogo) e a copa em nuvens que sumia no meio do Bosque. As regras dele:
  | O quê | Como |
  |---|---|
  | A silhueta | o velho curvado em três quartos: o tronco grosso e curto, dobrado para a frente, que se apoia em cinco raízes abertas (não são duas pernas), a copa nas costas como uma corcunda, os galhos secos espetando para cima e a bengala de galho seco na mão da frente, com o cabo curvo (`petEntShape`, pelo `petSculpt`) |
  | A copa | dez tufos achatados, cada um com a luz dele (uma bola só virava nuvem; bolas iguais, brócolis), e a beira serrilhada: um pixel da beira sai e uma ponta de folha nasce, pelo hash da posição. A cor é velha: verde fundo e apagado, com o claro em cinza de líquen (`PET_ENT.L`); as copas vivas do Bosque são saturadas, e ele se separa delas |
  | A casca | os sulcos verticais, o claro à esquerda e o escuro à direita, e o nó nas costas |
  | O rosto | a sobrancelha de casca pesada (com a luz em cima), os olhos fundos acesos de seiva, o nariz de nó de galho e a boca rachada, desenhados à mão em blocos de `k` pixels |
  | As fases | bravo, os olhos laranja, a sobrancelha desce no meio, a boca abre gritando e a copa eriça (as pontas sobem dois pixels); ferido, a copa de outono (`PET_ENT.A`), os tufos do alto caídos, mais galhos secos à vista, um olho fechado, as costas mais curvadas e as folhas caindo balançando (`petEntLive`). Calmo, uma folha solta de vez em quando |
  | A cura do evento | antes da hora, a bengala sobe (`o.atk` 1); na hora, ela crava no chão, a terra pula, e a seiva corre em zigue-zague do pé da bengala até cada monstrinho, que sara (`petEntRaiz`). A seiva é âmbar, de resina: verde, sumia na grama |
  | A queda | o clarão, ele tomba para a frente como árvore cortada (girando em volta do pé), o baque solta as folhas de outono e a poeira de terra, o tronco afunda e fica a raiz, onde o broto cresce: a relíquia, e o porquê de ele voltar (`petEntFall`). Com "reduzir movimento", a raiz com o broto direto |
  | As medidas | na defesa, até 30 px acima do pé (4 de folga até a barra) e de 15 a 42 na tela de 56. Na miniatura, `z` 0,6, sem as raízes e o braço de lá e com um galho seco só |
  | O nome | "Ent" é a palavra de Tolkien para as árvores que andam. O nome é âncora (trocar é decisão do dono, anotada na lore); o desenho foge do ent dos filmes (o gigante magro, de pernas compridas e barba de musgo) |
- **O Mamute de gelo, o chefão da Geleira** (19/11/2026; o dono: "Agora faz o mamute"). A lore está em
  `docs/bichinho-lore/chefoes/mamute-de-gelo.md`, escrita antes do primeiro rascunho: o mamute que dormiu mil anos dentro
  da Geleira e acordou com uma casca de gelo presa no pelo. Ficaram o nome, as presas, a tromba, a lentidão, o pisão, o
  gelo nas costas e o olho vermelho quando bravo. Antes, era um ovo branco de lado com a cabeça redonda de olho
  arregalado, as pernas de palito e duas pontas de gelo, e branco na neve ele sumia. As regras dele:
  | O quê | Como |
  |---|---|
  | A silhueta | o mamute de verdade em três quartos: a corcova alta nos ombros, as costas que descem até o quadril, a cabeça alta e abaulada, a orelha pequena, a tromba entre as presas, as presas longas que curvam para cima (a de lá mais curta e escura) e as quatro pernas grossas como colunas (`petMamuteShape`, pelo `petSculpt`) |
  | A cor | o pelo marrom-acinzentado (`PET_MAMUTE.F`): o que é de gelo nele é a casca, e não o pelo; branco, ele sumia na neve (decisão de gosto, para o dono confirmar). O pelo tem a franja que pende da barriga e das pernas (o pixel de baixo da beira desce, pelo hash) e mechas em riscos compridos e raros (riscos curtos e muitos viraram camuflagem e depois tricô) |
  | A casca | as placas angulosas de gelo azul nas costas e na corcova, com a face de cima clara, a do lado escura e um brilho branco em cada uma (`PET_MAMUTE.I`) |
  | As fases | bravo, o olho vermelho, a sobrancelha de pelo descendo e o vapor da tromba em jatos; ferido, metade das placas caiu, a ponta da presa de cá quebrou, a cabeça baixa e os cacos de gelo caindo (`petMamuteLive`). Calmo, ele bufa vapor de vez em quando |
  | O pisão | antes da hora, ele empina: as patas da frente sobem dobradas, o corpo inclina e a tromba vai para o alto (`o.atk` 1); na hora, as patas no chão e a cabeça baixa (`o.atk` 2). Do pé, o anel de geada abre e as pontas de gelo estouram do chão, uma atrás da outra, até o bichinho, e depois viram cacos (`petMamuteShards`); no evento, as pontas vêm do fundo. É outro pisão que o do Golem (o chão que racha). Desde 11/12/2026, na luta solta, ele solta as pontas de gelo (`petMamuteGelo`, seção 8, "As pontas de gelo do Mamute na luta solta"); o pisão fica na defesa do caminho |
  | A queda | o clarão, ele ajoelha e deita (o corpo desce recortado no chão), a casca estilhaça em cacos que voam e a neve sobe; fica o monte de neve com a sombra azulada (branco sozinho sumia), os cacos em volta e a presa deitada em cima, a relíquia (`petMamuteFall`). Com "reduzir movimento", o monte com a presa direto |
  | As medidas | na defesa, até 25 px acima do pé (30 empinado, com a tromba) e de 12 a 51 na tela de 56. Na miniatura, `z` 0,5, o corpo 3 unidades para trás, sem as pernas de lá, a franja e as placas (no lugar delas, três pontinhos de gelo) |
- **O Escorpião-rei, o chefão das Dunas** (19/11/2026; o dono: "faz o refactory e tente encaixar junto uma coroa e um
  rabo maior"). A lore está em `docs/bichinho-lore/chefoes/escorpiao-rei.md`, escrita antes do primeiro rascunho: o
  escorpião mais velho das Dunas, que entrou na tumba do rei enterrado e saiu com a coroa enganchada na casca; as múmias o
  seguem desde então. Ficaram o nome, as pinças, o ferrão, a brasa, a casca dura e o olho vermelho quando bravo. Antes, era
  uma bolha dourada da cor da areia, com uma coluna de bolinhas no lugar do rabo e um risco de ferrão, e o ataque era o
  jato de fogo do dragão. As regras dele:
  | O quê | Como |
  |---|---|
  | A silhueta | o escorpião de verdade em três quartos: o corpo baixo e comprido, a cabeça chata na frente (uma peça à parte, com o contorno entre ela e as costas), as quatro pernas de cada lado (as de lá mais escuras), as duas pinças de mão grossa (a de lá mais alta, menor e mais escura) e o rabo de cinco gomos, que sobe das costas num arco alto e para a frente, com a bolsa do ferrão e a ponta curva por cima da cabeça (`petEscorpiaoShape`, pelo `petSculpt`). O rabo é maior que o corpo e é o ponto mais alto do desenho: o que se lê de longe (pedido do dono) |
  | A cor | a casca de forno, castanho quase preto com o reflexo de âmbar em cima (`PET_ESCORPIAO.K`): dourado, ele sumia na areia (decisão de gosto, para o dono confirmar). As costas em placas (a borda de trás escura e a da frente acesa) e as juntas do rabo escuras, com o meio de cada gomo mais claro. A bolsa do ferrão é o veneno, em verde aceso (`PET_VENENO`; até 09/12/2026, laranja) |
  | A coroa | a coroa da tumba na frente da cabeça, desenhada à mão (`PET_ESCORPIAO_CROWN`): três pontas (a do meio mais alta) e a pedra de lápis-lazúli no meio, e não o rubi da coroa de jogo. O ouro é da cor da areia das Dunas: o que a separa do chão é o contorno escuro entre as pontas, e não a cor. Na defesa, 9×6; no evento, em 2 vezes; na miniatura, 5×3 |
  | As fases | bravo, os olhos vermelhos, as pinças abertas e o veneno pingando do ferrão; ferido, a coroa torta para trás, o dedo de cima da pinça de cá quebrado, a rachadura na casca com a beira acesa, o rabo mais baixo e a areia escorrendo da rachadura (`petEscorpiaoLive`). Calmo, a coroa brilha ao sol de tempos em tempos |
  | O ferrão | antes da hora, o rabo arma para trás, a bolsa acende e a gota junta na ponta (`o.atk` 1); na hora, o bote: o rabo estica para a frente, mais na ponta (`o.atk` 2), e o veneno voa em arco, com o rastro de gotas, e espirra no bichinho numa mancha (e não numa cruz: a cruz é a cura) e em gotas que caem (`petEscorpiaoSpit`). No evento, o arco é mais alto e sai do ferrão dele no fundo. O bichinho picado tem as bolhas de veneno que sobem e estouram ao lado da cabeça (`petEscorpiaoVenom`), no lugar das estrelas, a partir de quando o veneno chega. Alguns escorpiões do deserto de verdade esguicham o veneno (a lore) |
  | O ferrão na luta solta | desde 09/12/2026, o golpe dele (`ferrao`), e não o sopro do Dragão: a cauda estica de longe até quem está mais colado, crava e deixa o veneno que pinga e soma; o crítico racha a carapaça (seção 8, "O ferrão e o veneno do Escorpião-rei na luta solta") |
  | A queda | o clarão, a coroa salta e rola na areia, a casca afunda recortada no chão (a fase 4 é ele sem a coroa), a areia sobe, e fica o monte de areia com a sombra, o ferrão em pé (a relíquia, esculpido com a mesma luz do corpo, `petEscorpiaoSting`) e a coroa meio enterrada na frente: o próximo que a achar vira o rei (`petEscorpiaoFall`). Com "reduzir movimento", o monte direto |
  | As medidas | na defesa, até 29 px acima do pé (5 de folga até a barra) e de 6 a 54 na tela de 56 (o meio vai um pixel para trás, para a pinça não encostar na beira). Na miniatura, `z` 0,54, o rabo mais enrolado e mais grosso por cima das costas, sem as pernas e a pinça de lá |
- **O Grifo da tempestade, o chefão da Cidadela do céu** (20/11/2026; o dono: "Vamos trabalhar no grifo da tempestade").
  A lore está em `docs/bichinho-lore/chefoes/grifo-da-tempestade.md`, escrita antes do primeiro rascunho: o guardião
  das ruínas do céu, o leão do portão e a águia do céu num bicho só, que a tempestade juntou e que patrulha a Cidadela
  sem parar. Ficaram o nome, o voo, as arrancadas, o raio e a Pluma. Antes, era um ovo dourado com a cabeça redonda e
  azul de passarinho, pernas de palito e sem asas, com o azul e o raio amarelo da Ave-trovão. As regras dele:
  | O quê | Como |
  |---|---|
  | A silhueta | o grifo de verdade em três quartos, virado para onde voa: o corpo e as ancas de leão (as patas de trás à mostra, as de lá mais escuras), o peito e a cabeça de águia, grande, de bico dourado em gancho e sobrancelha pesada, as garras na frente, as asas de seis penas largas em leque (a de lá mais alta e escura) e a cauda de leão com o penacho de três penas (`petGrifoShape`, pelo `petSculpt`). Ele paira 3 px acima do chão, com a sombra mais fraca e pequena |
  | A cor | o corpo castanho-dourado, a cabeça e o peito em creme com sombra lilás-rosada, as asas e o penacho no índigo da nuvem carregada (`PET_GRIFO.W`) e o bico e as garras dourados. Não repete a Ave-trovão: o azul e o amarelo do raio são dela, e as faíscas dele são azul-claras (`PET_GRIFO.E`). Contra o chão lilás da Cidadela, o corpo castanho e as asas escuras são a silhueta (decisão de gosto, para o dono confirmar) |
  | As penas | cada pena é um quadrilátero fino do pé à ponta, com a luz de um lado, a borda escura do lado de trás (separa da pena do lado) e a ponta clara. Com sete ou mais, no tamanho da defesa, as pontas viravam dentes de pente: seis penas largas fazem cachos. A pena da ponta e o osso do braço ficam na frente |
  | As fases | bravo, os olhos vermelhos, a crista eriçada e a faísca azul que estala entre as pontas das penas; ferido, duas penas faltam em cada asa, ele voa 1 px mais baixo, a cabeça cai, a crista perde um tufo, o flanco tem um corte e as penas caem balançando (`petGrifoLive`). Calmo, uma faísca na ponta da asa de tempos em tempos |
  | A arrancada | antes da hora, ele arma: as asas para o alto, o corpo para trás e as faíscas juntando nas pontas (`o.atk` 1); na hora, a arrancada: as asas varridas para trás, o pescoço esticado, o bico aberto e as garras na frente (`o.atk` 2). No caminho, o rastro dele (a silhueta branca), as linhas de vento azul-claro e branco e as penas que ficam para trás (`petGrifoDash`, que não usa o raio da Ave-trovão) |
  | A rajada do evento | antes da hora, ele arma e a faísca junta; na hora, as asas lançam três fitas de vento, com penas, da frente do peito até o bichinho, que gira num redemoinho de dois anéis em volta dele (`petGrifoGust`, pela `PET_BOSS_SKILL`). O bichinho atordoado tem as estrelas de sempre |
  | A queda | o clarão, ele despenca batendo as asas, a poeira abre e as penas voam para todo lado; fica a pluma comprida (índigo, de ponta clara e cálamo dourado) deitada numa nuvenzinha com a sombra (branco sozinho sumia no chão claro), com uma faísca na ponta: a relíquia (`petGrifoFall`, `petGrifoPlume`). Com "reduzir movimento", a pluma direto |
  | As medidas | na defesa, até 30 px acima do pé (4 de folga até a barra) e de 3 a 52 na tela de 56; no evento, 60 px (nenhuma pose passa do topo da cena). A miniatura é desenhada à mão em 24 colunas (`PET_GRIFO_MINI`): a 24 px o escultor virava um bloco, e a cabeça de águia só se lê desenhada pixel a pixel |
- **O Devorador do abismo, o chefão do Abismo** (20/11/2026; o dono: "Vai pro próximo, mas deixa o sapo pro fim").
  A lore está em `docs/bichinho-lore/chefoes/devorador-do-abismo.md`, escrita antes do primeiro rascunho: o pescador do
  fundo, o bicho de casca dura que só tem a boca e uma lanterna de âmbar na ponta de uma haste, com que atrai quem anda
  atrás da única luz do Abismo. Ficaram o nome, a boca de dentes, o sumir, o comer, o olho vermelho quando bravo e a
  Boca (a relíquia). Antes, era um ovo roxo de frente com a boca de retângulo preto, cinco olhos redondos e pernas de
  palito, roxo no chão roxo, e o sumir e o comer eram os genéricos. Não é a Sombra Faminta: ela é a silhueta quase preta
  que se levanta do chão; ele é o bicho de casca azul-ardósia com a lanterna. As regras dele:
  | O quê | Como |
  |---|---|
  | A silhueta | o pescador-abissal em terra, em três quartos, baixo e largo: a casca de placas que cobre as costas, a cabeça enorme de focinho cuneiforme com a mandíbula pálida no chão, as nadadeiras grossas apoiadas (anda de cócoras), o rabo curto e, do alto da cabeça, a haste fina que se curva para a frente e termina na lanterna. A haste é o que se lê primeiro, de longe (`petDevoradorShape`, pelo `petSculpt`). A boca abre como a do crocodilo: a nuca fica e a ponta da cabeça sobe, com a mandíbula no chão |
  | A cor | a casca em azul-ardósia (`PET_DEVORADOR.K`: a sombra para o violeta, a luz para o verde-água pálido), a mandíbula e a barriga em cinza-lilás pálido, a boca por dentro em vinho com a língua rosada, os dentes em creme e a lanterna de âmbar (`A`; bravo, mais quente, `H`). O azul contra o chão roxo do Abismo e o âmbar contra o azul separam o desenho da Sombra Faminta e do fundo |
  | A casca | as placas em faixas, com a junta escura (a de trás de cada uma) e a quina da frente acesa só no alto (acesa em toda parte, virava estante de livros), três espinhos grossos nas costas e três pintas de âmbar no flanco, da luz da lanterna |
  | Os dentes | só três em cima e três embaixo, cada um do tamanho do vão da boca naquele ponto, e a presa grande na ponta da mandíbula. Com muitos dentes de um ou dois pixels, a boca virava um pente: poucos e grandes se leem |
  | As fases | bravo, o olho vermelho, a lanterna maior e mais quente, os espinhos mais altos e a boca mais aberta; ferido, a lanterna rachada e apagando aos soluços, uma presa a menos, os espinhos quebrados, a rachadura clara na casca e a baba escura que escorre da boca (`petDevoradorLive`). Calmo, a lanterna balança e solta uma faísca de vez em quando, e o brilho dela acende a casca por cima e o chão embaixo |
  | O sumir | ele apaga a lanterna (`o.atk` 3 é a pose escondida: boca fechada, baixo, a lanterna só uma brasa fria) e a casca fica quase da cor do fundo: o corpo escurece em 0,3 s e volta no fim (`petDevoradorHide`, `petSombraSunk` para o tempo). Não afunda no chão como a Sombra |
  | O comer | antes e depois da hora, `o.atk` 1 e 2: erguido de boca aberta e a boca que fecha. Em quem caiu, o chão do Abismo se abre (a elipse escura), os dentes sobem em volta e se inclinam para dentro; o brilho de quem caiu corre em arco até a lanterna, que incha, e a cura sobe (`petDevoradorCome`, que a `petSombraComeAt` chama para os dois). É outra coisa que a mão da Sombra: dentes que fecham, e não um punho |
  | O evento | antes da hora, os dentes de cima e de baixo aparecem nas bordas da cena; na hora, a boca fecha de verdade: duas mandíbulas de sombra, com dentes que se cruzam, cobrem quase toda a cena (um escuro leve fica na fresta) e abrem de novo, e dentro só a lanterna dele continua acesa (`petDevoradorJaws`, `petDevoradorDark`, `petDevoradorBreath`). A Sombra respira a luz e o escuro desce; o Devorador fecha a boca. O bichinho cego tem a faixa de sombra nos olhos, como o da Sombra |
  | A queda | o clarão, a lanterna falha e apaga, a casca afunda no chão do Abismo (recortada no chão, com a mancha escura em volta) e sobe o escuro; fica a mandíbula pálida de boca aberta, com os dentes para cima e a presa grande, e ao lado a brasa da lanterna, que de vez em quando quase apaga: a Boca, a relíquia (`petDevoradorFall`, `petDevoradorJaw`). Com "reduzir movimento", a mandíbula direto |
  | As medidas | na defesa, até 28 px acima do pé (6 de folga até a barra) e de 4 a 52 na tela de 56; no evento, 57 px. A miniatura é desenhada à mão em 24 colunas (`PET_DEVORADOR_MINI`): o corpo de placas, a boca de dentes e a lanterna na haste |
  | O escuro, a boca e a fome (a luta solta) | desde 09/12/2026, na luta contra ele gigante (o evento, o covil, a Rainha e a Reunião) o escuro dele continua e ganha a mordida (o dono: "aquele poder era legal e bem único dele, não gosto da ideia de remover"). A isca sai da lanterna e para em cima de quem ele escolheu, a boca dele fecha sobre a cena inteira (os dentes nas bordas, o escuro, só a lanterna e a luz da isca acesas), a cabeça dele (a casca de placas, a mandíbula pálida, os dentes e a lanterna na haste) abre em volta de quem ele escolheu e fecha, e ele segue sumido, com a lanterna apagada, até o fim do escuro. Quem foi mordido leva a fome: a boquinha dele presa na ponta da vida, que come a cura quando ela sobe. Na luta solta ele não come mais quem cai (é da Sombra); o comer quem cai fica na defesa do caminho. As regras estão na seção 8, "O escuro, a boca e a fome do Devorador na luta solta" |
  | A fonte | o pescador-abissal de verdade: a *esca* na ponta do *ilício* (um raio da nadadeira dorsal que virou haste), acesa por bactérias, e os da família que andam sobre as nadadeiras (o [Smithsonian, sobre as bactérias que acendem a esca](https://ocean.si.edu/ocean-life/fish/meet-tiny-bacteria-give-anglerfishes-their-spooky-glow); a [Wikipédia, sobre o grupo](https://en.wikipedia.org/wiki/Anglerfish)). Tirou-se só a ideia (a haste com a luz); a lanterna de âmbar, a casca de placas e a boca do chão são dele. A luz de verdade é azul-esverdeada: o âmbar é decisão de gosto (a cor de uma janela de casa, que atrai quem está perdido, e que o separa dos cogumelos verde-água do Abismo) |
- **A Rainha das Doze, a mãe dos chefões** (23/11/2026; o dono: "uma arte única, pra cada uma das formas dele", "tipo
  uma quimera com partes de vários chefões"). A lore está em `docs/bichinho-lore/chefoes/rainha-das-doze.md`, com a
  tabela "De onde sai cada parte do desenho". A referência de tom que o dono deu foi a mãe de monstros de várias cabeças
  dos mitos; nada de nome, desenho ou personagem de outro jogo. O desenho é `petQueen`, pintado pelo `petSculpt` numa tela
  só (`petQueenCv`), e vale no lugar do chefão da forma quando `scene.boss.queen` existe. As regras dela:
  | O quê | Como |
  |---|---|
  | A silhueta | a serpente enrolada no chão em duas voltas (a de baixo maior) com a ponta da cauda saindo para trás, o tronco em pé com os dois braços de garra apoiados na frente e o leque de pescoços saindo do peito: o dela, o mais alto, com a coroa, o da cabeça da frente, comprido e para a frente, e dois atrás, menores. A coroa e a cabeça da frente se leem em preto, de longe |
  | A cor | o corpo em vinho-escuro (`PET_QUEEN.Q`: a sombra para o roxo, a luz para o coral), que não é a cor de elemento nenhum nem a de nenhum filho, com o contorno de cima aceso em coral (separa ela do fundo escuro da Gruta e do Abismo). As escamas em meia-lua esparsas só no meio-tom |
  | O que é dela | as três relíquias lendárias estão no corpo: as escamas de nácar no peito (a Escama), as garras com a ponta clara (a Garra) e o terceiro olho de âmbar no meio do aro da coroa (o Olho). A coroa tem doze pontas (sete à vista), cada uma com a joia de um filho (`PET_QUEEN.GEM`), e os pescoços dela e da cabeça da frente levam um aro de ouro |
  | As cabeças | onze, uma por chefão com elemento (`PET_QUEEN_HEADS`), cada uma com a rampa e o traço dele: o chifre de obsidiana e a boca acesa do Dragão, o manto e o olho de pupila deitada do Kraken, a copa e a barba de musgo do Ent, a crista de raio e o bico da Ave-trovão, os olhos e os dentes da Sombra, a coroa de folhas e o papo do Sapo-rei, a tromba, a presa e o gelo do Mamute, a coroa da tumba e a pinça do Escorpião, as orelhas de pena e a juba índigo do Grifo, a lanterna e a mandíbula pálida do Devorador e o bloco de pedra com os olhos e a runa acesos do Golem. A da frente tem 1,45 vez o tamanho; as de trás, 0,85, um tom mais escuras. Bravas, os olhos da cabeça da frente ficam como os do chefão bravo (o branco, o vermelho, as runas quentes); o Kraken e o Ent mudam de cor como eles |
  | As fases | a fase é a cabeça: a do chamado na fase de agora vem na frente (`queen.heads`, as três do chamado, que o servidor manda; sem a lista, as duas seguintes da roda). Atrás, a que já lutou fica caída, com o olho fechado e o fogo apagado, e a que espera fica em pé: a silhueta conta quantas faltam. O olho dela também conta: calma, fechado; furiosa, aberto em ouro; ferida, meio fechado, e a cabeça da frente mais baixa |
  | A troca | quando a fase muda na frente de quem olha, o clarão branco no corpo e o anel do elemento que abre em volta da cabeça nova (`PET.evQueenSwap`) |
  | A imunidade | a bolha na cor do elemento em volta da cabeça da frente enquanto `queen.immune` existe (`petQueenShield`, o mesmo anel em degraus da bolha do protegido), com o brilho que corre pelo alto. O golpe desse elemento (`kind` 10) voa até a cabeça e bate na bolha, no lado virado para quem bateu (`petQueenShieldAt`, `petSealTink`) |
  | Na luta solta | desde 07/12/2026 ela luta solta como a forma da fase (o papel, o golpe, o momento e a defesa do chefão dela): o desenho dela anda no campo no lugar do sprite do filho. As regras estão na seção 8, "A Rainha das Doze na luta solta"; o poder de 6 em 6 s, logo abaixo, só vale na reprise antiga do cerco |
  | O poder dela (o cerco) | a cada 6 s, o poder do elemento da cabeça da frente (`petQueenArcane`, das mordidas do monstrinho -1 da reprise): na antecipação, a bola do elemento cresce na boca e as faíscas correm para ela (0,6 s); no impacto, o raio da boca até quem provoca e o poder grande do elemento nele (`petPowerFx`, em 0,55); nos outros, a onda fraca no chão. Fora da sobrevivência, o número do golpe sobe no tanque. O ataque da forma (o sopro, a tinta, o pisão) sai da boca dela, com o desenho genérico: o próprio de cada chefão sai do corpo dele |
  | As medidas | no evento, o pé dois pixels abaixo do dos outros chefões e o mesmo `z` (2 a partir de 240 de largura, 1,7 abaixo): 52 unidades de largura (104 px), mais larga que qualquer chefão de evento, e 33 de altura, com a coroa encostando no alto da cena. Mais alta não cabe: a cena tem 108 de altura e o fundo dela é o chão do campo |
  | O retrato | `petQueenImg`: 96×44 em 3 vezes no covil (2 vezes abaixo de 360 px), com a cabeça do Dragão na frente; 64×32 em 2 vezes no cartão do chefão, com a cabeça da fase. As relíquias lendárias são ícones de 12×12 como as outras (`PET_RELIC_ART`): a escama de nácar com as placas, a garra com o aro de ouro e o olho de âmbar |
- **A linguagem das formas por elemento** (**proposta**, a conferir com o dono antes de refazer o que existe): brasa com
  pontas e chamas (triângulos), maré redonda e em onda, folha orgânica e em folha, raio em ziguezague, sombra em fiapos
  e vazada, rocha em blocos e facetas. Já é assim nos enfeites (`_ornament`) e nos poderes (`PET_POWER_FX`).

## 3. Personagens e expressões

- **As poses do bichinho** (`petart.POSES`): parado, piscando, feliz, comendo, dormindo, bravo, triste, olhando,
  andando, atacando, defendendo e machucado. As de dois quadros ficam em `TWO`.
- **A emoção fica nos olhos, na boca e na pose,** não no texto: em 24×24 cabe pouca coisa, então um detalhe forte vale
  mais que cinco fracos. O olho tem o claro em volta (sem ele, o olho escuro some no corpo escuro).
- **O balão** (`PET_GLYPHS`) diz o que ele quer ou sente em desenho (o coração, a nota, a gota, a veia, a comida), e a
  frase fica embaixo da cena.
- **Os personagens do mundo** (os barraqueiros da feira, a curandeira) seguem a mesma luz, o mesmo contorno e o mesmo
  tamanho de pixel dos bichinhos. A roupa e o cabelo se separam da pele pela cor.
- **O treinador do campo, o Professor Apito** (19/11/2026, `petCoach`, `PET_COACH`, `PET_FIGURES`; a lore em
  `docs/bichinho-lore/personagens/professor-apito.md`): de pé, uns 13×26 a partir do pé, no
  tamanho do bichinho adulto; o boné vermelho com a aba, o agasalho azul com a faixa branca na cintura, o apito amarelo
  no cordão e os tênis brancos (o boné e o agasalho são as duas cores dos lados da arena, onde ele lutou). No ataque, segura na frente o saco acolchoado de lona, com as costuras e o alvo
  vermelho, que pisca claro quando leva o golpe (o primeiro décimo de segundo); na defesa, joga as bolas de treino
  (`PET_SHOT_FX.bola`, em arco, com a costura girando; `PET_HIT_FX.bola`, a poeirinha). Apanhando, recua um pixel e
  aperta os olhos; jogando, vai um pixel para a frente; andando, uma perna sobe de cada vez. Quando ele vira, só vira o
  que tem lado (a aba, os olhos, o cabelo de trás, o braço da frente e o que segura): a luz continua de cima e da
  esquerda. Figura nova na reprise entra em `PET_FIGURES` (o desenho, o alto e a sombra).

## 4. Os lugares (o ambiente)

- **A ordem de pintar a cena** (`petDraw`): o chão parado (`petGround`, com o fundo, as manchas, o caminho e a
  plataforma) → as coisas e os bichinhos, do fundo para a frente, pelo pé (y), cada bichinho com a luz dele no chão
  antes do desenho → a moldura da frente (`petFront`) → o tempo (`PET_WEATHER_FX`) → o escuro (a noite, o lugar e o
  tempo que escurece, `PET_WEATHER_DARK`), com o furo da luz de cada bichinho (`petDark`) → a luz do que brilha
  (`petGlow`).
- **Cada lugar tem o seu:** o chão (`PET_SCENES[].ground`, `PET_FLOORS`), o fundo (`PET_BACKDROPS`), a pedra
  (`PET_ROCKS`), a plataforma (`PET_PLATFORMS`), a frente (`PET_V2`), as coisas de cada fileira e a vida do lugar
  (`PET_LIFE`: as borboletas, as folhas, a neve, as brasas).
- **O jogo vem antes do enfeite:** o caminho da defesa fica livre (`petNearRoad`), a plataforma do meio também, e o
  fundo fica atrás das pílulas do topo, que são escuras para continuar legíveis. O fundo dá profundidade sem roubar a
  leitura da frente: menos contraste e menos saturação atrás.
- **As coisas que mexem** ficam em `PET_LIVE` (desenhadas a cada quadro). As paradas são pintadas uma vez numa tela
  pequena (`petPropCanvas`) e depois só copiadas. A cena roda a 8 quadros por segundo no celular.
- **Variedade sem repetição visível:** a mesma coisa sai com variação (`r`, a semente da posição), e a fileira do fundo
  sorteia entre várias.
- **O sistema mora no mundo** (o dono, 18/11/2026: derivar numa incubadora do rancho, com a reação de quem está lá, e
  a barraca do ferreiro que cresce com o nível, porque hoje "só a Hud tem mais itens mas não reflete visualmente").
  Cada sistema novo do bichinho ganha um lugar e um objeto no mapa, e não só um painel:
  - **O objeto é o botão:** tocar nele abre o painel, como já fazem o baú do rancho e as barracas da feira. O painel
    continua como atalho e é o que o leitor de tela lê.
  - **A ação acontece na cena:** uma animação curta (de 2 a 4 segundos) com antecipação, impacto e dissipação. Com
    "reduzir movimento", aparece direto o resultado.
  - **Quem está lá reage:** o bichinho, os moradores e os vizinhos olham, chegam perto ou comemoram, numa pose de um ou
    dois quadros.
  - **O progresso muda o desenho:** cada nível ou marco acrescenta algo que se vê. Com 10 níveis, um degrau visível a
    cada dois ou três basta. O desenho de cada degrau é pintado uma vez (`petPropCanvas`, com o nível na chave).
  - **Ele substitui um enfeite, não soma:** o objeto entra no lugar de uma coisa do cenário, e o caminho e a
    plataforma ficam livres.
- **O rancho, a casa** (20/11/2026; o dono: "Dá uma repaginada no rancho, olha item a item e o cenário"). A lore, o
  ponto inicial e as âncoras estão em `docs/bichinho-lore/lugares/rancho.md`: a clareira no fim de tarde, que é de alguém
  e tem de parecer usada e cuidada, com o meio livre para quem anda. Antes, os 23 itens eram figuras chapadas (a maioria
  sem o contorno de baixo, sem material e sem a sombra no chão), com tamanhos sem lógica (a bola de 9 px, o forno que
  parecia uma abóbora, o para-raios de 1 px), e a cabana, a casinha, o poço e a caixa de correio não tinham luz nem
  contorno seletivo; o chão era só grama, com pontinhos pretos (as pedrinhas escuras do chão) e sem lugar para onde ir.
  As regras:
  - **Os materiais são rampas de cinco tons** (`PET_RC`: madeira, tábua clara, palha, pano, barro, pedra, ferro, folha,
    telha, água, ouro, roxo, terra, fogo, verde-água, nuvem e azinhavre), do contorno ao claro, com a sombra puxando
    para o roxo e a luz para o quente. Todo item e toda coisa fixa do rancho usam elas, e a cor de um item vem do
    material dele (a cama é palha, a rede é lona, o forno é barro, o balanço é madeira), nunca de uma cor solta.
  - **As quatro ferramentas** (`petRcBox`, `petRcShade`, `petRcLine`, `petRcGlow`): a caixa em três quartos (o contorno
    escuro embaixo e à direita, o do lado da luz num tom mais claro, a quina acesa, o tampo claro), a sombra de contato (o
    disco escuro e translúcido, que cai um pouco para a direita), a linha em degraus limpos e a luz que o item solta no
    chão (a elipse translúcida em duas camadas, de borda seca). Para o volume redondo, as de sempre (`petBlob`, `petVol`).
  - **O tamanho vai com a raridade** (a tabela das medidas): o comum é a coisa de roça (a cama, o cocho, a bola, o forninho,
    de 12 a 16 px), e o lendário é o monumento (a fonte da juventude e o observatório, até 27). A tela do painel passou de
    28 para 32, e mostrada em 64 px (2 vezes, inteiro; a de 56 px era 1,75 vez e dava pixels de tamanhos diferentes).
  - **Cada item tem uma silhueta que se lê em preto e um traço de ação** (o fogo que dança em três línguas, a água
    que cai da fonte em arco, o balanço que vai e vem, o peixe que nada, a nota que sobe da caixa de música, a gota de
    ouro que pulsa na fonte da juventude, o raio que cai no para-raios). Quem mexe tem de 2 a 4 quadros e para com
    "reduzir movimento" (o `t` nulo é o quadro parado).
  - **O cenário:** a cabana maior, de tora, com a base de pedra, a janela acesa e a chaminé que solta fumaça
    (`PET_LIVE`); a casinha dele no mesmo estilo; o poço com o musgo e o telhado de telhas; a caixa de correio com a carta;
    a cerca com a tampa clara; o laguinho com a vitória-régia, os juncos e as pedras da beira. O chão ganhou as
    manchas de luz e de sombra das copas, a trilha de terra que sai da porta e vai até o poço (`petDirtPath`; as coisas
    soltas do chão não nascem em cima dela) e as pedrinhas claras, no lugar das escuras. O meio da cena segue livre.
  - **A horta do chão não repete o item Horta:** a do chão é o canteiro de abóboras, repolhos e alfaces (as formas
    redondas, laranja e verde-clara), e o item é a caixa elevada, com o tomate no tutor e o girassol (as formas altas).
  - **O que mudou de lugar** (a cena mudou de largura, e a cabana ficou maior): a cabana foi de 20% para 17%, o baú de 32%
    para 33%, a casinha de 44% para 45% e a caixa de correio de 10% para 13,5% (fora da árvore). O clique do baú
    (`PET_CHEST_AT`) acompanha. Os lugares dos itens (`PET_DECOR_SLOTS`) ficaram.
  - **A conferência:** a vitrine do rancho (`--parte rancho`) e a cena com os seis lugares cheios (parada e em quadros),
    a caixa de cada item (nenhum passa de ±15 de largura e 31 de altura, medida em 12 quadros) e a aba no celular. Os
    itens se medem pelo que o painel mostra: o bichinho olha a lista no celular, e é lá que o item tem de se ler.
  - **A v3, a esculpida** (20/11/2026; o dono: "ainda continua com aspecto muito geométrico"): nada de retângulo nem
    elipse chapada. O escultor (`petRcSculptor`) junta volumes (a bola de borda ondulada, o tubo, a caixa de quina gasta, as
    folhas em cachos) num mapa de peça e de luz, e a luz de cada pixel vem da inclinação dele (de cima, da esquerda e de
    frente). O material dá a textura (o veio, o fio da palha, o tijolo, a pedra), o contorno é seletivo e as rampas têm 6
    tons. O parado é esculpido uma vez (`petRcSprite`, em cache) e o que mexe vai por cima. O chão (`petRcGround`: grama em
    manchas de ruído suave, tufos em cachos, terreiro e trilha de beira viva), a mata do fundo (`petRcBackdrop`) e a
    moldura da frente (`petRcFront`) seguem a mesma regra, e as rampas novas são `PET_RC_GRASS` e `PET_RC_HOLE`.
  - **O que fica para depois:** as coisas de uso geral do cenário (a árvore, o arbusto, o cogumelo, as flores, o feno)
    seguem no desenho de antes, porque servem a outros lugares; a janela da cabana não acende de noite; e os itens não
    têm a sombra comprida do fim de tarde.
- **A feira que cresce** (18/11/2026, o dono: "fazer uma versão mais elaborada da loja da feira pra cada lvl, pra ela
  ir evoluindo visualmente conforme sobe lvl"). As quatro barracas têm um desenho por nível (de 1 a 10,
  `petshop`; o servidor manda em `scene.stalls`), e o nível 10 é outra barraca perto do 1. O ateliê entrou em
  24/11/2026 (o dono: "O ateliê tá com arte diferente pra lvl mais altos? Semelhante as outras lojas?" e, na proposta
  do desenho, "Sim"); a lore dele e dela está em `docs/bichinho-lore/personagens/mestra-agulha.md`. As regras:
  - **Cada nível acrescenta uma coisa que se vê, e o que o nível abre aparece na barraca.** A parte comum sobe em
    degraus: o caixote ou o cesto do lado (2), o toldo maior, mais largo e mais alto, com a sanefa na segunda cor (3), o
    fundo de tábuas com a prateleira dos dois lados de quem atende (4), a placa nova, maior e com moldura na cor da
    barraca (5), os postes grossos e as lanternas nos cantos (6), os postes pintados com o pé e o anel de ouro e a
    segunda prateleira (7), o tapete na frente e os vasos nos cantos do balcão (8), o telhado de telhas na cor da
    barraca, com a cumeeira e a terceira prateleira (9), e o ouro: a cumeeira, as pontas, a moldura da placa com a
    joia e as lanternas (10). O que cada uma abre:
    | Barraca | O que aparece |
    |---|---|
    | quitanda | os caixotes de maçã (2), de laranja (3) e de folhas (4), a vitrine de vidro com as seis comidas raras, uma de cada elemento (5), os tomates (6), o bolo de festa com a vela acesa (8) e a abóbora no alto da pilha (9) |
    | boticário | o cesto de ervas (2), o vidro grande do remédio forte, com a cruz (3), o frasco redondo do tônico, com a bolha que sobe (5), o açaí na tigela (6, e a segunda no 9) e o alambique de cobre do lado (7) |
    | ateliê | o cesto de novelos de lã, de bolas rosa, azul e amarela (2), o baú de 80 lugares, de cintas de ferro e fita rosa (3), as caixas de chapéu empilhadas sobre o cesto e, nas prateleiras, os carretéis de linha e os potes de tinta (4), a cartola debaixo da redoma de vidro e o baú de 100 lugares, maior, de tampa redonda e fechadura de ouro (5), o manequim de costura, de vestido rosa e cinto azul (6), o espelho de moldura dourada pendurado no poste, com o brilho que passa, e o baú de 120, de vinho e prata (7), o manequim de chapéu e com a renda na barra, e as rosas nos vasos (8), o pó de estrela do rastro e o baú de 140, de veludo roxo (9; de ouro no 10, com o manequim e o baú dourados). O baú da barraca é sempre o maior que ela já vende, nas cores do ícone dele (`petStallChest`, `PET_CHEST_ART`). A cartola e as caixas de chapéu ficaram mesmo depois que o chapéu saiu da loja (03/12/2026): são o ofício da costureira, não a vitrine |
    | ferreiro | o escudo encostado (2), a fornalha de pedra com a chaminé que solta fumaça e a bigorna de verdade no toco (3, a encomenda), as espadas de lâmina roxa na parede (4 e 6, mais épicos), a bandeja das pedras de cada elemento (5, a encomenda com a pedra), o fole (6), a pedra de proteção lapidada na almofada, que pisca (7), e o baú da aposta no pano verde, com o "?" de ouro (8; a tampa de ouro no 9 e o brilho em volta no 10, a chance de lendário) |
  - **O que a cena deixa ver:** em 320 px sobram 30 px entre uma barraca e a outra, a pílula do nome cobre a frente do
    balcão (nada de desenho ali), as pílulas do topo cobrem as 16 primeiras linhas e a moldura de mato esconde uns 7 px
    de cada beira. Por isso o crescimento vai para dentro (o fundo, as prateleiras, o balcão) e para cima até o pé
    menos 44, e o ferreiro, que cresce para o lado (a fornalha), fica no meio da fileira da frente (em 24/11/2026 foi de .62 para .58, para a fornalha não cobrir o cesto e as
    caixas do ateliê em 320 px); o ateliê foi para a beira (`PET_STALL_AT`) e o desenho dele não passa de x + 21, por
    causa do mato. As barracas de trás desceram 4 px (58 e 66) para a placa sair de baixo
    das pílulas.
  - **O que não deu certo:** as listras do toldo abrindo em leque (como as tendas do fundo) viraram diagonais tortas
    em 3 vezes; ficaram em pé, de 3 px (a do nível 1 é de 2). As telhas desencontradas a cada linha viraram xadrez;
    ficaram em fileiras de três linhas (a luz, o meio e a sombra), com a junta a cada 4. As bandeirinhas na sanefa e as
    bananas e as ervas penduradas dentro da barraca brigavam com as prateleiras e viravam chuvisco: saíram. O "?" da
    aposta flutuando não se lia; foi para a frente do baú.
  - **Pintado uma vez:** cada barraca e nível tem três camadas paradas (`petStallLayer`: o fundo, atrás de quem atende,
    a frente e a placa), e só anda o que mexe (`petStallLive`: quem atende, o fogo e a fumaça, a bolha, a vela, o
    brilho da pedra e o do baú). De noite, a fornalha e as lanternas ganham o halo (`petGlow`).
  - **A obra** (`petStallBuild`, 30 quadros a 8 por segundo, 3,75 s): o andaime sobe em volta e a placa velha sai
    (0–5), as marteladas com a faísca levantam a barraca nova de baixo para cima, na linha da obra (6–17), o andaime
    desce e quem atende estica o braço enquanto a placa nova desce (18–22), e a festa: os braços para cima, os olhos
    fechados de rir, os confetes nas cores da barraca e as estrelas (23–29). Toca no alto do diálogo logo depois de
    investir (`petStallHead`) e na cena quando o diálogo fecha (até lá, a barraca espera no nível de antes); quem está
    parado na feira vira para a barraca e comemora junto na festa (`petStallLook`). Com "reduzir movimento", a barraca
    nova aparece direto.
  - **No diálogo,** a barraca do nível dela em 2 vezes (`petStallImg`, 56×50 em 112×100; eram 52×50 até o manequim do
    ateliê, que sai 26 px para a esquerda). Antes era 48×46 em 72×69, uma escala quebrada (1,5 vez).
- **O herói se lê em todo lugar** (18/11/2026; a conferência achou que o bichinho sumia no escuro e atrás das coisas).
  O seu é o ponto da cena que o olho acha primeiro, em todo lugar, de dia e de noite, sem mudar a cara do lugar:
  - **A luz dele no escuro:** cada bichinho leva uma luz quente (`petLamp`): o chão em volta dele clareia, atrás dele,
    em três degraus de elipse (`PET_LAMP`), e o escuro da cena tem um furo nos mesmos degraus em volta dele
    (`PET_LAMP_HOLE`, `petDark`), para o escuro não cobrir o desenho dele. A luz é cheia de noite; de dia, ela cresce
    com o escuro do lugar (`PET_LAMP_DAY`: a Gruta e o Abismo têm luz, o Rancho não) e com o tempo que escurece (a
    tempestade). No chão claro (a neve, a areia) ele já se destaca, e a luz somada vira mancha: ela cai até um terço
    (`petLampFloor`, pela claridade do chão). O dos outros leva a luz menor.
  - **O que passa na frente fica translúcido:** a coisa do cenário (ou a moldura da frente) que cobre mais de 12% do
    seu fica com 45% de opacidade, inteira, enquanto cobre (`petCovers`, `PET_SEE_THROUGH`, `PET_SEE_ALPHA`). Inteira e
    de uma vez, nunca um recorte nem um degradê em volta dele. Só o seu ganha isso.
  - **O que não se fez, e por quê:** a luz de recorte (o contorno claro no escuro) foi testada e saiu: ela clareia o
    contorno justo onde a luz dele clareou o chão, e os dois se confundem. Escurecer ou tirar a saturação do chão
    mudaria a cara dos lugares, e a medida mostrou que de dia, nos lugares claros, ele já se lê bem.
  - **O padrão** (medido por `scripts/bichinho_leitura.py`, seção 9, sem a borda do pé, que assenta na sombra de
    contato): em todo lugar e com todo elemento, a borda que se funde com o fundo fica em até 10% de dia e 12% de noite
    (a média dos 16 pontos do chão, com o tempo de cada lugar), e nenhum ponto deixa mais de um quarto dele coberto. O
    que sobra no pior caso (o de Rocha no Abismo, de noite) é a ponta da orelha de 1 pixel, sem corpo atrás. Lugar novo,
    chão novo, tempo novo ou mudança no escuro passa por essa medida. A luz fica a 15 px do alto do quadro dele
    (`PET_LAMP_Y`): pôr no meio do corpo pela altura de cada um saiu pior com o golem e o filhote.

- **As salas da expedição** (20/11/2026; o dono: "quando clicar na área do mapa que o morador foi fazer expedição muda a
  tela do jogo e mostra o monstrinho na expedição; [...] trabalhar bem nos detalhes, não podemos cair a qualidade"; a lore
  da Trilha da mata, das Ruínas antigas e da Ilha distante em `docs/bichinho-lore/lugares/`). A viagem é uma fila de
  salas, uma a cada meia hora (a regra, `pet.trip_plan`), e cada sala é uma tela parada, como no Pitfall: ele entra pela
  esquerda, atravessa a peça da sala e sai pela direita, e a tela corta seco para a próxima. Do Pitfall vem só a
  estrutura (as salas que viram de tela, uma peça por sala); a câmera continua a das cenas, em três quartos, e nada do
  emblema dele entra (jacaré, poço de piche, escorpião, barra de ouro). As regras:
  | O quê | Como |
  |---|---|
  | A composição | o fundo do destino na faixa de cima (27 linhas), o caminho de lado a lado na linha 72 (`PET_TRIP_PY`), a fileira de trás com o pé entre 37 e 51 e a da frente entre 91 e 104, e a peça da sala no meio. As coisas pequenas (a flor, o tufo, a concha) são pintadas no chão, fora do caminho e da peça |
  | A peça | tem pelo menos um quarto da largura da cena no celular (40 a 60 px numa sala de 127 a 214) e fica no meio dela: em 0,5, 0,56 ou 0,45 da largura, conforme a variante (0 a 2), que também vira o lado dela (`R.d`) e troca um detalhe (os cogumelos no tronco, a ponta da verga quebrada, a rachadura na carta do guardião) |
  | O que atravessa e o que fica atrás | os obstáculos atravessam o caminho (o tronco, o riacho, a grota, a ponte, a coluna caída, a poça da maré, os caranguejos) e o resto fica atrás dele, de frente para a câmera (a placa, o portal, a cripta, o guardião, a fogueira). Um portal atravessado num caminho de lado a lado, em três quartos, se vê de perfil e vira um risco: por isso ele fica atrás do caminho, e ele para na frente dele |
  | A profundidade | a peça que atravessa o caminho é cortada na linha do pé (`petTripSplit`): a metade de trás fica atrás dele, e a da frente, na frente. O que fica na frente e o cobre mais de 12% fica translúcido, como nas cenas (`petMaskCovers`), menos o que esconde de propósito (o tronco oco, a toca: `solid`) |
  | O chão de cada destino | a Trilha é o Bosque (a floresta no fundo, a terra batida, as folhas secas); as Ruínas têm o chão novo, a grama rala verde-oliva com as lajes velhas aparecendo, o caminho de lajes e o fundo novo do platô (`PET_BACKDROPS.plato`: as mesas de pedra lilás lá longe e a encosta de perto com os arcos quebrados no alto); a Ilha é a areia da Praia com o mar na faixa de cima (`beira`); e o mar aberto é um chão inteiro de água (`petTripOpenSea`), com a ilha no horizonte, maior a cada sala do mar |
  | A pedra das ruínas | o creme quente das colunas do mapa, com a sombra puxando para o roxo (`PET_TRIP_STONE`), e a carta entalhada (`petTripCard`: os cantos redondos, a moldura, a janela da arte e a caixa do texto, fundas, com a sombra em cima e à esquerda) como a marca delas: na estela (`PET_PROPS.estela`), em cima do portal, em cima da porta da cripta e no escudo do guardião. O lendário que passa pelo portal faz a carta da verga brilhar (a lore) |
  | O barco | o barquinho de vela listrada da Praia, do tamanho de levar um bichinho (34 px): atrás dele, o mastro, a vela e o fundo do casco; na frente, o costado, que cobre os pés (sem recorte). Ele balança com o mar (1 px; nas ondas grandes, 3) e, na noite, leva a lanterna acesa |
  | A noite | as salas escurecem de noite como as cenas, com a luz dele no chão e o furo no escuro (`petLamp`, `petDark`); a noite no mar é sempre noite, e a fogueira tem a luz dela. O que brilha (o fogo, a lanterna, o cristal) ganha o halo em degraus (`petTripGlow`) |
  | Pintada uma vez | o chão (com o fundo, o caminho e a peça no chão) e cada parte de pé são telas guardadas por destino, tipo, variante e largura (`PET_TRIP_CV`); por quadro, só se copiam, e só anda o que mexe (a água do riacho, o cipó, as abelhas, o fogo, os caranguejos, as gaivotas, o tablado da ponte que desce onde ele pisa) |
  As salas de cada destino (os tipos são do servidor, `pet.TRIP_ROOMS`; o desenho é `PET_TRIP_ROOMS`):
  | Destino | As salas, e o que ele faz em cada uma |
  |---|---|
  | Trilha da mata | a placa da entrada, com a cerca e a porteira aberta (ele lê); o tronco do temporal, na diagonal, com a raiz arrancada (pula); o riacho com as pedras de pisar (pula de pedra em pedra); a grota, com a árvore torta e o cipó (atravessa balançando, a única sala com cipó); a amoreira (passa embaixo); a toca na raiz grande, que faz o arco por cima do caminho; a clareira, com o círculo de sol e os raios; o tronco oco, com a colmeia (entra de um lado e sai do outro) |
  | Ruínas antigas | a escada da encosta (o platô em cima, com o muro de arrimo e a escada de lado; ele sobe degrau por degrau, e a sala de cima fica 12 px mais alta); a ponte de corda sobre a fenda; a calçada das colunas (as da frente na frente dele); a coluna caída em tambores (sobe e desce); o portal com a carta; a cripta no monte, com a porta e a carta em cima; o pátio da figueira, com o muro e as raízes; o guardião de pedra, de capuz, com a carta-escudo |
  | Ilha distante | o píer da Praia (anda no píer e entra no barco); o mar aberto (as gaivotas; nas variantes, os peixes ou o tronco boiando); as ondas grandes; o rochedo das gaivotas; a noite no mar (dorme no barco); a chegada (pula do barco na areia); o coqueiral (o coqueiro da frente deita por cima do caminho); as pedras dos caranguejos; a gruta da maré, com a poça; a fogueira; a praia de conchas, com a vieira grande; o cristal na pedra; o ninho com o ovo |
  - **O acontecimento usa a sala dele e as poses que existem:** o guloso come (a amora, o figo, o coco na boca, mordido a cada passo), o curioso entra na toca, na cripta ou na gruta (some e volta com o "!"), o dorminhoco dorme (no tronco oco, encostado na coluna, do lado da fogueira), o carinhoso faz amizade com o bichinho selvagem do lugar (o Vagalume e a Mariposa do Bosque, a Tartaruga da Praia, de `PET_MON`, sem os olhos bravos), o valente encara o guardião (os olhos acendem e nada acontece) ou enfrenta o monstrinho do lugar (o Ouriço do Bosque, o Caranguejo da Praia, com o golpe e o acerto do elemento dele, `PET_SHOT_FX`, `PET_HIT_FX`), o disciplinado treina golpes e o sensível sua e dá meia-volta na grota, no guardião ou nos caranguejos, e fica longe deles (`fear`).
  - **A luta com o guardião** (23/11/2026, a sugestão #7 da caixa; a lore nas seções "O guardião" de
    `docs/bichinho-lore/lugares/ruinas-antigas.md` e `ilha-distante.md`). As salas da luta (`guard: true`) repetem a sala
    do guardião, e o que muda de uma para a outra é o quanto ele cedeu: na sala `j` de `m`, de `j/(m+1)` para
    `(j+1)/(m+1)` (`petTripGuardOf`), e na última, se passou, de uma vez. A conta com `m+1` deixa sempre um pedaço para o
    fim: quem passa vê a carta deitar (ou o caranguejo sumir) num golpe só, e quem não passa para a um passo disso.
    | O quê | Como |
    |---|---|
    | O golpe | três por sala (`petTripFight`), cada um em 9 quadros: a preparação (ele recua 1 px e olha), o golpe (a pose `attack`, 1 px para a frente) com o tranco de 1 px no guardião e o acerto do elemento dele (`PET_HIT_FX`) com as lascas, e a volta. Ninguém se machuca: o guardião não revida |
    | As Ruínas | o guardião não se mexe; a carta-escudo e as mãos são pintadas por quadro (`petTripGuardCard`, o corpo fica na tela guardada) e baixam até 10 px, com o manto aparecendo por cima. Passou: a carta escorrega e deita na frente do pedestal (a carta vista de cima, encurtada, com a moldura e a janela), com a poeira dos dois lados, e ele comemora (a estrela) e segue. O valente encara antes de bater (os olhos acendem, a veia) |
    | A Ilha | o Caranguejo das pedras (`petTripBigCrab`, 34×21): o casco do caranguejo da Praia em grande, com as cracas (é o das pedras), os olhos no talo virados para quem chega e a pinça grande erguida do lado do rosto (`PET_TRIP_CLAW`, 10×10, fechada e aberta: a cunha entre os dedos é o que faz ler pinça, e não um dedo apontando). Ele fica no meio do caminho e recua 20 px nas salas da luta; aberta antes do empurrão, fechada no golpe. Passou: anda de lado até a toca, no pé da pedra grande, e some nela; os caranguejos pequenos ficam na beira do caminho |
    | Quem não passa | na sala da luta que não é a última, ele fica na frente, suando, e não sai pela direita (a próxima sala é o guardião de novo); na sala de agora, continua batendo em ciclo (18 quadros). Na última sem passar, para na frente, parado, com a pose triste de vez em quando |
    | Quem passa rápido | a mesma sala com a carta caindo (ou o caranguejo indo para a toca) logo na primeira sala da luta, e a estrela: é o que a pessoa compara para escolher quem mandar |
    | O achado na sala da luta | fica antes do guardião (ele pega na ida), como o do sensível |
    | Reduzir movimento | sem reprise; na sala de agora, ele de pé na frente do guardião, com a carta (ou o caranguejo) onde a luta parou |
    O que não deu certo (os rascunhos de 23/11/2026): a pinça como um oval com dois dedos retos para a frente virou um
    dedo apontando (ficou a pinça erguida com a cunha); os olhos colados, com o contorno de cada um encostando no outro,
    viraram um óculos escuro (ficou um vão de 2 px entre eles); o caranguejo sumindo com a transparência em cada parte
    mostrava as pernas por dentro do casco (ele é pintado inteiro à parte e copiado translúcido); a carta deitada como uma
    laje lisa virou um degrau do pedestal (ficou a carta encurtada, com a janela e a caixa do texto).
  - **O que ele acha fica no caminho** (`PET_TRIP_FINDS`: a cápsula fechada, o chapéu de explorador, as pegadas, o cristal de memória, o ovo selvagem e, nas Ruínas, o pó de forja: o montinho de limalha com as faíscas em cima, como o ícone `po`; desenhados em 12×12 como as comidas): no chão, com o brilho, até ele pegar; ele olha, comemora, a coisa sobe por cima da cabeça e voa até a trouxinha. O cristal e o ovo são a peça da sala deles: o cristal preso na pedra, o ovo no ninho de gravetos. O ovo selvagem é creme com as pintas, sem a cor das cartas (ele nasce livre); o servidor não manda o desenho do `petart.egg` dele.
  - **O que não deu certo** (os rascunhos de 20/11/2026): a raiz arrancada em riscos finos virou um sol (ficou o torrão com as raízes grossas, `petTripTube`); os dois nós da árvore da toca, com a toca embaixo, viraram um rosto (ficou uma cicatriz de lado); a concha em espiral virou um porquinho rosado (ficou a vieira, o leque com as costelas); o primeiro platô, com as mesas claras e o ar por cima, virou uma fileira de dentes (as mesas ficaram lilás e mais escuras que o céu); as algas no pé da gruta em linha viraram um tracejado (ficaram em tufos); o guardião de capuz mais largo que os ombros virou uma lápide (o capuz estreitou e os ombros abriram); o tronco oco com os veios iguais virou um barril (as fendas ficaram de tamanhos diferentes).

- **O largo chanfrado da Praça** (02/12/2026). A pintura aprovada mede 1024 × 1536; a cena mostra os 960 px
  centrais. O atlas e o manifesto em `cardline/web/praca/largo/` guardam o recorte de cada peça, sua posição
  no quadro, a altura do pé e o ponto de aproximação. A rua, o piso do largo, a rosa e o canal ficam sob os atores.
  Banco, chafariz, árvores e os dois lados dos portões são ordenados pelos pés junto dos bichinhos e monstros.
  Em `petsquare.js`, a copa mexe em blocos (veja abaixo) e os frutos acompanham o cacho deles. A pedra da fonte
  fica firme enquanto os jatos formam anéis na bacia e a espuma desce pelo canal. A sombra projetada acompanha a copa.
  Folhas e pétalas caem das árvores, e as borboletas de dia e mariposas à noite voam entre os canteiros. A prova de oclusão usa o mesmo bichinho dos dois lados da bacia.
  Para beber e colher, os cinco corpos modulares mantêm o apoio no chão. A animação projeta o contato real
  da boca ou do punho no plano da cena, inclusive quando o personagem está virado para a esquerda. O ramo
  solta a fruta nesse quadro. No restante da ação ela acompanha a mão ou a boca de quem a segura.
  - **O recorte é por elemento, com o fundo no chão** (03/12/2026). O dono: "Precisa arrumar tudo, ser feito um recorte
    mais fino, elementos por elementos. Na parte inferior esquerda tem uma pedra balançando com vento... A árvore pode
    ser em blocos e cada um movimenta de forma adequada, precisa fazer um a um" (a referência foi um vídeo de outro jogo
    com a árvore em camadas: o tronco numa, cada cacho noutra; só a técnica, nada do desenho). As peças tinham saído de
    polígonos largos e levavam o muro, a pedra, o caminho, a casa e a grama, que balançavam junto e sumiam quando a peça
    ficava translúcida. As regras:
    - **A peça que mexe é só a planta (ou o pano).** O que era fundo vai para o chão, parado, ou para a peça que ele é,
      na mesma ordem: o muro de baixo volta para `muro-baixo-1` e `muro-baixo-2`; a pedra do canteiro da direita virou
      a peça `pedra-canteiro`, com o pé dela; a moita alta atrás do muro (`moita-muro`, pé 1330) se separou das folhas da
      frente. A cena parada fica igual à de antes (a diferença é só a da compressão), menos a sombra das copas, que agora
      cai também no fundo que antes era da peça (era um halo claro em volta de cada uma).
    - **A ferramenta é `scripts/praca_recorte.py`** (lê a pintura publicada em `REV` e grava o chão, o atlas e o
      manifesto com o nome pelo sha256). Cada peça tem a regra de cor do fundo (a grama tem o azul alto para o tom dela; a
      folha acesa é verde-limão, quase sem azul) e os polígonos à mão: `keep` (força planta), `drop` (força fundo),
      `zones` (um trecho com outra regra, como o muro atrás do tronco) e `cut` (dentro da planta, o que tem a cor do
      fundo). A copa clara da `arvore-media` e os canteiros têm a cor da grama: o contorno é à mão e encosta na linha
      escura da beira pelo GrabCut (`snap`). `--prova PASTA` grava, de cada peça, o corte sobre a grade, os polígonos e os
      blocos pintados.
    - **As árvores em blocos** (`parts` no manifesto: o retângulo no atlas, a posição e o vento como uma lista de
      `[pivô, inclinação, período, fase]` somados). Cada bloco leva o vento da árvore inteira (do pé dela) e o do cacho (do
      galho dele): a ponta de cima mexe mais, e o de baixo e o de perto do tronco, menos. Os blocos saem do divisor de
      águas pelo escuro entre os cachos, a partir de uma semente à mão por cacho, e o pedaço solto vai para o cacho mais
      perto. O tronco, os galhos (o marrom) e o musgo e o líquen do tronco (o polígono `still`) ficam parados na base. As
      árvores têm de 5 a 8 blocos; os canteiros, de 2 a 5 (a samambaia, as flores, as folhas); o estandarte, a vara parada
      e o pano.
    - **Sem buraco e sem emenda:** por baixo dos blocos fica a própria peça, escurecida por multiplicação (`#ab9c99`)
      onde eles estão. Quando um cacho anda, o vão mostra a sombra de dentro da copa (verde-escura no verde, rosa-escura
      na cerejeira), nunca o chão. A peça é montada num palco dela (a folga é o quanto o bloco pode andar) e entra de uma
      vez: translúcida, um bloco não aparece através do outro. Parada, é um desenho só (a peça inteira).
    - **A medida:** no vento mais forte, a ponta anda até uns 24 px da pintura (uns 5 da cena); a árvore inteira inclina
      `.035`, e o cacho 1,6 vez a inclinação da semente. A tabela `wind` do `petsquare.js` ficou só para a sombra da copa
      e para o pivô do empurrão de quem passa no canteiro.
    - **O que não deu certo:** a regra de cor sozinha comia a folha acesa (o verde-limão e a grama clara diferem pouco:
      os cachos claros ficaram à mão); o divisor de águas sem limite mandava pedaços de um cacho para o outro lado da copa
      (andavam 30 px); a caixa em volta da semente deixava emendas retas entre o bloco e a folha parada; o escurecido com
      tinta azul-petróleo virava cinza na cerejeira (passou a multiplicar).
    - **O que ficou:** o chão escondido embaixo das copas continua sendo a grama inventada da pintura (só aparece com a
      peça translúcida); sobram pontinhos de musgo da pedra no canteiro da direita e um fio de pedra na beira do
      estandarte; e os blocos são uma cópia comprimida à parte, então a cor deles muda poucos tons em relação à peça
      parada.
- **A Praça v5: as peças do dono (01/12/2026).** O dono mandou um zip com uma base de 928×1648 e 34 peças geradas por IA
  (`cardline_praca.zip`) e pediu: "trabalhe em cima dos itens enviado no zip, mas mantenha animação iluminação, quero as
  árvore mexendo, cada uma com seu padrão de movimento, quero matinhos mexendo quando personagem passa por ele. Quero menos
  estático o mapa". É a exceção pedida à regra do desenho em código: as peças moram em `cardline/web/praca/*.png`.
  - **O tratamento** (`scripts/praca_pecas.py`): as peças não têm grade de pixel (o pixel delas tem 1 a 2 px, borrado). Cada
    uma é reduzida por um divisor próprio (2 a 3,4) até o pixel dela virar o pixel da cena, com a cor média só dos pixels
    opacos. Depois a paleta é reduzida a 24 cores, sem pontilhado, e saem os pixels soltos e os fiapos do recorte. O
    divisor também acerta a proporção: no zip, o banco tinha quase o dobro do bichinho.
  - **A base do zip não entra:** feita para 928 de largura, na cena de 188×300 ela ficaria minúscula e granulada, ou
    cortada. O chão, o caminho e os muros continuam desenhados no código, porque acompanham a largura de cada celular e a
    defesa anda por eles. Do zip entram por cima as casinhas (lado a lado, uma virada), a rosa dos ventos e as peças.
  - **As árvores** (`petPracaTree`, `petPracaSlices`): o tronco fica parado (abaixo de `PET_PRACA_CROWN`) e a copa mexe.
    A primeira versão, em fatias de 2 linhas, parecia uma onda; a copa passou a andar inteira (veja a segunda rodada).
  - **Os matinhos que dobram** (`petPracaMato`, `petPracaPush`): a moita, as flores e o capim têm uma mola. Quem passa a
    menos de meia largura mais 7 px empurra para o lado contrário, e a mola passa do ponto na volta, então eles balançam
    até parar. Os pés vêm do quadro anterior (`PET.walk`: os bichinhos e os monstrinhos da defesa). O capim desenhado no
    código (`petPracaGrassLive`) também deita quando alguém passa.
  - **A vida por cima** (`petPracaPetals`): as pétalas da árvore rosa, as folhas da amarela e, de vez em quando, uma folha
    das outras; de dia, três borboletas (as asas fecham a cada batida) e a sombra de duas nuvens passando pelo chão; de
    noite, os vaga-lumes. A fonte tem gotas caindo da taça e o brilho na bacia; os lampiões, a chama que tremula; o pano
    do lampião com estandarte ondula em colunas.
  - **A segunda rodada (01/12/2026)**, depois do dono comparar com a base do zip: "essas partes claras do chão pareciam
    menos borrões e mais gramas com falhas, o trilho e o murro eram mais bem acabados. A feirinha e o quadro de aviso tá
    desproporcional... Movimento das árvores tá estranho parecendo em ondas e as sombras delas não tão em formato do
    objeto... precisa posicionar um ponto de luz em um canto (quando dia) e fazer a sombra de acordo".
    - **A grama** (`petPracaGround`) usa a paleta da grama do zip (`PET_PRACA_GRASS`, tirada da base em tons de 10 cores):
      manchas deitadas de seis tons, com a beira esfarrapada em cachos de 1 e 2 px, os tracinhos de folha de 2 px (claros
      no claro, escuros no escuro) e as falhas de terra (`PET_PRACA_DIRT`), com a grama entrando pela beira. Os limites
      dos tons saem dos percentis do ruído (a mediana do `petRcFbm` fica em .40, não em .50): o verde do meio é o mais
      comum. Ladrilhar a textura da base, espelhada, foi testado e virou caleidoscópio.
    - **O caminho** (`PET_ROAD_MATS.tijolo`) é desenhado mais largo (`hw: 8`, por onde se anda continua o meio): a borda de
      pedras grandes dos dois lados e o miolo em duas fileiras de tijolos desencontrados, a junta escura de 1 px e a beira
      de trás de cada pedra acesa (`PET_PRACA_BRICK`, o lilás com o topo bege do zip). Com 11 px de largura, a junta comia
      metade da pedra.
    - **O muro** (`petPracaWallRow`): blocos de 12 px desencontrados, o topo bege e a junta escura, nas cores do zip.
    - **A barraca e o mural** encolheram (o divisor de 2,7 e 3 para 3,7 e 4,4): eram maiores que as casas.
    - **As árvores mexem a copa inteira, como um bloco**, em pixel inteiro, e o tronco fica parado. Em fatias, a copa
      parecia uma onda. Os quatro jeitos (`PET_PRACA_SWAY`): o vento (vai e volta devagar), a brisa (inclina e volta, sem
      passar do meio), a rajada (quieta, e de vez em quando deita até 2 px) e o arrepio (parada, e de tempos em tempos um
      tremido rápido).
    - **O sol fica no canto de cima, à esquerda** (`PET_PRACA_SUN`), com um calor que some até o meio da cena. A sombra de
      cada peça é a silhueta dela deitada no chão (`petPracaShadows`): o pé fica no lugar e o alto vai para baixo e para a
      direita; o que é baixo (o mato, as pedras) deita uma sombra mais curta. Todas vão numa tela à parte e entram juntas,
      a 42%, para uma não escurecer a outra. De noite não há sombra do sol, e o chão guardado é refeito quando vira a noite.
  - **A luz da noite** continua igual: o escuro por cima e a luz da lanterna de cada lampião (achada nas peças: 29 e 32 px
    acima do pé), a da fonte e a dos pilares dos portões.
  - **Tudo para** com "reduzir movimento".
- **Os outros lugares no formato da Praça: o Bosque primeiro (04/12/2026).** O dono: "Vamos trabalhar nos outros mapas pra
  eles ficarem no mesmo formato da praça, por hora não precisa de redesign total visual, apenas uma mexida mais simples pra
  fica no formato da praça, vamos começar pelo bosque". O formato é a cena em pé (300 de altura) com a tela da Praça: as
  pílulas por cima, os botões redondos soltos embaixo, o painel preso no celular e o cartão do lado no computador. O
  desenho continua o de sempre, esticado para a altura nova; só a Praça é pintada.
  - **Entrar no formato é uma linha:** o lugar ganha a altura em `PET_TALL`. O que era da Praça e estava preso em
    `PET_TALL[key]` (a pintura `petSquare`, o chão e as peças do zip, o muro, as pétalas e as luzes) passou a perguntar
    `key === 'praca'`; o resto (a tela, o chão, o caminho, a defesa) já lê o `PET_H`.
  - **O que a cena em pé muda no desenho de sempre:** a sobrevivência e a plataforma ficam no meio do chão (`petMidY`,
    150), com os dezesseis caminhos indo das beiradas (meia altura de 112); os enfeites soltos mantêm a densidade
    (`W / 10` vezes a altura sobre 108); as peças fixas vêm da lista `tall` do lugar (as do 108 ficavam todas em cima);
    a moldura de moitas (`petFront`) fica só nos cantos de baixo, com a beira livre como na Praça; e o chão ganha
    profundidade (`petTallShade`): três degraus de sombra ondulada junto à mata do fundo e seis manchas de sol largas,
    puxadas para o amarelo.
  - **O Bosque em pé:** a floresta de três planos no alto, a roda das fadas no meio, e no chão o toco, os pinheiros e as
    árvores dos dois lados, o tronco caído, as amoras, os cogumelos e a lagoinha embaixo.
  - **O Forte em pé** (05/12/2026; o dono: "Pode fazer o forte"): a muralha no alto, o cristal no meio do chão
    (`petFortC`: em pé, a metade da altura, não os .58 da cena baixa) com os quatro caminhos das beiradas, os dois
    braseiros ladeando o cristal, o arsenal (o cavalete e os barris) no canto de cima e o treino (o boneco, o escudo
    de alvo, os caixotes e a bandeira) nos de baixo. O sol na pedra é creme (`s.sun`): o amarelo do Bosque virava mancha
    de sujeira no cascalho. A sombra do fundo sai do tom escuro do chão de cada lugar.
  - **A defesa do meio acompanha a altura:** o bichinho caçando no Forte e na sobrevivência se espalha pela meia altura
    do campo (`petMidRy`, 112 em pé), a mesma de onde os monstrinhos vêm. Com os 26 da cena baixa, no Bosque em pé ele
    ficava colado no meio enquanto os monstrinhos chegavam do alto.
  - **A Gruta em pé** (05/12/2026; o dono: "Gruta"): o primeiro lugar em pé com caminho desenhado. O traçado da cena
    baixa (em frações da cena) ficaria todo na metade de baixo; em pé vale o `tall` do `PET_PATHS`, que desce em
    zigue-zague da boca da gruta, no alto à esquerda, até embaixo. A plataforma de cristal procura o lugar mais longe do
    caminho na altura toda (de 70 a 230; o guardado leva a altura na chave). As peças ficam nos vãos entre as voltas: o
    lago, os cristais, os cogumelos que brilham e as tochas. A luz no chão é a dos cristais (`sun: '#8be8e0'`), mais
    fraca no lugar escuro: o sol amarelo não entra numa caverna.
  - **A Arena em pé** (05/12/2026; o dono: "Faz a arena antes"): o lugar e o ciclo de agora ("Ver a arena", que entra
    no lugar da cena) ficam em pé. No meio do chão, o círculo de areia batida onde se luta (`petArenaRing`,
    `petArenaRingAt`): a areia rastelada mais escura, a beira de terra com o claro em cima e dezesseis estacas com a
    corda baixa. Os enfeites soltos não nascem dentro dele; o material de luta fica embaixo. A luta do servidor é um campo
    de 100 × 30: esticado para a altura toda, todo mundo andaria quase só na vertical. Em pé, ele cabe no círculo
    (128 × 56 px, um pouco mais fundo que os 30 px da cena baixa), e a reprise no diálogo continua baixa.
  - **O Pico em pé** (05/12/2026; o dono: "Pico"): a trilha de neve batida desce a encosta em quatro voltas retas (o
    `tall` do caminho), da toca na beira esquerda, no alto, até a saída embaixo à direita. A cabana fica na ponta de uma
    volta, à esquerda (no alto à direita ela caía no chão reservado ao baú de achados), o lago congelado (a plataforma)
    no vão da direita e um boneco de neve no meio. Os lados em pé têm a lista deles (`tallSide`): na fila longa, o boneco
    de neve sorteado entre três saía quatro vezes empilhado.
  - **A Praia em pé** (05/12/2026; o dono: "Praia"): o mar continua uma faixa no alto (o píer e o barco nele) e a água
    rasa na moldura de baixo; a areia entre os dois é o chão todo. A passarela de tábuas serpenteia do canto esquerdo,
    perto do mar, até embaixo à direita, com a cabana, os castelos de areia, os guarda-sóis, os coqueiros e o caranguejo
    nos vãos. A cabana, no alto à direita, caía no chão reservado ao baú de achados (como a do Pico): as peças fixas
    novas ficam longe do canto de cima à direita.
  - **A Pedreira em pé** (05/12/2026; o dono: "Pedreira"): o caminho de cascalho desce em degraus retos, como as
    bancadas da pedreira, do paredão até embaixo, com os blocos, os montes, o caixote e as pedras nos vãos. Com a
    densidade da cena em pé, a picareta sorteada entre quatro enfeites soltos saía em toda parte: os enfeites soltos em pé
    também têm a lista deles (`tallDecor`), como os lados (`tallSide`). A luz no cascalho é creme, como no Forte.
  - **O Vulcão em pé** (07/12/2026; o último dos lugares da defesa): as lajes de basalto descem a encosta em curvas,
    da beira esquerda no alto até embaixo, com as poças de lava, os braseiros e o caldeirão nos vãos, e o vagonete nos
    trilhos do alto. A luz no chão é o brilho da lava (`sun: '#ff7a2a'`), não o sol.
  - **O chão e a moldura guardados conferem a altura** (`petGround`, `petFront`): num celular de 376 px a cena baixa e a
    em pé têm a mesma largura (188), e a reprise baixa da Arena pegava o chão em pé guardado.
  - **O tempo acompanha a altura** (`PET_WEATHER_FX`): a chuva, a neve, o vento, a névoa e as nuvens têm a quantidade
    multiplicada pela altura sobre 108. A névoa da cena baixa eram quatro faixas, e em pé ela parava no alto.
  - **A moldura do lado some em pé nos dois tipos de frente:** o mato e as pedras empilhadas (`petFront`) ficam só nos
    cantos de baixo.
  - **A conferência:** a vitrine (`--parte cenas`) desenha agora cada lugar em pé na altura dele (188 × 300); a aba no
    celular (390 e 320) e no computador (1200), nos dois temas, com a defesa do Bosque e a do Forte andando, e a Praça igual.
- **A Praça em pé (v4, 30/11/2026)**; a lore em `docs/bichinho-lore/lugares/praca.md`. O dono: "tudo precisa ser muito
  mas muito mais detalhado do que tá agora... quero plantas do gramado mexendo, árvore com blocos mexendo separado"; e
  "precisa ter elementos de fundo e elementos da frente pro bichinho passar ao fundo, mais pra frente ele deve interagir
  com esses elementos, então eles precisam de fato ser algo separado do fundo". As referências: uma praça em pé com muros
  e portões (gerada por IA, mandada pelo dono) e a cena de floresta "Traveling Waves" da SpriteCook (as copas em cachos
  com a luz amarela em cima e a sombra azul-petróleo embaixo, e o sol em manchas no chão). Nada foi copiado: só a
  composição e a luz. As regras:
  - **A cena em pé:** os lugares de `PET_TALL` têm 300 de altura (os outros seguem com 108). A largura é a do celular,
    de 150 a 200, ampliada 2 vezes; no computador, 180 ampliada 3 vezes. `PET_H` virou variável e `petFit(cv, H)` a troca
    a cada quadro, então a expedição, a Arena e os outros lugares continuam com 108. O chão onde se anda vai do muro de
    cima ao de baixo (`PET_FLOOR` lê a altura).
  - **Cada coisa é uma peça com nome e pé** (`PET_PRACA_SPOTS`: o tipo, x em fração da largura, o pé e a variação), pintada
    pela ordem do pé junto com os bichinhos. Quem está mais embaixo passa na frente; a peça que cobre o seu fica
    translúcida (`PET_SEE_ALPHA`). As peças são os ganchos das interações que vierem (sentar no banco, beber na fonte,
    olhar a barraca): o `spot` de cada uma vem no `petLayout`.
  - **As plantas em blocos** (`petPracaPlant`): o tronco parado numa tela e cada cacho da copa noutra; os de trás saem
    mais escuros (a sombra dentro da copa, `PET_PRACA_LEAF_BACK`) e os da frente com o contorno marcado. Cada cacho
    balança no tempo dele (até 1 px, a fase e a velocidade sorteadas), e os de cima mais que os de baixo.
  - **O capim alto** (`petPracaGrassLive`) é uma lista de touceiras fora do caminho, desenhadas a cada quadro, que se
    inclinam numa onda que atravessa a praça (`sin(t/6 - x/14 - y/30)`). As pétalas da cerejeira caem por cima de tudo.
    Com "reduzir movimento", tudo fica parado.
  - **As rampas da praça:** a grama (`PET_PRACA_GRASS`, 8 tons), a folha da frente e a de trás, a cerejeira e a de trás,
    o bronze e o roxo dos estandartes. A sombra puxa para o azul-petróleo e a luz para o amarelo.
  - **O chão:** a grama em manchas largas (o sol entre as copas e a meia-sombra), a sombra de cada copa e de cada peça
    para baixo e para a direita e o fundo um tom abaixo (a profundidade), numa beira de forma livre. Sem ruído fino: o
    dono viu "muito ruído na imagem" (30/11/2026), e vinha de milhares de pixels soltos (o ruído de alta frequência no
    tom, os tufos de 2 px a cada 4, as flores e as pedrinhas de 1 px). A regra: **nada de pixel solto no chão**. A
    touceira é um desenho de três folhas (`petTuft`), poucas e juntas nas mesmas manchas que o capim que balança; a flor
    é desenhada, com as quatro pétalas em cruz, o miolo e a sombra (`petFlower`), e vale também nas moitas; as
    pedrinhas e as pétalas caídas são poucas e com 2 a 4 px.
  - **A beira da tela fica livre** (o dono, 30/11/2026: "tinha borda verde na lateral"). Árvores e moitas cortadas pela
    beira, uma em cima da outra, fazem uma faixa verde que fecha a cena como uma moldura. As árvores ficam com o tronco
    dentro da tela (x de .07 a .92), e a moldura de moitas da frente fica só nos dois cantos de baixo.
  - **A copa assenta no tronco** (`petPracaCrown`): o cacho mais baixo desce até 3 px abaixo da forquilha. Com a copa
    alta, a árvore menor mostrava o tronco nu com o V dos galhos e a copa parecia uma moita solta em cima.
  - **O caminho de lajes** (`PET_ROAD_MATS.lajota`): pedras de forma livre (Voronoi, `petPracaStone`), a junta escura, a
    beira de cima e da esquerda acesa e a de baixo na sombra, e o capim invadindo a beira. As quinas do caminho são
    arredondadas (`round`, Chaikin).
  - **A profundidade:** a rua de casinhas no alto, o muro de cima com os estandartes balançando, a moldura de moitas
    nos cantos de baixo (`petPracaFront`) e a rua escura além do muro de baixo, na sombra dele.
  - **A entrada dos monstrinhos é o portão do muro de cima.** A toca escura da defesa (`petDefenseDraw`) só aparece
    quando o caminho começa na beira da tela (x < 6); antes, ela ficava como um retângulo preto em cima do muro, à
    esquerda.
  - **A conferência:** a cena parada e em três quadros, de dia e de noite (os lampiões acendem e jogam luz no chão), e a
    aba no celular (390 e 320) e no computador (1200), nos dois temas.

- **O relicário do Primeiro Ovo (03/12/2026)**, no fim do caminho de toda defesa, no lugar do pilar cinza de cristal com
  os tracinhos vermelhos. O dono: "O totem com a vida restante da defesa tá feio, vamos colocar ele no contexto, pensei em
  algo que a rainha das doze está tentando obter enviando leva de monstros e chefe... algo valioso e a identidade visual
  mais próximo das novas cenas (praça)". Entre três rascunhos (o pilar, o cálice e o nicho de pedra), ele escolheu o pilar:
  "o pilar de pedra ficou melhor, gostei das opções de ir rachando... pode usar ele em tudo, aos poucos vamos fazer
  redesign nas outras cenas". A lore está em `docs/bichinho-lore/itens/primeiro-ovo.md`.
  - **O desenho** (`petRelic`, `petRelicCv`, `PET_RELIC`): o pilar da pedra dos pilares do portão da Praça (a rampa tirada
    da pintura, com o mosqueado em cachos de dois), dois degraus, o capitel, o berço de ouro com quatro garras e o Ovo de
    nácar com a luz coral da Rainha (as cores do peito dela). Na Praça pintada, em meia unidade, para acompanhar o detalhe
    da pintura; nas cenas de pixel, uma versão menor em unidade inteira (o mesmo desenho, simplificado).
  - **A vida:** a placa de ouro do fuste enche de luz coral da esquerda (8 gomos na Praça, 5 nas outras; uma vida que
    resta sempre acende um); a casca racha em 2/3 e em 1/3, e na segunda a luz vaza pela rachadura; o halo encolhe e
    esmaece com a vida. A mordida (o monstrinho que chega, a do Forte) pisca o Ovo e a placa claros e dobra o halo.
  - **O desempenho:** o desenho parado sai de uma tela pequena por estado (a placa, a rachadura, a mordida) e é copiado;
    só o halo (que respira) e as três faíscas (que piscam uma de cada vez) andam. Com "reduzir movimento", o halo fica parado e as
    faíscas, acesas.
  - Na beira da cena (o Vulcão), o pilar entra inteiro: o meio fica a 8 da borda.
  - **No meio da sobrevivência (11/12/2026).** Com a defesa ao vivo (09/12), todo lugar menos o Forte virou
    sobrevivência, e a cena dela não pintava o relicário: o Ovo tinha sumido. O dono: "perdemos a casca do ovo, ela
    deveria ficar no centro onde os monstrinhos estão tentando chegar". Ele voltou no `road.center` (o mesmo ponto do
    Forte: o meio da plataforma nas cenas de pixel e a rosa dos ventos no pátio da Praça), e o time luta em volta dele.
    A regra não mudou (passa quem chega ao fim com alguém de pé), então o Ovo conta o time: as "vidas" são os de pé
    sobre os acordados, a casca racha com as quedas e pisca a cada uma. A linha da cena diz o critério: "N de M de pé ·
    segure X s", e no fim "Passou do nível N, com X de pé no fim!" ou "Não segurou o nível N: o time todo caiu".
  - **O tamanho (03/12/2026):** o dono achou pequeno ("Olhando na sena achei um pouco pequeno, faz umas versões 20 e 40%
    maior") e, entre 120% e 140% na cena, escolheu o 140% (`PET_RELIC.zoom`, só na Praça pintada): o Ovo fica quase na
    altura dos pilares do portão, e o relicário vira o monumento da entrada. Fora do múltiplo inteiro, uma coluna de
    pixel aqui e ali sai um pouco mais larga; no celular não se vê (o 150% seria exato).

## 5. Pixel art (a técnica)

- **Grupos, não pixels soltos:** cor em cachos (*clusters*). Pixel sozinho só onde é de propósito (o brilho do olho,
  a faísca).
- **Linhas limpas:** as curvas em degraus que crescem ou diminuem (1-1-2-3, e não 2-1-3-1). Nada de serrilhado nem de
  pixels dobrados no canto da linha (*doubles*).
- **Volume pela luz, não pela borda:** nada de sombra que vai da borda escura para o meio claro sem olhar de onde vem a
  luz (o *pillow shading*). O `petVol` faz do jeito certo: o contorno, a sombra com o miolo mais fundo, o meio-tom
  pontilhado na virada, a luz, a luz rebatida embaixo e o brilho.
- **Sem faixas paralelas** (*banding*): duas fileiras de tons que seguem a mesma borda chamam o olho para a borda. Corte
  em cachos, mude a largura ou deixe a virada da sombra no lugar natural dela.
- **O chefão se esculpe com o `petSculpt`** (19/11/2026, do Kraken): as peças são bolas (com a inclinação), tubos (um
  ponto com o raio a cada passo: o braço, o rabo, o pescoço, a pata) e polígonos, num mapa de tom e de peça, e a luz de
  cada pixel sai da inclinação da peça, então o desenho sai igual em qualquer tamanho. O contorno sai das peças: aceso
  em cima e do lado da luz, escuro no resto, e onde uma peça passa na frente da outra. O Dragão de Brasa e o Kraken usam
  ele (o dragão foi passado para ele sem mudar um pixel, conferido nos 160 quadros); chefão novo começa por ele, em vez
  de outro jeito de pintar.
- **Pontilhado (*dithering*) com parcimônia:** só como textura (a pedra, a areia, o meio-tom do `petVol`), nunca para
  fingir um degradê inteiro.
- **Antisserrilhado à mão e pouco:** um tom intermediário no degrau da curva, só onde a linha é longa. No contorno de
  fora, nada (a cena tem fundos de toda cor).
- **Contraste guardado para o que importa:** o bichinho e o inimigo têm mais contraste que o chão. O brilho é pouco: no
  brilhante, dois ou três pixels; no metal, uma rampa mais longa.

## 6. Animação

- **O relógio:** a cena anda a 8 quadros por segundo (`PET.tick`), e cada pose tem 1 ou 2 quadros. O jeito de cada um
  muda o ritmo (`habits.rhythm`: o piscar, a respiração, o passo e o pulinho).
- **O tempo vale mais que a quantidade de quadros:** segure o quadro-chave e passe rápido pelos de passagem. Cortar os
  quadros pela metade e dobrar o tempo de cada um costuma ficar melhor que o contrário.
- **Os princípios que valem em 24×24:** a antecipação (ele junta a força antes do poder, `petCharge`), o comprimir e
  esticar (a gosma, o pulo), o arco no golpe que voa (`PET_SHOT_FX`), o exagero no crítico e o tremor curto no impacto.
- **O ciclo de cada ação** (Slynyrd, Pixelblogs 22, 55 e 56): andar com 4 quadros (no nosso caso, 2 mais o pulinho);
  o ataque com o quadro do golpe curto (50 ms) e o de preparo e o de volta mais longos (100 ms); o machucado com o
  clarão branco num quadro e o recuo.
- **Cada cuidado tem a cena dele** (`PET_FX`, com a duração em `PET_FX_LEN`, em quadros), e no fim o balão diz o que ele
  achou. A cena não contradiz a frase: o resultado vem do servidor (`fx`).
- **Quem está no mesmo lugar vê a mesma cena** (11/12/2026, o dono: "a ideia é todos verem o mais próximo possível do que o
  outro está vendo"): o efeito do cuidado, do treino, do item e do talento de um bichinho toca também no bichinho dele na
  tela dos outros, do quadro em que está na tela do dono (`scene.others[].shown`, com `ago`; `petShownCast`; o aviso vem
  pelo evento `cena` do `ao-vivo`). Por isso um `PET_FX` novo desenha só com o que recebe (o efeito, o quadro e o
  bichinho), nunca com o estado do seu bichinho; e o que vai em `fx` é o que o desenho usa (`pet.SHOWN_KEYS`), nada da
  sacola nem da rede. O balão com a frase continua só do dono.
- **Com "reduzir movimento"** (`calmMotion()`): nada anda, nada treme nem clareia, e a luta mostra só o resultado. Toda
  animação nova respeita isso.
- **A 8 quadros por segundo, cada tempo pede dois ou três quadros** (19/11/2026, a divisão da Gosmatriz): o que dura
  menos de um quarto de segundo some entre um quadro e o outro (a cria nasce 0,2 s depois da divisão, e um voo desse
  tamanho não se via). A reprise já sabe o que vem, então a antecipação pode começar antes (o grito, na janela de ataque
  que a defesa já tem), e o resultado pode aparecer um pouco depois, quando a animação pousa: a cria só se desenha quando
  pousa (`petGosmaBirths`), meio segundo depois de nascer na regra. O que acontece mais rápido que um quadro (a
  arrancada da Ave-trovão, um salto em 0,1 s) vira rastro: o desenho dele, em branco e transparente, nos pontos do meio
  do caminho, sumindo em meio segundo.
- **O que anda em cima do chefão fica fora da tela guardada** (`PET_BOSS_LIVE`, 19/11/2026): o desenho de cada quadro e
  fase é pintado uma vez (`petBossCv`), e o que pisca ou cai (o raio da fúria, a pena da ferida) se pinta por cima, a
  cada quadro, a partir dos pontos do próprio desenho (`petAvePoint`), para nascer de onde ele está.
- **O ataque tem dois tempos no corpo** (19/11/2026, do Golem): o chefão recebe `o.atk` 1 antes da hora do golpe (a
  antecipação) e 2 depois (o golpe), na defesa e no evento, e a tela guardada separa os dois. Quem não precisa trata os
  dois como "atacando", igual a antes. O desenho do golpe de cada chefão fica em `PET_BOSS_SKILL` (de onde sai e quanto
  antes começa); o genérico de `PET_BOSS_FX` fica para quem ainda não tem o seu (o sapo-rei).
- **O chefão de evento olha para onde a cena deixa** (`PET_EVENT_DIR`, 19/11/2026): ele fica no meio, no fundo, e as
  coisas do lugar se pintam na frente dele. Quando uma delas cai no rosto (a tocha do Vulcão na cabeça do dragão), ele
  vira para o outro lado, e o ataque de longe sai da boca dele já virada.

- **A reprise da expedição** (20/11/2026): ao abrir a viagem, passam de novo as salas novas desde a última olhada
  (guardadas por viagem no aparelho, `pettripseen`), no máximo as quatro últimas, e a de agora fecha a fila. Cada sala
  passada dura de 5 a 8 segundos: ele corre (4 px por quadro, os passos trocando a cada quadro, como a corrida da vida
  à toa) até a peça, atravessa no tempo dela (o pulo do tronco em 9 quadros, a balançada do cipó em 13, cada degrau em 3),
  pega o que achou (18 quadros: olha, comemora, a coisa sobe e voa para a trouxinha) e sai pela direita; o corte para a
  próxima é seco, sem transição, como a tela que vira no Pitfall. Na sala de agora, depois da reprise, ele fica à toa com
  a vida à toa de sempre (`petStep`), numa área da sala que deixa a peça de fora (depois do riacho, longe da grota que
  assustou o sensível); no barco, ele balança com o mar, olha o horizonte e, na noite, dorme. A pílula de baixo diz a
  sala ("O riacho · sala 2 de 4" na reprise, "· agora" na de agora). A página relê o bichinho quando a sala de agora
  acaba (`room_end`), e a sala nova passa como as outras. Com "reduzir movimento", não há reprise: a sala de agora
  parada, ele de pé do lado da peça (ou no barco) e o painel inteiro.

## 7. A interface do bichinho

- **Garra na luta:** faixa lilás (`#bb9af0`) de 1 px, da largura da vida e um pixel abaixo dela. O fundo escuro fica
  visível quando está vazia. No quadro do poder, baixa para a garra que sobrou e o pedaço gasto deixa um rastro breve.

- **A página segue o vidro líquido** (`docs/design.md` e a skill `layout`). Por cima da cena, as pílulas escuras com
  texto branco (`.pethudchip`, `rgb(12 14 24 / .62)`), porque o token de texto some no chão claro.
- **Os ícones são de pixel e de uma cor** (`PET_ICONS`, `PET_SKILL_ICONS`): viram SVG na cor do texto (`petIcon`). No
  medalhão do talento, o desenho em branco sobre a cor da raridade (`petSkillBadge`). Ícones de um mesmo conjunto têm
  silhuetas diferentes entre si (os iguais levam a toque errado).
- **O ícone do talento junta as marcas do que ele mexe.** O escudo é a guarda (a Casca, a Pedra, a Guarda arcana); o
  leque de raios é o poder que estoura (a Vastidão, o Estouro); a lança na diagonal é o crítico (a Ponta da Lança). O
  desenho que fica dentro do escudo protege (a Guarda arcana tem a estrela entalhada no meio); o que fura sai da
  silhueta. A **Fresta Arcana** (11/12/2026, a irmã da Ponta da Lança no poder) é o escudo de topo reto, partido de
  cima a baixo por uma fresta de 1 pixel em zigue-zague, e o leque do poder saindo do outro lado, separado por uma
  linha vazia. A estrela em cima do escudo e a fresta com a estrela dentro foram testadas e descartadas: a primeira
  lia como brasão, e a segunda como a cruz de um escudo de cruzado. O ícone se confere no medalhão de verdade, a 44, 34
  e 26 px, nos dois temas, ao lado dos vizinhos da árvore (`bichinho_vitrine.py --parte icones` mostra todos juntos).
- **Suporte** (13/12/2026). O medalhão do ramo mostra a cruz sobre a mão. Cada talento tem silhueta de 9×9. Na luta, a cura acende uma cruz no aliado, a bolha desenha o arco azul enquanto a proteção absorve dano e o manto conserva o arco na cor do elemento enquanto vale. O chamado marca o caído com uma ampulheta.
- **Os botões redondos do menu** têm 48 px (44 até 359 px), com o ícone e o nome embaixo; o escolhido fica mais escuro
  (`aria-pressed`), sem cor de destaque.
- **As barras** (fome, alegria, energia, saúde, experiência) usam a barra fina das forças (`.petstatbar`), sem cor de
  destaque. O gosto é uma palavra ("adora", "detesta"), não um número nem uma cor.
- **A exceção: a barra das forças no treino mostra a origem de cada ponto** (o dono, 10/12/2026: "cor x pra parte que
  representa de onde nasceu, cor y pro que veio dos talento, cor z pro que veio dos lvl, cor k pro que veio investido").
  Quatro faixas lado a lado, com 1 px de fresta, nesta ordem: o nascimento, os níveis, o investido (o treino, o campo, as
  pipelines, os itens, a forma rara) e os talentos da árvore (`petOriginBar`, `.petorigin`). As quatro cores têm o mesmo
  tom em OKLCH (`--st-l`, `--st-c`; mais claro no escuro) e só o matiz muda (60 terra, 175 verde-água, 250 azul, 330
  rosa), para nenhuma gritar mais que a outra e nenhuma lembrar a raridade, o dourado da ação ou o vermelho da barra
  baixa. A legenda vem uma vez, embaixo das seis forças; o número de cada parte vai no nome acessível e no `title` da
  barra. O bônus dos itens fica fora da barra (é o `+N` ao lado do número). O servidor divide em `pet.stat_origin`: o
  começo guardado ao nascer (`born_stats`) ou, nos de antes, refeito das cartas, da semente do ovo ou dos pais da fusão.
- **O fôlego da entrada na defesa** (03/12/2026; o dono: "nos primeiros segundos eles ganham uma vida extra bem elevada,
  e essa vida extra some ao longo de 2 a 3 segundos"; a regra em `docs/decisoes.md`). A barrinha do monstrinho ganha uma
  segunda barra de 2 px colada em cima da vida, na cor azul-gelo do ar (`PET_BREATH`: o miolo `#74cdf0`, a luz de cima
  `#b8eeff`, o fundo `#163246`), longe do verde, do amarelo e do vermelho da vida e do branco do escudo de golpes (os
  pontinhos sobem 3 px enquanto ela aparece). Ela esvazia em linha reta com o tempo e cai a cada acerto; o pedaço do
  último acerto fica branco meio segundo, como na barra da Reunião. Enquanto há fôlego, a barra da vida aparece embaixo, mesmo cheia
  (lê como "isto vem antes da vida"). O golpe que bate no ar acende uma chispa azul no peito (o miolo branco e quatro
  riscos que abrem em 0,25 s), sem número: os golpes comuns da defesa não mostram número, e "-0" leria como erro. O sinal
  de que ele entra tomando fôlego é o anel azul-gelo no chão, debaixo dele, que apaga junto com a barra, e duas bolinhas de
  ar subindo (paradas com "reduzir movimento"). Nada de contorno no corpo: a leva entra amontoada na beira, e um contorno
  em cada um virava uma mancha. As barrinhas dos monstrinhos ficam inteiras dentro da cena (na entrada, o centro dele
  ainda está na beira). Os acertos valem no tempo do desenho: o golpe comum voa 0,25 s; o poder, o combo e o fogo batem na
  hora (`petBreath`).
- **A cor não é a única pista:** a raridade também vem escrita ("raro") e em estrelas; o perigo, em texto.
- **Estado se lê sem ler** (o covil, 18/11/2026; o dono: "tem uma porrada de texto e nada muito visual prático... mal dá
  para ver o que passei e não passei"): o que se gasta vira marcas (as tentativas do dia, as gastas riscadas), os degraus
  têm três estados de forma diferente (o feito cheio com o visto, o próximo na cor da ação, o fechado tracejado com o
  cadeado) e a coroa no melhor de sempre; o prêmio é uma fileira de ícones com o número, o progresso é régua ou barra, e
  a regra longa fica no toque (os chips das mecânicas) ou no "Como funciona". Os ícones novos (`energia`, `item`, `po`,
  `pedra`, `reliquia`, `frag`, `feito`, `coroa`, `espelho`, `curandeiro`, `imune`) estão em `PET_ICONS`. O salto do covil
  (08/12/2026) reusa o `subir` (o "⇈" de treinar e elevar: subir rápido) ao lado do "×5" e do "×10", sem ícone novo; o
  passo a passo está em `docs/design.md`, no covil.
- **Os objetivos e a lembrança** (19/11/2026, pedido do dono): o dia de relance é o chip `2/3` por cima da cena, embaixo
  das moedas (`petGoalsChip`, o ícone `alvo`; o `feito` quando fecha os três), e o toque leva ao painel no Cuidar
  (`petGoalsHtml`). Cada objetivo é a mesma linha: o quadrado do feito (cheio com o visto ou vazio), o nome com a barra
  fina, o `n/need` e o prêmio em ícone com o número (moeda no dia, pó na semana; apagado depois de recebido). Os três da
  semana viram três marcas ao lado da pedra. A vida são dez medalhas redondas com o desenho de cada marco
  (`PET_LIFE_ICONS`): cheias as feitas, vazadas as que faltam, o nome no toque; embaixo, o cristal (ícone `cristal`) com
  o quanto já valem. A lembrança (`petMemoryHtml`) fica em cima da cena, no destaque da escolha única (`.petunique`),
  porque é a escolha do nascimento, uma vez só, e confirma antes.
- **A rota de cada viagem no mapa** (23/11/2026, até três moradores viajando juntos): do rancho até o destino, o tracejado
  de 3 px aceso e 3 apagado, que anda na direção do destino, com 1 px de sombra embaixo e sem os 4 px das pontas (que
  ficam embaixo dos pinos). Os pontos soltos piscando de antes sumiam no mapa cheio. O pino do destino leva o desenho de
  quem está lá. No cartão do destino, o guardião é uma linha com o desenho dele (um pedaço da sala, `petTripGuardImg`), o
  nome e uma frase curta; a explicação inteira fica no toque.
- **O chefão no mapa** (23/11/2026; o dono: "deixa a miniatura do boss aparecendo no mapa no lugar que ele está presente,
  semelhante à do jogador ou à da expedição; isso vale tanto para o boss de tempo em tempo quanto para os invocados do
  covil"): cada lugar com `live_boss` ganha no pino (`petPinsHtml`, `petBossPinImg`) o desenho do chefão em 32 px, um
  pixel do desenho por pixel da tela, ao lado do bichinho (24 px: o chefão é maior). A Rainha das Doze é o retrato dela
  deitado (`petQueenImg`, 44×26), com a cabeça da forma de agora na frente. O contorno de 1 px em volta da silhueta
  (`drop-shadow` nos quatro lados) tem a cor do anel pulsando no chão do lugar (`petMapBossRings`, no vale e na
  fronteira): vermelho o de evento, dourado o chamado no covil. Sem o contorno, o Ent sumia na mata e o Dragão na lava.
  O chamado leva o grau do covil em romano na pílula do nome (escondido abaixo de 400 px, como as horas: fica no cartão);
  no cartão do lugar, o chip da coroa diz o grau e, no toque, até que horas ele fica e a fase.
- **A Rainha no lugar** (14/12/2026; o dono: "quando é feito a oferenda pra rainha o mapa precisa refletir mais esse
  evento extraordinário, algum efeito no local cairia bem, ou até na cena ao entrar no lugar que está fica com tom mais
  escuro"). Antes, ela era só mais um pino com o anel dourado do chamado. A lore manda no desenho: as doze relíquias
  voltam para o corpo dela e ela sobe do fundo do vale. Desde 14/12/2026 a Rainha só vem pela oferenda da Reunião dos Filhos, e o efeito acompanha a oferenda até a queda dela.
  | Onde | O quê |
  |---|---|
  | No mapa (`petMapQueen`, no lugar do anel em `petMapBossRings`) | o chão do lugar afunda no vinho-escuro dela (`PET_QUEEN.Q`), racha em sete fendas com a luz coral por dentro, o anel coral pulsa devagar (o de evento pulsa mais depressa) e as doze joias dos filhos (`PET_QUEEN.GEM`) giram em volta, as de trás apagadas, as da frente com a sombra e o brilho. O contorno do pino é coral (`.petpinbossfig.queen`), não o dourado do chamado |
  | Na Reunião (`petQueenCalled`) | o mesmo desenho no lugar da Reunião, desde a oferenda, por cima do anel dos três: com a oferenda feita, em 60%; na descida (`queen.state` "preparo"), de 70% a 100% (`petQueenComing`), com a roda das joias fechando |
  | A oferenda feita (14/12/2026, a segunda volta; o dono, com a primeira no ar: "quando ele foi feito no mapa não tem destaque algum... não tem nada me indicando que algo muito especial vai acontecer ali") | a primeira, em 25%, sumia embaixo do pino do Bosque, na beira do mapa, e na mata. Agora, três sinais que se veem de longe: a **coluna** coral que sobe do lugar até o céu, por cima das árvores e do pino (`petMapBeacon`: o miolo claro, o coral e o halo vinho, mais forte embaixo, em degraus de 4 px, pulsando), com as doze joias subindo por ela (as relíquias indo para a mãe); a **nuvem vinho** no alto da coluna, girando devagar, com a beira de baixo acesa em coral (contra o branco das montanhas); e a **silhueta dela no pino**, ao lado das dos três filhos (`petQueenPinShade`: o desenho dela em vinho, com o contorno coral). O pino diz no toque que ela desce depois dos três. A coluna e a nuvem saem quando ela desce (aí vale o desenho do chão) |
  | Na cena (`petQueenVeil`, por cima do tempo e embaixo do escuro da noite e da luz das tochas) | o lugar multiplicado pelo vinho dela (`multiply` pelo `Q[4]`, a 75%: a mistura comum lavava a areia em névoa cinza, e o coral claro quase não escurecia a mata), a beira mais funda (a vinheta suave, pintada uma vez por tamanho; os degraus em retângulo liam como moldura) e catorze brasas coral, com uma dourada a cada cinco, subindo do chão. A tocha, a lava e o cristal continuam acesos por cima (`petGlow`). Na Reunião, o véu chega antes dela, na mesma medida do mapa: 60% com a oferenda feita, de 70% a 100% na descida (`petQueenHere`). Com "reduzir movimento", o véu sem as brasas |
- **A expedição na página** (20/11/2026): o painel de baixo da sala diz quem foi ("Viagem de Fagulha", com o Voltar
  para o seu), a frase da sala de agora, os gomos e a trouxinha. Os gomos são um por sala, com três formas: a passada
  cheia, a de agora com a borda e o quanto ele já andou nela, e as que faltam apagadas; o rótulo ("Sala 3 de 16") e a
  hora da volta ficam em cima, porque com 16 a 19 gomos a barra vira trilho e o número é que se lê. A trouxinha é a
  fileira de chips com o desenho de cada achado e o número (ou o nome, no que vem um só), mais o acontecimento da
  personalidade com o ícone dele; é o que chega na volta. Por cima da sala, a pílula da trouxinha (o ícone `trouxa`) conta
  o que ele já pegou e cresce na reprise, quando a coisa chega voando. No cartão do destino, o que a viagem pode trazer
  são chips com o desenho e a chance em palavras ("às vezes", "com sorte", "muito raro"), sem o número cru; o número
  inteiro fica no toque.
- **Os baús do lugar** (24/11/2026; o dono: "hoje preciso recorrer muito para o diário pra saber o que aconteceu... cada
  lugar deve ter sua experiência"; e, da defesa e do chefão: "baú que se acumula no lugar, ao clicar ali ele vê o que
  conseguiu naquele lugar... pode ficar reluzente se tiver algum épico"). O prêmio entra no bolso na hora, como antes
  (`petchest.py`, tabela `pet_chests`); o baú só mostra, e o diário continua com a linha. A frase "Enquanto você estava
  fora" saiu: o balão da cena aponta para o caixote.
  - **Dois baús, duas silhuetas** (`PET_LOOT_ART`): o **caixote de tábuas** da defesa (baixo, de tampa reta, alças de
    corda; um por lugar, junta tudo desde a última abertura) e a **arca escura** de cada chefão (tampa abaulada, cantos de
    ferro, o selo de cera vermelho no chefão de evento; ferragem e selo de ouro com a coroa no chamado do covil e na
    Rainha das Doze). O vermelho e o ouro são os mesmos dos anéis do chefão no mapa. Nenhum dos dois lembra o baú do
    equipamento do rancho (o de cintas de ferro e fechadura de ouro, que fica lá).
  - **O caixote enche em três estados** pelos níveis que juntou (`petchest.FULL`: até 9, fechado; até 39, as moedas
    aparecendo; de 40 em diante, transbordando, com a tampa caída ao lado e uma maçã em cima).
  - **A pilha cresce de verdade** (o dono, da primeira proposta, que era um "×3": "parece saída preguiçosa, deveria
    visualmente eles irem acumulando"): uma arca; duas, uma em cima da outra; três, a pirâmide; de quatro em diante, o
    monte de ouro atrás (que cresce até três tamanhos), a espada fincada, a taça e o ouro que transborda na frente
    (`petLootPile`). Até três arcas à vista, e a de melhor prêmio vai no alto. Na cena estreita (o celular), onde a
    pirâmide não cabe fora do caminho, a pilha vira a torre de duas arcas com o ouro no pé.
  - **O brilho é o melhor que tem dentro** (`petLootShine`): comum e incomum, parado; raro, a fresta azul e uma
    estrelinha; épico, os feixes roxos subindo da fresta, a luz em volta e duas estrelinhas; lendário (e a relíquia), os
    feixes dourados, quatro estrelinhas e o pulinho a cada 2 s. Cada arca da pilha brilha pelo dela: a pilha diz de longe
    se tem coisa boa e onde.
  - **O lugar no chão** (`petLootSpots`): o caixote à esquerda e a pilha à direita, escolhidos pela conta, nesta ordem: o
    chão todo livre; depois o que só pega a beira do caminho (o meio, onde os monstrinhos andam, nunca); e sempre fora
    das pílulas de cima (o lugar, a hora, as moedas e os objetivos), contando o brilho. O cenário não nasce nesse chão
    (`petLootKeepOff`, em `petLayout`).
  - **A abertura** (`petLootOpening`, uns 3 s; um toque pula): os três tempos dos efeitos. A antecipação (0,5 s: treme e
    a fresta acende); o impacto (o clarão branco e a estrela, a tampa do caixote voando e girando, as arcas abrindo para
    trás com o ouro aceso); e a dissipação, com as moedas em leque e as coisas saindo uma a uma em arco, a comida antes,
    o melhor item por último, depois de uma pausa, com o feixe na cor da raridade. Com "reduzir movimento", ou de longe
    (o mapa), vai direto à ficha.
  - **A trouxinha da volta** (24/11/2026, a sugestão #21 da caixa: "como sabemos o que o bichinho pegou numa expedição?";
    o dono pediu a trouxinha fechada no mapa, parecida com os baús do lugar). Uma terceira silhueta (`PET_LOOT_ART.trouxa`,
    24×22): o saco de aniagem com o nó, as duas pontas e a corda vermelha, o mesmo saco do ícone `trouxa`, com um remendo; não
    lembra o caixote nem a arca. Uma só arte, no pino e na ficha (sem fresta: no brilho entram só o halo e as estrelinhas, e
    o feixe do épico sai do nó). Fica no pino da expedição (`petPinsHtml`, só com `chests[destino].bags`) e numa linha igual
    à dos baús no cartão do destino (`petTripLootRow`); o brilho é o do `tier` (ovo e cristal dão épico, visual dá raro). A
    ficha (`petLootSheet`, `kind === 'trouxa'`) mostra "Trouxinha de <morador> · <destino>", a fileira, as notas, as frases
    do caminho e o guardião. Sem cena e sem abertura: o destino não é um lugar onde ele pode estar.
  - **O prêmio da liga** (25/11/2026; o dono: "ganhei a arena... e nem sei o que ganhei, não vi"). O pagamento da liga
    diária fica na Arena como um baú (`petchest`, `kind 'liga'`) até a pessoa abrir, como a trouxinha. Duas silhuetas
    novas em `PET_LOOT_ART.premio(cup)`, que não lembram as três de antes: a **taça de campeã** (22×22: o pedestal de
    madeira escura com a plaquinha, a haste com o nó, o bojo de ouro de boca aberta, as duas alças em C e o rubi na
    frente; o brilho é o lendário, e na ficha os feixes saem da boca) e a **medalha do dia** (18×22: o disco de bronze
    com a borda em relevo e as espadas cruzadas gravadas, pendurado na fita azul em V com a listra branca; mais modesta,
    sem ouro, para a taça continuar sendo a maior honra). O azul da fita separa a medalha da corda vermelha da
    trouxinha. Uma só arte no pino (1:1) e na ficha (2×), e na linha pequena de "De onde veio".
  - **O baú da Reunião dos Filhos** (03/12/2026; o dono: "o baú precisa vir um único baú com desenho diferente"). Um só por
    Reunião (`kind 'reuniao'`), no lugar dela, quando ela acaba. A quarta silhueta de arca (`PET_LOOT_ART.reuniao`, 28×28):
    o **relicário de vinho-escuro** (`PET_LOOT_WINE`, a cor da Rainha das Doze, que não é a de nenhum elemento nem de nenhum
    filho), com a **tampa em degraus** (não a abaulada das arcas: de longe, a pilha diz qual é qual), as quinas e a faixa
    de **nácar** (`PET_LOOT_NACAR`), a **coroa dela** em cima, de nácar com o coral na frente (o presente é da mãe), e na
    frente **os três selos dos filhos** nas cores do papel, com a marca gravada: a prata do Escudo (`PET_LOOT_SILVER`, a
    do escudo em cima da cabeça), o verde do Curandeiro (a cruz) e o vermelho do Golpe (o risco). A coroa é feita à mão,
    pixel a pixel (aro de 9, três pontas, a do meio mais alta): esculpida, as pontas viravam pixels soltos. Aberto, a tampa
    vai para trás como nas arcas e o ouro acende entre os selos. Entra na pilha como uma arca (`arca('reuniao')` desvia
    para ele); a fresta do brilho é medida da altura do desenho (`cv.height - 12`), porque ele é 2 px mais alto. Na ficha,
    o bloco mostra os três irmãos com o retrato do pino (o ✕ escuro em cima de quem caiu), "você estava lá", a parte do
    dano em barra, o ovo com a chance ("Você estava em 2 das 3 quedas: 67% de chance do ovo") e, quando é da conta, a
    linha do lendário da Reunião; na linha pequena de "De onde veio", "em N das 3 quedas" (a tela pequena cresce para
    cima, `.tall`, para a coroa caber).
  - **O cristal de memória no baú** (03/12/2026; o dono: "O cristal que vem é um dos itens mega importante, a experiência
    visual de obter ele deve ser mais próxima de um item lendário do que a que tá hoje"). Ele saiu da fileira de números:
    na abertura (`petLootFly`), voa por último, depois de todo o equipamento, como o lendário (o feixe de ouro, o halo
    maior, a estrela dourada e uma segunda na cor roxa dele), com 0,8 s de suspense antes (o melhor item comum espera
    0,35 s). Na ficha, fecha o bloco do baú no cartão aceso do lendário (`.petlootcrystal`, `prar-lendario`), com o
    desenho em 48 px e o que ele faz ("Troca o efeito único de um item épico ou lendário e vai de presente para um
    amigo"). O brilho do baú que traz cristal sobe para o lendário no servidor (`petchest._tier`).
  - **O ovo no baú, com o que se sabe dele** (11/12/2026; o dono: "Quando vem um ovo tá ruim a experiência, nem tá
    mostrando como um item lendário, e se o ovo for lendário não tem distinção alguma de um ovo normal"). Substitui a regra
    de 03/12 ("o ovo no baú, sem a raridade"). O servidor manda o que se sabe (`pet.egg_known`: a raridade fixa, ou o piso,
    o teto e a chance do lendário da tabela) em `eggs` e em `chests[].eggs`, com o desenho do ovo de verdade
    (`petchest` guarda os `egg_ids`). A surpresa da tabela continua na chocadeira (a decisão de 03/12): mostra-se o piso,
    nunca o resultado.
    - **Na abertura** (`petLootFly`), o ovo voa depois de tudo, até do cristal, com o desenho dele (recortado do 24×24,
      `petCrop`, mais alto que os itens: o pé fica no mesmo lugar e o leque abre 15 px em vez de 12). O ovo lendário tem o
      tratamento do cristal: 0,8 s de suspense, o halo grande, o feixe de ouro e duas estrelas. O de sorteio tem o
      suspense curto e o feixe na cor do piso (o azul do raro na Reunião); o piso comum (o covil) não acende: o brilho não
      promete o que o sorteio não garante. Cada destaque soma o suspense dele na duração (`petLootWait`).
    - **Na ficha** (`petLootEggHtml`), o ovo fecha o bloco do baú, depois do cristal, no mesmo cartão aceso
      (`.petlootcrystal.petlootegg`, `prar-<raridade ou piso>`), com o desenho em 48 px e a sombra na cor do cartão: "Um
      ovo lendário · Ele nasce lendário. Abra na chocadeira do rancho." ou "Um ovo raro ou melhor · 3,4% de lendário · a
      raridade sai na hora de abrir". No baú da Reunião, o mesmo bloco, com "você estava em N das 3 quedas"; sem ovo, a
      linha de antes (a chance pela presença). O texto solto "Um ovo para abrir na chocadeira" saiu das notas.
    - **O brilho do baú fechado** sobe para o lendário quando traz o ovo lendário (`petchest._tier`).
  - **A ficha** (`petLootSheet`): com um baú, o bloco dele (o desenho com o brilho, a história, a fileira em ícones e o
    equipamento); com mais de um, primeiro o total (a fileira somada e o equipamento do pior ao melhor) e embaixo "De
    onde veio", uma linha curta por baú. O equipamento leva uma seta verde (`.petup`, ▲) quando o nível do item passa o
    do que o bichinho ativo veste no mesmo lugar (o lugar vazio também conta, e a raridade não importa); o `title` e o
    `aria-label` dizem o nível do item vestido. A história da defesa é "do nível X ao Y", os chefões do nível e a coroa; a do
    chefão, a parte do dano em barra, a posição e os combos. O "Guardar" fecha, e o baú sai do chão.
  - **No mapa:** o pino do lugar leva o baú fechado em 1:1, com o contorno na cor do brilho, e o cartão do lugar, a
    linha com o desenho e o Abrir (sem levar o bichinho até lá).
- **A chocadeira e a abertura de todo nascimento** (03/12/2026; o dono: "O ovo de recompensa precisa ser um ovo, e ele
  precisa ser aberto... ter uma chocadeira e usar ela pra abrir, algo parecido mas melhorado do giro de lá, e todos bichos
  precisam nascer dessa forma... mas também precisa de experiência visual"). A lore está em
  `docs/bichinho-lore/itens/chocadeira.md`.
  - **A figura** (`petHatchCv`, 24×30, o pé em 12, 29): a irmã da máquina de cápsulas. O vidro do globo virou a redoma
    (a borda clara em cima e à esquerda, a escura do outro lado, o reflexo em degraus e o véu morno por dentro quando a
    lamparina está acesa), sobre o ninho de palha; embaixo, o armário de madeira com as cantoneiras de latão e a
    janelinha da lamparina (o fogo aceso com ovo, o ferro apagado sem ovo); do lado, a manivela de latão com o pegador de
    madeira. Os ovos guardados aparecem dentro, até três, pequenos (6×8, `PET_MINI_EGG`: o alto mais estreito que o pé),
    nas cores da casca de cada um, lidas do próprio desenho do ovo (`petEggTones`: o contorno, o tom abaixo do meio, o
    meio, o claro e a pinta mais saturada). O do meio vai na frente dos outros.
  - **Na cena do rancho:** fixa como o baú, entre o feno e o poço (`PET_HATCH_AT`, 0,745 da largura, pé em 52); o enfeite
    sorteado não nasce no chão dela. Com ovo, a luz da lamparina no chão respira e um dos ovos pende um pixel a cada 5 s
    (parado com "reduzir movimento"). Tocar nela abre a lista (`petHatchery`).
  - **No painel Bichinhos do rancho:** o bloco "Chocadeira" (a figura em 2 vezes, quantos ovos e o "Abrir a chocadeira");
    com ovo esperando, no alto do painel; vazia, junto do "Novo monstrinho", que é onde se nasce.
  - **A lista:** cada ovo com o desenho dele em 48 px, "Ovo da Reunião dos Filhos" (de onde veio), o que se sabe e quando
    chegou, e o Chocar (o principal com um ovo só; com vários, todos `ghost`). Desde 11/12/2026: o ovo lendário vem no
    cartão aceso do lendário (`li.prar-lendario`, a sombra de ouro no desenho) com o chip "Lendário"; o de sorteio diz
    "Raro ou melhor · 3,4% de lendário" (ou "Comum ou melhor · até raro", quando o lendário fica abaixo de 0,1%); o
    selvagem, "Comum".
  - **O ovo lendário tem casca própria** (`petEggDress`, 11/12/2026), em todo lugar onde o ovo aparece (a lista, a
    figura da chocadeira, o baú, a ficha e a abertura do nascimento): a casca vira ouro pela luz (cada tom do desenho
    sobe, na mesma ordem, na rampa `PET_EGG_GOLD.ramp`, do ouro na sombra ao quase branco), o contorno marrom-escuro, a
    cinta na cintura (a linha de cima branca do lado da luz e dourada clara, a de baixo na sombra do ouro) e a estrela de
    quatro pontas no alto, à direita; as pintas ficam as do bichinho (o tom bem mais saturado que a casca). Lê como "o
    ovo de ouro" a um olhar, na cena pequena e em 48 px. Testados: só o contorno e a cinta de ouro numa casca comum (a
    casca rosa do neutro com uma faixa amarela não se distinguia do ovo comum de longe). O **ovo de sorteio** mostra o
    piso de forma discreta: a cinta fina de 1 px na cor do piso (`PET_LOOT_GLOW[piso]`, o claro do lado da luz); o piso
    comum não marca nada. No **ovinho da chocadeira** (6×8, `petMiniEgg`), o lendário leva a casca nos tons do ouro e o
    contorno escuro, com a cinta clara na linha 6; o de sorteio, a cinta na cor do piso. O lendário vai sempre entre os
    três à vista.
  - **A abertura** (`petHatchShow`, a mesma para o ovo da chocadeira, a pipeline e a fusão; o canvas de 64×48 do visor, a
    16 quadros por segundo, para o pixel andar inteiro), nos três tempos dos efeitos:
    - a antecipação: a manivela gira, a lamparina acende e o ovo balança no ninho, enquanto o servidor responde (no mínimo
      0,9 s); depois a redoma sobe e some;
    - o suspense, pela raridade (`PET_HATCH_SUS`: comum e incomum, duas sacudidas em 1,5 a 1,7 s; raro, três em 2,3 s;
      épico, três em 2,9 s; lendário, quatro em 4 s): cada sacudida mais forte, a última com o pulinho; a rachadura cresce
      em quatro estágios (`PET_HATCH_CRACK`) e, da segunda sacudida em diante, vaza a luz da raridade (`PET_HATCH_RAMP`),
      com o halo em volta; o épico e o lendário soltam os raios da rachadura; o lendário escurece o visor em volta, sobe o
      feixe de ouro com as estrelinhas e para de mexer por meio segundo antes de estourar (o silêncio);
    - o impacto e a dissipação: o clarão branco, depois na cor da raridade, os cacos voando nas cores da casca, ele no
      ninho entre as duas metades da casca (o fundo em zigue-zague à esquerda e a tampa virada à direita), as estrelinhas
      em volta (uma por estrela, mais três brancas no brilhante) e, no lendário, as quatro estrelas de quatro pontas.
    - O nome vem no fim, embaixo dele ("Dê um nome", com o nome sugerido), no ovo da chocadeira; na pipeline e na fusão, o
      nome vem antes, como já era. Um toque no visor pula para o fim; com "reduzir movimento", vai direto ao fim.
  - **A fusão** ganhou a mesma abertura (antes era só uma frase). Ela não traz o desenho do ovo: a casca sai pintada nas
    cores dele (`petEggArt`, a elipse do ovo de `petart.egg` com as pintas).
- **O troféu da Arena: onde está e com quem** (25/11/2026; o dono: "tem algum identificador visual do local que o campeão
  da arena está atualmente? ... no mapa saber que o campeão está no vulcão e ao ir pro vulcão seria legal saber com quem tá
  o troféu (uma aura ao redor do bichinho talvez?)"). A conta campeã de ontem tem o troféu o dia inteiro, e a defesa do
  lugar onde o bichinho dela está anda mais depressa. Duas marcas, uma para cada pergunta:
  - **No mapa, onde:** a tacinha de ouro (o ícone `taca` de `PET_ICONS`, 9×8: o bojo, as alças, a haste e o pé) antes do
    nome, dentro da pílula do pino (`.petpincup`, só com `q.cup`). É o ícone solto, sem pílula própria, de propósito: o
    baú do prêmio (`PET_LOOT_ART.premio`) é o desenho fora da pílula e é para abrir; o "!" e o grau do chefão são pílulas
    de texto. Ouro `#f6c64a` com a sombra de 1 px no pino escuro; no pino marcado (branco), o ouro escuro `#a4701e`. Fica
    também no celular estreito (é o que responde "onde").
  - **Na cena, com quem:** o bichinho do time com `trophy` (`D.data.team`) ganha o contorno de ouro de 1 px em volta do
    desenho (o quadro pintado todo em ouro, `PET_TROPHY_GOLD`, posto 1 px para cada lado atrás dele), que respira devagar
    (de 55% a 90%, uns 5 s por volta), e o anel de ouro no chão, aceso do lado da luz (`petRing`, raio 10), atrás; na
    frente, a cada 3 s, a estrela de quatro pontas (`petStar4`, raio até 3) acende num ombro, um de cada vez
    (`petTrophyBack`, `petTrophyFront`). O contorno segue o tranco do ataque, e o anel fica no pé. Não briga com o
    lendário (os pontinhos que sobem, que continuam), nem com o anel grande do chefão chamado, nem com o combate (não pisca
    no ritmo dos tiros e não tem cor de elemento). Caído na sobrevivência ou escondido, sai. Com "reduzir movimento", o
    contorno e o anel ficam parados e a estrela sai.
- **Os desenhos de lista** (a miniatura do bichinho, a comida, o item) saem do mesmo desenho da cena, ampliados um
  número inteiro de vezes.
- **O Elixir do avesso** (24/11/2026, a sugestão #20; o dono: "Precisa de ícone, sem isso perde total sentido"). O frasco
  redondo de gargalo comprido e rolha, com dois líquidos em redemoinho, um entrando no outro: o laranja quente e o azul
  frio, em S (`PET_FOODS.elixir`). A ideia é o par que troca de lugar, sem seta nem texto. Testados e descartados: o S de
  yin-yang com uma gota de cada cor na outra (em 12×12 a gota vira sujeira), as metades trocadas em quatro quadrantes
  (lê como xadrez ou bandeira), a faixa na diagonal (lê como o sinal de proibido) e as setas em volta do frasco (em 12×12
  viram duas espadas; em 16×16 sairia de outra escala de pixel que o resto da lista). **As duas cores são fixas, nunca as
  do par do bichinho:** o elemento é palavra fora da cena (seção 1, as paletas), e na ficha o par vem escrito ("Raio
  lidera, Sombra em segundo"). Aparece em 48 px (4 vezes, como o equipamento) na linha do boticário e na ficha, no bloco
  "Os dois elementos", e na cena ele toma o frasco inteiro (o `comer` com `sip`, como o guaraná). Na mesma conferência:
  o remédio forte e o tônico saíam com o desenho do biscoito (o `PET_FOODS` não tinha os dois, e o `petFoodCanvas` cai no
  biscoito). Agora são os da barraca: o vidro grande e vermelho com a cruz, e o tônico, com silhueta própria (baixo, de
  ombro reto, rosa e com bolhas), para os dois frascos do boticário não se confundirem.
  Fica de fora por ora: a barraca do boticário (o nível 6 já leva o açaí, e o balcão não tem vão) e a mochila (`RESOURCES`,
  que ainda é só texto: quando ganhar desenhos, o elixir entra com este).
- **O Elixir do avesso é lendário** (o dono, 25/11/2026: "Esse elixir do avesso precisa ficar com aspecto de lendário").
  Nenhum brilho novo: ele usa o tratamento de raridade que já existe, como o néctar dourado. No desenho, a rolha e o anel
  do gargalo em ouro (a rampa do lendário, `#fff2b0`, `#f6c64a`, `#c0801a`) e as três faíscas brancas da comida rara
  (`rare: 3`); o redemoinho fica igual. Na linha do boticário e na ficha, a linha `prar prar-lendario` (o fundo dourado
  que pulsa, o reflexo, as faíscas, o nome em degradê e a moldura acesa no ícone) e a pílula "Lendário" (`petRarChip`).
  Na ficha, o título da linha passou a ser o nome do item, e o par ("Raio lidera, Sombra em segundo") foi para a frase de
  cima: com o degradê dourado no par, o lendário parecia ser o elemento. No gole, as dez faíscas da comida lendária,
  pelo `tier: 'lendaria'` do desenho (`PET_FX.comer` usa `fx.rare || spec.tier`), sem mexer no servidor. A raridade aqui
  é só visual: o preço e a regra não mudam.
- **Os elixires do molde e do esquecimento** (o dono, 14/12/2026: dois irmãos do avesso no boticário, lendários, um por
  semana; a lore em `docs/bichinho-lore/itens/elixires.md`). Os três dividem a rolha e o anel de ouro, as três faíscas, o
  `tier: 'lendaria'` e o `sip`; o que separa um do outro é a **silhueta do frasco**, para ler sem a cor (no cinza e em
  preto, os três são formas diferentes): o avesso é redondo de gargalo comprido, o **molde** é a cabaça de duas bolhas com
  a cintura de quatro pixels (a argila que a mão aperta), cheia de barro terracota, e o **esquecimento** é o vidro estreito e
  alto, de lados retos, com o lilás desbotado do cristal de memória no fundo e a névoa em pontilhado que fica mais rala até
  a rolha (o que se aprendeu evaporando; o pontilhado aqui é textura, não sombra). Testados e descartados: o molde com
  pintas de creme no barro (em 12×12 viram sujeira) e o vidro do esquecimento claro demais (`#c9d4e4`: a névoa sumia no
  vidro; foi para `#a9b4cc`). Nenhum dos dois usa o laranja e o azul do avesso.

- **Os três berrantes, um de cada cor, e todos lendários** (o dono, 07/12/2026: "Agora temos 3 berrantes mas os 3 iguais,
  coloca cada um de uma cor pra não confundir facilmente do jeito que tá hoje e coloca eles como lendários"). O chifre é
  o mesmo (`PET_ITEM_ART`), com as três faíscas do lendário, e cada um troca a paleta e ganha um enfeite que muda a forma,
  para ler também sem a cor: o Berrante fica de marfim com o bocal de ouro; o de reforço é de ferro azulado com um aro de
  bronze no meio do chifre; o de comando é carmim com a borla de ouro pendurada embaixo. Na loja, os dois de baixo
  ganharam a linha `prar-lendario` e a pílula "Lendário", como o primeiro, e o título virou "Berrantes". Cada tela usa o
  seu: o botão "Chamar reforços" e o diálogo da defesa, o de reforço; o "Berrante de comando" da Reunião, o de comando (o
  ícone do alvo fica para quando o foco já está escolhido). A lore está em `docs/bichinho-lore/itens/berrantes.md`.
- **A Trombeta do Desafiante, da família dos berrantes e com silhueta própria** (o dono, 09/12/2026: "precisa ter um
  desenho diferente das outras trombetas, pode ser parecido pq elas são meio parecido mesmo"). Os berrantes são um chifre
  em U compacto; a trombeta é a corneta reta na diagonal de canto a canto, que é o comprimento máximo do 12×12 e a faz ler
  "mais longa" sem sair da medida. O que a distingue de relance, nesta ordem: a silhueta diagonal, a boca larga de ouro
  (o brilho de troféu; o miolo da boca é um tom quente de marrom, não o preto, senão a boca vira um furo e o desenho lê
  como uma lupa ou uma colher) e as duas pontas da fita penduradas embaixo, a vermelha e a azul. A fita em listras
  diagonais de um pixel virou xadrez nos rascunhos: o nó é de uma cor só e cada ponta tem a sua. Mesmo contorno, mesma
  luz e as três faíscas do lendário, como os berrantes. A lore está em `docs/bichinho-lore/lugares/arena.md`.
- **O bilhete da encomenda** (o dono, 07/12/2026: "Na encomenda do ferreiro, coloque alguma identidade visual"). Ao lado
  do texto da encomenda, o papel creme de 16×16 com a borda escura e o canto de cima dobrado, a peça riscada a carvão (o
  desenho do tipo de `PET_GEAR_ART` passado para quatro tons de sépia pela luminância, até a lente e o brilho fixos), a
  pedra pedida na cor dela (e anotada na margem, porque nem todo desenho tem engaste) e o lacre de cera vermelha no
  canto. Ele muda quando a pessoa troca o tipo ou a pedra (`onchange` do diálogo da feira). Sem material nem raridade: a
  peça ainda não existe.

- **A tela da cena em pé** (a Praça, 30/11/2026; o dono, depois de três rodadas de proposta: "Bota o nível e vida do
  lugar próximo ao nome do lugar... na versão web não precisa ter os overlay pra aproveitar melhor a tela"). No celular,
  tudo fica por cima da cena: em cima o lugar e a hora, a defesa logo embaixo do lugar, e as moedas e os objetivos à
  direita; embaixo, os cinco botões redondos soltos sobre a cena, sem faixa de fundo (o escolhido claro, os outros no
  vidro escuro, o nome com sombra), e o balão da frase acima deles. O balão é discreto, no mesmo vidro escuro dos
  botões, e tem um × que o fecha até a frase mudar (o dono, 30/11/2026: "esse balão da msg em Branco tá ruim, precisa de
  uma forma de tirar ele ou fechar"). A cena em pé enche a largura da caixa (a largura do desenho arredonda para cima,
  até 240), e o fundo da caixa é escuro: no celular de 430 px, os 200 de antes deixavam uma faixa verde de cada lado. Preso embaixo da cena, o painel largo e baixo do
  bichinho (`petTallUnderHtml`): o nome, o nível, a barra da experiência e o talento numa linha, e as quatro barras lado a
  lado; ele é da cena (escuro nos dois temas). No computador, nada fica por cima: a cena fica sozinha na coluna da
  esquerda, no tamanho dela, e o lugar, a defesa, a hora, as moedas, o bichinho e os botões vão para o cartão do lado
  (`petTallSideHtml`, `#pet-side`), em cima dos cuidados. Ao tocar outro bichinho, na expedição e na Arena, a cena volta
  para o arranjo de sempre.

- **Os baús do ateliê** (03/12/2026; o dono: "a parte do baú precisa de ícones dos baús de 80 e 100, tá sem apelo
  visual, vamos criar de 120, 140"). A identidade vem do ateliê da Mestra Agulha: é o baú da costureira, e cada um sobe de
  tamanho e de material, para que se leia "maior e melhor" antes do número. O de 80 é de tábua, de tampa reta, com as cintas
  de ferro e a fita rosa da barraca; o de 100, de tampa redonda, com as cintas e a fechadura de ouro; o de 120, de madeira cor
  de vinho, com as cintas e as cantoneiras de prata e o laço de fita azul amarrado em cima (a fita é do ateliê); o de 140, de
  veludo roxo capitonê (os botões em losango), com a moldura de ouro, a pedra turquesa na fechadura e o brilho em volta.
  Todos têm o contorno quase preto puxando o tom, a luz de cima e da esquerda (a coluna da esquerda e a beira da tampa um tom
  acima; a direita e a fresta, um abaixo) e a fechadura no meio, sobre a fresta. Pintados uma vez (`petChestImg`).
  O botão "Abrir baú" do Equipamento mostra o baú que a conta tem (03/12/2026, o dono: "no botão de abrir baú precisa
  por a arte do baú atual da pessoa"), em 24 px (`petChestOf(p.chest_cap)`). Quem não comprou nenhum tem o de 60, o de
  começo: tábua mais escura e ferro, sem fita, menor que o de 80.
- **O que fica em volta: as auras e as asas** (03/12/2026; o dono: "coisas que não modifica no personagem diretamente,
  exemplo auras em volta dele, ou asas espectrais"; aprovado com "toca aí"). A lore está em
  `docs/bichinho-lore/itens/em-volta.md`. Cinco à venda no ateliê, no tipo `aura` ("Em volta": um lugar só, junto com o
  rastro): a Brasa mansa (o anel de chamas baixas no chão), o Anel de bolhas (cinco bolhas em órbita na barriga), o Pó de
  estrela (quatro estrelas lilás em espiral, com o anel de pó no chão), as Asas de fumaça e as Asas de luz. As regras:
  - **Fora do corpo, e nunca como a raridade.** A raridade já tem o seu jeito em volta dele (a faísca do raro, os
    pontinhos que **sobem** do épico e do lendário). A aura comprada **gira** ou **fica no chão**; a asa fica nas costas.
  - **A profundidade:** a metade de trás da órbita se pinta antes do corpo, e a da frente depois (`petAround(…, 'back')` e
    `'front'`, no desenho de cada bichinho da cena). As asas só atrás.
  - **A asa é uma forma cheia**, não um leque de penas soltas (a primeira versão lia como patas de aranha): a borda de
    cima sobe até a ponta e a de baixo recorta as penas (`petWing`). Rasterizada na meia-grade, com o contorno onde a forma
    acaba, a borda de cima clara (a luz) e as penas um tom abaixo; a de fumaça se esfarela embaixo e solta fiapos na ponta,
    a de luz pisca um brilho. Sai do ombro: o meio da asa em 58% da altura do corpo, e a envergadura em metade da altura.
    **Opaca**: a transparência somava nas bordas do meio pixel e fazia grade.
  - **O meio pixel preso ao aparelho** (`petHalf`, `petSnap`): com a densidade ímpar (3 no celular), o meio pixel cai entre
    dois pixels do aparelho e a borda borrada vira grade. Cada desenho de meia-grade (o rastro, a aura, a asa, os ícones)
    guarda a escala da tela antes (`c.petD`), e cada meio pixel ocupa 1 ou 2 pixels inteiros do aparelho.
  - **O ícone** (`petVeilImg`): a silhueta de um bichinho na tinta do visor com a aura ou as asas em volta, no
    quadradinho de 48; o anel encolhe para caber (`r` = 0,78). A vitrine tira a folha e o GIF (`--parte emvolta`).
  - **Os preços** (25 mil as duas auras simples, 40 mil o Pó de estrela, 60 mil e 80 mil as asas) são um gasto de verdade
    para quem guarda centenas de milhares.
  - **A segunda leva** (03/12/2026, o dono: "Pode aplicar e ir pra próxima leva"): os Tentáculos de sombra e da maré e as
    Raízes vivas (70, 70 e 50 mil), o Vagalume (35 mil), o Orbe guardião (45 mil) e o Halo de luz (55 mil). O tentáculo é um
    braço que sai **do chão**, nunca do corpo (`petTentacle`): o contorno, a luz na esquerda, a sombra na direita, as
    ventosas (ou os nós) no lado de dentro e a ponta que enrola; dois atrás, dos lados, e um baixo na frente. A raiz é o
    mesmo braço, mais grosso e lento, com o broto na ponta. O vagalume dá voltas na altura da cabeça com o risco de luz, e
    a luz dele é em cruz, nunca um quadrado (o primeiro rascunho tinha um quadrado cinza). O orbe boia ao lado do ombro. O
    halo é um anel fino, com a sombra só embaixo (o primeiro, de contorno inteiro, parecia uma rosca), e a metade de trás
    passa atrás da cabeça.
  - **O alto da cabeça de verdade:** nos bichinhos de 384 px, o alto da caixa fica bem acima da crista, e o halo flutuava
    longe. O halo e o vagalume usam a âncora `crest` do manifesto (`petLayers.point`); sem ela, o alto da caixa. As asas
    seguem a altura do corpo, que já caía no ombro.
- **O ateliê vende só o rastro** (03/12/2026; o dono: "remove a parte de chapéu e tintas, nos novos bichinhos isso não ficou
  legal, quem comprou devolve dinheiro*5"). A tinta mudava o tom de um corpo que, nos personagens de 384 px, é desenhado à mão
  com a rampa dele, e o chapéu cobria a crista e os penachos, a silhueta deles. O que se vende para o visual daqui em diante
  fica fora do corpo (o rastro, e as propostas de aura em volta dele). As camadas `hat` dos manifestos, o `paint` e o `hat` do
  `petart.sprite` e o desenho do chapéu de explorador nos achados da expedição ficaram no código, sem uso (veja "Os
  problemas conhecidos").

## 8. Efeitos (VFX)

- **As habilidades da build** (21/12/2026; a v2 dos talentos foi ao ar sem desenho, e o dono perguntou se estava "algo único e
  diferenciado pra ficar evidente quando está sendo usado"; sobre onde desenhar: "não seria o fato de ter uma animação única
  indiferente do lugar onde for usar?"; e sobre o tamanho: "Pode ser tudo meio grande mesmo"). **Um desenho só por
  habilidade, o mesmo em toda luta.** As lutas (a Arena, a defesa, a Reunião, o covil e os chefões, que usam as reprises da
  defesa e da Reunião) guardam o registro `skills` (`[hora, quem, a habilidade, quantos pegou, ...]`; o modo leva a hora em
  que acabou de verdade, e o Meteoro, o ponto da queda) e chamam `petAbilityLayer`, que só pergunta onde está cada um. Para
  uma habilidade nova: o desenho em `PET_ABILITY_FX`, o ícone em `PET_ABILITY_ICONS` e o tempo em `PET_ABILITY`; nenhuma
  luta muda. A forma de cada uma se lê sem cor e em um segundo:
  - **Fúria:** a aura vermelha atrás do corpo, as labaredas de 2 px subindo pelas beiras até acima da cabeça, o chão
    vermelho e a marca da raiva piscando ao lado da cabeça; ao abrir, a onda; ao acabar, a fumaça cinza.
  - **Tiro certeiro:** a mira (anel com quatro marcas) que fecha no alvo e a linha pontilhada da visada durante o 0,8 s; o
    tiro sai numa linha reta de luz, com o clarão e as faíscas no alvo.
  - **Cambalhota:** o arco branco por cima dele, a poeira no pé e a estrela amarela do golpe que vai critar.
  - **Leque:** os três raios que abrem em leque e as três esferas do elemento girando em volta enquanto dura.
  - **Meteoro:** o anel no chão e a sombra que cresce no segundo antes (quem anda rápido sai de baixo), a pedra com o rastro
    do elemento caindo na diagonal, e a cratera, a onda, as lascas e o estouro do elemento (onde a luta já desenha o poder
    dele, como na Arena, o estouro é o do poder).
  - **Avatar do elemento:** a coluna de luz ao abrir, a aura do elemento atrás do corpo, o círculo duplo com as seis runas
    girando no chão, as chamas do elemento subindo e a coroa de três pontas.
  - **Investida de pedra:** o chão que racha em oito linhas, a onda de pedra, as lascas e a poeira; as placas de pedra em
    volta do corpo enquanto ele segura mais, que caem no fim.
  - **Brado:** as três ondas que abrem da boca, o "!" grande que pula e fica o tempo do chamado, e o chão laranja que chama.
  - **Carapaça:** a casca de mel, de borda grossa com a luz em cima à esquerda e os favos por dentro, que racha uma vez a
    cada quarto do tempo e estoura em lascas no fim.
  - Em toda habilidade, o ícone da habilidade sobe em cima de quem soltou, em pixel dobrado e na cor da build (o golpe
    `#ff7a5a`, o arcano `#c4a0ff`, o tanque `#f0c060`). O seu ganha o nome embaixo da cena, e a Arena diz na frase de baixo
    ("Lito soltou o brado!"). O tremor só no Meteoro, que é poder. Com "reduzir movimento", fica a marca parada (a mira, a
    casca, o círculo, o "!"), sem partícula nem tremor.
  - Na Ficha, cada opção da habilidade leva o ícone no medalhão (o da escolhida em épico). Os ícones são outro conjunto
    (`PET_ABILITY_ICONS`), porque `PET_SKILL_ICONS.furia` já é o do talento antigo e o do afixo "furioso".
  - A vitrine: `scripts/bichinho_vitrine.py --parte habilidades` (as nove pelo mesmo `petAbilityLayer`, a folha e o GIF).
- **A opacidade do poder subiu de novo** (21/12/2026, o dono: "nos colocamos os poderes meio opaco e eu já não gostei muito,
  até pode subir um pouco mais a opacidade de novo"): no chefão, de 60% para 75% (`PET_ON_BOSS.power`); na Reunião, o seu de
  60% para 75% e o dos outros de 45% para 55%. O combo ficou como ele aprovou (60%).

- **O rastro** (redesenhado em 03/12/2026; o dono: "a parte do rastro precisa ser feito um capricho melhor, hoje elas não
  combinam mais com o novo estilo dos personagens (Taku, Dante, Leiteiro) e dos lugar (praça)"). Antes, cada rastro era um
  carimbo de um pixel da cena, de cor chapada, sem contorno, todos na mesma linha do pé e na mesma idade: lia como uma fila
  de pontinhos ao lado de um personagem de 48 px. As regras de agora:
  - **A meia-grade.** O rastro se pinta com o pixel dos personagens novos (48 numa caixa de 24): cada pixel do desenho mede
    meio pixel da cena (`petTrailDraw`, que arredonda para a meia-grade e nunca borra). A cena e a camada dos efeitos têm
    densidade de 2 a 5, então o meio pixel é sempre um pixel inteiro do aparelho.
  - **O desenho de cada um** (`PET_TRAIL_ART`, `PET_TRAIL_PAL`): o contorno puxando o tom, a luz de cima e da esquerda (o
    pixel claro no alto à esquerda, o escuro embaixo à direita) e um brilho só. As estrelas são o brilho de quatro pontas
    em três tamanhos, que pisca; o coração, com o reflexo; a bolha, translúcida, que estoura em quatro gotinhas; a folha, em
    dois quadros (deitada e de lado), que roda, cai e assenta no chão, e uma em cada quatro é dourada; as fagulhas, três brasas
    que esfriam do branco ao vermelho escuro (`PET_TRAIL_HOT`); a nota, a colcheia ou a dupla, em onda; o arco-íris vira uma
    fita de seis cores em onda que emenda de um passo para o outro e afina de fora para dentro; a pegada, a pata. O rastro do
    chefão de evento (`rastro_chefao`), que não tinha desenho, é a chama de ouro com a ponta vermelha da coroa. Os três das
    botas lendárias ganharam a meia-grade também: a poça com a onda que abre e a gota; o vento em curva e a folha que rodopia;
    o estalo com contorno e o eco em arco rente ao chão.
  - **Cada marca tem a vida dela** (`s`, de 0 a 1, fixo por marca: o lado, o balanço, a altura e a cor), e nada sai em fila
    nem na mesma linha do pé. **Os três tempos:** nasce num estalo (o desenho pequeno no primeiro quadro), vive subindo ou
    caindo com o balanço, e some encolhendo para o desenho pequeno e apagando no último meio segundo (`petTrailAlpha`). Dura
    16 quadros (2 s) a 8 por segundo, na cena; para com "reduzir movimento".
  - **O ícone da loja é o próprio rastro** (`petTrailImg`): três marcas em idades diferentes no quadradinho de 48 do baú e
    dos únicos, no lugar do glifo de uma cor. A vitrine (`bichinho_vitrine.py --parte rastros`) tira a folha e o GIF a 8
    quadros por segundo.

- **Três tempos:** a antecipação (junta a força), o impacto (o pico: o clarão, o maior tamanho, o tremor) e a
  dissipação (some devagar, em partículas que perdem o tamanho e a cor). O golpe rápido pode pular a antecipação; o
  poder grande não (1,3 s).
- **O desenho do elemento em todo efeito:** a bola de fogo com fagulhas, a gota com o brilho, a folha girando, o raio
  que acende de uma vez, a bola de sombra com fumaça, a pedra em arco (`PET_SHOT_FX`, `PET_HIT_FX`, `PET_POWER_FX`,
  `PET_STATUS_FX`). As cores vêm de `PET_EL`.
- **O suco (*juice*) com medida:** o tremor e o clarão da cena (`PET_SCREEN`, `petScreen`) só no poder e no combo, mais
  fortes no combo. Efeito em toda ação cansa e esconde o que importa.
- **Os três tempos a 8 quadros por segundo** (23/11/2026, a reforma dos poderes, com a referência do pixelfx): o poder
  dura 1,3 s (uns 11 quadros) e o combo 1,6 s (uns 13). A antecipação é o `petCharge` (0,35 s antes: os riscos do
  elemento correm para ele, o anel no chão fecha e a bola de luz cresce em cima da cabeça). O impacto ocupa os dois
  primeiros quadros: o clarão (`petFlare`: o miolo branco, a borda do elemento e a cruz de luz, nunca menos que um quadro
  inteiro, senão some entre um quadro e o outro) e a onda de choque no chão (`petShock`), que abre rápido, assenta,
  afina e esfria do branco ao escuro do elemento. O corpo do poder vem depois, e a dissipação ocupa os últimos 25% a 30%.
- **A forma some em pontilhado** (`petFade`, o Bayer de 4×4 em 16 níveis): a coluna, a onda, os ramos, as pedras.
- **A luz, a fumaça e a sombra são translúcidas** (24/11/2026, o dono, vendo a segunda versão: "ainda longe da referência
  enviada, no número de riqueza de partícula, movimento, luz / translúcidez e sombra"). Isto muda a regra de antes (o
  efeito sem transparência): a luz do efeito é um brilho suave somado ao que está embaixo (`petHalo`, o degradê radial em
  `lighter`), a fumaça e a poeira são discos translúcidos com volume (a sombra embaixo à direita, o corpo e a luz em cima
  à esquerda) e o que está no ar deixa a sombra no chão (`petShade`: a pedrinha, o olho da Maldição, a bola do Plasma).
  O pixel continua inteiro: nada de desfoque nem de escala quebrada.
- **As partículas** (`petParts`, 24/11/2026): cada poder solta de 100 a 250, em emissores (`PET_POWER_PARTS`,
  `PET_COMBO_PARTS`), e o caminho de cada uma é conta (o arrasto, o peso e o chão, sorteados pela semente), não
  simulação: a reprise, a vitrine e o quadro pulado dão sempre o mesmo desenho. Os tipos (`PET_PART`): a faísca (o risco
  na direção em que voa, que para no chão), a brasa (pisca subindo), a labareda solta (encolhe e esfria pela rampa), a
  fumaça e a poeira (translúcidas, crescem), o ponto de luz (com o rastro e o brilhinho), a estrelinha, a pedrinha (com a
  face da luz e a sombra no chão), a gota (e o pinguinho no chão), a folha (vira caindo) e o que é puxado para o meio
  (`inward`, a força que se junta no começo do combo e o redemoinho do Abismo). A referência é o pilar de fogo do pixelfx:
  70 faíscas, 60 grãos e 14 fumaças só no estouro.
- **O movimento: a camada dos efeitos a 30 quadros por segundo** (`petLive`, `#pet-fxl`, 24/11/2026). A cena anda a 8
  quadros por segundo, que é o ritmo do sprite e da vida à toa (`petStep` anda a cada desenho, então a cena não pode
  desenhar mais vezes). O poder e o combo da defesa e da vida à toa se pintam numa tela transparente por cima dela, do
  mesmo tamanho, a uns 30 quadros por segundo e só enquanto há um na tela; com "reduzir movimento", nada vai para a
  camada e o efeito se pinta na cena, como antes. A arena da luta já andava com o relógio contínuo. A vitrine dos poderes e
  dos combos sai a 24 quadros por segundo, a camada de verdade.
  **O golpe de todo dia também vai na camada** (03/12/2026; o dono: "mesmo quando tem imune a sombra o golpe de fogo do
  leiteiro não aparece"). Ele voa em 0,25 s e acerta em 0,15 s: a 8 quadros por segundo, eram dois quadros de voo e um
  de acerto, e na Praça em pé (o voo de uns 90 px, o triplo dos lugares baixos) a bola pulava uns 45 px de um quadro
  para o outro e virava um piscar. Quem bate pouco, como o Leiteiro, sumia. Na camada são de 4 a 6 quadros por golpe,
  por cima do escuro da noite e do tempo. A regra: **efeito de menos de meio segundo vai na camada**, porque a 8 quadros
  ele não chega a ser visto. O rastro do golpe usa um passo fixo em pixels na direção do voo (`petShotBack`, 1,5 px por
  gota), e não uma fração da distância, que espalhava as gotas no voo longo.
  **A camada tem a densidade da cena** (`petSceneDensity`, 03/12/2026). Desde 02/12/2026 a cena se pinta com 2 a 5
  pixels do aparelho por pixel da cena, e `petLiveFrame` desenhava sem essa escala: o poder, o combo e o golpe saíam
  encolhidos no canto de cima, e o dono via "o poder do Leiteiro não aparece". Tela nova que recebe desenho em
  coordenadas da cena aplica a densidade dela antes de desenhar.
  **O clarão do acerto pisca e descansa** (`petHitFlash`, 03/12/2026). O corpo branco (`petBossCv` com `flash`) durava
  0,1 s depois de cada golpe; com o Taku batendo umas 17 vezes por segundo, um clarão emendava no outro, e a Sombra
  Faminta virou uma silhueta branca o tempo todo ("continua saindo errado"). Agora é um quadro de clarão e 0,6 s de
  descanso, por alvo: o golpe continua se sentindo, e o desenho continua à vista. Vale para o chefão de evento, os chefões
  do caminho e os monstrinhos.
- **A cor esfria com a vida** (a rampa `petHot`: o branco, o claro, a cor e a sombra do elemento): as faíscas
  (`petSparks`, que saem do ponto, caem com o peso ou sobem, com `g` negativo, e deixam um rastro um tom mais frio), o
  chão queimado da Labareda (do amarelo ao marrom) e a própria coluna de fogo, que começa branca no miolo e termina
  vermelha, soltando a fumaça. Cada partícula tem a vida dela (`petN`, fixo por partícula): nada sai em fila.
- **Sem forma fechada** (23/11/2026, o dono, vendo a primeira versão: "tô achando esse refactory visual muito geométrico
  ainda parece o que tínhamos antes"). Os efeitos que se leem como magia não têm elipse perfeita nem coluna reta: a borda
  ondula com o ruído (`petNoise`), cada linha tem a largura dela de cada lado (`petPool` nas poças e manchas, e a coluna
  da Labareda pixel a pixel), o anel de choque se quebra em pedaços e é mais grosso na metade de cá (`petRing` com
  `brk`), a faísca é um risco na direção em que anda, não um ponto, e o efeito acende o que está em volta (`petHalo`:
  o brilho suave; a primeira versão, em degraus, virava um alvo de anéis). O fogo é feito
  como no pilar de fogo da referência: oito tons do miolo para fora pela distância ao meio, os fios mais quentes torcendo
  por dentro, os pulsos que sobem, a borda rasgada (o tom mais de fora cai em metade dos pixels), o meio que balança com
  a altura, as línguas da coroa e as rachaduras acesas no chão, que esfriam em fuligem.
- **Os poderes, um por um** (o que mudou em 23/11/2026): a Estrela virou a estrela de quatro pontas (`petStar4`), que abre
  no clarão, encolhe e solta o pó de estrela, com os dois anéis; a Labareda ganhou o clarão, a terra que esfria, as
  brasas e a fumaça no fim; a Onda deixou de ser um morro azul e virou onda (a frente em pé, as costas descendo, a crista
  de espuma enrolando para a frente e a quebra em espuma); o Cipó trocou as bolinhas da ponta (pareciam pirulitos) por
  folhas dos dois lados e o broto em ponta, com a terra que espirra e as folhas caindo; a Corrente não tem mais quadro
  vazio enquanto cai (grossa no clarão, piscando no fim) e deixa o chão queimado e os estalos correndo; a Maldição ganhou
  o círculo de runas, as mãos com a borda da luz e o olho que abre, olha e fecha, mais perto do poço; o Tremor ganhou as
  faces de luz e de sombra nas pedras, as lascas que pulam e a poeira atrás.
- **O combo tem a cara dele** (23/11/2026, o dono: "queria que o combo mudasse visualmente"). Antes eram os dois
  poderes um em cima do outro, e o Vapor era fogo e onda juntos. Agora todo combo abre igual, que é o que diz "combo"
  de relance (`petComboIntro`: as duas bolas das cores giram para o meio em cima do círculo de runas, que fecha; no
  encontro, o clarão e os dois anéis, um de cada cor), e o resto é o desenho do par (`PET_COMBO_FX`), que conta o nome e a
  regra dele (`petpower._PAIRS`). A identidade é o nome: o desenho responde a ele.
  | Par | Combo | O desenho |
  |---|---|---|
  | brasa + mare | Vapor | o chão quente ferve e solta os bolos de vapor, do chão para cima, com os fiapos e as gotas |
  | brasa + folha | Incêndio | a fileira de línguas de fogo (`petTongue`) sobre os galhos e o chão queimado |
  | brasa + raio | Plasma | a bola de plasma que incha com os arcos na borda e estoura no anel grande |
  | brasa + sombra | Fogo-fátuo | as chamas de alma, roxas com o coração laranja, rodando em volta da marca escura |
  | brasa + rocha | Magma | a casca preta rachada, com as rachaduras acesas pulsando, a boca que borbulha e as pedras em brasa |
  | folha + mare | Pântano | a lama verde, os juncos com a ponta marrom, as folhas redondas e as bolhas |
  | folha + raio | Espinho elétrico | o Cipó, com o raio correndo de ponta a ponta |
  | folha + sombra | Espinheiro | os galhos quase pretos em arco, com os espinhos claros |
  | folha + rocha | Muralha | os blocos de pedra que sobem do meio para os lados, com a raiz enrolada |
  | raio + mare | Choque d'água | a poça, com os raios correndo do meio até a beira |
  | mare + sombra | Abismo | o redemoinho que gira e puxa, da espuma azul ao preto do fundo |
  | rocha + mare | Lamaçal | a coroa de gotas de lama, a poça molhada e a casca rachada nas beiras |
  | raio + sombra | Eclipse | o sol preto no alto com a coroa piscando, a sombra no chão e os raios que caem dele |
  | rocha + raio | Ímã | a pedra que flutua, as linhas de força tracejadas andando para dentro, as lascas puxadas e o baque |
  | rocha + sombra | Cripta | as lápides que sobem com a runa roxa acesa, e as almas escapando |
  | dois iguais | Ressonância | o poder maior, o eco que bate de novo em pontilhado e três anéis de vibração |
  | com a luz | Estrela cadente | a estrela cai do alto com o rastro na cor do outro, bate e o poder do outro sai maior (sem a abertura) |
  O tremor e o clarão da cena também vêm do par quando ele pede (`PET_COMBO_SCREEN`: o Eclipse escurece, o Plasma
  clareia, a Muralha treme mais); os outros usam os do elemento, mais fortes. Os feixes de quem soltou junto e o nome
  embaixo da cena (`petBanner`) continuam.
- **O tempero do arcano no poder** (24/11/2026, o dono: "nada deve ser só visual, o visual deve refletir o real"). Quem
  pende para o arcano solta o poder com uma parte do efeito do segundo elemento (`petpower.spiced`), e a reprise diz qual
  entrou (o `segundo` de `powers_log` na defesa e de `R.powers` na arena; null quando não entrou). O desenho mostra só
  isso, e na medida do que entra: o segundo vai **na beira do estouro, nunca no miolo** (o poder continua lendo como o do
  elemento dele) e cresce com a fração (`PET_SPICE`, o espelho de `petpower.SPICE` e `petarena.SPICE`/`SPICE_EL`: 50% na
  defesa, 25% na arena, 5% com a brasa de segundo na arena). Com A = fração / 0,5: as formas na beira são 4 × A (4, 2 ou
  nenhuma), as partículas e a luz vão na mesma conta, e o anel de choque na cor do segundo só aparece de 25% para cima.
  Na carga (`petCharge`), uma parte dos dez riscos é do segundo (5, 2 ou nenhum). A assinatura de cada um
  (`PET_SPICE_FX`): a brasa, as línguas de fogo e as brasas subindo; a maré, as poças molhadas e a coroa de gotas; a
  folha, os brotos que furam o chão (`petSprout`) e as folhas soltas; o raio, os estalos na beira e o salto da Corrente
  até quem levou; a sombra, as mãos de fumaça roxa e as almas; a rocha, as lascas que pulam do chão (`petShard`) e as
  pedrinhas; a luz, o pó de estrela. As formas somem no pontilhado (`petFade`); as partículas e a luz, sozinhas. Sem o
  tempero, o poder sai igual, pixel a pixel. O efeito de estado no alvo já vinha das marcas reais (`PET_STATUS_FX`).
- **O efeito também é pixel:** sem desfoque, sem transparência em degradê fino (o sumiço é o pontilhado do `petFade`). A transparência vale para a sombra de
  contato, o halo de luz (em degraus de elipse, como a luz do bichinho), a névoa e a coisa que passa na frente do seu
  (inteira, de uma vez).
- **O poder, o combo e o golpe no chefão saem menores e meio transparentes** (03/12/2026; o dono: "Combo pode parecer
  mais transparente, um pouco menor sim"; 04/12/2026: "O que acho que precisa de transparência talvez seja o golpe normal
  ou na defesa ainda, porque o combo em chefe me pareceu bom de transparência do jeito que tá"). Com um time forte sai um
  combo a cada 1,2 s, e o desenho dele (o Abismo, a nuvem escura) ficava no meio do corpo: o Kraken do covil sumia atrás
  dele quase o tempo todo. Quando o alvo é um chefão, o efeito inteiro passa por um véu (`petVeil`: pinta numa tela à parte
  e põe na cena com uma opacidade só, de uma vez, como a coisa que passa na frente do seu) e a escala cai (`PET_ON_BOSS`).
  Os chefões são o de evento, o chamado, a Rainha, um irmão da Reunião (o `px < 0` do registro) e, desde 04/12, o chefão
  do lugar, que anda no caminho da defesa (o `hops[0]` do registro é um `m.boss`).
  - O combo fica a 80% da escala e 60% de opacidade (o dono achou bom; não mexer sem ele).
  - O poder fica a 85% da escala e 75% de opacidade (era 70% até 04/12, 60% até 21/12; veja "A opacidade do poder subiu de novo").
  - O golpe de todo dia (o tiro que voa e o acerto) fica a 65% de opacidade. Antes ele não tinha véu, e uma rajada de seis
    postos virava uma mancha no meio do corpo.
  - No chefão do lugar, a escala do poder e do combo cai mais 20% (`PET_ON_BOSS.small`), porque o corpo dele tem a metade
    do de evento. Antes ele levava o poder cheio, que cobria o corpo inteiro: o quanto o efeito muda a cor do corpo caiu de
    uns 40% para uns 20% na rajada medida.
  - Na Reunião, a escala já era menor e só entra o véu. Nos monstrinhos do caminho, nada muda: lá o efeito é a leitura do
    acerto.
- **O acerto se espalha pelo corpo do chefão** (04/12/2026; o dono: "Os golpes podem não sair exatamente bem um em cima
  do outro? Exemplo bater um pouco deslocado do centro pra evitar de ter muito overlap de poder no mesmo lugar?"). Cada
  golpe, poder e combo que acerta um chefão bate num ponto do corpo, não no meio (`petSpread`, com os atalhos
  `petEventSpread`, `petBroSpread`, `petTrackSpread` e o `spreadL` da Reunião solta).
  - O ponto vem da semente do golpe: a hora e quem soltou (`petHitSeed`). Ele fica guardado, então é o mesmo em todos os
    quadros e na camada dos efeitos (`petLive`), e o número do dano vai junto.
  - O ponto cai sempre dentro da silhueta: o pixel e mais 2 px em volta, no corpo parado da fase 1. Ele vai até 30% da
    largura e 22% da altura do corpo a partir do meio de antes (`PET_SPREAD`). Fora do corpo, ele volta para perto do
    meio, em quatro passos.
  - Na Rainha do cerco, que não tem uma tela só, vale a caixa do corpo, sem a silhueta. Na luta solta ela é uma tela só
    (`petQueenCv`), e o `spreadL` usa a silhueta dela.
  - Nos monstrinhos do caminho, nada muda: o poder é em área, e o lugar dele é o do acerto. Numa rodada medida de seis
    bichinhos, dois poderes caíram juntos (a menos de 0,6 s e 8% do caminho) só 2 vezes em 30.
- **O clarão do golpe pinta só o corpo** (19/11/2026): o pixel opaco fica branco, e a sombra de contato e a poça no chão
  ficam como estão (`petBossCv`). Antes, o clarão de todo chefão virava uma mancha branca no chão.
- **O protegido e a bolha** (19/11/2026, a regra do nível 1000 em `docs/bichinho-imunes.md`): o monstrinho que não
  sente o próprio elemento anda dentro de uma bolha na cor do elemento a que ele é imune (`petSeal`, `PET_EL[m.immune]`).
  Ela abraça o corpo inteiro (a caixa dos pixels do monstrinho, mais 2 px), com o miolo clarinho atrás dele (22%), o anel
  na frente com a luz de cima e da esquerda, o brilho de 2 px em cima à esquerda e a borda escura (`k[0]`) só na metade
  de baixo e da direita, que é o que a deixa ler no chão de neve do Pico. Ela não pode lembrar a casca do blindado (a
  placa cinza em cima), o pisca do esquivo nem os efeitos de status (que ficam em cima da cabeça): por isso é o corpo
  todo dentro de uma forma, e não uma marca. Um brilho corre pelo alto do anel a cada 4 s (parado com "reduzir
  movimento"). Pintada uma vez por espécie, elemento, jeito e lado, como o monstrinho. Testamos o contorno do recorte
  (some na neve com o raio e a rocha; o duplo parece "selecionado") e o anel tracejado (parece frágil): a bolha cheia
  com a borda escura venceu.
- **O golpe que não pega (o acerto de `flag` 10):** o golpe comum voa como sempre e, no lugar do acerto, bate na bolha
  no lado virado para quem atirou: o anel acende (branco em cima, a borda escura em volta) por 0,2 s, a estrela de
  quatro pontas com a borda escura do elemento e o miolo branco fica 0,3 s, e três faíscas espirram para fora caindo um
  pouco (`petSealTink`). Sem número e sem o clarão branco do corpo (ele não apanhou). O poder, a faísca que salta e o
  espinho não voam: só batem. O servidor manda o tipo do acerto segurado na sexta posição do tiro. Com "reduzir
  movimento", fica a estrela, sem as faíscas. O erro (`flag` 3) continua o sopro branco em cima: um é "não acertou",
  o outro é "acertou e não pegou".
- **O que entra ou sai sem esticar o pixel:** a gosma que se levanta da poça e a Gosmatriz que afunda nela são o mesmo
  desenho, recortado na linha do chão e subindo ou descendo, nunca ampliado ou achatado (o que daria pixels de tamanhos
  diferentes).

- **O momento de cada chefão** (23/11/2026; o dono: "hoje eles tão um saco de pancada"; a regra em
  `docs/bichinho-chefoes-momentos.md` e `petdefense.MOMENTS`): de 30 em 30 s o chefão do campo faz a coisa dele, e os três
  tempos são **os mesmos para os doze**, para a pessoa aprender uma vez: o **aviso** (1 s antes: o "!" amarelo com o
  contorno escuro em cima da cabeça, nunca atrás da faixa da vida, e a pose de antecipação), o **momento** (o desenho de
  cada um) e a **janela de cansado** (ele baixa 2 px, para de flutuar e sua: as gotas azuis caindo dos dois lados da
  cabeça). O nome do momento ("Tempestade!") e o "Cansado: leva 50% a mais" saem na linha de baixo da cena (`petBanner`),
  sem tremor: o suco fica no poder e no combo. O código: `petMomentAt` lê `replay.moments`, `PET_MOMENT_FX[chave]` tem o
  `body` (o corpo no lugar do de sempre: sumir, afundar, apagar), o `over` (por cima dele), o `ground` (no chão, por cima
  das coisas do pé dele) e o `scene` (a cena inteira, por cima dos bichinhos); `PET_MOMENT_STRIKE` é o golpe em cada
  posto (`boss_log` com "momento"). As medidas saem do que está pintado na tela do chefão (`petOpaqueBox`), não da tela
  com a folga em volta: a casca do Golem pela tela inteira cobria meia cena.
  | Chefão | O momento na cena |
  |---|---|
  | Ave-trovão | sobe e some; a sombra dela (o corpo e as asas) corre no chão; o raio cai do alto da cena no posto, com o anel no chão antes e a fumaça depois; na janela, desce |
  | Grifo | dois anéis de traços brancos com a sombra azul embaixo, girando em sentidos contrários; a rajada no posto (as linhas de vento nos olhos) |
  | Escorpião-rei | afunda cortado no chão; o montinho de areia (com o contorno escuro) anda até quem ele vai picar; no tempo, o ferrão sai debaixo dele (e o veneno de sempre); na resposta, é arrancado depressa, com a areia voando |
  | Dragão de Brasa | o peito aceso e as brasas subindo; a bola de fogo da boca no posto (o mesmo sopro) e o chamuscado; na janela, a fumaça cinza sem fôlego |
  | Golem Colossal | a casca de pedra fecha de baixo para cima (três tons, a luz em cima e à esquerda, as juntas), uma rachadura com a brasa de dentro por combo, e o estouro em pedaços com o peso na resposta; no tempo, abre de cima para baixo |
  | Mamute de gelo | a nevasca na cena inteira (o branco que embaça e os flocos de dois tamanhos); no posto lento, a geada no pé e o floco girando em cima |
  | Kraken | some na nuvem de tinta (o corpo apagado embaixo); cada combo afina a nuvem, e ela se espalha no fim |
  | Sapo-rei | a língua estica, gruda e volta com o bichinho na ponta; ele some do posto (`D.gulp`) até ser cuspido, e a papada rosa balança. Na luta solta, desde 08/12/2026, o momento engole com o mesmo desenho do golpe da lore (a seguir, "A língua e a lama do Sapo-rei na luta solta") |
  | Sombra Faminta | o apagão de uma vez (sem desvanecer) com os olhos dela acesos, e a luz volta devagar; no posto, a sombra nos olhos |
  | Devorador | a boca aberta puxa as faíscas lilases para dentro e fecha um anel em cada combo que come |
  | Ent Ancião | as raízes (claras, com a sombra embaixo e o broto na ponta) correm do pé pelo chão; cortadas, se partem em lascas; no tempo, voltam para o pé |
  | Gosmatriz | a ninhada (as gosmas do caminho) e a bolha de gelatina em volta dela, que treme |
  A Rainha das Doze usa o momento da forma que veste. No cerco, só com o que vai por cima (o corpo dela não some nem
  afunda). Na luta solta (o chefão de evento, desde 07/12/2026), o mesmo desenho anda com o corpo; o que muda está na seção
  8, "O chefão de evento na luta solta". Lá, ela some, afunda e apaga como o filho da forma (o `body` do momento recebe a
  tela dela), porque luta como ele.

- **O golpe que tira vida** (30/11/2026; o dono: "Desenha mas usa de inspiração esse repositório aqui:
  https://github.com/patch-gg/pixelfx aprende com ele como fazer e depois adota prós chefão"; a regra em
  `docs/bichinho-chefoes-golpe.md`). O código é `petBossStrikeDraw` (chamado em `petDefenseDraw` quando a reprise tem
  `boss_strike`; a Rainha continua no `petQueenArcane`). As regras que vieram do pixelfx e valem para todo efeito novo:
  - **O golpe é uma cadeia de deixas**, como os "moves" de lá (carga → entrega → estouro): cada pedaço é um desenho
    pequeno que se reaproveita (`petStrikeGather`, a entrega de cada chefão, `petPowerFx`), e não um desenho só que faz
    tudo.
  - **O acerto cai na hora da regra.** A reprise sabe a hora da mordida (`bites`); a entrega começa `lead` antes
    (`PET_BOSS_STRIKE`), para o número, a barra e o estouro caírem no mesmo quadro. "O acerto fora de hora se acerta
    mudando a chave do acerto para a constante do próprio efeito, não para um tempo de olho." A pose de golpe do chefão
    (`atk` 2) vem quando ele solta, não quando acerta (`D.strikeLead`).
  - **A carga acelera chegando e pulsa antes de soltar:** os riscos correm para o ponto cada vez mais depressa (a
    distância cai com o quadrado do tempo, o risco estica), a bola cresce e bate duas vezes (o floco da nova de gelo
    deles), com a luz em volta. O quadro do estouro é branco por inteiro (`petFlare`, pelo menos um quadro da cena).
  - **A onda no chão é a metade de cá** de uma elipse achatada (`PET_WAVE_SY` 0,42): a de lá passaria por cima dele. A
    beira da frente é branca e quente, o resto esfria pela rampa do elemento e fica ralo no pontilhado de 4×4 (o alfa
    vira o limiar do Bayer, como o `dot` deles), com a borda escura do lado de fora para ler em neve e em areia
    (`petWaveBand`). Ela abre com a desaceleração cúbica (`petWaveR`), e quem está mais longe apanha depois: a hora de
    cada um sai da conta inversa (`petWaveAt`), e a mordida espera a beira chegar (`D.biteLag`). A faixa fica no chão,
    embaixo dos bichinhos; o que ela levanta (`PET_WAVE_BITS`, pelo elemento: fogo, gotas, folhas, faíscas, fumaça,
    pedrinhas) vai na camada dos efeitos, por cima.
  - **O acerto cai no meio do corpo de quem apanha** (03/12/2026): o `petDefEventPoint` devolve o "pé" do chefão como o
    de um monstrinho (o golpe acerta 8 acima dele), e esse pé sai do meio do corpo de cada um: o manto no Kraken, 13 de
    `z` acima do pé nos outros (`PET_BOSS_CORE`: 9 no Escorpião e 10 no Sapo-rei, baixos). Era o pé menos 18 para todos,
    e nos altos o golpe, o poder e o combo caíam no chão. Conferido sobre o desenho de cada um, com o retângulo pintado
    (`petOpaqueBox`) ao lado. A Reunião continua no `petReuHit` (o pé menos 10), no tamanho menor dela.
  - **Um acerto precisa de um corpo que reage:** o clarão de um quadro no alvo, o anel no pé, as faíscas que caem
    (`petStrikeHit`) e o pedaço da vida que some fica branco um instante na barra antes de sumir (`petSurvivalDraw`).
  A tabela abaixo é a de 30/11/2026; desde 04/12/2026 o golpe de cada um é o da regra seguinte ("O golpe de cada chefão,
  o mesmo no covil e na Reunião"), e o poder do elemento no alvo saiu: o estouro é o de cada chefão.
  | Chefão | O golpe |
  |---|---|
  | Dragão de Brasa | a bola de fogo da boca (o sopro de sempre) e a Labareda no alvo; antes, a boca acende |
  | Ave-trovão | a carga de raio na crista e o raio de sempre até o alvo, com a Corrente |
  | Escorpião-rei | o veneno do ferrão (o de sempre), com a luz acendendo antes, e a Labareda no alvo |
  | Sapo-rei | a carga verde na boca, a língua que estica (com a barriga, em três tons), estala no alvo espirrando baba e volta |
  | Ent Ancião | a raiz corre por baixo do chão do pé dele até o alvo, com a terra pulando na ponta e os brotos, e o Cipó fura ali |
  | Mamute de gelo | o jato de água gelada da tromba, em arco, com a ponta de espuma e as gotas que se soltam, e a Onda no alvo |
  | Os seis da onda | a carga no meio do corpo, o quadro branco, e a onda no chão no elemento dele (a Gosmatriz sem elemento, perolada) |
  - **O Golpe firme quebrou** (`boss_log` "interrompido"): a estrela dourada na cabeça de quem quebrou e o risco dourado
    que sobe até a boca do chefão, chegando quando ele ia soltar; a bola estoura (`petStrikeFizzle`: o clarão dourado, as
    lascas que caem apagando, o anel que racha e a fumacinha) e a entrega não sai. O "quebrou!" continua em cima dele.
  - **Quem cai e volta** (`post_out`): no baque, o clarão cinza e a poeira para os lados; deitado, as estrelinhas tontas
    rodando em cima (as de lá mais apagadas) e o relógio no chão, um anel cinza que acende em dourado até a volta, com os
    segundos do lado (`petDownFx`). Meio segundo antes de voltar, a coluna de luz desce até ele (só 40 px, para não passar
    por cima do chefão); na volta, o clarão, o anel dourado no pé e as estrelinhas subindo (`petRiseFx`).
  - **No encontro**, o ícone `numso` (a seta que desce num bichinho) e o `onda` (os arcos sobre três).

- **O golpe de cada chefão, o mesmo no covil e na Reunião** (04/12/2026; o dono, vendo a Reunião solta: "os golpes dos
  chefes precisam ser especiais visualmente também, indiferente de onde tá sendo a batalha se é do covil de evento ou do
  trio. Manda o agente de arte trabalhar olhando o que é o golpe e consultando o https://github.com/patch-gg/pixelfx de
  referência"; e o rumo: "grande chance de esse modelo estilo arena ser nosso modelo final pra todos chefe, tanto covil
  quanto de evento"). Antes, o covil desenhava o golpe em três pedaços que não conversavam (o ataque de longe de
  `PET_BOSS_SKILL`, a entrega de `PET_BOSS_STRIKE` e o poder do elemento no alvo), e a Reunião, em outros (os riscos
  genéricos do sopro e das raízes, a onda roxa da tinta, o anel de geada no pisão do Golem): quem dividia a regra dividia
  o desenho. Agora cada chefão tem um golpe, o da identidade dele, numa função só, chamada pelos dois lugares no tamanho
  de cada cena. As regras:
  - **O código:** `PET_BOSS_MOVES[chave]` (`kind`, o golpe da regra; `early`, quando a carga começa; `lead`, quando ele
    solta; `len`, quanto fica; `area`, se no covil é a onda em todos) com `draw(c, o, T, q, tk, layer)`. `petBossO` monta
    quem solta (o pé, o tamanho, a fase, o lado, o ponto do próprio desenho de onde sai, `petBossSrc`, o achatado do chão e
    a escala `s`: perto de 1 no covil e de 0,55 na Reunião); `T` são os alvos (o pé, o meio do corpo, o principal e a hora
    em que a onda chega em cada um, `petBossAim`); `q` é o segundo em relação à hora da regra (a carga é negativa). As
    camadas: `floor` (a marca no chão embaixo de quem apanha), `far` e `ground` (a metade de lá e a de cá da onda) e `air`
    (o resto, na camada dos efeitos, `petLive`, andando com quem apanha na Reunião). `petBossMoveDraw` escolhe a camada e,
    com "reduzir movimento", desenha só o anel parado no alvo. Quem chama: o covil em `petBossStrikeDraw` (o ataque de
    longe do chefão de evento não se pinta mais à parte: o golpe dele já leva a carga e a entrega; o escuro da Sombra e do
    Devorador, a cura do Ent nos monstrinhos e as crias da Gosmatriz continuam, porque pegam o lugar), a Reunião em
    `petReuFreeDraw` e a vitrine na parte `golpes`. Levar ao modelo solto é passar o `o` e o `T` da arena: nada a redesenhar.
  - **A cadeia de deixas** (a de 30/11 continua): a carga no ponto do corpo (a boca, a crista, o ferrão, o sifão, o punho,
    a pata, a bengala, a lanterna), a entrega até o alvo e o estouro no alvo na hora da regra; o que fica no chão some
    devagar (a mancha, a poça, a raiz, o chão queimado). A pose de soltar vem quando ele solta (`lead`) e a de carga dura a
    carga dele (`petReuAct` lê o `early` do golpe na Reunião; o covil, o `D.strikeLead`). De área, o golpe sai quando a
    onda sai (o pisão bate, a tinta voa), e cada um apanha quando a beira chega nele.
  - **A rampa e a onda de cada um** (`PET_BOSS_LOOK`, `PET_BOSS_BITS`): a onda de área do covil e a onda de sempre do
    Escudo e do Curandeiro na Reunião saem na rampa do chefão e levantam o que é dele (a pedra, o gelo, a areia, as folhas,
    a tinta, a lama, a gelatina, as penas, a fumaça, as brasas da lanterna). No golpe da lore, cada alvo da onda leva
    também o que é só dele (`PET_BOSS_GRAB`: as mãos de sombra, os dentes do chão, a laje de pedra, a espuma, a bola de
    gelatina, o redemoinho). A onda de sempre (a cada 2,4 a 2,6 s) não leva esse extra: a identidade vai na cor e no que
    ela levanta, e o desenho cheio fica para o golpe da lore.
  - **O golpe de sempre do Golpe** (o porradeiro da Reunião, a cada 1,2 s, num só) é o de cada um (`PET_BOSS_MELEE`): as
    garras que rasgam (`petClawRake`, da leitura do *claw swipe*: as marcas uma depois da outra, o miolo branco esfriando
    pela rampa, fechando das pontas para o meio e deixando a cicatriz pontilhada, com a sombra embaixo para ler em
    qualquer chão) em brasa no Dragão, em raio com a faísca na Ave-trovão, em vento com a pena no Grifo e em sombra na
    Sombra; o Devorador morde (a boca de sombra é dele). No fim da arrancada, as mesmas garras maiores, o clarão e o choque
    na rampa dele. O rastro do salto é o raio da Ave-trovão, o vento e as penas do Grifo e, nos outros, as cópias do corpo
    na cor de cada um (o fogo do Dragão, o roxo da Sombra e do Devorador).
  - **Quem divide a regra não divide o desenho:** o ferrão do Escorpião não é o sopro do Dragão, a lama do Sapo-rei não é a
    tinta do Kraken, o pisão do Golem racha a pedra e o do Mamute é de gelo, a arrancada da Ave-trovão é o raio e a do
    Grifo é o vento, o escuro da Sombra são as mãos e o do Devorador, os dentes.
  | Chefão | O golpe (a regra) | Antes, no covil | Antes, na Reunião | Agora, nos dois |
  |---|---|---|---|---|
  | Dragão de Brasa | o sopro, num só (sem bater 2 s) | a bola de fogo da boca e a Labareda no alvo | três riscos genéricos até o mais perto; a mordida de sombra; o salto com as cópias vermelhas | as brasas entram na boca, a bola de fogo em arco, o clarão, a explosão com as chamas e a fumaça, e o chão queimado com as rachaduras de brasa esfriando; as fagulhas nos outros; as garras em brasa e o salto em fogo |
  | Escorpião-rei | o ferrão, num só | o veneno do ferrão e a Labareda no alvo (lia como o fogo do Dragão) | os mesmos três riscos do Dragão; a onda na cor da brasa | a gota acende no ferrão, o bote, o veneno em arco (o risco grosso com a luz em volta), a picada (a estrela comprida que fura e o anel) e a mancha de veneno; a onda de sempre levanta a areia |
  | Sapo-rei | a lama (erram metade); no evento, a língua num só | a tinta roxa genérica saindo do meio do topo, a língua e o Cipó no alvo | a onda roxa da tinta, a do Kraken | o papo enche de lama, as bolas em arco com o pingo atrás, a coroa de lama e a poça no pé; de longe, a língua em quem ele escolheu; a onda de sempre levanta torrões de lama; o chefão do caminho (de dez em dez) cospe a mesma lama (`petSapoLama`). Na luta solta, desde 08/12/2026, a língua que engole é o golpe da lore e a lama vai na onda de sempre (a seguir) |
  | Kraken | a tinta, de área; desde 08/12/2026, os braços prendem quem ela pega (antes, empurrava) | a tinta do sifão e a onda azul do elemento | a onda roxa | o manto enche, as bolas de tinta do sifão em cada um, a onda escura na rampa dele e a espuma em cada um; quem ela pega fica preso nos braços (o braço que sai da poça de tinta, na seção 2, "O Kraken") |
  | Ent Ancião | as raízes: num só no evento (e a seiva que cura os monstrinhos); na Reunião, prendem | a raiz por baixo do chão e o Cipó no alvo | dois riscos marrom e verde; a onda verde | a bengala acende, a raiz corre por baixo do chão até cada um levantando a terra, e as raízes furam o chão em volta dos pés (as de lá atrás dele), apertam com o estalo e o broto e se esfarelam em lascas de casca |
  | Mamute de gelo | o pisão (atordoa os perto); no evento, o jato num só | as pontas de gelo, o jato da tromba e a Onda no alvo | as pontas de gelo e o anel de geada (o mesmo do Golem) | as patas batem quando a onda de gelo sai, as pontas estouram até cada um e os cacos voam; de longe, o jato gelado em quem ele escolheu |
  | Golem Colossal | o pisão, de área | a rachadura até cada um e a onda cinza genérica | a rachadura e o anel de geada do Mamute | os punhos batem quando a onda de poeira e pedra sai, a rachadura acesa de brasa (o núcleo dele) corre até cada um, e a laje fura o chão do lado de cada um, racha acesa e desmorona |
  | Ave-trovão | a arrancada; no evento, o raio num só | o raio da crista e a Corrente no alvo | o salto com as cópias vermelhas e o clarão vermelho; a mordida de sombra | a crista junta a carga e o raio cai (da crista no covil; do alto, no fim do mergulho, com o raio no caminho), o clarão, o chão rachado de luz e a Corrente pulando para os outros; as garras em raio com a faísca. Na luta solta, desde 10/12/2026, o raio em todo o time e o grande no mais frágil, e o mergulho sem dano (a seguir, "O raio e o mergulho da Ave-trovão na luta solta") |
  | Grifo da tempestade | a arrancada; no evento, de área | as fitas de vento até o alvo e a onda amarela do raio | o salto com as cópias vermelhas; a mordida de sombra | a faísca nas pontas das asas, as três fitas de vento com as penas e o redemoinho no alvo, e a onda de vento com as penas em todos; no mergulho, as linhas de vento; as garras em vento com a pena |
  | Sombra Faminta | o escuro, de área (na Reunião, some) | a luz puxada para a boca, o apagão e a onda roxa genérica | a mordida de sombra e o salto vermelho | a luz de cada um corre para a boca dela, a onda de sombra e as mãos que sobem do chão em volta de cada um; o apagão continua; as garras de sombra e o salto roxo |
  | Devorador do abismo | o escuro, de área; na luta solta, desde 09/12/2026, o escuro com a boca (a mordida num só) | a boca que fecha sobre a cena e a onda roxa genérica | a mordida (a dele) e o salto roxo | a lanterna incha e puxa a luz de cada um, a onda escura com as brasas da lanterna e os dentes que sobem do chão e fecham em volta de cada um; a boca sobre a cena e a mordida continuam. Na luta solta, a boca que fecha sobre a cena, a isca, a cabeça que morde e a fome (a seguir, "O escuro, a boca e a fome do Devorador na luta solta") |
  | Gosmatriz | a ninhada; no evento, de área | as crias no caminho e a onda perolada | a onda perolada e a ninhada | ela treme e incha (os anéis perolados e a carga no meio), a onda de geleia e a bola de gelatina que estoura em cada um; as crias continuam (a seguir) |
  A folha de cada um (a carga, a entrega, o acerto e o que fica, no tamanho do covil e no da Reunião, e o GIF a 24 quadros
  por segundo) sai da vitrine: `bichinho_vitrine.py --parte golpes`.
- **As crias da Gosmatriz na Reunião** (04/12/2026; o dono: "elas morrem em menos de um segundo e quase não se veem"; com a
  vida de 2,5 s do dano da sala, do `bichinho-design`, cada uma vive uns 3,8 s). Voam da bolsa que estoura até onde pousam,
  levantam da poça (`petGosmaBirth`, recortadas no chão, sem esticar o pixel), andam aos pulinhos viradas para o bichinho
  mais perto, piscam brancas quando o golpe de alguém chega nelas (o tiro, 0,25 s depois de sair) com a barrinha da vida
  em cima (a do caminho delas; aparece depois do primeiro golpe) e estouram em pingos, com a poça que some.
- **A ninhada que guarda a Gosmatriz na luta solta** (08/12/2026, proposta; a regra: o jeito que o dono aprovou, a
  Gosmatriz contra o alvo único e a favor da área, pela ninhada, em `petdefense.BOSS_TUNE["reigosma"]` e
  `petreunion.DEFENSE`). Na luta solta (o evento, o covil e a Reunião), a cria sente só a metade do golpe comum e do
  crítico (`soak`; o poder, inteiro, e ele pega as outras em volta), a guarda dela vale inteira (0,90) só enquanto há uma cria
  de pé e cai para 0,85 sem nenhuma (`window` "ninhada"), e a ninhada vem de 16 em 16 s, mais depressa furiosa. Quem joga
  precisa ver a janela sem texto novo: com a ninhada em volta ela está protegida; sem nenhuma, exposta. O desenho:
  | O quê | Como |
  |---|---|
  | Os trechos | `petReuPrep` junta, por irmão, os trechos com pelo menos uma cria dele de pé (`P.guards`, do nascer na regra à queda); fora deles, ela está exposta. A bolha, o estouro e as bolsas leem os mesmos trechos |
  | Protegida | a bolha de gelatina perolada em volta dela, refeita (era um anel de pontos claros a 70%, que quase não se via no chão da Praça): o domo que para no chão, a linha contínua na luz (branca em cima à esquerda, perolada no resto), a borda escura de fora a 50% (lê na grama clara e na pedra), o miolo ralo a 13% por cima dela e o reflexo, um risco branco por dentro, em cima à esquerda. Treme de 1 px. Abre em 0,3 s quando a ninhada sai (`petReuBubble`, com `u`) |
  | A última cria cai | a bolha estoura em 0,55 s (`petReuBubblePop`): a linha inteira branca no primeiro quadro, depois ela abre 22% e se rasga em pedaços (o ruído decide qual pedaço some), e doze pingos de gelatina saem da linha para fora e caem com o peso, com o respingo no chão. É a deixa da janela: o "agora" de bater nela |
  | Exposta | as bolsas murcham (em dois quadros: enchendo por 0,15 s, depois murchas), escuras e vazias, e enchem de novo até a próxima ninhada: murchas até 55% do tempo entre a queda da última cria e a próxima ninhada, enchendo até 90% e cheias no fim (`petGosmaPouch`; sem próxima ninhada na rodada, conta 16 s). A lore: ela gasta as bolsas para refazer as crias. No começo da rodada, sem ninhada ainda, ela começa exposta e as bolsas enchem até a primeira |
  | O golpe que afunda | o golpe comum e o crítico na cria voam como sempre; no toque, em vez do estouro do elemento e do branco, a ponta do golpe entra e desce 5 px dentro dela, na cor do elemento, apagando; a pele ondula (o anel achatado claro que abre, e um segundo menor atrás), duas bolhas de ar sobem e estouram na pele (`petGosmaSoak`, 0,45 s depois do toque, andando com ela). A cria cede 2 px e depois 1, recortada no chão, sem esticar o pixel, com o contorno descendo junto. No crítico, a ondulação é maior e o número (o seu) sai perolado e sobe menos: o golpe abafado |
  | O poder estoura | o poder e o combo na cria continuam como antes: o poder abre por cima dela e, quando ela cai, o clarão branco, a bolsa que estoura e os pingos (`petGosmaPop`). A cria que o poder acerta ainda pisca branca; só o golpe comum deixou de piscar |
  | O golpe que derruba | a cria cai na hora em que o golpe sai (a regra) e estoura ali; o golpe chega 0,25 s depois e não afunda em nada (sem a ondulação no ar) |
  | Reduzir movimento | a bolha parada e já aberta, sem o estouro; as bolsas sem o quadro de murchar; a cria não cede |
  A folha quadro a quadro e o GIF saíram de uma reprise de estúdio: a reprise de verdade do servidor de teste (um chefão
  de evento na Praça, Admin → Chefões) com só os golpes que interessam e as crias num lugar livre, servida no lugar de
  `/api/pet/defense` no Playwright, com o relógio da cena parado (`petDefTime` trocado, `petLive` desligado para tudo cair
  na cena) e cada quadro recortado da tela da cena. O antes roda o `app.js` do HEAD com a mesma reprise.
- **A língua e a lama do Sapo-rei na luta solta** (08/12/2026, proposta; a regra: o jeito que o dono aprovou, "contra quem
  luta sem tanque, castiga com tempo e não com dano", em `petreunion.SKILLS["lingua"]`, `LORE_SKILL` e
  `petdefense.BOSS_TUNE["saporei"]`). Na luta solta (o evento, o covil, a Rainha e a Reunião), o golpe da lore dele é a
  língua: a cada 12 s ela pega quem mais ameaça (`[t, k, "lingua", ...]` em `hits`) e ele fica 8 s na boca (`[t, i, "gulp",
  até]` em `fx`); a lama vai na onda de sempre do Curandeiro (`[t, i, "mud", até]`, 3 s, anda mais devagar). Ele não sai do
  lugar (`stride` 0): vira para o alvo e respira, sem andar. O desenho, o mesmo no evento e na Reunião, e o momento "A língua"
  engole com ele (`petSapoGulps`, a partir de `P.gulps` em `petReuPrep`):
  | O quê | Como |
  |---|---|
  | A carga (0,45 s antes) | ele abre a boca e a ponta da língua treme na fenda. Na luta solta, a pose de golpe dele é a `atk` 3: a boca aberta sem a língua pendurada do cerco, porque a língua, a bola de lama e o cuspe saem desenhados à parte |
  | A pega (0,22 s antes até 0) | a língua sai rápida e assentando (`petOut`), em três tons com a luz em cima e a ponta redonda (`petTongue`, o mesmo do golpe do covil), e gruda no meio do corpo pintado dele (`petGulpChest`: o filhote é baixo). Na hora da regra, o tique branco e a baba que espirra |
  | A volta (0,12 a 0,36 s) | o puxão de 1 px, e ela volta acelerando com ele na ponta, na pose machucada, com a ponta grudada por cima dele. Ele sai do chão na hora da regra, com o anel e a vida (`D.gulp`) |
  | Entra na boca (0,36 a 0,46 s) | quem vem de baixo (a sala fica embaixo dele) sobe pela fenda e some acima da beira de baixo da boca; quem vem do lado entra pelo canto. É recorte, não escala: o pixel não estica (`petGulpBlit`, `petGulpIn`) |
  | A papada cheia | quando ele some, a papada enche com um soluço (vai a 1,35 e assenta em 0,2 s) e fica embaixo da boca: o papo rosa (`PET_SAPO_PINK`, o rosa da cabeça dele na Rainha) com a luz em cima e à esquerda, a sombra embaixo à direita e o brilho, balançando de 1 px. Quem está dentro chuta: um calombo num dos lados, de vez em quando (embaixo pareceria um pingo). Dois dentro, ela fica maior. De boca aberta (a lama, a cura), a fenda escura vai por cima dela: o papo cheio embaixo da boca, e não uma língua para fora (`petSapoSacFree`). Na luta solta ela substitui a do momento (`PET_MOMENT_FX.saporei.over` fica para o cerco) |
  | O cuspe (0,32 s antes do fim) | a papada aperta e esvazia de uma vez, ele sai da boca pela fenda (recortado) e dá um pulinho em arco até o lugar dele, com a baba pingando atrás; na hora em que a regra o solta, ele pousa: o anel de baba no pé, os pingos que pulam e a pose machucada (`petSapoSpit`, `petSapoLand`) |
  | Pego de novo lá dentro | a regra pode pegar quem já está na boca (o momento logo depois da língua, ou a língua em quem o momento engoliu): ele não é cuspido, a papada pula de novo e o cuspe fica para o fim (`P.gulps` junta os trechos) |
  | A lama (a onda de sempre) | não é mais a faixa no chão: o papo enche de lama na boca, com o brilho verde do pântano (`petSapoCharge`), e ele cospe uma bola em arco em cada um, com o pingo atrás, que estoura em coroa no corpo na hora da regra (`PET_BOSS_ONDA.saporei`, `petSapoMud`; a bola no tamanho 0,75, porque o corpo da luta solta é menor que o do cerco) |
  | A lama no pé (`mud`) | um trecho só enquanto as ondas renovam (`P.muds`: a poça não pisca a cada uma). Embaixo dele, a poça marrom (19 px, a beira escura embaixo à direita, o brilho molhado à esquerda) e a bolha do brejo que sobe e estoura; na frente, a lama em volta dos pés, com os calombos (atolado), e os respingos que pulam a cada bola. No fim, ela seca no pontilhado. Nunca roxa (`PET_MUD`, `petMudMark`) |
  | Quem está na boca | não apanha à vista (a onda e a lama passam por ele; o número também), e a linha diz "Sapo-rei engoliu Musgo." e, quando é o seu, "Na boca do Sapo-rei · 6 s" (o castigo é o tempo) |
  | Reduzir movimento | sem a língua, o cuspe e os respingos: ele some na hora da regra e volta na hora em que ela o solta; a papada cheia parada e a poça sem a bolha |
  A folha quadro a quadro e o GIF saíram de uma página de teste que chama as mesmas funções (o sapo, um bichinho da sala e o
  chão do Pântano); a cena, de uma reprise do servidor congelada em cada segundo (os caminhos na resposta da entrega).
- **O escuro, a boca e a fome do Devorador na luta solta** (09/12/2026; a regra: o dono, depois da Reunião de 08/12, "ia atrás
  das contas fortes e nem fazia cócega", a ideia dele, "ele pode ter corta cura, isso ninguém tem", e, sobre trocar o escuro
  pela boca, "o momento sombra é o que a tela toda ficava escuro e aparecia a mordida? Aquele poder era legal e bem único
  dele, não gosto da ideia de remover"; em `petreunion.SKILLS["escuro"]` e `LORE_SKILL`). Na luta solta (o evento, o covil, a
  Rainha e a Reunião), o golpe da lore dele junta as duas coisas: a cada 7 s (mais rápido com a fúria) ele some no escuro
  por 1,5 s (`[t, k, até]` em `hides`, fora de alcance) e, no mesmo segundo, a boca morde quem mais ameaça e arranca 40% da
  vida dele atravessando a casca (`[t, k, "escuro", [[i, dano]]]` em `hits`), e deixa a fome por 14 s (mais que o intervalo da mordida: quem foi mordido não enche a vida antes da próxima), em que quem foi
  mordido não se cura (`[t, i, "fome", até]` em `fx`). Ele não come quem cai nem se cura pela mordida (`eats` é só da
  Sombra). O desenho sai da lore (o pescador do fundo: a isca atrai, a boca fecha) e é o mesmo em todas as lutas soltas:
  | O quê | Como |
  |---|---|
  | A isca (0,55 a 0,15 s antes) | uma faísca de âmbar sai da lanterna dele e voa em arco até em cima de quem ele escolheu, e para ali balançando, com a luz que pinga dela e o anel de âmbar que fecha no pé (`petDevoradorBite`, as camadas `floor` e `air`). É o aviso: a luz da lanterna caiu em você. Ele, na pose de carga (`atk` 1: a boca aberta e a lanterna quente e maior), pelos tempos de `PET_REU_LORE["devoradorrei:escuro"]` (`PET_DV_BITE`) |
  | A boca da cena (0,45 s antes a 0,7 s depois) | o escuro do evento antigo, na luta solta: a cena inteira escurece (82%) e as mandíbulas de sombra entram pelas bordas, com os dentes que se cruzam (a 15% da altura, e não a 40% do evento antigo, para o campo continuar à vista); fecha de vez na mordida, fica 0,2 s e abre em 0,5 s. Dentro, só duas luzes: a lanterna dele, com o halo de âmbar, e a luz da isca em quem ele escolheu (o furo no escuro, com a beira de 2 px a meia força, de 0,4 s antes a 0,3 s depois; os dentes não passam por cima dela). É ali que a mordida aparece (`petDevoradorNight`, `petNightVeil`, `petDevoradorJaws` com `deep` e `dim`; vem de `hides`, então o escuro sem ninguém de pé também fecha) |
  | O bote (0,15 s antes) | o corpo avança até 9 px na direção de quem ele morde e volta em 0,3 s (só o desenho, em `petReuBros`). Em quem ele morde, a cabeça dele de lado entra do lado dele, com o risco do bote atrás da nuca, e abre em volta: a casca de placas (grossa na nuca, fina no focinho, com as juntas e a borda acesa), a gengiva vinho, a mandíbula pálida e os dentes que nascem uns entre os outros, com a presa grande na ponta; a haste sai da nuca e a lanterna fica na frente, por cima do focinho (`petDevoradorChomp`, `petDevoradorStalk`). Abre como a do corpo: a de cima sobe e a de baixo quase não desce. Colado nele (o evento), a junta encurta até a boca de verdade dele, e a boca abre menos |
  | A mordida (na hora) | ela fecha de uma vez no meio dele, os dentes cruzados, o estalo (o clarão vinho e âmbar), o pedaço que voa (as faíscas na cor do elemento dele), a pose machucada e o número dourado (o grande); o tremor quando é o seu |
  | A volta (0,14 a 0,62 s) | a boca recua para o lado dele e some no pontilhado; a isca volta em arco para a lanterna, que incha uma última vez e apaga: ele segue sumido no escuro até o fim dele (`petDevoradorHide`, a pose 3, a lanterna só uma brasa; o momento não acende a lanterna enquanto ele está sumido). A isca volta âmbar, nunca na cor de quem foi mordido, e não sobe cura: a mordida não o alimenta |
  | A fome (14 s) | a boquinha dele presa na ponta direita da vida de quem foi mordido (7 px: a lanterna na haste, a casca, os dentes cruzados e a mandíbula pálida, `PET_DV_JAW`), e o que falta da barra fica vinho em vez de cinza (a vida que não volta). A cada 1,2 s, a cura tenta: a cruz verde sobe do corpo até a boquinha, ela abre, fecha na cruz, e a cruz vira cinza e cai em farelos (`petDevoradorHunger`). Não é uma ferida no corpo: a ferida de boca aberta, no rosto do bichinho, passava pela boca dele. Nada roxo (a tinta é do Kraken) nem de raiz (o Ent) |
  | O roubo de vida (0,42 a 1,2 s depois) | o pedaço que ele arranca vira vida dele (`drain`, 09/12/2026, o dono: "isso ajuda ele a ser um atacante único"). A isca volta para a lanterna levando o pedaço pendurado, na cor de quem foi mordido; quando chega, a lanterna se farta (o clarão de âmbar, o halo que abre e o bulbo maior), duas cruzes verdes sobem dela e o número verde com o quanto voltou aparece na ponta da barra dele, que acende verde. É a cura dele mesmo em `heals` (`[t, k, k, pontos]`, no segundo da mordida): sem a pose de cura do Curandeiro e sem a linha "se curou" (a linha da mordida conta). Sem roubo de vida, a isca volta âmbar e a lanterna só incha uma vez antes de apagar (`petDevoradorBite`, `fed`) |
  | A linha | "Devorador mordeu Taku no escuro." e, quando é o seu, "Mordida: sem cura · 4 s". "Comeu" é só da Sombra |
  | Reduzir movimento | sem a viagem da isca, o bote e a volta: a boca fechada nele, com a lanterna, de 0,1 s antes a 0,35 s depois; a boca da cena parada (80%) de 0,1 s antes a 0,7 s depois, sem fechar nem abrir; a boquinha fechada parada e os farelos da cura embaixo |
  As capturas saíram de dois servidores de teste com o Abismo e seis contas (o chefão de evento do painel e uma Reunião do
  painel no Abismo: o Golem, a Gosmatriz e o Devorador), com a cena congelada em cada momento da mordida. O que mudou junto:
  o que anda no corpo dos filhos na luta solta (`PET_BOSS_LIVE`: a lanterna, a chama) acompanha o balanço do corpo (`l.bob`);
  sem ele, a lanterna do Devorador ficava até 2 px fora da haste.
- **A refeição e o susto da Sombra na luta solta** (09/12/2026; a regra, aprovada pelo dono: ela "sai do escuro para comer",
  para ficar diferente do Devorador, que ataca de dentro do escuro; em `petreunion.SKILLS["some"]`, `meal` e `eat`). Na luta
  solta (o evento, o covil, a Rainha e a Reunião) ela some 3,5 s a cada 6,5 s (`hides`), e quando um bichinho cai perto ela
  sai do escuro e come por 1,5 s, à vista: o golpe comum a acha, e o poder ou o combo que a acerta comendo a espanta (não
  come, a cura se perde). A reprise traz `meals` (`[começo, irmão, fim, "comeu" | "espantada"]`), `scares` (`[t, irmão, quem
  espantou, cura perdida]`) e `eats` só no fim da refeição comida. A cena (`petSombraMealAt`, `PET_SB_MEAL`, chamada em
  `petReuBros` e em `petReuFreeDraw`) faz:
  | O quê | Como |
  |---|---|
  | A saída (0,2 s) | ela sobe da sombra do chão (a subida de `petSombraSink`, mais curta que a de 0,3 s do escuro), mesmo no meio da janela de `hides`: durante a refeição ela fica à vista, com o contorno e o clarão do acerto (é a hora do golpe) |
  | A refeição (até o fim) | o corpo chega até 8 px em quem caiu, desce 2 px e abre a boca (`atk` 2): curvada sobre ele, virada para ele. O rastro dela no chão até lá, com a beira lilás, a mão de sombra fechada em cima de quem caiu e o brilho dele (na cor do elemento dele) escorrendo em três gotas, em arco, até a boca, sem parar (`petSombraFeed`) |
  | O gole (comeu, 0,6 s) | o fim do comer de sempre (`petSombraCome` de 0,6 a 0,95): o clarão na boca e a cruz verde subindo; o número verde da cura na ponta da barra dela, que acende verde (o mesmo do roubo de vida do Devorador, na conta de `pts`). Depois ela volta em 0,3 s: afunda de novo se o escuro ainda vale, ou fica de pé |
  | O susto (espantada, 0,7 s) | o clarão e a onda de choque no pé dela na cor do elemento de quem espantou; o corpo recua 9 px para longe de quem caiu, sobe 5 px e apaga em 0,55 s (o primeiro quadro, branco: o acerto); a fumaça (doze fiapos de anil claro com a beira lilás, para ler no chão escuro) se solta, sobe para trás e desce de volta para a sombra no chão; o brilho que ela roubava volta em arco para quem caiu. Por cima das barras, o "!" grande na cor de quem espantou, do lado de lá, com os riscos do susto (`petSombraScare`, `petSombraScareMark`). Ela fica afundada até o fim do susto e depois volta em 0,3 s (de pé, se o escuro já acabou) |
  | A linha | "Sombra saiu do escuro para comer Taku." no começo (passa à frente de "Taku caiu.", menos quando é o seu), "Sombra comeu Taku." no fim, e "Dante espantou a Sombra da refeição." no susto (o peso sobe quando quem espantou é o seu) |
  | Reduzir movimento | sem a subida, o bote e a fumaça: ela à vista e curvada, a mão e as gotas paradas no arco; no gole, a cruz e o número parados; no susto, o clarão parado e o "!", e ela afundada |
  A reprise antiga (sem `meals`) continua com o comer de sempre a partir de `eats`. O cerco da defesa (`petSombraComeAt`) não
  mudou: lá ela continua comendo do escuro. As capturas saíram da cópia com dados reais, com uma sessão de evento na Gruta,
  nove bichinhos na sala e a rodada refeita pelo `petreunion.fight` com os mais fracos perto dela (só para ter as duas
  refeições), congelada em cada tempo.
- **O ferrão e o veneno do Escorpião-rei na luta solta** (09/12/2026; a regra: `petreunion.SKILLS["ferrao"]`, separado do
  sopro do Dragão; a lore diz que ele "não chega perto, porque o ferrão alcança de longe"). Na luta solta (o evento, o covil,
  a Rainha e a Reunião), a cada 8 s o ferrão crava em quem está mais colado nele, de qualquer distância: a picada pequena
  (`hits`, o golpe `ferrao`), a dormência de 1 s (`fx` `disarm`, o "sem bater" de sempre) e uma dose de veneno que pinga
  por 16 s (`fx` `veneno`; o pingo vem em `hits` como `[t, irmão, "veneno", [[bichinho, dano]]]`, uns a cada 0,5 s). Quem
  segue colado leva outra picada com a primeira dose ainda correndo, e as doses somam. A cena (`PET_FERRAO`,
  `petEscorpiaoLash`, `petVenomDrip`, `petVenomTag`, `petVenomDoses`, `PET_VENENO`, chamadas em `petReuBros` e em
  `petReuFreeDraw`) faz:
  | O quê | Como |
  |---|---|
  | A carga (0,55 s antes) | `PET_REU_LORE["escorpiao:ferrao"]`: o rabo arma para trás (`o.atk` 1) e o corpo recua 2 px; a gota de veneno acende na ponta do ferrão, pulsando, com a luz em volta |
  | O bote (0,14 s) | o rabo dá o bote (`o.atk` 2) e o corpo avança 3 px na direção do alvo; a cauda estica do ferrão dele até o meio do bichinho num arco baixo, quase reto (alto, ele se confundia com o próprio rabo quando o alvo estava atrás): gomos um tom mais claros que o corpo, com o reflexo de âmbar em cima, o veneno aceso correndo por dentro e a borda verde de veneno em volta (é ela que separa a cauda do corpo escuro e da areia); na ponta, a bolsa de veneno e a agulha curva |
  | A picada (0,12 s cravada, 0,26 s de volta) | a estrela comprida e o anel de veneno no alvo, o número da picada como o de sempre e o X cinza do "sem bater" em cima da cabeça por 1 s; a cauda volta encolhendo para o ferrão |
  | O veneno (16 s por dose) | a poça embaixo dele, a luz verde pulsando no corpo, as gotas que juntam e pingam até o pé e as bolhas que sobem ao lado da cabeça e estouram; na ponta da vida, uma gota por dose. Duas doses: quatro gotas mais depressa, três bolhas, a poça maior e a luz mais forte. A queda limpa as doses (a regra também) |
  | O pingo | o número pequeno em verde (`PET_VENENO.ink`), com a gota do lado, alternando os lados da cabeça e subindo devagar; sem o tranco do golpe, sem a pose de machucado e sem virar o chefão para ele |
  | A carapaça | o golpe comum que acerta resvala (o tique e as lascas de `petReuGlance` na cor da casca); o crítico racha: a fenda acesa em zigue-zague, cinco lascas da casca que pulam e caem e as faíscas de brasa (`petEscorpiaoChip`). Só o desenho: a conta da carapaça é da regra (`DEFENSE["escorpiao"]`) |
  | A linha | "Escorpião-rei cravou o ferrão em Taku." na picada; o seu, logo depois, "Envenenado · 2 doses: saia de perto" por uns 2 s; e "O veneno derrubou Taku." quando a queda vem com o veneno correndo e sem golpe nele naquele instante |
  | Reduzir movimento | sem a carga, o bote do corpo e o anel: a cauda esticada parada enquanto vale, a estrela, as gotas e as bolhas paradas, sem a luz pulsando |
  O veneno é verde-arroxeado (`PET_VENENO`), em todo contexto, desde 09/12/2026 (decisão do dono): em âmbar, a gota na
  ponta da vida e as gotas no corpo liam como chama num chefão de brasa. O esguicho da defesa e do evento, a bolsa do
  corpo e o ferrão do fim do momento usam o mesmo verde. A reprise antiga, sem o golpe
  `ferrao`, continua como estava (o `sopro` dele desenha o esguicho). As capturas saíram de um servidor de teste com cinco
  bichinhos nas Dunas e uma sessão de evento, congelado em cada tempo.
- **A casca do Golem na luta solta: só a rachadura entra** (10/12/2026; a regra: `petdefense.BOSS_TUNE["golem"]["seam"]`,
  a lore: "Só a rachadura entra: a pedra que racha deixa o golpe passar"). O combo de dois bichinhos no Golem racha a casca e
  passa inteiro (a guarda não o segura); o golpe e o poder de quem bate sozinho batem na casca. A reprise traz `cracks`
  (`[t, irmão, quem fechou o combo]`); o combo continua em `shots` com o tipo 5. A cena (`petGolemSeam`, `petGolemSeamTag`,
  `PET_GOLEM_SEAM`, em `petReuFreeDraw`) faz:
  | O quê | Como |
  |---|---|
  | A rachadura (0,6 s) | por cima do combo, no ponto do acerto: a fenda em zigue-zague abre em 0,1 s para cima, para baixo e para o lado, com a beira escura embaixo à direita e o núcleo das runas aceso por dentro (`PET_GOLEM.RU`, mais largo e mais claro perto do acerto), a luz do núcleo saindo, o estalo branco, seis lascas de pedra (a face clara em cima) que pulam e caem e o pó; depois fecha das pontas para o meio: a pedra se junta |
  | O número | o do combo que atravessou sai na cor clara do núcleo (e não no rosa do combo), com a fendinha (`PET_GLYPHS.seam`) do lado: o seu e o do seu par |
  | O resvalo | o golpe de quem bate sozinho no Golem: o tique e as lascas cinza de `petReuGlance`, sem fenda e sem luz; o poder sozinho, o mesmo, mais claro. Só na reprise com `cracks` |
  | A linha | "Tufo e Pingo racharam a casca do Golem." (o par vem do poder dele no mesmo irmão logo antes; sem o par, "O combo de Tufo rachou a casca do Golem.") |
  | Reduzir movimento | a fenda meio aberta e as lascas paradas, sem a luz e o pó |
  A reprise antiga, sem `cracks`, segue como estava (sem a rachadura e sem o resvalo). As capturas saíram de um servidor de
  teste com cinco bichinhos na Pedreira e uma sessão de evento, congelado em cada tempo.
- **O raio e o mergulho da Ave-trovão na luta solta** (10/12/2026; a regra: `petreunion.SKILLS["raio"]`,
  `LORE_SKILL["avetrovao"]`, e a arrancada sem dano, que voltou no mesmo dia por decisão do dono; a lore: "Quando sobe inteira, gigante, no evento, ela fica no alto e
  atira os raios de lá" e "ela carrega o raio na crista e nas asas e o solta no bichinho"). A cada 9 s a tempestade cai em
  todo o time: `hits` traz duas entradas `raio` no mesmo segundo, a dos outros e, por último, a do raio grande no mais
  frágil (a menor vida); se ele o machucou de verdade, o `stun` de 1,5 s no mesmo segundo (o choque). Quem tem vida segura
  o choque: leva o raio sem o `stun` (o choque vale de 10% da vida dele para cima). A arrancada é o jeito de ela chegar ao
  alvo: `dashes` traz o mergulho, uns a cada 8 s, até quem mais ameaça, e `hits` não traz golpe `arrancada` dela (sem
  dano). A cena (`PET_AVE_RAIO`, `petAveRaio`, `petAveZap`, `PET_REU_LORE["avetrovao:raio"]`, `petReuPrep` com `raios` e
  `zaps`, e `petAveDash` no mergulho) faz:
  | O quê | Como |
  |---|---|
  | A pose | a carga do raio é sempre a do alto (`atk` 3 em `petAveShape`: as asas para cima, o bico aberto e o raio estalando entre as asas e a crista, `petAveLive`), em qualquer tamanho; antes, abaixo de z 1,4, a carga virava a pose do mergulho. O mergulho tem a pose própria (`atk` 4: as asas para trás e o corpo esticado), de 0,2 s antes a 0,15 s depois da chegada, e vence a carga |
  | O mergulho | só deslocamento: o corpo vai do começo ao fim em 0,2 s, com as cópias pelo caminho e o raio que fica no rastro (`petAveDash`; no salto curto, menos de 10 px do fim, a cópia não sai, porque ficava em cima dela e a apagava). Sem a mira vermelha do pulo que bate, sem número e sem o tranco no bichinho. A linha: "Ave-trovão mergulhou até Pingo." |
  | O raio e o mergulho juntos | caem no mesmo segundo às vezes (a cada 9 s e a cada 8 s). A carga e o raio leem a crista de agora a cada quadro (a camada de 30 quadros passa pelo `D.moveRef`): se ela mergulha na carga, a bola da crista vai junto, e o raio sai da crista do mergulho, de onde ela chegou; a pose do mergulho dura só 0,35 s e volta para a do alto |
  | A carga (0,55 s antes) | a crista junta o raio grande (`petStrikeGather`); as pontas das asas acendem, com a faísca pulando |
  | O raio em todos (0,22 s) | as asas soltam o raio para cima e ele cai fino, do alto (64 px acima), em cada um, com o estalo lá em cima, o clarão pequeno e as faíscas |
  | O raio grande (0,34 s) | sai da crista até o mais frágil, mais grosso (o tronco dobrado), com o clarão maior; o número dele em dourado |
  | O choque (1,5 s) | dois arcos de raio que atravessam o corpo e passam da beira dele, trocando de lugar a cada quadro, com a sombra escura embaixo (lê no corpo claro e na neve), as estrelas tontas e a pose de machucado (parado) enquanto vale; pisca no fim (`petAveZap`). O choque não conta como ataque da Tempestade (`mfx`) |
  | Quem segura | o raio bate e escorre: as gotas de luz descem do meio do corpo até o pé e o anel amarelo abre no chão e se quebra; sem estrelas |
  | A linha | "O raio da Ave-trovão caiu em todo o time; Pingo ficou sem bater." ou "...; Pingo segurou o choque."; se o raio o derrubou, só "caiu em todo o time" (a queda tem a linha dela) |
  | Sem tremor | o raio não treme a tela nem a pisca (o suco só no poder e no combo) |
  | Reduzir movimento | sem a carga e as faíscas: os raios parados enquanto valem, o anel parado em quem segura e os arcos fixos no choque |
  Na Tempestade (o momento, sumida no céu), o raio cai do alto da cena. A arrancada da defesa do Pico (`petAveDash`) e o raio
  do evento antigo (`petAveStrike`) seguem como estavam. As capturas saíram de um servidor de teste com cinco bichinhos no
  Pico e uma sessão de evento, congelado em cada tempo.
- **As pontas de gelo do Mamute na luta solta** (11/12/2026; a regra: `petreunion.SKILLS["gelo"]` e
  `LORE_SKILL["mamute"]`, separado do pisão do Golem; a lore: "ele empina nas patas de trás, levanta a tromba e bate as da
  frente no chão, e o gelo do chão estoura em pontas até o bichinho"). Na luta solta (o evento, o covil, a Reunião e a
  Rainha), a cada 10 s: o mais perto fica atordoado 2 s (`fx` `stun`), e todos em volta (até 18 do corpo; ninguém perto, o
  gelo corre até o mais perto) levam o dano (`hits`, o golpe `gelo`) e ficam com o pé no gelo, o golpe 1,3 vez mais devagar
  por 20 s (`fx` `frost`, à parte do enrosco da Nevasca). Na defesa do caminho, o pisão segue como estava
  (`petMamutePisao`, `PET_BOSS_MOVES.mamute`). A cena (`PET_MAMUTE_GELO`, `petMamuteGelo`, `petIceSpike`, `petIceLife`,
  `petFrostFoot`, `PET_REU_LORE["mamute:gelo"]`, `petReuPrep` com `gelos` e `frosts`) faz:
  | O quê | Como |
  |---|---|
  | A empinada (0,38 s) | a pose 1 de `petMamute`: as patas da frente no alto e a tromba levantada; a neve cai das patas e o chão embaixo delas acende de geada |
  | As patas no chão (0,22 s antes do dano) | a pose 2; o baque é o anel branco que abre no chão (sem o clarão: o branco sobre a neve lia como um borrão) |
  | O anel de pontas | dois anéis de pontas de gelo em volta dele (6 no de dentro, 10 no de fora, no raio do golpe), que estouram da frente para os lados, ficam 0,3 s e afundam de volta no chão, sem cacos (com sete na cena, os cacos dos anéis viravam chuvisco). A metade de lá vai atrás do corpo; a de cá, na frente. A geada no chão abre com o baque e some em pixel |
  | A fila até cada um | do anel de dentro até o pé de cada um que pega, uma ponta a cada 7 px, uma atrás da outra; a última chega quando o dano chega |
  | A moita no pé | no da frente (o atordoado), três pontas grandes que seguram 0,6 s e quebram em cacos; nos outros, duas pequenas, 0,3 s |
  | A ponta | `petIceSpike`: o azul forte da casca (`PET_MAMUTE.I`), a face da luz à esquerda, o contorno escuro do lado da sombra e o pé escuro; o azul claro sozinho sumia na neve da Geleira |
  | O gelo no pé (20 s) | `petFrostFoot`: um bloco baixo de gelo em cada pé (3 px de alto), com a face de cima clara e a pontinha entre os pés; cresce em 0,25 s, brilha (a estrela pequena) a cada golpe que o renova e derrete nos últimos 3 s (encolhe, a poça embaixo e a gota que pinga). Os trechos se juntam: o golpe a cada 10 s renova os 20 s, então a crosta fica enquanto ele estiver perto, e por isso é baixa e sem nada em cima da cabeça |
  | Contra a Nevasca e o atordoado | a Nevasca (`petFrostMark`, o `slow` e o `chill`) é a linha de geada no chão e o floco girando em cima da cabeça; o atordoado são as estrelas tontas. O gelo no pé fica só no pé, em azul forte |
  | A linha | "Gelo no pé de Bolota e Musgo: golpe mais lento."; mais de dois, "Gelo no pé de Bolota e mais 4: ..." quando o seu está entre eles, senão "Gelo no pé de 5 bichinhos: ...". A frase do pedido ("As pontas de gelo prendem o pé de...: o golpe sai mais devagar.") cortava na pílula de 390 px |
  | Sem tremor | como o raio: o suco só no poder e no combo. O número do golpe sai dourado, como o do pisão |
  | Reduzir movimento | sem a empinada, os anéis e a fila: a ponta parada no pé de quem pegou enquanto o golpe pega, e a crosta parada (sem o brilho e a gota) |
  O pisão do Golem racha a pedra (a fenda acesa, a laje e a onda de poeira); o Mamute levanta gelo azul em pontas e não tem a
  onda de sempre. As capturas saíram de um servidor de teste com cinco bichinhos na Geleira e uma sessão de evento,
  congelado em cada tempo.
- **A queimada do Ent Ancião na luta solta** (10/12/2026; a regra: `petdefense.BOSS_TUNE["ent"]["burn"]`, a lore: "a seiva
  dele fecha qualquer ferida, menos a queimada: árvore tem medo de fogo"). Na luta solta (o evento, o covil, a Reunião e a
  Rainha), o dano de quem vence a Folha (a Brasa e a Sombra, `pet.edge`) não entra na ferida que a cura do Curandeiro fecha.
  A reprise não tem um campo para isso: a cena acha a queimada pelo elemento de quem bate (`d.team[i].element` contra o do
  Ent, `PET_WHEEL_EDGE`) em cada golpe dele no Ent (`shots`; o erro e o golpe no escuro não contam, e a sangria conta na
  linha sem deixar marca). A cena (`PET_ENT_BURN`, `petEntBurns`, `petEntHealBurns`, `petEntScorch`, `petEntSap`,
  `petEntLeaf`, `petEntSmoke`) faz:
  | O quê | Como |
  |---|---|
  | A marca | no ponto do acerto (o mesmo `petSpread` do golpe), andando com o corpo: o carvão torto (3, 5 e 3 blocos, em blocos de 2 px no corpo grande) com a fresta em brasa no meio, um fio em zigue-zague. Um ponto aceso no escuro lia como o olho dele (os olhos bravos são laranja): a fresta é o que separa. Na Sombra, a brasa é roxa |
  | O esfriar (9 s) | no acerto, a beira acesa um instante e a fagulha que sobe; a fresta esfria das pontas para o meio em quatro passos (amarelo, laranja, vermelho, vinho) e respira de vez em quando no fim; fria, vira cinza com a luz em cima e à esquerda, e some no pontilhado no último 1,5 s. Dura mais que os 5 s entre duas curas, então a cura sempre a encontra. As quatro mais novas de cada Ent |
  | A cura no Ent | as folhinhas novas brotam na casca (o caule que sobe e as duas folhas em V, verdes de broto, contra a copa velha dele) em três pontos longe das marcas: em cima da queimada não brota. Por cima, a luz verde e as cruzes de sempre (`petReuMend`) |
  | A fumaça | na cura que deixou queimada (houve queimada nos 5 s antes dela), cada marca solta um fio de fumaça cinza que sobe balançando: a seiva não fecha a queimada, e a marca segue |
  | A linha | "A seiva do Ent não fecha a queimada de Bolota e Gota." (os dois últimos que queimaram), uma por cura, no lugar de "Ent se curou." |
  | Sem tremor | nada de clarão nem tremor: o suco é a brasa pequena |
  | Reduzir movimento | sem a beira acesa, a fagulha e o respirar; a fresta esfria do mesmo jeito, as folhinhas já abertas e a fumaça parada em cima da marca |
  As capturas saíram de um servidor de teste com cinco bichinhos no Bosque (três da Brasa, um da Sombra) e uma sessão de
  Reunião, congelado em cada tempo, com os golpes antes de uma cura voltados para o Ent.
- **O fogo triplo do Dragão na luta solta: ele pede o tanque** (11/12/2026; a regra: `petreunion.SKILLS["sopro"]` e
  `petdefense.BOSS_TUNE["dragao"]["bare"]`, a lore: "Não corre atrás de ninguém: espera chegar perto e sopra"). Na luta
  solta (o evento, o covil, a Reunião e a Rainha), a cada 8 s o sopro vai no mais perto, com 2 s sem bater: sem Provocação,
  o fogo sai triplo; com ela, normal. A reprise traz `breaths` (`[t, irmão, bichinho, 3 ou 1]`: 3, o triplo; 1, o tanque
  segurou), no mesmo segundo do golpe `sopro` em `hits`; a luta sai idêntica com o campo (conferido com a mesma semente). A
  cena (`petDragaoFireball` com `hot` e `guard`, `petDragaoGuard`, `petDragaoScorched`, `PET_BOSS_MOVES.dragao`,
  `petReuPrep` com `blazes`) faz:
  | O quê | Como |
  |---|---|
  | O fogo triplo | os três tempos maiores: a puxada junta 9 brasas de 15 px (eram 6 de 10), a bola tem 6 px com o miolo branco e o rastro de 6 cópias, o clarão 13×9 (era 9×6), 14 brasas mais longe, cinco chamas até 1,1 s e duas fumaças; o chão queima 1,5 vez; o número sai dourado, como o dos golpes grandes |
  | Chamuscado (3,5 s) | as chamas no corpo enquanto ele não bate (duas até 1,2 s, uma até 2 s, piscando no fim), a fuligem no corpo com duas brasas acesas, as fagulhas que sobem e a fumaça da chamuscada (`petBurntMark`); depois dos 2 s, o X some e a fuligem e a fumaça ficam até 3,5 s, sumindo em pixel |
  | O tanque segura | a bola chega do mesmo tamanho e estoura no escudo: o arco de luz na cor do Escudo (`PET_REU_ROLE.escudo.ink`, com a beira escura de fora) a 9 px do corpo, do lado de onde o fogo vem, com o escudinho no meio, que acende branco e apaga em pixel em 0,45 s; o clarão pequeno no escudo, as brasas que desviam pela borda (para cima, para baixo e para o lado do dragão), um fio de fumaça e o chão queimado só no pé do escudo. Sem chamas no corpo; o X dos 2 s sem bater segue (a regra) |
  | A linha | "Fogo triplo em Gota: chegou perto sem provocar." (curta: cabe na pílula de 390 px) ou "Tufo provocou e segurou o fogo do Dragão." |
  | Sem tremor novo | o sopro no seu segue com o tremor de sempre; o triplo não treme mais (o suco é o tamanho) |
  | Reduzir movimento | na luta solta, o anel parado de sempre (`petBossCalm`) nos dois; o triplo deixa as chamas, a fuligem e a fumaça paradas no corpo. Fora dela (`petDragaoFireball` direto), o triplo com três chamas paradas e o segurado com o escudo parado |
  O Fôlego de fogo (o momento) e a defesa do Vulcão seguem como estavam. A reprise antiga, sem `breaths`, também. As
  capturas saíram de um servidor de teste com cinco bichinhos no Vulcão e uma sessão de evento, congelado em cada tempo
  (sem o momento, para a linha aparecer; o segurado, com o sopro marcado à mão, porque os bichinhos do teste não
  provocam), e de uma folha quadro a quadro das três versões.
- **O momento de cada irmão na Reunião solta** (09/12/2026; o dono: "o chefe que dá poder no covil não pode simplesmente não
  ter esses poderes em outro contexto"): a reprise da Reunião traz o momento de cada irmão em `moments_bro` (`[início, fim,
  como, janela, irmão]`, desencontrados de 8 s), e o do chefão de evento sozinho continua em `moments`. A cena junta os dois
  por irmão (`petReuPrep`: `mos[k]`, o ataque do momento de cada um em `mfxBro` e os combos que entraram nele em `combosBro`)
  e desenha cada um no corpo dele, como o do chefão de evento: o aviso (o "!" em cima da barra de cada irmão), o `body`, o
  `over`, a cena e o chão do momento, o ataque do momento saindo do corpo de quem está nele, a marca do momento no bichinho
  (`PET_MOMENT_MARK` do irmão certo), o golpe que bate e não entra (a Casca de pedra do Golem, no irmão em que o golpe
  chegou) e o contorno dourado da janela. A linha leva o nome dele: "Golem: Casca de pedra! · 9 s", "Devorador: A fome! ·
  11 s", "Golem: Cansado: leva 50% a mais · 5 s"; com dois ao mesmo tempo, vale o que está acontecendo (o mais novo). Na
  Reunião, a página não sabe a duração do momento (a resposta da Reunião traz só o nome) e conta até o fim de verdade.

## 9. A conferência (QA de asset)

### As ferramentas

| Para | Comando |
|---|---|
| Os sprites do bichinho (corpos, fases, poses, silhuetas, sementes, raridades) | `uv run python scripts/bichinho_folha.py "$SCRATCH/folha" --modo corpos` |
| Os desenhos da página (cenas, salas das expedições, monstros, espécies, chefões, coisas, rancho, comidas, equipamento, ícones, mapas, as barracas de cada nível e a obra) | servidor de teste no ar e `uv run -q --with playwright python scripts/bichinho_vitrine.py "$SCRATCH/qa" --parte todas` (`--parte poderes` e `--parte combos`: cada poder e os 28 combos, um quadro em cada três na folha e andando juntos num GIF a 24 quadros por segundo, com `--fundo escuro` para a noite; `--parte salas`: as 29 salas das expedições, cada uma nas três variantes, sem ele, na largura de `--largura`; `--parte barracas`: as quatro barracas do 1 ao 10 lado a lado (em outra porta que não a 8765, exporte `CARDLINE_QA_PORT`); `--parte obra`: os quadros da obra) |
| A aba como a pessoa vê (com outra sessão usando a porta 8765: `--port 8770` no servidor de teste e `CARDLINE_QA_PORT=8770` nos scripts) | `uv run -q --with playwright python scripts/qa_shots.py "$SCRATCH/qa" "#/inicio/bichinho"` (o servidor de teste não cria bichinho; para ver a cena com ele, use a cópia `scripts/qa_copia.py`) |
| A leitura do bichinho na cena (a borda contra o fundo, o quanto fica coberto e o ruído em volta, em cada lugar e elemento, de dia e de noite) | servidor de teste no ar e `uv run -q --with playwright python scripts/bichinho_leitura.py "$SCRATCH/qa" --noite` (`--tempo` com o tempo de cada lugar; `--marcar` pinta de magenta a borda que se funde; `--ajuste "JS"` compara uma afinação sem mexer no app.js) |
| As réguas das silhuetas e da beira (a forma em 8×8, de relance em 6×6, os quadros que encostam na beira) | `uv run python scripts/bichinho_folha.py "$SCRATCH/folha" --modo regua` |
| Os testes do desenho, da folha e da leitura | `uv run -q pytest -q tests/test_pet.py tests/test_bichinho_folha.py tests/test_bichinho_leitura.py` |

As folhas se olham com a ferramenta de leitura. Para mostrar ao dono, mande o PNG.

### O checklist de cada desenho

1. A silhueta se lê em preto, em um segundo, e não se confunde com a de outro do mesmo conjunto.
2. A luz vem de cima e da esquerda, e o contorno é escuro embaixo.
3. As rampas puxam o tom (a sombra para o frio, a luz para o quente).
4. Nenhum pixel solto, serrilhado, dobrado ou em faixa sem querer; a sombra não é de travesseiro.
5. O tamanho do pixel é um só (nada de escala quebrada nem de meio pixel).
6. Lê no 1:1 do celular (2 vezes) e em cima dos chãos claro e escuro (`--fundo` na folha); na cena, a leitura passa
   no padrão da seção 4 (`bichinho_leitura.py`).
7. Cabe na tela dele, com o pé no lugar certo e sem encostar na borda.
8. As cores são as da paleta dele (nada de cor solta no meio do desenho).
9. A animação tem antecipação e impacto onde precisa, e para com "reduzir movimento".
10. É original: não lembra personagem nem monstro de outro jogo.
11. Fica igual na cena, na lista e na miniatura, e o teste do desenho passa.
12. A identidade vem antes (seção 1): a lore do que foi trabalhado está escrita em `docs/bichinho-lore/`, o desenho sai
    dela e a identidade de antes continua (ou a troca foi aprovada pelo dono antes do desenho).

### Os problemas conhecidos, por prioridade (a conferência de 18/11/2026)

Saiu das folhas de todos os modos, da vitrine inteira e da aba com um bichinho de verdade (Pico, veterano de raio e
sombra, em 390 e 1200 px, com o Cuidar, a Ficha, os Lugares e o Treino abertos), mais a leitura dos efeitos que o
servidor manda (`fx` no `pet.py`) contra os que a página desenha (`PET_FX`). A ordem é o quanto atrapalha quem joga, e dentro de cada item a correção vai da mais
barata à mais cara. O que troca a cara de algo que o dono já viu vai para ele com o antes e o depois.

**Prioridade 1: o que quem joga sente agora**

2. **Originalidade (a regra que não se negocia):** o cogumelo vermelho de pintas brancas com rosto (`PET_MON.cogumelo`)
   lembra o cogumelo de um jogo famoso de plataforma. Correção barata: trocar o padrão do chapéu (listras, escamas ou o
   pé torto). ~~A gosma de coroa~~ **resolvida em 19/11/2026:** o Rei Gosma virou a Gosmatriz (seção 2), e o
   `PET_MON.chefe`, a gosma de coroa e chifres que o servidor nunca mandava, saiu.
20. ~~**O equipamento completo engole o corpo.**~~ **Resolvido em 19/11/2026** (seção 2, "O equipamento é um detalhe
    forte"): o conjunto completo, medido no miolo (sem o contorno), foi de 56%–76% de metal para 37%–50%, e o corpo se
    lê debaixo dele em 92% (antes, 66%). O que sobra: seis peças num corpo de 24 pixels ainda pesam juntas (a meta de um
    terço não coube sem as peças deixarem de ser reconhecíveis), e quando o corpo e o equipamento têm o mesmo tom (o
    prata num bichinho de rocha, o ouro num de raio) eles se fundem. Caminhos, a decidir com o dono: o corpo mostrar só
    as três peças mais raras (as outras ficam na Ficha), ou o equipamento ganhar o tom contrário ao do corpo.
4. **As poses e as expressões quase não mudam.** Nas 18 poses só mexem um ou dois pixels da boca e dos olhos: o corpo
   não agacha, não inclina, não levanta o braço, e atacar, defender, ficar triste e machucado parecem o mesmo quadro.
   No corpo vermelho os olhos somem. Correção: a pose no corpo (o comprimir e esticar, a inclinação, o braço, o pulo) e
   o olho com o claro em volta e o brilho (`petart.POSES`, `_face`, `_mouth`); a pele pontilhada mais calma perto do
   rosto, para não brigar com a expressão.
3. ~~**As silhuetas dos corpos não se separam.**~~ **Resolvido em 19/11/2026** (seção 2, "A forma-assinatura de
   cada corpo"): pela forma, de 82%–89% para 96%–98% (a bolota, de 62% para 95%); os toques na beira, de 23 mil
   para nenhum. O que sobra dele nos bichinhos de quem joga há mais tempo é o equipamento: o item 20.

**Prioridade 2: o que ainda não tem arte nem animação** (pedido do dono, 18/11/2026: "muita coisa não tem arte
associada ainda, ou temos muita oportunidade de ter animações em determinadas ações que não tem e temos muita coisa na
Hud que poderiam virar elementos visuais incorporado a área do jogo")

A prioridade 1 conserta o que existe; esta preenche o que falta. Os itens 5 e 6 dão o maior retorno pelo custo, e o
item 8 é o que mais muda a cara do jogo. O que entra na cena com os itens 8 e 9 passa pela medida da leitura (seção
4, "O herói se lê em todo lugar") e substitui um enfeite do lugar, em vez de se somar a ele.

5. **Os momentos grandes passam sem cena.** Crescer de fase (filhote, jovem, adulto, veterano), ganhar a forma nova e
   trocar o segundo elemento são as maiores mudanças no desenho dele, e a cena não mostra nada: só a subida de nível
   tem as estrelas (`app.js:4432`) e o nome embaixo (`petBanner`). Proposta: a mesma moldura do ovo (`petReveal`), com
   o brilho na cor do elemento, a silhueta piscando entre a velha e a nova, o clarão e a pose feliz. Sem tremor (o
   tremor é só do poder e do combo).
6. **Ações que respondem só com texto.** O servidor manda o efeito, e a cena não tem o desenho dele: dormir
   (`fx: dormir`), viajar e a expedição (`fx: ir`: ele some e depois reaparece entrando pela borda) e comprar na feira
   (`fx: comprar`). O `PET_FX` tem dez cenas (`app.js:3356`). Outras nove ações usam a mesma cena genérica do vestir:
   forjar (o acerto e a falha saem iguais), a estrela, o cubo, elevar, trocar o efeito, o ferreiro, girar a máquina,
   arrumar o rancho e o estilo. Proposta, da mais barata à mais cara: dormir com o "z" e a luz baixando; a partida com
   a trouxinha e a poeira; a compra com a moeda saindo e o pacote chegando; a forja com a bigorna e as faíscas (a
   falha com a fumaça); o cubo com as três peças virando uma.
7. **Telas sem desenho.**
   - ~~A Ficha não tem o retrato dele~~ (resolvido em 18/11/2026, o dono: "na parte da ficha ter uma imagem maior dele
     pra poder ver os detalhes, hoje mal dá pra entender"): o retrato (`petPortraitHtml`, `.petportrait`) abre a Ficha.
     É o idle com o que a cena põe em volta (a sombra, o rastro comprado, as faíscas do brilhante, os pontinhos do item
     épico ou lendário e a faísca do raro; a carta do lendário já vem no desenho), recortado no que foi pintado (o filhote baixinho
     também enche o retrato) e aumentado um número inteiro de vezes, até 204 px no celular, 170 px no estreito e 240 px
     no computador, ao lado do hexágono. Os dois quadros do idle trocam no ritmo de respirar dele; com "reduzir
     movimento", fica parado no primeiro.
   - Os Recursos (a mochila, `petResourcesHtml`, `app.js:1286`) são só texto: cada recurso pede o ícone de 12×12 no
     estilo das comidas.
   - A comida aparece pequena na lista (12 px vezes 2 numa caixa de quase 100 px): 3 ou 4 vezes enche a caixa sem
     quebrar o pixel.
   - Os sinais de fonte no meio do pixel: ✦ e ◆ no item único e no conjunto, ★ na raridade e ▲▼ no que a cabeça
     aprendeu. Viram os ícones de pixel de uma cor (`petIcon`).
   - O diário e "O que aconteceu" são uma lista de frases ("passou do nível 1.190…"). O ícone de cada tipo de
     acontecimento ajuda a passar o olho.
8. **Os sistemas da página viram coisas do mundo.** O dono, em 18/11/2026: "Derivar monstrinho, poderia estar em um
   item como incubadora ou algo assim dentro de um lugar do mapa como o rancho, ao derivar monstrinhos acontecer
   animação e reação dos que tão por lá, outro exemplo subir o nível do ferreiro podia ter animação dele modificando a
   loja e ela ficando mais incrementada (hoje só a Hud tem mais itens mas não reflete visualmente)". Hoje quase todo
   sistema é um painel embaixo da cena, e o mundo não muda quando a pessoa progride. Dois já seguem o caminho certo e
   são o modelo: o baú do rancho (tocar nele abre o baú, `PET_CHEST_AT`, `app.js:3490`) e as barracas da feira
   (`petStallsHtml`). O padrão está na seção 4 ("O sistema mora no mundo").

   | Sistema (o painel de hoje) | Onde mora no mundo | A animação | Quem reage |
   |---|---|---|---|
   | Os moradores do rancho (o grupo Trabalhando do painel Bichinhos, `petBichosHtml`): só uma lista, eles não aparecem na cena | andando no rancho, cada um no posto do ofício: a Brasa no braseiro, a Maré no lago, a Folha na horta, o Raio no para-raios, a Sombra garimpando, a Rocha nas pedras | o trabalho em dois quadros e a produção do dia empilhada ao lado (o pó, o peixe, as moedas) | o bichinho visita quem trabalha |
   | Derivar um monstrinho (a Reserva, `petDerive`: um diálogo) | a incubadora no rancho, um objeto novo com o ovo da vez | o ovo balança, racha e abre na cor da raridade (o `petReveal` levado para a cena) | os moradores e o bichinho chegam perto, olham e pulam quando ele sai |
   | ~~O nível das barracas (`petshop`, de 1 a 10)~~ **Feito em 18/11/2026** (seção 4, "A feira que cresce") | a própria barraca, um desenho por nível, com o que o nível abre (no ferreiro, a fornalha no 3, a pedra no 7 e o baú da aposta no 8) | a obra: o andaime, as marteladas e a placa nova pendurada | quem atende comemora, e quem está na feira olha |
   | A máquina de cápsulas (`petMachineImg`: só no painel) | no rancho ou na praça | a manivela gira, e a cápsula cai e abre (o `petCapsule` levado para a cena) | quem está perto corre para ver |
   | ~~A expedição (`petTripsHtml`)~~ **Feita em 20/11/2026** para os moradores (seção 4, "As salas da expedição"): tocar no destino do mapa troca a cena pela sala de agora, e no mapa ele aparece no destino | a sala da viagem, no lugar da cena | a reprise das salas, com o corte seco | falta a saída pela porteira do rancho, com os moradores acenando |
   | O salão (os que morreram e se despediram: o grupo Salão do painel Bichinhos, `petBichosHtml`, e `petHallHtml` no perfil de outra pessoa) | um memorial no rancho, com uma lápide ou estatueta para cada um | a vela acesa no dia em que ele se foi | o bichinho para em frente de vez em quando |
   | A fusão e a herança (`petLegacyHtml`, `petFuse`) | um altar ou santuário | os dois entram, a luz das duas cores, e sai um | os moradores se afastam e voltam |
   | O Monstrodex e o álbum das formas (`petDexHtml`, `petAlbumHtml`) | o observatório do rancho (já existe como item) ou um mural | a figurinha nova colada na parede | |
   | Os troféus (a pílula "11 troféus") | uma estante no rancho, com uma peça por troféu | o troféu novo brilha | |

   Ordem sugerida, pelo custo e pelo retorno: os moradores na cena (o servidor já manda o sprite de cada um, em
   `petranch.residents_view`); a incubadora,
   que depende dos moradores para a reação; a máquina; a expedição; e por fim o memorial, o altar, o mural e a
   estante.
9. **Os números de cima e de baixo da cena que podem virar desenho.** Faz sentido onde o desenho substitui um texto, e
   não onde se soma a ele:
   - **A fome, a alegria, a energia e a saúde:** o corpo e o lugar contam. Ele fica magrinho, com olheira, pálido ou
     sujo, e o comedouro do rancho fica vazio. O balão já faz um pouco disso (`app.js:4443`). As barras ficam, mais
     discretas, porque a cor e o desenho não podem ser a única pista e o leitor de tela não lê o canvas.
   - **As moedas:** o monstrinho que cai solta a moeda, que voa até a pílula do topo. Hoje só o número muda.
   - **"Enquanto você estava fora…":** feito em 24/11/2026, com os baús do lugar (seção 7). A frase saiu da cena e do
     painel da defesa; o caixote no chão é tocado e abre a ficha, que é texto (o leitor de tela lê).
   - **O talento novo e a escolha única:** um "!" no balão em cima dele, que abre a Ficha. Hoje é um link embaixo das
     barras.
   - **As vidas da defesa:** desde 03/12/2026, no relicário do Primeiro Ovo (seção 4, "O relicário do Primeiro Ovo"): a
     placa enche e a casca racha. A pílula "14 vidas" continua, porque o número exato não se lê no desenho.
   - **Fica como está:** o relógio, o nome do lugar e os números das forças e da experiência. São leitura rápida, e a
     cena de 108 px de altura não comporta mais nada.

**Prioridade 3: a coerência do estilo**

10. **Os monstrinhos são de outro estilo.** Gosma, Morcego e Besouro da Praça já estão no traço dos personagens novos
   (seção 2). A Assombração e o Cogumelo ainda têm desenho mais chapado. As espécies dos lugares são quase todas o corpo cinza com uma peça por
   cima (a Gruta, o Pico e a Pedreira se confundem), e vários tipos não mudam com o elemento (o pinguim, o yeti, a
   múmia, o escaravelho, a sombraviva, a nuvenzinha). As peças (`PET_SKINS`) não crescem com o gigante. Correção: o
   `petVol` nos corpos de `PET_MON`; a cor do lugar no corpo da espécie, e não só na peça.
11. **Os ícones repetidos:** "cuidar" e "carinho" são o mesmo coração (`PET_ICONS`, `app.js:1108` e `1114`), e uns
   cinco talentos são o mesmo círculo concêntrico (`PET_SKILL_ICONS`, `app.js:4829`). Fere a regra de silhuetas
   diferentes no mesmo conjunto. Barato.
12. **A cor da raridade mora em três lugares** com tons diferentes (`petart.GLOWS`, mais escuro; `PET_RARITY_GLOW` e
   `PET_CAPSULE_GLOW` no `app.js`, iguais entre si). Correção: uma fonte só. (A outra metade deste item, a raridade que
   não se lia no corpo, foi resolvida em 19/11/2026: seção 2, "Cada estrela muda o desenho".)
13. **O equipamento é todo dourado e chapado** (`PET_GEAR_ART`, `app.js:1233`): sem contorno nem volume, as luvas e as
   botas não se leem, e o lenço parece uma tigela. As comidas (`PET_FOODS`) são o modelo: contorno, luz e cor do
   material.
14. ~~**Os itens do rancho e algumas coisas são chapados**~~ **Resolvido em 20/11/2026** (seção 4, "O rancho, a casa"): os
   23 itens e as coisas fixas do rancho (a cabana, a casinha, o poço, a caixa de correio, a cerca, a horta e o laguinho)
   ganharam o material, o contorno seletivo, a sombra de contato e o tamanho pela raridade. Falta o resto das coisas de uso
   geral do cenário (a barraca de praia, a lâmpada, o banco...), que não são do rancho.
15. **Os chefões irregulares** (`PET_BOSS_ART`): o sapo-rei
    é o último ainda desenhado como um disco com a cara em retângulos (o golem, o kraken, a sombra, o ent, o mamute, o escorpião, o grifo e o devorador já foram refeitos). O modelo para refazer cada um é a Gosmatriz (seção 2): a fase na silhueta, a mecânica desenhada no corpo, a
    habilidade com a cena dela e o rosto desenhado à mão no tamanho da defesa; a Ave-trovão foi a segunda, o Dragão de Brasa o terceiro, o Kraken o quarto, o Golem Colossal o quinto, a Sombra Faminta a sexta, o Ent Ancião o sétimo, o Mamute de gelo o oitavo e o Escorpião-rei o nono, o Grifo da tempestade o décimo e o Devorador do abismo o décimo primeiro. Falta o Sapo-rei (o último, por pedido do dono, 20/11/2026: "deixa o sapo pro fim"). Os de fase 3
    ainda soltam a mesma fumaça cinza no evento (`petEventBossDraw`), boa para a pedra e estranha no sapo (a
    Gosmatriz pinga, a Ave-trovão perde penas e o Dragão de Brasa solta o fogo dele). O Escorpião-rei divide o sopro com o
    dragão na regra, e o texto da habilidade (`petdefense`, "cospe fogo no bichinho mais forte do time") ainda fala em
    fogo; o desenho já é o esguicho de veneno dele (seção 2). Trocar o texto é da regra (`bichinho-design`). A miniatura dos outros (`petMonImg`, a 0,62) embaralha os detalhes:
    o modo mínimo da Ave-trovão (a pose que se lê, sem os contornos de dentro, os detalhes à mão) é o caminho.

**Prioridade 4: o acabamento e a dívida**

16. **O pontilhado fingindo degradê** no chão do Pico e do Abismo e na Fronteira do mapa (`petMap2Paint`): vira
    chiado na cena que anda. O Vale está bom.
1. **O bichinho some na própria cena.** Rebaixado para cá pelo dono (19/11/2026: "esse foi praticamente
    insignificante, nem consegui perceber direito a diferença, ele deveria ser um item de prioridade baixa"). Feito
    em 18/11/2026 (seção 4, "O herói se lê em todo lugar"): a medida melhorou muito (o pior caso, de 34% para 11% da
    borda fundida de noite), mas o que ela media quase não se vê na tela de quem joga. A lição está na seção 10.
17. ~~**Sprites que encostam na borda.**~~ **Resolvido em 19/11/2026**, junto com o item 3 (nenhum quadro encosta).
18. ~~**`petart._fantasma` está escrito duas vezes.**~~ **Resolvido em 19/11/2026**: ficou só o fantasma novo.
21. **A miniatura do lendário nas listas não tem escala inteira.** A casa da lista tem 48 px (o 24 em 2 vezes); o
    lendário entra recortado no que foi pintado (`petImg`, uns 26 a 30 pixels) e fica entre 1,6 e 1,85 vezes, com os
    pixels de tamanhos um pouco diferentes (no celular de tela 3x quase não se vê; no computador, sim). A barra do foco
    (36 px) já fazia isso com o de 24. A correção é a casa de 64 px para o lendário na lista (o desenho em 2 vezes, que
    passa um pouco da casa dos outros).
22. **O ouro do lendário some no corpo amarelo.** No de raio (o corpo amarelo), as asas, a crina e a borda em ouro se
    misturam com o corpo; a carta e o leque, na cor da joia, ainda se leem. A correção barata é o contorno de dentro
    mais escuro nas peças de ouro quando o corpo é quente; a cara, a peça na cor da joia no lugar do ouro.
19. **A folha de raridades** escreve a estrela do brilhante num caractere que a fonte não tem (sai um quadrado).
23. ~~**O ateliê não cresce**~~ **Feito em 24/11/2026:** o ateliê ganhou nível no `petshop` (23/11) e o desenho dele cresce
    do 1 ao 10 como o das outras barracas (seção 4, "A feira que cresce"; a lore em `personagens/mestra-agulha.md`).
25. **As crias da Gosmatriz nascem cinzentas.** A regra dá às gosmas da divisão o elemento do lugar, e a Praça não tem
    (`roster_gosma`, `petdefense.py`): elas saem de rocha, de uma mãe de qualquer cor. A cena contorna: as crias aparecem
    escuras dentro da bolsa e voam na cor delas, e não na da mãe. Caminho, a decidir com o `bichinho-design` (é regra:
    muda a fraqueza das gosmas): as crias nascerem do elemento da mãe.
24. **O seletor das barracas no diálogo aperta em 320 px:** "Quitanda" encosta em "Boticário" e "Ferreiro" corta
    (`.petstallseg`). A correção barata é a letra e o respiro menores abaixo de 360 px.
26. **As coisas do lugar ficam na frente do chefão do evento** (19/11/2026): ele fica no meio, no fundo, e a cena pinta
    as coisas dela por cima. No Vulcão a tocha caía na cabeça do dragão (resolvido virando ele, `PET_EVENT_DIR`); na
    Pedreira, no computador, a picareta fincada no meio fica na frente do peito do Golem Colossal e corta a runa. O
    caminho é deixar livre o meio do fundo de cada lugar na hora do evento (sumir ou afastar a coisa que cai ali), que é
    mudança da cena, e não do chefão.
27. **O empurrão no Caranguejo das pedras usa a pose do golpe** (23/11/2026): o bichinho não tem a pose de empurrar, então
    na Ilha ele "bate" no caranguejo como bate na carta das Ruínas. Lê como luta, e não como empurrão. Caminho, se o dono
    quiser a diferença: uma pose `push` de 2 quadros no `petart.POSES` (o corpo inclinado para a frente, as patas
    esticadas), que serve também para o rancho (empurrar o carrinho). A miniatura do caranguejo no cartão do destino
    (24×24) corta a ponta da pinça e a pinça pequena: ele tem 34 px de largura.
28. **A Rainha das Doze atrás das coisas do lugar** (23/11/2026): é o item 26 com ela, que é a mais larga. Na Pedreira, o
    carrinho de mina cobre a cabeça do Golem; no Vulcão, a tocha passa pela bolha da cabeça da frente; na Praia, o
    guarda-sol. O caminho é o mesmo do 26. Também: o peito de nácar (a Escama) lê como uma placa clara, e não como
    escamas; a cabeça do Golem ainda parece um capacete; e o retrato do cartão (64×32) deixa as cabeças de trás pequenas
    demais para reconhecer.
29. **O manequim do ateliê atrás da fornalha em 320 px** (24/11/2026): a fornalha do ferreiro (nível 3 em diante) cobre
    parte do manequim (6 em diante), que sai 26 px para a esquerda, em celulares de 320 px; a 390 px aparece inteiro. O
    ferreiro já foi de .62 para .58 para liberar o cesto e as caixas. Caminho se incomodar: o manequim vira para dentro
    (em cima do balcão) ou o ferreiro vai mais para a esquerda.
30. **O golpe dos chefões, o que ficou para depois** (30/11/2026; resolvido em 04/12/2026): a lama do Sapo-rei sai da boca
    dele (o golpe de cada chefão, seção 8), e com "reduzir movimento" o golpe desenha só o anel parado no alvo. Com o
    movimento reduzido, a cena da defesa fica parada (o relógio dela não anda), então nada do golpe aparece: é a regra de
    antes, conferida de novo. O Mamute solta o jato da ponta da tromba levantada (a pose de golpe).
31. **Os lugares em pé que não são a Praça ainda usam o chão de 108** (04/12/2026): o Bosque, o Forte, a Gruta, a Arena, o Pico, a Praia, a Pedreira e o Vulcão em pé são o desenho de sempre
    esticado. O chão continua com o pontilhado de pixels soltos e os tufinhos de 1 px (a regra da Praça é nada de pixel
    solto), as coisas do lado (`side`) são cortadas pela beira, e o chefão de evento ainda para no pé 62, no alto da
    cena (a Praça tem o `bossFoot` dela). Os próximos lugares entram do mesmo jeito; o chão de cada um fica para o
    redesenho, quando o dono pedir.

32. **O chefão sem a queda dele sumia da luta solta** (07/12/2026, resolvido no mesmo dia): o dono viu o Sapo-rei chamado
    no grau LXV sumir da cena ("o sapo tá sumindo"). A luta solta desenha a queda de cada um por `PET_REU_FALLS`, e o
    Sapo-rei não tinha a dele (os irmãos da Reunião tinham; ele virou chefão da luta solta em 07/12): no lugar, saía só a
    sombra cinza. Agora tem `petSapoFall`: o clarão, ele afunda pesado na lama do brejo (o corpo recortado na poça, as
    bolhas na rampa `PET_MUD`), e boiam a coroa de folhas torta e a língua largada, a relíquia. Com "reduzir movimento",
    a poça com a coroa e a língua direto. Todo chefão que entra na luta solta precisa da queda em `PET_REU_FALLS` (a
    Gosmatriz tem a poça à parte). O que fez ele cair tão cedo (no primeiro segundo da rodada, com o Jougofix dando
    cerca de 50 mil vezes a vida dele) é regra do grau do covil, do `bichinho-design`. Em 08/12 o dono viu o resto: com o sapo
    caído, a barra continuava caindo e a língua seguia engolindo o bichinho. Eram três relógios: a cena derrubava pela
    parte dos pontos (`petlive._cross`, no primeiro golpe), a barra espalha a queda pela rodada (a regra de 30/11) e a
    reprise segue até o fim. Agora a cena e o servidor usam a conta da barra: ele cai no golpe que zera a barra. A regra:
    a cena, a barra e o fim do chefão saem da mesma conta.

- **Os baús no Pico do celular** (24/11/2026): o caminho do Pico ocupa quase todo o chão a 390 px (e a 320 px, também o
  Vulcão), e a torre das arcas fica na beira do caminho, com o caixote atrás dela. A conta não acha lugar melhor sem
  mexer no caminho; a saída barata é uma posição à mão para esses dois lugares, a cara é um caminho mais curto.

- **A Reunião dos Filhos** (02/12/2026, o acabamento do evento dos três chefões; a lore em
  `docs/bichinho-lore/chefoes/reuniao-dos-filhos.md`). O pedido, com a Reunião no ar: as três barras do topo ficavam por
  cima das pílulas da cena, o Curandeiro do meio sumia atrás dos efeitos e as barras da cabeça quase não se viam. O que se
  achou: todos os golpes, poderes e combos iam no meio da cena (o tiro usava o ponto do chefão de evento, e o poder e o
  combo não passavam quem soltou), e todos os bichinhos ficavam nos postos do caminho, em cima do Curandeiro. As regras:
  | O quê | Como |
  |---|---|
  | Os três | o Escudo, o Curandeiro e o Golpe a 20%, 50% e 80% da largura, com o pé em `PET_REU_FOOT` (62). Cada grupo fica em fileiras de três na frente do irmão dele, de frente para ele (`petReuPost`), e o golpe, o poder e o combo vão no irmão de quem soltou (`petReuHit`) |
  | A faixa dos chefões | com um chefão na cena (o de evento ou os três da Reunião), a faixa de cima, até o pé dele, é só dele (o dono, 02/12/2026: um bichinho ficava desenhado em cima do chefão). `PET.band` sobe o chão (`PET_FLOOR.top`): o plano à toa, a caçada e os postos não deixam o alto do bichinho passar do pé do chefão. No chefão de evento, quem passa da primeira fileira fica na frente dela (para baixo e meio passo de lado), não mais atrás |
  | Escolher em quem bater | tocar num dos três escolhe ele como foco (`petReunionTapsHtml`: um botão transparente do meio do corpo ao pé, 46 px do desenho, 72 px ou mais no celular, longe das pílulas do topo), e tocar de novo volta ao Automático. A seta em cima da barra da cabeça marca em quem os seus estão batendo: dourada quando você escolheu, branca no Automático. A pílula embaixo à direita diz o foco ("Automático" ou "Escudo ×", que volta ao Automático). Usa a rota de sempre (`POST /api/pet/reuniao/foco`) |
  | A vida na cabeça | por cima de tudo (`petReunionHeads`, na altura 996, como a dos bichinhos na sobrevivência): a marca do papel de 5×5 com contorno (o escudo cinza `#d0dae2`, a cruz verde `#7cf09a`, o estouro vermelho `#ff6a5a`) e a barra de nove camadas de 30 px (24 no celular) e 3 de altura, com a moldura preta de 1 px, o brilho de cima e o pedaço do último golpe branco por meio segundo. A barra fica 7 px acima do alto do corpo (`petCvBox`, a caixa do que é opaco) e desce até passar das pílulas e das barras do topo (`petReuCovers`) |
  | As barras do topo | na segunda fileira, da beira esquerda até antes do chip dos objetivos, com a mesma marca de cor antes do papel; no celular, só a marca e a barra (`docs/design.md`) |
  | A aura | a do Escudo é a casca de placas cinza (cinco pixels com uma fresta, a borda escura embaixo para ler na neve) em volta dos irmãos, com um brilho que corre; a do Curandeiro, a cruz verde que sobe do corpo dos irmãos e some em pontilhado (`petFade`). As cores são as das marcas, para ligar o efeito a quem o dá |
  | A fúria | o contorno vermelho de 1 px do corpo inteiro (`petCvTint`), piscando, a veia da raiva no alto da cabeça e o fôlego curto (sobe e desce de 1 px, mais depressa). O círculo vermelho no chão de antes saiu |
  | A queda | o clarão branco do corpo, ele afundando 45% no chão em cinza frio (`petCvTint` 'cinza') e a poeira para os lados, em 1,5 s; quem já estava caído fica afundado e apagado, com o X cinza e a barra vazia. O "caiu" de antes não aparecia: as letras de pixel (`petText`) só têm os números e umas maiúsculas |
  | O poder e o combo | estouram no chão do irmão (o pé), menores: o do seu grupo a 0,8 (o poder) e 0,75 (o combo), o dos outros dois grupos a 0,55 e 0,5 (no resto, 1 e 1,3). O tremor e o clarão da cena só no do seu grupo: são três lutas numa cena, e o corpo deles fica à vista |
  | O presságio | nas 24 h antes, no lugar dela: três faixas de luz ondulando no alto, logo abaixo das pílulas, uma na cor de cada irmão (a do elemento do lugar; a Gosmatriz, perolada) e mais forte no lado em que ele vai ficar. A borda escura lê no chão claro e a luz somada (`lighter`) brilha no escuro; a força cresce até a hora (`petReunionOmen`). Com "reduzir movimento", paradas |
  | Os golpes (03/12/2026, o épico; o dono: "não pode ter chefão parado visualmente, eles precisam soltar poder e fazer suas rotinas") | cada golpe sai do corpo de quem soltou (`boss_log[6]`, `petReunionStrikes`): o desenho próprio, exato quando o ponto do desenho aceita o tamanho da Reunião (`PET_REU_EMIT`: o punho do Golem no pisão, o sifão do Kraken na tinta), ou o do chefão de evento (`PET_BOSS_SKILL`, `PET_MOMENT_STRIKE`) levado do meio da cena até o pé dele. O de área solta a onda no chão do pé dele até o último atingido (`petWaveBand`); o genérico junta a carga no corpo antes. A Ave-trovão mergulha até o alvo na arrancada e volta, com os rastros. O Golpe firme estoura a bola na boca dele (`petStrikeFizzle`). O tremor só no golpe de quem bate nos seus |
  | Os momentos | os três, não só o do foco: cada um com o desenho do chefão de evento (`PET_MOMENT_FX`: a Casca de pedra, a Nuvem de tinta, a Tempestade, a nevasca, o apagão), o aviso e o cansaço, a caixa `B` de cada um (`petReuLayout`) e o nome na faixa |
  | O ocioso | cada um vira para o próprio grupo; quem está sem grupo inclina para o vizinho (4 px, balançando) e vira para ele; antes de cada golpe, a pose de carga; furioso, o fôlego curto. Os três ficam na frente das coisas do cenário (altura 990: o monte de areia da Pedreira passava por cima do Kraken) |
  | O combo dos chefões | o anel de runas vermelho e dourado no chão (`petReuRunes`), que fecha na antecipação de 0,8 s enquanto os dois juntam a carga; os feixes grossos dos dois até o meio, o clarão, o combo a 0,95 (o dos bichinhos fica entre 0,5 e 0,75), o choque vermelho em cada atingido, o tremor e o clarão vermelho, mais fortes quando pega o seu grupo. Quem cai por ele leva o clarão, o choque de 20 px e as lascas vermelhas |
  | O pino | as três silhuetas em 20 px (`petReunionPinFigs`): no anúncio, pretas com o contorno na cor de cada um (o vale sabe que vêm, não quem); quando chegam, o desenho com o anel vermelho do evento, e quem caiu, cinza. O selo tem a coroa apagada da mãe que sonha e a hora curta ("1d", "9h", "agora"), vermelho escuro no anúncio e o do evento depois; perto da beira direita, a pílula cresce para dentro |

- **A Reunião solta** (03/12/2026; a luta em `docs/bichinho-chefoes-luta.md`, "A luta solta no jogo"). O dono, depois da
  primeira Reunião, na Pedreira: "todos se embolaram no mesmo lugar", "o golpe em área do kraken nem parece que empurrou e
  deixou os bichinhos lentos", "O healer não parecia tá curando", "O cara que defende mesmo [...] caiu no mesmo tempo que os
  outros", "virou monte de coisa flat, sem personalidade"; e o pedido: "solta os chefes estilo arena também e solta os bichos
  estilo arena, onde tem dois times". A reprise da luta solta (`replay.free`) traz o campo em pé (70 × 110), o caminho de
  cada um e cada golpe com quem deu e quem levou, e a cena só desenha (`petReuFreeDraw`). A tabela de cima continua valendo
  para a reprise antiga (o chefão de evento, o chamado e a Rainha); na Reunião, vale esta:
  | O quê | Como |
  |---|---|
  | O campo | de ponta a ponta na largura (8 px de margem) e, na Praça em pé, do alto do largo (y 96, o pé dos irmãos) até a entrada (y 264, acima dos botões redondos do celular): a luta fica no largo da rosa dos ventos, e quem volta sobe pelo caminho de baixo (`petReuField`). O achatado do campo (0,6 a 0,7) é o do chão pintado: o octógono do largo tem 0,6. Nas cenas baixas (108), o campo achata até elas ficarem em pé |
  | Os três | andam pelo caminho deles, com o corpo em z 1,1 × 1,3 na Praça (o dono, 10/12/2026: "aumentar o tamanho dos chefes pra eles parecerem mais imponência, acho que uns 30% a mais"), o pé na ordem da profundidade (12 px à frente, para quem encosta neles ficar atrás do corpo: o Devorador é baixo e sumia atrás dos bichinhos) e o contorno de 1 px na cor do papel por cima da multidão (`petReuRim`, a 70%): o corpo continua lido com os bichinhos na frente. Furioso, o contorno é vermelho e pisca. Viram para o alvo do golpe deles ou para o bichinho mais perto; a pose de carga antes de cada golpe, cura, chamado e ninhada (`petReuAct`), e a de soltar depois |
  | Ninguém embolado | o corpo desenhado é maior que o tamanho na regra (o irmão tem 6 de raio, o bichinho fica a 5 do outro), então só o desenho afasta: os bichinhos colados se separam na elipse de 15 × 7 px, quem está dentro do pé de um irmão sai para a beira dele, nunca mais que 12 px do lugar da regra; dois irmãos colados se afastam até 14 px (`petReuFrame`). Quem sai do aviso do combo de uma vez, na regra, corre até o lado de fora em 0,35 s, com o "!" e a poeira |
  | O seu e o foco | o anel no chão de cada bichinho na cor do irmão em que ele bate (o cinza do Escudo, o verde do Curandeiro, o vermelho do Golpe); o seu, dourado e maior, com a moldura dourada na vida. A seta em cima da barra do irmão do seu foco, como antes |
  | As vidas | a de cada irmão em cima da cabeça, andando com ele (a marca do papel e as nove camadas; a moldura acende verde na cura), e as três do topo andam com a rodada (`petReuBarsLive`: a vida está no caminho de cada um). A de cada bichinho em cima da cabeça (14 px, o pedaço que a pancada levou fica branco meio segundo) |
  | O chamado do Escudo | o grito (três arcos grossos que abrem dos dois lados da cabeça e o "!" grande), o anel do alcance (`taunt_r`) que abre no chão na cor do Escudo e o laço até cada um que ele puxou: forte no grito, depois pontilhado andando até soltar, e o escudinho em cima da vida de quem está no agro |
  | A cura | a curandeira junta a luz verde, o fio de gelatina verde que ondula vai dela até quem recebe (com a gota correndo nele), as cruzes sobem, a moldura da barra acende verde, a ponta da barra brilha e o número verde sobe, na mesma unidade dos golpes dos bichinhos (`pts`: o "+1,2K" da cura e o "-1,3K" do Taku se comparam). Nela mesma, as gotas voltam para o corpo |
  | O porradeiro | antes da arrancada, a mira em quem ele vai pular (o anel vermelho que fecha no pé e o "!"); o salto com o rastro de cada um (as cópias do corpo na cor dele; o raio da Ave-trovão; o vento e as penas do Grifo) e o risco no chão; na pancada, as garras dele maiores, o clarão e o choque na rampa dele, o número dourado e o tremor quando é o seu. O golpe de sempre é o de cada um (as garras em brasa, em raio, em vento ou em sombra; a mordida do Devorador), desde 04/12/2026 |
  | O combo dos irmãos | o aviso no chão durante os 2 s, no raio da regra: o miolo vermelho ralo, o relógio laranja que enche do meio até a borda no estouro, o anel vermelho e dourado que gira e o "!" piscando na reta final. A metade de lá fica embaixo de quem está dentro e a de cá na frente (quem está no círculo se vê dentro dele). Os dois juntam a carga e soltam os feixes até o meio; no estouro, o combo dos elementos deles a 0,95 com o nome na faixa ("Combo dos irmãos: Estrela cadente!"), o choque em cada um que ficou e o número dourado; o tremor e o clarão vermelho só se pegar o seu |
  | A onda e o golpe da lore | desde 04/12/2026, o golpe de cada um, o mesmo do covil (`PET_BOSS_MOVES`, a regra acima, "O golpe de cada chefão"). A onda de sempre abre do pé dele até o raio da regra (`wave_r` mais o tamanho dele), nas duas metades e no achatado do campo (`petReuWave`), na rampa dele e com o que ela levanta, 0,25 s antes da regra, e cada um apanha quando a beira chega |
  | O que fica no bichinho | durante todo o tempo que vale (`fx`, de t até `até`): atordoado (as estrelas tontas), sem bater (o X cinza), cego (a faixa escura nos olhos e as gotas roxas), preso (as raízes que sobem em volta do pé), preso nos braços (o braço do Kraken saindo da poça de tinta e enrolado no tornozelo; a poça vai embaixo dele, em `PET_REU_UNDER`, e o laço logo na frente, na ordem da cena, e não por cima de tudo como os outros), empurrado (a poeira atrás do pé, o primeiro segundo, e a pose machucada; sem uso desde 08/12/2026, quando o empurrão do Kraken saiu), lento (as gotas azuis e a água no pé) (`PET_REU_FX`) e, desde 08/12/2026, a lama do Sapo-rei (a poça marrom e os pés atolados, `petMudMark`) e a boca dele (some até ser cuspido, `petSapoGulps`); desde 09/12/2026, a fome do Devorador (a boquinha dele na ponta da vida, que come a cura, e o que falta da barra em vinho, `petDevoradorHunger`). A página não mostra o nome do efeito (o `FX_LABEL` do `petreunion` não é lido por ninguém): o desenho é a leitura |
  | A ninhada | a bolsa dela incha, estoura (`petGosmaPop`) e as crias voam em arco até onde pousam; a cria levanta da poça, anda aos pulinhos virada para o bichinho mais perto, pisca branca no golpe com a barrinha da vida em cima e estoura em pingos quando cai (a regra acima, "As crias da Gosmatriz na Reunião"). Enquanto houver uma, a bolha de gelatina perolada em volta da mãe (ela sente a metade); desde 08/12/2026, a bolha mais forte, o estouro dela quando a última cria cai, as bolsas murchas e o golpe que afunda na cria (seção 8, "A ninhada que guarda a Gosmatriz na luta solta") |
  | O escuro | a névoa escura fecha em volta de quem some, e o golpe comum dos bichinhos atravessa o corpo e segue, sumindo (o tiro 6 da reprise); quem cai perto é comido (`petSombraCome`). Desde 09/12/2026, o escuro do Devorador na luta solta é o dele, não a névoa: a boca que fecha sobre a cena, com só a lanterna e a luz da isca acesas, e a mordida dentro (seção 8, "O escuro, a boca e a fome do Devorador na luta solta"); depois ele fica sumido com a lanterna apagada (`petDevoradorHide`). Na luta solta só a Sombra come quem cai, e desde 09/12/2026 ela sai do escuro para comer, à vista (`meals`, `scares`; seção 8, "A refeição e o susto da Sombra na luta solta"); o chão que come do Devorador (`petDevoradorCome`) fica para a defesa do caminho e para a reprise antiga |
  | O golpe dos bichinhos | o do elemento voa e acerta como na defesa; o erro (o tiro 3) passa ao lado e solta o sopro branco. O poder: o do seu a 0,5 e 60%; o dos outros a 0,35 e 45%, e só os dois mais novos (com sete na sala, o Curandeiro virava uma nuvem de fogo e de Maldição). O combo dos bichinhos com o par que soltou no mesmo irmão logo antes |
  | A queda e a volta | quem cai fica deitado onde caiu, apagado, com o baque, o relógio no chão e os segundos que faltam; meio segundo antes da volta, a luz desce na entrada, embaixo, e ele levanta lá (`petRiseFx`). O irmão que cai no meio da rodada leva a queda dele (a poça da Gosmatriz, o Mamute ajoelhando, a lanterna do Devorador apagando) e o tremor; quem já tinha caído fica nos restos, no lugar dele |
  | A linha da luta | o último acontecimento grande, curto, com o primeiro nome de cada irmão ("Mamute chamou 4 bichinhos.", "Saia do círculo vermelho!", "Devorador pulou em Taku!", "Taku caiu. Volta em 10 s."); sem nada, "Reunião · 7 de pé". No celular, a pílula desce para baixo das três barras do topo, e a do foco sobe para baixo do chip dos objetivos (embaixo fica o menu redondo) |
  | A virada da rodada | a regra começa cada rodada com todos nos lugares de começo: quem estava olhando vê cada um andar do fim da rodada anterior até lá em 1,2 s |
  | Reduzir movimento | sem os voos, o tremor, o clarão e a camada rápida; as poses, os anéis e os números ficam |

- **O chefão de evento na luta solta** (07/12/2026; o pedido do dono: o chefão de evento sai do cerco e luta solto, com um
  chefão só, como na Reunião; a regra em `docs/bichinho-chefoes-luta.md`, "O chefão de evento na luta solta"). A reprise é
  a da Reunião solta (`replay.free`, um irmão só, `k` 0) com `moments` no formato do cerco (`[início, fim, como acabou, fim
  da janela]`), e a cena é a da Reunião solta (`petReuFreeDraw`) com o momento do cerco no corpo que anda. O que muda da
  tabela de cima, só quando a reprise tem um irmão e nenhuma Reunião (sem `moments`, a cena é a mesma da Reunião):
  | O quê | Como |
  |---|---|
  | O nome e o elemento | o irmão leva o nome e o elemento do chefão (`scene.boss`): a linha diz "Dragão se curou.", "Dragão pulou em Gota!" (era "Um se curou.") e, sem nada, "4 de pé contra o Dragão" (no lugar de "Reunião · 4 de pé"); o golpe e a onda saem na rampa do elemento dele |
  | O momento no corpo | o desenho do cerco (`PET_MOMENT_FX`) com a caixa do corpo que anda (`petReuMomentBox`: o meio, o pé, o alto e a boca do que está pintado; a do Dragão e a do Sapo pelo ponto do desenho). A Casca de pedra fecha e racha a cada combo, a Nuvem de tinta apaga o Kraken e afina a cada combo, o Escorpião afunda e o montinho anda até quem o ferrão vai pegar, a Ave-trovão sobe e a sombra dela corre o campo, a papada do Sapo balança, a boca da Fome puxa as faíscas, o Escudo de vento gira em volta do Grifo e o peito do Dragão acende. A nevasca vai por cima de todos (`y` 994) e as raízes do Ent no chão, embaixo de quem pisa nelas, com 1,8 vez o comprimento do cerco (o corpo é menor e o campo maior: elas correm até perto de quem bate) |
  | O que some com ele | sumida no céu, enterrado ou na tinta, sem o contorno do papel (ele revelava a silhueta por cima da nuvem); na casca, também sem contorno (a pedra é a silhueta). Sumida ou enterrado, sem a barra da cabeça: a vida fica na faixa do topo |
  | O aviso | 1 s antes: a pose de antecipação e o "!" amarelo em 2 vezes, piscando, no lugar da seta em cima da barra (`petReuWarn`, em `y` 999: as barras dos bichinhos ficam na mesma altura e cobriam o de 1 vez) |
  | O ataque do momento | é o efeito sem golpe junto na reprise (`fx` no tempo do momento que nenhum golpe da lore explica; o pisão atordoa, o sopro desarma, a tinta cega e as raízes prendem, um por alvo: `petReuPrep`, `mfx`). Sai do corpo dele até o bichinho, como no cerco (`PET_MOMENT_FREE`): o raio da Tempestade cai do alto da cena, a bola de fogo do Fôlego sai da boca num arco menor (10 em vez de 16), a rajada sai do meio do corpo e a língua estica, gruda e volta com ele (o engolido some do campo, com o anel e a vida, até ser cuspido: `D.gulp`). Desde 08/12/2026, a língua do momento é a mesma do golpe da lore (`petSapoGulps`, seção 8, "A língua e a lama do Sapo-rei na luta solta") |
  | A marca no bichinho | a do cerco (`PET_MOMENT_MARK`, as funções `petBurntMark`, `petGustMark` e `petFrostMark`, que o cerco também chama): chamuscado pelo Fôlego, picado pelo ferrão do fim, o vento nos olhos da rajada, a geada no pé e o floco da nevasca (`slow`, e `chill` se a reprise mandar o lento assim). O resto usa `PET_REU_FX` (as estrelas, a tinta nos olhos) |
  | O golpe que não entra | na Casca de pedra e na Raiz funda, o golpe barrado (o tiro 6) bate e solta as lascas para cima (`petReuGlance`, na cor da pedra ou da casca da árvore); nos outros, atravessa como no escuro |
  | A janela de castigo | ele baixa 2 px e para de flutuar, sua (`petMomentTired`, sem o limite da linha 34 do cerco) e o contorno vira dourado, piscando: a hora de bater se vê no meio da multidão |
  | O fim | pela resposta: o clarão e o choque dourado no pé (`PET_ANSWER_K`), além do desenho de cada um (a casca estoura, a tinta se espalha rala, o Escorpião é arrancado, as raízes se partem). No tempo, só o desenho do cerco (a casca abre de cima, a tinta grossa, ele sai da areia devagar com o ferrão, as raízes voltam) |
  | A linha da luta | o momento vem antes de tudo, menos da queda do seu: "Fôlego de fogo! · 7 s" (os segundos até o fim do tempo, então a resposta corta a conta), "A casca quebrou!", "A tinta limpou!", "Arrancado da areia!" ou "A raiz saiu do chão!" por 1,8 s no fim pela resposta, e "Cansado: leva 50% a mais · 3 s" (Cansada na Ave-trovão) na janela. Nas cenas em pé, no celular, a pílula desce para baixo da faixa do chefão (`top: 68px`): o nome do momento é mais comprido e passava por cima dela. No computador, a linha vai para o cartão do lado, como antes |

- **A Rainha das Doze na luta solta** (07/12/2026; o pedido: a Rainha vai para a luta solta na forma da fase, o chefão
  sorteado de cada terço da vida, e aparece como ela mesma, não com o sprite do filho). A reprise traz o irmão com a `key`
  da forma (`devoradorrei`, `golem`...), e `scene.boss.queen` traz `as`, `phase`, `heads`, `immune` e `until`. Ela continua
  sendo a serpente coroada do cerco (`petQueenCv`), com a cabeça da forma da rodada na frente e as outras duas atrás, e luta
  com o jeito do filho. O que muda da tabela de cima, só quando `scene.boss.queen` existe:
  | O quê | Como |
  |---|---|
  | O corpo | `petQueenFree`: a cabeça da frente é a `key` da reprise (a fonte de verdade da rodada) e a fase é a posição dela em `queen.heads` (sem a lista, `queen.phase`); a que já lutou fica caída atrás. O `z` é o dos filhos (1,1 nas cenas em pé): ela fica mais larga que qualquer um deles (uns 66 px de caixa contra 52 do Devorador), e o rolo do corpo bate com o tamanho dela na regra (`BOSS_R` de 6, uns 15 px no celular e 22 no computador), com a cabeça indo além, para cima de quem bate |
  | O bote | ela não tinha pose de ataque. A cabeça da frente recua 2,5 unidades e sobe 1,5 na carga (`atk` 1) e avança 3 e desce 1,5 quando solta (`atk` 2); o pescoço acompanha, mais na ponta (`petQueenShape(f, ph, atk)`). É o mesmo `atk` dos filhos (`petReuAct`, o aviso do momento, a Fome), e a tela guarda o bote no nome (`petQueenCv(..., atk)`). O cerco não passa o `atk` e sai igual |
  | De onde sai | o golpe da forma (`PET_BOSS_MOVES`) sai da boca da cabeça da frente (`o.src` = `Q.mouth`); o pisão do Mamute e do Golem e a raiz do Ent saem das garras de cá, no chão (`Q.claw`, 15,5 unidades à frente do pé); o jato do Mamute sai da boca (`o.mouth`, a tromba está na cabeça). O momento usa a boca dela (`petReuMomentBox`), e quem a Sombra ou o Devorador come manda o brilho até a boca dela (o `at` de `petSombraCome` e `petDevoradorCome`) |
  | O que é do filho e não entra | o que anda no corpo do filho (`PET_BOSS_LIVE`: a chama, a lanterna) não é desenhado nela, porque os pontos são do corpo dele. O resto do jeito dele vale com a tela dela: o escuro do Devorador (a casca escura), o afundar da Sombra, a arrancada com as cópias do corpo (a Ave e o Grifo com a silhueta branca dela) e o `body` do momento (sobe, afunda, some na tinta) |
  | A imunidade | enquanto `queen.immune` vale pela hora de verdade (`replay_since` mais o segundo da rodada, contra `until`), a bolha do cerco em volta da cabeça da frente (`petQueenFreeMark`, `petQueenShield`). No escuro do Devorador ela fica fraca (40%), e some junto com a Sombra afundada (`petVeil`). O combo com o elemento dela (`kind` 5, um dos dois elementos do par igual ao da forma, dentro da janela) não estoura: os dois raios vão até a bolha, no lado virado para quem soltou (`petQueenShieldAt(sx, sy, Q)`), batem com o tink do cerco (`petSealTink`, 0,5 s) e sobe "IMUNE" na cor clara do elemento no lugar do dano, sem o tremor do poder; a linha diz "Imune a Sombra: o combo não pega". Para o "IMUNE", a fonte de pixel ganhou o I e o U (`PET_GLYPHS.dI`, `dU`) |
  | A troca de cabeça | a mesma do cerco: quando a fase sobe na frente de quem olha, o clarão branco de dois quadros e o anel do elemento que abre em volta da cabeça nova (`PET.reuQueenSwap`, 14 quadros) |
  | A queda | `petQueenFall`: o clarão, ela volta a se enrolar no fundo do vale (afunda recortada no chão, a coroa por último, com a terra pulando dos lados) e fica o ovo que ela sempre deixa (`petQueenEgg`, 9 px: o nácar dela, as pintas de coral e a estrela dourada do lendário, piscando). Com "reduzir movimento", o ovo direto |
  | No campo | a caixa dela não é simétrica (a cabeça vai longe do pé): ela fica dentro da cena pela caixa de verdade e mais 4 px para a bolha, e os bichinhos se afastam do meio do desenho, não do pé |
  | O cartão | o texto da fase diz que a cabeça da frente luta como o chefão dela e que o combo com o elemento dela não pega nos 20 minutos; o texto do covil também perdeu o poder de 6 em 6 s |

### Pendências da Rainha no lugar (14/12/2026)

- A oferenda foi conferida com os dados reais (a cópia, o Bosque, no celular e no computador). Ela no campo, só na
  vitrine (a Praia, o Vulcão e a Gruta, e o mapa no Vulcão): na terça, olhar a cena de verdade e a fronteira (a mancha
  ainda não foi vista no chão da fronteira).
- O véu vai por cima dela também. Se ela ler apagada no Abismo ou na Gruta, ela passa para depois do véu.

### Pendências do ateliê (03/12/2026)

- **O chapéu e a tinta adormecidos no código.** Saíram da loja e do corpo, mas continuam lá: as camadas `hat` e os
  `hat-*.png` das espécies de 384 px (`cardline/web/pets/*/`), o `paint`, o `hat` e o `hat_colors` do `petart.sprite` e o
  `_hat`, e o desenho do chapéu de explorador nos achados da expedição (`PET_TRIP_FINDS.explorador`, que não cai mais).
  Correção barata: tirar as camadas no gerador dos manifestos (`scripts/bichinho_atlas_384.py`) na próxima rodada das
  espécies; o resto sai junto com quem mexer no `petart.py`.
- **A fagulha no fundo claro.** A brasa branca do começo some no verde claro do visor (o ícone da loja); na cena, sobre a
  grama e as pedras, lê bem. Correção barata, se incomodar: o contorno de um pixel mais escuro só no ícone.

### Pendências da chocadeira e do cristal (03/12/2026)

- **O ovo nos baús de antes de 11/12/2026** não traz o desenho dele (o baú não guardava o `egg_ids`): a ficha usa o ovo
  creme da expedição, vestido pelo tipo do baú (a Rainha, lendário; a Reunião, raro ou melhor).
- **A cerejeira da Praça cobre a pilha das arcas** quando o lugar escolhido fica atrás dela (`petLootSpots` não conta as
  copas): a abertura acontece por trás das folhas. Visto ao conferir o ovo (11/12/2026); é do lugar, não do ovo.

- **O nome depois de ver:** a página manda o nome novo em `POST /api/pet/eggs/name` (`{pet_id, name}`, devolve o `view`),
  que o servidor ainda precisa ter; sem ela, o nome sugerido fica.
- **Os textos do servidor** que ainda dizem a raridade do ovo (o aviso do sino, a linha do diário e o "ovo lendário" do
  chamado da Rainha no covil) são do backend.
- **A fusão sem o desenho do ovo:** se o servidor passar a mandar o `egg` no resultado da fusão, a casca sai a dele.
- A chocadeira foi conferida na cena do rancho a 390 e 1200 px com ovos simulados; com o servidor no ar, falta olhar a
  primeira abertura de verdade.

### Pendências de arte da Reunião dos Filhos (02/12/2026)

- **O baú da Reunião no mapa e na cena com dados de verdade** (03/12/2026): conferido na folha (`PET_LOOT_ART`, a pilha
  com as outras arcas) e na ficha com dados montados à mão; a primeira Reunião com o baú novo pede uma olhada no pino e na
  abertura.

- **Os golpes levados do chefão de evento** (o Dragão, o Escorpião, a Sombra, o Grifo) saem do pé certo, mas no tamanho do
  evento: o ponto da boca fica alguns pixels mais longe. Conferido só na Pedreira (o Golem, o Kraken e a Ave-trovão).
- **A Praça em pé no celular**: conferida em 03/12/2026 com a Reunião solta (390, 320 e 1200 px).
- **A Reunião solta, o que ficou** (03/12/2026): com sete bichinhos, a luta fica no terço de cima do largo, colada nos três
  (a regra põe todos a 5 de distância e o Golpe em cima de quem mais bate): o desenho afasta até 12 px, mas a multidão
  continua cheia. A distância mínima da regra (`petreunion.SEP`) subiu para 8, o tamanho do bichinho no campo (04/12, o
  `bichinho-design`: a luta leva o mesmo tempo, 122 min contra 120); falta conferir na cena de terça. As crias e os golpes
  de cada irmão ganharam o desenho deles em 04/12/2026 (seção 8). As cenas baixas achatam o campo até ficarem em pé.
- **A sala cheia esconde o golpe** (04/12/2026, nas capturas com a sala de 03/12): com sete bichinhos colados nos três, o
  golpe de cada irmão passa por cima de muita gente e se lê pior que na folha; no covil, o combo dos bichinhos no chefão
  (o Fogo-fátuo, o Vapor) cobre a carga na boca dele. Caminho barato, se o dono achar pouco: a carga do chefão com o
  halo um pouco maior, e o combo dos outros mais ralo enquanto o chefão carrega.
- **O desenho antigo da Reunião** (`petReunionStrikes`, `PET_REU_EMIT`, a faixa dos três parados) não é mais chamado: a
  reprise da Reunião é a solta. Sai quando a luta solta virar a de todos os chefões.
- **O golpe do momento** (`PET_MOMENT_STRIKE`, de 30 em 30 s no covil) continua o de 23/11/2026; não entrou nesta
  rodada.
- **O presságio na gruta** fica fraco: as cores do Escudo (rocha) e do Golpe (sombra) são as do próprio lugar.
- **Os efeitos saem na camada de cima** (`petLive`), então nada da cena (a barra, a seta) passa por cima deles. O combo do
  grupo de quem olha já não cobre o irmão (03/12/2026, o véu de `PET_ON_BOSS`), mas ainda fica por cima da barra.
- **A Rainha das Doze como chefão de evento** não foi conferida com a faixa de cima (`PET.band` usa o pé 62, e ela é maior).

### Pendências do chefão de evento na luta solta (07/12/2026)
- **A Rainha na luta solta** (07/12/2026), o que ficou:
  - A lore (`docs/bichinho-lore/chefoes/rainha-das-doze.md`) ainda diz que ela solta o poder a cada 6 s: quem mexe na
    lore é o `bichinho-design`, junto com a regra.
  - Com a sala cheia, os bichinhos de cima ficam em cima do pescoço e da cabeça da frente (a regra põe todos colados nela,
    e a cabeça vai longe do pé); o contorno do papel por cima da multidão segura a leitura. Caminho barato, se o dono achar
    pouco: o afastamento do desenho (`petReuFrame`) pela caixa dela inteira, não só pela elipse do pé.
  - O anel da troca de cabeça na cor da Rocha (o Golem) é cinza e quase não se vê no chão escuro do Vulcão; é o mesmo do
    cerco.
  - A queda e o ovo foram vistos só na folha (a rodada de teste não derruba ela).
  - Conferido no Vulcão nas três fases (o Devorador, o Golem e o Mamute) a 390, 320 e 1200 px, nos dois temas; o tink, com
    um combo forçado na reprise, só no navegador.
- **O `petText` só tem números e algumas maiúsculas** (achado em 07/12/2026): o "quebrou!" do Golpe firme no cerco
  (`app.js`, `skill === 'interrompido'`) não aparece, porque a fonte de pixel não tem minúsculas. Correção barata: escrever
  "QUEBROU" e pôr as letras que faltam (Q, R, O) na fonte, como o I e o U do "IMUNE".
- **O popover das vantagens do chefão no computador**: ele abre centrado no botão e, no tema claro, a ponta da esquerda
  passa por cima da cena escura, e o texto escuro fica difícil de ler ali. É o popover de todo o site (`openInfo`); a
  correção é do `layout`.

- **As cenas baixas** (Dunas, Geleira, Pântano, Cidadela e Abismo): o campo da luta solta começa no alto da cena (y 40) e o
  chefão fica embaixo das pílulas e da faixa do topo, com a barra da cabeça atrás delas. Vale para a luta inteira, não só
  para o momento. O caminho certo é o que o Vulcão já fez: o lugar em pé (`PET_TALL`). O barato, se não der: a faixa do
  chefão nas medidas das capas (`petReuCovers`) e o campo começando mais baixo só no chefão de evento.
- **A nevasca na Geleira** quase não se vê: o branco que embaça é da cor do chão. A geada no pé de cada bichinho carrega a
  leitura; se o dono achar pouco, o floco maior e um azul frio no véu.
- **A Fome do Devorador na luta solta**: desde 09/12/2026 o golpe dele é o escuro com a boca, e o momento (A fome) aparece no evento e na Reunião
  (a linha diz "A fome! · 11 s"). Falta conferir o desenho do momento com a boca aberta e as faíscas no navegador, com calma:
  na reprise, o combo que ela come chega como o tiro 6 (o que atravessa), e a cena o desenha atravessando o corpo, como no
  escuro, e não sendo comido.
- **O ataque do momento no segundo do fim**: a reprise solta mais um ataque no mesmo segundo em que o momento acaba (o sexto
  raio da Tempestade, o quinto fogo do Fôlego, a segunda nevasca e a segunda tinta que duram mais 12 e 10 s depois do fim, o
  segundo engolido do Sapo, que fica 8 s dentro dele já na janela). A cena desenha o que a reprise traz; a regra é do
  `bichinho-design`. Desde 08/12/2026, quem o Sapo pega de novo já dentro não é cuspido: a papada pula e o cuspe fica para o
  fim (`P.gulps`).
- **A Reunião não foi vista no navegador** nesta rodada (ela é às terças): o que mudou só vale com um irmão e sem Reunião, e
  a conferência foi pelo código.

### Pendências da língua e da lama do Sapo-rei (08/12/2026)
- **Quem está na boca ainda apanha na regra**: a reprise manda a onda (com o dano) e a lama em quem a língua engoliu, e a
  língua pode escolher quem já está dentro (o momento e a língua no mesmo bichinho). A cena esconde a onda e o número de quem
  está dentro e junta as pegas (a papada pula), mas o certo é a regra: quem está na boca fora do alcance da onda e da língua.
  É do `bichinho-design` (`petreunion.fight`).
- **A sala colada nele**: no evento, a sala fica a poucos pixels da boca e a língua sai curta; quem lê a pega é a papada que
  enche e a linha ("Sapo-rei engoliu Musgo."). Na Reunião, com o campo maior, a língua atravessa a cena.
- **O Pântano é uma cena baixa** (o item das cenas baixas, acima): no evento, a faixa do chefão cobre a coroa e os olhos dele
  a 390 px; a boca, a língua e a papada ficam abaixo dela e à vista. O certo é o Pântano em pé.
- **A Rainha com a cabeça do Sapo-rei** usa a boca da cabeça da frente para a língua e a papada (`petSapoFreeMouth`), sem a
  fenda redesenhada por cima (a cabeça é outra): não foi vista no navegador.
- **O cerco antigo** (`PET_MOMENT_STRIKE.saporei`, o caminho de dez em dez) continua com a língua de 23/11/2026, sem o cuspe:
  só vale para a reprise antiga.

### Pendências do escuro, da boca e da fome do Devorador (09/12/2026)
- **Duas palavras "fome"**: o momento do evento se chama A fome (come o combo e o poder) e o efeito da mordida também se chama
  `fome` (não se cura). Na linha da luta, "A fome! · 11 s" aparece enquanto os mordidos estão com a boquinha na vida. O
  desenho separa os dois (a boca aberta dele com as faíscas, de um lado; a boquinha na vida de quem foi mordido, do outro),
  mas o nome é um só. É do dono e do `bichinho-chefoes`: trocar o nome de um dos dois (por exemplo, o efeito vira "a mordida"
  e o momento continua A fome).
- **A mordida e a arrancada no mesmo segundo**: a regra de antes (a boca de 6 em 6 s e a arrancada de 8 em 8) juntava as duas a
  cada 24 s. Com o escuro de 7 em 7 s, a coincidência ficou mais rara, mas pode acontecer (as cópias roxas do salto passam
  por cima da boca, no escuro). A cena desenha o que a reprise traz; separar os relógios é da regra.
- **A linha da mordida perde para a do momento**: enquanto A fome (ou outro momento de um irmão) vale, a linha mostra o
  momento ("A fome! · 7 s") e não "Devorador mordeu Taku no escuro." nem "Mordida: sem cura · 4 s". O desenho conta a
  mordida; se o dono quiser a linha, o peso da mordida no seu sobe para 3 (passa à frente do momento).
- **A Reunião não conta a duração do momento**: a resposta da Reunião (`petreunion.state`, `bros[].moment`) traz só o nome;
  a linha conta até o fim de verdade, que pode ser antes (pela resposta). O certo é a resposta trazer o `len`, como o do
  chefão de evento (o `bichinho-chefoes` e o contrato das automações).
- **Os dentes no celular**: a 390 px a cena do Abismo tem 216 px de altura, e com a boca fechada os dentes de baixo cobrem
  quem está no pé da cena por 0,7 s; a luz da isca abre o furo em quem ele morde, e os outros ficam no escuro (é a leitura do
  escuro). Se o dono achar demais, a boca de baixo mais rasa que a de cima (como a do corpo).
- **A sala colada nele**: no evento, quem ele morde costuma estar encostado na boca dele, e a cabeça que morde passa por
  cima da cabeça de verdade (a junta encurta até a boca dele, de 17 para 10 px, e abre menos). Lê como a boca dele
  avançando; se o dono achar duas cabeças, o caminho barato é, colado nele, só a mordida fechando (sem a cabeça aberta).
- **O covil e a Rainha** não foram vistos no navegador: só o chefão de evento e a Reunião no Abismo. A Rainha com a cabeça
  dele usa a boca e a cabeça da frente (`l.Q.mouth`, `l.Q.head`) para a isca e para a lanterna no escuro.
- **A boquinha na beira da cena**: quem está colado na beira direita tem a boquinha cortada (ela fica à direita da vida).

### Pendências da refeição e do susto da Sombra (09/12/2026)
- **O clarão do acerto na refeição (resolvido em 09/12/2026, com o dono)**: à vista, com a sala inteira batendo nela, o
  branco do acerto (0,45) a deixava cinza e transparente. Na refeição (`meal.st === 'eat'`, `petReuBody`) ele desce para
  0,2, só nela; os outros irmãos seguem com 0,45.
- **Na sala cheia, quase toda refeição é espantada**: na rodada refeita para a captura (nove bichinhos, os mais fracos perto
  dela), dez de onze refeições terminaram no susto. O desenho do gole quase não aparece no jogo de verdade com sala grande. O dono aceitou assim (09/12/2026: na sala
  forte quase ninguém cai). É
  da regra (`bichinho-chefoes`, `bichinho-design`): o poder que espanta, o tempo da refeição ou o raio.
- **O "!" no celular**: a 390 px ele tem 2 px de largura na cena (4 na tela) e fica do lado de lá de quem caiu; quando ela
  está na beira da cena, ele pode sair dela. Se o dono achar pequeno, o "!" em dois tamanhos (maior no celular).
- **O covil, a Rainha e a Reunião** não foram vistos no navegador: só o chefão de evento na Gruta. Na Rainha com a cabeça
  dela, o recuo do corpo não aparece (só o clarão, a onda, a fumaça e o "!"), e as gotas vão para a boca da cabeça da frente.

### Pendências do ferrão e do veneno do Escorpião-rei (09/12/2026)
- **A cor do veneno (resolvido em 09/12/2026, com o dono)**: o dono aprovou o verde-arroxeado (`PET_VENENO`), e ele vale
  em todo contexto: a bolsa e a ponta do ferrão no corpo (`petEscorpiaoColor`), a gota que pinga dele bravo
  (`petEscorpiaoLive`), o esguicho da defesa e do evento (`petEscorpiaoSpit`, `PET_BOSS_MOVES.escorpiao`, com o respingo
  nos outros), a marca e a ponta do ferrão do fim do Enterrado (`petEscorpiaoVenom`) e a luta solta. A casca e as faíscas
  da racha seguem em âmbar (`PET_ESCORPIAO.V`). Em âmbar, a gota no bichinho lia como chama num chefão de brasa.
- **Colado de verdade (resolvido em 09/12/2026, com o dono: fica como está)**: com a sala inteira encostada nele, a cauda
  vai curta e passa por cima do corpo; a borda verde é que a separa.
- **O covil, a Rainha e a Reunião** não foram vistos no navegador: só o chefão de evento nas Dunas. Na Rainha, a cauda sai
  da boca da cabeça da frente (`l.Q.mouth`), sem o bote do corpo.
- **O texto da habilidade na defesa** (`petdefense`, o `sopro`) continua sendo da regra.

### Pendências da ninhada da Gosmatriz (08/12/2026)
- **As bolsas murchas pesam pouco no celular**: no tamanho da luta solta (`z` 1,05 a 1,25) a bolsa tem uns 6 px, e a diferença
  entre cheia e murcha é a cor (clara com os olhos da cria contra escura e opaca). Quem carrega a leitura é a bolha (e o
  estouro dela); se o dono achar pouco, o próximo passo barato é ela ceder 1 px e parar de flutuar enquanto exposta (o que a
  janela de castigo dos outros já faz, então com cuidado para não confundir).
- **A cria cai antes do golpe chegar**: a regra derruba a cria na hora em que o golpe sai, e o estouro vem ali; o golpe
  chega 0,25 s depois, no vazio. Já era assim antes (com o estouro do elemento no ar). O certo é o estouro esperar o golpe
  (a queda em `s.down` mais 0,25 s quando quem derruba é um golpe), na cena.
- **A ninhada sai sempre da bolsa de trás**, mesmo na fase 2 e 3 da Reunião, quando ela já estourou (a pele rasgada): o
  estouro da ninhada aparece onde não há bolsa. Era assim antes.
- **A Reunião não foi vista no navegador**: a conferência foi no chefão de evento sozinho na Praça (o mesmo desenho). O
  momento antigo do cerco (`PET_MOMENT_FX.reigosma.over`, a bolha verde) ficou como estava: só vale na reprise antiga.

### Pendências de arte dos lendários de 02/12/2026

- **Os momentos das regras na luta.** A reprise grava o reflexo da Viseira do Abismo com o mesmo tipo dos espinhos (o 9),
  e a cura do poder e o revide não têm marca própria. Com a marca (um tipo novo no tiro, decisão do `bichinho-design`,
  porque mexe na reprise), sai barato: a Viseira pisca a faixa roxa e o tiro volta roxo (`PET_HIT_FX`); o Cachecol solta
  duas folhinhas que sobem de quem soltou o poder; o Colar acende a lasca do meio por meio segundo e o golpe seguinte sai
  com o brilho turquesa; as Luvas do Tremor fazem o poder crítico rachar o chão (`PET_STATUS_FX`). Nada disso pinta
  todo quadro: só no instante do tiro, como os outros efeitos.
- **O "Recursos" da ficha rola de lado no celular** com os números da conta real (902,1 mil moedas, 12,8 mil pó de
  forja): o `summary` passa de 390 px. Visto em 02/12/2026, na cópia com os dados reais; não é dos ícones novos.

### Pendências de arte do chamado de amigos (24/11/2026, a sugestão #18)

A tela do chamado saiu **funcional e sóbria**, com os padrões e o ícone que já existiam (a lista `.petshoplist`, o diálogo
estreito, a lente de vidro). Falta pedir ao `bichinho-arte`:

- ~~**O ícone do Berrante**~~: feito (o chifre de marfim; desde 07/12/2026 os três berrantes têm cada um a sua cor e o seu enfeite). Falta a mochila, que ainda é só texto.
- **O efeito de chegada** (o amigo chegando de longe ao posto do chefão) **e o de volta** (a saída do lugar quando o chefão cai
  ou vai embora), e o selo no posto do chamado ("chamado, volta às 13:00").
- **A faixa "Chamado por @fulano, volta às 13:00 [Tirar de lá]"**, hoje uma linha de texto no cartão do chefão.
- **A prévia**: o retrato do bichinho de cada amigo, o veredito (forte, ajuda, pouco, nada) com forma além da cor, e o total do time.
- **A lore de Mestre Bigorna** (ainda sem arquivo em `docs/bichinho-lore/personagens/`): o berrante vem da forja dele; o Professor
  Apito tem o apito, e os dois não se confundem.

## 10. Como esta bíblia se mantém

- Asset novo que cria um padrão (uma medida, uma rampa, um jeito de animar) entra aqui no mesmo commit.
- A decisão do dono entra com a data e a frase dele, como no `docs/design.md`.
- O problema achado na conferência entra em "Os problemas conhecidos" e sai quando for corrigido.
- A referência nova entra em "As fontes", com o que se tirou dela.
- A lore de cada coisa trabalhada (o bichinho, o lugar, o chefão, o monstrinho, o personagem) fica no arquivo dela em
  `docs/bichinho-lore/` e muda no mesmo commit do desenho, do nome ou da regra.
- **A prioridade é o que o dono vê** (a lição do item 1, 19/11/2026): a medida diz se o problema existe e quando ele
  acabou, mas não quanto ele importa. Antes de escolher o item, a pergunta é "quem joga vai perceber na primeira vez que
  abrir a aba?". O bichinho dele, que ele vê toda vez, vem antes de um caso de canto do cenário. E o antes e o depois
  se mostram com os bichinhos de verdade (os do banco, só lendo), não só com as sementes de teste: foi assim que o item
  20 apareceu.

## As fontes

Lidas em 18/11/2026, para montar esta bíblia e o agente.

- **A bíblia de arte e o guia de estilo:** o guia do [Liberated Pixel Cup](https://lpc.opengameart.org/static/LPC-Style-Guide/build/styleguide.html)
  (feito para gente de fora desenhar no mesmo estilo: a câmera de cima, uns 60°, ortográfica; a luz de cima, e de lado
  só pela esquerda e pouco; a rampa que muda o tom; o pontilhado raro) e o resumo de quatro bíblias públicas
  ([Makko](https://blog.makko.ai/what-public-game-art-bibles-say/): o estilo com referências, a paleta, o nível de
  detalhe, a câmera, a lista de assets e as regras separadas de personagem, ambiente e interface).
- **As criaturas:** [ConceptStart, linguagem das formas e silhueta](https://conceptstart.net/art-learning/improve-shape-language-silhouette-in-concept-art-design-illustration),
  [Creative Bloq, 15 dicas de criaturas](https://www.creativebloq.com/features/15-tips-for-better-creature-design) e
  [Proko, silhuetas](https://www.proko.com/course-lesson/silhouettes): a silhueta como o primeiro teste, as formas como
  um alfabeto e o reconhecimento em um segundo.
- **As expressões em tamanho pequeno:** as conversas da [Pixel Joint](https://pixeljoint.com/forum/forum_posts.asp?TID=26937)
  e do [Aseprite](https://community.aseprite.org/t/i-cannot-figure-out-these-eyes/24563): o contraste carrega a
  expressão, o cabelo e a roupa se separam da pele, e é melhor um detalhe forte do que cinco.
- **A técnica:** o [tutorial do Arne (androidarts)](https://www.androidarts.com/pixtut/pixelart.htm) (as linhas em
  degraus, os cachos, o banding, o pillow shading, a rampa com giro de tom, o contraste guardado para o que importa), a
  [Pixel Parmesan sobre pontilhado](https://pixelparmesan.com/dithering-for-pixel-artists) e
  [sobre antisserrilhado](https://pixelparmesan.com/anti-aliasing-fundamentals-for-pixel-artists), e o
  [contorno colorido da Lospec](https://lospec.com/articles/pixel-art-outlines-part-2-using-color).
- **Os efeitos (lida em 23/11/2026):** a biblioteca [pixelfx](https://github.com/patch-gg/pixelfx) (MIT; só lida, nenhum
  código nem desenho veio dela), o guia de autoria e os efeitos arcanos (a bola, o círculo de runas, o estouro de mana) e
  a explosão pequena. O que se tirou: o estouro em três tempos (junta, o clarão branco e os anéis que abrem com a
  desaceleração cúbica, afinando e esfriando do branco para a cor), o círculo de runas achatado no chão com as de lá mais
  apagadas, a rampa de cor pela vida da partícula (o fogo esfria subindo e vira fumaça), o chão queimado que esfria do
  branco ao fuligem, as faíscas com peso e o rastro mais frio, e "linhas e luz, não preenchimento", com o miolo branco e a
  borda de 1 px. Em 24/11/2026, olhando os efeitos rodando (o `montage.gif` e o pilar de fogo), mais: a coluna de fogo
  linha a linha (a largura de cada lado com ruído, oito tons pela distância ao meio, os fios mais quentes, os pulsos que
  sobem, a borda rasgada e a coroa de línguas), as rachaduras acesas no chão, o tanto de partículas de cada estouro, a
  fumaça translúcida com luz em cima e a luz somada em volta de tudo.
  Em 30/11/2026, para os chefões, de novo só lida (clonada à parte, nada rodou e nenhum código veio), olhando a skill
  (`skills/pixelfx/SKILL.md`), o guia de autoria (`docs/AUTHORING.md`, as "acts": a carga, o congelar no contato, o alvo
  que reage), a nova de gelo, o golpe no chão (`impacts/ground-slam`) e os golpes encadeados (`moves/fireball-throw`). O
  que se tirou e virou regra (seção 8, "O golpe que tira vida"): o golpe em cadeia de deixas, o acerto preso à constante
  do efeito, a carga que acelera e pulsa, a onda como faixa na metade de cá com a beira quente e o resto ralo no Bayer, a
  hora de cada alvo pela conta inversa da desaceleração, e o alvo que reage. A licença é MIT (Copyright (c) 2026 Patch e
  Hugo Duprez); como nada foi copiado, fica só a fonte aqui.
  Em 04/12/2026, para o golpe de cada chefão, lida de novo (clonada à parte, no commit 5294518, de 12/11/2026; nada rodou
  e nenhum código veio), olhando o que é cada golpe: os golpes encadeados (`moves/earth-stomp`, `moves/dash-strike`: a
  carga para o lado contrário, a troca grande de silhueta no quadro em que solta, o congelar no contato e o golpe que
  passa do ponto), o sopro (`fire/fire-breath`: quente na boca, esfriando para a borda), a picada (`melee/thrust`: a
  estrela comprida na ponta e o anel que se solta dela), as garras (`melee/claw-swipe`: as marcas uma depois da outra,
  brancas esfriando, fechando das pontas e deixando a cicatriz pontilhada), as raízes que prendem
  (`nature/root-snare`: furam, enrolam, apertam com o estalo, seguram e se esfarelam), a laje que fura
  (`nature/earth-spike`: sobe de uma vez com as lascas, racha e afunda), o golpe no chão (`impacts/ground-slam`), as
  pontas de gelo (`ice/ice-spikes`), o respingo que estoura em coroa (`nature/acid-splash`), as mãos que sobem do chão
  (`shadow/grasping-hands`) e o raio que cai (`lightning/lightning-strike`). O que virou regra está na seção 8, "O golpe de
  cada chefão": a cadeia de deixas de cada um, o que fica atrás do alvo (as raízes de lá) e na frente, e a marca no chão
  que some devagar. A regra de lá que vale para nós: "lines and light, not fills", o miolo branco e a borda de 1 px.
- **As paletas:** [Slynyrd, Pixelblog 1](https://www.slynyrd.com/blog/2018/1/10/pixelblog-1-color-palettes) (a rampa
  com até 20° de giro por passo, a saturação no meio, nunca 0% nem 100%) e a
  [lista de paletas da Lospec](https://lospec.com/palette-list).
- **Os lugares:** [Slynyrd, Pixelblog 43 (tiles de cima)](https://slynyrd.com/blog/2023/3/26/pixelblog-43-top-down-tiles-part-2)
  e [28 (o fundo dá profundidade sem roubar a leitura da frente)](https://slynyrd.com/blog/2020/5/21/pixelblog-28-side-view-tiles).
- **A animação:** Slynyrd, os Pixelblogs [22](https://www.slynyrd.com/blog/2019/10/21/pixelblog-22-top-down-character-sprites),
  [55](https://slynyrd.com/blog/2025/3/24/pixelblog-55-top-down-character-animation) e
  [56](https://www.slynyrd.com/blog/2025/5/23/pixelblog-56-top-down-character-attack-animation) (o boneco de partes
  lisas antes do detalhe, os ciclos de andar e de correr e o tempo de cada quadro do ataque), os
  [tutoriais do Pedro Medeiros (saint11)](https://saint11.org/blog/pixel-art-tutorials/) e os doze princípios da
  animação (Thomas e Johnston, *The Illusion of Life*).
- **Os efeitos:** [VFX Apprentice, o tempo dos efeitos](https://www.vfxapprentice.com/blog/the-soul-of-effects-what-is-timing-in-vfx)
  (a antecipação, o pico e a dissipação; o golpe que começa no pico; o ritmo lento para o que cura e o rápido para o
  que ataca) e o suco das palestras *Juice it or lose it* (Jonasson e Purho, 2012) e *The art of screenshake*
  (Nijman, 2013), [resumidas aqui](https://gamejuice.pages.dev/articles/juice-it-or-lose-it-lessons).
- **A leitura do herói na cena** (lidas em 18/11/2026, para o item 1): o escuro como uma camada com um furo em volta de
  cada luz, e o furo de borda macia em degraus, não seco ([Flock of Dogs, tochas sem shader](https://gamedeveloper.com/design/carryable-torches-in-unity-without-shaders);
  [Innkeep, a luz básica em 2D](https://www.indiedb.com/games/innkeep/features/innkeep-making-basic-lighting-in-a-2d-game));
  as quatro saídas para o herói atrás de uma coisa (sumir, pontilhar, recortar e a silhueta), escolhida a de sumir
  inteira, que é a mais limpa no pixel ([Automaton, a árvore some ou a silhueta aparece](https://automaton-media.com/en/news/do-you-make-the-tree-fade-or-show-the-characters-silhouette-game-developers-discuss-best-way-to-depict-foreground-objects/);
  [80.lv, jeitos de manter o personagem à vista](https://80.lv/articles/check-out-different-ways-to-keep-the-in-game-player-character-visible-at-all-times/));
  a ação principal no contraste mais forte da tela, e o fundo com menos saturação ([Ice Wyrm, reduzir a confusão
  visual](https://icewyrmgames.github.io/research/reducing-visual-confusion-in-your-game)); e medir o contraste contra o
  trecho do fundo que menos contrasta, não contra a média da tela ([Xbox, guia de acessibilidade 102](https://devdocs.xbox.com/gaming/accessibility/xbox-accessibility-guidelines/102)),
  que é o que a `bichinho_leitura.py` faz pixel a pixel na borda.
- **A gelatina e o chefão** (lidas em 19/11/2026, para a Gosmatriz): o [tutorial de gosmas do itch.io](https://itch.io/t/1471610/pixel-tutorial-slimes)
  (o contorno claro faz a gelatina parecer translúcida, o que está dentro aparece como uma sombra escura e o brilho sai de
  perto dele, e a base espalha para ela não parecer dura) e o [devlog de Pixelaria](https://itch.io/devlog/1120615/-pixelaria-devlog-behind-the-pixels-of-our-adorable-slimes.amp)
  (os tons de uma cor só, o claro em cima e o escuro embaixo, e o reflexo branco pequeno, que deixa a gosma molhada); e o
  [Game Developer sobre o aviso do ataque](https://gamedeveloper.com/design/enemy-attacks-and-telegraphing) (quem joga
  precisa saber antes que o golpe vem: uma espera curta e clara, com a animação e o efeito juntos). Daí saíram o contorno
  seletivo e nunca preto, as crias escuras atrás da bolsa clara, o grito antes da divisão e a silhueta que muda a cada
  fase. A luz das fontes vem da direita; aqui, da esquerda, como em todo o resto.
- **A brasa e a lava** (lidas em 19/11/2026, para o Dragão de Brasa): o [Top Down Doom, pedras e lava, no itch.io](https://itch.io/t/4210477/pixel-art-top-down-doom-part-2-rocks-and-lava-nsfw)
  (a lava joga uma borda vermelha nas pedras escuras em volta), o [Pixel Grimoire sobre a luz](https://medium.com/pixel-grimoire/how-to-start-making-pixel-art-4-f57f51dcfa02)
  (a borda clara vem de uma segunda luz, mais fraca, e a passagem da luz para a sombra é seca, sem degradê) e o
  [guia de bases de lava da Warhammer Guild](https://warhammerguild.com/?p=2638) (a pedra escura deixa a lava parecer
  mais quente). Daí saíram a casca mais escura que o chão, as rachaduras com o tom mais claro só no meio e a borda de
  baixo acesa pelo fogo de dentro, além da luz de cima, que fica.
- **O escorpião que esguicha** (19/11/2026, para o Escorpião-rei): o [*Parabuthus transvaalicus*, na Wikipédia](https://en.wikipedia.org/wiki/Parabuthus_transvaalicus),
  um escorpião do deserto do sul da África que esguicha o veneno pelo ferrão a até um metro. Daí saiu o ataque de longe dele
  (o veneno em arco, e não o fogo do dragão); o resto do desenho é a anatomia comum dos escorpiões (a cabeça, as costas em
  placas, as quatro pernas de cada lado, as pinças e os cinco gomos do rabo com a bolsa e a ponta do ferrão).
- **O pescador do fundo** (20/11/2026, para o Devorador do abismo): o [Smithsonian, sobre as bactérias que acendem a esca do
  pescador-abissal](https://ocean.si.edu/ocean-life/fish/meet-tiny-bacteria-give-anglerfishes-their-spooky-glow) e a
  [Wikipédia, sobre o grupo](https://en.wikipedia.org/wiki/Anglerfish): a esca (a lanterna) na ponta do ilício (a haste,
  um raio da nadadeira dorsal), num copo que reflete a luz. Daí saiu a haste com a lanterna que atrai; a luz de verdade é
  azul-esverdeada, e a dele é âmbar (decisão de gosto, na seção 2).
- **A cura cortada** (09/12/2026, para a fome do Devorador): no League of Legends, o efeito que corta a cura (Grievous
  Wounds) se lê por um ícone preso ao lado de quem está com ele ([a página do efeito na wiki](https://wiki.leagueoflegends.com/en-us/Grievous_Wounds):
  "a unit afflicted by Grievous Wounds has the icon to the right of them"). Daí saiu só o lugar: o efeito que dura vai
  num ícone pequeno preso à vida, e não no corpo. O ícone é dele (a boquinha com a lanterna) e conta o efeito andando (a
  cura que sobe e é comida).
- **As salas da expedição** (20/11/2026): [como o Pitfall monta o mundo](https://evoniuk.github.io/posts/pitfall.html) (as
  255 salas saídas de uma semente, uma peça por tela, a entrada de um lado e a saída do outro). Daí saiu só a estrutura:
  as salas da semente da viagem e a peça de cada uma; a câmera e os bichos são os das cenas.
- **A reprise e os gomos** (20/11/2026): o "bem-vindo de volta" dos jogos idle, a tela que mostra o que rendeu enquanto
  a pessoa estava fora, é um dos momentos que mais seguram quem joga ([o módulo de idle do Game Bootcamp](https://seanking11.github.io/gamebootcamp/modules/34-idle-incremental),
  [Clicker Heroes, sobre o resumo da volta](https://blog.clickerheroes.com/?p=1902)): a reprise é ela, contada sala por
  sala. A barra em gomos só serve quando o número de passos é conhecido ([Guidewire, a barra de passos](https://docs.guidewire.com/jutro/documentation/10.10/progress-indicator-step-bar))
  e se lê até uns 5 a 7 gomos ([Siteimprove, a barra de vários segmentos](https://fancy.siteimprove.com/lab/components/Data%20visualization/Multi%20segment%20progress%20bar/));
  com mais, o rótulo compacto ("passo 2 de 5") carrega o número ([UXPin, sobre os rastreadores de progresso](https://www.uxpin.com/studio/blog/design-progress-trackers/)).
  Daí saíram o "Sala 3 de 16" em cima da barra e a sala de agora com a forma própria.
- **A interface:** o [Game UI Database](https://www.gameuidatabase.com/) (telas de jogos por tipo: inventário, barra de
  vida, mapa) e os princípios de ícone em conjunto (a silhueta diferente, a cor de cada barra sempre a mesma, a cor que
  não é a única pista).

## Bolota de Raio em 384 px

A Bolota de Raio tem corpos próprios para filhote, jovem e adulto. O veterano conserva o corpo adulto e ganha mechas. A prova do golpe partiu dos 12 quadros entregues pelo dono. Os cinco elementos secundários mudam o contorno da crista ou dos flancos. A tinta e a carta aparecem em camadas próprias. Nas três idades e no veterano, os equipamentos de combate ficam visíveis apenas no inventário e na ficha de itens. O roteiro de autoria, as operações do manifesto e a comparação por GIF estão em [Personagens modulares](bichinho-personagens.md).

O Bípede de Brasa, o Golem de Brasa e a Bolota de Maré usam o mesmo compositor de 384 px. Cada espécie tem três corpos, cinco afinidades anatômicas e o próprio movimento. A família e o elemento de nascimento escolhem os atlas em todas as contas. Veja as silhuetas e os encaixes em [Personagens modulares](bichinho-personagens.md).

O contorno dourado do troféu acompanha o alfa da pose composta nos modelos de 384 px, inclusive durante o ataque. A Bolota de Maré usa borda interna azul.

**O tamanho na cena (`sceneScale` do manifesto, tabela `SCENE_SCALE` de `scripts/bichinho_atlas_384.py`).** O Taku é a
régua, em 1. O dono, 02/12/2026: "O taku tá num tamanho que eu gosto, já o leiteiro e Bibi e Dante parecem um pouco menor
do que gostaria". A área ocupada era parecida (adulto: Taku 234, Leiteiro 250, Bibi 216, Dante 216, Silvão 237 unidades
de cena), mas o Taku concentra a massa numa bola, e os outros espalham: o Leiteiro largo e baixo, a Bibi deitada na
horizontal, o Dante fino. Por isso a medida é o peso visual, não a área. Ele escolheu a opção sob medida, com cada fase
no peso do Taku, um pouco acima:

| | Filhote | Jovem | Adulto |
|---|---|---|---|
| Leiteiro | 1,22 | 1,12 | 1,12 |
| Bibi | 1,14 | 1,29 | 1,32 |
| Dante | 1,20 | 1,20 | 1,08 |

O Dante adulto ganha pouco porque já é o mais alto. Passando disso, ele sobra perto do Taku e do Silvão. O tamanho é só
da apresentação: a luta, o alvo e o espaço na cena não mudam. A espécie nova de 384 px entra comparada com o Taku nas
três fases, lado a lado e no mesmo chão, antes de ganhar a escala dela.

No Bípede de Brasa, a afinidade altera as placas que já existem no dorso. Cresce de uma a três placas e chega à cauda no jovem. As lâminas de Folha têm nervuras, Maré tem raios ligados por uma membrana, Sombra forma ganchos e Rocha cresce em estratos. Raio tem faces amarelas irregulares e abre a ponta da cauda em duas. Os punhos ficam livres durante o golpe.

O primeiro desenho do Dante, o dragão de placas dorsais e cauda articulada, passou ao [Bípede de Rocha](bichinho-lore/bichinhos/bipede-de-rocha.md). Em 04/12/2026 o dono adotou o guerreiro de crista vermelha e capa que avaliou na Praça. A afinidade secundária modifica a anatomia da cabeça e dos membros nas três idades. Ela é desenhada no próprio quadro corporal de cada pose. A Praça usa o focinho para beber e a mão para colher, com o alcance medido em cada idade. [Dante](bichinho-lore/bichinhos/dante.md)

O Leiteiro e a Bibi também usam peças articuladas. As pedras do Leiteiro conservam o peso pelo apoio no chão e pelo tempo de preparação. A Bibi tem movimento secundário nas barbatanas e na cauda. Cada uma tem seus próprios pivôs e encaixes.

Na Defesa e na Arena, o bichinho vira para o alvo registrado na reprise desde a antecipação. O projétil usa a mesma direção e a âncora do quadro de saída. O chefão vira para o alvo principal do golpe, inclusive quando a onda também alcança outros bichinhos.

### Inseto de Folha

O casco turquesa, a viseira dourada e a gema dorsal identificam a família do Jougofix. A afinidade ocupa o dorso e deixa os olhos visíveis. No veterano de Maré, a nadadeira azul e as mechas claras precisam continuar legíveis na escala do rancho. [Referência das idades e afinidades](bichinho-lore/bichinhos/inseto-de-folha.md)

A miniatura do Jougofix é conferida ao lado de Taku, Bibi e Dante em 48 px. O desenho de cada idade nasce numa grade pequena com pixels quadrados. No adulto e no veterano, cada célula ocupa 8 × 8 px do atlas e volta a um pixel no retrato. O cristal tem poucas faces e a borda dourada da viseira continua inteira na redução.

### Corrupção da Grande Ruptura

Os lugares mantêm os marcos do cenário. A corrupção cresce com veios no chão, cor na atmosfera e partículas.
A fenda, o número e o estado de purificação têm a mesma leitura no mapa, na ficha e no visor. O último mapa
recebe tratamento mais intenso e conserva a silhueta do chefão local na versão corrompida.

## Enseada do Kraken e atores da fábrica • 18/12/2026

A [Praia](bichinho-lore/lugares/praia.md) segue a pixel art naturalista da Clareira do Ent. Na grade 376 × 600, o coqueiro tem tronco fixo e cinco grupos de folhas. A arrebentação corre em 16 quadros a 8 Hz. A simulação continua dona dos pés na luta. No passeio, os contatos na margem guiam o banho. Consulte [o fluxo de importação](cenas-modulares.md).

Para trabalhar poses, use a skill receber-ator. O compositor de bichinhos lê peças com âncoras por quadro. A pinça ou a boca determina a saída de um projétil. Monstros e chefões têm relógios e planos próprios. Confira a antecipação, a saída, o contato e a recuperação contra os tempos da luta. A prova do caranguejo fica na fábrica, fora do catálogo de espécies.

A tinta do Kraken usa o tempo relativo ao impacto de cada alvo. A primeira bola parte 300 ms antes do contato. As seguintes saem a intervalos de 70 ms. A mancha começa no instante zero. Em scripts/qa_scene.py, confira o meio do arco e a chegada ao alvo.
