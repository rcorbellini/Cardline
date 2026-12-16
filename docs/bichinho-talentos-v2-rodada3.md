# Talentos v2: a rodada 3 (15/12/2026)

> A v2 medida de novo, já com o contrato da garra da rodada 1, nos itens do checklist (`docs/bichinho-talentos-v2-checklist.md`):
> A1 a A5, A8, D1 a D3, H1 a H10, G10, V1, V2 e V5. Tudo desligado no jogo (`petskills.ON = False`, `petpower.V2` vazio): a régua
> `scripts/bichinho_v2_igual.py` confere, antes de cada commit, que a chave desligada é a versão publicada.

(em construção: as seções se completam conforme as rodadas da régua terminam)

## Como medi

**A régua equilibrada, estendida** (`scripts/bichinho_equilibrio.py`): a célula é a build no elemento (os seis e o sem elemento), o
bichinho lendário, as forças treinadas iguais, a árvore v2 pela ordem da régua (`petskills.ORDER`) e as seis peças lendárias do
melhor conjunto do tipo (as Dunas do golpe, o Abismo do arcano, o Bosque do tanque). O que entrou nesta rodada:

- **todas as faixas em que os nós existem:** 1, 50, 100, 120, 200, 220, 310, 400 e 600. O item da faixa é 4,9 vezes o nível (a
  razão do 400 e do 600 da régua de sempre: 1.960 e 2.940);
- **a habilidade só onde ela destrava** (10 pontos no galho, a conta do G7): no nível 1 as builds não têm habilidade e a régua não
  compara as nove;
- **as sementes** (`--semente N`): cada semente troca os bichinhos (a rede de cada um) e o sorteio das lutas; o resultado de uma
  semente se confere com outra (o D2);
- **o intervalo de 95%:** na arena, por reamostragem das rodadas; no triângulo, pelo erro da média dos pares;
- **o ciclo de verdade** (a parte `ciclo`): a arena de seis do jogo não é "até sobrar um". A Arena de todo dia e a Noite são o
  ciclo contínuo (`pet._round`): 160 s com volta em 10 s, depois a areia fecha por 20 s sem volta, e o placar de
  `petarena.score` (o abate vale 3, a ajuda 2, o time 1, o último em pé 3). A liga paga pelo placar, a Noite pela parte do placar e
  o campeão do dia é o 1º do placar. A régua de 15/12 (a parte `seis`) mede só o último em pé, sem volta: é uma parte do ciclo
  (os 20 s finais e os 3 pontos do último), não a arena inteira;
- **as variantes** (a parte `variantes`): a ordem do galho trocada, medida contra a gêmea padrão (a mesma build, o mesmo elemento e
  a mesma habilidade), no duelo direto, no triângulo e no ciclo, sempre pareada. A ablação (o D3) é a variante sem cada nó, com os
  pontos dele em talentos de fora (o orçamento mantido);
- **o item herdado** (`--item-de BUILD=NÍVEL`): o sucessor com as peças do antecessor, muito acima da faixa.

**As habilidades de perto** (`scripts/bichinho_habilidades.py`, novo): a mesma luta três vezes, com as mesmas sementes, só trocando
o jeito de decidir de quem leva a habilidade (a rede, nunca, sempre). O impacto líquido é a rede menos o nunca; o que a rede deixa na
mesa é o sempre menos a rede. Mede também o que cada uma faz de verdade (o H1 a H9), tirado da reprise.

**As variantes de teste no código** (todas atrás da chave, nenhuma no jogo): os três efeitos do Atirador separados
(`V2["atirador_pos"]`, `["atirador_recuo"]`, `["atirador_alvo"]`, o A4); o quanto a Carapaça segurou, na reprise (o H9); o Ferrão
como candidata (`petskills.CANDIDATES`, a régua põe no cardápio com `--candidata ferrao`); a recompensa por abate na pedra Execução
(`V2["execucao_abate"]`); o estouro da Carapaça que volta em quem bateu nela (`V2["casca_volta"]`); e o jeito de decidir por
lutador, só na régua (`fighter["decide"]`).

