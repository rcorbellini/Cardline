# Os tetos da arena e a especialização (proposta, 30/11/2026)

O pedido: na arena, os tetos dos atributos são alcançados pela progressão natural, e talentos, itens e escolhas viram
nada no fim do jogo. Quem investe em alcance deveria ter vantagem sobre quem não investiu, em qualquer estágio.

A régua desta análise é `scripts/arena_tetos.py` (fica no repositório). Ela compara a regra de hoje com a proposta sem
mexer no jogo: a proposta roda só dentro da régua.

## Resumo

- **O defeito é um só:** a arena transforma as forças **absolutas** (que crescem sem fim com o nível, o treino e os
  itens) em ritmo, alcance, passos, cadência do poder, mira, crítico, esquiva, lentidão e defesa, com coeficientes fixos e
  **tetos duros**. No nível 300, os sete jeitos de build medidos têm o mesmo ritmo (3,0), alcance (45), passos (24),
  cadência do poder (4) e mira (0,40). A especialização some, e a defesa absoluta passa a decidir tudo: o tanque vence
  100% e as lutas duram de 2 a 60 s conforme o par.
- **A proposta (degrau 3 da escada, recontextualizar):** separar a progressão natural da especialização. A **força
  bruta** (golpe, poder, vida) continua crescendo com o nível. O **jeito** (os atributos que viram comportamento) passa a
  ler a **proporção da build**, na escala de um bichinho de referência do nível 30. Os tetos duros viram **faixas**, a
  mesma curva do crítico que o dono aprovou em 23/11. O que passa do mínimo do poder e do teto do efeito **vira outra
  coisa da mesma identidade**. Nada novo é criado: nenhum recurso, tela ou sistema.
- **O resultado medido:** os talentos e as escolhas que não fazem nada no nível 300 caem de 7 em 38 para 0 (e 3 quase
  nulos voltam a valer). O triângulo das builds fica igual do nível 90 ao 300, em vez de virar de cabeça para baixo. O
  nível continua mandando (sem liga nivelada). O poder que matava de uma vez para em 45% da vida, e o preso deixa de ficar
  preso a luta inteira.
- **O que ainda não fica bom e vira a etapa 4 (só números):** a arena tem um meta torto que **já existe no nível 60 de
  hoje**: quem alcança mais foge e bate de costas, e o veloz e o controle perdem de quase todos. A regra nova congela esse
  meta em vez de criá-lo. A etapa 4 ajusta isso com números, e a primeira medida já está abaixo.

## 1. O diagnóstico, no código

Tudo em `cardline/petarena.py`, `fighter` e `brawl`, salvo onde diz outro arquivo. A coluna "acaba em" usa a média das
forças com os itens dos bichinhos da produção (uns 55 no nível 30, 300 no 90, 900 no 180 e 2.000 no 300).

| Atributo | Conta de hoje | Teto | Acaba em |
|---|---|---|---|
| Ritmo (golpes/s) | `.8 × (1 + vel/250) × talentos^.7` | `RATE_MAX` 3,0 (no `cd`, **depois** da lentidão) | o veloz no 90; todos no 180 |
| Alcance | `14 + dest/22`, `× talentos^.5` | `REACH_MAX` 45 | o de alcance no 90; todos no 300 |
| Passos | `7 + vel/30` | `SPEED_MAX` 24 | o veloz no 90; todos no 180 |
| Cadência do poder | `6 − int(int/120) + talentos` | `EVERY_MIN` 4 golpes | o arcano já no 30; todos no 180 |
| Mira (defesa furada) | `dest/500` | `AIM_MAX` 0,40 | todos no 90 (destreza 200) |
| Acerto e esquiva | `.85 + (dest − vel)/350` | entre 0,5 e 0,98 | no fim, a diferença absoluta é de milhares: sempre 0,5 ou 0,98 |
| Crítico | `5% + dest/500 + talentos`, com as faixas (`petpower.CRIT_BANDS`) | faixas | a destreza absoluta afoga os talentos: +10 pontos viram +0,3 |
| Lentidão em volta | `(.05 + def/1500) × talentos` | 0,5 em `aura` | o tanque no 90; todos no 300 |
| Defesa contra o golpe | `100 / (100 + .45 × def)` | nenhum | no nível 300 passa só 10% do golpe: o tanque é imortal |
| Guarda / espinhos | soma dos talentos e itens | `GUARD_MAX` 0,35 / `THORNS_MAX` 0,25 | o kit de tanque do nível 60 já encosta; o item passa |
| Tempo dos efeitos | `base × 1,3 × fx` | atordoar 2 s, preso 3 s, o resto 8 s | o kit de controle corta de 76% a 85% do que investiu |
| Preso | sem o instante de imunidade que o atordoado tem | — | a Folha deixa o outro preso de 53% (nível 30) a 85% (nível 300) da vida dele na luta |

**A causa comum:** nos monstrinhos da defesa, o absoluto faz sentido porque o inimigo cresce com o muro. Na arena, o
inimigo é outro bichinho que cresce igual. Por isso o absoluto se cancela e só os tetos sobram. Os bichinhos reais
confirmam: o do administrador (nível 276) e o mais alto da produção passam de 4 a 6 vezes o teto de ritmo, e o poder dele
sairia "a cada −31 golpes".

**Os casos em que a penalidade fica e o benefício some** (ou o contrário):
- **Arcano** (escolha do 10): o golpe sai 15% menor para o poder sair dois golpes antes, mas no piso de 4 só a
  penalidade vale (é uma armadilha no fim).
- **Ampulheta** (40): ritmo e cadência, os dois no teto. Não faz nada no 300.
- **Fúria** (10): o contrário. A penalidade de −10% de alcance some quando o alcance bruto passa de 50, e sobra só o
  +25% de golpe. Vira a opção dominante do nível 10 no fim.
- **Guarda, Titã e Montanha:** a parte da lentidão some, e sobram a guarda (também no teto) e a vida.
- **Pele gelada e a Onda da Maré:** a lentidão no ritmo é aplicada antes do teto de 3,0. Contra quem tem ritmo bruto 6,
  ficar 50% lento ainda dá 3,0, então o controle do tanque e da Maré não pega em quem é rápido.

## 2. O que fica prejudicado (medido na ficha, `arena_tetos.py marginal`)

O teste: o grau II de cada talento contra o kit da build sem ele, e cada escolha contra o kit sem a escolha do nível
dela. "Nulo" quer dizer que nada do que ela promete muda.

| | Nível 30, hoje | Nível 300, hoje | Nível 300, proposta |
|---|---|---|---|
| Nulos | 2 de 38 (Foco, Raiz funda) | **7 de 38** (Olho de águia, Ímpeto, Foco, Pele de pedra, Raiz funda, Cadência, Ampulheta) | **0 de 38** |
| Quase nulos | — | Golpe certeiro +0,01, Caçador +0,01 de crítico, Estrela-guia +0,00 | +0,16, +0,15, +0,02 |
| Só a penalidade | — | Arcano (−11% golpe) | −11% golpe, +13% poder |

