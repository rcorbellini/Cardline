# O degrau do covil

**Feito em 08/12/2026** (o dono: "vamos ajustar o covil"): a opção A, com o grau novo pagando um quinto e as
repetidas da semana coladas no melhor. Os saltos da defesa no 2.000, no 4.000 e no 6.000 ficam: "é pra ser algo a ser
sentido".

O pedido do dono (07/12/2026): "uma hora você tá dizimando tudo e no outro lvl não tá tirando nada"; "de um lvl pra
outro você passa de derrotar o chefe rapidamente para não tirar nada de dano"; "ou os bichinhos tomam hitkill ou não
sentem os ataques". O resto da progressão está bom: o muro, o farm de equipamento, as defesas para o ouro, o covil para
o pó, ir junto com alguém e a velocidade de subir. O problema é o tamanho do degrau. A régua é
`scripts/bichinho_covil_degrau.py`.

## O resumo

- **A causa é um número:** `petlair.STEP` = 50. Um grau do covil vale 50 níveis de defesa, e a vida dos monstrinhos cresce
  7,5% por nível (`petdefense.GROWTH`). Então o grau seguinte tem **37 vezes** a vida e o golpe do anterior.
- **A faixa em que a luta é de verdade é menor que o degrau.** O chefão cai entre 3 e 60 minutos numa faixa de 45 níveis,
  e o bichinho sente o golpe sem cair sem parar numa faixa de 30. Cada bichinho tem, em média, **0,9 grau** de luta de
  verdade na escada. O resto cai num instante ou não sai do lugar.
- **A recomendação é o degrau de 10 níveis** (2,1 vezes a vida por grau, como os jogos do gênero): 4,5 graus de luta de
  verdade, e o arcano começa a cair dois graus antes da beira. É o primeiro degrau da escada (um número), com a conversão uma
  vez: ninguém perde nem ganha lugar. O prêmio passa a seguir o nível, para o pó e os fragmentos renderem o mesmo por
  nível subido.

## O que existe hoje, com números

**Os chamados de verdade** (`--chamados`, de 23/11 a 07/12/2026, 410 fechados):

| | até 5 min | 5 a 15 | 15 a 30 | 30 a 60 | não caiu |
|---|---|---|---|---|---|
| todos | 93% | 3% | 1% | 0% | 2% |
| o grau novo (346) | 94% | 3% | 1% | 1% | 2% |

Quase todo chamado cai num instante. As contas mais ativas fizeram ~130 chamados numa semana subindo de grau em grau, e
a escada para no primeiro grau em que o bichinho não faz nada.

