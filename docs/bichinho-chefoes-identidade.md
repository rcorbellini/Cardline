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
| A defesa do lugar | o chefão do caminho, a cada dez níveis | a origem: a regra da lore em números pequenos | `petdefense.BOSSES` (o cerco) |
| O evento | o chefão gigante, a cada seis horas, de todos | **nivelado**: os bichinhos com as forças iguais | `petlive` com `free`, `petreunion.solo_event`, `brawler(level=True)` |
| O covil | o chamado, num grau | **respeita o nível invocado**: a força de verdade contra a régua do grau | `petlair`, `petreunion.lair_ref` e `_forced` |
| A Reunião dos Filhos | três chefões juntos, toda terça | **o tipo potencializado pela fúria**: a cada irmão que cai, o que ele é fica mais forte | `petreunion` (`ROLES`, `KITS`, `FURY_*`) |
| A Rainha das Doze | uma cabeça de filho por fase | **a versão difícil** do chefão da forma | `petdefense.queen_form`, `petlive._room` (`queen`) |

## As peças da identidade e onde cada uma vale

Cada chefão é feito destas peças. A coluna de cada contexto diz se a peça chega lá **hoje**.

| A peça | O que diz | Onde mora | Defesa | Evento | Covil | Reunião | Rainha |
|---|---|---|---|---|---|---|---|
| O golpe da lore | o ataque dele (a tinta, o sopro, o pisão…) | `BOSSES[...]["skill"]` → `petreunion.SKILLS` | sim | sim | sim | sim | sim |
| A classe (a defesa) | tanque, anti-golpe, frágil ou equilibrado | `petreunion.DEFENSE` | — | sim | sim | sim | sim |
| O papel | Escudo, Curandeiro ou Golpe: a vida, o alcance, o jeito de andar, o golpe de sempre | `petreunion.ROLE_OF` → `KITS` | — | sim | sim | sim | sim |
| O momento | a janela em que um jeito de time passa melhor (a resposta) | `petdefense.MOMENTS` | — | sim | sim | **não** | sim |
| O ajuste próprio | o que só ele tem (a tinta grossa, o fogo triplo) | `petdefense.BOSS_TUNE`, `petreunion.QUICK` | parte | sim | sim | **só o empurrão** | sim |
| A fúria | o que cresce quando ele aperta | a fase (`solo_event`); na Reunião, cada irmão caído (`FURY_*`) | — | pelo papel | pelo papel | **pelo papel** | pelo papel |
| O corpo da defesa | voa, nada, não queima, fecha as feridas | `BOSSES` (`fly`, `swim`, `fireproof`, `regen`) | sim | **não** | **não** | **não** | **não** |
| O golpe que tira vida | num só ou a onda | `petdefense.BOSS_SHAPE` | — | **não** (só no cerco antigo) | **não** | **não** | **não** |

O que a tabela mostra: a identidade inteira chega no evento, no covil e na Rainha; **a Reunião perde o momento e o ajuste
próprio**, e a fúria de todos os contextos é a do papel, não a da classe.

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

### Kraken (Praia, Maré)

- **Quem é:** o polvo gigante, velho e esperto, que se defende com a tinta e com os oito braços. Pune quem chega perto
  para bater.
- **O jeito:** anti-golpe (o dono, 02/12/2026). O golpe de perto se perde; o poder, de longe, passa.
- **As peças:** a tinta (`tinta`: cega quem está perto, 22 de raio); a classe anti-golpe (defesa 0, guarda 0,95, a mais
  alta); o papel Curandeiro; o momento Nuvem de tinta (o golpe não entra, metade do poder; dois combos limpam; a resposta é
  o grupo); o ajuste próprio (`BOSS_TUNE`: a tinta grossa, 75% de erro por 4 s; o empurrão para fora do posto; a volta
  enroscada, o golpe 4× mais devagar por 2 s); na defesa, nada (a lentidão pega pela metade).

| Contexto | Como ele aparece | Tangível? |
|---|---|---|
| Defesa | a tinta nos perto (metade de erro, 3 s), nada | sim |
| Evento | tudo: tinta grossa, empurrão, enrosco, Nuvem de tinta, guarda 0,95; o golpe faz 0,74 do arcano | sim |
| Covil | o mesmo do evento, na régua do grau | sim |
| Reunião | a tinta **comum** (metade de erro, 3 s) e o empurrão, sem o enrosco, sem a Nuvem de tinta; a fúria o faz **curar mais** | **não**: sobra só a guarda; a fúria potencializa o suporte, não o anti-golpe |
| Rainha | a forma igual à do evento, com o golpe do tamanho dela | em parte: falta a versão difícil |

