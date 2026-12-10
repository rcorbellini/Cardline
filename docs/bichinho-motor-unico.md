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
| O covil | o bichinho escala pela força medida no lutador da defesa | o chefão escala pelo grau, como o Mythic+ | o covil inteiro (etapa 5) |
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

1. **O triângulo** (`arena_balance.py build`, nível 60, as mesmas forças): o tanque vence o golpe em 85% e o arcano vence o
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
