# A Trilha da mata, a expedição de perto

A lore e a identidade dela, para quem for mexer no desenho, no texto ou na regra. O modelo destes arquivos está em
`docs/bichinho-lore/README.md`, e a regra de fazer a identidade antes da arte, na bíblia (`docs/bichinho-arte.md`, seção
1). No código: `pet.TRIPS["trilha"]`, `pet.TRIP_ROOMS["trilha"]` e `pet.TRIP_EVENTS` (a regra), `PET_TRIP_DEST.trilha` e
`PET_TRIP_ROOMS` (as salas, no `app.js`) e o canto esquerdo do mapa do vale (`PET_MAP.trilha`, a placa em `petMapPaint`).

## O ponto inicial (20/11/2026)

| O quê | O que já existia |
|---|---|
| O nome e o texto | "Trilha da mata": "Perto e rápida: comida e, às vezes, a comida rara" |
| No mapa | a ponta esquerda do vale, depois do Bosque, onde a estradinha de terra sai do mapa, com a placa de madeira na beira |
| A regra | a mais curta: 2 horas (4 salas de meia hora); traz fruta, castanha e mel, e às vezes a comida rara; não traz cápsula, visual, cristal nem ovo |
| Quem vai | um morador do rancho, desde 20/11 (antes, o próprio bichinho) |

O nome diz a identidade: é uma trilha (um caminho a pé, estreito, de terra) e é da mata (a floresta fechada que começa
no Bosque e continua para fora do mapa).

## A identidade (o que se sente lá)

O passeio no mato perto de casa: a sombra fresca, o barulho do riacho, a fruta no pé. É a primeira aventura de quem mora
no rancho, curta e sem perigo de verdade. O susto maior é a grota, e a recompensa é a barriga cheia.

## A lore

A trilha foi aberta pelos primeiros moradores do rancho, que iam buscar fruta, castanha e mel na mata do outro lado do
Bosque. Alguém pregou uma placa de madeira na entrada, com a seta pintada, e o caminho de terra ficou marcado de tanto
pé passar.

Quem segue a trilha atravessa a mata em quatro trechos. Tem o tronco que caiu atravessado num temporal e ninguém tirou,
o riacho raso com as pedras de pisar, a grota funda que só se passa pendurado no cipó, a amoreira carregada que nenhum
guloso consegue deixar para trás, a toca embaixo da raiz grande (ninguém sabe o que mora lá), a clareira onde o sol
bate e os bichinhos selvagens vêm se esquentar, e o tronco oco, tão grande que dá para passar por dentro, onde as
abelhas fazem o mel.

Quem vai volta antes do almoço, com a sacola cheia e as patas sujas de terra.

## A regra contada pela lore

| A regra (`pet.py`) | Na lore | No desenho |
|---|---|---|
| a mais curta, 2 horas e 4 salas | o passeio de perto, que acaba antes do almoço | a primeira sala é a placa da entrada; a mata do Bosque no fundo |
| traz fruta, castanha e mel | a fruta no pé, a castanha no chão, o mel do tronco oco | o achado no caminho, na sala sorteada |
| o guloso come metade (`trip_plan`) e o acontecimento dele é a amoreira | a amoreira que nenhum guloso deixa para trás | ele para embaixo dela e come |
| o curioso acha mais coisa rara; o acontecimento dele é a toca | a toca da raiz, que ninguém sabe o que tem | ele entra e volta com o "!" |
| o dorminhoco demora 30% mais; o acontecimento dele é o tronco oco | o tronco que dá sombra e silêncio | ele cochila dentro dele |
| o carinhoso faz amizade; o acontecimento dele é a clareira | os bichinhos selvagens que vêm tomar sol | o Vagalume do Bosque chega perto, e os corações |
| o sensível volta mais cedo; a meia-volta dele é a grota | o buraco fundo, só com o cipó | ele olha para baixo, sua e volta por onde veio |
| o valente enfrenta um monstrinho numa sala qualquer | os monstrinhos do Bosque, que também andam pela mata | o Ouriço do Bosque aparece no caminho e foge do golpe |
| o disciplinado treina no caminho | — | ele treina golpes numa sala qualquer |

## De onde sai cada parte do desenho

| Da identidade | No desenho |
|---|---|
| a mata fechada | o fundo da floresta (`PET_BACKDROPS.floresta`) e o chão do Bosque, com as árvores, os pinheiros, as samambaias e os cogumelos dos lados |
| a trilha de terra | o caminho de terra (`PET_ROAD_MATS.terra`) de ponta a ponta, da esquerda para a direita |
| a placa da entrada | a placa de madeira com a seta, como a do mapa, e a porteira de toras |
| o tronco do temporal | o tronco grande atravessado na diagonal, com a raiz arrancada numa ponta e o musgo em cima; ele pula |
| o riacho raso | a água que desce do fundo para a frente, com as pedras de pisar; ele pula de pedra em pedra |
| a grota e o cipó | a fenda escura de beira a beira, a árvore torta do outro lado e o cipó pendurado; ele atravessa balançando (a única sala com cipó) |
| a amoreira | a árvore baixa com os galhos por cima do caminho e as amoras roxas no chão |
| a toca da raiz | a raiz grossa que faz um arco por cima do caminho, com a boca escura da toca embaixo |
| a clareira | o círculo de luz no chão, com as flores em volta |
| o tronco oco | o tronco deitado ao longo do caminho, com a boca nas duas pontas e a colmeia; ele entra de um lado e sai do outro |

## O Ouriço da toca, o guardião da Trilha (23/11/2026, a sugestão #11 da caixa)

O ponto inicial: a toca embaixo da raiz grande ("ninguém sabe o que mora lá") e o Ouriço do Bosque, o monstrinho que já
anda pela mata e foge do golpe do valente. A regra nova: a Trilha ganhou um guardião, forte como o bichinho mais forte do
jogo, e o prêmio do fim fica depois dele (`pet.TRIP_GUARD["trilha"]`).

A lore: o que mora na toca é o Ouriço mais velho do Bosque, tão grande que os espinhos raspam o teto da raiz. Ele dorme
o dia inteiro e não gosta de visita: quando alguém passa, ele se enrola na boca da toca e vira uma bola de espinhos que
fecha o caminho. Quem bate forte o bastante faz ele desenrolar e voltar a dormir; quem não consegue segue a trilha do
lado de cá, com o que achou no começo. Atrás da toca fica a parte da mata que só os mais fortes conhecem, com as moedas
perdidas dos primeiros moradores e o pó das pedras do riacho de cima.

| A regra | Na lore | No desenho (com o agente `bichinho-arte`) |
|---|---|---|
| o guardião segura nas salas da toca | o Ouriço enrolado na boca da toca | a bola de espinhos que cede um pouco a cada golpe |
| de folha | o bicho do Bosque | as cores do Ouriço do Bosque, maior e mais escuro |
| ninguém se machuca | ele só se enrola | quem não passa fica parado na frente, suando |
| o prêmio do fim depois dele | a mata de trás da toca | as salas depois dele, as mesmas da trilha |

O sensível continua dando meia-volta na grota, antes de chegar à toca.

## As âncoras (o que não muda sem o dono)

- É a expedição de perto, a mais curta, pela mata atrás do Bosque. Desde 23/11, com o guardião na toca.
- O nome Trilha da mata e a placa na entrada.
- A grota com o cipó, e o cipó só nela.
- Nada do Pitfall além da estrutura das salas: nada de jacaré, poço de piche, escorpião ou barra de ouro.
