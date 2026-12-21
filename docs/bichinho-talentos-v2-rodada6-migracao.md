# Talentos v2, rodada 6: a migração, o legado e as gerações (21/12/2026)

Os itens M3, M4, M5, X3, C10, A7 e V4 do checklist (`docs/bichinho-talentos-v2-checklist.md`, a "ordem de ataque", item 8), e a
conferência da trava do grau III. Branch `talentos-regua`. A chave da v2 (`petskills`) segue **desligada**: com ela desligada,
o jogo é o de hoje (a régua `scripts/bichinho_v2_igual.py`, §9).

## O resumo

- **A troca da árvore está pronta e testada atrás da chave.** Ela não roda no banco (o esquema não sobe: continua no 95). Roda
  na ficha, em JSON, quando a chave liga: cada árvore viva converte uma vez para a `TREE_VERSION` 6, na leitura (`_upgrade`) e na
  varredura (`pet._tree_sweep`, que pega os moradores do rancho que ninguém abre). Desligar volta à 5 do mesmo jeito.
- **Nas 60 fichas vivas de hoje:** 8 têm um talento que sai; 108 pontos voltam livres de 444 gastos; 7 graus fundem; 16 ganham
  o refazer grátis; nenhuma árvore sai inválida e nenhuma muda na segunda rodada. A volta atrás (liga, converte, desliga, liga de
  novo) não deixa nenhuma inválida nem dá refazer a mais.
- **A trava do grau III já estava no código** (`def7207`, atrás da chave, com teste). Esta rodada a estende à árvore que já
  existe: na conversão, o talento de outro galho acima do II sem 20 pontos no galho volta ao II. Isso corta 22 graus em 3 das
  contas de cima (o Vigor, a Casca e a Provocação no V do arcano e do golpe) e tira 8 escolhas únicas de valer até elas
  completarem outro talento com os pontos que voltam. **É a decisão que fica com o dono** (§11).
- **O rancho como sucessão típica (C10):** a v2 não muda nada que se meça (a chance de passar fica a ±3 pontos da de hoje, a
  experiência e as moedas são as mesmas). O que pesa é de hoje, não da v2: o morador nasceu antes de o antecessor morrer, então
  chega **sem a volta rápida e sem a herança das forças** dele (nos 8 moradores de nível mais alto, linhagem 0 e volta 0). Ainda
  assim nenhum estaciona: todos sobem a defesa sozinhos (232 a 864 níveis por dia no melhor lugar) e guardam 100% da
  experiência e de 25% a 100% das moedas no primeiro dia.
- **A primeira semana (A7):** a v2 não muda a estrutura (74 de 78 duelos iguais; a arena de seis muda até 1,4 ponto por
  lugar). A estrutura é a de hoje: o sucessor de conta veterana vence todo mundo desde o dia 1 e o de conta pequena perde para o
  adulto e para o sucessor maior. As células que mudam são a identidade nova (o tanque segura o iniciante, o arcano com a
  habilidade no 50 vira o duelo contra o tanque).
- **Do 1 ao 49 (V4):** o farm não estaciona e não depende do talento, nos dois motores; a escolha do começo decide a arena (65% a
  100% contra o mesmo sem talentos), e a v2 sobe o piso. Ela não traz escolha nova antes do 50 (a habilidade pede 10 pontos no
  galho).

## 1. M3: a conversão

`pettalents.migrate` ganhou o passo da v2 (`_to_v2`), que roda quando `pettalents.version()` é 6 (as fusões ou as pedras de
`petskills.LIVE` ligadas) e a árvore ainda é 5 ou menos:

| O que | Como fica |
|---|---|
| Os talentos que ficam | Os graus, os nós de atributo e a versão do V, iguais |
| Os fundidos (`pettalents.INTO`: o Brilho no Canalizar, o Ritmo de Caça no Duplo, o Talho Rápido na Sangria, a Pele de pedra na Pele gelada, a Retomada no Vigor) | Os graus vão para o que ficou, até o V; os nós que ele ainda não tem vão junto; o grau só passa do II com o nó 1 e do III com o nó 2 (`_merge`). O que não cabe volta como ponto livre. O que ficou nunca desce |
| Os que só saem (o Aparo, o Alento Arcano) | Os graus e os nós voltam livres |
| A trava do grau III (§2) | O talento de outro galho acima do II sem 20 pontos no galho dele volta ao II (`_lock`) |
| As escolhas únicas (`paths`) | Ficam guardadas. A que perde o talento completo que a abria deixa de valer até ele completar outro (a regra de hoje, `active_paths`) |
| A lembrança guardada (`memory`) e a herança (`heritage`) | Traduzidas: o talento fundido vira o que o absorveu; o que só saiu, e a pedra, somem da lista |
| Os itens, as forças, os elixires da conta, a linhagem, o "+" | Não são tocados |
| O refazer | Quem tinha investido ganha **um refazer grátis na vida do bichinho** (`free_v2`), gasto antes do Elixir do esquecimento. A marca `v2_seen` fica: desligar e ligar de novo não dá outro |
| O registro | `talent_tree.v2 = {"refunded": pontos, "locked": {talento: graus}}` |

O ponto gasto (`spent`) passou a contar o custo da pedra (4), mesmo com a chave desligada, como o `branch_spent` já fazia. A
pedra não se herda nem entra na lembrança (`pettalents.remembered`). O talento que saiu não aparece na árvore nem se compra
(`offered`).

**A prova:** `tests/test_pet_talentos_v2_migracao.py` (11 testes). O que importa:

- a árvore do arcano do 100 (o Brilho no V com os quatro nós sobre o Canalizar no III, o Alento no V, a Vastidão no V com a versão
  concentrada): o Canalizar vai ao V com os nós do Brilho, voltam 13 pontos, o que ficou gasto mais o que voltou é o que ele
  tinha, e rodar de novo não muda nada;
- 300 árvores sorteadas pela regra de antes: todas convertem para uma árvore válida, os pontos fecham e a segunda rodada é igual;
- o refazer grátis: devolve todos os pontos, não gasta o elixir da conta, não gasta a lembrança e sai da ficha; o segundo já pede o
  elixir; desligar e ligar de novo não devolve o grátis;
- a varredura converte o morador do rancho, uma vez.

**Nas fichas de verdade** (`uv run python scripts/bichinho_v2_migracao.py`, o banco só para ler, cópias na memória):

| bichinho | onde | nível | pontos gastos | voltam | graus que fundem | o que saiu | a trava corta | escolhas únicas ativas |
|---|---|---|---|---|---|---|---|---|
| #12 | rancho | 408 | 75 | 23 | 0 | Ritmo de Caça V, Talho II | Casca −3, Vigor −3 | 6 → 3 |
| #69 | rancho | 71 | 12 | 0 | 1 | Brilho I | — | 0 → 0 |
| #72 | ativo | 604 | 80 | 34 | 0 | Alento V, Brilho V | Casca −3, Ímpeto −3, Provocar −3 | 6 → 4 |
| #105 | ativo | 514 | 80 | 18 | 0 | Aparo V, Brilho V | — | 6 → 6 |
| #113 | ativo | 116 | 18 | 0 | 1 | Brilho I | — | 1 → 1 |
| #163 | ativo | 506 | 80 | 31 | 0 | Alento V, Brilho V, Retomada II | Águia −1, Casca −3, Vigor −3 | 6 → 3 |
| #175 | rancho | 91 | 6 | 2 | 0 | Brilho II | — | 0 → 0 |
| #178 | ativo | 233 | 27 | 0 | 5 | Pele de pedra V | — | 0 → 0 |

