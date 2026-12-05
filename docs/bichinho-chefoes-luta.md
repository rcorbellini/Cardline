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

[eng]: https://www.engadget.com/2011-04-01-ready-check-understanding-boss-positioning.html
[bz]: https://us.forums.blizzard.com/en/wow/t/why-are-raids-so-melee-unfriendly/845805
[bw]: https://blizzardwatch.com/2019/01/15/melee-problem-uldir-solve/
[tft]: https://mobalytics.gg/blog/tft-positioning-guide-how-to-get-the-most-from-your-units/
[pry]: https://www.prydwen.gg/lost-sword/guides/team-building
[itch]: https://itch.io/post/16171503
[imr]: https://www.appgamer.com/idle-moon-rabbit-afk-rpg/strategy-guide/world-boss-guide
[sf]: https://playa-games.helpshift.com/hc/hu/4-shakes-fidget-1653988985/faq/462-world-boss/?p=web
[pac]: https://pacmenco.github.io/guild.html
