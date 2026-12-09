# Os prêmios dos chefões: a Reunião, quem ajuda no covil e a Rainha (09/12/2026)

**Feito em 09/12/2026:** o dono aprovou as seis opções (A1, A2, A3, B2, C1 e C2): "nada me pareceu exagero".

O dono: "Quando alguém invoca covil e eu participo, ganho algo?"; "no evento dos 3 chefes achei pouca miscelânea que caiu,
podia trazer mais comidas raras, pó caiu pouco, remédio nem caiu, e precisa ver se a rainha também tá condizente com tempo
esperado pra derrotar/dificuldade vs os recursos totais". A régua: `scripts/bichinho_premios_chefoes.py` (lê o banco só para
ler); o tempo da Rainha, `scripts/bichinho_chefoes_arena.py --so rainha`.

## Resumo

- **A Reunião paga em números fixos, e as contas crescem em vezes.** O pó do baú (181 a 241) é 0,03 dia de pó para quem joga
  ativo e 1 a 4 dias para quem joga pouco; as moedas (3 a 5 mil), 2% de um dia do ativo. Não cai comida rara nem remédio.
- **Quem ajuda no covil só ganha fragmentos**, e para a maior parte não servem: 522 dos 1.443 fragmentos de ajuda desde 02/12
  são de relíquias que a conta não tem (em quatro das cinco contas que jogam pouco, todos).
- **A Rainha está certa no tempo e leve no prêmio.** As três contas mais fortes a derrubam em 2,6 h das 3 h (sozinha, a mais
  forte não). O caminho custa de 3 a 9 semanas de fragmentos para quem joga ativo e as doze relíquias, a vestida junto; o
  pó do prêmio (200) é um terço de um chamado do covil no melhor grau, e a relíquia dela sai em 10% das vitórias.
- **Nada novo:** as três correções ligam o que já existe (o pó do covil pelo grau, a comida rara que o chefão come, a
  garantia do épico, o remédio do boticário).

## O que existe hoje, com números

### A Reunião (os baús de 04/12 e 08/12)

| conta | pó do baú | dias de pó | moedas | dias de moedas | rara | remédio |
|---|---|---|---|---|---|---|
| 1 | 229 | 0,03 | 4.657 | 0,02 | 0 | 0 |
| 5 | 241 | 0,08 | 5.068 | 0,03 | 0 | 0 |
| 37 | 226 | 0,03 | 4.584 | 0,02 | 0 | 0 |
| 20 | 121 | 0,7 | 2.085 | 0,10 | 0 | 0 |
| 68 | 183 | 1,0 | 3.188 | 0,09 | 0 | 0 |
| 70 | 187 | 0,8 | 3.286 | 0,06 | 0 | 0 |
| 88 | 181 | 1,3 | 3.098 | 0,21 | 0 | 0 |
| 90 | 181 | 3,7 | 3.110 | 0,52 | 0 | 0 |

Por irmão que cai: 1.000 + 2.000 × a parte em moedas, 60 + 60 × a parte de pó, 60 de experiência, o bolo, a cápsula, a
pedra, 3 + 12 × a parte em fragmentos e um item; por Reunião, o ovo pela presença, o cristal e um lendário para uma conta. O
pó de hoje não sabe o nível de ninguém: o covil paga o pó pelo grau (`petlair.po`, o peso do elevar), e é dele que vem 77%
do pó do jogo.

A comida rara é o que o covil come (a rara do elemento do chefão, `petlair.rare_food`: 11 a 13 por chamado no grau de
quem joga ativo). Quem chama o covil tem pouca (a conta 37 tem 35, três chamados); quem não chama guarda centenas. O remédio
sai do boticário (2 por dia em cada cota, 600 moedas dobrando) e da Trilha (20%).

### Quem ajuda no covil (desde 02/12)

| conta | ajudas | parte média | fragmentos | sem a relíquia deles | pó da semana |
|---|---|---|---|---|---|
| 37 | 77 | 0,12 | 339 | 198 | 45.419 |
| 5 | 52 | 0,30 | 345 | 168 | 20.349 |
| 1 | 35 | 1,00 | 525 | 0 | 52.644 |
| 70 | 28 | 0,00 | 84 | 6 | 1.697 |
| 68 | 17 | 0,06 | 63 | 63 | 1.225 |
| 20 | 13 | 0,08 | 51 | 51 | 1.270 |
| 69 | 7 | 0,00 | 21 | 21 | 581 |
| 88 | 5 | 0,00 | 15 | 15 | 956 |

