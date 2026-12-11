# O Dragão de Brasa, o chefão do Vulcão

A lore e a identidade dele, para quem for mexer no desenho, no texto ou na mecânica. O modelo destes arquivos está em
`docs/bichinho-lore/README.md`, e a regra, na bíblia (`docs/bichinho-arte.md`, seção 1, "A identidade vem antes do
desenho"). Chave no código: `dragao` (`petdefense.BOSSES["vulcao"]`, `PET_BOSS_ART.dragao`).

## O ponto inicial (o que ele já era)

| O quê | Em 19/11/2026, antes do redesenho |
|---|---|
| O nome | Dragão de Brasa: um dragão, e de brasa (o carvão que queima por dentro, debaixo da cinza; não a labareda) |
| O lugar | o Vulcão, "quente: dá pimentas", com calor quase sempre. Os vizinhos são da cinza, do basalto e do magma: o Magmazinho, o Morcego-de-cinza, o Besouro-de-obsidiana, a Fumarola, o Cogumelo-de-cinza, a Cinzinha, a Lesma-de-magma, a Salamandra e o Tatu-de-basalto |
| O elemento | brasa |
| A regra | vida 13, armadura 0,25 e velocidade 4,2 (pesado e de casca, no meio do vale); a cada seis segundos, o sopro: cospe fogo no bichinho mais perto, que fica dois segundos sem bater. O fogo não o queima |
| No evento | cospe fogo no bichinho mais forte do time, que fica dois segundos sem bater |
| A relíquia | o Coração do Dragão: o golpe sangra 15% e o efeito do elemento dura 20% mais |
| O desenho | o dragão vermelho-alaranjado, de lado, com a barriga creme, os chifres claros, as asas em triângulo que batem, o rabo de bolinhas com uma chama na ponta e o jato de fogo num triângulo laranja. As três fases eram iguais (só o olho ficava branco) |

O que o dono e quem joga conhecem: o dragão vermelho de chifres do Vulcão, que bate as asas e cospe fogo. É o segundo
lugar que o dono mais joga (a defesa dele no Vulcão passa do nível 500, uns 50 encontros) e o covil dele é o melhor do
dono (o grau 6).

O que estava errado no jeito, e não na identidade:

- **A chama na ponta do rabo e a barriga creme** são a marca de um lagarto de fogo de um jogo famoso. A bíblia não deixa
  nada lembrar monstro de outro jogo.
- **Laranja no meio da lava:** no Vulcão, o corpo dele some no chão aceso e no lago de lava.
- **As fases não se viam**, e o corpo era uma pilha de bolas (o rabo, uma lagarta).

## A identidade

O dragão que é uma brasa viva: por fora, a casca de carvão e a cinza; por dentro, o fogo guardado, que só aparece nas
rachaduras. Brasa não é labareda: queima baixo e dura muito. Ele é velho, pesado e paciente, rabugento como um forno
antigo. Não corre atrás de ninguém: espera chegar perto e sopra. O que ele quer é guardar o calor do Vulcão.

## A lore

O Vulcão é quente porque, no fundo dele, uma brasa nunca apagou. Ela dorme enrolada na boca da cratera, coberta de
cinza, e de longe parece pedra. É o Dragão de Brasa. A cinza em que ele dorme fica quente o ano inteiro, e é nela que
brotam as pimentas do Vulcão (a mais ardida, a Pimenta-dragão, só nasce onde ele deitou).

Quando os bichinhos defendem o caminho do Vulcão, ele acorda a cada dez níveis. Não tem pressa: anda pesado, e o
primeiro golpe bate na casca de carvão, que segura parte dele. O fogo não o queima, porque o fogo é ele. Quem chega
perto leva o sopro: ele puxa o ar, o coração acende no peito, e o fogo de dentro sai pela boca. O bichinho chamuscado
para dois segundos para se apagar.

Cada golpe racha a casca. Bravo, ele abre as rachaduras e mostra o fogo, e os olhos ficam brancos de quentes. Ferido, a
casca cai aos pedaços e o fogo escapa por onde ela estava: as asas furam como papel queimando, e a fumaça sobe das
costas. Sem a casca, a brasa queima depressa demais, e é assim que ele cai.

Caindo, o fogo apaga. O corpo esfria, fica cinza e desmorona, e no monte de cinza sobra uma brasa ainda acesa: um
pedaço do coração dele. Quem o derruba no covil leva essa brasa, o Coração do Dragão, que faz o golpe de quem a carrega
queimar por mais tempo. O resto do coração fica no Vulcão, e é dele que o dragão acende de novo.

Gigante, no evento, ele sobe inteiro da cratera, no fundo do lugar, e cospe o fogo de lá no bichinho mais forte do
time: o dragão velho sabe quem é a ameaça.

## A regra contada pela lore

| A regra (`petdefense`) | Na lore | No desenho |
|---|---|---|
| a armadura (0,25) | a casca de carvão segura parte do golpe | a casca escura e grossa, com as placas nas costas como lava que esfriou |
| o fogo não o queima | o fogo é ele | o fogo mora dentro dele: nas rachaduras, na barriga, no coração e na boca |
| o sopro no bichinho mais perto, dois segundos sem bater | ele puxa o ar e sopra o fogo de dentro | a puxada (o peito acende e as brasas entram na boca), o jato e as chamas no bichinho |
| no evento, o sopro no mais forte | o dragão velho sabe quem é a ameaça | a bola de fogo sai da boca dele, no fundo, e cai no bichinho |
| na luta solta (o evento, o covil, a Reunião e a Rainha), a cada 8 s o sopro no mais perto: sem Provocação, o fogo sai triplo (`BOSS_TUNE["dragao"]["bare"]`); com ela, normal (11/12/2026: "pede o tanque") | ele não corre atrás de ninguém: espera chegar perto e sopra. Quem chega sem provocar leva o fogo de dentro inteiro; o tanque que provoca o apara | o fogo triplo: a puxada de mais longe, a bola maior com o miolo branco, o clarão e as brasas maiores, cinco chamas, o número dourado e o bichinho chamuscado por 3,5 s (as chamas no corpo enquanto não bate, a fuligem, as fagulhas e a fumaça). O segurado: a bola estoura no escudo do tanque (o arco de luz do lado do fogo), as brasas desviam para o lado do dragão e o fogo não pega no corpo. A linha: "Fogo triplo em Gota: chegou perto sem provocar." ou "Tufo provocou e segurou o fogo do Dragão." |
| as fases (dois terços e um terço da vida, `petBossPhase`) | cada golpe racha a casca | furioso, as rachaduras abertas e acesas e o olho branco; ferido, a casca caindo, as asas furadas e o fogo escapando |
| volta a cada dez níveis | a brasa acende de novo do coração que fica | — |
| a relíquia: o golpe sangra e o efeito dura mais | um pedaço do coração, uma brasa que queima devagar | na queda, a brasa acesa que sobra no monte de cinza |

## De onde sai cada parte do desenho

| Da identidade | No desenho |
|---|---|
| a brasa: carvão por fora, fogo por dentro | a casca vermelho-escura, quase carvão, com a cinza clara por cima (a cinza assenta em cima, onde bate a luz), e as rachaduras acesas de laranja. O vermelho fica: na casca e no fogo |
| o fogo guardado | a barriga acesa por dentro, em placas, e o coração no peito, que brilha mais na puxada do sopro |
| velho, pesado e paciente | o corpo baixo e largo de quatro patas, o pescoço curvo e a cabeça alta, a pálpebra pesada sobre o olho de brasa |
| o chefão do Vulcão, de casca | as placas nas costas, como lava que esfriou, com a fumaça saindo entre elas |
| as asas que batem | as asas de couro queimado, escuras, com a borda em brasa, como papel queimando |
| os vizinhos de obsidiana e de basalto | os chifres de obsidiana, pretos e brilhantes, para trás |
| bravo: abre a casca | as rachaduras se espalham e acendem, o peito brilha, o olho fica branco e as brasas sobem |
| ferido: a casca cai, o fogo escapa | os pedaços de casca que faltam (o fogo à vista), os furos acesos nas asas, a cabeça mais baixa e as chamas saindo das costas |
| a queda: o fogo apaga e sobra o coração | o clarão, o corpo que esfria até a cinza e desmorona, e a brasa acesa no monte de cinza |

## As âncoras (o que não pode mudar sem o dono)

- Ele é o dragão do Vulcão: quatro patas, asas que batem, chifres e rabo, e cospe fogo pela boca.
- Ele é de brasa: o fogo mora dentro, e o vermelho é a cor dele (na casca escura e no fogo).
- É pesado e de casca (a armadura), e não um bicho leve.
- Original: nada de chama na ponta do rabo nem de barriga creme (a marca de um lagarto de fogo famoso), e nada que
  lembre os dragões de outros jogos ou filmes.

## O que mudou

- **19/11/2026:** o redesenho, a partir desta lore. O nome, o vermelho, os chifres, as asas que batem, o fogo pela boca
  e o sopro ficaram. Saíram a chama na ponta do rabo, a barriga creme, o corpo laranja de bolas e o jato em triângulo.
  Entraram a casca de brasa com as rachaduras acesas, as fases no corpo, o sopro com a puxada, a bola de fogo do evento
  saindo da boca dele (no evento ele olha para a esquerda, porque a tocha do Vulcão ficava na frente da cabeça), o
  bichinho chamuscado e a queda em cinza, com a brasa do coração. As regras do desenho estão na bíblia (seção 2, "O
  Dragão de Brasa").
- **11/12/2026:** o fogo triplo na luta solta. A regra (`petreunion`, o sopro no mais perto, triplo em quem não provoca)
  ganhou o desenho e a linha: o fogo triplo maior e mais quente, e o tanque que segura com o escudo. A reprise traz
  `breaths` (bíblia, seção 8, "O fogo triplo do Dragão na luta solta").
