# Balanceamento do bichinho: o item, o muro e o néctar

Análise de 17/11/2026, revista no mesmo dia depois da conversa com o dono. Ela foi feita numa cópia do banco de
produção, com a simulação real da defesa (`petdefense.simulate`). Os bichinhos das outras contas aparecem como B, C e D.

- **Primeira versão (de manhã):** propunha o teto do item pelo nível do bichinho (a ideia é do dono), a média geométrica dos
  seis lugares, o requisito pela força treinada (como no Diablo II) e a experiência só do cuidado.
- **O que o dono decidiu:** aprovou o néctar, que já está feito (seção 5); gostou do teto do item na hora em que ele cai;
  recusou as três mudanças contra a bola de neve. Ele levantou um risco que a primeira versão não mediu: como o item só
  cai quando o bichinho passa de nível, ele pode ficar parado no muro.

## Resumo

- **Sim, o item só cai quando o nível anda.** Na defesa, o item vem do chefão de dez em dez níveis
  (`GEAR_DROP = 0`). Segurando o muro, a chance é de 0,4% a cada 50 minutos (`FARM_GEAR`): um item a cada uns nove
  dias por lugar. Fora da defesa, chegam o covil (uma vez por semana em cada grau, e sempre no melhor grau), o ferreiro (o nível do bichinho)
  e as pipelines (nível baixo).
- **O risco já aconteceu.** Em 14 e 15/11, com um item só no corpo, todas as defesas pararam no muro, entre os níveis
  195 e 275. Em 16/11 entraram os seis lugares e o jogo foi para o outro extremo: a bola de neve. As duas coisas
  vêm do mesmo lugar: o item é quase o único motor do muro, e ele só chega quando o muro anda.
- **O teto do dono resolve a bola de neve sozinho.** Com o item nascendo no máximo em 5 × o nível do bichinho, o muro
  para de fugir e anda com o bichinho (6 a 7 vezes o nível dele). Ninguém precisa mexer nos seis lugares.
- **Mas o teto sozinho deixa o bichinho parado** por 4 a 6 dias seguidos, e um bichinho sem treino fica parado de vez.
  O motivo é o mesmo de antes: no muro não cai item, e o item novo, com o teto maior, nunca chega.
- **A proposta:** o teto (do dono) e o **saque no muro**. Segurando o muro, cai um item a cada umas 7 horas, no nível
  mais alto que o teto deixa. É o que os jogos idle e os ARPGs fazem: o lugar que você vence dá o item do nível dele.
  Na simulação, o muro anda todos os dias e não para mais que 1 ou 2 dias.

## 1. Como o item cai hoje

| Fonte | Quando | Nível do item |
|---|---|---|
| Chefão da defesa | todo nível múltiplo de 10 passado pela primeira vez na temporada | o nível + o começo da fronteira (Abismo: +70) |
| Segurar o muro (`_farm`) | 0,4% a cada 30 rodadas (50 min) | o recorde, **sem** o começo da fronteira |
| Covil | a primeira vitória da semana em cada grau | o do grau (20 a 650) |
| Ferreiro | 4 por dia, comprados | o do bichinho, de −2 a +3 |
| Pipeline | com carta rara ou 1 em tantas | 1 a 1 + `GEAR_LEVEL` |

A conta do muro é a mesma da primeira versão:
- o golpe é `(6 + 0,25 × força) × poder dos itens × …`;
- o poder de um item cresce ×1,06 por nível;
- com os seis lugares (`LOADOUT_K = 0,08`), o poder cresce ×1,085 por nível, e o monstrinho cresce ×1,075.

Por isso o item do nível N leva o time além de N, e não há onde parar. Antes de 16/11, com um item só (×1,06), o item
do nível N levava o time a menos de N. O muro existia, mas, sem item no muro, nada o empurrava.

**O jeito de ler isso.** Chame de *r* o quanto o muro anda para cada nível a mais no item.

| Quando | O muro | Item vindo do chefão |
|---|---|---|
| *r* > 1 (os seis lugares de hoje) | foge | sempre passa |
| *r* < 1 (um item só) | para num ponto | só se ele andar |

