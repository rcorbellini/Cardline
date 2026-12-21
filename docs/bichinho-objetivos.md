# Os objetivos: o do dia, o da semana e o da vida (proposta, 19/11/2026)

O dono: "não acho que precisamos de sistema de temporada, acho que precisamos de sistema de objetivo. Os bichos já
morrem, o jogador já vai resetar sozinho, cada um no seu tempo; o teto de nível do bichinho já existe: é o quanto ele
conseguir subir durante a vida útil dele".

A primeira versão desta proposta (o teto de nível por temporada e a trilha da temporada, 19/11 de manhã) foi trocada
por esta, a pedido do dono.

## O resumo

- **A vida é a temporada:** de 45 a 80 dias, com o nascimento, as fases e a despedida. O teto de nível é o que ele
  alcança nesse tempo, e o recomeço é o próximo bichinho. Não precisa de outro relógio.
- **O sistema de temporada sai:** o reset da defesa e a essência nunca começaram (ninguém tem essência nem recorde de
  temporada guardado: medido em 19/11), então aposentar não tira nada de ninguém.
- **Entra o sistema de objetivos, com três faixas:** hoje, a semana e **a vida dele**. A faixa da vida paga na
  despedida: os objetivos cumpridos somam cristais de memória aos que ele já deixa. É o encaixe do cristal: o que a vida
  conquistou vira a força do próximo.

## O que existe hoje

| Peça | O que faz | Na proposta |
|---|---|---|
| A vida (`pet`, 45 a 80 dias) | o arco: filhote, jovem, adulto, veterano, a despedida | é a "temporada" |
| O teto do item (`petgear.cap`, 5 × o nível) | o item nasce até 5 × o nível do bichinho | desligado sem data (18/11); ligar faz o item acompanhar a vida |
| A temporada (`petdefense.SEASON1`, a essência) | ia zerar a defesa a cada 4 semanas | sai |
| O caminho (`pet._road`) | os próximos níveis que trazem algo | vira parte da faixa da vida |
| A liga da semana (`petleague`) e o prêmio semanal do covil (`petlair`) | o ritmo da semana | viram objetivos da semana |
| Os cristais da despedida (`petlegacy.crystals_of`) | pela raridade × (1 + nível ÷ 50) | somam os objetivos da vida |
| O baú da conta | os itens ficam quando ele vai embora; vestir não pede nível | o próximo bichinho veste os itens altos no primeiro dia (veja os riscos) |

## As opções

### A. Três faixas: hoje, a semana e a vida (recomendo)

- **Hoje:** 3 objetivos sorteados do que a pessoa já faz (treinar 3 vezes, lutar 2 na arena, segurar a defesa 2 horas,
  um cuidado, terminar uma pipeline). Paga moedas e um pouco de experiência. Nenhum paga energia.
- **A semana:** 3 objetivos maiores (vencer 2 graus novos do covil, chegar a uma divisão da liga, ajudar um amigo na
  defesa, achar um épico). Paga pó e pedra (os gargalos), em dose medida.
- **A vida dele:** uns 10 marcos que contam a história daquele bichinho, cada um uma vez por vida: chegar ao Abismo,
  vencer o grau X de um covil, 100 vitórias na arena, uma forma rara, o nível 200, criar uma
  espécie nova no Monstrodex… Cada um soma cristais à despedida (por exemplo, 2 cada: até 20 a mais que os da
  raridade e do nível).
- **Por que a vida paga na despedida:** o cristal fica sendo o prêmio de uma vida bem vivida, como já é, só que agora
  pelo que ela fez e não só pelo tempo. E a despedida ganha peso: o que ele conquistou fica para o próximo.

### B. Só hoje e a semana

- Os objetivos curtos, sem a faixa da vida. O cristal fica como está (só a raridade e o nível).
- Mais simples, mas o arco longo continua só no nível e o cristal continua quase não existindo.

### C. Os objetivos da conta, que atravessam as vidas

- Marcos que não acabam com o bichinho (como o Monstrodex): 1.000 vitórias na conta, todos os covis no grau X com
  bichinhos diferentes, um bichinho de cada elemento no salão.
