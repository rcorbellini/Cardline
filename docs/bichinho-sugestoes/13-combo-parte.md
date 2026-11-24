# A parte de cada um no chefão: a sugestão #13 (23/11/2026)

## 1. O resumo

A sugestão: "O dano do combo está calculado estranho: hoje ambos que participaram do combo dão o mesmo dano, mas deveria
ser proporcional ao poder de cada um. Isso impacta no boss diretamente e talvez em outros pontos."

A pessoa viu certo, e o problema é maior que o combo. **Cada conta grava no chefão o dano do time inteiro**, não o dela:
os golpes, os poderes e os combos de todo mundo que estava no lugar. Por isso duas contas lado a lado aparecem com o
mesmo dano, seja qual for a força de cada uma. E o chefão sente o time uma vez por conta: com três contas no lugar, ele
perde 2,9 vezes o que o time de fato tirou.

É um **defeito**, mais que uma mecânica: o ranking do chefão e o prêmio "pela parte do dano" não medem a parte de
ninguém. **A recomendação** (degrau 2, ligar o que existe): cada conta grava só o que saiu do posto dela, e o combo se
divide pelo estouro de quem soltou junto (`splash`, a mesma soma que já faz o combo). A vida do chefão fica como está.
Nada novo: nenhum número, nenhuma tela, nenhum recurso.

## 2. A sugestão e o problema por trás dela

O que a pessoa vê é o painel do chefão (o "quem mais bateu") e a linha do diário ("ajudou com N combos (X% do dano)"): as
contas que lutaram juntas aparecem quase empatadas. Ela supôs que o combo vale igual para os dois. O que acontece é outra
coisa, na rodada da defesa (`petdefense.advance`):

1. cada conta monta o time dela (`team`): o bichinho dela no primeiro posto e até `HELPERS` (3) bichinhos acordados das
   contas que ela vê no mesmo lugar;
2. simula a rodada contra o chefão (`simulate(siege=True)`), que soma em `solo` os golpes e os poderes **de todos os
   postos** e em `burst` **todos os combos**, até os que ela não soltou;
3. grava tudo em `pet_boss_hits` da conta dela e tira tudo da vida do chefão (`_boss_hit`).

Então a parte de cada conta é a parte do time, e a soma das partes é o time vezes o número de contas.

## 3. O que existe hoje, com números

**O uso** (banco de 23/11, só leitura): 40 chefões com dano gravado; 23 dos 25 últimos de evento caíram. A maioria com
duas ou três contas: 9 com 3, 9 com 2, 7 com 1 (nos 25 últimos). As partes gravadas saem perto de iguais: no chefão
83115, 7,3 / 5,2 / 6,9 (×10⁶⁸); no 83108, 2,7 / 2,7 / 2,9 (×10⁵⁷). A diferença que aparece vem de cada conta ver um time um
pouco diferente, não da força.

**A régua** (`scripts/bichinho_combo_parte.py`, nova): os quatro bichinhos ativos de verdade (os outros estão no rancho)
em pares e trios contra o chefão da Praça, uma rodada, fase 1, sem as mecânicas da semana. A força é o golpe vezes o ritmo
(o dano cresce exponencial com o nível e o item, então a diferença é de ordens de grandeza).

| Time (nível) | Golpe × ritmo | A parte hoje | A parte justa | O chefão perde hoje |
|---|---|---|---|---|
| #12 (233) + #72 (174) | 10⁹¹ / 10³⁷ | 50% / 50% | 97% / 3% | 1,9× o time |
| #12 (233) + #90 (84) | 10⁹¹ / 10²⁰ | 50% / 50% | 96% / 4% | 1,9× |
| #90 (84) + #105 (55) | 10²⁰ / 10³³ | 50% / 50% | 3% / 97% | 1,9× |
| #12 + #72 + #90 | 10⁹¹ / 10³⁷ / 10²⁰ | 33% / 33% / 33% | 97% / 2% / 1% | 2,9× |
| #72 + #90 + #105 | 10³⁷ / 10²⁰ / 10³³ | 33% / 33% / 33% | 99% / 1% / 0% | 3,0× |