Com *r* < 1, o que move o ponto do muro é o resto: o treino, a forja, a raridade, os amigos. Esse resto chega
multiplicado por 1 / (1 − *r*). O teto troca essa conta: o item deixa de seguir o muro e passa a seguir o nível do
bichinho.

## 2. O que a simulação mostra

`curva.py` (fora do git, numa cópia do banco) leva um bichinho do nível 1 por 28 dias, uma temporada, de hora em hora.
O modelo:
- o muro sai da simulação real da defesa, no Pico, sozinho;
- o bichinho tem os talentos e a personalidade do Katu;
- os itens caem pelas regras de cada cenário, com o sorteio da raridade e a garantia (`PITY`) de verdade;
- o bichinho veste o melhor de cada lugar;
- ficam de fora a forja, o covil, os amigos e os conjuntos.

Os dois perfis:
- **ativo:** 250 de experiência e 170 pontos de treino por dia (perto do Katu);
- **casual:** 100 de experiência e 70 pontos de treino por dia (perto do C).

**O muro (o primeiro nível que não passa), no fim de cada dia:**

| Cenário | Perfil | Dia 1 | Dia 3 | Dia 7 | Dia 14 | Dia 28 | Mais dias parado seguidos |
|---|---|---|---|---|---|---|---|
| Hoje | ativo | 864 | 2.592 | > 3.000 | > 3.000 | > 3.000 | (só o relógio segura) |
| Só o teto 5× | ativo | 119 | 223 | 395 | 494 | 665 | 4 |
| Teto + saque no muro | ativo | 159 | 280 | 397 | 562 | 783 | 0 |
| Um item só (antes de 16/11) | ativo | 367 | 367 | 416 | 499 | 565 | 3 |
| Só o teto 5× | casual | 118 | 155 | 158 | 344 | 499 | 5 (e mais 6 quase parado, de 155 a 158) |
| Teto + saque no muro | casual | 127 | 192 | 274 | 363 | 500 | 2 |
| Um item só (antes de 16/11) | casual | 367 | 367 | 411 | 436 | 497 | 6 |

Com o saque menor (12% a cada 50 minutos, uns 3,5 itens por dia segurando), o muro do casual fica em 129, 168, 208,
223, 247, 264, 287… e não para nenhum dia. Isso basta, e não enche o baú: são 60 lugares, e o comum e o incomum viram
pó.

**O peso do treino** (ativo, dia 14):

| Cenário | Sem treino | Treino normal | Treino em dobro |
|---|---|---|---|
| Só o teto 5× | 118 (parado desde o dia 1) | 494 | 578 |
| Teto + saque | 526 | 562 | 575 |

Com o teto, a régua é o nível do bichinho, e o treino entra por dois lados:
- a experiência, que sobe o nível e o teto;
- a força, que dá uns 10% a mais de muro.

Se o dono quiser que a força treinada pese mais por si mesma, a seção 4 traz uma opção.

## 3. O que os jogos do gênero fazem

**O item nasce do nível de onde caiu, e o lugar que você vence continua dando item:**
- **Path of Exile.** O nível do item é o do monstro que o deixou (+1 no mágico, +2 no raro e no chefão), com teto
  absoluto. O nível do item não multiplica o dano: ele decide que afixos e que faixas podem sair. É um teto do que é
  possível, não uma conta que cresce sem fim.
- **Diablo IV, temporada 4 ("Loot Reborn").** O poder do item vai até 925, e o item de 925 sempre cai do monstro de
  nível 95 para cima. Lá, a melhora no muro vem da forja (Tempering e Masterworking), não do número do item.
- **Os idle de saque** (guias de Dot Abyss, Fantasy Idle Dungeon, War of Genesis). A qualidade do saque acompanha o andar
  mais fundo que você vence. Parado no muro, você farma o andar de baixo, que **continua dando item**, e combina ou
  forja para subir. A regra prática é forjar quando o item cai estável no andar do muro. É o saque no muro, com a forja
  como o jeito de subir.

**O muro anda com uma régua, e a régua não pode apagar o progresso:**
- **Diablo III.** As Greater Rifts têm teto (150). Passado o platô do equipamento, o Paragon continua sem fim: mesmo sem
  passar do tempo, a fenda dá experiência para o próximo nível. O teto do item pelo nível do bichinho faz o mesmo papel:
  o bichinho nunca para de subir de nível, então o teto nunca para.
