# A Gosmatriz, o chefão da Praça

A lore e a identidade dela, para quem for mexer no desenho, no texto ou na mecânica. O modelo destes arquivos está em
`docs/bichinho-lore/README.md`, e a regra de fazer a identidade antes da arte, na bíblia (`docs/bichinho-arte.md`, seção
1, "A identidade vem antes do desenho"). Chave no código: `reigosma` (`petdefense.BOSSES["praca"]`, `PET_BOSS_ART.reigosma`).

## O ponto inicial (o que ele já era)

| O quê | Antes de 19/11/2026 |
|---|---|
| O nome | Rei Gosma |
| O lugar | a Praça, onde os bichinhos se encontram |
| A habilidade | com dois terços e com um terço da vida, se divide em três gosmas; no evento, joga gosmas no caminho |
| O elemento | nenhum fixo: sorteado em cada vez na defesa; no evento, sem elemento (sem fraqueza) |
| A relíquia | Coroa do Rei Gosma: mais vida e as feridas fecham sozinhas |
| O desenho | a gosma verde de coroa de ouro com o rubi, de frente |

O que o dono e quem joga conheciam: **o rei das gosmas da Praça**. A realeza era a identidade; a coroa era só o jeito
(copiado de jogos famosos) de mostrar a realeza.

## A identidade (quem ela é agora)

A mãe das gosmas da Praça: a matriz de onde todas saem. Calma, orgulhosa e protetora; só briga por causa das crias.

## A lore

Debaixo da Praça, no fundo da toca de onde as gosmas saem para o caminho, mora a Gosmatriz. Toda gosma da Praça nasceu
dela, e ela carrega nas costas, em duas bolsas de pele fina, as crias que ainda não estão prontas.

Ela não liga para os bichinhos que se encontram na Praça. Mas eles defendem o lugar, e cada gosma que cai na defesa é
uma filha dela. A cada dez níveis, ela sobe para ver quem está machucando as crias: sobe devagar, sem pressa, com a
pálpebra pesada de quem já viu muita coisa e não se impressiona.

Quando apanha, ela solta as crias que carrega. A primeira bolsa estoura e três gosmas saem para o caminho; ela fica
menor e furiosa. A segunda bolsa estoura e saem mais três; ela fica vazia, ferida, e escorre. Caindo, ela vira uma poça,
que seca e volta para a toca. Ninguém a vence de vez: a matriz sempre se refaz.

A gelatina dela pega o elemento do que ela comeu por último na cidade, e por isso cada vez ela vem de uma cor. Quando
sobe inteira, gigante, no evento, ela vem do fundo da matriz, sem nada dentro além dela: perolada, sem elemento e sem
fraqueza.

Quem a derruba no covil leva um pouco da geleia dela, a Geleia da Gosmatriz, que fecha as feridas como fecha as dela.

O nome junta gosma e matriz: a mãe, a origem, e a Praça da Matriz das cidades do interior.

## Como ela luta (a regra contada pela lore)

| A regra (`petdefense`) | Na lore | No desenho |
|---|---|---|
| vem a cada dez níveis | sobe para ver quem machuca as crias | maior que tudo no caminho, devagar |
| divide-se com 2/3 e 1/3 da vida | estoura uma bolsa e solta três crias | a bolsa de trás estoura na fase 2, a de cima na 3; ela encolhe |
| elemento sorteado | a cor do que comeu por último | o corpo na cor do elemento (`PET_GOSMA_RAMPS`) |
| no evento, sem elemento | a matriz inteira, sem nada dentro | perolada |
| no evento, joga gosmas no caminho | cospe as crias até a entrada da toca | o grito e as crias em arco até a entrada |
| a relíquia dá vida e cura | a geleia dela | (a relíquia usa o ícone comum) |

## De onde sai cada parte do desenho

| Da identidade | No desenho |
|---|---|
| a mãe | as duas bolsas translúcidas com as crias dentro, nas costas |
| a matriz de onde as gosmas saem | a mesma gelatina das gosmas, só que pesada: o bojo que cede embaixo |
| calma e orgulhosa | a pálpebra pesada e o sorriso de canto na fase 1 |
| protetora, briga pelas crias | a fúria quando a primeira bolsa estoura (fase 2); o grito ao soltar as crias |
| vazia e ferida | a fase 3: menor, cedendo, o olho fechado de dor, a pele rasgada onde as bolsas estavam, os pingos |
| sempre se refaz | a queda vira poça e seca (não explode nem some em faíscas) |

## As âncoras (o que não pode mudar sem o dono)

- Ela é a mãe das gosmas da Praça, e a divisão sai das crias que ela carrega.
- As bolsas nas costas são a silhueta dela.
- A cor é a do elemento; sem elemento, perolada.
- Nada de coroa, ponta ou chifre (a coroa copiava jogos famosos).

## O que se perdeu, e a lição

O dono aprovou a Gosmatriz (19/11/2026: "gostei bastante do trabalho vamos dar ele com ok"), com a ressalva: "não tire a
identidade do boss, antes ele era o rei gosma, agora ele é um gosma sem referência a rei". O redesenho começou pelo que
estava errado no desenho (a coroa copiada) e trocou junto a identidade (o rei virou a mãe), em vez de achar outro jeito
de mostrar a realeza sem a coroa. Por isso a regra da bíblia: a identidade vem antes da arte, e o ponto inicial é o que
o chefão já é.

## O que mudou

- **09/12/2026:** a ninhada é o que a protege, em toda luta contra ela gigante (o evento, o covil e a Reunião). O
  golpe afunda na gosma: a cria sente só a metade do golpe comum, e o poder em área, que pega todas, as limpa. A guarda dela
  vale inteira enquanto há cria em volta; sem nenhuma, ela fica mais exposta. A ninhada vem de 16 em 16 segundos e,
  furiosa, mais depressa: a mãe só briga pelas crias. No desenho da luta solta, o golpe afunda na gelatina da cria (a
  pele ondula, sem o branco do acerto) e o poder a estoura; com a ninhada de pé, a bolha de gelatina perolada fica em volta
  da mãe, e quando a última cria cai a bolha estoura e as bolsas murcham, escuras e vazias, porque ela gasta as bolsas para
  refazer as crias, e enchem de novo até a próxima ninhada.