Fora dos talentos, o mesmo vale para: os efeitos únicos dos itens e das relíquias que somam ritmo, alcance ou crítico
(entram nos mesmos `mods`); o humor da rede (`petbrain.DRIVE`: o alerta dá ritmo, o curioso alcance, o brincalhão a
cadência), que no fim não muda nada, então **o pilar da personalidade some da arena justo no adulto**; o treino em
velocidade, destreza e inteligência; e os efeitos de Fogo vivo, Maré cheia, Pavor, Avalanche, Eco do elemento, Vidente,
Lua e Dragão no tempo, quando passam do teto.

## 3. O que os jogos do gênero ensinam

- **O atributo que vira porcentagem precisa de uma régua por nível.** O World of Warcraft trocou as porcentagens fixas
  pelo *combat rating* quando o nível máximo subiu, porque elas "escalariam demais", e a conversão muda a cada nível
  ([Warcraft Wiki, Combat rating system](https://warcraft.wiki.gg/wiki/Combat_rating_system)). Lá, os retornos
  decrescentes valem só para a parte que passa de cada faixa
  ([Maxroll, Stat Diminishing Returns](https://maxroll.gg/wow/resources/stat-diminishing-returns)). É a ideia das faixas.
- **A defesa é relativa ao golpe que chega.** No Path of Exile, a armadura reduz conforme a razão entre ela e o dano do
  golpe, com teto de 90% ([PoE Wiki, Armour](https://www.poewiki.net/wiki/Armor)). Uma armadura absoluta contra um
  `100` fixo, como a nossa, vira imortalidade quando os números crescem.
- **O excedente se converte.** No League of Legends, o Jhin não ganha velocidade de ataque: o bônus vira dano
  ([LoL Wiki, Attack speed](https://wiki.leagueoflegends.com/en-us/Attack_speed?oldid=3427605)). O item continua
  valendo, só que de outro jeito, coerente com o personagem.
- **O controle tem retorno decrescente no PvP.** No World of Warcraft, o controle repetido da mesma família dura menos e
  depois para de pegar ([Warcraft Wiki, Diminishing returns](https://warcraft.wiki.gg/wiki/Diminishing_returns)). O nosso
  atordoar já tem esse instante (`STUN_GUARD`). O preso não tem.

## 4. A escada

1. **Ajustar um número:** não resolve. Subir os tetos só empurra o problema para mais adiante, porque as forças crescem
   sem fim. Tirar os tetos explode o ritmo (19 golpes/s), o alcance (110 numa areia de 100) e o poder ("a cada −31").
2. **Ligar o que existe:** a parte das conversões. O excedente do poder vira força do poder, o tempo além do teto vira
   força do efeito, e o preso ganha o instante sem ser preso de novo que o atordoado já tem.
3. **Recontextualizar (onde a proposta para):** a mesma conta de hoje, lida na escala de referência. As fórmulas, os
   coeficientes e a calibração da arena (feita nos níveis 30 e 60) ficam como estão. Muda o que entra nelas. As faixas
   são a curva do crítico (`petpower.crit`) aplicada aos outros tetos.
4. **Estender / 5. Criar:** não precisa. Nada novo para aprender nem para equilibrar, e nenhuma tela nova. A Ficha
   explica a regra.

## 5. A proposta, mecânica por mecânica

| Mecânica | Hoje | Proposta | Por quê |
|---|---|---|---|
| **A escala** | absoluta em tudo | o **jeito** lê `força × min(1, S0 / média das seis forças)`, com `S0 = 55` (o nível 30 equilibrado). O **bruto** (golpe, poder, vida) segue absoluto | separa a progressão natural (o bruto, o nível) da especialização (a proporção). Até o nível ~30 nada muda. Depois disso, quem treina mais uma força tem mais daquele jeito, e subir tudo igual dá força bruta |
| **A base do bruto** | `HP0` 150, `DMG0` 10 e `SPL0` 10 fixos (somem no fim) | crescem com a mesma escala (`× média ÷ S0`) | sem isso, um poder no fim tira 80% da vida, porque a vida perdeu a base e o golpe não. Assim o número de golpes para derrubar fica o do nível 30 |
| Ritmo, alcance, passos | teto duro | faixas: ritmo 1:1 até 2,0, depois custa 2×, 4× e 8× até 3,5; alcance até 30, depois até 50; passos até 16, depois até 28 | retorno decrescente, nunca nulo. A lentidão passa a valer contra quem é rápido, porque o limite técnico vem depois dela |
| Cadência do poder | piso de 4, o resto se perde | piso de 4, e **cada golpe abaixo do piso multiplica o poder por 1,1** (dentro do `SOFT_POWER`) | o arcano quer mais poder: o que sobra da cadência vira força, e o poder não dispara a cada golpe (o controle não vira permanente) |
| Mira, acerto, esquiva, crítico, defesa | absolutos | os mesmos, na escala | a disputa passa a ser de build contra build: destreza contra velocidade, defesa contra mira |
| Guarda e espinhos | teto 0,35 e 0,25 | faixas até 0,45 e 0,40 | o tanque que investe mais segura mais, mas nunca fica invulnerável |
| Lentidão em volta | teto 0,5 | faixas até 0,5 | a Pele de pedra e a lentidão da Guarda, do Titã e da Montanha voltam a valer |
| **O golpe que mata de uma vez** | nenhuma trava (hoje, o poder do arcano chega a 51% da vida no nível 30) | o poder e o combo tiram **no máximo 45% da vida cheia** de uma vez; o que passa **volta como garra** (o próximo poder sai antes) | o poder grande vira poder mais frequente. A identidade fica e o outro tem tempo de reagir |
| Tempo dos efeitos | cortado no teto | o teto fica (atordoar 2 s, preso 3 s, 8 s), e o tempo que passa **vira força** do efeito (a raiz do excesso): mais queimadura, mais lentidão, mais marca e mais racha, cada um no limite de força que já existe. O preso e o atordoado **saem lentos (40%)** pelo resto | o controle continua com limite. O investimento vira outra coisa de controle |
| **O preso** | renovável sem pausa | o mesmo instante sem poder ser preso de novo do atordoado (`STUN_GUARD`, 1,5 s) | "controle permanente" é o que se pediu para impedir. O de agora chega a 85% da luta |

**Consistência com a defesa:** na defesa, o inimigo cresce com o muro, então o absoluto é a progressão, e a defesa fica
como está. A diferença aparece na Ficha da arena: "na arena, o jeito vem da proporção das forças; o nível dá a força".

## 6. As simulações (hoje × proposta)

O modelo: dois bichinhos de mentira por luta, o mesmo elemento (Maré, salvo o controle, de Folha) e 60 lutas por linha.
O especialista põe 2,5 vezes a média na força dele e 0,7 nas outras (o tanque, 1,75 na vida e na defesa), e o
generalista põe a média em tudo: a mesma soma. Os dois têm o mesmo número de talentos e escolhas (no nível 30, três de
cada). Ficam de fora a rede aprendida de cada conta, o tempo do lugar e a árvore nova de talentos (a régua usa a de três
graus).

**O especialista contra o generalista** (a vitória do especialista · a duração da luta):

| Build | 30 (igual nas duas) | 90 hoje → proposta | 300 hoje → proposta |
|---|---|---|---|
| Golpe | 63% · 14 s | 0% · 6 s → 22% · 12 s | 45% · 8 s → 22% · 12 s |
| Tanque | 87% · 35 s | 53% · 45 s → 100% · 38 s | 100% · 55 s → 100% · 38 s |
| Arcano | 80% · 15 s | 0% · 6 s → 62% · 11 s | 10% · 10 s → 62% · 11 s |
| Alcance | 82% · 18 s | 47% · 10 s → 85% · 15 s | **0%** · 9 s → **85%** · 15 s |
| Veloz | 37% · 18 s | 3% · 8 s → 25% · 13 s | 0% · 14 s → 25% · 13 s |
| Controle | 13% · 17 s | 0% · 6 s → 15% · 12 s | 0% · 10 s → 15% · 12 s |

**Só o treino** (o mesmo kit do generalista, a força treinada diferente) no nível 300: força 0% → 32%, destreza 0% → 88%,
velocidade 0% → 37%, inteligência 0% → 60%, vida e defesa 90% → 60%. Hoje, treinar uma força é perder no fim, salvo o
tanque. Na proposta, todo treino muda a luta.

**Quem vence quem** (a média contra os outros cinco jeitos):

| | Golpe | Tanque | Arcano | Alcance | Veloz | Controle |
|---|---|---|---|---|---|---|
| Hoje, nível 90 | 41% | 97% | 51% | 75% | 24% | 20% |
| Hoje, nível 300 | 77% | **100%** | 63% | **8%** | 11% | 38% |
| Proposta, 90 e 300 (iguais) | 36% | 74% | 70% | 79% | 19% | 27% |
| Hoje, nível 60 (antes dos tetos) | 35% | 83% | 67% | 75% | 26% | 19% |

Hoje, a identidade muda com o nível (o alcance vai de 75% para 8%). Na proposta, ela fica, e o meta é o do nível 60 de
hoje: **o desequilíbrio que sobra já existe antes dos tetos** e é a etapa 4.

**O nível ainda manda** (o mesmo jeito, o estágio de cima contra o de baixo): do 180 para o 300, 93% a 100% na proposta
(hoje 100%). Do 300 para o 330, de 48% a 98% (hoje de 93% a 100%). Um bichinho bem mais forte vence. Dez por cento a
mais de forças deixa de ser vitória certa, e o tanque segue sendo o mais difícil de virar.

**O golpe que mata de uma vez:** o maior golpe isolado do arcano passa de 51% (hoje, nível 30) para no máximo 45% em todos
os estágios. Sem a trava, a escala nova faria o poder do kit cheio tirar 140%: a trava é parte da proposta, não é
opcional.

**O controle:** com a Folha, o outro fica preso por 53% da vida dele na luta no nível 30 e por 85% no nível 300. Na
proposta, ficam 39% e 11%, e o trecho mais longo continua de 3 s.

**A cadência do poder:** hoje, no nível 300, todos soltam de 21 a 33 poderes por minuto. Na proposta, o arcano solta 12, o
golpe 3 e o tanque 5: cada build volta a ter o seu ritmo.

**A duração:** hoje, as lutas de dois vão de 2 a 60 s no fim, conforme o par. Na proposta, vão de 9 a 25 s em todos os
estágios. A meta da arena é de 20 a 30 s, então a etapa 4 também cuida disso (a vida da arena, a régua `ritmo` do
`arena_balance.py`).

**Os bichinhos de verdade** (só as fichas; o do administrador e as três contas sintéticas):

| | Ritmo | Alcance | Poder a cada | Crítico | Mira | Vida | Golpe |
|---|---|---|---|---|---|---|---|
| Admin, nível 276, hoje | 3,00 | 45 | 4 | 62% | 0,40 | 3.483 | 2.922 |
| Admin, proposta | 1,58 | 20 | 4 | 35% | 0,07 | 8.046 | 4.215 |
| Sintética de destreza, 74, hoje | 1,81 | 45 | 5 | 61% | 0,40 | 691 | 95 |
| Sintética de destreza, proposta | 1,23 | 22 | 6 | 51% | 0,32 | 1.397 | 161 |

## 7. As etapas (cada uma num commit, com testes do comportamento)

1. **A escala e as faixas** (`petarena.fighter`, `petpower` ganha a função das faixas, generalizando `crit`): o jeito
   pela proporção, a base do bruto na escala, as faixas no lugar de `RATE_MAX`, `REACH_MAX`, `SPEED_MAX`, `AIM_MAX`,
   `GUARD_MAX`, `THORNS_MAX` e da aura, e a cadência abaixo do piso vira poder. A Ficha (`sheet`, `spar_sheet`, `build`)
   mostra o mesmo, com a frase da regra.
2. **As travas que impedem o sem reação** (`brawl`): o poder e o combo até 45% da vida, com o excesso voltando como garra,
   e o instante do preso.
3. **O efeito além do teto** (`mark`): o tempo vira força, e o preso e o atordoado saem lentos.
4. **O meta, só números** (a validação forte de novo): o kite e a vida da arena. A primeira medida, no nível 300:
   bater de costas a 40% (`BACK_RATE` 0,8 → 0,4), errar mais na ponta do alcance (`FAR_MISS` 0,3 → 0,6) e mais passos
   por velocidade (`SPEED_V` 30 → 20). O alcance cai de 79% para 48%, o veloz passa a vencer o alcance (17% → 73%,
   que é o contrajogo que falta), e o resto quase não muda: o tanque fica em 73%, o arcano em 77%, o golpe em 31% e o
   veloz em 25%. Ainda falta o golpe vencer o arcano (hoje 47%) e o tanque e o arcano não ganharem de 90% a 100% dos
   seus pares. Isso fica para a próxima rodada desta régua.

Cada etapa roda `uv run -q pytest -q` inteiro, `arena_balance.py` (as metas do nível 30 e 60 ficam iguais por
construção) e `arena_tetos.py`, e atualiza o mapa (`docs/bichinho-mecanicas.md`) e `docs/decisoes.md`.

## 8. Os riscos

- **Os números da Ficha caem para quem já joga:** o ritmo do bichinho do administrador vai de 3,00 para 1,58 e o
  alcance de 45 para 20, enquanto a vida e o golpe sobem. A força relativa entre dois bichinhos de nível alto fica
  parecida, mas a pessoa vê os números caírem. A página precisa explicar ("na arena, o jeito vem da proporção") e
  mostrar o número de antes por uma semana. A parte visual da Ficha passa pelo `bichinho-arte`.
- **As lutas de quem está no topo ficam mais longas** (hoje acabam em 0 a 2 s: a lacuna de 23/11 no mapa). É o que se
  quer, mas muda o ritmo da arena contínua: os pontos por ciclo (`pet.arena_pay`) e o tempo de uma vida
  (`arena_balance.py ritmo`) precisam ser medidos na etapa 1.
- **A diferença de nível pesa menos:** 10% a mais de forças deixa de ser vitória certa. Isso respeita a trava (o nível
  ainda decide: 93% a 100% entre estágios), mas quem farma muito sente menos a vantagem sobre quem está logo abaixo.
- **O meta congelado:** se a etapa 4 não vier, o tanque e o alcance ficam fortes e o veloz e o controle fracos em todos
  os estágios, e não só até o nível 90.
- **Outra sessão mexe na arena agora:** a árvore nova de talentos (`pettalents.py`, nove talentos novos de combate em
  `petarena.brawl`) está sem commit na pasta principal. A implementação espera esse trabalho entrar, para não misturar
  as duas mudanças. A régua desta proposta já roda nas duas versões do `petarena`.
- **O chefão e a defesa não mudam** (não usam esta conta). O treinador (`spar`) muda junto, porque usa a mesma.

## 9. O que o dono decide

1. **A regra:** o jeito pela proporção e o bruto pelo nível (recomendado), ou só trocar os tetos por faixas, mantendo o
   absoluto. A segunda opção é mais simples, mas volta a encostar nas faixas a partir do nível 180 e deixa a defesa
   absoluta decidir no fim (o tanque com 100%).
2. **A escala de referência:** o nível 30 (`S0 = 55`, recomendado: é onde a arena foi calibrada, e nada muda abaixo
   dele), ou o nível 60 (`S0 = 140`: os números caem menos e o jeito cresce até o meio do jogo, mas a mira precisa de
   faixa também e o meta é o mesmo, medido: tanque 78%, alcance 77%, arcano 68%, golpe 35%, controle 27%, veloz 15%).
3. **A trava do golpe que mata de uma vez:** 45% da vida cheia, com o excesso voltando como garra (recomendado), ou outro
   limite.
4. **A etapa 4 (o meta):** se segue na mesma entrega ou numa rodada própria depois das etapas 1 a 3.

Todo o resto (as faixas, a conversão de 1,1 por golpe, a raiz do excesso dos efeitos, os 40% do tropeço) são números
dentro da regra. Ficam na régua e se ajustam nas etapas.

## 10. A revisão depois do dono (30/11/2026): a primeira versão foi recusada

O dono: "o meu bicho precisa ser rápido na batida e precisa dar golpes mais fortes (a build dele tá girando em volta
disso); uma build de tank precisa aguentar mais porrada e a forma de vencer vai ser no reflete do dano, e em magias é
porrada não tão forte; o arcano precisa soltar mais poderes que os outros e vai ser em área... se todos tiverem em níveis
de itens e status semelhantes precisa ser luta justa... a arena é um lugar desenhado pra ter mais players (10 ou 20)". E:
"a build que aumenta a velocidade [deve diminuir] o ganho de garra, se não eu viro um spammer de golpe e poder".

**Por que a primeira versão falhava:** ela lia o jeito na escala do nível 30, onde a velocidade mexe pouco no ritmo
(dobrar a velocidade dava +22%). Os números de quem já joga caíam (o ritmo do bichinho dele, de 3,0 para 1,58), e uma
build de duas forças (força e velocidade) ficava quase igual ao generalista. **Não repetir:** normalizar pela escala do
começo do jogo.

**O contrato de identidade (do dono):**

| Build | O que ela tem de ter, sempre, contra as outras de mesmo tamanho |
|---|---|
| Golpe e velocidade | bate muito mais rápido e mais forte |
| Alcance | bate de mais longe |
| Tanque | aguenta muito mais e vence devolvendo o dano; o poder dele é fraco |
| Arcano | solta mais poderes, em área, e acerta vários de uma vez |
| Todas | iguais em nível, itens e forças: luta justa. Bater mais rápido não solta mais poder |

**A segunda direção (`--regras absoluta`):** cada atributo que a areia limita é o **centro do nível** (a conta de hoje com a
média das forças, que sobe com o nível e satura devagar) **vezes o quanto a build puxa aquela força** (a força dividida pela
média das seis, com peso forte: dobrar a velocidade quase dobra o ritmo) **vezes os talentos**. O limite da areia (5 golpes/s,
alcance 55) vem só no fim, e o que passa dele vira golpe mais forte (o ritmo) ou crítico (o alcance). A garra passa a encher
**por segundo** (um golpe por segundo de referência), e não por golpe. A defesa segura conforme o tamanho do golpe que chega,
então o golpe grande fura mais.

**O bichinho do administrador no nível 276, contra builds sintéticas do mesmo tamanho:**

| | Ritmo | Golpe | Poder a cada | Vida | Espinhos |
|---|---|---|---|---|---|
| Hoje: o dele, o arcano, o tanque | 3,00 / 3,00 / 3,00 | 2.922 / 167 / 215 | 4 / 4 / 4 | 3.483 / 2.775 / 11.654 | 0,18 / 0 / 0,25 |
| Segunda direção | **5,00** / 2,06 / 1,64 | 4.283 / 366 / 502 | 2,6 / **2,0** / 5,1 | 8.046 / 6.716 / **18.496** | 0,18 / 0 / 0,29 |

Hoje, o ritmo, o alcance e a cadência dele já são iguais aos do arcano e do tanque. Na segunda direção, nenhum número dele
cai e cada build fica na frente no próprio eixo.

**Quem vence quem no nível 300** (a média contra os outros cinco; o mesmo kit da seção 6, bater de costas a 40% e errar mais
na ponta do alcance): golpe 40%, tanque 55%, arcano 55%, alcance 74%, veloz 54%, controle 22%. O veloz vence o alcance
78% das vezes e o tanque vence o veloz 100% (os espinhos). **O que ainda falta:** as lutas duram de 4 a 11 s (a meta é
de 20 a 30 s), e mais vida na arena muda o equilíbrio (com 2,5 vezes a vida, o tanque vai a 71% e o controle a 8%). O alcance
ainda é forte e o controle é fraco. A arena de 10 a 20 lutadores (hoje `MAX` é 6) precisa da sua própria medida, porque
lá o poder em área vale mais.

**A garra (30/11/2026, o dono: "por que garra por segundo? isso acabaria com arcano").** Ele tinha razão. A garra fixa de
um golpe por segundo cortava todo mundo que bate mais de uma vez por segundo, inclusive o arcano (2 golpes/s no nível 300).
Medido no nível 300 (poderes por minuto, a média contra os outros cinco):

| Garra | Golpe | Tanque | Arcano | Alcance | Veloz | Controle |
|---|---|---|---|---|---|---|
| Por golpe, como hoje | 7,7 | 7,8 | 29,8 | 13,0 | **19,1** | 19,4 |
| Por segundo (1 golpe/s) | 5,9 | 8,4 | **18,0** | 11,4 | 7,1 | 13,1 |
| Cheia até o ritmo do centro do nível (`GARRA_CENTER`) | 7,7 | 7,9 | **30,1** | 13,3 | 10,9 | 19,9 |

A regra que fica é a terceira: só o ritmo **acima do ritmo médio do nível** deixa de encher a garra. O arcano, que bate mais
devagar que a média, não perde nada, e o veloz deixa de soltar poder como o arcano (de 19 para 11 por minuto). Com ela, o
arcano vence 79% e o veloz 29%: o ajuste que falta é no tamanho do poder e do golpe, não na frequência.

**Sem tetos, com as contas da defesa (30/11/2026, o dono: "tira os tetos tudo, deixa igual na defesa do mapa e faz um novo
teste"; `--regras defesa`).** O ritmo, o alcance, o crítico, a cadência do poder (piso de 2, o da defesa) e a lentidão saem
das contas de `petdefense.fighter`, os talentos multiplicam inteiros e os efeitos não têm teto de tempo nem de força. A força
bruta segue a da arena. Medido no nível 300 (40 lutas por linha):
- as lutas duram de 2 a 4 s (o tanque, 11 a 15 s); hoje, de 3 a 26 s;
- o tanque vence 98% dos outros cinco; o golpe, 10%; o veloz, 28%;
- o veloz e o alcance soltam 65 a 69 poderes por minuto, e o arcano 27: quem bate rápido vira o arcano;
- sem o piso de 50% do acerto, a esquiva vira absoluta: o golpe acerta 0% contra o generalista. Com o piso, acerta 18%;
- o mesmo jeito, um estágio acima contra um abaixo: 88% a 100%, em 1 a 4 s.

Tirar os tetos não entrega o contrato de identidade: o veloz solta mais poder que o arcano, o golpe não acerta e o tanque
volta a ser imortal. O que se aproveita: o ritmo e o alcance sem teto mostram o quanto cada build puxa, e a régua guarda a
regra para comparar.

## 11. A regra livre (30/11/2026, o dono: "os tetos deveriam ser a exceção da exceção")

O pedido: nenhum teto, nem na defesa; quem estiver forte demais ganha uma **contrapartida**, não um teto; "o que não pode é
todo mundo soltar a mesma quantidade de poder ou atacar na mesma velocidade, distância, força, ou defender, dar lentidão,
velocidade de movimento, desviar, espinho". E o poder, que não muda com a build, serve de alavanca de equilíbrio.

**A regra (`--regras livre`, só na régua):**

| Atributo | Como fica | Por quê |
|---|---|---|
| Ritmo, golpe, poder, vida | absolutos, sem teto (o ritmo passa de 5/s: o passo da luta dá vários golpes) | crescem com o nível e com o treino |
| Duração da luta | a vida da arena cresce com o ritmo médio do nível (e 2,5× a de hoje) | sem isso, a luta encurta com o nível |
| Alcance, passos | pela razão da força sobre a média das seis | a areia tem 100 de largura: um alcance absoluto passa de 300 no fim (é a geometria, não um teto) |
| Garra do poder | 6 × (média ÷ inteligência), × 0,85 por golpe a menos dos talentos, sem piso | o arcano solta muito mais, e o resto menos |
| Acerto e esquiva | curva logística da razão destreza ÷ velocidade, sem piso nem teto | nunca vira 0% ou 100% |
| Defesa | segura conforme o golpe que chega (`a ÷ (a + 5 × golpe)`) | o golpe forte fura; o tanque não fica imortal |
| Guarda, lentidão | dividem (`÷ (1 + x)`), em vez de subtrair | sobem sempre e nunca chegam a 100% |
| Espinhos, eco, roubo de vida, efeitos | sem teto (nem `petpower.CAPS`) | |
| Preso e atordoado | sem teto de tempo; repetido em 4 s, cada um dura a metade do anterior | o retorno decrescente do PvP no lugar da imunidade |

**As contrapartidas medidas:**
- **Velocidade:** a garra por golpe cai com o ritmo acima do médio do nível (`(médio ÷ ritmo)^0,7`): bate muito mais, sem virar
  o arcano;
- **Alcance:** bater andando de costas a 40% (`BACK_RATE`) e errar mais na ponta (`FAR_MISS` 0,6);
- **Cadência do poder:** o poder que sai mais vezes bate menos (`(garra ÷ 6)^0,5`).

**O que cada um faz no nível 300** (o do administrador, 276, e as builds do mesmo tamanho): ritmo 11,5 (o dele), 20,7 (veloz),
4,9 (alcance), 4,7 (arcano), 3,8 (tanque); alcance 42 (alcance) contra 11 a 14; garra do poder 0,9 (arcano) contra 5,3 (o
dele) e 9,4 (tanque); golpe 4.215 (o dele) contra 366 (arcano); vida 265 mil (tanque) contra 96 mil; espinhos 0,38 (tanque).
O crítico dele cai de 62% para 35%, porque a destreza dele é baixa (o crítico passou a ser pela razão).

**A arena de verdade (seis, um de cada build, todos contra todos, quem cai volta em 10 s; 60 ciclos):**

| | Golpe | Tanque | Arcano | Alcance | Veloz | Controle |
|---|---|---|---|---|---|---|
| Hoje, nível 300: a parte dos pontos | 18% | 24% | 17% | 14% | 14% | 14% |
| Livre com as contrapartidas, nível 90 | 16% | 18% | 18% | 16% | 18% | 14% |
| Livre com as contrapartidas, nível 300 | 18% | 18% | 16% | 18% | 17% | 14% |

**Os duelos (um contra um) ficam de pedra-papel-tesoura forte** (nível 300, a média contra os outros cinco): golpe 30%,
tanque 79%, arcano 64%, alcance 61%, veloz 61%, controle 3%, com lutas de 16 a 25 s. O desafio de um contra um precisa de
contrapartidas no tanque e de um papel para o controle.

**Na defesa:** o único teto que os bichinhos de verdade alcançam é o piso do poder (a cada 2 golpes). Sem ele, e sem
`petpower.CAPS`, o muro muda pouco: o do administrador vai de 3.068 para 3.060, o da conta sintética de arcano de 390 para 440,
e as outras ficam iguais.

**A garra do poder na defesa (30/11/2026, o dono: "os bichinhos chegando no teto de 2 golpes não deveria acontecer se não
for arcano; não tá baixa a garra necessária?").** Tá: a conta de hoje (`7 − inteligência ÷ 150`) usa a inteligência absoluta,
então qualquer bichinho com uns 750 de inteligência chega no piso de 2, seja qual for a build. Com a garra pela razão (6 a 7 ×
a média das forças ÷ a inteligência, × 0,85 por golpe a menos dos talentos, sem piso) e a contrapartida da velocidade
(`scripts/bichinho_garra.py`):

| Na defesa | Hoje | Pela razão | E a velocidade |
|---|---|---|---|
| O bichinho do administrador (276, golpe) | 2 de garra · 150 poderes/min | 6,2 · 49/min | 6,2 · 26/min |
| Golpe, alcance (300) | 2 · 150/min | 9,9 · 30/min | 9,9 · 30/min |
| Tanque (300) | 2 · 124/min | 11,0 · 22/min | 11,0 · 22/min |
| Veloz (300) | 2 · 150/min | 8,4 · 36/min | 8,4 · 12/min |
| Arcano (300) | 2 · 150/min | **1,1 · 280/min** | 1,1 · 280/min |

O muro quase não muda (o do administrador fica em 3.068), porque na defesa quem não é arcano ganha a luta com o golpe. Não
precisa de talento que piore a garra: a build decide (a inteligência sobre as outras forças), os talentos de cadência
continuam valendo para quem os escolhe, e a velocidade já paga a sua contrapartida.

## 12. A quarta direção: as forças como hoje, a escala pelo Poder e o equilíbrio nos talentos (30/11/2026)

O dono, sobre a regra livre: "não gosto de amarrar o balanceio ao nível, já temos o poder dos itens que de certa forma é
amarrado ao nível e ele já tem função de balanceio, avaliar pôr por ele" e "você voltou a amarrar tudo em status, não tá
legal, e colocar tetos/% neles".

**O que a regra livre errou (não repetir):**
- A vida da arena e a garra cresciam com o "ritmo médio do nível".
- O alcance, os passos, o crítico, a mira, a lentidão e a garra viraram razões novas entre as forças, cada uma com a sua
  conta.
- As contrapartidas eram regras para todos (bater de costas, errar na ponta, o poder mais fraco pela cadência), e não
  dos talentos.
- O crítico dele caía de 62% para 35%.
- Ele tinha sugerido o talento ("penalizar a garra em algum talento"), e a resposta foi uma fórmula da inteligência.
- A seção 11 conclui "não precisa de talento que piore a garra": isso está errado.

**A escada:** a proposta para no degrau 2, ligar o que existe. Ela liga três coisas:
- **O Poder dos itens** já entra na arena (`GEAR_K`) e passa a ser a escala dela.
- **O padrão das contrapartidas** já existe na Fúria, no Arcano, no Firme, no Canalizar, na Ponta da Lança e na Guarda
  Arcana, e se estende a mais quatro talentos.
- **A trilha dos talentos** (`pettalents.lean`) já decide o tempero do arcano e passa a decidir o preço da garra.

Duas contas mudam de forma (degrau 3), sem mudar o que medem: o acerto e a defesa. Não se cria nada.

**O que os jogos do gênero ensinam:**
- **A escala pelo poder do item, não pelo nível.** No Diablo IV, desde a temporada 6, os monstros não têm mais nível: a
  força deles segue a dificuldade, e o dano e a armadura do item crescem em linha com o poder dele
  ([The Nerd Stash](https://thenerdstash.com/diablo-4-season-6-equipment-item-power-farming-guide-itemization-changes-explained/),
  [PC Gamer](https://www.pcgamer.com/diablo-4-item-power-breakpoints)).
- **O talento forte paga uma contrapartida.** No Path of Exile, as passivas-chave trocam uma força por uma fraqueza:
  - a Técnica Resoluta nunca erra, mas nunca dá crítico;
  - o Point Blank bate mais forte de perto e mais fraco de longe.

  ([PoE Wiki, Resolute Technique](https://www.poedb.tw/us/Resolute_Technique), [PoE Wiki, Point Blank](https://poewiki.net/wiki/Point_Blank))
- **A defesa é contra o tamanho do golpe** (a seção 3): sem isso, a defesa absoluta vira imortalidade.

**A regra (`--regras poder`, só na régua; os números padrão de `scripts/arena_tetos.py` são os recomendados):**

| | Hoje | Proposta | Por quê |
|---|---|---|---|
| **As forças** (ritmo, alcance, passos, golpe, poder, vida, crítico) | as contas de hoje, com teto: 3 golpes/s, alcance 45, passos 24 | as mesmas contas, sem teto. O que a Ficha mostra é o que vale | nenhum número da Ficha cai. O crítico segue as faixas aprovadas |
| **A escala** (a duração da luta) | a vida não cresce com nada além das forças | a vida da arena cresce **1/15 por ponto de Poder dos itens** (o número da Ficha) | o Poder anda com o progresso (perto de 35 no nível 30, de 135 no 75 e 929 no seu, no 278) e não muda com a build. Sem ele, a luta encurta com o nível; com ele, dura parecido do 30 ao 300 |
| **A areia** | 100 de largura; o alcance para em 45 | o maior alcance da luta vale os 45 de hoje, e o alcance e os passos de todos se medem nessa areia | é geometria: o número de ninguém muda, e quem alcança mais continua alcançando mais |
| **A garra do poder** | 6 na arena e 7 na defesa, menos 1 a cada 120 (ou 150) de inteligência, com piso de 4 e 2 | **8 de garra; 6 para quem é da trilha do arcano**. Os talentos e as escolhas mexem como hoje. A inteligência deixa o poder mais forte (como já deixava), não mais frequente | só o arcano chega perto de 2, em qualquer nível. O arcano completo solta um poder por golpe, e o que passaria disso vira força do poder |
| **O acerto** | `.85 + (destreza − velocidade) ÷ 350`, entre 50% e 98% | `destreza ÷ (destreza + 0,18 × velocidade)`: com as duas iguais, 85% | é o mesmo duelo de forças, numa conta que nunca chega a 0 nem a 100% |
| **A defesa** | `100 ÷ (100 + 0,45 × defesa)`, menos a mira da destreza (até 40%) | segura conforme o tamanho do golpe que chega, e a mira sai | medido: com a defesa de hoje sem teto, o tanque vence de 67% a 100% das arenas no nível 300 |
| **A lentidão em volta** | `defesa ÷ 1.500 × talentos`, com teto de 50% | 5% vezes os talentos (Pele de pedra, Guarda, Titã, Montanha) | a defesa absoluta vezes os talentos passaria de 100% |
| **Guarda, espinhos e `petpower.CAPS`** | tetos de 0,35, 0,25 e 0,6 | sem teto | os kits somam até 0,35 a 0,40 |
| **O preso e o tonto** | 3 s e 2 s | **a exceção**: o tempo máximo fica. Repetido em até 4 s, dura a metade, e o que passa do máximo vira lentidão de 40% | sem ele, o cipó do controle dura 16 s, e todos ficam presos de 30% a 44% da luta. É a proteção contra o controle permanente pedida no começo |
| O empilhamento dos talentos (`SOFT`) | — | fica como hoje | com os talentos inteiros, o arcano foi a 25% dos pontos. Fica para a etapa da árvore nova |

**As contrapartidas nos talentos:**

| Talento | Hoje | Proposta |
|---|---|---|
| Ímpeto | Bate 15% mais rápido | e o poder sai um golpe depois (dois no grau IV, o espelho do Foco). É a sugestão do dono |
| Cadência (20) | Bate 25% mais rápido | e o poder sai um golpe depois |
| Oráculo (60) | O poder sai dois golpes antes e bate 30% mais forte | O poder sai dois golpes antes (sem o reforço) |
| Foco, Arcano, Ampulheta e Oráculo, **na arena** | adiantam o poder | cada golpe adiantado deixa o poder 15% mais fraco: o arcano solta muito mais, cada um mais fraco ("em magias é porrada não tão forte") |

**A arena de verdade** (seis, um de cada build, todos contra todos, quem cai volta em 10 s; 60 ciclos; a parte dos
pontos):

| | Golpe | Tanque | Arcano | Alcance | Veloz | Controle | Preso ou tonto |
|---|---|---|---|---|---|---|---|
| Hoje, nível 90 | 16% | 22% | 19% | 16% | 13% | 14% | de 10% a 39% (o tanque) |
| Proposta, nível 90 | 15% | 19% | 21% | 16% | 12% | 16% | de 12% a 20% |
| Hoje, nível 300 | 14% | 23% | 18% | 15% | 15% | 14% | de 12% a 63% (o tanque) |
| Proposta, nível 300 | 19% | 21% | 17% | 16% | 14% | 13% | de 9% a 19% |

A parte de cada build fica parecida com a de hoje. A diferença é que cada uma passa a ter o próprio eixo. No nível 300,
contra as outras do mesmo tamanho:
- **Ritmo:** o veloz faz 27 golpes/s; os outros, de 5 a 6.
- **Alcance:** o de alcance chega a 298; os outros, de 70 a 78.
- **Poder:** o arcano solta 85 por minuto; os outros, de 12 a 32.
- **Vida:** o tanque tem 1,05 milhão; os outros, 247 mil. Os espinhos dele devolvem 38%.

Hoje, todos têm 3 golpes/s, alcance 45 e o poder a cada 4.

**Os duelos** continuam de pedra-papel-tesoura forte. A média de cada build contra as outras cinco:

| | Golpe | Tanque | Arcano | Alcance | Veloz | Controle |
|---|---|---|---|---|---|---|
| Nível 90 | 70% | 80% | 71% | 10% | 47% | 15% |
| Nível 300 | 60% | 100% | 20% | 61% | 57% | 0% |

- **O tanque** vence todos os duelos no nível 300, como hoje, em lutas de 60 s. O duelo precisa de um talento contra o
  tanque. Isso fica para a etapa de ajuste.
- **O nível** ainda manda: um estágio acima vence 100% das vezes.

**O seu bichinho** (nível 278, Poder 929), na arena:

| | Vida | Golpe | Ritmo | Alcance | Passos | Poder a cada | Crítico |
|---|---|---|---|---|---|---|---|
| Hoje | 3.496 | 2.927 | 3,0 | 45 | 24 | 4 | 62% |
| Proposta | 220.076 | 2.927 | 11,5 | 69 | 78 | 9 | 62% |

**Na defesa** (só a garra pelos talentos e a contrapartida do ritmo; `scripts/bichinho_garra.py`):

| Na defesa | Hoje | Proposta |
|---|---|---|
| O do administrador (278, golpe) | a cada 2 · 150/min · muro 3.057 | a cada 9 · 33/min · muro 3.040 |
| Conta sintética de tanque (75) | a cada 6 · 13/min · muro 473 | a cada 8 · 10/min · muro 468 |
| Conta sintética de arcano (75) | a cada 2 · 35/min · muro 256 | a cada 2 · 35/min · muro 256 |
| Conta sintética de golpe (75) | a cada 7 · 19/min · muro 632 | a cada 10 · 14/min · muro 632 |
| Tanque sintético (300) | a cada 2 · 124/min · muro 109 | a cada 8 · 31/min · muro 89 |

**Os riscos:**
- **O farm pesa mais na arena:** com o Poder 929, a sua vida na arena é 63 vezes a de hoje. Um bichinho de nível
  parecido com menos itens fica bem mais frágil. A alternativa neutra é a vida pelo Poder médio da luta.
- **O tanque de nível alto perde muro na defesa:** o sintético do nível 300 perde 18% (109 → 89), porque o poder dele sai
  a cada 8, e não a cada 2. Os bichinhos de verdade medidos perdem de 0% a 1%.
- **A reprise:** no nível 300, o veloz bate 27 vezes por segundo, e a reprise precisa juntar os golpes do mesmo passo.
- **O duelo:** o tanque vence todos (seção acima).
- **O que a régua deixa de fora:** ela usa os talentos de três graus e os kits sintéticos. A árvore nova fica de fora, e
  o Poder dos sintéticos é o típico do nível.

**As etapas (cada uma num commit, com testes do comportamento):**
1. A arena sem teto: as forças, a vida pelo Poder, a areia, o acerto, a defesa e a lentidão; o preso e o tonto com a
   exceção.
2. A garra pelos talentos, na arena e na defesa, e as contrapartidas do Ímpeto, da Cadência, do Oráculo e dos que adiantam
   o poder.
3. A Ficha explica a regra (a parte visual com o `bichinho-arte`) e a reprise junta os golpes.
4. O ajuste do duelo contra o tanque e a medida com a árvore nova.
5. A defesa sem o limite de 5 golpes por segundo, separada, com o muro e a economia.

### 12.1 O que entrou no jogo (30/11/2026)

O dono aprovou as três decisões:
1. a vida pelo Poder de cada um;
2. a exceção do preso e do atordoado, "desde que quem invista em talento pra isso tenha vantagem sobre quem não invista";
3. as contrapartidas "se for o que foi medido e apresentado".

A régua passou a rodar sobre o código do jogo, e as regras em estudo ficam no commit `b635bae`. Os bichinhos de mentira
levam o Poder típico do nível (`STAGE_POWER`): sem ele, a vida não cresce e a medida sai errada (no nível 300, o alcance
ia a 27% dos pontos).

**A condição do dono, medida** (o mesmo kit de controle, com três graus de Raiz funda ou com três de Brilho):

| Sobra do preso além de 3 s | Arena de seis, nível 90 | Arena de seis, nível 300 | Duelo frente a frente, nível 90 |
|---|---|---|---|
| Lentidão de 40% | Raiz 15% · Brilho 17% | 14% · 14% | 17% |
| **Lentidão de 60% e +50% de dano levado (entrou)** | **17% · 17%** | **15% · 16%** | **47%** |
| Lentidão de 70% e +80% de dano levado | 17% · 18% | 15% · 16% | 50% |

Os números que entraram:
- a sobra vira lentidão de 60% e +50% de dano levado (`TRIP` 0,6 e `TRIP_VULN` 0,5);
- o retorno decrescente: o mesmo controle repetido até 4 s depois dura a metade (`DR_K` 0,5 e `DR_WIN` 4);
- a vida cresce 1/15 por ponto de Poder (`POWER_HP` 15);
- o acerto usa `HIT_K` 0,18;
- a areia: o maior alcance da luta vale 45 (`ZOOM` 45);
- cada golpe adiantado deixa o poder mais fraco (`FREQ_K` 0,85);
- a garra custa 8, e 6 na trilha do arcano (`petpower.GARRA` e `GARRA_ARCANO`).

**A arena de seis com o código do jogo** (60 ciclos; a parte dos pontos):

| | Golpe | Tanque | Arcano | Alcance | Veloz | Controle |
|---|---|---|---|---|---|---|
| Nível 90 | 15% | 20% | 21% | 15% | 11% | 18% |
| Nível 300 | 17% | 21% | 18% | 16% | 15% | 15% |

**O duelo** (a média contra os outros cinco):

| | Golpe | Tanque | Arcano | Alcance | Veloz | Controle |
|---|---|---|---|---|---|---|
| Nível 90 | 68% | 79% | 69% | 11% | 34% | 31% |
| Nível 300 | 60% | 100% | 16% | 61% | 57% | 3% |

**Na defesa:** as quatro contas medidas ficam com o mesmo muro:
- o administrador fica em 2.560, na Gruta, com o poder a cada 9 em vez de 2;
- a conta sintética de tanque, 468;
- a de arcano, 256;
- a de golpe, de 630 para 638.

### 12.2 O poder acompanha o Poder dos itens (30/11/2026)

**O que o dono viu:** no um contra um, o Dante (um arcano de outra conta) dava "praticamente zero de dano" no Taku, o
bichinho do administrador; antes, quase todo poder dele derrubava o Taku de uma vez. Ele pediu: "e se escalar melhor o
poder dos itens pro golpe arcano?", e que a calibragem olhasse o jokenpô e um Dante com os talentos que faltavam.

**A causa** (20 lutas por regra, `petarena.brawl` com os dois do banco):

| | Antes (`51538cf`) | Com a arena sem teto (`0eff56a`) |
|---|---|---|
| Vida do Taku | 3.516 | 221.334 (63 vezes) |
| Força do poder do Dante | 5.042 | 1.956 |
| Maior poder dele no Taku | 59% da vida | 1,6% da vida |

A vida cresce 1/15 por ponto de Poder (no Poder 929, 63 vezes), e o golpe e o poder só 0,2% por ponto (`GEAR_K`, 2,9
vezes). O golpe compensa com o ritmo sem teto; o poder sai no máximo um por golpe, com 0,6 s de espera depois, e não
compensa. Quem tem Poder alto fica quase imune ao arcano.

**A correção:** o poder ganha a escala da vida elevada a uma fração (`POWER_SCALE`):
`(1 + Poder ÷ 15) ^ POWER_SCALE`. O golpe comum fica como estava.

**A calibragem pelo jokenpô** (`docs/decisoes.md`, 16/11: o tanque vence o golpe 68%, o golpe vence o arcano 64%, o
arcano vence o tanque 60%), nas builds sintéticas iguais em tudo menos na build (`arena_tetos.py triangulo`):

| Fração | Nível | Tanque vence golpe | Golpe vence arcano | Arcano vence tanque |
|---|---|---|---|---|
| 0 (antes) | 90 | 100% | 95% | 100% |
| 0 (antes) | 300 | 100% | 100% | **0%** |
| **0,1** | 90 | 100% | 60% | 100% |
| **0,1** | 300 | 100% | 98% | 72% |
| 0,15 | 90 | 100% | **40%** | 100% |
| 0,15 | 300 | 100% | 92% | 100% |

Sem a fração, o triângulo estava quebrado no nível 300 (o tanque vencia o arcano, e o arcano vencia 16% dos duelos).
Com 0,1, as três setas apontam para o lado certo nos dois níveis. Com 0,15, o arcano já vence o golpe no nível 90.

**A arena de seis com 0,1** (60 ciclos; a parte dos pontos): nível 90, golpe 15%, tanque 20%, arcano 22%, alcance 16%,
veloz 12%, controle 16%; nível 300, 14%, 19%, 21%, 17%, 13% e 16%.

**O par real, como conferência** (não como régua). O Dante foi posto no nível do Taku (282, com o ganho de lendário
desses níveis), com cada item no nível do item do mesmo tipo do Taku (Poder 931 contra 929) e com os 14 pontos de
talento gastos pela árvore (Alento arcano V, Canalizar completo, Fogo vivo II):

| Fração | Taku vence | Duração | O Dante tira |
|---|---|---|---|
| 0 | 29 de 30 | 16,2 s | 71% |
| 0,05 | 14 de 30 | 14,2 s | 92% |
| 0,1 | 1 de 30 | 9,7 s | 99% |
| 0,15 | 0 de 30 | 5,9 s | 100% |

O par não mede o jokenpô: o Dante é lendário (2,5 vezes a força por nível) e o Taku é comum, e o Dante tem quase o
dobro da vida. Com 0,1 a luta dura uns 10 s, sem derrubar de uma vez. O Dante de verdade (nível 213, Poder 319) segue
perdendo para o Taku em todas as lutas, mas tira 6% da vida dele, e não 2%.

**O que fica fora do lugar:**
- O duelo continua tudo ou nada: o tanque vence o golpe 100% e o golpe vence o arcano 98% no nível 300, e a meta é de
  60% a 70%. A fração acerta o sentido das setas, não o tamanho.
- A espera de 0,6 s depois do poder (`power` em `brawl`) segura o ritmo do arcano: trocá-la por um golpe do ritmo de
  quem solta virou o par igual de 30 a 0 para 0 a 30. Fica para uma etapa própria, medida junto com a fração.
- A arena de seis tem todas as builds com o mesmo Poder, então não mede quem tem Poder maior. Com a fração, o Poder alto
  ajuda um pouco mais quem vive do poder (o arcano e o controle).
- A defesa não muda (ela tem a conta dela, `petdefense.fighter`).