- **AFK Arena, o Cristal Ressonante.** Os heróis no cristal ficam no nível do quinto mais forte. É uma régua só, que puxa
  tudo junto: o mesmo papel do nível do bichinho no teto.
- **Oblivion, o contraexemplo.** Lá, os inimigos e o saque subiam com o nível do personagem. O designer (Bruce Nesmith)
  disse que foi um erro, corrigido no Skyrim, porque subir de nível deixava de valer. A diferença para a proposta: aqui
  só o teto do item segue o bichinho. O monstrinho de cada nível da defesa é sempre o mesmo, então subir o nível do
  bichinho sempre vale.

**A conta multiplicativa é o que vira bola de neve:**
- **Diablo IV, os "baldes" de dano.** Dentro do mesmo balde os bônus somam, e só os baldes diferentes se multiplicam. A
  Blizzard reduziu os multiplicadores entre os baldes (temporadas 2 e "of Blood") porque o dano fugia. Os seis lugares
  de hoje multiplicam (o melhor × cada um elevado a 0,08), por isso fogem. Se um dia for preciso mexer neles, o jeito do
  gênero é o balde: o melhor mais uma fração dos outros, somados. Não é a média geométrica da primeira versão, que fazia
  um item fraco puxar o forte para baixo.
- **Pecorella ("The Math of Idle Games").** O jogo idle é a gangorra entre a produção e o custo. O custo cresce
  exponencialmente e a produção mais devagar, e é isso que faz o muro existir. O muro tem de existir e tem de andar: no
  idle, quem anda é a moeda que entra no muro e compra o próximo passo. Aqui, quem anda é o item que cai no muro e a
  forja.

**O bichinho que se cria:**
- **Digimon World.** A evolução pede três de quatro grupos (as forças do treino, o peso, os erros de cuidado e um
  bônus): o cuidado decide o que ele vira, não só o quanto bate. É um jeito de o treino valer sem competir com o item no
  dano, para uma conversa futura.

## 4. A proposta (aprovada e feita em 17/11/2026: estreia na temporada 1, em 23/11)

**Princípios:**
1. A régua é o nível do bichinho (a ideia do dono).
2. O muro sempre existe e sempre anda: no muro continua caindo item.
3. Nada é apagado nem enfraquecido do que já existe.

**4.1 O teto na hora em que o item cai (o do dono).** O nível do item é mín(o nível de onde caiu, 5 × o nível do
bichinho), em todas as fontes: o chefão da defesa, o saque no muro, o covil e a pipeline. O ferreiro já usa o nível do
bichinho. O item que já está no baú fica como está.

**4.2 O saque no muro.** Segurando o muro, a chance de item a cada 30 rodadas sobe de 0,4% para uns 12%, cerca de 3,5
itens por dia num lugar. O nível do item é mín(o recorde + o começo da fronteira, o teto). Isso corrige também um
deslize: hoje o saque do muro esquece o começo da fronteira. A garantia do épico (`PITY`) passa a contar esses itens
também.

**4.3 Os seis lugares ficam como estão.** Com o teto, a soma deles só decide em que múltiplo do nível do bichinho o muro
para (6 a 7 ×), e isso é um número de ajuste, não um defeito. Se, com o uso, o muro ficar alto demais para o nível, a
troca indicada é o balde do Diablo IV (o melhor + 40% de cada outro, somados). Na simulação, ele leva o muro a 5 × o
nível, sem parar mais que 1 dia.

**4.4 A experiência da defesa fica.** Com o saque, ela não vira bola de neve, porque o muro já é segurado pelo teto.

**4.5 O que fica para observar** (não precisa decidir agora):
- **O item do bichinho anterior no novo.** O baú é da conta, então o bichinho novo veste o item do teto do anterior.
  Isso é uma herança forte. Se pesar demais, o teto pode valer também ao vestir: o item acima do teto vale como se fosse
  do teto, e "acorda" quando o bichinho sobe.
- **Se a força treinada deve pesar mais por si mesma.** Hoje ela pesa uns 10% no muro e o resto chega pela experiência.

