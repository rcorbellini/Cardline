# Talentos v2: o arcano contra os chefões (21/12/2026)

> O pedido (o dono, 21/12/2026): com a v2 ligada, "acertar o arcano da v2 contra chefão, sem mexer nos chefões", e depois
> devolver a tensão da Reunião pela vida dos irmãos. A medida mostrou que a maior parte do arcano "a mais" era da régua, e que
> no bichinho de verdade a v2 não deixa o arcano mais forte contra os chefões do nível 220 para cima: quem sobe é o golpe, pela
> Fúria. Por isso **o arcano não mudou**: a régua foi corrigida, o fator da v2 na faixa da dificuldade (`V2_K`) foi medido de
> novo e a vida da Reunião subiu com a garra da v2. O que fazer com os alvos que sobram é do dono (o fim deste documento).
> A régua: `scripts/bichinho_v2_arcano_chefoes.py` (a docstring diz cada parte).

## O resumo

- **Dois erros da régua** inflavam o arcano da v2 nos chefões. (1) Ligar a v2 punha a ocasião na rede, e o `arena_balance.make`
  sorteava as ligações e as sementes dos itens com a mesma sorte: cada bichinho da régua ganhava outros itens. O "só a peça das
  habilidades" da ficha dos chefões (o arcano +24%, o golpe −6%) era isso. (2) O kit da régua com o Brilho levava o Brilho
  inteiro por cima do Canalizar, que já o tem (na conversão de verdade, os graus do Brilho vão para o Canalizar).
- **Com a régua corrigida**, o arcano da régua dos alvos sobe +28% com a v2 (era +59%), e o golpe cai 11% (a faixa do crítico).
  Ainda furam seis alvos de identidade em cinco chefões (eram treze em seis): o Kraken volta aos doze.
- **O bichinho de verdade** (a árvore de cada nível, `petskills.tree_kit`): o arcano contra os chefões sobe no 60 e no 120 e
  fica igual no 220 e no 400 (×0,96 e ×0,93); o golpe sobe ×1,8 e ×2,0 no 220 e no 400, quase todo pela Fúria. No 400, o Kraken e
  a Sombra (contra o golpe) viram do golpe. A régua dos alvos (o kit de seis talentos do nível 60, com a regra de antes) não
  é nenhum bichinho da v2: o arcano dela tem o poder dos talentos em 8,45, e o de verdade no nível 60, 3,94.
- **A alavanca que faria a régua passar** (a potência do poder dos talentos no perfil dos chefões, 0,65 → 0,50) deixaria o arcano
  de verdade com 0,68 e 0,62 do de antes no 220 e no 400. Três dos quatro bichinhos do 400 de hoje são arcanos. Não recomendo.
- **A terça de 08/12 refeita** caía de 92,0% para 84,7% da noite, e toda a diferença é da garra da v2 (nem o arcano, nem as
  habilidades: a rodada guardada tem a ficha de 08/12). Com a vida da Reunião × 1,086 com a garra da v2 (`HP_GARRA_V2`), 91,5%.

## O que existe hoje

A v2 ligada (`petskills.PUBLISHED`): as faixas pessoais, as fusões (o Canalizar com o Brilho dentro, `FUSED["canalizar"] =
{"splash": 1.75, "dmg": .8}`, que é 1,35 × 1,3), as pedras-chave, a trava do grau III, a garra da v2 e as nove habilidades. O
agente dos chefões mediu (o commit `2b63684`): o arcano sozinho no Kraken 2.761 → 4.391, treze alvos de identidade caindo em seis
chefões e o `V2_K` de 1,13 a 1,49.

## A medida

### A régua corrigida (`scripts/arena_balance.make`)

As ligações das populações que entraram depois (`petbrain.LATE`, a ocasião) sorteiam à parte, e os talentos que saíram viram o
que os absorveu (`pettalents.current`), só com a v2. Com a chave desligada, o `make` é o mesmo de antes (a `LATE` é vazia).

