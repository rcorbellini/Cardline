# O Ent Ancião, o chefão do Bosque

A lore e a identidade dele, para quem for mexer no desenho, no texto ou na mecânica. O modelo destes arquivos está em
`docs/bichinho-lore/README.md`, e a regra, na bíblia (`docs/bichinho-arte.md`, seção 1, "A identidade vem antes do
desenho"). Chave no código: `ent` (`petdefense.BOSSES["bosque"]`, `PET_BOSS_ART.ent`).

## O ponto inicial (o que ele já era)

| O quê | Em 19/11/2026, antes do redesenho |
|---|---|
| O nome | Ent Ancião: a árvore que anda, e ancião, o mais velho de todos. O nome diz a identidade: é um velho |
| O lugar | o Bosque, "dá frutas", de chuva, névoa e sol, com os pinheiros, as árvores de copa redonda, os tocos e a clareira de flores no meio, onde o time fica (é um lugar de sobrevivência: os monstrinhos vêm de todos os lados do mato). Os vizinhos: o Musguinho, a Mariposa, a Joaninha, o Vagalume, o Cogumelo-pintado, o Pintadinho, a Lesma-de-folha, a Dríade e o Ouriço |
| O elemento | folha |
| A regra | vida 11, armadura 0,3, o segundo mais lento do vale (3,5); fecha as feridas depressa (1,5% da vida por segundo), menos queimando |
| No evento | cura os monstrinhos do caminho |
| A relíquia | a Raiz do Ent Ancião: as feridas fecham depressa, e ele segura 5% do dano |
| Também | o Coração da Raiz Antiga, item único da Folha: "Uma semente do primeiro Ent, que ainda bate" |
| O desenho | o tronco em ovo de frente, com a sombra de travesseiro, o rosto de retângulos pretos, os braços de graveto com uma bola de folhas na ponta, a copa em três nuvens verdes e duas raízes como pés. Bravo, os olhos laranja; ferido, a copa amarela de outono |

O que o dono e quem joga conhecem: a árvore velha e lenta do Bosque, que se cura. A defesa do dono no Bosque passa do
nível 150 (é o sexto lugar que ele mais joga).

O que estava errado no jeito, e não na identidade:

- **O ovo de frente** com a sombra de travesseiro não é tronco, e o rosto de retângulos não diz "velho".
- **A copa verde** some no meio das árvores verdes do Bosque.
- **As bolas de folha na ponta dos braços** lembram a árvore de mentira de um jogo de monstrinhos de bolso.
- **A cura e o evento** eram só uma cruz verde, e nada dizia por que o fogo para a cura.

O que fica para o dono decidir: **"Ent" é a palavra que Tolkien inventou para as árvores que andam** em O Senhor dos
Anéis. O nome é uma âncora (trocar é decisão do dono); o desenho foge do ent dos filmes (o gigante magro de pernas
compridas e barba de musgo).

## A identidade

A árvore mais velha do Bosque, que um dia arrancou as raízes do chão e saiu andando. É um velho: lento, ranzinza e
teimoso, de costas curvadas, que anda apoiado numa bengala de galho. Não é mau: é o dono antigo do lugar, e quer a
clareira de volta.

## A lore

A clareira de flores no meio do Bosque é onde o Ent Ancião ficava, antes de o Bosque ser bosque. Quando as outras árvores
cresceram em volta, ele já era velho demais para ficar parado: puxou as raízes da terra, quebrou um galho seco para usar
de bengala e foi andar pelo mato. A cova onde ele ficava virou a clareira, e é ali que os bichinhos se juntam.

A cada dez níveis, quando os bichinhos ficam na clareira, ele volta para o lugar dele, devagar, e o mato inteiro vem
junto. A seiva dele fecha qualquer ferida, menos a queimada: árvore tem medo de fogo. Quando ele crava a bengala e as
raízes no chão, a seiva corre por baixo da terra até os bichos do mato, e eles saram também.

Calmo, a copa é verde-escura e velha, com os galhos secos aparecendo. Bravo, as folhas se eriçam e os olhos acendem.
Ferido, a copa amarela como no outono e as folhas caem. Quando cai, ele tomba para a frente como uma árvore cortada, as
folhas voam, o tronco afunda na terra e fica só uma raiz com um broto: a Raiz do Ent Ancião. O broto é por que ele volta.

## A regra contada pela lore

| A regra (`petdefense`) | Na lore | No desenho |
|---|---|---|
| o segundo mais lento | um velho de costas curvadas | ele se arrasta nas raízes, apoiado na bengala |
| a armadura 0,3 | a casca grossa | a casca com as rugas e os nós |
| fecha as feridas, menos queimando | a seiva; árvore tem medo de fogo | as folhinhas que brotam quando a ferida fecha |
| no evento, cura os monstrinhos | a seiva corre pelas raízes até o mato | a bengala cravada e a luz verde correndo pelo chão até cada monstrinho |
| as fases (`petBossPhase`) | bravo, as folhas eriçam; ferido, o outono | bravo, os olhos acesos e a copa eriçada; ferido, a copa amarela, os galhos à vista e as folhas caindo |
| volta a cada dez níveis | o broto da raiz que fica | o broto na queda |
| a relíquia (a cura e a casca) | a raiz que ele deixa | a raiz com o broto, no chão, na queda |

## De onde sai cada parte do desenho

| Da identidade | No desenho |
|---|---|
| a árvore que anda | o tronco grosso e curto, curvado para a frente em três quartos, que se apoia em várias raízes abertas no chão (não são duas pernas) |
| o velho | as costas curvadas com a copa como uma corcunda, a sobrancelha de casca pesada sobre os olhos fundos, o nariz de nó de galho e a bengala de galho seco na mão da frente |
| a casca grossa | a casca em sulcos verticais, o claro à esquerda e o escuro à direita, com os nós |
| o velho demais | a copa verde-escura, de tufos, com galhos secos espetando para fora, que separa ele das árvores redondas do Bosque |
| a seiva e o outono | as folhinhas novas que brotam (a cura) e a copa amarela que perde folhas (ferido) |

## As âncoras (o que não pode mudar sem o dono)

- Ele é a árvore velha e lenta do Bosque, que se cura e para de se curar quando queima.
- A copa verde (bravo, os olhos acesos; ferido, a copa amarela de outono) e o nome.
- Original: nada do ent dos filmes (o gigante magro, de pernas compridas e barba de musgo), nem da árvore de mentira com
  bolas verdes nas mãos, nem da árvore-fantasma de um olho só. O nosso é um velho curvado, de bengala, que anda nas raízes.

## O que mudou

- **19/11/2026:** o redesenho, a partir desta lore. O nome, a copa verde, os olhos acesos quando bravo, a copa de outono
  quando ferido, a lentidão e a cura ficaram. Saíram o ovo de frente, o rosto de retângulos e as bolas verdes nas mãos.
  Entraram o tronco curvado em três quartos, as raízes abertas, a bengala, a sobrancelha e o nariz de nó, os galhos
  secos, as folhinhas da cura, a bengala cravada e a seiva correndo pelo chão no evento e a queda em que ele tomba e fica
  a raiz com o broto. As regras do desenho estão na bíblia (seção 2, "O Ent Ancião").
- **10/12/2026:** a regra da queimada chegou à luta solta (o evento, o covil, a Reunião e a Rainha): o que quem vence a
  Folha tira dele não entra na ferida que a seiva fecha (`petdefense.BOSS_TUNE["ent"]["burn"]`). No desenho, o golpe de
  fogo deixa a marca de carvão com a fresta em brasa que esfria, as folhinhas da cura brotam longe dela, a marca solta
  fumaça na cura e a linha diz "A seiva do Ent não fecha a queimada de...". A identidade não mudou: é a âncora "para de
  se curar quando queima" contada na luta. As regras estão na bíblia (seção 8, "A queimada do Ent Ancião na luta solta").
