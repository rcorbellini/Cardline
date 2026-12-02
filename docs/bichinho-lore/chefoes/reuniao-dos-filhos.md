# A Reunião dos Filhos, os três chefões juntos

A lore e a identidade do evento semanal em que três chefões descem juntos num lugar do vale. O modelo destes arquivos está
em `docs/bichinho-lore/README.md`. No código: `cardline/petreunion.py` (a agenda, os papéis, o foco, a rodada e o prêmio),
`petdefense.advance` e `petdefense.view` (a luta e a reprise), `pet.view` (o selo no mapa) e, na página, `petReunionDraw`,
`petReunionBarsHtml` e `petReunionHtml` (`app.js`).

## O ponto inicial (02/12/2026)

| O quê | O que já existia |
|---|---|
| O pedido do dono | "criar algum evento [...] que traga mais que um chefe pra um determinado mapa, e se derrotar todos tem um prêmio mais da hora, esse evento fica anunciado no mapa"; depois: "os 3 chefes ao mesmo tempo junto, cada um com sua barra de vida acima deles [...] o que não pode acontecer é ficar bichinho lá só andando de um lado pra outro" |
| Os chefões | os doze filhos da Rainha das Doze (`rainha-das-doze.md`): cada um tomou um lugar do vale e levou um pedaço da mãe |
| O chefão de evento | o filho de um lugar que aparece de seis em seis horas; a Reunião toma o lugar de um deles por semana |
| A Rainha | dorme no fundo do vale, e já deixa um ovo, "um filho novo, ainda sem lugar no vale", quando cai |

## A identidade

Não é um chefão novo: são três irmãos que se reúnem. A mãe, dormindo, sonha uma vez por semana e chama três filhos de volta
a um lugar do vale, o do filho que estaria lá naquela hora. Ele recebe dois irmãos, e os três guardam o sono da mãe juntos,
cada um do jeito que sabe: um segura, um refaz, um bate.

## A lore

Os doze filhos brigam desde que saíram de casa, cada um no seu lugar. Mas quando a Rainha sonha, eles ouvem. Na terça à
noite, três deles voltam a se encontrar, e por cinco horas esquecem as brigas: o mais duro se põe na frente, o que refaz
fecha as feridas dos outros e o mais bravo bate em quem chega perto.

Dois dias antes, o vale já sabe: o lugar da Reunião ganha um selo no mapa. Uma hora antes, o sino toca.

Quando um irmão cai, os outros dois se enfurecem. Quando sobra um, ele luta ferido, sozinho, até cair também ou até o sonho
da mãe acabar. Se os três caem, a Rainha, ainda dormindo, manda um presente para quem acordou o vale: um ovo, um irmão
mais novo, e um cristal de memória.

## A regra contada pela lore

| A regra | Na lore |
|---|---|
| Toda terça, das 19h às 24h, no lugar do evento comum daquela hora (`petreunion.DAY`, `HOUR`, `STAY`, `host`) | a noite em que a mãe sonha; o filho daquele lugar recebe os irmãos |
| O selo no mapa 48 h antes, o aviso 1 h antes | o vale já sabe do sonho |
| Os três ao mesmo tempo, cada um com a vida em cima da cabeça | uma reunião, não uma fila |
| O papel de cada um (`ROLE_OF`): o Escudo (a Pedreira, a Geleira, as Dunas), o Curandeiro (o Bosque, a Praia, o Pântano, a Praça) e o Golpe (o Vulcão, o Pico, a Cidadela, a Gruta, o Abismo) | os de casca e de peso seguram; os de raiz, de água e de gosma refazem; os de fogo, de raio e de sombra batem |
| O Escudo vivo deixa os irmãos com o Blindado; o Curandeiro vivo, com o Curandeiro; o Golpe solta o poder 1,5 vez mais forte | cada um protege os irmãos do jeito dele |
| Quem cai deixa os outros furiosos (o Furioso: atacam duas vezes mais depressa); o último fica ferido | irmão que vê o outro cair não perdoa |
| O foco de cada conta, com o Automático pela personalidade (o valente no Golpe, o carinhoso no Curandeiro, o teimoso no Escudo) | cada bichinho escolhe com quem brigar |
| O ovo raro ou melhor e o cristal para quem bateu nos três | o presente da mãe que dorme |

## De onde sai cada parte do desenho (para o `bichinho-arte`)

O desenho de 02/12/2026 é o funcional: os três chefões lado a lado (o Escudo à esquerda, o Curandeiro no meio, o Golpe à
direita), cada um com a barra de nove camadas em cima da cabeça, o círculo vermelho da fúria, as três barras pequenas no
topo e o selo "×3" no pino do mapa. Falta, para o acabamento:

| Da identidade | No desenho (a fazer) |
|---|---|
| o vale já sabe, dois dias antes | o presságio no céu do lugar nas cores dos três, e as silhuetas deles no pino do mapa |
| a mãe que sonha | a coroa apagada da Rainha no selo da Reunião |
| cada irmão protege do jeito dele | o efeito da aura: a casca do Escudo nos irmãos, o brilho do Curandeiro fechando a ferida |
| a fúria quando um cai | a pose furiosa de cada chefão (hoje é o círculo vermelho e a fase) |
| cada grupo bate no seu | o golpe de longe, o momento e a pose de ataque de cada irmão (hoje só o do foco de quem olha tem o momento) |

## As âncoras (o que não pode mudar sem o dono)

- Três chefões ao mesmo tempo, num lugar, com a vida de cada um em cima da cabeça.
- Ninguém fica parado: todo bichinho acordado no lugar tem posto e alvo.
- Anunciada no mapa antes, uma vez por semana, no lugar de um evento comum.
- O prêmio de cada irmão para quem bateu nele, e o de derrubar os três para quem bateu em todos.
- Sem visual exclusivo (o dono, 02/12/2026).
