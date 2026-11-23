# As Ruínas antigas, a expedição do platô

A lore e a identidade delas, para quem for mexer no desenho, no texto ou na regra. O modelo destes arquivos está em
`docs/bichinho-lore/README.md`, e a regra de fazer a identidade antes da arte, na bíblia (`docs/bichinho-arte.md`, seção
1). No código: `pet.TRIPS["ruinas"]`, `pet.TRIP_ROOMS["ruinas"]` e `pet.TRIP_EVENTS` (a regra), `PET_TRIP_DEST.ruinas`,
`PET_TRIP_ROOMS` e o fundo `PET_BACKDROPS.plato` (as salas, no `app.js`) e o alto à esquerda do mapa do vale
(`PET_MAP.ruinas`, as colunas no platô em `petMapPaint`).

## O ponto inicial (20/11/2026)

| O quê | O que já existia |
|---|---|
| O nome e o texto | "Ruínas antigas": "Mais longe: mais comida rara e, às vezes, uma cápsula ou o visual que não se vende" |
| No mapa | um platô verde-oliva no alto à esquerda, acima da trilha, com quatro colunas brancas, duas delas quebradas |
| A regra | a do meio: 4 horas (8 salas); traz amora, castanha e mel, a comida rara mais vezes, às vezes a cápsula da máquina do rancho e o visual que não se vende |
| O que se sabia delas | nada além do nome: quem as fez não estava escrito em lugar nenhum |
| A decisão do dono (20/11/2026) | as ruínas são as tábuas de pedra em forma de carta, entalhadas, ligadas à carta do lendário (a sugestão da arte, aceita) |

## A identidade (o que se sente lá)

O lugar mais velho do mundo do bichinho, em silêncio, no alto. Quem sobe a escada sente que entrou na casa de alguém que
não está mais lá. Não dá medo: dá respeito, e uma vontade de entender. As pedras contam uma história que ninguém lê
inteira.

## A lore

Antes das pipelines, os bichinhos nasciam das cartas de pedra. No platô morava um povo que entalhava cartas: tábuas de
pedra com os cantos redondos, a moldura, a janela da arte e a caixa do texto, iguais às cartas de papel de hoje. Cada
carta era o retrato de uma criatura, e diziam que, entalhada com cuidado, a carta acordava e o bicho saía dela.

O povo foi embora há tanto tempo que ninguém lembra o nome dele. Ficaram as colunas da calçada, o portal com a carta
grande entalhada na verga, a cripta onde guardavam as cartas mais antigas e o guardião de pedra, que ainda segura uma
carta como escudo na porta. A figueira cresceu por cima do muro do pátio e engoliu as pedras com as raízes, e a ponte de
corda sobre a fenda é a única coisa que alguém conserta de vez em quando.

A carta que flutua atrás da cabeça do lendário é a lembrança desse tempo: ele é o bicho que ainda se lembra de ter
nascido de uma carta. Por isso os lendários, quando passam pelo portal, fazem a carta da verga brilhar um instante.

Quem viaja para lá volta com a amora que dá no muro do pátio, o mel das abelhas que moram nas colunas e, às vezes, com
o que outros viajantes perderam no caminho: uma cápsula da máquina do rancho, um chapéu de explorador.

## A regra contada pela lore

| A regra (`pet.py`) | Na lore | No desenho |
|---|---|---|
| 4 horas e 8 salas, mais longe que a trilha | o platô, lá no alto | a primeira sala é a escada da encosta; o fundo é o platô com os arcos lá longe |
| a comida rara vem mais vezes | as frutas do pátio, que crescem sem ninguém colher | o achado no caminho |
| a cápsula e o visual que não se vende | o que outros viajantes perderam | a cápsula e o chapéu no chão de pedra |
| o curioso acha mais coisa rara; o acontecimento dele é a cripta | a cripta das cartas mais antigas | ele desce e volta com o "!" |
| o guloso e o carinhoso: o pátio da figueira | a figueira que engoliu o muro, com os figos e os bichinhos que vêm comer | ele come; ou a Mariposa chega e eles fazem amizade |
| o dorminhoco: a coluna caída | a sombra da coluna deitada | ele cochila encostado nela |
| o valente e o sensível: o guardião | o guardião de pedra na porta | o valente encara a estátua e ela não se mexe; o sensível sua e volta |

## De onde sai cada parte do desenho

| Da identidade | No desenho |
|---|---|
| o platô no alto | o fundo `plato`: o céu claro, as encostas do platô em camadas e os arcos quebrados lá longe, mais claros |
| as pedras velhas | o chão de grama rala sobre a pedra, verde-oliva como no mapa, com as lajes à mostra |
| a calçada | o caminho de lajes (`PET_ROAD_MATS.calcada`), gasto e com tufos entre as pedras |
| as cartas entalhadas | a estela em forma de carta (os cantos redondos, a moldura, a janela e a caixa do texto, em relevo na pedra) espalhada pelas salas, a carta da verga do portal e a carta-escudo do guardião |
| a pedra | o creme quente das colunas do mapa (`#d8d2c2`), com a sombra para o roxo e o musgo nas juntas |
| quem foi embora | as colunas quebradas, a coluna caída em gomos, as raízes da figueira |

## As âncoras (o que não muda sem o dono)

- As ruínas são de quem entalhava as cartas de pedra, e a carta entalhada é a marca delas (a ligação com a carta do
  lendário).
- O nome Ruínas antigas, no platô do alto do mapa.
- O guardião de pedra com a carta-escudo, que não se mexe.
- O creme das colunas, como no mapa.

## O guardião (23/11/2026, a sugestão #7 da caixa)

O guardião de pedra continua sem se mexer. Ele segura a passagem para o fundo das ruínas com a carta-escudo, e só abaixa
a carta quando o morador bate o bastante nela. A porta que ele guarda é a das salas mais antigas, onde ficam as coisas
raras. Quem bate forte passa logo; quem bate fraco fica ali, batendo, e pode não chegar ao fundo antes da hora de voltar.
Ninguém se machuca: a estátua não ataca. O sensível sua e volta, como sempre. A pedra é forte contra quem é da pedra.

| A regra (`pet.TRIP_GUARD["ruinas"]`) | Na lore | No desenho |
|---|---|---|
| a luta dura de 1 a 4 salas, pelo dano do morador e o elemento contra a pedra | ele bate na carta-escudo até ela baixar | a sala do guardião repetida, com a carta-escudo que baixa um pouco a cada sala |
| as coisas raras ficam depois dele | o fundo das ruínas, as salas mais antigas | as salas de depois |
| quem leva 4 salas não passa | a hora de voltar chega antes | ele volta da porta |
