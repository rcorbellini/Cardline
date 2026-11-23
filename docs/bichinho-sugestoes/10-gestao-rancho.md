# Sugestão #10: soltar, aposentar e a gestão dos bichinhos no rancho (análise, 23/11/2026)

**Status na caixa:** Em análise (23/11/2026). Chegou com 2 gostei e nenhum não gostei.

A régua: `uv run python scripts/bichinho_salao.py` (lê o banco só para ler). Ela conta quem foi para o salão e por onde
(solto, aposentado, morto, fundido), por conta e por dia; mostra a reserva e os moradores de hoje; e diz o que cada um
deixaria ao sair na regra de hoje e na regra "pelo que viveu" (a opção 2). As contas aparecem por letra.

## Resumo

- **O pedido acerta o sintoma.** Soltar e aposentar terminam no mesmo lugar (o salão, sem volta), com dois verbos, duas
  confirmações e dois prêmios que a página não compara. E a gestão dos bichinhos está em quatro telas: a reserva (trazer,
  soltar, derivar) em Mais → Reserva; o aposentar e o mudar o nome no rodapé do Diário; a fusão e o salão em Mais →
  Salão; os moradores em Lugares → Rancho.
- **Mas as duas saídas não são a mesma coisa, e isso é bom.** Aposentar é o fim da vida do ativo, que pesa: cristais
  pelo nível e pelos marcos, linhagem, a herança das forças, a volta rápida e a lembrança. Soltar esvazia a reserva do
  gacha: 72 dos 73 soltos estavam no nível 1, e 64 deles saíram em rajadas de 10 a 21 no mesmo dia. Juntar as duas regras
  numa só deixaria a despedida do ativo barata ou o ovo do gacha virar uma fonte de cristal.
- **O prêmio do soltar não decide nada.** São de 5 a 25 moedas (5 por estrela, não 40), contra estoques de 11 mil a 193
  mil moedas nos ativos e o giro da máquina a 2.000. Soltar a reserva inteira de todas as contas hoje daria 190 moedas.
  Essas moedas nem passam pelo fluxo da economia (`pet.release` soma direto no estado, sem `petgear.flow`).
- **A recomendação (opção 2) para nos degraus 3 e 2, sem criar nada.** Um verbo só, "Despedir", com o que ele deixa
  dito antes de confirmar e decidido por quem é (o ativo ou um do rancho). Um painel só, "Bichinhos", no Rancho, que já
  mostra os moradores: o ativo, os moradores, os que descansam (a reserva), derivar, despedir, mudar o nome, o salão e a
  fusão. E o prêmio do soltar troca as moedas pelos cristais do que ele viveu: o ovo do nível 1 deixa o mesmo de hoje, e
  o morador que subiu deixa mais. Saem duas sub-abas, um rodapé e um prêmio; entra um painel.

## A sugestão

> "Não deveria ter opção de soltar bichinhos, ela da 40 moedas e aposentar da cristais e ambos na prática é a mesma
> consequência, toda gestao dos bichinhos deveriam ficar no rancho, se não fica confuso" (2 gostei, 0 não gostei)

**O problema por trás do pedido:** dois problemas de clareza que se somam.
1. **Dois verbos para a mesma porta.** Os dois mandam para o salão "e não voltam" (as duas confirmações dizem isso). A
   diferença real (de onde ele sai e o que deixa) não aparece: a confirmação do soltar fala de moedas, a do aposentar
   fala de cristais e linhagem, e nenhuma diz "do que ele viveu". Quem joga lê a mesma consequência com prêmios
   diferentes e conclui que um dos dois sobra.
2. **A gestão espalhada.** Os mesmos bichinhos aparecem em quatro lugares, cada um com uma parte das ações. O morador é
   um da reserva (o mesmo registro, com `job`), mas a reserva fica em Mais e o morador fica no Rancho; para despedir um
   morador é preciso tirá-lo do rancho, ir a Mais → Reserva e soltar.

