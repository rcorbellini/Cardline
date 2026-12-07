# Sugestão #44: o rodízio entre o ativo, o rancho, a reserva e a Arena (análise, 07/12/2026)

**Status na caixa:** Vamos fazer (07/12/2026): a etapa 0 e a opção A, com a troca grátis por bichinho por dia e depois
2.500 moedas dobrando (o dono). Conferir em 14/12 com a mesma régua. Chegou com 1 gostei e nenhum não gostei, no mesmo dia que a #43 (o
descanso de quem viaja ou luta), a #45 (treinar o morador sem virar ativo) e a #47 (acordar sem virar ativo): as quatro
nascem da mesma dor, o vai e vem.

A régua: `uv run python scripts/bichinho_rodizio.py` (lê o banco só para ler). Conta, por conta, cada movimento do diário
(trazer, morar, tirar, a Arena), o vai e vem (um morador vira o ativo e volta em até 15 minutos) e os toques de hoje
contra os da regra "trocar de lugar".

## Resumo

- **O pedido acerta o sintoma, e há um defeito junto.** Virar ativo tira o morador da Arena sem avisar: o `swap` apaga
  o `arena_post` sem chamar o `arena_leave`, e o mesmo acontece no "Tirar" do rancho (`petranch.place`). A conta fica sem
  lutador na Arena, e ele ainda segue no ciclo ao vivo até a areia fechar (uns 3 minutos).
- **O jogo não tem um verbo de rodízio.** O "Trazer" manda o ativo sempre para a reserva parada, venha quem vier. Trocar o
  principal com um morador e deixar o principal trabalhando no lugar dele são dois toques (Trazer, Morar); se o morador
  estava na Arena, três (Trazer, Morar, Mandar), e a Arena fica vazia no meio.
- **O volume vem de outro lugar.** Uma conta fez 77 trocas em 14 dias (86 movimentos num dia só) e 57 delas foram o vai e
  vem: o morador entra, sai em minutos e volta a morar. No meio, ele cresce (o nível, a forma, os marcos, que no rancho
  ficam acumulados até ele virar o ativo), treina ou acorda. Isso é a #45 e a #47, e passa pela energia (uma trava).