### Gosmatriz (Praça, sem elemento)

- **Quem é:** a mãe das gosmas, calma e protetora; só briga pelas crias.
- **O jeito:** anti-golpe pela ninhada: o golpe afunda na gosma, e o poder em área limpa as crias.
- **As peças:** a ninhada (`divide`: as crias que a protegem; na luta solta ela é o momento, `LORE_MOMENT`); anti-golpe
  (guarda 0,90); Curandeiro; na defesa, divide-se em três gosmas.

| Contexto | Como ela aparece | Tangível? |
|---|---|---|
| Defesa | divide-se com dois terços e um terço da vida | sim |
| Evento / covil | a ninhada, a guarda; o golpe faz 0,78 do arcano | sim |
| Reunião | a ninhada e a guarda; a fúria a faz curar mais | em parte: a fúria não traz mais crias (a lore: "só briga pelas crias") |
| Rainha | **não aparece**: as formas são só os chefões com elemento (`QUEEN_FORMS`) | **não** |

### Sombra Faminta (Gruta, Sombra)

- **Quem é:** o escuro do fundo da Gruta que aprendeu a se levantar. Paciente, quieta, gulosa: quer a luz e quem cai.
- **O jeito:** anti-golpe (o golpe não acha o que some) e come quem cai.
- **As peças:** o escuro (`some`: some 3 s, come quem cai perto e se cura; na luta solta é o momento, `LORE_MOMENT`);
  anti-golpe (guarda 0,90); o papel **Golpe** (a vida curta e a caça); o momento Apagão (a resposta é o arcano).

| Contexto | Como ela aparece | Tangível? |
|---|---|---|
| Defesa | some, come quem cai | sim |
| Evento / covil | some e come; o golpe faz 0,78 do arcano | sim, mas a sala de três (um forte e dois fracos) levou 18 h na medida, contra 45 min com seis: conferir a comida |
| Reunião | some e come; a fúria a faz **bater mais forte e mais vezes** (a do Golpe) | em parte: a fúria potencializa o glass cannon, e ela é anti-golpe |
| Rainha | a forma do evento | em parte: falta a versão difícil |

### Dragão de Brasa (Vulcão, Brasa)

- **Quem é:** a brasa viva, velha e paciente. Não corre atrás: espera chegar perto e sopra.
- **O jeito:** glass cannon que pede o tanque: bate muito, sem casca, e castiga quem enfrenta sem alguém provocando.
- **As peças:** o sopro (`sopro`: deixa o mais perto sem bater 2 s); frágil (0 / 0); Golpe; o momento Fôlego de fogo (o
  fogo no que mais bate; quem provoca toma no lugar; a resposta é o tanque); o ajuste próprio (o fogo triplo em quem não
  provoca, `bare` 3); na defesa, não queima.

| Contexto | Como ele aparece | Tangível? |
|---|---|---|
| Defesa | o sopro, não queima | sim |
| Evento / covil | tudo; o golpe faz 1,42 do arcano | sim |
| Reunião | o sopro comum, sem o Fôlego de fogo e sem o fogo triplo; fúria de Golpe | em parte: bate como glass cannon, mas o "pede o tanque" some |
| Rainha | a forma do evento | em parte: falta a versão difícil |

### Ave-trovão Gigante (Pico, Raio)

- **Quem é:** a tempestade em forma de ave, caçadora que nunca pousa. Bate primeiro e rápido, porque não aguenta apanhar.
- **O jeito:** glass cannon que voa: o golpe não alcança lá em cima, e os raios pedem o tanque.
- **As peças:** a arrancada (`arrancada`, igual à do Grifo); frágil; Golpe; o momento Tempestade (some no alto, só o poder
  e o combo; um raio por segundo atordoa, quem provoca puxa; a resposta é o tanque); na defesa, voa.

