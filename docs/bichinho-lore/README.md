# A lore do bichinho

A identidade de cada coisa do jogo que tem nome: o bichinho, os lugares e as áreas do mapa, os chefões, os monstrinhos e
os personagens. A regra está na bíblia de arte (`docs/bichinho-arte.md`, seção 1, "A identidade vem antes do desenho"):
antes de desenhar, renomear ou mudar a habilidade de alguma coisa, parte-se do que ela já é, escreve-se a identidade e a
lore aqui, e só então vem a arte. O arquivo muda no mesmo commit do desenho, do nome ou da regra.

A lore se escreve quando a coisa for trabalhada, não toda de uma vez: um arquivo por coisa, na pasta do tipo dela.

| Pasta | O quê | Onde fica o ponto inicial no código |
|---|---|---|
| `bichinhos/` | os corpos, os elementos, as formas raras, as fases e os jeitos | `petart.BODIES` e os `_bolota` a `_anfibio`, `pet.ELEMENTS`, `pet.RARE_FORMS`, `pet.STAGES`, `pet.STYLES` |
| `lugares/` | os lugares do vale e da fronteira (as áreas do mapa), o rancho e o campo | `pet.PLACES` (o nome e o texto), `PET_SCENES`, `PET_BACKDROPS`, `PET_PATHS` e o mapa (`PET_MAP`, `PET_MAP2`) no `app.js` |
| `chefoes/` | o chefão de cada lugar (o da defesa, o do evento e o do covil são o mesmo) | `petdefense.BOSSES`, `petgear.RELICS`, `PET_BOSS_ART` |
| `monstrinhos/` | os tipos e as espécies de cada lugar | `petdefense.MONSTERS`, `petdefense.SPECIES`, `PET_MON`, `PET_SKINS` |
| `itens/` | os itens com nome: os únicos (os lendários), os berrantes e os elixires | `petunique.UNIQUES`, `petshop.HORNS`, `petshop.POTIONS` |
| `personagens/` | quem atende nas barracas da feira, os moradores do rancho e o treinador do campo | `petshop` (as barracas), `petranch` (os moradores), `petarena.coach` (o treinador) |

## O que já tem

- `bichinhos/leiteiro.md`: Leiteiro e o redesenho dos Golems de Brasa.

- `bichinhos/taku.md`: Taku e o redesenho das Bolotas de Raio.

- `bichinhos/rabo-de-cuia.md`: o Rabo-de-Cuia, um anfíbio de Maré.

- `lugares/rancho.md`: o Rancho, a casa do bichinho (o cenário e os itens).
- `chefoes/gosmatriz.md`: a Gosmatriz, o chefão da Praça (antes, o Rei Gosma).
- `chefoes/ave-trovao.md`: a Ave-trovão Gigante, a chefona do Pico.
- `chefoes/dragao-de-brasa.md`: o Dragão de Brasa, o chefão do Vulcão.
- `chefoes/kraken.md`: o Kraken, o chefão da Praia.
- `chefoes/golem-colossal.md`: o Golem Colossal, o chefão da Pedreira.
- `chefoes/sombra-faminta.md`: a Sombra Faminta, a chefona da Gruta.
- `chefoes/ent-anciao.md`: o Ent Ancião, o chefão do Bosque.
- `chefoes/mamute-de-gelo.md`: o Mamute de gelo, o chefão da Geleira.
- `chefoes/escorpiao-rei.md`: o Escorpião-rei, o chefão das Dunas.
- `chefoes/grifo-da-tempestade.md`: o Grifo da tempestade, o chefão da Cidadela do céu.
- `chefoes/devorador-do-abismo.md`: o Devorador do abismo, o chefão do Abismo.
- `chefoes/sapo-rei.md`: o Sapo-rei, o chefão do Pântano (a identidade e a lama dele; o corpo espera o redesenho).
- `chefoes/rainha-das-doze.md`: a Rainha das Doze, a mãe dos doze chefões (o chefão das doze relíquias).
- `itens/chocadeira.md`: a Chocadeira do rancho, onde todo ovo do vale nasce (a redoma, a lamparina, a manivela e a abertura).
- `itens/em-volta.md`: o que fica em volta do bichinho (as auras e as asas espectrais do ateliê).
- O jeito de cada chefão em cada contexto (a defesa, o evento, o covil, a Reunião e a Rainha) está em
  `docs/bichinho-chefoes-identidade.md`, guardado pelo agente `bichinho-chefoes`.
