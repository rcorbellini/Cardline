# A luta contra os chefões: onde cada um fica e o que o lugar muda (proposta, 03/12/2026)

O pedido do dono, depois da primeira Reunião dos Filhos (03/12, 15h, na Pedreira): "Pontos que não gostei todos se
embolaram no mesmo lugar, fico na dúvida se eles não deveriam estar livre"; "O taku ele deve ter range pra bater lá de
baixo na praça, pq ele iria ficar colado nos chefes?"; "Acho que precisamos rever essa mecânica de forma geral dos chefes,
pensa em alternativa, pesquisa opções e me traga".

## Resumo

Na luta de chefão (o de evento, o chamado, a Rainha e a Reunião), **o lugar de cada bichinho é só desenho**. O código diz
"o chefão todos alcançam, e o posto só diz onde ele fica na cena" (`petdefense.simulate` com `siege`; `siege_post` pela
ordem do time). Por isso o alcance não conta, ninguém tem motivo para ficar longe, e a cena empilha todos embaixo dos
chefões. Isso vai contra uma trava do dono: "nada deve ser só visual" (24/11).

Ao mesmo tempo, **a arena já resolve exatamente isso**: alcance de verdade, quatro posturas (avançar, guardar, cercar,
recuar), a Provocação que chama quem está perto e o golpe de longe que erra mais.

A recomendação era a **opção A**; **o dono escolheu a B** (o estilo da arena), desenhada no fim: o lugar passa a valer dentro da luta de cerco que já existe, ligando duas peças prontas
(o "de longe erra mais" da arena e a mordida pela vida da sobrevivência). A opção B, levar a luta do chefão para a arena,
fica como direção, se o lugar provar que importa. Ela juntaria os quatro chefões num sistema só, mas pede rebalancear todos.

## O que existe hoje, com números

A Reunião de 03/12, refeita rodada a rodada (`scripts/bichinho_reuniao_luta.py`, com as forças de agora):

| Bichinho | Rodadas | Quedas | Dano levado | Curou | Alvo do golpe |
|---|---|---|---|---|---|
| Taku (@cardline-adm) | 41 | 0 | 2,73 mi | 2,69 mi (o Vigor) | 246× |
| Dante (@frauches) | 41 | 0 | 2,07 mi | 2,01 mi (o Alento) | 235× |
| Bibi (@cardline-tester) | 41 | 4 | 2,22 mi | 1,22 mi | 380× |
| Brotinho (o único com Provocar) | 14 | 4 | 0,78 mi | 0,46 mi | 445× (todos do grupo dele) |
| Leiteiro | 35 | 48 | 2,88 mi | 0 | 428× |
| Breu (nível ~90) | 14 | 69 | 0,97 mi | 0,02 mi | 0× (cai na onda) |

O que os números dizem:

1. **O lugar não muda nada.** Todos batem no chefão de qualquer ponto, e o alcance (`reach`) é ignorado no cerco. O Taku
   tem alcance para bater de longe e fica colado, porque o desenho põe todos na faixa de baixo dos chefões.
2. **O perigo é tudo ou nada.** O golpe tira um valor fixo da vida: quem tem cura ou vida grande nunca cai (0 quedas em
   41 rodadas), e o fraco passa a rodada no chão (o Breu, 5 quedas a cada 100 s).
3. **O alvo é sorteado** (`live[int(t * 7) % len(live)]`), menos quando há alguém com Provocar. Com Provocar, ele
   segura tudo, mas **só dentro do grupo do irmão dele**. A Reunião simula um grupo por irmão, então o tanque no Kraken não
   protege quem bate na Ave (o Leiteiro levou 26 golpes por rodada sozinho).
4. **A cena junta seis num bolo.** Na Praça, que é maior, fica pior: os três chefes e os bichinhos no alto, e a praça
   inteira vazia embaixo (capturas em `scratchpad/cena/`, mandadas ao dono).

O resto que a primeira Reunião mostrou (fora desta proposta, mas na mesma conversa):

- a base das moedas pesa mais que a parte do dano (2% do dano levou 1.042; 47% levou 1.940);
- o Automático nunca reparte entre os irmãos;
- o bichinho chamado pode ser tirado com o "ir" comum sem avisar quem chamou.

## O que os jogos do gênero ensinam

- **Nos raides, o lugar é o papel.** O tanque fica de frente para o chefão, o corpo a corpo atrás, e quem bate de longe
  e cura se espalha a distância. O golpe em cone ou "na frente" é o que faz o lugar importar: ele pega quem está perto do
  tanque, e o de longe fica a salvo ([Engadget, "Understanding boss positioning"][eng]). A troca clássica: **quem bate de
  perto arrisca mais e bate mais; quem bate de longe perde dano quando é empurrado e não sofre isso** ([fórum da
  Blizzard][bz]; [Blizzard Watch][bw]).
- **A distância também é o tempo do tanque.** Com uma folga entre o chefão e o próximo alvo, o tanque tem tempo de
  provocar de novo antes de alguém frágil apanhar ([Engadget][eng]).
- **Nos auto battlers, o lugar sai do papel e o alvo sai do mais perto.** O tanque vai na frente, e o carregador de dano
  de longe atrás. Quase todo inimigo bate no mais perto e anda até ele quando está fora do alcance, e é isso que deixa
  o tanque proteger ([Mobalytics, posicionamento no TFT][tft]; [Prydwen, composição][pry]). Deixar qualquer um pular a
  linha de frente vira obrigatório, a menos que a fila de trás aguente ([itch.io][itch]).
- **No chefão de mundo dos jogos idle, o prêmio separa participar de rankear.** Um prêmio de quem participou, acessível,
  e um degrau maior no topo. Alguns usam um piso de dano para a participação não ser só "encostar". Outros dividem igual
  pelo resultado do grupo e limitam quanto um só tira, para não depender de um jogador ([Idle Moon Rabbit][imr];
  [Shakes & Fidget][sf]; [Pacmen, guildas][pac]).

A referência é argumento, não cópia: nada de nomes nem regras de outro jogo.

## A escada do reaproveitamento

1. **Ajustar um número:** não basta. O lugar é ignorado, então nenhum número o faz valer.
2. **Ligar o que existe:** é aqui que a opção A para. Três peças prontas:
   - o "de longe, erra mais" da arena (`petarena`: `FAR_MISS`, `pettalents.ranged`);
   - a mordida pela fração da vida da sobrevivência (`ATK_K`, `SURV_BITE`);
   - a Provocação que chama quem está perto (`TAUNT_REACH`, da arena).
3. **Recontextualizar:** a opção B leva a luta de chefão para a arena (`petarena.brawl`), que já anda em tempo real com o
   kit da defesa.
4. **Estender:** o cerco ganha a distância de cada um (o posto pela fileira do alcance).
5. **Criar:** nada. Não há regra nova, recurso novo nem tela nova.

## As opções

| | A: o lugar vale no cerco (recomendada) | B: a luta do chefão vira a arena | C: só a Reunião, o mínimo |
|---|---|---|---|
| O que muda | O alcance põe cada um a uma distância (curto na frente, longo atrás). O golpe num só vai no mais perto, ou em quem provoca. De longe, o golpe e o poder erram mais (a regra da arena). O golpe do chefão tira uma fração da vida, mitigada pela defesa e pela guarda. A Reunião vira um campo só: o Provocar vale contra os três irmãos. Na cena, cada grupo fica embaixo do irmão dele, com profundidade pelo alcance. | Os chefões entram na arena como lutadores gigantes. Movimento, posturas, Provocação por perto e recuo saem prontos. O evento, o chamado, a Rainha e a Reunião viram um sistema só, com contextos. | Na Reunião, os grupos ficam em colunas embaixo de cada irmão, e o Provocar vale contra os três. O resto fica igual. |
| O que resolve | O Taku fica longe e seguro e erra um pouco mais. O tanque segura na frente. Ninguém fica com 0 quedas, e o fraco não vive no chão. A cena se espalha. | Tudo o que a A resolve, com movimento de verdade (o "livres" do dono), e junta os quatro chefões (o candidato a fusão do mapa). | O amontoado da Reunião e o tanque que só protegia o próprio grupo. |
| Custo | Médio: `simulate` (siege), `siege_post`, a reprise e a página. Recalibrar o `BOSS_TUNE` com a régua. | Alto: rebalancear todos os chefões (a escala da arena é o Poder dos itens, em logaritmo, e a do cerco é a vida em pontos). A arena foi feita para 6 lutadores, e o evento tem até 30: o custo precisa ser medido. | Baixo. |
| Risco | O corpo a corpo puro sair perdendo. A recalibração dos golpes, cada chefão com a individualidade dele (`BOSS_TUNE`, o dono, 01/12). | Semanas de trabalho, e todas as calibrações de chefão (`docs/bichinho-chefoes-golpe.md`) refeitas. | Fica a trava quebrada: o lugar continua só desenho. |
| Pilar | O idle (o lugar escolhido pela build) e a personalidade (abaixo). | Os três. | — |

**A personalidade pesa (na A e na B):** a postura já existe na arena e pode decidir o lugar no chefão. O valente avança
para a frente, mesmo com alcance; o medroso fica atrás, mesmo corpo a corpo; o teimoso guarda a posição e não recua. Mais
forte no jovem e no adulto, como nas outras escolhas.

**Por que a A:** ela faz o lugar valer já, reaproveitando a calibração de hoje (o golpe de cada chefão, a multidão, a vida
da Reunião). Cada etapa se mede com a régua (`bichinho_reuniao_luta.py`) antes da próxima. A B fica como direção: se a A
mostrar que o lugar ficou interessante e o custo da arena com 30 aguentar, ela é o caminho para juntar os quatro chefões.

## As etapas da A (cada uma num commit, medida antes e depois)

1. **O alcance vira distância:** o posto de cada um no cerco sai do alcance (curto na frente, longo atrás). A distância
   entra no `pdist` do cerco, e de longe o golpe e o poder erram mais (a regra da arena). A medida: o dano de cada build
   na Reunião de 03/12, refeita, antes e depois. O alvo é o golpe de longe perder até uns 15%.
2. **O alvo é o mais perto:** o golpe num só do chefão vai em quem provoca e, sem ninguém, no mais perto (não mais no
   sorteado). A onda continua pegando todos, mais fraca atrás. A medida: o alvo do golpe por bichinho (a coluna da régua).
3. **O golpe pela vida:** o golpe do chefão tira uma fração da vida do alvo (a mordida da sobrevivência), e a defesa, a
   guarda e o tanque decidem quanto. A medida: as quedas por bichinho numa Reunião. O alvo é ninguém com 0 e ninguém
   passando a rodada no chão (o número, o dono escolhe).
4. **Um campo só na Reunião:** os três irmãos atacam o mesmo time, e o Provocar vale contra todos. O foco continua
   decidindo em quem cada um bate.