| Contexto | Como ela aparece | Tangível? |
|---|---|---|
| Defesa | voa, arranca | sim |
| Evento / covil | tudo; o golpe faz 1,36 do arcano | sim |
| Reunião | a arrancada, sem a Tempestade; fúria de Golpe | em parte: sem o momento, é um Grifo mais lento |
| Rainha | a forma do evento | em parte |

### Grifo da tempestade (Cidadela, Raio)

- **Quem é:** o guardião das ruínas do céu, sempre em arrancada. Bate primeiro, bate rápido, é leve.
- **O jeito:** glass cannon de golpe: o vento desvia o poder, o golpe de perto passa.
- **As peças:** a arrancada mais vezes (`QUICK` 0,75, em todo contexto); frágil; Golpe; o momento Escudo de vento (um quinto
  do poder e do combo entra; a resposta é o golpe).

| Contexto | Como ele aparece | Tangível? |
|---|---|---|
| Defesa | voa, arranca mais vezes | sim |
| Evento / covil | tudo; o golpe faz 1,45 do arcano (o mais pró-golpe) | sim |
| Reunião | a arrancada mais vezes; fúria de Golpe; sem o Escudo de vento | quase: a fúria casa com ele |
| Rainha | a forma do evento | em parte |

### Devorador do abismo (Abismo, Sombra)

- **Quem é:** o pescador do fundo, de casca dura, que sobrou só boca e lanterna. Come quem vem atrás da luz.
- **O jeito:** come o poder e o combo; o golpe de perto passa.
- **As peças:** o escuro (`some`, igual ao da Sombra: some e come); frágil; Golpe; o momento A fome (come o combo e três
  quartos do poder; a resposta é o golpe); na defesa, a vida 18 (a maior), a casca 0,35 e fecha as feridas.

| Contexto | Como ele aparece | Tangível? |
|---|---|---|
| Defesa | grande, de casca, some, se cura | sim |
| Evento / covil | tudo; o golpe faz 1,33 do arcano | sim, mas o golpe da lore é o da Sombra (o "comer o poder" só vive no momento) |
| Reunião | some e come como a Sombra; fúria de Golpe; sem A fome | em parte: fica igual à Sombra, com outra defesa |
| Rainha | a forma do evento | em parte |

### Sapo-rei (Pântano, Folha)

- **Quem é:** o rei do brejo, pesado e preguiçoso; a língua e a lama alcançam por ele.
- **O jeito:** equilibrado que pede o tanque (a língua engole quem mais bate).
- **As peças:** a lama (`tinta`, a mesma do Kraken: cega quem está perto); equilibrado (150 / 0,85); Curandeiro; o momento A
  língua (engole o que mais bate por 8 s; quem provoca se oferece; a resposta é o tanque).

| Contexto | Como ele aparece | Tangível? |
|---|---|---|
| Defesa | cospe lama | sim |
| Evento / covil | tudo; golpe e arcano perto (1,05) | sim |
| Reunião | a lama (a tinta do Kraken), sem A língua; fúria de Curandeiro | em parte: sem a língua, ele é um Kraken mais fraco |
| Rainha | a forma do evento | em parte |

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
| Rainha | a forma do evento | em parte |

### Mamute de gelo (Geleira, Maré)

- **Quem é:** o mamute que dormiu mil anos no gelo, pacato e enorme. Acordado, bufa e pisa.
- **O jeito:** tanque de casca que pede o elemento (a Nevasca poupa quem vence a Maré).
- **As peças:** o pisão (`pisao`, igual ao do Golem: atordoa em volta); tanque (400 / 0,85); Escudo; o momento Nevasca (o time
  bate num terço do ritmo, menos quem vence a Maré; a resposta é o elemento).

| Contexto | Como ele aparece | Tangível? |
|---|---|---|
| Defesa | a casca 0,45, o pisão | sim |
| Evento / covil | tudo; golpe e arcano perto (0,97) | sim |
| Reunião | o pisão e a casca; fúria de Escudo; sem a Nevasca | em parte: sem a Nevasca, é um Golem mais fraco |
| Rainha | a forma do evento | em parte |

### Escorpião-rei (Dunas, Brasa)

