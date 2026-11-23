# O covil: a sugestão #14 (23/11/2026)

## 1. O resumo

A sugestão: "No covil, quando clica em batalhar, ele nem aparece no mapa atual, a menos que esteja sendo muito rápido
porque ele está muito fraco; não está uma batalha legal. E o limite de 10 covis dá para solar muito fácil, não está bem
dimensionado."

A pessoa viu certo, e a medida mostra três problemas, um embaixo do outro:

1. **Um defeito: o chefão para fora do alcance.** No covil, o chefão para do outro lado do meio, a 12,65 do posto de quem
   luta sozinho. Quem tem alcance menor que isso nunca acerta um golpe nele: o bichinho de nível 44 perde até o grau I sem
   a mecânica da semana, e só vence esta semana porque as curandeiras chegam perto e o poder em área pega o chefão de
   raspão. A regra escrita (`petlair`: "o chefão colado nele") não é a que roda.
2. **A luta é de um golpe.** Quem alcança derruba o chefão em 0,2 s em qualquer grau, do I ao X. É por isso que ele "nem
   aparece": a luta acaba no primeiro quadro. O X equivale ao nível 650 da defesa, e os bichinhos ativos vencem o
   equivalente aos níveis 950, 1.150 e 2.800.
3. **A página não desenha a luta.** O servidor simula a rodada inteira (`fight(record=True)`), mas devolve só a frase do
   resultado.

**A recomendação:** consertar o lugar do chefão (degrau 1, um número: o caminho em que ele para), abrir os graus além do X
(degrau 4, a proposta de `docs/bichinho-chefoes.md`, que espera o dono desde 18/11) e desenhar a luta no campo que a defesa
já tem (degrau 3, com o `bichinho-arte`). Nada novo: o mesmo covil, com mais graus e com a luta à vista.

## 2. O que existe hoje, com números

O covil (`petlair`): doze chefões, um por lugar; graus de I a X, cada um com a força de um nível da defesa (o I, do 20; o
X, do 650); 3 tentativas por dia em cada chefão, 20 de energia cada; o prêmio grande na primeira vitória da semana em
cada grau (o item do grau, pó, a pedra às vezes, a relíquia às vezes, fragmentos, moedas e experiência); depois, só
fragmentos.

**O uso** (banco de 23/11, só leitura): três contas jogam o covil. Uma tem o X nos doze chefões, outra em três, e a
terceira chegou ao VI.

**A luta de verdade** (`scripts/bichinho_covil.py`, no Pico, sozinho, com as mecânicas desta semana, Curandeiro e
Furioso, e sem nenhuma):

| Bichinho | Nível | Alcance | Onde o chefão para | Mecânicas | I | V | X | Vence até (nível equivalente) |
|---|---|---|---|---|---|---|---|---|
| #12 | 229 | 39,1 | hoje (a 12,65) | qualquer | 0,2 s | 0,2 s | 0,2 s | 2.800 |
| #72 | 166 | 55,3 | hoje | qualquer | 0,2 s | 0,2 s | 0,2 s | 1.150 |
| #105 | 44 | 12,5 | hoje | as da semana | 53,4 s (o poder, de raspão) | 53,4 s | 53,4 s | 950 |
| #105 | 44 | 12,5 | hoje | nenhuma | **perde** (só os espinhos machucam) | perde | perde | 0 |
| #105 | 44 | 12,5 | **do lado do time** (a 4,11) | qualquer | 0,2 s | 0,2 s | 0,2 s | 950 |

- **O defeito:** o resultado do #105 não depende do grau (o mesmo 53,4 s no I e no X) nem da força. Depende só de a
  mecânica da semana trazer alguém para perto. O alcance vem da destreza (9 + destreza ÷ 45, vezes o item), então hoje
  a destreza decide se o bichinho luta no covil, e o dano não decide nada.
- **O degrau entre os graus:** o golpe do #105 tira 6,7 × 10³² e o chefão do X tem 1,8 × 10²³ de vida. Sobra força de
  um bilhão de vezes. Como a vida cresce 7,5% por nível, um bilhão de vezes são uns 290 níveis da defesa. O covil ficou
  uns 300 a 2.000 níveis atrás de quem joga.
