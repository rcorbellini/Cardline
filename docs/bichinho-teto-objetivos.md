# O teto de nível e os objetivos, no lugar do reset (proposta, 19/11/2026)

A ideia é do dono: "no lugar desse reset, algo mais como Pokémon GO: objetivos diários, semanais e da temporada, mas
nada reseta; o que segura é um teto de nível. Atingido o teto, ele seguraria os itens (o teto do item amarrado ao teto
de nível) e, por consequência, os níveis dos mapas, porque ia ficar mais difícil de passar".

## O resumo

A corrente que o dono descreveu já está quase toda no código:
- **O teto do item já é pelo nível:** `petgear.cap` = 5 × o nível do bichinho (desligado sem data desde 18/11).
- **O muro já anda pelo item:** o item manda no muro (sem itens, o muro do administrador cai de 1.248 para 70). Item
  segurado, muro segurado.

O que falta é só o primeiro elo, **o teto de nível da temporada**, e a trilha de objetivos que dá o que fazer no teto.
A recomendação (A): o teto sobe a cada temporada; a experiência acima dele não se perde (vira ponto da trilha); a trilha
junta numa tela os objetivos do dia, da semana e da temporada, pagos com os recursos que já existem, e o cristal de
memória entra no fim da trilha. Nada zera, e saem duas peças: o reset da defesa e a essência.

## O que existe hoje

| Peça | O que faz | Para a proposta |
|---|---|---|
| O teto do item (`petgear.cap`, `CAP_K` = 5) | o item nasce no máximo em 5 × o nível | é o segundo elo; só ligar |
| A temporada (`petdefense.SEASON1`, 28 dias) | zerava a defesa e dava a essência | adiada sem data; sai |
| O caminho (`pet._road`, 6 marcos) | os próximos níveis que trazem algo | vira a faixa "temporada" da trilha |
| A liga da semana (`petleague`) | pontos da arena, prêmio na segunda | vira um objetivo semanal |
| O prêmio semanal do covil (`petlair`) | a primeira vitória da semana em cada grau | vira um objetivo semanal |
| Os limites do dia (lutas, guaraná, tentativas) | ritmo diário | os objetivos diários usam essas ações |
| Os marcos do Monstrodex (`petdex`) | 25, 50, 75 e 100% | ficam como estão (são da conta, não da temporada) |

**Os números de hoje** (19/11, banco só leitura):

| Bichinho | Nível | Itens vestidos | Muro |
|---|---|---|---|
| #12 (administrador) | 106 | 400 a 1.240 | 1.390 |
| #72 | 83 | 170 a 1.020 (elevados) | — |
| #14 | 80 | 450 a 690 | — |
| #90 | 41 | 100 a 510 | — |

O ritmo: de 11 a 28 níveis por dia (`docs/bichinho-fases.md`).

## O que o Pokémon GO ensina