- `chefoes/reuniao-dos-filhos.md`: a Reunião dos Filhos, três chefões juntos uma vez por semana (o evento do sonho da Rainha).
- `itens/primeiro-ovo.md`: o Primeiro Ovo, o que a defesa guarda (o relicário com as vidas, o que a Rainha quer de volta).
- `itens/unicos.md`: os únicos, os lendários com nome (de onde vem cada um e a regra que ele traz).
- `itens/berrantes.md`: os três berrantes (cada um com a sua cor e o seu enfeite) e o bilhete da encomenda do ferreiro.
- `itens/elixires.md`: os três elixires do boticário (o do avesso, o do molde e o do esquecimento), cada um com o seu frasco.
- `personagens/mestra-agulha.md`: a Mestra Agulha, do ateliê da feira (a barraca que cresce do 1 ao 10).
- `personagens/professor-apito.md`: o Professor Apito, o treinador do campo (o Validar ataque e o Validar defesa).
- `lugares/trilha-da-mata.md`: a Trilha da mata, a expedição de perto.
- `lugares/ruinas-antigas.md`: as Ruínas antigas, a expedição do platô (as cartas entalhadas na pedra).
- `lugares/ilha-distante.md`: a Ilha distante e o mar até ela, a expedição da noite.
- `lugares/arena.md`: a Arena e a Noite da Arena (o sábado em que a areia lota e o Professor Apito apita).
- `lugares/praca.md`: a Praça, onde os bichinhos se encontram (a cena em pé, v4).
- `monstrinhos/gosma.md`: a Gosma, a cria da Gosmatriz (o primeiro monstrinho, no traço dos personagens novos desde 03/12/2026).
- `monstrinhos/morcego.md`: o Morcego, o morceguinho travesso da Praça (da prancha do dono, no traço novo desde 04/12/2026).
- `monstrinhos/besouro.md`: o Besouro da Praça, o escavador de carapaça facetada.

## O modelo

Cada arquivo tem estas partes, nesta ordem. O exemplo completo é `chefoes/gosmatriz.md`.

1. **O ponto inicial:** o que a coisa já é hoje, antes de qualquer ideia nova: o nome, o lugar, o que ela faz na regra, o
   desenho e o que o dono e quem joga já conhecem dela. O nome costuma dizer a identidade (o Rei Gosma é um rei, o Ent
   Ancião é um velho, a Praça é onde os bichinhos se encontram).
2. **A identidade:** quem ela é numa frase, o temperamento e o que ela quer. Num lugar, o que se sente estando lá.
3. **A lore:** a história curta, contada como para quem joga.
4. **A regra contada pela lore:** por que ela faz o que faz no jogo (por que o chefão vem a cada dez níveis, por que o
   lugar tem aquele tempo, por que o corpo cresce daquele jeito).
5. **De onde sai cada parte do desenho:** a tabela que liga cada traço da identidade a uma peça visual.
6. **As âncoras:** o que não pode mudar sem o dono.
7. **O que mudou** (quando muda): a data, o que saiu, o que ficou e o que o dono disse.

Quando o jeito de hoje está errado (uma peça que copia outro jogo, um desenho que não se lê), troca-se o jeito e a
identidade fica. Trocar a identidade (o nome, o papel, o bicho) é decisão do dono, com a proposta antes do desenho.
