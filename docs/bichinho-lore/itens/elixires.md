# Os três elixires do boticário (a bancada de Seu Alambique)

A identidade dos elixires lendários que o boticário vende, um de cada por semana por conta: o do avesso, o do molde e o do
esquecimento. O modelo está em `docs/bichinho-lore/README.md`. No código: `petshop.POTIONS`, `petshop.elixir` e
`petshop.elixirs` (a venda), `pet._avesso`, `pet.remold` e `pet._respec` (o gole), e o desenho em `PET_FOODS.elixir`,
`PET_FOODS.molde` e `PET_FOODS.esquecimento`, no `app.js`.

## O ponto inicial (14/12/2026)

| O quê | O que já existia |
|---|---|
| O Elixir do avesso | a sugestão #20 (24/11/2026): inverte o par de elementos do bichinho (a afinidade lidera, a natureza vai para segundo), e outro gole volta ao normal. No boticário de nível 6, um por semana por conta. Lendário desde 25/11/2026 (o dono: "Esse elixir do avesso precisa ficar com aspecto de lendário") |
| O desenho do avesso | o frasco redondo de gargalo comprido, com o laranja quente e o azul frio em redemoinho, um entrando no outro; a rolha e o anel em ouro e as três faíscas do lendário |
| O pedido do dono (14/12/2026) | dois elixires irmãos do avesso, 400 mil moedas cada, um por semana por conta: o do molde, que redistribui as forças investidas (o treino) entre as seis, e o do esquecimento, que refaz a árvore de talentos e as escolhas únicas. O do esquecimento toma o lugar do refazer de antes (o grátis e o pago) |
| Quem vende | Seu Alambique, o boticário da feira ("O que cura e o que dá pique"): quem atende tem o nome do que usa no ofício |

## A identidade

Os elixires são o que Seu Alambique destila no fundo da bancada, depois dos remédios: não curam nada, mudam quem bebe. Os
três mexem no que o bichinho já é, sem tirar nem dar: o avesso troca a ordem, o molde troca a forma, o esquecimento troca o
caminho. Por isso são lendários e saem um por semana: o alambique leva sete dias para pingar um frasco de cada.

- **O Elixir do avesso** é o par que troca de lugar: o quente e o frio no mesmo vidro, um entrando no outro.
- **O Elixir do molde** é a argila que muda de forma. O bichinho continua com o barro que juntou (o que treinou), mas a
  mão do boticário o aperta de novo, e o que estava na força vai para a vida, o que estava na vida vai para a destreza. O
  barro não aumenta nem some: muda de lugar, e cada força o aceita pelo talento dela (a de talento baixo rende menos).
- **O Elixir do esquecimento** é a névoa que leva o que se aprendeu. O bichinho bebe, a lembrança dos talentos sobe como
  vapor e some, e os pontos voltam limpos para aprender de novo. As escolhas únicas, que fecham as outras duas, abrem outra
  vez. O que ele viveu (o nível, as forças, o vínculo) fica: só o que aprendeu na árvore evapora.

## A regra contada pela lore

- **Por que um por semana:** é o tempo do alambique. O limite é da conta, não do bichinho, porque é a bancada que pinga,
  não o bichinho que pede.
- **Por que o molde não cria força:** argila apertada não ganha barro. O que o bichinho trouxe ao nascer e o que os níveis
  deram é a forma de dentro e não se mexe; só o investido muda de lugar, e entra pela taxa da força de destino, como o
  treino entrava.
- **Por que o molde usa a natureza, e não o par invertido:** o barro é do bichinho, não do gole de antes. Beber o do
  avesso primeiro não deixa o molde render mais.
- **Por que o esquecimento devolve as escolhas únicas:** a escolha fecha as outras duas porque o bichinho só se lembra de
  um caminho. Esquecendo, as três estão de novo na frente dele.

## De onde sai cada parte do desenho

| Traço | Peça visual |
|---|---|
| Os três são da mesma bancada e lendários | a rolha e o anel do gargalo em ouro (a rampa do lendário, `#fff2b0`, `#f6c64a`, `#c0801a`), as três faíscas brancas (`rare: 3`), o brilho dourado no gole (`tier: 'lendaria'`) e o frasco inteiro tomado na cena (`sip: 1`) |
| Cada um se lê sem a cor | a silhueta: o avesso é redondo de gargalo comprido; o molde é a cabaça com a cintura apertada; o esquecimento é o vidro estreito e alto, de lados retos |
| O avesso: o par que troca de lugar | o laranja e o azul em S, um entrando no outro (cores fixas, nunca as do par do bichinho) |
| O molde: a argila apertada | o vidro em duas bolhas, a de cima menor, com a cintura de quatro pixels, como o barro que a mão aperta no meio; dentro, o barro cor de terracota, com a luz de cima e da esquerda e a sombra à direita |
| O esquecimento: a névoa que sobe e some | o lilás desbotado do cristal de memória no fundo (a lembrança que vai embora) e, por cima, a névoa em pontilhado que fica mais rala até a rolha; o terço de cima é só vidro |

## As âncoras

- Os três dividem a rolha e o anel de ouro e as três faíscas: é o que diz que são da mesma bancada e lendários.
- Cada elixir novo ganha outra silhueta de frasco, não outro jeito de desenhar.
- As cores são do elixir, nunca as do elemento do bichinho (o elemento é palavra fora da cena).
- O molde é de barro (terracota); o esquecimento é de névoa (lilás que desbota). Nenhum dos dois leva o laranja e o azul do avesso.