- **Quem é:** o escorpião velho com a coroa do rei enterrado. Frio, orgulhoso, **não chega perto: o ferrão alcança de longe**.
- **O jeito:** tanque de carapaça que se enterra (só quem vence a Brasa o acha).
- **As peças:** o ferrão (`sopro`, o mesmo do Dragão: deixa sem bater); tanque; Escudo; o momento Enterrado (só quem vence a
  Brasa acerta; três acertos o arrancam; senão, o ferrão no mais forte; a resposta é o elemento); na defesa, não queima.

| Contexto | Como ele aparece | Tangível? |
|---|---|---|
| Defesa | a casca 0,4, o ferrão | sim |
| Evento / covil | tudo; golpe e arcano perto (0,98) | sim, mas o ferrão é o sopro do Dragão com outro nome |
| Reunião | o "sopro" e a casca; o Escudo **anda para a frente** com alcance 10; sem o Enterrado | **não** no jeito: a lore diz que ele fica longe |
| Rainha | a forma do evento | em parte |

### Golem Colossal (Pedreira, Rocha)

- **Quem é:** o colosso de blocos que guarda a Pedreira. Paciente, devagar, impossível de empurrar.
- **O jeito:** o tanque maior: a casca segura mais da metade, e o grupo a quebra.
- **As peças:** o pisão; tanque (600 / 0,90, a maior defesa); Escudo; o momento Casca de pedra (o golpe e o poder não
  entram; o combo atravessa; dois combos a quebram; a resposta é o grupo).

| Contexto | Como ele aparece | Tangível? |
|---|---|---|
| Defesa | a casca 0,6, o pisão | sim |
| Evento / covil | tudo; golpe e arcano perto (0,90) | sim |
| Reunião | o pisão, a casca maior; fúria de Escudo (sente menos, blinda mais) | sim: a fúria casa com ele; falta a Casca de pedra |
| Rainha | a forma do evento | em parte |

### A Rainha das Doze