O bichinho da régua no Kraken (a ficha, a v2 inteira): antes da correção, o golpe tinha outros itens (o dano 195 → 163, o
crítico a mais 0,5 → 0,8); depois, só muda o que é da v2 (o crítico do golpe 0,47 → 0,42, a faixa; o poder do arcano 118 → 129 e
a garra 1,09 → 1,20).

### A régua dos alvos (o kit do nível 60, o evento, 32 sementes)

A razão golpe ÷ arcano, o arcano sozinho e o trio:

| Chefão | sem a v2 | a v2 | a v2 com o perfil dos chefões em 0,50 | o alvo |
|---|---|---|---|---|
| Gosmatriz | 0,38 · 5.318 · 6.434 | 0,24 · 6.845 · 8.020 | 0,33 · 4.970 · 5.574 | ≤ 0,80 |
| Sapo-rei | 0,74 · 4.636 · 13.627 | **0,51** · 6.024 · 15.449 | 0,72 · 4.247 · 12.408 | 0,70 a 1,30 |
| Mamute | 0,81 · 3.696 · 7.847 | 0,55 · 4.865 · 9.002 | 0,79 · 3.372 · 7.131 | — |
| Escorpião | 1,26 · 3.527 · 8.917 | **0,80** · 4.925 · 9.837 | 1,24 · 3.189 · 7.997 | ≥ 0,80 |
| Grifo | 3,13 · 7.740 · 40.148 | 2,21 · 9.793 · 40.373 | 3,05 · 7.110 · 36.330 | ≥ 1,80 |
| Devorador | 3,36 · 5.430 · 26.811 | 2,38 · 6.909 · 27.063 | 3,28 · 5.016 · 24.754 | ≥ 1,80 |
| Dragão | 2,62 · 6.762 · 45.318 | **1,83** · 8.601 · 48.170 | 2,52 · 6.245 · 41.484 | ≥ 1,80 |
| Kraken | 0,45 · 2.753 · 4.875 | 0,33 · 3.483 · 5.705 | 0,45 · 2.529 · 4.500 | ≤ 0,80 |
| Ent | 0,82 · 5.165 · 9.448 | **0,58** · 6.665 · 10.708 | 0,81 · 4.746 · 8.628 | 0,70 a 1,30 |
| Ave | 3,15 · 6.164 · 36.342 | 2,21 · 7.830 · 38.684 | 3,05 · 5.685 · 33.088 | ≥ 1,80 |
| Sombra | 0,41 · 4.318 · 7.875 | 0,30 · 5.486 · 8.875 | 0,41 · 3.983 · 7.349 | ≤ 0,80 |
| Golem | 0,69 · 2.859 · 6.227 | **0,44** · 4.010 · 7.650 | 0,68 · 2.590 · 5.680 | ≥ 0,50 |

O arcano com a v2 × 1,28 (a mediana; 1,27 a 1,40), o golpe × 0,89. Com o perfil em 0,50, o arcano × 0,92 e a razão volta à de
antes em todos. A fusão menor (o Canalizar com 1,55, 16 sementes) deixa o arcano × 1,09 e ainda fura o Sapo-rei (0,59), o Ent
(0,68) e o Golem (0,54); com 1,35 (sem o Brilho), × 0,90.

### O peso de cada peça e o bichinho de verdade

A árvore de verdade de cada nível (sem a v2, `arena_balance.tree_kit`; com ela, `petskills.tree_kit`), o evento nivelado, cada
build sozinha (16 sementes no 60 e no 120, 8 no 220 e no 400). O quanto o arcano e o golpe mudam com a v2 (a mediana dos doze):

| Nível | o arcano | o golpe | o golpe sem as habilidades | o arcano com o perfil em 0,50 |
|---|---|---|---|---|
| 60 | × 1,30 | × 1,46 | × 1,00 | × 1,02 |
| 120 | × 1,42 | × 1,27 | × 0,80 | × 1,01 |
| 220 | × 0,96 | × 1,79 | — | × 0,68 |
| 400 | × 0,93 | × 1,97 | × 1,06 | × 0,62 |

