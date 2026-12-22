# A identidade de cada chefão em cada contexto

O pedido do dono (08/12/2026): cada chefão tem a individualidade dele, e ela vai junto para todo lugar em que ele aparece.
"O Kraken é um chefe anti golpe. Os golpes dele são pensados pra isso, e tanto quando ele for invocado no evento, quanto
no covil, quanto na batalha dos 3, quanto numa fase da Rainha, a característica (e todos os golpes dele) precisa ser
levada pro seu contexto."

Este documento é a ficha de cada um: o que ele é, onde cada parte disso mora no código, como aparece em cada contexto e o
que ainda não está tangível (os pontos de melhoria, no fim). Quem guarda a ficha é o agente `bichinho-chefoes`
(`.claude/agents/bichinho-chefoes.md`): toda mudança num chefão confere a ficha antes e a atualiza no mesmo commit.

A lore de cada um está em `docs/bichinho-lore/chefoes/`. A medida das builds é a de 08/12/2026
(`scripts/bichinho_evento_solto.py --motor --builds --chefoes`, os 10 bichinhos do banco, 36 eventos).

## A regra dos contextos

O chefão é o mesmo bicho em todo lugar. O que muda de um contexto para outro é **a escala**, nunca **o jeito**.

| Contexto | O que é | A escala (o que o dono definiu) | No código |
|---|---|---|---|
| A defesa do lugar | o chefão do caminho, a cada dez níveis | a origem: a regra da lore em números pequenos | `petdefense.BOSSES` (nas levas) |
| O evento | o chefão gigante, a cada seis horas, de todos | **nivelado**: os bichinhos com as forças iguais | `petlive` com `free`, `petreunion.solo_event`, `brawler(level=True)`; a vida de cada um, `petdefense.event_hp` |
| O covil | o chamado, num grau | **respeita o nível invocado**: o bichinho de verdade (a escala do muro), e o chefão cresce com o grau (a carapaça, o golpe e a vida; o jeito fica, 14/12/2026) | `petlair`, `petreunion.lair_ref`, o perfil "covil" do `petfighter` |
| A Reunião dos Filhos | três chefões juntos, toda terça | **o tipo potencializado pela fúria**: a cada irmão que cai, o que ele é fica mais forte | `petreunion` (`ROLES`, `KITS`, `FURY_*`) |
| A Rainha das Doze | uma cabeça de filho por fase; na Reunião (a fase 2, 11/12/2026), as cabeças são os três filhos da noite na ordem em que caíram, cada uma sem fúria; a cabeça nova (12/12/2026) entra presa no momento do filho até o time dar a resposta dele (no máximo 40 min; a vida pelas três cabeças, `petlair.queen_hp`) | **a versão difícil** do chefão da forma: a resposta dele vira a chave da fase | `petdefense.queen_form` (`heads`), `queen_spec` (`presa`), `petlive._room` (`queen`, `reunion`, `fresh`), `petreunion.fight` (`fresh`, `END_COUNT`), `petreunion.descend` |

## As peças da identidade e onde cada uma vale

Cada chefão é feito destas peças. A coluna de cada contexto diz se a peça chega lá **hoje**.

| A peça | O que diz | Onde mora | Defesa | Evento | Covil | Reunião | Rainha |
|---|---|---|---|---|---|---|---|
| O golpe da lore | o ataque dele (a tinta, o sopro, o pisão…) | `BOSSES[...]["skill"]` → `petreunion.SKILLS` | sim | sim | sim | sim | sim |
| A classe (a defesa) | tanque, anti-golpe, frágil ou equilibrado | `petreunion.DEFENSE` | — | sim | sim | sim | sim |
| O papel | Escudo, Curandeiro ou Golpe: a vida, o alcance, o jeito de andar, o golpe de sempre | `petreunion.ROLE_OF` → `KITS` | — | sim | sim | sim | sim |
| O momento | a janela em que um jeito de time passa melhor (a resposta), que a resposta encerra antes (os doze desde 12/12/2026, `end`) | `petdefense.MOMENTS` | — | sim | sim | sim (um por irmão, desde 09/12/2026) | **sim, e mais:** a cabeça nova fica presa nele, um atrás do outro, até a resposta (12/12/2026; nos três de `LORE_MOMENT` também) |
| O ajuste próprio | o que só ele tem (a tinta grossa, o fogo triplo) | `petdefense.BOSS_TUNE`, `petreunion.QUICK` | parte | sim | sim | sim (desde 09/12/2026) | sim |
| A fúria | o que cresce quando ele aperta | a fase (`solo_event`); na Reunião, cada irmão caído (`FURY_*`) | — | pelo papel | pelo papel | **pelo papel** | pelo papel |
| O corpo da defesa | voa, nada, não queima, fecha as feridas | `BOSSES` (`fly`, `swim`, `fireproof`, `regen`) | sim | **não** | **não** | **não** | **não** |
| O golpe que tira vida | num só ou a onda | `petdefense.BOSS_SHAPE` | — | **não** (só no cerco antigo) | **não** | **não** | **não** |

O que a tabela mostra: a identidade inteira chega no evento, no covil, na Reunião e na Rainha. Até 09/12/2026, a Reunião perdia o
momento e o ajuste próprio. A fúria de todos os contextos é a do papel; o ajuste `fury` de cada um (o Kraken, a Gosmatriz, a
Sombra) acelera o golpe da lore dele, que é o tipo.

**O mesmo chefão em todo contexto** (o dono, 09/12/2026): "não gosto dessa distinção entre comportamento no momento do trio e
sozinho [...] queria que a diferença fosse o modo operante mesmo". E: "o chefe que dá poder no covil não pode simplesmente não ter
esses poderes em outro contexto, isso perde a identidade dele". Os golpes, o momento, o `BOSS_TUNE` e os números de cada chefão
são os mesmos no evento, no covil, na Reunião e na Rainha. O contexto muda só o modo: nivelado, o grau, a fúria e, depois, a
versão difícil. A defesa do lugar é a origem e pode ser diferente. Na Reunião, o momento de cada irmão começa 8 s depois do
anterior (`MOMENT_LAG`), para os três não caírem juntos. A dureza que isso somou voltou pela vida dos irmãos (`HP_UNIT` 13% menor),
conferida na terça de 08/12 refeita (`noite`). Em 11/12/2026, a garra no ritmo do centro (uma regra dos bichinhos) deixou a sala
mais forte contra os chefões, e a vida subiu em todo lugar para a dificuldade voltar à de antes: a dos irmãos 10%, a de cada chefão
de evento de 6% a 13%, a da Rainha 9% e a régua do covil 16% ("A garra no ritmo do centro nos chefões", abaixo).

