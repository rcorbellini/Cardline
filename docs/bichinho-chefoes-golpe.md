# O golpe que tira vida: os chefões derrubam e o bichinho volta (30/11/2026)

O pedido do dono: "Os chefões tão muito estático, por mais que eles ganharam algum poder esse poder se resume a pouca
diferença, eles precisam atacar tirar vida dos personagens fazer eles da respawn em lvls onde isso faz sentido, soltar
poderes arcanos single target em área claro precisa medir e calcular pra que não fique algo impossível e que todas as 3
builds sejam relevantes em algum contexto".

## O resumo

**Não criei nada: o golpe da Rainha das Doze foi levado a todos os chefões de evento e chamados.** A Rainha já tirava
vida. Ela bate cheio em quem provoca e de leve nos outros. Quem cai fica 10 s fora e volta com a vida cheia. Agora os
doze chefões do lugar fazem o mesmo, no ataque de longe que já tinham (`EVENT_EVERY`: 12, 8 e 6 s por fase):

- **seis batem num só** (Dragão, Ave-trovão, Sapo-rei, Escorpião, Ent e Mamute): o golpe cheio vai em quem provoca. Sem
  quem provoque, vai no que mais bate (o sopro) ou num sorteado. Os outros sentem 15%;
- **seis soltam a onda** (Grifo, Devorador, Sombra, Gosmatriz, Kraken e Golem): todos levam o mesmo, e o tanque não
  consegue puxar;
- **quem cai fica 10 s fora**: não bate nem entra em combo, e volta com a vida cheia (o respawn). Na reprise, ele aparece
  deitado com a contagem;
- **o Golpe firme quebra a concentração**, como na arena: com a chance do `disrupt` (o golpe firme, o caçador), o poder do
  chefão sai com 10% da força.

Cada build ganha um papel. O tanque segura o golpe num só (o trio com ele foi o melhor em 7 dos 12 chefões do evento, eram
3). O golpe quebra o poder (sozinho no covil, o golpe tira mais em 4 dos 12, eram 2). O arcano continua o que mais tira
sozinho (8 dos 12, eram 10). Ninguém trava: no covil, sozinho e na beira, o pior caso perde 8,6 níveis do muro. Um grau são
50 níveis. Das contas de verdade, só uma desce um grau, e em três dos seis chefões.

## O que existe hoje, medido

`uv run python scripts/bichinho_chefao_golpe.py`, rodado sobre a `origin/main` (a1f493b) e com a mudança. As builds são as
de `scripts/arena_balance.py`, no nível 75. Cada uma tem um elemento que nem vence nem perde do chefão, para a roda pesar
igual nas três.

- **O momento já existe** (23/11, `docs/bichinho-chefoes-momentos.md`), mas ele só atordoa, cega ou deixa lento. Nada tira
  vida: no evento e no chamado, o bichinho nem tem vida (`php` é zero fora da sobrevivência e da Rainha).
- **Ninguém cai, e a escolha pesa pouco**: no evento, o trio só de dano (golpe, golpe e arcano) é o melhor em 9 dos 12
  chefões. O tanque só vale contra a Rainha.
- **Sozinho no covil, o arcano domina**: tira mais em 10 dos 12 chefões, e o golpe só no Grifo e no Devorador.

O que já existia e foi reaproveitado:

| Peça | Onde estava | Para que serve agora |
|---|---|---|
| O poder da Rainha (cheio no alvo, respingo nos outros, a roda, a guarda, a defesa e a `spell_guard`) | `simulate`, `event_turn` | o golpe de todo chefão |
| A volta em 10 s com a vida cheia (`QUEEN_DOWN`) | `simulate` | o respawn de todo chefão |
| A vida do bichinho (`SURV_HP0 + 3·vida + defesa`, vezes o poder dos itens) | a sobrevivência | a vida no cerco |
| A Provocação (`taunt`) puxando o golpe | a Rainha, os momentos | o golpe num só |
| O Golpe firme quebra a concentração (`disrupt`) | a arena | quebrar o poder do chefão |
| O roubo de vida e o Vigor (`lifesteal`, `regen`) | a sobrevivência | também no cerco |
| A mordida pelo nível (`hp_at · ATK_K`) | a sobrevivência e a Rainha | o golpe do chamado, pelo nível do grau |
| A barra de vida, quem caiu e o "-N" na reprise | `petSurvivalDraw`, `petQueenArcane` | também no cerco |

