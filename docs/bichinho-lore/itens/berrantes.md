# Os quatro berrantes e o bilhete da encomenda (a forja de Mestre Bigorna)

A identidade dos itens que saem da forja do ferreiro e não são equipamento: os quatro berrantes e o bilhete da encomenda.
O modelo está em `docs/bichinho-lore/README.md`. No código: `petshop.HORNS` e `petshop.berrante` (o servidor),
`PET_ITEM_ART` e `petItemImg` (os berrantes), `petOrderCanvas` e `petOrderImg` (o bilhete), no `app.js`.

## O ponto inicial (07/12/2026)

| O quê | O que já existia |
|---|---|
| O Berrante | a sugestão #18 (24/11/2026): chama os bichinhos dos amigos de laço para o chefão do lugar. Lendário na loja, com o desenho do chifre de marfim e o bocal de ouro |
| O Berrante de reforço | chama até três amigos para passar de um muro na Defesa (`petcall.REINFORCE_ITEM`) |
| O Berrante de comando | escolhe o alvo de todo o grupo na Reunião dos Filhos |
| O pedido do dono | "Agora temos 3 berrantes mas os 3 iguais, coloca cada um de uma cor pra não confundir facilmente do jeito que tá hoje e coloca eles como lendários." e "Na encomenda do ferreiro, coloque alguma identidade visual." |
| O Berrante do rancho (09/12/2026) | o pedido do dono: um berrante novo que leva até três moradores do rancho da própria conta para lutar no chefão. Abre no ferreiro nível 7, custa 300 mil moedas e sai um por semana. Lendário como os outros. Na mesma conversa, o antigo "Berrante" passou a se chamar Berrante de laço |
| A encomenda | o ferreiro do nível 3: uma peça por dia do tipo e do conjunto escolhidos (e da pedra, no 5). Na tela, só o texto e os seletores |

## A identidade

**Os berrantes** são o som que atravessa o vale: quem toca chama alguém de longe. Mestre Bigorna faz os quatro do mesmo
chifre curvo, e o que muda é para quem a chamada vai, por isso cada um tem a sua liga e o seu enfeite:

- **o Berrante de laço**, de marfim com o bocal de ouro: o primeiro, o chamado entre amigos para o chefão. Até 09/12/2026 era só
  "o Berrante"; o dono pediu o nome composto, como os outros, e o laço é o que ele chama;
- **o de reforço**, de ferro azulado com um aro de bronze cingindo o chifre: o som do portão do muro, de quem pede ajuda para segurar;
- **o de comando**, carmim com a borla de ouro pendurada: o de quem dá a ordem na Reunião, a cor do estandarte;
- **o do rancho**, de nogueira, com o bocal de ferro e a alça de palha trançada em arco por cima: o que fica pendurado
  no prego da porta de casa. Não chama ninguém de longe: chama os que moram com você. É feito da madeira e da palha do
  próprio rancho, sem ouro nem bronze, porque não é de mostrar.

**O bilhete da encomenda** é o risco que o ferreiro faz antes de forjar: o papel creme, a peça a carvão, a pedra pedida já
na cor dela e o lacre de cera. É a peça que ainda não existe, por isso não tem material nem raridade: só o tipo e a pedra.

## A regra contada pela lore

Os quatro são lendários porque são poucos e porque mudam a luta de mais gente que a sua. O do rancho é o mais caro e o
mais raro (um por semana, no ferreiro do nível 7): chamar os de casa para o chefão é tirar todo mundo do rancho de uma
vez, e Mestre Bigorna só tem tempo de trançar uma alça por semana. O bilhete muda
quando a pessoa troca o tipo ou a pedra: é o ferreiro riscando de novo enquanto ela decide.

## De onde sai cada parte do desenho

| Traço | Peça visual |
|---|---|
| O mesmo chifre nos quatro | as mesmas linhas de `PET_ITEM_ART`, só com a paleta e um detalhe trocados |
| Lendário | as três faíscas brancas, a linha `prar-lendario` e a pílula "Lendário" na loja |
| Ler sem depender da cor | o aro de bronze (reforço), a borla de ouro (comando) e a alça em arco (rancho) mudam a forma |
| A casa (rancho) | a nogueira no chifre, o ferro no bocal (o único sem ouro nem bronze) e a palha trançada da alça, em dois tons alternados, para ler no fundo claro e no escuro |
| O risco do ferreiro | o desenho do tipo de `PET_GEAR_ART`, passado para os quatro tons de carvão; a pedra escolhida fica na cor dela, e também anotada na margem |
| O lacre | o disco de cera vermelha no canto dobrado |

## As âncoras

- O Berrante de laço continua o de marfim e ouro (o primeiro que o dono viu).
- O do rancho é o único com algo por cima do chifre (a alça); o espaço de baixo à direita é da borla do de comando.
- Cada berrante é um chifre só, com a sua cor e o seu enfeite: um berrante novo ganha outra cor e outro enfeite, não outro desenho.
- O bilhete não mostra raridade nem material: a sorte sai na forja.
