# O Mamute de gelo, o chefão da Geleira

A lore e a identidade dele, para quem for mexer no desenho, no texto ou na mecânica. O modelo destes arquivos está em
`docs/bichinho-lore/README.md`, e a regra, na bíblia (`docs/bichinho-arte.md`, seção 1, "A identidade vem antes do
desenho"). Chave no código: `mamute` (`petdefense.BOSSES["geleira"]`, `PET_BOSS_ART.mamute`).

## O ponto inicial (o que ele já era)

| O quê | Em 19/11/2026, antes do redesenho |
|---|---|
| O nome | Mamute de gelo: o mamute, o elefante peludo das eras do gelo, de presas curvas e corcova, e de gelo, preso nele |
| O lugar | a Geleira, a região da fronteira que abre no nível 20: "o gelo eterno atrás do Pico: pinguins que deslizam e iétis que fecham as feridas. Dá algas", de neve, vento e tempo nublado, com o chão de neve, os pinheiros, os cristais de gelo e o lago congelado. Os vizinhos: o Pinguim e o Iéti |
| O elemento | maré |
| A regra | o mais lento de todos (2,8), a vida 16 e a casca de gelo que segura quase metade do golpe (armadura 0,45); a cada sete segundos, o pisão atordoa os bichinhos perto |
| No evento | faz o chão tremer: o time fica um segundo sem bater |
| A relíquia | a Presa do Mamute: 20% mais vida, e segura 6% do dano |
| O desenho | um ovo branco de lado com a cabeça redonda de olho arregalado, quatro pernas de palito, a presa fina de gelo, a tromba reta e duas pontas de gelo nas costas. Bravo, o olho vermelho |

O que o dono e quem joga conhecem: o mamute grande e lento da Geleira, de presas, que pisa. A defesa do dono na Geleira
passa do nível 50.

O que estava errado no jeito, e não na identidade:

- **Branco na neve branca:** ele sumia no chão da Geleira, e o contorno fino era o que o separava.
- **O ovo com o olho arregalado** não tem nada de mamute (a corcova, a cabeça alta, as presas curvas, o pelo), e "de
  gelo" eram só duas pontas nas costas.
- **O pisão** era o anel genérico, igual ao do Golem, e as fases só mudavam a cor do olho.

## A identidade

O mamute que dormiu mil anos dentro da Geleira. A manada passou pelo vale quando tudo era gelo; ele ficou para trás,
deitou numa nevasca e congelou. O gelo cresceu no pelo dele como uma casca. É velho, enorme e pacato, mas não gosta de
ser acordado: quando acorda, bufa vapor e pisa.

## A lore

Antes do Pico ter nome, uma manada de mamutes atravessava o vale todo inverno. Um deles, o maior, parou para descansar
atrás do Pico numa noite de nevasca e não levantou mais: a neve o cobriu, a neve virou gelo, e o gelo virou a Geleira.

Mil anos depois, os bichinhos começaram a defender o caminho da Geleira, e o barulho das levas acordou o que dormia no
gelo. A cada dez níveis, ele sai da Geleira, devagar, com o pelo ainda preso numa casca de gelo azul: é ela que segura
quase metade de cada golpe. Quem chega perto leva o pisão: ele empina nas patas de trás, levanta a tromba e bate as da
frente no chão, e o gelo do chão estoura em pontas até o bichinho.

Calmo, ele bufa vapor pela tromba. Bravo, empina mais vezes, o olho fica vermelho e o vapor sai em jatos. Ferido, a
casca de gelo racha e cai aos pedaços, o pelo aparece por baixo, e a ponta de uma presa quebra. Quando cai, ele ajoelha,
deita e a casca se estilhaça; a neve cobre o resto, e em cima do monte fica a presa: a Presa do Mamute. O resto da manada
ainda dorme na Geleira, e um deles acorda.

## A regra contada pela lore

| A regra (`petdefense`) | Na lore | No desenho |
|---|---|---|
| o mais lento de todos | o mais velho e pesado, recém-acordado | as pernas grossas como colunas, o passo curto |
| a casca segura quase metade do golpe | o gelo que cresceu no pelo | as placas de gelo azul nas costas e na corcova |
| na defesa do caminho, o pisão atordoa os perto | ele empina e bate as patas da frente | antes da hora, empinado e de tromba no alto; na hora, as patas no chão e as pontas de gelo estourando até o bichinho |
| na luta solta (o evento, o covil, a Reunião e a Rainha), desde 11/12/2026, as pontas de gelo (`petreunion.SKILLS["gelo"]`): o mais perto atordoado 2 s, e todos em volta com o pé no gelo, o golpe mais devagar por 20 s | ele empina e bate as patas da frente, e o gelo do chão estoura em pontas até o bichinho e prende o pé dele | empinado e de tromba no alto; as patas no chão, o anel de pontas em volta dele e a fila até cada um, a moita grande no da frente; depois, a crosta azul baixa em cada pé, que derrete no fim (`petMamuteGelo`, `petFrostFoot`) |
| no evento, o tremor no time | ele bate no gelo do fundo | as pontas de gelo que correm pelo chão desde o fundo |
| as fases (`petBossPhase`) | bravo, bufa; ferido, a casca racha | bravo, o olho vermelho e os jatos de vapor; ferido, as placas caídas, o pelo à vista e a presa quebrada |
| a relíquia (a vida e a defesa) | a presa que ele deixa | a presa em cima do monte de neve, na queda |

## De onde sai cada parte do desenho

| Da identidade | No desenho |
|---|---|
| o mamute | a corcova alta nos ombros, as costas que descem até o quadril, a cabeça alta e abaulada, as presas longas que curvam para cima e para dentro, a tromba entre elas, a orelha pequena e as quatro pernas grossas, em três quartos e virado para onde vai |
| o pelo de mil anos | o pelo marrom-acinzentado, comprido e em mechas, com a franja que pende da barriga e das pernas; escuro contra a neve |
| o gelo que cresceu nele | as placas angulosas de gelo azul translúcido nas costas, com o brilho branco |
| recém-acordado, bufando | o vapor que sai da tromba |

## As âncoras (o que não pode mudar sem o dono)

- Ele é o mamute grande e lento da Geleira, de presas curvas e tromba, que pisa, e a casca de gelo que segura o golpe.
- Bravo, o olho vermelho.
- Original: um mamute de verdade (a corcova, a cabeça alta, a tromba), e não o porco peludo de presas e focinho de um
  jogo de monstrinhos de bolso; o que é só dele é a casca da Geleira presa no pelo.

## O que mudou

- **19/11/2026:** o redesenho, a partir desta lore. O nome, as presas, a tromba, a lentidão, o pisão, o gelo nas costas
  e o olho vermelho quando bravo ficaram. Saíram o ovo branco, o olho arregalado e as pernas de palito. O pelo deixou de
  ser branco: na neve, o branco sumia, e o que é de gelo nele é a casca (decisão de gosto, para o dono confirmar).
  Entraram a corcova e a cabeça alta em três quartos, o pelo em mechas, as placas de gelo, o vapor, o empinar e as pontas
  de gelo do pisão, a casca que racha e a presa quebrada quando ferido, e a queda em que fica a presa no monte de neve. As
  regras do desenho estão na bíblia (seção 2, "O Mamute de gelo").
- **11/12/2026:** na luta solta, o pisão (que ele repartia com o Golem) virou as pontas de gelo, o golpe dele: o da
  frente atordoado e o pé de todos em volta no gelo. O Golem segue com o pisão, que racha a pedra; na defesa do caminho, o
  Mamute também segue com o pisão.
