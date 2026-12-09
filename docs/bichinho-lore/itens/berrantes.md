# Os três berrantes e o bilhete da encomenda (a forja de Mestre Bigorna)

A identidade dos itens que saem da forja do ferreiro e não são equipamento: os três berrantes e o bilhete da encomenda.
O modelo está em `docs/bichinho-lore/README.md`. No código: `petshop.HORNS` e `petshop.berrante` (o servidor),
`PET_ITEM_ART` e `petItemImg` (os berrantes), `petOrderCanvas` e `petOrderImg` (o bilhete), no `app.js`.

## O ponto inicial (07/12/2026)

| O quê | O que já existia |
|---|---|
| O Berrante | a sugestão #18 (24/11/2026): chama os bichinhos dos amigos de laço para o chefão do lugar. Lendário na loja, com o desenho do chifre de marfim e o bocal de ouro |
| O Berrante de reforço | chama até três amigos para passar de um muro na Defesa (`petcall.REINFORCE_ITEM`) |
| O Berrante de comando | escolhe o alvo de todo o grupo na Reunião dos Filhos |
| O pedido do dono | "Agora temos 3 berrantes mas os 3 iguais, coloca cada um de uma cor pra não confundir facilmente do jeito que tá hoje e coloca eles como lendários." e "Na encomenda do ferreiro, coloque alguma identidade visual." |
| A encomenda | o ferreiro do nível 3: uma peça por dia do tipo e do conjunto escolhidos (e da pedra, no 5). Na tela, só o texto e os seletores |

## A identidade

**Os berrantes** são o som que atravessa o vale: quem toca chama alguém de longe. Mestre Bigorna faz os três do mesmo
chifre curvo, e o que muda é para quem a chamada vai, por isso cada um tem a sua liga e o seu enfeite:

- **o Berrante de laço**, de marfim com o bocal de ouro: o primeiro, o chamado entre amigos para o chefão. Até 09/12/2026 era só
  "o Berrante"; o dono pediu o nome composto, como os outros, e o laço é o que ele chama;
- **o de reforço**, de ferro azulado com um aro de bronze cingindo o chifre: o som do portão do muro, de quem pede ajuda para segurar;
- **o de comando**, carmim com a borla de ouro pendurada: o de quem dá a ordem na Reunião, a cor do estandarte.

**O bilhete da encomenda** é o risco que o ferreiro faz antes de forjar: o papel creme, a peça a carvão, a pedra pedida já
na cor dela e o lacre de cera. É a peça que ainda não existe, por isso não tem material nem raridade: só o tipo e a pedra.

## A regra contada pela lore

Os três são lendários porque são poucos (uma cota por dia) e porque mudam a luta de mais gente que a sua. O bilhete muda
quando a pessoa troca o tipo ou a pedra: é o ferreiro riscando de novo enquanto ela decide.

## De onde sai cada parte do desenho

| Traço | Peça visual |
|---|---|
| O mesmo chifre nos três | as mesmas linhas de `PET_ITEM_ART`, só com a paleta e um detalhe trocados |
| Lendário | as três faíscas brancas, a linha `prar-lendario` e a pílula "Lendário" na loja |
| Ler sem depender da cor | o aro de bronze (reforço) e a borla de ouro (comando) mudam a forma |
| O risco do ferreiro | o desenho do tipo de `PET_GEAR_ART`, passado para os quatro tons de carvão; a pedra escolhida fica na cor dela, e também anotada na margem |
| O lacre | o disco de cera vermelha no canto dobrado |

## As âncoras

- O Berrante de laço continua o de marfim e ouro (o primeiro que o dono viu).
- Cada berrante é um chifre só, com a sua cor e o seu enfeite: um berrante novo ganha outra cor e outro enfeite, não outro desenho.
- O bilhete não mostra raridade nem material: a sorte sai na forja.