A parte justa conta o golpe e o poder que saíram do posto (com a `SOLO_K` e o momento do chefão) e a fatia de cada um em
cada combo, pelo `splash` de quem soltou. O mais fraco ainda leva um pouco (3% a 4%) por causa do combo: sem ele não há
estouro.

**Onde a parte pesa:**

| Lugar | O que depende da parte | Muda? |
|---|---|---|
| O chefão de evento | 60 + 240 × parte moedas e 3 + 12 × parte fragmentos; o fixo (experiência, bolo, cápsula, pedra, visual) não | sim, só a divisão |
| O chefão chamado (covil) | quem chamou: o prêmio do grau **não** depende da parte; quem ajudou: 3 + 12 × parte fragmentos | só quem ajudou |
| A Rainha das Doze | quem ajudou: os fragmentos dela pela parte | só quem ajudou |
| O painel e o diário | o "quem mais bateu" e o "X% do dano" | sim: passam a dizer a verdade |
| A arena | o placar é por ação (abate, ajuda, time, último), e quem solta o combo junto já conta ajuda | não se aplica |
| A defesa comum | o combo mata o monstrinho; não há parte de ninguém | não se aplica |

**O prêmio de um par** (#12 + #72, num chefão de evento): a soma das partes é sempre 100%, então o que sai no total não
muda; muda quem leva.

| | Hoje | Com a parte justa |
|---|---|---|
| #12 (o forte) | 180 moedas, 9 fragmentos | 293 moedas, 15 fragmentos |
| #72 (o fraco) | 180 moedas, 9 fragmentos | 67 moedas, 3 fragmentos |
| O total | 360 moedas, 18 fragmentos | 360 moedas, 18 fragmentos |

## 4. O que os jogos do gênero ensinam

- **O Throne and Liberty** dá a chance do saque pela contribuição no chefão de mundo, com um mínimo para entrar, e quem
  cura e quem segura reclamou que fica para trás ([Mein-MMO](https://mein-mmo.de/en/those-who-contribute-the-most-in-throne-and-liberty-have-the-highest-chance-of-loot-healers-and-tanks-feel-disadvantaged,1194660),
  [o mínimo](https://mein-mmo.de/en/finally-explained-throne-and-liberty-why-you-havent-received-epic-loot-from-world-bosses-so-far,1194537)).
  A lição: a parte pelo dano é justa para quem bate e injusta para quem segura. Aqui o tanque (quem provoca) é a resposta
  de alguns momentos dos chefões (`petdefense.MOMENTS`) e não bate muito.
- **O Guild Wars 2** dá a cada um o próprio baú no chefão de mundo, sem dividir ([o wiki](https://wiki.guildwars2.com/wiki/WB)):
  o grupo nunca tira nada de ninguém. O cardline já faz a metade disso: o prêmio fixo (experiência, bolo, cápsula, pedra,
  visual) é inteiro para quem bateu, e só a parte variável se divide.
- **O Diablo 4** sofreu com quem chega no chefão de mundo só para "pegar carona" ([GamesRadar](https://www.gamesradar.com/diablo-4-players-are-being-slaughtered-in-droves-by-tuned-up-world-bosses-because-theyre-all-turning-up-to-leech)).
  Hoje, aqui, a carona leva metade.

## 5. A escada

1. **Ajustar um número:** não resolve. Não há número que faça a conta gravar a parte dela: ela grava o time.
2. **Ligar o que existe: para aqui.** A rodada já sabe de que posto sai cada golpe e cada poder (o `hurt` recebe o posto),
   e o combo já soma o `splash` de quem soltou. Basta a rodada devolver a fração do posto 0 (o dono) e o `_boss_hit` gravar
   essa fração do dano na conta. O prêmio, o painel e o diário já leem a parte.
3. Recontextualizar, estender e criar: não precisam.

**O orçamento de complexidade:** nada entra. A regra fica mais simples de explicar ("o seu dano é o que o seu bichinho
tirou").

## 6. As opções

| | A: a parte de cada um (recomendada) | B: a parte e a vida certa | C: só explicar |
|---|---|---|---|
| O que muda | a conta grava o que saiu do posto dela; o combo se divide pelo `splash`; a vida do chefão perde o mesmo de hoje | A, e o chefão sente o time uma vez (cada conta tira só a parte dela), com a `BOSS_ROUNDS` recalibrada | o painel diz "o dano do time em que ele estava" |
| O degrau | 2, ligar | 2, ligar, e 1, um número | clareza |
| A parte, no par #12 + #72 | 97% / 3% | 97% / 3% | 50% / 50% |
| O chefão com 3 contas | igual (2,9× o time) | 1× o time: sem recalibrar, 4 dos 9 chefões de três contas fugiriam (caíram em 114 a 168 min, e levariam ~3×) | igual |
| O covil em grupo | igual | mais difícil: a vida do grau é fixa e o grupo tira 2 a 3 vezes menos | igual |
| A economia | o total igual, a divisão muda | o total igual; menos chefões caem até recalibrar | igual |
| O risco | o tanque e o fraco levam pouco da parte variável | muda a dificuldade de todo grupo; pede a própria medida | a sugestão continua de pé |

**Recomendo A.** Resolve o que a pessoa viu, não mexe na dificuldade de ninguém e não pede número novo. O "chefão sente o
time N vezes" é um achado à parte: ele já está nos números de hoje (a vida se calibra pelo pico de uma conta,
`BOSS_ROUNDS` = 40, e os chefões caem em 2 a 168 minutos de 180), então consertar isso é mexer na dificuldade, que é a B e
fica para quando o dono quiser, com a medida própria.

## 7. Os pontos sensíveis

- **A economia:** o total de moedas e fragmentos por chefão não muda (as partes somam 100%); muda a divisão. Nenhum
  estoque novo, nenhum ralo novo.
- **A energia:** não se aplica (o chefão de evento não gasta energia; o covil gasta o mesmo).
- **O começo, o meio e o fim:** o começo (até o 30) que luta ao lado de um bichinho do fim passa a levar o prêmio fixo e
  pouco da parte; o fim leva a parte quase inteira. O fixo, que é o que o começo mais aproveita (a experiência, o bolo, a
  cápsula), continua inteiro.
- **A progressão:** não mexe na experiência, nos talentos nem no peso do item.
- **A defesa:** não muda nenhum nível do muro (a rodada comum não tem parte).
- **Os chefões:** a dificuldade fica igual na A (a vida e o que ela perde não mudam). Na B, mudaria.
- **A arena:** não se aplica: o placar é por ação, e o combo já dá "ajuda" a quem soltou junto.
- **As builds:** o tanque (quem provoca) leva menos da parte variável que hoje, porque não bate. É o risco do Throne and
  Liberty. Ele continua com o fixo, e o chefão de momento "tanque" continua pedindo ele. Se o dono quiser, a provocação
  pode contar como parte (o dano que ele segurou); isso já é estender, e fica fora desta etapa.
  **Medido em 24/11 (a pergunta do dono): os espinhos tiram zero do chefão de evento e do chamado.** O chefão bate de
  longe (atordoa, cega, a Rainha solta o poder) e nunca morde, e os espinhos só devolvem a mordida
  (`petdefense.bite`). O #12 com 50% de espinhos e provocando, na Praça, no Bosque, no Vulcão e no Pico: 0 de dano
  devolvido, com e sem o poder da Rainha (8 acertos nele). Os espinhos valem na arena (o golpe comum) e nas mordidas do
  Bosque e do Abismo; no covil antigo (a luta de 90 s) valiam, e deixaram de valer quando o covil passou a chamar o
  chefão de evento (23/11). Então, com a A, a parte do tanque é só o golpe e o poder dele.
- **O idle:** não compete com nada novo.
- **A personalidade e o social:** quem ajuda nunca perde: o fixo é inteiro, e a parte variável é o que ele de fato tirou.
- **Quem já joga:** sem conversão. O chefão que estiver no ar na hora da troca mistura as duas contas até cair (uma vez).
- **A complexidade:** nada entra.

## 8. O que muda para quem joga

O painel do chefão e o diário passam a mostrar o dano de cada bichinho, e não o do time. Quem bateu mais leva mais moedas
e fragmentos; quem ajudou continua levando o prêmio fixo inteiro. O chefão cai no mesmo tempo de hoje.

## 9. As etapas (se o dono aprovar a A)

1. **A parte na rodada:** `simulate` devolve a fração do posto 0 no chefão de evento (o golpe e o poder dele, e a fatia
   dele em cada combo pelo `splash`, com a fraqueza de cada par); o `advance` guarda no `siege` e o `_boss_hit` grava essa
   fração do dano em `pet_boss_hits`, tirando da vida o mesmo de hoje. O texto do painel ("o dano de cada um"). Teste: no
   par forte + fraco, a parte do forte é maior; a vida perdida é a mesma de antes. Um commit, com o mapa.
2. **A resposta na caixa** (`feita`) e a conferência em 30/11 com a régua.

## 10. Os riscos

- **O ganhador leva quase tudo.** Com o dano exponencial, a parte pelo dano vira 97% / 3%. É o que foi pedido, e o total
  não muda, mas o fraco ao lado do forte passa de 180 para ~67 moedas por chefão. O fixo segura o "nunca perde nada".
- **O tanque fica para trás** (o caso do Throne and Liberty), como acima.
- **A soma das partes deixa de bater com a vida perdida** (a vida perde o time por conta; as partes somam o time uma vez).
  Ninguém vê essa soma; a B é que conserta as duas juntas.

## 11. O que o dono decide

1. **A, B ou C.** A recomendação é a A.
2. Se o tanque deve contar o que segurou como parte. **O dono, 24/11/2026: "por hora não precisa"** (nem os espinhos
   na Rainha, nem a parte pelo que ele segurou).
3. Se o "chefão sente o time uma vez por conta" é de propósito (o grupo vale mais que a soma) ou se vira a B, com a
   medida própria.

**O rascunho da resposta para a caixa** (`analise`, já mandada): "Em análise. Você tinha razão, e é maior que o combo: cada
conta grava o dano do time todo, não o dela, por isso aparece igual. Vamos medir o jeito de cada um levar o que o próprio
bichinho tirou, e o combo dividido pela força de quem soltou, sem deixar o chefão mais difícil."

**Conferir em 30/11** (se feita): as partes nos chefões de duas e três contas (`scripts/bichinho_combo_parte.py` e o
`pet_boss_hits`) e se algum tanque ficou só com o fixo.

## 12. A entrega (24/11/2026)

O dono mandou fazer antes do chamado de amigos (#18), pela opção A. `simulate` devolve `own` (o golpe e o poder do posto 0 e a
fatia dele em cada combo, `splash` de quem soltou sobre o total do combo, com a fraqueza e o momento do chefão); o `advance`
guarda no `siege`; o `_boss_hit` tira da vida o dano do time (e guarda o `peak` do time, então a vida do próximo chefão não
muda) e grava na conta só a parte do bichinho dela. Quem só segurou (parte zero) continua na lista e leva o prêmio fixo.
A rodada guardada antes da troca não tem `own`: grava o time uma vez. Teste:
`test_each_account_records_only_the_part_its_own_pet_took_from_the_event_boss`.

**Conferir em 01/12:** as partes nos chefões de duas e três contas (`scripts/bichinho_combo_parte.py` e o `pet_boss_hits`),
e se algum tanque ficou só com o fixo.
