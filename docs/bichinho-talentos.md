# Os talentos que acabam: a build some com o nível (25/11/2026)

O dono: "conforme vai upando e pegando 3 lvl em talento da sua build, vai acabando as opções e te obrigando a pegar as
outras; depois de bastante lvl todo mundo fica meio que igual. As escolhas únicas amenizam isso, mas ainda tem um
sentimento não muito legal com os talentos." Ele trouxe uma ideia (a árvore no estilo do Diablo 2) e pediu ao menos uma
proposta independente dela.

A régua: `uv run python scripts/bichinho_talentos.py [--regra aprofundar] [--arena]`. O modelo é quem escolhe sempre pela
build dele, com a oferta de verdade (`petpower.offer`), a média de 40 sementes, a maré e nada de refazer. Os itens, o treino
e a personalidade ficam de fora. A arena usa 60 lutas, nas mesmas forças e sem itens.

## Resumo

- **O problema é real e tem data:** a build se esgota entre os níveis 90 e 120. Daí em diante a oferta só traz talentos de
  fora, e no 285 todo bichinho tem os 57 níveis de talento: são iguais. Os talentos de dois arquétipos se separam até o 120
  e voltam a zero no 300.
- **O achado que muda a conversa:** a mistura forçada é **mais forte** que a build pura. No 240, o bichinho de hoje (com os
  talentos de fora) vence o mesmo arquétipo só com os da build em 85% (golpe) a 100% (tanque e arcano) das lutas. O tanque
  puro não tem dano. Ou seja, o "obrigado a pegar" também é o que segura o triângulo.
- **Por isso, encher uma build só (a árvore do D2 ou "subir além do III") quebra a arena:** o golpe puro vence o tanque puro
  em 98% e o arcano puro em 100%.
- **A recomendação** (o degrau "estender"): o eco das escolhas únicas. Do nível 70 em diante, a cada dez níveis, uma das
  escolhas que ele já fez sobe para II e depois III, com a conta que já existe (`RANK_K`). A identidade passa a crescer
  com o nível, sem talento, recurso nem tela nova. Antes de ir ao ar, o peso do II e do III precisa de uma calibragem.

## O que existe hoje, com números

- O talento vem a cada 5 níveis, numa oferta de 3 (o do elemento e mais dois), e sobe até o III (o II rende 60% e o III,
  40%; `petpower.RANK_K`).
- **O tamanho de cada build:** o golpe tem 7 talentos (21 níveis), o tanque 6 (18) e o arcano 5, mais o do elemento (18).
  São 57 níveis de talento no total.
- A escolha única vem a cada 10 níveis, até o 60 (seis, com três caminhos cada). Do 60 em diante não há mais escolha única.
- **No banco (só para ler):** o bichinho nível 239 tem 47 talentos, os 21 de golpe e mais 26 de fora (15 de arcano e 11 de
  tanque).
- **No muro:** os talentos e as escolhas, juntos, valem 16 níveis de 2.874 (`bichinho_muro.py --variantes sem_talentos`).
  Na defesa quase não pesam: quem pesa é o item. **O sentimento é de identidade e de arena, não de força na defesa.**

**Os talentos de quem escolhe pela build (hoje):**

| Nível | Tanque (da build / de fora) | Golpe | Arcano |
|---|---|---|---|
| 60 | 7,6 / 4,4 | 8,4 / 3,6 | 8,7 / 3,3 |
| 120 | 14,6 / 9,4 | 16,7 / 7,3 | 15,2 / 8,8 |
| 180 | 17,5 / 18,5 | 20,4 / 15,6 | 17,7 / 18,3 |
| 240 | 17,9 / 30,1 | 21,0 / 27,0 | 18,0 / 30,0 |
| 300 | 18 / 39 | 21 / 36 | 18 / 39 |

Todo talento de fora é forçado: a oferta não tinha nenhum da build.

**A distância entre os arquétipos** (a soma do |log| das razões dos mods; 0 quer dizer iguais):

