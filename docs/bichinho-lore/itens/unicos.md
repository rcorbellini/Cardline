# Os únicos, os lendários com nome

A lore e a identidade de cada item único, para quem for mexer no desenho, no texto ou na regra. O modelo destes arquivos
está em `docs/bichinho-lore/README.md`, e a regra, na bíblia (`docs/bichinho-arte.md`, seção 1, "A identidade vem antes
do desenho"). Chave no código: `petunique.UNIQUES` (o nome, o tipo, o desenho, o elemento, o jeito, as cores, a frase e os
efeitos). O desenho é do `bichinho-arte`; a regra, do `bichinho-design`.

## O ponto inicial (o que eles já eram)

| O quê | Em 02/12/2026 |
|---|---|
| O que é | o lendário (a raridade mais alta, 0,15%) que cai vira um único do tipo dele, com nome, desenho, cores e efeito próprios, na força de lendário (vezes 1,5) |
| Quantos | 20: os 12 de 17/11/2026 e os 8 de 02/12/2026. Cada tipo tem os três jeitos (tanque, golpe e arcano); os óculos e as botas têm quatro |
| A origem | cada um sai de um lugar ou de um chefão do vale e da fronteira; o nome diz de onde veio |
| O efeito | o de sempre, o de cada contexto (a defesa, os chefões, a arena) e a ressonância no bichinho do mesmo elemento |
| As regras (desde 02/12/2026) | os 8 novos mudam o jeito de lutar, e não só o número (o dono: "itens que mudem a forma de jogar"): uma força que conta como outra, o crítico que atravessa, o poder que acerta crítico, o poder refletido, o poder de longe, o revide e a cura pelo poder |

## A identidade

Os únicos são pedaços do mundo que alguém carregou para casa: a coroa do rei que virou fumaça, a casca do escorpião,
o vidro do fundo do Abismo. Cada um guarda o jeito do lugar ou do bicho de onde saiu, e é isso que ele ensina a quem
veste. Por isso o único não é "o melhor item": é um jeito de lutar. Quem veste o Gorro da Geleira bate com a casca; quem
veste o Cachecol de Musgo luta de longe.

## Os de 17/11/2026

| Único | De onde vem | A frase |
|---|---|---|
| Punhos de Magma | o Vulcão | Forjados no fundo do Vulcão; ainda queimam quem toca. |
| Coroa das Cinzas | o Vulcão | A coroa de um rei que virou fumaça. |
| Monóculo do Fundo do Mar | a Praia | Quem olha por ele vê a próxima onda antes dela. |
| Capa do Kraken | o Kraken | Oito pontas, e cada uma segura alguma coisa. |
| Coração da Raiz Antiga | o Ent Ancião | Uma semente do primeiro Ent, que ainda bate. |
| Sandálias do Vento Verde | o Bosque | Quem calça não pisa: flutua um dedo acima da grama. |
| Grevas do Trovão | o Pico | Cada passo é um estalo, e o eco chega depois. |
| Olho da Tempestade | o Pico | No meio da tormenta, o silêncio que vê tudo. |
| Véu da Lua sem Nome | a Gruta | Tecido com a sombra de uma lua que ninguém viu nascer. |
| Medalha do Eclipse | a Gruta | Quando o sol some, ela brilha. |
| Elmo da Montanha | a Pedreira | Talhado de um pico inteiro; pesa como ele. |
| Braçadeiras do Golem | o Golem Colossal | Arrancadas do Golem Colossal; devolvem cada pancada. |

### O desenho dos de 17/11/2026 (02/12/2026)

O dono pediu, no mesmo dia dos oito novos: "Ajusta o visual dos lendários antigos pra ficarem no novo padrão". Até ali
eles eram o desenho genérico do tipo (12×12, nas cores do item). Agora cada um tem o ícone de 24×24 e o traço no corpo,
e o desenho sai do nome, do lugar de onde veio e da frase:

| Único | A ideia visual (o ícone) | O traço no corpo | Na cena |
|---|---|---|---|
| Punhos de Magma | a luva de crosta de basalto fechada no soco, com o magma aceso nas frestas e uma gota pingando (ainda queima) | a crosta escura em cima, o magma aceso embaixo e a gota que pinga a cada passo | |
| Coroa das Cinzas | a coroa queimada, de ouro escurecido, as pontas em brasa e a fumaça do rei subindo | o aro de ouro manchado de carvão e as três pontas em brasa, que tremem como fogo | |
| Monóculo do Fundo do Mar | a lente de madrepérola com a próxima onda enrolando dentro, a corrente de pérolas e a concha da Praia | a lente da onda num olho só, o aro claro e as pérolas caindo | |
| Capa do Kraken | a capa de capuz, com o fecho de pérola e a barra em pontas de tentáculo enroladas, com as ventosas | o fecho no pescoço, a capa dos dois lados e as pontas de tentáculo, que se mexem | |
| Coração da Raiz Antiga | a semente em coração com a casca do Ent, o miolo verde aceso numa fresta e o cordão de raiz | a semente no peito, com o miolo que bate (acende e apaga) | |
| Sandálias do Vento Verde | a sandália com as asas de folha no tornozelo, flutuando acima da grama, com o vento passando por baixo | o pé verde, a asinha de folha e o vento rente ao chão | o rastro `vento_verde`: o fio de vento e a folha que sobe |
| Grevas do Trovão | a greva de bronze de lado, com a crista de raio nas costas da perna e o estalo no pé | o pé de bronze, a caneleira e a faísca que pisca no passo | o rastro `trovao`: o estalo no passo e, depois, o eco |
| Olho da Tempestade | o olho calmo de ouro no meio das nuvens da tormenta, com os raios caindo | a nuvem por cima dos olhos e os olhos de ouro | |
| Véu da Lua sem Nome | o véu fino preso na lua escura (só a borda acesa: a lua que ninguém viu), com as estrelinhas tecidas | o véu no pescoço, com as estrelas, e a ponta longa caindo para trás | |
| Medalha do Eclipse | o disco escuro da lua cobrindo o sol, a coroa de luz em volta, numa fita em V | a medalha redonda: o miolo escuro e a luz em volta | |
| Elmo da Montanha | o elmo talhado de um pico: dois cumes com neve, as camadas da pedra, a fenda em T e o veio de cristal | o elmo de pedra clara com o pico e a neve no alto | |
| Braçadeiras do Golem | o bracelete de blocos do Golem Colossal, com a runa acesa em verde-água, as tachas, o musgo e a beira de baixo quebrada (arrancadas) | o bloco de pedra no antebraço, a runa e o espinho para fora (devolvem a pancada) | |