**A escada que um bichinho vê** (o #163, arcano, nível 362, no Pântano; o motor do jogo, sozinho, em 08/12/2026):

| grau | hoje | |
|---|---|---|
| 69 | cai em 0 min | |
| 70 | cai em 0,8 min | nenhuma queda |
| 71 | cai em 28 min | nenhuma queda |
| 72 | não cai, tira 4% | 6,1 quedas por rodada |
| 73 | não cai, tira 0% | 8 quedas por rodada |

**A largura das faixas** (9 bichinhos ativos do nível 30 para cima × 4 chefões: o frágil, o anti-golpe, o equilibrado e o
tanque; a luta solta do jogo, `petreunion.fight` com a régua do grau, num nível qualquer de 5 em 5):

| faixa | o que é | largura (níveis) | graus hoje (a cada 50) |
|---|---|---|---|
| a luta | o chefão cai entre 3 e 60 min | 45 | 0,9 |
| o arranhão | não cai, mas tira de 25% a 99% | 15 | 0,3 |
| as quedas | de 0,3 a 5 quedas por rodada | 30 | 0,6 |

O tempo e a queda andam juntos: perto da beira, 2 vezes a força deixa a luta 2 vezes mais curta, e 2 vezes a vida
deixa ele cair metade das vezes. Isso é a regra certa ("sem liga nivelada"). O erro é a escada pular 37 vezes de uma vez.
A faixa inteira cabe dentro de um degrau.

**Na defesa** a vida cresce 7,5% por nível exibido: o degrau é fino. Os saltos dela são os graus do 2.000, do 4.000 e do
6.000 (`petdefense.GRADES`), de propósito (a ideia e os valores do dono, 30/11/2026, `docs/bichinho-graus.md`). O chefão
de evento e a Reunião são nivelados e não têm escada.

## O que os jogos do gênero ensinam

- **No Diablo III**, o nível da fenda maior soma uns 17% de vida aos monstros; a vida dobra a cada 4,5 níveis e
  multiplica por 10 a cada 15 ([Maxroll](https://maxroll.gg/d3/resources/greater-rift-explained),
  [o fórum da Blizzard](https://us.forums.blizzard.com/en/d3/t/ceiling-on-gr-levels/3441?page=2)). Uma melhoria
  pequena de item já empurra um nível. A escada foi pensada para ter sempre um degrau à vista.
- **No Diablo IV**, cada andar do Poço é um nível de monstro a mais ([Maxroll](https://maxroll.gg/d4/resources/pit-guide)).
  O degrau é do tamanho de uma sessão de farm.
- **A lição:** o degrau tem de ser menor que a faixa em que a luta é interessante. Assim o "próximo objetivo à vista"
  (a escada do mapa, seção 5 de `docs/bichinho-mecanicas.md`) existe em toda escada. Aqui, o degrau de 10 níveis (2,1
  vezes) fica perto do da fenda (4,5 níveis de 17% ≈ 2 vezes).

## A escada

1. **Ajustar um número: aqui parou.** O `STEP` de 50 para 10. A luta, a régua do grau (`lair_ref`), a força de verdade
   (`force`) e a vida do grau (`tier_hp`) ficam como estão. Muda só onde ficam os degraus.
2. Ligar, recontextualizar, estender: não foi preciso. A recontextualização medida (a conta côncava do chefão de evento
   no covil, opção C) ficou pior que o número.

O número pede duas coisas, as duas já feitas antes:
- **A conversão uma vez** (como `_rescale`, `rarity_v`, `xp_v`): o grau guardado vira o do mesmo nível (5 × grau − 4).
  O XII vira o LVI, o L vira o CCXLVI, e a vida e o golpe são os mesmos de antes no mesmo grau convertido.
- **O prêmio pelo nível:** o prêmio e o custo leem o grau de hoje equivalente (1 + (nível − 600) ÷ 50) e não a conta
  dos graus. Isso vale para o pó, os fragmentos, as moedas, a experiência, a pedra, a relíquia, as três estrelas do VIII,
  o ovo, a comida rara e o X (o objetivo da vida passa a ser o nível 1.050, o grau XLVI).

## As opções

| | hoje | **A. de 10 em 10** (recomendada) | B. de 25 em 25 | C. o expoente 0,33 na força |
|---|---|---|---|---|
| o grau seguinte tem | 37× a vida | 2,1× | 6,1× | 37× (sente-se como 3,3×) |
| graus de luta de verdade (3 a 60 min) | 0,9 | **4,5** | 1,8 | 2,5 |
| graus que arranham (25% a 99%) | 0,3 | **1,5** | 0,6 | 1,1 |
| graus em que ele sente o golpe | 0,6 | **3,0** | 1,2 | 1,8 |
| a beira de cada um | — | igual | igual | **muda pela build**: o arcano sobe de 1 a 2 graus em 8 de 12 pares, o tanque desce de quase 1 a 1,5 em 8 de 16 |
| a força dentro da luta | 2× mais forte, 2× mais rápido | igual | igual | 2× mais forte, 21% mais rápido |
| a conversão | — | grau × 5 | grau × 2 | nenhuma |

**A escada perto da beira** (a mediana dos 9 × 4; as quedas por rodada de cada trilha):

| perto da beira (níveis) | −50 | −40 | −30 | −20 | −10 | a beira | +10 | +20 |
|---|---|---|---|---|---|---|---|---|
| o tempo para derrubar | 1,6 min | 3,3 | 6,7 | 13,9 | 29 | 60 | não cai | não cai |
| as quedas do arcano | 0 | 0 | 0 | 0,2 | 1,8 | 3,9 | 6,1 | 7,3 |
| as quedas do golpe | 0 | 0 | 0 | 0 | 0,2 | 0,8 | 2,7 | 4,9 |
| as quedas do tanque | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0,2 |

Hoje só existem a coluna −50 e a da beira. Com a A, cada coluna é um grau.

**O #163 no Pântano com a A:** 1,6 min → 3,2 → 6,6 → 14 → 28 → 58 min → tira 50% → tira 20% (1,7 queda) → 9% (3,9) → 4%
(6,1). Hoje ele tem um grau de luta. Com a A, tem seis graus para subir, mais três que ele arranha.

**Por que não a C:** o expoente (a conta côncava do evento, `petdefense.FREE_EXPONENT`, levada à força do covil) alarga as
faixas sem mexer na escada, mas aperta tudo em volta de uma âncora só. Cada par de bichinho e chefão chega à beira com
uma mistura diferente de dano e vida, e o expoente multiplica essa diferença por 1 ÷ 0,33 = 3 na escada: o arcano, que
hoje cai muito na beira, passa a aguentar e sobe; o tanque, que sobra de vida, perde. E dentro da luta a força conta
menos, o que é meio nivelar. Medido com `--expoentes 1,.33`.

**Por que não a B:** é a mesma conta da A pela metade (uma conversão do mesmo tamanho de trabalho) e deixa 1,8 grau de
luta: muitos bichinhos ainda ficam com um degrau só.

## O que muda para quem joga (com a A)

- O grau seguinte é o dobro do anterior. Perto da beira, cada grau é uma luta de 3, 7, 14, 29 e 60 minutos; o arcano
  começa a cair dois graus antes da beira, o golpe um, e o tanque segura como hoje. O grau acima da beira arranha (tira
  50%, 20%, 9%): dá para ver o farm chegando.
- O grau muda de número: o XII vira o LVI, no mesmo lugar da escada. Ninguém perde nem ganha prêmio.
- **Os quatro graus do prêmio grande da semana** (o melhor, o seguinte e os dois abaixo, `WINDOW`) ficam a 10 níveis um do
  outro, e não mais a 50. Repetir a semana deixa de ser um clique: são lutas de 7 a 30 minutos. É o "uma vez que consegue
  derrotar, farmar precisa ainda ser difícil" do dono (16/11/2026, no topo do `petlair.py`). O tempo do bichinho no covil
  por semana sobe (12 chefões × uns 50 min nas três repetidas).
- **Subir custa mais chamados:** subir 50 níveis passa a ser cinco graus, então cinco chamados, cada um com a comida dele.
  Quem hoje está muito abaixo da própria beira (os que subiram de uma vez em 07/12) leva mais chamados para chegar
  lá, mas os primeiros caem num instante.

## As etapas (cada uma num commit)

1. **A régua e esta proposta** (este commit): `scripts/bichinho_covil_degrau.py`, este documento e o mapa.
2. **Os graus de 10 em 10:** o `STEP`; o grau de hoje equivalente (`petlair`, uma função) em `prize`, `po`,
   `relic_chance`, `ANCESTRAL`, `egg_odds`, `rare_food`, `_relic` e o X; a conversão uma vez (o `SCHEMA_VERSION`, a
   migração de `pet_lairs.best`, `pet_lairs.won` e `pet_bosses.tier`, com o teste do banco antigo); os testes em
   `tests/test_pet.py` (o grau seguinte tem o dobro da vida, o grau convertido tem a vida de antes e o prêmio segue o
   nível); o manual (a comida rara no I, no XLVI e no CCXLVI), o contrato das automações (o `step` da vista do covil) e o
   changelog. O backup antes de publicar.
3. **Conferir uma semana depois:** `--chamados --desde` a data da publicação (a meta: a maior parte dos chamados do grau
   novo entre 3 e 60 minutos), `scripts/bichinho_fluxo.py --res po` e os fragmentos (o prêmio por nível não pode encher a
   conta), e os chamados que foram embora de pé.

## Os riscos

- **O pico depois da conversão:** quem está muitos graus abaixo da beira ganha um prêmio grande a cada grau novo. Com o
  prêmio inteiro, subir 50 níveis pagaria cinco vezes o de hoje. Por isso a recomendação é o grau novo pagar a parte
  dele (um quinto: o mesmo por nível subido de hoje). Depois, na semana, o grau paga inteiro como hoje.
- **O número do grau fica comprido** (CCXLVI). O desenho do número na página fica com o `bichinho-arte`, se o dono quiser
  algarismos a partir do C.
- **O covil prende mais tempo:** as repetidas da semana viram lutas. Se pesar, a alavanca é o `WINDOW` (mais fundo, as
  repetidas voltam a ser rápidas), não outro sistema.
- **O grupo segue a soma** (07/12/2026): com o degrau de 2,1 vezes, um amigo igual vale um grau a mais (hoje, um quinto
  de grau). Ir junto passa a contar na escada, como o dono descreveu o ciclo.

## O que o dono decide

1. **O degrau:** A (10 níveis, recomendada), B (25) ou deixar como está.
2. **O prêmio do grau novo:** a parte dele, um quinto (recomendada: o pó e os fragmentos por nível subido ficam os de
   hoje), ou inteiro (quem sobe ganha mais, com o pico na conversão).
3. **As repetidas da semana:** os quatro graus colados no melhor, lutas de 7 a 30 min (recomendada, o "farmar precisa
   ainda ser difícil"), ou mais fundo e rápidas como hoje (`WINDOW` 10).
