# A Arena e a Noite da Arena

A lore da Arena e do evento dela, no modelo de `docs/bichinho-lore/README.md`. No código: `pet.PLACES["arena"]`,
`petarena` (a luta), `pet.arena_round` (a Arena contínua) e `petnoite` (a Noite).

## O ponto inicial

| O quê | O que já existia |
|---|---|
| O lugar | a Arena do vale: a areia de dois lados (o vermelho e o azul) onde os bichinhos lutam sem parar |
| A regra | um ciclo a cada 3 minutos; quem cai volta em 10 s; nos últimos 20 s a areia fecha e o último em pé leva o bônus |
| Quem conhece | o Professor Apito lutou ali muitos anos, dos dois lados (`personagens/professor-apito.md`) |

## A identidade

O lugar do encontro de força: barulhento, justo e sem dono. De dia, quem está lá treina com os moradores do rancho; uma
noite por semana, a areia lota.

## A lore da Noite da Arena

Todo sábado, quando o sol se põe e os chefões do vale descansam entre uma visita e outra, a arquibancada enche. É a Noite
da Arena: o Professor Apito sai do campo, sobe no banco do juiz e apita o começo. Quem trouxer o seu melhor e ficar na
areia leva um baú do que a Arena juntou na semana. E o Professor guarda uma peça lendária para sortear no fim, entre todos
que lutaram: ele não dá prêmio ao mais forte, que já levou a glória, e sim a quem ficou até o apito final.

O 1º do placar é o campeão da Noite, e o Professor anota cada vitória num caderno que não sai do bolso do agasalho. Ao
campeão ele entrega a Trombeta do Desafiante: a corneta de chifre com que, nos tempos de lutador, ele desafiava os
chefões do vale. Quem a toca num lugar de defesa chama um deles para a luta, na hora, e o vale inteiro ouve e vem junto.

## A regra contada pela lore

| A regra (`petnoite`) | Na lore |
|---|---|
| sábado, das 20h às 22h, fora das janelas do chefão de evento | os chefões descansam entre uma visita e outra |
| a parte do placar paga as moedas e o pó | o baú do que a Arena juntou, mais cheio para quem brilhou |
| o lendário sorteado pelos ciclos lutados | o Professor premia quem ficou até o apito final |
| o aviso uma hora antes | o apito de chamada, que se ouve do vale |
| o campeão e a contagem (`CHAMP_KEY`) | o caderno do Professor |
| a Trombeta do Desafiante (`petsessions.horn`): um chefão de evento para todos, fora da agenda | a corneta com que ele desafiava os chefões; o vale ouve e vem |

## O desenho

Pede o `bichinho-arte`: a Arena à noite (a arquibancada cheia, as tochas) e o Professor Apito no banco do juiz enquanto a
Noite acontece. E a Trombeta do Desafiante (o ícone na sacola e no
botão de tocar): uma corneta de chifre, mais longa que os berrantes, com a boca larga e a fita do vermelho e do azul da
areia. Até lá, a Noite e a trombeta aparecem só pelo nome.

## As âncoras

- A luta da Noite é a da Arena de sempre: a Noite muda a hora e o prêmio, nunca a regra da luta.
- O lendário é da presença, não do 1º lugar.
