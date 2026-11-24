# Sugestão #11: a arena como lugar de deixar o bichinho (análise, 23/11/2026)

**Status na caixa:** Em análise (23/11/2026). Chegou com 1 gostei e nenhum não gostei.

**Duas rodadas.** A primeira (do resumo até "O que o dono decide") levou três opções. O dono escolheu a opção 2 com duas
mudanças: o morador vai à Arena e à expedição com os itens que veste, e a liga vira diária, sem divisões. A análise das
duas está em "A segunda rodada", no fim, e é ela que vale. Onde a primeira rodada diz "sem equipamento" ou "divisão",
vale a segunda.

A régua: `uv run python scripts/bichinho_arena.py [--rodadas 200]` (lê o banco só para ler). Ela mede o uso da arena e
da liga, o que uma hora na arena rende contra uma hora na defesa e no ofício, e quem venceria as rodadas de verdade entre
os bichinhos das contas (a luta é a do jogo, `petarena.brawl`, sem alvo e até sobrar um). Os cenários são três: só os
ativos, os ativos com o melhor morador de cada conta, e só os moradores.

## Resumo

- **Quase tudo o que a sugestão pede já existe, e ninguém usa.** A rodada sozinha da arena sai a cada 3 minutos, todos
  contra todos, entre as contas que se veem. Hoje nenhum bichinho está na arena. Ela rodou em 3 dias, sempre com as
  mesmas duas contas, e não roda desde 21/11. Os desafios, ao contrário, têm de 9 a 17 por dia, de 3 a 4 contas.
- **O motivo é a conta: ficar na arena custa a defesa e não rende nada.** Uma hora na arena tira do ativo de 0,14 a 0,47
  nível, de 13 a 17 de pó e de 0,6 a 0,8 cápsula. Em troca, ele leva o título e +3 de alegria, e o primeiro título do
  dia vale 1 ponto na liga. São 7 pontos por semana, abaixo dos 10 do Bronze. E a rodada só sai com duas contas lá ao
  mesmo tempo: se ninguém vai, ninguém vai.
- **E a rodada não aparece.** Fica um chip no cartão do lugar, com o link para a reprise. O texto da Arena ainda diz
  "uma rodada a cada meia hora", mas são 3 minutos desde 19/11.
- **O "prêmio do dia para quem acumulou mais" iria sempre para a mesma conta.** Nas rodadas simuladas entre os ativos de
  hoje, uma conta vence 92% das rodadas com quatro na areia e de 98% a 100% em cada duelo. São uns 290 títulos por dia,
  contra no máximo 11 de qualquer outra. A luta entre os ativos acaba em 0 a 2 segundos, porque um golpe derruba o
  outro.
- **A recomendação (opção 2) para no degrau 2 (ligar), mais um número.** O morador do rancho pode ficar na arena no
  lugar do ativo, como já vai à expedição, e custa só o ofício dele (de 0,04 a 0,25 de material ou 17 moedas por hora).
  A rodada aparece na cena do bichinho. O cartão mostra os títulos de hoje de cada um, e a "presença do dia" vale 1 ponto
  na liga, como o primeiro título já vale. O prêmio continua o da liga, por divisão: nenhum recurso novo, nenhum ranking
  com prêmio por posição.

## A sugestão

> "A arena ser um lugar onde pode deixar um bichinho, seja ele o seu ativo ou trazer um do rancho pra ficar lá duelando,
> duelo deve fica apresentando na tela principal e ser continuo acumulando pontos, com ranking e prêmios ao virar o dia
> com quem acumulou mais pontos." (1 gostei, 0 não gostei)

**O problema por trás do pedido:** a arena é a única atividade do tempo trabalhando (a família da seção 4 do mapa) que
custa caro e não paga. Quem joga vê o lugar e quer deixar alguém lá. Mas deixar o ativo tira a defesa, que é o motor
do jogo, e o morador não pode ir. Lá, a rodada só sai com outra conta presente, não se vê da tela principal e não soma
nada ao longo do dia. O pedido de "pontos contínuos" e "ranking" é o sintoma de uma presença que não conta.

**A classificação:** clareza (o texto da meia hora, a rodada que não aparece), dose (o que a rodada vale na liga) e
mecânica (o morador na arena). É do bichinho e da fase do meio em diante, porque pede um morador ou um ativo com
equipamento. Serve ao idle e à personalidade (as alianças da rodada saem dela). Bate em duas decisões: a liga paga por
divisão, não por posição (17/11), e quem é desafiado nunca perde nada. O pedido não repete uma volta e não está aberto em
outra sessão (`git worktree list`: nenhuma mexe na arena). A parte visual (a rodada na cena e o morador na areia) vai
para o agente `bichinho-arte`.

## O que existe hoje (medido em 23/11/2026)

**A regra** (`pet.arena_round`, `pet._round`, 19/11/2026, pedido do dono, a opção A dele): quem está acordado na Arena,
sem expedição e com saúde de 30 ou mais, entra numa rodada a cada `ROUND_EVERY` (3 min), em grupos de contas que se
veem, até seis. A agenda do servidor confere a cada 30 segundos, então a rodada anda em tempo real, mesmo sem ninguém
olhar. O campeão fica com o título e +3 de alegria. O primeiro título do dia dá um troféu e `petleague.ROUND` (1 ponto).
A rodada não dá experiência nem moedas (por decisão, para não virar uma fonte de experiência sem a validação forte), não
gasta o desafio do dia e não machuca. As rodadas sem título pago somem depois de um dia.

**A liga** (`petleague.py`): os desafios valem 3 (vitória), 1 (derrota) e 1 (quem segura). A revanche vencida vale o
dobro. A divisão sai dos pontos (10, 30, 60 e 90), não da posição. O prêmio chega uma vez por semana: de 60 moedas no
Bronze a 500 moedas, 100 de pó, 2 pedras e 1 néctar no Diamante. A liga paga a partir desta semana (`START`, 23/11).

**O uso:**

| | Medido |
|---|---|
| Contas com bichinho | 5 (uma no nível 1). Todas com perfil público: as cinco se veem, e a rodada é um grupo só |
| Onde estão os ativos agora | 3 defendendo (Praça, Bosque, Gruta) e 2 no rancho. Nenhum na arena |
| Moradores no rancho | 12, de 3 contas |
| Rodadas sozinhas guardadas | 9: 1 em 19/11, 2 em 20/11 e 6 seguidas em 21/11 (15 minutos). Sempre as mesmas duas contas |
| Desafios por dia (17 a 22/11) | de 9 a 17, de 3 a 4 contas |
| A liga da semana passada (só os desafios) | 93 (Diamante), 76 (Ouro), 30 (Prata) e 25 (Bronze) |

**O que uma hora rende** (a defesa no ritmo de subida dos últimos três dias de cada conta, o mesmo modelo de
`bichinho_expedicoes.py`):

| Uma hora | Níveis do ativo | Pó | Cápsulas | Pedra | Pontos na liga |
|---|---|---|---|---|---|
| Na defesa (as 4 contas que sobem) | 0,14 a 0,47 | 12,6 a 16,6 | 0,60 a 0,80 | 0,10 a 0,13 | 0 |
| Na arena, com o ativo | 0 | 0 | 0 | 0 | 1 por dia, se vencer ao menos uma rodada |
| O ofício de um morador (o que ele deixa de fazer fora de casa) | 0 (do ativo) | 0,25 (Forja), 0,17 (Pedreira) | 0 | quase 0 | 0 |

Os outros ofícios rendem, por hora, 17 moedas (Usina), 0,08 de comida (Pesca, Horta, Faz-tudo) ou 0,04 fragmento
(Garimpo). A arena custa a defesa inteira e o morador custa quase nada, mas hoje só o ativo pode ir.

**Quem venceria as rodadas** (200 rodadas por cenário, com os bichinhos de hoje; os títulos por dia contam as 320 rodadas
de 16 horas acordado):

