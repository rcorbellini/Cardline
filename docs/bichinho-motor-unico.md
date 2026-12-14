# Um motor só: o lutador, a ficha do chefão e o contexto como dados (proposta, 09/12/2026)

O dono (09/12/2026): "a ideia era que fosse uma engine única, reaproveitada em cada contexto pra facilitar nosso
balanceamento". E, depois da primeira medida: "quando me refiro em engine é a engine do player, ou seja [...] como o
player ataca, com que frequência ele ataca, como funciona seu crítico, como o poder funciona, como os talentos e elemento
dele funciona. Outra coisa é a engine dos chefes [...] a base, como os poderes que ele tem, as características como os
status deles [...] mas eles têm aplicabilidade diferente em certos contextos: o evento ele é nivelado, no covil eles seguem
a escala do lvl do covil, na batalha dos 3 tem o enrage que potencializa e na rainha ainda não fechamos seu
dificultômetro. Mas idealmente deveria estar centralizado." E: "seria bom fazer apartado a mudança e começar a validar,
muito provável teríamos que fazer alguns ajustes de balanceamento desde o funcionamento do poder dos itens até ajustes de
dificuldade".

**A decisão (09/12/2026): a direção está aprovada, com a troca por strangler fig e execução em paralelo** (seção 5). O
trabalho fica num worktree à parte (`motor-unico`), e o jogo só muda quando cada contexto passa na comparação.