5. **A cena:** as colunas por irmão e a profundidade pelo alcance (com o `bichinho-arte`, que já está fazendo os
   protótipos das três disposições: colunas, pelo alcance e livres).

## Os riscos

- **O equilíbrio dos chefões:** o `BOSS_TUNE` foi calibrado com o alvo sorteado e o golpe fixo, e cada um precisa ser
  medido de novo (`scripts/bichinho_chefao_golpe.py`, `docs/bichinho-chefoes-golpe.md`).
- **A arena não muda:** a A só liga regras da arena no cerco, e a bateria (`scripts/arena_balance.py`) confere que nada
  vazou.
- **O tempo da luta:** o golpe de longe errando mais alonga a luta. A multidão (`crowd_k`) e a vida dos irmãos se
  conferem na etapa 1.

## A escolha do dono (03/12/2026): a luta no estilo da arena

"Gosto mais da ideia estilo arena, a personalidade lá já influencia na movimentação, mas mantém sempre atacando". E o que
ele sentiu na primeira Reunião, cada ponto conferido com números (a mesma Reunião, refeita com as forças de agora):

| O que o dono sentiu | O que a medida mostra | A causa |
|---|---|---|
| "o golpe em área do Kraken nem parece que empurrou e deixou os bichinhos lentos" | Empurra, sim: 28 empurrões e 28 lentidões por rodada no grupo dele. Mas o empurrão dura 1 s e a lentidão, 4 s | `BOSS_TUNE["kraken"]` (`push` 1,0, `drag` 4 s): curto demais para se ver |
| "não acho que temos um grupo tão forte assim pra derrubar algo de 5h em 1h" | A régua calculou 149 min com 4 bichinhos no mesmo foco, e levou 69 | A vida é medida por um bichinho de referência (`scripts/bichinho_reuniao.py`). Os talentos e os efeitos dos itens passam por cima das forças igualadas |
| "os poderes [...] dos chefes nem faziam cócega, mal derrubavam as contas fracas" | O maior golpe tira de 1% a 9% da vida do Taku, do Dante, da Bibi e do Brotinho; do Breu, 67% | O golpe é um número fixo (`boss_strike`: 6.000 na onda, 22.500 num só), igual para o forte e para o fraco |
| "a ave [...] glass cannon tinha que dar monte de porrada pra tirar dano" | Os três irmãos têm a mesma vida (100 pontos) e sentem o dano pela mesma conta | A vida do chefão não é simulada: o dano vira pontos (`event_points`), e só a fraqueza ao combo e as auras mudam |
| "o healer não parecia tá curando a ave" | A cura do Curandeiro é um desconto de 25% no dano que os irmãos sentem: nenhuma vida sobe na cena | A aura `curandeiro` em `boss_felt` |
| "o cara que defende [...] em enrage full sendo tank caiu no mesmo tempo" | Sozinho e com fúria, o Escudo tira 20% da vida do Taku por rodada; com os três de pé, eram 38%. O Golpe firme corta o poder dele 22 vezes por rodada | O último fica "ferido" (+25% de dano levado). A fúria só apressa o ataque de longe, e o Escudo não tem vida a mais |
| "a ordem pareceu pouco importar [...] a personalidade e build [...] e a de cada Boss também não" | — | Todos os pontos acima juntos: a vida igual, o golpe fixo, a cura invisível e o lugar que é só desenho |

O que fica: as forças igualadas no evento (25–26/11, para quem é novo lutar junto), o foco da conta, o prêmio pela presença
de 03/12 e a queda que não é perder (quem cai volta).

### O desenho: a Reunião na areia (a opção B)

A luta passa a ser a da arena (`petarena.brawl`, em tempo real, com o kit da defesa). Os bichinhos ficam todos de um lado,
sem alianças entre eles, e os três irmãos do outro, como lutadores gigantes. Medido: 30 bichinhos na areia rodam 100 s de
luta em 0,15 s. O que a arena já traz pronto:

- o alcance de verdade: quem bate de longe fica longe e erra mais (`FAR_MISS`);
- as posturas que a personalidade escolhe (o valente avança, o medroso cerca de longe), sempre atacando;
- a Provocação, que chama quem está perto;
- quem cai volta.

O que cada irmão ganha, pelo papel e pela lore dele:

| Papel | Na areia | O que pede de quem joga |
|---|---|---|
| **Escudo** | A vida maior, a guarda, provoca quem bate de perto e blinda os irmãos que estão perto dele | Derrubá-lo primeiro tira a blindagem, mas é o mais demorado |
| **Curandeiro** | Cura os irmãos de verdade, em pulsos, com a vida subindo na barra. Vida média, fica atrás | Derrubá-lo primeiro para a cura e os combos (ele está nos dois pares) |
| **Golpe** | O glass cannon: pouca vida e pouca defesa, mas bate muito e vai no de trás (o mais forte ou o de longe) | Derrubá-lo primeiro derruba menos gente |

E as regras de chefão que fazem a ordem importar:

- **O golpe pela vida do alvo:** cada golpe tira uma parte da vida, como a mordida da sobrevivência. A defesa, a guarda e o
  tanque decidem quanto. O forte também sente, e o tanque passa a ser o papel de quem segura.
- **A fúria de verdade:** cada irmão que cai deixa os outros mais fortes (o ritmo e o dano). O último fica em fúria
  completa, o mais perigoso da luta, e o "ferido" sai.
- **O efeito que se vê:** o empurrão e a lentidão do Kraken, a tinta e o atordoamento duram o bastante para aparecer.
- **O combo dos chefões com aviso:** um pulso de aviso antes (o momento e a resposta, `MOMENTS`), e então ele dói de
  verdade em quem ficou junto. O amontoado vira um erro, não o normal.
- **A vida acompanha quem está lá:** a vida de cada irmão sai da força real dos presentes (o dano da arena deles), e não de
  um bichinho de referência.

### As etapas (cada uma num commit, medida antes e depois)

1. **A régua primeiro:** um script que roda a Reunião na areia com os bichinhos reais e mede, para cada uma das seis
   ordens de derrubada, o tempo, as quedas por bichinho e o dano por build (tanque, golpe, arcano). Nada muda no jogo. Só
   segue se: a ordem mudar o resultado, nenhuma ordem vencer sempre e cada build tiver uma parte parecida.
2. **Os irmãos na areia:** os papéis e as regras acima, num contexto de chefão da arena (`ctx` "pvm"), sem mexer na arena
   de PvP (a bateria `scripts/arena_balance.py` confere).
3. **A Reunião passa a usar a areia:** a vida, o prêmio, a presença e o foco continuam. A rodada de 100 s vira um trecho de
   luta da arena.
4. **A página:** a cena da Reunião desenhada a partir da reprise da arena, que já tem desenho, com os três gigantes (com o
   `bichinho-arte`).
5. **Depois, se a Reunião provar:** o chefão de evento comum, o chamado e a Rainha passam para a mesma luta. São os quatro
   chefões num sistema só, o candidato a fusão do mapa. É outra decisão do dono.

### O que o dono decide

1. **O tempo-alvo:** com o grupo típico (4 a 6 contas como as de hoje), quanto deve durar? A recomendação é de 2 a 3 horas,
   dentro da janela de 5: dá tempo de chegar, e as três quedas não ficam garantidas.
2. **As quedas-alvo:** quantas por hora para um forte e para um fraco? A recomendação é de 2 a 5 para o forte e no máximo
   15 para o fraco. Hoje são 0 e 69 em 14 rodadas.
3. **Começar só pela Reunião** e levar os outros chefões depois (a recomendação), ou todos juntos?
4. À parte: a base das moedas da Reunião (1.000 fixas contra 2.000 pela parte do dano) continua assim?

## O simulado da luta solta (03/12/2026, o pedido do dono)

O dono: "faz o simulado não na arena, pq essas cenas vão mudar, vão todas ficar no formato da praça; solta os chefes estilo
arena também e solta os bichos estilo arena, onde tem dois times [...]; podemos manter o nivelamento em um teste e outro sem
nivelar". E o que cada chefão precisa ser: o porradeiro dói (e mais porradeiros doem mais), quem fica no combo dos chefes
apanha, o que cura cura à vista, o tanque aguenta e puxa o agro, e quem está no Automático fica no agro dele.

**A régua:** `uv run python scripts/bichinho_reuniao_livre.py [--minutos 120] [--ordens]`. É um protótipo para medir, e o
jogo ainda não mudou:
- o campo em pé (70 × 110), os irmãos em cima e os bichinhos chegando por baixo;
- os bichinhos com as forças da arena, sempre atacando, e a distância pela personalidade;
- cada irmão com o kit do papel: o Escudo provoca o Automático a cada 12 s e blinda os irmãos perto dele; o Curandeiro
  fecha um quarto das feridas dos irmãos a cada 5 s, à vista; o Golpe tem 60% da vida, sente 30% a mais e vai atrás de quem
  está mais longe;
- o combo dos irmãos avisa 2 s antes e cai no bolo mais cheio;
- a fúria cresce a cada queda.

O golpe dos irmãos se mede pela vida do bichinho do meio da sala. A vida deles é a que faz a luta da sala, com o foco do
dia, levar 2 h. Os números mudam alguns minutos de uma rodada para outra, porque a fome e o humor dos bichinhos são lidos na
hora. Os seis bichinhos e o trio (Golem, Kraken e Ave-trovão) são os da Reunião de 03/12.

### Os bichinhos, nivelados e sem nivelar

| | Taku | Dante | Bibi | Leiteiro | Brotinho | Breu |
|---|---|---|---|---|---|---|
| Vida nivelada | 2.671 | 1.202 | 2.692 | 1.246 | 2.128 | 692 |
| Dano por segundo nivelado | 2.485 | 700 | 49 | 100 | 45 | 90 |
| Vida sem nivelar | 380.521 | 148.307 | 96.579 | 44.287 | 36.439 | 13.007 |
| Dano por segundo sem nivelar | 238.977 | 85.358 | 553 | 3.426 | 180 | 453 |

O nivelamento iguala as forças e o nível dos itens, mas não os talentos: mesmo nivelado, o golpe do Taku é 347, contra 29 a
75 dos outros.

### A luta com o foco do dia (três no Curandeiro, os outros no Automático)

| | Nivelado | Sem nivelar |
|---|---|---|
| As quedas dos irmãos | Kraken 39 min, Ave 52, Golem 120 | Kraken 36 min, Ave 51, Golem 120 |
| A parte do dano (Taku, Dante, os outros) | 71%, 22%, 7% | 64%, 31%, 5% |
| Quedas por hora do Taku e do Dante | 30 e 101 | **0 e 0** |
| Quedas por hora do Leiteiro, do Brotinho e do Breu | 160, 103 e 146 | 12, 130 e 33 |
| O maior golpe levado, do Taku ao Breu | 16% a 121% da vida | **1%** a 266% |
| A cura do Curandeiro | 35% da vida dele | 34% |
| Os do Automático puxados pelo Escudo | 281 a 390 vezes cada | até 530 |