- Bom para o longo prazo, mas é o que o Monstrodex já faz. Fica para depois da A.

## As decisões que vêm junto

1. **Aposentar a temporada:** o reset da defesa, a essência e a linha da temporada na página saem do código. Ninguém
   perde nada (a essência de todas as contas é zero).
2. **Ligar o teto do item agora** (`petgear.CAP_FROM`): é o seu "teto de nível do bichinho" chegando ao item. O bichinho
   de nível 106 acha itens até 530; ele veste itens de até 1.240, que ficam, mas o item novo só passa deles quando ele
   crescer. Quem nasce de novo começa com o teto baixo e sobe com a vida.
3. **O baú:** como vestir não pede nível, o bichinho novo veste os itens altos do anterior e o muro dele já começa alto.
   É a herança pensada (o baú da conta). Se a ideia é que cada vida recomece de verdade, o item teria de pedir nível
   para vestir; você já recusou a exigência de força para usar o item, então eu não proponho isso sem você pedir.

## As etapas (cada uma num commit)

1. Aposentar a temporada (o código, a página, os documentos).
2. Os objetivos de hoje e da semana: o sorteio pela semente da conta e do dia, a conta do progresso pelas ações que já
   existem, os prêmios. A tela vai para o agente `bichinho-arte`.
3. A faixa da vida e os cristais da despedida (`petlegacy.crystals_of` soma os objetivos da vida).
4. A régua: a economia antes e depois (`scripts/economia_bichinho.py`), os cristais por vida.

## Os riscos

- **Os objetivos como obrigação:** poucos, curtos e sorteados do que a pessoa já faz.
- **A economia:** o pó e a pedra são os gargalos; os objetivos da semana pagam pouco e se medem antes.
- **O cristal:** até 20 a mais por vida. Uma vida termina em 45 a 80 dias, então isso dá um ou dois cubos de raro para
  épico por vida. Se for muito, 1 por marco.

## A pipeline sai, os itens entram (20/12/2026)

O dono: "parar de ter missão de rodar pipeline, troca pro algo com os itens, exemplo elevar lvl de item, pode fazer mais
missões que ajudam o jogador explorar as coisas no jogo, como participar dos eventos ou chefes", e "comprar item em cada
casa feirante (uma pra cada menos ateliê)". É o primeiro corte do bichinho para fora do cardline (o aidlepets): a
pipeline vira só a integração bônus (comida, moedas e itens para quem tem bichinho) e não conta mais nos objetivos.

- **A troca é num dia marcado** (`petgoals.ITEMS_FROM`, a segunda 28/12, e a semana 53 que começa nele, `ITEMS_WEEK`; os dois juntos, para a pipeline sorteada na semana contar até o fim dela): antes dele o
  sorteio é o de sempre, para os objetivos de um dia e de uma semana não mudarem no meio. A pipeline fica em `DAILY` e
  `WEEKLY` para os dias de antes (`DAILY_UNTIL`, `WEEK_UNTIL`), e só conta até a troca (`pipeline_counts`).
- **Do dia, entram:** elevar o nível de 1 item, tentar a forja 2 vezes (cada tentativa conta, dando certo ou não), lutar
  contra 1 chefão e uma compra em cada barraca: a quitanda, o boticário e o ferreiro. O ateliê fica de fora (ele vende os
  baús, uma vez por conta).
- **Da semana, entram:** elevar 5 itens, lutar contra 5 chefões, lutar na Reunião dos Filhos. A Noite da Arena ficou de fora (21/12/2026, a revisão com o dono): presa às duas horas do sábado, ela não fecha para quem joga pouco.
- **O chefão conta quando o prêmio sai** (`petdefense.collect_boss`), caindo ou não: o de evento, o chamado do covil
  (quem chamou e quem ajudou), a Rainha e a Reunião, que conta uma vez como chefão e uma como ela.
- **Os prêmios** são os de sempre (250 moedas e 10 de experiência no dia, 30 de pó na semana, e os bônus dos três).