**A amostra de cada medida** fica escrita ao lado dela: as lutas por par no um contra um (16, metade com os papéis trocados), as
rodadas da arena (1.500 no 400) e as sementes. A régua de 14/12 usava 240 lutas por par com os itens da régua de sempre; esta
usa a régua equilibrada (o lendário e o conjunto do tipo), então os números de antes e de agora não se comparam um a um.

## A2 · O tanque contra o golpe no meio (bloqueador)

**Medido de novo** (a matriz só do triângulo, 63 células, 1.323 pares, 16 lutas cada, semente 0):

| Nível | tanque > golpe | golpe > arcano | arcano > tanque | Pares acima de 90% (de 441 em cada lado) |
|---|---|---|---|---|
| 120 | 67% (±1,6) | 59% (±1,8) | 65% (±1,8) | 27 · 19 · 31 |
| 200 | **97% (±0,4)** | 60% (±1,7) | 68% (±1,9) | **401** · 16 · 41 |

No 120 o triângulo está na meta da faixa (55–85). **No 200 o bloqueador segue:** o tanque vence o golpe em 97%, com qualquer
habilidade dos dois lados (de 95% a 99%) e com qualquer relação de elemento (de 96% a 98%). Não é a habilidade, é a árvore.

**A causa, na ficha** (o 200, a maré, a ordem da régua):

| | 120 | 200 |
|---|---|---|
| Golpe | Firme V, Letal V, Ímpeto II, Atirador | + Ímpeto V, Certeiro V. **Sem a Ponta da Lança** (fresta 0) |
| Tanque | Casca V, Vigor V, Espinhos II, Bastião | + Espinhos V, Provocar V: **guarda 0,57, espinhos 0,62** |

Entre o 120 e o 200 o tanque completa os Espinhos (0,41 → 0,62) e a Casca já está cheia (guarda 0,57), e o golpe ainda não
tem o contra dele, a Ponta da Lança (o crítico que atravessa a guarda), que na ordem da régua é o quinto talento e só chega
depois do 200. O golpe bate na guarda inteira e leva os espinhos de volta em cada golpe.

**As saídas medidas** (o 200; a variante contra a gêmea padrão, 12 lutas por par no duelo, 3 tanques e 3 arcanos sorteados por
célula, 120 rodadas pareadas do ciclo):

| O golpe do 200 | Contra a gêmea | Contra o arcano | Contra o tanque | O ciclo (Δ da gêmea) |
|---|---|---|---|---|
| A ordem de antes (Certeiro antes da Ponta) | — | 63% | **1%** | — |
| A Ponta em 1º | 52% | 61% | 21% | +0,04 (±0,02) |
| A Ponta em 3º (depois do Firme e do Letal) | 52% | 62% | **21%** | +0,04 (±0,03) |
| A Ponta em 4º (depois do Ímpeto) | 52% | 61% | 22% | 0,00 (±0,02) |
| A ordem de antes, sem os 30% a menos do Atirador colado (`atirador_close=0`, a matriz, 8 lutas) | — | 61% | 2% | — |

- **O ajuste não é de número, é a ordem do galho.** A Ponta antes do Certeiro leva o tanque de 99% para 78–79% contra o golpe
  (dentro da meta do 200, 60–85), e o golpe não perde nada contra o arcano (61–62% contra 63%) nem no ciclo (empata ou ganha). A
  ordem de antes é uma armadilha: o Certeiro primeiro não compra nada que a Ponta primeiro não compre, e perde o tanque inteiro.
- **O Atirador colado não é a causa** (sem os 30% a menos, o tanque segue com 98%).
- **O que mudou:** a ordem da régua (`petskills.ORDER["golpe"]`) põe a Ponta da Lança em 3º. A ordem só existe na régua (o jogo não
  tem ordem: quem joga escolhe), e no 400 e no 600 o galho está completo, então nada muda lá. É o degrau 1 da escada (nenhum
  número do jogo mexe).
