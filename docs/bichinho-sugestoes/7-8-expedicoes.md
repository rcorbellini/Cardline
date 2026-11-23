# Sugestões #7 e #8: o chefão na expedição e as viagens juntas (análise, 23/11/2026)

**Status na caixa:** Vamos fazer (23/11/2026): o dono escolheu a opção 1 ("Faz as duas junta opção 1"), com as
escolhas recomendadas (a vaga por destino, o pó nas Ruínas, o guardião que não machuca). As duas chegaram em 22/11, cada uma com 2 gostei e nenhum não gostei. A
análise é uma só porque as duas apontam o mesmo defeito por lados diferentes.

A régua: `uv run python scripts/bichinho_expedicoes.py --moradores` (lê o banco só para ler). Mede as voltas desde a
regra dos moradores (20/11), a força de cada morador e o dia de cada conta com uma vaga por conta ou uma por destino.

## Resumo

- **As duas sugestões mostram o mesmo defeito: hoje a expedição só tem uma escolha que vale a pena, a Ilha, mandando
  qualquer um.** Desde 20/11, as 10 voltas foram todas da Ilha. Nenhuma foi para a Trilha ou para as Ruínas.
- **Quem vai também não importa.** A conta 5 tem o Milubo (nível 125, 50 vezes mais forte) e manda sempre o Intelion,
  o sensível, que volta mais cedo e traz menos. O nível do morador não pesa em nada: nem no ofício, nem na viagem.
- **A #8 (as viagens juntas) para no degrau 1:** "uma viagem por conta" vira "uma por destino". A Ilha continua uma por
  vez, então o cristal e o ovo ficam exatamente como foram aprovados em 20/11. A Trilha e as Ruínas deixam de disputar
  com a Ilha e passam a ser usadas. As Ruínas ganham pó (30 por viagem). As moedas não, porque sobram em três das quatro
  contas.
- **A #7 (o chefão) para no degrau 2 (ligar):** o guardião das Ruínas, que já existe na lore, e um guardião na Ilha
  medem o morador com a luta que o jogo já tem (`petarena.fighter`, sem equipamento). A luta come salas do fim da
  viagem, e é no fim que ficam os achados raros. Na média, o morador traz o mesmo que hoje. O forte, ou o de elemento
  bom contra o guardião, traz até 50% mais; o fraco traz até um terço a menos. A Trilha continua sem perigo.
- **Juntas, viram uma escolha de verdade:** quem vai para onde (o elemento contra o guardião, o nível, a personalidade)
  e o que cada destino dá (a Trilha a comida, as Ruínas o pó, a Ilha o raro). Nada novo: nenhum recurso, nenhuma tela,
  nenhum sistema.

## As sugestões

> **#7:** "Pode encontrar chefes na expedição que ele precisa solar, e se demorar pra matar o chefe atrapalha as
> próximas etapas que podem não dar tempo de ser feito e por consequência não consegue os bônus delas (etapas finais
> devem ter melhores bônus)"

> **#8:** "Poder fazer mais de uma expedição por vez, mandando bicho diferente, a expedição de 2h e 4h poderiam trazer
> gold e pó (alternada entre elas)"

**O problema por trás das duas:** a viagem virou um botão sem escolha. A #8 sente isso no destino: a Trilha e as Ruínas
não valem a vaga da Ilha, e os outros moradores ficam parados. A #7 sente isso em quem vai: a viagem é um filme que
passa igual para qualquer um, e o final da viagem não é melhor que o começo.