- O poder dos talentos do arcano (o `m["splash"]` do kit): no 60, 3,05 → 3,94 com a v2; no 120, 6,34 → 6,55; no 400, 10,46 →
  10,40. A fusão só adianta o Brilho de quem ainda não o tinha: do 120 em diante, os pontos que sobram vão para os outros
  talentos, e o poder fica onde estava. O kit de seis talentos da régua tem 5,80 sem a v2 e 8,45 com ela (o Canalizar repetido
  soma inteiro, a regra de antes da árvore).
- No 120, a razão vai a favor do jeito de cada um: o arcano sobe nos de casca e contra o golpe (o Kraken 0,82 → 0,65, o Golem
  2,30 → 1,83) e o golpe nos frágeis (o Grifo 3,18 → 3,72, o Dragão 2,57 → 3,21).
- No 400, o golpe passa na frente em todos: o Kraken 0,93 → 1,65, a Sombra 0,73 → 3,03. Sem as habilidades, o golpe × 1,06: é
  a Fúria, que contra um chefão sozinho sai a cada recarga (os cinco acertos no mesmo alvo vêm sempre). O Leque do arcano não abre contra um chefão sozinho
  (`petskills.FIELDS`), então a habilidade do arcano não pesa no evento.
- Os alvos, com os bichinhos da régua trocados pelos da árvore no nível 120 (o evento, a Reunião e a fúria, 8 sementes): **71 de
  100 sem a v2, 75 com ela**. Os alvos foram escritos para o kit da régua: com o bichinho de verdade, eles já não passam sem a v2.

### A faixa da dificuldade (`V2_K`, 256 sementes)

O trio com a v2 ÷ sem ela, com a régua corrigida: a Gosmatriz 1,208, o Golem 1,212, o Kraken 1,169, o Mamute 1,144, o Sapo-rei
1,133, a Sombra 1,132, o Ent 1,131, o Escorpião 1,110, a Ave 1,085, o Dragão 1,028, o Devorador 1,025 e o Grifo 1,015 (eram de
1,126 a 1,486). Com 8 sementes, a Gosmatriz fica na beira de baixo (o trio 7.699, o limite 7.859; com 256, 8.045): sem a v2 ela
já ficava a 0,87 do centro da faixa.

### A terça de 08/12 refeita (`noite`, em % das rodadas de verdade)

| | a noite |
|---|---|
| sem a v2 | 92,0% |
| a v2 | 84,7% |
| a v2 sem a garra da v2 | 92,0% |
| a v2 sem as fusões, as habilidades, as faixas ou as pedras | 84,7% |
| a v2 com a vida × 1,086 (`HP_GARRA_V2`) | **91,5%** |
| sem a v2, com `HP_GARRA_V2` no código | 92,0% (a vida só sobe com a garra da v2) |

O alvo da trava (94% a 104%) já ficava fora sem a v2 (as três falhas conhecidas desde 15/12); a terça volta ao 91,5% do pacote 1.

### A conferência (`bichinho_chefoes_habilidades.py --conferir`, 8 sementes)

| | os alvos |
|---|---|
| sem a v2 | 149 de 153 (as quatro de antes) |
| a v2, a régua de antes, sem o `V2_K` (o agente dos chefões) | 128 de 153 |
| a v2, a régua de antes, com o `V2_K` de antes | 137 de 153 |
| a v2, a régua corrigida, o `V2_K` novo e a vida da Reunião | 143 de 153 |

As dez que ficam: as três da terça (91,5, abaixo de 94, como antes da v2), o roubo do Devorador (de antes da v2), a faixa da
Gosmatriz com 8 sementes, e cinco chefões do jeito, na régua do kit do nível 60: o Sapo-rei (0,51), o Ent (0,56), o Golem
(0,43), o Escorpião (a razão 0,79 e a carapaça `ga:defesa` 20,5) e o Dragão (1,68).

### A arena (`bichinho_equilibrio.py matriz --v2 --habilidades --niveis 220,400 --so-triangulo`, 16 lutas)

Nada do jogo mudou na arena. A régua corrigida muda os bichinhos da medida (os itens voltam aos de sem a v2), e o triângulo fica
no ruído (±2): tanque > golpe · golpe > arcano · arcano > tanque, no 220 75,5 · 34,3 · 90,2 → 75,3 · 33,7 · 90,6; no 400 70,0 ·
62,8 · 80,7 → 69,3 · 63,8 · 81,5.