O ajudante ganha `3 + 12 × parte` fragmentos (no grau novo, ou nos 3 primeiros chamados do dia de quem chamou), e as levas
da defesa dele param enquanto o chefão está no lugar. Fora isso, nada.

### A Rainha

- **O tempo** (a régua de 08/12, os bichinhos de hoje): a mais forte sozinha, 5,9 h (não cai nas 3 h); as duas, 3,1 h; as
  três, 2,6 h; todas, 2,2 h. É o limiar que o dono pediu ("batalhar até o fim pra ficar no limiar").
- **O custo:** as doze relíquias na 5ª estrela (36.000 fragmentos de doze chefões, menos as estrelas que já tem; somem no
  chamado, a vestida também) e 20 de energia. No ritmo de agora: a conta 1 está a 2.400 fragmentos, a 37 a 3 semanas, a 5 a
  9; as que jogam pouco, a centenas de semanas (o fim de jogo é delas por desenho).
- **O prêmio de quem chama:** 200 de pó, 10 cristais (um terço dos 32 que entraram no jogo inteiro na semana), 750
  fragmentos dela, um lendário no teto, a pedra, o ovo lendário e 10% da relíquia lendária. A relíquia dela pede, em média,
  10 vitórias (de 30 a 90 semanas de fragmentos); os 750 fragmentos só servem depois dela.
- **Quem ajuda:** `150 × parte` fragmentos dela (sem a relíquia, só se guardam) e 5% da relíquia.

## O que os jogos do gênero ensinam

