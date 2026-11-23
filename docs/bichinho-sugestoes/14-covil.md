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