## O que os jogos do gênero ensinam

- **Avisa, reage, castiga** ([Salt & Steel, boss design](https://salt-and-steel.pages.dev/docs/15/boss-design)). O golpe
  sai no mesmo ritmo do ataque de longe, e a página já mostra a antecipação: a bola cresce na boca antes de sair.
- **O golpe no tanque e a onda em todos** são as duas formas clássicas de pressão de chefão nos jogos de grupo. A primeira
  pede quem segure. A segunda pede vida e cura em todos e pune o time só de vidro. Aqui é o jokenpô do dono: num só, vale o
  tanque; na onda, vale tirar mais antes de cair.
- **Num idle, a reação é a montagem do time**, não o dedo ([Game Developer, boss design](https://gamedeveloper.com/design/opinion-boss-design---tips-from-a-combat-designer)).
  Cair e voltar custa tempo, não a luta: o castigo é o dano que deixa de sair, como na Rainha.

## A escada

1. **Ajustar um número**: não serve. O momento mais forte continua sem tirar vida.
2. **Ligar (parte)**: o `disrupt` da arena passa a valer contra o chefão. O roubo de vida e o Vigor passam a valer no cerco.
3. **Recontextualizar (onde parou)**: o poder da Rainha e a volta em 10 s saem dela e vão para os doze.
4. **Estender**: duas tabelas pequenas, `BOSS_SHAPE` (a forma de cada um) e `boss_strike` (o dano pelo nível da luta).
5. **Criar**: nada. Nenhum recurso, nenhuma tela, nenhum chefão. O que sai: a regra que só a Rainha tinha virou a de todos.

## Onde o respawn faz sentido (decisão minha, dentro do pedido)

| Luta | Tira vida? | Cai e volta? | Por quê |
|---|---|---|---|
| O chefão de evento (de 6 em 6 h) | sim | sim, em 10 s | ninguém perde a luta (a vida é de todos), então cair custa dano, não a rodada |
| O chamado no covil (uma hora) | sim | sim, em 10 s | a vida é a do grau, e cair custa rodadas: é aqui que a dificuldade aparece |
| A Rainha das Doze | já tirava | já voltava | não muda (a quebra do Golpe firme não vale nela, para não mexer na calibragem dela) |
| A defesa de dez em dez (o chefão no caminho) | não | não | o bichinho não tem vida no caminho, e a defesa anda sozinha: dar vida a ele mexe no muro de todo mundo (veja "O que o dono decide") |
| A sobrevivência (Bosque, Abismo) | já mordia | não volta | cair de vez é a regra do lugar; o cerco num lugar de sobrevivência segue o cerco (volta) |

## As opções

| | O que é | A favor | Contra |
|---|---|---|---|
| **A (feita, recomendo)** | o golpe nos doze de cerco (evento e chamado), num só ou em onda, com a volta em 10 s e a quebra do Golpe firme | todas as builds ganham papel, sem parede: o pior caso perde 8,6 níveis do muro | é mais um ataque para a pessoa entender (a linha no encontro explica) |
| B | A, mais a defesa de dez em dez a partir do nível 1.000 (o chefão do caminho tira vida dos postos, que caem e voltam) | o chefão de todo dia também derruba | o muro anda para todo mundo; pede a medida do muro e a dos graus de 2.000 (`docs/bichinho-graus.md`), que acabaram de entrar |
| C | só o momento mais forte (mais atordoamento) | o menor movimento | continua sem tirar vida: é o que o dono disse que não basta |

## Os números (antes = `origin/main`; depois = com o golpe)

**O evento** (as forças igualadas): o que sobra do dano depois, e as quedas numa rodada (100 s, fase 1).

| Chefão | Forma | Só tanque | Só golpe | Só arcano | Trio com tanque | Trio golpe+golpe+arcano | Melhor trio antes → depois |
|---|---|---|---|---|---|---|---|
| Gosmatriz | onda | 100%, 0 | 97%, 1 | 90%, 2 | 90%, 2 | 91%, 2 | sem tanque → sem tanque |
| Dragão de Brasa | num só | 99%, 1 | 92%, 2 | 71%, 4 | **100%, 0** | 92%, 2 | sem tanque → sem tanque |
| Kraken | onda | 100%, 0 | 100%, 0 | 87%, 2 | 88%, 3 | 90%, 2 | com tanque → com tanque |
| Ent Ancião | num só | 98%, 1 | 92%, 2 | 73%, 4 | **100%, 0** | 88%, 3 | sem tanque → **com tanque** |
| Ave-trovão | num só | 99%, 1 | 87%, 2 | 78%, 4 | **100%, 0** | 82%, 4 | sem tanque → **com tanque** |
| Sombra Faminta | onda | 100%, 0 | 93%, 1 | 87%, 2 | 97%, 2 | 91%, 3 | com tanque → com tanque |
| Sapo-rei | num só | 98%, 1 | 67%, 2 | 72%, 4 | **100%, 0** | 82%, 4 | sem tanque → **com tanque** |
| Mamute de gelo | num só | 98%, 1 | 63%, 3 | 71%, 4 | **100%, 0** | 95%, 2 | sem tanque → **com tanque** |
| Escorpião-rei | num só | 99%, 1 | 91%, 2 | 83%, 4 | **100%, 0** | 94%, 2 | sem tanque → sem tanque |
| Grifo | onda | 100%, 0 | 100%, 0 | 86%, 2 | 100%, 0 | 83%, 5 | sem tanque → sem tanque |
| Devorador | onda | 100%, 0 | 86%, 1 | 88%, 2 | 88%, 2 | 86%, 3 | sem tanque → sem tanque |
| Golem | onda | 100%, 0 | 100%, 0 | 84%, 2 | 89%, 2 | 87%, 3 | com tanque → com tanque |
| **Média** | | 99% | 89% | 82% | 96% | 88% | **com tanque: 3 → 7 de 12** |

Antes, todas as colunas davam 100% e 0 quedas. O trio só de arcano (arcano, arcano, golpe) não é o melhor em nenhum,
nem antes nem depois.

**O covil** (as forças de verdade, os itens épicos de 300 a 1.050, para a beira andar pelo grau inteiro). Sozinho, no grau
da beira de antes: o que sobra do dano, as quedas por rodada e os níveis do muro perdidos (+10% de dano é perto de 1,3
nível).

| Chefão | Forma | Tanque | Golpe | Arcano | Quem tira mais, antes → depois |
|---|---|---|---|---|---|
| Gosmatriz | onda | 91%, 1,5, 1,4 nív | 77%, 2,8, 3,6 nív | 64%, 3,8, 6,1 nív | arcano → arcano |
| Dragão de Brasa | num só | 81%, 2,0, 3,0 | 64%, 4,2, 6,1 | 58%, 5,2, 7,5 | arcano → arcano |
| Kraken | onda | 83%, 1,5, 2,6 | 77%, 2,8, 3,5 | 64%, 3,8, 6,1 | arcano → arcano |
| Ent Ancião | num só | 78%, 2,0, 3,4 | 66%, 3,7, 5,7 | 54%, 5,2, 8,6 | arcano → **golpe** |
| Ave-trovão | num só | 84%, 2,0, 2,4 | 55%, 4,8, 8,2 | 64%, 5,2, 6,1 | arcano → arcano |
| Sombra Faminta | onda | 83%, 1,5, 2,6 | 72%, 2,8, 4,5 | 60%, 3,8, 7,2 | arcano → arcano |
| Sapo-rei | num só | 81%, 2,0, 3,0 | 64%, 4,3, 6,1 | 57%, 5,2, 7,7 | arcano → arcano |
| Mamute de gelo | num só | 79%, 2,0, 3,3 | 62%, 4,5, 6,7 | 55%, 5,2, 8,2 | arcano → **golpe** |
| Escorpião-rei | num só | 83%, 2,0, 2,6 | 68%, 4,0, 5,3 | 63%, 5,2, 6,4 | arcano → arcano |
| Grifo | onda | 80%, 1,5, 3,0 | 71%, 3,0, 4,8 | 65%, 3,8, 5,9 | golpe → golpe |
| Devorador | onda | 82%, 1,5, 2,8 | 72%, 3,2, 4,6 | 62%, 3,8, 6,6 | golpe → golpe |
| Golem | onda | 81%, 1,5, 2,8 | 70%, 3,0, 5,0 | 67%, 3,8, 5,5 | arcano → arcano |
| **Média (pior)** | | **2,7 (3,4) nív** | **5,4 (8,2)** | **6,8 (8,6)** | golpe 2 → 4, arcano 10 → 8 |

**As contas de verdade** (`scripts/bichinho_covil.py`, só leitura, e `--sem-golpe` para o antes; a beira de cada bichinho
sozinho no próprio lugar e em cinco outros): só o #72 desce um grau (XII → XI) no Vulcão, na Gruta e na Praia. Os outros
seis ficam onde estavam (#12 no L, #105 no XVIII, #114 no IV/V, #112 e #113 no III, #90 sem grau).

**A régua de sempre:** o muro da defesa (`bichinho_muro.py`) e a arena (`arena_balance.py`) não mudam. O golpe só existe no
cerco: a simulação da defesa e a da arena não passam por ele, e o teste confere que a defesa sem chefão continua sem vida e
sem quedas.

**O modelo:** fase 1, sem as mecânicas da semana, sem o laço, a rede no meio, sem amigos no covil. O evento usa as forças
igualadas (360 pontos e itens no nível 30), como o jogo. Ficaram de fora a fase 2 e a 3 (o ataque vem a cada 8 e 6 s: mais
quedas), a Rainha (não muda) e o tanque sozinho no covil. O tanque sozinho tira pouco, perde pouco e não é o melhor em
nenhum chefão: o lugar dele é no time.

## Os números escolhidos (dentro do pedido; o dono pode mexer)

| Constante | Valor | O que faz |
|---|---|---|
| `BOSS_ONE` | 30 mordidas | o golpe num só (a Rainha: 70); cada chefão pode ter o dele em `BOSS_TUNE` |
| `BOSS_AREA` | 12 mordidas | a onda, em cada um |
| `BOSS_SPRAY` | 15% | o respingo do golpe num só (o da Rainha) |
| `EVENT_BITE` | 500 | a mordida no evento (as forças são iguais para todos); no chamado, a de um monstrinho do nível do grau |
| `BOSS_BROKEN` | 10% | o poder quebrado pelo Golpe firme. Com 0%, o golpe vira o melhor sozinho em 8 de 12 e o arcano em 4; com 25% ou mais, volta ao 2 contra 10 de hoje |
| `QUEEN_DOWN` | 10 s | o tempo caído (o mesmo da Rainha) |

## O que muda para quem joga

- No chefão de evento e no chamado, o bichinho tem uma barra de vida. O poder do chefão tira um pedaço dela. Quem cai fica
  deitado com a contagem ("8s") e volta com a vida cheia. Às vezes aparece "quebrou!" em cima de quem quebrou o poder.
- O encontro ganha uma linha: "Poder num só" ou "Onda de poder", com o que ele faz e quem resolve.
- Quem tem Provocação no time segura o golpe dos seis que batem num só. É o motivo de chamar o tanque do amigo pelo
  Berrante.
- A defesa de dez em dez, a sobrevivência e a arena ficam como estão.

## As etapas (cada uma num commit)

1. O golpe no cerco, a volta, a quebra, a página mínima, os testes, a régua `scripts/bichinho_chefao_golpe.py` e o covil
   com `--sem-golpe` (este).
2. A arte, com o `bichinho-arte` (a lista abaixo). Antes de ir ao ar, o desenho mínimo já mostra a vida, quem caiu e o poder.
3. Se o dono quiser, a opção B: a defesa de dez em dez a partir do 1.000, medida com o muro e os graus.

## O que o bichinho-arte precisa desenhar

**Feito em 30/11/2026** (a etapa 2), com o pixelfx de referência, a pedido do dono: o golpe de cada chefão saindo do corpo
(a língua, a raiz, o jato; o Dragão, a Ave e o Escorpião pelo ataque de longe que já levava a coisa até o alvo), a onda
no chão em todos, a bola que estoura quando o Golpe firme quebra, a queda e a volta, o pedaço da vida que some em branco
e os dois ícones do encontro. O que é cada um e as regras estão em `docs/bichinho-arte.md`, seção 8, "O golpe que tira
vida". Em 04/12/2026, o golpe de cada chefão virou um desenho só, o mesmo no covil e na Reunião (a mesma seção, "O golpe de
cada chefão"), e o poder do elemento no alvo saiu: o estouro é o de cada um. A lista abaixo é o pedido de antes.

Os dados chegam na reprise (`GET /api/pet/defense` → `defense.replay`), desenhada em `petDefenseDraw` (`app.js`):

- **`replay.boss_strike`** (`"one"` ou `"area"`): a forma do golpe. Hoje os dois usam `petQueenArcane`, que sai da boca da
  Rainha ou do meio do topo (`[W/2, 40]`). Falta:
  - o golpe saindo do corpo de cada chefão (a boca do Dragão, o bico da Ave, a língua do Sapo, o ferrão do Escorpião, a
    raiz do Ent, a tromba do Mamute), com a antecipação de 0,6 s;
  - a **onda** como onda: um anel que sai do chefão e passa por todos, e não o raio num só com o respingo.
- **`replay.bites`** com o monstrinho `-1`: o dano do chefão em cada posto (`[t, -1, posto, dano]`). Dano negativo é a
  cura: a volta com a vida cheia e o Vigor. Hoje aparece o número e o risco de `petSurvivalDraw`.
- **`replay.post_out`** (`[caiu, posto, voltou]`): o bichinho caído (hoje, a pose triste a 45% e a contagem em texto). Falta
  o desenho da queda e o da volta (o brilho de quem se levanta).
- **`replay.post_hp`**: a vida cheia de cada posto (a barra em cima de cada um, a mesma da sobrevivência).
- **`replay.boss_log`** com `"interrompido"` (`[t, "interrompido", 0, [posto], -1]`): o Golpe firme quebrou o poder. Hoje é
  o texto "quebrou!". Falta a bola do poder estourando na boca do chefão e a faísca no bichinho que quebrou.
- **`defense.boss.strike`** (`label`, `text`, `shape`): a linha do encontro (`petEncounterHtml`). Pede um ícone próprio para
  "num só" e outro para "onda" (hoje é o `alvo`).

## Os riscos

- **O helper fraco** (um amigo de nível baixo num grau alto) cai a cada golpe. Ele não perde nada: só não ajuda, como hoje,
  e na reprise aparece caindo. Quem é chamado nunca perde nada.
- **A Rainha num lugar de sobrevivência** antes acabava a rodada quando todos caíam. Agora eles voltam, como nos outros
  lugares.
- **O atordoamento do sopro e da arrancada** agora vai em quem provoca, como o golpe: o tanque segura os dois.
- **O conflito com outras sessões:** este trabalho está em cima da `origin/main` de 30/11 (a1f493b, os graus). As mudanças não
  commitadas do checkout principal em `petdefense.py` são uma versão mais antiga do que já está na `origin/main` (o
  `special`, a `spell_guard` no `bite`, a caça). Quem for juntar as duas mexe nos mesmos trechos: o `event_turn` (o bloco
  da Rainha virou o de todos), o laço da volta (`QUEEN_DOWN`), o `hurt` (o roubo de vida no cerco) e o `kit` e o `fighter`
  (sem mudança aqui).

## O que o dono decide

1. **A, B ou C.** Recomendo A, já feita. A opção B, a defesa de dez em dez a partir do 1.000, mexe no muro de todo mundo
   logo depois dos graus: melhor esperar uma semana dos graus no ar.
2. **O peso do golpe.** No evento, o de golpe perde 11% e o arcano 18% sozinhos (`EVENT_BITE` 500). Recomendo começar
   assim e subir se ainda parecer pouco: com 300, ficava 5%, e o trio com tanque só ganhava em 5 dos 12.
3. **A quebra do Golpe firme.** Com 10%, o golpe sozinho no covil sobe de 2 para 4 chefões. Com 0% (a quebra apaga o poder),
   ele vai a 8 e o arcano cai a 4. Recomendo os 10%: o arcano continua o melhor sozinho, mas não em quase tudo.


## Cada chefão com o golpe dele: o Dragão (01/12/2026)

O dono jogou com o Taku contra o Dragão e não via a barra descer. O Taku não era o tanque. Sem ninguém provocando, o fogo
ia nele, que mais bate, e a cura dele (Vigor ×5 e a Raiz do Ent, 1,64% da vida por segundo) fechava tudo. Quando o
Brotinho (Folha, com Provocação) chegou, o fogo passou para ele, e ele caía na fase 3. As regras do dono:

- não tirar nada de quem investiu em cura: "apaga individualidade da construção da build";
- o golpe num só não deve matar o tanque: ele se sustenta, perdendo um pouco;
- na onda, quem investiu em cura não sofre, e quem não investiu sofre;
- "não calibre todos os chefes iguais, eles precisam ter sua individualidade também, alguns vão ser melhor mesmo sem tank
  outros não, alguns precisam de arcano pra derrotar". Uma primeira versão baixou o golpe dos seis de uma vez e foi
  desfeita: cada chefão tem o dele em `BOSS_TUNE`.

**O Dragão pede o tanque.** O Fôlego de fogo atordoa quem mais bate (a build de golpe), então o Golpe firme nunca quebra
a concentração dele. Por isso ele bate cerca de 1,5× mais que a Ave-trovão no Pico, onde o golpe quebra um terço dos
golpes. A regra dele: 15 mordidas em quem provoca e o triplo (`bare`) em quem não provoca. O respingo continua em 15%.

Na fase 1 / 2 / 3, a menor vida de cada um (tanque, golpe, arcano) e as quedas, com o dano das três fases (builds no
evento, `scripts/bichinho_chefao_golpe.py`):

| golpe do Dragão | com tanque | golpe+golpe+arcano | arcano+arcano+golpe |
|---|---|---|---|
| 30 em todos (antes) | 36/34/44, 4/7/21, 0/0/0 (3 quedas); 4.136 mil | 2, 5 e 8 quedas; 4.147 mil | 3, 5 e 6 quedas; 3.293 mil |
| 15 em todos | ninguém cai; tanque 75%, 59%, 31%; 4.341 mil | 1, 2 e 4 quedas; 4.629 mil | 1, 3 e 3 quedas; 3.587 mil |
| 15 no tanque, ×2 sem ele | ninguém cai; 4.341 mil | 2, 5 e 7 quedas; 4.174 mil | 3, 4 e 4 quedas; 3.386 mil |
| **15 no tanque, ×3 sem ele (agora)** | **ninguém cai; tanque 75%, 59%, 31%; 4.341 mil** | **4, 8 e 11 quedas; 3.696 mil** | **5, 10 e 12 quedas; 2.710 mil** |

Antes, o time sem tanque empatava com o time com tanque. Agora, o time com tanque tira 17% mais. Na sala de verdade, o
Brotinho tanqueando com a roda contra (Brasa vence Folha) fica em 85%, 74% e 48% (caía na fase 3). O Taku sozinho leva o
fogo triplo e perde de 47% a 87% da vida na rodada, mas a cura dele o segura acima de 90%: é o investimento dele.

**Mais forte, no mesmo dia.** O dono: "a queda não significa perder né, ele vai da respawn em algum tempo depois, então
pensando bem poderia aumentar até um pouco mais o dano do dragão". O golpe no tanque subiu de 15 para 20 (×3 sem tanque,
60). Fase 1 / 2 / 3:

| golpe no tanque | com tanque | sem tanque | Brotinho + Taku | Brotinho + Dante | Dante sozinho |
|---|---|---|---|---|---|
| 15 | ninguém cai; tanque 75%, 59%, 31% | 11 a 12 quedas na fase 3 | Brotinho 91%, 91%, 83% | 72%, 45%, 9% | cai |
| **20 (agora)** | **ninguém cai; tanque 62%, 41%, 2%** | 11 a 12 quedas | **88%, 82%, 65%** | **47%, 11%, cai na fase 3** | cai |
| 25 | o trio inteiro cai na fase 3 | 12 a 13 quedas | 85%, 68%, 48% | cai na fase 2 | cai |

O time com tanque continua tirando 17% mais que o melhor sem tanque (com 25, 15%). Sem tanque, o dano quase não muda de
15 para 20: o fogo triplo já derrubava. O Golpe firme do Taku alivia o Brotinho (65% na fase 3); o arcano ao lado dele não
quebra o fogo, e o Brotinho cai uma vez na fase 3 e volta.

Os outros onze chefões seguem no padrão, e os próximos ganham o golpe deles um de cada vez.
