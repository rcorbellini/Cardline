# O Professor Apito, o treinador do campo

A lore e a identidade dele, para quem for mexer no desenho, no texto ou na regra. O modelo destes arquivos está em
`docs/bichinho-lore/README.md`, e a regra de fazer a identidade antes da arte, na bíblia (`docs/bichinho-arte.md`, seção
1, "A identidade vem antes do desenho"). No código: `petarena.coach` e `petarena.spar` (a regra), `pet.spar` (a ida ao
campo), `petCoach`, `PET_COACH` e `PET_FIGURES.treinador` (o desenho) e `openSpar` (a rodada na página).

## O ponto inicial (de onde ele nasceu, 19/11/2026)

| O quê | O que já existia |
|---|---|
| O pedido | o dono: "um personagem fake que é seu treinador, e ele vai te atacar ou receber os ataques" |
| O lugar | o Campo de treino: a terra batida, a arquibancada, o placar, as raias de giz e um canto por força (a pedra, a pista, a árvore das frutas, as placas, o muro do escudo, o laguinho), mais o boneco de palha |
| A regra | a rodada de 30 s da arena, num lutador que não usa a rede: no ataque, segura o saco; na defesa, bate e solta o poder |
| A família | quem atende na feira tem o nome do que usa no ofício: Dona Couve, Seu Alambique, Mestra Agulha, Mestre Bigorna |

O nome vem da família: o apito é o que ele usa no ofício, e "professor" é como se chama o técnico no futebol de várzea e
na escolinha.

## A identidade (quem ele é)

O professor do campo: paciente, exigente e justo. Quer ver o aluno melhorar e não liga de apanhar para isso. Nunca
luta para ganhar: luta no tamanho de quem treina com ele.

## A lore

O Professor Apito lutou muitos anos na arena, dos dois lados (o boné vermelho e o agasalho azul são as duas cores da
areia, os dois lados de toda luta). Nasceu sem elemento, e por isso nunca teve a vantagem da roda: tudo o que ganhou,
ganhou no treino. Quando parou, foi morar no campo, ao lado do boneco de palha, e virou o professor de quem chega.

Ele tem um costume: luta sempre do tamanho do aluno. Olha o bichinho de cima a baixo e se ajusta à média das forças
dele, nem mais forte nem mais fraco. E não usa truque nenhum, nem talento, nem item: no treino, quem tem de aparecer é
o aluno.

Quando o bichinho quer ver o próprio golpe, o professor segura o saco de lona que ele mesmo costurou, com o alvo
vermelho no meio, e aguenta firme. Quando quer ver a própria defesa, o professor pega as bolas de treino de couro e
joga, uma atrás da outra, e de vez em quando solta a Estrela, o poder de quem não tem elemento. Ele conta tudo de
cabeça e diz no fim, de segundo em segundo.

Ele não cobra nada e não dá nada além do número: treinar com ele não cansa, não ensina a rede e não rende moeda. Quem
quer ficar mais forte vai para os cantos do campo; quem quer saber o quanto já está forte, vai até ele.

## A regra contada pela lore

| A regra (`petarena`) | Na lore | No desenho |
|---|---|---|
| em cada força, a média das forças do bichinho (`coach_stat`) | luta do tamanho do aluno | o tamanho do bichinho adulto |
| sem talentos, sem itens, sem elemento | sem truques; nasceu sem elemento | sem enfeite de elemento; o poder é a Estrela |
| no ataque, não bate, não anda e não cai (`still`, `passive`, `SPAR_HP`) | segura o saco e aguenta firme | o saco de lona com o alvo, que pisca quando leva o golpe |
| na defesa, bate e solta o poder, sem a rede (`puppet`) | joga as bolas de treino | as bolas vermelhas de couro com a costura (`PET_SHOT_FX.bola`) |
| a medida de segundo em segundo (`tally`) | conta tudo de cabeça | o painel de baixo da rodada |
| não gasta nem rende nada | não cobra e não dá nada além do número | — |
| a rodada é no campo (`pet.spar` leva ele até lá) | mora no campo, ao lado do boneco de palha | a cena do campo |

## De onde sai cada parte do desenho

| Da identidade | No desenho (`petCoach`) |
|---|---|
| o professor de esporte | o boné com a aba, o agasalho com a faixa branca na cintura, os tênis brancos |
| o apito, o nome dele | o apito amarelo no cordão branco, no peito |
| lutou dos dois lados da arena | o boné vermelho e o agasalho azul, as duas cores dos lados da arena (`PET_ARENA_COLORS`) |
| segura o saco no ataque | o saco de lona na frente, com as costuras e o alvo vermelho; recua um pixel e aperta os olhos quando leva o golpe |
| joga as bolas na defesa | uma bola na mão, que some quando ele joga; ele vai um pixel para a frente |

## As âncoras (o que não muda sem o dono)

- É o professor do campo, que luta do tamanho do aluno e sem truques.
- O nome Professor Apito, e o apito no peito.
- O boné vermelho e o agasalho azul.
- O saco com o alvo no ataque, e as bolas de treino na defesa.
- Não cobra nada e não dá nada além do número.