| Cenário | A rodada (mediana) | Quem vence | Títulos por dia |
|---|---|---|---|
| Os 4 ativos que lutam, com o equipamento | 2 s | conta 37: 92%; as outras, de 1,5% a 3,5% | 294 contra 5 a 11 |
| Os ativos e o melhor morador de cada conta (7 na areia) | 4 s | conta 37: 82%; o resto, de 0,5% a 8% | 261 contra 2 a 26 |
| Só os moradores, sem equipamento (3) | 46 s | o morador de nível 125: 100% | 320 contra 0 |
| Os ativos dois a dois (6 duelos) | 0 a 2 s | o mais forte: de 98,5% a 100% | ~315 contra 0 a 5 |

O que a tabela mostra:
1. **Entre as contas de hoje, a rodada é quase sempre do mesmo.** O ranking diário com prêmio para o primeiro teria um
   dono fixo, e quem perdesse veria isso todo dia.
2. **A luta entre os ativos é de um golpe** (0 a 2 s). As metas da arena (o duelo de 20 a 30 s, o elemento forte de 70% a
   78%) foram medidas com bichinhos de mentira nos níveis 30 e 60 (`scripts/arena_balance.py`). No topo, com o
   equipamento de hoje, quem bate primeiro e mais forte derruba o outro. Entre os moradores, sem equipamento, a rodada
   dura 46 s: é a luta que dá para assistir.
3. **O morador muda pouco quem vence** quando divide a areia com os ativos, mas faz a rodada sair sem tirar ninguém da
   defesa.

## O que os jogos do gênero ensinam