- **O que fica para quem joga:** o golpe que pega o crítico antes do contra da guarda chega ao 200 sem resposta ao tanque. Isso
  é a escolha obrigatória do D1 (a Ponta antes do 200, para quem enfrenta tanque) e é a legibilidade do L1/L2: a ficha precisa
  dizer que a Ponta é o contra da guarda. Se o dono preferir que a armadilha não exista, a saída do jeito dele é ajustar um
  talento que já existe (o grau I da Ponta mais forte, ou um pouco da fresta no Letal), medido antes; não recomendo agora,
  porque a ordem certa já fecha o par e o golpe "crítico primeiro" tem razão de existir contra o arcano.

O triângulo de todas as faixas com a ordem nova está no A1.

## A3 · O golpe na arena de seis (bloqueador)

**Primeiro, o que a arena de verdade mede.** A arena de seis do jogo não é "até sobrar um": é o ciclo (`pet._round`), 160 s com
volta em 10 s, a areia que fecha por 20 s, e o placar de `petarena.score` (o abate 3, a ajuda 2, o time 1, o último em pé 3). O
que cada coisa paga, no código (`pet._close_cycle`, `pet.arena_champions`):

| O que | Vem de |
|---|---|
| A liga e o campeão do dia | **o placar** (o 1º do placar entre as contas que lutaram juntas) |
| A Noite da Arena | a parte do placar |
| O objetivo "vitória", a alegria, a linha do diário | **o último em pé** do ciclo |
| O aprendizado da rede (`ROUND_LEARN`) | **o último em pé**: ele +, os outros cinco − |

O 0,33 da revisão é o último em pé numa arena sem volta, que o jogo não tem mais. As três medidas, lado a lado (o 400, a árvore v2
com as habilidades e as correções de 15/12, 1.500 rodadas, semente 0, o intervalo de 95% por reamostragem das rodadas):

| Build | O placar do ciclo (o que paga) | O último em pé do ciclo | O último em pé sem volta (a régua de 15/12) |
|---|---|---|---|
| Golpe | **1,00** [0,99–1,01] | 0,59 [0,54–0,66] | 0,31 [0,28–0,36] |
| Arcano | 1,02 [1,01–1,02] | 1,12 [1,05–1,18] | 1,18 [1,12–1,25] |
| Tanque | 0,98 [0,98–0,99] | 1,30 [1,23–1,38] | 1,52 [1,43–1,59] |

Por rodada do ciclo (abate · ajuda · time · último em pé): **o golpe 9,54** · 12,17 · 2,95 · 0,10; o arcano 6,95 · 15,74 · 3,33 ·
0,19; o tanque 1,67 · 17,63 · 4,19 · 0,22. **O golpe é quem mais derruba** (53% dos abates são dele: 23% em golpes, 23% em
arcanos, 7% em tanques), e o tanque é quem mais fica em pé e mais ajuda.

