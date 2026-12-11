# A Chocadeira, onde os ovos do vale nascem

A lore e a identidade da chocadeira do rancho, para quem for mexer no desenho, no texto ou na regra. O modelo está em
`docs/bichinho-lore/README.md`. No código: `pet_eggs` e as rotas `/api/pet/eggs` (o servidor), `PET_DECOR_ART.chocadeira`,
`petHatchCv` (a figura da cena e do painel), `petHatchery` (a lista dos ovos) e `petHatchShow` (a abertura de todo
nascimento: o ovo da chocadeira, a pipeline e a fusão), no `app.js`.

## O ponto inicial (03/12/2026)

| O quê | O que já existia |
|---|---|
| O pedido do dono | "O ovo de recompensa precisa ser um ovo, e ele precisa ser aberto, não pode vir o bichinho se não acaba a experiência de abrir e ver o que veio, precisa mudar isso lá no rancho pra ter uma chocadeira e usar ela pra abrir, algo parecido mas melhorado do giro de lá, e todos bichos precisam nascer dessa forma" |
| Os ovos de prêmio | o da Reunião dos Filhos (pela presença nas quedas), o do covil (pelo grau), o da Rainha das Doze (lendário) e o ovo selvagem da expedição. Antes, eles nasciam na hora e já iam para a reserva com a raridade escrita no baú ("Ovo raro: Kati, na reserva") |
| O giro do rancho | a máquina de cápsulas (`petMachineCv`): o globo de vidro com as cápsulas, a base vermelha e a manivela de ouro; a cápsula cai, quica e abre no clarão da cor da raridade |
| A tela de chocar | a revelação da pipeline (`petReveal`): o ovo balança três vezes, racha e o clarão mostra a raridade |
| O rancho | "a clareira onde a mata deixou de fechar, e onde o ovo foi achado" (`lugares/rancho.md`) |

## A identidade

O calor de casa. A chocadeira é o único lugar do vale em que um ovo fica quieto e seguro: a redoma de vidro, o ninho de
palha, a lamparina embaixo e a manivela que vira os ovos. É feita à mão, de coisa usada, como tudo no rancho, e espera a
pessoa: nada nasce sozinho, alguém tem de girar a manivela.

## A lore

Quem fez a máquina de cápsulas da praça fez também a chocadeira, com o que sobrou: o globo de vidro rachado virou a
redoma, a caixa da base virou o armário da lamparina, e a manivela, que lá sorteava, aqui vira os ovos, como se faz com
todo ovo que se quer chocar. Ela ficou no rancho porque foi lá que o primeiro ovo foi achado.

Todo ovo que chega ao vale vem parar nela: o presente da Rainha para quem guardou o sono dela, o ovo que o filho deixa no
covil, o ovo selvagem que um morador acha na trilha. Lá dentro, no calor, ninguém sabe o que ele é. Só quando a manivela
gira e a casca racha é que a luz de dentro conta: branca, verde, azul, roxa, ou o ouro do lendário, que sobe em feixe e
deixa o vale escuro em volta por um instante.

## A regra contada pela lore

| A regra | Na lore |
|---|---|
| O ovo de prêmio fica guardado (`pet_eggs`) até a pessoa abrir | o ovo espera no calor da lamparina |
| A raridade sorteada não vem na lista nem no baú; só na abertura. A que já está decidida (o ovo da Rainha, sempre lendário) e o piso do sorteio aparecem desde o baú | ninguém sabe o que tem dentro da casca, mas o ovo que a Rainha manda já vem dourado: o ouro dela não se esconde |
| A pessoa dá o nome depois de ver quem nasceu | quem gira a manivela é quem recebe ele |
| A pipeline e a fusão também nascem de um ovo, com a mesma abertura | todo bichinho do vale sai de uma casca |

## De onde sai cada parte do desenho (para o `bichinho-arte`)

| Da identidade | No desenho |
|---|---|
| a irmã da máquina de cápsulas | o mesmo vidro do globo (o azul claro na borda de cima e da esquerda, o escuro do outro lado, o reflexo em degraus) e a manivela de latão |
| o calor de casa | o armário de madeira com as cantoneiras de latão e a janelinha da lamparina, acesa (o fogo) quando tem ovo e apagada (o ferro) sem ovo; a luz quente no chão |
| o ovo espera | até três ovos pequenos (6×8, nas cores da casca de cada um) no ninho de palha; um deles mexe a cada 5 s |
| a manivela vira os ovos | na abertura, a manivela gira e o ovo balança no ninho enquanto a redoma sobe |
| a luz de dentro conta o que ele é | a rachadura cresce em quatro estágios e vaza a luz da raridade; o épico solta os raios; o lendário escurece em volta, sobe o feixe de ouro e fica em silêncio antes de estourar |
| quem gira recebe | o nome no fim, embaixo dele, com a casca aberta em duas metades no ninho |

## As âncoras

Não mudam sem o dono: o nome Chocadeira, o lugar no rancho (entre o feno e o poço), a redoma de vidro com o ninho de palha e
a lamparina, a manivela, a raridade escondida até a casca abrir e a abertura igual para todo nascimento.

## O que mudou

- **03/12/2026:** nasceu, com a abertura nova (`petHatchShow`) no lugar da revelação da pipeline.
- **11/12/2026:** o ovo lendário ganhou a casca de ouro (o dono: "se o ovo for lendário não tem distinção alguma de um ovo
  normal"), e a lista diz o que se sabe de cada ovo (lendário, ou o piso e a chance do lendário). A surpresa continua para
  o ovo de sorteio; a âncora "a raridade escondida até a casca abrir" vale para ele.