| Nível | Só os talentos (tan×gol · tan×arc · gol×arc) | Com as escolhas únicas |
|---|---|---|
| 60 | 4,1 · 4,0 · 4,6 | 30 · 36 · 13 |
| 120 | 6,1 · 6,1 · 7,7 | 32 · 38 · 16 |
| 240 | 2,9 · 2,7 · 3,7 | 29 · 34 · 12 |
| 300 | **0 · 0 · 0** | 26 · 32 · 8 |

As escolhas únicas são o que ainda separa as builds, e o dono acertou nisso. Mesmo assim, a distância entre o golpe e o
arcano cai de 16 para 8.

## O que os jogos do gênero ensinam

- **O Diablo 2 (as sinergias da 1.10)** deu o resultado que se esperava: todos os pontos numa árvore só, um personagem de
  uma dimensão e os "one point wonders" (um ponto só, de passagem). Quem jogou propôs como conserto o teto por habilidade
  ou um bônus da árvore inteira por ponto investido, no lugar da sinergia de cada habilidade.
  [Diablo Wiki: Synergy](https://diablo2.diablowiki.net/Synergy) ·
  [Crítica das árvores do D2 (RPG Codex)](https://mail.rpgcodex.net/forums/threads/a-critique-of-diablo-2-style-skills-trees.151048) ·
  [Blizzard: as sinergias precisam de teto](https://us.forums.blizzard.com/en/d2r/t/skill-synergies-need-a-hard-points-cap/105198) ·
  [GamesBeat: limitar as escolhas deixou o D2 mais divertido](https://gamesbeat.com/branching-out-how-limiting-skill-choices-made-diablo-2-more-fun/)
- **O Last Epoch** escolhe a especialização e deixa entrar só até a metade das outras árvores: a mistura existe, mas tem
  teto. [Maxroll: passives](https://maxroll.gg/last-epoch/resources/passives-and-skills) ·
  [Icy Veins: os pontos passivos](https://www.icy-veins.com/last-epoch/passive-points)
- **A lição para o bichinho:** com a regra certa, o jogador mistura. A identidade vem de poucas escolhas grandes que não
  voltam (o keystone, a especialização), e não de muitos pontos pequenos.

## A escada

1. **Ajustar um número** (o `TALENT_RANKS` maior, só na build). Foi medido e quebra: o golpe puro vence o tanque puro em
   98% e o arcano puro em 100% no 240. O tanque puro perde do tanque de hoje em 100% das lutas. Não serve sozinho.
2. **Ligar** (quando a oferta não tem nada da build, uma opção "o nível vira treino na força da build", que existe hoje como
   "+2 em tudo" em `pet._settle`). Serve para tirar o "obrigado", mas não devolve a identidade. É a opção B.
3. **Recontextualizar:** a escolha única é a peça que já dá identidade. Ela continua depois do 60, aprofundando o que ele
   escolheu.
4. **Estender:** o eco das escolhas cabe na conta que já existe (`petpower.mods` já trata a mesma chave repetida como II e
   III). **A recomendação para aqui.**
5. **Criar** (a árvore): só entra se 1 a 4 não servirem, e 4 serve.

## As opções

### A. O eco das escolhas únicas (a recomendação)

- **A regra:** do nível 70 ao 180, a cada 10 níveis, a escolha única volta como "aprofundar": uma das seis que ele já fez
  sobe um nível (até o III). São 12 aprofundamentos. Quem escolhe é sempre o dono, como hoje.
- **O que se reaproveita:** os `PATHS` (sem caminho novo), o `RANK_K` e o `mods` (a chave repetida já rende o II e o III),
  o `due_paths`, a tela da escolha e o `lean`.
- **O que muda no código:** `state["paths"]` passa a guardar o nível, e a escolha nova é "qual aprofundar".
- **O pilar:** a personalidade (é a decisão que marca quem ele é). Também ajuda o fim do jogo, do 90 em diante, que é a
  maior parte da vida e o trecho com menos coisa nova (`docs/bichinho-fases.md`).

**Antes e depois** (no II e no III, com o `RANK_K` de hoje, 0,6 e 0,4):

| Nível | A distância hoje (tan×gol · tan×arc · gol×arc) | Com o eco |
|---|---|---|
| 120 | 32 · 38 · 16 | 48 · 58 · 21 |
| 240 | 29 · 35 · 12 | 55 · 66 · 20 |
| 300 | 26 · 32 · 8 | 52 · 63 · 17 |

| Arena, nível 240 | Hoje | Com o eco (0,6 / 0,4) |
|---|---|---|
| Tanque contra golpe | 53% | **97%** |
| Tanque contra arcano | 63% | 65% |
| Golpe contra arcano | 57% | 40% |
| Contra o mesmo arquétipo de hoje | — | tanque 100%, golpe 83%, arcano 97% |

**O risco medido:** com o peso de hoje, o tanque passa a dominar. A Montanha e o Colosso no III somam muita vida, guarda e
espinhos. A calibragem antes de ir ao ar é um número só: o II e o III da escolha rendem menos que os do talento (algo
como 0,3 e 0,2), ou a vida e a guarda das escolhas de tanque não dobram. Essa calibragem passa pela validação forte (a
bateria da arena, o muro e a tabela).

### B. Nunca mais "obrigado" (ligar)

- **A regra:** a oferta sempre traz um da build enquanto existir, e quando a build está toda no III, uma das três opções
  vira "o treino da build" (as forças do arquétipo, no lugar do "+2 em tudo" que o `_settle` já dá quando não há o que
  aprender). Pegar um talento de fora vira escolha, e não obrigação.
- **O ganho:** acaba com o "obrigado" de uma vez.
- **O custo:** a medida diz que o de fora é o mais forte (85% a 100%), então o treino precisa render tanto quanto ele para
  não virar armadilha. A identidade não volta: quem escolhe bem continua misturando.
- **Uso:** sozinha resolve pouco. Junto com a A, é um complemento barato.

### C. A árvore do dono (a análise crítica)

**O que ela acerta:**
- "Investir em X fortalece o que já investi": o sentimento de construir.
- Muitos níveis em cada talento: aprofundar e não só alargar, que é a decisão de 12/11/2026.
- A ligação com o elemento e com a rede.

**O que a medida e a pesquisa dizem contra:**
1. **A sinergia empurra para uma árvore só, e uma árvore só quebra o triângulo aqui.** O tanque puro perde 100% e o golpe
   puro ganha de todos. No D2 deu o mesmo resultado: um personagem de uma dimensão.
2. **A camada que ela enriquece quase não pesa:** os talentos valem 16 de 2.874 níveis no muro. Para a árvore valer o
   esforço, os talentos precisam pesar mais, e isso mexe no item, no muro e na arena de uma vez.
3. **O custo de equilibrar** são 3 árvores com "muitas opções" (de 30 a 45 talentos novos, contra os 18 de hoje) e uma
   matriz de sinergias. É o degrau "criar" em cheio, contra o pedido de 18/11.
4. **O refazer é caro** (trava do dono): numa árvore com sinergia, o erro custa mais, e a pressão para baratear o refazer
   volta.
5. **"Sinergia com a rede":** a rede já escolhe o talento do teimoso (`petpower.preferred`). O resto seria mais uma regra
   escondida.

**O que dá para aproveitar sem a árvore:** o bônus da árvore inteira por ponto, que é o conserto que os jogadores do D2
propuseram. É um efeito pequeno por talento da build, somado pelo `lean`. Ele cabe no `mods` como uma linha, e eu só o
mediria depois da A.

## As etapas (se a A for aprovada)

1. **A régua no repositório** (`scripts/bichinho_talentos.py`, feita) e a medida com o eco em pesos menores, até o
   triângulo do 240 ficar entre 40% e 60%.
2. **A regra e a tela:** a escolha que aprofunda, a migração do `paths` para guardar o nível (sem perder o que existe) e
   o texto da Ficha (`rank_effect`). Os testes vão no `test_pet.py`, junto com o mapa e as decisões.
3. **(Opcional) A B,** se depois da A ainda aparecer o "obrigado".

## O que o dono decide

1. **A, B, A+B ou a árvore** (a recomendação: A, com a B depois se precisar).
2. **Até que nível o eco vai** (a recomendação: do 70 ao 180, um por década, 12 no total).
3. **Se o II e o III da escolha podem render menos que os do talento** (a calibragem que segura o tanque).