**A classificação:** dose (a vaga e o pó, #8) e mecânica (o guardião, #7). É do bichinho, serve ao pilar do idle e da
personalidade, não bate em trava nenhuma (a energia não muda) e não repete uma volta. A parte visual (a luta na sala, o
cartão com três viajantes) vai para o agente `bichinho-arte` depois da decisão.

## O que existe hoje (medido em 23/11/2026)

**A regra** (`pet.TRIPS`, `pet.trip_plan`, 20/11): um morador por vez na conta; 2, 4 ou 8 horas; sem energia e sem
equipamento. A viagem é uma fila de salas de meia hora (4, 8 e 16), decidida na saída. Cada achado cai numa sala
sorteada, e o cristal e o ovo, numa sala da ilha. O sensível volta mais cedo e traz 60%.

**Por hora, os três destinos rendem quase igual, e a Ilha tem o que os outros não têm:**

| Por hora de viagem | Trilha (2 h) | Ruínas (4 h) | Ilha (8 h) |
|---|---|---|---|
| Moedas | 6 | 6,3 | 6,9 |
| Experiência do morador | 6 | 7 | 7,5 |
| Comida rara | 0,075 | 0,075 | 0,063 |
| Cápsula | 0 | 0,05 | 0,05 |
| Cristal e ovo | não | não | só ela |
| Toques por dia para 8 horas | 4 | 2 | 1 |

Com uma vaga, a Ilha ganha sempre: o mesmo por hora, o único prêmio raro e um toque só. É a "única coisa que vale a
pena", e o uso confirma.

**O uso desde 20/11:** 10 voltas, de 3 contas (a conta 20 não tem morador). Todas da Ilha. Em 6 delas foi o sensível.
Nenhum cristal e nenhum ovo ainda (o esperado em 10 Ilhas era 0,5 cristal e 0,1 ovo).

**Os moradores** (a luta da arena, sem equipamento):

| Conta | Moradores | Níveis | Dano por segundo | O ativo |
|---|---|---|---|---|
| 1 | 5 | 9 a 24 | 11 a 17 | nível 226 |
| 5 | 2 | 25 e 125 | 14 e 88 | nível 44 (trocou de bichinho; o Milubo era o ativo) |
| 37 | 5 | 15 a 19 | 11 a 16 | nível 166 |

O morador sobe devagar (30 de experiência por dia, mais a da viagem: uns 5 níveis por semana no nível 20), e o nível
dele não muda nada hoje: o ofício rende o mesmo em qualquer nível, e a viagem também.

**O pó e as moedas:** a defesa dá de 100 a 130 de pó a cada 8 horas, em qualquer nível (contas do 44 ao 226), e o covil,
até 3.600 por semana. O pó é o gargalo do elevar e do refazer (o mapa, seção 6). As moedas sobram em três contas (38 mil
a 67 mil). A conta 1 gastou as dela no rancho novo (2,5 mil), e o rancho já é o ralo delas.

## O que os jogos do gênero ensinam

- **A exploração longa fica mais perigosa e mais rica, e quem vai faz diferença.** No Fallout Shelter, o morador mandado
  para o deserto acha coisas melhores quanto mais tempo fica fora, encontra inimigos mais duros, e as forças e o
  equipamento dele decidem até onde ele aguenta e o que traz
  ([Gamepressure](https://www.gamepressure.com/falloutshelter/exploration/z47a8d),
  [GameSkinny](https://www.gameskinny.com/5qs4s/fallout-shelter-which-stats-are-best-for-exploring-the-wasteland)).
  É o que a #7 pede: o fim da viagem vale mais, e chegar lá depende de quem foi.
- **Cada caminho dá uma coisa, e a reserva vai junta.** No Poké Pelago, a caverna tem caminhos diferentes (os
  fragmentos, as pedras, os tesouros raros), e os da caixa vão em grupo
  ([Serebii](https://www.serebii.net/sunmoon/pokepelago.shtml),
  [Bulbapedia](https://bulbapedia.bulbagarden.net/wiki/Poké_Pelago)). A lição para a #8: o destino escolhe o prêmio, e
  ter vários moradores precisa servir para alguma coisa.
- **O prêmio exclusivo tem de continuar contado.** Foi o motivo da vaga única em 20/11 (o cristal não pode virar
  colheita). A vaga por destino respeita isso: a Ilha continua uma por vez.

## A escada

1. **Ajustar um número (a #8):** a vaga passa de "uma por conta" a "uma por destino" (no máximo três ao mesmo tempo,
   cada uma com um morador). As Ruínas ganham 30 de pó, menos que uma hora de defesa por hora de viagem (7,5 contra 16).
   Para aqui: a Trilha e as Ruínas param de disputar com a Ilha, e o cristal não muda.
2. **Ligar o que existe (a #7):** o guardião mede o morador com o lutador da arena (`petarena.fighter`) e com a roda dos
   elementos dos monstrinhos (forte 1,3, fraco 0,75). A luta come salas, e as salas já existem (o sensível já acaba a
   viagem mais cedo numa sala). Os achados raros (a comida rara, a cápsula, o visual, o cristal, o ovo) passam a cair
   nas salas depois do guardião. O nível do morador, que hoje não serve para nada, passa a servir.
3. **Recontextualizar:** o guardião de pedra das Ruínas já está na lore ("o valente encara a estátua e ela não se mexe;
   o sensível sua e volta"). Ele continua sem se mexer: segura a passagem com a carta-escudo até o morador bater o
   bastante. O sensível já dá meia-volta nele. A Ilha ganha um guardião da maré, tirado dos monstrinhos que já vivem na
   Praia (o nome e a lore vêm antes do desenho).
4. **Estender:** nada.
5. **Criar:** nada na regra. A luta na sala é desenho novo (a arte).

**O que ficou de fora:**
- **Moedas na Trilha (o "gold" da #8):** sobram em três das quatro contas. Seriam um prêmio que não pesa, como era antes
  de 20/11.
- **O guardião na Trilha:** a lore dela é "curta e sem perigo de verdade". Ela fica como a viagem segura, a do sensível e
  do morador fraco.
- **O morador perder ou se machucar no guardião:** quem é desafiado nunca perde nada, e o morador também não. O pior que
  acontece é ele voltar antes do fim, como o sensível já volta.
- **Uma vaga a mais em qualquer destino:** abre duas Ilhas juntas e dobra o cristal. Por destino resolve sem mexer nele.

## As opções

### 1. As duas, juntas: uma vaga por destino, o pó nas Ruínas e o guardião (recomendo)

**A #8:**

| O dia (as doses da proposta) | Viagens | Cápsulas | Cristais por mês | Experiência dos moradores | Pó |
|---|---|---|---|---|---|
| Ativo, hoje (medido: 2 Ilhas) | 2 | 0,8 | 3,0 | 120 | 0 |
| Ativo, uma por destino (2 Ilhas, 2 Ruínas, 3 Trilhas) | 7 | 1,2 | **3,0** | 212 | 60 |
| Casual, hoje (1 Ilha) | 1 | 0,4 | 1,5 | 60 | 0 |
| Casual, uma por destino (1 Ilha, 1 Ruínas) | 2 | 0,6 | **1,5** | 88 | 30 |

O pó a mais é de 4% a 8% do que a conta já ganha por dia (a defesa e o covil). As cápsulas, +0,2 a +0,4 por dia.

**A #7:** o guardião "aguenta" o dano de uma sala de um morador de 14 de dano por segundo nas Ruínas, e o dobro na
Ilha. A luta dura de 1 a 4 salas. Calibrado para que quem leva 2 salas (a mediana de hoje) traga o mesmo que hoje:

| Os moradores de hoje (12) | Ruínas: salas, achado raro | Ilha: salas, achado raro |
|---|---|---|
| A maioria (dano 11 a 17, elemento neutro) | 1 a 2, de igual a 1,5× | 2, igual |
| Os de brasa contra a maré da Ilha (fracos) | 1, 1,5× | 3, 0,67× |
| Os de rocha contra a pedra das Ruínas (iguais) | 2, igual | 2, igual |
| O Milubo (nível 125) | 1, 1,5× | 1, 1,33× |

O que pesa mais entre os moradores de hoje é o elemento contra o guardião. Com o tempo, pesa o nível: o Milubo vence
tudo numa sala. A conta mostra uma escolha de verdade: a Forja vai bem às Ruínas e mal à Ilha.

### 2. Só a #8 (a vaga por destino e o pó)

O degrau 1 sozinho. Resolve o destino morto e os moradores parados. Quem vai continua não importando, e a #7 recebe a
resposta de que fica para depois.

### 3. Só o pó nas Ruínas, com a vaga única

O menor movimento: de dia, as Ruínas (pó) disputam com a Ilha (o raro). Resolve pouco. Com uma vaga, quem joga pouco
continua mandando a Ilha, e os outros moradores ficam parados. Não recomendo.

## Os pontos sensíveis (opção 1)

- **A economia:** entram 30 a 60 de pó e 0,2 a 0,4 cápsula por dia, por conta. O cristal e o ovo não mudam na média (a
  Ilha continua uma por vez). Com o guardião, o forte traz até 1,33× o raro da Ilha: de 3 para 4 cristais por mês no
  máximo, dentro dos 1,5 a 4,5 aprovados em 20/11. Nenhum recurso novo.
- **A energia:** não muda (o morador viaja sem energia, e nada de energético no prêmio).
- **O começo, o meio e o fim:** a viagem pede um morador (o meio em diante). No fim, o morador que subiu de nível passa a
  vencer o guardião: a reserva ganha um arco longo próprio.
- **A progressão:** o ativo não ganha nada a mais. Os moradores ganham mais experiência (+30% a +75% por dia), dentro do
  teto de sempre (10 níveis abaixo do ativo). Não pede a validação forte.
- **A defesa, os chefões e a arena:** não mudam. O guardião não é um chefão novo: é uma conta de salas, sem prêmio próprio.
- **As builds e as escolhas:** a escolha fica em quem vai para onde. Nenhum morador domina os três destinos: o de elemento
  bom numa Ilha é fraco nas Ruínas.
- **O tempo trabalhando:** a viagem continua bem abaixo da defesa (o pó das Ruínas é 7,5 por hora, contra 16 da defesa),
  e quem viaja é o morador, não o ativo.
- **A personalidade:** pesa mais. O sensível volta no guardião (a lore já diz isso) e vira o viajante da Trilha. O valente
  encara o guardião (proponho um degrau a mais de elemento para ele), e o curioso continua achando mais.
- **O social:** não muda.
- **Quem já joga:** quem estiver viajando na publicação volta pela regra de antes (o plano é decidido na saída). Sem
  conversão.
- **A complexidade:** nenhum sistema novo. A vaga vira por destino, e o guardião é uma sala a mais no plano que já existe.

## O que muda para quem joga (opção 1)

- Dá para mandar três moradores ao mesmo tempo, um para cada destino.
- As Ruínas trazem pó de forja.
- Nas Ruínas e na Ilha, o morador encontra o guardião. Quanto mais forte ele for, e com o elemento certo contra o
  guardião, mais rápido passa e mais salas sobram no fim, onde ficam as coisas raras. O cartão do destino mostra o
  guardião e o elemento dele, e quantas salas ele seguraria cada morador.
- A Trilha continua tranquila: sem guardião.

## As etapas (cada uma num commit, quando o dono aprovar)

1. **A vaga por destino e o pó das Ruínas:** `travelers` e `_trip_go` passam a contar por destino; `TRIPS["ruinas"]`
   ganha o pó; a tela do mapa mostra o viajante de cada destino (a tela de cada sala já é por destino). Testes em
   `tests/test_pet.py`; o mapa e `docs/decisoes.md` mudam junto.
2. **O guardião:** `trip_plan` recebe o lutador do morador, põe a sala do guardião, calcula as salas da luta e põe os
   achados raros depois dela; `trip_gives` e `_travelers_view` mostram as salas de cada morador. A lore do guardião da
   Ilha e a atualização da das Ruínas vêm antes (`docs/bichinho-lore/lugares/`). As doses (`GUARD`, `TAIL`) se fecham
   com a régua.
3. **A arte:** o agente `bichinho-arte` desenha o guardião da Ilha, a sala da luta (a carta-escudo que baixa) e o cartão
   com três viajantes.
4. **Conferir em uma semana:** o uso por destino, o pó, os cristais e os ovos, e se a escolha do morador mudou
   (`scripts/bichinho_expedicoes.py --moradores`).

## Os riscos

- **O elemento pesar demais no guardião.** Entre os moradores de hoje, o elemento decide mais que o nível (o dano deles
  varia pouco, de 11 a 17). A roda dos monstrinhos (1,3 e 0,75) pode ser trocada pela da arena (1,08 e 0,93) se a
  escolha ficar óbvia demais.
- **Três toques a mais por dia virarem obrigação.** A viagem curta é um extra: rende pouco por hora e não tira nada de
  quem não manda.
- **O pó das Ruínas somar com o desmanche.** Ele entra limpo (não vem de item), e o pó tem a conferência de 26/11 no mapa.

## O que o dono decide

1. **As duas juntas** (recomendo), **só a #8**, ou **só o pó** com a vaga única.
2. **A vaga por destino** (no máximo três; a Ilha uma por vez), em vez de "mais vagas em qualquer destino".
3. **O prêmio das Ruínas:** o pó (recomendo) ou as moedas pedidas, que sobram.
4. **O guardião não machuca:** o pior é voltar antes do fim, e a média continua a de hoje.

**O rascunho da resposta (Vamos fazer, #8):**

> Vamos fazer, um pouco diferente do pedido. Cada destino passa a ter a sua vaga: dá para mandar um morador para a
> Trilha, outro para as Ruínas e outro para a Ilha ao mesmo tempo. As Ruínas trazem pó de forja. Moedas não, porque
> elas já sobram. A Ilha continua uma por vez, para o cristal e o ovo seguirem raros. Obrigado pela ideia!

**O rascunho da resposta (Vamos fazer, #7):**

> Vamos fazer! Nas Ruínas e na Ilha, o morador vai encontrar um guardião. Quanto mais forte ele for, e com o elemento
> certo, mais rápido passa e mais salas sobram no fim da viagem, que é onde ficam as coisas raras. Ninguém se machuca: o
> pior é voltar antes. A Trilha continua tranquila. Obrigado pela ideia!

## Depois: as moedas da Trilha (23/11/2026, o dono)

O dono: "Pode por ouro como recompensa da trilha de 2h ele não tá sobrando não, só olha a conta do admin". A análise
tinha olhado só o saldo e errou: as moedas não sobram para quem usa a feira. A conta 1 recebe de 7 mil a 32 mil moedas
por dia e gasta tudo subindo as barracas (329 mil até agora; faltam uns 2,9 milhões para as três no nível 10). Os giros
da máquina dela são os grátis. As contas com saldo alto quase não subiram a feira. A Trilha passou a trazer de 600 a 1.000 moedas por viagem (meio giro). O
número e a conta estão em `docs/decisoes.md`, na seção "Uma expedição por destino e o guardião".