Também sem nivelar, **com o golpe medido pelo segundo mais forte:** o Taku e o Dante continuam sem cair (o maior golpe tira
3% e 6% da vida), e o Breu cai com um golpe de 573% da vida dele.

E **com a vida fixa** (a mesma da sala nivelada): sem nivelar, o grupo derruba os três em **3 minutos**.

### A ordem (todos no mesmo foco, na ordem)

| Ordem | Nivelado: tempo, quedas dos bichinhos | Sem nivelar: tempo, quedas |
|---|---|---|
| Escudo, Curandeiro, Golpe | 107 min, 901 | 99 min, 419 |
| Escudo, Golpe, Curandeiro | **106 min**, 713 | **99 min**, 380 |
| Curandeiro, Escudo, Golpe | 124 min, 1.044 | 114 min, 486 |
| Curandeiro, Golpe, Escudo | 124 min, 1.041 | 121 min, 631 |
| Golpe, Escudo, Curandeiro | 119 min, **465** | 105 min, **315** |
| Golpe, Curandeiro, Escudo | 137 min, 1.253 | 126 min, 547 |
| Todos no Automático | 118 min | 128 min |

### O que o simulado mostra

1. **Sem nivelar, nenhum chefão dói no forte sem apagar o fraco.** A vida vai de 13 mil a 380 mil (29 vezes), e o dano por
   segundo de 180 a 239 mil. Medindo pelo do meio, o Taku e o Dante nunca caem; medindo pelo forte, o fraco cai com um golpe
   só. Com a vida fixa, o grupo sem nivelar acaba com tudo em 3 min. **A recomendação é manter o nivelamento também na
   Reunião**: é ele que deixa o "precisa doer" valer para todos.
2. **Nivelado, todos sentem:** o Taku cai 30 vezes por hora e leva golpes de 16% da vida. O tanque, o Curandeiro e o
   porradeiro aparecem: o Automático fica no agro do Escudo, o Curandeiro recupera um terço da vida dele à vista, e a
   arrancada do Golpe pega quem está atrás.
3. **A ordem importa, e há duas boas por motivos diferentes.** O Escudo primeiro é a mais rápida, porque tira a blindagem e
   o puxão. O Golpe e depois o Escudo derrubam menos bichinhos, porque tiram o porradeiro cedo. O Curandeiro primeiro é a pior
   nas duas: ele fica atrás, blindado pelo Escudo. Isso tem de ser equilibrado no kit, para não virar "sempre o Escudo".
4. **O dano continua concentrado mesmo nivelado** (o Taku faz 71%), porque os talentos e a build passam por cima. É o que o
   dono pediu: a build pesa. Mas os tanques (a Bibi e o Brotinho) somam 1% cada, e o trabalho deles na luta é segurar. A
   régua ainda não mede quanto golpe eles tiraram dos outros.
5. **O perigo do protótipo está alto:** os fracos caem de 100 a 160 vezes por hora nivelados, uma a cada meio minuto. O
   dono não pôs limite nas quedas, mas um bichinho sempre no chão não joga. O tamanho do golpe dos irmãos é o botão
   (`KITS`, `PAIR_K`), a ajustar com o dono vendo a cena.
6. **O combo dos irmãos quase não pega** (3% do dano dos irmãos): no protótipo, os bichinhos se espalham e metade sai no
   aviso. Na cena de hoje, com todos amontoados, ele pegaria todos.

### O que o dono decide

1. Manter o nivelamento também na Reunião (a recomendação, pelo item 1)?
2. O tamanho do golpe dos irmãos: o protótipo está em 8% a 38% da vida do bichinho do meio por golpe. Ver na cena antes de
   fixar?
3. Seguir para a etapa 2 (os irmãos soltos no jogo, com estes kits) com a cena no formato da Praça, junto com o
   `bichinho-arte`.

## A luta solta no jogo (03/12/2026, "vamos nivelar e executar")

O dono respondeu às três perguntas do simulado: a Reunião segue **nivelada**, a luta solta **vai para o jogo**, e a próxima
Reunião (terça, 08/12, às 19h) fica **na Praça** (`petreunion.HOSTS`), para ele ver a cena no mapa novo e acertar o tamanho
dos golpes vendo. O trio dela: o **Mamute de gelo** (Escudo), a **Gosmatriz** (Curandeiro, a dona da Praça) e o
**Devorador do abismo** (Golpe).

### A escada

Parou em **estender**: o motor é o do simulado, que já tinha a aprovação do dono, e entrou na Reunião. As peças que já existiam:
- as forças da arena (`petarena.fighter`), com o nivelamento do evento (`EVENT_STATS`, `EVENT_LEVEL`);
- o "de longe erra mais" (`FAR_MISS`), a chance de acertar e a defesa da arena;
- a roda dos elementos e a fraqueza ao combo (`petdefense.weakness`);
- o time do evento (`petdefense.team`) e a regra da multidão (`crowd_k`);
- o foco, a presença, o prêmio e a vida em pontos (100 por irmão) da Reunião;
- o golpe de cada chefão (`BOSSES[...]["skill"]`), que deixa de ser só texto.

A luta antiga continua no código (`petdefense.simulate` com `extra` e `boss_combo`), sem uso no jogo, só para as réguas
antigas. Ela sai depois da terça, se a nova provar.

### Como fica (`petreunion.fight`)

A cada rodada (100 s), a sala luta um trecho no campo em pé (70 × 110, como a Praça). Na sala estão o bichinho da conta e
os acordados das contas que ela vê no lugar, com as forças da arena niveladas (`brawler`), todos sempre atacando. A
personalidade decide a distância. Cada conta simula a rodada dela e leva o dano do próprio bichinho em cada irmão, menos o
que a cura devolveu, como pontos de vida (`HP_UNIT`, com a regra da multidão).

| Irmão | O papel (`KITS`) | O golpe dele, pela lore (`SKILLS`) |
|---|---|---|
| Mamute de gelo (Escudo) | 1,8 de vida, sente 60% do dano, vai na frente. A cada 12 s, chama por 8 s quem está no Automático até 35 de distância. Blinda os irmãos até 18 dele (eles sentem 70%) | O pisão: a cada 10 s, 8% da vida do bichinho do meio em quem está a 18, e 2 s atordoado |
| Gosmatriz (Curandeiro) | Fica na ponta do alcance dela, longe de quem chega. A cada 5 s fecha um quarto das feridas dos irmãos perto dela, no mais ferido (nela mesma, a metade), com a vida subindo na barra | A ninhada: a cada 12 s, até três crias (no máximo seis de pé), cada uma com a vida de 2,5 s do dano da sala inteira, que batem em quem está perto. Enquanto houver uma, ela sente a metade. O poder em área limpa as crias |
| Devorador do abismo (Golpe) | 0,6 de vida, sente 130%. Bate a cada 1,2 s (13% da vida do meio) em **quem mais bateu nos irmãos nos últimos segundos** (a ameaça). A cada 8 s, a arrancada (38%) em quem mais ameaça | O escuro: a cada 10 s some por 3 s (só o poder e o combo acertam) e come quem cai perto dele (meio ponto de vida) |

O resto do kit:
- **O combo dos irmãos vizinhos:** a cada 24 s, avisa 2 s antes e cai no bolo mais cheio (30% da vida do meio, mais 35% por
  irmão de porrada de pé). Quem vê a tempo sai; o lento e o valente saem menos.
- **A fúria:** cada irmão caído deixa os outros 35% mais fortes e 20% mais rápidos. O último fica em fúria completa.
- **A queda:** quem cai volta 10 s depois, pela entrada.
- **Os outros golpes da lore**, para os próximos trios: o sopro (o mais perto fica 2 s sem bater), a tinta (erra a metade
  por 3 s; a do Kraken também empurra), as raízes (presos por 2,5 s) e a arrancada (a Ave e o Grifo, mais vezes).

### O que mudou do simulado, medido

- **O Devorador comia 3 pontos por queda e ficava imortal** (com os fracos caindo, ele se curava mais do que perdia). Passou
  a meio ponto.
- **O Golpe ia sempre no de mais longe**, o Breu (183 quedas por hora). Os fortes não caíam nunca. Agora ele vai em quem mais
  ameaça: o Taku e o Dante passam a sentir o porradeiro.
- **O Escudo fazia 76% do dano** e derrubá-lo antes do Golpe vencia no tempo e nas quedas, a "única coisa que vale a pena".
  O dano foi do tanque para o porradeiro, que é quem tem de doer.
- **O Curandeiro primeiro era uma armadilha** (o Escudo o blindava de longe e ele se curava inteiro). A blindagem ficou mais
  curta (18), e nele mesmo a cura sai pela metade, mas continua à vista.
