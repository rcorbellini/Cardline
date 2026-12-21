# Talentos v2: a rodada 3 (15/12/2026)

> A v2 medida de novo, já com o contrato da garra da rodada 1, nos itens do checklist (`docs/bichinho-talentos-v2-checklist.md`):
> A1 a A5, A8, D1 a D3, H1 a H10, G10, V1, V2 e V5. Tudo desligado no jogo (`petskills.ON = False`, `petpower.V2` vazio): a régua
> `scripts/bichinho_v2_igual.py` confere, antes de cada commit, que a chave desligada é a versão publicada.

As seções seguem a ordem em que foram medidas; o placar da rodada e o que o dono decide estão no fim.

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

## H e G10 · Cada habilidade de perto (o 400)

`scripts/bichinho_habilidades.py duelo ciclo --niveis 400 --lutas 10`: cada célula com habilidade (as 63) em 10 lutas, cada luta
três vezes com as mesmas sementes (a rede decide; nunca; sempre que pronta). No duelo, 70 lutas por habilidade, contra células
sorteadas das três builds; no ciclo, 70 rodadas de 160 s com cinco células sorteadas. O impacto é a rede menos o nunca, pareado,
com o intervalo de 95%.

**O G10, as métricas de custo e de uso:**

| Habilidade | Duelo: impacto | Ciclo: impacto | Ciclo: usos/min · sai em | Garra por uso (poderes) | Garra perdida no teto (poderes/min) | Poderes sacrificados por rodada | Dano Δ no ciclo |
|---|---|---|---|---|---|---|---|
| Fúria | **+0,114** (±0,075) | +0,019 (±0,036) | 3,2 · 94% | 0 (a sequência) | 0,08 | +1,9 | +12% |
| Tiro certeiro | +0,043 (±0,048) | +0,008 (±0,030) | 4,7 · 100% | 1 | 0 | +8,8 | +6% |
| Cambalhota | 0 (sai em 13% dos duelos) | +0,021 (±0,035) | 5,5 · 100% | 0,5 | 0 | +3,2 | +9% |
| Leque | 0 (sai em 4%: um alvo só) | **+0,170** (±0,061) | 5,4 · 100% | 1 | 0 | −2,1 | **+32%** |
| Meteoro | 0 (sai em 6%) | +0,040 (±0,042) | 5,9 · 100% | 2 | 0 | +17,1 | +11% |
| Avatar | +0,029 (±0,056) | **−0,092** (±0,036) | 5,6 · 100% | 1 | **98** | **+70** | **−25%** |
| Investida | +0,043 (±0,062) | −0,011 (±0,026) | 1,3 · 84% | 1 | 0 | +3,5 | −9% |
| Brado | +0,029 (±0,039) | −0,030 (±0,035) | 2,5 · 96% | 0,5 | 0 | +3,8 | −5% |
| Carapaça | −0,043 (±0,093) | −0,030 (±0,035) | 2,4 · 99% | 1 | 0 | +5,3 | +8% |

**Cada uma, o que faz de verdade (com a rede):**

- **H1 Fúria.** No duelo ela sai em 73% das lutas (era 0 num duelo de 5,4 s na rodada 1: com o contrato, o modo vale desde o
  golpe que o abre), dura 7,0 s (os 6 e o Ímpeto), dá 9,9 golpes no modo e é a habilidade que mais pesa no um contra um
  (+0,114). No ciclo ela dura 2,7 s dos 6: troca de alvo e acaba. É o desenho (o golpe de um alvo; a Provocação é o contra
  dela) e é o que a revisão previa (forte no alvo único, fraca na arena). O erro de 16–21% dos golpes quebra a sequência, como
  o desenho quer. **Não é defeito.** Os chefões são a rodada 5.
- **H2 Tiro certeiro.** Tira 9,9% (duelo) e 14,0% (ciclo) da vida máxima do alvo, o maior 41%. Abate de um tiro em 118 de 508
  tiros no ciclo (o alvo já ferido), **nenhum da vida cheia de uma vez**: com a Execução e a fresta, no 400 e com o item da
  faixa, não há morte de um golpe. **Com o item herdado muito acima** (o golpe do 120 com as peças do 400, 1.960, contra células
  com o item da faixa, 588; 56 lutas e 56 rodadas): o golpe vence 88% dos duelos e faz 1,29 do placar, e o tiro tira 12–13% da
  vida máxima, o maior 47%, **nenhum da vida cheia de uma vez** (em 616 tiros). A diferença de poder aparece na luta inteira,
  não num tiro só: não há morte de um golpe nem com a herança.
- **H3 Cambalhota.** No ciclo ele fica vivo 95,2 s em vez de 90,6 s (+5%) com o mesmo dano por segundo vivo (33,7 mil contra
  33,2 mil): sobrevive sem perder dano. No duelo quase não sai (13%): no um contra um ninguém chega a meio alcance dele. É o
  desenho (a fuga de quem chega perto).
- **H4 Leque.** No ciclo, 2,26 alvos por poder (três em 39%) e cada poder do Leque tira **1,75 vez** o poder comum (o pior caso
  do H10, três colados, é 3 vezes). É a habilidade de maior impacto (+0,170) e a do arcano que mais rende no placar (1,13–1,16,
  contra 1,03 do Meteoro e 0,88 do Avatar). No duelo a rede quase não usa (4%), e usar sempre custa caro (0,36 contra 0,46):
  a rede acerta. É domínio local da arena (o D1 abaixo), não soberania.
- **H5 Meteoro.** No ciclo, 2,58 acertos por queda e nenhuma queda vazia; guarda dois poderes, então sacrifica 17 poderes por
  rodada e devolve +11% de dano. No duelo quase não sai (6%) e a rede deixa um pouco na mesa (sempre 0,57 contra 0,53). Nenhuma
  queda perdida por quem chamou ter caído antes (no duelo).
- **H6 Avatar. Defeito.** O arcano do 400 tem o Foco V: a garra enche **um poder por golpe** (`every` 1). O Avatar troca esse
  poder inteiro por um estouro de 45%: segura 98 poderes por minuto no teto, sacrifica 70 poderes por rodada e tira **25% a
  menos** de dano. A rede usa sempre (a ocasião acende com inimigo no alcance), e o impacto é **−0,092** (±0,036). E o Foco
  ainda é um dos graus dele (`FEED`: +0,3 s por grau), o que piora: o talento que o alimenta é o que o anula. No 120 (o Foco II,
  `every` 3) a conta é outra; a medida e a correção estão abaixo.
- **H7 Investida.** 1,21 atordoados por salto (nunca vazio), o maior atordoamento seguido de um alvo 3,8 s numa rodada (a média
  do maior 1,8 s): a corrente existe com vários tanques, mas cada marca para em 2 s (`CAPS["stun"]`) e não passa de 4 s. O alvo
  imune não existe na arena. Impacto neutro nos dois campos: é controle, não dano.
- **H8 Brado.** Puxa 1,82 por grito (nunca vazio), e **os amigos apanham só 1% menos** com ele. O Brado puxa, mas não protege:
  os 3 s de chamada a cada 12 s não mudam quem apanha. Ver o A5.
- **H9 Carapaça. Defeito de geometria.** Ela segura 14,8% da vida (o teto é 25%), mas o estouro **não pega ninguém em 81%** das
  vezes no ciclo (0,21 por estouro) e em 98% no duelo: quem bate nele está a 18–24 (a mediana), e o raio é 12 (dentro em 19%
  no ciclo, 1% no duelo). O que a Carapaça faz hoje é a casca (sobreviver), não o "dano do que aguentou" do desenho. A correção
  está abaixo.

