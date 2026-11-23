# A Ilha distante (e o mar até ela), a expedição da noite

A lore e a identidade dela, para quem for mexer no desenho, no texto ou na regra. O modelo destes arquivos está em
`docs/bichinho-lore/README.md`, e a regra de fazer a identidade antes da arte, na bíblia (`docs/bichinho-arte.md`, seção
1). No código: `pet.TRIPS["ilha"]`, `pet.TRIP_ROOMS["ilha"]`, `pet.TRIP_FIND_ROOMS` e `pet.TRIP_EVENTS` (a regra),
`PET_TRIP_DEST.ilha` e `PET_TRIP_DEST.mar` e `PET_TRIP_ROOMS` (as salas, no `app.js`) e o canto de baixo à direita do mapa
do vale (`PET_MAP.ilha`, a ilha com o coqueiro em `petMapPaint`).

## O ponto inicial (20/11/2026)

| O quê | O que já existia |
|---|---|
| O nome e o texto | "Ilha distante": "A noite toda: a que mais rende, e a única que traz, com sorte, um cristal de memória ou um ovo selvagem" |
| No mapa | uma ilhota de areia com um coqueiro, no mar, no canto de baixo à direita, longe da Praia |
| A regra | a mais longa: 8 horas (16 salas); o mar vem antes (até 4 salas) e a chegada depois; traz alga, pimenta e fruta, a comida rara metade das vezes, a cápsula, o visual que não se vende e, só ela, o cristal de memória (5%) e o ovo selvagem (1%) |
| A Praia | o lugar mais perto do mar no vale, com o píer de madeira e o barquinho de vela listrada |
| O cristal de memória | "o que fica de quem se vai" (`petlegacy`): até 20/11, só vinha da despedida, dos marcos da vida e do Monstrodex |
| O ovo selvagem (decisão do dono, 20/11/2026) | comum, sem a sorte das cartas; o desenho é o ovo do bichinho (`petart.egg`) |

## A identidade (o que se sente lá)

A viagem de verdade: sair do píer, perder a costa de vista, dormir no barco e acordar com a ilha na frente. É longe, é a
noite inteira, e lá tem o que não se acha em mais nenhum lugar. Quem volta da Ilha tem história para contar.

## A lore

O barquinho de vela listrada que fica amarrado no píer da Praia é o da Ilha. Quem vai desamarra, entra e rema para longe
da costa, até não ver mais nada além de água. O mar é calmo quase sempre, mas tem trechos de onda grande, e um rochedo
no meio do caminho onde as gaivotas fazem ninho. Como a viagem é longa, a noite cai no mar: o viajante dorme no barco,
com a lanterna acesa, embalado pela água.

A Ilha distante é para onde o mar leva o que se perde. Na areia chegam conchas de todo tipo, cocos e, uma vez ou outra,
um cristal de memória: o que fica de um bichinho que se foi vai parar na Ilha, e o mar devolve. Por isso o cristal
brilha quando alguém chega perto.

Na Ilha moram os bichinhos selvagens, que nunca nasceram de uma carta. Eles fazem ninho na areia, acima da linha da
maré, e muito de vez em quando um ovo fica sem ninguém. Quem acha esse ovo e leva para o rancho ganha um monstrinho comum,
sem a sorte das cartas, mas que nasceu livre. Os caranguejos vivem nas pedras e não gostam de visita; a gruta da maré só
abre quando a água desce; e quem acende a fogueira na praia tem companhia até de manhã.

## A regra contada pela lore