- **O Curandeiro parado atrás podia passar a rodada sem bater**, e o dono já tinha reclamado de chefão sem poder ("eles tão
  sem animação? Ou tão sem poder?"). Agora ele fica na ponta do alcance dele.
- **Os bichinhos ficavam colados** (a 5 um do outro, e cada um tem cerca de 10 de largura no campo): a distância mínima
  (`SEP`) subiu para 8. A luta leva o mesmo tempo (122 min contra 120) e as ordens não mudam.
- **As crias tinham a vida medida pela vida dos bichinhos:** uma sala pequena passava a rodada nas crias e nunca chegava na
  mãe. A vida delas passou a ser medida pelo golpe da sala (4 golpes do bichinho do meio).
- **As crias estouravam antes de aparecer** (04/12/2026, o dono, vendo as capturas: "não dá pra ser assim, as crias podem ter
  mais vidas"): com 4 golpes do bichinho do meio, o Taku (410 por golpe) e o Dante (411 de poder em área a cada golpe)
  estouravam cada uma de uma vez. A vida delas passou a ser medida pelo dano por segundo da sala inteira (`BROOD["hp"]`, 2,5
  s), o degrau "ajustar um número": a ninhada toma o mesmo pedaço da luta na sala forte e na fraca, e nenhum bichinho forte
  as estoura no primeiro golpe. A medida (`scripts/bichinho_reuniao_livre.py`, que agora mostra as crias), com a sala de
  03/12 contra o trio da Praça, no mesmo instante:

  | | Antes (4 golpes do meio) | Agora (2,5 s da sala) |
  |---|---|---|
  | Quanto vive uma cria (a mediana) | 0,4 s | 3,8 s |
  | Crias que estouram em menos de 1 s | 94% | 0% |
  | A ninhada de pé (da luta) | 1% | 15% |
  | A Gosmatriz cai aos | 28 min | 48 min |
  | O trio cai em | 108 min | 127 min |
  | Quedas por hora (Taku, Breu, Leiteiro, Brotinho) | 12, 31, 80, 14 | 14, 29, 77, 17 |
  | O dano das crias nos bichinhos | 0% | 1% |

  Pelo tamanho da sala (`--salas`: só a Gosmatriz, todos mirando nela; a sala de 03/12 e pedaços dela, pelo dano por
  segundo):

  | A sala | Ela cai em (antes → agora) | A cria vive | A ninhada de pé |
  |---|---|---|---|
  | A sala inteira | 20 → 30 min | 0,2 → 3,2 s | 2% → 32% |
  | O mais forte sozinho | 37 → 40 min | 2,0 → 3,0 s | 17% → 25% |
  | O mais fraco sozinho | não cai em 5 h, nas duas | 10 → 5,2 s | 91% → 60% |
  | O mais forte e os três mais fracos | 48 → 87 min | 0,4 → 3,6 s | 2% → 56% |
  | Os quatro mais fracos | não cai em 5 h, nas duas | 1,4 → 4,8 s | 15% → 50% |

  A sala fraca ficava presa nas crias e agora fica menos. O preço está na sala misturada: as crias andam até o bichinho mais
  perto, que costuma ser um fraco, e o forte só as pega quando elas entram no alcance dele; ali a mãe leva quase o dobro do
  tempo. Na Reunião inteira, o trio leva 19 min a mais. As ordens ficam na mesma posição (derrubar a mãe primeiro, depois o porradeiro e o tanque por
  último é a melhor: 123 min; a segunda, Curandeiro → Escudo → Golpe, 130; a melhor que não começa pela mãe, 138). Antes a
  diferença entre começar pela mãe e pelo porradeiro era de 2 min; agora é de 15, porque deixar a mãe de pé deixa a ninhada
  no caminho. O trio voltou para perto das 2 h calibradas (os bichinhos da sala ficaram mais fortes desde 03/12: antes da
  mudança, a luta já tinha caído para 108 min).

### A régua (`scripts/bichinho_reuniao_livre.py --ordens`)

A sala de 03/12 (6 bichinhos, nivelados, com o foco de cada conta naquele dia) contra o trio da Praça, `HP_UNIT` 3,7 milhões.
Os números mudam alguns minutos de uma vez para outra, porque a fome e o humor são lidos na hora.

| | Taku | Dante | Breu | Leiteiro | Bibi | Brotinho |
|---|---|---|---|---|---|---|
| O foco | Curandeiro | Curandeiro | Automático | Automático | Curandeiro | Automático |
| A parte do dano | 71% | 24% | 2% | 1% | 1% | 1% |
| Quedas por hora | 9,5 | 0,5 | 23 | 60 | 0 | 12 |
| O maior golpe (da vida dele) | 11% | 45% | 68% | 34% | 6% | 14% |
| Puxado pelo Escudo | — | — | 510 | 457 | — | 536 |

- **As quedas dos irmãos:** a Gosmatriz aos 30 min, o Devorador aos 50 e o Mamute aos 120. Todos no Automático: 135 min.
- **O dano dos irmãos nos bichinhos:** a onda 33%, o pisão 32%, o golpe 16%, a arrancada 11%, o combo dos irmãos 9%.
- **A cura à vista:** a Gosmatriz recuperou 15 pontos (de 100) enquanto caía; o escuro comeu 22.
- **O combo dos irmãos:** 275 acertos em bichinhos; 114 saíram a tempo. As crias: 420 na luta.
- **O trio de 03/12** (Golem, Kraken, Ave), com o mesmo `HP_UNIT`, cai em 103 min.

| A ordem (todos na mesma) | O tempo | As quedas dos bichinhos |
|---|---|---|
| Escudo → Curandeiro → Golpe | 142 min | 372 |
| Escudo → Golpe → Curandeiro | 137 min | 267 |
| Curandeiro → Escudo → Golpe | 132 min | 366 |
| **Curandeiro → Golpe → Escudo** | **118 min** | 226 |
| Golpe → Escudo → Curandeiro | 133 min | 286 |
| Golpe → Curandeiro → Escudo | 120 min | **217** |

A ordem ensina a deixar o tanque por último e derrubar o porradeiro cedo. Gastar o começo no Escudo custa até 25 min e de
40% a 70% mais quedas, e deixar o Golpe de pé até o fim custa as quedas. As duas melhores ficam a 2 min uma da outra, uma
mais rápida e a outra com menos quedas, e nenhuma vence sempre. O dano segue concentrado nos talentos (o Taku faz 71%), e os
tanques continuam sem número de quanto seguraram.

### A reprise (para a cena)

`petdefense.view` traz, durante a Reunião, `replay` com `free: true`: a rodada de todos (`petlive.scene`, desde
05/12/2026 a mesma para quem está no lugar, com as ações ao vivo até agora). Os tempos vão de 0 a `time` (100 s), e o
campo é `field` (70 de largura, 110 de altura; y cresce para baixo, os irmãos em cima). `i` é a posição do bichinho em
`tracks` e em `team`: os da sala, na ordem do número deles, e depois quem entrou no meio, na ordem em que entrou.

| Chave | O que traz |
|---|---|
| `tracks[i]` | O caminho do bichinho: `[t, x, y, vida de 0 a 1]` a cada 0,6 s e nos pulos |
| `pets[i]` | `{pet, bro, auto}`: o irmão do foco dele e se está no Automático |
| `bros[k]` | `{k, role, key, skill, skill_label, down, wave_r, skill_r, pts, track}`: o caminho do irmão `[t, x, y, vida em pontos de 100]`. `down` é o irmão que já tinha caído. `wave_r` e `skill_r` são o raio da onda e o do golpe da lore (0 é um alvo só); `pts`, os pontos de vida por unidade de dano (a cena mostra a cura no mesmo número dos golpes) |
| `brood[j]` | A cria `j`: `{of, born, down, track}` |
| `shots` | O golpe de um bichinho: `[t, i, alvo, tipo, dano]`. O alvo é o irmão `k`, ou `10 + j` para a cria. O tipo: 0 golpe, 1 crítico, 2 poder, 5 combo, 3 errou e 6 atravessou quem sumiu no escuro (os dois sem dano, só para a cena) |
| `hits` | O golpe de um irmão: `[t, de onde, tipo, [[i, dano], ...]]`. De onde: `k`, `-1` (o combo dos irmãos) ou `10 + j` (a cria). Os tipos: `golpe`, `onda`, `arrancada`, `combo`, `cria`, e o golpe da lore (`pisao`, `sopro`, `tinta`, `raiz`) |
| `heals` | `[t, quem cura, quem recebe, pontos]` |
| `taunts` | `[t, k, [i...], até]`: o Escudo chamou esses |
| `tells` | `[t, estouro, x, y, raio, [k, k], combo, nome]`: o aviso do combo dos irmãos |
| `fx` | `[t, i, efeito, até]`: `stun`, `disarm`, `blind`, `root`, `push` (com lentidão) |
| `dashes` | `[t, k, x0, y0, x1, y1, i]`: a arrancada |
| `hides` | `[t, k, até]`: o irmão no escuro |
| `eats` | `[t, k, i, pontos]`: quem some comeu quem caiu |
| `broods` | `[t, k, [j...]]`: a ninhada |
| `downs`, `ups`, `bro_downs` | `[t, i]` e `[t, k]`: quem caiu e quem voltou |
| `boss_r`, `guard_r`, `taunt_r` | O tamanho de um irmão (os raios dos golpes contam até a borda dele), o alcance da blindagem do Escudo e o do chamado |
| `joins`, `leaves` | `[t, i]`: quem chegou no meio da rodada (o caminho dele começa nesse segundo, pela entrada) e quem foi embora (a luta ao vivo) |
| `aims` | `[t, i, k]`: a troca de foco da conta do bichinho `i`, para o irmão `k`, nesse segundo |

No chefão (o de evento, o chamado e a Rainha), a reprise da defesa traz também `post_moves` (`[t, posto, "entra" ou
"sai"]`), e `team[i]` traz `join` e `leave` (o segundo) e, para quem a conta não vê, `anon` com o desenho em `look`.

### O que o dono decide (depois de ver na terça)

1. **O tamanho dos golpes:** os fracos que ficam no Automático caem de 13 a 60 vezes por hora, puxados pelo Escudo. O Taku
   cai 8 vezes por hora, pelo porradeiro. Ver na cena e dizer se dói o bastante ou se dói demais.
2. **O tempo:** com a sala de 03/12, cerca de 2 h. Mais gente encurta pouco (a regra da multidão).
3. **Depois da terça:** aposentar a luta antiga e levar a nova ao chefão de evento, ao chamado e à Rainha (a etapa 5).

## O chefão de evento na luta solta (05/12/2026)

O pedido do dono, já aprovado: o chefão de evento (o periódico, `petdefense.boss_at`) sai do cerco (`simulate` com
`siege`: os bichinhos parados nos postos e o chefão no meio) e passa a lutar na luta solta da Reunião (`petreunion.fight`),
com um chefão só. Ele achou o covil "travado e não com movimentação livre igual arena". A ordem: primeiro o chefão de
evento, depois o covil e depois a Rainha. Esta seção é só o de evento.

**O que mudou depois da proposta (07/12/2026, as decisões do dono):** nada de peso no golpe ("uma regra só para toda luta
livre"), nada de vida por chefão ("deixar o papel decidir") e, no lugar dos dois, **a defesa da arena em cada chefão**, coerente
com a lore, o papel e o momento dele. O kit inteiro da arena entrou na luta solta, e a dureza do papel (o Escudo sentia 60% e o
Golpe 130%) saiu. Os números de agora estão em "A defesa de cada chefão (07/12/2026)", no fim desta seção; o resto ficou como
o registro da proposta de 05/12.

### Resumo (a proposta de 05/12)

- **A luta:** a da Reunião, com um irmão só, no meio do campo em pé, com o papel da lore dele (`ROLE_OF`, o mesmo da
  Reunião: o mesmo chefão luta igual nos dois eventos). Do cerco vêm junto o momento, a fraqueza ao combo, as mecânicas da
  semana, as fases (que viram a fúria), a tinta grossa do Kraken e o fogo sem Provocação do Dragão. Ficam de fora os
  postos, o golpe fixo (`EVENT_BITE`) e o "ferido".
- **A conta da vida não muda de forma:** cada conta continua tirando `event_points(a parte dela) × crowd_k(N)` da mesma vida
  (195,8). Mudam dois números da régua, porque a luta solta mede o dano em outra escala: o expoente (0,23 → 0,35) e a
  referência (94.498 → 2.900). Com eles, a mediana do tempo de queda de hoje se mantém em todos os tamanhos de sala, com
  até 9% de diferença.
- **Para as builds ficarem como hoje:** o golpe comum chega com 35% no chefão de evento (o `SOLO_K` do cerco, que hoje
  vale 15% para o golpe e o poder, recontextualizado). Sem isso, a luta solta faz do golpe a build dominante (1,54 contra
  1,02 do arcano).
- **Três chefões com a vida ajustada:** o Mamute (0,75), o Golem (0,8) e a Ave-trovão (1,2). Nos outros nove, o papel
  muda o tempo em até 19%.
- **A escada parou em recontextualizar**, com três pedaços de estender. Não se cria nada.

### O que existe hoje, com números

A régua nova (`scripts/bichinho_evento_solto.py`) roda as duas lutas com o motor do jogo. Ela usa os nove bichinhos vivos do
banco (só para ler), acordados, em salas de 1, 3, 6 e 10, contra as próximas três aparições de cada chefão, com as
mecânicas da semana sorteadas de verdade (36 eventos). O cerco é o de `petlive` de hoje (`simulate(siege, shared)` e a
conta de `_close_boss`).

**O cerco confere com o banco:** o Dante sozinho cai o chefão em 47 min no modelo, e caiu em 48 e 40 min de verdade (05/12
na Pedreira e 04/12 no Pântano). Nas salas de 3 a 5 contas com ele (de 04 a 06/12), os chefões caíram em 43 a 52 min. O
modelo dá 55 min com 3 e 37 com 6.

| O que o cerco tem | Onde | Na luta solta |
|---|---|---|
| O lugar de cada um é o posto, e o chefão todos alcançam | `siege_post`, `SIEGE_ROW`, `SIEGE_U` | Sai: cada um anda, e a personalidade decide a distância (`brawler`, `pref`) |
| O golpe que tira vida: num só (6 chefões) ou em todos (6), fixo, `EVENT_BITE` × `BOSS_ONE`/`BOSS_AREA`, no ritmo da fase (`EVENT_EVERY` 12, 8 e 6 s) | `boss_strike`, `BOSS_SHAPE` | Sai: o kit do papel (`KITS`) e o golpe da lore (`SKILLS`), pela vida do bichinho do meio da sala, como na Reunião |
| O jeito de cada chefão (`BOSS_TUNE`): o fogo triplo do Dragão em quem não provoca; a tinta grossa, o empurrão e o enrosco do Kraken | `BOSS_TUNE` | Vem: o `bare` no golpe do Dragão, a tinta grossa e o enrosco no golpe da tinta (o empurrão já vem) |
| O momento de 30 em 30 s, com a resposta (o tanque, o elemento, o grupo, o golpe ou o arcano), o ataque e a janela de castigo | `MOMENTS` | Vem, como janela dentro da luta |
| A fraqueza ao combo (o elemento que vence o dele, 1,5×) | `weakness` | Vem (a luta solta já usa) |
| As mecânicas da semana (`roll_affixes(f"evento:{trecho}")`) | `affix_k`, `boss_felt` | Vem |
| As fases: 2/3 da vida, furioso (ataca mais depressa); 1/3, ferido (sente 25% a mais) | `phase`, `EVENT_EVERY` | O furioso vira a fúria; o ferido sai |
| O golpe e o poder chegam com 15%, e o combo inteiro ("vir em grupo compensa") | `SOLO_K` | Vira o peso do golpe: 35% (o poder e o combo inteiros) |
| As forças niveladas (360 pontos, itens no 30) | `EVENT_STATS`, `EVENT_LEVEL` | Vem igual (`brawler` usa as mesmas) |
| A conta côncava por conta e a regra da multidão | `event_points`, `crowd_k`, `BOSS_HP` | Vem, com a régua nova |

### A escada

1. **Ajustar um número:** é onde fica a conta da vida (o expoente e a referência), mas só ele não resolve. A luta é outra.
2. **Ligar o que existe:** a luta solta (`petreunion.fight`) já roda o irmão com o papel, o golpe da lore, a fraqueza ao
   combo, a Provocação, a queda e a volta. A casca de cada chefão (`BOSSES[...]["armor"]`, a da defesa) passa a segurar o
   golpe também no evento. O texto da lore já diz isso ("A casca segura mais da metade do golpe").
3. **Recontextualizar** (onde parou):
   - as fases viram a fúria da Reunião (um terço perdido conta como um irmão caído: `FURY_*`);
   - o Furioso da semana vira mais um nível de fúria na segunda metade da estada;
   - o Curandeiro da semana vira a cura à vista do papel Curandeiro, nele mesmo;
   - o `SOLO_K` do cerco vira o peso do golpe.
4. **Estender**, em três pedaços:
   - o momento entra na luta solta como janela: a casca no que entra, o ataque e o castigo;
   - o enrosco no ritmo do golpe (a Nevasca do Mamute e a onda do Kraken). Hoje, o lento da luta solta só pega nos passos;
   - a chave `hp` no `BOSS_TUNE`, para a vida de um chefão.
5. **Criar:** nada. Não há recurso novo, tela nova nem regra nova de prêmio.

### O desenho

**Quem luta:** a sala de hoje (todo bichinho acordado no lugar, de todas as contas, `petlive._room`), como lutador da luta
solta (`brawler`, nivelado como hoje), contra o chefão sozinho, no meio do campo em pé (70 × 110, o formato da Praça).

**O kit do chefão:** o papel da lore dele, o mesmo da Reunião, com o golpe da lore (`SKILLS`):

| Papel | Os chefões | Na luta |
|---|---|---|
| Escudo | Golem, Mamute, Escorpião | Sente 60% e bate em onda perto dele. A Provocação dele chama quem está no Automático, e no evento são todos: sozinho, isso só os puxa para perto |
| Curandeiro | Gosmatriz, Sapo-rei, Kraken, Ent | Fica na ponta do alcance e se cura à vista (um quarto das feridas, pela metade nele mesmo; inteiro com o Curandeiro da semana) |
| Golpe | Dragão, Ave-trovão, Grifo, Sombra, Devorador | Sente 130% e vai em quem mais ameaça, com a arrancada |

**O que vem do cerco, e como:**

- **O momento** (`MOMENTS`), no mesmo ritmo (o primeiro aos 12 s, depois de 30 em 30) e com os mesmos números: o que entra
  (o golpe, o poder e o combo), quem vence o elemento dele passa, a resposta encerra antes (os combos, os acertos de quem
  passa), o ataque do momento vira efeito no bichinho (atordoado, cego, lento) e a janela de castigo vale 1,5×. Na Gosmatriz
  e na Sombra, o momento e o golpe da lore são a mesma ideia (a ninhada; o escuro, em que só o poder e o combo acertam),
  então vêm uma vez só, como o golpe da lore. A Gosmatriz mantém as crias da Reunião (`BROOD`, 2,5 s do dano da sala).
- **A fraqueza ao combo** (`weakness`): sempre na fase 1. O chefão sozinho é o "último de pé" da luta solta, e sem esse
  cuidado ele seria sempre o ferido.
- **As mecânicas da semana:** o Blindado (o golpe e o poder chegam com 60%), o Espelho (com 80%), o Imune (o combo com o
  elemento da semana, um quarto), o Curandeiro (a cura à vista) e o Furioso (mais uma fúria na segunda metade).
- **As fases:** a vida no banco, de terço em terço, lida quando a rodada abre (como hoje). Cada terço perdido é um nível de
  fúria: ele bate 35% mais forte e 20% mais depressa por nível, e cada papel ganha a dele (o Escudo sente menos, o
  Curandeiro cura mais, o Golpe bate mais). O ferido (+25%) sai, como o dono pediu no desenho da Reunião ("o 'ferido'
  sai").
- **O golpe que tira vida:** sai o fixo do cerco, e o kit do papel e o golpe da lore entram pela vida do bichinho do meio.
  Ficam do `BOSS_TUNE`: o fogo do Dragão sai três vezes mais forte em quem não provoca (`bare`), e a tinta do Kraken faz
  errar 75% do golpe por 4 s e deixa o golpe duas vezes mais devagar (`ink`, `drag`).
- **A casca:** a de cada chefão (`BOSSES[...]["armor"]`, de 0,1 na Ave-trovão a 0,6 no Golem) segura o golpe, e o crítico
  fura a metade (`CRIT_PIERCE`), como na defesa. O poder e o combo passam.
- **O que a luta solta ainda deixa de fora do kit da arena:** o Eco do arcano, a Sangria e o Duplo do golpe, o Golpe firme
  (que quebra o golpe grande do chefão, `BOSS_BROKEN`) e a força do estouro (`POWER_K` 1,4, que a arena e a defesa põem no
  poder). Hoje a Reunião também não os tem. Sem eles, a mudança tira do jogador o que a build investiu, e isso não pode.
  Eles entram no `brawler` e na luta solta.

**O que fica de fora, e por quê:**

- **os postos** (`siege_post`, `SIEGE_ROW`, `SIEGE_U`): eram o "travado";
- **o golpe fixo** (`EVENT_BITE`, `BOSS_ONE`, `BOSS_AREA`, `BOSS_SPRAY`, `BOSS_SHAPE`, `EVENT_EVERY`): na luta solta, o golpe
  se mede pela vida do meio da sala. O fixo deixava o forte com 0 quedas e o fraco no chão;
- **o ferido:** a fúria faz o papel dele;
- **o `SOLO_K` de 15% no golpe e no poder:** na luta solta o combo é mais raro (dois poderes no mesmo alvo em 1,2 s), e com
  15% nada mudava nas builds. O peso fica só no golpe.

Seis chefões mudam de forma: a Sombra, o Devorador e o Grifo batiam em onda e passam a caçar quem mais ameaça; o Mamute, o
Escorpião, o Ent e o Sapo-rei batiam num só e passam a bater em onda. É o papel deles na Reunião.

### A conta da vida

**A forma fica:** cada conta tira da vida (195,8, `BOSS_HP`) a parte do bichinho dela, `(dano / referência) ** expoente ×
crowd_k(N)`, a mesma de 25/11 ("que um forte consiga solar às vezes, que um fraco precise de companhia"). O que muda é de
onde vem o dano: é o que o bichinho dela fez no chefão na luta solta, contado assim: o golpe × 35%, mais o poder, mais o
combo. Esse dano já leva a casca, o momento, a semana e a cura dele.

**Por que o expoente muda:** a escala da luta solta é outra. No cerco, o forte faz 5.000 vezes o dano do fraco (o kit da
defesa multiplica pelo poder dos itens); na luta solta, 60 vezes (a arena usa o logaritmo). Com o mesmo 0,23, o forte
sozinho levava 30% mais tempo, e o fraco sozinho, 37% menos. O expoente 0,35 devolve a
mesma distância de hoje entre o forte e o fraco. A referência é só a unidade: o dano de um ponto por rodada na escala
nova. Pela regra do dono ("ajusta-se a vida do chefão"), dá na mesma deixar a referência e mudar a vida (195,8 vira 58).
A recomendação é mudar a referência, porque a vida que a página mostra não muda.

**A barra e a queda no segundo certo:** a luta solta marca a vida do irmão a cada golpe, mas a conta côncava só fecha no
fim da rodada. A solução é a mesma luta contada duas vezes. A rodada roda com o chefão sem cair; no fechamento, cada conta
recebe os pontos dela, e a razão entre os pontos da rodada e o dano da rodada leva a vida do banco, na reprise, segundo a
segundo. O chefão cai na cena no segundo em que a soma cruza a vida, e a rodada da queda continua valendo para todos (desde
05/12, "quem luta na rodada da queda do chefão leva a parte dele").

**O escuro:** a Sombra e o Devorador comem quem cai perto deles. Na Reunião, isso é meio ponto de 100 por queda. Num chefão
de 195,8 pontos, a mesma conta dá um ponto por queda, o que a sala inteira tira numa rodada. Medido assim, eles não caem
nunca, com 1 a 6 bichinhos. A proposta: cada queda comida devolve 2,5 s do dano da sala naquela rodada (a mesma régua das
crias, `BROOD["hp"]`).

### Os números

| Constante | Hoje | Proposta | O porquê |
|---|---|---|---|
| `EVENT_EXPONENT` | 0,23 | **0,35** | A distância entre o forte e o fraco na escala da luta solta (a régua, `--calibrar`) |
| `EVENT_REFERENCE` | 94.498 | **2.900** | A unidade do dano da luta solta (a régua acha de 2.820 a 2.880: a fome e o humor da hora mudam um pouco) |
| `BOSS_HP` | 195,8 | 195,8 | Igual |
| `CROWD_REF`, `CROWD_EXP` | 4; 0,59 | igual | Na medida sem o peso do golpe, 0,5 apertava o desvio (de 14% para 9%), mas a Reunião usa o mesmo número |
| O peso do golpe no chefão de evento (`SOLO_K` recontextualizado; nome novo, `EVENT_HIT_K`) | 0,15 (golpe e poder) | **0,35** (só o golpe) | As builds como hoje (abaixo). O `SOLO_K` continua no chamado e na Rainha, que seguem no cerco |
| O escuro que come (no evento) | 0,5% da vida por queda | **2,5 s do dano da sala** | Sem isso, a Sombra e o Devorador não caem |
| `BOSS_TUNE["mamute"]["hp"]` | — | **0,75** | O Escudo sente 60% e a Nevasca; sem isso, ele leva 35% mais que hoje (72 min com 6, contra 43) |
| `BOSS_TUNE["golem"]["hp"]` | — | **0,8** | O Escudo e a casca de 0,6: 25% mais lento |
| `BOSS_TUNE["avetrovao"]["hp"]` | — | **1,2** | O Golpe sente 130% e quase não tem casca (0,1): 23% mais rápido |
| A fúria por fase | — | um nível por terço, mais um no Furioso | As `FURY_*` da Reunião, sem número novo |

**O tempo de queda pela sala** (a mediana dos 36 eventos; entre parênteses, quantos caem dentro das 3 h):

| A sala | O cerco (hoje) | A solta (proposta) |
|---|---|---|
| 1, o forte (Dante) | 47 min (100%) | 43 min (100%) |
| 1, o do meio (Breu) | não cai em 3 h: levaria 3,9 h (6%) | não cai em 3 h: 3,8 h (8%) |
| 1, o fraco (Mino) | não cai: 6,0 h (0%) | não cai: 5,5 h (0%) |
| 3 (Dante, Leiteiro, Mino) | 55 min (100%) | 59 min (100%) |
| 3 sem o forte (Leiteiro, Breu, Marola) | 121 min (100%) | 127 min (78%) |
| 6, os mais fortes | 37 min (100%) | 39 min (100%) |
| 6 sem o forte | 58 min (100%) | 58 min (100%) |
| 10 (os nove e o do meio de novo) | 41 min (100%) | 42 min (100%) |

A parte de cada conta fica igual. Na sala de 3, o Dante faz 71%, o Leiteiro 17% e o Mino 12%, antes e depois. Na sala de
10, a maior parte continua 31%, e a menor vai de 2% para 3%.

**Cada chefão** (o tempo com 1 do meio, 3 e 6, em min; com a vida dos três ajustada):

| Chefão | Papel | O cerco | A solta | As quedas por hora, sozinho e na sala de 6 (cerco → solta) |
|---|---|---|---|---|
| Gosmatriz | Curandeiro | 250 / 50 / 37 | 247 / 67 / 47 | 157 → 66; 55 → 15 |
| Sapo-rei | Curandeiro | 203 / 52 / 35 | 210 / 65 / 42 | 169 → 81; 17 → 26 |
| Kraken | Curandeiro | 272 / 60 / 42 | 223 / 60 / 43 | 205 → 98; 67 → 28 |
| Ent Ancião | Curandeiro | 178 / 48 / 33 | 140 / 47 / 33 | 178 → 46; 17 → 24 |
| Mamute de gelo | Escudo | 292 / 62 / 43 | 222 / 67 / 55 | 282 → 63; 31 → 27 |
| Escorpião-rei | Escudo | 223 / 60 / 35 | 227 / 68 / 43 | 184 → 116; 13 → 23 |
| Golem Colossal | Escudo | 237 / 50 / 35 | 213 / 53 / 37 | 124 → 58; 43 → 26 |
| Grifo da tempestade | Golpe | 242 / 55 / 38 | 217 / 52 / 33 | 186 → 268; 62 → 12 |
| Devorador do abismo | Golpe | 202 / 60 / 40 | 255 / 68 / 37 | 121 → 254; 35 → 14 |
| Dragão de Brasa | Golpe | 233 / 57 / 37 | 207 / 50 / 33 | 306 → 292; 0 → 21 |
| Ave-trovão Gigante | Golpe | 287 / 50 / 35 | 260 / 50 / 37 | 312 → 264; 32 → 10 |
| Sombra Faminta | Golpe | 227 / 58 / 40 | 263 / 70 / 40 | 124 → 256; 30 → 16 |

Sem a vida ajustada, o Mamute levava 293 / 88 / 72, o Golem 267 / 67 / 47 e a Ave-trovão 213 / 42 / 30.

**As quedas dos bichinhos** (por hora):

| A sala | O cerco | A solta |
|---|---|---|
| 1: o forte, o do meio, o fraco | 0; 201; 173 | 47; 162; 149 |
| 3 (Dante, Leiteiro, Mino) | 0; 64; 52 | 42; 68; 67 |
| 6, os mais fortes (Dante, Jougofix, Bibi, Leiteiro, Breu, Marola) | 0; 0; 0; 29; 74; 102 | 30; 1; 0; 27; 3; 63 |
| 10, a média | 51 | 21 |

O perigo muda de lugar. No cerco, o golpe fixo não fazia nada no forte e derrubava o fraco. Na solta, ele se mede pela vida
do meio: o forte também cai (é o que mais ameaça, e o Golpe vai nele), o tanque continua sem cair, e na sala grande cai
menos gente. Sozinho, o Curandeiro e o Escudo derrubam bem menos (46 a 116 por hora, contra 124 a 292). O Golpe derruba
como o pior do cerco: o bichinho sozinho cai de 254 a 292 vezes por hora, uma queda a cada 13 s, e cada uma tira 10 s.
Ele passa três quartos da luta no chão, como hoje no Dragão e na Ave-trovão (306 e 312).

**As builds** (as três do `arena_balance`: nível 60, itens épicos, nivelados pelo evento, cada uma com um elemento neutro;
fase 1, sem as mecânicas da semana):

| | O cerco (hoje) | A solta, sem o peso do golpe | A solta, com 35% no golpe (a proposta) |
|---|---|---|---|
| Sozinha, em vezes a média das três (tanque / golpe / arcano) | 0,62 / 1,21 / 1,17 | 0,45 / 1,54 / 1,02 | 0,55 / 1,24 / 1,21 |
| No trio, a parte de cada uma | 21–23% / 34–38% / 39–43% | 11–18% / 44–56% / 29–38% | 15–21% / 36–44% / 37–44% |
| No trio, as quedas por hora | 0 / 0–36 / 0–36 | 0 / 0–180 / 0–108 | 0 / 0–180 / 0–108 |

Sem o peso, o golpe vira a "única coisa que vale a pena" contra o chefão de evento: ele faz duas vezes e meia o dano do
arcano num alvo só, porque a escala da arena dá ao golpe o crítico, a Sangria e o Duplo, e o arcano estoura em área.
Com o peso, as três ficam como hoje, e a resposta de cada chefão volta a aparecer: no Kraken (o anti-golpe), o arcano faz
1,60 e o golpe 1,44; no Golem, 1,36 contra 1,31. O golpe paga com as quedas: no trio, contra os cinco chefões de Golpe, ele
cai de 144 a 180 vezes por hora, porque é quem mais ameaça.

### O que muda para quem joga

- A luta do chefão de evento fica igual à da Reunião: todos andam, cada um na distância da personalidade dele (o valente
  cola, o sensível fica na ponta do alcance), e o chefão se move pelo papel dele. Ele segura, se cura à vista ou caça quem
  mais bate.
- O tempo para derrubar fica o de hoje para cada tamanho de sala, e a parte de cada conta no prêmio também.
- O forte agora cai (de 30 a 47 vezes por hora, contra 0); o fraco numa sala grande cai menos.
- O trio fraco, nos chefões mais duros, termina dentro das 3 h em 78% das vezes, contra 100% hoje.
- O momento de cada chefão continua, e na cena dá para ver o que acontece: a casca fecha, a nevasca deixa lento, a língua
  engole.
- O pilar da personalidade ganha: no cerco, o posto saía da ordem do time; aqui, a personalidade decide a distância e o
  jeito de andar. O idle continua (o bichinho luta sozinho), e o gacha não muda.

### Os riscos

1. **O forte cai, e o golpe mais ainda** (de 0 para 30 a 47 quedas por hora; o golpe no trio, até 180 contra os chefões de
   Golpe). É o tamanho do golpe dos irmãos (`KITS`, `DASH`), o mesmo da Reunião, que o dono vai ver na terça. Se doer
   demais lá, o mesmo número vale para os dois eventos.
2. **O tanque perde um pouco** (de 0,62 para 0,55 da média; a parte no trio, de 22% para 18%). A luta solta não conta o
   golpe que ele segurou, e a Provocação da arena tem alcance. Ele continua sem cair.
3. **O kit inteiro muda a Reunião.** O Eco, a Sangria, o Duplo, o Golpe firme e a força do estouro aumentam o dano na
   Reunião também, e a de 08/12 está calibrada sem eles. O `HP_UNIT` precisa ser medido de novo
   (`scripts/bichinho_reuniao_livre.py --calibrar`) no mesmo commit. Por isso, a mudança vem depois da terça.
4. **O protótipo conta o momento e a semana depois da luta**, pela reprise: o que entra, quem o ataque do momento pega e o
   castigo. O que o efeito muda nos passos e o Golpe firme no golpe do chefão ficam de fora. A calibração final se faz com
   a luta de verdade, pela mesma régua, com a medida tirada direto do motor.
5. **O peso do golpe é um número sensível:** com 25%, o arcano passa à frente (1,32 contra 1,22), e com 35% os dois ficam
   juntos. A regra é medir de novo a cada mudança nos talentos do golpe ou do arcano.
6. **O que precisa mudar junto:** os testes do chefão de evento no cerco (`tests/test_pet.py`), os textos do golpe e do
   ataque de longe (`strike_text`, `EVENT_TEXT`), o manual e o contrato das automações.

### O que o dono decide

1. **As builds no chefão de evento.** (A) Com o golpe a 35%, as três ficam como hoje (a recomendação). (B) Sem o peso
   (expoente 0,45), o golpe faz 1,5 vez o arcano, como na Reunião. O porquê da A: com a B, o arcano perde o que tinha hoje
   no evento, e o golpe vira a escolha dominante.
2. **A vida por chefão.** (A) Ajustar só os três que fogem (o Mamute, o Golem e a Ave-trovão; a recomendação). (B) Deixar o
   papel decidir: o Escudo dura mais e o Golpe cai mais depressa, de 23% mais rápido a 35% mais lento que hoje. O porquê da A: com a B,
   o Mamute com 6 bichinhos leva 72 min, contra 43 hoje, e o trio fraco não o derruba.
3. **Quando:** depois da Reunião de 08/12 (a recomendação), com o tamanho dos golpes que o dono escolher lá. O kit inteiro
   recalibra as duas lutas de uma vez.

### As etapas (cada uma num commit, medida antes e depois)

1. **O kit inteiro na luta solta:** o Eco, a Sangria, o Duplo, o Golpe firme e a força do estouro no `brawler` e em
   `petreunion.fight`, com a Reunião recalibrada (`HP_UNIT`). A medida é a régua da Reunião, antes e depois.
2. **O chefão sozinho na luta solta, sem ir ao jogo:**
   - em `petreunion.fight`: a fase como fúria, a semana, o momento como janela, a casca, o `BOSS_TUNE` (o `bare`, a tinta
     grossa, o enrosco no golpe), o peso do golpe e o escuro em segundos;
   - os testes do comportamento: o momento bloqueia o que deve, a fúria cresce com a fase, a casca segura o golpe e não o
     poder;
   - a régua tira o "depois da luta" e passa a medir o motor direto.
3. **O chefão de evento vai para a luta solta** (`petlive._run`, `_close_boss`, `_member`): a conta da vida com as
   constantes novas, a barra e a queda no segundo certo, a vida dos três chefões. A régua confere o tempo pela sala. Revisar
   o contrato e o manual.
4. **A cena:** com o `bichinho-arte`. O chefão sozinho no campo em pé, nos doze lugares; o momento à vista (a casca, a
   nevasca, a tinta grossa, a língua, enterrado, a raiz funda, a tempestade, o escudo de vento, a fome, o fôlego de fogo); a
   barra andando segundo a segundo. A reprise ganha `moments` (`[início, fim, como acabou, fim da janela]`, o formato do
   cerco), e o resto é o formato da Reunião (`free: true`).
5. **Depois, com o covil e a Rainha:** os postos, o golpe fixo e o `SOLO_K` saem do código quando o último chefão sair do
   cerco.

### A régua (`scripts/bichinho_evento_solto.py`)

```
uv run python scripts/bichinho_evento_solto.py --calibrar --kit-inteiro --casca --pesos .35,1,1
uv run python scripts/bichinho_evento_solto.py --exp .35 --pesos .35,1,1 --kit-inteiro --casca --chefoes --builds \
    --vida-chefao geleira=.75,pedreira=.8,pico=1.2
```

O modelo:

- **Os bichinhos:** os nove vivos do banco (só para ler), acordados, com a fome e o humor da hora. A sala de 10 repete o do
  meio. Todos estão desde o começo da estada.
- **Os eventos:** as três próximas aparições de cada chefão, com as mecânicas da semana de verdade.
- **O cerco:** a luta ao vivo de hoje, inteira.
- **A solta:** `petreunion.fight` com um irmão só. O momento, a semana, a tinta grossa, a casca, o kit inteiro e o peso entram
  depois da luta, pela reprise.

Ficam de fora: a chegada aos poucos, o troféu da Arena, o Berrante e o sono no meio da estada.

O cálculo do expoente (o maior desvio de uma sala da média, com o peso de 35% no golpe e a referência que iguala a
mediana):

| Expoente | 0,23 | 0,3 | 0,33 | **0,35** | 0,37 | 0,4 | 0,45 | 0,5 |
|---|---|---|---|---|---|---|---|---|
| O maior desvio | 58% | 25% | 17% | **10–14%** | 12% | 22% | 40% | 56% |

O 0,35 sai de 10% a 14% conforme a hora (a fome e o humor dos bichinhos), e com a vida dos três chefões ajustada, 11%. O
0,37 fica parecido, e o 0,35 é o número redondo. Sem o peso (o golpe inteiro), o melhor é 0,45 (14%), e com 0,23 o desvio
passa de 80%.

### A defesa de cada chefão (07/12/2026, as decisões do dono)

As decisões do dono, depois da proposta:

1. **Sem o peso de 35% no golpe.** Ele quer uma regra só para toda luta livre: a Reunião, os chefões e a arena. No lugar do
   peso, entra **a defesa da arena nos chefões**: todo golpe num chefão da luta solta (o irmão da Reunião e o de evento) passa
   pela mesma conta que um bichinho da arena.
2. **A defesa não é plana:** "tem chefes que são anti golpe, tem chefes que são tank e tem chefes glass canon, a defesa
   precisa ser coerente".
3. **Sem vida por chefão:** "deixar o papel decidir". O equilíbrio de cada um vem da identidade dele (a defesa), não de um
   multiplicador de vida.

**A escada parou em ligar.** A regra é a da arena, com os dois números de um lutador: a **defesa** (`petarena.through`)
segura mais o golpe pequeno que o grande, e o poder a sente menos (`POWER_ARMOR`); a **guarda** (a Casca da arena) segura
essa fração do golpe e só `POWER_GUARD` (55%) dela do poder e do combo. Nada de número novo de regra: cada chefão ganha os
dois números (`petreunion.DEFENSE`).

**O que a medida mostrou primeiro:** a defesa sozinha não faz um anti-golpe. Sem defesa, o golpe faz de 1,4 a 1,5 vez a
média das três builds em todo chefão, e a defesa só aumenta essa diferença: ela segura mais o golpe pequeno, e o golpe da build de
golpe é o maior (o crítico, o Duplo). Com a defesa de 1.500 em todos (no expoente 0,40), o golpe vai a 1,66 e o tanque cai a 0,38. Quem deixa o
poder passar na frente do golpe é a guarda. Por isso o anti-golpe é a guarda, e o tanque é a defesa.

#### A classificação

| Chefão | Papel | Momento (a resposta) | A lore | A classe | Defesa | Guarda |
|---|---|---|---|---|---|---|
| Golem Colossal | Escudo | Casca de pedra (o grupo) | "A casca segura mais da metade do golpe" | tanque | 600 | 0,90 |
| Mamute de gelo | Escudo | Nevasca (o elemento) | "A casca de gelo segura quase metade do golpe" | tanque | 400 | 0,85 |
| Escorpião-rei | Escudo | Enterrado (o elemento) | A carapaça e o ferrão | tanque | 400 | 0,85 |
| Kraken | Curandeiro | Nuvem de tinta (o grupo) | O anti-golpe do dono (02/12): a tinta faz errar | anti-golpe | 0 | 0,95 |
| Gosmatriz | Curandeiro | A ninhada (o arcano) | O golpe afunda na gosma; o poder em área limpa a ninhada | anti-golpe | 0 | 0,90 |
| Sombra Faminta | Golpe | Apagão (o arcano) | "Some no escuro (só o poder e o combo acertam)" | anti-golpe | 0 | 0,90 |
| Dragão de Brasa | Golpe | Fôlego de fogo (o tanque) | O fogo: bate muito, sem casca | glass cannon | 0 | 0 |
| Ave-trovão Gigante | Golpe | Tempestade (o tanque) | Voa e arranca; a casca mais fina (0,1) | glass cannon | 0 | 0 |
| Grifo da tempestade | Golpe | Escudo de vento (o golpe) | Voa; o vento desvia o poder, o golpe passa | glass cannon | 0 | 0 |
| Devorador do abismo | Golpe | A fome (o golpe) | Come o poder e o combo; o golpe de perto passa | glass cannon | 0 | 0 |
| Sapo-rei | Curandeiro | A língua (o tanque) | A lama | equilibrado | 150 | 0,85 |
| Ent Ancião | Curandeiro | Raiz funda (o elemento) | A raiz que fecha as feridas | equilibrado | 150 | 0,85 |

Os três Escudos são os tanques; os quatro Golpes cujo momento pede o tanque ou o golpe são os glass cannon; o Kraken, a
Gosmatriz e a Sombra, em que o golpe não acha, afunda ou se perde, são os anti-golpe; o Sapo-rei e o Ent ficam no meio. Dois
casos em que o papel e a lore puxam para lados diferentes: a Sombra é de Golpe (a pouca vida da Reunião continua, `KITS`
`hp` 0,6), mas a lore e o momento dela são de anti-golpe; o Devorador tem a lore pesada (a vida 18 da defesa), mas o
momento dele pede o golpe, e o papel é o de Golpe.

Na página e no manual, cada chefão diz a classe dele (`petreunion.defense_kind`: tanque, anti-golpe, equilibrado e frágil,
o nome do glass cannon para quem joga).

#### A dureza do papel sai (`KITS["taken"]`)

Com a defesa no lugar, o Escudo que sentia 60% e o Golpe que sentia 130% eram uma segunda regra de dureza no mesmo chefão. A
medida (a mesma defesa, o tempo de cada chefão em vezes o de hoje): com a dureza, de 0,79 a 1,79 (a Ave-trovão, de Golpe,
cai em 22 min com seis, eram 37); sem ela, de 0,82 a 1,54. Ela só alarga a distância entre os chefões e não muda as builds
(é a mesma em todo golpe). **Saiu:** a dureza é uma regra só, a defesa. A vida do papel na Reunião (`KITS` `hp`: o Escudo
1,8, o Golpe 0,6) continua, porque é vida, e não dureza.

#### As builds (as do `arena_balance`, nível 60, itens épicos, nivelados pelo evento; sozinhas, em vezes a média das três)

| | Tanque | Golpe | Arcano |
|---|---|---|---|
| O cerco de hoje | 0,62 | 1,21 | 1,17 |
| A solta sem defesa (o expoente 0,33) | 0,60 | 1,41 | 1,00 |
| A solta com a defesa de cada chefão | **0,60** | **1,23** | **1,17** |

E a resposta de cada um (os pontos por rodada de cada build sozinha: tanque / golpe / arcano):

| Classe | Chefão | O cerco | A solta |
|---|---|---|---|
| anti-golpe | Kraken | 0,60 / 1,19 / 1,24 | 0,64 / **0,96 / 1,29** |
| anti-golpe | Gosmatriz | 0,68 / 1,28 / 1,27 | 0,66 / **1,26 / 1,58** |
| anti-golpe | Sombra Faminta | 0,63 / 1,23 / 1,30 | 0,72 / **1,22 / 1,55** |
| glass cannon | Dragão de Brasa | 0,63 / 1,10 / 1,03 | 1,20 / **2,71 / 1,78** |
| glass cannon | Ave-trovão Gigante | 0,57 / 1,13 / 1,08 | 1,02 / **2,62 / 1,90** |
| glass cannon | Grifo da tempestade | 0,63 / 1,24 / 1,19 | 1,23 / **2,97 / 1,99** |
| glass cannon | Devorador do abismo | 0,64 / 1,29 / 1,21 | 1,20 / **2,56 / 2,00** |
| tanque | Golem Colossal | 0,62 / 1,25 / 1,21 | 0,66 / 1,32 / 1,44 |
| tanque | Mamute de gelo | 0,62 / 1,23 / 1,15 | 0,66 / 1,44 / 1,40 |
| tanque | Escorpião-rei | 0,57 / 1,13 / 1,10 | 0,74 / 1,59 / 1,60 |
| equilibrado | Sapo-rei | 0,62 / 1,16 / 1,16 | 0,70 / 1,41 / 1,29 |
| equilibrado | Ent Ancião | 0,62 / 1,21 / 1,14 | 0,78 / 1,64 / 1,63 |

No anti-golpe, o arcano faz de 25% a 34% mais pontos que o golpe; no glass cannon, o golpe faz de 28% a 52% mais que o
arcano; no tanque e no equilibrado, os dois ficam perto. No cerco, as três builds rendiam quase igual em todo chefão. No trio
contra o Kraken, a parte do arcano vai de 43% para 47%, e a do golpe de 34% para 33%. O tanque continua o que menos tira (é o
que segura): a média dele fica em 0,60, contra 0,62.

#### A conta da vida, recalibrada (`FREE_REFERENCE`, `FREE_EXPONENT`)

A defesa e a guarda seguram mais o golpe pequeno, então a distância entre o forte e o fraco mudou de novo. O expoente que a
devolve (`--motor --calibrar`, o maior desvio de uma sala da média):

| Expoente | 0,30 | **0,33** | 0,35 | 0,37 | 0,40 |
|---|---|---|---|---|---|
| A referência | 1.022 | **1.095** | 1.174 | 1.220 | 1.317 |
| O maior desvio | 23% | **19%** | 24% | 28% | 37% |

`FREE_EXPONENT` vai de 0,40 para **0,33**, e `FREE_REFERENCE` de 3.135 para **1.100**. A vida continua 195,8, e a regra da
multidão, 0,59.

| A sala | O cerco (hoje) | A solta (agora) |
|---|---|---|
| 1, o forte (Dante) | 47 min (100% caem em 3 h) | 43 min (100%) |
| 1, o do meio (Marola) | não cai em 3 h: 3,4 h (31%) | 172 min (67%) |
| 1, o fraco (Mino) | não cai: 5,8 h (0%) | não cai: 5,5 h (6%) |
| 3 (Dante, Leiteiro, Mino) | 55 min (100%) | 58 min (97%) |
| 3 sem o forte (Leiteiro, Marola, Breu) | 107 min (100%) | 127 min (86%) |
| 6, os mais fortes | 37 min (100%) | 39 min (100%) |
| 6 sem o forte | 58 min (100%) | 57 min (100%) |
| 10 (os nove e o do meio de novo) | 38 min (100%) | 40 min (100%) |

O do meio sozinho é a Marola, de arcano: os anti-golpe são os chefões dela, e ela derruba mais vezes que hoje. O trio sem o
forte é o que mais sente a defesa (os golpes pequenos): 19% mais lento.

**Cada chefão** (o tempo com 1 do meio, 3 e 6, em min; a razão é o tempo de hoje dividido pelo de agora):

| Chefão | Classe | O cerco | A solta | A razão | Quedas por hora, sozinho e com 6 (cerco → solta) |
|---|---|---|---|---|---|
| Kraken | anti-golpe | 175 / 58 / 42 | 178 / 75 / 53 | 0,84 | 170 → 96; 34 → 24 |
| Gosmatriz | anti-golpe | 247 / 52 / 37 | 217 / 65 / 52 | 0,86 | 203 → 76; 22 → 16 |
| Sombra Faminta | anti-golpe | 155 / 60 / 38 | 217 / 67 / 45 | 0,82 | 40 → 263; 19 → 24 |
| Golem Colossal | tanque | 218 / 52 / 35 | 182 / 60 / 40 | 0,97 | 171 → 82; 25 → 26 |
| Mamute de gelo | tanque | 220 / 60 / 43 | 175 / 73 / 58 | 0,91 | 279 → 81; 25 → 27 |
| Escorpião-rei | tanque | 160 / 55 / 35 | 122 / 50 / 35 | 1,13 | 177 → 123; 0 → 22 |
| Sapo-rei | equilibrado | 210 / 52 / 35 | 185 / 65 / 42 | 0,91 | 277 → 81; 25 → 28 |
| Ent Ancião | equilibrado | 203 / 48 / 33 | 135 / 45 / 33 | 1,17 | 287 → 81; 22 → 24 |
| Dragão de Brasa | glass cannon | 200 / 53 / 37 | 150 / 43 / 28 | 1,29 | 299 → 272; 18 → 47 |
| Devorador do abismo | glass cannon | 158 / 60 / 40 | 145 / 48 / 28 | 1,24 | 38 → 254; 23 → 9 |
| Grifo da tempestade | glass cannon | 210 / 53 / 38 | 163 / 40 / 28 | 1,32 | 184 → 259; 34 → 9 |
| Ave-trovão Gigante | glass cannon | 220 / 55 / 37 | 133 / 37 / 25 | 1,54 | 289 → 258; 26 → 7 |

O papel decide: o glass cannon cai depressa (com seis, de 25 a 28 min), e o anti-golpe e o tanque demoram mais (de 35 a 58
min); no cerco, todos ficavam entre 33 e 43.

**As quedas dos bichinhos** (por hora): o forte sozinho vai de 0 para 58; na sala de 3, o Dante vai de 0 para 99, o
Leiteiro de 64 para 116 e o Mino de 28 para 103; na de 6, de 0 / 0 / 0 / 28 / 56 / 55 para 27 / 4 / 1 / 29 / 68 / 6; na de
10, a média vai de 38 para 29.

**Um erro do motor que a medida achou:** o escuro (a Sombra e o Devorador comem quem cai perto) devolvia 2,5 s do dano da
sala **antes** da defesa. Com a guarda de 0,9, cada queda devolvia uns 25 s do dano de verdade, e os dois não caíam nunca com
1 a 3 bichinhos. Agora são 2,5 s do dano que a sala tira dele de verdade (`petreunion.EAT_SECS`, o dano que ele levou na
rodada pelo tempo).

#### A Reunião (`HP_UNIT`)

Pelo método da razão: a régua da Reunião (`scripts/bichinho_reuniao_livre.py --calibrar --minutos 120`), com a sala de 04/12
e o trio de 08/12 (o Mamute, a Gosmatriz e o Devorador), no código de antes (`ef70e22`: sem o kit, sem a defesa, com a
dureza do papel) e no de agora. O `HP_UNIT` que faz a sala levar 2 h vai de 1.392.941 para 1.253.053, **0,90 vez**: o kit
inteiro tira 68% a mais, e a defesa do tanque e do anti-golpe segura mais do que isso. A vida dos irmãos vai de 3.700.000
(a de produção) para **3.330.000**, e a Reunião leva o mesmo tempo de antes.

A ordem de derrubada (todos no mesmo foco, com o `HP_UNIT` que faz a sala levar 2 h em cada código):

| A ordem | Antes | Agora |
|---|---|---|
| Escudo → Curandeiro → Golpe | 225 min | 167 min |
| Escudo → Golpe → Curandeiro | 117 min | 122 min |
| Curandeiro → Escudo → Golpe | 193 min | 127 min |
| Curandeiro → Golpe → Escudo | 125 min | 127 min |
| Golpe → Escudo → Curandeiro | 150 min | 153 min |
| Golpe → Curandeiro → Escudo | 142 min | 145 min |

A ordem continua importando, e nenhuma vence sempre; a pior ficou menos pior (o Escudo e o Curandeiro primeiro não travam
mais tanto a luta).

#### Os riscos

- **O golpe sofre nos anti-golpe**, e as contas de golpe (o Breu) vão demorar mais neles. É a resposta de cada chefão (a regra
  do dono de 23/11: "num chefão um jeito vale mais que outro"). A lista no manual diz a classe de cada um.
- **O trio fraco** derruba dentro das 3 h em 86% das vezes (100% hoje), porque a defesa segura mais os golpes pequenos.
- **As quedas** continuam altas no trio (perto de 100 por hora): é o tamanho do golpe dos irmãos (`KITS`), o mesmo da
  Reunião, que o dono vê na terça.
- **A arena não mudou:** a defesa e a guarda dos chefões são números deles; a conta (`through`, `POWER_GUARD`) é a mesma.

#### Os números, num lugar só

| Constante | Antes (o motor de 07/12, provisório) | Agora |
|---|---|---|
| `petreunion.DEFENSE` | a casca da defesa × 1.000, sem guarda | a defesa e a guarda de cada chefão (a tabela da classificação) |
| `petreunion.KITS[...]["taken"]` | Escudo 0,6, Curandeiro 1,0, Golpe 1,3 | saiu |
| `petreunion.EAT_SECS` (o escuro) | 2,5 s do dano da sala antes da defesa | 2,5 s do dano que ele leva de verdade |
| `petdefense.FREE_EXPONENT` | 0,40 | **0,33** |
| `petdefense.FREE_REFERENCE` | 3.135 | **1.100** |
| `petreunion.HP_UNIT` | 6.200.000 (3.700.000 na produção) | **3.330.000** |
| `BOSS_HP`, `CROWD_EXP` | 195,8; 0,59 | iguais |

A régua: `uv run python scripts/bichinho_evento_solto.py --motor [--calibrar] [--chefoes] [--builds] [--defesa chave=defesa:guarda]`
(sem `--ref` e `--exp`, ela usa as constantes do jogo).

[eng]: https://www.engadget.com/2011-04-01-ready-check-understanding-boss-positioning.html
[bz]: https://us.forums.blizzard.com/en/wow/t/why-are-raids-so-melee-unfriendly/845805
[bw]: https://blizzardwatch.com/2019/01/15/melee-problem-uldir-solve/
[tft]: https://mobalytics.gg/blog/tft-positioning-guide-how-to-get-the-most-from-your-units/
[pry]: https://www.prydwen.gg/lost-sword/guides/team-building
[itch]: https://itch.io/post/16171503
[imr]: https://www.appgamer.com/idle-moon-rabbit-afk-rpg/strategy-guide/world-boss-guide
[sf]: https://playa-games.helpshift.com/hc/hu/4-shakes-fidget-1653988985/faq/462-world-boss/?p=web
[pac]: https://pacmenco.github.io/guild.html