**A classificação:** clareza (os verbos, as confirmações e as telas) e um pouco de dose (o prêmio do soltar). É do
bichinho, das três fases (a reserva enche no começo, os moradores pesam no meio e no fim). Serve ao gacha (a reserva é
onde o gacha guarda) e ao idle (os moradores). Não bate em trava nem repete volta; não está aberto em outra sessão
(`git worktree list`: os ramos do bichinho estão todos juntos com o `main`). A tela vai ao agente `bichinho-arte` depois
da decisão.

## O que existe hoje (medido em 23/11/2026)

**A regra:**

| | Soltar (`pet.release`) | Aposentar (`pet.retire`) |
|---|---|---|
| Quem | um da reserva (também o morador), menos o que está em viagem | o ativo |
| Para onde | o salão | o salão |
| Moedas | 5 por estrela (5 a 25), para o ativo | — (o bolso fica na conta, `purse_stow`) |
| Cristais | só do raro para cima: 1, 2, 4 (`petlegacy.RELEASE`) | pela raridade e pelo nível (`crystals_of`: 1 a 16, vezes 1 + nível/50), mais 2 por marco da vida |
| Linhagem | — | adulto 1, veterano 2, nível 100 mais 1 |
| A herança das forças, a volta rápida e a lembrança | não conta (`last_gone` pula o solto) | conta |
| A fusão | entra (os do salão e os da reserva são candidatos) | entra |
| Onde fica na página | Mais → Reserva, o "Soltar" de cada linha | o rodapé do Diário |

**O uso (110 bichinhos em 5 contas):**

| | Quantos | Quem | Detalhe |
|---|---|---|---|
| Soltos | 73 | duas contas (57 e 16) | 61 comuns, 11 incomuns, 1 raro; 72 no nível 1; rajadas de 17, 21, 3, 16 e 10 num dia |
| Aposentados | 12 | uma conta | 11 do primeiro dia (antes da raridade e da herança); o único com herança deixou 13 cristais e 2 de linhagem |
| Mortos | 0 | | |
| Fundidos | 0 | | a fusão nunca foi usada |
| Na reserva hoje | 20 | quatro contas | 12 moradores (do nível 11 ao 125) e 8 parados (do nível 1 ao 41) |

**A economia que a saída toca:**
- **Moedas:** os ativos têm de 30 a 193 mil; as três contas com fluxo somaram 14.930 no último dia (`scripts/bichinho_fluxo.py`). O
  soltar dá no máximo 25. Soltar os 20 de hoje daria 190: menos de um décimo de um giro.
- **Cristais:** o estoque de todas as contas é 0 hoje. As torneiras são lentas de propósito (a despedida, os marcos da
  vida, o Monstrodex em 25%, a Ilha em 5% das viagens). Os ralos: a fusão (2 por estrela dos dois) e trocar o efeito
  único (3).
- **A reserva cheia** (12) trava o gacha: "A reserva está cheia: solte um para derivar outro." Soltar é o ralo da
  reserva, e é para isso que ele é usado.

## O que os jogos do gênero ensinam

