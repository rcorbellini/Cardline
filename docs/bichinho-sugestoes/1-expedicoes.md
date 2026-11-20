# Sugestão #1: as expedições não compensam (análise, 20/11/2026)

**Status na caixa:** Em análise (20/11/2026). Espera a decisão do dono (no fim).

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