As réguas: `scripts/bichinho_motores.py` (o mesmo bichinho em cada motor, o "antes") e `scripts/bichinho_curvas.py` (as
curvas das forças, da sugestão #53, `docs/bichinho-sugestoes/53-curvas.md`).

## Resumo

- **Hoje não é um motor, são três**, com um pedaço em comum: o kit (`petdefense.kit`: as forças com o equipamento, os
  talentos, as escolhas únicas, os efeitos dos itens, a condição, o lugar e o tempo). Daí em diante, cada motor transforma
  o kit em golpe, vida e defesa com a sua própria conta.
- **O mesmo bichinho vale coisas diferentes em cada contexto.** O #90 (nível 125) tem 41% de crítico na defesa, 60% na
  arena e no Apito e 75% nos chefões. A roda dá 1,30 contra o fraco na defesa e 1,08 na arena e nos chefões, e o segundo
  elemento some nos chefões. O poder contra chefão não tem o efeito do elemento: a Brasa não queima e o Raio não salta.
- **O Apito mede a arena, não o jogo inteiro:** a Ficha e o treino mostram o crítico, o ritmo e a defesa da arena, que
  não são os da defesa nem os dos chefões.
- **A direção:** um lutador só (o motor do jogador), uma ficha por chefão (o motor do chefão) e o contexto como dados, uma
  tabela pequena com nome (o nivelado do evento, o grau do covil, a fúria da Reunião, a dificuldade da Rainha, a camada do
  PvP). É o que os jogos grandes fazem (seção 2). Na escada, é **juntar** (a capacidade 9 do mapa): três motores viram
  um, e sai mais do que entra.
- **A troca não para o jogo:** o lutador novo nasce ao lado do velho e primeiro reproduz os três de hoje com diferença
  zero. Cada contexto passa a usar o novo quando bate. Só depois cada diferença vira uma decisão medida, uma por commit.

## 1. O que existe hoje

### Quem usa cada motor

| Motor | Contextos |
|---|---|
| **Defesa** (`petdefense.fighter` + `simulate`) | as levas, o Forte, a caça (sobrevivência), o chefão a cada dez níveis; o cerco do chefão de evento só como reserva |
| **Arena** (`petarena.fighter` + `brawl`) | a Arena, a Noite da Arena, o Professor Apito (`spar`) e a Ficha (`build`) |
| **Chefões** (`petreunion.brawler` + `fight`) | o chefão de evento (nivelado), o covil (nivelado, com a força medida pelo lutador da defesa), a Reunião e a Rainha (de verdade, com a conta côncava) |
| Conta fechada | o guardião da expedição: o dano por segundo da arena, com a roda da defesa (`pet.guard_force`) |

### As contas que mudam (`scripts/bichinho_motores.py regras`)

| | Defesa | Arena e Apito | Chefões |
|---|---|---|---|
| Golpe | 6 + 0,25·força | 10 + 0,20·força | = arena |
| Poder | 4 + 0,3·inteligência | 10 + 0,28·inteligência, mais fraco quando os talentos o adiantam (`FREQ_K`) | = arena |
| Item | multiplica inteiro, e o poder dele cresce em exponencial com o nível | logaritmo (`GEAR_K`), e a vida e o poder pela escala do Poder dos itens | evento e covil: nivelado (360 forças, itens no 30); Reunião e Rainha: o da arena, com o dano amansado (`tame`); **covil: a força medida pelo lutador da defesa** (`force`) |
| Talentos que multiplicam | inteiros, com teto (`petpower.CAPS`) | potência 0,7 (o poder, 0,65), sem teto | os da arena; a guarda até 0,6 |
| Ritmo | 0,8·(1 + velocidade/300) | 0,8·(1 + velocidade/250) | = arena |
| Alcance | 9 + destreza/45 | 14 + destreza/22 | = arena |
| **Crítico** | faixas sobre destreza/2500 | faixas sobre 5% + destreza/500 | **sem faixas, até 75%** |
| Acerto | a esquiva fixa do monstrinho (a destreza não conta) | destreza contra a velocidade de quem leva | destreza contra uma velocidade fixa de 60 |
| **Roda** | 1,30 / 0,75, mais 0,10 do 2º elemento | 1,08 / 0,93, mais 0,05 | **1,08 / 0,93, sem o 2º elemento** |
| Defesa de quem leva | o monstrinho: uma fração fixa (até 0,8); o crítico fura a metade | conforme o tamanho do golpe (`through`), e a guarda | = arena, com a defesa de cada chefão (`DEFENSE`) |
| Vida | 40 + 3·vida + defesa, vezes o item e a condição | 150 + 2·vida + 0,5·defesa, vezes a escala; a condição não conta | = arena; o golpe do chefão é uma fração da vida do bichinho do meio |
| **Efeito do elemento no poder**, o tempero do arcano, a Estrela | sim | sim (o fogo 0,4, o atordoado 0,5) | **não existe** |
| Sorte no dano | nenhuma | ±15% | nenhuma |
| **O poder e o golpe** (11/12/2026) | o poder toma o lugar do golpe | o poder toma o lugar do golpe | **o poder soma ao golpe** (o golpe sai inteiro) |
| O único do item | `pve` | `pvp` | `pvm` |

### O mesmo bichinho em cada motor (`bichinho_motores.py fichas`, 09/12/2026)

| #90, nível 125 | Golpe | Poder | Ritmo | Crítico | Alcance | Vida |
|---|---|---|---|---|---|---|
| Defesa | 1,0·10¹⁹ | 2,5·10¹⁸ | 2,69 | 41% | 28,6 | 6,1·10¹⁹ |
| Arena e Apito | 950 | 368 | 2,82 | 60% | 49,8 | 46 mil |
| Evento e covil (nivelado) | 95 | 39 | 1,02 | 25% | 18,7 | 1.140 |
| Reunião e Rainha | 950 | 368 | 2,82 | **75%** | 49,8 | 46 mil |

Os números da defesa vão a 10¹³⁷ no bichinho de nível 351: é o problema que fez o WoW espremer os números quatro vezes e o
Diablo 3 parar o Greater Rift no 150 (seção 2).

## 2. O que os jogos ensinam

| A nossa peça | Como eles resolvem | O argumento |
|---|---|---|
| O jogador no PvE e no PvP | O WoW marca o ajuste "in PvP combat" em cima da mesma habilidade ([o fórum](https://us.forums.blizzard.com/en/wow/t/abilities-that-behave-differently-in-pvp-combat/897388)); o Destiny 2 separa o dano "contra combatentes" ([a prévia de The Final Shape](https://bungie.net/7/en/News/article/tfs-abilities-tuning-preview)) | um kit só; a diferença do modo é um multiplicador com nome, por cima |
| O evento nivelado | O FFXIV desce o personagem ao nível da luta e põe o item no teto dela ([Level Sync](https://ffxiv.consolegameswiki.com/wiki/Item_level_sync)) | o personagem e as contas continuam os mesmos; só a entrada é nivelada |
| O covil pelo grau | O Mythic+ do WoW dá de 7% a 10% de vida e de dano aos inimigos por nível da chave, com afixos da semana ([Blizzard](https://worldofwarcraft.blizzard.com/news/24174877/)); o Pit do Diablo 4 sobe um nível de monstro por tier ([Maxroll](https://maxroll.gg/d4/resources/pit-guide)) | **quem escala é o monstro, nunca a conta do jogador** |
| A Rainha | Os chefões uber do Path of Exile ([3.27](https://mobalytics.gg/poe/guides/new-uber-bosses-in-3-27)); o mesmo chefão em Normal, Heroico e Mítico no WoW, com o Mítico de grupo fixo ([dificuldades](https://warcraft.wiki.gg/wiki/Instance_difficulty)) | a versão difícil é a mesma ficha, com mais números e mais mecânica |
| A multidão | O Monster Hunter aumenta a vida conforme o número de jogadores ([o wiki](https://monsterhunterworld.wiki.fextralife.com:443/Multiplayer); dado de fã) | uma regra só, como o nosso `crowd_k` |
| O preço de separar | O GW2 tem 1.455 habilidades com valores diferentes por modo ([a categoria](https://wiki.guildwars2.com/wiki/Category:Split_skills)); os jogadores reclamam da dica errada, do ritmo que desorienta e de "nunca deveria ser o método padrão" ([o fórum](https://en-forum.guildwars2.com/discussion/30358/please-be-careful-with-split-balancing-it-should-never-be-the-go-to-method)) | cada regra por modo é uma dívida de manutenção, e a Ficha passa a mentir |
| Os números enormes | O WoW espremeu os números quatro vezes, porque a vida dos chefões batia no limite do inteiro de 32 bits ([stat squish](https://warcraft.wiki.gg/wiki/Stat_squish)); o Diablo 3 parou o Greater Rift no 150 ([Developer Insights](https://us.forums.blizzard.com/en/d3/t/developer-insights-128/11688?page=2)) | a escala do item precisa ser uma só, e a do logaritmo (a da arena) é a saudável |
| A troca sem parar o sistema | O strangler fig ([Martin Fowler](https://www.martinfowler.com/bliki/StranglerFigApplication.html)) e a execução em paralelo ([o padrão](https://herrera-ignacio.github.io/architect-handbook/legacy/architectures/microservices/splitting-monolith/parallel-run)): o velho vale, o novo roda ao lado e é comparado, e a troca é parte a parte | a forma de fazer em separado e validar |

**O limite do princípio:** o PvE e o PvP são mesmo diferentes, e a Bungie ajusta os dois em separado. A camada por
contexto continua existindo, só que pequena, com nome e mostrada na Ficha.

## 3. A escada

Parou em **juntar** (a capacidade 9 do mapa: "fundir o que se repete"). O que se reaproveita:
- o kit (`petdefense.kit`), que já é comum aos três;
- o lutador da arena (`petarena.fighter`) como a base do lutador único: é o mais novo, sem teto, com a escala em logaritmo,
  e os chefões já o usam;
- as faixas do crítico (`petpower.crit`, `CRIT_BANDS`), a defesa pelo tamanho do golpe (`petarena.through`) e o acerto pela
  razão (`hit_chance`): as três curvas que a arena já tem viram as curvas do jogo;
- o efeito do elemento da arena (`affect`) e o combo (`petpower.COMBO_CHANCE`, `petdefense.weakness`).

Nada novo para quem joga: nenhum recurso, tela ou sistema. O orçamento de complexidade fica negativo (três contas de golpe,
três de crítico e duas rodas viram uma de cada).

## 4. A forma

- **O lutador** (o motor do jogador, um módulo só, provisoriamente `cardline/petfighter.py`): do kit para os números (o
  golpe, o poder e a cadência, o ritmo, o alcance, os passos, o crítico, o acerto e a esquiva, a defesa, a vida, os
  talentos e o elemento). As curvas moram aqui, uma vez (a sugestão #53). E a **resolução do golpe** (`strike`): acerta?
  crita? a roda, a defesa e a guarda de quem leva, o poder com o efeito do elemento e o combo. Os três campos de luta
  (`simulate`, `brawl`, `fight`) ficam, porque o lugar, a arena e o chefão são campos diferentes, mas chamam o mesmo lutador
  e o mesmo golpe.
- **O perfil do contexto** (dados, uma tabela): o que cada contexto faz com o lutador, sempre por cima e com nome. O
  nivelado (evento), a escala do grau (covil), a multidão (`crowd_k`), a camada do PvP (a arena: o empilhamento suave, a
  sorte no dano, o fogo e o atordoado mais fracos entre bichinhos), o contexto do único (`pve`, `pvp`, `pvm`) e o que a
  Ficha mostra.
- **A ficha do chefão** (o motor do chefão; quem guarda é o agente `bichinho-chefoes`): a base de cada um (a vida relativa,
  a defesa e a guarda, os golpes, o momento, o jeito) e o perfil de cada contexto por cima: o evento (nivelado), o covil (o
  chefão escala pelo grau; **hoje é o bichinho que escala**, pela força medida no lutador da defesa), a Reunião (os papéis
  e a fúria) e a Rainha (a dificuldade, ainda aberta).

## 5. Como trocar sem quebrar: strangler fig e execução em paralelo

| Etapa | O que faz | O jogo muda? | Como se valida |
|---|---|---|---|
| 0 | A régua dos motores (`bichinho_motores.py`) e esta proposta | não | — |
| 1 | O lutador único ao lado dos três, com um perfil por contexto que **reproduz os três de hoje** | não | a régua compara o lutador novo com cada um dos três, campo a campo, nos bichinhos do banco e nas contas sintéticas: diferença zero |
| 2 | Cada contexto passa a chamar o lutador novo (a defesa, a arena e o Apito, os chefões, a expedição), um commit por contexto | não (diferença zero) | a mesma régua, e as lutas gravadas (`pet_live`, `pet_battles`) refeitas iguais |
| 3 | A resolução do golpe única (`strike`), do mesmo jeito: primeiro diferença zero, depois cada campo chama | não | as lutas gravadas refeitas iguais |
| 4 | **Convergir:** cada diferença do perfil (seção 6) vira uma decisão do dono, medida, uma por commit | sim, uma regra por vez | o antes e o depois de cada uma: o muro, a arena (`arena_balance.py`), o covil, a Reunião e o evento |
| 5 | A ficha do chefão e o perfil de cada contexto (com o `bichinho-chefoes`) | sim | as réguas dos chefões, chefão a chefão |
| 6 | A defesa e a escala do item: o item em logaritmo também na defesa (espremer os números), com a conversão uma vez | sim | o muro de cada conta antes e depois (`bichinho_muro.py`) e a explicação na página |

As etapas 1 a 3 não mudam o jogo e podem ir à `main` sem publicar regra nova. As outras sessões mexem nos mesmos arquivos
(`petdefense`, `petreunion`, `petlive`): por isso o lutador nasce num módulo à parte, e cada troca de chamada é um commit
pequeno, refeito sobre a `main` do dia.

## 6. As diferenças a convergir (etapa 4)

Cada linha é uma decisão do dono, com a medida na hora. A recomendação de partida está ao lado.

| Diferença | Hoje | A recomendação de partida | Quem sente |
|---|---|---|---|
| O crítico nos chefões | sem faixas, até 75% | as faixas, como em todo lugar | quem tem mais de 50% de bruto: os chefões caem mais devagar; recalibrar a vida (`HP_UNIT`, `LAIR_DPS`, `QUEEN_REF`) |
| O segundo elemento nos chefões | não conta na roda | conta, como na arena | o par que vence o chefão |
| O efeito do elemento no poder contra chefão | não existe | existe, com o peso de chefão no perfil (o fogo e o atordoado mais fracos, como entre bichinhos) | todo arcano; recalibrar a vida dos chefões |
| A roda: monstrinho × bichinho | 1,30 / 0,75 contra 1,08 / 0,93 | fica no perfil, com nome ("o monstrinho sente mais o elemento"): é uma decisão registrada | — |
| A conta do golpe, do poder, do ritmo e do alcance | duas | a da arena | a defesa (etapa 6) |
| O item | exponencial na defesa, logaritmo na arena | o logaritmo em todo lugar | a defesa (etapa 6), com a conversão |
| Os talentos que multiplicam | inteiros com teto na defesa, potência 0,7 sem teto na arena | uma regra; os tetos viram faixas (a #53) | o tanque e o arcano no fim |
| A condição (doente, faminto, triste) na vida | só na defesa | em todo lugar, ou em nenhum | — |
| O covil | ~~o bichinho escala pela força medida no lutador da defesa~~ | **feito em 14/12/2026:** o chefão escala pelo grau, como o Mythic+ | o covil inteiro (etapa 5) |
| A curva da defesa (a #53) | cada ponto vale mais que o anterior | linear, com a vida por ponto compensada | o tanque (−6% a −8%) |

## 7. Os riscos

- **O muro de todo mundo** depende da escala exponencial do item na defesa: a etapa 6 é a mais cara e vem por último, com
  a conversão e a explicação na página.
- **As calibrações** de hoje (a vida dos chefões, `HP_UNIT`, `LAIR_DPS`, `QUEEN_REF`, a régua do covil `LAIR_DMG`/`LAIR_HP`)
  foram medidas com os motores de hoje. Cada convergência que muda o dano pede a recalibragem no mesmo commit.
- **As outras sessões** editam `petdefense`, `petreunion` e `petlive` em paralelo (o worktree `chefoes-identidade` tem 182
  linhas no `petdefense`). O módulo à parte e as trocas pequenas reduzem o conflito.
- **O desempenho:** o lutador é chamado a cada rodada de cada conta. A régua mede o tempo do novo contra o velho.
- **A Ficha:** enquanto houver perfil, a Ficha mostra o número do contexto (a camada com nome), não um número só.

## 8. O que o dono decide

1. **Já decidido (09/12/2026):** a direção e a troca por strangler fig com execução em paralelo.
2. Na etapa 4, cada linha da seção 6, com a medida.
3. Na etapa 6, a escala do item na defesa (o logaritmo da arena) e a conversão.
4. A camada do PvP: fica, com nome, e a Ficha mostra o número de cada contexto?
5. A dificuldade da Rainha (o perfil dela na ficha do chefão), com o `bichinho-chefoes`.

## 9. A rodada de 10/12/2026: o que já convergiu e o que falta

O dono (10/12/2026): "faz uma rodada novamente de análises desse novo formato e veja o que temos e pendência pra ajustes de
balanceamento pro motor unificado". Medido no código no ar (`24896f9`: o foco, o mesmo ritmo nos três motores, a defesa fora
da vida e a casca do Golem), com as réguas da seção 8 do mapa. O "antes" da bateria é a cópia publicada `d6ca2ec`, de antes
do foco. **O motor em si não começou:** o worktree `motor-unico` não tem commit próprio, e as mudanças de hoje foram
feitas três vezes, uma em cada motor.

### O que já convergiu (sem o lutador único)

| Peça | 09/12 | 10/12 |
|---|---|---|
| A cadência | a defesa arredondava o ritmo para baixo; a arena e a Reunião guardavam os golpes da caminhada | a mesma nos três: o golpe fica pronto e espera |
| O ritmo | duas contas sem teto (o #72 batia 23 golpes/s) | `petpower.cadence` nas duas: o foco, as faixas (teto 5, ninguém chega) e o que elas tiram vira força. Os vivos: 0,73 a 2,15 golpes/s na arena, 0,52 a 2,45 na defesa |
| O alcance | duas contas sem teto (até 8,7 vezes a mediana) | `petpower.reach`, com as faixas de cada tela (45 na arena, 55 na defesa): 21,7 a 41,1 na arena e 12,8 a 39,9 na defesa |
| A defesa na vida | somava nos dois (0,5 e 1 por ponto) | fora dos dois, com a vida por ponto compensada (2,32 e 3,64) |
| A lentidão em volta | sem curva | as faixas do crítico (`petpower.slow`) |

Os chefões usam o lutador da arena (`petreunion.brawler`), então herdam o ritmo e o alcance.

### O que ainda separa os três (a seção 6, medida hoje)

| Diferença | Medido hoje (`bichinho_motores.py`) | O passo |
|---|---|---|
| O crítico nos chefões | o bruto até 75%, sem as faixas. Quem está no meio crita mais no chefão que na arena (#90 de 60% para 75%, #179 de 51% para 63%, #114 de 63% para 75%), e o topo crita menos (#163 de 83% para 75%) | etapa 4, dono |
| O crítico na defesa | outra conta (destreza ÷ 2.500, sem a base de 5%): mediana de 34% contra 60% na arena | etapa 4, dono |
| A roda | 1,30 / 0,75 na defesa; 1,08 / 0,93 na arena; nos chefões, sem o 2º elemento | etapa 4, dono |
| O acerto | três regras (a esquiva do monstrinho; a razão de destreza e velocidade; a velocidade fixa 60) | etapa 4 |
| O golpe e o poder | 6 + 0,25·força e 4 + 0,3·inteligência na defesa; 10 + 0,2·força e 10 + 0,28·inteligência na arena | etapa 6 |
| O item | exponencial na defesa: **o item é de 89% a 99,9% do muro** (sem os itens, o #163 vai de 3.891 a 56) e os talentos, de 0% a 4% (o #113 perde 28 de 680) | etapa 6, dono |
| Os talentos que multiplicam | teto na defesa; o Eco passa do teto em 2 bichinhos (0,73 contra 0,6) | etapa 4 |
| A condição na vida, o efeito do elemento no chefão, a sorte no dano | como na seção 6 | etapa 4, dono |
| O covil | o bichinho escala: o dano vai de 10¹⁴ a 10¹³² vezes o do nivelado | etapa 5 |

### Os ajustes de equilíbrio que esperam o motor (medidos hoje)

1. **O triângulo** (`arena_balance.py build`, nível 60, as mesmas forças; **com os kits de antes da árvore de talentos**, que
   nenhum bichinho vivo tem: pela árvore, os números são outros, na seção 10): o tanque vence o golpe em 85% e o arcano vence o
   tanque em 100%, como pedido. Mas o arcano também vence o golpe em 88%, quando o golpe deveria vencer. Era igual antes do
   foco (12% para o golpe). A régua nova (`arena_balance.py triangulo`) tira uma peça por vez e mostra a causa:
   - o arcano ganha com cinco peças de 20% a 38% cada, e as maiores são as duas que adiantam o poder em dois golpes (a
     escolha Arcano e o Oráculo, +38% cada; o Estouro, a Lua e o Canalizar, +27% cada);
   - as peças do golpe somam pouco: de 0% a 7% cada. **A Fúria atrapalha:** sem ela, o golpe vence o arcano 15 pontos a
     mais. A suspeita é o −10% de alcance, que custaria mais que o +25% de golpe contra quem luta de longe (falta medir);
   - contra o arcano, nenhuma peça do tanque muda o resultado (todas de −2% a 0%);
   - contra o golpe, o tanque se apoia nos espinhos (−57% sem eles) e na Montanha (−52%).
2. **O golpe veloz:** rende de 0,78 a 0,88 do golpe forte na arena e de 0,70 a 0,85 na defesa, e o forte vence o veloz em
   70% (62% antes do foco). Bate de 1,7 a 2,4 vezes mais rápido.
3. **O atirador** (quem treina destreza) perde de todos os jeitos de treinar, de 68% a 90%, como já perdia antes do foco
   (de 72% a 90%). A destreza rende quase nada a qualquer build (`docs/bichinho-forcas-foco.md`).
4. **Quanto dura uma vida:** na arena contínua simulada, 9,6 s no nível 30 sem itens, 23 s no 60 com épicos e 40 s no 120
   com épicos (a meta é de 20 a 30). O duelo do topo dá 26 s. Na Arena de verdade, depois da publicação, 73 s (3 bichinhos,
   69 ciclos; no dia 09/12, 60 s). Com os itens, a vida cresce mais que o golpe: o começo é rápido demais e o meio, lento
   demais.
5. **As escolhas que dominam** (nível 60, o resto igual, como antes do foco): a Montanha vence o Dragão em 75% e o Oráculo
   em 78%; a Lua vence o Sol em 62% e a Estrela em 85%; a Ampulheta vence a Fênix em 70%.
6. **A defesa:** nas rodadas de verdade, nas 3 horas depois da publicação, a taxa de passar não caiu de forma clara (as
   contas 68 e 70 foram de 83% para 88%; a conta 5, de 95% para 89%). O muro depende quase só do item, e isso é a etapa 6.
7. **Os chefões:** 114 de 117 alvos (`bichinho_chefoes_habilidades.py --conferir`). Os três que faltam são da Ave-trovão e do
   Ent, os dois que ainda não passaram pela revisão um por vez (`bichinho-chefoes`).

### As réguas que faltavam (corrigidas nesta rodada)

- A versão do equilíbrio (`petmetrics.BALANCE`) não tinha subido com as regras de 10/12. Agora é `2026-12-10`. As rodadas
  entre 14h28 e a publicação dela saíram com a anterior; para elas, há o `--desde` da `bichinho_arena_dia.py`.
- `bichinho_motores.py` e `bichinho_curvas.py` acordavam o bichinho pelo campo errado: quem dormia saía com golpe zero na
  defesa (o #179).
- **Fica aberto:** na defesa, o combo entra inteiro no placar de quem soltou primeiro (`petdefense.simulate`, `together`).
  No painel (`bichinho_painel.py --parte builds`), o combo aparece com 97% a 100% do dano de quase todo jeito, e o golpe
  com 0%, mesmo no bichinho que só faz carona. A parte de cada um já existe (`by_post`), e o placar pode usá-la.

### A ordem recomendada

1. **A etapa 1 agora** (já aprovada, não muda o jogo): o lutador único ao lado dos três, com diferença zero. Cada ajuste
   abaixo passa a ser feito uma vez, e não três.
2. **A rodada do triângulo, dentro do lutador:** a garra (`docs/bichinho-forcas-foco.md`, o dono escolhe A, B ou C), a
   defesa no golpe do tanque (aprovada) e os números das peças que a régua aponta (o adiantamento do poder do arcano, que
   soma −4 golpes com as duas escolhas; a Fúria; as peças pequenas do golpe). A meta: cada lado do triângulo entre 65% e 80%.
3. **O crítico, o segundo elemento e o efeito do elemento nos chefões** (etapa 4), uma decisão por vez, com o
   `bichinho-chefoes` recalibrando a vida.
4. **A vida na arena:** uma regra que acompanhe a diferença de força, e não o Poder dos itens (o que a régua `vida` mostrou).
5. **Por último, o item em logaritmo na defesa** (etapa 6), com a conversão e a explicação na página.

## 10. O checklist (10/12/2026)

O dono (10/12/2026): "vamos fazer o checklist e ir atacando, sempre ao final de cada etapa revisamos novamente o checklist. Um
acréscimo: revisamos em conjunto os talentos pra poder fechar o triângulo, eles podem não estar balanceados."

**A revisão** é um comando, ao fim de cada etapa: `uv run python scripts/bichinho_checklist.py` (cada número contra a meta,
em uns 45 s; os alvos dos chefões com `chefoes`, e a tabela dos talentos com `talentos`). A linha de cada revisão entra na
tabela "As revisões", abaixo.

### Os itens

**A. O lutador único (não muda o jogo)**
- [x] 1. **Etapa 1:** o lutador (`cardline/petfighter.py`) ao lado dos três, com um perfil por motor (`Profile`: cada campo
  que difere é uma decisão a convergir). Diferença zero em 29 bichinhos × 17 contextos (`bichinho_motores.py paralelo`) e no
  teste com os três arquétipos, itens, doente e dormindo. Tão rápido quanto os de hoje.
- [x] 1b. **As métricas e o paralelo no jogo de verdade** (o dono, 10/12/2026: "antes de começar a pôr no novo motor, mesmo
  que só pra testar, é importante ver se ele tem as métricas e conseguimos distinguir da forma atual"). As três entradas de
  hoje passam por `petfighter.route`: `ON` diz quais respondem pelo lutador (nenhuma ainda); o outro motor calcula a mesma
  ficha ao lado (uma vez a cada 5 min por bichinho e variação, com uma cópia do que a entrada recebeu e a rede quieta, para
  não contar duas vezes) e as duas são comparadas campo a campo. Se o lutador falhar numa entrada trocada, o de hoje
  responde. As métricas (`pet_stats`, área `motor`): quem respondeu, as fichas conferidas, as que diferiram e em que campo,
  os erros e o tempo de cada um na mesma ficha. Cada rodada da defesa, luta de chefão e ciclo da arena grava o `motor`
  (`stage`: `antigo`, as entradas trocadas, `unico`). A leitura: `bichinho_painel.py --parte motor`, e `--motor` nas partes
  da defesa, das builds e do carregar. **A regra da troca:** uma entrada só entra em `ON` depois de uns dias de paralelo
  com zero fichas diferentes e zero erros naquela entrada.
- [x] 2. **Etapa 2** (14/12/2026, o dono: "pode passar tudo pro motor único"): as três entradas em `petfighter.ON`, um commit
  por contexto (a arena, o Apito e a Ficha; a defesa, com a caça e a expedição; os chefões). Antes, quatro dias de paralelo
  no jogo de verdade sem nenhuma ficha diferente nem erro (10.449 fichas na arena, 1.081 nos chefões, 10.016 na defesa; o
  lutador mais rápido nas três) e as lutas refeitas iguais pelos dois motores, com as mesmas sortes (`bichinho_motores.py
  refaz`: quatro ciclos da Arena com nove bichinhos, a defesa nos níveis 50, 400 e 2.000, os chefões nivelados e de verdade;
  um golpe 1% mais forte faz as sete diferirem). O motor de hoje segue ao lado, conferindo, e responde se o lutador falhar;
  cada luta grava `motor: unico`.
- [x] 2b. **Os motores de antes saíram** (14/12/2026, o dono: "precisamos acelerar essas etapas, estamos muito lentos, e
  quanto mais tempo ficar motor divergente mais tempo e chance de colocarem código espalhado"). Nas primeiras horas com o
  lutador respondendo, o paralelo seguiu em zero (1.034 fichas da arena, 284 da defesa e 5 dos chefões pelo lutador; 1.925
  conferidas, nenhuma diferente). `petdefense._fighter`, `petarena._fighter`, `petreunion._brawler` e a troca
  (`petfighter.route`, `ON`, o paralelo) saíram; as entradas chamam o lutador direto. **A regra** (no `CLAUDE.md` e nos
  agentes `bichinho-design` e `bichinho-chefoes`): o número do bichinho na luta se calcula só no `petfighter`, e o que muda
  por contexto é campo com nome no perfil. O teste do motor único confere a dívida: os chefões diferem da arena em 3 campos
  (`crit_rule`, `crit_top`, `guard_top`) e a defesa em 20.
- [ ] 3. **Etapa 3:** o golpe único (`strike`): acerta, crita, a roda, a defesa e a guarda de quem leva. O acerto já é um só
  (`petarena.aim`, o pacote 1), e a sorte no dano também (`petarena.LUCK`).

**B. O triângulo e os talentos (muda o jogo; o dono decide junto)**
- [x] 4. **A régua pela árvore de talentos** (achado da revisão 1): a bateria media o triângulo com os kits de antes da árvore
  (`BUILD_KITS`: seis escolhas únicas no nível 60 e cada talento repetido somando inteiro). Todo bichinho vivo usa a árvore
  (um ponto a cada cinco níveis, os graus de I a V, uma escolha por caminho fechado). Agora a bateria tem `tree_kit` e a parte
  `arvore`, e o checklist mede por ela.
- [ ] 5. **A revisão dos talentos em conjunto** (o pedido do dono): a tabela de cada talento (`bichinho_checklist.py
  talentos`), os que dominam o galho e os que ninguém escolhe, decididos com o dono. **Começa pelo tanque** (o dono,
  10/12): a proposta na seção 11, com o antes e o depois (`--mexe`).
  - [x] 5a. **O tanque contra o golpe** (11/12): o dono recusou as três opções que mexiam nos espinhos ("nem a nem b nem c,
    calibre criando ou substituindo um talento do golpe que ajude ele a virar"). A Ponta da Lança virou a fresta do crítico
    (seção 12): o tanque vence o golpe em 72% no 400 (era 99%).
  - [x] 5b. **O golpe contra o arcano no 400** (11/12, seção 13): era a régua (o arcano sem o talento do elemento, 8 pontos
    sem gastar); com ele, 72%, na meta. A régua passou a medir nos seis elementos, e a Lança foi a 58% no grau V (o tanque
    contra o golpe: 76% no 400 nos seis; eram 85%).
  - [x] 5d. **O arcano contra o tanque no 400** (49% nos seis): a Fresta Arcana, o décimo talento do arcano (o dono, 11/12:
    "pode criar o novo talento"), 35% no grau V, só na arena: 76% · 70% · 73% no 400.
  - [ ] 5e. **O arcano do começo e do meio:** o golpe vence o arcano em 94% no 60 e em 47% no 200 (o Foco e o piso da garra),
    e o arcano perde do tanque até o 120 (8% e 32%). Com a garra no ritmo do centro (11/12): 93% no 60 e 51% no 200, e o
    arcano contra o tanque 9% e 43% no 60 e no 120. Melhorou no meio; o começo segue. O dono (11/12): "durante o caminho não
    é um problema", então fica para depois do fim de jogo fechado.
  - [ ] 5f. **O elemento na arena:** com a mesma build, o arcano da maré vence o tanque em 82%, e o da rocha, em 29%. A revisão
    dos seis talentos de elemento.
  - [ ] 5c. Os que não pesam: a Pedra, o Aparo e a Retomada (a régua da defesa e dos chefões por talento); no golpe, o Talho
    Rápido e o Ritmo de Caça (o galho do 400 sem eles vence igual). **Medido em 11/12** (a garra nova; o galho do 400 sem
    cada um, nos seis elementos, 240 lutas; e o muro dos bichinhos de verdade com os pontos movidos, `troca`):
    - na arena, o tanque (75% contra o golpe, 24% contra o arcano) só sente o Vigor (29% e 8% sem ele), os Espinhos (31%
      contra o golpe) e o Gelo (60%); a Casca, o Provocar, a Pedra, o Aparo, a Retomada e a Guarda arcana mexem até 5 pontos;
    - no golpe, o Ritmo de Caça já pesa um pouco (−8 contra o tanque); o Talho Rápido nem entra no kit do 400 (é o décimo);
    - na defesa, todos mexem até 1% do muro (o #178, o #112, o #163, o #12; o #105 para no marco do 4.000 com ou sem o
      Aparo): o muro mede o bichinho sozinho e pelo dano, e não vê o papel de time (o Provocar, a Pedra);
    - **o Aparo virando a defesa no golpe (o item 7)**: no 400, o tanque vence o golpe em 82% (20% no grau V) ou 87% (30%), e
      o arcano cai para 66% contra ele (eram 76% e 76%). O tanque já está no alto da meta: mais golpe nele a estoura.
    O próximo passo: medir os talentos de time na arena de muitos (a de seis, o alvo do dono de 30/11) antes de mexer.
- [x] 5g. **A régua como matriz completa** (11/12, o pedido do dono antes da garra; seção 14): as 3 builds × 7 elementos
  contra todas, e a personalidade que pesa (o Valente, o Dorminhoco e a rede aprendida). No 400, 75% · 65% · 77%.
- [x] 6. **A garra** (`docs/bichinho-forcas-foco.md`): **A, o relógio** (o dono escolheu em 10/12). A proposta medida (11/12):
  `docs/bichinho-garra-relogio.md`; o relógio puro quebra o 400, e o ritmo do centro (no golpe) o mantém na meta. O dono
  aprovou B (11/12, "ok pra b"): no ar na versão B' (o piso inteiro), nos três motores e no lutador único (o paralelo em
  zero), com `petpower.GARRA_CENTRO`. Entra no lutador depois da
  etapa 2 (os três campos de luta enchem a garra cada um do seu jeito; com os contextos no lutador, a regra mora num lugar).
- [ ] 7. **A defesa no golpe do tanque** (aprovada). Medida em 11/12 no Aparo (5c): estoura o tanque no 400 (82% a 87%
  contra o golpe). Só com um contrapeso; volta ao dono.
- [ ] 8. **Os números das peças**, até cada lado do triângulo ficar na meta do nível (a média do lado; o dono, 11/12:
  "não tem como ser flat [...] o que não pode ter é uma combinação dominante que não perde de ninguém ou que massivamente
  ganha da maioria": a régua dura é a `dominantes` da matriz). O dono (10/12): "a meta pode ter valores
  diferentes ao longo da jornada, mas late game precisa ter essa meta de 65 a 80; hoje o que considero late game é por
  volta de 400, quando já fechou os talentos". A meta (`bichinho_checklist.TRIANGLE`): de 65% a 80% no 400; antes, mais
  larga, enquanto a build se forma: de 50% a 85% no 60, de 55% a 85% no 120 e de 60% a 85% no 200.
- [ ] 9. **O golpe veloz e o atirador:** o veloz perto do forte no começo; o atirador entre 35% e 65%.
- [ ] 10. **As escolhas que dominam:** a Montanha, a Lua.

**C. Os chefões (etapa 4, com o `bichinho-chefoes`)**

O pacote 1 (o dono, 14/12/2026: "Ok"; publicado em 15/12): o bichinho contra o chefão segue a regra da arena, uma regra por commit,
e a vida de cada contexto compensa o tempo de queda (a ficha dos chefões, "O pacote 1 do motor único nos chefões"). Medido com o
banco e o relógio parados, as mesmas entradas, contra a `main` de 14/12 (9332864). O perfil dos chefões difere do da arena num
campo só, o lugar das faixas do crítico (na ficha; na arena, na luta, depois do humor).
- [x] 11. O crítico nos chefões: as faixas de `petpower.crit` na ficha (era o bruto até 75%), o multiplicador da arena
  (`CRIT_K`) e o crítico que atravessa (a Lança, o lendário) passando pela defesa e pela guarda do chefão. O trio da régua não
  muda (no nível 60 ninguém passa de 50%); a terça refeita encurta de 90,5% para 85,1%, pelo #163 (o crítico de 75% para 85% e a
  Lança de 60% atravessando a guarda do Mamute e da Gosmatriz). Com ele, a guarda sem o teto de 0,6 (nenhum bichinho vivo passa
  de 0,49 hoje).
- [x] 12. O segundo elemento na roda (`petarena.edge`): 5% a mais com o segundo que vence o do chefão. A terça, 85,1% → 84,4%.
- [ ] 13. O efeito do elemento no poder contra chefão: **fora do pacote 1, para o dono** (o branch local `pacote1-efeito`). Com o
  da arena (o fogo e o atordoado mais fracos, o corpo do chefão decidindo o que pega), a terça refeita cai de 85,8% para 62,3% da
  noite, quase toda pelo tropeço (o preso além do máximo vira lentidão e +50% de dano; o cipó do #163, com os efeitos esticados 4,8
  vezes, o deixa quase sempre), o trio do Golem sobe 43% e seis alvos caem, um do jeito (o escuro da Sombra deixa de pesar mais que
  a guarda). A decidir: o tropeço vale no gigante? a guarda da Sombra desce?
- [x] 14. O acerto: uma regra, a da arena, numa função só (`petarena.aim`, usada pela arena e pelos chefões): a destreza contra a
  velocidade do chefão (`BOSS_VEL`, 60) e o erro de longe até 15 pontos (era 30% multiplicando). O trio, de 1,00 a 1,03 vez no
  evento; a terça, 84,4% → 83,9%. A tinta do Kraken e a cegueira seguem por cima.
- [x] 15. A roda monstrinho × bichinho: os chefões já usam a dos bichinhos (1,08 e 0,93); a dos monstrinhos (1,30 e 0,75) é a
  exceção da defesa, para o pacote 2.
- [x] 16. A sorte no dano do golpe (`petarena.LUCK`, de 0,85 a 1,15, a mesma da arena): no esperado nada muda. A condição na vida
  é da defesa (o pacote 2).
- [x] 17. A Ave-trovão e o Ent (os 3 alvos que faltam): feitos na sessão dos chefões (10/12); com a garra nova, os 117 alvos
  passam (11/12).
- [x] 25. **Compensar a garra pela vida em todo lugar** (o dono, 11/12: "ok na subida da vida se for pra compensar a
  dificuldade e manter como tava, o mesmo vale pra todo lugar"), com o `bichinho-chefoes`: a Reunião (`HP_UNIT` de 6,7 para
  7,4 milhões, a noite de volta a 98,9%); o evento, por chefão (`petdefense.EVENT_HP_K`, de ×1,058 a ×1,126, pelas salas de
  verdade de 07 a 11/12: o tempo de queda volta a 99,5%–100,7% do de antes); a Rainha (`QUEEN_POINTS` 1.070 → 1.166: as três
  contas mais fortes voltam às 3,63 h); o covil (`LAIR_DPS` 22,8 → 26,4, só a garra; a defasagem antiga fica na etapa 5); a
  defesa não muda (menos de 0,3% do muro). Os alvos dos chefões: 129 de 129 (um "como tava" por chefão).

**D. A vida na arena**
- [ ] 18. **O tempo de uma vida entre iguais** (de 20 a 30 s em toda faixa): a vida e o golpe crescendo juntos com o item.
  **Não é nivelar** (o dono, 14/12/2026, a trava "a força conta em todo lugar" do mapa): quem é mais forte segue derrubando
  mais depressa, e a régua mede só bichinhos da mesma força. Na Noite de 12/12, a mediana de 14,4 s vinha da mistura de
  níveis: os do topo vivem 33 s (#72) e 75 s (#163), o do meio 14 s (#105), e os tanques dos níveis 75 a 135, de 1 a 3 s
  (#178, #179). Entre iguais, a régua é a arena contínua simulada (`bichinho_checklist.py`, "Uma vida").

**E. O item e o covil**
- [x] 19. **O covil pelo grau** (o pacote 3, 14/12/2026, o dono: "bora covil pra fechar"): o bichinho entra de verdade, no
  perfil "covil" (a regra dos chefões com o item inteiro: o grau é um nível de defesa), e o chefão cresce com o grau
  (`petreunion.lair_ref`: a carapaça, o golpe e a vida vezes `LAIR_SCALE` × `hp_at`). Saíram `petreunion.force` (a força medida
  por dois lutadores da defesa, fora do lutador) e o `_forced`. A medida (`scripts/bichinho_covil_grau.py`, a seção 16): a beira
  igual em 87 de 108 pares e a um grau no resto. A ficha do chefão (a base e o perfil de cada contexto num lugar só) fica para
  o `bichinho-chefoes`, sem pressa: cada contexto já lê o mesmo `DEFENSE`, `SKILLS` e `MOMENTS`.
- [ ] 20. O item em logaritmo na defesa, com a conversão (etapa 6). **Medido em 14/12 (a seção 15): a conversão única não
  segura o muro de cada conta** (o item em logaritmo reordena: o tanque e o #113 despencam, o arcano sobe). Volta ao dono:
  manter o item inteiro na defesa como campo com nome (a recomendação) ou refazer a curva dos monstrinhos aceitando a troca
  de lugar.

**G. A garra** (`docs/bichinho-garra-relogio.md`)
- [x] 24. O poder e o golpe numa regra só (o pacote 1, 15/12/2026): contra o chefão, o poder toma o lugar do golpe que acertou.
  O arcano tira de 0,85 a 0,99 vez o de antes, o golpe de 0,92 a 0,96; o golpe ÷ arcano sobe nos frágeis (o Grifo 2,83 → 3,08) e
  cai pouco nos outros (o Sapo-rei 0,80 → 0,73; o piso é 0,70); nenhum alvo do arcano cai. A carapaça do Escorpião vai a 1.400 e
  0,72 para ele seguir o tanque (ficava anti-golpe). **A outra metade fica para o dono:** na arena e no cerco, o golpe que erra
  enche a garra; contra o chefão ele segue sem encher (menos na tinta do Kraken). Com ela, o arcano tira até 1,25 vez, e o Sapo-rei
  (0,61) e o Ent (0,67) saem do piso do equilibrado. O texto de antes: decide
  quanto a garra pesa contra chefão (com B, a sala tira 12% a mais na Reunião, porque lá mais poder é ganho puro).

**H. Para rever com o dono (11/12/2026, anotados por ele)**
- [ ] 26. **O arcano do topo parece cadenciado** (o dono: "o Dante não parece tá muito arcano [...] antes tava quebrado,
  impossível de manter, mas agora me parece meio cadenciado demais, e eu acho que ele investiu em tudo que dava pra ser o
  mais caster possível"). O #72 (a inteligência 4.120, mais que o dobro das outras forças): antes das faixas no ritmo
  (10/12), 31,6 golpes por segundo e uns 31 poderes por segundo; desde elas, 2,06 golpes por segundo e um poder por golpe
  na arena (2,06 por segundo), e um a cada 3 golpes na defesa e nos chefões (0,80 e 0,76 por segundo com a garra nova; eram
  0,73 e 0,69). A diferença: na arena, os itens de PvP adiantam o poder (o preço vai de 3 a 1). A garra nova não mudou a
  contagem dele (já está no piso), só a força (+10%). A rever: o lançador que solta o poder no próprio ritmo, além de um
  por golpe, ou o preço do arcano fora da arena. **Na Noite de 12/12** (as reprises dos 39 ciclos): todo ataque do #72
  foi poder (7.149 poderes, nenhum golpe comum), uns 32 por minuto de ciclo (com o tempo andando e caído), e ele fez 18,2
  abates por ciclo, o dobro do segundo; a conta dele venceu a Noite.
- [ ] 27. **Todo mundo ataca de perto** (o dono: "mesmo com os talentos de alcance ainda ataco bem próximo"). O alcance na
  arena, pelas faixas (até 45): o #163 tem 40 (três graus do Olho de águia), o #72, 29, num campo de 100 × 30. Quem ataca
  chega a 80% do próprio alcance (`petarena`, o andar), e só recua para a ponta quando o outro alcança menos. A rever: medir
  a distância de verdade dos golpes nas reprises (por build e alcance) e o andar de quem tem o alcance maior. **Na Noite de
  12/12** (as reprises, a distância de cada golpe ÷ o alcance de quem bateu): a mediana fica entre 0,74 e 0,84 para todos (o
  #163, 0,74 do alcance de 40,2, uns 30 de distância num campo de 100 × 30; o #72, 0,84). Na arena ninguém bate colado:
  é a regra dos 80%. Nos chefões, a distância é outra (a personalidade: o valente cola, `petreunion` `pref`), e falta saber
  onde o dono viu.

**I. O legado que sobra: o cerco** (14/12/2026, depois do covil)
- [x] 28. **O cerco dos chefões saiu** (14/12/2026, o dono: "se é só ele que falta pra nós excluir o motor antigo vamos
  fazer e remover"). O cerco era a luta dos chefões de antes da luta solta: o chefão parado no meio do lugar, o time batendo
  dos postos da defesa com as regras da defesa e o bichinho nivelado (`petdefense.fighter` com "evento"), e uma conta à parte
  para virar vida (`boss_felt`, `SOLO_K`, `event_points`). Nenhuma luta passava por ele desde 07/12 (as 581 rodadas de chefão
  de `pet_live` são da luta solta). Saíram: os caminhos do chefão fora da luta solta no `petlive` (`_room`, `_args`, `_run`,
  `forecast`, `_close_boss`, `meter`), o `event`, o `siege` e o `lair` da `petdefense.simulate` (o golpe de longe, o momento, os
  irmãos de fora e o combo dos chefões dentro da defesa), o `boss_strike`, o `boss_felt`, o `affix_k`, o `_boss_hit`, o
  `SOLO_K` e as constantes do golpe do cerco (`QUEEN_EVERY`, `QUEEN_ARCANE`, `BOSS_ONE`...), a Reunião de antes no
  `petreunion` (`event_of`, `group_event`, `boss_combo`, `felt`, `COMBO_*`), o lutador nivelado da defesa (o Berrante agora
  ordena os amigos pela ficha da luta de agora, `petlive.sheet`) e 14 réguas. **Nada muda nas lutas:** as 320 lutas de defesa
  da conferência (as levas, o Forte, a sobrevivência e o chefão de marco, com e sem reprise, a sala de todos) saem idênticas,
  e o covil também (108 de 108 pares, `bichinho_covil_grau.py` no código publicado e no novo, na mesma hora). Ficam a cena
  (os postos em volta do chefão, `siege_post`) e o texto do golpe do chefão na página (`strike_text`), que ainda lê números do
  cerco: para o `bichinho-chefoes` (a ficha, "O que o cerco deixou").

**F. As réguas e as conferências**
- [ ] 21. O placar do combo na defesa (a parte de cada um, `by_post`).
- [ ] 22. A hipótese da Fúria (o −10% de alcance), agora pela árvore.
- [ ] 23. A Noite de 12/12 (a primeira com gente; `bichinho_arena_dia.py --desde 2026-12-12T20:00 --ate 2026-12-12T22:00`):
  40 ciclos, 7 bichinhos de 5 contas. O #72 com 57,5 pontos por ciclo e 18,2 abates; o #163 com 47,4 e de pé no fim em 62%
  dos ciclos; os tanques (do nível 75 ao 135) com uns 10. Uma vida durou 14,4 s na mediana de todos, pela mistura de níveis
  (os do topo, de 33 a 75 s; os tanques, de 1 a 3 s; o item 18).
  Conferir em 17/12: o muro na Praça (a lentidão acima de 50%), a Noite de sábado (`bichinho_arena_dia.py --desde`),
  o painel por versão (`bichinho_painel.py --versao 2026-12-10`).

### As revisões

| Data | Depois de | Motor | Triângulo pela árvore: tanque>golpe · golpe>arcano · arcano>tanque (nv 60 / 120 / 200 / 400) | Veloz ÷ forte (60 / 200 / 400) | Forte × veloz | Atirador | Escolhas (Montanha × Dragão, × Oráculo; Lua × Sol, × Estrela; Ampulheta × Fênix) | Uma vida (30 / 60 / 120) |
|---|---|---|---|---|---|---|---|---|
| 10/12 | a etapa 1 | 0 campos | 47·88·7 / 90·83·25 / 100·23·90 / 100·68·77 | 0,81 / 1,00 / 1,10 | 65% | 18% a 28% | 70%, 87%; 73%, 78%; 57% | 9,5 / 23,3 / 35,4 s |
| 10/12 (2) | as métricas e o paralelo (1b) | 0 campos | 52·88·5 / 92·90·25 / 100·18·92 / 100·68·80 | 0,81 / 1,00 / 1,10 | 70% | 18% a 30% | 72%, 90%; 75%, 85%; 62% | 9,6 / 23,2 / 39,8 s |
| 11/12 | a Ponta da Lança (5a), 320 lutas no triângulo (só a maré) | 0 campos | 45·88·9 / 84·77·21 / 79·35·85 / 72·82·67 (antes, com 320: 45·88·9 / 86·87·21 / 96·33·85 / 99·72·67) | 0,81 / 1,00 / 1,10 | 70% | 18% a 30% | 72%, 90%; 75%, 85%; 62% | 9,6 / 23,2 / 39,8 s |
| 11/12 (2) | a régua do arcano (o talento do elemento) e os seis elementos; a Lança com 58% (5b); 960 lutas no 120, no 200 e no 400 | 0 campos | 59·94·8 / 81·75·32 / 83·47·72 / 76·72·49 (a régua nova, antes da Lança: 85·74·32 / 89·44·72 / 85·72·49) | 0,81 / 1,00 / 1,10 | 70% | 18% a 30% | 72%, 90%; 75%, 85%; 62% | 9,6 / 23,2 / 39,8 s |
| 11/12 (3) | a garra no ritmo do centro (6), 320 lutas nos seis elementos | 0 campos | 59·93·9 / 84·77·43 / 84·51·73 / **76·67·76** | 0,81 / 1,00 / 1,10 | 62% | 18% a 35% | 80%, 88%; 72%, 82%; 65% | 10,1 / 24,3 / 39,6 s |

**O que a revisão 1 mostrou:**
- **O triângulo pela árvore não é o da régua antiga.** Com os kits de antes (nível 60), dava 85%, 12% e 100%: "o arcano
  vence tudo". Pela árvore, ele muda de faixa em faixa: no 60 o arcano não passa do tanque (o tanque vence em 93%), o golpe
  vence o arcano (88%) e o tanque e o golpe empatam (47%); no 120 o tanque vence o golpe em 90% e ainda segura o arcano; no 200
  o tanque vence o golpe em 100% e o arcano vence o golpe (77%); no 400 o tanque vence o golpe em 100% e o arcano vence o
  tanque em 77%. Nenhuma faixa tem os três lados de 65% a 80%. É a revisão dos
  talentos (o item 5) que diz por quê.
- **O golpe veloz** só fica atrás do forte no começo (0,81 no nível 60); no 200 e no 400, com os talentos de verdade, rende
  igual ou mais.
- O atirador, as escolhas e a vida seguem como na rodada de 10/12 (seção 9).

### A tabela dos talentos (o material da revisão com o dono, item 5)

`bichinho_checklist.py talentos`, 40 lutas por par (±8 pontos), em 10/12/2026: cada talento como o primeiro a fechar o caminho
(no nível 60, ele no grau V com os quatro nós e uma escolha única; no 120, ele e o seguinte da ordem), contra os kits padrão
dos outros dois, com os itens da faixa. No 400 todo o galho fecha (80 pontos), e a ordem deixa de importar. "Quem tem": os
bichinhos vivos com o talento (entre parênteses, no grau V).

| Golpe | Quem tem | Nv 60: contra tanque / arcano | Nv 120 |
|---|---|---|---|
| Sangria | 2 (0) | **75% / 90%** | 18% / 88% |
| Firme | 1 (1) | 62% / 88% | 12% / 90% |
| Letal | 2 (1) | 57% / 80% | 15% / 90% |
| Duplo | 3 (2) | 50% / 88% | 12% / 90% |
| Ímpeto | 3 (3) | 40% / 85% | 8% / 85% |
| Águia | 3 (1) | 38% / 85% | 0% / 78% |
| Ponta de lança | 0 | 20% / 80% | 8% / 85% |
| Certeiro | 2 (0) | 18% / 75% | 2% / 80% |
| Ritmo de caça | 1 (1) | 15% / 75% | 2% / 82% |
| Talho rápido | 1 (0) | 15% / 78% | 2% / 82% |

| Tanque | Quem tem | Nv 60: contra golpe / arcano | Nv 120 |
|---|---|---|---|
| Espinhos | 1 (0) | 72% / 60% | 95% / 72% |
| Vigor | 6 (5) | 68% / 92% | 92% / 88% |
| Casca | 7 (6) | 52% / 90% | 92% / 88% |
| Gelo | 0 | 42% / 72% | 40% / 80% |
| Provocar | 2 (1) | 32% / 52% | 57% / 78% |
| Pedra | 1 (0) | 15% / 40% | 30% / 65% |
| Aparo | 1 (1) | 18% / 38% | 30% / 62% |
| Retomada | 1 (0) | 18% / 38% | 30% / 62% |
| Guarda arcana | 1 (1) | 12% / 65% | 25% / 85% |

| Arcano | Quem tem | Nv 60: contra golpe / tanque | Nv 120 |
|---|---|---|---|
| Foco | 4 (2) | 20% / 18% | **38% / 68%** |
| Brilho | 5 (3) | 12% / 5% | 15% / 25% |
| Canalizar | 5 (3) | 8% / 5% | 15% / 25% |
| Eco arcano | 5 (3) | 2% / 0% | 12% / 18% |
| Selo arcano | 3 (3) | 2% / 0% | 8% / 10% |
| Vastidão | 2 (0) | 2% / 0% | 8% / 2% |
| Alento arcano | 2 (2) | 2% / 0% | 5% / 5% |
| Transbordo | 1 (0) | 2% / 0% | 8% / 2% |

No 400, com o galho inteiro: o golpe vence o tanque em 0% e o arcano em 68%; o tanque vence o arcano em 22%; o arcano vence o
tanque em 80%.

**A leitura:**
- **O tanque domina o começo e o meio:** no 120, com qualquer talento, ele vence o golpe em 92% a 95% (só Espinhos, Vigor e
  Casca; os outros seis ficam de 25% a 57%) e ainda segura o arcano. No 400, ele vence o golpe sempre.
- **O arcano perde de todos até o 120**, e só um talento pesa: o **Foco**, o que adianta o poder (no 120, 38% e 68%; o
  segundo melhor, 15% e 25%). Os talentos que reforçam o poder (Brilho, Canalizar) e os novos (Selo, Alento, Transbordo,
  Eco) quase não mexem. É o mesmo achado da régua antiga, por outro caminho: no arcano, o que vale é soltar o poder mais
  vezes (a garra, o item 6).
- **No golpe, os do crítico são armadilha no 60** (Certeiro, Ritmo de caça, Talho rápido, Ponta de lança: de 15% a 20%
  contra o tanque, contra 50% a 75% da Sangria, do Firme, do Letal e do Duplo).
- **No tanque, cinco de nove talentos são armadilha** (Pedra, Aparo, Retomada, Guarda arcana e Provocar), e os bichinhos de
  verdade escolhem quase só Casca e Vigor: das 20 vezes que um bichinho vivo tem um talento do tanque, 13 são esses dois.

**O que a revisão 2 mostrou:** o jogo não mudou (as métricas e a troca por entrada só medem); as diferenças da revisão 1
são do sorteio das lutas (±8 pontos com 40 lutas). A meta do triângulo agora é por nível (o item 8).

## 11. A revisão dos talentos: o tanque (proposta, 10/12/2026; recusada em 11/12, a seção 12)

> **Recusada.** O dono (11/12): "nem a nem b nem c, calibre criando ou substituindo um talento do golpe que ajude ele a
> virar". As três opções mexiam na regra dos espinhos para todos, contra a trava de 30/11 (`docs/bichinho-mecanicas.md`,
> "Equilibrar sem teto": o que está fraco ganha um talento que o ajuda contra quem o vence). O que segue é o registro da
> medida, que continua valendo (os espinhos seguram o golpe no fim, o Vigor é o pilar, a Guarda arcana é a peça contra o
> arcano). A resposta está na seção 12.

O dono (10/12/2026): "podemos começar com tank". A régua: `bichinho_checklist.py` (o triângulo pela árvore, a tabela dos
talentos e o galho inteiro do 400 sem cada talento), 40 lutas por par (±8 pontos), os itens de cada faixa.

### O problema, medido

- **O tanque vence o golpe sempre no fim:** 92% no 120, 100% no 200 e no 400 (a meta: de 55% a 85% no 120, de 60% a 85% no
  200, de 65% a 80% no 400). Nenhum talento do golpe muda isso (de 0% a 18% contra o tanque no 120 e 0% no 400).
- **Quem segura é o Espinhos.** O galho inteiro do 400 sem cada talento: sem os Espinhos, o tanque vence o golpe em 78%
  (dentro da meta); sem a Casca, o Vigor ou qualquer outro, ele segue em 92% a 100%. No 120, os Espinhos como o primeiro
  talento vencem o golpe em 95%.
- **A conta que cresce sem freio:** os espinhos devolvem uma fração de tudo o que o tanque leva, e a fração soma o talento
  (15% por grau, 33% no grau V) e as escolhas únicas do tanque (mais 6% e 8%): 47% no 400. Na arena, os talentos que somam
  não têm teto (`caps=False`), e o golpe, que bate muito, morre no próprio dano.
- **Só baixar o número não fecha o fim:** com os Espinhos de 15% para 6% por grau, o tanque cai para 70% no 120 e 72% no 200,
  mas segue em 98% no 400 (as escolhas somam por cima). Com 3%, 88% no 400 e 50% no 120 (abaixo da meta).
- **Na defesa, os espinhos são todo o dano do tanque** (`bichinho_painel.py --parte builds`, 09 e 10/12: o jeito tanque, 100%
  do dano pelos espinhos). Mexer neles na defesa derruba o muro de todo tanque.

### O que os jogos ensinam

- **A devolução de dano tem regra própria:** no Path of Exile, o dano refletido é um tipo à parte, com a redução dele
  ("reduced reflected damage taken") e a defesa de quem bate ([o wiki: Reflected damage](https://pathofexile.fandom.com/wiki/Reflected_damage)).
  O jogo trata a devolução como algo que não pode escalar com o dano do outro sem freio.
- **As faixas no secundário** (a mesma referência da #53, [Maxroll](https://maxroll.gg/wow/resources/stat-diminishing-returns)):
  o número sempre sobe, e cada faixa rende menos. É a curva do crítico, da lentidão, do ritmo e do alcance.

### A escada

- **Ajustar um número (degrau 1)** não basta: fecha o meio e não o fim (acima).
- **Recontextualizar (degrau 3):** as faixas (`petpower.band`), que já são a curva de "tudo o que cresce com as forças e não
  pode crescer sem fim", passam a valer para os espinhos na arena. Nada novo: nem recurso, nem tela, nem talento.

### As opções

| | O que muda | Tanque × golpe (nv 60 / 120 / 200 / 400) | Arcano × tanque | O muro |
|---|---|---|---|---|
| Hoje | — | 52% · 92% · 100% · 100% | 5% · 25% · 92% · 80% | — |
| **A. Os espinhos pelas faixas na arena (recomendada)** | na arena (o PvP), a fração devolvida passa pelas faixas: até 12% vale inteiro, de 12% a 16% cada ponto custa 3, de 16% a 20% custa 12 (os 47% do 400 viram uns 18%; os 33% do grau V sozinho, uns 17%) | **52% · 72% · 70% · 72%** | 5% · 30% · 88% · 80% | não muda (a defesa e os chefões seguem como hoje) |
| B. Só o número | os Espinhos de 15% para 6% por grau, em todo lugar | 52% · 70% · 72% · 98% | 5% · 32% · 92% · 80% | cai: os espinhos são todo o dano do tanque na defesa |
| C. A e, depois, as faixas também na defesa | a mesma curva na defesa, junto com a defesa no golpe do tanque (o item 7), que dá a ele um dano que não é só devolver | como A | como A | a medir com o item 7 |

Com A, **o 400 fecha o triângulo pela primeira vez: 72%, 68% e 80%**, os três lados dentro da meta. O que segue fora é
do arcano (perde de todos até o 120; no 200, vence o golpe em 78% e o tanque em 88%), que é a garra A e a revisão dele.

### A tabela do tanque, antes e depois (A)

| Talento | Nv 60: contra golpe / arcano | Nv 120 | Galho do 400 sem ele: contra golpe / arcano |
|---|---|---|---|
| Vigor | 68% / 92% → 70% / 92% | 92% / 88% → 72% / 82% | 92% / 2% → **12% / 2%** |
| Casca | 52% / 90% → 52% / 90% | 92% / 88% → 72% / 82% | 100% / 8% → 40% / 8% |
| Espinhos | **72% / 60% → 28% / 40%** | **95% / 72% → 65% / 70%** | 78% / 20% → 65% / 22% |
| Provocar | 32% / 52% → 28% / 52% | 57% / 78% → 57% / 78% | 100% / 15% → 55% / 15% |
| Gelo | 42% / 72% → 40% / 72% | 40% / 80% → 40% / 80% | 100% / 20% → 70% / 22% |
| Guarda arcana | 12% / 65% → 8% / 65% | 25% / 85% → 25% / 85% | 100% / 8% → 78% / 8% |
| Pedra | 15% / 40% → 12% / 42% | 30% / 65% → 30% / 65% | 100% / 20% → 78% / 20% |
| Aparo | 18% / 38% → 15% / 40% | 30% / 62% → 30% / 62% | 100% / 20% → 78% / 22% |
| Retomada | 18% / 38% → 15% / 40% | 30% / 62% → 30% / 62% | 100% / 20% → 78% / 22% |
| O galho inteiro (400) | 100% / 22% → **72% / 25%** | | |

**A leitura do depois:**
- **Os Espinhos deixam de mandar:** no 120, eram o melhor primeiro talento (95% contra o golpe); com A, ficam com 65%, ao lado
  da Casca e do Vigor (72%). No 60, sozinhos, ficam fracos (28%): o tanque de nível 60 escolhe a Casca ou o Vigor primeiro,
  como os bichinhos de verdade já fazem.
- **O Vigor é o pilar do tanque:** sem ele, o galho do 400 vence o golpe em 12%. A Casca vem depois (40%).
- **A Guarda arcana é a peça contra o arcano**, e não armadilha: sem ela, o tanque do 400 vence o arcano em 8%, e não 25%.
- **Pedra, Aparo e Retomada não pesam na arena** (sem eles, nada muda além do sorteio): o lugar deles é outro. A Pedra deixa
  os monstrinhos lentos na defesa, a Retomada responde ao atordoamento e à raiz (os chefões), e o Aparo é o revide do
  tanque, que cresce com a defesa no golpe dele (o item 7). Antes de mexer neles, a régua da defesa e dos chefões por
  talento (o próximo passo da revisão do tanque).

### O que muda para quem joga

Na arena, o tanque com Espinhos devolve menos quando soma o talento com as escolhas únicas: dos 47% do 400 para uns 18%; até
12%, nada muda. Na defesa, nos chefões e no muro, nada muda. A explicação entra no manual (a seção dos talentos e da arena)
e no changelog.

### As etapas (cada uma num commit, com o antes e o depois)

1. Os espinhos pelas faixas na arena: `THORNS_BANDS` em `petpower`, no motor da arena de hoje e no perfil `arena` do lutador
   (o paralelo segue com zero diferença), com o teste do comportamento, o `BALANCE`, o manual e o changelog.
2. A régua da defesa por talento (o muro de um tanque com cada talento primeiro) e a dos chefões, para a Pedra, o Aparo e a
   Retomada.
3. A defesa no golpe do tanque (o item 7), e então o Aparo e a opção C.

### O que o dono decide

1. **Os espinhos na arena:** A (as faixas, recomendada), B (só o número) ou C (A, e as faixas também na defesa junto com o
   item 7)?
2. A Pedra, o Aparo e a Retomada esperam a régua da defesa e dos chefões (recomendado), ou mexemos já pelo que a arena mostra?

O antes e o depois se refazem com `bichinho_checklist.py triangulo talentos sem --galho tanque --espinhos-faixas "12,1;16,3;20,12"`.


## 12. A Ponta da Lança: a resposta do golpe ao tanque (11/12/2026)

O dono (11/12/2026): "nem a nem b nem c, calibre criando ou substituindo um talento do golpe que ajude ele a virar
equilibrar". É a trava de 30/11 (`docs/bichinho-mecanicas.md`, "Equilibrar sem teto"): o que está fraco ganha um talento
contra quem o vence, e a regra dos espinhos fica como está para todos.

### O problema, medido (320 lutas por par, os itens de cada faixa)

- **O tanque vence o golpe:** 45% no 60, 86% no 120, 96% no 200 e 99% no 400 (a meta: 50–85%, 55–85%, 60–85% e 65–80%).
- **Nenhum talento do golpe mudava isso:** na tabela dos talentos (10/12), qualquer um como o primeiro dava ao golpe de 0% a
  18% contra o tanque no 120 e 0% no 400. Quem segura são os espinhos (seção 11), que somam o talento e as escolhas do
  tanque (47% no 400) e devolvem o golpe que bate muito.

### O que os jogos ensinam

- **A resposta ao dano devolvido mora em quem bate:** no Path of Exile, quem sofre com o reflexo pega a redução do dano
  refletido na árvore de passivos, nos frascos e nos itens; o reflexo segue igual para todos
  ([o wiki: Reflected damage](https://pathofexile.fandom.com/wiki/Reflected_damage)).
- **O ataque que atravessa a armadura** é a peça clássica contra quem segura dano: em vez de mudar a defesa de todos, quem
  ataca escolhe uma ferramenta que passa por ela ([Armor-Piercing Attack](https://AllTheTropes.org/wiki/Armor_Piercing)).

### A escada

- **Recontextualizar (degrau 3):** a regra dos Óculos do Grifo (desde 02/12: o crítico que atravessa a defesa, a guarda e
  os espinhos, `pierce`) vira o efeito de um talento do golpe. A regra, o texto e a conta já existem nos três motores e no
  lutador único; nada novo na luta.
- **Substituir, e não criar:** a Ponta da Lança fazia o golpe mais forte na ponta do alcance e mais fraco de perto (a Mira
  de longe, `far_strike`). Nenhum bichinho a tinha (0 de 191, contando os aposentados e a linhagem; nenhuma tabela do banco
  a cita), então a troca não pede conversão. O nome serve ainda melhor ("a ponta fura a casca"), e o ícone da lança fica.
- **O que sai:** a Mira de longe, e com ela a conta da distância no golpe da arena e da defesa. O jogo fica com uma regra a
  menos, e a fresta ganha uma segunda fonte. A conta da distância segue no poder (o Cachecol de Musgo, `far_spell`).
- **Ligar o que existe:** a fresta não soma, vale a maior (`petpower.TAKE_MAX`), como a chance de enroscar da Raiz funda.
  Sem isso, a Lança com os Óculos passa de 100% (o crítico atravessa tudo), e o tanque vence o golpe em 4% no 400.

### O número, medido

O grau I da Lança atravessa 16%; os graus seguem os pesos da árvore: 27%, 36%, 43% e **50% no grau V**, abaixo dos 60% dos
Óculos (o lendário segue a fresta maior). Na régua, a Lança é o terceiro talento do golpe (`arena_balance.TREE_ORDER`: o
Firme, o Duplo, a Lança). O triângulo (tanque>golpe · golpe>arcano · arcano>tanque):

| | Nv 60 | Nv 120 | Nv 200 | Nv 400 |
|---|---|---|---|---|
| Hoje (320 lutas) | 45 · 88 · 9 | 86 · 87 · 21 | 96 · 33 · 85 | 99 · 72 · 67 |
| **A Lança, 50% no V (320 lutas)** | **45 · 88 · 9** | **84 · 77 · 21** | **79 · 35 · 85** | **72 · 82 · 67** |
| A Lança, 33% no V (40 lutas) | 52 · 88 · 5 | 92 · 80 · 25 | 88 · 15 · 92 | 90 · 72 · 80 |
| A Lança, 44% no V, como o 4º (40 lutas; no 120 ainda sem ponto) | 52 · 88 · 5 | 92 · 90 · 25 | 82 · 20 · 92 | 80 · 72 · 80 |
| A Lança, 55% no V (160 lutas) | 44 · 89 · 7 | 81 · 74 · 19 | 77 · 36 · 86 | 68 · 81 · 71 |
| A Lança, 66% no V, como o 4º (40 lutas) | 52 · 88 · 5 | 92 · 90 · 25 | 72 · 25 · 92 | 40 · 78 · 80 |
| A Lança, 77% no V (40 lutas) | 52 · 88 · 5 | 75 · 82 · 25 | 42 · 35 · 92 | 18 · 80 · 80 |
| A Lança como o 2º talento, 55% no V (80 lutas) | 66 · 81 · 5 | 80 · 78 · 20 | 74 · 29 · 90 | 69 · 75 · 78 |

Com os Óculos do Grifo no golpe (320 lutas; o tanque contra o golpe no 200 e no 400): hoje, 57% e 73%; com a Lança e a
fresta maior valendo, 75% e 65%; se somassem, 20% e 4%.

**A leitura:**
- **O tanque contra o golpe entra na meta no 120, no 200 e no 400** (84%, 79% e 72%; eram 86%, 96% e 99%). No 60 nada muda:
  a Lança ainda não tem ponto. Com o lado trocado no sorteio (o golpe primeiro), o 400 dá 77%: o mesmo resultado.
- **O custo: o golpe contra o arcano sobe 10 pontos no 400** (72% → 82%, dois acima da meta; 83% com o lado trocado). A
  fresta também passa pela defesa do arcano. Baixar a Lança não resolve (com 50% e 55% no V, de 81% a 82% nas amostras de
160 e 320 lutas; com menos, o tanque volta a passar de 80%): é a
  revisão do arcano (o item 5b), que já está fora no começo (o arcano perde do tanque em 91% no 60) e espera a garra A.
- **É a peça contra o tanque:** o galho do 400 sem a Lança vence o tanque em 0% (com ela, de 16% a 28%, conforme a amostra).
  Sem o Talho Rápido ou o Ritmo de Caça, o galho vence igual: são os próximos da revisão do golpe (5c).
- **Mais forte que isso, o golpe vira:** 66% no V dá ao golpe 60% contra o tanque no 400, e 77% no V, 82%.
- **Na defesa, empata com o que troca:** o muro do bichinho golpe de verdade (#114, nível 127) com a Lança no lugar do Golpe
  certeiro, do Ímpeto ou do Golpe letal: de 0 a +4 níveis na Praça, no Pico e no Forte. Nem armadilha, nem a única escolha.
- **O resto do checklist não muda:** o paralelo segue com zero campos (27 bichinhos); o golpe veloz, o atirador, as
  escolhas e a vida dão os números da revisão 2 (a régua deles não usa a Lança).

**Um achado de passagem (de antes da troca):** no Forte, o mesmo #114 sem o Ímpeto cai de 790 para 248 níveis, com
qualquer talento no lugar, menos o Olho de águia (790). O código publicado (b74a5af) dá o mesmo. O Forte cobra o ritmo ou o
alcance do golpe; fica nas lacunas do mapa, para a régua da defesa por talento.

### O que muda para quem joga

A Ponta da Lança, na árvore do golpe, diz e faz outra coisa: "O crítico acha a fresta: atravessa parte da defesa, da guarda
e dos espinhos de quem leva. Não soma com outra fresta: vale a maior." Ninguém a tinha, então ninguém perde nada. O golpe
que a escolhe passa a vencer o tanque no meio e no fim, na arena; na defesa, ela rende como os outros talentos do golpe. O
changelog conta.

### As réguas desta etapa

- `bichinho_checklist.py triangulo --lutas 320` (o antes: `--ordem golpe=firme,duplo,letal,...` sem a Lança); `--unico
  golpe=oculos_grifo` veste o lendário nas faixas de lendários; `--niveis 200,400` só mede essas faixas; `--mexe
  ponta_lanca.pierce=0.25` dá outro número com a mesma régua; `talentos sem --galho golpe` a tabela e o galho sem cada um.
- `bichinho_muro.py --bichinho 114 --lugar forte --variantes troca:impeto:ponta_lanca`: o muro de quem escolhesse outro
  talento com os mesmos pontos.

## 13. O arcano contra o golpe: o talento que faltava na régua, os seis elementos e a Fresta Arcana (11/12/2026)

> O dono (11/12/2026): "Bora ver arcano contra golpe, e acho que arcano tá com talentos a menos".

### Resumo

- **Ele tinha razão, na régua:** a ordem do arcano (`arena_balance.TREE_ORDER`) tinha oito talentos e não tinha o do
  elemento (a Maré cheia, o Fogo vivo...). No nível 400 (80 pontos), o arcano deixava 8 sem gastar. O "golpe vence o arcano
  em 82%" da seção 12 era isso: com o talento do elemento, 73% (a maré, 320 lutas), dentro da meta. No jogo, todo arcano tem
  nove (os oito e o do elemento dele), como o tanque; o golpe tem dez.
- **A régua media só a maré, o melhor elemento do arcano na arena.** Nos seis (os dois lados do mesmo elemento, a média), o
  quadro é outro: no 400, o arcano vence o tanque em 49% (79% na maré, de 29% a 44% na rocha, na folha, na brasa e no raio),
  e o tanque ainda vence o golpe em 85% (a Lança, calibrada na maré, deixava 72% lá). Agora o checklist mede nos seis.
- **O arcano contra o golpe está na meta no 120 e no 400** (75% e 72%) e fora no 60 (94%) e no 200 (47%: o arcano vence o
  golpe). As duas pontas são o Foco (o poder sai mais vezes) e o piso da garra: o arcano ganha o Foco no grau V perto do 200 e
  passa a soltar um poder por golpe. É a garra A (item 6) que muda isso; mexer num talento agora seria refeito depois dela.
- **Feito (número dentro do que o dono aprovou):** a Ponta da Lança de 50% para **58% no grau V** (o tanque contra o golpe:
  81%, 83% e 76% no 120, no 200 e no 400, nos seis elementos).
- **A proposta (o dono decide):** a **Fresta Arcana**, o décimo talento do arcano: o poder acha a fresta e atravessa parte da
  guarda de quem leva (35% no grau V), só na arena. É a irmã da Lança, a peça contra quem vence o arcano no fim (o tanque).
  Com ela, o 400 fica com os três lados na meta: 76% · 70% · 73%.

### O que existe hoje, medido (960 lutas por par: 160 em cada elemento, cada um com as suas sementes)

| | Nv 120 | Nv 200 | Nv 400 |
|---|---|---|---|
| A régua de antes (só a maré, o arcano com 72 dos 80 pontos; 320 lutas) | 84 · 77 · 21 | 79 · 35 · 85 | 72 · 82 · 67 |
| A régua nova (os seis elementos, o arcano com o talento do elemento) | 85 · 74 · 32 | 89 · 44 · 72 | 85 · 72 · 49 |

No 60, nos seis: 59 · 94 · 8. Por elemento, no 400 (tanque>golpe · golpe>arcano · arcano>tanque): a brasa 78·78·43, a maré
72·82·82, a folha 91·54·31, o raio 89·74·44, a sombra 86·76·68 e a rocha 94·66·29.

**O que pesa no arcano** (a maré, 80 lutas; o galho do 400 sem cada um, contra o golpe e o tanque): o Canalizar (24% → 2% e
78% → 35%), o Brilho, o Eco e o Selo pesam; o Foco não pesa no 400 (o arcano já está no piso da garra), e a Vastidão, o
Transbordo e o Alento mexem 2 pontos contra o golpe (são do poder em área e da cura: a arena de muitos e a defesa). Os
arcanos de verdade do 300 para cima põem de 15 a 20 graus nos talentos do tanque (a Casca, o Vigor, o Provocar, a Guarda
arcana, o Aparo) e no Ímpeto, e não na Vastidão nem no Transbordo (ninguém os tem no grau V).

**A guarda é a defesa do tanque contra o poder:** no 400, o tanque da régua segura 49% do poder (a guarda 0,65 vezes
`POWER_GUARD` 0,55, mais a Guarda arcana 0,13); o golpe e o arcano seguram 7%. As forças são as mesmas nos três (a régua
compara os talentos), então a defesa (a armadura) não separa os arquétipos: a guarda separa.

### O que os jogos ensinam

- **A penetração mágica é a ferramenta de quem solta feitiço contra quem acumula resistência:** no League of Legends, cada
  ponto de resistência mágica é 1% a mais de vida contra magia, e a penetração tira esses pontos antes da conta; ela vale
  muito contra o tanque e quase nada contra quem não tem resistência
  ([Magic penetration](https://wiki.leagueoflegends.com/en-us/Magic_penetration),
  [Magic resistance](https://wiki.leagueoflegends.com/en-us/Magic_resistance)).
- **A mesma lição da seção 12:** a resposta ao que segura o dano mora em quem ataca, numa escolha, e não numa regra para
  todos.

### A escada

- **Ajustar um número:** a Lança (feito) e o talento do elemento na régua (feito). Não alcança o arcano contra o tanque no
  400: nenhum número de talento do arcano de hoje passa pela guarda.
- **Ligar e recontextualizar:** o poder de longe do Cachecol de Musgo (`far_spell`) num talento do arcano, no lugar do
  Transbordo, deixa o arcano mais forte contra os dois lados (o golpe vence o arcano em 56% e 46%, com 30% e 50% no V): quebra
  a roda. Recusado na medida.
- **Estender (degrau 4):** a fresta (`pierce`, dos Óculos do Grifo e da Lança) passa ao poder, na guarda: `spell_pierce`, a
  mesma conta (a guarda vezes 1 menos a fresta), num talento do arcano. A guarda é quase só do tanque, então a fresta do poder
  é contra ele e quase nada contra o golpe. Na defesa e na Reunião não vale (os monstrinhos não têm guarda contra o poder; a
  Lança também não vale na Reunião).
- **Criar ou substituir:** criar dá ao arcano os dez talentos do golpe (o "talento a menos" que ele viu) e não tira nada de
  ninguém; substituir o Transbordo mantinha nove, com os pontos de volta para os 2 bichinhos que o têm. **O dono escolheu
  criar** (11/12/2026: "pode criar o novo talento, vamos trabalhar na nova forma da garra, mas antes você precisa garantir
  que a régua seja uma matriz completa"). Na régua, a Fresta é o sexto talento do arcano, e o Transbordo, o último.

### O número, medido (a Fresta como o sexto talento do arcano, depois do Selo; a Lança com 58%; 960 lutas por par)

| No 400 | tanque>golpe | golpe>arcano | arcano>tanque |
|---|---|---|---|
| A régua nova, a Lança com 50% | 85% | 72% | 49% |
| A Lança com 55% | 80% | 72% | 49% |
| **A Lança com 58%** | **76%** | **72%** | **49%** |
| A Lança com 55% e a Fresta com 30% no V | 80% | 71% | 70% |
| A Lança com 55% e a Fresta com 40% no V | 80% | 70% | 75% |
| **A Lança com 58% e a Fresta com 35% no V** | **76%** | **70%** | **73%** |

Com a Lança em 58%, no 120 e no 200: 81 · 75 · 32 e 83 · 47 · 72. A Fresta só chega no 400 (o sexto talento fecha perto do
nível 270), então não mexe no 60, no 120 nem no 200.

**A leitura:**
- **A Fresta é contra o tanque e não contra o golpe:** o arcano contra o tanque sobe 24 pontos, e o golpe contra o arcano
  muda 2. O poder de longe, no mesmo lugar, mexia os dois.
- **O elemento ainda separa muito:** com a Fresta, o arcano da maré vence o tanque em 90%, e o da folha, em 55%. O que a maré
  tem (a lentidão e o empurrão) é o jeito de o arcano manter o tanque longe; é a revisão dos talentos de elemento, depois.
- **A Lança com 58% segue abaixo dos Óculos (60%)** e não mexe no muro: o #114 ganha +4 níveis com ela no lugar do Golpe
  certeiro (era +3), e o #12, +5 em 3.584 (era +11; ruído).
- **O resto do checklist não muda:** o paralelo segue com zero campos (27 bichinhos); o golpe veloz, o atirador, as
  escolhas e a vida dão os números da revisão 2.

### O que muda para quem joga

- **No ar:** a Ponta da Lança atravessa um pouco mais (de 18,5% no grau I a 58% no V). Ninguém a tem ainda.
- **A Fresta Arcana (aprovada, no ar):** a árvore do arcano mostra um décimo talento, "Fresta Arcana: o poder acha a fresta e
  atravessa parte da guarda de quem leva, na Arena", de 11% no grau I a 35% no V. O ícone é do `bichinho-arte`.

### As réguas desta etapa

- `bichinho_checklist.py triangulo` mede nos seis elementos (o padrão, `--elemento todos`: a média, e cada elemento na linha
  de baixo; as lutas divididas entre eles, cada um com as suas sementes). `--elemento mare` volta à régua de antes. Com as
  mesmas sementes nos seis, a média tinha o ruído de um elemento só (uma rodada deu o arcano contra o tanque em 59%, e a de
  sementes separadas, 49%).
- O arcano da régua gasta os pontos que sobram no talento do elemento ("elemento" em `TREE_ORDER`, `arena_balance.tree_order`).
- A Fresta: `spell_pierce` em `petpower` (o talento, `NO_MOD`, `TREE_COMBAT_MODS`, a frase) e no `petarena.hurt` (a guarda
  do poder vezes 1 menos a fresta); o teste `test_the_arcane_crack_lets_the_power_through_the_guard_only_in_the_arena`.

## 14. A matriz completa da arena e a personalidade (11/12/2026): o antes da garra

> O dono (11/12/2026): "vamos trabalhar na nova forma da garra, mas antes você precisa garantir que a régua seja uma matriz
> completa, todos elementos de todos os tipos de build vs todos elementos de todos tipos de builds e se a personalidade/rede
> neural influenciar em algo de forma relevante com todas as personalidades que afetam também".

A régua: `scripts/bichinho_matriz.py` (as partes `matriz`, `personalidade` e `jeitos`; os números em JSON, em
`data/regua/`). As builds pela árvore (`arena_balance.tree_kit`, com a Fresta Arcana e a Lança com 58%), os itens de cada
faixa, e cada par com as suas sementes.

### A matriz: 21 células (3 builds × 6 elementos e o sem elemento) contra as 21, 40 lutas por par

| Nível | tanque>golpe | golpe>arcano | arcano>tanque | A meta | O triângulo virado (menos de 35%) |
|---|---|---|---|---|---|
| 60 | 53% | **87%** | **15%** | 50–85% | 52 de 147 combinações |
| 120 | 78% | 70% | **40%** | 55–85% | 21 de 147 |
| 200 | 83% | **44%** | 75% | 60–85% | 13 de 147 |
| 400 | **75%** | **65%** | **77%** | 65–80% | 3 de 147 (o arcano da folha contra o golpe da rocha, do raio e do sem elemento) |

A média é de todas as 49 combinações de elemento de cada par de builds (a roda entra, e se compensa); só com os pares do mesmo
elemento, os números ficam a 4 pontos destes. **No 400, os três lados estão na meta** (era o que a Fresta e a Lança
buscavam). No começo e no meio, o arcano é quem sai: fraco no 60 e no 120, forte demais contra o golpe no 200 (o Foco e o
piso da garra, a seção 13).

**A força de cada célula no 400** (a vitória média contra as 21): o golpe vai de 38% (o sem elemento) a 51% (a maré); o
tanque, de 38% (a folha) a 61% (a brasa); o arcano, de 43% (o raio) a 62% (a folha e a maré).

**As combinações dominantes** (o dono, logo depois: "Só pra deixar registrado, não tem problema em ser um pouco mais pendente pra uma build em cima de outra, ainda mais quando elemento é forte quanto a ele; não vai ser sempre 60-80%, não tem como ser flat porque temos muitas variáveis; o que não pode ter é uma combinação dominante que não perde de ninguém ou que massivamente ganha da maioria"): nenhuma no 60 e no 400. No 120, o tanque da folha e o da
maré vencem por 75% ou mais 12 e 11 das 20 outras, e o tanque, como build, não perde de nenhuma com qualquer personalidade
(16 dos 18 jeitos): é o arcano fraco do meio, o que a garra A mexe. No 200, o arcano sem elemento não perde de ninguém (a
pior, 55%), mas nenhum bichinho passa do nível 4 sem despertar um elemento: fica só na régua.

**Um achado:** o tanque contra o tanque no 400 nunca termina antes do tempo: todas as lutas passam dos 60 s e acabam quando a
areia fecha (perto de 78 s), com os dois quase sem vida. Quem aguenta o fim da areia é o elemento (o tanque da folha e o da
rocha perdem de quase todos). Não é do triângulo; fica nas lacunas.

### A personalidade: o que pesa na luta da arena

Na arena, a personalidade entra por três caminhos: o Valente bate até 15% mais forte e o Dorminhoco até 10% mais devagar
(vezes a fase, `pet.will`); o temperamento (os seis traços, de 0,6 a 1,5) multiplica o que a rede sente; e o que a rede
aprendeu com os cuidados muda a jogada que ela escolhe (atacar, guardar, cercar, recuar). As marcas da criação (o
disciplinado, o mimado, o arisco, o sereno) e o teimoso não entram na luta da arena.

Cada jeito na build da coluna, contra o neutro de cada build (o temperamento no meio, a rede sem nada aprendido), nos sete
elementos (196 lutas por célula, o ruído perto de 4 pontos): o quanto muda do neutro. Só o que passa do ruído:

| Jeito | No 120 | No 400 |
|---|---|---|
| Valente no máximo | o golpe +12 a +20; o tanque +7 a +10 | o golpe contra o golpe +12; o tanque contra o arcano +8 |
| Valente no mínimo | o golpe −12 e −13; o tanque contra o arcano −19 | o tanque contra o arcano −13; o arcano contra o arcano −11 |
| Dorminhoco no máximo | de −6 a −18 em todas as builds | o golpe contra o tanque −11 |
| A rede que aprendeu a guardar | contra o arcano: o golpe −27, o tanque −31; o tanque contra o golpe +16 | o golpe contra o arcano −12, o tanque contra o arcano −14; o tanque contra o golpe +10 |
| A rede que aprendeu a cercar | o arcano +15 contra o golpe, +21 contra o tanque | o arcano +6 a +9 |
| A rede que aprendeu a atacar | o golpe contra o arcano +10 | o tanque contra o arcano +9 |

O Guloso, o Curioso, o Carinhoso e o Sensível ficam dentro do ruído (o arcano contra o arcano no 120 tem o neutro baixo por
acaso, 42%: as diferenças dessa coluna estão uns 8 pontos para cima).

**A leitura:**
- **A personalidade pesa tanto quanto um talento** no meio do jogo, e um pouco menos no fim. É o pilar da personalidade
  funcionando ("mais forte no jovem e no adulto").
- **A rede faz o seu próprio pedra-papel-tesoura:** guardar é bom contra o golpe e ruim contra o arcano (o poder passa pela
  guarda); cercar é a jogada do arcano (ele espera a garra perto do alvo). A garra A muda a jogada de cercar (a garra passa a
  encher no tempo), então esta tabela é o antes dela.
- **A matriz de cima usa a personalidade ao acaso** (cada semente, um temperamento e uma rede), a média da população.

### Os comandos

- `bichinho_matriz.py matriz --lutas 40 --grades` (as quatro faixas, uns 20 minutos com 14 processos);
- `bichinho_matriz.py personalidade --lutas 160 --niveis 120,400` (cada jeito no espelho, na maré);
- `bichinho_matriz.py jeitos --lutas 28 --niveis 120,400` (cada jeito contra as três builds, nos sete elementos; uns 35
  minutos);
- `--mexe TALENTO.CAMPO=VALOR`, como no checklist; `--saida` grava o JSON para o antes e o depois.

## 15. O pacote 2, a defesa na regra da arena: a medida (14/12/2026)

O dono (14/12/2026): "precisamos acelerar essas etapas"; o plano em pacotes (1, os chefões, aprovado; 2, a defesa; 3, o
covil). A régua: `scripts/bichinho_muro.py --variantes regra:...` (a defesa com os campos do perfil da arena), o banco só
lendo, cada bichinho acordado e sozinho no lugar dele.

### O muro de cada bichinho, como está e com a regra da arena

| Bichinho | Nível | Lugar | Como está | Os talentos sem teto (`caps+soft`) | O ritmo, o crítico e o alcance | A luta inteira (`luta`) | O item em logaritmo (`item`, sem converter os monstrinhos) |
|---|---|---|---|---|---|---|---|
| #163 | 459 | Praça | 4.401 | 4.387 | 4.401 | 4.386 | 149 |
| #12 | 403 | Pico | 3.840 | 2.964 | 3.870 | 3.840 | 116 |
| #72 | 541 | Dunas | 2.000 (o marco) | 2.000 | 2.000 | 2.000 | 157 |
| #178 | 171 | Dunas | 1.589 | 1.008 | 1.590 | 1.580 | 27 |
| #105 | 377 | Praça | 1.014 | 1.023 | 1.024 | 1.015 | 130 |
| #112 | 133 | Praça | 1.007 | 1.002 | 1.040 | 1.036 | 67 |
| #114 | 130 | Praça | 796 | 796 | 800 | 796 | 72 |
| #113 | 107 | Abismo | 669 | 665 | 673 | 666 | 2 |
| #90 | 132 | Pico | 579 | 579 | 580 | 580 | 89 |
| #179 | 80 | Praça | 568 | 568 | 568 | 569 | 66 |

O muro de uma semente só balança com os chefões de marco (a busca supõe que passar é monótono). Com 8 sementes por nível
(as vezes que passa): o #178 passa no 800, 1.000, 1.200 e 1.500 em 0, 4, 3 e 3 de 8 hoje, e em 4, 7, 7 e 7 com a luta
inteira; o #12 passa em tudo até o 3.800 hoje e com a luta inteira (só os talentos sem teto, isolados, derrubam: 3 de 8 no
1.000), o #112 vai de 5 para 8 de 8 no 1.000.

### O que a medida diz

- **A luta inteira da arena na defesa (o pacote 2a)** (os talentos sem teto e com a potência da arena, o ritmo, o crítico e o
  alcance): o muro fica igual ou sobe um pouco (de −0,3% a +3% numa semente; o tanque passa mais vezes com 8). Os campos
  andam juntos: os talentos sem teto, sozinhos, pesam contra; com o ritmo e o crítico, se compensam. Pode ir sem conversão.
- **O item em logaritmo (o 2b, a etapa 6) reordena o muro**: sem refazer os monstrinhos, todos caem para 2 a 157; e a ordem
  muda (o #12 do 2º para o 4º, o tanque #178 do 4º para o 9º, o #113 para 2, o #90 sobe). Uma curva nova dos monstrinhos
  acerta a média, não cada um: o tanque e quem vive da vida vezes o item perdem; quem vive do poder ganha. O item segue
  contando (cada item melhor sobe o muro), mas o treino e os talentos passam a pesar mais que hoje (o item é de 89% a 99,9%
  do muro, a seção 9).

### O que o dono decide

1. **O 2a** (a luta da arena na defesa, o muro igual): a recomendação é ir junto com o pacote 1, na quarta.
2. **O 2b, o item na defesa:**
   - **A (a recomendação): o item fica inteiro na defesa, como campo com nome** ("a defesa é onde o farm aparece
     inteiro"): o muro de ninguém muda, e o motor fecha com o 2a. Fica a dívida conhecida: o treino e os talentos pesam pouco
     no muro (de 0% a 4%), um assunto de equilíbrio para os talentos, não do motor.
   - **B: o item em logaritmo, com a curva dos monstrinhos refeita** para a média ficar: os números encolhem e a build pesa
     mais, mas o muro de cada conta troca de lugar (o tanque e o #113 caem muito).

## 16. O pacote 3, o covil pelo grau: a medida (14/12/2026)

O dono (14/12/2026): "Bora covil pra fechar e já poder remover os código legado, pra evitar confusão". A régua:
`scripts/bichinho_covil_grau.py` (o motor do jogo, `petlive._member`, `petreunion.fight` e `petlive.free_points`, no código de
antes, a cópia publicada `c56a0b7`, e no novo), com os 9 bichinhos vivos de nível 30 para cima, sozinhos, contra os 12 chefões,
4 sementes. A beira é o grau mais alto que cai sozinho na hora (na fase 1, a busca); nela, a luta inteira de terço em terço.

### A forma

- **O bichinho:** o perfil "covil" do lutador, a regra dos chefões com o item inteiro (a escala do muro, a decisão A). As
  fichas, antes da luta: o dano de verdade ÷ o de antes (o nivelado × `force`) vai de 27,9 a 43,2 (0,6 grau entre o maior e o
  menor), e a ordem do covil fica; a vida não se compara sem a luta (a de antes levava a defesa e a guarda, que a luta contava de
  novo).
- **O chefão:** a escala do grau, `LAIR_SCALE` × `hp_at(nível)`, na carapaça (o golpe de quem chega na beira passa por ela como
  o do nivelado pela do evento), no golpe (`mid` = `LAIR_MID` × a escala) e na vida da luta (`EVENT_HP` × a escala); a vida
  do grau são `ROUNDS` rodadas de `LAIR_DPS` × a escala.

### O antes e o depois (as constantes calibradas: `LAIR_SCALE` 6,16e-3, `LAIR_MID` 100, `LAIR_DPS` 40)

| Bichinho | Nível | Trilha | Beira antes | Depois | Rodadas no grau de antes (depois ÷ antes) | Quedas por rodada na beira |
|---|---|---|---|---|---|---|
| #72 | 542 | arcano | 296 | 296 | 1,62 | 0,0 → 0,7 |
| #90 | 133 | — | 0 | 0 | 0,71 | 5,5 → 4,8 |
| #105 | 379 | arcano | 422 | 421 | 1,02 | 0,0 → 0,0 |
| #112 | 133 | tanque | 44,5 | 44,5 | 1,05 | 0,0 → 0,0 |
| #113 | 108 | arcano | 15 | 15 | 0,82 | 3,7 → 0,4 |
| #114 | 130 | golpe | 21 | 21 | 1,17 | 0,6 → 0,0 |
| #163 | 459 | arcano | 433,5 | 433,5 | 0,99 | 0,0 → 0,0 |
| #178 | 174 | tanque | 108 | 108,5 | 0,82 | 0,0 → 0,0 |
| #179 | 80 | tanque | 0 | 0 | 0,89 | 3,9 → 3,0 |

A mediana dos 12 chefões de cada bichinho. Todos: a beira igual em 87 de 108 pares e a um grau nos outros (por trilha e por
chefão, a mediana é 0); no grau da beira de antes, as rodadas em 1,02 vez (de 0,32 a 5,10; 92% entre a metade e o dobro) e as
quedas na mesma faixa (menos de 1, de 1 a 5, 5 ou mais por rodada) em 81%; um grau acima, 1,06 vez e 85%.

### O que fica de fora

A sala com mais de um (a conta é a soma das partes, como antes: o golpe do grau mede a vida de cada um pelo grau, e não pela
sala), as mecânicas da semana e o Furioso, a chegada aos poucos, o sono e a fome no meio da hora. A publicação espera não haver
rodada do covil aberta: a rodada guardada antes leva o bichinho nivelado com a força, e a conta nova não a refaz.


## 17. Para a revisão dos talentos (a próxima sessão, pedido do dono de 14/12/2026)

O motor fechou em 14/12/2026: um lutador só (`petfighter`), três perfis por cima da arena (a defesa difere em 14 campos, os
chefões em 1, o covil em 2: `scripts/bichinho_motores.py regras`), e nenhum número do bichinho na luta se calcula fora dele.
O que a revisão dos talentos precisa saber antes de começar:

- **Uma conta só:** mexer num talento muda a arena, a defesa e os chefões juntos (os perfis só trocam a escala do item, o lugar
  das faixas do crítico e o que é do lugar). Meça os três: a matriz da arena (`bichinho_matriz.py`, `bichinho_checklist.py`), o
  muro (`bichinho_muro.py`, `troca:DE:PARA` para mover pontos) e os alvos dos chefões (`bichinho_chefoes_habilidades.py
  --conferir`, hoje 149 de 153; as 4 falhas são de antes).
- **O peso do talento no muro é pequeno** (de 0% a 4%): é a decisão A do dono (o item inteiro na defesa, onde o farm aparece).
  O talento decide a arena e os chefões; na defesa, o item manda.
- **As travas:** a força conta em todo lugar (o único nivelado é o chefão de evento); o refazer é caro; os espinhos não se
  mexem (o dono recusou em 11/12: a resposta ao tanque veio pela Ponta da Lança, um talento do golpe).
- **Os itens abertos do checklist que são de talento:** 5c (os que não pesam: a Pedra, o Aparo, a Retomada, o Talho Rápido e
  o Ritmo de Caça), 5e (o arcano do começo e do meio), 5f (o elemento na arena: a maré vence o tanque em 82%, a rocha em 29%),
  7 (a defesa no golpe do tanque, só com contrapeso), 8 (os números das peças até a meta de 65% a 80% no 400), 9 (o golpe veloz
  e o atirador), 10 (a Montanha e a Lua dominam), 26 (o arcano do topo cadenciado) e 27 (todo mundo ataca de perto).
- **Duas decisões do pacote 1 que esperam o dono e mexem no arcano contra chefão:** o efeito do elemento no poder (o branch
  local `pacote1-efeito`) e o golpe que erra enchendo a garra (item 24).