## A5 · O contrajogo do Brado e da Investida, e o Atirador contra quem protege

**Lido no código** (`petarena.pick` e `use_skill`):

- **O Atirador não anula o Brado.** O Brado marca quem ele puxou com a chamada (`aid_taunt`, 3 s), e a chamada é a primeira coisa
  que a escolha do alvo lê, antes do Atirador. O Atirador ignora a Provocação de sempre (o talento, `taunt`, que chama quem está
  perto), não o Brado. Quem protege os amigos de propósito (o Brado) segue protegendo; o que o Atirador vence é a proteção
  passiva.
- **O contrajogo do Brado** é a distância: ele puxa quem está a até 24, e o alcance do arcano no 400 é de 29 a 30. O arcano que
  luta na ponta do alcance fica de fora. A chamada dura 3 s numa recarga de 12 s.
- **O contrajogo da Investida** é a vida (ela não mata: 1 s de atordoado e o golpe dele) e a corrente tem teto: cada marca de
  atordoado para em 2 s (`CAPS["stun"]`). Medido no ciclo: o maior atordoamento seguido de um alvo é 3,8 s numa rodada (com
  dois tanques ou mais), a média do maior por rodada 1,8 s.

**Medido** (o ciclo do H, o 400): o Brado puxa 1,82 por grito e os amigos apanham 1% menos com ele; a Investida atordoa 1,21 por
salto. As duas têm impacto neutro no placar (−0,030 e −0,011, os dois dentro do ruído): mantêm o contrajogo e não mandam. O
peso do Atirador sobre o tanque está no A4 (o efeito da escolha do alvo isolado).

**As duas correções** (o degrau 1 da escada: ajustar a regra da habilidade que já existe; nada novo). Medidas com o mesmo
script, 70 lutas e 70 rodadas por habilidade, pareadas:

| Variante | Duelo: impacto | Ciclo: impacto | Ciclo: o placar da habilidade | O que muda |
|---|---|---|---|---|
| Avatar, antes (o estouro a 45%) | +0,029 (±0,056) | **−0,092** (±0,036) | 0,89 | o dano −25% |
| **Avatar, o estouro leva ao menos o poder que o golpe encheria** (`floor` 1,0) | +0,114 (±0,075) | −0,020 (±0,047) | 0,99 | o dano +5% |
| Avatar, o mesmo com 1,2 | +0,214 (±0,097) | −0,020 (±0,040) | 0,98 | forte demais no duelo |
| Avatar no 120 (o Foco II, `every` 3), sem correção | +0,114 (±0,075) | +0,019 (±0,041) | 1,03 | nada a corrigir: lá 45% passa da garra do golpe |
| Carapaça, antes (o estouro em volta, raio 12) | −0,043 (±0,093) | −0,030 (±0,035) | 1,03 | o estouro pega 0,21 |
| Carapaça, o estouro volta em quem bateu, na parte dele (`back`) | +0,343 (±0,119) | +0,067 (±0,040) | 1,03 | pega 1,95 (ninguém em 6%); o dano +67% |
| Carapaça, o raio 30 | +0,300 (±0,122) | +0,111 (±0,046) | 1,07 | pega 2,12; o dano +164% (pega quem não bateu) |

- **O Avatar** passa a valer o que o desenho promete ("muita magia") também para quem já solta um poder por golpe: o estouro
  leva `max(45%, a garra do golpe ÷ o preço do poder)` do poder. No 120 nada muda (45% já passa de 1/3). Com 1,0 ele fica neutro
  no ciclo e bom no duelo, como a Fúria; 1,2 passa do ponto.
