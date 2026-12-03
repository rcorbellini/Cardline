# O Rancho, a casa do bichinho

A lore e a identidade do rancho (o cenário e os itens que a pessoa põe nele), para quem for mexer no desenho, no texto ou
na regra. O modelo destes arquivos está em `docs/bichinho-lore/README.md`, e a regra de fazer a identidade antes da arte,
na bíblia (`docs/bichinho-arte.md`, seção 1, "A identidade vem antes do desenho"). No código: `PET_SCENES.rancho`,
`PET_FLOORS.rancho` e `PET_BACKDROPS.mata` (o cenário), `PET_PROPS` (a casa, a casinha, o poço, a caixa de correio, a
horta, o laguinho e a cerca), `PET_DECOR_ART` (os itens, de `bau` a `observatorio`) e `PET_RC` (os materiais); a regra
dos itens é `petranch.py`, e a dos moradores, `petranch.residents_view`.

## O ponto inicial (de onde ele veio, 20/11/2026)

| O quê | O que já existia |
|---|---|
| O nome e o texto | "Rancho: a casa dele: descansa e sara mais rápido. Aqui ele fica sozinho." (`pet.PLACES`) |
| O lugar | o primeiro lugar do mapa: onde o ovo choca, onde ele volta depois de cada saída, onde o tempo dos moradores não passa e onde a pessoa põe os itens que a máquina de cápsulas dá (6 lugares, abre mais com 6 e com 12 itens diferentes) |
| O desenho de hoje | a clareira no meio da mata: a cabana de telhado vermelho, o baú ao lado, a casinha de telhado vermelho, a cerca, o poço, a caixa de correio azul, a horta, o laguinho e o cogumelo; a grama em manchas e o fundo de mata |
| Os itens | 22 (comum a lendário), de uma cama de palha a um observatório, mais o baú do equipamento, que é fixo |
| O que o dono e quem joga já conhecem | a cabana e a casinha vermelhas, o poço, o baú no canto, a cerca e a mata em volta |

## A identidade (o que se sente estando lá)

O lugar mais calmo do jogo: o fim de tarde numa clareira que é de alguém. Aqui ninguém luta, ninguém vende e nada
ameaça: é o quintal. Tudo parece usado e cuidado (a lenha cortada, a roupa de cama remendada, o poço com o balde). O que
se sente é voltar para casa depois de um dia comprido.

## A lore

O rancho é a clareira onde a mata deixou de fechar, e onde o ovo foi achado. Antes do bichinho, já havia a cabana (de
quem, ninguém lembra) e o poço. A pessoa que chegou só trouxe o que faltava: a cama de palha, o comedouro, uma bola de
pano. A máquina de cápsulas, na praça, cuspia o resto, e cada coisa que o bichinho ganhou ganhou também um canto: o
rancho não tem dono de nada, tem só quem mora.

Por isso os itens são de gente de verdade: o braseiro de quem ficou na lida até tarde, o balanço que alguém pendurou no
galho certo, a caixa de música que ficou de uma vó. Quanto mais raro, mais ele vem de fora do rancho: o comum é coisa de
roça (palha, tábua, barro), o incomum já é de quem viajou (o aquário, o para-raios), o raro é de quem construiu (a
fonte, a horta), o épico é de sonho (a cama de nuvem, a árvore encantada) e o lendário é do tempo antigo (a fonte da
juventude, o observatório).

Os moradores (os monstrinhos da reserva) chegam depois e trabalham de graça, porque ali os dias não contam: é o único
lugar em que eles não envelhecem. O rancho é grande o bastante para todos, e o desenho tem de deixar isso à vista: o
espaço aberto no meio, onde os bichos andam.

## A regra contada pela lore

- **Descansa e sara mais rápido, e fica sozinho:** é a casa. Ninguém vem visitar, só os moradores.
- **Os itens dão o que são** (a cama dá descanso, o comedouro poupa a fome, a bola dá alegria, a fonte da juventude
  envelhece menos): cada item se lê pelo que faz, antes do nome.
- **Os lugares abrem com 6 e com 12 itens diferentes:** o rancho enche com o tempo, e a cena enche junto.
- **O baú fica no canto, e a chocadeira entre o feno e o poço; os dois são fixos:** o baú é o que a pessoa guarda, e a
  chocadeira é onde os ovos do vale nascem (`itens/chocadeira.md`). Nenhum dos dois é item.

## De onde sai cada parte do desenho

| Traço da identidade | Peça visual |
|---|---|
| O fim de tarde | a luz quente e baixa, que vem da esquerda como em todo o jogo; manchas de luz entre as árvores (o chão da clareira); sombras longas para a direita |
| A casa de alguém | a cabana maior que as outras coisas, com a chaminé que solta fumaça, a janela acesa e a porta com degrau; a trilha de terra que sai dela e some no meio do campo |
| Usado e cuidado | madeira com veios e remendos, pedra com musgo, palha amarrada, tecido com costura; nada liso nem novo |
| O quintal aberto | o miolo livre: nenhuma coisa no meio da cena; o que enche é a beira (a cerca, o poço, as árvores) |
| O comum é de roça, o lendário é do tempo antigo | o tamanho e o material por raridade: comum em madeira e palha, em 12 a 16 px; lendário em pedra velha com luz própria, em 24 a 27 px |
| Os itens se leem pelo que fazem | cada item tem uma silhueta única e um traço de ação (o fogo, a água, o balanço, a nota); o que mexe, mexe em dois a quatro quadros |

## As âncoras

Não mudam sem o dono: o nome Rancho, a clareira com a cabana de telhado vermelho, a casinha, o poço, o baú no canto, os
22 itens e as chaves deles (o servidor, o histórico e a cápsula usam), o fundo de mata, o miolo livre para os bichos e os
moradores, a luz de cima e da esquerda.

## O que mudou

- **20/11/2026** (o dono: "Dá uma repaginada no rancho, olha item a item e o cenário"): os itens deixaram de ser
  figuras chapadas e sem contorno e ganharam o material (a madeira, a palha, a pedra, o tecido), o contorno seletivo, a
  sombra de contato e o tamanho pela raridade; a cabana, a casinha, o poço, a caixa de correio, o laguinho e a cerca
  foram refeitos no mesmo padrão; o chão ganhou a trilha de terra e as manchas de luz. Ficaram os lugares de cada coisa,
  as cores principais (o telhado vermelho, o baú, o azul da caixa de correio), os nomes e as chaves.
- **20/11/2026, v3** (o dono: "ainda continua com aspecto muito geométrico"): o desenho passou a ser esculpido, com
  volume e luz por pixel, no lugar de retângulos e elipses. A identidade ficou: a clareira de fim de tarde, a cabana, o
  miolo livre, as âncoras e as chaves. Mudou o jeito de desenhar o chão, a mata e a moldura da frente.
- **03/12/2026** (o dono: "precisa mudar isso lá no rancho pra ter uma chocadeira e usar ela pra abrir"): a chocadeira
  entrou no rancho, fixa como o baú, entre o feno e o poço (`PET_HATCH_AT`); o chão dela fica livre do enfeite. A lore e
  o desenho estão em `itens/chocadeira.md`.
