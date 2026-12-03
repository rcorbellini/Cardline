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

[eng]: https://www.engadget.com/2011-04-01-ready-check-understanding-boss-positioning.html
[bz]: https://us.forums.blizzard.com/en/wow/t/why-are-raids-so-melee-unfriendly/845805
[bw]: https://blizzardwatch.com/2019/01/15/melee-problem-uldir-solve/
[tft]: https://mobalytics.gg/blog/tft-positioning-guide-how-to-get-the-most-from-your-units/
[pry]: https://www.prydwen.gg/lost-sword/guides/team-building
[itch]: https://itch.io/post/16171503
[imr]: https://www.appgamer.com/idle-moon-rabbit-afk-rpg/strategy-guide/world-boss-guide
[sf]: https://playa-games.helpshift.com/hc/hu/4-shakes-fidget-1653988985/faq/462-world-boss/?p=web
[pac]: https://pacmenco.github.io/guild.html