| A regra (`pet.py`) | Na lore | No desenho |
|---|---|---|
| 8 horas e 16 salas, "a noite toda" | a viagem longa, com a noite no mar | a sala da noite no mar: o céu de estrelas, a lua e a lanterna |
| a primeira sala é o píer, e o mar vem antes da ilha (até 4 salas) | sair do píer da Praia e remar até a ilha | o píer com o barco; nas salas do mar, o barco e a ilha que cresce no horizonte a cada sala |
| a chegada | o barco encosta na areia | o barco na beira, ele pula para a areia |
| o cristal de memória, só na Ilha, numa sala só dele | o que fica de quem se foi, que o mar devolve | o cristal preso na pedra da areia, brilhando |
| o ovo selvagem, só na Ilha, numa sala só dele | o ninho dos bichinhos selvagens, acima da maré | o ninho de gravetos com o ovo |
| a comida: alga, pimenta e fruta | a alga da beira, a pimenteira do mato, os cocos | o achado na areia |
| o guloso: o coqueiral | os cocos que caem | ele come o coco aberto |
| o curioso: a gruta da maré | a gruta que só abre com a maré baixa | ele entra e volta com o "!" |
| o dorminhoco: a fogueira | a fogueira da praia, que faz companhia | ele cochila do lado do fogo |
| o carinhoso: a praia de conchas | os bichinhos selvagens da areia | a Tartaruga da Praia chega perto, e os corações |
| o sensível: as pedras dos caranguejos (e a meia-volta) | os caranguejos que não gostam de visita | os caranguejos de pinça aberta, ele sua e volta |
| o valente enfrenta um monstrinho numa sala qualquer | os monstrinhos da Praia também moram lá | o Caranguejo da Praia aparece e foge do golpe |

## De onde sai cada parte do desenho

| Da identidade | No desenho |
|---|---|
| o píer e o barco da Praia | o píer de tábuas que entra na água e o barquinho de vela vermelha e branca, como os da cena da Praia, do tamanho de levar um bichinho |
| o mar aberto | o chão de água (`mar`): as faixas de azul do fundo para a frente, as cristas, o brilho do sol, e o céu baixo em cima |
| a ilha lá longe | a ilhota com o coqueiro no horizonte, maior a cada sala do mar |
| as ondas grandes | as cristas largas com a espuma, e o barco que sobe e desce mais |
| o rochedo | a pedra alta no mar, com as gaivotas e a espuma em volta |
| a noite no mar | o céu escuro com as estrelas e a lua, o reflexo dela na água e a lanterna do barco acesa |
| a ilha | a areia da Praia, o mar na faixa de cima, o caminho de areia batida, os coqueiros, as conchas e as estrelas-do-mar dos lados |
| o cristal | a pedra com o cristal lilás de memória, com o brilho que pulsa |
| o ninho | o ninho de gravetos na areia e o ovo (o mesmo desenho do ovo do bichinho) |

## As âncoras (o que não muda sem o dono)

- É a viagem longa, de uma noite inteira, por mar, no barco da Praia.
- O nome Ilha distante, no canto do mapa, com o coqueiro.
- Só a Ilha traz o cristal de memória e o ovo selvagem, e cada um tem a sala dele.
- O ovo selvagem é comum, nasce livre e tem o desenho do ovo do bichinho.

## O guardião: o Caranguejo das pedras (23/11/2026, a sugestão #7 da caixa)

Entre a praia da chegada e o miolo da ilha, onde ficam os ninhos e onde o mar deixa os cristais, há um caminho de pedras.
Ali mora o maior dos caranguejos que "não gostam de visita": o Caranguejo das pedras, da maré, com uma pinça maior que a
outra. Ele não deixa ninguém passar sem briga. Quem é forte, ou de um elemento que a maré não aguenta, faz ele recuar
para a toca logo; quem é fraco leva a noite inteira na beira das pedras. Ninguém se machuca: o caranguejo só empurra e
belisca, e no fim volta para a toca. O sensível vê as pinças e dá meia-volta, como sempre.

| A regra (`pet.TRIP_GUARD["ilha"]`) | Na lore | No desenho |
|---|---|---|
| a luta dura de 1 a 4 salas, pelo dano do morador e o elemento contra a maré | ele empurra o caranguejo até a toca | a sala dos caranguejos repetida, com o grande na frente e recuando um pouco a cada sala |
| as coisas raras (o cristal, o ovo, a cápsula) ficam depois dele | o miolo da ilha, acima da maré | as salas de depois |
