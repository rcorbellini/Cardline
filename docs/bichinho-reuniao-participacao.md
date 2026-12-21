# O prêmio dos chefões pela participação (21/12/2026)

> O dono: "podemos fazer por participação, precisa colocar em algo pro suporte também".

## O resumo

A parte de cada conta no prêmio de um chefão em grupo (a Reunião dos Filhos, a Rainha, o chefão de evento e o chamado do
covil) deixa de ser só o dano. Ela passa a ter três fatias: **50% pelo dano**, **30% pelo que segurou** (o golpe do chefão
que veio no bichinho enquanto ele era o alvo do chefão, do tamanho que veio, até a vida inteira dele) e **20% pelo que
ajudou** (o crédito do suporte: a cura, a bolha, o ombro, a abertura). Cada fatia se divide pela parte de cada um nela. A
fatia em que ninguém entrou volta para o dano, e o que cada conta leva por segurar e ajudar vale no máximo a parte média da
sala (1 ÷ o número de contas).

A luta não muda: o mesmo sorteio, os mesmos golpes, a mesma vida dos chefões. A soma das partes é a mesma, então o total pago
também é (só a divisão muda).

## O que existia (antes)

- **A parte do dano.** O fechamento da Reunião (`petlive._close_reunion`) e o do chefão solto (`petlive.free_points`) gravam os
  pontos de cada conta em `pet_boss_hits.dmg`; o baú paga por `dmg ÷ soma` (`petreunion._pay`: 1.000 + 2.000 × a parte de
  moedas, o pó, 3 + 12 × a parte de fragmentos).
- **O crédito do suporte** (13/12/2026, a árvore de Suporte): `petlive._share_support` tirava até 20% dos pontos e os
  repartia pela ajuda (`petsupport.Support.credit`), com o tamanho do bolo pela ajuda contra o dano
  (`min(0,2; ajuda ÷ (ajuda + dano))`). No evento, a ajuda (em vida) e o dano (na conta côncava) ficavam em escalas
  diferentes, e o bolo do suporte saía pequeno (o suporte do 400 com 5% no evento de seis).
- **O tanque não contava.** O que ele segura não entrava em lugar nenhum. Na medida da v2 dos talentos, ele atrai 50% dos
  golpes dos chefões (eram 41%), mas o prêmio só vê o dano: a sala sem tanque parecia a melhor.
- **A luta já sabia quanto cada um levou** (`taken`, a vida perdida depois da defesa), mas não de quem nem por quê.

## O que os jogos do gênero ensinam