## O que os jogos do gênero ensinam

As referências são as que a v2 já cita (`petskills.SKILLS`, o `ref` de cada habilidade; `docs/bichinho-talentos-v2.md`); esta
rodada não pesquisou fonte nova.

- **O chefão é o alvo único, e a área não se corta nele.** O Path of Exile (a origem do Meteoro e do Avatar daqui) dá ao chefão o
  que a área não pega, em vez de diminuir o dano em área contra ele. Aqui já é assim: o Leque não abre contra um chefão sozinho,
  e o Meteoro e o Avatar pegam as crias e os irmãos (`petskills.FIELDS`).
- **A habilidade de modo que fica ligada contra um alvo só vira a melhor do chefão.** A Fúria vem do Frenzy (Diablo II) e do
  Enrage e do Recklessness (World of Warcraft), que se seguram pela recarga e pela duração. A daqui tem recarga de 10 s e dura 6
  s, e pede cinco acertos seguidos no mesmo alvo: contra um chefão sozinho, a sequência vem sempre, e ela sai a cada recarga.

## A escada

1. **Ajustar um número.** O número que faria a régua passar (a potência do poder no perfil dos chefões, ou o tamanho da fusão)
   corrige o arcano de uma régua que não é a v2 e tira do arcano de verdade no 220 e no 400. Parou antes: o problema era de
   medida. O que é número e vale: a vida da Reunião com a garra da v2 (o dono decidiu) e o `V2_K` medido de novo.
2. **Ligar, recontextualizar, estender, criar:** nada.

## As opções (para o dono)

| | o que muda | os alvos | o arcano de verdade contra os chefões |
|---|---|---|---|
| **A (recomendada): não mexer no arcano**; os alvos passam para o bichinho da v2 (o agente dos chefões refaz a régua dos alvos com a árvore do nível 60 ou 120 e confere o jeito de cada um) | nada no jogo além do que entrou | os cinco de hoje ficam abertos até a régua nova | × 1,30 no 60 · × 1,42 no 120 · × 0,96 no 220 · × 0,93 no 400 |
| B: a potência do poder no perfil dos chefões e do covil, 0,65 → 0,50, só com a v2 | um número do perfil `chefoes` (`petfighter`), a arena igual | 12 de 12 no jeito, na régua de hoje | × 1,02 · × 1,01 · × 0,68 · × 0,62 |
| C: a fusão menor (o Canalizar com 1,40 em vez de 1,75) | a arena, o muro e a defesa mudam; o triângulo a medir de novo | ainda fura o Sapo-rei e o Ent com 1,55 | menor em todo lugar |

E, à parte: **a Fúria no chefão.** É o que a v2 muda de verdade nos chefões do 220 para cima (o golpe × 1,8 e × 2,0, o Kraken e a
Sombra viram do golpe). Uma opção do menor movimento é a ocasião dela nos chefões (`petskills.FIELDS["furia"]["chefoes"]`, hoje "Igual"):
uma sequência maior contra o chefão sozinho, ou a cria contando para quebrar a sequência. Não está medida: é a próxima
rodada, se o dono quiser, com o agente dos chefões.

## As etapas (cada uma num commit)

1. A régua corrigida (`arena_balance.make`), a régua desta rodada (`scripts/bichinho_v2_arcano_chefoes.py`) e o teste.
2. O `V2_K` medido de novo com a régua corrigida.
3. A vida da Reunião com a garra da v2 (`petreunion.HP_GARRA_V2`).

## Os riscos

- A régua dos alvos de hoje não mede a v2. Enquanto ela não mudar, o teste dos alvos falha nos cinco chefões, e qualquer mudança
  nos chefões perde a régua do jeito.
- A Reunião fica 8,6% mais dura para todos, e não só para quem tem a garra a mais: é a trava do dono, pela noite inteira.
- O covil e a Rainha não mudam (a vida deles não é a do `HP_UNIT`).
