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

### A assinatura: o que segura e o que sente

Cada chefão passa a ter dois traços, além do papel:

- **Segura** (o anti): o canal que entra pouco nele.
- **Sente** (o pró, "apanha mais de X"): o canal que entra mais.

Os canais são os que a luta já tem: o **golpe** (G), o **poder** (P), o **combo** (C) e o **elemento** (E: a roda); o
"sente" tem um quinto, a **área** (o poder em área e o respingo), que é o da ninhada.

As regras da unicidade:

1. No mesmo papel, ninguém segura a mesma coisa (o pedido do dono: dois tanques não são anti-golpe os dois).
2. Em todo o vale, nenhum par segura/sente se repete.
3. Nenhum golpe da lore se repete.
4. O que segura e o que sente saem da lore e do momento de hoje; o momento não muda.

Para os papéis caberem quatro em cada um, **o Devorador passa de Golpe para Escudo**: a lore dele é a de casca dura (a vida
18, a maior da defesa), a tensão já anotada. A Reunião continua um de cada papel.

| Papel | Chefão | Segura | Sente | Por quê (a lore e o momento) | O golpe da lore |
|---|---|---|---|---|---|
| Escudo | Golem Colossal | G | C | a casca de pedra segura o golpe; dois combos a racham (Casca de pedra, o grupo) | o pisão |
| Escudo | Mamute de gelo | P | E | o frio apaga o poder; o Raio e a Rocha racham o gelo (Nevasca, o elemento) | **o bafo gelado** (lento em volta) |
| Escudo | Escorpião-rei | E | E | a carapaça do rei: elemento nenhum passa, só o que vence a Brasa, e esse passa dobrado (Enterrado) | **o ferrão** (de longe, no mais forte) |
| Escudo | Devorador do abismo | C | G | a boca come o combo; o golpe de perto passa (A fome, o golpe) | **a isca** (puxa o mais longe para a boca) |
| Curandeiro | Kraken | G | P | a tinta perde o golpe; o poder, de longe, passa (o anti-golpe do dono) | a tinta |
| Curandeiro | Gosmatriz | E | área | sem elemento, a roda não pega nela; o poder em área limpa a ninhada (A ninhada, o arcano) | a ninhada |
| Curandeiro | Sapo-rei | P | C | a lama abafa o poder; o grupo o arranca da lama | **a língua** (engole o que mais bate, de longe) |
| Curandeiro | Ent Ancião | C | E | a madeira espalha o estouro pelo chão; a Brasa queima e a cura para (Raiz funda, o elemento) | as raízes |
| Golpe | Sombra Faminta | G | E | o golpe não acha o escuro; a luz (o Raio) e a Maré a acham | o escuro |
| Golpe | Grifo da tempestade | P | G | o vento desvia o poder; o golpe passa (Escudo de vento, o golpe) | a arrancada |
| Golpe | Ave-trovão Gigante | C | P | no alto, o estouro do chão pega pela metade; o poder alcança lá em cima (Tempestade) | **o raio** (atordoa um sorteado, de longe) |
| Golpe | Dragão de Brasa | E | G | a brasa não queima brasa; a casca de carvão racha no golpe (Fôlego de fogo, o tanque) | o sopro |

A conferência: em cada papel, o segura cobre G, P, C e E uma vez; os doze pares são diferentes; os doze golpes são
diferentes. O "sente" se repete dentro do papel em dois casos (o Mamute e o Escorpião sentem o elemento, de jeitos
opostos; o Grifo e o Dragão sentem o golpe), sempre com o segura diferente. O Kraken continua o anti-golpe, e o Golem o
tanque de casca.

### Como fica no código (a escada)

- **Ligar o que existe:** o segura G é a guarda de hoje (`DEFENSE`); o segura P é o `spell_guard` da arena (a peça dos
  bichinhos que "segura mais do poder direto"); o segura C é o `block.combo` do momento, fora do momento; o segura E é a roda
  desligada nele, como já é na Gosmatriz.
- **Estender:** o "sente" é a janela de castigo do momento (`wk`, "levando a mais") como traço fixo de um canal. Uma tabela
  só por chefão (o segura e o sente, com os números), lida no `gate` do `petreunion.fight`: vale igual no evento, no covil, na
  Reunião e na Rainha, que é o que a ficha pede.
- **Recontextualizar:** os cinco golpes novos da lore usam os efeitos que a luta já tem (lento, atordoado, sem bater,
  empurrado ao contrário). Nenhum efeito novo, só a puxada da isca, que é o empurrão no sentido contrário.
- **Sai:** a classe de quatro nomes (tanque, anti-golpe, frágil, equilibrado) vira a assinatura; a página passa a mostrar
  "segura" e "sente" de cada um.

Os números (quanto segura, quanto sente) saem da medida, depois da aprovação: a meta é a razão golpe ÷ arcano e a parte do
combo de cada chefão apontarem para o lado da assinatura dele, com o tempo de queda de hoje (a vida não muda).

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
