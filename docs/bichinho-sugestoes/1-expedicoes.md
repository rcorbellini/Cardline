# Sugestão #1: as expedições não compensam (análise, 20/11/2026)

**Status na caixa:** Vamos fazer (20/11/2026). O dono deixou as escolhas com o design ("pode tomar as rédeas e decidir
o que fica mais saudável"); elas estão em "A decisão", no fim.

**Duas rodadas.** A primeira (o resumo e as opções A, B e C, abaixo) consertava a viagem do bichinho principal. O dono
respondeu com ideias novas (mandar um morador do rancho, prêmios que não se acham em outro lugar, a viagem no desafio
do dia e o cenário que corre). A análise delas está em "A segunda rodada", e é ela que vale como recomendação.

A régua: `uv run python scripts/bichinho_expedicoes.py` (lê o banco só para ler). Mede o uso das expedições e compara a
Ilha com o que o bichinho faria nas mesmas horas (subir a defesa, segurar o muro, dormir), conta por conta, hoje e em
cada opção.

## Resumo

- **A pessoa tem razão, e o uso confirma:** em nove dias, só 4 expedições voltaram, de 2 das 4 contas, e nenhuma
  desde 16/11.
- **A experiência da viagem é boa; o item é que vira pó.** A Ilha dá meio nível no 137 (60 de experiência, 2,7 vezes o
  treino por energia). Mas o item nasce em 2 × o nível do bichinho (274), e o muro dele está no 1.644: desmontado,
  rende 3 de pó. As moedas são fixas (40 a 70, para contas com 37 mil a 122 mil). A cápsula (40%) é o único ganho que
  sobra, e as contas guardam de 8 a 52 fechadas.
- **De dia, nenhuma viagem ganha da defesa.** As quatro contas sobem de 500 a 850 níveis por dia, girando pelos
  lugares. Oito horas subindo dão 1,7 nível, 6 cápsulas, 130 de pó e uma pedra; oito horas na Ilha, 0,5 nível e 0,4
  cápsula. Prêmio que ganhasse da subida faria da expedição uma segunda defesa.
- **À noite, ela só disputa com o sono.** A defesa espera enquanto ele dorme, então a Ilha no lugar do sono não tira
  nada da defesa: tira a energia do sono (138 a menos no dia que dormindo). Hoje, essa troca dá +0,48 nível, mas a
  energia perdida dava uns 9 treinos (0,44 nível): fica no zero a zero, mais a cápsula que ninguém abre.
- **E a página não diz nada disso.** O cartão da expedição mostra as horas, a energia e "o que mais rende".
- **A recomendação (A):** o item da expedição nasce no nível do item do muro da conta, com a sorte do chefão (nunca
  comum), e o cartão diz o que ela traz e o que ele deixa de fazer. Ficam como estão a energia, a experiência e as
  moedas. É ajustar um número e ligar o que existe (degraus 1 e 2): nada novo.

## A sugestão

> "Arruma as expedições, não compensa hoje fazee elas" (20/11/2026, 1 gostei).

**O problema por trás do pedido:** a expedição custa mais do que traz, em todas as fases depois do começo. Quem
manda o bichinho perde a subida da defesa (de dia) ou o sono (à noite) e volta com moedas que não fazem falta, um item
que vai direto para o pó e uma cápsula.

**Os pontos tocados:** a economia (o item, a cápsula, a energia), o idle (o tempo trabalhando), o fim do jogo e a
clareza da página. É do bichinho, é dose e mecânica, e tem uma parte na tela (o cartão), que é do agente
`bichinho-arte`.

## O que existe hoje (medido em 20/11/2026)

**As expedições** (`pet.TRIPS`, `pet._trip_go`, `pet._trip_back`, 12/11/2026): três, de 2, 4 e 8 horas, para caber
num intervalo, numa tarde e numa noite. Gastam energia na saída (20, 35 e 55), param a defesa de onde ele estava e não
deixam cuidar, treinar nem dormir até a volta. A personalidade decide a viagem: o curioso acha mais, o sensível volta
mais cedo e traz menos, o valente ganha mais experiência, o guloso come metade da comida.

| | Trilha (2 h) | Ruínas (4 h) | Ilha (8 h) |
|---|---|---|---|
| Energia | 20 | 35 | 55 |
| Moedas (fixas) | 8 a 16 | 18 a 32 | 40 a 70 |
| Experiência (fixa) | 12 | 28 | 60 |
| Chance de item | 15% | 40% | 70% |
| O nível do item | 2 × o nível dele | igual | igual |
| A sorte no item (sem o comum) | 30% das vezes | igual | igual |
| Cápsula | — | 20% | 40% |
| Comida rara (às vezes o açaí) | 15% | 30% | 50% |
| O visual que não se vende | — | 5% | 15% |

**O uso:** 4 expedições voltaram (2 da Trilha e 2 da Ilha), de 2 contas, em 12 e 16/11. Nenhuma desde então. As 4
contas com bichinho estão nos níveis 64 a 137.

**A Ilha contra as outras 8 horas** (a conta 1, nível 137, o item do muro no 1.644, subindo 26 níveis por hora):

| As 8 horas | Níveis | Itens do nível do muro | Épicos que servem | Pó | Cápsulas | Energia no fim |
|---|---|---|---|---|---|---|
| Subir a defesa | 1,66 | 0 | 0 | 130 | 6,27 | +50 |
| Segurar o muro | 0 | 1,15 | 0,039 | 0 | 0 | +50 |
| Dormir | 0 | 0 | 0 | 0 | 0 | +133 |
| **A Ilha, hoje** (o item nasce no 274) | 0,48 | 0 | 0 | 3 | 0,40 | −5 |

As outras três contas dão o mesmo desenho (o script mostra todas): a subida rende 3,5 vezes a experiência da Ilha e
15 vezes as cápsulas.

**O que a tabela mostra:**
1. **O item é o defeito.** Ele nasce em 2 × o nível (a regra de 12/11, de quando o teto era outro). O teto do item
   passou para 12 × o nível (19/11) e o muro das contas foi para 724 a 1.648: o item da viagem ficou 500 a 1.400
   níveis abaixo e só vira pó.
2. **A experiência não é o problema.** 60 de experiência por 55 de energia é 2,7 vezes o treino (6 por 15). A Ilha dá
   de 0,48 a 0,85 nível por viagem, só que a página não conta.
3. **As moedas e a cápsula não pesam.** As moedas sobram desde o teto de 17/11, e as cápsulas se acumulam fechadas
   (8, 27, 52 e 27), porque a subida dá 6 a cada 8 horas.
4. **Na viagem ele não dorme.** `dormir` fica bloqueado até a volta, e a energia sobe no ritmo de acordado (6,25 por
   hora, contra 16,67 dormindo). A Ilha à noite custa os 55 da saída mais o sono que ele não teve: 138 a menos no dia.

**O dia inteiro** (16 horas subindo e a noite de 8 horas; conta 1):

| A noite | Níveis no dia | Itens do muro | Épicos | Cápsulas | Energia para treinar |
|---|---|---|---|---|---|
| Dormindo | 3,32 | 0 | 0 | 12,5 | 233 |
| **Na Ilha, hoje** | 3,79 | 0 | 0 | 12,9 | 95 |

Os 138 de energia a menos davam 9 treinos (0,44 nível): a Ilha de hoje empata com dormir e treinar no dia seguinte.

## O que os jogos do gênero ensinam

- **A viagem paga com o que só ela dá, e o destino acompanha o grau do bicho.** No Monster Rancher, a viagem de
  treino (*errantry*) tira o monstro do rancho por um mês, cansa e não deixa descansar; em troca, é onde ele aprende as
  técnicas, e os destinos abrem pelo grau dele
  ([manual da Koei Tecmo](https://www.koeitecmoamerica.com/manual/mrdx/mr2/en/2200.html)). O custo é alto e está na
  cara; o prêmio cresce com o monstro.
- **Prêmio fixo num jogo que cresce perde o valor.** Na matemática dos jogos idle, a produção cresce e o que é fixo
  some na conta (Anthony Pecorella, [The Math of Idle Games, parte I](https://gamedeveloper.com/design/the-math-of-idle-games-part-i)).
  Foi o que aconteceu com as moedas e o item da viagem.
- **Quando a viagem prende, o prêmio paga a prisão; quando não prende, ela é só um extra.** Nos idle de heróis, o
  mandado numa missão fica fora das lutas e das subidas, e a missão mais longa paga mais
  ([Rockbite](https://www.pocketgamer.biz/how-rockbite-games-transformed-its-idle-game-into-an-idle-rpg)). No quadro de
  missões do AFK Arena, o herói mandado continua lutando: a missão é uma renda a mais, que cresce com o nível do quadro
  ([o desenho das sessões](https://gamedeveloper.com/design/flexible-time-session-design-in-afk-arena),
  [o quadro](https://www.ludo.guide/guide/afk-arena/bounty-board)). Aqui a viagem prende, então o prêmio tem de valer as
  horas: à noite, as horas do sono; de dia, as da subida.

## A escada

1. **Ajustar um número:** o nível em que o item nasce. Hoje é `max(1, nível × 2)`; passa a ser o nível do item do muro
   da conta (o recorde de cada lugar, com o começo da fronteira, e o teto de 12 × o nível), o mesmo que o muro dá. É
   o defeito, e se conserta aqui.
2. **Ligar o que existe:** a sorte do chefão (`petgear.roll_rarity`, `luck = 1`: sem o comum, o resto em dobro). Hoje a
   viagem tem 30% dela (45% no curioso); passa a ter sempre. É o que faz o item da viagem ser diferente do muro: o muro
   dá quantidade do tipo do lugar (79%), para o elevar; a viagem dá menos itens, de qualquer tipo, com a sorte.
   É também a "sorte" que estava nas lacunas do mapa, sem força nova.
3. **Recontextualizar (a opção B):** a viagem no lugar do sono. Ela já é de 2, 4 e 8 horas (a soneca curta do
   dorminhoco, a soneca e duas sonecas); se ele dormir no caminho, a Ilha vira "o que ele faz de noite", sem disputar com
   a defesa, que já espera enquanto ele dorme. Mexe na energia: é decisão do dono, com a auditoria (abaixo).
4. **Estender:** não precisa. A experiência e as moedas por nível ficaram de fora: a experiência já é boa (e mexer nela
   pede a validação forte), e as moedas sobram.
5. **Criar:** nada. Nenhum recurso, tela ou sistema novo.

**O que se considerou e ficou de fora:** um morador do rancho viajar no lugar do bichinho (a defesa continuaria). Seria
um sistema a mais nos moradores, tiraria a personalidade dele da viagem e transformaria a expedição numa torneira por
cima da defesa (a opção C mostra o tamanho disso).

## As opções

| A noite (conta 1; o dia: 16 h subindo) | Níveis no dia | Itens do muro | Épicos | Cápsulas | Energia para treinar |
|---|---|---|---|---|---|
| Dormindo | 3,32 | 0 | 0 | 12,5 | 233 |
| Na Ilha, hoje | 3,79 | 0 | 0 | 12,9 | 95 |
| **Na Ilha, A** (recomendo) | 3,79 | 0,70 | 0,044 | 12,9 | 95 |
| Na Ilha, B | 3,79 | 0,70 | 0,044 | 12,9 | 178 |
| Na Ilha, C | 5,45 | 0,70 | 0,044 | 19,2 | 95 |

### A. O item no nível do muro, com a sorte do chefão, e o cartão que conta (recomendo)

- O item da expedição nasce no nível do item do muro da conta, sempre com a sorte do chefão. As chances (15%, 40%,
  70%), a experiência, as moedas, a cápsula e a energia ficam.
- O cartão de cada expedição diz o que ela traz para ele (a experiência em níveis, o item e o nível dele, a chance da
  cápsula) e o que ele deixa de fazer: de dia, subir a defesa; à noite, dormir.
- **A troca que fica:** a Ilha à noite custa 138 de energia e traz +0,48 nível, 0,7 item do nível do muro (de qualquer
  tipo, nunca comum) e 0,4 cápsula. Para quem guarda energia (3 das 4 contas estavam com ela cheia, e as contas têm de
  2 a 76 açaís guardados), é ganho limpo; para quem treina tudo, o item e a cápsula são o lucro.
- **Por que não é dominante:** de dia, a subida rende 3,5 vezes a experiência e 15 vezes as cápsulas. Para quem segura o muro, a Ilha empata nos
  épicos (0,044 contra 0,039) e dá menos itens do tipo do lugar (0,7 de qualquer tipo, contra 0,91 do tipo do lugar):
  quem quer elevar uma peça fica no muro.

### B. A, e na viagem ele dorme

- Tudo do A, e a energia volta no ritmo do sono durante a viagem (a comida e a alegria também, como dormindo). A Ilha à
  noite passa a custar só os 55 da saída: 178 de energia no dia, contra 95.
- **A auditoria da energia:** não cria energia acima do sono. A viagem volta no ritmo de dormir (16,67 por hora) e
  ainda cobra a saída: três Ilhas seguidas rendem 234 por dia, contra 400 dormindo o dia todo. O que muda é a viagem deixar de cobrar o sono. Para quem segura o muro de dia, a Ilha passa a
  dar mais energia que ficar acordado no muro (78 contra 50 em 8 horas): é aí que ela deixa a energia mais fácil.
- É a mais fiel ao desenho de 12/11 (a Ilha é "a noite toda"), mas toca na trava da energia (17/11).

### C. A, e a defesa continua sem ele

- A viagem não para a defesa. Vira renda pura por cima da subida: +1,7 nível, +6,3 cápsulas e +130 de pó por noite
  (+50% do dia). É uma torneira nova disfarçada, contra a trava "o jogo está fácil: não baratear". Não recomendo.

## Os pontos sensíveis (opção A)

- **A economia:** entram 0,7 item do nível do muro por Ilha (0,044 épico ou melhor: um a cada 23 Ilhas). O pó, as
  moedas, as cápsulas e a pedra não mudam. Nenhum recurso novo.
- **A energia:** não muda (a saída, o ritmo e o açaí da comida rara, 7% na Ilha).
- **O começo, o meio e o fim:** no começo, o recorde é baixo e o item muda pouco (nasce no maior entre 2 × o nível e o
  muro). No meio e no fim, a viagem passa a trazer um item que serve. Ela deixa de ser "do começo" na tabela das fases.
- **A progressão:** a experiência e o peso do item não mudam; não pede a validação forte. A viagem já dá de 0,48 a
  0,85 nível; o que pode subir é o uso dela.
- **A defesa e o muro:** a mesma força do item; a mais, 0,7 item do muro por noite para quem está subindo outros
  lugares (hoje, zero). É 20% do que segurar o muro um dia inteiro dá.
- **Os chefões:** não mudam. De dia, a Ilha cruza em média 1,8 janela do chefão de evento: o cartão diz.
- **A arena:** não muda (o poder do item é o mesmo).
- **As builds e as escolhas:** o muro dá o tipo do lugar para o elevar; a viagem dá qualquer tipo com sorte. As quatro
  contas têm o recorde no Pico, cujo muro dá 79% do tipo de lá: a viagem é o jeito de achar as outras peças.
- **A personalidade:** o curioso perde a vantagem no item (tinha 45% de sorte, contra 30%; agora todos têm 100%) e
  continua achando 50% mais cápsula, comida rara e visual. O sensível segue voltando mais cedo e trazendo 60%.
- **O social:** não muda.
- **Quem já joga:** não precisa de conversão. Nenhuma conta está numa expedição agora; a que estiver na hora da
  publicação volta pela regra nova.
- **A complexidade:** uma linha na regra, um parâmetro que já existe e uma lista no cartão que já existe.

## O que muda para quem joga (opção A)

- O item que a expedição traz nasce no nível do item do seu muro, sempre com a sorte do chefão (nunca comum). Antes,
  ele nascia no dobro do nível do bichinho e virava pó.
- O cartão de cada expedição mostra o que ela traz para ele e o que ele deixa de fazer na viagem: de dia, subir a
  defesa; à noite, dormir. A Ilha passa a ser a escolha da noite.

## As etapas (cada uma num commit, quando o dono aprovar)

1. **A regra:** em `pet._trip_back`, o item nasce no nível do item do muro da conta (um ajudante em `petdefense`, o
   mesmo cálculo do `_farm`) e com `luck = 1`. Testes em `tests/test_pet.py`: o item da viagem nasce no nível do muro
   quando ele passa do dobro do nível, e nunca sai comum. O mapa (a linha das expedições), a tabela das fases e
   `docs/decisoes.md` mudam junto.
2. **O cartão:** `pet["trips"]` leva o que cada expedição traz para ele (a experiência em níveis, o nível do item, as
   chances) e o que ele deixa de fazer; o `petMapCardHtml` e o "Como funciona" mostram. **A parte visual vai ao agente
   `bichinho-arte`:** o cartão precisa mostrar, em 320 px, o que a viagem traz e o custo dela (a defesa de dia, o sono
   à noite), para a escolha de mandar ficar clara sem abrir o "Como funciona".
3. **Conferir em 27/11:** o uso com `scripts/bichinho_expedicoes.py`. Se as contas continuarem sem ir, a próxima dose
   é a B (com o dono), não um prêmio maior.

## Os riscos

- **A viagem não decolar** porque a energia pesa para quem treina. A conferência de 27/11 mede; a B é a resposta
  pensada.
- **A experiência já é alta por energia** (2,7 vezes o treino). Se a viagem passar a ser usada, quem tem energia sobrando
  sobe até 0,5 nível a mais por noite. Isso já está no jogo hoje; é 14% da experiência de um dia (16 horas de subida).
- **O épico da viagem** soma ao do muro e do covil: um a cada 23 Ilhas. Se o épico ficar fácil, a dose é a chance de
  item da Ilha (70%), não a sorte.

## O que o dono decide

1. **A, B ou C.** Recomendo o A: conserta o item e a página sem tocar na energia.
2. **Se for o B:** a viagem deixar de cobrar o sono mexe na trava da energia. A auditoria está na opção B.
3. **A resposta para a caixa** (com o A; 444 caracteres, de 500):

   > Vamos fazer, um pouco diferente do pedido. Medimos: a expedição já dá boa experiência (a Ilha, até meio nível),
   > mas o item vinha muito abaixo do nível do seu muro e virava pó, e o cartão não dizia o que cada uma traz. O item
   > da expedição vai nascer no nível do item do seu muro, sempre com a sorte do chefão, e o cartão vai mostrar o que
   > ela traz e o que ele deixa de fazer. Dica: a Ilha rende mais à noite; de dia, ele deixa de subir a defesa.

## A segunda rodada: as ideias do dono (20/11/2026)

O dono: "Gostei das ideias mas queria dar algo que ele não consegue facilmente em outro lugar. Pensei em dar algo do que
temos controlado, exemplo energético ou nas maiores uma amora, ou com sorte um cristal nas mais longas ou até mesmo um
ovo de bichinho novo. Colocar elas como opção no daily desafio. Fazer ela mais visual: o bichinho fica andando em um
cenário que fica mudando, semelhante a jogos de corrida antigos onde o cenário move e ele fica lá acumulando coisas. Mas
o mais importante: pensei em poder mandar um bichinho do rancho pra lá ou algo do tipo."

As ideias são dele. A régua da segunda rodada está no mesmo script (a parte "Os prêmios citados").

### O resumo

- **O morador viajando resolve o problema que a medida achou.** A viagem perdia porque tirava o principal da defesa (de
  dia) ou do sono (à noite). Com um morador do rancho indo no lugar dele, o principal continua subindo, e a viagem para
  de disputar com o motor do jogo. É o que os jogos do gênero fazem com a reserva.
- **Mas a viagem vira renda a mais, então o prêmio tem de ser pequeno e especial.** Era o perigo da opção C: se o
  morador trouxer o que a defesa dá (experiência para o principal, itens do muro), a viagem vira uma torneira. A ideia
  do dono (algo controlado, que não se acha em outro lugar) é a resposta certa para isso.
- **Dos prêmios citados, dois são raros de verdade e dois não.** O cristal (zero em três das quatro contas) e o ovo
  (as contas 5 e 37 têm 1 e 5 bichinhos) são raros. O energético e a amora sobram: a subida da defesa dá uns 6 guaranás
  e 6 açaís por dia, e as contas guardam de 29 a 106 guaranás e de 34 a 114 amoras-da-noite.
- **O desafio do dia é ligar o que existe:** a viagem entra no sorteio dos objetivos de hoje (`petgoals.DAILY`).
- **A recomendação:** a expedição passa a ser do rancho. Um morador vai por vez; o principal não viaja mais. Ela traz
  o que já trazia (a comida, a cápsula, o visual que não se vende) e, só na Ilha, com sorte, um cristal ou um ovo
  selvagem. Deixa de trazer o equipamento. Nada de energético nem de amora.

### O que os jogos do gênero ensinam (a reserva que viaja)

- **No Pokémon Sun e Moon, os da caixa exploram.** Os pokémon guardados (a reserva, fora do time) vão a uma ilha de
  cavernas e voltam em um dia com itens; os caminhos são as pedras de evolução, os fragmentos e os tesouros raros, que
  quase não se acham em outro lugar ([Bulbapedia](https://bulbapedia.bulbagarden.net/wiki/Poké_Pelago),
  [Serebii](https://serebii.net/sunmoon/pokepelago.shtml)).
- **No Monster Hunter Rise, os companheiros de reserva coletam enquanto você caça.** A vantagem é o jogo em paralelo;
  as vagas são poucas e custam pontos, e algumas flores só vêm dessas viagens
  ([iMore](https://www.imore.com/monster-hunter-rise-buddy-plaza-hiring-buddies-meowcenaries-training-and-more),
  [Game Rant](https://gamerant.com/monster-hunter-rise-get-mountshrooms/)).
- **A lição dos dois:** quem viaja é a reserva, não o principal; a viagem traz algo exclusivo; e o número de viagens ao
  mesmo tempo é pouco. Os três cabem aqui com o que já existe: os moradores, o cristal, o ovo do rancho.

### Cada ideia, medida

**1. O morador vai no lugar dele (o mais importante, para o dono).** Faz sentido, e é o degrau 3 da escada
(recontextualizar): a viagem e os moradores já existem, e o morador já tem tudo o que a viagem usa (a semente, a
personalidade, a raridade, o desenho, o estado).
- **A personalidade continua decidindo a viagem**, agora a do morador: o curioso acha mais, o sensível volta mais cedo,
  o guloso come metade, o carinhoso faz amizade com um bichinho selvagem. A objeção da primeira rodada ("tiraria a
  personalidade dele da viagem") cai.
- **A raridade do morador pesa,** como no ofício (`1 + 0,25` por estrela a mais): o morador de cinco estrelas acha o
  dobro das coisas raras. A reserva ganha mais uma razão para importar.
- **O custo é o ofício parado nas horas da viagem.** Mandar a Forja à Ilha custa 2 de pó; a Usina, 133 moedas; o
  Garimpo, um terço de fragmento. É pouco, e a escolha fica em quem mandar e para onde.
- **Uma viagem por vez, por conta.** Com cinco moradores e sem limite, seriam até quinze Ilhas por dia. Com uma vaga, o
  máximo é três por dia (oito horas cada), e o normal, uma ou duas.
- **Sem energia na saída:** o morador vive na reserva, onde o tempo não passa, e a energia é do principal (a trava).
- **O principal deixa de viajar.** A viagem dele perde da subida de dia e do sono à noite (a primeira rodada), e tirá-la
  apaga o estado "na expedição" do principal, que trava o cuidado, o treino, o sono, a defesa, a arena e a ajuda aos
  amigos em uns vinte lugares do código. O jogo fica mais simples. O custo: quem só tem um bichinho espera o segundo
  (a segunda pipeline) para viajar; as contas de hoje têm de 0 a 5 moradores, e a 20 tem 3 na reserva.

**2. O prêmio que não se acha em outro lugar.** O critério do dono é o certo. A medida separa os prêmios:

| Prêmio citado | De onde vem hoje | O que as contas guardam | Raro? | Na viagem do morador |
|---|---|---|---|---|
| Energético (guaraná, açaí) | a subida: ~6 guaranás e ~6 açaís por dia; o boticário; a pipeline | 29 a 106 guaranás; 3 a 76 açaís | não | não: sobra, e é a trava da energia (o Raio já não faz guaraná no rancho por isso) |
| Amora (e a amora-da-noite) | a Gruta e o Abismo; a defesa (12% e 3% por nível) | 38 a 87 amoras; 34 a 114 da noite; 266 a 476 comidas raras | não | só como hoje (a comida da viagem) |
| Cristal de memória | a despedida, os marcos da vida, o Monstrodex | 10, 0, 0 e 0 | **sim** | **sim, com sorte, só na Ilha (5%)** |
| Ovo | as pipelines (cada uma uma vez) | as contas 5 e 37 têm 1 e 5 bichinhos | **sim** | **sim, raríssimo, só na Ilha (1%): o ovo selvagem** |

- **O cristal, 5% na Ilha:** com uma Ilha por dia, 1,5 cristal por mês; com duas, 3. Trocar o efeito de um item pede 3, e a
  fusão de dois de uma estrela, 4. Nenhum bichinho chegou à velhice ainda (os mais velhos têm dez dias, e vivem de 45 a
  80), e três contas estão com zero cristal: a viagem vira a primeira fonte do cristal com o bichinho vivo, devagar. O cristal foi pensado para não se farmar
  (`petlegacy`, 17/11); com uma vaga e 5%, ele continua lento, mas a decisão é do dono.
- **O ovo selvagem, 1% na Ilha:** de 0,3 a 0,9 por mês. É o ovo do rancho (o de quem não tem nenhum: comum, sem a sorte
  das cartas), achado na viagem, e o carinhoso acha 50% mais (ele já "fez amizade com um bichinho selvagem" no diário).
  Nasce comum: serve de morador, de viajante e de par para a fusão, mas não concorre com o bichinho que nasce das
  cartas. A pipeline continua sendo a fonte dos monstrinhos fortes, que é o laço do jogo com o cardline. Com a reserva
  cheia (12), ele não vem, e o diário conta.
- **A alternativa do ovo pelas cartas:** o ovo achado chocaria com as cartas de uma pipeline já usada que ainda não
  viraram monstrinho. Mantém "o monstrinho vem das suas cartas", mas não serve para quem não tem carta sobrando (a conta
  5 não tem nenhuma; a 37 tem 555) e mexe na regra de uma pipeline por ovo. Não recomendo.
- **O equipamento sai da viagem.** Com o principal na defesa, itens do muro na viagem seriam renda a mais: duas Ilhas
  por dia dariam +40% dos itens de um dia de muro. A defesa é o lugar do item.
- **A experiência fica com o morador** (60 na Ilha, até 10 níveis abaixo do principal, como o ofício). O principal não
  ganha experiência da viagem.

**3. A viagem no desafio do dia.** Faz sentido, e é o degrau 2 (ligar): entra "Mandar 1 expedição" no sorteio dos
objetivos de hoje (`petgoals.DAILY`, que hoje sorteia 3 de 5: treinar, cuidar, lutar, vencer, terminar uma pipeline). Paga
como os outros (250 moedas e 10 de experiência). Só entra no sorteio da conta que tem morador, senão seria um objetivo
impossível.

**4. O cenário que corre.** O estilo (a corrida ou o Pitfall) o dono deixou para o design decidir; o desenho é do
agente `bichinho-arte` (abaixo, em "A arte").

### A escada da segunda rodada

1. **Ajustar:** as chances (o cristal, o ovo), a vaga (uma por vez).
2. **Ligar:** a viagem ao desafio do dia; o cristal (`petgear.give`) à volta da Ilha; as estrelas do morador à sorte
   dele, como no ofício.
3. **Recontextualizar:** a viagem passa do principal para os moradores; o ovo do rancho vira o ovo selvagem da Ilha.
4. **Estender:** nada.
5. **Criar:** nada na regra. O cenário que corre é desenho novo (a arte).

**O orçamento de complexidade:** sai o estado "na expedição" do principal (e as travas dele no cuidado, no treino, no
sono, na defesa e na arena); entram a vaga da viagem no rancho e duas chances na Ilha. O jogo fica com menos regra no
principal.

### As opções da segunda rodada

| Por dia (conta 1) | Hoje | 1. Só os moradores viajam (recomendo) | 2. Os dois viajam | 3. O principal, com o A |
|---|---|---|---|---|
| A defesa do principal | para na viagem | **nunca para** | para quando ele vai | para na viagem |
| Cristais por mês (duas Ilhas por dia) | 0 | 3 | 3 (só o morador) | 0 |
| Ovos por mês | 0 | 0,6 | 0,6 | 0 |
| Itens do muro por dia | 0 | 0 | 0,7 (o principal) | 0,7 |
| Regras no principal | o estado "na expedição" | **saem** | ficam | ficam |

1. **Só os moradores viajam (recomendo):** o que está acima. O mais simples e o que resolve o problema medido.
2. **Os dois viajam:** o principal mantém a viagem dele (com o conserto A da primeira rodada) e o morador ganha a dele.
   Duas viagens para entender, e a do principal continua perdendo para a subida.
3. **Só o principal, com o A:** a primeira rodada, sem o morador. Não pega a ideia principal do dono.

### Os pontos sensíveis (opção 1)

- **A economia:** por conta, no máximo três Ilhas por dia (o normal, uma ou duas). Entram de 1,5 a 4,5 cristais e de
  0,3 a 0,9 ovo por mês; as cápsulas (+12 a +36 por mês) somam de 3% a 10% do que a subida já dá. Sai o equipamento da
  viagem. Nenhum recurso novo.
- **A energia:** não muda. O morador viaja sem energia, e nada de energético no prêmio.
- **O começo, o meio e o fim:** a viagem deixa o começo (pede um morador: a segunda pipeline) e vale do meio em diante,
  com o fim ganhando o cristal.
- **A progressão:** o principal não ganha experiência da viagem; o morador ganha a dele (com o teto de sempre). Não pede
  a validação forte.
- **A defesa, os chefões e a arena:** não mudam; o principal nunca sai da defesa por causa da viagem.
- **As builds e as escolhas:** quem mandar (o ofício que para, a personalidade, as estrelas) e para onde (2, 4 ou 8
  horas, pelo ritmo de quem joga; só a Ilha tem o cristal e o ovo).
- **A personalidade:** pesa mais que hoje: a do morador decide a viagem, e o curioso e o carinhoso viram os viajantes.
- **O social:** não muda (o morador na viagem não estava ajudando ninguém).
- **Quem já joga:** o principal que estiver viajando na hora da publicação volta pela regra de antes. Os moradores não
  mudam. Hoje ninguém está viajando.
- **A complexidade:** menos regra no principal, uma vaga no rancho.

### O que muda para quem joga (opção 1)

- A expedição sai do mapa do bichinho e vai para o rancho: você escolhe um morador e o destino, e ele vai sozinho
  enquanto o seu bichinho continua defendendo.
- O morador volta com comida, às vezes uma cápsula ou o visual que não se vende, e da Ilha, com sorte, um cristal de
  memória ou um ovo selvagem. Ele ganha experiência; o ofício dele para enquanto viaja.
- "Mandar uma expedição" pode aparecer nos objetivos do dia.

### As etapas (cada uma num commit, quando o dono aprovar)

1. **A viagem do morador:** `_trip_go` e `_trip_back` passam a receber o morador (a volta roda no `petranch.work`, que
   já anda os moradores na conta do principal); a vaga por conta; o ofício parado na viagem; o prêmio novo da Ilha (o
   cristal, o ovo selvagem pelo caminho do ovo do rancho, `derive` sem pipeline); sem equipamento; a sorte pelas
   estrelas. O principal deixa de viajar (as travas "na expedição" saem). Testes em `tests/test_pet.py`; o mapa, a
   tabela das fases e `docs/decisoes.md` mudam junto.
2. **O desafio do dia:** "Mandar 1 expedição" no `petgoals.DAILY`, só para quem tem morador.
3. **A tela e o cenário:** com o agente `bichinho-arte` (a seção "A arte").
4. **Conferir em uma semana:** o uso, os cristais e os ovos que entraram (`scripts/bichinho_expedicoes.py`).

### Os riscos

- **O cristal deixar de ser raro.** Com uma vaga e 5%, ele fica em 1,5 a 4,5 por mês; a dose é a chance, e a
  conferência de uma semana mede.
- **O ovo selvagem lotar a reserva.** A 1%, é menos de um por mês; com a reserva cheia ele não vem.
- **Quem tem um bichinho só fica sem viagem** até a segunda pipeline. Hoje as quatro contas já têm reserva.
- **A viagem virar obrigação diária** pelo desafio do dia: ela é um toque, e o desafio só aparece em alguns dias.

### O que o dono decide (segunda rodada)

1. **Quem viaja:** só os moradores (recomendo), os dois, ou só o principal.
2. **O cristal na Ilha** (5%): ele foi pensado para só vir de quem se vai; a viagem seria a primeira fonte viva.
3. **O ovo:** o selvagem, comum, a 1% (recomendo), pelas cartas de uma pipeline já usada, ou nenhum.
4. **O energético e a amora ficam fora** (sobram nas contas e a energia é trava): confirmar.
5. **O desenho do cenário:** onde ele mora (a opção 1 da arte: a sala no lugar da cena, recomendo), a câmera de três
   quartos com o caminho de lado (em vez da vista pura de lado) e o que foram as ruínas, para a lore. O estilo, o
   Pitfall, já está decidido (abaixo).

### O estilo do cenário: o Pitfall (decidido pelo design, 20/11/2026)

O dono: "Manda pro de design avaliar se estilo corrida ou estilo pitfall antigo é melhor, ele que decide." A decisão é
**o Pitfall antigo**: visto de lado, em salas que se sucedem, com ele atravessando sozinho os buracos, os rios e os
monstrinhos e enchendo a sacolinha com o que acha.

| | A corrida antiga (Pole Position, OutRun) | O Pitfall antigo |
|---|---|---|
| A vista | de trás, a estrada até o horizonte, as coisas crescendo | de lado, uma sala por vez |
| O desenho do bichinho | pede as costas dos nove corpos (hoje não existem) | usa a pose de andar que existe (de lado, dois quadros) |
| A personalidade | não tem onde aparecer: é a mesma estrada | cada acontecimento vira uma sala (o valente e o monstrinho, o sensível que volta) |
| O tempo da viagem | a estrada é igual por 8 horas | cada sala é meia hora: numa olhada se vê até onde ele foi |
| Os achados | passam voando para a sacola | cada um numa sala, e a sacola enche quando ele passa |
| O celular | camadas que se mexem a cada quadro | o fundo da sala parado, pintado uma vez; só ele e uma ou duas coisas mexem |
| O que reaproveita | pouco (a cena é de lado) | o bichinho, os monstrinhos (`PET_MON`), o estilo das cenas |

**Por que o Pitfall:** ele põe a personalidade na tela (o pilar), reaproveita os desenhos de lado que já existem, conta
o tempo da viagem e pesa menos no celular. E o próprio Pitfall gerava as 255 salas de uma semente, com um contador de
uns 50 bytes ([como o Pitfall monta o mundo](https://evoniuk.github.io/posts/pitfall.html)); aqui as salas saem da
semente da viagem. A corrida vista de trás é a técnica da estrada em pseudo-3D
([Lou's Pseudo 3D Page](https://www.extentofthejam.com/pseudo/)), que pediria um jeito novo de desenhar tudo.

**O que o design entrega (a regra):**
- **As salas:** uma a cada 30 minutos (a Trilha tem 4, as Ruínas 8, a Ilha 16; o dorminhoco leva 30% mais, e o
  sensível dá meia-volta com 60% delas). O tipo de cada sala sai da semente da viagem, de um conjunto por destino (a
  mata, as ruínas, o mar e a ilha) que a arte e a lore definem.
- **O acontecimento da personalidade:** no máximo um por viagem, numa sala sorteada (o valente e o monstrinho, o guloso
  e as frutas, o curioso e a toca, o dorminhoco e o cochilo, o carinhoso e o bichinho selvagem, o disciplinado
  treinando, o sensível e o susto).
- **Os achados:** cada um numa sala sorteada; no máximo uns 8 por viagem (de 1 a 3 comidas, a comida rara, a cápsula,
  o visual, e na Ilha o cristal e o ovo). O resultado é decidido na saída, e o servidor manda à página só as salas que
  ele já passou: a surpresa fica para a volta.
- **Nada se controla:** é idle. Ele pula, se pendura e atravessa sozinho.
- **Movimento reduzido:** a sala parada, com ele nela.

### A arte (o agente `bichinho-arte`, 20/11/2026)

O veredito: cabe na bíblia, com tamanho médio. Os rascunhos (as nove salas, a reprise da mata e a tela no celular)
foram mostrados ao dono; são esboço, não estão no repositório.

- **O Pitfall entra na estrutura, não na câmera** (a decisão de direção de arte, que o dono confirma): as salas que viram
  de tela, uma peça por sala, a entrada pela esquerda e a saída pela direita; a câmera continua a das cenas (três
  quartos, com o caminho atravessando a sala), porque as coisas do cenário, os caminhos e os bichinhos já são desenhados
  assim. A toca do curioso faz o papel do túnel.
- **Do Pitfall vem a estrutura, nunca o emblema:** nada de jacaré na água, poço de piche, escorpião ou barra de ouro. O
  cipó fica numa sala só.
- **Onde mora (recomendação da arte, a opção 1):** com o principal viajando, a cena principal vira a sala de agora e o
  painel do cuidado (desligado na viagem) vira o painel da viagem: os gomos das salas, os achados e a hora da volta. Com
  o morador, a cena continua na defesa, e uma pílula por cima dela ("Brasa na trilha") abre um diálogo com a mesma sala.
  As outras opções: só o diálogo (2, a menor) e uma faixa fina no cartão do mapa (3, apertada no celular).
- **O movimento:** ao abrir, passam de novo as salas novas desde a última olhada (até 4, de 5 a 8 segundos cada, com o
  corte seco); na sala de agora, ele fica à toa com o motor que já existe (`petStep`). Com "reduzir movimento", a sala
  parada, ele ao lado da peça e o painel completo.
- **O custo:** 4 fundos (3 reaproveitados; novo, o platô das ruínas: o fundo de montanhas diz "Pico"), 4 chãos (novo, o
  mar aberto), cerca de 16 peças novas (5 mexem), 1 ícone (a trouxinha) e uns 25 objetos reaproveitados. Cada sala se
  pinta uma vez e fica guardada: sai mais barato que a cena normal. Umas 300 a 400 linhas no `app.js`.
- **A lore antes do desenho:** `docs/bichinho-lore/lugares/` ainda não tem a trilha, as ruínas e a ilha. O que foram as
  ruínas é do dono (a arte sugere tábuas em forma de carta entalhadas, ligadas à carta do lendário), e o ninho do ovo
  espera a decisão do ovo.

**O que o design responde à arte (a regra das salas):**

| Destino | A primeira sala | As salas que se sorteiam | Só com o achado |
|---|---|---|---|
| A mata (Trilha) | a placa da trilha | o tronco atravessado, o riacho, a grota com o cipó, a amoreira, a toca na raiz, a clareira, o tronco oco | — |
| As ruínas | a escada da encosta | a ponte de corda, a calçada das colunas, a coluna caída, o portal entalhado, a cripta, o pátio da figueira, o guardião de pedra | — |
| A Ilha | o píer | o mar: o mar aberto, as ondas grandes, o rochedo, a noite no mar (no máximo 4 seguidas, e o mar vem antes da ilha); a ilha: a chegada, o coqueiral, as pedras dos caranguejos, a gruta da maré, a fogueira, a praia de conchas | o cristal na areia, o ninho |

- Nunca duas salas iguais seguidas; cada sala tem uma variante de 0 a 2.
- **O acontecimento puxa a sala dele:** o guloso, a amoreira, a figueira ou o coqueiral; o curioso, a toca, a cripta ou
  a gruta da maré; o dorminhoco, o tronco oco ou a fogueira; o carinhoso, a clareira, o pátio ou a praia de conchas; o
  sensível, a grota, o guardião ou as ondas grandes (e a viagem acaba ali, na meia-volta); o valente, o guardião ou um
  monstrinho na sala sorteada; o disciplinado treina em qualquer sala.
- **O servidor manda** as salas passadas e a de agora (o tipo, a variante, o achado e o acontecimento), o total de salas
  e a hora em que a sala de agora acaba, para a tela virar na hora certa.
- **O que aparece na trouxinha é exatamente o que chega:** os achados se sorteiam na saída e ficam guardados na viagem;
  a volta só entrega. O ovo só sai se a reserva tiver vaga na saída, e a vaga fica guardada até a volta. Com o morador,
  a viagem não traz equipamento, e some o caso do baú cheio; se o principal ainda viajar, o item que não couber vira pó,
  como já acontece na defesa.
- **O viajante manda o desenho completo** (andar, à toa, feliz, olhando, comendo, dormindo e atacando): os moradores na
  cena de hoje não têm o comer nem o olhar.

## A decisão (20/11/2026)

O dono: "Certo, pode tomar as rédeas e decidir o que fica mais saudável, gostei das opções. Então quando clicar na área
do mapa que o morador foi fazer expedição muda a tela do jogo e mostra o monstrinho na expedição; [...] trabalhar bem
nos detalhes, não podemos cair a qualidade." O design escolheu:

1. **Só os moradores viajam, um por vez** (a opção 1 da segunda rodada). O ativo não viaja mais; quem estava viajando
   pela regra de antes volta normalmente.
2. **O cristal na Ilha, a 5%,** e **o ovo selvagem, comum, a 1%,** só com vaga na reserva na saída.
3. **Sem energético, sem amora e sem açaí** na viagem (a comida rara dela deixou de incluir o açaí), e sem equipamento.
4. **O desafio do dia** a partir de 21/11, só para quem tem morador.
5. **A tela:** tocar no destino do mapa onde o morador está troca a cena do jogo pela sala da expedição (o pedido do
   dono, a opção 1 da arte). A câmera é a das cenas. A lore da trilha, das ruínas e da ilha vem antes do desenho; as
   ruínas são as tábuas em forma de carta entalhadas, ligadas à carta do lendário (a sugestão da arte).

**A regra no servidor** (`cardline/pet.py`): `TRIPS` (sem energia nem equipamento; o cristal e o ovo na Ilha),
`TRIP_ROOMS`, `TRIP_EVENTS`, `trip_plan` (a viagem inteira, decidida na saída), `_trip_go` (o morador sai: a ação
`expedicao` com "destino:id"), `_trips_back` (a volta, quando o dono olha e na varredura), `expedition` (o que a página
vê: `pet.expedition`), `trip_gives` e `_travelers_view` (o cartão do mapa: `pet.trips[].gives` e `pet.travelers`). O ovo
selvagem nasce por `derive(..., wild=semente)`.

**A resposta para a caixa (Vamos fazer):**

> Vamos fazer, um pouco diferente do pedido. A expedição vai para o rancho: quem viaja é um morador, e o seu bichinho
> continua defendendo. Ela traz o que não se acha fácil: comida, cápsula, o visual que não se vende e, só na Ilha, com
> sorte, um cristal de memória ou um ovo selvagem. Dá para acompanhar a viagem sala por sala, no estilo dos jogos
> antigos, e ela entra nos objetivos do dia. Obrigado pela ideia!