Os dois óculos de arcano (o Monóculo e o Olho) ficaram mais fortes em 02/12/2026, a pedido do dono: o poder deles sai
mais forte. É a única exceção a "um único nunca muda": só para fortalecer.

## Os de 02/12/2026, um de cada jeito em cada tipo

Os chefões e os lugares que ainda não tinham único. A ideia visual de cada um é o ponto de partida do `bichinho-arte`,
no estilo novo dos personagens (o Taku, o Leiteiro, a Bibi, o Dante).

| Único | Tipo, jeito, elemento | De onde vem | A regra | A frase | A ideia visual |
|---|---|---|---|---|---|
| Óculos do Grifo | óculos, golpe, Raio | o Grifo da tempestade, na Cidadela do céu | o crítico atravessa a defesa e a guarda | Lentes do Grifo da tempestade: acham a fresta em qualquer casca. | lentes redondas de vidro de tempestade, com uma pena do Grifo na haste |
| Viseira do Abismo | óculos, tanque, Sombra | o Devorador do abismo | parte do poder que leva volta para quem soltou | Vidro do fundo do Abismo: parte de todo poder que o acerta volta para quem soltou. | uma faixa de vidro escuro que devolve um brilho roxo quando o poder bate |
| Botas da Carapaça | botas, tanque, Brasa | o Escorpião-rei, nas Dunas | a velocidade conta como defesa | Da casca do Escorpião-rei: quanto mais corre, mais dura fica. | botas de placas da casca, vermelho de brasa |
| Sandálias da Maré Cheia | botas, arcano, Maré | a Praia | a velocidade conta como inteligência no poder | Onde pisam, a água sobe; e o poder sobe com ela. | sandálias que deixam pegadas de água subindo por um instante |
| Luvas do Tremor | luvas, arcano, Rocha | a Pedreira | o poder também acerta crítico | O tremor acha a rachadura: o poder também acerta em cheio. | luvas de pedra rachada, com a rachadura acesa em turquesa |
| Gorro da Geleira | elmo, golpe, Maré | o Mamute de gelo, na Geleira | a defesa conta como força no golpe | Do pelo do Mamute de gelo: quem aguenta o frio bate com ele. | gorro de pelo branco com pingentes de gelo |
| Cachecol de Musgo | lenço, arcano, Folha | o Sapo-rei, no Pântano | alcança mais, o poder bate mais na ponta do alcance e cura quem soltou | Do Pântano do Sapo-rei: o musgo se espalha longe, e o poder que cai nele cura quem soltou. | cachecol verde e úmido, com folhinhas que brotam quando o poder cura |
| Colar de Lascas | amuleto, golpe, Rocha | a Pedreira e o Golem | a pancada que leva volta no golpe seguinte | Lascas da Pedreira: cada pancada que leva, devolve no golpe seguinte. | lascas num cordão, que brilham depois de apanhar |

### O desenho (02/12/2026)

Cada um no estilo dos personagens novos, e o desenho responde à lore: o vidro do Grifo reflete o raio (a fresta que ele
acha), a viseira devolve o roxo, a bota é feita das placas da casca com o ferrão do Escorpião-rei no calcanhar, a sandália
tem a água subindo em volta e a concha da Praia, a luva é a pedra da Pedreira com a rachadura acesa (o tremor achou), o
gorro leva o pelo e a presa do Mamute com o gelo da Geleira, o cachecol é musgo do Pântano que ainda brota, e o colar
guarda a pancada na lasca do meio. No corpo, cada um deixa um traço só dele; as Sandálias deixam a poça e a gota onde ele
pisa. O padrão e as medidas estão na bíblia (seção 2, "Os lendários de 02/12/2026").

## As âncoras (o que não muda)

- O nome diz de onde o único veio: um lugar ou um chefão que já existe no jogo.
- A regra é contada pela lore, e não o contrário: o Gorro bate com a defesa porque é do Mamute, que aguenta o frio.
- Um único lançado nunca fica mais fraco: o efeito fica gravado no item de quem já tem.
- Os vinte têm o desenho próprio (o ícone de 24×24 e o traço no corpo; os doze de 17/11/2026 desde 02/12/2026); o
  desenho muda com a lore, nunca vira o desenho genérico do tipo. Único novo entra já com o dele.