**4.6 Como implementar** (um commit):
- `petgear.make` recebe o teto;
- `_reward`, `_farm`, o covil e a pipeline passam `5 × nível do bichinho`;
- `FARM_GEAR` vai para 0,12, e o nível do saque passa a somar a fronteira;
- a ficha mostra o teto ("Os itens caem até o nível 410: suba o nível dele para achar melhores");
- o `scripts/defense_balance.py` (a `curva.py` arrumada) entra nos testes como guarda: com o teto, o muro de um
  bichinho de exemplo tem de andar todos os dias de uma temporada simulada e ficar abaixo de 8 × o nível dele.

**A estreia:** pode ser já, ou na virada para a Temporada 1 (23/11), com um aviso no Bichinho. A virada é melhor, porque
a defesa zera e todo mundo começa a subir com a régua nova.

## 5. O néctar (feito em 17/11/2026)

Aprovado e publicado (commit `ba4de9b`):
- **Antes:** o néctar caía perto de uma vez por conta por dia, e cada dia vivido devolvia 3,4 dias de vida.
- **As fontes agora:**
  - a pipeline com carta rara, com 2%;
  - o chefão de cem em cem níveis, na primeira vez da temporada, com 10%;
  - a divisão Diamante da liga. A proposta dizia "o primeiro lugar", mas a liga paga por pontos, não por posição.
  - O chefão de evento não dá mais.
- **O retorno decrescente:** cada bichinho ganha 3, 2 e 1 dias; depois, o néctar só devolve a saúde.
- **Guardado na conta:** passa para o próximo bichinho e não vai de presente. O que estava na sacola foi para a conta
  na primeira leitura (o Katu tinha 8).

## Fontes

- Anthony Pecorella, "The Math of Idle Games",
  [parte I](https://gamedeveloper.com/design/the-math-of-idle-games-part-i),
  [parte II](https://www.gamedeveloper.com/game-platforms/the-math-of-idle-games-part-ii) e
  [parte III](https://gamedeveloper.com/design/the-math-of-idle-games-part-iii)
- [Path of Exile: item level (poewiki)](https://www.poewiki.net/wiki/Ilvl)
- [Diablo IV: as cinco mudanças da temporada 4 (PC Gamer)](https://www.pcgamer.com/games/action/5-changes-diablo-4-season-4-rework),
  [Loot Reborn (Blizzard)](https://news.blizzard.com/en-us/article/24077223) e
  [Tempering e Masterworking (Windows Central)](https://www.windowscentral.com/gaming/diablo-4-tempering-guide)
- [Diablo IV: os baldes de dano (Mobalytics)](https://mobalytics.gg/blog/diablo-4/damage-buckets-deep-dive/),
  [o PSA dos modificadores (fórum da Blizzard)](https://us.forums.blizzard.com/en/d4/t/this-is-why-your-damage-sucks%E2%80%94a-psa-on-damage-modifiers/58203) e
  [Master your Power in Season of Blood (Blizzard)](https://news.blizzard.com/en-us/diablo4/24014289)
- [Diablo III: Greater Rifts (Maxroll)](https://maxroll.gg/d3/resources/greater-rift-explained) e
  [a experiência e o Paragon (Maxroll)](https://maxroll.gg/d3/resources/experience-explained)
- [AFK Arena: o Cristal Ressonante (afk.guide)](https://afk.guide/resonating-crystal)
- [Oblivion: o designer admite que o escalonamento foi um erro (GamesRadar)](https://www.gamesradar.com/games/the-elder-scrolls/as-oblivion-remastered-introduces-new-fans-to-bethesdas-iconic-2006-rpg-ex-elder-scrolls-dev-admits-the-level-scaling-system-was-a-mistake-eventually-fixed-in-skyrim)
- Os idle de saque: [Dot Abyss (wiki)](https://dot-abyss.pages.dev/items/),
  [War of Genesis (Mobalytics)](https://mobalytics.gg/gamebase/guides/war-of-genesis-essential-tips-and-tricks) e
  [Fantasy Idle Dungeon (guia)](https://www.treyexgaming.com/?p=13516)
- [Digimon World: os requisitos da evolução (Almar's Guides)](https://almarsguides.com/retro/walkthroughs/ps1/games/digimonworld/misc/raisingdigimon/)