- **A janela da luta de verdade:** entre um golpe (0,2 s) e os 90 s inteiros (uns 115 golpes) cabem uns 70 níveis da
  defesa. Com graus de 100 em 100 níveis, só o grau da beira de cada um é uma luta de verdade; os de baixo caem num golpe.
  Isso é da escada exponencial (o muro anda no logaritmo da força), e é o jeito do gênero: a luta boa é sempre a do
  próximo grau.

## 3. O que os jogos do gênero ensinam

- **A escada sem fim:** as Fendas Maiores do Diablo III e o Poço do Diablo IV dão ao fim do jogo uma escada que não acaba,
  e o desafio é sempre o grau seguinte ([Maxroll, o Poço](https://maxroll.gg/d4/resources/pit-guide);
  [Maxroll, as Fendas Maiores](https://maxroll.gg/d3/resources/greater-rift-explained)).
- **O chefão precisa ser visto:** o chefão que morre antes de ser visto não é um chefão. No Diablo, o guardião vem com a
  barra de vida e as fases; aqui, o campo da defesa já desenha o chefão grande, a vida e os golpes, e a arena e o
  treinador já reprisam lutas no campo.

## 4. A escada

1. **Ajustar um número (o defeito):** o caminho em que o chefão para passa a ser o que chega mais perto do primeiro posto
   (de 4 para 10, a 4,11 do bichinho), e as curandeiras vêm dos caminhos ao lado dele. É o que a regra escrita já dizia.
2. **Ligar:** nada a ligar.
3. **Recontextualizar (a luta à vista):** a reprise da defesa (`petDefenseDraw`), que a arena e o treinador já usam, passa
   a mostrar a luta do covil. A rodada já vem pronta do servidor.
4. **Estender (os graus):** os graus continuam depois do X, como em `docs/bichinho-chefoes.md`.
5. **Criar:** nada.

## 5. As opções para o "fácil demais"

O conserto do lugar do chefão e a luta desenhada entram em qualquer opção.

| | A. Os graus além do X (recomendo) | B. Esticar os dez graus | C. O grau segue o bichinho |
|---|---|---|---|
| O que é | do XI em diante, cada grau 100 níveis acima (o XI no 750, o XX no 1.650), sem fim; o prêmio cresce, o pó para no X, um cristal de memória no grau mais alto da semana | os mesmos dez graus, espalhados até o 3.000 (só o número de `LEVELS`) | o chefão tem a força do muro de quem luta |
| Degrau | 4 | 1 | 4 |
| O #105 (nível 44) | chega ao XIII | chega ao VI ou VII | sempre uma luta parelha |
| O #12 (nível 229) | chega ao XXXII | chega ao X, e o teto volta a ser alcançado em semanas | sempre parelha |
| Quem começa (nível 30 a 40) | o I a V, como hoje | perde os graus baixos (o I sobe) | parelha |
| Risco | o cristal (até 12 por semana) e as 4 estrelas da relíquia, que a proposta já mede | o teto volta, e o começo fica sem graus | é a liga nivelada que o dono recusou: o esforço do farm some |

**Quanto dura a escada de A para o mais forte** (o #12, nível 231, com os itens de hoje): ele vence até o nível 2.800 em
todos os doze covis, com ou sem as mecânicas da semana, e perde no 2.850. Com um grau a cada 100 níveis, vence até o XXXI
e perde no XXXII: são 21 graus além do X. Como cada grau abre o seguinte e são 3 tentativas por dia, um covil leva uma
semana; os doze juntos pedem 252 tentativas (5.040 de energia), umas três a quatro semanas sem o guaraná. Nesse tempo ele
sobe de nível e troca de item, então a beira anda junto: a escada não acaba, só fica mais lenta.

**Por que A:** é a única em que todo mundo tem um grau de beira com luta de verdade, e ela não acaba. B volta ao problema em
semanas (o teto do item sobe 12 níveis da defesa por nível do bichinho). C bate na trava "sem liga nivelada".

## 6. Os pontos sensíveis (o conserto e A)

| Ponto | O efeito |
|---|---|
| A economia | o conserto: quem não alcançava passa a vencer os graus que já tinha força para vencer; são uns 20 de pó a mais por grau novo, uma vez por semana. A: o pó para no X, e entram até 12 cristais por semana (a proposta mede) |
| A energia | nada: 20 por tentativa, 3 por dia, como hoje |
| O começo, o meio e o fim | o conserto vale para todos (quem tem pouca destreza era quem não acertava); A é do fim |
| A progressão | o covil volta a acompanhar o muro: o item do grau XI em diante nasce no nível dele, até o teto |
| A defesa | nada: o caminho é só o do covil (a defesa e o chefão de evento ficam como estão) |
| Os chefões | o covil ganha a escada; o de evento e o da defesa ficam como estão |
| A arena | a relíquia de 4 estrelas pesa na arena: mede-se com a bateria antes de abrir |
| As builds | o conserto tira a vantagem escondida da destreza no covil; o golpe e o poder voltam a decidir |
| O tempo trabalhando | nada: o covil é ativo, com 3 tentativas por dia |
| A personalidade e o social | o amigo acordado no lugar continua entrando na luta |
| Quem já joga | nada a converter: o melhor grau de cada um fica, e o XI abre para quem tem o X |
| A complexidade | nenhuma peça nova |

## 7. O que muda para quem joga

- **Com o conserto:** o chefão do covil chega colado no bichinho, e todo bichinho bate nele. Quem perdia sem saber por quê
  passa a vencer os graus que a força dele já vencia.
- **Com a luta desenhada:** ao batalhar, a luta aparece no campo, com o chefão, a vida dele caindo, as curandeiras e a
  fúria. Quem vence num golpe vê o golpe.
- **Com A:** depois do X vem o XI, e assim sem fim. O próximo grau é sempre uma luta de verdade, e o prêmio cresce com ele.

## 8. As etapas (cada uma num commit)

1. **O chefão colado no time:** o caminho do chefão e das curandeiras em `petlair.setup`; o teste em `tests/test_pet.py`
   (um bichinho de alcance curto acerta o chefão do covil sozinho); a régua antes e depois (`scripts/bichinho_covil.py`).
2. **A luta desenhada (opcional):** a rota do covil devolve a rodada (`replay`), e a página a reprisa no campo antes de mostrar o
   resultado. A parte visual vai ao `bichinho-arte`: mostrar o chefão grande colado no time, a barra de vida dele, o
   golpe que derruba, as curandeiras chegando e o Furioso acendendo aos 45 s, porque hoje a pessoa não vê por que venceu
   nem por que perdeu.
3. **Os graus além do X** (se o dono aprovar), com as etapas de `docs/bichinho-chefoes.md`.

## 9. Os riscos

- **O conserto deixa o covil mais fácil antes de A entrar.** Quem não acertava passa a vencer até o X na hora. Por isso o
  conserto e A andam juntos, ou A logo depois.
- **A luta de 0,2 s continua nos graus de baixo:** é da escada exponencial. A luta boa é a do grau da beira, e a página
  aponta para ele.
- **Conferir uma semana depois:** os graus vencidos por conta, o pó do covil (`scripts/bichinho_fluxo.py --res po`) e os
  cristais.

## 10. O que o dono decide, e a resposta para a caixa

1. **O conserto do lugar do chefão:** é defeito, a regra escrita já dizia "colado". Faço junto com A ou já?
2. **A, B ou C** para o "fácil demais" (recomendo A), e as duas perguntas que a proposta de 18/11 já fazia: o cristal (1
   por chefão por semana, ou mais raro) e as 4 estrelas da relíquia do XV em diante.
3. **A luta desenhada:** vai ao `bichinho-arte`.

**Rascunho, com A aprovado:** "Vamos fazer! Você tinha razão nas duas coisas. O chefão ficava longe demais, e quem tinha
pouco alcance nem conseguia bater nele; os fortes o derrubavam num golpe, por isso ele nem aparecia. Agora ele chega colado
no time, a luta aparece no campo, e o covil passa do X sem fim, com o prêmio crescendo. Obrigado pela ideia!"

## 11. A conversa com o dono (23/11/2026)

O dono aprovou os graus sem fim ("duas semanas não é tanto, daria pra pôr níveis sem fim") e trouxe duas ideias dele: a
relíquia mais cara de subir até a 5ª estrela e um chefão especial, invocado com as doze relíquias na 5ª estrela.

### A luta "igual à do chefão de evento"

| Se "igual" quer dizer | A consequência |
|---|---|
| **Aparecer no campo, como o de evento** | É a reprise da defesa (`petDefenseDraw`) mostrando a rodada que o covil já grava (`fight(record=True)` devolve as mesmas `tracks` e `shots` da defesa). O degrau é o 3, sem arte nova: o chefão grande e a vida dele já se desenham. O custo: o resultado sai depois da reprise (até 90 s), a defesa da tela pausa durante ela e, se o de evento estiver no lugar, os dois chefões grandes aparecem juntos. |
| **Funcionar como o de evento** (uma vida só para todo mundo, de tempo em tempo, a vida pela força de quem joga) | O covil deixa de ser a escada de cada um: a vida pela força é a liga nivelada que o dono recusou, e o jogo fica com dois chefões de evento iguais (a família dos chefões cresce em vez de diminuir). Não recomendo. |

### A relíquia mais cara (a medida)

- **Hoje:** a próxima estrela custa 50 × as estrelas que ela tem (50, 100, 150, 200: 500 de 1 a 5; 350 para a que já
  nasce com 3, do VIII em diante).
- **No banco (23/11, só leitura), uma semana depois de o covil abrir:** a conta mais ativa tem 9 relíquias, todas com 5
  estrelas, e ainda guarda 1.245 fragmentos sem uso; outra tem uma com 5 e uma com 3, e guarda 930. A entrada da mais ativa
  foi perto de 4.400 fragmentos na semana (uns 370 por chefão). A estrela é um ralo que acabou em dias.
- **Com os graus sem fim, a entrada cresce sozinha:** o prêmio da 1ª vitória dá 2 × o grau, e a repetição dá o grau (no
  XXXI, 62 e 31). Por isso o fragmento para no valor do X (20 e 10) do XI em diante, senão o custo novo cai de novo.

| Regra | 1★ → 5★ | 3★ → 5★ | A conta mais ativa, uma relíquia | As doze |
|---|---|---|---|---|
| Hoje (50 × estrelas) | 500 | 350 | dias | ~1 semana |
| **300 × estrelas (recomendo)** | 3.000 | 2.100 | ~6 semanas | ~2 meses de todas juntas |
| Dobrando (100, 300, 900, 2.700) | 4.000 | 3.600 | ~10 semanas | ~3 meses |

Quem já tem a 5ª estrela: mudar a regra de quem já joga pede decidir a conversão. O mais simples é manter as estrelas
(foram ganhas na regra de antes); a conta mais ativa chega com elas ao primeiro chamado do chefão novo, e o chamado as
consome.

### O chefão especial (a ideia do dono)

- **A escada:** é o degrau 4, estender o covil: a 13ª luta do covil (`petlair.fight`), com o time, as mecânicas e a
  reprise de lá. O que ela tem de novo é o custo de entrada (as doze relíquias na 5ª estrela) e as fases.
- **A identidade parte do que existe:** as relíquias são pedaços dos doze chefões, e as Ruínas antigas são o lugar das
  cartas de pedra que acordavam ("entalhada com cuidado, a carta acordava e o bicho saía dela"). As doze relíquias postas
  no portal acordam a carta grande da verga: a criatura mais antiga do vale, entalhada antes de todos os chefões. O nome e
  o desenho são do dono e do `bichinho-arte`; a lore vai para `docs/bichinho-lore/chefoes/`.
- **O que ele tem de diferente de tudo:** ele não tem um elemento. A cada fase, ele veste o elemento e a habilidade de um
  dos chefões que as relíquias acordaram (os `skill` de `petdefense.BOSSES`), então nenhuma build e nenhum elemento vence
  sozinho: o time precisa cobrir a roda. Isso puxa os conjuntos fechados de lugares diferentes, e não uma build dominante.
- **A força:** calibrada pela régua, não no olho. Ela fica num grau em que o time mais forte de hoje perde e o mesmo time
  com quase tudo lendário, os conjuntos fechados e o teto do item vence perto dos 90 s. Hoje o mais forte (nível 231, 2
  lendários e 4 épicos) vence sozinho até o equivalente ao nível 2.800.
- **O ralo:** o chamado consome as relíquias. Com a estrela a 300, refazer as doze leva uns dois meses de fragmentos para
  a conta mais ativa. É o ritmo de um chefão de fim de jogo, e os 1.245 fragmentos parados viram uso.
- **O prêmio:** veja as opções abaixo.

| | Consumir a relíquia inteira | Consumir só as estrelas (ela volta a 1★) |
|---|---|---|
| O ralo | os fragmentos, e também a sorte da queda (25% no X por semana) | só os fragmentos (12 × 3.000) |
| Quem invoca | fica sem o efeito das relíquias até elas caírem de novo | fica com o efeito mais fraco, e sobe de novo |
| O tempo até o próximo chamado | 2 a 4 meses, conforme a sorte | uns 2 meses, previsível |

| O prêmio único (opções) | O que reaproveita | O risco |
|---|---|---|
| **O ovo da carta de pedra (recomendo):** uma espécie que só nasce dele (o Monstrodex ganha a 64ª) | o ovo selvagem das expedições, o Monstrodex, o gacha | nenhum na força: o bichinho novo começa do 1 |
| Um lendário único exclusivo (`petunique`) | o catálogo dos únicos | é força pura: pesa na arena e precisa da bateria |
| O visual, o título e o marco no feed | `petlook`, `feed` | é pouco sozinho; bom junto com o ovo |

O resto do prêmio é o "coisas boas" que já existe: o lendário do nível do teto, cristal de memória, pó e pedra.

### O que o dono decide

1. Como a luta do covil fica "igual à de evento": só aparecendo no campo (recomendo), ou não.
2. O custo da estrela (recomendo 300 × as estrelas) e se as estrelas de quem já tem ficam.
3. No chefão especial: consumir a relíquia inteira ou só as estrelas; o prêmio único (recomendo o ovo, com o visual e o
   título); se o time é o de hoje (o seu e os amigos acordados no lugar) ou também os moradores do rancho.

## 12. As decisões do dono (23/11/2026) e o desenho que sai delas

1. **A luta do covil vira a do chefão de evento** ("não quero outra mecânica pra mesma coisa"). E o grau I precisa ser
   mais difícil.
2. **A estrela a 300 × as estrelas: feita.** As estrelas de quem já tinha ficaram.
3. **O chefão das doze relíquias consome as relíquias inteiras.**
4. **O prêmio dele:** a chance de uma relíquia lendária, mais forte, que só cai dele (três, uma por build), com
   fragmentos próprios; o ovo com o bichinho lendário garantido; uns 10 cristais de memória.

### O covil como o chefão de evento (a família dos chefões diminui)

Um chefão só, com dois jeitos de chegar. O de tempo em tempo continua igual (a cada 6 h, num lugar sorteado, com a vida
pela força de quem joga). O do covil é o mesmo chefão, **chamado** pela pessoa no lugar dela, num grau:

| | O de evento (hoje) | O do covil (proposta) |
|---|---|---|
| Quem chama | o relógio, a cada 6 h | a pessoa, no lugar onde o bichinho está: 20 de energia, 3 chamados por dia em cada chefão |
| Onde luta | no campo da defesa, de longe, nas rodadas (100 s cada) | igual: aparece grande no campo, com a vida, as fases e a habilidade dele |
| Quem bate | todo mundo que está no lugar: o combo inteiro, o golpe e o poder a 15% (`SOLO_K`) | igual: quem está no lugar (os amigos acordados) entra na luta |
| A vida | 40 rodadas do maior dano recente (segue a força de quem joga) | **fixa pelo grau** (não segue ninguém: a trava "sem liga nivelada" fica) |
| Quanto fica | 3 horas | 1 hora (36 rodadas); se não cair, vai embora, e o chamado foi gasto |
| O prêmio | pela parte do dano: moedas, bolo, cápsula, pedra, fragmentos, visual | quem chamou: o prêmio do grau (a 1ª vitória da semana); quem ajudou: o do evento, pela parte do dano |

- **O que sai:** a luta de 90 s no meio (`petlair.fight`) e a página da frase. O covil passa a usar o `petdefense` do
  evento (`event_for`, `_boss_hit`, `collect_boss`) e o desenho que já existe. **As mecânicas da semana** viram as do
  chefão: ou entram no de evento também (uma regra só para os dois), ou saem (o chefão já tem a habilidade e as fases).
  Recomendo que entrem nos dois.
- **A consequência para quem joga:** o covil fica idle, como o resto. Chama, vê o chefão chegar no campo e volta depois;
  quem tem amigos no lugar derruba mais depressa (o combo inteiro), e quem está sozinho bate a 15%. A luta de um golpe
  some: a vida é medida em rodadas.
- **O banco:** o chefão chamado é uma linha em `pet_bosses` com a conta e o grau (o esquema muda; backup antes).

### O grau I mais difícil (a medida)

Os graus de hoje (do nível 20 ao 650) ficaram abaixo do muro de todo mundo. O recorde da defesa dos bichinhos ativos vai
de 171 (o #90, nível 82) a 1.688 (o #12), e o muro do #12 pela régua é 2.857. Nenhum bichinho ativo tem o grau I como
desafio.

A proposta: a vida do grau T é a de **18 rodadas** (meia hora, metade da estada) do dano de um bichinho sozinho que segura
o muro no nível do grau, e os graus vão de 100 em 100 a partir do 200 (o I no 200, o X no 1.100, sem fim). Com isso:

| Bichinho (recorde) | Grau da beira hoje (I = 20, X = 650) | Com I = 200, de 100 em 100 |
|---|---|---|
| #90 (171) | passa do X | o I é a luta dele |
| #105 (1.054) | passa do X | perto do IX |
| #13, #100, #72 (1.172 a 1.228) | passa do X | perto do X |
| #12 (muro 2.857) | passa do X | perto do XXVII |

Quem já tem graus vencidos guarda o mesmo nível: o grau dele é convertido para o grau novo que tem o nível equivalente
mais alto abaixo (o X de hoje, nível 650, vira o V).

### O chefão das doze relíquias

- **A luta:** a mesma do covil (o chefão chamado, no campo, coletivo), com três fases (as do evento: inteiro, furioso,
  ferido), cada uma com o elemento e a habilidade de um dos doze chefões, sorteados no chamado. Ele fica 3 horas, como o
  de evento: é uma luta de time.
- **A entrada:** as doze relíquias na 5ª estrela, consumidas inteiras. Sem elas, o efeito delas some até caírem de novo
  (25% por semana no X): entre um chamado e outro, de 2 a 4 meses para a conta mais ativa.
- **A força:** a vida em que o time mais forte de hoje (o #12 e os amigos no lugar) não derruba nas 3 horas, e o mesmo
  time com quase tudo lendário, os conjuntos fechados e o item no teto derruba. Calibrada pela régua na etapa dele.
- **A lore** (a proposta; o nome é do dono e do `bichinho-arte`): as relíquias são pedaços dos doze chefões; postas no
  portal das Ruínas, acordam a carta grande da verga, a criatura mais antiga do vale, e ela desce até onde o bichinho está.
- **O prêmio (a decisão do dono):**

| Prêmio | Como | A medida |
|---|---|---|
| **A relíquia lendária** (chance) | três, uma por build, das partes da carta de pedra da lore: a moldura (tanque), a janela da arte (golpe) e a caixa do texto (arcano); só caem dele; no mesmo lugar da relíquia (um por bichinho), então ela troca a de chefão, não soma com ela | mais forte que a de chefão na 5ª estrela; a força passa pela bateria da arena antes de abrir |
| **Os fragmentos dela** | só dele, a cada vitória; sobem a lendária com a mesma regra da estrela | com um chamado a cada 2 a 4 meses, a dose por vitória decide quantas vitórias até a 5ª estrela (proponho umas quatro) |
| **O ovo lendário** | o ovo selvagem das expedições, com a raridade lendária garantida | o lendário no gacha das pipelines sai em no máximo 1,9% (com a sorte toda, numa pipeline grande): é a coisa mais rara do jogo, e aqui sai por esforço |
| **10 cristais de memória** | o recurso que já existe | 10 é quase um cubo de épico para lendário (12) ou três trocas de efeito (3 cada); a Ilha dá 5% por viagem. É uma dose boa para um prêmio de meses |
| O lendário do nível do teto, o pó e a pedra | o prêmio do grau | — |

### As etapas (cada uma num commit)

1. **A estrela a 300** (feita, 23/11/2026).
2. **O covil como o chefão de evento:** o chamado, a vida pelo grau (I no 200, de 100 em 100, sem fim, o fragmento parado
   no valor do X do XI em diante), a conversão dos graus vencidos, as mecânicas da semana nos dois, a página do covil
   mostrando o chefão no campo. A régua nova mede as 18 rodadas de cada grau.
3. **O chefão das doze relíquias:** a entrada, as fases, a vida calibrada, o prêmio, as três relíquias lendárias (com a
   bateria da arena), a lore e o desenho (`bichinho-arte`).

## 13. O que entrou (23/11/2026)

O dono: "Ainda acho que nível 1 estaria fácil demais, o último chefão pode ter imunidade de alguns minutos de um elemento
de cada fase (...) No restante pode seguir".

- **O covil chama o chefão de evento** (`petlair.summon`, `petdefense.called_at` e `present`): a luta de 90 s, a reprise
  dela e a régua antiga (`scripts/bichinho_chefoes.py`) saíram. O chefão chamado é uma linha de `pet_bosses` com a conta, o
  grau e a hora (esquema 63).
- **O grau I mais alto:** o I no nível 600 (a beira do bichinho equipado mais fraco), e o degrau é de 50 níveis, não de
  100. A medida mostrou o porquê: com 100, cada grau tinha 1.400 vezes a vida do anterior, e a beira caía em menos de uma
  rodada (o #12 derrubava o XXIII em 0,3 rodada e não chegava perto do XXIV). Com 50, são 37 vezes, e a beira de cada um
  é uma luta de verdade:

| Bichinho | Muro | Beira (sozinho, sem a mecânica da semana) | Rodadas na beira (de 36) |
|---|---|---|---|
| #12 (nível 231) | 2.857 | XLVI | 10 |
| #72 (nível 173) | 1.202 | XII | 3 |
| #105 (nível 50) | 1.048 | X | 18 |
| #90 (nível 83) | 590 | I | 14 |

  O mais forte leva umas duas semanas para subir cada covil (3 chamados por dia), como o dono aceitou.
- **A calibragem:** a vida do grau é 18 rodadas × 16 vidas de monstrinho do nível dele (`SIEGE_K`, a mediana dos
  bichinhos ativos foi 17,8: `scripts/bichinho_covil.py --calibrar`).
- **A mecânica da semana nos dois jeitos do chefão** (`petdefense.affix_k`): o Blindado e o Espelho tiram do golpe e do
  poder, o Curandeiro fecha um quarto de cada ferida, o Imune tira o combo de um elemento, e o Furioso faz o ataque de
  longe vir duas vezes mais depressa na segunda metade da estada.
- **Quem já jogava:** o melhor grau virou o grau novo do mesmo nível (o X de antes virou o II), e a semana recomeçou.
- **O chefão das doze relíquias** ganhou a ideia do dono: em cada fase (de 20 minutos), ele fica imune ao elemento daquela
  fase, e depois troca. Entra na etapa dele.

## 14. A Rainha das Doze: o que entrou (23/11/2026)

O dono: "Pode seguir". A regra, os números e a lore estão em `docs/decisoes.md` e em
`docs/bichinho-lore/chefoes/rainha-das-doze.md`. A medida da vida, nas formas e imunidades dela (9 formas de 20 minutos, 12
rodadas cada), com o #12 levado ao teto (item no nível 2.772, lendário, o conjunto do Vulcão fechado: muro 3.273):

| Time | Quanto da vida em três horas |
|---|---|
| O #12 de hoje, sozinho | 0,00% |
| Um #12 dos sonhos (raio), sozinho | 32% |
| Dois dos sonhos (raio e brasa) | 150% (cai perto de duas horas) |
| Três dos sonhos (raio, brasa e maré) | 228% |

O nome ficou Rainha das Doze, escolha do dono (o "Carta Primeira" foi recusado), com a lore da mãe dos doze chefões; a
arte única de cada forma vai ao `bichinho-arte`. As relíquias lendárias ficam dentro dos efeitos que as de chefão já
têm na 5ª estrela (a Escama junta a Presa do Mamute com o Núcleo do Golem; a Garra, o Véu da Sombra com o Ferrão; o Olho,
a Pluma do Grifo com a Boca do Devorador), então a arena não ganha um número novo: ganha a soma de duas no mesmo lugar.

**A bateria da arena** (`scripts/arena_balance.py reliquia --lutas 60`: nível 60, o arquétipo de cada estilo, itens 280
épicos; quanto a primeira vence):

| Lendária | contra a de chefão na 5ª | com 1★ | com 5★ | a de chefão contra nenhuma |
|---|---|---|---|---|
| Escama (tanque) | Núcleo do Golem | 72% | 85% | 45% (o Núcleo é fraco na arena) |
| Escama (tanque) | Presa do Mamute | 28% | 45% | 80% |
| Garra (golpe) | Véu da Sombra | 55% | 63% | 62% |
| Garra (golpe) | Ferrão do Escorpião | 48% | 55% | 70% |
| Olho (arcano) | Pluma do Grifo | 50% | 63% | 60% |
| Olho (arcano) | Boca do Devorador | 53% | 62% | 63% |

Na 5ª estrela, a lendária fica de 5 a 15 pontos acima da melhor de chefão do estilo, dentro da faixa de uma escolha (35 a
65%). A exceção é contra o Núcleo do Golem, que perde até para nenhuma relíquia na arena (45%): é ele que está fraco, não a
Escama. A Presa do Mamute segura a Escama (45%): a lendária de tanque não domina.

**As fases, pela regra do dono (23/11/2026):** a Rainha das Doze tem três fases pela vida (de terço em terço), cada uma na
forma de um chefão; nos primeiros 20 minutos de cada fase ela é imune ao elemento da forma, e depois fica sem imunidade
até perder mais um terço. Ela revida: derruba quem mais bate nela, que fica 10 segundos fora (o time que depende de um só
bichinho perde o ritmo). A relíquia lendária: 10% para quem chamou e 5% para cada um que ajudou. O dono pediu também um
nome melhor ("ele é tipo uma quimera com partes de vários chefões") e uma arte única para cada forma.

**O poder arcano no lugar do revide (o dono, 23/11/2026):** "ela não revida quem mais ataca, ela ataca em idle soltando poder
arcano do seu elemento (...) ele [o tanque] deveria puxar o agro com os talentos". A escada: o degrau 3, recontextualizar a
Provocação (o talento de tanque que já puxa os monstrinhos na sobrevivência) e a vida dos postos (a mesma da sobrevivência).
A medida (o #12 levado ao teto como golpe; o mesmo, treinado em vida e defesa, com os talentos de tanque e a Escama, como
tanque; quanto da vida dela o time tira em três horas, pela força do golpe arcano em mordidas de um monstrinho do nível dela):

| Golpe arcano | 2 de golpe | 2 de golpe + tanque | 3 de golpe | 3 de golpe + tanque |
|---|---|---|---|---|
| 17 | 78% | 123% | 166% | 201% |
| 30 | 45% | 113% | 131% | 188% |
| 45 | 36% | 98% | 93% | 162% |
| **70 (entrou, com a vida a 200 rodadas: os números abaixo já com ela)** | 27% | 116% | 86% | 188% |

Com 70, o tanque vale mais que um terceiro atacante, e o tanque só de talentos (57 mordidas de vida efetiva) não basta: cai
a cada golpe. O tanque de verdade é o treinado em vida e defesa (780).