- **A causa do vai e vem é ler a ficha** (o dono, 07/12/2026: "eles usam pra poder ler os dados do personagem, como ele
  tá de energia, XP etc., coisa que só tão conseguindo com personagem ativo"). Bate com o diário: em 46 das 63 idas e
  voltas nada acontece no meio. A ficha já existe para o bichinho de outra conta (`pet.glance`, `GET /api/pet/{id}`: as
  barras, o nível e o XP, as forças, o equipamento e os talentos) e recusa os da própria conta (`_visible`). Abrir essa
  mesma ficha, só para ler, nos moradores e na reserva acaba com três toques por olhada sem mexer em regra nenhuma. É a
  etapa 0 (degrau 3), vem antes da troca de lugar e não espera a #45 e a #47.
- **A recomendação (opção A) para no degrau 3, sem criar nada:** o "Trazer" vira **Trocar**: quem sai do ativo fica no
  lugar de quem entrou (a reserva, a vaga do rancho com o ofício, ou o posto da Arena). E a reserva vai à Arena num toque,
  quando há vaga. Conserta o defeito, tira de 1 a 2 toques de cada rodízio e não muda nenhum número do jogo.

## A sugestão

> "Gestão mais simples dos bichinhos: em expedição, nenhuma ação; no rancho, vira ativo ou vai para a reserva; ativo, vai
> para a reserva ou para o rancho; na reserva, vai para o rancho ou vira ativo, tudo se houver vaga. E mandar para a
> Arena de qualquer lugar, menos da expedição. Hoje virar ativo tira o morador da Arena sem avisar." (1 gostei)

**O problema por trás do pedido:** o rodízio custa toques e esconde uma perda. A pessoa quer mudar quem é o ativo sem
desmontar o que os outros fazem (o ofício, a Arena). Hoje cada troca desmonta: o ativo cai na reserva parada, e o morador
que entra perde a vaga e o posto.

**A classificação:** defeito (a Arena perdida sem aviso e sem `arena_leave`) e clareza (a matriz de movimentos). Um pouco
de mecânica: o que acontece com o ativo que sai. É do bichinho, do meio e do fim (quem tem moradores e Arena). Serve ao
idle (os moradores e a Arena trabalham sozinhos). Não bate em trava (veja a energia abaixo), não repete volta. Os
worktrees abertos (`chat-cursor`, `covil-solto`, `proto-reu-postos`) não mexem no `swap` nem no rancho.

## O que existe hoje (medido em 07/12/2026)

**Os estados** (todos na tabela `pets`): o ativo (`stash` nulo; pode estar no lugar Arena), a reserva (`stash`, sem
`job`, o tempo parado), o morador (`stash` com `job`: o ofício, o descanso de 8 h da #42), o morador na Arena
(`arena_post`, o ofício para) e o morador na expedição (`trip`, nada se mexe).

**Os movimentos e os toques:**

| De → para | Hoje | O que acontece de errado |
|---|---|---|
| Reserva → ativo | Trazer (1) | o ativo vai para a reserva |
| Morador → ativo | Trazer (1) | o ativo vai para a **reserva**, não para a vaga que abriu |
| Morador na Arena → ativo | Trazer (1) | a Arena fica sem lutador, **sem aviso**, e ele segue no ciclo ao vivo |
| Ativo → rancho, na vaga de quem entrou | Trazer + Morar (2) | |
| Ativo → Arena, no posto de quem entrou | Trazer + Morar + Mandar (3) | |
| Reserva → Arena | Morar + Mandar (2) | |
| Morador na Arena → reserva | Tirar (1) | o mesmo `arena_leave` que falta |
| Ativo → reserva ou rancho, sem ninguém no lugar | não existe | |
| Em expedição | nenhum | já é assim (todos recusam com a hora da volta) |

**O uso (14 dias, 277 movimentos, 4 contas, por letra):**

| Conta | Trazer | Morar | Tirar | Arena ir/voltar | Dias | Máx. num dia | Vai e vem | Toques hoje → trocando de lugar |
|---|---|---|---|---|---|---|---|---|
| A | 12 | 12 | 9 | 19/18 | 11 | 26 | 6 | 70 → 62 |
| B | 0 | 2 | 0 | 2/2 | 5 | 2 | 0 | 6 → 6 |
| C | 77 | 18 | 8 | 4/3 | 9 | 86 | 57 | 110 → 94 |
| D | 0 | 3 | 0 | 0/0 | 1 | 3 | 0 | 3 → 3 |

**O que acontece no vai e vem** (63 idas e voltas em 15 minutos): em 46, nada entra no diário no meio (o treino, o
acordar, olhar a ficha, os talentos); nas outras, o nível (13), o crescer (10), os marcos (14), a forma rara (3). O morador
ganha experiência no rancho (30 por dia, até 10 níveis abaixo do ativo), mas subir, crescer e despertar a forma só
acontecem quando ele vira o ativo: o morador que entrou às 16h28 subiu 14 níveis, virou adulto e despertou a forma rara
no mesmo segundo.

## O que os jogos do gênero ensinam

- **A troca é de lugar, não de ida.** No Palworld, arrastar um Pal do time para a caixa da base troca os dois de lugar:
  quem sai ocupa a vaga de quem entrou, e o trabalho da base não para
  ([Palworld wiki, Palbox](https://palworld.wiki.gg/wiki/Palbox)). No Pokémon, trocar o Pokémon do time pelo da caixa é
  um gesto só, e o que sai fica onde o outro estava.
- **Quem sai de um posto avisa.** Nos idle de expedição (o AFK Arena, o Idle Heroes), tirar um herói da defesa ou do
  ginásio pede confirmação, porque o posto fica vazio.

(Os links vêm da análise #10 e não abriram daqui: confira antes de citar.)

## A escada

1. **Ajustar um número:** não há número envolvido.
2. **Ligar o que existe:** o `swap` passa a chamar o `petranch.place` e o `arena_post` que já existem, na ordem certa,
   com o `arena_leave` que falta.
3. **Recontextualizar:** o "Trazer" vira "Trocar": a mesma rota (`POST /api/pet/swap`), o mesmo botão, com a regra de que
   o ativo fica no lugar de quem entrou. A reserva → Arena é o "Morar" e o "Mandar" num toque. **A recomendação para
   aqui.**
4. **Estender:** a matriz inteira do pedido, com o ativo indo para a reserva ou o rancho sem ninguém no lugar (a opção B).
5. **Criar:** nada.

## As opções

### Opção A (a recomendada): trocar de lugar (degraus 2 e 3)

- **Trocar** (o botão "Trazer" de hoje, no rancho e na reserva): quem entra vira o ativo, e o ativo que sai fica no lugar
  dele. Vinha da reserva: o ativo vai para a reserva (como hoje). Vinha do rancho: o ativo vira morador, com o ofício do
  elemento dele (o descanso de 8 h da #42 vale). Vinha da Arena: o ativo vai para a Arena como morador, e a conta não fica
  sem lutador. A confirmação diz para onde o ativo vai ("Dante fica na vaga do Pic, na Usina").
- **Da reserva para a Arena num toque,** quando há vaga no rancho (é o Morar e o Mandar de hoje juntos). Sem vaga, a
  mensagem diz o que fazer.
- **O defeito:** o `swap` e o "Tirar" chamam o `arena_leave` (ele sai do ciclo ao vivo na hora, e o que fez até ali
  conta), e o diário diz "saiu da Arena".
- **O ativo nunca fica vazio:** ele só sai trocando. A matriz do pedido fica toda coberta, menos "o ativo vai para a
  reserva sem ninguém no lugar".

| O rodízio | Toques hoje | Opção A |
|---|---|---|
| Morador vira o ativo, o ativo assume a vaga | 2 | 1 |
| Morador da Arena vira o ativo, o ativo luta no lugar | 3 (e a Arena vazia no meio) | 1 |
| A ida e volta (o vai e vem) de um morador | 3 | 2 |
| Reserva → Arena | 2 | 1 |
| Conta C, 14 dias | 110 | 94 |

### Opção B: a matriz livre do pedido (degrau 4)

A opção A, mais o ativo indo para a reserva ou o rancho sem ninguém no lugar.

- **Não recomendada.** Uma conta sem ativo quebra o que mora nele: o bolso (as moedas e a sacola, `purse_stow`), a comida
  dos moradores (eles comem da sacola do ativo), o efeito dos itens do rancho (pelo elemento do ativo, `ranch_fx`), a
  defesa e os avisos. Cada um precisaria de uma exceção para "sem ativo", e o rodízio que a pessoa quer (mudar quem é o
  principal) já fica num toque na opção A.

### Opção C: só o defeito e o aviso (degrau 2)

O `arena_leave` no `swap` e no "Tirar", e a confirmação do Trazer avisando "Pic sai da Arena". Nenhuma regra muda.

- **A favor:** um commit pequeno.
- **Contra:** os toques continuam os mesmos, e é metade do pedido.

## Os pontos sensíveis

| Ponto | Opção A |
|---|---|
| A economia | não se aplica: nenhum recurso entra ou sai. O ofício muda de dono na troca (o ativo que vira morador trabalha o do elemento dele), o que já acontece hoje com dois toques |
| A energia | não cria fonte nem muda a taxa: o ativo que sai para o rancho descansa em 8 h, o que já acontece hoje com Trazer + Morar (o rodízio de treino que o dono aceitou na #42). Só tira um toque. O teto do rodízio continua o número de vagas (3 a 6) |
| O começo, o meio e o fim | o começo não sente (sem moradores); o meio e o fim, onde estão o rancho e a Arena, ganham o toque a menos |
| A progressão | não se aplica: a experiência do morador e o teto `RES_GAP` ficam iguais |
| A defesa, os chefões | não se aplica: o ativo que entra vai para o rancho, como hoje |
| A arena | a conta continua com um lutador só; o mesmo bichinho luta com os mesmos itens. Ninguém ganha força. O ciclo ao vivo fica mais limpo (quem sai, sai na hora) |
| As builds e as escolhas | não se aplica |
| O tempo trabalhando (o idle) | melhora: trocar o principal deixa de desmontar a Arena e o ofício |
| A personalidade e o social | não se aplica |
| Quem já joga | nenhuma conversão: a regra vale da próxima troca em diante. A confirmação diz para onde o ativo vai |
| A complexidade | igual ou menos: o mesmo botão e a mesma rota, um movimento a menos (Morar + Mandar viram um) |

## O que muda para quem joga

- O botão **Trocar** põe o bichinho como o ativo e deixa o ativo de antes no lugar dele: na reserva, na vaga do rancho
  ou na Arena. A confirmação diz para onde ele vai.
- A Arena não fica mais vazia sem aviso quando o lutador vira o ativo.
- Da reserva direto para a Arena, se houver vaga.

## As etapas

0. **Ver a ficha do morador e da reserva:** o `glance` aceita os bichinhos da própria conta fora do ativo, só
   para ler (o estado guardado, sem as ações de brincar, dar presente e lutar), e diz o que espera a vez de ativo ("cresce
   quando virar o ativo", os talentos para ensinar). A linha do morador e da reserva abre a ficha. Teste pela página e pelo
   token (`GET /api/pet/{id}`), o OpenAPI e o manual. É clareza: não muda número nem regra.
1. O defeito: o `arena_leave` no `swap` e no `petranch.place` (tirar), com o teste (ele sai do ciclo ao vivo).
2. O `swap` troca de lugar (o `job` e o `arena_post` passam para quem sai), com os testes dos três casos (reserva, rancho,
   Arena), o OpenAPI (o texto do `/api/pet/swap`), o manual ("Os ovos e a reserva") e o mapa.
3. A reserva → Arena num toque (a ação `arena_morador` com `ir` aceita quem está na reserva, se há vaga), com o teste.
4. A página (o "Trazer" vira "Trocar", com a confirmação): vai ao agente `bichinho-arte`, que precisa mostrar para onde
   vai o ativo antes do toque.

## A decisão do dono e o custo da troca (07/12/2026)

O dono escolheu a etapa 0 e a opção A, com um receio: "Power abuse do swap, vamos por um de graça por bichinho por dia e
cada swap seguinte vai tendo custo exponencial". E pediu que a regra fique clara na API e no manual, porque boa parte do
jogo hoje é jogada por agentes de IA.

**O abuso medido: as cotas do dia moram no bichinho, e o bolso é da conta.** O que a troca multiplica hoje:

| Cota do dia | Onde conta hoje | O que a troca faz | Trava |
|---|---|---|---|
| Energéticos do boticário (o guaraná e o açaí, `BOOST_DAY` 3) | no estado do ativo (`state["boosts"]`) | cada bichinho que vira o ativo compra mais 3; eles vão para o bolso da conta e o principal bebe todos | a energia escassa |
| Remédios (`MED_DAY`, 2 + 2) | no estado do ativo | o mesmo | a saúde escassa |
| Objetivos do dia (250 moedas e 10 de experiência cada, mais 1.000 pelos três) | no estado do ativo (`petgoals._goals`) | cada ativo novo paga os três de novo | — |
| Desafios da arena (`BATTLES_DAY`) | na conta | nada | — |
| A energia do treino | em cada bichinho | o rodízio que o dono aceitou na #42 | aceita |

A conta C ganhou 8 objetivos do dia com 5 bichinhos em 06/12 (o teto da conta seria 3). O mesmo caminho vale para os
energéticos, que é o furo grave: com seis bichinhos, são 18 guaranás por dia para o principal, contra os 3 que a página
promete ("O boticário só vende 3 energéticos por dia").

**Por isso, o custo sozinho não fecha o furo.** Com uma troca grátis por bichinho por dia, quem tem seis bichinhos ainda
compra 18 energéticos sem pagar nada pela troca. O conserto é o degrau 1: as três cotas passam a contar na conta, como o
bolso e os desafios já contam. Com elas na conta, a troca não multiplica mais nada, e o custo vira só o freio do vai e vem.

**A proposta de valor do custo da troca:**
- conta quem **entra** como o ativo, por dia (meia-noite), guardado no estado dele;
- a primeira troca de cada bichinho no dia é grátis; a seguinte custa 1.000 moedas e cada uma dobra;
- só a troca do ativo paga: morar, tirar, mandar e trazer da Arena e ler a ficha continuam grátis.

As moedas por dia (7 dias, `pet_flow`): as três contas mais ativas entram com 165 a 270 mil e gastam de 100 a 236 mil; as
outras entram com 0 a 46 mil. O estoque vai de 17 mil a 1 milhão.

| Base | 2ª | 3ª | 4ª | 5ª | 6ª | 7ª | Soma até a 7ª |
|---|---|---|---|---|---|---|---|
| 500 | 500 | 1 mil | 2 mil | 4 mil | 8 mil | 16 mil | 31,5 mil |
| **1.000 (a recomendada)** | 1 mil | 2 mil | 4 mil | 8 mil | 16 mil | 32 mil | 63 mil |
| 2.000 | 2 mil | 4 mil | 8 mil | 16 mil | 32 mil | 64 mil | 126 mil |

Com 1.000: o rodízio normal (cada bichinho entra uma vez) sai de graça; a segunda ida e volta do mesmo bichinho custa 2 mil
(ele e o principal); a sétima custa um quarto do que a conta mais ativa ganha num dia; a décima (512 mil) passa do que ela
ganha. O vai e vem de 57 idas e voltas da conta C seria quase todo de graça com a etapa 0 (ler a ficha não troca).
A moeda sobra no topo, e o dobro é o que morde.

**A clareza para quem joga e para os agentes:**
- o `GET /api/pet/ranch` e a reserva trazem, por bichinho, `swap_cost` (0 quando é grátis) e `swaps_today`;
- o `POST /api/pet/swap` cobra só com `cost` igual ao preço da hora (o agente confirma o que viu; preço mudado responde 409
  com o preço novo), e devolve o que pagou;
- o botão diz "Trocar · grátis hoje" ou "Trocar · 2.000 moedas", e a confirmação diz para onde vai o ativo;
- o manual ("Os ovos e a reserva") e o OpenAPI do `/api/pet/swap` dizem a regra com os números tirados das constantes:
  a troca grátis, o dobro, a meia-noite, as cotas da conta.

**As etapas, agora:**
0. Ler a ficha do morador e da reserva (o `glance`).
1. As cotas do dia na conta (o energético, o remédio, os objetivos do dia e da semana). Na publicação, o dia de hoje fica
   como está (a conta herda o maior contador entre os bichinhos), sem conversão para trás.
2. O `arena_leave` no `swap` e no "Tirar".
3. O `swap` troca de lugar e cobra (`SWAP_FREE`, `SWAP_BASE`), com `swap_cost` na página e na API.
4. A reserva → Arena num toque.
5. A página, com o `bichinho-arte`.

## Os riscos

- **O ofício muda sem a pessoa pensar nisso:** o morador da Usina sai, o ativo de Brasa entra na vaga e vira Forja. A
  confirmação diz o ofício novo.
- **A expectativa da #45 e da #47:** a opção A tira um toque do vai e vem, não o vai e vem. Ele continua enquanto treinar,
  acordar e crescer forem só do ativo. Essas duas passam pela energia e pela progressão, e ficam numa análise à parte.

## O que o dono decide

1. **A opção:** A (trocar de lugar), B (a matriz livre) ou C (só o defeito). A etapa 0 (ler a ficha) vale em qualquer uma.
2. **A #45 e a #47:** analisar juntas na sequência (treinar, acordar e crescer o morador sem virar ativo). Elas mexem na
   energia, então vêm com a auditoria de todas as fontes.

**O rascunho da resposta (Em análise):**

> Entendemos: trocar o ativo desmonta o resto, e virar ativo tira o morador da Arena sem avisar (isso é um defeito, e vai
> ser corrigido). A ideia que estamos medindo: o Trazer vira Trocar, e o ativo de antes fica no lugar de quem entrou (a
> reserva, a vaga no rancho ou a Arena). E da reserva direto para a Arena, se houver vaga. O ativo sem ninguém no lugar
> fica de fora, porque o bolso e a comida dos moradores moram nele.
