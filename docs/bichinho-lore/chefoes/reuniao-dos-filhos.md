# A Reunião dos Filhos, os três chefões juntos

A lore e a identidade do evento semanal em que três chefões descem juntos num lugar do vale. O modelo destes arquivos está
em `docs/bichinho-lore/README.md`. No código: `cardline/petreunion.py` (a agenda, os papéis, o foco, a rodada e o prêmio),
`petdefense.advance` e `petdefense.view` (a luta e a reprise), `pet.view` (o selo no mapa) e, na página, `petReunionDraw`,
`petReunionBarsHtml` e `petReunionHtml` (`app.js`).

## O ponto inicial (02/12/2026)

| O quê | O que já existia |
|---|---|
| O pedido do dono | "criar algum evento [...] que traga mais que um chefe pra um determinado mapa, e se derrotar todos tem um prêmio mais da hora, esse evento fica anunciado no mapa"; depois: "os 3 chefes ao mesmo tempo junto, cada um com sua barra de vida acima deles [...] o que não pode acontecer é ficar bichinho lá só andando de um lado pra outro" |
| Os chefões | os doze filhos da Rainha das Doze (`rainha-das-doze.md`): cada um tomou um lugar do vale e levou um pedaço da mãe |
| O chefão de evento | o filho de um lugar que aparece de seis em seis horas; a Reunião toma o lugar de um deles por semana |
| A Rainha | dorme no fundo do vale, e já deixa um ovo, "um filho novo, ainda sem lugar no vale", quando cai |

## A identidade

Não é um chefão novo: são três irmãos que se reúnem. A mãe, dormindo, sonha uma vez por semana e chama três filhos de volta
a um lugar do vale, o do filho que estaria lá naquela hora. Ele recebe dois irmãos, e os três guardam o sono da mãe juntos,
cada um do jeito que sabe: um segura, um refaz, um bate.

## A lore

Os doze filhos brigam desde que saíram de casa, cada um no seu lugar. Mas quando a Rainha sonha, eles ouvem. Na terça à
noite, três deles voltam a se encontrar, e por cinco horas esquecem as brigas: o mais duro se põe na frente, o que refaz
fecha as feridas dos outros e o mais bravo bate em quem chega perto.

Dois dias antes, o vale já sabe: o lugar da Reunião ganha um selo no mapa. Uma hora antes, o sino toca.

Quando um irmão cai, os outros dois se enfurecem. Quando sobra um, ele luta ferido, sozinho, até cair também ou até o sonho
da mãe acabar. Se os três caem, a Rainha, ainda dormindo, manda um presente para quem acordou o vale: um ovo, um irmão
mais novo, e um cristal de memória.

Desde 11/12/2026, a Reunião começa mais cedo, às 16h, e o sonho termina de outro jeito. Se os três caem antes de a noite
acabar, a queda do último acorda a mãe. Ela leva um quarto de hora para subir do fundo do vale e desce no mesmo lugar, com
as cabeças dos três filhos da noite na frente, na ordem em que caíram: ela vem buscar os que perderam. O ovo que ela mandou
ainda está frio, e fica esquentando na chocadeira. Se ela cair, choca o ovo com o calor dela (ele sai melhor) e deixa um
cristal a quem estava; se ela for embora, o ovo sai como veio. Se algum filho segura até o fim, a mãe não acorda.

## A regra contada pela lore

| A regra | Na lore |
|---|---|
| Toda terça, das 16h às 21h (era das 19h às 24h até 08/12/2026), no lugar do evento comum daquela hora (`petreunion.DAY`, `HOUR`, `STAY`, `host`) | a noite em que a mãe sonha; o filho daquele lugar recebe os irmãos |
| Os três caem dentro da janela: a Rainha das Doze desce no mesmo lugar 15 min depois, por 3 h, com as cabeças dos três na ordem da queda e sem fúria (`descend`, `PREP`, 11/12/2026) | a queda do último acorda a mãe, que vem buscar os filhos que perderam; ela não vem com raiva, vem como mãe |
| Só com a oferenda (12/12/2026, o dono): alguém devolve as doze relíquias na Reunião (`offer`); sem ela, a terça é dos três filhos e o ovo abre na hora | os doze pedaços voltando é o que acorda a mãe de verdade: os filhos caídos sozinhos não bastam. Quem ofereceu é anunciado em todo o vale |
| O ovo da Reunião esquentando até ela cair ou ir embora; se ela cai, o ovo sai só do épico para cima, e quem estava ganha um cristal; um ovo lendário vai para alguém que estava (`settle_queen`) | o ovo frio que ela mandou só choca com o calor dela |
| O selo no mapa 48 h antes, o aviso 1 h antes | o vale já sabe do sonho |
| Os três ao mesmo tempo, cada um com a vida em cima da cabeça | uma reunião, não uma fila |
| O papel de cada um (`ROLE_OF`): o Escudo (a Pedreira, a Geleira, as Dunas), o Curandeiro (o Bosque, a Praia, o Pântano, a Praça) e o Golpe (o Vulcão, o Pico, a Cidadela, a Gruta, o Abismo) | os de casca e de peso seguram; os de raiz, de água e de gosma refazem; os de fogo, de raio e de sombra batem |
| O Escudo vivo deixa os irmãos com o Blindado; o Curandeiro vivo, com o Curandeiro; o Golpe solta o poder 1,5 vez mais forte | cada um protege os irmãos do jeito dele |
| Quem cai deixa os outros furiosos (o Furioso: atacam duas vezes mais depressa); o último fica ferido | irmão que vê o outro cair não perdoa |
| Por cima da fúria de todos, a fúria do papel, a cada irmão caído (05/12/2026): o Curandeiro cura 1,5 vez mais (2,25 com dois caídos), o Escudo sente 80% do dano e a blindagem dele deixa passar 90% do que deixava, e o Golpe bate 1,2 vez mais forte e solta o poder em 85% do tempo (`FURY_HEAL`, `FURY_TANK`, `FURY_HIT`, `FURY_POWER`) | cada irmão, quando vê o outro cair, faz com mais raiva o que já sabia fazer |
| O foco de cada conta, com o Automático pela personalidade (o valente no Golpe, o carinhoso no Curandeiro, o teimoso no Escudo) | cada bichinho escolhe com quem brigar |
| O ovo raro ou melhor e o cristal para quem bateu nos três | o presente da mãe que dorme |
| Todo irmão de pé bate, mesmo sem ninguém batendo nele: o golpe num só no grupo mais perto, a onda em todos (03/12/2026) | irmão não fica olhando o outro apanhar |
| O combo dos chefões: dois vizinhos de pé soltam juntos o combo dos elementos deles, o mesmo dos bichinhos; sem o Curandeiro, não há par | o do meio liga os dois lados: são irmãos, aprenderam a lutar juntos como os bichinhos de laço |