- **O teto de nível segura a corrida:** o teto foi o 40 por anos, depois o 50 (2020) e o 80 (outubro de 2025). Do 41 ao
  50, cada nível pedia a experiência **e** tarefas (vencer 30 reides, subir um lendário 20 vezes); em 2025 as tarefas
  saíram do 41 ao 50 e ficaram só do 71 ao 80
  ([o anúncio](https://pokemongo.com/en/news/pgo-leveling-update-details-2025),
  [Bulbapedia](https://bulbapedia.bulbagarden.net/wiki/Trainer_level)).
- **A trilha da temporada (o GO Pass):** os objetivos do dia e da semana dão pontos; os pontos sobem as faixas da trilha,
  e cada faixa paga um prêmio. A trilha grátis é modesta e constante ([Bulbapedia, GO Pass](https://bulbapedia.bulbagarden.net/wiki/GO_Pass)).
- **Nada zera:** o que a pessoa conquistou fica. A temporada muda o que se persegue, não o que se tem.

## A escada

1. **Ajustar:** o teto do item já existe; o teto de nível é um número por temporada.
2. **Ligar:** o teto de nível liga no teto do item (que liga no muro); a experiência acima do teto liga na trilha; o
   cristal liga no fim da trilha (a pergunta "onde encaixar o cristal").
3. **Recontextualizar:** o caminho, a liga semanal e o prêmio semanal do covil viram faixas de uma trilha só.
4. **Estender:** a temporada ganha a trilha (os objetivos), no lugar do reset.
5. **Criar:** a tela da trilha e o sorteio dos objetivos do dia. O orçamento: **saem o reset da defesa e a essência** (a
   essência só existia para compensar o reset), e o caminho, a liga e o covil semanal entram nela.

## As opções

### A. O teto por temporada e a trilha (recomendo)

- **O teto de nível:** 120 na temporada 1, mais 30 a cada temporada (150, 180…). A experiência continua contando acima
  do teto, guardada; quando o teto sobe, os níveis vêm.
- **O que segura, em cadeia:** nível 120 → item até 600 (5 × 120) → o muro para de crescer pelo item. Continua
  crescendo devagar pelo que não é nível: a raridade (o cubo), o refino, a relíquia e as estrelas, os talentos já ganhos.
  No teto, o progresso muda de quantidade para qualidade.
- **A experiência acima do teto vira ponto da trilha:** tudo o que a pessoa faz no teto continua andando.
- **A trilha (uma tela, três faixas):**
  - **Hoje:** 3 objetivos sorteados do que já existe (treinar 3 vezes, lutar 2 na arena, segurar a defesa 2 horas, um
    cuidado, uma pipeline terminada). Prêmio: moedas e pontos da trilha.
  - **A semana:** 3 objetivos maiores (vencer 2 graus novos do covil, chegar a uma divisão da liga, ajudar um amigo na
    defesa). Prêmio: pó, pedra e pontos.
  - **A temporada (28 dias):** 20 faixas pelos pontos. Prêmio: cápsulas, visual, néctar e, nas faixas de cima, **o
    cristal de memória** (por exemplo, 2 nas faixas 10, 15 e 20: 6 por temporada, um cubo de raro para épico).
- **Quem já está acima:** ninguém perde nada. O #12 (nível 106) chega ao 120 em um ou dois dias; os itens dele que
  passam de 600 ficam, mas item novo não passa de 600 até o teto subir. É o "segurar" pedido.

| | Hoje (sem teto) | Com A, temporada 1 |
|---|---|---|
| O nível mais alto | sem fim (13 a 28 por dia) | 120 (o #12 chega em 1 a 2 dias; um novo, em uma semana) |
| O item mais alto que nasce | sem fim (o lugar mais fundo) | 600 |
| O muro | anda com o item | para no item 600 e anda devagar pela qualidade |
| O que zera na temporada | (antes: a defesa) | nada |
| Cristal para quem joga | 0 | 6 por temporada, pela trilha |
| Objetivo à vista | o caminho (níveis) | hoje, a semana e a temporada |

### B. Só o teto de nível

- O teto por temporada, ligado ao teto do item, sem a trilha.
- Segura a corrida, mas no teto não sobra o que fazer: é o "fim de jogo parado" de `docs/bichinho-fases.md`, mais cedo.

### C. O teto que abre por tarefa (o 41 ao 50 do Pokémon GO de antes)

- Cada conta tem o teto dela: chegando no teto, as tarefas da temporada abrem os próximos 10 níveis.
- Dá o ritmo a quem joga, mas o equilíbrio fica por conta (cada um num teto) e as tarefas viram obrigação. O próprio
  Pokémon GO tirou as tarefas do 41 ao 50 em 2025.

## As etapas (cada uma num commit)

1. **O teto de nível:** `pet.level_of` respeita o teto da temporada; a experiência acima fica guardada; o teto do item
   (`CAP_FROM`) liga junto. A página mostra "teto da temporada: 120" no nível. Testes: a experiência não se perde; o
   item não passa de 5 × o teto.
2. **A trilha:** os objetivos do dia (sorteio pela semente da conta e do dia), da semana e as faixas da temporada; os
   pontos; os prêmios. A liga e o covil semanal viram objetivos. A tela vai para o agente `bichinho-arte`.
3. **Aposentar:** o reset da defesa e a essência (a essência de quem já tem pode ficar como está, só não cresce mais).
4. **A régua:** o ritmo do teto (`scripts/`), a economia antes e depois.

## Os riscos

- **O teto cedo demais:** com 13 a 28 níveis por dia, o 120 chega na primeira semana e a temporada tem 4. Se a trilha
  não segurar, o teto vira tédio. O número (120, +30) se mede com o ritmo antes de valer.
- **A experiência guardada:** quem guarda muita experiência no teto pula vários níveis quando ele sobe. Dá para limitar
  o que fica guardado a um teto e meio.
- **A energia:** objetivo que pede treino pede energia. Nenhum objetivo paga energia (a trava).
- **Os objetivos como obrigação:** poucos (3 por dia), curtos e sorteados do que a pessoa já faz.

## O que o dono decide

1. A, B ou C (recomendo A).
2. O teto da temporada 1 (120) e quanto ele sobe (+30).
3. O cristal na trilha da temporada (6 por temporada) é o encaixe dele.
4. A essência sai junto com o reset.