- **A Carapaça que devolve** a cada um que bateu 70% do que ele pôs na casca, onde ele estiver, é o desenho ("o dano do tanque
  vem do que ele aguentou") e acerta. O raio maior também acerta, mas pega quem não bateu e mais que dobra o dano. No duelo as
  duas sobem demais (+0,30 e +0,34): o triângulo diz se ela cabe (logo abaixo).
- **O Avatar corrigido virou a regra da v2** (`petskills.SKILLS["avatar"]["floor"]`, desligada no jogo como tudo da v2; a régua
  compara o antes com `V2["avatar_garra"] = 0`).
- **A Carapaça que devolve, não.** Medida na matriz do 400 (só os pares com o tanque, 6 lutas, semente 0), ela vira a
  soberana: o tanque com a Carapaça vence 84–88% contra todas, e o arcano, que devia vencê-lo, cai para 19–23%. No último em pé
  sem volta ela passa de 2,4 (sete elementos acima do dobro) e no 600 também. Baixar a dose não basta: com o estouro a 0,85,
  0,6 (o Espinhos V soma 0,5) ou o teto da casca a 15%, o tanque com a Carapaça segue em 78–88%. Sem a volta (como estava), a
  Carapaça não manda no duelo (o arcano a vence 69–71%) e lidera só o último em pé (1,8; duas células perto de 2).

  | A Carapaça no 400 (o duelo) | contra o golpe | o arcano contra ela | a célula mais forte |
  |---|---|---|---|
  | Em volta, raio 12 (como estava) | 49–73% | **69–71%** | o arcano da maré (100%, o elemento) |
  | Devolve, o estouro 1,2 (0,7 e o Espinhos V) | 83–94% | 19–23% | o tanque da folha com a Carapaça, 87% |
  | Devolve, o estouro 0,85 · 1,0 | 84–94% | 20–27% | 87% |
  | Devolve, o estouro 0,6 | 80–91% | 31–36% | 83% |
  | Devolve, o teto 15% (25% com a Guarda arcana V) | 85–94% | 19–23% | 88% |

  **Fica como estava** (`back` 0, o texto honesto: "estoura em volta com 70% do que segurou; só pega quem está colado"), e a volta
  fica medida como variante (`V2["casca_volta"] = 1`). O que a Carapaça faz de verdade hoje é a casca, não o dano do que
  aguentou. Para ela devolver sem mandar, a dose está abaixo de 0,6 (não medida) ou a volta precisa de outro preço: é a
  decisão do dono no fim.

## A1 · O triângulo em todas as faixas

A matriz só do triângulo (as builds diferentes; 63 células onde a habilidade destrava, 21 no nível 1), 12 lutas por par, semente
0, com a ordem nova do golpe (o A2) e **antes** das correções do Avatar e da Carapaça (o meio está medido de novo depois delas,
logo abaixo). A meta da proposta: 50–85 no 60, 55–85 no 120, 60–85 no 200, 65–80 no 400. A ficha de cada faixa (o que a ordem da
régua dá) está em `scripts/bichinho_equilibrio.py`, `cells`.

| Nível | O que chegou | tanque > golpe | golpe > arcano | arcano > tanque | Pares acima de 90% (dos 441 de cada lado) | Soberanas no um contra um |
|---|---|---|---|---|---|---|
| 1 | nada (sem habilidade; 21 células) | 45% (±5) | 60% (±6) | 49% (±5) | 3 · 1 · 2 (de 49) | nenhuma |
| 50 | a habilidade (10 pontos) | **45%** (±2) | 69% (±2) | 50% (±2) | 21 · 66 · 40 | **o golpe com a Fúria**, cinco elementos (a maré 80%) |
| 100 | | 50% (±2) | 61% (±2) | 68% (±2) | 16 · 37 · 76 | a Fúria (brasa, maré), o arcano sem elemento (Meteoro, Avatar) |
| 120 | a primeira pedra | 58% (±2) | 54% (±2) | 65% (±2) | 31 · 32 · 68 | o arcano sem elemento com o Avatar |
| 200 | | **79%** (±2) | 63% (±2) | 68% (±2) | 155 · 43 · 80 | o arcano da maré (Meteoro), o tanque da maré e da sombra (Carapaça) |
| 220 | a segunda pedra | 75% (±2) | 52% (±2) | **83%** (±2) | 107 · 21 · **199** | sete arcanos |
| 310 | o tanque completo | **88%** (±1) | 72% (±2) | 71% (±2) | **249** · 121 · 104 | seis tanques (Carapaça, Investida) |

**Leitura:**

- **Do 1 ao 100 o triângulo ainda não existe** (o tanque contra o golpe fica em 45–50%). É o esperado: a identidade chega aos
  poucos (no 50 o tanque tem a Casca V e um grau de Vigor, e os Espinhos só chegam depois). Fica dentro da meta do 60 (50–85)
  só no par golpe > arcano. Não é bloqueador, mas a régua C (o sucessor) e o V4 (o 1 ao 49) precisam saber disso.
- **No 50, a Fúria manda** (soberana em cinco elementos): a primeira habilidade do golpe chega quando o tanque ainda não tem
  os Espinhos nem a Provocação, que são o contra dela. Ver o A8.
- **O 200 saiu do bloqueador** (97% → 79%) com a ordem nova.
- **O 220 e o 310 têm os confrontos quase certos que sobram** (199 pares do arcano contra o tanque no 220; 249 do tanque contra
  o golpe no 310). A causa é a mesma do A2: o contra de cada um chega tarde na ordem da régua. O tanque só leva a Guarda arcana
  (o contra do arcano) no 310, e o golpe só leva a Sangria e o Duplo depois do 310. As ordens alternativas estão medidas no A8.

## A4 · Os três efeitos do Atirador, e a Carapaça a 70%

Cada efeito desligado sozinho (`V2["atirador_alvo" | "atirador_pos" | "atirador_recuo"] = 0`), no 400, 1.000 rodadas, semente 0,
contra a base da mesma régua (1.500 rodadas). Esta bateria rodou com o Avatar corrigido e a Carapaça que devolve (a variante que
depois ficou de fora, H9); as diferenças entre as linhas valem, o nível absoluto do tanque no último em pé não.

| Variante | Placar: golpe · arcano · tanque | Último em pé no ciclo (golpe) | Último em pé sem volta: golpe · arcano · tanque | Abates do golpe por rodada |
|---|---|---|---|---|
| Base (os três efeitos) | 0,99 · 1,01 · 1,00 | 0,62 [0,56–0,67] | 0,28 · 0,99 · 1,76 | 9,29 |
| **Sem a escolha do alvo** (cai na Provocação, vai no mais perto) | **0,86** · **1,12** · 1,02 | **0,72** [0,65–0,79] | 0,52 · 1,45 · 1,03 | **6,95** |
| Sem a posição na ponta do alcance | 0,99 · 1,01 · 1,00 | 0,65 [0,58–0,72] | 0,28 · 1,04 · 1,68 | 9,35 |
| Sem o recuo que não perde o ritmo | 0,98 · 1,02 · 1,00 | 0,59 [0,53–0,66] | 0,28 · 1,00 · 1,72 | 8,84 |
| A Carapaça a 100% (com o Espinhos V, 1,5) em vez de 70% (1,2) | 0,99 · 1,01 · 1,00 | 0,58 | 0,29 · 0,96 · 1,78 (a Carapaça 2,43 contra 2,42) | 9,29 |

- **O Atirador é a escolha do alvo.** Ela sozinha leva o golpe de 0,86 para 0,99 no placar e o arcano de 1,12 para 1,01: é a
  correção do detector de 15/12 (o arcano mandava na arena). A posição e o recuo não mexem em nada que se meça (±0,01 no placar,
  dentro do ruído no último em pé).
- **O preço da escolha do alvo** é o golpe que fica menos em pé (0,72 → 0,62 no ciclo, 0,52 → 0,28 sem volta): ele deixa a
  Provocação de lado e vai no mais frágil, e quem fica em pé é o tanque que ele ignorou (1,03 → 1,76 sem volta). É a troca que o
  A3 descreve: o golpe derruba (6,95 → 9,29 abates), não sobrevive.
- **A Carapaça a 70% contra 100%** não muda nada medível (o placar e o último em pé iguais). O que pesa na Carapaça é a casca,
  não o estouro (H9). A correção de 15/12 ("a Carapaça a 70% tirou o tanque sem elemento do dobro") foi ruído: fica 70% porque
  tanto faz, e o texto diz o que ela faz.
- **Proposta (o orçamento de complexidade):** o Atirador fica só com a escolha do alvo; a posição, o recuo e os 30% a menos
  colado saem (três regras a menos; a posição e o recuo medidos aqui, os 30% colado só no duelo do 200, A2, onde também não
  mexem). A decisão é do dono (no fim).

## A1 (fim) e A8 · O triângulo com as correções, e os confrontos quase certos

**A v2 da rodada 3** (a ordem do golpe com a Ponta em 3º, o Avatar com o piso, a Fúria vinda do Letal, a Carapaça como estava),
a matriz do triângulo, 10 lutas por par, semente 0:

| Nível | tanque > golpe | golpe > arcano | arcano > tanque | Acima de 90% para quem deve vencer (de 441) | Ao contrário | Lideram o um contra um |
|---|---|---|---|---|---|---|
| 400 (a proposta de 15/12) | 67% | 78% | 73% | — | — | — |
| **400** | **67%** (±1,7) | **75%** (±2,0) | **78%** (±1,9) | 77 · 169 · 189 | 0 · 0 · 2 | o arcano da sombra com o Avatar (22 de 42 por 75%+, a beira) |
| 600 (a proposta) | 64% | 79% | 73% | — | — | — |
| **600** | **64%** (±1,9) | **75%** (±2,0) | **76%** (±2,0) | 67 · 172 · 184 | 2 · 1 · 0 | o golpe da maré com a Fúria e o arcano da maré com o Avatar (23 de 42, a beira) |

Os três lados ficam na meta do 400 (65–80) e no 600. Nenhuma soberana (nenhuma lidera dois campos; as três que lideram o um
contra um passam da metade por uma ou duas células).

**De onde vêm os quase certos** (o detector novo, `detector`, o 400):

| Lado | Os pares acima de 90% | Pela relação do elemento (a favor · contra · neutro · o mesmo) | Os pares de habilidade com mais |
|---|---|---|---|
| tanque > golpe | 77 de 441 (17%) | 24% · 5% · 13% · 22% | a Investida, a Carapaça e o Brado contra a **Cambalhota** (29–39%) |
| golpe > arcano | 169 (38%) | 58% · 28% · 41% · 38% | a **Fúria** contra o Leque, o Meteoro e o Avatar (51–61%) |
| arcano > tanque | 189 (43%) | 55% · 27% · 46% · 48% | o **Avatar** contra o Brado e a Investida (59–65%) |

**A leitura (o A8):**

- **Nenhum quase certo vai contra o triângulo** (0 a 2 pares de 441 ao contrário): quem tem vantagem de build e de elemento e a
  habilidade certa vence quase sempre; o contrário não acontece. É o desenho do triângulo, não uma combinação que manda.
- **O lado fraco tem resposta na própria build** e ela tira metade dos quase certos: contra o golpe, o Avatar do arcano (a Fúria
  contra o Avatar 78% na média, contra o Leque 86%); contra o arcano, a Carapaça do tanque (o Avatar contra ela 74%, contra o
  Brado 90%); contra o tanque, a Fúria do golpe (a Investida contra a Fúria 56%, contra a Cambalhota 77%). A habilidade é escolha
  de quem joga, e a escolha conta: é o "pender pode, dominar não" de 11/12.
- **O que fica para o dono:** 17% a 43% dos pares de cada lado acima de 90%. A revisão pede "resolvidos ou justificados". A
  justificativa é a de cima (todos a favor do triângulo, todos com uma resposta da build que perde). Se o dono quiser o triângulo
  mais macio (menos de 90% em quase todo par), o jeito dele é um talento do lado fraco contra o forte, não tirar do forte; a
  primeira candidata é a habilidade da build que perde (a Cambalhota contra o tanque é a mais fraca: 46% contra todas).
- **No meio** (o 50 ao 310, com as correções) a medida está logo abaixo.

## D1 · O detector com as categorias da revisão 2

`scripts/bichinho_equilibrio.py detector --ler A.json,B.json` (os JSON das outras partes, juntos). Além da soberania de 15/12
(lidera dois campos ou mais), ele mostra:

| Categoria | O critério (proposto, declarado no código) | No 400 da v2 da rodada 3 |
|---|---|---|
| Soberania | lidera dois campos ou mais (o duelo, a arena, o muro, os chefões) | **nenhuma** |
| Domínio local | uma célula acima do dobro num campo, **com o intervalo de 95%**: confirmada (o intervalo inteiro acima de 2) ou na beira (cruza o 2) | no placar: 0 confirmadas, 0 na beira. No último em pé sem volta: 0 confirmadas, 16 na beira (o tanque da brasa com a Carapaça 2,38 [1,78–2,97], o arcano da maré com o Leque 2,16 [1,59–2,74]) |
| Inviabilidade da build | vence o lado do triângulo que devia em menos de 50%; ou o placar abaixo de 0,80 (com o intervalo abaixo de 0,9); ou o último em pé abaixo de 0,50 | **o golpe no último em pé sem volta, 0,30** [0,25–0,36] (o A3); no placar e no duelo, nenhuma |
| Escolha obrigatória (a habilidade) | uma habilidade 10 pontos acima das outras duas da build **nos dois campos** (o duelo e o placar); a inviável, 10 abaixo nos dois | nenhuma. A Fúria manda no duelo (64% contra 46% e 52%) mas empata no placar (1,00 contra 0,96 e 1,01); o Leque manda no placar (1,12 contra 0,95 e 1,02) mas não no duelo (47% contra 57% e 50%) |
| Escolha obrigatória (o nó) | a variante sem o nó (o orçamento mantido) vence a gêmea em 30% ou menos, com a mediana bem acima (o D3) | no D3 |
| Os confrontos quase certos (o A8) | os pares acima de 90%, pela relação do elemento e pelos pares de habilidade | no A8 |
| Regressão entre gerações | a régua C (outra sessão, branch `talentos-regua`) | — |

Os limites são o primeiro filtro, não o veredito (a revisão: "não se define uma faixa universal de viabilidade sem dados"): o
detector mostra o número e o intervalo, e a categoria aponta onde olhar.

**O meio, com as correções** (a matriz do triângulo, 8 lutas por par, semente 0):

| Nível | tanque > golpe | golpe > arcano | arcano > tanque | Acima de 90% (de 441 em cada lado) | Lideram o um contra um | Antes das correções (o A1 de cima) |
|---|---|---|---|---|---|---|
| 50 | 46% (±2) | 68% (±2) | 51% (±2) | 18 · 37 · 25 | a Fúria da folha e da maré (era em cinco elementos) | 45 · 69 · 50 |
| 120 | 58% (±2) | 53% (±2) | 66% (±2) | 22 · 25 · 41 | quatro arcanos (o Avatar sem elemento, 77%; já liderava antes) | 58 · 54 · 65 |
| 200 | **80%** (±2) | 57% (±2) | 73% (±2) | 109 · 20 · 68 | quatro arcanos da maré e sem elemento | 79 · 63 · 68 |
| 220 | 75% (±2) | **46%** (±2) | **85%** (±2) | 73 · 18 · **174** | o arcano com o Avatar em quatro elementos, e outros | 75 · 52 · 83 |
| 310 | **88%** (±1) | 68% (±2) | 75% (±2) | **189** · 63 · 104 | três arcanos com o Avatar, três tanques | 88 · 72 · 71 |

**O que fica aberto no meio** (o A1 é 🔶):

- **O 220 é do arcano.** Ele chega à segunda pedra (a Sobrecarga: o poder crita) no 220, com o Foco V (um poder por golpe), e
  vence o golpe (54%) e o tanque (85%). Já era assim antes do piso do Avatar (52% e 83%); o piso dá ao Avatar o lugar do Meteoro
  como a mais forte. O tanque com a Guarda arcana mais cedo não muda (34–35% contra o arcano, a gêmea 32–34%; medido com a
  Carapaça que devolve). **O arcano sem a Sobrecarga no 220** (os 4 pontos no Vigor; 8 lutas, 60 rodadas pareadas) perde para a
  gêmea no duelo (33%), mas o triângulo volta: o tanque perde 60% para ele (era 80%), o golpe vence 66% (era 54%), e no ciclo ele
  rende **mais** (1,14 contra 1,08, ±0,05). A Sobrecarga é um pico do um contra um que custa no grupo (a vida −10%). O jeito do
  dono é ajustar a pedra que já existe (o crítico do poder a menos que a metade da chance, ou o `need` dela), medido antes; não
  medi nesta rodada.
- **O 310 é do tanque contra o golpe** (88%): o tanque fecha o galho no 310 (a Pele gelada, que deixa lento quem bate, e a Guarda
  arcana), e o golpe ainda não tem o Duplo e a Sangria. Pôr a Sangria ou o Duplo antes do Certeiro piora o golpe (contra a gêmea
  28–30%; contra o tanque 12–16% contra 9–10%): não é a ordem. No 400 o par volta a 67%.
- **O 50 ainda tem a Fúria em dois elementos** (a folha e a maré; o golpe da maré é o mais forte em toda faixa). Com a Fúria a
  1,3 o resto saiu.
- **Do 1 ao 100 o triângulo não existe** (o tanque 45–50% contra o golpe): a identidade do tanque chega com os Espinhos.

## D2 · A estatística: as sementes, a amostra e a beira

**A amostra de cada medida** está ao lado dela. As duas sementes do 400 (o ciclo e o último em pé, 1.000 rodadas cada, as mesmas
regras; a semente troca os bichinhos, as redes e o sorteio das rodadas):

| Medida (o 400) | Semente 0 | Semente 1 | Bate? |
|---|---|---|---|
| O placar: golpe · arcano · tanque | 0,99 · 1,03 · 0,98 | 1,00 · 1,03 · 0,97 | sim (dentro dos intervalos de ±0,01) |
| O placar por habilidade (Leque · Avatar · Fúria) | 1,12 · 0,95 · 1,00 | 1,12 · 0,95 · 1,00 | sim |
| O último em pé no ciclo: golpe | 0,55 [0,48–0,62] | 0,57 [0,51–0,65] | sim |
| O último em pé sem volta: golpe · arcano · tanque | 0,30 · 1,22 · 1,48 | 0,31 · 1,39 · 1,28 | **não no arcano e no tanque** |
| As células acima do dobro no último em pé sem volta | o tanque da brasa com a Carapaça 2,38; o arcano da maré com o Leque 2,16 | o tanque da sombra com a Carapaça 2,16; o arcano da folha com o Leque 2,12; o arcano da maré com o Meteoro 2,11 e com o Leque 2,04 | só o arcano da maré com o Leque nas duas |

**O que isso diz:**

- **O placar é estável** (as duas sementes dentro de ±0,01). É a medida da arena que dá para usar como critério.
- **O último em pé sem volta não é.** O intervalo por reamostragem das rodadas (±0,08 por build) não pega a variação entre sementes
  (0,17 a 0,20 no arcano e no tanque): a rede de cada bichinho e o sorteio das seis células pesam mais que o número de rodadas.
  A régua de 15/12 com uma semente só tirava conclusão de uma diferença desse tamanho.
- **A beira:** nenhuma célula ficou acima do dobro com o intervalo inteiro acima de 2, em nenhuma das duas sementes; das seis
  que passaram do dobro em alguma, só uma (o arcano da maré com o Leque) passou nas duas. Com 1.000 rodadas cada célula entra em
  umas 95, e o intervalo de uma célula é de ±0,5. **No 600** (1.000 rodadas, semente 0, na fila final) a confirmação das três
  células de 15/12 (2,06 a 2,32) está no fim deste documento.
- **A regra que proponho** para o detector: uma combinação só é "acima do dobro" se passar nas duas sementes **e** o intervalo
  da soma das duas ficar acima de 2; a amostra mínima é de 2 × 1.000 rodadas no ciclo. O placar entra como o critério principal
  da arena (o que paga), o último em pé como o secundário (o que ensina a rede e conta o objetivo).

## H (fim) · As nove com as correções da rodada (o 400, 56 lutas e 56 rodadas por habilidade, pareadas)

| Habilidade | Duelo: rede · nunca · impacto | Ciclo: placar · impacto | O que mudou desde o H de cima |
|---|---|---|---|
| Fúria (1,3 e +8% por grau do Letal) | 0,62 · 0,52 · **+0,107** (±0,082) | 0,99 · +0,029 (±0,031) | igual: a força no 400 quase não mudou (1,70 contra 1,75) |
| Tiro certeiro | 0,46 · 0,41 · +0,054 (±0,092) | 1,00 · +0,012 | igual |
| Cambalhota | 0,41 · 0,41 · 0 (sai em 11%) | 0,95 · −0,037 (±0,038) | igual (no ruído) |
| Leque | 0,54 · 0,54 · 0 (não sai: um alvo) | **1,13 · +0,174** (±0,047) | igual: a mais forte da arena |
| Meteoro | 0,39 · 0,39 · 0 | 1,02 · +0,005 | igual |
| Avatar (o piso) | 0,48 · 0,43 · +0,054 (±0,060) | 0,98 · −0,032 (±0,044) | era −0,092 no ciclo: **corrigido** (no ruído) |
| Investida | 0,41 · 0,39 · +0,018 | 0,94 · −0,017 | igual |
| Brado | 0,55 · 0,55 · 0 | 1,01 · −0,008 | igual |
| Carapaça (em volta, como estava) | 0,50 · 0,54 · −0,036 (±0,099) | 1,02 · +0,032 (±0,033) | o estouro pega 0,19 (ninguém em 84%): **o desenho segue sem o dano do que aguentou** (a decisão do dono) |

**O G10 fechado:** as cinco métricas da revisão (o custo por uso, a frequência, a garra perdida no teto, os poderes sacrificados e
o impacto líquido) saem do `scripts/bichinho_habilidades.py` para cada habilidade, nos dois campos. A garra perdida só existe no
Avatar (95 poderes por minuto no ciclo: o teto enquanto ele segura o poder; com o piso, o estouro leva essa garra, então ela não
se perde em dano) e quase nada na Fúria (0,1). **O que a rede deixa na mesa** (sempre menos a rede): no duelo, o Avatar (+0,16),
o Tiro (+0,09) e a Fúria (+0,04); no ciclo, nada acima do ruído. É o N3 da rodada 4 (a rede não usa o Avatar no duelo quando devia).

## D3, V1 e V2 · A ablação: cada nó sai, o orçamento fica

`variantes --variante ablacao`, o 400: cada nó do galho sai e os pontos dele vão para fora (o golpe e o arcano: o **Vigor** e a
**Casca**; o tanque: o Eco arcano e o Firme). A variante contra a gêmea padrão (a mesma célula com o nó), 6 lutas por par nos
sete elementos, contra três células sorteadas de cada lado do triângulo, e 80 rodadas pareadas do ciclo (Δ do placar).

| Build | Sem o nó: contra a gêmea · contra quem ela vence · contra quem a vence (a gêmea) · o ciclo (Δ) |
|---|---|
| Golpe | Firme 40% · 70 (78) · 39 (35) · 0,00 — Letal 45% · 79 (79) · 55 (38) · −0,02 — Ponta 58% · 80 (79) · **13** (37) · +0,03 — Ímpeto 57% · 79 (82) · **63** (35) · +0,02 — Certeiro 60% · 81 (79) · **70** (37) · +0,04 — Águia **32%** · 70 (81) · 68 (37) · −0,03 — Duplo 58% · 80 (78) · **69** (34) · +0,02 — Sangria 62% · 87 (81) · 54 (37) · +0,03 — **Atirador** 64% · 78 (75) · 59 (38) · **−0,17** — Execução 58% · 83 (78) · 58 (36) · +0,03 |
| Arcano | **Canalizar 19%** · 32 (68) · 4 (22) · −0,06 — Eco 53% · 81 (75) · 12 (22) · +0,04 — Foco **67%** · **92** (69) · 31 (17) · +0,06 — Fresta 62% · 81 (75) · 23 (19) · +0,03 — Vastidão 65% · 92 (72) · 28 (22) · **−0,08** — o do elemento 60% · 89 (72) · 21 (21) · −0,01 — Selo 59% · 87 (77) · 23 (23) · +0,04 — Transbordo 65% · 89 (71) · 29 (20) · +0,01 — Lançador 61% · 88 (70) · 27 (23) · 0,00 — Sobrecarga 44% · 75 (75) · 13 (25) · −0,02 |
| Tanque | Casca 48% · 55 (59) · 21 (23) · −0,02 — **Vigor 0%** · 20 (61) · 6 (20) · −0,06 — Espinhos 48% · **15** (60) · 25 (21) · −0,02 — Provocar 52% · 61 (57) · 22 (20) · −0,01 — Pele gelada 44% · 44 (61) · 22 (20) · −0,04 — Guarda arcana 45% · 63 (63) · 15 (20) · −0,01 — Bastião 58% · 56 (61) · 25 (21) · −0,02 — **Muralha** 65% · 68 (62) · 26 (17) · **−0,14** — Canalizar 30% · 69 (59) · 18 (20) · −0,02 — Foco 60% · 60 (61) · 26 (23) · +0,02 |

**O que a ablação diz:**

1. **O Vigor é obrigatório e manda fora do galho dele** (o D3 da revisão confirmado). O tanque sem ele perde todas para a gêmea
   (0%). E no golpe e no arcano, trocar quase **qualquer** nó pelo Vigor e pela Casca vence a gêmea (55–67% em 14 dos 18 nós):
   o golpe com o Vigor no lugar do Certeiro vence o tanque em 70% (a gêmea 37%). O "híbrido defensivo" do V1 existe e é
   **melhor** que o puro no duelo; no ciclo empata (Δ de −0,03 a +0,06). A causa é a que a proposta já tinha visto (§5.1: "o
   Vigor é o talento mais forte do jogo") e a trava que ela recomendou **não está no código**: o grau III em diante de um talento
   pedir 20 pontos no galho dele. Sem a trava, o Vigor V é o melhor talento de qualquer build.
2. **O Eco não é obrigatório** (a revisão perguntava): sem ele, o arcano empata com a gêmea (53%) e rende um pouco mais no ciclo.
   O obrigatório do arcano é o Canalizar (19%: é a identidade dele, como o Vigor do tanque), e o Foco é uma armadilha no duelo:
   o arcano sem ele (com o Vigor no lugar) vence a gêmea em 67% e o tanque em 92% (com ele, 69%), e rende mais no ciclo (+0,06).
   O Foco leva a garra a um poder por golpe, e o que passa disso vira força (`GARRA_OVER`) com perda.
3. **As pedras (o V2):** o Atirador e a Muralha são escolha de verdade: sem elas o duelo melhora (64% e 65% contra a gêmea),
   e o ciclo cai muito (−0,17 e −0,14). Quem quer a arena leva; quem quer o duelo, não. A Execução, o Bastião, o Lançador e a
   Sobrecarga não são pedágio (sem elas a build não cai), mas também não pagam o que custam contra o Vigor (sem elas, de 44% a
   61% contra a gêmea, o ciclo igual). Nenhuma pedra é imposto de acesso; três são fracas contra o Vigor.
4. **O nó obrigatório pelo critério do detector** (a variante a 30% ou menos, com a mediana bem acima): o Canalizar no arcano
   (19%) e o Vigor no tanque (0%); a Águia no golpe fica na beira (32%). São os talentos de identidade, e é o esperado.

**O que isso pede (a decisão do dono):** ligar a trava do grau III (20 pontos no galho), que a proposta já recomendou e a régua não
tem; depois, a ablação de novo. Sem a trava, o V1 tem alternativa coerente demais: o híbrido defensivo é a melhor build do duelo.

## V5 · Os talentos de identidade sem a potência reduzida

`--identidade` (código novo, só a régua): o golpe do Firme, o poder do Canalizar e a vida do Vigor multiplicam inteiros, fora da
potência da arena (`SOFT` 0,7 e `SOFT_POWER` 0,65). No 400, a ficha: o golpe +16%, o poder do arcano **+54%**, a vida do tanque +6%
(e o poder do tanque híbrido +54%, pelo Canalizar dele). O triângulo (6 lutas por par, semente 0):

| | tanque > golpe | golpe > arcano | arcano > tanque | Acima de 90% | Lideram o um contra um |
|---|---|---|---|---|---|
| A v2 da rodada 3 | 67% | 75% | 78% | 77 · 169 · 189 | uma, na beira |
| A identidade inteira | 73% | **61%** | **87%** | 100 · 81 · **224** | **quatro arcanos com o Avatar** (22 a 25 de 42) |

**Não vale como regra geral.** O Canalizar tem cinco graus somando no mesmo número, e tirar a potência dele dá ao arcano o
maior salto; a potência reduzida existe justamente para isso. Tirar só de um talento pede recalibrar o número dele (o grau I do
Canalizar menor), o que é outra proposta. A faixa pessoal (o crítico e o alcance) já faz o papel de "o talento de identidade
vale inteiro" para o golpe (o Ímpeto e a Águia multiplicam fora da potência desde a v2). O V5 fica respondido: **não**, com o
número.

## A1 (a herança) · O 120 com o item do 400

`--item-de todas=1960`: todas as células do 120 com as seis peças lendárias no nível do item do 400 (o sucessor que veste o que o
antecessor deixou; `petgear.equip` não pede nível). 8 lutas por par, semente 0:

| O 120 | tanque > golpe | golpe > arcano | arcano > tanque | Acima de 90% | Lideram o um contra um |
|---|---|---|---|---|---|
| Com o item da faixa (588) | 58% | 53% | 66% | 22 · 25 · 41 | quatro arcanos |
| **Com o item do 400 (1.960)** | **73%** | 53% | **56%** | 66 · 27 · 22 | três arcanos e três tanques com a Carapaça (até 28 de 42) |

O item muito acima empurra o 120 para o tanque (a vida e a escala da luta crescem com o Poder dos itens, `power_scale`, e é o
tanque que mais tem de onde multiplicar): o arcano deixa de vencê-lo (66% → 56%) e o tanque passa a vencer o golpe em 73%. Não
inverte nenhum lado. É a régua C (outra sessão) que diz se isso é um problema do sucessor; daqui, fica o número.

## O placar da rodada 3

| Item | Estado | A prova |
|---|---|---|
| A1 | 🔶 | O 400 (67 · 75 · 78) e o 600 (64 · 75 · 76) na meta, o 120 e o 200 também; a herança medida no 120. Ficam o 220 (o arcano, a Sobrecarga), o 310 (o tanque contra o golpe, 88%) e o 50 (a Fúria em dois elementos); do 1 ao 100 não há triângulo |
| A2 | ✅ | O 200: 97% → 79–80% com a Ponta da Lança em 3º na régua (`a5c895a`) |
| A3 | 🟦 | O golpe tem 0,99–1,00 do placar (o que paga); o baixo é o último em pé (0,55 no ciclo, 0,30 sem volta), que pesa no objetivo "vitória" e no aprendizado da rede. O Ferrão e o abate não mudam o último em pé |
| A4 | ✅ | O Atirador é a escolha do alvo (a posição e o recuo não mexem); a Carapaça a 70% ou 100% dá no mesmo |
| A5 | ✅ | O Atirador não anula o Brado (a chamada vem antes); o Brado e a Investida neutros no placar, com contrajogo (a distância de 24, o teto de 2 s) |
| A8 | 🔶 | Os quase certos são todos a favor do triângulo, e o lado fraco tem resposta na build; 17–43% dos pares acima de 90% ficam para o dono |
| D1 | ✅ | O detector com o domínio local com intervalo, a inviabilidade, a escolha obrigatória e os quase certos (`2d25020`) |
| D2 | ✅ | Duas sementes: o placar bate, o último em pé sem volta não; nenhuma célula acima do dobro nas duas; a regra proposta |
| D3 | ✅ | A ablação nas três builds: o Vigor manda fora do galho (a trava do grau III não está no código) |
| H1–H9 | ✅ | Medidas no duelo e no ciclo; o Avatar corrigido (`cdd3796`); a Carapaça medida e devolvida ao desenho de antes (`459fc5d`) |
| H10 | ✅ | O Leque especificado |
| H11 | ✅ (candidata) | O Ferrão medido: placar 1,01, sem risco na arena; falta o chefão (P1) |
| G10 | ✅ | As cinco métricas no `scripts/bichinho_habilidades.py` |
| V1 | 🔶 | As alternativas existem (o golpe anti-tanque, o híbrido defensivo, o arcano sem o Foco); o híbrido defensivo é melhor que o puro no duelo, por causa do Vigor sem a trava |
| V2 | ✅ | Nenhuma pedra é pedágio; o Atirador e a Muralha são escolha (o duelo contra a arena); a Execução, o Bastião, o Lançador e a Sobrecarga são fracas contra o Vigor |
| V5 | ✅ (não) | A identidade inteira dá ao arcano 54% de poder e quatro células à frente |

## A arena de seis por build, o resumo (a v2 da rodada 3)

| Nível, semente | O placar do ciclo: golpe · arcano · tanque | O último em pé no ciclo | O último em pé sem volta | Acima do dobro (todas na beira: o intervalo cruza o 2) |
|---|---|---|---|---|
| 400, 0 (1.000 rodadas) | 0,99 · 1,03 · 0,98 | 0,55 · 1,18 · 1,29 | 0,30 · 1,22 · 1,48 | o tanque da brasa com a Carapaça 2,38; o arcano da maré com o Leque 2,16 |
| 400, 1 (1.000) | 1,00 · 1,03 · 0,97 | 0,57 · 1,17 · 1,25 | 0,31 · 1,39 · 1,28 | quatro (a Carapaça da sombra, o Leque da folha e da maré, o Meteoro da maré), 2,04 a 2,16 |
| 600, 0 (1.000) | 0,99 · 1,03 · 0,97 | 0,56 · 1,17 · 1,28 | 0,27 · 1,32 · 1,42 | o tanque com a Carapaça da folha, da brasa e sem elemento, 2,06 a 2,19 |
| 400, a régua de 15/12 (a revisão) | — | — | 0,33 · 1,23 · 1,43 | nenhuma (a maior 1,99) |

**A confirmação do 600** (o D2): das três células de 15/12 entre 2,06 e 2,32 (o tanque da brasa com a Carapaça e com a
Investida, o arcano da maré com o Leque), só o tanque da brasa com a Carapaça passa do dobro de novo (2,10 [1,54–2,65]); nenhuma
fica com o intervalo inteiro acima de 2. A Carapaça do tanque aparece na beira do último em pé sem volta em toda semente e
nível, e em nenhuma no placar: ela é a melhor para sobrar no fim, não para pontuar.

## O que o dono decide

1. **O último em pé do golpe (o A3).** O golpe pontua na média (0,99–1,00) e cai cedo (0,55 no ciclo). Hoje o último em pé decide
   o objetivo "vitória" e o aprendizado da rede. **Recomendo:** o objetivo "vitória" contar também o 1º do placar (somando à regra
   de 07/12, que conta o último em pé), e o crédito da rede pelo placar no N2 (rodada 4). Alternativa: aceitar o golpe como a
   build que derruba e cai, com a explicação na página. Não recomendo mexer na luta (o Ferrão e o abate não mudam isso).
2. **A trava do grau III** (o grau III em diante de um talento pede 20 pontos no galho dele; a proposta, §5.1). Sem ela, o Vigor
   V manda em qualquer build (a ablação). **Recomendo ligar na v2** e medir de novo; fica no `pettalents` (a página), fora do que
   esta rodada pode mexer.
3. **A Carapaça (o H9).** O estouro em volta quase nunca pega ninguém (84% das vezes vazio); devolver a quem bateu acerta, mas
   faz dela a soberana (84–88% no duelo) mesmo a 0,6. **Recomendo** ficar como está, com o texto honesto ("só pega quem está
   colado"), e medir a volta numa dose abaixo de 0,6 na próxima rodada. A alternativa é a Carapaça ser só a casca, sem estouro.
4. **O Atirador mais simples (o A4).** **Recomendo** ficar só com a escolha do alvo e tirar a posição, o recuo e os 30% a menos
   colado: três regras sem efeito medido.
5. **Os quase certos (o A8).** 17% a 43% dos pares de cada lado do triângulo passam de 90%, todos a favor de quem devia vencer.
   **Recomendo** aceitar (é o triângulo com a habilidade certa) e, se o dono quiser macio, reforçar a habilidade mais fraca do
   lado que perde (a Cambalhota, 46% contra todas), não tirar do forte.

## O que fica para a próxima rodada

- O 220 (a Sobrecarga: o crítico do poder ou o `need` dela) e o 310 (o tanque completo contra o golpe incompleto), medidos de novo
  com a trava do grau III.
- A Carapaça que devolve numa dose abaixo de 0,6.
- O Ferrão nos chefões (a rodada 5, P1), antes de qualquer decisão sobre ele.
- A rede (a rodada 4): o crédito local (o N2), o Avatar e o Tiro que a rede deixa na mesa no duelo (o N3).

As medidas desta rodada estão em `/tmp/claude-1000/talentos-r3/` (os JSON e os logs; fora do git, como os de antes). Para refazer:
os comandos estão no topo de cada seção e em `scripts/bichinho_equilibrio.py` e `scripts/bichinho_habilidades.py`.

## Depois das decisões do dono, 16/12

O dono decidiu três ajustes e corrigiu o rumo: "nosso pedido inicial não foi focado em balanceio e sim em identidade das
build, elas serem perceptíveis e relevantes as escolhas dos talentos". Cada ajuste é julgado primeiro pela identidade, e o
equilíbrio só confere que nada ficou soberano nem inviável. A identidade inteira está em `docs/bichinho-talentos-v2-identidade.md`.

### 1. A Carapaça devolve a quem bateu, a 15% (`f13cd31`)

**A identidade:** "o dano do tanque vem do reflexo". A volta virou uma dose (`back`: a fração do que cada um pôs na casca que volta
para ele, onde estiver). A curva no 400 (a v2 com o Atirador novo e a trava; 6 lutas por par só com os pares do tanque, 600
rodadas do ciclo, 42 lutas e 42 rodadas por dose no `bichinho_habilidades.py`):

| Dose | O estouro pega (ciclo) | tanque > golpe | arcano > tanque | A Carapaça contra o golpe · o arcano contra ela | Soberanas no duelo | Placar · último em pé no ciclo · sem volta (a Carapaça) |
|---|---|---|---|---|---|---|
| 0 (em volta, raio 12, como estava) | 0,19 (vazio em 84%) | 75% | 81% | 73% · 72% | 0 | 0,99 · 1,47 · 1,74 |
| **0,15** | **1,96 (vazio em 7%)** | **77%** | **79%** | 79% · **65%** | **0** | 0,98 · 1,45 · 1,78 |
| 0,3 | 1,96 | 79% | 75% | 85% · 55% | 2 | 1,00 · 1,56 · 1,96 |
| 0,45 | 1,88 | 80% | 72% | 89% · 45% | 5 | 1,00 · 1,45 · 1,95 |
| (a rodada 3, a volta a 1,2) | 1,95 | — | — | 83–94% · 19–23% | 7 | — |

**Fica 0,15.** É a maior dose em que a Carapaça acerta de verdade, o triângulo fica na meta (65–80) e o contra dela ainda vale: o
arcano vence o tanque com a Carapaça em 65%. A 0,3 o tanque com a Carapaça passa a vencer o arcano, e a build perde o contra; a
0,45 ela é soberana. Nenhuma célula fica acima do dobro no placar em dose nenhuma; no último em pé sem volta, a Carapaça fica na
beira em toda dose, como antes (o intervalo cruza o 2). A segunda semente e a parte do reflexo no dano do tanque estão logo
abaixo. O texto: "quando acaba, devolve a cada um que bateu nela 15% do que ele pôs, onde ele estiver".

**As duas sementes com a dose 0,15** (o 400, 1.000 rodadas cada):

| Semente | Placar: golpe · arcano · tanque | A Carapaça: placar · último em pé no ciclo · sem volta | Acima do dobro (todas na beira) |
|---|---|---|---|
| 0 | 0,98 · 1,04 · 0,98 | 0,99 · 1,47 · 1,68 | sem volta: o tanque da sombra com a Carapaça 2,46 [1,82–3,10], o arcano da maré com o Leque 2,23, o tanque da brasa com a Carapaça 2,12 |
| 1 | 0,99 · 1,04 · 0,97 | 0,98 · 1,39 · 1,60 | sem volta: o arcano da folha com o Leque 2,20, o arcano da rocha com o Avatar 2,02 |

Nada acima do dobro no placar nem no último em pé do ciclo, nas duas sementes; no último em pé sem volta, nenhuma célula passa nas
duas sementes nem fica com o intervalo inteiro acima de 2 (a regra do D2). **Nenhuma soberana nova.**

### 2. A trava do grau III (`def7207`)

**A identidade:** "talento forte pede investimento" (o I7). O grau III em diante de um talento de outro galho pede 20 pontos no
galho dele (`petskills.rank_lock`, a peça "trava" da v2; a página pergunta no `pettalents.talent_reason`, com o que falta). Na
régua, o talento de fora para no II (com o nó que abre o III) e os pontos seguem para o próximo: o tanque do 400 leva as cinco
magias do híbrido no II (o Canalizar, o Foco, o Eco, a Fresta e a Vastidão), em vez do Canalizar e do Foco no V.

**A ablação de novo** (o 400; o nó sai e os 9 pontos vão para fora, agora o Vigor, a Casca, os Espinhos e a Provocação no II; 6
lutas por par, 60 rodadas pareadas):

| | Sem a trava (a rodada 3) | Com a trava |
|---|---|---|
| O golpe sem cada nó contra a gêmea (dos 10 nós) | 55–64% em 8 (o Vigor V no lugar) | 44–62%, a mediana 55% |
| O golpe sem o Certeiro contra o tanque (a gêmea) | 70% (37%) | 50% (26%) |
| O golpe sem o Ímpeto contra o tanque | 63% (35%) | 43% (29%) |
| O arcano sem cada nó contra a gêmea | 53–67% em 9 | 44–66% (o Foco 66%, a Vastidão 62%, o Transbordo 62%) |
| O tanque sem o Vigor | 0% | 1% (o Vigor é a identidade dele) |
| O ciclo (Δ da variante) | −0,06 a +0,06 | −0,07 a +0,08 (o Atirador −0,19) |

- **A trava encolhe o híbrido defensivo pela metade, mas ele segue competitivo no duelo**: com o Vigor, a Casca e os Espinhos
  no II, o golpe sem um nó de ataque vence o tanque em 43–51% (a gêmea, 26–29%) e empata com a gêmea (a mediana 55%). No ciclo
  ele empata (Δ ±0,04). É uma alternativa coerente (o V1): o golpe que troca um talento de dano por defesa vai melhor contra o
  tanque e igual no resto. Não é soberana: o triângulo fica na meta (abaixo).
- **O Foco segue armadilha no 400** (sem ele, 66% contra a gêmea e +0,08 no ciclo): é o I5 (o Foco apagado), em
  `docs/bichinho-talentos-v2-identidade.md`.

**O triângulo com os três ajustes** (8 lutas por par, semente 0), contra a v2 da rodada 3:

| Nível | A rodada 3 | Com os três ajustes | Acima de 90% (de 441 em cada lado) |
|---|---|---|---|
| 120 | 58 · 53 · 66 | 60 · 54 · 65 | 20 · 24 · 41 |
| 200 | 80 · 57 · 73 | 80 · 57 · 71 | 101 · 20 · 68 |
| 220 | 75 · 46 · 85 | 76 · 46 · 83 | 83 · 29 · 168 |
| 310 | 88 · 68 · 75 | **92** · 60 · 73 | **253** · 37 · 102 |
| 400 | 67 · 75 · 78 | **77 · 68** · 78 | 78 · 58 · 140 |
| 600 | 64 · 75 · 76 | **74 · 66** · 76 | 61 · 57 · 129 |

O 400 e o 600 seguem na meta (65–80), mas o golpe perdeu de 7 a 10 pontos nos dois lados (o tanque o vence mais, ele vence o
arcano menos), e o 310 passou de 92%. A causa é o ajuste do Atirador (abaixo). As células que passam da metade das outras por 75%
no um contra um são do arcano com o Avatar (de três a cinco por faixa, já antes) e, no 600, o golpe da maré com a Fúria e o tanque
da sombra com a Carapaça (23 a 25 de 42, na beira); nenhuma lidera dois campos.

### 3. O Atirador só com a escolha do alvo (`0341fc5`)

Saíram a posição na ponta do alcance, o recuo sem perder o ritmo e os 30% a menos colado; o texto da pedra diz o que ficou
("Escolhe o alvo: vai no mais frágil ao alcance, a vida, a guarda e os espinhos, e não cai na Provocação").

**Pela identidade ("o golpe de longe"), o ajuste custa.** Na rodada 3 os três efeitos não mexiam na arena (o A4). No duelo,
mexem. Medido no código de antes da decisão (a exportação de `3805ec0`, que tem os três), o 400, só os pares do golpe, 8 lutas:

| O Atirador | tanque > golpe | golpe > arcano | Distância ÷ alcance do golpe na arena |
|---|---|---|---|
| Os três efeitos (antes) | 67% | 75% | 0,82 |
| Só a posição (sem o recuo e sem os 30% colado) | 73% | 70% | — |
| **Só a escolha do alvo (agora)** | **72%** | **68%** | **0,77** |
| No código de agora, com a Carapaça e a trava (o triângulo de cima) | 77% | 68% | 0,77 |

- **O recuo que não perde o ritmo era o "atacante range" do golpe no duelo**: somado aos 30% colado que saíram junto, ele valia 6 pontos contra o tanque e 5
  contra o arcano. A posição na ponta do alcance vale pouco (1 a 2 pontos), e os 30% a menos colado eram contra o próprio golpe.
- **Na arena nada muda** (o placar do golpe 0,98–0,99, igual; os golpes que o tanque atrai, 41–42%, iguais): quem tirava os
  golpes do tanque era a escolha do alvo, que ficou.
- **Nada ficou soberano** (o 400 e o 600 na meta: 77 · 68 · 78 e 74 · 66 · 76; o placar e o último em pé sem célula confirmada
  acima do dobro, nas duas sementes e no 600). Mas o golpe perdeu 7 a 10 pontos nos dois lados do triângulo, e o 310 passou de
  92% contra o tanque.
- **A recomendação, pela identidade:** devolver ao Atirador o recuo que não perde o ritmo (a cara "de longe" no duelo), sem a
  posição e sem os 30% colado. É uma regra a mais do que o dono decidiu, então fica como decisão dele, com o número.

**O 600 com os três ajustes** (1.000 rodadas, semente 0): o placar 0,99 · 1,04 · 0,97; o último em pé no ciclo 0,56 · 1,16 ·
1,29; sem volta, só o tanque da brasa com a Carapaça passa do dobro (2,04 [1,49–2,59], na beira).

### O que entrou no código (16/12)

| Commit | O quê |
|---|---|
| `0341fc5` | O Atirador só com a escolha do alvo |
| `def7207` | A trava do grau III (`petskills.rank_lock`, `pettalents.talent_reason`), com dois testes |
| `f13cd31` | A Carapaça devolve 15% (`back`), com o texto e o teste |
| `4f863ca` | A régua da identidade (`scripts/bichinho_identidade.py`) |
| `e221c42` | A variante de teste do Foco no teto (o I5) |

Chave desligada em cada um: `test_pet` 268 passam, `bichinho_v2_igual` 0 campos diferentes e 13 de 13 lutas iguais (contra a
`39330a5`, a base do branch).