## De onde sai cada parte do desenho (para o `bichinho-arte`)

O desenho de 02/12/2026 foi o funcional: os três chefões lado a lado (o Escudo à esquerda, o Curandeiro no meio, o Golpe à
direita), cada um com a barra de nove camadas em cima da cabeça, o círculo vermelho da fúria, as três barras pequenas no
topo e o selo "×3" no pino do mapa. O acabamento do mesmo dia (as regras em `docs/bichinho-arte.md`, seção 8):

| Da identidade | No desenho |
|---|---|
| o vale já sabe | nas 24 h antes, três faixas de luz no alto do lugar, na cor de cada irmão, do lado em que ele vai ficar (`petReunionOmen`); no pino, as três silhuetas pretas com o contorno na cor de cada um (`petReunionPinFigs`), que viram o desenho quando eles chegam |
| a mãe que sonha | a coroa apagada no selo do pino, antes da hora |
| cada irmão protege do jeito dele | a casca de placas cinza do Escudo em volta dos irmãos e a cruz verde do Curandeiro subindo deles, nas cores das marcas do papel em cima da cabeça |
| a fúria quando um cai | o contorno vermelho do corpo, a veia da raiva e o fôlego curto |
| quem cai | o clarão, ele afundando em cinza no chão e a poeira; depois, afundado e apagado, com o X e a barra vazia |
| cada grupo bate no seu | cada grupo na frente do irmão dele, de frente para ele, embaixo da faixa dos três, e o golpe, o poder e o combo indo no irmão de quem soltou |
| cada bichinho escolhe com quem brigar | tocar num dos três na cena escolhe o foco (de novo, o Automático); a seta em cima dele marca em quem os seus batem |
| o presente da mãe que dorme | um baú só por Reunião, o relicário de vinho-escuro da Rainha, com a coroa dela em cima e os três selos dos filhos (a prata do Escudo, o verde do Curandeiro, o vermelho do Golpe) na frente (`PET_LOOT_ART.reuniao`, 03/12/2026) |

Falta: o golpe de longe e a pose de ataque dos dois irmãos que não são o do foco de quem olha (a reprise só traz o
momento de um; pede o `petreunion.replay`).

## As âncoras (o que não pode mudar sem o dono)

- Três chefões ao mesmo tempo, num lugar, com a vida de cada um em cima da cabeça.
- Ninguém fica parado: todo bichinho acordado no lugar tem posto e alvo.
- Anunciada no mapa antes, uma vez por semana, no lugar de um evento comum.
- O prêmio de cada irmão para quem bateu nele, e o de derrubar os três para quem bateu em todos.
- Sem visual exclusivo (o dono, 02/12/2026).

### O poder dos três (03/12/2026, para o `bichinho-arte`)

O funcional de 03/12/2026: cada golpe sai do corpo do irmão que soltou, com a pose de ataque (a carga e o golpe), um raio
até quem levou e o poder do elemento nele; o momento de cada um leva um "!" em cima dele; o combo dos chefões liga os dois
do par com dois feixes até o meio do campo, estoura com o desenho do combo dos bichinhos (`petComboFx`) e põe o nome na faixa
("Combo dos chefões: ..."). Falta: o desenho próprio do golpe de cada irmão na Reunião (o fogo do Dragão, a língua do Sapo,
a onda saindo do pé de quem é de área, hoje só no chefão de evento comum, `petBossStrikeDraw`), o desenho do momento de quem
não é o do seu foco e um jeito de o combo dos chefões se diferenciar do dos bichinhos (a cor do anel de runas, por exemplo).