**Leitura:** no que paga (o placar) o golpe está na média, e cada habilidade dele também (a Fúria 1,00, o Tiro 1,02, a
Cambalhota 0,98). Ele não é inviável na arena: é a build que derruba e cai. O que segue baixo é o último em pé (0,59 no ciclo),
e ele pesa em duas coisas que não são o placar: o objetivo "vitória" e o aprendizado da rede (o golpe que derrubou três e caiu
aprende −). A segunda é o N2 (o crédito local, rodada 4); a primeira é uma regra do dono (07/12: "o último a ficar vivo na
arena" conta como vitória).

## H10 · O Leque, especificado (lido no código, `petarena.power` e `fire`)

O Leque não é "um poder dividido em três": é o poder inteiro (`fire`) saindo **uma vez em cada alvo**, com a força (`splash`)
a 60%. Cada saída é um poder completo, então tudo o que o poder carrega se repete por alvo:

| O que | No Leque | Por quê |
|---|---|---|
| A área em volta de cada alvo | **soma**: cada saída estoura em volta do alvo dela | três alvos juntos levam até três estouros cada (3 × 0,6 = 1,8 poder em cada um) |
| O Eco arcano | sorteia de novo em cada saída | é por `fire` |
| O crítico do poder (a Sobrecarga, o lendário) | sorteia em cada saída | idem |
| O efeito do elemento (o fogo, o gelo, o atordoado...) | em cada saída, na força de 60% | `affect` recebe a força da saída |
| A Corrente (o raio) | salta de cada saída | idem |
| O Transbordo | a sobra de cada saída | idem |
| O Selo arcano | o multiplicador do alvo de cada saída | idem |
| O combo com o amigo | **não** se multiplica: sai uma vez, com a força inteira | a força volta antes do combo |
| A garra | uma vez (o poder é um só) | |

**A conta do pior caso:** três inimigos colados (todos no raio do estouro uns dos outros) levam 1,8 poder cada, 5,4 no total,
contra 1 cada (3 no total) do poder comum com a área. Espalhados, é 0,6 em cada (1,8 no total). Os 180% da revisão são o caso
espalhado; o colado é 300% do poder comum. A régua mede o caso de verdade (o H4, abaixo). A ficha e o manual precisam dizer, numa
linha: "cada um dos três leva o poder a 60%, com a área, o Eco e o efeito; o combo sai uma vez".

**As hipóteses da revisão, medidas** (o 400, 1.000 rodadas cada, semente 0; a base com 1.500):

| Variante | Placar: golpe · arcano · tanque | Último em pé no ciclo: golpe | Último em pé sem volta: golpe | Abates do golpe por rodada |
|---|---|---|---|---|
| A base | 1,00 · 1,02 · 0,98 | 0,59 [0,54–0,66] | 0,31 [0,28–0,36] | 9,54 |
| O Ferrão como quarta opção do golpe (`--candidata ferrao`) | 1,00 · 1,02 · 0,99 | 0,68 [0,62–0,75] | 0,37 [0,31–0,42] | 9,57 |
| A Execução devolve a garra e a recarga no abate (`execucao_abate=1`) | 1,00 · 1,01 · 0,98 | 0,56 [0,49–0,63] | 0,35 [0,30–0,40] | 9,61 |

- **O Ferrão** (cada golpe tira 1% da vida máxima do alvo por 6 s, recarga 12 s) sai como uma opção a mais sem mandar: o placar
  dele é 1,01 (a Fúria 1,00, o Tiro 1,02, a Cambalhota 0,98) e o último em pé no ciclo 0,76, igual à Cambalhota (0,77). Ele não
  muda a build: o golpe com Ferrão derruba o mesmo e cai o mesmo.
- **A recompensa por abate** não mexe em nada (os abates já são do golpe; recarregar depois do abate não o mantém vivo), e
  traz o risco que a revisão aponta (a bola de neve). Fica de fora.
- **Por que nenhuma das duas resolve:** o que falta ao golpe não é dano nem finalização (ele já tem 53% dos abates). Ele é a
  build de vida menor, sem guarda, que vai em quem está perto; no fim, quem sobra é quem aguenta. Pôr dano não muda isso.

**A conclusão do A3:**

1. **A inviabilidade da revisão não existe no que paga.** No placar do ciclo, que decide a liga, o campeão do dia e a Noite, o
   golpe está em 1,00 [0,99–1,01], com as três habilidades entre 0,98 e 1,02. O 0,33 é o último em pé numa arena sem volta, que
   o jogo não tem; no ciclo de verdade ele é 0,59.
2. **O último em pé ainda pesa onde não devia:** no objetivo "vitória" e no aprendizado da rede (o golpe que derrubou três e
   caiu aprende −, o tanque que ficou em pé sem derrubar ninguém aprende +). A correção é ligar o que existe (o degrau 2), não
   mexer na luta: o crédito da rede pelo placar ou local (o N2, rodada 4) e o objetivo "vitória" contar também o 1º do
   placar (a decisão do dono, abaixo).
3. **Nenhuma habilidade nova para isso.** O Ferrão fica como candidata medida (o H11), boa para o golpe contra a vida grande
   e sem risco na arena, mas o risco dele é o chefão (1% da vida máxima por golpe num chefão escalado: a rodada 5, P1). Não
   entra sem a medida dos chefões.