**O prêmio pela participação** (21/12/2026, o dono: "podemos fazer por participação, precisa colocar em algo pro suporte
também"; `docs/bichinho-reuniao-participacao.md`): nenhum chefão muda, nem a luta (o mesmo sorteio, os mesmos golpes); muda
quem leva o quê. O golpe de cada chefão que vai num bichinho enquanto esse bichinho é o alvo dele (`target`: a Provocação, o
alvo que ele escolheu andando) passa a contar como o que esse bichinho **segurou** (`held`, em `petreunion.fight`), e a parte de
cada conta no prêmio sai do dano, do que segurou e do que ajudou (`petlive.participation`), no evento, no covil, na Reunião e na
Rainha. O jeito de cada chefão aparece no prêmio: contra o Golpe que caça a ameaça (a arrancada no que mais bate), quem segura é
quem mais bate; contra o Escudo e o Curandeiro, que andam até um e ficam nele, é quem o puxou. A régua é
`scripts/bichinho_reuniao_parte.py`.

## Os dois eixos do "tipo"

O dono fala de tanque, suporte e glass cannon. No código isso está em dois eixos que nem sempre concordam:

- **O papel** (`ROLE_OF`, a Reunião): Escudo (o tanque), Curandeiro (o suporte), Golpe (o que bate).
- **A classe** (`DEFENSE`, a luta solta): tanque, anti-golpe, frágil (o glass cannon), equilibrado.

| Chefão | Papel | Classe | Concordam? |
|---|---|---|---|
| Golem Colossal | Escudo | tanque | sim |
| Mamute de gelo | Escudo | tanque | sim |
| Escorpião-rei | Escudo | tanque | sim |
| Dragão de Brasa | Golpe | frágil | sim |
| Ave-trovão Gigante | Golpe | frágil | sim |
| Grifo da tempestade | Golpe | frágil | sim |
| Devorador do abismo | Golpe | frágil | sim (a lore é de casca dura) |
| Sapo-rei | Curandeiro | equilibrado | sim |
| Ent Ancião | Curandeiro | equilibrado | sim |
| **Kraken** | Curandeiro | **anti-golpe** | **não**: o papel é suporte, o jeito é o anti-golpe |
| **Gosmatriz** | Curandeiro | **anti-golpe** | em parte: protege as crias (suporte) e o golpe afunda (anti-golpe) |
| **Sombra Faminta** | **Golpe** | **anti-golpe** | **não**: bate como glass cannon e defende como anti-golpe |

Respondendo à pergunta do dono: **o Kraken é o anti-golpe**, e na Reunião ele faz o papel de **suporte** (o Curandeiro).

## A medida de hoje (o evento, a luta solta)

A build sozinha contra cada chefão, em pontos por rodada (tanque / golpe / arcano), e a razão golpe ÷ arcano: acima de 1 o
golpe vale mais, abaixo o poder vale mais.

| Chefão | Classe | Tanque / golpe / arcano | Golpe ÷ arcano | A classe aparece? |
|---|---|---|---|---|
| Grifo da tempestade | frágil | 1,23 / 2,93 / 2,02 | 1,45 | sim |
| Dragão de Brasa | frágil | 1,22 / 2,75 / 1,94 | 1,42 | sim |
| Ave-trovão Gigante | frágil | 1,05 / 2,62 / 1,93 | 1,36 | sim |
| Devorador do abismo | frágil | 1,16 / 2,54 / 1,91 | 1,33 | sim |
| Sapo-rei | equilibrado | 0,79 / 1,64 / 1,56 | 1,05 | sim |
| Ent Ancião | equilibrado | 0,78 / 1,62 / 1,65 | 0,98 | sim |
| Escorpião-rei | tanque | 0,74 / 1,57 / 1,61 | 0,98 | sim (o golpe e o arcano perto) |
| Mamute de gelo | tanque | 0,73 / 1,56 / 1,61 | 0,97 | sim |
| Golem Colossal | tanque | 0,66 / 1,30 / 1,45 | 0,90 | sim |
| Gosmatriz | anti-golpe | 0,67 / 1,25 / 1,60 | 0,78 | sim |
| Sombra Faminta | anti-golpe | 0,73 / 1,21 / 1,56 | 0,78 | sim |
| Kraken | anti-golpe | 0,63 / 1,02 / 1,37 | 0,74 | sim, o mais anti-golpe |

No evento (e no covil e na Rainha, que lutam a mesma luta), a classe de cada um é tangível. A Reunião ainda não tem essa
medida por chefão (ponto de melhoria 8).

## A ficha de cada chefão

Em cada ficha: quem ele é (da lore), as peças, como aparece em cada contexto e o que falta. "Falta" é o que não chega, ou
chega de um jeito que não conta quem ele é.

### Kraken (Praia, Maré): feito em 08/12/2026, 9 de 9

- **Quem é:** o polvo gigante, velho e esperto, que se defende com a tinta e com os oito braços. Pune quem chega perto
  para bater.
- **O jeito:** anti-golpe pelo poder (o dono, 02/12 e 08/12/2026). Quando solta a tinta, quase nenhum golpe o acha; o poder,
  de longe, passa.
- **As peças:** a tinta (`tinta`: cega quem está perto, 22 de raio, a cada 9 s); o ajuste próprio (`BOSS_TUNE`: a tinta
  grossa, 90% de erro por 7 s, e o golpe que erra nela carrega o poder; os braços que prendem quem ela pega enquanto ela dura;
  na fúria, a tinta vem 0,8 vez o tempo por nível; ele se refaz, fecha 4,8 vezes mais das próprias feridas sozinho e 3,5 vezes
  na Reunião, sem a fúria); a guarda de janela (`DEFENSE`: 0,95 contra quem está na tinta, 0,75 fora dela); o papel
  Curandeiro; o momento Nuvem de tinta (o golpe não entra, metade do poder, e o poder não erra nela; dois combos limpam); na
  defesa, nada (a lentidão pega pela metade).

| Contexto | Como ele aparece | Tangível? |
|---|---|---|
| Defesa | a tinta nos perto (metade de erro, 3 s; o erro carrega o poder, a regra do cerco), nada | sim |
| Evento | a tinta grossa, os braços, a guarda de janela, a Nuvem de tinta e o polvo que se refaz: a tinta +38 de golpe sobre o arcano, a guarda +27; a razão 0,51; o dano 1,01 vez o de hoje | sim |
| Covil | o mesmo do evento, na régua do grau | sim |
| Reunião | a tinta grossa e os braços (antes, a tinta comum e o empurrão): a tinta +27; a razão 0,66; o dano 1,07 vez o de hoje | sim (o momento ainda não vai para a Reunião) |
| Fúria | a tinta mais vezes: +43, 15 pontos acima da Reunião (antes, −4: a fúria só o fazia curar mais) | sim |
| Rainha | a forma igual à do evento, com o golpe do tamanho dela, e a cabeça nova presa na Nuvem de tinta até os dois combos (12/12/2026) | em parte: falta medir a versão difícil com uma sala que a derrube |

O que mudou para chegar lá, medido (`scripts/bichinho_chefoes_habilidades.py`, 16 sementes):

| | Antes | Depois |
|---|---|---|
| a tinta (golpe − arcano), evento / Reunião / fúria | −9 / −7 / −4 | +38 / +27 / +43 |
| a guarda (golpe − arcano), evento | +36 | +27 |
| a razão golpe ÷ arcano, evento / Reunião | 0,42 / 0,38 | 0,51 / 0,66 |
| o dano do trio, evento / Reunião / fúria (vezes o de hoje) | 1 / 1 / 1 | 1,01 / 1,07 / 0,90 |
| os alvos | 4 de 9 | 9 de 9 |
| os alvos dos outros onze | 72 de 95 | 72 de 95 (nenhum caiu) |

Três escolhas da implementação, e o porquê:

- **O erro na tinta carrega o poder só na tinta dele** (e na Nuvem de tinta). Valendo para todo erro, os doze ficavam de 5% a
  30% mais fáceis e o arcano subia em todos; valendo para toda cegueira, a lama do Sapo-rei mudava e ele perdia o alvo da fúria.
  A lama fica como está até a vez dele.
- **O polvo se refaz** devolve a dureza: o que o deixava o mais duro dos doze no evento era o empurrão e o enrosco, que pegavam
  todos e apagavam a tinta. Na Reunião, a dureza é a do trio (`HP_UNIT`), por isso o número dele lá é outro (a escala do
  contexto). A cura dele não soma com a fúria do Curandeiro: somando, ele fechava tudo.
- **O fogo triplo do Dragão** (o ajuste dele) também ia para a Reunião com a mudança que leva o ajuste de cada um a todos os
  contextos; ficou só no evento até a vez do Dragão (derrubava quem entra no meio da rodada).

- **A observar (21/12/2026): a Investida da v2 o atordoa.** O dono aceitou: com o tanque levando a Investida, ele fica 5,6 s parado por rodada de 100 s no evento (o teto e o retorno decrescente da arena), e o trio tira 1,049 vez o de sem ela; a tinta e a cura esperam enquanto ele está parado; a tinta segue pegando o golpe (`ga:lore` 39). Vigiar se a Reunião e o covil, com mais tanques, o deixam parado mais que isso ("A v2 dos talentos nos chefões").

### Gosmatriz (Praça, sem elemento): feito em 09/12/2026, 8 de 8

- **Quem é:** a mãe das gosmas, calma e protetora; só briga pelas crias.
- **O jeito:** contra o alvo único, a favor da área, pela ninhada: o golpe afunda nas crias, e o poder em área as limpa.
- **As peças:** a ninhada (`divide`: as crias que a protegem, enquanto há uma ela sente metade; de 16 em 16 s, era 12; na luta
  solta é o momento dela, `LORE_MOMENT`); o golpe afunda na gosma (`BOSS_TUNE["reigosma"]["soak"]`: a cria sente metade do
  golpe comum, e o poder inteiro); a guarda de janela (`DEFENSE`: 0,90 com cria de pé, 0,85 sem nenhuma, `window` "ninhada");
  furiosa, a ninhada vem 0,8 vez o tempo por nível (`fury`); o papel Curandeiro. Na defesa, divide-se com dois terços e um terço
  da vida. Não é cabeça da Rainha.

| Contexto | Como ela aparece | Tangível? |
|---|---|---|
| Defesa | divide-se com dois terços e um terço da vida | sim |
| Evento / covil | a ninhada que segura o golpe e a guarda de janela: a ninhada +38 de golpe sobre o arcano, a guarda +32; o tanque, que bate num só, perde 70% para ela, o arcano 29%; a razão 0,47; o dano 1,11 vez o de hoje | sim |
| Reunião | a ninhada e a guarda: a razão 0,92 (a área ainda na frente); o dano 1,03 vez o de hoje. Na sala grande todos batem nas crias, e a ninhada pesa em todos igual (−1): o jeito ali vem da cria que segura o golpe e da guarda | em parte |
| Fúria | a ninhada mais vezes: a razão 0,63; o dano 0,91 vez o de hoje | sim |
| Rainha | cabeça na Reunião (11/12/2026), sem imunidade; presa na ninhada até quatro poderes do mesmo bichinho (12/12/2026); na chamada avulsa não aparece (as formas sorteadas são só os chefões com elemento) | em parte (ponto 5) |

O que mudou, medido (8 sementes; com 16, o mesmo 8 de 8 e o dano do evento 1,13 vez o de hoje):

| | Antes | Depois |
|---|---|---|
| a ninhada (golpe − arcano), evento | +11 | +38 |
| a guarda (golpe − arcano), evento | +34 (pesava mais que a ninhada) | +32 |
| o que o tanque perde para a ninhada / o arcano | 57% / 38% | 70% / 29% |
| a razão golpe ÷ arcano, evento / Reunião / fúria | 0,62 / 0,71 / 0,64 | 0,47 / 0,92 / 0,63 |
| o dano do trio, evento / Reunião / fúria (vezes o de hoje) | 1 / 1 / 1 | 1,11 / 1,03 / 0,91 |
| os alvos | 5 de 8 | 8 de 8 |
| os alvos dos outros onze | 78 de 96 | 78 de 96 (os mesmos números, alvo por alvo) |

O caminho: a guarda só com a ninhada (nenhuma sem cria) quebra a Reunião (a razão vai de 1,13 a 1,38: na sala grande as
crias caem depressa, e o golpe passa à frente). Com a cria que segura o golpe, a ninhada sozinha a deixa dura demais (o dano
0,57 vez o de hoje); a ninhada de 16 s devolve a dureza. A janela que fecha é a de 0,90 com cria e 0,85 sem.

- **A observar (21/12/2026): a Investida da v2 a atordoa.** O dono aceitou: com o tanque levando a Investida, ela fica 4,0 s parada por rodada de 100 s no evento (o teto e o retorno decrescente da arena), e o trio tira 0,955 vez o de sem ela; a ninhada espera enquanto ela está parada. Vigiar se a Reunião e o covil, com mais tanques, o deixam parado mais que isso ("A v2 dos talentos nos chefões").

### Sombra Faminta (Gruta, Sombra): feito em 09/12/2026, 12 de 12

- **Quem é:** o escuro do fundo da Gruta que aprendeu a se levantar. Paciente, quieta, gulosa: quer a luz e quem cai.
- **O jeito:** anti-golpe pelo escuro (o golpe não acha o que some) e come quem cai. Derruba os fracos e se cura com eles (o
  segundo jeito de segurar, só dela); **comer a tira do escuro**: a refeição é à vista e o poder a espanta.
- **As peças:** o escuro (`some`: some 3,5 s a cada 6,5 s; na luta solta é o momento, `LORE_MOMENT`); a refeição (quando um
  bichinho cai perto, ela sai do escuro e come por `meal` 1,5 s, à vista: o golpe a acha, e o poder ou o combo que a acerta a
  espanta e a cura se perde; sem susto, come `eat` 3,5 s do dano que a sala tira dela); anti-golpe (guarda 0,86, era 0,90); o
  papel **Golpe** (a vida curta e a caça); furiosa, o escuro vem mais depressa (`BOSS_TUNE["sombra"]["fury"]` 0,85).
- **Ela e o Devorador** (09/12/2026, o dono: "ver como vamos fazer ela ficar diferente da devoradora"):

  | | Devorador | Sombra |
  |---|---|---|
  | caça | o mais forte (morde quem mais ameaça) | o mais fraco (come quem cai) |
  | o escuro | é o ataque: morde de dentro dele | é a defesa: o golpe não a acha |
  | a cura | o roubo de vida da mordida | a comida de quem cai |
  | castiga | quem se cura (a fome) | a sala que deixa os fracos caírem |
  | a resposta | dano rápido, sem contar com a cura | o poder (a espanta), proteger os fracos |

  Comer quem cai é só dela; o Devorador não come quem cai. Não dê a ela corta-cura, nem a ele comida.
- **A semana pesa nela, e tudo bem** (o dono, 09/12/2026): na manhã de 09/12 (o Curandeiro e o Blindado), na fase 3 a fúria
  derrubava os fracos 19 vezes por rodada, e a comida (63%) e as curandeiras da semana (54%) curavam mais do que ela levava.
  "Isso não é um problema, é a roletagem da semana que deixou mais forte." O talento corta-cura ficou para depois.

| Contexto | Como ela aparece | Tangível? |
|---|---|---|
| Defesa | some, come quem cai | sim |
| Evento / covil | some, sai para comer à vista; o golpe faz 0,44 do arcano | sim |
| Reunião | o mesmo; a fúria a faz bater mais forte e sumir mais depressa | sim: a fúria derruba mais e dá mais comida, e o poder a espanta |
| Rainha | a forma do evento, e a cabeça nova presa no momento dele até a resposta (12/12/2026) | em parte: falta a versão difícil |

- **A observar (21/12/2026): a Investida da v2 a atordoa.** O dono aceitou: com o tanque levando a Investida, ela fica 6,9 s parada por rodada de 100 s no evento (o teto e o retorno decrescente da arena), e o trio tira 1,030 vez o de sem ela; o escuro e a refeição esperam enquanto ela está parada. Vigiar se a Reunião e o covil, com mais tanques, o deixam parado mais que isso ("A v2 dos talentos nos chefões").

### Dragão de Brasa (Vulcão, Brasa): feito em 11/12/2026, 8 de 8

- **Quem é:** a brasa viva, velha e paciente. Não corre atrás: espera chegar perto e sopra.
- **O jeito:** glass cannon que pede o tanque: bate muito, sem casca, e castiga quem enfrenta sem alguém provocando.
- **As peças:** o sopro (`sopro`: deixa o mais perto sem bater 2 s); frágil (0 / 0); Golpe; o momento Fôlego de fogo (o
  fogo no que mais bate; quem provoca toma no lugar; a resposta é o tanque); o ajuste próprio (o fogo triplo em quem não
  provoca, `bare` 3); na defesa, não queima.

| Contexto | Como ele aparece | Tangível? |
|---|---|---|
| Defesa | o sopro, não queima | sim |
| Evento / covil | tudo; o golpe faz 1,42 do arcano | sim |
| Reunião | tudo: o sopro no mais perto, o fogo triplo em quem não provoca e o Fôlego de fogo (desde 09/12/2026); fúria de Golpe | sim |
| Rainha | a forma do evento, e a cabeça nova presa no momento dele até a resposta (12/12/2026) | em parte: falta a versão difícil |

- **A observar (21/12/2026): a Investida da v2 o atordoa.** O dono aceitou: com o tanque levando a Investida, ele fica 6,6 s parado por rodada de 100 s no evento (o teto e o retorno decrescente da arena), e o trio tira 1,057 vez o de sem ela; o sopro e o fogo triplo esperam enquanto ele está parado. Vigiar se a Reunião e o covil, com mais tanques, o deixam parado mais que isso ("A v2 dos talentos nos chefões").

### Ave-trovão Gigante (Pico, Raio)

- **Quem é:** a tempestade em forma de ave, caçadora que nunca pousa. Bate primeiro e rápido, porque não aguenta apanhar.
- **O jeito:** glass cannon que voa: o golpe não alcança lá em cima, e os raios pedem o tanque.
- **As peças:** o raio (`raio`, dela, desde 10/12/2026); a arrancada (em todo contexto; na luta, só para chegar ao alvo, sem dano); frágil; Golpe; o momento Tempestade (sobe e sai de cena: ninguém
  a alcança e a garra não enche nela, desde 21/12/2026, `gone`; antes, o poder e o combo passavam; um raio por segundo
  atordoa, quem provoca puxa; a resposta é o tanque, que não depende de bater); na defesa, voa.

| Contexto | Como ela aparece | Tangível? |
|---|---|---|
| Defesa | voa, arranca | sim |
| Evento / covil | o raio em todos (o choque no frágil), a arrancada sem dano até o alvo e a Tempestade; o golpe faz 3,0 do arcano | sim |
| Reunião | o raio e a Tempestade; a fúria acelera o raio | sim (10/12/2026: antes, a arrancada fazia dela um Grifo mais lento) |
| Rainha | a forma do evento, e a cabeça nova presa no momento dele até a resposta (12/12/2026) | em parte |

- **A observar (21/12/2026): a Investida da v2 a atordoa.** O dono aceitou: com o tanque levando a Investida, ela fica 6,0 s parada por rodada de 100 s no evento (o teto e o retorno decrescente da arena), e o trio tira 1,024 vez o de sem ela; a arrancada e o raio esperam enquanto ela está parada. Vigiar se a Reunião e o covil, com mais tanques, o deixam parado mais que isso ("A v2 dos talentos nos chefões").

### Grifo da tempestade (Cidadela, Raio): feito em 11/12/2026, 8 de 8

- **Quem é:** o guardião das ruínas do céu, sempre em arrancada. Bate primeiro, bate rápido, é leve.
- **O jeito:** glass cannon de golpe: o vento desvia o poder, o golpe de perto passa.
- **As peças:** a arrancada mais vezes (`QUICK` 0,75, em todo contexto); frágil; Golpe; o momento Escudo de vento (um quinto
  do poder e do combo entra; a resposta é o golpe).

| Contexto | Como ele aparece | Tangível? |
|---|---|---|
| Defesa | voa, arranca mais vezes | sim |
| Evento / covil | tudo; o golpe faz 1,45 do arcano (o mais pró-golpe) | sim |
| Reunião | a arrancada mais vezes e o Escudo de vento (desde 09/12/2026); fúria de Golpe | sim: a fúria casa com ele |
| Rainha | a forma do evento, e a cabeça nova presa no momento dele até a resposta (12/12/2026) | em parte |

- **A observar (21/12/2026): a Investida da v2 o atordoa.** O dono aceitou: com o tanque levando a Investida, ele fica 6,9 s parado por rodada de 100 s no evento (o teto e o retorno decrescente da arena), e o trio tira 1,038 vez o de sem ela; a arrancada espera enquanto ele está parado. Vigiar se a Reunião e o covil, com mais tanques, o deixam parado mais que isso ("A v2 dos talentos nos chefões").

### Devorador do abismo (Abismo, Sombra): feito em 09/12/2026, 15 de 15

- **Quem é:** o pescador do fundo, de casca dura, que sobrou só boca e lanterna. Come quem vem atrás da luz.
- **O jeito:** o atacante frágil (o Golpe da Reunião, o glass cannon) que apaga a luz e morde o que protege: a mordida atravessa a
  casca, a fome corta a cura (a ideia do dono, que ninguém mais tem) e A fome come o poder e o combo.
- **As peças:** na luta solta, o golpe da lore é o escuro com a boca (`SKILLS["escuro"]`, `LORE_SKILL`). A cada 7 s (mais
  depressa na fúria), ele apaga tudo e some por 1,5 s: sai de cena (`SKILLS["escuro"]["gone"]`, desde 21/12/2026), e
  ninguém o acha, nem o poder; a garra de ninguém sobe nele, e quem o tinha de alvo bate em outro ou espera pronto (antes, só o
  poder e o combo o achavam). No escuro, a boca morde o que mais ameaça
  e arranca 40% da vida dele, sem guarda nem defesa, e deixa 14 s de fome, sem regeneração, roubo de vida nem cura do poder. O
  pedaço vira vida dele (`drain`, o roubo de vida: 0,7 s do dano que a sala tira dele por mordida inteira).
- **Ele segura derrubando e se fartando, não defendendo** (o dono, 09/12/2026: "a forma do Devorador segurar mais não é
  defendendo, é derrubando"; e "pode segurar aguentando um pouco na cura do roubo de vida [...] isso ajuda ele a ser um
  atacante único"). Derrubar é o jeito de todo atacante; se curar com o que arranca é só dele. Na terça refeita, a mordida
  alonga a noite em 6,8% (5,7 derrubando e 1,1 com o roubo de vida), e o escuro inteiro em 7,4%: o sumir quase não segura.
  Com o sumir de 3 s e a mordida de 30%, o sumir segurava tanto quanto a mordida.
- **A fome dura mais que o intervalo da mordida** (o dono: "se ele variar de alvo ou se o alvo dá um ataque sem corta cura, é
  capaz de encher a vida antes do próximo ataque"). 14 s, o dobro dos 7 s do escuro: quem foi mordido não enche a vida antes
  da próxima. Com 6 s, a fome segurava 55% da cura da sala; com 14 s, 69%.
  - Ele não come quem cai: isso é da Sombra, e as duas coisas juntas o deixavam imortal na Reunião.
  - É frágil (0 e 0) e tem o papel Golpe (caça quem mais ameaça, arranca).
  - O momento A fome vale em todo contexto, também na Reunião.
  - Na defesa do caminho, o escuro de antes: some, se cura e come quem cai.
- **O escuro fica** (o dono, 09/12/2026: "aquele poder era legal e bem único dele, não gosto da ideia de remover"). A boca entrou
  dentro dele, e não no lugar dele.

| Contexto | Como ele aparece | Tangível? |
|---|---|---|
| Defesa | grande, de casca, some, se cura | sim (o escuro é dele e da Sombra ali: ponto 13) |
| Evento / covil | o escuro, a boca com o roubo de vida, a fome, A fome: o golpe faz 3,4 vezes o arcano (o glass cannon); o dano 0,93 vez o de hoje | sim |
| Reunião | o mesmo do evento (o escuro, a boca, a fome, A fome); frágil | sim |
| Terça de verdade | derruba 116 bichinhos por hora (eram 9; a Gosmatriz, 30; o Mamute, 99); a mordida tira 7,4% da conta forte (era 0,00%); a fome segura 70% da cura da sala; a noite inteira refeita dura 174 rodadas, como no motor de antes (a de verdade, 176) | sim |
| Fúria | a boca derruba mais (+135 quedas por hora contra a Reunião) | sim |
| Rainha | a forma do evento, e a cabeça nova presa no momento dele até a resposta (12/12/2026) | em parte: falta a versão difícil |

**A terça de verdade, refeita no motor novo:**
- Com os três de pé, a sala tira 1,24 ponto de vida por rodada (antes, 1,28).
- Com o Mamute e o Devorador, 6,61 (antes, 8,80): o Devorador segura a sala, e essa parte da noite fica mais longa.
- Com o Mamute sozinho, 1,35 (antes, 1,24).

Com a vida dos irmãos da Reunião 14% menor (`HP_UNIT`: 13% aprovados pelo dono em 09/12/2026, e mais 2% pelo roubo de vida, como
manda a trava), a noite inteira dura o mesmo. A
tensão fica (a trava do dono).

**O caminho:**
- A mordida medida pela vida de quem pega tirava 2% da conta forte (a defesa dela segurava 90%): por isso a boca atravessa a
  casca.
- A boca sozinha, no lugar do escuro, deixava o evento 1,38 vez mais fácil. A mordida que o alimentava só quando sozinho foi
  recusada pelo dono (o mesmo jeito em todo contexto).
- O escuro com a mordida e mais a comida de quem cai o deixavam imortal na Reunião: a comida ficou só com a Sombra.

- **A observar (21/12/2026): a Investida da v2 o atordoa.** O dono aceitou: com o tanque levando a Investida, ele fica 6,9 s parado por rodada de 100 s no evento (o teto e o retorno decrescente da arena), e o trio tira 1,041 vez o de sem ela; o escuro e a mordida esperam enquanto ele está parado. Vigiar se a Reunião e o covil, com mais tanques, o deixam parado mais que isso ("A v2 dos talentos nos chefões").

### Sapo-rei (Pântano, Folha): feito em 08/12/2026, 8 de 8

- **Quem é:** o rei do brejo, pesado e preguiçoso; a língua e a lama alcançam por ele.
- **O jeito:** contra quem luta sem tanque, a favor do tanque, pela língua. Castiga com tempo (o engolido fica fora), não com
  dano (o Dragão castiga com dano).
- **As peças:** na luta solta, o golpe da lore é a língua (`SKILLS["lingua"]`, ligado por `LORE_SKILL`: a cada 12 s, engole
  por 8 s o que mais ameaça, de qualquer distância; quem provoca se oferece; quem está na boca fica fora do alcance de tudo);
  o momento dele é a própria língua (`LORE_MOMENT`, como a ninhada da Gosmatriz e o escuro da Sombra); a lama vai na onda de
  sempre do Curandeiro e segura os passos por 3 s (`BOSS_TUNE["saporei"]["mud"]`); o rei não sai do lugar (`stride` 0); o
  corpo do rei pesado (`DEFENSE`, 270 e 0,87: era 150 e 0,85), equilibrado; o papel Curandeiro. Na defesa do caminho, a lama
  de antes (`tinta`, cega quem está perto).

| Contexto | Como ele aparece | Tangível? |
|---|---|---|
| Defesa | cospe lama (cega, como a tinta do Kraken) | em parte: a defesa do caminho tem peças repartidas em vários chefões, ponto à parte |
| Evento / covil | a língua (que é o momento dele), a lama nos pés, parado: com o tanque, a língua tira 2% do trio; sem ele, o golpe sozinho perde 33%; a razão 0,88; o dano 1,09 vez o de hoje | sim |
| Reunião | a língua e a lama (antes, a tinta do Kraken): quem se oferece é o tanque (perde 30%; o golpe, 8%); o dano 0,89 vez o de hoje | sim |
| Fúria | engole mais: o tanque perde 46%; o dano 1,06 vez o de hoje | sim |
| Rainha | a forma do evento, e a cabeça nova presa no momento dele até a resposta (12/12/2026) | em parte: falta a versão difícil |

O que mudou para chegar lá, medido (8 sementes; com 16, o mesmo 8 de 8 e o dano do evento 1,11 vez o de hoje):

| | Antes | Depois |
|---|---|---|
| o golpe da lore | a lama (a tinta do Kraken: cega) | a língua (engole o que mais ameaça) |
| com o tanque, o que a língua tira do trio / o que o golpe sozinho perde | 24% / 21% (a lama pegava todos) | 2% / 33% |
| na Reunião, o que o tanque perde / o golpe | 10% / 14% | 30% / 8% |
| a razão golpe ÷ arcano, evento | 1,11 | 0,88 |
| o dano do trio, evento / Reunião / fúria (vezes o de hoje) | 1 / 1 / 1 | 1,09 / 0,89 / 1,06 |
| os alvos | 6 de 8 | 8 de 8 |
| os alvos dos outros onze | 75 de 96 | 75 de 96 (os mesmos números, alvo por alvo) |

O caminho, medido:

- **Só a língua no lugar da lama:** 7 de 8; o trio tirava 1,30 vez o de hoje (a lama cegando era um quarto da dureza dele).
- **A lama nos pés e o rei parado** quase não mudam a dureza; ficam pela lore ("cospe lama", "não sai do lugar") e pelo
  desenho. Quem devolve a dureza é o corpo (o "pesado" da lore).
- **Quem está na boca fica fora do alcance** (o `bichinho-arte` viu a onda e a lama pegando quem estava dentro). Com isso, o
  momento A língua passava a engolir o que mais bate enquanto o tanque já estava na boca (o trio perdia 12%); o momento dele
  virou a própria língua, a regra que a Gosmatriz e a Sombra já usam.
- **De boca cheia, sem cuspir nem esticar a língua** (testado e descartado): na fúria ele ficava 1,31 vez mais fácil, o
  contrário da fúria que potencializa o tipo.

- **A observar (21/12/2026): a Investida da v2 o atordoa.** O dono aceitou: com o tanque levando a Investida, ele fica 5,0 s parado por rodada de 100 s no evento (o teto e o retorno decrescente da arena), e o trio tira 0,974 vez o de sem ela; a língua espera enquanto ele está parado. Vigiar se a Reunião e o covil, com mais tanques, o deixam parado mais que isso ("A v2 dos talentos nos chefões").

### Ent Ancião (Bosque, Folha)

- **Quem é:** a árvore mais velha, que arrancou as raízes e saiu andando. Lenta, teimosa, quer a clareira de volta.
- **O jeito:** equilibrado que se refaz; só quem vence a Folha corta a raiz.
- **As peças:** as raízes (`raiz`: prende quem está perto); equilibrado; Curandeiro (casa com a lore: fecha as feridas); o
  momento Raiz funda (só quem vence a Folha passa; a resposta é o elemento); na defesa, fecha as feridas, menos queimando.

| Contexto | Como ele aparece | Tangível? |
|---|---|---|
| Defesa | se cura, menos queimando | sim |
| Evento / covil | tudo; golpe e arcano iguais (0,98) | sim |
| Reunião | as raízes e a cura; sem a Raiz funda | quase: a fúria de Curandeiro casa com ele |
| Rainha | a forma do evento, e a cabeça nova presa no momento dele até a resposta (12/12/2026) | em parte |

- **A observar (21/12/2026): a Investida da v2 o atordoa.** O dono aceitou: com o tanque levando a Investida, ele fica 5,0 s parado por rodada de 100 s no evento (o teto e o retorno decrescente da arena), e o trio tira 1,003 vez o de sem ela; a seiva e a cura esperam enquanto ele está parado. Vigiar se a Reunião e o covil, com mais tanques, o deixam parado mais que isso ("A v2 dos talentos nos chefões").

### Mamute de gelo (Geleira, Maré): feito em 11/12/2026, 11 de 11

- **Quem é:** o mamute que dormiu mil anos no gelo, pacato e enorme. Acordado, bufa e pisa.
- **O jeito:** tanque de casca que pede o elemento (a Nevasca poupa quem vence a Maré).
- **As peças:**
  - **as pontas de gelo** (`SKILLS["gelo"]`, `LORE_SKILL`, desde 11/12/2026; era o pisão do Golem): a cada 10 s, o da frente
    fica 2 s atordoado, e todos em volta (18) ficam com o pé no gelo, o golpe 1,3 vez mais devagar por 20 s (`frost`, à parte do
    enrosco da Nevasca). O Golem atordoa todos em volta; o Mamute tira o ritmo deles. Na defesa do caminho, segue o pisão;
  - tanque (400 / 0,85); Escudo; o momento Nevasca (o time bate num terço do ritmo, menos quem vence a Maré; a resposta é o
    elemento).
- **O que não deu certo:** as pontas em linha (só quem estava na fila do primeiro, a leitura mais fiel do "até o bichinho")
  deixavam a Reunião 13% e a fúria 23% mais fáceis: na sala cheia, a fila pega um ou dois. O gelo que cresce a cada ponta não
  mudou nada. E o gelo no enrosco da Nevasca esticava o 3× dela por 20 s (o evento 36% mais difícil): por isso o `frost` à parte.

| Contexto | Como ele aparece | Tangível? |
|---|---|---|
| Defesa | a casca 0,45, o pisão | sim |
| Evento / covil | tudo; golpe e arcano perto (0,97) | sim |
| Reunião | as pontas de gelo, a casca e a Nevasca; fúria de Escudo | sim |
| Rainha | a forma do evento, e a cabeça nova presa no momento dele até a resposta (12/12/2026) | em parte |

- **A observar (21/12/2026): a Investida da v2 o atordoa.** O dono aceitou: com o tanque levando a Investida, ele fica 5,7 s parado por rodada de 100 s no evento (o teto e o retorno decrescente da arena), e o trio tira 1,003 vez o de sem ela; o pisão e as pontas de gelo esperam enquanto ele está parado. Vigiar se a Reunião e o covil, com mais tanques, o deixam parado mais que isso ("A v2 dos talentos nos chefões").

### Escorpião-rei (Dunas, Brasa): feito em 09/12/2026, 9 de 9

- **Quem é:** o escorpião velho com a coroa do rei enterrado. Frio, orgulhoso, **não chega perto: o ferrão alcança de longe**.
- **O jeito:** o tanque de carapaça. Contra o golpe miúdo e quem cola, a favor do golpe forte (o crítico) e de quem bate de
  longe.
- **As peças:**
  - **a carapaça** (`DEFENSE` 1.400 e 0,72; era 400 e 0,85 até 09/12 e 1.200 e 0,75 até 15/12/2026): muita defesa e pouca
    guarda. A defesa segura o golpe pequeno e o grande racha (`petarena.through`); a guarda alta segurava os dois por igual e o
    deixava anti-golpe. Com o poder no lugar do golpe (o pacote 1 do motor único), o tanque bate menos golpes miúdos, e mais
    casca com menos guarda devolveu o jeito;
  - **o ferrão** (`SKILLS["ferrao"]`, `LORE_SKILL`; era o `sopro` do Dragão): a cada 8 s, alcança de qualquer distância o
    bichinho mais colado nele. A picada deixa 1 s dormente (a âncora da lore, "deixa o bichinho parado") e uma dose de
    veneno, 20% da vida do meio, que pinga por 16 s (duas picadas: quem segue colado soma as doses). A dose é inteira até 8
    de distância e cai até 10% dela a 14 (quem fica na ponta do alcance leva a picada rasa). A defesa e a guarda de quem é
    picado contam na picada;
  - o Escudo; o momento Enterrado (sai de cena, `gone`, desde 21/12/2026: só quem vence a Brasa o acha, bate e enche a
    garra; os outros nem batem, e a garra deles não sobe nele; a resposta é o elemento); na defesa do lugar, o ferrão de
    antes (2 s sem bater) e não queima.
- **Ele e o Dragão** (o par do sopro, separado em 09/12/2026): o Dragão cospe fogo triplo em quem não provoca (pede o
  tanque); o Escorpião crava em quem cola e envenena (castiga quem fica perto, não pede o tanque). Não dê ao Dragão o veneno
  nem ao Escorpião o fogo.

| Contexto | Como ele aparece | Tangível? |
|---|---|---|
| Defesa | a casca 0,4, o ferrão de 2 s, não queima | sim |
| Evento / covil | a carapaça, o ferrão com veneno, o Enterrado; o golpe faz 1,34 do arcano | sim |
| Reunião | o mesmo, com a fúria; o Escudo anda para a frente com alcance 10 | sim no ferrão e na carapaça; o andar segue contra a lore (ponto de melhoria 7) |
| Rainha | a forma do evento, e a cabeça nova presa no momento dele até a resposta (12/12/2026) | em parte: falta a versão difícil |

- **A observar (21/12/2026): a Investida da v2 o atordoa.** O dono aceitou: com o tanque levando a Investida, ele fica 4,9 s parado por rodada de 100 s no evento (o teto e o retorno decrescente da arena), e o trio tira 1,009 vez o de sem ela; o ferrão espera enquanto ele está parado. Vigiar se a Reunião e o covil, com mais tanques, o deixam parado mais que isso ("A v2 dos talentos nos chefões").

### Golem Colossal (Pedreira, Rocha): feito em 10/12/2026, 9 de 9

- **Quem é:** o colosso de blocos que guarda a Pedreira. Paciente, devagar, impossível de empurrar.
- **O jeito:** o tanque maior. Contra quem bate sozinho, a favor do grupo: **só a rachadura entra** (a lore), e o combo a abre.
- **As peças:**
  - **a casca** (`DEFENSE` 1.300 e 0,89, era 600 e 0,90): segura o golpe e o poder de quem bate sozinho;
  - **a rachadura** (`BOSS_TUNE["golem"]["seam"]`): o combo racha a casca e passa inteiro (a guarda não o segura). Na
    reprise, `replay.cracks`;
  - o pisão (só dele na luta solta desde 11/12/2026, quando o Mamute ganhou as pontas de gelo); o Escudo; o momento Casca de pedra (o golpe e o poder não entram; o combo atravessa;
    dois combos a quebram; a resposta é o grupo).
- **O que não deu certo:** a rachadura aberta por segundos (o golpe e o poder do grupo entrando por ela depois do combo) é a
  leitura mais fiel da lore, mas deixou a Reunião 50% mais fácil (8.250 → 12.654) em todo ajuste que passava nos alvos. E a
  guarda 0,93 com 700 de defesa deixava o golpe a 0,39 do arcano na Reunião (0,23 na fúria): um anti-golpe. A defesa alta
  com a guarda de antes segura quem bate sozinho sem castigar só o golpe.

| Contexto | Como ele aparece | Tangível? |
|---|---|---|
| Defesa | a casca 0,6, o pisão | sim |
| Evento / covil | a casca, a rachadura do combo, a Casca de pedra; o combo faz 16% do dano do trio (era 9%) | sim |
| Reunião | o mesmo, com a fúria de Escudo; o combo faz 29% do dano da sala (era 22%), 44% na fúria | sim |
| Rainha | a forma do evento, e a cabeça nova presa no momento dele até a resposta (12/12/2026) | em parte: falta a versão difícil |

- **A observar (21/12/2026): a Investida da v2 o atordoa.** O dono aceitou: com o tanque levando a Investida, ele fica 4,6 s parado por rodada de 100 s no evento (o teto e o retorno decrescente da arena), e o trio tira 0,971 vez o de sem ela; o pisão espera enquanto ele está parado. Vigiar se a Reunião e o covil, com mais tanques, o deixam parado mais que isso ("A v2 dos talentos nos chefões").

### A Rainha das Doze

Ela não tem identidade de luta própria: luta como a cabeça da frente (a lore: "a cabeça da frente luta como o filho dela
lutaria"). Por isso a ficha dela é a dos filhos, na versão difícil. O que é dela: o golpe do tamanho dela (`QUEEN_MID`), as
três fases em três cabeças (`queen_form`: sorteadas na chamada avulsa, os filhos da noite na Reunião) e **a cabeça nova**
(12/12/2026, aprovada pelo dono em 11/12).

**A cabeça nova.** Cada cabeça entra presa no momento do filho dela: um momento atrás do outro, sem a janela de descanso, e
imune ao elemento dela (o combo com ele, e o golpe e o poder de quem é dele). Ela só cansa quando o time dá a resposta daquele
momento (o fim pela resposta, `MOMENTS[...]["end"]`, o mesmo de todo contexto); aí fica exposta, sem a imunidade e com o
momento no ritmo de sempre, até perder o terço dela, e a próxima entra presa. Os 20 minutos de antes viraram o teto
(`QUEEN_IMMUNE`): sem a resposta, ela se solta sozinha. Bater muito não a abre. A decisão do jogador é trazer e manter na sala a
resposta de cada cabeça (na Reunião, a ordem se sabe desde a fase 1). Na Gosmatriz, na Sombra e no Sapo-rei, que na luta solta
usam o golpe da lore no lugar do momento (`LORE_MOMENT`), a cabeça presa faz o momento deles (a ninhada, o apagão, a língua)
por cima do golpe da lore; aberta, volta o golpe da lore só. Onde mora: `fight` (`event["fresh"]`, o teto em segundos da
rodada; `opened`, o segundo da resposta), `pet_bosses.open_at` (a hora em que cansou, esquema 92), `petlive._room` e
`_close_free`, e `queen_spec` (`presa`, `opened_at`). A chamada avulsa usa a mesma luta, e as cabeças vêm de `heads` (a etapa 3,
a escolha de quem chama, só grava a lista; `reunion` sai do `slot`, não de haver cabeças).

| A cabeça (o filho) | A resposta | O que a abre (`end`) |
|---|---|---|
| Ave-trovão Gigante | o tanque | oito raios em quem provoca (12/12/2026) |
| Dragão de Brasa | o tanque | três sopros em quem provoca (12/12/2026) |
| Sapo-rei | o tanque | a língua engole quem provoca (12/12/2026) |
| Grifo da tempestade | o golpe | três golpes firmes de perto: a chance do Golpe firme de cada golpe, somada (12/12/2026) |
| Devorador do abismo | o golpe | três golpes firmes de perto (12/12/2026) |
| Mamute de gelo | o elemento | três acertos de quem vence a Maré (12/12/2026) |
| Escorpião-rei | o elemento | três acertos de quem vence a Brasa |
| Ent Ancião | o elemento | três acertos de quem vence a Folha |
| Kraken | o grupo | dois combos |
| Golem Colossal | o grupo | dois combos |
| Sombra Faminta | o arcano | quatro poderes do mesmo bichinho (12/12/2026) |
| Gosmatriz | o arcano | quatro poderes do mesmo bichinho, nela ou na ninhada dela (12/12/2026; no cerco, a ninhada que cai) |

O arcano conta os poderes de um bichinho só: somados, qualquer sala grande abria a cabeça (na sala de 08/12, o #105, de golpe a
cada 6 com a garra, solta 0,74 poder por segundo). O golpe conta a chance do Golpe firme (só a build de golpe a tem), sem
sorteio novo.

## A unicidade: os tipos e as repetições (08/12/2026, a proposta)

O pedido do dono: "não deveria ter dois tank anti golpe, o outro tank deveria ser ou anti outra coisa ou pro outra coisa
(exemplo um tank que apanha mais de x)". O levantamento das repetições de hoje e a assinatura que deixa cada um único.

### As repetições de hoje

| O que | Repetido |
|---|---|
| A defesa (`DEFENSE`) | os quatro frágeis são idênticos (0 / 0: Dragão, Ave, Grifo, Devorador); o Sapo-rei e o Ent são idênticos (150 / 0,85); o Mamute e o Escorpião são idênticos (400 / 0,85); o Golem é o mesmo tanque, maior; o Kraken, a Gosmatriz e a Sombra são o mesmo anti-golpe (0,95 / 0,90 / 0,90) |
| O que ele sente mais | nenhum chefão sente mais de um jeito que de outro, fora a roda dos elementos, que é igual para todos |
| Tudo é contra o golpe | os 8 que seguram alguma coisa seguram o golpe; ninguém segura o poder nem o combo fora do momento |
| Os golpes da lore | cinco pares com os mesmos números: a tinta (Kraken, Sapo-rei), o sopro (Dragão, Escorpião), a arrancada (Ave, Grifo), o escuro (Sombra, Devorador), o pisão (Mamute, Golem) |
| O papel no mesmo tipo | três Escudos anti-golpe; os cinco Golpes, quatro deles idênticos |
| A resposta do momento no mesmo papel | o Mamute e o Escorpião (o elemento); o Dragão e a Ave (o tanque); o Grifo e o Devorador (o golpe) |
| Os papéis | 3 Escudos, 4 Curandeiros, 5 Golpes |

### A assinatura pelos números (a primeira proposta, recusada)

A primeira proposta (o commit d4a08a0) dava a cada chefão um canal que ele segura e um que ele sente, em números. O dono
recusou (08/12/2026): "precisa ser algo alinhado às suas habilidades. O Kraken é anti-golpe devido ao poder: quando solta, fica
o tempo recebendo quase nada de dano de golpe. [...] O poder que dá raio em todos e derruba os fracos é anti quem não é tank.
Precisamos de algo mais refinado que apenas um número que aperta e solta pra calibrar; o número é válido e deve existir, mas
precisa ser alinhado com o poder de cada um."

A regra que fica: **o "contra quem" de um chefão sai do que os poderes dele fazem; o número acompanha o poder** (é o corpo
dele, quando a lore diz que é, como a casca do Golem, ou vale na janela do poder, como a guarda do Kraken dentro da tinta).

### A régua: quem cada poder prejudica

`scripts/bichinho_chefoes_habilidades.py` (08/12/2026): cada chefão de evento na luta solta, as três builds do
`arena_balance` (nível 60, itens épicos, elemento neutro), com tudo ligado e com uma peça desligada por vez (o golpe da lore,
o momento, o ajuste próprio, a defesa, o golpe de sempre do papel e o que o papel faz além de bater). O que a build perde com
a peça ligada diz contra quem ela é; as quedas no trio, e no par sem o tanque, dizem se ela pede o tanque. Leva 17 s.

A diferença **golpe − arcano** no dano perdido, em pontos: positivo é contra o golpe, negativo é contra o arcano, perto de
zero é contra todos igual.

| Chefão | O golpe da lore | O momento | O ajuste | O número (a defesa) | O que o faz ser o que é, hoje |
|---|---|---|---|---|---|
| Kraken | a tinta, −3 | Nuvem de tinta, +13 | tinta grossa, empurrão e enrosco, −3 (o empurrão e o enrosco saíram em 08/12/2026: no lugar, os braços prendem quem a tinta pegou) | +37 | **o número**: a tinta prejudica todos igual |
| Gosmatriz | a ninhada, +13 (o tanque perde 56%) | (é a ninhada) | — | +34 | o poder e o número, os dois |
| Sombra Faminta | o escuro, +25 | (é o escuro) | — | +35 | o poder, e o número em dobro |
| Devorador | o escuro, +27 | A fome, −18 | — | — | **o poder briga com o momento**: o escuro é contra o golpe, a fome contra o arcano |
| Grifo | a arrancada, −16 | Escudo de vento, −10 | mais arrancadas, −4 | — | o poder: contra o arcano, coerente |
| Ave-trovão | a arrancada, −14 | Tempestade, 0 | — | — | **igual ao Grifo**; a Tempestade, que devia ser contra o golpe, atordoa todos e fica neutra |
| Dragão | o sopro, +7 | Fôlego de fogo, +7 | fogo triplo sem tanque, +6 | — | o poder, pelas quedas: sem o tanque, o arcano cai 180 vezes por hora, com ele, 108 |
| Sapo-rei | a lama (a tinta), −8 | A língua, 0 | — | +29 | **o número**; fora dele, um Kraken fraco |
| Ent Ancião | as raízes, −4 | Raiz funda, −3 | — | +29 | **o número** (o elemento não entra na régua) |
| Mamute | o pisão, +3 | Nevasca, +2 | — | +25 | **o número** (o elemento não entra na régua) |
| Escorpião | o ferrão (o sopro), +6 | Enterrado, +3 | — | +25 | **o número**; o ferrão derruba quem cola (+36 quedas por hora do golpe sem o tanque) |
| Golem | o pisão, +2 | Casca de pedra, +1 | — | +24 | **o número** (o combo da casca não entra na régua) |

O tanque não caiu nenhuma vez, contra nenhum chefão: todo dano de chefão já é contra quem não é tanque, e isso é comum aos
doze. O exemplo do dono (o raio em todos derruba os fracos) é a regra geral, não a marca de um só.

**O que a régua mostra:** em 8 dos 12, quem diz contra quem ele é **é o número**, não o poder. Os poderes que discriminam hoje
são poucos: o escuro (contra o golpe), a ninhada (contra o alvo único), o vento e a fome (contra o arcano), a arrancada
(contra quem mais ameaça, que é o arcano) e o fogo sem tanque (pede o tanque, nas quedas).

### Por que os poderes não discriminam: três regras da luta

1. **O golpe que erra não carrega o poder.** Na luta solta, o poder sai a cada tantos acertos; o golpe que erra não conta.
   Na arena e no cerco, conta (o golpe dado, não o acerto: `INK_GARRA`, e o texto do jogo diz "o poder e o combo não
   erram"). Por isso cegar (a tinta, a lama, o apagão) tira o golpe e o poder juntos: é contra todos.
2. **O golpe lento atrasa o poder junto.** O enrosco do Kraken e a Nevasca deixam o golpe mais devagar, e o poder, que sai
   pelos acertos, atrasa igual. O texto do jogo diz "o poder não atrasa".
3. **Empurrar tira o time da tinta.** O empurrão do Kraken joga todos para fora enquanto a tinta dura: quando eles voltam, a
   tinta já passou. O empurrão e a lentidão prejudicam todos igual (os três têm alcance parecido, 17 a 19), e ainda apagam o
   que a tinta faria. (O empurrão saiu do Kraken em 08/12/2026: no lugar dele, os braços prendem quem a tinta pegou, dentro
   dela, `BOSS_TUNE["kraken"]["grab"]`. Ninguém empurra mais na luta solta.)

A pergunta do dono, "o Mamute empurra todos e deixa lento, isso prejudica mais quem?": naquele dia, quem empurrava e deixava lento
era o Kraken (a onda da tinta, até 08/12/2026); o Mamute atordoa em volta (o pisão) e a Nevasca deixa o time lento. Medido, os dois prejudicam **todos
igual** (o golpe e o arcano perdem a mesma coisa, ±3 pontos). Empurrar e deixar lento só é contra alguém quando vem ligado a
uma das outras regras: a lentidão que pega só o golpe é contra o golpe; a que poupa quem vence o elemento (a Nevasca) é a favor
do elemento.

**A prova no Kraken** (a régua num worktree de experimento, com a regra 1 da arena; a tinta ligada contra desligada):

| A luta | A tinta tira (tanque / golpe / arcano) | Golpe − arcano | O dano sozinho (em vezes a média) |
|---|---|---|---|
| hoje | 37% / 46% / 49% | −3 | 0,21 / 0,75 / 2,04 (o número: guarda 0,95) |
| hoje, só a tinta grossa, guarda 0,5 | 28% / 35% / 38% | −3 | 0,17 / 1,88 / 0,95 (sem o número, ele vira frágil) |
| o erro carrega o poder, com o empurrão | 28% / 41% / 40% | +1 | 0,21 / 0,57 / 2,22 |
| o erro carrega o poder, só a tinta grossa | 5% / 34% / 17% | +17 | 0,20 / 0,48 / 2,33 |
| o erro carrega o poder, só a tinta grossa, guarda 0,5 | 19% / 37% / 18% | +18 | 0,17 / 1,48 / 1,35 |
| o erro carrega o poder, tinta de 90% por 6 s, guarda 0,5 | 32% / 55% / 20% | +35 | 0,17 / 1,22 / 1,60 |

Na luta de hoje, nenhuma tinta o faz anti-golpe. Com a regra da arena e sem o empurrão, a tinta sozinha faz, e a guarda
fixa cai de 0,95 para 0,5 com o arcano ainda na frente: é o "quando solta, fica o tempo recebendo quase nada de golpe" do dono.

### O jeito de cada um: o poder decide contra quem

A leitura de cada poder (o que o efeito faz, contra quem ele é, e o que falta para ser assim na luta de hoje):

| O poder | Contra quem | A favor de quem | Hoje |
|---|---|---|---|
| cegar (a tinta) | o golpe | o poder | falta a regra 1 |
| sumir (o escuro) | o golpe | o poder e o combo | funciona na Sombra; o Devorador sai de cena no escuro (21/12/2026): ninguém o acha |
| segurar o golpe pequeno, o grande racha (a carapaça: defesa sem guarda) | o golpe miúdo | o golpe forte (o crítico) | a peça existe (`petarena.through`) |
| a casca: o golpe e o poder não entram, o combo atravessa | quem bate sozinho | o grupo | a régua não mede o combo ainda |
| bloquear o poder (o vento) | o arcano | o golpe | funciona |
| comer o combo e o poder (a boca) | o grupo e o arcano | o golpe de perto | funciona no momento |
| a ninhada | o alvo único | a área | funciona |
| só a fraqueza passa (enterrado, raiz funda, a nevasca poupa) | quem não tem o elemento | o elemento certo | a régua não mede o elemento ainda |
| engolir ou queimar o que mais bate, quem provoca toma no lugar | quem luta sem tanque | o tanque | funciona nas quedas |
| dano em área em todos (o raio, a onda, o pisão) | quem não é tanque (o frágil) | a vida | funciona (e é de todos) |
| arrancar no que mais ameaça | quem mais bate | quem bate menos e aguenta | funciona |
| comer quem cai | o frágil | quem não cai | funciona |
| curar as feridas | o dano lento | a explosão (o combo, o crítico) e o fogo | pouco (12% de todos) |
| deixar o golpe lento (o enrosco) | o golpe | o poder | falta a regra 2 |
| empurrar | todos (o ritmo) | ninguém | apagava a tinta (regra 3); saiu do Kraken em 08/12/2026 (os braços no lugar) |

E cada chefão com o jeito que a lore e os poderes dele pedem. Ninguém repete o par "contra quem / a favor de quem" com outro do
mesmo papel, e nenhum tanque é anti-golpe pelo mesmo poder:

| Papel | Chefão | Contra quem | A favor de quem | Os poderes que fazem isso | O número fica |
|---|---|---|---|---|---|
| Escudo | Golem | quem bate sozinho | o grupo (o combo) | a casca (dois combos a quebram); o pisão em volta | no corpo: a casca é o poder dele (defesa alta) |
| Escudo | Mamute | o ritmo de todos | o elemento que vence a Maré (o Raio, a Rocha) | a Nevasca (lento em todos, menos quem vence); o pisão | no corpo, menor (a casca de gelo) |
| Escudo | Escorpião | o golpe miúdo e quem cola | o golpe forte (o crítico) | a carapaça (segura o golpe pequeno, o grande racha); o ferrão no que cola | no corpo: defesa sem guarda (a peça da arena) |
| Golpe (o dono, 09/12/2026: continua o atacante) | Devorador | quem se segura (a cura e a casca), o grupo e o arcano | o golpe | a boca: morde quem mais ameaça, arranca um pedaço da vida atravessando a casca e deixa a fome (não se cura: a ideia do dono); A fome come o combo e o poder | nenhum (frágil) |
| Curandeiro | Kraken | o golpe | o poder | a tinta (o golpe erra, o poder não); **os braços que prendem dentro da tinta** no lugar do empurrão | na janela: a guarda sobe na tinta, a base cai |
| Curandeiro | Gosmatriz | o alvo único | a área | a ninhada (a mãe sente a metade enquanto há cria; o poder em área limpa) | na janela: só com a ninhada (sem a guarda fixa) |
| Curandeiro | Sapo-rei | quem luta sem tanque | o tanque | **a língua como golpe da lore** (engole o que mais bate; quem provoca se oferece), no lugar da tinta do Kraken | no corpo, pequeno |
| Curandeiro | Ent | o dano lento | a Brasa (queimando não se cura) e a explosão | a cura, as raízes, a Raiz funda | no corpo, pequeno (a casca da árvore) |
| Golpe | Dragão | quem luta sem tanque, com dano | o tanque | o fogo no que mais bate, triplo sem provocar; o Fôlego | nenhum (frágil) |
| Golpe | Ave-trovão | quem não é tanque (o frágil) | a vida | **o raio em todos como golpe da lore** (no lugar da arrancada do Grifo); a Tempestade (no alto: sai de cena, ninguém a alcança) | nenhum (frágil) |
| Golpe | Grifo | o arcano | o golpe | o vento (Escudo de vento); a arrancada, mais vezes | na janela: o vento |
| Golpe | Sombra | o golpe | o poder e o combo | o escuro (some: o golpe não acha); come quem cai | na janela: só quando some (sem a guarda fixa, que hoje conta em dobro) |

O Sapo-rei e o Dragão pedem os dois o tanque, de jeitos diferentes: o Dragão castiga com dano (as quedas), o Sapo-rei com tempo
(oito segundos engolido). O Kraken e a Sombra são os dois contra o golpe, em papéis diferentes e por poderes diferentes: a tinta
pega todos de perto, o escuro é uma janela dela. O Devorador ia passar a Escudo (a lore dele é de casca dura); depois da Reunião
de 08/12, o dono decidiu que ele continua o atacante e que o glass cannon precisa ser relevante (os papéis ficam 3, 4 e 5).

### Como fica no código (a escada)

- **Ligar a regra da arena** (as regras 1 e 2): na luta solta, o golpe dado carrega o poder, mesmo errando, e o enrosco deixa o
  golpe mais fraco no ritmo de sempre, sem atrasar o poder. É o que o texto do jogo já promete. Vale para todos os chefões: a
  tinta, a lama e o apagão passam a ser contra o golpe, como dizem.
- **Recontextualizar os golpes repetidos:** o Sapo-rei ganha a língua (o momento dele, já existe) como golpe da lore; a Ave, o
  raio da Tempestade; o Devorador, a boca da Fome. Os efeitos já existem (atordoar, cegar, prender, desarmar).
- **O número acompanha o poder:** a defesa de cada um (`DEFENSE`) fica no corpo de quem a lore diz que é casca (o Golem, o
  Mamute, o Escorpião), e vira janela de quem é anti-alguma-coisa pelo poder (a guarda do Kraken na tinta, a da Gosmatriz com a
  ninhada, a da Sombra no escuro). A régua mede cada passo: o "contra quem" de cada chefão tem de aparecer nos poderes, e não só
  no número.
- **A régua cresce antes:** o elemento (um bichinho com o elemento que vence o chefão) e o combo (o trio com dois poderes no
  mesmo alvo), para medir o Mamute, o Ent, o Escorpião e o Golem.

## O alvo de cada um (08/12/2026)

O pedido do dono, ao aprovar o jeito de cada um: "o mais importante é guardar as características pro agente saber como
balancear esses chefões e considerar cada um deles". O alvo é o jeito da tabela acima em números da régua: de 6 a 9 alvos por
chefão, em `scripts/bichinho_chefoes_alvos.py`. Cada um cobre:

- **o contra quem pelo poder:** a peça do poder (o golpe da lore, o momento, o ajuste) discrimina. `ga:<peça>` positivo é
  contra o golpe, negativo é contra o arcano; `perde:<peça>:<build>`, `quedas:<peça>` e `sem_tanque:<peça>` dizem contra
  quem mais;
- **o a favor de quem:** a razão golpe ÷ arcano, o elemento, o combo, as quedas com e sem o tanque;
- **o número alinhado:** nos anti-alguma-coisa, o poder discrimina pelo menos tanto quanto a guarda (`ga:lore` maior ou igual a
  `ga:defesa`); nos de casca, a defesa é o jeito (a carapaça do Escorpião segura o golpe miúdo, a casca do Golem deixa o combo
  passar);
- **os contextos:** o jeito vale na Reunião (com o golpe da lore, o ajuste, a defesa e o papel; o momento ainda não vai para lá,
  é decisão aberta) e fica mais forte na fúria (o limite é a medida da Reunião mais alguma coisa);
- **a dificuldade:** o dano do trio no evento entre 0,85 e 1,15 vez o de hoje (`DANO_HOJE`). Desde a garra no ritmo do centro
  (11/12/2026), o de hoje é o de 08/12 vezes o que a garra muda em cada chefão (`GARRA_K`, de 1,023 a 1,107): a faixa pega a
  mudança no chefão, e não a regra dos bichinhos ("A garra no ritmo do centro nos chefões");
- **o "como tava" da vida** (11/12/2026, um em cada chefão): a vida do chefão de evento (`petdefense.EVENT_HP_K`) devolve o tempo
  de queda das salas de verdade de 07 a 11/12 de antes da garra, com 5% de folga (`semana`, `desvio` até 5). A medida de cada um
  está em "A vida compensa a garra em todo lugar" (de 0,0 a 0,7 ponto).

**Como se usa:** `uv run python scripts/bichinho_chefoes_habilidades.py --conferir` (os doze nos níveis 60, 120 e 400 da árvore
de verdade, desde 21/12/2026, um processo por chefão e nível: uns 90 s com 16 núcleos) ou `--conferir --so praia` (um só);
`--niveis antes` é a régua de antes da v2 (o kit de seis talentos do nível 60). O agente `bichinho-chefoes` confere **antes e depois de toda mudança em chefão**, e nenhuma
mudança num chefão derruba o alvo de outro. O ruído com 8 sementes é de uns ±5 pontos no `ga`, ±5% no dano e ±0,05 na razão
(na fúria, mais): um alvo na beira se confere com `--sementes 16`. Mudar um alvo é mudar o jeito, e isso é do dono.

**A sala de seis tem o dobro do ruído** (10/12/2026). Na Reunião e na fúria, as quedas mandam no dano de cada build: com 8
sementes, a diferença fúria − Reunião do `ga` variava ±10 pontos (o desvio de oito amostras de 8), e 0,5% a mais na vida de um
bichinho só mexia 8 pontos nela. Os alvos de fúria, que comparam as duas, passavam ou não pela sorte da amostra. Desde então a
conferência mede a sala com 16 vezes as sementes (`ROOM_SEEDS`; com `--sementes 8`, 128 na Reunião e na fúria), e só as lutas e
as peças que os alvos pedem: a diferença fica em ±3, e o teste custa quase o mesmo (uns 50 s pelos cinco chefões feitos, eram
44). O relatório sem `--conferir` segue medindo tudo com `--sementes`. Um alvo de fúria novo se escreve contra a medida da sala
com essas sementes, nunca contra a de 8.

**Hoje** (o commit bc2a584, 8 sementes): **76 de 104**. Depois do Kraken: **81 de 104**; depois do Sapo-rei, **83**; depois da Gosmatriz, **86**; com o Devorador proposto, **91 de 105** (ele ganhou um alvo). Em 10/12/2026 (a defesa fora da vida, no branch `motor-unico`, e a sala com 16 vezes as sementes): **107 de 117**, antes e depois da mudança, alvo por alvo. Na `main` de 10/12 (129642a, com o Escorpião), **111 de 117**; com o ritmo dos golpes na Reunião e os dois alvos de fúria pelo mecanismo, **111 de 117**, os mesmos alvo por alvo. Em 11/12/2026 (a garra no ritmo do centro, no branch `motor-unico`, e a terça e a manhã refeitas com o
`gain` de cada bichinho): **117 de 117** sem a garra; com ela e a base de 08/12, **116 de 117** (o Sapo-rei sai da dificuldade);
com a base com a garra (`GARRA_K`), a conta côncava da Reunião vendo a garra e a vida 7.400.000, **117 de 117**. Com a vida que compensa a garra em todo lugar e o alvo do "como tava" em cada chefão (`semana`), **129 de 129**. Em 12/12/2026, com os doze momentos acabando pela resposta, **129 de 129**; com os dois alvos da cabeça nova em cada um (`rainha`), **153 de 153**. Em 15/12/2026 (o pacote 1 do motor único, o banco e o relógio parados), **149 de 153**, os mesmos 149 da `main` de antes dele, alvo por alvo: as quatro falhas já estavam lá (a terça refeita abaixo de 94 nos três irmãos de 08/12, de 91,5 para 90,9, e o roubo de vida do Devorador, 0,57). Em 21/12/2026 (a v2 dos talentos ligada, o branch `v2-chefoes`): sem a v2, **149 de 153**, os mesmos; com ela, **128 de 153**, e com o fator da v2 na faixa (`V2_K`), **137 de 153** ("A v2 dos talentos nos chefões"). Com a régua da árvore v2 nos níveis 60,
120 e 400 (21/12/2026), **371 de 374** com as exceções de cada nível (329 passam, 16 pela Fúria, 26 abertos; com o ganho por fase da main, **370 de 374**, 28 abertos; "A régua dos alvos
com a árvore v2"). Em cada alvo, a medida de hoje e o limite. "No protótipo" é uma
cópia de experimento (fora do repositório) com a regra da tinta da arena e as alavancas que a tabela aprovou, para mostrar
que o alvo inteiro é alcançável; os números de lá são um ponto de partida, não a decisão.

### Kraken (Curandeiro): 4 de 9 → 9 de 9 (feito em 08/12/2026)

Contra o golpe, a favor do poder, pela tinta (o golpe erra, o poder não) e pelos braços que prendem dentro dela.

- ✓ o arcano vale mais que o golpe: `razao` 0,42 (até 0,80)
- ✗ a tinta tira do golpe 20 pontos a mais que do arcano: `ga:lore` −9 (20 ou mais)
- ✗ a tinta, e não a guarda fixa, faz dele anti-golpe: `ga:lore` −9 contra `ga:defesa` +36
- ✗ a tinta grossa e os braços também pegam o golpe: `ga:ajuste` −3 (10 ou mais; o empurrão pegava todos)
- ✗ na Reunião, a tinta é contra o golpe: `ga:lore` −7 (10 ou mais)
- ✓ na Reunião, o arcano segue à frente: `razao` 0,38 (até 0,90)
- ✗ furioso, a tinta pega o golpe ainda mais: `ga:lore` −4 na fúria (a da Reunião mais 10)
- ✓ ✓ a dificuldade: `dano` 4.708 (de 4.002 a 5.414)

No protótipo, 9 de 9: a tinta de 90% por 6 s a cada 7 s, os braços enquanto ela dura, a guarda 0,7 fora da tinta e 0,95 em
quem está nela, a tinta mais vezes na fúria e a cura própria 4,6 a 5 vezes a de hoje (o polvo se refaz). Fica com a razão
0,48, a tinta +46 contra a guarda +23, o ajuste +44, a Reunião +22 (razão 0,79), a fúria +38 e o dano 1,00 vez o de hoje.

Feito: a tinta de 90% por 7 s (a cada 9 s), os braços enquanto ela dura, a guarda 0,95 na tinta e 0,75 fora, a tinta 0,8 vez o
tempo por nível de fúria e a cura própria 4,8 vezes (3,5 na Reunião). Com 16 sementes: a razão 0,51, a tinta +38 contra a
guarda +27, o ajuste +20, a Reunião +27 (razão 0,66), a fúria +43 e o dano 1,01 vez o de hoje. O detalhe está na ficha dele.

A defesa fora da vida (10/12/2026, o branch `motor-unico`; o dono: "a defesa dava vida também? é bug"): com 8 sementes, o alvo
da fúria caiu (41,0 contra 32,8 + 10), mas era a amostra. Com 256 sementes, a fúria − Reunião foi de +17,2 para +20,1; na
conferência (a sala com 16 vezes as sementes), a Reunião 26,1 → 25,6 e a fúria 44,3 → 46,7 (o limite, +10). O jeito não mudou,
e a fúria dele já está no máximo: com dois irmãos caídos, a tinta volta a cada 3,7 s e dura 7 s, cobre a luta inteira (o `fury`
mais forte não mudaria nada). O dano do trio no evento subiu uns 5% (4.687 → 4.908 com 32 sementes; 5.198 com 8, 1,10 vez o de
hoje), dentro da faixa.

O ritmo dos golpes na Reunião (10/12/2026, o branch `reuniao-ritmo`): passa nos 9, mas a tinta fica menos anti-golpe na sala.
Com 256 sementes, a Reunião vai de +26,7 para +21,3 e a fúria de +46,8 para +38,8 (a fúria − Reunião, +20,1 → +17,5; o limite,
+10): o golpe perde um pouco mais para a tinta (46% → 49% na Reunião), e o arcano bem mais (19% → 28% na Reunião, 22% → 36% na
fúria).

### Gosmatriz (Curandeiro): 5 de 8 → 8 de 8 (feito em 09/12/2026)

Contra o alvo único, a favor da área, pela ninhada (o golpe num só fica nas crias, o poder em área as limpa).

- ✓ o poder em área vale mais que o golpe num só: `razao` 0,62 (até 0,80)
- ✗ a ninhada tira do golpe 15 pontos a mais que do arcano: `ga:lore` +11 (15 ou mais)
- ✗ a ninhada, e não a guarda fixa, a protege: `ga:lore` +11 contra `ga:defesa` +34
- ✓ o tanque, que bate num só, perde mais para a ninhada que a área: `perde:lore:tanque` 57 contra 38 do arcano (10 a mais)
- ✓ na Reunião, a área segue à frente: `razao` 0,71 (até 0,95)
- ✗ furiosa, as crias pesam mais no golpe: `razao` 0,64 na fúria (a da Reunião menos 0,08: 0,63). Na beira: com 16
  sementes, passa
- ✓ ✓ a dificuldade: `dano` 6.426 (de 5.462 a 7.390)

No protótipo, 8 de 8: a guarda fixa de hoje, a cria que sente metade do golpe ("o golpe afunda na gosma"), a ninhada a cada
16 s e as crias mais vezes na fúria. Com a guarda só enquanto há cria (a janela da tabela), o evento passa, mas na Reunião o
golpe vai à frente (razão de 0,97 a 1,94 em oito variantes): na sala grande todos batem nas crias, e a ninhada fica contra
todos.

Feito: a cria sente metade do golpe, a guarda 0,90 com cria e 0,85 sem, a ninhada de 16 em 16 s e mais vezes na fúria. Com
8 sementes: a razão 0,47, a ninhada +38 contra a guarda +32, o tanque perde 70% contra 29% da área, a Reunião 0,92, a fúria
0,63 (a da Reunião menos 0,29), e o dano 1,11 vez o de hoje. O detalhe está na ficha dela.

O ritmo dos golpes na Reunião (10/12/2026, o branch `reuniao-ritmo`: pronto e sem bater, o bichinho não guarda golpe, como na
arena e na defesa). Com 512 sementes, a fúria − Reunião da razão foi de −0,118 para −0,100 (o limite, −0,08): passa de verdade,
com 0,02 de folga. Na conferência (128 sementes) falha, porque a amostra da Reunião saiu baixa (0,831, a média é 0,869) e a
diferença varia ±0,03 com 128. O `fury` dela não devolve: 0,75 dá 0,754 de razão na fúria, 0,70 dá 0,773 (não anda numa direção
só), e o dano da fúria fica o mesmo. O jeito segue (a ninhada sai 29 vezes por rodada na fúria e 17 na Reunião); o alvo é que fica
na beira de verdade (ponto de melhoria 15).

**O dono escolheu (b) em 10/12/2026:** o ritmo entra, e o alvo da fúria mede o mecanismo. "Furiosa, as crias seguram mais o
golpe" (`crias`): a parte dos golpes dos dois bichinhos de golpe da sala que acerta uma cria em vez dela, na fúria contra a
Reunião. Com o ritmo, as crias seguram muito mais o golpe na Reunião (61,6% → 70,6%, com 512 sementes): o bichinho não chega
mais soltando a caminhada guardada nela. A fúria soma +3,2 em cima disso (73,8%; era +9,8 sem o ritmo), perto do teto, com o
ruído de ±1,4 na conferência. O limite é a fúria acima da Reunião (`>=` a da Reunião); a conferência dá 71,0% → 74,4% (+3,3).

### Sombra Faminta (Golpe): 8 de 9 → 12 de 12 (feito em 09/12/2026)

Contra o golpe, a favor do poder e do combo, pelo escuro (some, e só o poder e o combo a acham); come quem cai.

- ✓ o arcano vale mais que o golpe: `razao` 0,46 (até 0,80)
- ✓ o escuro tira do golpe 20 pontos a mais que do arcano: `ga:lore` +23 (20 ou mais)
- ✗ o escuro, e não a guarda fixa, faz dela anti-golpe: `ga:lore` +23 contra `ga:defesa` +35
- ✓ no escuro, o poder a acha: `perde:lore:arcano` 1 (até 10)
- ✓ na Reunião, o escuro segue: `ga:lore` +20 (10 ou mais)
- ✓ na Reunião, o arcano segue à frente: `razao` 0,46 (até 0,80)
- ✓ furiosa, some mais: `ga:lore` +30 na fúria (a da Reunião mais 5). Com a comida igual nos dois contextos (09/12/2026), caiu
  para +24 (✗); o escuro mais depressa na fúria (`fury` 0,85) a devolveu
- ✓ ✓ a dificuldade: `dano` 7.342 (de 6.241 a 8.443)

No protótipo, 9 de 9: a guarda 0,78 (era 0,9) e o escuro de 4,5 s a cada 5,5 s (era 3 s a cada 10). Sem guarda nenhuma, nem
sumindo 75% do tempo ela segura a classe (razão 1,4, dano 3,2 vezes).

Os de 09/12/2026, com a refeição (12 de 12): a guarda 0,86, o escuro de 3,5 s a cada 6,5 s, a refeição de 1,5 s e a comida de
3,5 s. A manhã de 09/12 refeita (`manha`, a fase 3 de `chefao:83186`) mede a comida:

- ✓ ✓ o escuro, e não a guarda fixa: `ga:lore` +41,5 contra `ga:defesa` +34,6; o arcano quase não perde (2)
- ✓ ✓ na Reunião, `ga:lore` +30,5 e `razao` 0,51; furiosa, `ga:lore` +45,7
- ✓ come quem cai: `comida` 51% do dano que ela leva na fase 3 (40 ou mais; era 63% antes da refeição)
- ✓ o poder a espanta: `susto` 42% da refeição (25 ou mais)
- ✓ a fase 3 segue dura com o Curandeiro da semana: `sobra` −5% (até 5; era −17%; sem o afixo, 49%, era 37%)
- ✓ ✓ a dificuldade: `dano` 7.544 (de 6.241 a 8.443)

A guarda e o escuro se acertam juntos: o escuro mais longo com a guarda 0,78 passava o anti-golpe, mas a fúria não tinha mais
como sumir (a refeição a tira do escuro, e furiosa ela come mais) e o dano passava da faixa.

A defesa fora da vida (10/12/2026, o branch `motor-unico`): com 8 sementes, "furiosa, some mais" caiu (37,9 contra 34,0 + 5),
mas era a amostra. Com 256 sementes, a fúria − Reunião foi de +6,5 para +7,2; na conferência (a sala com 16 vezes as sementes),
a Reunião 31,4 → 31,8 e a fúria 42,4 → 40,9 (o limite, +5). O jeito não mudou. **Fica na beira:** os +45,7 contra +30,5 de
09/12 (+15) eram a sorte das 8 sementes; o de verdade é uns +7, só 2 acima do limite, e com o ruído de ±3 da conferência pode
falhar por acaso numa mudança do motor. A fúria dela está no máximo: com dois irmãos caídos, o escuro volta a cada 2,2 s e dura
3,5 s, então ela só aparece para comer. O que separa a fúria da Reunião é a refeição à vista (furiosa, derruba mais e come mais
vezes), o outro jeito dela. Subir o `fury` não muda nada; subir a margem pede mexer na refeição ou no alvo, e isso é do dono
(ponto de melhoria 14).

O ritmo dos golpes na Reunião (10/12/2026, o branch `reuniao-ritmo`) a tira do limite de verdade: com 256 sementes, a fúria −
Reunião vai de +7,2 para +3,8 (a Reunião 33,2 → 33,8, a fúria 40,4 → 37,6; o limite, +5). Na fúria, o arcano perde mais para o
escuro (25% → 29%), e o `net` dela cai (0,43 → 0,40): ela come mais. A refeição mais curta piora (com 256 sementes, 1,2 s dá
+3,2 e 1,0 s dá +1,5; a fase 3 da manhã fica mais dura, a `sobra` de −4,5% para −12% e −16%), porque come mais vezes sem susto. Nenhum número dela
devolve: a decisão é do dono (ponto de melhoria 15).

**O dono escolheu (b) em 10/12/2026:** o ritmo entra, e "furiosa, some mais" mede o tempo no escuro (`escuro`: a parte da luta em
que ela está no escuro e não está comendo, o golpe não a acha), na fúria contra a Reunião. Com 512 sementes: 45,7% → 65,9% sem o
ritmo e 45,6% → 65,4% com ele (+20,2 e +19,7, o ruído de ±0,6 na conferência): o ritmo não mexe no escuro dela. O limite: a fúria
pelo menos 15 pontos acima da Reunião; a conferência dá 45,6% → 65,3% (+19,6).

### Devorador do abismo (Golpe): 6 de 10 → 15 de 15 (feito em 09/12/2026)

Os alvos de 09/12/2026. Os de 08/12 supunham o Escudo; depois da terça de 08/12 o dono decidiu que ele continua o Golpe, o glass
cannon ("ele ia atrás das contas fortes e nem fazia cócega [...] precisa ajustar melhor o glass canon pra que ele seja
relevante"), com o corta-cura que ele mesmo propôs ("isso ninguém tem e ia dar uma ajuda quando vem na reunião dos 3") e o escuro
de sempre ("aquele poder era legal e bem único dele").

Contra quem se sustenta (a vida grande e a cura), a favor de quem derruba depressa (o golpe): no escuro, a boca morde o que mais
ameaça, arranca um pedaço da vida de quem pega (e não da vida do meio da sala) e deixa a fome (quem foi mordido não se cura: a
regeneração, o roubo de vida e a cura do poder). A boca aberta (A fome) come o poder e o combo. O número: nenhum.
O jeito só aparece de verdade na terça (`terca`, a Reunião de 08/12 com os sete bichinhos de verdade): as builds da régua quase
não se curam (só o tanque, 0,2% da vida por segundo) e têm a vida parecida (de 712 a 1.940), e nelas o pedaço da vida e a fome
quase não se veem.

- ✓ o glass cannon: `razao` 3,44 (1,80 ou mais, como os outros Golpes frágeis)
- ✓ a boca aberta come o poder e o combo: `ga:momento` −22 (até −10)
- ✓ relevante na terça: `quedas` 116 por hora (30 ou mais: o que a Gosmatriz derrubou na mesma noite; o Mamute, 99). Eram 9
- ✓ a conta forte sente: `forte` 7,4% da vida do bichinho mais forte por golpe (2 ou mais). Era 0,001%
- ✓ a fome corta a cura: `fome` 70% (40 ou mais). Era 0%
- ✓ furioso, a boca derruba mais: `quedas:lore` +135 na fúria (a da Reunião mais 30)
- ✓ ✓ a dificuldade no evento: `dano` 29.921 (de 27.356 a 37.012)
- ✓ ✓ a noite de 08/12 inteira refeita: `noite` 98,9% das 176 rodadas (de 94 a 103,8: 98,9% no motor de antes, ±5%)
- ✓ segura derrubando: `noite:mordida` +6,8% (3 ou mais): a mordida sozinha alonga a noite
- ✓ aguenta um pouco: `noite:roubo` +1,1% (1 ou mais): o roubo de vida da mordida também segura
- ✓ derrubar segura mais que curar: `noite:derruba` +5,7% (a mordida sem o roubo; o do roubo ou mais)
- ✓ e não sumindo: `noite:lore` +7,4% (até a da mordida mais 2): o escuro inteiro segura pouco mais que a mordida
- ✓ a sala não tira dele muito mais que hoje: `dano` 42.348 por rodada (até 95.504)

O alvo "a sala não tira dele muito menos que hoje" (`dano` de 70.590 ou mais) saiu em 09/12/2026, com o ok do dono: o dano da
sala nele cai também quando ele derruba (quem cai não bate). No lugar, a `noite` (a dureza da noite inteira) e a `noite:mordida`
(a noite que ele alonga vem de derrubar), com a `noite:roubo` e a `noite:derruba` (o roubo de vida segura um pouco, e menos que
derrubar). A fome dura o dobro do intervalo da mordida (o teste `test_chefoes_identidade`).

**O roubo de vida e o evento:** no evento a vida dele não tem teto, e o roubo de 1 s por mordida, com o sumir de 2 s, deixava o
trio tirando 0,80 do de hoje (fora da faixa). Com o sumir de 1,5 s e o roubo de 0,7 s, 0,93. O sumir mais curto é o mesmo
pedido do dono: ele segura derrubando e se fartando, não se escondendo.

**A chave `fome`:** a cura que a fome segurou, em % da cura que a sala faria. O motor conta, por bichinho, a cura que
não entrou porque ele estava com fome (`starved`, ao lado do `healed`: a regeneração, o roubo de vida e a cura do poder, cada uma
até a vida que falta), e a régua soma na terça: segurada ÷ (curada + segurada) × 100. Pelo contador, e não pela cura com e sem
a peça: com a boca a sala leva mais e se cura mais depois da fome. Na terça, os três fortes curam de 94% a 99% do que levam (a
regeneração de até 1,6% da vida por segundo e a cura do poder); os fracos, de 1% a 34%. No evento, na Reunião e na fúria da
régua a chave fica perto de zero (as builds não se curam): para medir lá, a régua precisa de uma build que se cura.

**A chave `noite`:** a terça guardada inteira refeita no motor de agora (`night`, na régua). Os irmãos começam com a vida da
primeira rodada e perdem, rodada a rodada, a média do que a sala tira de cada um com os que estão de pé nas rodadas refeitas.
Conferida no motor de antes: 174 rodadas, contra 176 de verdade.

**Por que a pressão não é alvo:** ela soma o dano em pontos de vida, e na terça a vida vai de 9 mil a 2 milhões. Para valer,
teria de contar cada golpe em vidas de quem leva (o dano ÷ a vida dele).

O que pede atenção:

- **A margem da terça:** a de 08/12 acabou 9 minutos antes do fim (3% da noite). Mudar qualquer um dos três irmãos daquela noite
  (o Mamute, a Gosmatriz, o Devorador) refaz a `noite`.
- **Não é o Dragão:** os dois castigam quem mais bate; o fogo vai em quem provoca, e a boca não (a fome tira o sustento, e o
  tanque não resolve). Se a boca passar a respeitar quem provoca, vira o Dragão (e a língua do Sapo-rei).
- **Não é a Sombra:** os dois somem no escuro. A Sombra come quem cai, e ele morde quem ameaça e deixa a fome. Se ele voltar a
  comer quem cai, repete a Sombra (e ficava imortal na Reunião).
- **Não é o Grifo:** A fome (um quarto do poder, nada do combo) e o Escudo de vento (um quinto dos dois) são quase o mesmo
  momento, os dois de Golpe, com a resposta no golpe. A diferença é o escuro com a fome, que só se vê com quem se cura.
- **Uma noite só:** os limites da terça (30 quedas, 2%, 40%) são de uma sala de sete. A próxima terça, com outras contas, confirma.

### Grifo da tempestade (Golpe): 8 de 8 (conferido em 11/12/2026)

Em 11/12/2026, sem mudar a luta: a arrancada já é só dele (a Ave tem o raio desde 10/12), e o desenho já mostra o mergulho, a
rajada e o Escudo de vento. Faltava o texto: o manual e o cartão contam o mergulho no que mais ameaça e o vento das asas, e o
chefão do evento na defesa deixou de dizer "solta raios" (era o texto da arrancada de quando a Ave a repartia).


Contra o arcano, a favor do golpe, pelo vento (o Escudo de vento desvia o poder e o combo) e pela arrancada, mais vezes.

- ✓ o golpe vale bem mais que o arcano: `razao` 2,99 (1,80 ou mais)
- ✓ o vento tira do arcano 8 pontos a mais que do golpe: `ga:momento` −10 (até −8)
- ✓ a arrancada, no que mais ameaça, pega mais o arcano: `ga:lore` −17 (até −10)
- ✓ na Reunião, o golpe segue à frente: `razao` 1,86 (1,30 ou mais)
- ✓ as arrancadas mais vezes derrubam na Reunião: `quedas:ajuste` 32 (10 ou mais)
- ✓ furioso, arranca mais: `quedas:lore` 374 na fúria (a da Reunião mais 100)
- ✓ ✓ a dificuldade: `dano` 45.732 (de 38.872 a 52.592)

Com a regra da tinta (o vento também cega), segue 8 de 8 (o vento a −11 com 16 sementes).

### Ave-trovão Gigante (Golpe): 6 de 9 → 9 de 9 (feito em 10/12/2026)

Contra quem não é tanque (o frágil), a favor da vida, pelo raio em todos e pela Tempestade.
O raio (`SKILLS["raio"]`): a cada 9 s, 24% da vida do meio em cada bichinho, a mesma conta para todos (quem tem vida sente
menos), e o raio grande deixa o mais frágil 1,5 s sem bater, se tirou 10% da vida dele ou mais (a âncora da lore, "um
segundo e meio sem bater"; quem tem vida segura o choque). A arrancada fica com ela em todo contexto (o dono, 10/12/2026:
"não gosto de algo exclusivo em algum lugar, dificulta o balanceamento"): na luta, a do papel Golpe, a cada 8 s, é o jeito de
chegar a quem mais ameaça, sem dano (`dash` 0 no raio); quem bate é o raio. Os números de 10/12/2026, com 8 sementes (antes →
agora; com 16, entre parênteses):

- ✓ o golpe vale bem mais que o arcano: `razao` 2,56 → 3,00 (3,21; 1,80 ou mais)
- ✓ o raio poupa quem tem vida: `perde:lore:tanque` 33 → 6 contra 33 do arcano (16 sementes)
- ✓ o raio derruba os frágeis: `quedas:lore` 189 → 63 (16 sementes; 30 ou mais)
- ✓ o tanque não puxa o raio: `sem_tanque:lore` 70 contra `quedas:lore` 63 (até 40 a mais)
- ✓ na Reunião, o raio também derruba: `quedas:lore` 16 → 63 (20 ou mais)
- ✓ na Reunião, o tanque perde menos que o arcano para o raio: `perde:lore:tanque` 10 contra 0 → 2 contra 8
- ✓ furiosa, o raio derruba mais: `quedas:lore` 235 na fúria (a da Reunião mais 30)
- ✓ ✓ a dificuldade: `dano` 40.641 → 38.290 (−6%; 36.917 com 16; de 35.507 a 48.039). Na Reunião, 49.105 → 42.747 (−13%); na
  fúria, 48.714 → 46.241 (−5%). O golpe ÷ arcano na Reunião, 1,57 → 1,43; na fúria, 0,94 → 1,33

O que não deu: a arrancada com o dano inteiro, somada ao raio, tirava do trio de 20% a 30% em todo ajuste. Sem dano, o mergulho
ainda pesa junto com o choque (o raio prende o frágil e ela mergulha nele): o choque a partir de 6% da vida tirava 15%, e
espaçar o raio ou a arrancada quase não mudava. O choque no que mais ameaça (o tanque) deixava o tanque perder mais que o
arcano: o choque só pega quem o raio machucou de verdade.

### Dragão de Brasa (Golpe): 7 de 8 → 8 de 8 (feito em 11/12/2026)

Em 11/12/2026 já passava 8 de 8: o ajuste levado a todo contexto (09/12) fechou o alvo da Reunião. A vez dele ficou no texto e
no desenho: o manual e o cartão contam o fogo triplo em quem chega perto sem provocar, e a luta mostra o fogo triplo e o fogo
que o tanque segura. **O alvo do sopro segue o mais perto**, e não quem mais ameaça (a regra do chefão do evento na defesa
do lugar): medido com 16 sementes, o sopro em quem provoca, senão em quem mais ameaça, põe todo o fogo no tanque quando há
um, e o Dragão some contra o trio (furioso, o fogo derruba −3,5 contra 20 ou mais; o trio tira 11% a mais). O mais perto
pede o tanque na frente, que é o jeito dele.

Antes (08/12/2026):

Contra quem luta sem tanque, com dano; a favor do tanque, pelo fogo no que mais bate, triplo em quem não provoca.

- ✓ o golpe vale bem mais que o arcano: `razao` 2,57 (1,80 ou mais)
- ✓ o fogo triplo: sem o tanque, cai bem mais: `sem_tanque:ajuste` 94 contra `quedas:ajuste` 22 (40 a mais)
- ✓ o sopro pede o tanque: `sem_tanque:lore` 112 contra `quedas:lore` 58 (30 a mais)
- ✓ quem provoca segura o fogo sem cair: `quedas_tanque` 0 (até 10)
- ✗ na Reunião, o sopro também pede o tanque: `sem_tanque:lore` 14 contra `quedas:lore` 9 (20 a mais)
- ✓ furioso, o fogo derruba mais: `quedas:lore` 92 na fúria (a da Reunião mais 20)
- ✓ ✓ a dificuldade: `dano` 51.795 (de 44.026 a 59.564)

No protótipo, 8 de 8: o ajuste (o fogo triplo) vale em todo contexto. É o que a mudança do Kraken já faz (`b["tune"]`).

### Sapo-rei (Curandeiro): 6 de 8 → 8 de 8 (feito em 08/12/2026)

Contra quem luta sem tanque, a favor do tanque, pela língua (engole o que mais bate; quem provoca se oferece), no lugar da
tinta do Kraken. O Dragão castiga com dano; ele, com tempo.

- ✓ ✓ o equilibrado, nem o arcano nem o golpe disparam: `razao` 1,11 (de 0,70 a 1,30)
- ✗ com o tanque, a língua quase não tira do trio; sozinho, o golpe perde muito: `dano:lore` 24 contra `perde:lore:golpe` 21
  (25 a menos)
- ✓ a língua não escolhe o golpe (não é a tinta do Kraken): `ga:lore` −9 (até 10)
- ✗ na Reunião, quem provoca se oferece: `perde:lore:tanque` 10 contra 14 do golpe (10 a mais)
- ✓ furioso, engole mais: `perde:lore:tanque` 21 na fúria (a da Reunião mais 8; hoje passa pela lama)
- ✓ ✓ a dificuldade: `dano` 12.247 (de 10.410 a 14.084). Com a garra no ritmo do centro (11/12/2026, 256 sementes): 1,105 vez o
  de 08/12 antes dela e 1,166 com ela, a mesma alta da mediana dos doze (×1,055): passa na base com a garra (de 10.983 a 14.859)

No protótipo, 8 de 8: a língua como golpe da lore (8 s a cada 12 s), a defesa 300 e a guarda 0,87. Sem a lama e sem mexer no
corpo, o dano passa 1,24 vez.

Feito: a língua como golpe da lore (12 s, engole 8 s; quem está na boca fica fora do alcance) e como o momento dele, a
lama na onda (3 s), parado, e o corpo 270 e 0,87. Com 8 sementes: a razão 0,88, a língua tira 2% do trio contra 33% do golpe
sozinho, não escolhe o golpe (−2), na Reunião o tanque perde 30% contra 8% do golpe, na fúria 46%, e o dano 1,09 vez o de
hoje. O detalhe está na ficha dele.

### Ent Ancião (Curandeiro): 8 de 9 → 9 de 9 (feito em 10/12/2026)

Contra o dano lento, a favor da Brasa (queimando não se cura) e da explosão, pela cura, pelas raízes e pela Raiz funda.
A seiva fecha qualquer ferida, menos a queimada (`BOSS_TUNE["ent"]["burn"]`): o que quem vence a Folha tira dele não entra
na ferida que a cura fecha, em todo contexto (antes, só a regeneração da defesa sabia disso). Os números de 10/12/2026, com 8
sementes (antes → agora; com 16, entre parênteses):

- ✓ ✓ o equilibrado: `razao` 1,01 → 1,00 (0,99; de 0,70 a 1,30)
- ✓ só quem vence a Folha corta a raiz: `elemento` +54% → +76% (30 ou mais)
- ✓ a Raiz funda é a resposta do elemento: `elemento:momento` +42 → +50 (25 ou mais)
- ✓ a seiva não fecha a queimadura: `elemento:papel` 0 → +22 (10 ou mais)
- ✓ na Reunião, a seiva se refaz: `perde:papel:golpe` 13 → 9 (8 ou mais)
- ✓ furioso, cura mais: `perde:papel:golpe` 21 na fúria (a da Reunião mais 8)
- ✓ ✓ a dificuldade: `dano` 9.062 → 9.062 (9.180; de 8.373 a 11.329). Na Reunião, 10.334 → 10.696 (+3,5%); na fúria,
  16.672 → 18.392 (+10%): quem vence a Folha tira dele o que a cura não devolve

### Mamute de gelo (Escudo): 9 de 9 → 11 de 11 (feito em 11/12/2026)

Em 11/12/2026, as pontas de gelo no lugar do pisão do Golem, com 16 sementes: o dano do trio 8.406 → 7.653 no evento (−9%),
11.281 → 10.536 na Reunião (−7%), 10.482 → 10.923 na fúria (+4%); a terça de 08/12 refeita 98,3%. A margem de "furioso, o gelo
pesa mais" é curta (26,6 contra 26,0): a fúria do Escudo blinda a casca e não mexe no golpe da lore, então o gelo pesa mais só
porque a luta dura mais. O Golem e o Escorpião vivem a mesma coisa.

Antes:

Contra o ritmo de todos, a favor do elemento que vence a Maré, pela Nevasca (lenta em todos, menos em quem vence) e pelo pisão.

- ✓ só quem vence a Maré bate no ritmo: `elemento` +47% (30 ou mais)
- ✓ a Nevasca é a resposta do elemento: `elemento:momento` +39 (25 ou mais)
- ✓ ✓ a Nevasca pega o ritmo de todos, nem anti-golpe nem anti-arcano: `ga:momento` −1 (de −8 a 8)
- ✓ a Nevasca tira o ritmo de verdade: `perde:momento:golpe` 23 (15 ou mais)
- ✓ na Reunião, o pisão tira o ritmo de todos: `dano:lore` 13 (8 ou mais)
- ✓ furioso, pisa mais: `dano:lore` 26 na fúria (a da Reunião mais 8)
- ✓ ✓ a dificuldade: `dano` 8.635 (de 7.340 a 9.930)

Ele já é quem a ficha diz. O alvo da Nevasca guarda o jeito contra a regra 2: o golpe mais fraco no ritmo de sempre vale para
o enrosco; se valer para a Nevasca, ela vira anti-golpe e repete o Kraken.

### Escorpião-rei (Escudo): 5 de 9 → 9 de 9 (feito em 09/12/2026)

Contra o golpe miúdo e quem cola, a favor do golpe forte, pela carapaça (segura o golpe pequeno, o grande racha) e pelo
ferrão no que cola. Os números de 09/12/2026, com 8 sementes (antes → agora):

- ✓ o tanque, golpe e arcano perto: `razao` 0,83 → 1,34 (0,80 ou mais). O golpe forte racha a carapaça: o golpe sozinho
  vai de 1,29 a 1,65 da média, o arcano de 1,55 a 1,23 (o veneno pega o arcano sozinho, que é sempre o mais perto)
- ✓ a carapaça segura o miúdo do tanque mais que o forte do golpe: `perde:defesa:tanque` 86 contra 81 do golpe
- ✓ a carapaça não é anti-golpe: `ga:defesa` +25 → +13 (até 18)
- ✓ o ferrão no que cola, o golpe perde mais: `ga:lore` +12 → +14 (com 16 sementes, +16)
- ✓ o ferrão não pede o tanque: `sem_tanque:lore` 45 contra `quedas:lore` 54 (até 10 a mais)
- ✓ na Reunião, a carapaça segue: `perde:defesa:tanque` 89 contra 81
- ✓ furioso, a carapaça fecha mais: `perde:defesa:tanque` 87,7 contra 87,5 (na beira; com 16 sementes passa)
- ✓ ✓ a dificuldade: `dano` 8.553 → 9.095 (+6%; de 7.270 a 9.836). Na Reunião, 14.575 → 14.652; na fúria, 15.601 → 16.389

O que não deu certo no caminho: o veneno mais forte (0,30 e 0,40) derruba o arcano sozinho, e o `ga:lore` vira negativo
(−17): o veneno inteiro em quem bate de longe o faz anti-arcano. A picada rasa de longe (`close`) é o que o mantém no que cola.

### Golem Colossal (Escudo): 6 de 9 → 9 de 9 (feito em 10/12/2026)

Contra quem bate sozinho, a favor do grupo, pela casca (o golpe e o poder não passam, o combo racha e atravessa) e pela
Casca de pedra. Os números de 10/12/2026, com 8 sementes (antes → agora; com 16 sementes, entre parênteses):

- ✓ o combo faz boa parte do dano: `combo` 9% → 16% (17%; 15 ou mais)
- ✓ a casca segura o golpe e o poder, e o combo atravessa: `combo:defesa` +2 → +10 (8 ou mais)
- ✓ a Casca de pedra só cede ao combo: `combo:momento` +6 → +8 (4 ou mais)
- ✓ o tanque, o golpe não some: `razao` 0,74 → 0,88 (0,50 ou mais)
- ✓ na Reunião, o combo atravessa a casca: `combo:defesa` +5 → +13 (8 ou mais)
- ✓ na Reunião, o grupo pesa: `combo` 22% → 29% (12 ou mais)
- ✓ furioso, só o grupo passa: `combo` 44% na fúria (o da Reunião mais 3)
- ✓ ✓ a dificuldade: `dano` 6.143 → 5.584 (−9%; de 5.222 a 7.064). Na Reunião, 8.250 → 7.867 (−5%); na fúria, 8.557 → 9.014
  (+5%). O golpe ÷ arcano na Reunião, 0,66 → 0,62; na fúria, 0,45 → 0,37

### O que pede atenção de quem implementa

1. **A Sombra e o Devorador na Reunião: a régua não mede bem.** Quem some come quem cai e se cura meio ponto de 100 por
   queda (`EAT_K`), e a sala de seis da régua tira uns 0,3 ponto por rodada: a comida passa o dano da sala, o `net` fica perto
   de 0, e as medidas da Reunião e da fúria saem estranhas (perdas de −90%, um `ga:lore` de +134 numa variante). Os alvos
   deles lá usam o `ga:lore` e a razão, mas esse ruído pode derrubá-los ou passá-los por acaso. Antes de implementar a Sombra,
   a régua precisa medir a comida na escala da sala (ou a comida, na escala da Reunião de verdade).
2. **A guarda em janela nem sempre fecha.** Na Gosmatriz (a guarda só com cria) a Reunião perde a classe; na Sombra, sem
   guarda nenhuma o dano triplica. Os alvos pedem que o poder discrimine pelo menos tanto quanto a guarda, e não que a guarda
   suma: no protótipo, os dois passam com a guarda menor (a Sombra, 0,78) ou fixa e com o poder mais forte (a Gosmatriz,
   com a cria que sente pouco do golpe). O dono decide se isso é a "janela" que ele aprovou.
3. **A cura própria do Kraken soma com a fúria do Curandeiro.** Com 4 vezes a cura de hoje e o `FURY_HEAL` ao quadrado, ele
   fecha tudo na fúria (o dano vai a 0, e o alvo da fúria cai). No protótipo, a cura própria não soma a fúria. E ela é só
   dele: mexer no `HEAL_SELF` muda o dano dos outros três Curandeiros. Na Reunião, a cura própria o deixa 29% mais duro que
   hoje (não há alvo de dano da Reunião).
4. **As peças repartidas.** A tinta é do Kraken e do Sapo-rei: a regra da tinta (o golpe que erra carrega o poder) já tira
   do Sapo-rei o alvo "furioso, engole mais" (passava pela lama: 21 cai para 8). A língua dele o devolve. O pisão (Mamute e
   Golem) segue repartido em `SKILLS`: mudar um muda o outro. Separe a peça antes de mexer. O sopro se separou em 09/12/2026: o
   Escorpião tem o ferrão (`ferrao`).
5. **O Devorador como Escudo** (não vai mais: o dono decidiu em 09/12/2026 que ele continua o atacante). A vida dele na Reunião iria de 0,6 para 1,8 (o `KITS` do Escudo), os papéis ficariam 4, 4 e 4 e
   os trios da terça mudam. No evento, ele deixa de derrubar alguém (0 quedas no protótipo). A âncora da lore diz "some no
   escuro e come quem cai": a boca troca o escuro (o dono aprovou), mas o comer quem cai pode ficar com a boca do chão; se
   ficar, volta o ponto 1 na Reunião.
6. **A lama do Sapo-rei.** A âncora diz "estica a língua e cospe lama". A língua vira o golpe da lore; a lama pode ficar, mais
   fraca e diferente da tinta (o alvo `ga:lore` até 10 impede que ela repita o Kraken). Sem ela, o dano sobe 24%.
7. **O que a Reunião não tem por falta do momento:** o vento do Grifo (lá a arrancada pega o golpe, +10 a +13, porque na
   sala quem mais ameaça é o golpe), a Nevasca do Mamute e o Enterrado do Escorpião (o elemento na Reunião é só a roda, +8%).
   Os alvos da Reunião deles medem o que está lá; levar o resto é a decisão do momento na Reunião.
8. **O que a régua não vê na Reunião:** a ferida da Brasa que a seiva do Ent não fecha (a cura é uma só para a sala, o `net`).
   O alvo dela fica no evento.
9. **Alvos na beira:** a fúria da Gosmatriz (a razão da Reunião oscila ±0,06; na conferência de 10/12, 0,77 contra 0,81), a
   fúria do Escorpião (+6 no protótipo, no limite), o escuro contra a guarda da Sombra (31,7 contra 32,3 numa variante) e
   "furiosa, some mais" da Sombra (uns +7 de verdade contra o limite +5, ponto de melhoria 14). Confira com `--sementes 16`.

### A cabeça nova da Rainha, em cada um (12/12/2026)

Dois alvos por chefão, no contexto `rainha` (`take_rainha`): a sala da régua (o trio e o golpe que vence o elemento) contra a
cabeça presa, com o teto de 20 minutos, 8 sementes.

- **"a cabeça nova da Rainha abre com a resposta do momento"** (`abre` até 30 s): o segundo da rodada em que ela cansa. A
  medida de 12/12: o Sapo-rei 0,2 s (a língua engole o tanque no primeiro ataque), o Mamute e o Escorpião 2,9, o Devorador 3,5,
  o Ent 3,6, o Dragão 4,2, o Grifo 4,3, a Gosmatriz 5,3, a Ave 7,2, a Sombra 10,1, o Golem 17,0 e o Kraken 21,7.
- **"sem a resposta, a cabeça fica presa a rodada inteira"** (`presa_sem` 100%): a mesma sala sem quem responde (sem o tanque,
  sem quem vence o elemento, sem o golpe firme, sem o arcano; no grupo, sem os combos). Os doze, 100%.

## A Reunião de 08/12/2026, com os dados de verdade (os insumos)

A terça na Praça (19h às 24h): o Mamute (Escudo), a Gosmatriz (Curandeiro) e o Devorador (Golpe), sete bichinhos de sete contas,
176 rodadas guardadas em `pet_live` (a sala, as entradas e o resultado de cada uma). Nenhum dos três já tinha sido trabalhado.

| | Gosmatriz | Devorador | Mamute |
|---|---|---|---|
| caiu às | 21h24 (2h24 de luta) | 21h41 (17 min depois) | 23h51 (2h10 sozinho, 9 min antes do fim) |

- **A classe aparece na luta de verdade:** o Devorador (frágil, vida 0,6) caiu em 17 minutos quando o foco foi para ele; o Mamute
  (tanque, vida 1,8, a defesa 400 e 0,85) durou sozinho 45% da Reunião. A Reunião inteira levou 4h52 (a calibragem é de 4,1 h).
- **A fúria do Escudo é o fim arrastado:** com os dois irmãos caídos, ele sente 64% do dano (`FURY_TANK` ao quadrado). O dano por
  meia hora nele ficou parado (4,2 milhões), e a sala caiu de 7 para 6 bichinhos às 23h. Para a vez do Mamute: o "tipo
  potencializado" dele hoje é tempo, e o dono decide se o último irmão pode durar metade da noite.
- **Quem cai é o fraco, e muito:** os bichinhos de pouca força (a ficha de 100 a 600 de dano por segundo, a vida de 10 a 20 mil)
  caíram de 1,6 a 2,6 vezes por rodada (até um quarto do tempo fora); os fortes, nenhuma vez. Só com o Mamute de pé, foram 239
  quedas. É o "contra quem não é tanque" de todos, na escala da Arena.
- **O foco:** o Automático (515 contas × rodada), o Curandeiro (374), o Escudo (216) e o Golpe (95): quem escolhe vai no
  Curandeiro primeiro, como a regra pede (derrubá-lo acaba com os combos dos irmãos).
- **A build não se lê dela:** a força das contas vai de 100 a 2,1 milhões de dano por segundo, e a conta côncava (`tame`) aperta
  isso. A parte de cada build no dano (o arcano 60%, o tanque 34%, o golpe 6%) é a das contas, não a do chefão.
- **A visão do dono** (09/12/2026): a luta foi bem calculada, difícil e em cima do limite, e a tensão de não passar foi real:
  isso se mantém depois de todos os ajustes (a trava está no agente). O tanque arrastado no fim era o esperado (o medo era ele
  aguentar mais do que se podia bater, e isso ficou bom). O que não foi legal: o combo dos irmãos quase não se sentia, e o
  Devorador ia atrás das contas fortes sem fazer cócega, nem furioso: um chefão a menos na luta. O glass cannon precisa ser
  relevante (o Devorador é o próximo).
- **O insumo que fica:** cada rodada guarda a sala inteira. A régua pode ganhar um modo com a sala de verdade de uma terça (as
  peças desligadas uma a uma sobre os bichinhos de verdade), para conferir o jeito de cada irmão na escala real. Hoje ela mede com
  as builds niveladas do `arena_balance`.

## A garra no ritmo do centro nos chefões (11/12/2026)

O dono escolheu a garra no ritmo do centro (a B', `docs/bichinho-garra-relogio.md`): cada golpe enche a garra o ritmo do centro
÷ o do bichinho, e quem já solta um poder por golpe transforma a sobra em força do poder. É uma regra dos bichinhos, igual para os
doze. Na luta dos chefões o poder soma ao golpe: quem treinou pouca velocidade (os arcanos, os tanques) solta mais poderes e bate
mais; o golpe veloz quase não muda.

**A matriz da identidade:** nenhuma peça de nenhum chefão muda, em nenhum contexto. Muda a força da sala, e a escala responde:

| Contexto | O que a garra faz | A escala (o dono, 11/12/2026: "ok na subida da vida se for pra compensar a dificuldade e manter como tava, o mesmo vale pra todo lugar") |
|---|---|---|
| Defesa | o muro dos bichinhos de verdade muda menos de 1% (o documento da garra). O chefão de dez em dez níveis anda com ele: +1,6 nível no muro do chefão, +0,9 no comum (108 pares de bichinho e lugar) | nada: o chefão muda o que a defesa inteira muda, e menos que o ruído dela |
| Evento | o trio da régua tira de 2% a 11% a mais (de 1% a 2% de pontos). As salas de verdade, de 6% a 13% de pontos: o tempo de queda cai para 88,8% (a Gosmatriz) a 94,5% (o Devorador) do de antes | a vida de cada chefão (`petdefense.EVENT_HP_K`, de ×1,058 a ×1,126): de 99,5% a 100,7% (`semana`). A faixa da dificuldade do trio segue a base com a garra (`GARRA_K`) |
| Covil | com as constantes do jogo, a mediana das rodadas na beira (solta ÷ cerco) cai de 1,62 para 1,40 (16% mais depressa). O covil soma o dano sem a conta côncava | a régua do grau (`petreunion.LAIR_DPS`) vai de 22,8 a 26,4 (×1,16): a beira volta ao tempo de antes. A defasagem antiga fica para a etapa 5 (o ponto de melhoria 16) |
| Reunião | a terça de 08/12 refeita, com o `gain` de cada um, durava 77,8% da noite (sem a garra, 98,3%) | a conta côncava vê a garra (`tame`) e a vida dos irmãos vai a 7.400.000 (era 6.700.000): 98,9% |
| Rainha | as três contas mais fortes: 3,63 h → 3,33 h (a estadia é 3 h; 16 sementes); a mais forte, 9,3 → 9,0 h; todas, 2,64 → 2,46 h | a vida (`petlair.QUEEN_POINTS`) vai de 1.070 a 1.166 (×1,09): as três voltam às 3,63 h |

**A guarda do jeito** (a conferência, 8 sementes): a razão golpe ÷ arcano cai em todos (de 0,89 a 0,95 vez: o arcano ganha mais
poderes que o golpe), e a classe segue no número. Os frágeis de 2,10 (o Dragão; o piso é 1,80) a 3,12; os anti-golpe de 0,41 a
0,49 (o teto é 0,80); os equilibrados 0,80 (o Sapo-rei; o piso é 0,70) e 0,92 (o Ent); os tanques de 0,76 a 1,23. Nenhuma medida
de jeito saiu do limite. Duas se mexem, pelo jeito de cada um:
- **a Sombra na manhã de 09/12 refeita:** mais poderes a espantam mais. A comida cai de 53,9% para 45,7% do dano (o piso é 40), o
  susto sobe de 37% para 44%, e a fase 3 segue dura (fica 0,0% do dano nela; o teto é 5%). É o segundo jeito dela, respondível;
- **o Devorador na terça refeita:** cada golpe dele tira 13,4% da vida do bichinho mais forte (eram 7,8%). A boca vai em quem
  mais ameaça, e a ameaça passa às contas que a garra acelera.

**Por que a base da dificuldade, e não o Sapo-rei.** Com a garra, 116 de 117 alvos passavam: o Sapo-rei saía de "o trio não tira
muito mais que hoje" (1,166 vez o de 08/12, o teto é 1,15). A alta dele é a da mediana dos doze (×1,055); ele saiu porque já
estava em 1,105, o número do retrabalho que o dono aprovou. Mexer no corpo dele (a defesa 270 e 0,87) para pagar uma regra dos
bichinhos o deixaria o único chefão compensado, e o corpo do rei pesado mexe na razão e na língua. A faixa existe para pegar a
mudança num chefão. Por isso a base passou a ser a de 08/12 vezes o que a garra muda em cada um (`GARRA_K`, de 1,023 no Grifo a
1,107 na Gosmatriz, que a área contra a ninhada favorece). Com 16 sementes, o Sapo-rei fica em 14.232, dentro da faixa nova
(de 10.983 a 14.859).

**Por que a conta côncava e a vida, e o #72.** A trava do dono: a dificuldade da Reunião não cai. A vida dos irmãos é a escala
dela, e a conta côncava (`tame`) é a régua de quanto cada bichinho vale lá. No evento e na Rainha a conta côncava vai no dano que
cada conta tirou, e já comprime a garra. Na Reunião ela sai da ficha do bichinho (o dano por segundo com um poder a cada
`every` golpes), e sem o `gain` a garra passava inteira. Medido na terça refeita e na sala de todos de hoje (o Mamute, o
Sapo-rei e o Dragão, no Automático, `scripts/bichinho_chefoes_arena.py --so reuniao`):

| | A noite (terça refeita) | A sala de todos | A parte do #72 (terça · sala de todos) |
|---|---|---|---|
| Sem a garra, 6.700.000 | 98,3% | 3,8 h | 28,0% · 22% |
| A garra, a conta côncava sem ela, 6.700.000 | 77,8% | — | 25,6% · — |
| A garra, a conta côncava sem ela, 8.500.000 | 98,9% | 3,6 h | ~25,6% · 18% |
| A garra, a conta côncava com ela, 6.700.000 | 89,8% | 3,4 h | 28,6% · 20% |
| **A garra, a conta côncava com ela, 7.400.000** | **98,9%** | **3,8 h** | **28,6% · 20%** |

Só com a vida (8,5 milhões, +27%), o #72, que a garra quase não acelera (ele já treina a velocidade perto da média: o `gain`
1,10), perdia parte para quem treinou pouca velocidade (o #105, `gain` 1,88). Com a conta côncava vendo a garra, a vida sobe 10% e
a parte dele quase não muda. O dono quer que o arcano do topo não seja penalizado: na parte, que é o prêmio, ele fica entre −2 e
+0,6 ponto.

**A régua passou a ver a garra.** A rodada guardada em `pet_live` não tem as forças, então a terça e a manhã refeitas não tinham o
`gain` de ninguém: a `noite` saía 98,3% com a garra ligada e desligada. Desde 11/12/2026, a régua tira o `gain` de cada bichinho
do estado de hoje dele (o banco de produção, só para ler) e, na Reunião, refaz a conta côncava com ele
(`bichinho_chefoes_habilidades._with_garra`). Com a garra desligada, as rodadas ficam como estão.

### A vida compensa a garra em todo lugar (11/12/2026)

O dono, depois da vida dos irmãos: "pra mim ok na subida da vida se for pra compensar a dificuldade e manter como tava, o mesmo vale
pra todo lugar". Em cada contexto, a escala dele volta a dificuldade à de antes da garra, medida com a garra ligada e desligada
(`petpower.GARRA_CENTRO`) nos mesmos bichinhos e no mesmo sorteio. Nenhuma peça de chefão muda; nenhuma vida desce.

**O evento: a vida de cada chefão** (`petdefense.EVENT_HP_K` e `event_hp`; nasce assim no primeiro golpe, e o evento que já está no
ar fica com a dele). A medida são as salas de verdade dos eventos de 07 a 11/12/2026 (quem bateu em cada um: onze salas, de duas
a seis contas, em 19 eventos; o #19, que morreu, sai da sala dele), com os bichinhos de hoje nivelados, na conta côncava do jogo e
nas três fases, 32 sementes. O tempo de queda com a garra, em % do de antes, e a vida que o devolve:

| Chefão | Com a garra, a vida de antes | A vida (× `BOSS_HP`) | Com a vida nova (`semana`) | O trio da régua (pontos) |
|---|---|---|---|---|
| Gosmatriz | 88,8% | 1,126 | 100,5% | ×1,023 |
| Sombra Faminta | 90,7% | 1,102 | 100,7% | ×1,020 |
| Golem Colossal | 92,7% | 1,079 | 99,6% | ×1,019 |
| Kraken | 93,4% | 1,070 | 100,0% | ×1,016 |
| Grifo da tempestade | 93,6% | 1,068 | 99,5% | ×1,008 |
| Sapo-rei | 93,7% | 1,067 | 99,8% | ×1,011 |
| Escorpião-rei | 93,9% | 1,065 | 100,1% | ×1,019 |
| Ave-trovão Gigante | 93,9% | 1,065 | 100,4% | ×1,014 |
| Mamute de gelo | 94,0% | 1,064 | 100,1% | ×1,013 |
| Ent Ancião | 94,2% | 1,062 | 100,0% | ×1,014 |
| Dragão de Brasa | 94,2% | 1,061 | 99,9% | ×1,009 |
| Devorador do abismo | 94,5% | 1,058 | 99,9% | ×1,012 |

- **A Gosmatriz e a Sombra pedem mais, pelo jeito delas:** os poderes a mais limpam a ninhada da Gosmatriz (a área), e espantam a
  Sombra da refeição (o segundo jeito dela, respondível). A vida devolve o tempo, e o jeito fica.
- **Por que as salas de verdade, e não o trio:** o trio da régua quase não sente a garra (de 1% a 2% de pontos: o arcano dele já
  solta um poder por golpe, e o golpe e o tanque treinam a velocidade perto da média), e as contas de hoje sentem de 4% a 16%
  (a sala de todos; a das quatro que vêm a quase todo evento, o #72, o #105, o #163 e o #178, de 7% a 14%). Com a vida pelo trio,
  o evento seguiria de 4% a 10% mais curto para quem joga.
- **A régua dos alvos:** a faixa da dificuldade (`dano`) segue no trio, com a base de 08/12 vezes o que a garra muda nele
  (`GARRA_K`): ela pega a mudança no jeito de um chefão. Voltar a faixa à base sem a garra pela vida nova não faz sentido, porque o
  trio não é a sala de verdade: pela conta côncava, a vida da Gosmatriz valeria 43% de dano a mais para ele, e ela sairia da faixa
  sem mudar nada nela. O "como tava" ganhou um alvo próprio em cada chefão (`semana`, `desvio` até 5): as mesmas salas, com a garra
  e a vida do jogo contra sem a garra e a vida de antes (2 sementes por sala com `--sementes 8`, uns 24 s pelos doze). Ele lê o
  banco de produção (só para ler), como a terça: o teste dos alvos o deixa de fora.

**A Rainha: a vida** (`petlair.QUEEN_POINTS` 1.070 → 1.166, ×1,09). As três contas mais fortes de hoje (o #72, o #163 e o #105), na
regra do jogo (o golpe `QUEEN_MID`, a conta côncava com `QUEEN_REF`, 16 sementes): sem a garra, 3,63 h; com a garra e a vida de
antes, 3,33 h; com a vida nova, 3,63 h. A mais forte, 9,3 → 9,0 → 9,8 h; as duas, 4,72 → 4,47 → 4,89 h; todas, 2,64 → 2,46 → 2,68 h.
As 3,8 h da medida da manhã eram os bichinhos de então: eles cresceram ao longo do dia, e a razão da garra é a mesma (×1,09).

**O covil: a régua do grau** (`petreunion.LAIR_DPS` 22,8 → 26,4, ×1,16). Com as constantes do jogo e o cerco de sem a garra como
referência, a mediana das rodadas na beira (solta ÷ cerco, a convenção da calibração) cai de 1,62 para 1,40 com a garra (16
sementes, 84 pares de bichinho e chefão; por bichinho, com 8: o #105 cai 1,41 vez mais depressa, o #163 1,29, o #72 1,14, o
#114 quase nada). A razão
1,16 sobre o número do jogo devolve a beira. Os 13,34 ÷ 10,76 (×1,24) da primeira medida refaziam a calibragem inteira (o
`LAIR_DMG`, o `LAIR_HP` e o cerco junto com a garra; refeita hoje, 10,6 → 12,4, ×1,17): pegavam a garra e a defasagem antiga
juntas. Sem a garra, a régua de hoje mede 14,0, e não 22,8: essa defasagem fica para a etapa 5 do motor único.

**A defesa: nada.** O chefão de dez em dez níveis (`petdefense.simulate`), nos 9 bichinhos vivos e nos 12 lugares de chefão (108
pares), o primeiro nível de chefão que ele não passa sozinho: com a garra, +1,6 nível na média (22 subiram um a três chefões, 13
desceram, 73 iguais). O muro comum (os níveis sem chefão), nos mesmos pares: +0,9 nível (45 subiram, 19 desceram, 44 iguais; o
desvio, 4,9 níveis). O chefão anda com a defesa inteira (a diferença, +0,7 nível, é menor que o ruído), e a defesa muda menos de
0,3% do muro, como o documento da garra mediu. A vida do chefão do caminho fica.

**A Reunião** já tinha voltado (a vida dos irmãos, acima). Com os bichinhos de hoje, a terça refeita dá 97,7% da noite (o limite é
de 94 a 103,8%).

## A cabeça nova da Rainha e o fim pela resposta (12/12/2026, as medidas)

**O fim pela resposta em todo contexto.** Quatro momentos acabavam pela resposta (o Kraken, o Golem, o Escorpião e o Ent); os
oito outros, só no tempo. A cabeça nova pede que todos acabem, e o dono não quer nada exclusivo de um contexto: o fim vale no
evento, no covil, na Reunião e na Rainha. O número de cada um foi escolhido para mexer pouco no evento e na Reunião (a Ave com
três raios deixava a Reunião 14% mais fácil; com oito, 6%; o Dragão com dois sopros, a Reunião +4%, com três, +0,5%). O dano
do trio da régua, depois ÷ antes (8 sementes; a Reunião e a fúria, a sala de seis com as mesmas 8):

| Chefão | Evento | Reunião | Fúria | Salas da semana (`semana`) |
|---|---|---|---|---|
| Ave-trovão | 1,073 | 1,062 | 1,079 | 100,4 → 100,7 |
| Dragão | 1,026 | 1,005 | 0,951 | 99,7 → 100,1 |
| Grifo | 1,011 | 1,053 | 1,042 | 99,2 → 99,2 |
| Devorador | 1,016 | 1,050 | 1,000 | 99,9 → 99,4 |
| Mamute | 1,000 | 1,008 | 0,970 | 100,1 → 100,1 |
| Ent | 1,000 | 1,050 | 1,000 | 100,1 → 100,1 |
| Golem | 1,000 | 1,044 | 1,000 | 99,9 → 99,9 |
| Kraken | 1,000 | 0,963 | 1,000 | 100,1 → 100,1 |
| Sapo-rei | 1,000 | 0,963 | 1,000 | 99,8 → 99,8 |
| Escorpião | 1,000 | 0,994 | 1,000 | 100,0 → 100,0 |
| Gosmatriz, Sombra | 1,000 | 1,009 e 1,000 | 1,000 | sem mudança |

Os do grupo e do elemento mudam na Reunião só pelo irmão de outro papel da sala da régua. A terça de 08/12 refeita: 98,3% →
97,2% da noite de verdade (a faixa da trava, 94 a 103,8). 129 de 129 alvos, antes e depois.

**A Rainha da terça** (`scripts/bichinho_rainha_cabecas.py`): a sala de 08/12 (os sete bichinhos, com o `gain` de cada um)
contra as cabeças daquela noite, a Gosmatriz, o Devorador e o Mamute, na conta do jogo, 3 sementes. Nem a de antes nem a nova
cai em três horas com essa sala:

| Jeito | A vida no fim das 3 h |
|---|---|
| a de antes (imune 20 min por fase) | 26% |
| a nova, com a resposta na sala | 25% (cada cabeça abre em segundos) |
| a nova, presa os 20 min (a mesma sala, sem resposta possível) | 43% |
| a nova, sem quem responde (sem o #72, o #105 e o #163, os do arcano, na Gosmatriz) | 95% |

Cada cabeça sozinha, os minutos até ela perder o terço dela (a mesma sala, 3 sementes):

| A cabeça | A resposta | Antes | Nova, com a resposta | Nova, presa 20 min | Nova, sem quem responde |
|---|---|---|---|---|---|
| Dragão | tanque | 43 | 35 | 43 | 67 |
| Ave-trovão | tanque | 36 | 35 | 45 | 73 |
| Sapo-rei | tanque | 62 | 53 | 63 | 120 |
| Grifo | golpe | 33 | 32 | 41 | 60 |
| Devorador | golpe | 38 | 38 | 48 | 68 |
| Mamute | elemento | 48 | 47 | 49 | 50 |
| Escorpião | elemento | 51 | 42 | 62 | 82 |
| Ent | elemento | 50 | 42 | 54 | 115 |
| Kraken | grupo | 62 | 60 | 67 | 72 |
| Golem | grupo | 38 | 38 | 42 | 67 |
| Sombra | arcano | 47 | 47 | 51 | mais de 180 |
| Gosmatriz | arcano | 132 | 132 | 145 | mais de 180 |

"Sem quem responde" tira também o dano de quem sai (no arcano, as três contas mais fortes): o preço da resposta sozinho é a
coluna "presa 20 min". Com a resposta, a nova é de 0 a 9 minutos por terço mais rápida que a de antes (a imunidade some em
segundos); presa, de 0 a 11 minutos mais lenta. Se a versão com a resposta pode ficar assim é do dono (o ponto de
melhoria 4).

## O pacote 1 do motor único nos chefões (15/12/2026)

O dono aprovou em 14/12/2026 ("Ok"): o bichinho contra o chefão passa a seguir a regra da arena, e a vida de cada chefão sobe ou
desce para manter o tempo de queda de antes (o dono, 11/12: "ok na subida da vida se for pra compensar a dificuldade e manter como
tava, o mesmo vale pra todo lugar"). São seis regras dos bichinhos, iguais para os doze (`docs/bichinho-motor-unico.md`, os itens
11, 12, 14, 15, 16 e 24): o crítico pelas faixas da arena e o que atravessa (a Lança, o lendário), a guarda sem o teto de 0,6, o
segundo elemento na roda, o acerto da arena (`petarena.aim`), a sorte no dano do golpe e o poder no lugar do golpe que acertou.

**A matriz da identidade:** nenhuma peça de nenhum chefão sai de nenhum contexto. Uma peça muda de número, para o jeito ficar: a
carapaça do Escorpião (1.200 e 0,75 → 1.400 e 0,72), porque com o poder no lugar do golpe o tanque bate menos golpes miúdos, e a
carapaça passava a segurar o tanque igual ao golpe e a ser anti-golpe (`ga:defesa` 19 com 16 sementes, o alvo é até 18). Mais
casca e menos guarda: 16,6, e o golpe ÷ arcano 1,28 (era 1,25).

**A guarda do jeito** (o golpe ÷ arcano de cada build sozinha, a régua com 256 sementes no evento e 128 na Reunião, o banco
parado; antes → depois): o arcano não cai abaixo de nenhum alvo dele (tira de 0,84 a 1,03 vez o de antes), o golpe tira de 0,92
a 0,98 (o poder no lugar dele). Os frágeis sobem (o Grifo 2,83 → 3,08, o Devorador 3,05 → 3,27, o Dragão 2,34 → 2,53, a Ave 3,01
→ 3,18), os anti-golpe descem um pouco (o Kraken 0,48 → 0,45, a Sombra 0,44 → 0,41, a Gosmatriz 0,38 → 0,39), os equilibrados
descem (o Sapo-rei 0,80 → 0,73, o Ent 0,91 → 0,84; o piso é 0,70) e os tanques ficam perto (o Mamute 0,87 → 0,82, o Golem 0,75
→ 0,70, o Escorpião 1,25 → 1,28). Na Reunião, o mesmo desenho.

**A escala** (o "antes" é a `main` de 14/12, 9332864; o banco e o relógio parados, as mesmas entradas):

| Contexto | O que o pacote faz (com a vida de antes) | A vida nova | Depois |
|---|---|---|---|
| Evento | as salas de verdade de 07 a 11/12 (64 sementes): o tempo de queda de 0,967 (o Kraken) a 1,030 vez (o Grifo) | `petdefense.EVENT_HP_K`: a Gosmatriz 1,126 → 1,119, o Dragão 1,061 → 1,056, o Kraken 1,070 → 1,106, o Ent 1,062 → 1,083, a Ave 1,065 → 1,059, a Sombra 1,102 → 1,129, o Sapo-rei 1,067 → 1,084, o Mamute 1,064 → 1,084, o Escorpião 1,065 → 1,083, o Grifo 1,068 → 1,037, o Devorador 1,058 → 1,050, o Golem 1,079 → 1,095 | o "como tava" (`semana`, com o fator do pacote nas salas sem a garra, `MOTOR_SEMANA`): desvio de 0,01 a 2,2 (o limite é 5) |
| Covil | no mesmo grau de antes (a beira de cada um, 72 pares), a solta em 0,904 vez as rodadas (a mediana), com o 2a junto (a força do covil sai do lutador da defesa) | `petreunion.LAIR_DPS` 26,4 → 29,2 | a mediana 1,000 (os quartis 0,93 e 1,10, pelo 2a) |
| Reunião | a terça de 08/12 refeita (a conta fracionária) de 90,5% para 85,8% da noite, quase toda pelo #163 (a Lança de 60% atravessa a guarda do Mamute e da Gosmatriz) | `petreunion.HP_UNIT` 7.400.000 → 7.810.000 | 90,4% (era 90,5%) |
| Rainha | cada cabeça de 0,968 (a Gosmatriz) a 1,037 vez (o Grifo), a sala de 08/12 com 24 sementes; o painel, as três contas mais fortes, 3,32 h → 3,31 h | `petlair.QUEEN_HEAD_MIN` (os minutos de antes vezes o que o pacote muda); `QUEEN_POINTS` fica (0,4%, dentro de 1%) | a Rainha da noite de 08/12 inteira, 2,48 h → 2,48 h |

O cerco do evento (`petdefense.simulate` com `siege`, o lutador da defesa) não entra na luta de hoje: desde 07/12 o chefão de evento
nasce sincronizado e luta a luta solta (nos 400 últimos rounds de chefão ao vivo, todos são a solta; um evento só ficou sem
sincronizar desde 07/12). O 2a pesa no covil, pela força e pela beira, e a vida do grau compensa os dois.

**A régua:** a faixa da dificuldade do evento ganha o fator do pacote no trio (`MOTOR_K`, como o `GARRA_K` da garra: de 0,880 no
Devorador a 1,076 na Gosmatriz, com o corpo de antes de cada chefão); a `semana` compara com as salas de antes da garra e do
pacote; a terça e a Rainha refeitas completam a ficha guardada em 08/12 pela de hoje no que o pacote mudou (o crítico no teto vira
o das faixas; o que atravessa vem da de hoje).

**Fora do pacote, para o dono:**
- **O efeito do elemento no poder contra chefão** (o item 13), guardado no branch local `pacote1-efeito`: a terça refeita cai de
  85,8% para 62,3% da noite, quase toda pelo tropeço da arena (o preso além do máximo vira lentidão e +50% de dano, e o cipó do #163,
  com os efeitos esticados 4,8 vezes, o deixa quase o tempo todo; sem o tropeço, 65,5%). O trio do Golem sobe 43% (a casca
  rachada). Seis alvos caem, um do jeito: o escuro da Sombra deixa de pesar mais que a guarda dela (33,5 contra 37,9). Decidir: o
  tropeço vale no gigante? a guarda da Sombra desce?
- **O golpe que erra enche a garra** (a outra metade do item 24; na arena e no cerco ele enche): o arcano passa a tirar de 1,00 a
  1,25 vez, e os equilibrados saem do jeito (o golpe ÷ arcano do Sapo-rei 0,61 e o do Ent 0,67; o piso é 0,70).

## A v2 dos talentos nos chefões (21/12/2026)

O dono ligou a v2 no jogo publicado (21/12/2026, `petskills.PUBLISHED`): a árvore nova (as faixas pessoais, as fusões, as
pedras-chave, a trava do grau III, a garra da v2) e as nove habilidades, que saem também na defesa e nos chefões pelo motor único
(`petskills.FIELDS`, `petfighter._skill`). É uma regra dos bichinhos, igual para os doze, como a garra e o pacote 1. Com ela
ligada, o teste dos alvos quebrou na praia: o trio do Kraken no evento tirava 6.924 (o limite, 5.800).

**Por quê (a medida, `petskills.disable` para o antes, as mesmas sementes).** Não é a habilidade: os bichinhos da régua
(`BUILD_KITS`, seis graus) não chegam aos `petskills.NEED` (10) pontos no galho, e nenhuma habilidade sai na conferência. É o
arcano, em todos os doze. O Kraken, cada build sozinha e o trio, 8 sementes:

| | o tanque | o golpe | o arcano | golpe ÷ arcano | o trio |
|---|---|---|---|---|---|
| sem a v2 | 271 | 1.214 | 2.761 | 0,44 | 4.927 |
| só as faixas | 271 | 1.174 | 2.761 | 0,43 | 4.854 |
| só as fusões (o Canalizar com o Brilho dentro) | 271 | 1.150 | 3.616 | 0,32 | 5.938 |
| só a peça das habilidades (a rede com o sentido da ocasião sorteia outro jeito em cada bichinho) | 278 | 1.146 | 3.416 | 0,34 | 5.764 |
| só a garra da v2 | 271 | 1.214 | 2.750 | 0,44 | 4.911 |
| a v2 inteira | 278 | 1.049 | 4.391 | 0,24 | 6.924 |

Com a árvore de verdade no nível 60 (`arena_balance.tree_kit` sem a v2, `petskills.tree_kit` com ela; aí o tanque leva a
Investida, o golpe a Fúria e o arcano o Leque), o mesmo desenho: o trio 1.628 → 2.408 (×1,48), a razão 0,83 → 0,45.

O trio de cada chefão, com a v2 ÷ sem ela (256 sementes; o `V2_K` dos alvos): a Gosmatriz 1,482, o Golem 1,486, o Kraken 1,396,
o Ent 1,370, o Mamute 1,357, a Sombra 1,320, o Sapo-rei 1,301, o Escorpião 1,220, a Ave 1,197, o Devorador 1,187, o Dragão 1,146
e o Grifo 1,126. Sobe mais quem o poder vence e menos o frágil, que se vence pelo golpe.

**As habilidades contra o jeito do Kraken** (postas à mão na ficha da régua, 8 sementes, a tinta ligada e desligada). O Tiro
certeiro não erra, nem na tinta; a Fúria conta o golpe que erra na tinta para a sequência. Mesmo assim a tinta segue pegando o
golpe, e mais: o `ga:lore` vai de 39,4 a 41,4 com a Fúria e 42,6 com o Tiro (o alvo é 20), porque elas pesam no golpe, e a tinta
tira o golpe. A Investida soma 7% ao trio e não mexe na tinta (39,4).

**A escolha: a escala, e não o jeito** (o (b) do pedido). A identidade do Kraken não fura: a razão 0,44 → 0,24 (até 0,80), a
tinta +41 → +39 (20 ou mais, e acima da guarda), a Reunião +25 → +38 e a fúria +41 → +51. O que sobra é força geral dos
bichinhos. A faixa da dificuldade ganha o fator da v2 (`V2_K` em `scripts/bichinho_chefoes_alvos.py`, como o `GARRA_K` e o
`MOTOR_K`), e o Kraken volta a 12 de 12: 6.924 entre 5.985 e 8.097. Com 16 sementes, 12 de 12 também (6.846); o alvo da fúria fica
perto da beira (51,8 contra 49,9: a Reunião subiu de +25 para +40, e a fúria já cobria a luta inteira de tinta).

**A conferência inteira** (8 sementes; o banco de produção só para ler): sem a v2, **149 de 153** (as quatro falhas de antes: a
terça refeita abaixo de 94 nos três irmãos de 08/12, 91,5, e o roubo do Devorador, 0,57). Com a v2 e sem o `V2_K`, **128 de
153**; com o `V2_K`, **137 de 153**. As dezesseis que ficam são do dono (abaixo): treze do jeito, no evento e na Reunião, e a
terça.

| Chefão | O alvo que cai com a v2 | Sem a v2 → com a v2 | O limite |
|---|---|---|---|
| Sapo-rei | o equilibrado: o arcano não dispara na frente (`razao`) | → 0,37 | 0,70 ou mais |
| Ent | o mesmo (`razao`); a seiva se refaz na Reunião (`perde:papel:golpe`) | → 0,45; → 5,7 | 0,70; 8 |
| Escorpião | o tanque, golpe e arcano perto (`razao`); a carapaça não é anti-golpe (`ga:defesa`); o ferrão no que cola (`ga:lore`); o ferrão não pede o tanque (`sem_tanque:lore`) | → 0,60; → 22,6; → 2,5; → 58,5 | 0,80; até 18; 5; até 46 |
| Golem | o tanque: o golpe não some (`razao`) | → 0,31 | 0,50 |
| Grifo | o golpe vale bem mais (`razao`, evento e Reunião) | → 1,62; → 1,24 | 1,80; 1,30 |
| Dragão | o golpe vale bem mais (`razao`); o fogo triplo e o sopro pedem o tanque (`sem_tanque`) | → 1,33; → 54 e 72 | 1,80; 80,5 e 93 |
| Gosmatriz, Mamute, Devorador | a terça de 08/12 refeita (`noite`) | 91,5% → 84,7% | 94% ou mais |

Os treze do jeito não são de um chefão: o arcano da v2 passa na frente em todos (a guarda do jeito, "no frágil, o golpe vale
mais"; "no tanque, o golpe não some"). Afrouxar o alvo de seis chefões seria mudar o jeito deles por uma regra dos bichinhos. O
lugar certo é o arcano da v2 contra o chefão (o `bichinho-design`, um campo do perfil `chefoes` do `petfighter` ou a fusão do
Canalizar), e o dono decide. E a terça refeita cai de 91,5% para 84,7% da noite: a trava do dono ("a tensão de não passar [...]
deve se manter") pede a vida da Reunião (`HP_UNIT`) de volta, como no pacote 1.

**A observar: a Investida atordoa o chefão** (o dono aceitou, 21/12/2026). Ele fica parado (não anda, não bate, e o golpe da lore
e a cura esperam) até 1 s por salto, com o teto e o retorno decrescente da arena. Com o tanque levando a Investida no trio do
evento (32 sementes, a rodada de 100 s): de 4,0 s (a Gosmatriz) a 6,9 s (o Grifo, o Devorador e a Sombra) por rodada, e o trio
de 0,955 a 1,057 vez o sem ela. O que vigiar em cada um está na ficha dele.

| Chefão | Parado por rodada | O trio |
|---|---|---|
| Gosmatriz | 4,0 s | ×0,955 |
| Golem | 4,6 s | ×0,971 |
| Escorpião | 4,9 s | ×1,009 |
| Sapo-rei | 5,0 s | ×0,974 |
| Ent | 5,0 s | ×1,003 |
| Kraken | 5,6 s | ×1,049 |
| Mamute | 5,7 s | ×1,003 |
| Ave | 6,0 s | ×1,024 |
| Dragão | 6,6 s | ×1,057 |
| Grifo | 6,9 s | ×1,038 |
| Devorador | 6,9 s | ×1,041 |
| Sombra | 6,9 s | ×1,030 |

## A régua dos alvos com a árvore v2, nos níveis 60, 120 e 400 (21/12/2026)

O dono (21/12/2026): "refazer a régua, mas precisa cobrir o nível 400 também, que é onde estamos medindo o nível na arena, e
precisa pôr nos checks da pipeline". E: "se formos mexer, vamos mexer nos chefões, mas o golpe de alvo único tem permissão de
ser mais forte contra os chefes, se for um tradeoff de sofrer mais no PvP e na defesa". A Fúria não muda.

**O que a régua mede agora.** O bichinho da árvore de talentos de verdade (`petskills.tree_kit`) nos níveis 60, 120 e 400
(`H.LEVELS`), com os itens da faixa da régua da arena (`arena_balance.TREE_LEVELS`: 280 épicos, 900 épicos, 1.960 lendários),
nos contextos de sempre (o evento nivelado, a Reunião e a fúria). O kit de seis talentos do nível 60 (`BUILD_KITS`, a regra de
antes da árvore) não é nenhum bichinho da v2: ele fica para os testes de cada mecanismo e para comparar com o antes
(`--niveis antes`, `alvos(chave, None)`). Três ajustes da régua, nenhum do jogo:

- **O tanque da régua provoca desde o 60** (`TANK_ORDER`: a Provocação logo depois da Casca). A ordem da árvore da régua da arena
  (`petskills.ORDER`) só leva a Provocação no 400, e o jeito de vários chefões é "a favor de quem provoca" (o fogo triplo do
  Dragão, a língua do Sapo-rei, a resposta do tanque no momento). Sem ninguém que provoque, o Dragão caía em quatro alvos no 60
  e no 120, e o Sapo-rei em dois.
- **A escala do nível na razão** (`razao_n`: a razão golpe ÷ arcano em vezes a do chefão do meio do nível, `RAZAO_NIVEL`). Com a
  árvore de verdade, o golpe vale mais contra um alvo só a cada nível: o chefão do meio dá 1,22 no 60, 1,43 no 120 e 5,37 no
  400 (sem a Fúria, 0,88 · 0,97 · 2,91). A ordem dos doze é a mesma com e sem a Fúria, nos três níveis: ela sobe o golpe em
  todos por igual. Os limites da razão de antes (escritos para o kit do 60, onde o meio dava 0,8) seguem valendo onde o jeito os
  cumpre, e a `razao_n` guarda a posição do chefão na escala onde a razão fura pela escala.
- **A faixa da dificuldade em cada nível** (`DANO_NIVEL`, o trio do evento com 64 sementes, com os chefões que passavam a faixa de
  08/12 com os fatores dos bichinhos). De 0,85 a 1,15 vez, em cada nível. A cabeça da Rainha, a terça, a manhã e a semana entram
  uma vez, no 400 (as três últimas são de bichinhos de verdade).

**As exceções.** O alvo que não vale num nível leva a exceção daquele nível (`Excecao`), com o porquê e a medida de quando entrou
(16 sementes). Ela passa no teste, mas só até a folga (20% da medida, ou 3 pontos; 0,15 na razão): a mudança que piora o alvo
ainda aparece. Dois tipos:

- **≈ a Fúria e o aceito pelo dono** (16 registradas, 14 em uso com 8 sementes; desde 21/12/2026, quatro delas são `aceito`, o que o
  dono aceitou como está: a razão do Kraken e da Sombra no 400 e o "furioso" do Kraken no 60 e no 120; o "furioso" do Kraken no 400 saiu em 21/12/2026, quando todo erro passou a quebrar a sequência): o alvo passa sem a Fúria do golpe (`SKILLS["furia"]["hits"]` impossível, as mesmas sementes) e fura com
  ela. É a exceção que o dono aceitou.
- **○ aberto** (28 registradas e em uso com 8 sementes): o alvo fura no bichinho de verdade naquele nível, e não é pela Fúria (ou não só). Ficam com o dono, na lista
  abaixo; o teste guarda que não pioram.

**Os doze nos três níveis** (`--conferir`, 8 sementes; os sinais: ✓ passa, ≈ a Fúria, ○ aberto):

| Chefão | O jeito | Nível 60 | Nível 120 | Nível 400 |
|---|---|---|---|---|
| Kraken | contra o golpe, a favor do poder (a tinta) | 9 de 10 · 1 ○ | 9 de 10 · 1 ○ | 11 de 13 · 1 ≈ · 1 ○ |
| Gosmatriz | contra o alvo único, a favor da área (a ninhada) | 7 de 9 · 1 ≈ · 1 ○ | 8 de 9 · 1 ○ | 11 de 14 · 2 ○ (e a terça) |
| Sapo-rei | contra quem luta sem tanque (a língua) | 10 de 10 | 9 de 10 · 1 ≈ | 12 de 13 · 1 ○ |
| Ent | contra o dano lento, a favor da Brasa (a seiva) | 11 de 11 | 9 de 11 · 1 ≈ · 1 ○ | 12 de 14 · 2 ○ |
| Sombra | contra o golpe, a favor do poder (o escuro) | 9 de 10 · 1 ○ | 9 de 10 · 1 ≈ | 13 de 16 · 1 ≈ · 1 ○ · a semana |
| Devorador | o glass cannon, contra quem se segura (a boca) | 5 de 5 | 5 de 5 | 17 de 18 (a terça) |
| Grifo | contra o arcano, a favor do golpe (o vento) | 7 de 8 · 1 ≈ | 7 de 8 · 1 ≈ | 9 de 11 · 2 ○ |
| Ave | contra o frágil, a favor da vida (o raio) | 8 de 9 · 1 ○ | 9 de 9 | 10 de 12 · 2 ○ |
| Dragão | contra quem luta sem tanque, com dano (o fogo) | 8 de 8 | 8 de 8 | 11 de 11 |
| Mamute | contra o ritmo, a favor do elemento (a Nevasca) | 8 de 9 · 1 ○ | 8 de 9 · 1 ○ | 13 de 14 (a terça) |
| Escorpião | contra o golpe miúdo, a favor do forte (a carapaça) | 9 de 9 | 9 de 9 | 10 de 12 · 2 ○ |
| Golem | contra quem bate sozinho, a favor do grupo (a casca) | 4 de 9 · 4 ≈ · 1 ○ | 6 de 9 · 1 ≈ · 2 ○ | 8 de 12 · 1 ≈ · 3 ○ |

No total, **370 de 374** com as exceções (327 passam, 15 pela Fúria, 28 abertos); desde que todo erro quebra a sequência da Fúria
(21/12/2026), **370 de 374** (328 passam, 14 pela Fúria, 28 abertos; a seção "Todo erro quebra a sequência"). As que não passam ficam fora do teste: a terça
de 08/12 refeita nos três irmãos daquela noite (91,5%, abaixo de 94: a mesma de antes da v2, desde 15/12) e, desde o ganho por
fase da main, a semana da Sombra (o desvio 5,4 contra 5: as salas de verdade, com os bichinhos do banco). O teste dos alvos passa
nos três níveis.

**O ganho por fase da main** (`pet.LEVEL_STAGE_GAIN`, 21/12/2026: metade do 200 ao 399, um décimo do 400 em diante) entrou na régua
pelo `arena_balance.make`: o bichinho do 400 tem 313 de base em cada força (eram 414), e a parte da build pesa mais. O 60 e o 120
não mudam. Confirmado com o ganho de antes no `make`: as medidas voltam às de antes, número por número. No 400, quatro alvos
saíram do lugar: a fúria do Kraken (33,4 → 29,4, na beira; sem a Fúria passa: ≈), o ferrão do Escorpião (−1,9 → −13,2, ○), os
combos do Golem (8,6 → 6,5, e sem a Fúria 15,6 → 13,6: passou de ≈ a ○; a Casca de pedra 6,6 → 4,6, na beira com 8 sementes: ≈) e
as arrancadas do Grifo na Reunião (sem a Fúria, 10,3 → 5,6: passou de ≈ a ○). O fogo triplo do Dragão no 400 voltou a passar.

**As exceções da Fúria** (o alvo, o nível, com a Fúria → sem ela):

| Chefão | O alvo | Nível | Com → sem a Fúria |
|---|---|---|---|
| Kraken | o arcano vale mais que o golpe (≤ 0,80) | 400 | 1,66 → 0,93 (sem a v2, 0,90): o arcano e o golpe empatam, e a Fúria põe o golpe na frente. Na escala do nível ele segue o mais longe do golpe dos doze (`razao_n` 0,31). Desde que o erro na tinta quebra a sequência, 1,21 (`razao_n` 0,23). **Aceito pelo dono** (21/12/2026): o golpe é focado em chefe |
| Sombra | o arcano vale mais que o golpe (≤ 0,80) | 400 | 3,01 → 1,63 (desde que o golpe no escuro quebra a sequência, 2,72); sem a v2, 0,76. Metade é a Fúria, metade a árvore da v2 no 400: sem as habilidades, o arcano sozinho nela cai de 83.554 para 39.730, e nenhuma peça sozinha o devolve. Na escala, 0,56. **Aceito pelo dono** (21/12/2026): o golpe é focado em chefe |
| Sombra | na Reunião, o arcano segue à frente | 120 | 1,06 → 0,74 (desde que o golpe no escuro quebra a sequência, 0,87) |
| Gosmatriz | furiosa, as crias seguram mais o golpe | 60 | na beira (78,7 contra 78,2; sem a Fúria, 79,7 contra 77,7) |
| Grifo | o vento tira do arcano 8 pontos a mais | 60 | −7,9 → −14,7 (na Fúria o poder do golpe não sai: o vento não tem o que bloquear nele) |
| Grifo | as arrancadas derrubam na Reunião (≥ 10) | 60 · 120 | 7,9 → 10,5 · 8,0 → 9,4 (no 400, aberto desde o ganho por fase: 6,1 → 5,6) |
| Dragão | o fogo triplo em quem não provoca | 400 | 69,8 → 78,8 (o limite, 87,3 e 76,0) |
| Sapo-rei, Ent | o equilibrado: o golpe não dispara na frente (≤ 1,30) | 120 | 1,38 → 0,91 · 1,52 → 1,02 |
| Golem | os combos (a casca, a Casca de pedra, a Reunião) | 60 · 120 · 400 | na Fúria o poder do golpe não sai, e o combo pede dois poderes: a casca 7,2 → 8,5 e 3,8 → 8,3; a Casca de pedra 3,4 → 4,2 no 60 e 4,6 → 8,5 no 400; o grupo na Reunião 10,9 → 15,2 |

**Os pontos abertos** (não é a Fúria, ou não só; ficam com o dono):

| Causa | Chefão: o alvo (nível) | A medida |
|---|---|---|
| **A razão da Reunião com o Leque.** O Leque do arcano abre com os três irmãos ao alcance e põe 60% do poder em cada um: o irmão medido leva menos, os outros dois mais. O mecanismo segue (a tinta, o escuro e a ninhada contra o golpe na Reunião, +18 a +33) | Kraken (60, 120, 400), Sombra (60, 400), Gosmatriz (60, 120, 400): o arcano à frente na Reunião | o Kraken 1,43 · 1,15 · 2,19 (sem o Leque, 0,88 no 60); a Sombra 1,03 · 3,04 (sem o Leque, 0,70); a Gosmatriz 2,95 · 2,18 · 4,16, e sem a v2, com a árvore, já 1,67 · 2,42 · 1,79 |
| **A escala do 400 na razão.** No 400 o golpe vence os doze, com a Fúria e sem ela (o meio, 5,37; sem a Fúria, 2,91) | Gosmatriz, a área vale mais (400); Sapo-rei e Ent, o golpe não dispara (400) | a Gosmatriz 4,05 (sem a v2, 1,88; na escala, 0,76); o Sapo-rei 5,14 e o Ent 5,26 (na escala, 0,98 os dois) |
| **No 400 quem mais ameaça é o golpe** | Grifo: a arrancada pega mais o arcano (400) | +14,0 (sem a Fúria, +9,1): a arrancada vai no golpe, que tira 3,6 vezes o arcano dele. O jeito (contra quem mais bate) segue; o sinal da medida inverte, como já acontecia na Reunião (o ponto 7 do "O que pede atenção") |
| **O golpe do 400 bate de longe** (a Águia e o Atirador da árvore) | Escorpião: o ferrão no que cola (400); o ferrão não pede o tanque (400, na beira com 8 sementes) | −13,2 desde o ganho por fase (era −1,9; sem a Fúria, −7,1; o alvo, 5 ou mais); 27,0 contra 23,5 (com 16 sementes, passa) |
| **A amostra pequena** (a saída de cena sobre a Rede Neural v2, 22/12/2026) | Escorpião: o ferrão não pede o tanque (120, na beira com 8 sementes) | 58,5 contra 55,0 com 8 sementes; com 24, 49,5, e com 48, 47,2: passa |
| **O arcano da árvore baixa solta pouco poder** (a cada 4 golpes no 60 e 3 no 120; o kit de antes, a cada golpe): menos dois poderes juntos | Golem: o combo faz boa parte do dano (60, 120, 400), a Casca de pedra (120); a casca no 400 (o evento e a Reunião) | o combo 8,1 · 5,4 · 6,5 (sem a Fúria, 10,6 · 10,8 · 13,6; o alvo, 15); a Casca de pedra 1,2 (sem a Fúria, 3,6); a casca no 400, 1,9 e −1,4 (sem a Fúria, 4,1 e 4,8; o alvo, 8): o golpe do 400 atravessa a casca |
| **A fúria pesa menos com o bichinho de verdade** | Mamute: furioso, o gelo pesa mais (60, 120); Ent: furioso, cura mais (400); a seiva na Reunião (120) | o Mamute +3,1 e +5,6 (o alvo, +8); o Ent +1,1 (o alvo, +8), e a seiva 7,4 (o alvo, 8; sem a Fúria, 4,3) |
| **O raio da Ave e o tanque** | Ave: o raio poupa quem tem vida (400); na Reunião (60, 400) | no 400 o arcano não perde para o raio (com ele ligado, tira 33% a mais) e o tanque perde 3%; na Reunião, o tanque e o arcano perdem quase o mesmo. As quedas do raio seguem (+38 no 400) |

**O que fica igual nos três níveis** (o jeito de verdade, no bichinho da v2): o Kraken e a Sombra anti-golpe pelo poder (a tinta e o
escuro tiram do golpe +32 a +54 pontos a mais que do arcano, nos três níveis e na Reunião), a Gosmatriz pela ninhada (+23 a +57), o
Devorador inteiro (a boca contra o arcano, a fúria que derruba), o Dragão que pede o tanque, o Mamute e o Ent pelo elemento, o
Escorpião pela carapaça (o miúdo do tanque segura, o forte do golpe racha) e os quatro frágeis com o golpe bem na frente (a razão de
2,4 a 7,0). Os quatro frágeis ficam no meio da escala no 400 (`razao_n` de 1,03 a 1,31): no 400 o golpe já vence todos, e o glass
cannon se distingue pelo que derruba, não pela razão.

**A cabeça da Rainha no 60 e no 120.** Com a árvore de verdade, ela não abre nas formas cuja resposta é o arcano (a Gosmatriz e a
Sombra: quatro poderes na janela) nem nas do grupo (o Kraken e o Golem: dois combos): o arcano do 60 e do 120 solta o poder a cada 4 e 3 golpes. E a
régua da resposta (`responds`: o arcano é quem solta o poder a cada 2 golpes ou menos) não reconhece o arcano do 120. No 400, os doze passam (abre de 0,2 a 25,8 s, presa
sem a resposta em 100%). A régua confere a Rainha no 400; o 60 e o 120 são um ponto para o dono (a Rainha é a versão difícil: o
bichinho do 60 a enfrenta?).

**O evento nivelado no 400.** O nivelado iguala as forças e os itens (`petfighter.leveled`), não os talentos: o trio do 400 tira do
chefão de evento de 30 a 180 vezes o do 60 (o Kraken 2.058 → 106.764; o Dragão 27.329 → 834.655). É a regra do Level Sync de
sempre (o bichinho continua o mesmo); fica anotado porque a faixa da dificuldade agora é por nível.

**O tradeoff do golpe (a condição do dono para a Fúria).**

A condição do dono era: o golpe pode ser mais forte contra os chefões **se** sofrer mais no PvP e na defesa. A medida diz que,
para a Fúria, **o tradeoff não existe**:

- **Na arena** (`bichinho_equilibrio.py matriz --v2 --habilidades --niveis 400 --so-triangulo`, 16 lutas por par): o tanque vence o
  golpe em **69,3%** (±1,5), na meta. Mas é o Tiro certeiro e a Cambalhota que pagam: o tanque vence o golpe da Fúria em só 55% a
  62% (o Brado 55, a Investida 56, a Carapaça 62), e o da Cambalhota e o do Tiro em 70% a 80%. A Fúria é também a melhor habilidade
  do golpe contra o arcano (71% a 77%; o Tiro, 58% a 63%), e o golpe da maré com a Fúria é a segunda célula mais forte das 63 (69%
  contra todas). Sem a Fúria (a sequência impossível, as mesmas lutas), o tanque vence o golpe em 76,0%, e o da vaga da Fúria em
  76% a 80%; o golpe vence o arcano em 57,9% (com ela, 63,8%).
- **Na defesa** (`bichinho_identidade.py tempo --v2`, o 400, a média da maré, da brasa e da rocha): nas Dunas o golpe limpa a leva
  no mesmo tempo que o arcano (69 e 70 s no nível 900; 90 e 90 s no 1.900, passando em 67% das rodadas os dois), e o tanque é o
  mais lento (83 e 98 s). Com e sem a Fúria, os mesmos números em todos os lugares: na defesa as três builds matam igual (o
  dano sai do item; o contra da build na defesa espera a etapa 3 do motor único, `docs/bichinho-talentos-v2-identidade.md`).

Ou seja: quem escolhe a Fúria ganha o golpe ×2 contra os chefões **e** o melhor golpe da arena, e não paga na defesa. O dono
pediu, nesse caso, o ajuste nos chefões, e não na Fúria. A proposta (para o dono) está no ponto de melhoria 17. O protótipo da
opção recomendada, só no Kraken (o erro na tinta quebra a sequência da Fúria, como o erro de sempre já quebra; fora do commit):
a razão no evento fica 0,57 · 0,42 · **1,07** nos três níveis (com a Fúria de hoje, 0,66 · 0,70 · 1,66; sem a Fúria, 0,55 · 0,44
· 0,96). A Fúria quase some contra o Kraken, e o resto do 400 é a árvore (sem a v2, 0,90).

**Todo erro quebra a sequência** (21/12/2026, o dono: "as regras sempre devemos priorizar (quando possível) ser uniformes";
o ponto 17). Na luta solta (`petreunion.fight`), o golpe que erra na tinta do Kraken e o que passa por quem sumiu no escuro (a
Sombra e o Devorador) zeram a sequência da Fúria, como o erro de sempre; a Fúria aberta segue (o erro de sempre também não a
encerra), e o poder que sai no lugar do golpe acerta e conta. A defesa do lugar já zerava na tinta, e a arena não tem tinta nem
escuro: o triângulo no 400 (`bichinho_equilibrio.py matriz --v2 --habilidades --niveis 400 --so-triangulo`, o código da arena não
muda) fica o mesmo, o tanque vence o golpe em 70,7% (±1,5), o golpe o arcano em 63,3% (±2,0) e o arcano o tanque em 81,4%
(±1,7); a golpe/maré/Fúria segue entre as mais fortes (66% contra todas). O tradeoff do golpe na arena segue sem a Fúria pagar:
fica no ponto 17.

A conferência (8 sementes; antes → depois):

| Chefão | A medida | Nível 60 | Nível 120 | Nível 400 |
|---|---|---|---|---|
| Kraken | a razão no evento (≤ 0,80) | 0,69 → 0,54 | 0,71 → 0,42 | 1,66 → 1,21 (≈, sem a Fúria 0,93) |
| Kraken | a tinta tira do golpe (`ga:lore`, ≥ 20) | +34,7 → +41,0 | +31,5 → +47,2 | +56,2 → +64,3 |
| Kraken | a tinta na Reunião (`ga:lore`, ≥ 10) | +18,6 → +21,8 | +19,1 → +28,7 | +21,0 → +24,9 |
| Kraken | furioso, a tinta pega mais (a Reunião + 10) | 32,2 → 32,9 (o limite depois, 31,8) | 36,6 → 38,9 (o limite depois, 38,7) | 28,0 → 37,7 (o limite depois, 34,9): ≈ → ✓ |
| Kraken | o trio no evento (a faixa) | 2.108 → 1.984 (1.749 a 2.367) | 4.923 → 4.248 (4.059 a 5.491) | 105.580 → 92.658 (90.749 a 122.779) |
| Sombra | a razão no evento (≤ 0,80) | 0,62 → 0,47 | 0,75 → 0,56 | 3,00 → 2,71 (≈) |
| Sombra | o escuro tira do golpe (`ga:lore`, ≥ 20) | +39,6 → +54,6 | +47,9 → +61,8 | +40,2 → +45,6 |
| Sombra | o escuro na Reunião (`ga:lore`, ≥ 10) | +24,0 → +29,1 | +25,9 → +38,7 | +33,6 → +38,8 |
| Sombra | a razão na Reunião (≤ 0,80) | 1,03 → 0,93 (○) | 1,07 → 0,88 (≈) | 3,03 → 2,70 (○) |
| Sombra | o trio no evento (a faixa) | 3.857 → 3.788 (3.278 a 4.436) | 10.144 → 8.710 (8.084 a 10.938) | 248.367 → 216.478 (194.681 a 263.393) |
| Devorador | a razão no evento (≥ 1,8) | 4,27 → 3,75 | 3,78 → 3,63 | 6,76 → 6,55 |

O anti-golpe volta a ser do poder deles: a tinta e o escuro tiram do golpe de 5 a 16 pontos a mais, e a razão cai em todos os
níveis. **A vida não muda:** o trio do Kraken no 400 fica 2% acima do piso com 8 sementes (92.658 contra 90.749) e 4% com 16 e
32 (95.625 e 94.220); o da Sombra, 11%. O Devorador (o escuro de 1,5 s) quase não sente, e segue o glass cannon.

O que ficou na beira: **"furioso, a tinta pega o golpe ainda mais" no 60 e no 120.** A tinta da Reunião passou a pegar o golpe
muito mais (com 32 sementes, +15 → +24 no 60 e +22 → +32 no 120), e a fúria, que já cobria a luta de tinta, quase não mudou (33 e
37): a fúria segue acima da Reunião, mas por 9 e 6,6 pontos, e não por 10. Com 8 sementes passa; com 32, não (33,4 contra 34,1 e
38,5 contra 41,9). Ficou como ponto aberto nos dois níveis, com a medida de 32 sementes, e o dono o aceitou no mesmo dia (`aceito`, o
ponto 18): o jeito (furioso, mais tinta no golpe) segue. No 400, onde era a exceção da Fúria, passa (34,9 contra 33,0).

A sala de seis (o relatório da Reunião e da fúria, 8 sementes, o dano do trio, antes → depois): o Kraken 2.855 → 2.864, 8.368 →
6.356 e 143.615 → 125.925 na Reunião (60, 120, 400), e 2.260 → 2.303, 5.981 → 5.847 e 119.022 → 104.131 na fúria; a Sombra
3.397 → 2.744, 8.681 → 7.582 e 285.385 → 262.029 na Reunião, e 1.706 → 1.815, 5.786 → 4.277 e 190.022 → 164.387 na fúria. A
Reunião fica mais dura com quem leva a Fúria (de 0,74 a 1,06 vez), e não mais fácil (a trava do dono). A terça de 08/12 refeita
(os bichinhos de verdade daquela noite, sem a v2) não muda pela regra: as variações da `noite` e da `semana` entre uma rodada e
outra vêm do banco de produção, que anda.

**A esteira.** O check novo "🎯 O jeito de cada chefão (os alvos) nos níveis 60, 120 e 400" (`scripts/ci/reguas.py comparar
alvos`) mede a main de antes e o PR com 8 sementes e mostra, por chefão, o total de cada nível ("9 de 10 · 1 ○") e cada alvo com a
medida, o limite e o sinal; no PR, só as linhas que mudaram. Só informa, como as outras réguas; quem trava é o teste dos alvos
(`tests/test_chefoes_identidade.py`), que roda os doze nos três níveis em paralelo (uns 70 s com 16 núcleos).

## Sair de cena: quem some não apanha (21/12/2026)

O dono (21/12/2026): quando o chefão sai de cena de verdade, o bichinho não bate nele e a garra não sobe. Antes, no momento, o
golpe saía, enchia a garra e só o dano era zerado (o `block`). A regra é uma só, um campo no lugar de exceção por chefão:

- **`gone` no momento** (`petdefense.MOMENTS`): a Ave-trovão na Tempestade (lá no alto) e o Escorpião-rei enterrado. Quem acha
  (`pass`: quem vence a Brasa) segue batendo e contando os acertos que o arrancam. Na Ave, a resposta é o tanque que puxa os
  raios: não depende de bater, e ninguém bate nela.
- **`gone` no golpe da lore** (`petreunion.SKILLS`): o escuro do Devorador (1,5 s a cada 7 s).
- **Como fica na luta** (`petreunion.fight`, `gone`): ninguém bate nele, nem o poder, e o estouro de perto não o pega. O
  bichinho bate em outro alvo, se houver (a cria mais perto, o próximo irmão à vista na ordem dos papéis), ou fica pronto sem
  bater, como o `gap > reach`. Vale no evento, no covil, na Reunião, na Rainha e na luta ao vivo (todos são o `fight`). A reprise
  não mostra golpe no vazio: o golpe que não sai não vira tiro.
- **Ficam como estão, protegidos** (estão ali e apanham no bloqueio): a casca do Golem, a tinta do Kraken, o Apagão da Sombra, a
  ninhada da Gosmatriz, a fome do Devorador, o vento do Grifo, o Fôlego do Dragão, a Nevasca do Mamute, a língua do Sapo-rei e a
  raiz funda do Ent (a lore é a raiz cravada: ele está lá, e a raiz fecha a ferida).
- **O escuro da Sombra ficou protegido, à espera do dono.** Com ele de fora de cena também, a Sombra perde o jeito: o escuro
  deixa de ser contra o golpe (o poder também não a acha) e passa a pegar o arcano igual. Medido (`--conferir --so gruta`, com
  `SKILLS["some"]["gone"]`): 15 de 36 alvos (hoje 31 de 36). A razão do evento no 60 vai de 0,47 para 1,03 (o alvo é 0,80); o
  `ga:lore` de +55 para +5 (o alvo, 20); o arcano perde 38% no escuro (o alvo, até 10); o trio tira 0,77 do de hoje no 60 (o alvo, 0,85). A cabeça da Rainha na forma dela não abre mais (são 4 poderes do
  mesmo bichinho em 8 s, e ela fica no escuro mais da metade do tempo), e salas de verdade da semana não a derrubam. Ajustar o
  tempo do escuro não devolve o jeito: o que a faz anti-golpe é o poder achá-la no escuro.

| Chefão | Contexto | O dano nele (antes → depois) | Golpe ÷ arcano | A peça (golpe − arcano) |
|---|---|---|---|---|
| Ave-trovão | evento 60 / 120 / 400 | 0,96 / 0,98 / 0,96 | 4,17 → 4,23 · 3,39 → 3,40 · 5,74 → 5,71 | Tempestade −7 → −8 · −12 → −12 · −1 → 0 |
| Ave-trovão | Reunião 60 / 120 / 400 | 0,83 / 0,90 / 0,84 (a sala bate no irmão à vista) | 3,63 → 3,98 · 2,47 → 2,65 · 4,62 → 5,61 | +21 → +9 · 0 → −6 · +20 → 0 |
| Escorpião-rei | evento 60 / 120 / 400 | 1,06 / 0,98 / 1,04 | 1,57 → 1,66 · 1,46 → 1,59 · 5,59 → 5,56 | Enterrado +11 → +8 · +11 → +7 · −8 → −9 |
| Escorpião-rei | Reunião 60 / 120 / 400 | 0,76 / 0,72 / 0,84 (a sala bate no irmão à vista) | 2,18 → 1,93 · 1,61 → 1,46 · 3,92 → 3,19 | +6 → +13 · +5 → +10 · −12 → +7 |
| Devorador | evento 60 / 120 / 400 | 1,11 / 1,18 / 1,05 | 3,75 → 5,29 · 3,63 → 4,48 · 6,55 → 7,37 | escuro +14 → 0 · +1 → −9 · +10 → +1 |
| Devorador | Reunião 60 / 120 / 400 | 0,89 / 0,84 / 0,70 (a sala bate no irmão à vista) | 3,24 → 3,52 · 2,41 → 2,44 · 4,23 → 3,94 | +25 → +16 · +18 → +21 · +15 → +16 |

O relatório da régua (8 sementes). Na Reunião, o "dano nele" cai porque a sala passa a bater nos outros dois enquanto ele some;
a sala inteira (seis bichinhos, os três irmãos, 16 sementes) tira 0,83 a 0,91 do de antes no 60 e 0,82 a 0,93 no 400 (a
Ave 0,90 e 0,93, o Escorpião 0,83 e 0,86, o Devorador 0,91 e 0,82): o golpe que ia no vazio vai num irmão de casca (o Golem e o
Ent). A terça de 08/12 refeita: `noite` 88,6% → 87,5% (o alvo de 94% já falhava antes, com a v2 dos talentos). O Devorador no
evento fica um pouco mais fácil (1,05 a 1,18 vez o dano de antes, dentro da faixa da dificuldade
do alvo nos três níveis): ninguém bate no escuro, então o golpe que atravessava e
quebrava a sequência da Fúria deixou de existir, e o golpe sobe (a razão 3,75 → 5,29 no 60). A Sombra, o Kraken, o Golem, o
Ent e os outros não mudam (a mesma luta, semente por semente).

Os alvos (`--conferir`, os doze, 8 sementes): 370 de 374 antes e depois, com as mesmas quatro falhas de antes (a Gosmatriz e o
Mamute no 400, a terça e a semana da Sombra). Três alvos abertos (○) passaram a ✓: o tanque perde menos que o arcano para o raio
da Ave na Reunião (60 e 400) e o ferrão do Escorpião não pede o tanque (400).

**A matriz** (quem sai de cena × contexto): a Tempestade e o Enterrado chegam no evento, no covil, na Reunião (o momento de cada
irmão) e na Rainha (a cabeça presa); o escuro do Devorador chega no evento, no covil, na Reunião e na Rainha, e na defesa do
lugar o escuro de antes segue (lá o golpe já não acha quem some).

## Os pontos de melhoria

Em ordem de quanto apagam a identidade. Nenhum está decidido: cada um passa pelo `bichinho-design` (a escada e a medida) e
pelo dono antes de virar código.

1. ~~**A Reunião não leva o momento nem o ajuste próprio.**~~ Resolvido em 09/12/2026: o momento de cada irmão e o `BOSS_TUNE`
   valem em todo contexto (o dono: o mesmo chefão sozinho e no trio). Antes: no `petreunion.fight`, `MO` e `TUNE` só valiam com `event`. Na
   Reunião o Kraken perde a tinta grossa, o enrosco e a Nuvem de tinta; o Dragão perde o fogo triplo e o Fôlego de fogo; a
   Ave perde a Tempestade. Sobra a classe (a guarda) e o golpe da lore comum. É o caso do exemplo do dono.
2. **A fúria da Reunião potencializa o papel, não o tipo.** `FURY_HEAL`, `FURY_TANK` e `FURY_HIT` seguem o `ROLE_OF`. O
   Kraken furioso cura mais em vez de ficar mais anti-golpe; a Sombra furiosa bate mais em vez de sumir mais. O pedido do dono
   é o tipo dele potencializado.
3. **Papel e classe brigam em três chefões:** o Kraken (Curandeiro × anti-golpe), a Sombra (Golpe × anti-golpe) e, em parte,
   a Gosmatriz. Decidir, chefão a chefão, qual eixo é o "tipo" dele (ou se a fúria segue os dois).
4. **A Rainha não tem a versão difícil.** Em parte resolvido em 12/12/2026: a cabeça nova, presa no momento do filho até a
   resposta (a seção "A Rainha das Doze"). Falta medir, com uma sala de verdade que a derrube, se a versão com a resposta
   ficou fácil demais (ela abre em segundos e a imunidade some cedo: a sala de 08/12 tira de 0 a 9 minutos de cada terço).
   Antes: a forma luta igual à do evento (o mesmo momento, o mesmo ajuste); muda só o
   tamanho do golpe e a imunidade. Falta dizer, para cada filho, o que é "ele, difícil" (o momento mais longo ou mais
   frequente, o ajuste mais forte, o golpe da lore com mais alcance), sem inventar golpe novo.
   A ideia do dono (08/12/2026), para o segundo trabalho: a Reunião dos Filhos junto com o evento da Rainha. Primeiro se
   derrubam os três; depois, ela, com a personalidade deles nas três fases. Essa parte não pode repetir o que veio antes:
   precisa de um desafio que ainda não existe. Vem depois da unicidade.
5. **A Gosmatriz não é cabeça da Rainha.** `QUEEN_FORMS` só aceita quem tem elemento; a lore diz que cada um dos doze nasceu
   de uma cabeça dela, e a Geleia da Gosmatriz é uma das relíquias que a acordam.
6. **Golpes da lore repartidos em pares, com os mesmos números:** a tinta (Kraken e Sapo-rei), o sopro (Dragão e o ferrão
   do Escorpião), a arrancada (Ave e Grifo; o Grifo mais vezes), o escuro (Sombra e Devorador) e o pisão (Mamute e Golem).
   Fora do momento, o Sapo-rei é um Kraken fraco, o Devorador é uma Sombra frágil, o Mamute é um Golem menor e o Escorpião
   cospe o fogo do Dragão. Os que mais pedem a diferença: o Sapo-rei (a língua), o Escorpião (o ferrão de longe) e o
   Devorador (comer o poder).
   **Resolvido na luta solta em 11/12/2026:** cada um tem o golpe dele (a língua, o ferrão, o raio, a mordida no escuro, as
   pontas de gelo). Na defesa do caminho os pares seguem (o ponto 13).
7. **O jeito de andar contra a lore:** o Escorpião é Escudo e vai para a frente com alcance 10, e a lore diz que ele não
   chega perto. O Devorador tem a lore de casca dura e é frágil (já anotado em `bichinho-chefoes-luta.md`).
8. **Falta a medida da identidade na Reunião e na Rainha.** A tabela das builds acima é só do evento. Uma régua por chefão
   nos cinco contextos (a razão golpe ÷ arcano, as quedas do tanque, o que muda na fúria) faz cada ponto daqui ser conferido
   com número. Em parte resolvido em 08/12/2026: a régua mede a Reunião e a fúria, e cada chefão tem o alvo dele ("O alvo de
   cada um"); faltam a Rainha (a versão difícil) e a comida da Sombra e do Devorador na escala da sala da Reunião.
9. **O corpo da defesa não vai para a luta solta.** Voar (Ave, Grifo), nadar (Kraken), não queimar (Dragão, Escorpião) e
   fechar as feridas (Ent, Devorador) só existem no cerco do caminho. Na luta solta os bichinhos não deixam o chefão lento nem
   o queimam, então isso não tem onde aparecer. É o ponto mais fundo; anotar, e só mexer se o dono quiser.
10. **O "golpe que tira vida" ficou no cerco.** `BOSS_SHAPE` (num só ou a onda, por chefão, de 01/12/2026) não vale na luta
    solta: lá o golpe de sempre segue o papel (`KITS`). Sete chefões mudaram de forma sem ninguém decidir (o Sapo-rei, o Ent, o
    Mamute e o Escorpião eram de um alvo só e hoje batem em área; o Grifo, o Devorador e a Sombra eram de onda e hoje batem num
    só). E o cartão do chefão na página ainda descreve esse golpe (`petdefense.strike_text`): conferir se o texto ainda é
    verdade.
11. **A Sombra na sala pequena:** na medida, a sala de três (um forte e dois fracos) levou 18 h contra ela, e 45 min com seis.
    Conferir a comida (`EAT_SECS`) antes de qualquer mudança nela.
12. **As mecânicas da semana do covil por cima da identidade:** o Blindado num chefão frágil o faz tanque por uma semana. É de
    propósito (vale para todos), mas fica anotado para quem mexer: a semana é tempero, não pode virar o jeito dele.

13. **A defesa do caminho, numa passada só, depois dos doze** (o dono, 08/12/2026). Lá os chefões ainda repetem peças: a lama
    do Sapo-rei cega como a tinta do Kraken, o pisão é do Mamute e do Golem, o sopro do Dragão e do Escorpião, a arrancada
    da Ave e do Grifo, o escuro da Sombra e do Devorador. Mexer nela move o muro de quem joga: medir com `scripts/bichinho_muro.py`.

14. **A fúria da Sombra está no limite de verdade** (10/12/2026). "Furiosa, some mais" (a fúria pelo menos 5 acima da Reunião no
    `ga:lore`) vale uns +7 com 256 sementes, antes e depois da defesa fora da vida: os +15 de 09/12 eram a sorte das 8 sementes.
    Furiosa, ela já fica no escuro o tempo todo em que não come (o `fury` está no máximo), e a refeição à vista, que cresce com as
    quedas, é o que a mostra ao golpe. Três caminhos, para o dono: (a) deixar como está e aceitar que o alvo pode falhar por
    acaso numa mudança do motor; (b) o alvo medir o sumir na fúria pelo tempo no escuro, sem o ruído das quedas; (c) a fúria
    encurtar a refeição (furiosa, come mais depressa), uma regra nova que mexe na comida da manhã. A recomendação: (b), porque
    diz o mesmo jeito sem depender da sorte da sala, e (a) até o dono decidir. (A refeição mais curta em todo contexto foi medida
    em 10/12 e piora: o ponto 15.) **Resolvido em 10/12/2026:** o dono escolheu (b), com o ponto 15.

15. ~~**O ritmo dos golpes na Reunião e duas fúrias na beira**~~ **O dono escolheu (b) em 10/12/2026:** o ritmo entra, e os dois
    alvos medem o mecanismo (a Sombra, o tempo no escuro, `escuro`; a Gosmatriz, a parte do golpe que a cria segura, `crias`). O
    que estava em jogo (10/12/2026, o branch `reuniao-ritmo`). O conserto do
    ritmo (pronto e sem bater, o bichinho não guarda golpe; a arena e a defesa já têm) é a regra da sugestão #53 nos três motores.
    Na Reunião, ele deixa dois alvos de fúria abaixo do limite: a Sombra, "furiosa, some mais", de verdade (+3,8 contra +5, com
    256 sementes), e a Gosmatriz, "furiosa, as crias pesam mais no golpe", na amostra da conferência (de verdade passa por 0,02).
    Nenhum número delas devolve (o `fury` das duas e a refeição da Sombra foram medidos). O jeito das duas segue (a fúria some
    mais e solta mais crias); o que cai é o quanto isso aparece contra a Reunião, numa medida que as quedas embaralham. Para o
    dono: (a) o ritmo fica fora da Reunião, como hoje, e a Reunião segue soltando os golpes da caminhada; (b) o ritmo entra, e os
    dois alvos passam a medir o mecanismo, sem o ruído das quedas: a Sombra pelo tempo no escuro na fúria contra a Reunião (o ponto
    14, b), a Gosmatriz pelas crias que seguram o golpe na fúria contra a Reunião; (c) o ritmo entra, e o dono afrouxa os dois
    limites (a Sombra +3, a Gosmatriz −0,05). A recomendação: (b), porque o ritmo igual nos três motores é a regra que o dono
    aprovou, e os dois alvos dizem o mesmo jeito sem depender da sorte da sala.

16. ~~**O covil com a garra no ritmo do centro**~~ (11/12/2026). Resolvido no mesmo dia, pelo dono ("ok na subida da vida se for
    pra compensar a dificuldade e manter como tava, o mesmo vale pra todo lugar"): só o que a garra mudou, com as constantes do jogo
    e o cerco de sem a garra, a mediana das rodadas na beira cai 1,16 vez, e o `LAIR_DPS` vai de 22,8 a 26,4 ("A vida compensa a
    garra em todo lugar"). Fica aberta a defasagem antiga: a régua do covil, sem a garra, mede 14,0 contra os 22,8 do jogo (a
    calibragem de 07/12/2026 andou com os motores), e refazê-la é a etapa 5 do motor único (o covil inteiro,
    `docs/bichinho-motor-unico.md`).

17. ~~**A Fúria contra os chefões sem o tradeoff**~~ (21/12/2026, "A régua dos alvos com a árvore v2"). O dono aceitou o golpe mais
    forte contra os chefões se ele pagar no PvP e na defesa; a Fúria não paga (o tanque a vence em 55% a 62%, a Cambalhota e o
    Tiro em 70% a 80%; na defesa as três builds matam igual). A Fúria não muda: o ajuste é nos chefões. As opções, para o dono:
    (a) **os anti-golpe quebram a sequência pelo poder deles** (recontextualizar: a tinta do Kraken e o escuro da Sombra já tiram o
    golpe; o erro na tinta passa a quebrar a sequência da Fúria, como o erro de sempre já quebra, e sumir no escuro encerra a
    Fúria, como trocar de alvo). No protótipo do Kraken, a razão no evento vai a 0,57 · 0,42 · 1,07 (hoje 0,66 · 0,70 · 1,66):
    a Fúria quase some contra ele, e o anti-golpe volta a ser do poder dele. No check `alvos` da esteira (o protótipo contra o
    commit, 8 sementes), 33 números do Kraken mudam: a tinta tira do golpe +40 · +46 · +66 (hoje +35 · +31 · +55), e ele fica mais
    duro, o trio do 400 a 90.030 (o piso da faixa, 90.749): a vida dele compensa (a escala, não o jeito), e o "furioso, a tinta pega
    o golpe ainda mais" do 120 fica na beira (38,5 contra 39,3) e se confere com 16 sementes. A Sombra não foi medida. (b) **o momento de cada
    chefão quebra a sequência** (a resposta do momento é de outro, e todo chefão interrompe o golpe na janela dele): vale para os
    doze, uma regra só, e tira a Fúria também de quem não é anti-golpe. (c) **aceitar sem o tradeoff** e registrar. A
    recomendação: (a), porque é o jeito dos dois (o poder deles contra o golpe) contra a habilidade que fura o jeito, sem mexer
    nos outros dez, e reaproveita a regra do erro que já existe. Fica a medir: a Sombra, a Reunião e a terça.
    **Resolvido em 21/12/2026, pelo dono, com uma regra só** ("as regras sempre devemos priorizar (quando possível) ser
    uniformes"): **todo erro quebra a sequência da Fúria, de onde vier.** É o (a) sem regra por chefão: o golpe que erra na tinta
    (do Kraken, a única tinta que deixava o golpe errado contar) e o golpe que passa por quem sumiu no escuro (a Sombra e o
    Devorador) zeram a contagem como o erro de sempre, e a Fúria já aberta segue, como segue no erro de sempre (só trocar de alvo
    ou acabar a garra a encerram). O poder que sai no lugar do golpe acerta e conta. Só a luta solta mudou
    (`petreunion.fight`: o evento, o covil, a Reunião e a Rainha); a defesa do lugar já zerava na tinta e não ataca o monstrinho
    sumido, e a arena não tem tinta nem escuro. A medida está em "A régua dos alvos com a árvore v2" ("Todo erro quebra a
    sequência").
    **As decisões do dono sobre o que ficou (21/12/2026):**
    - **O 400 aceito** ("1 ok"): a Fúria ainda pesa no Kraken (a razão 1,21) e na Sombra (2,71) no 400. As duas exceções deixam de
      ser "da Fúria" e passam a "aceito pelo dono: o golpe é focado em chefe" (`aceito` em `scripts/bichinho_chefoes_alvos.py`).
    - **A arena aceita, com uma guarda** ("2 ok se o tanque segue vencendo… qualquer coisa colocamos alguma habilidade semelhante
      à tinta no tanque"). A medida de hoje (`bichinho_equilibrio.py matriz --v2 --habilidades --niveis 400 --so-triangulo`, 16
      lutas por par): o tanque vence o golpe em **70,7%** (±1,5; a meta, 65% a 80%), e o golpe com a Fúria em **59%** (o Brado
      55%, a Carapaça 64%, a Investida 58%; o da Cambalhota em 77% a 82% e o do Tiro em 72% a 78%). O tanque segue vencendo, e a
      Fúria é o golpe que mais o aperta. **A guarda:** se o tanque contra o golpe cair abaixo de 65% no 400, a saída anotada é dar
      ao tanque uma habilidade parecida com a tinta, que faça o golpe errar (e o erro quebra a Fúria). Não está feita: só se a
      guarda furar, e com o dono.

18. **Os pontos abertos da régua da árvore v2** (21/12/2026, a lista na seção). Vinte e seis alvos que o bichinho de verdade não
    cumpre num nível, e não pela Fúria. Uns são da medida e pedem um alvo reescrito, o que é do dono (mudar um alvo é mudar o
    jeito): (a) a razão da Reunião com o Leque (o arcano espalha o poder nos três irmãos; o mecanismo, a tinta, o escuro e a
    ninhada, segue contra o golpe): medir a Reunião pelo mecanismo, ou pela razão do que a build tira dos três; (b) a razão no 400
    dos equilibrados e da Gosmatriz pela escala do nível (a `razao_n`, que eles cumprem); (c) a arrancada do Grifo no 400 vai em
    quem mais ameaça, que é o golpe (o sinal do alvo, contra o golpe no 400). Os outros são do jogo, para a vez de cada chefão: os
    combos do Golem com o arcano da árvore baixa, o ferrão do Escorpião com o golpe de longe do 400, a fúria do Mamute e do Ent, o
    raio da Ave no 400. E a cabeça da Rainha no 60 e no 120, com a resposta do arcano e do grupo.
    Desde 21/12/2026 (todo erro quebra a sequência da Fúria), o "furioso, a tinta pega o golpe ainda mais" do Kraken no 60 e no
    120: a tinta da Reunião passou a pegar o golpe quase tanto quanto a da fúria, que já cobria a luta de tinta (a fúria +9 e +6,6
    sobre a Reunião, com 32 sementes; o limite pede +10). **Aceito pelo dono no mesmo dia** ("3"): com o erro na tinta quebrando a
    Fúria, o jeito (furioso, mais tinta no golpe) segue, e os dois deixam de ser pontos abertos (`aceito`).

## O que mudou

- **08/12/2026:** o levantamento, a pedido do dono, e o agente `bichinho-chefoes`.
- **08/12/2026:** a unicidade: as repetições de hoje e a proposta da assinatura (o segura e o sente) de cada um.
- **08/12/2026:** o Kraken, o primeiro chefão trabalhado: 9 de 9 alvos (a ficha dele).
- **09/12/2026:** a Sombra Faminta: comer a tira do escuro (a refeição à vista, que o poder espanta), diferente do Devorador.
  12 de 12, com a manhã de 09/12 refeita na régua (`manha`).
- **09/12/2026:** a Gosmatriz, a terceira: 8 de 8 alvos. O dono aprovou o domo e as bolsas murchas como o sinal da janela, e
  que ela comece a rodada exposta, até a primeira ninhada. A visão dele da Reunião de 08/12 virou trava no agente.
- **08/12/2026:** o Sapo-rei, o segundo: 8 de 8 alvos. O dono aprovou também que o momento A língua seja a própria língua (`LORE_MOMENT`) e que a defesa do caminho tenha uma passada à parte, depois dos doze (ponto de melhoria 13).
- **08/12/2026:** a assinatura pelos números foi recusada pelo dono; a régua de quem cada poder prejudica
  (`scripts/bichinho_chefoes_habilidades.py`), as três regras da luta que apagam os poderes e o jeito de cada um pelo poder.
- **08/12/2026:** o dono aprovou o jeito de cada um, e cada chefão ganhou o alvo dele (`scripts/bichinho_chefoes_alvos.py`,
  "O alvo de cada um"): 104 alvos, 76 passam hoje. O agente confere com `--conferir` antes e depois de toda mudança.
- **09/12/2026:** o mesmo chefão em todo contexto (o dono): o momento de cada irmão e o `BOSS_TUNE` também na Reunião, um número
  só para a cura do Kraken, o fogo triplo do Dragão e a comida da Sombra iguais nos dois contextos. A vida dos irmãos da Reunião
  13% menor (`HP_UNIT`, aprovado pelo dono) para a noite continuar no limite: a terça de 08/12 refeita dura 172 rodadas (174 no
  motor de antes; 176 de verdade), e a medida `noite` virou alvo dos três irmãos daquela noite. A Sombra, furiosa, some mais
  depressa (`fury` 0,85). Os direcionamentos do dono ficaram no agente ("Os direcionamentos do dono").
- **10/12/2026:** o Golem Colossal, o sétimo: só a rachadura entra. O combo racha a casca e passa inteiro (a guarda não o
  segura), e a casca vai a 1.300 de defesa e 0,89 de guarda. 9 de 9 alvos; a régua dos doze, 113 de 117. A rachadura aberta
  por segundos foi medida e recusada (a Reunião 50% mais fácil).
- **09/12/2026:** o Escorpião-rei, o sexto: a carapaça (defesa 1.200 e guarda 0,75: segura o miúdo, o crítico racha) e o
  ferrão próprio, separado do sopro do Dragão (alcança de longe o mais colado, 1 s dormente e o veneno que soma em quem segue
  colado; raso em quem bate de longe). 9 de 9 alvos; a régua dos doze, 110 de 117.
- **09/12/2026:** o Devorador, o quarto: o escuro fica e ganha a boca (a mordida de 40% atravessa a casca, vira vida dele e
  deixa 14 s de fome, o corta-cura). Ele segura a sala derrubando e se fartando, não sumindo (o dono): o sumir de 1,5 s, e a régua
  separa a mordida e o roubo de vida (`noite:mordida`, `noite:roubo`, `noite:derruba`). A vida da Reunião, mais 2% menor. 15 de
  15 alvos.
- **10/12/2026:** a defesa fora da vida (o branch `motor-unico`; o dono: "é bug, pode ajustar"). Os bichinhos da régua perdem de
  3,5% a 5,3% da vida, e com 8 sementes dois alvos de fúria caíam (o Kraken e a Sombra). Era o ruído da sala de seis: com 256
  sementes, nenhum dos dois mudou. A conferência passou a medir a Reunião e a fúria com 16 vezes as sementes, e só o que os alvos
  pedem (`ROOM_SEEDS`): 107 de 117 antes e depois da mudança, alvo por alvo. Nenhum chefão mudou. A fúria da Sombra ficou anotada
  como beira de verdade (ponto de melhoria 14).
- **10/12/2026:** o ritmo dos golpes na Reunião (o branch `reuniao-ritmo`, sem juntar): pronto e sem bater, o bichinho não guarda
  golpe. 109 de 117 alvos (eram 111): caem "furiosa, some mais" da Sombra (de verdade, +3,8 contra +5) e "furiosa, as crias pesam
  mais no golpe" da Gosmatriz (na amostra da conferência). Nenhum número delas devolve; o dono decide (ponto de melhoria 15).
- **10/12/2026:** o dono escolheu (b): o ritmo dos golpes entra na Reunião, e os dois alvos de fúria medem o mecanismo pela
  reprise da sala, sem o ruído das quedas (`watch`): "furiosa, some mais" é o tempo no escuro da Sombra (a fúria pelo menos 15
  pontos acima da Reunião; +19,6), e "furiosa, as crias seguram mais o golpe" é a parte do golpe que a cria da Gosmatriz segura
  (a fúria acima da Reunião; +3,3). Nenhum chefão mudou.
- **10/12/2026:** a Ave-trovão: 9 de 9. O raio em todos, com o choque só no frágil, separado da arrancada do Grifo. A
  arrancada segue em todo contexto (o dono: nada exclusivo de um lugar); na luta, sem dano, só leva ela ao alvo.
- **10/12/2026:** o Ent Ancião: 9 de 9. A seiva não fecha a queimada em nenhum contexto (o protótipo da ficha).
- **11/12/2026:** o Dragão de Brasa: 8 de 8, sem mudar a luta. O fogo triplo no texto (o manual e o cartão) e no desenho; o
  sopro segue no mais perto (o alvo em quem mais ameaça foi medido e o deixava sem dente contra o tanque).
- **11/12/2026:** o Mamute de gelo: 11 de 11. As pontas de gelo, separadas do pisão do Golem: o da frente atordoado, o pé de todos
  em volta no gelo (`frost`, o golpe 1,3 vez mais devagar por 20 s). Os pares de golpes da lore se acabaram na luta solta.
- **11/12/2026:** o Grifo da tempestade: 8 de 8, sem mudar a luta; o texto do mergulho e do vento. Os doze chefões trabalhados.
- **21/12/2026:** todo erro quebra a sequência da Fúria, de onde vier (o dono: as regras uniformes; o ponto 17 fechado). Na luta
  solta, o golpe que erra na tinta do Kraken e o que passa pela Sombra ou pelo Devorador no escuro zeram a contagem como o erro de
  sempre; a Fúria aberta segue. O anti-golpe volta a ser do poder deles: a razão do Kraken no evento 0,69 · 0,71 · 1,66 → 0,54 ·
  0,42 · 1,21, a da Sombra 0,62 · 0,75 · 3,00 → 0,47 · 0,56 · 2,71. A vida não muda (o trio do Kraken no 400, 2% a 4% acima do
  piso). Sai a exceção da Fúria do "furioso" do Kraken no 400 e entram dois pontos abertos (o mesmo alvo no 60 e no 120, ponto
  18). A régua dos doze: 369 → 370 de 374 (o que muda no total é o roubo do Devorador na terça, que anda com o banco de
  produção, e não a regra).
- **21/12/2026:** as decisões do dono sobre o que ficou da Fúria (o ponto 17). Aceitos como estão, com o porquê: a razão do
  Kraken (1,21) e da Sombra (2,71) no 400 ("o golpe é focado em chefe") e o "furioso, a tinta pega o golpe ainda mais" do Kraken
  no 60 e no 120 (com o erro na tinta quebrando a Fúria). A Fúria na arena fica aceita com uma guarda: o tanque vence o golpe em
  70,7% no 400 (o golpe com a Fúria, 59%); abaixo de 65%, a saída anotada é uma habilidade do tanque parecida com a tinta.
  Nenhum número do jogo muda.
- **11/12/2026:** a garra no ritmo do centro (a escolha do dono, uma regra dos bichinhos) chega aos chefões sem mudar peça
  nenhuma ("A garra no ritmo do centro nos chefões"). A régua da dificuldade do evento passa à base com a garra (`GARRA_K`): o
  Sapo-rei saía dela pela alta da mediana, perto do teto. A conta côncava da Reunião vê a garra (`petreunion.tame`), e a vida dos
  irmãos volta a segurar a noite (`HP_UNIT` 6.700.000 → 7.400.000: a terça refeita, 77,8% → 98,9%; a parte do #72, 28,0% →
  28,6%). A terça e a manhã refeitas passam a ter o `gain` de cada bichinho (a régua não via a garra). A Rainha fica (3,8 h →
  3,5 h para as três contas mais fortes, acima do limiar); o covil, para a etapa 5 do motor único (ponto de melhoria 16). 117 de
  117 alvos.
- **11/12/2026:** a vida compensa a garra em todo lugar (o dono: "o mesmo vale pra todo lugar"; "A vida compensa a garra em todo
  lugar"). O evento ganha a vida de cada chefão (`petdefense.EVENT_HP_K`, de ×1,058 no Devorador a ×1,126 na Gosmatriz): as salas
  de verdade de 07 a 11/12 voltam ao tempo de queda de antes (de 88,8%–94,5% para 99,5%–100,7%). A Rainha, 1.070 → 1.166 (as três
  contas mais fortes, 3,33 h → 3,63 h, o de antes). O covil, `LAIR_DPS` 22,8 → 26,4 (fecha o ponto de melhoria 16; a defasagem
  antiga fica para a etapa 5). A defesa fica: o chefão do caminho anda com o muro inteiro (+1,6 contra +0,9 nível, menos que o
  ruído). Cada chefão ganha o alvo do "como tava" (`semana`): 129 de 129 alvos.
- **12/12/2026:** a cabeça nova da Rainha (a etapa 2, aprovada pelo dono em 11/12): cada cabeça entra presa no momento do filho,
  um atrás do outro e imune ao elemento dela, e só cansa com a resposta daquele momento; os 20 minutos viram o teto. Os doze
  momentos acabam pela resposta em todo contexto (eram quatro): a Ave com oito raios em quem provoca, o Dragão com três sopros,
  o Sapo-rei com a língua em quem provoca, o Grifo e o Devorador com três golpes firmes, o Mamute com três acertos de quem vence a
  Maré, a Sombra e a Gosmatriz com quatro poderes do mesmo bichinho. O evento, de 1,000 a 1,073 vez o dano de antes; a Reunião,
  de 0,963 a 1,062; a terça refeita, 98,3% → 97,2%. A régua ganha o contexto `rainha` e dois alvos por chefão: 153 de 153.
- **15/12/2026:** o pacote 1 do motor único ("O pacote 1 do motor único nos chefões"): o bichinho contra o chefão segue a regra
  da arena (o crítico pelas faixas e o que atravessa, a guarda sem teto, o segundo elemento, o acerto, a sorte e o poder no lugar
  do golpe). Nenhuma peça sai; a carapaça do Escorpião vai a 1.400 e 0,72. A vida compensa em todo lugar: o evento por chefão
  (`EVENT_HP_K`, de 1,037 no Grifo a 1,129 na Sombra), a Reunião (`HP_UNIT` 7.810.000), as cabeças da Rainha (`QUEEN_HEAD_MIN`) e
  o covil, com o 2a (`LAIR_DPS` 29,2). 149 de 153, os mesmos de antes. O efeito do elemento e o golpe que erra enchendo a garra
  ficam para o dono.
- **21/12/2026:** a v2 dos talentos ligada ("A v2 dos talentos nos chefões"). Nenhuma peça de chefão muda. O trio do evento sobe
  de 1,13 a 1,49 vez, pelo arcano, e a faixa da dificuldade ganha o fator (`V2_K`): o Kraken volta a 12 de 12, com o jeito
  inteiro (a razão 0,24, a tinta +39). Ficam com o dono treze alvos do jeito em seis chefões (o arcano da v2 passa na frente
  em todos) e a terça refeita (91,5% → 84,7%). A Investida atordoa o chefão de 4 a 7 s por rodada: ponto a observar em cada ficha.
- **21/12/2026 (o `bichinho-design`, `docs/bichinho-talentos-v2-arcano-chefoes.md`):** a régua tinha dois erros com a v2 (ligar a
  v2 trocava os itens de todo bichinho da régua, e o Brilho do kit valia por cima do Canalizar que já o tem), corrigidos no
  `arena_balance.make`. Com ela, o arcano da régua sobe +28% (era +59%), o `V2_K` vai de 1,015 (o Grifo) a 1,212 (o Golem), e
  ficam cinco chefões do jeito (o Sapo-rei, o Ent, o Golem, o Escorpião e o Dragão; o Kraken volta). O bichinho da árvore de
  verdade não repete a régua: o arcano contra os chefões fica igual no 220 e no 400, e o golpe dobra pela Fúria (o Kraken e a
  Sombra viram do golpe no 400). O arcano não mudou; a régua dos alvos com o bichinho da v2 e a Fúria no chefão estão com o dono.
  A vida da Reunião sobe × 1,086 com a garra da v2 (`petreunion.HP_GARRA_V2`): a terça refeita volta a 91,5%. 143 de 153.
- **21/12/2026 (o dono: "refazer a régua, mas precisa cobrir o nível 400 também [...] e pôr nos checks da pipeline"):** a régua
  dos alvos mede o bichinho da árvore de verdade nos níveis 60, 120 e 400, com o tanque que provoca, a escala do nível na razão
  (`razao_n`) e a faixa da dificuldade por nível. As exceções de cada nível ficam no alvo, com o porquê: 17 da Fúria (aceita pelo
  dono) e 26 abertas. 371 de 374 (as três da terça de antes). Nenhum chefão mudou. A Fúria não paga o tradeoff que o dono pediu
  (pontos 17 e 18). Na esteira, o check `alvos`. A seção "A régua dos alvos com a árvore v2, nos níveis 60, 120 e 400".
- **21/12/2026, quem sai de cena não apanha (o dono):** o campo `gone` no momento (a Tempestade da Ave, o Enterrado do Escorpião,
  menos para quem vence a Brasa) e no golpe da lore (o escuro do Devorador). Ninguém bate nele e a garra não sobe nele; o
  bichinho bate em outro alvo ou espera pronto. O escuro da Sombra fica protegido até o dono decidir (com ele de fora, 15 de 36
  alvos dela). 370 de 374, as mesmas falhas de antes. A seção "Sair de cena". No mesmo dia, o trecho da régua de 08/12 ganhou a
  nota de que o empurrão do Kraken saiu em 08/12/2026.
- **21/12/2026, o ganho por fase da main (`pet.LEVEL_STAGE_GAIN`):** o bichinho da régua no 400 ficou com 313 de base em cada
  força (eram 414; o 60 e o 120 não mudam). Quatro alvos do 400 saíram do lugar e ficam registrados com o porquê: a fúria do
  Kraken (29,4 contra 31,8, ≈), o ferrão do Escorpião (−13,2, ○), os combos do Golem (6,5, ○; a Casca de pedra 4,6, ≈) e as
  arrancadas do Grifo na Reunião (6,1, ○). 370 de 374 (as três da terça e, fora do teste, a semana da Sombra: desvio 5,4 contra 5).
  Nenhum chefão nem a Fúria mudaram: isso espera o dono.

## O pacote 3 do motor único no covil (14/12/2026)

O covil pelo grau: o bichinho entra de verdade, na escala do muro (o perfil "covil" do lutador), e quem cresce com o grau é o
chefão (`petreunion.lair_ref`): a carapaça (`DEFENSE` vezes a escala), o golpe (`mid`) e a vida da luta (`EVENT_HP`), vezes
`LAIR_SCALE` × `hp_at(nível)`. **O jeito de cada chefão fica o mesmo em todo grau:** a carapaça cresce junto com o golpe de quem
chega na beira, então o Golem e o Escorpião seguem segurando o golpe miúdo e deixando o grande passar, e a guarda (uma fração)
não muda. Saíram a força medida fora do lutador (`force`) e o dano multiplicado depois da defesa (`_forced`): a defesa e a
guarda do bichinho contavam duas vezes. A medida, por chefão (9 bichinhos, 4 sementes, `scripts/bichinho_covil_grau.py`): a
mediana da mudança da beira é 0 em todos os doze, e nenhum par anda mais de um grau. A tabela por bichinho está em
`docs/bichinho-motor-unico.md`, seção 16.

## O que o cerco deixou (14/12/2026, para o `bichinho-chefoes`)

O cerco (o chefão parado no meio do lugar, o time batendo dos postos da defesa) saiu do código em 14/12/2026: toda luta de
chefão é a luta solta. Dois textos da página ainda descrevem o cerco e pedem a revisão do jeito de cada um, com a medida:
- **O golpe do chefão** (`petdefense.strike_text`, na ficha do chefão): "a cada 12/8/6 s (pela fase), solta o poder num
  bichinho" ou "uma onda de poder" (`EVENT_EVERY`, `BOSS_SHAPE`), o empurrão e o enrosco do Kraken, a volta em `QUEEN_DOWN` e
  o Golpe firme que quebra a concentração. Na luta solta, o golpe de sempre é o do papel (`KITS`) e o da lore (`SKILLS`); só o
  `_lore_text` já é dela.
- **Os papéis da Reunião** (`petreunion.ROLES`): o Escudo "segura 40%" e o Golpe "solta o poder 1,5 vez mais forte"
  (`GOLPE_K`). Na luta solta, o Escudo blinda os irmãos perto dele (`GUARD_K`), e o Golpe bate pela fúria (`FURY_HIT`,
  `FURY_POWER`).