- **Deixar o monstro num lugar e ganhar pelo tempo funciona com um teto por dia.** No Pokémon GO, o Pokémon deixado num
  ginásio rende 1 moeda a cada 10 minutos defendidos, paga na volta, até 50 por dia, por mais ginásios que a pessoa tenha
  ([Niantic](https://niantic.helpshift.com/hc/en/6-pokemon-go/faq/383-earning-the-defender-bonus),
  [Bulbapedia](https://bulbapedia.bulbagarden.net/wiki/PokeCoin),
  [Pokémon GO Hub](https://pokemongohub.net/post/news/niantic-changed-poke-coin-rewards-1-coin-per-10-minutes-defended-50-coins-daily-limit/)).
  É a sugestão, com a lição que falta nela: a presença conta, e o teto do dia impede o farm. O teto já existe aqui (o
  primeiro título do dia).
- **O ranking com prêmio por posição precisa de gente.** Na arena dos idle de heróis, o time de defesa fica parado e é
  desafiado o tempo todo, e o prêmio diário sai da divisão, entre milhares de jogadores
  ([AFK Arena, Arena of Heroes](https://afk.guide/?p=569),
  [AFK Journey, as divisões](https://www.gamewitted.com/afk-journey/afk-journey-arena-guide-tiers-rewards-and-arena-store)).
  Com cinco contas que se veem, a posição não é disputa: é a mesma todo dia. A liga daqui já paga por divisão (17/11,
  "ninguém perde o prêmio porque o amigo jogou mais").
- **O mandado não precisa ser o principal.** Foi o que resolveu as expedições em 20/11 (a sugestão #1): o morador viaja,
  o ativo continua defendendo, e a viagem passou de 4 voltas em nove dias para 23 em quatro.

## A escada

1. **Ajustar um número:** o texto da Arena volta a dizer a verdade (3 minutos, não meia hora). E a "presença do dia":
   quem lutou rodadas bastantes no dia (`PRESENCE`, uma hora de rodadas, 20) ganha 1 ponto na liga, como o primeiro
   título já ganha. É a mesma regra de "uma vez por dia" de `petleague.ROUND`, com outra condição. Sozinho, não resolve:
   o ativo continua perdendo a defesa para ganhar 1 ponto.
2. **Ligar o que existe (para aqui):** o morador vai à Arena como já vai à expedição (`pet.travelers`, `_trip_go`): sai
   de casa, o ofício para enquanto ele está lá, e ele luta sem equipamento (`petarena.fighter(..., [])`, o mesmo do
   guardião da expedição). A rodada (`arena_round`) passa a juntar os ativos e os moradores que estão na Arena. Cada
   conta põe um só, o ativo ou um morador, e a rodada pede duas contas: ninguém faz rodada com o próprio morador para
   colher títulos. É isso que tira o custo da presença e faz a rodada sair sem ninguém largar a defesa.
3. **Recontextualizar:** a rodada aparece na cena do bichinho quando ele (ou o morador dele) está na Arena, como a defesa
   aparece quando ele defende. A reprise em tempo real já existe (a luta da arena, desde 16/11); a cena passa a tocar a
   última rodada. O "ranking do dia" vira uma linha do cartão da Arena: os títulos de hoje de cada um, lidos das rodadas
   do dia, que já ficam guardadas por um dia. A tabela mostra, e o prêmio continua o da liga.
4. **Estender:** nada.
5. **Criar:** nada. Nenhum recurso, nenhuma loja, nenhum ranking com prêmio, nenhuma tela. O cartão da Arena e o diálogo
   da luta já existem.

**O que ficou de fora:**
- **O prêmio para quem acumulou mais no dia:** iria para a conta 37 em 92% dos dias (a tabela acima), contra a liga por
  divisão e contra "quem é desafiado nunca perde nada".
- **Pagar experiência, pó ou moedas por rodada:** viraria uma segunda defesa, com 320 rodadas por dia. A experiência por
  rodada pede a validação forte, e o dono já decidiu que a rodada não paga isso (19/11).
- **A escada de títulos (o 1º, o 10º e o 30º do dia valendo ponto):** dá 21 pontos por semana ao mais forte e 0 a 7 aos
  outros. Só aumenta a distância que a tabela já mostra.
- **Mexer na luta do topo** (o golpe que derruba em 0 a 2 s): é outra conversa, com a validação forte. Fica nas lacunas do
  mapa.

## As opções

**A liga de uma semana**, com a semana passada (47) de base e alguém da conta na Arena todos os dias:

| Pontos por semana | Hoje | Opção 1 | Opção 2 (recomendo) | Opção 3 |
|---|---|---|---|---|
| Quem só deixa um morador na Arena e não vence | 0 (nenhuma divisão) | 0 | 7 (nenhuma) | 0 |
| Quem só deixa um morador na Arena e vence um por dia | 7 (nenhuma) | 7 | 14 (Bronze) | 7, mais o prêmio do dia se for o primeiro |
| Conta 37 (93 com os desafios) | 100 Diamante | 100 Diamante | 107 Diamante | 100, mais uns 6 prêmios do dia na semana |
| Conta 1 (76) | 83 Ouro | 83 Ouro | 90 Diamante | 83 Ouro |
| Conta 20 (30) | 37 Prata | 37 Prata | 44 Prata | 37 Prata |
| Conta 5 (25) | 32 Prata | 32 Prata | 39 Prata | 32 Prata |

Na coluna de hoje, cada conta tem o ponto do primeiro título todos os dias (+7), o melhor caso. A diferença que importa
está nas duas primeiras linhas: hoje, quem só usa a Arena não chega a divisão nenhuma.

**O custo de estar na Arena, por hora:**

| | Hoje (só o ativo) | Opções 1 e 2, com o morador | Opções 1 e 2, com o ativo |
|---|---|---|---|
| Níveis | −0,14 a −0,47 | 0 | −0,14 a −0,47 |
| Pó | −13 a −17 | 0 a −0,25 | −13 a −17 |
| Cápsulas | −0,6 a −0,8 | 0 | −0,6 a −0,8 |
| O que ganha | o título, a alegria, 1 ponto por dia | o mesmo, sem largar a defesa | o mesmo, com o equipamento (vence mais) |

### 1. A arena que aceita o morador e que se vê, com a liga como está

Os degraus 1 (o texto), 2 (o morador) e 3 (a cena e os títulos de hoje no cartão). A liga não muda: o primeiro título do
dia continua sendo o único ponto. Resolve o custo, a falta de gente e a rodada invisível. Não responde aos "pontos
contínuos": quem perde todas as rodadas continua sem nada.

### 2. A opção 1 e a presença do dia na liga (recomendo)

Tudo da opção 1, e quem lutou 20 rodadas no dia (uma hora de rodadas com alguém) ganha 1 ponto, uma vez por dia, além do
ponto do primeiro título. É a presença do Pokémon GO com o teto do dia: o ponto vale para todos, também para quem não
vence, e o mais forte não colhe mais por ficar mais. No máximo +7 por semana: quem só usa a Arena chega ao Bronze, e
quem já desafia sobe uma divisão no máximo (o Ouro de 76 vira Diamante: +200 moedas, +50 de pó, +1 pedra, +1 néctar na
semana).

### 3. O pedido como chegou: os pontos por título e o prêmio do dia para o primeiro

Cada título soma, e quem tiver mais na virada do dia ganha um prêmio. Não recomendo. Com as contas de hoje, a conta 37
ganharia quase todo dia (92% das rodadas, uns 290 títulos contra no máximo 11). O prêmio por posição contraria a liga por
divisão, e quem perde todo dia perde o prêmio para o mesmo amigo. Quem tivesse dois bichinhos acordados ganharia mais
(o ativo de dia, o morador de noite), e 320 rodadas por dia virariam o farm que o ponto único de hoje evita.

## Os pontos sensíveis (opção 2)

- **A economia:** nenhum recurso novo. A liga paga um pouco mais: a divisão sobe no máximo uma por semana. No pior caso,
  são +1 néctar e +1 pedra por semana para uma conta (o Ouro que vira Diamante). O ofício do morador que vai à Arena
  deixa de render até 0,25 de pó ou 17 moedas por hora: um ralo pequeno, que a pessoa escolhe.
- **A energia:** não muda. A rodada não gasta nem dá energia, e o morador não tem energia para gastar.
- **O começo, o meio e o fim:** no começo, sem morador e sem equipamento, nada muda. No meio e no fim, a Arena vira um
  destino para o morador parado, que hoje só tem a expedição.
- **A progressão:** a rodada continua sem experiência, sem talentos e sem item. Não pede a validação forte.
- **A defesa:** não muda nos níveis do muro. O ativo que antes largava a defesa para ir à Arena pode mandar o morador e
  continuar subindo (0,14 a 0,47 nível por hora que não se perde).
- **Os chefões:** não mudam.
- **A arena (o PvP):** a luta não muda (nenhum número de `petarena`), então a roda e o triângulo ficam como estão
  (`arena_balance.py` não se aplica). O que muda é quem entra: o morador sem equipamento perde para o ativo equipado (de
  0,5% a 5% dos títulos com sete na areia). Entre moradores, a rodada volta a durar 46 s, perto das metas.
- **As builds e as escolhas:** nasce uma escolha: o ativo, que vence mas larga a defesa, ou o morador, que não custa e
  vence pouco. Nenhuma das duas domina, porque o ponto da presença vale para as duas e o do título pede vencer.
- **O tempo trabalhando:** a Arena passa a competir com o ofício e a expedição do morador, não com a defesa do ativo. O
  morador na Arena não viaja (um lugar por vez), e a expedição continua rendendo mais por hora (o cristal, o pó e as
  moedas).
- **A personalidade e o social:** pesam como já pesam. A aliança da rodada sai da personalidade (o carinhoso se junta, o
  valente não), e a do morador também. Quem está na Arena nunca perde nada: nem alegria, nem saúde, nem o ponto da
  presença. A rodada continua sem aviso no sino.
- **Quem já joga:** nenhuma conversão. O morador ganha um lugar a mais, como ganhou a expedição.
- **A complexidade:** nenhum sistema, recurso ou tela. A rodada aceita mais um tipo de lutador, o cartão ganha uma linha,
  a liga ganha uma condição no ponto do dia. O texto da meia hora sai.

## O que muda para quem joga (opção 2)

- Dá para mandar um morador do rancho para a Arena no lugar do bichinho ativo. Ele luta as rodadas sem equipamento, e o
  ativo continua defendendo. Enquanto ele está na Arena, o ofício dele para.
- Cada conta tem um lutador na Arena por vez. A rodada sai quando há lutadores de duas contas ou mais.
- Quando o seu (o ativo ou o morador) está na Arena, a rodada aparece na cena do bichinho.
- O cartão da Arena mostra os títulos de hoje de cada um.
- Na liga da semana, quem lutou uma hora de rodadas no dia ganha 1 ponto, vencendo ou não. O primeiro título do dia
  continua valendo outro.

## As etapas (cada uma num commit, quando o dono aprovar)

1. **A clareza:** o texto da Arena (`PLACES["arena"]`) diz 3 minutos, e o cartão da Arena mostra os títulos de hoje de
   cada um (das rodadas do dia em `pet_battles`, sem tabela nova). Testes em `tests/test_pet.py`.
2. **O morador na Arena:** a lore da Arena antes (`docs/bichinho-lore/lugares/arena.md`, que ainda não existe). Depois,
   o morador sai de casa para a Arena como para a expedição (o ofício para), `arena_round` junta ativos e moradores,
   um por conta, e a rodada pede duas contas. O mapa e `docs/decisoes.md` mudam junto.
3. **A presença do dia** (só na opção 2): `petleague.PRESENCE` (20 rodadas) e o ponto uma vez por dia, contado na
   rodada (o estado `arena` já guarda o dia). O texto da liga explica.
4. **A arte:** o agente `bichinho-arte` põe a última rodada na cena do bichinho (a reprise que existe, em laço) e o
   morador na areia.
5. **Conferir em uma semana (30/11):** o uso (quantos na Arena, quantas rodadas por dia, de quantas contas), a liga de
   cada conta e o ofício perdido (`scripts/bichinho_arena.py`).

## Os riscos

- **A rodada continuar sem gente.** Com cinco contas, ela depende de duas mandarem alguém. O morador tira o custo, mas
  não garante a companhia. A conferência de 30/11 diz se precisa de mais (o treinador na rodada, por exemplo, que já
  existe no campo).
- **O mais forte continuar levando todos os títulos.** A presença dá o ponto a todos, mas o título do dia segue com o
  mesmo. Isso é a falta de liga nivelada, que o dono já decidiu manter.
- **A luta do topo em 0 a 2 s.** Na cena principal, a rodada entre ativos equipados é um piscar. Entre moradores, dura
  46 s. Se o dono quiser a luta dos ativos mais longa, é outra conversa, com a validação forte da arena no topo.
- **O banco:** com moradores na Arena o dia todo, saem até 480 rodadas por dia no grupo. Elas somem depois de um dia
  (`ROUND_KEEP`), como hoje.
- **O sono do morador:** hoje a rodada pula quem dorme. O morador fora de casa precisa de uma regra de sono (proponho a
  do ativo da conta), para a Arena não lutar de madrugada sem ninguém.

## O que o dono decide

1. **A opção:** a 2 (recomendo), a 1 (sem mexer na liga) ou a 3 (o pedido como chegou).
2. **Um lutador por conta** na Arena (o ativo ou um morador), e a rodada pedindo duas contas.
3. **O morador luta sem equipamento,** como na expedição. O equipamento é da conta e só o ativo veste.
4. **A dose da presença:** 1 ponto por dia, com 20 rodadas lutadas (recomendo), ou 2 por dia (+14 por semana só da
   presença: quem só usa a Arena chega ao Bronze sem vencer nada, e a conta 1 passa o Diamante com folga, não raspando
   nos 90).

**O rascunho da resposta (Vamos fazer, opção 2):**

> Vamos fazer, um pouco diferente do pedido. Um morador do rancho vai poder ficar na Arena no lugar do bichinho ativo,
> sem tirar a defesa, e a rodada vai aparecer na tela dele. Lutar as rodadas do dia vai valer ponto na liga da semana,
> vencendo ou não, com um limite por dia, e a Arena vai mostrar os títulos de hoje de cada um. O prêmio continua o da
> liga, pela divisão: um prêmio só para o primeiro do dia iria quase sempre para o mesmo bichinho. Obrigado pela ideia!

(Na opção 1, sai a frase do ponto na liga.)

## A segunda rodada: a decisão do dono (23/11/2026)

O dono escolheu a opção 2 (o morador na Arena, a rodada na cena, os títulos de hoje e a presença do dia) e mudou duas
coisas:

1. **Os itens:** "Tanto expedição quanto arena precisa ser com itens, sem itens a mecânica de farm acaba em um único
   personagem, com itens você é obrigado a farmar item pra todos." O morador vai à Arena e à expedição com os itens que
   veste (`petgear.worn` já é por bichinho: um item de cada tipo).
2. **A liga:** "Como tá as recompensas da liga? Tem como colocar elas diária? Por hora não precisamos de divisão, mal
   temos players." A liga vira diária, sem divisões, e o prêmio sai dos pontos do dia.

A régua: `uv run python scripts/bichinho_arena.py --itens` (o morador vestido com os itens livres do baú, as salas do
guardião e as rodadas). A liga diária foi medida com os pontos de 17 a 22/11, dia a dia, pela regra de hoje.

### Os itens no morador: o que muda

**O modelo:** cada morador veste o que sobra no baú da conta (os itens que ninguém veste), um de cada tipo, o melhor
primeiro para o morador mais alto. É o caso de quem vestiu todos com o que já tem, sem farmar nada a mais. A conta 37
tem só 17 itens livres: três moradores dela ficam com 1 ou 2 itens.

**O morador fica de 2 a 3,5 vezes mais forte** (o dano por segundo da luta da arena, que é o que o guardião mede):

| Os 12 moradores de hoje | Sem itens | Vestidos (itens de nível 340 a 1.010) |
|---|---|---|
| Os de nível 9 a 25 | 11 a 17 | 15 a 44 |
| O de nível 125 | 88 | 305 |

O item pesa na arena pelo logaritmo do poder (`petarena.GEAR_K`) e pela porcentagem das forças treinadas, que no
morador de nível baixo são pequenas. Por isso o vestido não chega perto do ativo (de 400 a 33 mil por segundo): na Arena,
quem decide é o nível.

**A expedição: o guardião de hoje cai numa sala.** O guardião foi calibrado (23/11) para o morador sem itens levar 2
salas. Vestidos, todos passam as Ruínas numa sala e a Ilha em 1 ou 2. As coisas raras ficariam 1,5 vez mais comuns nas
Ruínas e 1,17 vez na Ilha, e o cristal sairia do que foi aprovado. O guardião precisa crescer junto com o item:

| A sorte nas coisas raras (a média dos 12 moradores) | Ruínas | Ilha |
|---|---|---|
| Hoje (o guardião 14 e 28; os moradores sem itens) | ×1,29 | ×0,83 |
| Com os itens e o guardião de hoje | ×1,50 | ×1,17 |
| **Com os itens e o guardião 40 e 40 (recomendo)**: vestido | **×1,08** | **×1,00** |
| O mesmo guardião, sem itens | ×0,46 | ×0,56 |

Com o guardião em 40 nos dois destinos (`TRIP_GUARD[...]["hold"]`), o morador vestido traz o mesmo de hoje (a meta da
calibração de 23/11: quem leva 2 salas traz o mesmo de antes), e o morador sem itens traz metade do raro. Em cristais,
com uma Ilha por dia: uns 1,5 por mês vestido e uns 0,8 sem itens (hoje, uns 1,25). É o "obrigado a farmar item pra
todos": quem não veste o morador perde metade do raro. Nas Ruínas, o sem itens leva até 4 salas e volta sem passar,
como já acontecia com o fraco. A Trilha continua sem guardião.

**A Arena com os moradores vestidos** (100 rodadas por cenário):

| Cenário | A rodada (mediana) | Quem vence |
|---|---|---|
| Só os moradores vestidos (o melhor de cada conta) | 6 s | o de nível 125: 100% |
| Os ativos e os moradores vestidos | 4 s | o ativo da conta 37: 71%; o da conta 1: 15%; os moradores: 2% a 8% |
| (antes) os moradores sem itens | 46 s | o de nível 125: 100% |

O item não muda quem vence entre os moradores (o nível 125 contra os de 18 a 22). Só deixa a luta mais curta: de 46 s
para 6 s, porque o mais forte bate mais. A luta de um golpe entre os ativos (0 a 2 s) continua.

**A economia dos itens:** nenhuma fonte nova. Cada morador vestido prende até 7 itens do baú (60 vagas): com 5
moradores, 35. O baú enche antes e desmonta o pior comum ou incomum mais cedo, e sobra menos combustível para o elevar.
É o ralo que o dono pediu: o farm passa a valer para mais de um bichinho.

### A liga diária, sem divisões

**Como os pontos entram hoje** (`petleague`): o desafio vencido vale 3 (a revanche vencida, 6, e ela não gasta o desafio
do dia), o perdido vale 1, e quem segura um desafio ganha 1. A rodada da Arena vale 1 no primeiro título do dia. O
desafio tem o limite de 5 por dia. A defesa segurada não tem limite próprio: depende dos desafios dos outros (no máximo
5 de cada conta).

**Os pontos de cada dia** (17 a 22/11, seis dias):

| Conta | Os seis dias | Soma | Na semana, hoje |
|---|---|---|---|
| 37 | 18, 13, 8, 10, 15, 18 | 82 | Diamante: 500 moedas, 100 de pó, 2 pedras, 1 néctar |
| 1 | 14, 2, 13, 21, 12, 10 | 72 | Ouro: 300 moedas, 50 de pó, 1 pedra |
| 20 | 9, 5, 3, 0, 10, 1 | 28 | Prata: 150 moedas, 20 de pó |
| 5 | 3, 3, 4, 9, 4, 2 | 25 | Bronze: 60 moedas |

**A proposta:**
- **O prêmio do dia sai dos pontos do dia:** cada ponto vale 20 moedas e 1 de pó, até o teto de 15 pontos por dia (cinco
  vitórias). Paga na virada do dia, na primeira vez que a pessoa abre o bichinho, com uma linha no diário (o mesmo
  `settle`, por dia). O teto segura a revanche, que não gasta o desafio, e a defesa segurada.
- **A pedra e o néctar, inteiros, pelo dia cheio:** o dia com 10 pontos ou mais é um dia cheio. A conta guarda quantos
  dias cheios fez, e o contador nunca zera (sem temporada, nada zera; sem sequência para não virar obrigação: perder um
  dia não perde nada). A cada 3 dias cheios, uma pedra; a cada 10, um néctar.
- **A rodada da Arena tem teto:** ela continua valendo no máximo 2 pontos por dia: o primeiro título (1) e a presença do
  dia (1, com 20 rodadas lutadas). Sem esse teto, as 320 rodadas do dia valeriam 320 pontos para o mais forte. Com o teto
  do dia em 15, a rodada pesa para quem desafia pouco, que é quem deixa o morador na Arena.
- **As divisões saem.** A tabela da Turma continua, com os pontos de hoje e os dias cheios de cada um, sem prêmio por
  posição.

**Antes e depois por semana** (os seis dias medidos, com o teto aplicado; depois, sem a presença e o título da Arena,
que somam até 2 por dia para quem não chega ao teto):

| Conta | Hoje: moedas, pó, pedra, néctar | Depois: pontos com o teto | Moedas | Pó | Dias cheios | Pedra | Néctar |
|---|---|---|---|---|---|---|---|
| 37 (joga muito) | 500, 100, 2, 1 | 76 | 1.520 | 76 | 5 | 1,7 | 0,5 |
| 1 (joga muito) | 300, 50, 1, 0 | 66 | 1.320 | 66 | 5 | 1,7 | 0,5 |
| 20 (joga pouco) | 150, 20, 0, 0 | 28 | 560 | 28 | 1 | 0,3 | 0,1 |
| 5 (joga pouco) | 60, 0, 0, 0 | 25 | 500 | 25 | 0 | 0 | 0 |
| **Todas** | 1.010, 170, 3, 1 | | 3.900 | 195 | | 3,7 | 1,1 |

A pedra e o néctar da tabela são a média por semana: na conta, eles chegam inteiros a cada 3 e 10 dias cheios. Com a
presença e o título da Arena (até +2 por dia), a conta 5 passaria de 25 para até 39 pontos, e a 20 faria mais dias
cheios.

O que a tabela mostra:
- **O total quase não muda na pedra e no néctar** (3 para 3,7 pedras e 1 para 1,1 néctar por semana nas quatro contas), mas
  sai de uma conta só e se espalha por quem joga todo dia. Os dois são raros por decisão do dono. As contas guardam hoje
  113, 84, 53 e 18 pedras e 17, 10, 5 e 2 néctares, e a defesa dá até umas 3 pedras por dia: a liga é uma fonte pequena dos
  dois.
- **As moedas sobem de 1.010 para 3.900 por semana nas quatro contas.** Para quem joga todo dia, são uns 1.500 por
  semana: menos de um giro da máquina do rancho (2.000). A conta que mais gasta ganha de 7 mil a 32 mil por dia.
- **O pó fica perto do de hoje** para quem joga muito (76 contra 100 no Diamante) e sobe para quem joga pouco (de 0 a 20
  para 25 a 28). Quinze de pó é menos de uma hora de defesa.
- **Quem joga pouco passa a ganhar alguma coisa todo dia** em que joga, em vez de ficar abaixo do Bronze.

### As etapas, refeitas (cada uma num commit)

1. **A clareza:** o texto da Arena diz 3 minutos, e o cartão mostra os títulos de hoje.
2. **Os itens no morador:** vestir um morador pelo cartão dele no rancho (o mesmo diálogo do equipamento, com o
   `pet_id` do morador). O guardião passa a ver os itens (`guard_rooms` com `petgear.worn`), com a força nova (40 e 40).
   As viagens que já saíram voltam pela regra de antes (o plano é decidido na saída). O mapa e `docs/decisoes.md` mudam
   junto.
3. **O morador na Arena, vestido:** a lore da Arena antes (`docs/bichinho-lore/lugares/arena.md`). O morador vai e
   volta como na expedição (o ofício para), um lutador por conta, e a rodada pede duas contas.
4. **A liga diária:** `petleague` passa a contar o dia, sem `DIVISIONS`. O prêmio por ponto, com o teto, e o contador dos
   dias cheios, com a pedra e o néctar. A presença do dia entra como o segundo ponto da rodada. A semana de 23/11, a
   primeira que pagaria, passa a pagar por dia desde a publicação: ninguém tinha recebido nada dela.
5. **A arte:** o agente `bichinho-arte` põe a rodada na cena, o morador vestido na areia e na sala do guardião, e a liga
   sem as divisões.
6. **Conferir em uma semana:** o uso da Arena e das expedições, os cristais, os pontos e os prêmios do dia
   (`scripts/bichinho_arena.py`, `scripts/bichinho_expedicoes.py --moradores`).

### Os riscos, de novo

- **A Arena com os moradores continua decidida pelo nível.** O item não muda quem vence entre os moradores de hoje, e o
  ativo ganha deles. A presença do dia é o que dá ponto a quem perde.
- **O guardião fixo envelhece:** o morador sobe uns 5 níveis por semana e o item cresce. Os 40 servem para os moradores de
  hoje. Se em duas semanas a mediana passar numa sala, o guardião sobe de novo (é um número).
- **A conta com poucos itens livres** (a 37 tem 17) veste menos moradores, e eles trazem menos raro. É o farm que o dono
  quer, e é preciso dizer isso no cartão do guardião ("vestido, ele passa mais rápido").
- **O prêmio todo dia vira obrigação?** O contador dos dias cheios não zera nem pede dias seguidos: perder um dia só
  atrasa a próxima pedra.

### O que ainda é do dono

1. **As doses da liga diária:** 20 moedas e 1 de pó por ponto, até 15 pontos; o dia cheio com 10; a pedra a cada 3 dias
   cheios e o néctar a cada 10, no contador que nunca zera (recomendo). A outra forma é a sequência de dias seguidos, que
   pressiona mais e pune quem falta.
2. **O guardião com os itens:** subir para 40 e 40, e o vestido traz o mesmo de hoje e o sem itens, a metade
   (recomendo). A outra forma é deixar o guardião como está, e o item vira um bônus puro (+17% a +50% nas coisas raras e
   no cristal).
3. **A luta da Arena continua decidida pelo nível** (de 4 a 6 s com os moradores vestidos). Aceitar por agora
   (recomendo) ou abrir a conversa da luta do topo, que pede a validação forte.

**O rascunho da resposta (Vamos fazer):**

> Vamos fazer, um pouco diferente do pedido. Um morador do rancho vai poder ficar na Arena, com os itens que vestir, sem
> tirar o bichinho ativo da defesa, e a rodada vai aparecer na tela. A liga passa a pagar todo dia, pelos pontos do dia,
> com um limite: lutar as rodadas também conta, vencendo ou não. Não vai ter prêmio só para o primeiro: ele iria quase
> sempre para o mesmo bichinho. Obrigado pela ideia!

## A terceira rodada: o guardião, os prêmios da viagem, o nível na arena e a arena contínua (23/11/2026)

O dono aprovou subir o guardião e trouxe quatro pontos: a meta do guardião, os prêmios da viagem (e a ordem entre o
cristal e o ovo), a pergunta de por que o nível manda na arena e a ideia da arena contínua com pontos por ação.

As réguas: `uv run python scripts/bichinho_expedicoes.py --guardiao` (o golpe por segundo de cada bichinho com os
melhores itens da conta e as salas de cada guardião em cada calibração) e
`uv run python scripts/bichinho_arena.py --pontos` (os abates, as ajudas, o time e o último em pé de cada um).

### 1. O guardião, pela meta do dono

> "Que os personagens mais fortes do jogo atualmente fiquem a ponto de não passar (mesmo com item) na expedição de 8h,
> próximo de não passar na de 4h e passando na de 2h."

**Os destinos:** a Trilha é a de 2 horas (4 salas), as Ruínas a de 4 (8 salas) e a Ilha a de 8 (16 salas). A Trilha
não tem guardião, e ganha um. A lore já tem o lugar dele: a toca embaixo da raiz grande, "ninguém sabe o que mora lá".
Proponho que quem mora lá seja um Ouriço do Bosque grande, que já anda pela mata, de folha (o nome e a lore vêm antes do
desenho, em `docs/bichinho-lore/lugares/trilha-da-mata.md`).

**O que a meta quer dizer em salas** (a regra de 23/11: as salas da luta saem do fim, e as coisas raras ficam depois
dele):

| Destino | Salas depois do começo do guardião | "Passando" | "Próximo de não passar" | "A ponto de não passar" | Não passa |
|---|---|---|---|---|---|
| Trilha (2 h), `tail` 3 | 3 | 1 sala: o raro igual a hoje | | | 3 salas |
| Ruínas (4 h), `tail` 3 | 4 | | 3 salas: metade do raro | | 4 salas |
| Ilha (8 h), `tail` 4 | 5 | | | 4 salas: um terço do raro | 5 salas (hoje o máximo é 4: sobe para 5 na Ilha) |

**O golpe por segundo de cada um, com os melhores itens da conta** (o que o guardião mede: `dmg × rate` da luta da
arena):

| Quem | Nível | Golpe por segundo |
|---|---|---|
| O ativo da conta 1 | 228 | 25.933 |
| O ativo da conta 37 | 166 | 3.673 |
| O ativo da conta 20 | 80 | 2.034 |
| O melhor morador (conta 5, um ex-ativo) | 125 | 376 |
| Os outros 11 moradores | 9 a 25 | 31 a 90 |
| O ativo da conta 5 | 44 | 50 |

A distância entre o mais forte e o mais fraco é de 800 vezes. O guardião conta salas (de 1 a 5): ele só separa quem está
numa faixa de umas 4 vezes de força. Calibrado no mais forte, todo mundo abaixo dele não passa.

**As duas leituras de "o mais forte do jogo":**

| Calibrado em | Trilha | Ruínas | Ilha | Quem passa |
|---|---|---|---|---|
| O ativo da conta 1 (25.933) | 19.450 | 56.600 | 130.800 | só ele, se virar morador; os outros 15 não passam em nenhum destino |
| **O mais forte que viaja hoje, o morador da conta 5 (376), e a Trilha para o morador vestido (recomendo)** | **40** | **1.100** | **1.900** | ver abaixo |

Quem viaja é o morador. O ativo só viaja se for para o rancho e deixar a defesa, e por isso a recomendação calibra as
Ruínas e a Ilha no morador mais forte de hoje. A Trilha fica em 40 para valer a frase do dono do outro lado: o mais forte
passa com folga, e o morador comum passa se estiver vestido.

**Quem passa com o guardião recomendado** (as salas; "não" = volta sem as coisas raras):

| Quem (com os melhores itens da conta) | Trilha (40) | Ruínas (1.100) | Ilha (1.900) |
|---|---|---|---|
| O morador da conta 5 (nível 125, 376) | 1 | 3 | 4 |
| Os ativos 1, 37 e 20, se viajassem | 1 | 1 | 1 a 2 |
| Os moradores de nível 9 a 25, vestidos (31 a 90) | 1 a 2 | não | não |
| Os mesmos moradores sem itens (11 a 17) | quase todos não (os de brasa, fortes contra a folha, em 2) | não | não |

**O que isso faz:** a Trilha vira a viagem do morador vestido (sem itens, quase ninguém passa). As Ruínas e a Ilha viram o fim
do jogo dos moradores: hoje só um passa, raspando. Os moradores sobem uns 5 níveis por semana, e o de nível 20 precisa de
umas 4 vezes a força de hoje para as Ruínas. O pó das Ruínas (30), as moedas e a comida não dependem do guardião: quem não
passa ainda traz isso.

### 2. Os prêmios da viagem, e o cristal contra o ovo

> "Melhore levemente os bônus de ouro e pó, na de 2h e 8h (pra quem passar o guardião), e na de 8h aumenta a chance de
> conseguir cristal." E: "precisa ver se faz sentido ele ser mais raro que o ovo, uma vez que o ovo você consegue cristal e
> às vezes mais que um."

**Hoje:** na Ilha, o cristal sai em 5% das viagens e o ovo em 1%, os dois vezes a sorte das salas depois do guardião (de
×0,33 a ×1,5; a média dos moradores sem itens é ×0,83). **O cristal já é cinco vezes mais comum que o ovo.** O que dá a
impressão contrária é o uso: em 23 Ilhas, nenhum dos dois saiu (o esperado era 1 cristal e 0,2 ovo).

**O que o ovo rende em cristais:** o ovo selvagem é sempre comum. Solto da reserva, não deixa nenhum cristal (só o raro
para cima deixa, `petlegacy.RELEASE`). Morando no rancho, ele não envelhece e não deixa nada. Ele só vira cristal se for o
ativo a vida inteira (de 45 a 80 dias): 1 × (1 + o nível ÷ 50) na despedida, mais 2 por marco da vida cumprido (até 10
marcos). Um comum que chega ao nível 100 com 5 marcos deixa 13. O ovo vale mais que o cristal, mas devagar, e só para
quem joga a vida dele. **A ordem de hoje faz sentido: o ovo mais raro que o cristal.** Proponho manter a proporção de uns 5
para 1.

**A proposta** (só para quem passa o guardião):

| | Hoje | Quem passa o guardião |
|---|---|---|
| Trilha (2 h): moedas | 600 a 1.000 | 720 a 1.200 (+20%) |
| Trilha: pó | 0 | 10 |
| Ilha (8 h): moedas | 40 a 70 | 1.200 a 2.000 |
| Ilha: pó | 0 | 40 |
| Ilha: cristal | 5% × a sorte das salas | 10%, do próprio guardião: quem passa tem a chance inteira, sem depender das salas |
| Ilha: ovo | 1% × a sorte das salas | 2% × a sorte das salas |
| Ruínas | 30 de pó, 18 a 32 moedas | sem mudança (o dono não pediu) |

O pó e as moedas a mais são pouco: 40 de pó em 8 horas são 5 por hora, contra 16 da defesa, e 2.000 moedas são um giro
da máquina. O cristal sai do guardião (quem passa tem os 10%) porque, com a meta do dono, o mais forte passa a Ilha
raspando, em 4 salas, e a sorte das salas o deixaria com um terço do raro: o cristal "aumentado" daria menos que hoje.

**Os cristais e os ovos por mês, com uma Ilha por dia:**

| | Cristais | Ovos |
|---|---|---|
| Hoje, um morador sem itens (a regra de 23/11) | 1,25 | 0,25 |
| Depois, quem passa (hoje, só o morador da conta 5) | 3,0 | 0,2 (4 salas) a 0,6 |
| Depois, quem não passa | 0 | 0 |
| Nas quatro contas, se todas mandarem a Ilha todo dia | de ~3,75 para ~3,0 (concentrado em quem passa) | de ~0,75 para ~0,2 a 0,6 |

Os 3 cristais por mês de quem passa ficam dentro dos 1,5 a 4,5 aprovados em 20/11. As contas guardam 0 cristais hoje
(`scripts/economia_bichinho.py`): o cristal continua raro, e passa a ser o prêmio de quem tem o morador forte e vestido.

### 3. Por que, mesmo com o item, o nível manda na arena

> "Não entendi por que mesmo com item o que manda é o lvl na arena."

**Em linguagem de jogador:** na defesa, o item é um multiplicador gigante: um item 100 níveis acima bate centenas de
vezes mais forte. Na arena, de propósito, o item soma uma porcentagem das forças que o bichinho já treinou, e o nível do
item entra bem achatado. Então o item multiplica o que você tem: +60% em cima de um bichinho de nível 20 é pouco, e +60%
em cima de um de nível 200 é muito. Quem tem mais nível tem mais forças, mais talentos e mais escolhas, e o item aumenta
essa diferença em vez de fechar.

**Os números:**
- **O nível:** cada nível soma em todas as forças, mais o treino; a cada 5 níveis vem um talento, a cada 10 uma escolha
  única. A vida e o golpe crescem os dois com o nível, então a força na luta cresce perto do quadrado do nível. Sem itens,
  o ativo de nível 228 bate 110 vezes mais por segundo que o morador de nível 22 (1.915 contra 17).
- **O item na arena:** a raridade dá a porcentagem das forças (de +10% no comum a +60% no lendário, cada peça), e o nível
  do item entra pelo logaritmo do poder (`petarena.GEAR_K`, 0,02 por potência de dez). Um item de nível 1.000 tem poder de
  uns 10^25: na defesa, ×10^25 no golpe; na arena, +50%. Os talentos e os efeitos dos itens entram com a potência 0,7
  (`SOFT`), e o poder do arcano com 0,65 (`SOFT_POWER`), para nenhum multiplicador decidir sozinho.
- **Medido:** os melhores itens da conta deixam o morador de 3 a 5 vezes mais forte (de 17 para 90 no nível 22). O ativo
  da mesma conta continua umas 300 vezes à frente.

**É intencional** (17/11/2026, `docs/decisoes.md`): "O nível do item quase não conta na arena, porque o poder entra em
logaritmo. A divisão ficou assim: a defesa (PvE) mostra o farm de itens, e a arena (PvP) mostra a build e o treino." A
raridade conta: na bateria de 17/11, os itens comuns no lugar dos raros caíam para 12% de vitórias, e sem nenhum item para
3%.

**Se o item pesasse mais na arena** (o `GEAR_K` maior, ou o poder entrando direto, como na defesa): quem tem o item de
nível mais alto venceria sempre, a roda dos elementos (forte de 70 a 78%) e o triângulo das builds perderiam o peso, e o
treino e os talentos deixariam de decidir. A arena viraria uma segunda defesa. É uma decisão do dono, e pede a validação
forte (`scripts/arena_balance.py`) antes.

### 4. A arena contínua com pontos

> "Matou um é ponto, ajudou é ponto, tava no time de quem matou é ponto (não a mesma quantia, precisa ser dimensionado),
> foi o último a ficar vivo mais ponto, e a batalha fica contínua: morre, dá um tempo de respawn e volta."

**O que já existe e serve:** a luta em tempo real (`petarena.brawl`), com as alianças sorteadas pela personalidade
(`pacts`), o golpe e quem caiu guardados na reprise (`shots`, `downs`), a areia que fecha no fim (`CLOSE`) e a rodada a
cada 3 minutos (`ROUND_EVERY`). A defesa já é mostrada assim: o servidor simula a rodada inteira, e a página toca o
segundo de agora (`petDefTime`).

**Os pesos, medidos nas rodadas de hoje** (150 lutas por cenário; o abate é o último golpe antes da queda, a ajuda é ter
batido nele nos 10 segundos antes, o time é estar na aliança de quem derrubou):

| Pesos: abate 3, ajuda 2, time 1, último em pé 3 | Abates | Ajudas | Time | Último | Pontos por luta | Parte dos pontos | Parte dos títulos (hoje) |
|---|---|---|---|---|---|---|---|
| **Os 4 ativos:** o 37 (nível 166) | 2,01 | 0,36 | 0,15 | 0,96 | 9,8 | 58% | 92% |
| o 1 (228) | 0,88 | 0,26 | 0,13 | 0,03 | 3,4 | 20% | 3% |
| o 20 (80) | 0,11 | 0,87 | 0,32 | 0 | 2,4 | 14% | 1,5% |
| o 5 (44) | 0,01 | 0,49 | 0,34 | 0,01 | 1,4 | 8% | 3,5% |
| **Um por conta** (os ativos 37 e 20, os moradores vestidos 1 e 5): o ativo 37 | 2,57 | 0,09 | 0,11 | 0,99 | 11,0 | 64% | |
| o ativo 20 | 0,21 | 0,68 | 0,22 | 0 | 2,2 | 13% | |
| o morador 5 (125) | 0,21 | 0,84 | 0,27 | 0,01 | 2,6 | 15% | |
| o morador 1 (22) | 0,01 | 0,39 | 0,47 | 0 | 1,3 | 7% | |
| **Só os moradores vestidos:** o de nível 125 | 1,91 | 0,01 | 0,06 | 1,00 | 8,8 | 93% | 100% |
| os de nível 19 e 22 | 0 a 0,09 | 0,01 a 0,03 | 0,10 a 0,21 | 0 | 0,2 a 0,4 | 2% a 4% | 0% |

**O que a tabela mostra:** com os pontos por ação, o fraco passa de 1,5% a 3,5% dos títulos para 7% a 20% dos pontos,
pela ajuda e pelo time. O forte ainda leva a maior parte (58% a 64%). Quando a diferença é muito grande (o de nível 125
contra os de 20), nem a ajuda salva: o forte derruba antes de alguém encostar.

**As opções:**

1. **O ciclo contínuo com volta (recomendo).** A rodada de 3 minutos vira um ciclo: quem cai volta em 10 segundos, com a
   vida cheia, num ponto sorteado da areia. Nos últimos 20 segundos, a areia fecha (o `CLOSE` de hoje) e ninguém volta:
   o último em pé leva o bônus. Os pontos são os da tabela (abate 3, ajuda 2, time 1, último 3) e formam o **placar do
   dia**, que a Arena mostra para todos, sem prêmio por posição. Para a liga diária, o placar vira pontos com teto: 1
   ponto da liga por 20 do placar, até 4 por dia, mais a presença do dia (1, para quem lutou 20 ciclos), no lugar do
   primeiro título. Com o teto da liga em 15 por dia, a Arena dá no máximo 5: ajuda a fechar o dia cheio (10), mas
   sozinha não fecha.
   - **Na tela:** o servidor simula o ciclo inteiro no começo dele (a luta é determinística), e a cena toca o segundo de
     agora, como a defesa. O placar do dia fica no cartão da Arena.
   - **O custo:** uma luta de 180 segundos com seis leva de 0,03 a 0,3 s para simular. São 20 ciclos por hora por grupo:
     menos de 6 segundos de processador por hora. O que pesa é a reprise: um ciclo de 3 minutos com volta guarda dezenas
     de vezes mais golpes que a rodada de hoje (2 a 3 KB). Guarda-se só a reprise do ciclo de agora e a do anterior, e o
     placar fica no estado de cada um (não em `pet_battles`).
   - **Quem leva tudo:** o placar do forte enche os 4 pontos da liga em menos de uma hora; o do fraco, entre os ativos
     (1,4 por luta), em umas 4 horas. Entre os moradores, o fraco quase não pontua, e é a presença que garante o ponto
     dele.
2. **Os pontos por ação nas rodadas de hoje, sem a volta.** A rodada continua acabando quando sobra um. Mudam só os
   pontos (a tabela acima) e o placar do dia. É o menor movimento e já dá ao fraco de 7% a 20% dos pontos, mas não é a
   "batalha contínua" do pedido, e a luta de um golpe entre os ativos continua a durar de 0 a 2 segundos.
3. **A luta sem fim, sem ciclo.** Uma luta só, que nunca acaba, simulada em pedaços e levando o estado de um pedaço para o
   outro. Não recomendo: a reprise não tem começo nem fim para a página tocar, "o último em pé" não existe, e cada pedaço
   depende do anterior (uma falha no servidor perde a luta).

**O que fica para medir na hora de fazer:** os pontos com a volta (a tabela é sem ela; com a volta, o forte derruba o
mesmo fraco várias vezes num ciclo, e o abate pode pesar mais do que a tabela mostra). Os pesos e a conversão (20 do
placar por ponto) se fecham com `scripts/bichinho_arena.py --pontos`, já com a volta.

### As etapas, de novo (cada uma num commit)

1. A clareza (o texto da Arena, os títulos de hoje).
2. Os itens no morador e o guardião novo: a lore do dono da toca, o guardião da Trilha (40), as Ruínas (1.100) e a Ilha
   (1.900, com até 5 salas), os prêmios de quem passa, o cristal do guardião (10%) e o ovo (2%).
3. O morador na Arena, vestido, um por conta (a lore da Arena antes).
4. A liga diária (o prêmio por ponto, o teto, os dias cheios).
5. A arena contínua (a opção escolhida), com os pontos por ação, o placar do dia e a conversão para a liga.
6. A arte (o agente `bichinho-arte`): o dono da toca, a rodada na cena, o morador vestido, o placar.
7. Conferir em uma semana: os cristais e os ovos, quem passa cada guardião, os pontos e os prêmios do dia.

### O que ainda é do dono

1. **Qual "mais forte" o guardião mede:** o morador mais forte que viaja hoje, com a Trilha para o morador vestido (40,
   1.100 e 1.900, recomendo), ou o ativo mais forte do jogo (19.450, 56.600 e 130.800), em que só ele passa, e só se virar
   morador.
2. **O cristal na Ilha:** 10% para quem passa o guardião, sem depender das salas, e o ovo em 2% (recomendo). A outra
   forma é a chance continuar presa à sorte das salas, e aí o mais forte, passando raspando, traria menos cristal que hoje.
3. **A arena contínua:** o ciclo de 3 minutos com a volta em 10 segundos, o placar do dia e até 5 pontos da liga por dia
   (recomendo), ou só os pontos por ação nas rodadas de hoje.

**O rascunho da resposta (Vamos fazer), refeito:**

> Vamos fazer, um pouco diferente do pedido. Um morador do rancho vai poder ficar na Arena com os itens que vestir, sem
> tirar o ativo da defesa. A luta vira contínua: quem cai volta, e cada derrubada, ajuda e o último em pé contam no placar
> do dia, que aparece na tela. A liga passa a pagar todo dia, com um limite. Não vai ter prêmio só para o primeiro: ele
> iria quase sempre para o mesmo bichinho. Obrigado pela ideia!

## A quarta rodada: o que o dono decidiu e o que foi feito (23/11/2026)

**As decisões:**
- **O guardião é calibrado pelo mais forte do jogo** ("não, o mais forte do jogo mesmo, é pra melhorar os bônus depois
  dele pensando nisso, o conteúdo antes dele é com recompensa early game, o depois dele late").
- **A arena contínua:** o ciclo de 3 minutos, a volta em 10 segundos, os últimos 20 segundos sem volta, o bônus do último
  em pé, o placar do dia sem prêmio por posição e até 4 + 1 pontos na liga por dia. "Importante no retorno voltar com
  todos vivos": cada ciclo novo começa com todos vivos e com a vida cheia.
- **Já decidido:** os moradores vão à expedição e à Arena com os itens que vestem; a liga é diária, sem divisões (20
  moedas e 1 de pó por ponto, até 15 por dia, o dia cheio com 10, uma pedra a cada 3 dias cheios e um néctar a cada 10,
  no contador que nunca zera).

### Etapa 1: a expedição

- **O guardião nos três destinos** (`pet.TRIP_GUARD`), com o golpe do mais forte de 23/11 (25.933 por segundo, raio):

  | Destino | Guardião | O mais forte | Os outros de hoje |
  |---|---|---|---|
  | Trilha (2 h): o Ouriço da toca, de folha (novo) | 19.000 | 1 sala: passa | não passam |
  | Ruínas (4 h): o guardião de pedra | 56.000 | 3 de 4: perto de não passar | não passam |
  | Ilha (8 h): o Caranguejo das pedras | 130.000 | 4 de 5: a ponto de não passar | não passam |

- **O prêmio do começo e o do fim:** o de sempre cai antes do guardião, para todos, sem a sorte das salas (na média, o
  de antes de 23/11). O do fim (`TRIPS[...]["end"]`) vem depois dele, para quem passa, pelas salas que sobram: a Trilha
  800 a 1.200 moedas e 20 de pó; as Ruínas 60 de pó, a cápsula em 50% e o cristal em 5%; a Ilha 2.000 a 3.000 moedas, 80
  de pó, o cristal em 20% e o ovo em 4%. O mais forte de hoje leva o inteiro na Trilha, a metade nas Ruínas e um terço
  na Ilha. Com uma Ilha por dia, ele faria uns 3,3 cristais por mês (5% do começo e 6,7% do fim), dentro dos 1,5 a 4,5
  aprovados em 20/11; quando ele passar a Ilha numa sala, até 7,5.
- **O morador veste itens:** o baú tem a fila de quem veste (o ativo e os moradores), e cada item fica num bichinho só.
- **Como o mais forte chega à expedição:** pela troca de bichinho que já existe. O ativo vai para a reserva com os itens
  que veste, mora no rancho e viaja; enquanto isso, a conta defende com outro. A calibração vale para quem tiver essa
  força como morador. O guardião não sobe sozinho: `scripts/bichinho_expedicoes.py --guardiao` refaz a conta quando o
  topo mudar.
- **A arte que falta** (o agente `bichinho-arte`): o Ouriço da toca enrolado na sala da toca, cedendo a cada golpe, e o
  desenho dele no cartão da Trilha. Por enquanto, a sala da luta é a da toca, sem ele.

### Etapa 2: a liga diária

`petleague.py` passou a contar o dia: 20 moedas e 1 de pó por ponto, até 15; o dia cheio com 10, no contador da conta
(`pet_mats`, `liga_dias`), que nunca zera; a pedra a cada 3 dias cheios e o néctar a cada 10. O prêmio chega no dia
seguinte, uma vez por dia da conta (`liga_dia`, o último dia pago), mesmo trocando de bichinho. A tabela é a de hoje,
sem divisões. O esquema do banco não mudou.

### Etapa 3: a arena contínua

- **O ciclo:** a cada 3 minutos; quem cai volta em 10 segundos, inteiro; nos últimos 20 segundos a areia fecha e ninguém
  volta; o último em pé leva o bônus. Cada ciclo começa com todos vivos e a vida cheia.
- **Os pontos por ciclo** (abate 3, ajuda 2, time 1, último 3), medidos com a volta (`scripts/bichinho_arena.py --pontos`,
  30 ciclos por cenário):

  | Cenário | Pontos por ciclo | Parte do placar |
  |---|---|---|
  | Os 4 ativos: o 37, o 1, o 20 e o 5 | 83, 48, 39, 21 | 43%, 25%, 20%, 11% |
  | Um por conta: os ativos 37 e 20, os moradores vestidos 1 e 5 | 94, 26, 17, 25 | 58%, 16%, 10%, 16% |
  | Só os moradores vestidos: o de nível 125, o 23 e o 20 | 51, 6, 3 | 85%, 10%, 5% |

  Com a volta, o fraco pontua pela ajuda e pelo time (o ativo da conta 5 faz 11% do placar; nos títulos, fazia 3%). Entre
  os moradores, o nível ainda decide, e a presença é o que garante o ponto do fraco.
- **Na liga do dia:** um ponto a cada 300 do placar, até 4 (o forte chega em uns 13 ciclos, o do meio em uns 60), mais 1
  pela presença (20 ciclos). No máximo 5 dos 15 do dia: a Arena ajuda a fechar o dia cheio, mas sozinha não fecha.
- **O morador na Arena:** um lutador por conta (o ativo ou um morador, com os itens que veste); o ofício para enquanto ele
  luta; na Arena, ele não viaja; o ativo que vai à Arena traz o morador de volta.
- **Na página:** o ciclo de agora toca no cartão da Arena, como a defesa toca a rodada dela, e embaixo fica o placar do dia.
- **O servidor:** um ciclo de 4 lutadores leva uns 0,3 s para simular (uns 7 s por hora por grupo). Os dois ciclos mais
  novos guardam a reprise (uns 25 KB cada); os outros, só o placar, por 8 dias. O esquema do banco não mudou.
- **Conferir em 30/11:** quantas contas deixam alguém na Arena, os pontos de cada uma na liga e se o fraco chega à presença
  (`scripts/bichinho_arena.py`).

## A Arena paga mais que o rancho, e o campeão do dia leva o troféu (24/11/2026)

O dono: "eu queria que o jogador ficasse em dúvida entre ter que deixar o bicho dele farmando e ir lá na arena... quem
acumulou mais ponto no dia precisa levar algum prêmio diferencial... no rancho você tem 4, 5 lugares, a arena é um só. A
arena precisa ser melhor." A medida (o agente `bichinho-design`, com os dados de 23 e 24/11): um dia inteiro na Arena
pagava no máximo 5 pontos da liga (100 moedas e 5 de pó), menos que um posto do rancho (de 5,5 a 14,8 pó); o forte batia o
teto em uma hora, e o fraco só levava a presença. Isso volta atrás no "sem prêmio por posição" de 23/11, a pedido do dono.

- **O pagamento, por fora do teto de 15 da liga:** um ponto a cada 20 ciclos lutados (`pet.ARENA_HOUR`) e um a cada 300
  do placar, em que cada ciclo conta até 30 (`ARENA_CYCLE_CAP`): o forte rende o dia inteiro. Um morador o dia inteiro faz
  uns 28 a 72 pontos (de 560 a 1.440 moedas e de 28 a 72 de pó). No dia cheio, a Arena conta até 5.
- **O campeão do dia:** o 1º do placar entre as contas que lutaram juntas, com 20 ciclos ou mais, se venceu alguém com
  esse tanto (`pet.arena_champions`; no empate, os dois). Leva o troféu da conta no acerto da liga, que aparece com o
  bichinho ativo, e no dia seguinte a defesa dele e a de quem defende junto no mesmo lugar anda a cada 80 s, e não a cada
  100 (`petdefense.TROPHY_ROUND`; não empilha; o chefão de evento não sente). O troféu do primeiro último em pé do dia saiu.
- **O aviso:** quem era o 1º e foi passado, depois das 18 h, recebe um aviso no sino e no celular, um por dia.
- **O que o dono escolheu:** o troféu com o bônus na defesa (no lugar de pontos e pedra), o troféu só do campeão e o aviso.
  O intervalo de 80 s e a hora de 20 ciclos foram as recomendações do agente.
- **Conferir em 01/12:** quem fica na Arena o dia inteiro, o pó que entrou na semana (a previsão era de +16% a +22%) e se
  alguém troca pelo principal no fim do dia. Se o pó pesar, o botão é o `ARENA_HOUR` (30 dá no máximo 16 por dia).
- **Um pouco mais por ponto (24/11/2026, o dono: "sobe apenas um pouco... o resto vemos depois, num refactory exclusivo dos
  itens do rancho"):** cada ponto da Arena paga 30 moedas e 1,5 de pó (`pet.ARENA_PAY`); os dos desafios seguem em 20 e 1.
  Um morador o dia inteiro na Arena: de uns 42 a 108 de pó e de 840 a 2.160 moedas. A revisão dos itens do rancho (o
  descanso em minutos, as estrelas até ★★★★★, os papéis novos e a Arena como ofício) foi proposta pelo `bichinho-design`
  e ficou para uma rodada própria.