Todas as 60 saem válidas e iguais na segunda rodada. Sem a trava na conversão, voltariam 67 pontos e só 2 escolhas únicas
deixariam de valer (#12 e #163, que tinham o fundido e o que ficou completos ao mesmo tempo). Os pontos que voltam bastam para
completar outro talento em todos os casos (completar custa 9: cinco graus e quatro nós), e o refazer grátis deixa refazer tudo.

## 2. A trava do grau III

Já estava no código (`petskills.rank_lock`, chamado por `pettalents.talent_reason`; `petskills.tree_kit` a segue na régua), atrás
da chave (`"trava"` em `petskills.LIVE`), com o teste `test_the_rank_iii_lock...` em `tests/test_pet.py` e a frase que diz o que
falta na página. **Faltava a árvore que já existe:** a trava só barrava a compra, então quem já tinha o Vigor V no golpe o levava
para a v2, que é exatamente o que ela existe para impedir ("o Vigor V era o melhor talento de qualquer build", a ablação da rodada
3). A conversão agora a aplica (`pettalents._lock`, ligado por `LOCK_ON_CONVERT = True`); o teste
`test_the_conversion_applies_the_rank_iii_lock...` mostra o golpe com o Vigor V e 9 pontos no tanque voltando ao II (6 pontos
livres), e o golpe com 21 pontos no tanque mantendo o V.

## 3. M4: a lembrança e a fusão com os talentos que saem

O salão não converte (é a história de quem se foi). A leitura traduz: `petlegacy.memory_of` e `petlegacy._top_talent` passam cada
talento por `pettalents.remembered` (o fundido vira o que o absorveu; o que só saiu e a pedra somem), e `pettalents.inherit` faz
o mesmo ao aplicar a lembrança e a fusão. A ação "lembrança" e a lista da página aceitam só o talento que existe agora. Com a
chave desligada, tudo como hoje.

**A prova:** o teste `test_the_memory_and_the_fusion_translate_the_talents_that_left` (a avó do salão com o Firme, o Brilho V e o
Aparo: desligada, a lembrança é Aparo · Brilho · Firme; ligada, Canalizar · Firme; a neta aplica o Canalizar; a fusão das duas
dá dois graus do Canalizar). **Nas fichas de verdade:** nenhuma das 5 contas com salão tem um talento que sai no último que se
foi, então nenhuma lembrança muda; na fusão, 2 de 96 candidatos passam outro talento (#14: a Avalanche III empata com a Pele
gelada III, que veio da Pele de pedra; #175: o Canalizar do Brilho).

## 4. M5: a vida inteira com a v2 ligada

`test_death_retirement_promotion_items_farm_and_legacy_with_the_new_tree`, com a chave ligada do começo ao fim:

- **a morte:** o épico do 100 converte, morre de fome, deixa os cristais e os 3 pontos de linhagem; o item volta ao baú;
- **o próximo:** nasce na árvore 6, com a linhagem 3, a volta rápida até o 70, a lembrança (Letal · Firme) e a herança das forças;
- **a herança dos itens:** ele veste o item do antecessor no nível 1;
- **o farm:** no nível 1, na praça, em uma hora ele passa do nível 3 e ganha experiência e moedas;
- **a promoção:** o morador do rancho de antes da v2 (a Pele de pedra II) vira o ativo já convertido (a Pele gelada II), com os
  pontos do nível 50 livres;
- **a aposentadoria e o legado:** os cristais e a linhagem são os mesmos com a chave ligada e desligada (não olham a árvore).

## 5. X3: ligar, observar e voltar atrás

**O critério de ligar** (todos juntos, na mesma publicação):

1. os itens que bloqueiam no checklist fechados (o combate: I12, P1, P2, P4, P5; a página, a API, o manual, o contrato e o
   `BALANCE`: X1, L4, L5), com a fotografia dos números gravada com a chave ligada;
2. `scripts/bichinho_v2_migracao.py` contra a cópia do banco do dia: 0 árvores inválidas e 0 mudanças na segunda rodada;
3. `scripts/bichinho_v2_igual.py` com a chave desligada: igual à versão publicada;
4. o backup do banco antes de publicar (`data/cardline-antes-v2-talentos.db`), mesmo sem o esquema subir: a conversão reescreve a
   ficha de todo bichinho vivo;
5. ligar com todas as peças (`petskills.enable()` sem argumento). Ligar a árvore sem as habilidades foi medido em 57 · 85 · 79 no
   400 (X2): não ligar por partes.

Ligar no jogo pede que o processo chame `petskills.enable()` ao subir (hoje só as réguas chamam). Isso é do X1, junto com a
página.

**A observação** (os 7 primeiros dias, pelo `scripts/bichinho_painel.py --dias 7 --versao`):

| O que olhar | O sinal de voltar atrás |
|---|---|
| A experiência e as moedas por dia de cada conta contra a semana anterior | Uma conta ativa com 2 dias seguidos sem experiência, ou abaixo de 50% da semana anterior sem ter trocado de bichinho |
| A defesa por build (a curva e o muro de cada lugar) | Uma build com o muro 20% abaixo do que tinha, em mais de um lugar |
| A arena (o placar do ciclo por build e por elemento) | Uma combinação com mais que o dobro do placar médio por 3 dias (o detector da régua equilibrada) |
| O uso das habilidades e do refazer grátis | Habilidade que nunca sai, ou que sai em toda luta |
| O log do servidor e a caixa de sugestões | Erro na árvore, na ficha ou na luta |

**A volta atrás:** desligar a chave numa versão que tem este código (não voltar para a versão publicada antes dela). Cada árvore
volta à 5 na leitura e na varredura (`_from_v2`): as pedras devolvem os pontos e o resto fica (os graus, os nós, as versões do V,
as escolhas únicas, o refazer grátis que não foi usado). Não precisa restaurar o banco nem mexer no esquema. O que **não** volta:
o Aparo, o Alento e os graus fundidos não se separam de novo (os pontos ficam livres ou no talento que ficou), e os graus que a
trava cortou ficam como pontos livres. Nada se perde: os pontos de cada bichinho são os mesmos.

Voltar para o código de antes desta rodada, com árvores já na 6, funciona mas tem um furo: o código velho conta a pedra como 1
ponto (3 a mais para gastar). Se isso for preciso, desligue a chave na versão nova antes, deixe a varredura passar (um minuto) e
só então volte.

**A prova:** `test_on_convert_off_and_on_again_nothing_breaks_and_nothing_is_lost` (o golpe do 400 com o Ritmo de Caça e o item
vestido: liga, converte, compra uma pedra, desliga, e a pedra devolve os 4 pontos, os graus e a versão do Firme ficam, ele luta
na arena e na defesa, compra um talento; liga de novo e nada se perdeu, com o mesmo refazer grátis, um só). Nas fichas de
verdade, a mesma volta com uma pedra em cada uma das 5 que já podiam comprá-la: 0 inválidas desligada, 0 inválidas ligada de
novo, 0 refazeres a mais.

## 6. C10: o rancho como sucessão típica

`uv run python scripts/bichinho_v2_sucessao.py rancho` (a régua C: o banco só para ler, o morador de verdade de nível mais alto
de cada conta, com as forças, a raridade, a linhagem, a volta rápida e a lembrança do dia em que nasceu, gasta os pontos no galho
do antecessor e veste os itens dele; a mesma medida com a chave desligada e ligada):

| conta | quem sobe | nível | raridade | linhagem / volta | lembrança | passa (média), hoje → v2 | níveis/dia sozinho | exp. no 1º dia | moedas no 1º dia | dias até o nível do antecessor | o ovo novo: passa · dias |
|---|---|---|---|---|---|---|---|---|---|---|---|
| #72 (604) | #73 | 94 | incomum | 0 / 0 | — | 92% → 92% | 864 | 100% | 72% | 28,4 | 85% · 21,7 |
| #90 (146) | #13 | 44 | comum | 0 / 0 | — | 7% → 7% | 232 | 100% | 77% | 37,7 | 8% · 31,5 |
| #105 (514) | #14 | 134 | comum | 0 / 0 | — | 83% → 84% | 864 | 100% | 81% | 13,4 | 71% · 10,9 |
| #112 (@lucasandrade, 135) | #196 | 15 | raro | 0 / 0 | — | 61% → 61% | 864 | 100% | 26% | 133,7 | 62% · 100,4 |
| #114 (@caiomenezes, 131) | #197 | 15 | raro | 0 / 0 | — | 58% → 60% | 864 | 100% | 25% | 102,4 | 60% · 77,1 |
| #163 (506) | #12 | 408 | comum | 0 / 0 | — | 89% → 90% | 864 | 100% | 100% | 10,4 | 76% · 24,2 |
| #178 (233) | #188 | 41 | raro | 0 / 0 | — | 59% → 56% | 864 | 100% | 66% | 12,8 | 75% · 9,8 |
| #179 (113) | #183 | 46 | raro | 0 / 0 | — | 89% → 90% | 864 | 100% | 76% | 8,5 | 92% · 7,8 |

(A experiência e as moedas do 1º dia são a parte do que a conta ganhou por dia nos últimos 7 dias, iguais na sala e sozinho; os
dias até o nível do antecessor usam a experiência por dia da conta, com a volta rápida de cada um.)

- **A v2 não muda o caminho do rancho:** a chance de passar fica a −3 a +2 pontos da de hoje (o ruído da régua é ±4), e a
  experiência, as moedas e os dias são os mesmos (a v2 não mexe na experiência nem no item).
- **Ninguém estaciona:** todos sobem a defesa sozinhos no primeiro dia (232 a 864 níveis no melhor lugar), com 100% da
  experiência. O #90, o único com a chance baixa (7%), é igual ao ovo novo dele (8%): é o item da conta, não o rancho.
- **O que o rancho tira é de hoje:** o morador nasceu com o antecessor vivo, então a linhagem, a volta rápida e a herança das
  forças são as do dia em que nasceu (o achado da rodada 1). Nos 8 de nível mais alto, as três são zero: ele chega sem a volta
  rápida, e o ovo novo chegaria antes ao nível do antecessor em 7 de 8 contas, de 0,7 a 33 dias antes (o morador só ganha
  quando já está alto: #163, com o #12 no 408, chega 14 dias antes). A lembrança também é a do nascimento: nenhum dos 8 tem uma.
- **Os pontos chegam livres:** o morador não gasta talento no rancho (7 dos 8 nunca gastaram um ponto; o oitavo, #12, foi ativo
  antes), então gasta tudo ao subir. Na v2 ele gasta na árvore nova direto, sem precisar do refazer.

## 7. A7: o sucessor na primeira semana

`uv run python scripts/bichinho_v2_sucessao.py semana --lutas 20`. O sucessor é o ovo novo de cada conta (a régua C: a herança, os
itens, o treino na proporção), no nível a que ele chega no dia 1, 3 e 7 pela experiência por dia da conta e a volta rápida. O
iniciante é o primeiro bichinho de uma conta sem legado no mesmo nível (seis épicos a 80% do teto do nível: generoso). O adulto é
o ativo do #178 (233, comum, tanque). Duelos da arena (20 por par, metade com os papéis trocados; o intervalo de 95% é de ±22 pontos
no meio e cabe o 0% e o 100% com folga). A vitória do sucessor, hoje → v2:

| conta | dia 1 (nível) | contra o iniciante | contra o adulto | contra o sucessor de outra conta | dia 7 (nível) | contra o iniciante | contra o adulto | contra o outro sucessor |
|---|---|---|---|---|---|---|---|---|
| #72 | 129 | 100% → 100% | 100% → 100% | 100% → 100% (#90) | 394 | 100% → 100% | 100% → 100% | 100% → 100% |
| #90 | 25 | 100% → 100% | 0% → 0% | 0% → 0% (#105) | 76 | 60% → 70% | 0% → 0% | 0% → 0% |
| #105 | 163 | 100% → 100% | 100% → 100% | 100% → 100% (#112) | 432 | 100% → 100% | 100% → 100% | 100% → 100% |
| #112 (@lucasandrade) | 12 | 100% → 100% | 0% → 0% | 100% → 100% (#113) | 36–37 | 100% → 100% | 0% → 0% | **100% → 25%** |
| #113 (@biafontes) | 17 | 100% → 100% | 0% → 0% | 0% → 0% (#114) | 53–54 | 0% → 0% | 0% → 0% | 0% → 0% |
| #114 (@caiomenezes) | 13 | 100% → 100% | 0% → 0% | 0% → 0% (#163) | 41–42 | 100% → 100% | 0% → 0% | 0% → 0% |
| #163 | 101 | 100% → 100% | 100% → 100% | 100% → 100% (#178) | 309 | 100% → 100% | 100% → 100% | 100% → 100% |
| #178 | 78 | 100% → 100% | — | 100% → 100% (#179) | 203 | **60% → 90%** | — | 100% → 100% |
| #179 | 43 | 100% → 100% | 0% → 0% | 0% → 0% (#72) | 107 | 0% → 0% | 0% → 0% | 0% → 0% |

No dia 3, as mesmas células, menos o #178 contra o iniciante (65% → 95%). **A arena de seis misturada** (o placar médio por
rodada; dois sucessores no dia 3, o #178, outro adulto do meio e dois iniciantes do nível dos sucessores), hoje → v2:

| a mesa | sucessor A | sucessor B | adulto #178 | adulto 2 | iniciante A | iniciante B |
|---|---|---|---|---|---|---|
| #72 (242) + #90 (47), o 2º adulto #112 | 15,5 → 16,4 | 3,4 → 2,3 | 2,3 → 2,7 | 3,5 → 3,8 | 5,2 → 5,0 | 2,5 → 2,6 |
| #90 (47) + #105 (306), #112 | 2,7 → 2,0 | 15,3 → 15,6 | 4,1 → 2,9 | 5,0 → 4,4 | 1,0 → 0,8 | 4,6 → 4,0 |
| #105 (306) + #112 (22), #90 | 15,0 → 16,2 | 0,6 → 0,7 | 3,9 → 2,7 | 1,9 → 1,8 | 6,5 → 5,7 | 0,4 → 0,0 |
| #112 (22) + #113 (33), #90 | 3,3 → 3,5 | 3,0 → 2,7 | 13,6 → 14,2 | 11,0 → 10,7 | 2,0 → 1,5 | 2,7 → 2,6 |
| #113 (33) + #114 (25), #90 | 4,0 → 3,4 | 3,3 → 2,7 | 13,5 → 13,8 | 9,9 → 10,2 | 2,6 → 2,4 | 1,5 → 1,8 |
| #114 (25) + #163 (191), #90 | 2,0 → 1,4 | 15,9 → 15,1 | 4,3 → 3,1 | 3,9 → 2,5 | 1,1 → 0,6 | 3,3 → 3,8 |
| #179 (80) + #72 (242), #90 | 1,7 → 1,1 | 17,9 → 16,9 | 3,3 → 3,6 | 4,2 → 3,7 | 2,3 → 2,1 | 2,6 → 4,0 |

- **A v2 não muda a estrutura:** 74 das 78 células dos duelos (27 linhas, três adversários) são iguais, e a mesa de seis muda até
  1,4 ponto por lugar. Das quatro que mudam, uma é ruído (o #90 no 76 contra o iniciante, 60% → 70%) e três são a identidade nova:
  o tanque do #178 segura mais o iniciante no 147 e no 203 (65% → 95%, 60% → 90%), e o arcano do #113 no 54, que já tem a
  habilidade (o 50), passa a vencer o tanque do #112 no 37 (o duelo dele cai de 100% para 25%).
- **A estrutura é a de hoje, e é do patrimônio:** o sucessor de uma conta veterana vence todos desde o dia 1 (o #72 no 129 vence o
  adulto de 233) e faz de 15 a 18 pontos por rodada na mesa de seis, contra 1 a 6 dos outros; o sucessor de uma conta pequena
  perde para o adulto e para o sucessor maior desde o dia 1 e, no dia 7, até para o iniciante modelado com épicos (#113, #179). É
  o achado da régua C (§11 dela): a arena não separa por nível nem por item, e o aprendizado para trás de quem perde por
  diferença de poder vai com o N2. Não bloqueia a v2 (a v2 não piora nenhum lado); fica para a decisão da arena (§11 aqui, item 3).

## 8. V4: do 1 ao 49

`uv run python scripts/bichinho_v2_sucessao.py comeco --lutas 20 --pet 72 105 178 114 90` (os três galhos: dois arcanos, um tanque
e dois golpes). O sucessor com os itens do antecessor; o iniciante como na §7 (no nível 1, só o presente: um comum de nível 1). O
kit é o da régua (o galho concentrado, um talento até o V com os nós antes do próximo), hoje → v2 (iguais nos dois):

| galho | o que os pontos compram (o 10, o 20, o 30, o 40, o 49) | sucessor: passa no principal, com · sem talentos | iniciante: muro da praça, com · sem (o 10 → o 49) | duelo do kit contra o mesmo sem talentos (sucessor · iniciante), hoje → v2 |
|---|---|---|---|---|
| arcano (#72, #105) | Canalizar II, III, IV, V, V (2, 4, 6, 8, 9 pontos) | igual com e sem (92% a 100%) | 136–157 → 575–600; os talentos somam 0 a 10 níveis | 100% · 75%–100% → 100% · 95%–100% |
| golpe (#90, #114) | Firme II a V | igual (0%: o lugar principal está acima do item) | 137–158 → 576–600; 0 a 6 níveis, às vezes a menos | 90%–100% · 65%–100% → 95%–100% · 75%–100% |
| tanque (#178) | Casca II a V | igual (0%) | 137–140 → 576; 0 a 6 níveis | 70%–100% · 70%–100% → 85%–100% · 70%–100% |

- **O farm do 1 ao 49 não estaciona e não depende do talento:** o sucessor sobe com os itens (no lugar principal ele passa sempre
  ou nunca; nos outros lugares, a régua C mede 864 níveis por dia sozinho para o G1, §6); o iniciante sobe a praça de 140 no nível
  10 a 600 no 49, e os talentos mexem nisso em até 10 níveis (2%), nos dois motores. É o C9 da régua C, igual na v2.
- **A escolha do começo decide a arena, nos dois motores:** com os pontos, o kit vence o mesmo bichinho sem talentos em 65% a
  100% dos duelos, e a v2 sobe o piso (o tanque no 10 de 70% para 85%; o iniciante do golpe no 10 de 65%–70% para 75%–90%).
- **O que a v2 não traz no 1 ao 49 é escolha nova:** a habilidade destrava com 10 pontos no galho (o 50) e as pedras com 20 (o 100);
  antes disso, os talentos do começo (o Canalizar, o Firme, a Casca) são os de hoje (o Canalizar já com o Brilho dentro). A régua
  B mede que a 1ª habilidade chega em 0 a 8 dias (mediana 1,7). O sucessor e o iniciante chegam ao 50 com a mesma escolha que
  têm hoje; a faixa pessoal (o Ímpeto, o Certeiro, a Águia) aparece no 1 ao 49 de quem a escolhe primeiro, mas o kit da régua leva
  o talento de identidade antes. Não é um bloqueio: o V4 pede escolha útil, e a do começo é útil (decide o duelo); ela só não é
  nova.

## 9. R2 de novo: a chave desligada é o jogo de hoje

`scripts/bichinho_v2_igual.py` com a base do branch (`927f072`, antes desta rodada) contra o branch, na mesma cópia do banco e
no mesmo instante: 9 bichinhos, 0 campos diferentes, nenhum campo novo, 13 de 13 lutas iguais.

## 10. Um achado para o X1: `state["skill"]` já existe

`petskills.chosen` lê a habilidade escolhida em `state["skill"]`, mas esse campo já é o do treino (`pet._fresh`: o quanto ele
domina cada força, um dicionário). Hoje não quebra (o dicionário não está no cardápio, então vale a primeira habilidade), mas a
ação que deixar escolher a habilidade, se gravar ali, **apaga o treino do bichinho**. A recomendação para o X1: guardar a escolha
em `state["ability"]` (e trocar o `chosen` e a régua `scripts/bichinho_equilibrio.py`, que hoje escreve em `st["skill"]`).

## 11. O que o dono decide

1. **A trava do grau III vale também para quem já tem a árvore?** (a) **Sim (recomendo, e é o que está no código):** a mesma regra
   para todos; corta 22 graus em 3 contas de cima, devolve os pontos e o refazer grátis deixa refazer tudo; 8 escolhas únicas
   esperam até elas completarem outro talento (os pontos que voltam bastam). (b) Não: a árvore de hoje fica como está e a trava só
   vale para a compra nova. Os híbridos de hoje (o Vigor V, a Casca V no arcano e no golpe) entram na v2, que é o que a trava
   existe para impedir, e só para quem chegou antes. Trocar é uma linha (`pettalents.LOCK_ON_CONVERT`).
2. **O refazer da troca:** o código faz a conversão automática (ninguém fica com a árvore vazia na defesa até abrir a página) e dá
   **um refazer grátis** a quem tinha investido. Se o "refazer automático" da decisão de 15/12 era zerar a árvore de todos, a
   diferença é essa: zerar deixa quem não abre a página lutando sem talento. Recomendo como está.
3. **A arena e o sucessor (A7, não bloqueia a v2):** a arena junta o sucessor de conta veterana com o iniciante e o adulto sem
   separar por nível nem item, e quem perde por diferença de poder aprende para trás. A v2 não piora isso. Recomendo decidir junto
   com o N2 (o refactory da rede: não aprender para trás quando a derrota é de poder), sem regra nova na arena agora.