Ela não tem identidade de luta própria: luta como a cabeça da frente (a lore: "a cabeça da frente luta como o filho dela
lutaria"). Por isso a ficha dela é a dos filhos, na versão difícil. O que é dela: a imunidade ao elemento da forma nos
primeiros 20 minutos da fase (`QUEEN_IMMUNE`), o golpe do tamanho dela (`QUEEN_MID`) e as três fases em três cabeças
sorteadas (`queen_form`).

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
| Kraken | a tinta, −3 | Nuvem de tinta, +13 | tinta grossa, empurrão e enrosco, −3 | +37 | **o número**: a tinta prejudica todos igual |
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
   que a tinta faria.

A pergunta do dono, "o Mamute empurra todos e deixa lento, isso prejudica mais quem?": hoje, quem empurra e deixa lento é o
Kraken (a onda da tinta); o Mamute atordoa em volta (o pisão) e a Nevasca deixa o time lento. Medido, os dois prejudicam **todos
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
| sumir (o escuro) | o golpe | o poder e o combo | funciona |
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
| empurrar | todos (o ritmo) | ninguém | apaga a tinta (regra 3) |

E cada chefão com o jeito que a lore e os poderes dele pedem. Ninguém repete o par "contra quem / a favor de quem" com outro do
mesmo papel, e nenhum tanque é anti-golpe pelo mesmo poder:

| Papel | Chefão | Contra quem | A favor de quem | Os poderes que fazem isso | O número fica |
|---|---|---|---|---|---|
| Escudo | Golem | quem bate sozinho | o grupo (o combo) | a casca (dois combos a quebram); o pisão em volta | no corpo: a casca é o poder dele (defesa alta) |
| Escudo | Mamute | o ritmo de todos | o elemento que vence a Maré (o Raio, a Rocha) | a Nevasca (lento em todos, menos quem vence); o pisão | no corpo, menor (a casca de gelo) |
| Escudo | Escorpião | o golpe miúdo e quem cola | o golpe forte (o crítico) | a carapaça (segura o golpe pequeno, o grande racha); o ferrão no que cola | no corpo: defesa sem guarda (a peça da arena) |
| Escudo | Devorador | o grupo e o arcano | o golpe de perto | a boca (A fome: come o combo e o poder); **um golpe da lore próprio** no lugar do escuro da Sombra | na janela: a boca aberta |
| Curandeiro | Kraken | o golpe | o poder | a tinta (o golpe erra, o poder não); **os braços que prendem dentro da tinta** no lugar do empurrão | na janela: a guarda sobe na tinta, a base cai |
| Curandeiro | Gosmatriz | o alvo único | a área | a ninhada (a mãe sente a metade enquanto há cria; o poder em área limpa) | na janela: só com a ninhada (sem a guarda fixa) |
| Curandeiro | Sapo-rei | quem luta sem tanque | o tanque | **a língua como golpe da lore** (engole o que mais bate; quem provoca se oferece), no lugar da tinta do Kraken | no corpo, pequeno |
| Curandeiro | Ent | o dano lento | a Brasa (queimando não se cura) e a explosão | a cura, as raízes, a Raiz funda | no corpo, pequeno (a casca da árvore) |
| Golpe | Dragão | quem luta sem tanque, com dano | o tanque | o fogo no que mais bate, triplo sem provocar; o Fôlego | nenhum (frágil) |
| Golpe | Ave-trovão | quem não é tanque (o frágil) | a vida | **o raio em todos como golpe da lore** (no lugar da arrancada do Grifo); a Tempestade (no alto, o golpe não alcança) | nenhum (frágil) |
| Golpe | Grifo | o arcano | o golpe | o vento (Escudo de vento); a arrancada, mais vezes | na janela: o vento |
| Golpe | Sombra | o golpe | o poder e o combo | o escuro (some: o golpe não acha); come quem cai | na janela: só quando some (sem a guarda fixa, que hoje conta em dobro) |

O Sapo-rei e o Dragão pedem os dois o tanque, de jeitos diferentes: o Dragão castiga com dano (as quedas), o Sapo-rei com tempo
(oito segundos engolido). O Kraken e a Sombra são os dois contra o golpe, em papéis diferentes e por poderes diferentes: a tinta
pega todos de perto, o escuro é uma janela dela. O Devorador passa a Escudo (a lore dele é de casca dura), e os papéis ficam
quatro em cada um.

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

## Os pontos de melhoria

Em ordem de quanto apagam a identidade. Nenhum está decidido: cada um passa pelo `bichinho-design` (a escada e a medida) e
pelo dono antes de virar código.

1. **A Reunião não leva o momento nem o ajuste próprio.** No `petreunion.fight`, `MO` e `TUNE` só valem com `event`. Na
   Reunião o Kraken perde a tinta grossa, o enrosco e a Nuvem de tinta; o Dragão perde o fogo triplo e o Fôlego de fogo; a
   Ave perde a Tempestade. Sobra a classe (a guarda) e o golpe da lore comum. É o caso do exemplo do dono.
2. **A fúria da Reunião potencializa o papel, não o tipo.** `FURY_HEAL`, `FURY_TANK` e `FURY_HIT` seguem o `ROLE_OF`. O
   Kraken furioso cura mais em vez de ficar mais anti-golpe; a Sombra furiosa bate mais em vez de sumir mais. O pedido do dono
   é o tipo dele potencializado.
3. **Papel e classe brigam em três chefões:** o Kraken (Curandeiro × anti-golpe), a Sombra (Golpe × anti-golpe) e, em parte,
   a Gosmatriz. Decidir, chefão a chefão, qual eixo é o "tipo" dele (ou se a fúria segue os dois).
4. **A Rainha não tem a versão difícil.** A forma luta igual à do evento (o mesmo momento, o mesmo ajuste); muda só o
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
7. **O jeito de andar contra a lore:** o Escorpião é Escudo e vai para a frente com alcance 10, e a lore diz que ele não
   chega perto. O Devorador tem a lore de casca dura e é frágil (já anotado em `bichinho-chefoes-luta.md`).
8. **Falta a medida da identidade na Reunião e na Rainha.** A tabela das builds acima é só do evento. Uma régua por chefão
   nos cinco contextos (a razão golpe ÷ arcano, as quedas do tanque, o que muda na fúria) faz cada ponto daqui ser conferido
   com número.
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

## O que mudou

- **08/12/2026:** o levantamento, a pedido do dono, e o agente `bichinho-chefoes`.
- **08/12/2026:** a unicidade: as repetições de hoje e a proposta da assinatura (o segura e o sente) de cada um.
- **08/12/2026:** a assinatura pelos números foi recusada pelo dono; a régua de quem cada poder prejudica
  (`scripts/bichinho_chefoes_habilidades.py`), as três regras da luta que apagam os poderes e o jeito de cada um pelo poder.