- **Quem ajuda ganha o prêmio do encontro, não uma sobra.** No Monster Hunter World, quem atende ao sinalizador de SOS leva
  as recompensas inteiras da missão ([SOS Flare](https://monsterhunterworld.wiki.fextralife.com/SOS+Flare)); nas raids do
  Pokémon GO, todos os participantes ganham os itens e a chance da captura, com bônus pelo dano e pelo time
  ([Raid Battle](https://pokemongo.fandom.com/wiki/Raid_Battle)). Ajudar precisa render em algo que todo mundo usa.
- **O prêmio fixo some quando a economia cresce em vezes.** O Path of Exile escala o saque pelo nível da área
  ([Item level](https://www.poewiki.net/wiki/Item_level)): o mesmo vale para o pó, que já segue o grau no covil.
- **O raro de chance baixa precisa de piso.** A garantia (a "pity") existe para o jogador não ficar dezenas de vitórias sem
  o item que dá sentido à atividade ([Gacha game, pity](https://en.wikipedia.org/wiki/Gacha_game)); o bichinho já tem a do
  épico (`petgear.pity`).

## A escada

1. **Ajustar um número:** subir o pó da Reunião (60 + 60 × parte) ou o da Rainha (200). Não basta: qualquer número fixo fica
   grande para quem joga pouco e pequeno para quem joga muito.
2. **Ligar o que existe (aqui parou):** o pó pelo grau do covil (`petlair.po`, no grau equivalente ao recorde da defesa,
   como o item já usa o recorde), a comida rara que o próprio chefão come (`petlair.rare_food`), a garantia do épico
   (`petgear.pity`) para a relíquia da Rainha e o remédio comum do boticário. Nenhum recurso, tela ou sistema novo.

## As opções

### A. A Reunião (a miscelânea)

| | hoje | A1: o pó pelo grau | A2: + a comida rara | A3: + o remédio |
|---|---|---|---|---|
| pó por Reunião, ativo (1, 5, 37) | 226 a 241 | 958 a 1.338 (0,1 a 0,5 dia) | igual | igual |
| pó por Reunião, quem joga pouco | 121 a 187 | 181 a 714 (1,3 a 4,4 dias) | igual | igual |
| comida rara | 0 | 0 | 12 a 36 (a de um chamado no grau, por irmão que cai: 3 chamados do covil do ativo) | igual |
| remédio | 0 | 0 | 0 | 1 comum por Reunião para quem esteve em alguma queda |

- **A1:** por irmão que cai, o maior entre o pó de hoje e `petlair.po(grau do recorde) × (0,5 + a parte)`. Soma ~3.800 de pó
  por semana no jogo inteiro (3% do pó que entra); o pó gira (saída/entrada 0,96), e o ralo é o elevar.
- **A2:** cada irmão que cai deixa a rara do elemento dele, a quantidade de um chamado do covil no grau da conta. A lore
  ajuda: o filho deixa a comida que a mãe dá a ele. Liga a Reunião ao covil: o ativo ganha três chamados, e quem joga pouco
  começa a ter o que dar de comer ao covil.
- **A3: passa pela trava da energia.** A auditoria: o remédio cura a saúde, e é a saúde que o energético cobra. As fontes
  hoje: o sono e o rancho (a energia), o guaraná (3 por dia, dobrando), o açaí (raro, do chefão e da pipeline), o boticário
  (2 remédios comuns e 2 fortes ou tônicos por dia) e a Trilha (20% de um remédio comum). Um por semana é 1/14 do que o
  boticário vende do comum; o guaraná continua em 3 por dia. Quem joga ativo já guarda remédio (a conta 37 tem 55), então a
  mudança é para quem joga pouco.

**Recomendação: A1 + A2, e A3 se o dono aprovar a auditoria.** A miscelânea fica a que o jogo já usa.

### B. Quem ajuda no covil (e na Rainha)

| | hoje | B1: mais fragmentos | B2: o pó do grau pela parte, com piso |
|---|---|---|---|
| o que ganha | 3 + 12 × parte fragmentos | 6 + 24 × parte fragmentos | os fragmentos de hoje + `petlair.po(grau) × (0,1 + 0,4 × parte)` |
| a conta 37 (77 ajudas) | 339 fragmentos | ~680 fragmentos | + 2.180 de pó (+5% da semana dela) |
| a conta 70 (28 ajudas, parte 0) | 84 fragmentos, inúteis | 168, inúteis | + 544 de pó (+32%) |
| o pó a mais no jogo | — | — | 8.620 por semana (6,9% do que entra) |

- **B1** não resolve: quem joga pouco não tem a relíquia.
- **B2** usa o mesmo portão dos fragmentos (o grau novo, ou os 3 primeiros chamados do dia de quem chamou): ajudar o dia
  inteiro não vira fazenda. O piso (0,1 de um chamado) paga estar lá, com as levas paradas; a parte paga bater. Na Rainha, o
  mesmo, com o grau do nível dela (`QUEEN_LEVEL`).

**Recomendação: B2.**

### C. A Rainha

| | hoje | C1: o pó de um dia | C2: a relíquia com garantia |
|---|---|---|---|
| pó de quem chama | 200 (1/3 de um chamado) | `10 × petlair.po(melhor grau)`: 4.360 a 6.010 (perto de 1 dia de pó do ativo) | igual |
| a relíquia lendária | 10% (10 vitórias em média) | igual | 10%, garantida na 3ª vitória sem ela (`petgear.pity`) |
| o tempo da luta | 2,6 h para as três mais fortes | igual | igual |

A dificuldade fica: está no limiar que o dono pediu, e o custo de chegar a ela (3 a 9 semanas de fragmentos e as doze
relíquias) é o que faz o prêmio grande (o ovo lendário, o lendário e os cristais) caber. O que não cabe é o pó, que ficou no
número de antes do covil crescer, e a relíquia dela a dezenas de semanas.

**Recomendação: C1 + C2.**

## As etapas (cada uma num commit)

1. A Reunião: o pó pelo grau e a rara de cada irmão (`petreunion._pay`), o manual e o baú (a página já mostra `mats` e
   `items`).
2. O remédio da Reunião, se aprovado (`_crown`, pela presença).
3. Quem ajuda no covil e na Rainha: o pó (`petdefense.collect_boss`, os dois ramos de quem ajudou).
4. A Rainha: o pó e a garantia da relíquia (`petlair.settle_queen`, `queen_relic`).

Cada uma com teste em `tests/test_pet.py` (o comportamento: o pó cresce com o grau, quem ajuda sem dano recebe o piso, a
garantia sai na 3ª), a régua de antes e depois, o mapa, o manual e o contrato.

## Os riscos

- **O pó:** A1 e B2 somadas põem ~12.400 por semana a mais (10% do que entra; a Rainha é rara). O ralo é o elevar, que já gasta 86% do pó e
  cresce com o item. Conferir em uma semana com `scripts/bichinho_fluxo.py --res po`.
- **A comida rara acelera o covil do ativo** em três chamados por semana (~3% dos chamados de hoje). O covil já se limita
  pela hora do chefão e pela beira dos graus.
- **Quem chama ajudado:** com o pó para quem ajuda, as contas fortes ajudando umas às outras rendem mais. O portão dos 3
  chamados do dia segura.

## O que o dono decide

1. A Reunião: A1 + A2 (recomendado), só A1, ou nenhum.
2. O remédio na Reunião (A3): passa pela trava da energia (a auditoria acima).
3. Quem ajuda: B2 (recomendado), B1 ou nenhum.
4. A Rainha: C1 + C2 (recomendado), só um deles, ou nenhum.