- **FINAL FANTASY XIV, os FATEs de chefão:** a medalha sobe com o dano no chefão, os golpes dele que o jogador leva (o
  tanque) e a cura nos outros; o tanque é contado pelos golpes que recebe, não pelo quanto os segurou
  ([o wiki dos FATEs](https://ffxiv.consolegameswiki.com/wiki/FATE)). É o que justifica contar o golpe **do tamanho que veio**:
  o tanque bem armado não pode perder parte por segurar bem.
- **Guild Wars 2:** o suporte do esquadrão recebe a participação compartilhada, para não precisar bater só para ser contado
  ([a participação no WvW](https://wiki.guildwars2.com/wiki/Participation_(WvW))); a contagem por crédito de apoio (a cura, a
  limpeza, o reviver) subiu 50% na atualização de 13/11/2018
  ([as notas](https://wiki.guildwars2.com/wiki/Game_updates/2018-11-13)). A lição: o apoio vira crédito com peso próprio, e a
  regra precisa de um teto para o apoio não virar o melhor jeito de pegar o prêmio.
- O que não copiamos: a medalha por patamar (ouro, prata, bronze). Aqui a parte já é contínua e paga pela fração; a escada
  manda estender o que existe.

## A escada

1. **Ajustar um número:** subir o bolo do suporte (os 20%) não traz o tanque. Não serve sozinho.
2. **Ligar o que existe:** o `taken` da luta já existe, mas é a vida perdida depois da defesa: o tanque bem armado perde pouca
   vida (5% a 13% do que a sala levou nas medidas), e o que se arrisca e cai levaria mais. Não mede o que ele segurou.
3. **Recontextualizar:** o `target` de cada chefão (quem ele está perseguindo: a Provocação, o mais perto, a ameaça) é o
   "segurar" do jogo; o golpe que vai no alvo é o que o tanque levou no lugar de um amigo.
4. **Estender (onde parou):** o crédito do suporte de 13/12 (`_share_support`) vira uma regra de três fatias
   (`petlive.participation`), com a fatia nova do que segurou (`held`, a conta na luta, sem mudar o sorteio). A mesma função
   serve a Reunião e o chefão solto (o evento, o covil, a Rainha): sai uma regra (a do suporte), entra uma.
5. **Criar:** nada. Nenhum recurso, nenhuma tela nova: a Contribuição do grupo que já existe mostra a parte e o porquê.

## A regra

- **O que segurou** (`petreunion.fight`, `held` e `took` por irmão): cada golpe de um irmão (o golpe de sempre, a onda, o golpe
  da lore, a arrancada) num bichinho soma, em `took`, o tamanho que veio (antes da defesa e da guarda dele, até a vida
  inteira); se o bichinho era o alvo daquele irmão, soma também em `held`. O combo do par e as crias não contam (não miram
  ninguém).
- **A parte** (`petlive.participation(points, held, aid)`): `PART_HELD` = 0,3 repartido por `held`, `PART_AID` = 0,2 por
  `aid` (o crédito do suporte), e o resto pelos pontos do dano. Sem ninguém numa fatia, ela volta para o dano. O que cada conta
  leva pelas duas fatias de fora vale no máximo `1 ÷ contas` (a parte média); o que passa volta para o dano.
- **Onde vale:** na Reunião, irmão a irmão (o que segurou de cada um); no chefão solto, o dele. A soma de cada irmão é a mesma
  de antes: a vida cai o mesmo e o total pago é o mesmo.
- **O que guarda:** `pet_reunion.combat` ganha `held` e `parts` (o dano, o que segurou e o que ajudou, em pontos, somados das
  rodadas), sem mudar o esquema; o resultado de cada rodada (`pet_live.result`) ganha o `held` de cada bichinho.
- **O que mostra:** a Contribuição do grupo (o baú e o Diário) mostra a parte de cada um no prêmio (`share`) e o porquê
  (`parts`), em texto e numa barra de três cores (a mesma barra da origem das forças); a nota explica as três fatias. O relato
  diz "quem mais participou", e o diário de cada chefão diz "X% da participação". A API traz `share`, `parts` e `held` em
  `ReunionContribution` (`damage_share` fica, com o mesmo valor de `share`).

## Os números

A régua: `scripts/bichinho_reuniao_parte.py` (a luta solta do jogo com bichinhos de mentira do `arena_balance`, o kit pela
árvore v1 ou v2, na escala da Arena e com a conta côncava, contra três trios de um papel cada, 4 sementes por trio; e a terça de
08/12/2026 refeita com o motor de hoje). O modelo: todos no Automático, sem quem entra e sai, sem o Berrante.

### A parte de cada build na Reunião (a média dos três irmãos), antes → depois

| Sala | Nível | v2 | Golpe | Arcano | Tanque | Suporte | Tanque que não bate |
|---|---|---|---|---|---|---|---|
| quatro (um de cada) | 120 | desligada | 17,2 → 16,1% | 35,4 → 28,0% | 18,1 → 24,6% | 29,3 → 31,4% | |
| quatro | 400 | desligada | 23,5 → 22,3% | 43,9 → 35,6% | 7,8 → 16,8% | 24,8 → 25,3% | |
| quatro | 120 | ligada | 15,9 → 14,4% | 40,5 → 32,3% | 13,9 → 23,3% | 29,8 → 30,0% | |
| quatro | 400 | ligada | 25,5 → 23,2% | 41,5 → 32,2% | 10,8 → 22,1% | 22,3 → 22,5% | |
| seis (2 golpes, 2 arcanos, tanque, suporte) | 400 | desligada | 12,4 → 13,0% | 28,3 → 24,7% | 4,6 → 7,0% | 14,0 → 17,7% | |
| seis | 400 | ligada | 13,5 → 14,2% | 23,6 → 21,1% | 4,8 → 7,5% | 21,0 → 22,1% | |
| quatro, o tanque sem bater | 400 | ligada | 26,8 → 24,0% | 48,7 → 37,0% | | 24,5 → 24,9% | 0 → 14,2% |
| seis, o tanque sem bater | 400 | ligada | 14,1 → 14,7% | 25,1 → 22,2% | | 21,6 → 22,3% | 0 → 3,9% |
| dez (3, 3, 2, 2) | 400 | ligada | 8,8 → 9,2% | 14,2 → 11,5% | 5,8 → 9,2% | 9,6 → 9,7% | |

O que o tanque segura (a parte do que veio nos bichinhos enquanto eram o alvo): 43% a 57% na sala de quatro, 16% a 22% na de
seis, 22% a 32% na de dez. Na sala de seis os irmãos espalham os golpes (o arcano segura tanto quanto o tanque), e o prêmio só
mostra isso: a parte do tanque ali sobe pouco (de 5% para 7,5%). Puxar mais na sala grande é da luta (a Provocação), não do
prêmio.

### O chefão de evento (a mesma regra), antes → depois

| Sala | Nível | v2 | Golpe | Arcano | Tanque | Suporte | Tanque que não bate |
|---|---|---|---|---|---|---|---|
| quatro | 400 | ligada | 47,6 → 32,2% | 28,5 → 24,9% | 13,1 → 16,0% | 10,8 → 26,8% | |
| seis | 400 | ligada | 26,2 → 22,6% | 17,8 → 13,7% | 6,7 → 7,9% | 5,3 → 19,6% | |
| seis | 120 | desligada | 19,7 → 18,1% | 19,5 → 17,0% | 9,0 → 7,8% | 12,7 → 22,1% | |
| seis, o tanque sem bater | 400 | ligada | 28,1 → 23,9% | 19,1 → 14,5% | | 5,6 → 19,8% | 0 → 3,4% |

No evento, o tanque não puxa o chefão sozinho (ele vai em todos), e a mudança grande é a do suporte: o bolo de antes dele
saía pequeno porque a ajuda e o dano estavam em escalas diferentes (veja "O que existia").

### A terça de 08/12/2026 refeita (a Praça, sete bichinhos, 88 rodadas)

| Bichinho | Antes | Depois | Pelo dano | Pelo que segurou |
|---|---|---|---|---|
| #163 | 31,6% | 26,9% | 24,4% | 2,5% |
| #72 | 29,1% | 24,0% | 22,5% | 1,5% |
| #105 | 28,6% | 24,5% | 22,1% | 2,4% |
| #114 | 3,9% | 3,1% | 3,0% | 0,1% |
| #112 | 2,9% | 13,3% | 2,3% | 11,0% |
| #178 | 2,0% | 6,7% | 1,5% | 5,1% |
| #179 | 1,8% | 1,6% | 1,4% | 0,1% |

Ninguém tinha a árvore de Suporte nessa terça (a fatia de ajudar voltou para o dano).

### O total pago (a terça refeita, os três irmãos caídos)

| | Moedas | Pó (no grau X) | Fragmentos |
|---|---|---|---|
| Antes | 26.990 | 1.430 | 96 |
| Depois | 26.991 | 1.428 | 99 |

A soma das partes é a mesma (150,61 pontos nos dois). A diferença é o arredondamento por conta (`int` nas moedas e no pó,
`round` nos fragmentos): os fragmentos ganham 3 porque três contas pequenas passam da metade de um fragmento. A base de cada irmão
(1.000 moedas, a experiência, o bolo, o item) só muda para a conta que segurou ou ajudou sem bater nada naquele irmão (antes,
sem linha em `pet_boss_hits`, ela não levava a base); na produção, nas quatro Reuniões guardadas, toda conta que lutou bateu nos
três.

## O que muda para quem joga

- O tanque e o suporte levam uma parte do prêmio pelo que fazem: na sala de quatro do 400 com a v2, o tanque passa de 11% para
  22% (o golpe 23%, o arcano 32%, o suporte 22%).
- Quem mais bate cede um pouco: o arcano, o que mais bate, perde de 3 a 12 pontos.
- Quem só aguenta, sem bater, leva no máximo a parte média da sala, e nas salas medidas sempre menos que o golpe e o arcano
  (de 3% a 15%). Bater nunca tira parte.
- A Contribuição do grupo diz a parte de cada um e o porquê, e o relato diz quem mais participou.

## Os riscos

- **O teto é a parte média, não a de cada um que bate.** Numa sala pequena em que um tanque que não bate segura quase tudo e os
  outros não seguram nada, ele chega à média e pode passar do mais fraco que bate (o caso de três contas: 25% contra 20%). Nas
  lutas medidas isso não acontece (quem bate também vira alvo), mas o teto mais duro existe (abaixo, o que o dono decide).
- **A sala grande quase não muda para o tanque**, porque a luta espalha os golpes. É honesto (o prêmio mostra a luta), mas o
  pedido do dono ("a sala sem tanque parece a melhor") só se resolve de vez na Provocação da sala grande, que é da luta.
- **O evento muda mais que a Reunião** para o suporte (de 5% para 20% no 400). É a correção da escala, mas é a maior mudança de
  moedas por conta.

## O que o dono decidiu (21/12/2026)

O dono: "O prêmio entendo que ok assim a regra pra todos." Ficam as três recomendações: o teto na parte média da sala,
as fatias 50/30/20 e a mesma regra na Reunião, no chefão de evento (e na Hora dos Chefes, que soma os pontos dele), no covil
e na Rainha. As opções que estavam na mesa:

1. **O teto** (recomendado: a parte média, o de agora). A outra opção é o teto da fatia do dano média (`(1 − 0,3 − 0,2) ÷
   contas`): o tanque que não bate nunca passa de quem bate, mas o suporte perde de 6 a 7 pontos do que tem hoje (de 22% para
   15% na sala de quatro do 400 com a v2, de 20% para 14% na de seis).
2. **As fatias** (recomendado: 50/30/20). Medido com o teto da média (a v2, o 400, a sala de quatro): com 55/25/20, 50/30/20 e
   40/35/25, o tanque fica em 23% nas três (o teto e o que ele segura decidem, não o peso), e o suporte vai de 23% a 26%; o
   arcano, de 31% a 27%. Subir as fatias de fora tira do arcano e dá ao suporte, sem ajudar o tanque.
3. **O evento, o covil e a Rainha seguem a mesma regra** (recomendado: sim, é a mesma função de antes; a outra opção é só a
   Reunião, com o crédito do suporte de antes no resto).

## As etapas

1. A conta do que cada um segurou na luta (`held`, `took`), a regra de três fatias no fechamento da Reunião e do chefão solto, o
   relato e os textos do diário, a Contribuição do grupo com a parte e o porquê, o manual e o contrato, os testes e esta régua
   (um commit).
