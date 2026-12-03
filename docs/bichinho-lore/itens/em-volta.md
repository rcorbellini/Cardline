# O que fica em volta (as auras e as asas espectrais do ateliê)

## O ponto inicial

- **O pedido** (03/12/2026, o dono): "vamos adicionar coisas que não modifica no personagem diretamente, exemplo auras em
  volta dele, ou asas espectrais que ficam em volta ou tentáculos espectrais e coisas do tipo". Aprovado na mesma
  conversa ("Aprovado, toca aí") com a recomendação: três auras e duas asas espectrais primeiro.
- **No código:** `petlook.LOOKS`, o tipo `aura` ("Em volta"); o desenho é da página (`PET_VEIL_FX`).
- **O lugar:** a Mestra Agulha vende no ateliê. Ela costura o que não é pano: a luz, a fumaça e a água que o bichinho
  leva em volta, presas no corpo só pela linha dela.

## A identidade

O que se compra fica **fora do corpo**: no chão, em órbita ou atrás das costas. Nada encosta na crista, nos penachos ou na
rampa do corpo, que é a cara de cada espécie de 384 px. E nada se confunde com a raridade, que já tem o seu jeito em volta
dele (a faísca azul do raro, os pontinhos que **sobem** do épico e do lendário): a aura comprada **gira** ou **fica no
chão**, nunca sobe em pontinhos soltos.

| Chave | Nome | Quem é |
|---|---|---|
| `aura_brasa` | Brasa mansa | o anel de chamas baixas no chão, em volta dos pés: o fogo de lareira que não queima, a metade de trás atrás dele e a da frente na frente |
| `aura_bolhas` | Anel de bolhas | as bolhas da maré em órbita na altura da barriga, que passam por trás e pela frente dele, boiando |
| `aura_estrelas` | Pó de estrela | as três estrelinhas lilás que giram em espiral do pé à cabeça, e o anel de pó no chão que pisca |
| `asas_fumaca` | Asas de fumaça | as asas de fumaça roxa atrás das costas, que batem devagar e soltam fiapos na ponta |
| `asas_luz` | Asas de luz | as asas de penas de luz, douradas e quase brancas, que batem devagar e piscam um brilho numa pena |
| `tentaculos_sombra` | Tentáculos de sombra | três braços de sombra roxa que saem do chão atrás dele e ondulam devagar, com as ventosas lilás; um, menor, passa na frente |
| `tentaculos_mare` | Tentáculos da maré | os mesmos três braços, de água verde-azulada, com a espuma nas ventosas |
| `raizes` | Raízes vivas | as raízes que brotam do chão atrás dele, nodosas, que balançam pouco e têm um broto na ponta |
| `vagalume` | Vagalume | o companheiro: um vagalume que dá voltas em volta da cabeça dele, acende e apaga e deixa um risco de luz |
| `orbe` | Orbe guardião | o companheiro arcano: uma esfera que boia ao lado do ombro, com o redemoinho dentro e uma faísca em volta |
| `halo` | Halo de luz | o anel de ouro deitado em cima da cabeça, sem encostar, com o brilho que corre por ele (a auréola do lendário saiu em 19/11/2026, então não há conflito) |

## As âncoras (o que não muda num redesenho)

- Fora do corpo, na meia-grade dos personagens novos, com o contorno puxando o tom.
- A aura gira ou fica no chão; a asa fica atrás das costas.
- Um de cada vez (o tipo `aura` tem um lugar só), e junto com o rastro.

## A segunda leva (03/12/2026)

O dono: "Pode aplicar e ir pra próxima leva". Os tentáculos, as raízes, o companheiro e o halo entram no mesmo lugar (o
tipo `aura`, um de cada vez). O tentáculo e a raiz saem **do chão atrás dele**, nunca do corpo; o companheiro boia **ao
lado**, sem encostar; o halo fica **acima** da cabeça, com a metade de trás atrás dela.