- **Soltar paga um recurso de outro sistema, não dinheiro.** No Pokémon GO, transferir um Pokémon ao professor dá doces
  da espécie, o recurso de evoluir e fortalecer
  ([Bulbapedia, Candy](https://bulbapedia.bulbagarden.net/wiki/Candy_(GO))): a saída alimenta a progressão, por isso
  ninguém hesita em limpar a caixa. É o degrau 2 (ligar): o solto vira o cristal que a fusão e o efeito usam.
- **A gestão mora na base.** No Palworld, a caixa dos Pals fica na base, e de lá se escolhe quem trabalha, quem
  descansa e quem sai do time ([Palworld wiki, Palbox](https://palworld.wiki.gg/wiki/Palbox)). No Monster Rancher, o
  congelador (a reserva) e a combinação ficam na cidade do rancho, uma tela por assunto
  ([Monster Rancher wiki, Freezer](https://monster-rancher.fandom.com/wiki/Freezer)). Os moradores daqui já são a ideia
  do Palworld (`petranch.py`, 17/11); falta a reserva ir junto.
- **Um verbo por consequência.** O verbo diz o que acontece com o bicho; o que ele deixa depende de quem ele foi. No
  Pokémon, transferir é o mesmo botão para qualquer um, e o doce muda pela espécie e pela distância.

(Os três sites bloqueiam robôs, e os links não abriram daqui: confira antes de citar.)

## A escada

1. **Ajustar um número:** resolve o prêmio que não decide nada, não a confusão nem a gestão espalhada.
2. **Ligar o que existe:** o soltar passa a pagar cristais pelo que o bichinho viveu (a mesma `crystals_of` do
   aposentar), em vez de moedas. O morador que subiu de nível vira cristal, e o cristal vai para a fusão e o efeito.
   Nenhum recurso novo.
3. **Recontextualizar:** o Rancho, que já mostra os moradores, vira a casa de todos os bichinhos da conta. A lore já diz
   isso: "os moradores (os monstrinhos da reserva) chegam depois [...] o rancho é grande o bastante para todos"
   (`docs/bichinho-lore/lugares/rancho.md`). A reserva vira "os que descansam no rancho", e o salão fica no mesmo
   painel. **A recomendação para aqui.**
4. **Estender:** não precisa.
5. **Criar:** nada. O painel junta telas que existem; o orçamento fecha com menos telas e um prêmio a menos.

## As opções

### Opção 1: só a clareza (degrau 1)

Um verbo só, "Despedir", no ativo e na reserva, e uma confirmação que diz o que ele deixa (o servidor calcula, a página
só mostra): "Vai para o salão e não volta. Deixa 1 cristal." ou "Deixa 13 cristais, 2 de linhagem; o próximo herda 12%
das forças e a volta rápida até o nível 160." As telas ficam onde estão, e as moedas continuam (passando pelo fluxo).

- **A favor:** um commit, nenhuma regra muda.
- **Contra:** a gestão continua em quatro lugares, que é metade do pedido.

### Opção 2 (a recomendada): um verbo, um lugar e o prêmio pelo que viveu (degraus 3 e 2)

A opção 1, mais:
- **O painel "Bichinhos" no Rancho** (Lugares → Rancho, embaixo dos itens): o ativo (mudar o nome, despedir), os
  moradores (tirar, mandar na expedição, a Arena, despedir), os que descansam (trazer, pôr para morar, despedir), o
  derivar (o gacha, com a reserva de 12), e o salão com a herança e a fusão (os soltos dobrados numa linha: "e mais 57
  que saíram da reserva", para o salão não virar uma lista de ovos). Mais fica com o Diário e o Álbum. O aviso "Ver a
  reserva" e os links dos avisos (`PET_ABA.reserva`, `PET_ABA.salao`) passam a abrir o painel.
- **O prêmio de quem sai do rancho:** o `RELEASE` de hoje mais os cristais que o nível soma acima do nível 1
  (`crystals_of(state) - CRYSTAL[raridade]`), sem as moedas. O ovo do nível 1 deixa exatamente o de hoje (o gacha não
  vira fonte de cristal); o morador que trabalhou deixa mais. A linhagem, a herança das forças, a volta rápida e a
  lembrança continuam só do ativo: quem viveu a vida foi ele.

**O que cada um deixaria (os 20 da reserva de hoje e a tabela por nível):**

| Na reserva hoje | Moedas | Cristais |
|---|---|---|
| Hoje | 190 | 6 |
| Opção 2 | 0 | 26 |

| Nível do que sai (dias de morador a 30 de experiência por dia) | comum | incomum | raro | épico | lendário |
|---|---|---|---|---|---|
| 1 (o ovo; igual a hoje) | 0 | 0 | 1 | 2 | 4 |
| 10 (3 dias) | 0 | 0 | 2 | 4 | 7 |
| 20 (11 dias) | 0 | 1 | 3 | 5 | 10 |
| 30 (23 dias) | 1 | 1 | 3 | 7 | 14 |
| 50 (56 dias) | 1 | 2 | 5 | 10 | 20 |
| 100 | 2 | 4 | 9 | 18 | 36 |

As viagens dão experiência ao morador (a Ilha, 60 por volta): com a Ilha sem parar, o nível 20 chega em 1,6 dia, e um
raro sai com 3 cristais em vez de 1. O teto disso é o gacha (cada pipeline uma vez, e o raro é raro: 1 dos 73 soltos),
uma vaga por destino, e o ofício que o morador deixa de fazer. Comparado: a despedida de um ativo de verdade deu 13, e
uma fusão de dois raros custa 12.

- **A favor:** resolve as duas metades do pedido; tira duas sub-abas, um rodapé e um prêmio; dá à fusão (zero usos)
  uma torneira que a pessoa entende; não cria recurso, tela nova de assunto novo nem regra de exceção.
- **Contra:** mexe na página do bichinho num lugar que muita gente visita (Mais) e pede o agente `bichinho-arte` para o
  painel. A dose dos cristais é uma decisão do dono (o cristal é o recurso mais lento do jogo).

### Opção 3: tirar o soltar (o pedido ao pé da letra)

Sem soltar, a reserva só esvazia pela fusão (dois viram um) ou trazendo um para ativo.

- **Não recomendada.** O estoque de cristal é 0 em todas as contas, e a fusão de dois comuns custa 4: as 73 saídas de
  hoje teriam custado uns 146 cristais e ainda deixado metade na reserva. Com a reserva cheia, o gacha trava, e o gacha
  é um dos três pilares. O "soltar" existe porque a reserva tem 12 lugares; o problema é o nome e o lugar, não a ação.

| | Hoje | Opção 1 | Opção 2 | Opção 3 |
|---|---|---|---|---|
| Verbos de saída | 2 | 1 | 1 | 1 (só aposentar) |
| Lugares da gestão | 4 | 4 | 1 | 4 |
| O que o ovo do nível 1 deixa | 0 a 25 moedas; cristal só do raro | igual | o mesmo cristal, sem moedas | não sai |
| O que o morador do nível 76 (raro) deixa | 15 moedas e 1 cristal | igual | 7 cristais | não sai |
| Esvaziar a reserva cheia | 12 toques | 12 toques | 12 toques | 6 fusões (4 cristais ou mais cada), e sobram 6 |
| Telas e prêmios | — | igual | menos 2 sub-abas, 1 rodapé e 1 prêmio | igual |

## Os pontos sensíveis

| Ponto | Opção 2 |
|---|---|
| A economia: moedas | sai uma torneira de 190 moedas no total, uma vez (perto de 1% do que entra num dia, e 0,05% do estoque): nada muda |
| A economia: cristais | o ovo deixa o mesmo; só o morador que subiu deixa mais (os 20 de hoje: de 6 para 26, uma vez). O teto é o gacha. Conferir com `bichinho_fluxo.py --res cristal` uma semana depois |
| A economia: pó, pedra, néctar, fragmentos | não se aplica |
| A energia | não se aplica: nenhuma fonte nova |
| O começo, o meio e o fim | o começo: o painel ensina numa tela o que hoje está em quatro. O meio e o fim: o morador antigo vira uma escolha (trabalhar ou virar cristal) |
| A progressão (experiência, talentos, peso do item) | não se aplica |
| A defesa, os chefões, a arena | não se aplica: nada muda na força. A Arena do morador continua no cartão da Arena, com um atalho no painel |
| As builds e as escolhas | o morador de nível alto passa a ser uma escolha de verdade (o ofício contra os cristais); o ovo do nível 1 continua sem escolha (sai, como hoje) |
| A reserva cheia e o gacha | igual: soltar (despedir) continua a esvaziar a reserva com um toque |
| A fusão | ganha cristais de uma fonte que a pessoa controla; continua aceitando os do salão e os do rancho |
| A volta rápida, a lembrança, a herança das forças | iguais: só do ativo (o `last_gone` continua pulando quem saiu do rancho) |
| O tempo trabalhando (o idle) | não compete: o morador que sai deixa de trabalhar, e é essa a troca |
| A personalidade e o social | não se aplica |
| Quem já joga | os 85 que já estão no salão ficam como estão (o `legacy` é gravado uma vez). Nenhuma conversão. A página explica a regra no "Como funciona" do painel |
| A complexidade | menos: um verbo, uma tela e um prêmio a menos; nenhum recurso, sistema ou tela de assunto novo |

## O que muda para quem joga

- O botão é um só: **Despedir**, na linha de cada bichinho, e a confirmação diz o que ele deixa antes do toque.
- Tudo sobre os bichinhos fica no **Rancho**: quem está ativo, quem trabalha, quem descansa, o novo monstrinho de uma
  pipeline, o salão e a fusão.
- Quem sai do rancho deixa **cristais pelo que viveu**, não moedas: o ovo novo, o mesmo de hoje; o morador antigo, mais.
- Aposentar o ativo continua igual (cristais, marcos, linhagem, herança, volta rápida e lembrança), só que se chama
  Despedir e mora no mesmo painel.

## As etapas (cada uma num commit)

1. **O verbo e a confirmação:** `pet.farewell_preview` (o que ele deixaria, pela mesma conta do `petlegacy.farewell`, sem
   gravar) no estado da página; "Despedir" no lugar de "Soltar" e "Aposentar"; o diário passa a dizer "se despediu e foi
   para o salão". As moedas do `pet.release` passam pelo `petgear.flow` (origem "despedida") enquanto existirem. As rotas
   continuam as duas (`/api/pet/release` e `/api/pet/retire`). Testes: a prévia bate com o que a despedida grava.
2. **O prêmio pelo que viveu:** `petlegacy.farewell(released=True)` passa a dar `RELEASE` mais os cristais do nível
   acima do 1, sem as moedas. Testes: o ovo do nível 1 deixa o mesmo de hoje; o morador de nível alto deixa mais; a
   volta rápida e a lembrança continuam pulando quem saiu do rancho. O mapa (seção 3, a herança) e o `docs/decisoes.md`.
3. **O painel "Bichinhos" no Rancho:** junta o `petGachaHtml`, o `petResidentsHtml`, o `petHallHtml` e o rodapé do
   Diário; Mais fica com Diário e Álbum; os `PET_ABA` de reserva e salão apontam para o painel. A tela passa pelo agente
   `bichinho-arte` (o que precisa mostrar: quem é quem de relance, ativo, trabalhando, descansando, no salão, e o que
   cada um deixa), com as capturas do `docs/qa.md`.

## Os riscos

- **O cristal ficar fácil:** o teto é o gacha e a raridade, e a tabela mostra a dose. Se a semana depois mostrar o
  estoque crescendo sem a fusão gastar, a dose é o peso do nível (dividir o excedente por 2), não um ralo novo.
- **"Despedir" no ativo por engano:** é a ação mais cara do jogo. A confirmação do ativo continua com o nome dele no
  botão e o que ele deixa; o botão fica no fim da linha, separado do mudar o nome.
- **O painel comprido:** com 12 na reserva, 5 moradores e o salão, a tela cresce. O salão e os que descansam ficam
  dobrados, e os soltos do salão viram uma linha.
- **Quem se acostumou com Mais → Reserva:** o link de lá aponta para o painel por um tempo.

## O que o dono decide

1. **A opção:** a 2 (recomendada), a 1 (só a clareza) ou a 3 (tirar o soltar).
2. **O nome do verbo:** "Despedir" (recomendado: a despedida já é o nome do que ele deixa, a origem `despedida` do fluxo e
   o ovo da despedida) ou "Mandar para o salão".
3. **O prêmio de quem sai do rancho:** os cristais pelo que viveu sem as moedas (recomendado), ou manter as moedas e só
   mudar o nome.

**A decisão (23/11/2026):** a opção 2, com o verbo Despedir e os cristais pelo que viveu. A resposta que foi para a caixa:

> Obrigado pela ideia! Você tem razão: soltar e aposentar levam ao mesmo salão, e a página não diz o que cada um deixa.
> Não vamos tirar o soltar, porque é ele que esvazia a reserva para derivar outro. Vamos deixar um botão só, Despedir,
> que mostra antes o que o bichinho deixa, e juntar tudo no Rancho: o ativo, os moradores, a reserva, o salão e a fusão.
> E quem sai do rancho deixa cristais pelo que viveu, não moedas.

(417 caracteres; a última frase sai se o dono escolher a opção 1, e a do "um painel" também.)
