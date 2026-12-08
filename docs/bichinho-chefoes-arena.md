# Os chefões de todos na escala da Arena (a opção A)

**Feito em 08/12/2026** (o dono: "1 em ambos"; e do golpe da Rainha: "precisa doer até mesmo no tank lvl alto e quem
não for tank ou não for lvl alto vai cair, cair não é um problema eles voltam"): a Reunião e a Rainha na escala da Arena.
O golpe dela ficou em 5 vezes a vida do meio das três contas mais fortes (`petlair.QUEEN_MID`, 2,8 milhões): o tanque nível
alto perde 1,3 vida por rodada e cai uma vez; a vida, `QUEEN_POINTS` 1.070. Na Reunião, a conta côncava entra dentro da luta,
pelo dano por segundo de cada bichinho (`petreunion.tame`, `TAME_REF` 500), e o `HP_UNIT` foi para 7.820.000 (a sala de
todos leva as mesmas 4,1 h; sem a conta mais forte, 5,5 h; com ela em dobro, 3,4 h).

O dono (08/12/2026), diante da Rainha que caía na hora para dois bichinhos e não perdia nada para os outros oito: "essa
escala de grandeza quebra o jogo, mas acho que opção A pode resolver, mede pra nós". E da Rainha: "ela deve bater do jeito
que ela é [...] precisa ser difícil a ponto dos times atuais precisarem batalhar até o fim pra ficar no limiar entre passar
ou não, mas não posso ficar recalibrando ela toda hora porque alguém pegou um item a mais". A régua é
`scripts/bichinho_chefoes_arena.py`.

## O problema, medido

A força de verdade na régua da defesa (`petreunion.force`) cresce 1,088 vezes por nível de item. Com os itens no nível 1,
os 9 bichinhos ativos ficam a menos de duas ordens de grandeza um do outro; com os itens de verdade, de 10⁵ a 10¹²⁵. A
distância é toda do nível dos itens. Na defesa e no covil, cada um sobe a própria escada, e isso está certo. No chefão de
força fixa para todos, ela quebra: a Rainha (na régua da defesa) cai na hora para dois e não sente os outros.

Baixar o teto dos itens não fecha a distância: o teto é linear e a força é exponencial (com o teto em 3 × o nível, o #163
ainda ficaria 10²⁹ acima de um nível 99).

**A escala da Arena** (`petarena.fighter`, a regra de 30/11/2026: o Poder dos itens em logaritmo) põe os mesmos 9 entre 0,12
e 3.000 vezes o dano por segundo do bichinho do meio (as forças treinadas e os talentos pesam; o item ajuda sem decidir).
Com a conta côncava do evento (`petdefense.free_points`, o dano elevado a 0,33), 3.000 vezes viram 14.

## A medida (os 9 bichinhos ativos de 08/12/2026, a sala de todos)

**O chefão de evento: não precisa.** Ele já tem a conta côncava, e o nivelado não é tão nivelado (os talentos e a build
fazem o #72 dar 40 vezes o dano do bichinho do meio):

| | hoje | A |
|---|---|---|
| a parte do #72 na sala de todos | 33% | 39% |
| o #72 sozinho | 34 min | 31 min |
| o nível 31 sozinho | 3,3 h | 12 h |
| as quedas do nível 31 por rodada | 0,8 | 5,8 |
| sem o #72 / com ele em dobro | 55 / 30 min | 60 / 29 min |

**A Reunião: precisa, e com a conta côncava.** Hoje ela depende de uma conta só:

| | a parte do #72 | do #163 | do #105 | de um nível 99 | todos | sem o #72 | com ele em dobro |
|---|---|---|---|---|---|---|---|
| hoje (nivelada, a vida cai o dano) | 59% | 31% | 2% | 0–1% | 4,1 h | **não cai** | 2 h |
| nivelada com a côncava | 28% | 21% | 8% | 4–7% | 4,1 h | 7,4 h | 3,1 h |
| A (a vida cai o dano) | 58% | 39% | 2% | 0% | 4,1 h | 6,9 h | 4,0 h |
| **A com a côncava** | **34%** | **32%** | **11%** | **2–4%** | **4,1 h** | **5,5 h** | **3,6 h** |

A A com a côncava é a única em que quem investiu leva a maior parte, os de baixo ainda contam e a falta ou o dobro de uma
conta muda o tempo em menos de 35%. A vida fica no mesmo tempo de hoje (a referência da côncava 4,34 × 10⁶).

**A Rainha: a A, a côncava sem a regra da multidão (o time soma) e o golpe de tamanho fixo.** O golpe dela é uma vida fixa
(o `mid` da luta), dez vezes a do meio dos três mais fortes de hoje (562 mil): não depende de quem está na sala. As três
formas, com a imunidade dos primeiros 20 minutos de cada fase:

| o golpe dela | a vida (pontos) | a mais forte | as duas | as três | todas | as quedas por rodada das três |
|---|---|---|---|---|---|---|
| 1× a vida | 2.869 | 6,5 h | 3,6 h | 3,0 h | 2,4 h | 0,1 / 0 / 0 |
| 3× | 2.678 | 7,2 h | 3,7 h | 3,0 h | 2,4 h | 2,7 / 0,2 / 0,3 |
| **10×** | **2.151** | **6,8 h** | **3,6 h** | **3,0 h** | **2,5 h** | **5,3 / 2,6 / 2,3** |
| 30× | 1.657 | 5,6 h | 3,1 h | 3,0 h | nunca | 6,3 / 5,1 / 4,5 |

Com 10×, o time das três contas mais fortes fica no limiar das três horas e cai de 2 a 5 vezes por rodada; uma conta ou
duas não passam; todas passam com folga. A 30×, a sala cheia não passa (os fracos caem perto dela, e a Sombra come quem
cai). A estabilidade: um item a mais (10% de dano) é 3% de pontos na côncava, uns 6 minutos em três horas.

**O covil: não precisa.** É a escada de cada um, na régua da defesa, já com o degrau de 10 níveis. A ajuda no covil vale
entre bichinhos parecidos (entre os 9 de hoje, nenhum par está a menos de 160 vezes um do outro).

## O que muda (a proposta)

- **A Reunião e a Rainha** lutam com os bichinhos de verdade na escala da Arena (`petreunion.brawler(level=False)`), e a
  vida cai pela conta côncava do evento, cada conta em cada irmão (a Reunião) ou no chefão (a Rainha). A Reunião com a
  regra da multidão de hoje; a Rainha sem ela (o time soma).
- **A Rainha bate do jeito que ela é:** o golpe é uma vida fixa (`mid`), e não a do bichinho do meio da sala. A vida e o
  golpe dela ficam em duas constantes, medidas uma vez com os times de hoje.
- **O chefão de evento e o covil ficam como estão.**

## O que o dono decide

1. A Reunião e a Rainha na escala da Arena, como acima (recomendado), ou só a Rainha.
2. O golpe da Rainha: 10 vezes a vida do meio dos três mais fortes (recomendado: o time cai e volta, e a sala cheia ainda
   passa) ou 3 vezes (o time quase não cai).
