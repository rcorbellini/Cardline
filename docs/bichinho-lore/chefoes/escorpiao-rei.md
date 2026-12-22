# O Escorpião-rei, o chefão das Dunas

A lore e a identidade dele, para quem for mexer no desenho, no texto ou na mecânica. O modelo destes arquivos está em
`docs/bichinho-lore/README.md`, e a regra, na bíblia (`docs/bichinho-arte.md`, seção 1, "A identidade vem antes do
desenho"). Chave no código: `escorpiao` (`petdefense.BOSSES["dunas"]`, `PET_BOSS_ART.escorpiao`).

## O ponto inicial (o que ele já era)

| O quê | Em 19/11/2026, antes do redesenho |
|---|---|
| O nome | Escorpião-rei: o escorpião, das pinças e do rabo arqueado com o ferrão, e o rei, o maior de todos e o que manda |
| O lugar | as Dunas, a região da fronteira que abre no nível 30: "a areia que queima, longe do mar: escaravelhos de casca dura e múmias que não caem fácil. Dá pimentas", de sol forte, com o céu quente, o sol grande e as dunas em camadas. Os vizinhos: o Escaravelho e a Múmia |
| O elemento | brasa |
| A regra | a vida 14, a casca que segura 40% do golpe (armadura 0,4), rápido para um chefão (4,4), e o fogo não o queima; a cada cinco segundos, o ferrão deixa o bichinho mais perto dois segundos sem bater |
| No evento | o ferrão pega o bichinho mais forte do time: dois segundos sem bater |
| A relíquia | o Ferrão do Escorpião-rei: o golpe sangra 20% e o crítico bate 20% mais |
| O desenho | uma bolha dourada de lado, da cor da areia, com uma coluna de bolinhas em pé no lugar do rabo, um risco vermelho de ferrão, duas pinças em bolinhas na frente e oito palitos de perna. Bravo, um pixel vermelho no olho |

O que o dono e quem joga conhecem: o escorpião grande das Dunas, de pinças e ferrão, que deixa o bichinho parado. O
dono pediu (19/11/2026): "faz o refactory e tente encaixar junto uma coroa e um rabo maior".

O que estava errado no jeito, e não na identidade:

- **Dourado na areia dourada:** ele sumia no chão das Dunas, e só o contorno o separava.
- **O rabo** era uma coluna de bolinhas em pé, sem o arco, e o ferrão, um risco: de longe, era um poste.
- **O rei** não estava no desenho: nada dizia que ele manda.
- **O ferrão** usava o jato de fogo genérico do dragão (`PET_BOSS_FX.sopro`), e as fases só mudavam um pixel do olho.

## A identidade

O escorpião mais velho das Dunas, que entrou na tumba do rei enterrado debaixo da areia e saiu de lá com a coroa presa
na casca. Desde então, as múmias o seguem, como seguiam o rei, e os escaravelhos limpam o caminho dele. É frio,
paciente e orgulhoso: anda de rabo alto, como quem carrega um cetro, e não chega perto, porque o ferrão alcança de longe.

## A lore

Debaixo das Dunas há uma tumba que ninguém achou, a de um rei que mandava no deserto antes de o vale ter nome. Os
escorpiões fazem ninho nas frestas dela, porque lá dentro a areia não queima. Um deles, o maior, entrou até a câmara do
rei, e quando saiu trazia a coroa enganchada na casca, logo acima dos olhos. As múmias acordaram e foram atrás dele.

O sol do deserto é tão forte que a casca dele virou couro de forno: o fogo não o queima. O veneno dele, verde e roxo como
o que mofa nas frestas da tumba, arde como a areia do meio-dia, e ele não precisa encostar para picar: arma o rabo, e o ferrão esguicha o veneno longe, em arco, até
o bichinho mais perto, que fica dormente dois segundos.

Calmo, ele anda de rabo alto, e a coroa brilha ao sol. Bravo, os olhos ficam vermelhos, as pinças abrem e o veneno pinga
do ferrão. Ferido, a coroa entorta, uma pinça racha, a casca abre e o rabo pesa. Quando cai, a casca afunda na areia, o
rabo tomba por cima, e a coroa rola e fica meio enterrada: o próximo escorpião que a achar vira o rei. É por isso que ele
volta a cada dez níveis. Do monte de areia sobra o ferrão em pé, o Ferrão do Escorpião-rei.

## A regra contada pela lore

| A regra (`petdefense`) | Na lore | No desenho |
|---|---|---|
| a casca segura 40% do golpe | a casca grossa, cozida no sol | as placas escuras e lisas do corpo, com o brilho do sol nelas |
| o fogo não o queima | o couro de forno do deserto | a casca escura de brasa, e não dourada |
| o ferrão deixa o bichinho mais perto dois segundos sem bater | o veneno que esguicha longe, em arco | antes da hora, o rabo arma para trás e a gota acende no ferrão; na hora, o rabo dá o bote, o veneno voa em arco e espirra no bichinho, que fica com as bolhas de veneno ao lado da cabeça |
| no evento, o mais forte do time | o rei escolhe quem ameaça a coroa | o mesmo esguicho, do ferrão dele no fundo |
| a cada dez níveis | a coroa faz o rei: quem a acha volta | na queda, a coroa rola e fica meio enterrada |
| as fases (`petBossPhase`) | bravo, o veneno pinga; ferido, a coroa entorta | bravo, os olhos vermelhos, as pinças abertas e a gota pingando; ferido, a coroa torta, a pinça de cá rachada, a casca aberta e o rabo mais baixo |
| a relíquia (o golpe que sangra e o crítico) | o ferrão que ele deixa | o ferrão em pé no monte de areia, na queda |

## De onde sai cada parte do desenho

| Da identidade | No desenho |
|---|---|
| o escorpião | o corpo baixo e comprido em três quartos, virado para onde anda: a cabeça chata na frente, as costas em placas, as quatro pernas de cada lado (as de lá mais escuras), as duas pinças grandes à frente (a de lá menor e mais escura) e o rabo de cinco gomos que sobe das costas num arco alto e para a frente, com o ferrão curvo apontando para baixo, por cima da cabeça |
| o maior de todos | o rabo maior que o corpo: o ponto mais alto do desenho, e o que se lê de longe |
| o rei | a coroa de ouro da tumba na frente da cabeça, com três pontas e a pedra azul no meio (lápis-lazúli, a pedra dos reis do deserto). Azul, e não o rubi da coroa de jogo, que é a dos reis de gosma de outros jogos |
| a casca de forno | o castanho quase preto com o reflexo cor de âmbar, que se lê como silhueta escura contra a areia clara |
| o veneno da tumba | a bolsa do ferrão em verde aceso e a gota verde-arroxeada (`PET_VENENO`; até 09/12/2026, âmbar e laranja) |

## As âncoras (o que não pode mudar sem o dono)

- Ele é o escorpião grande das Dunas, de pinças e ferrão, que deixa o bichinho parado, e o fogo não o queima.
- O rei: a coroa na cabeça (pedido do dono, 19/11/2026).
- O rabo alto e grande, maior que o corpo (pedido do dono, 19/11/2026).
- Bravo, os olhos vermelhos.
- Original: um escorpião de verdade, e não o homem-escorpião de filme (o tronco de gente no corpo de escorpião), nem o
  rei de coroa de ouro com rubi dos jogos. O que é só dele é a coroa da tumba enganchada na casca e o veneno que
  esguicha.

## O que mudou

- **19/11/2026:** o redesenho, a partir desta lore e do pedido do dono ("faz o refactory e tente encaixar junto uma coroa
  e um rabo maior"). O nome, as pinças, o ferrão, a brasa, a casca dura e o olho vermelho quando bravo ficaram. Saíram a
  bolha dourada, a coluna de bolinhas e o jato de fogo do dragão. Entraram a casca escura (dourado, ele sumia na areia:
  decisão de gosto, para o dono confirmar), o rabo em arco maior que o corpo, a coroa da tumba, o esguicho de veneno, a
  coroa torta e a pinça rachada quando ferido, e a queda em que a coroa rola e fica o ferrão no monte de areia. As regras
  do desenho estão na bíblia (seção 2, "O Escorpião-rei").
- **A fonte do esguicho:** alguns escorpiões do deserto de verdade (os *Parabuthus*, do sul da África) esguicham o
  veneno a até um metro. O jogo exagera o alcance.
- **09/12/2026:** o ferrão é dele, e não mais o fogo do dragão, também na luta solta (o evento, o covil, a Reunião e a
  Rainha). O ferrão alcança de longe o bichinho mais colado nele, que fica dormente um segundo, e deixa o veneno, que
  arde por dezesseis; quem segue colado leva outra picada com a primeira ainda ardendo. Quem bate de longe leva só um
  respingo. A casca de forno virou a carapaça: segura o golpe miúdo, e o golpe forte a racha.
  No desenho, a cauda estica do ferrão até quem ele pica, crava e volta, e o crítico racha a carapaça (a fenda acesa e as
  lascas). O veneno ficou verde-arroxeado em todo contexto (a bolsa e a ponta do ferrão, a gota que pinga dele bravo, o
  esguicho da defesa e do evento, o ferrão do fim do Enterrado e a luta solta), decisão do dono de 09/12/2026: em âmbar, a
  gota no bichinho lia como fogo num chefão de brasa. É uma troca do jeito, e não da identidade (o escorpião que pica com
  veneno); a casca de forno continua castanha com o reflexo de âmbar. As regras estão na bíblia (seção 8, "O ferrão e o
  veneno do Escorpião-rei na luta solta").
- **21/12/2026:** enterrado, ele sai de cena de verdade (o dono: "quando o chefão sai de cena de verdade, o bichinho não
  bate nele e a garra não sobe"). Só quem vence a Brasa o acha na areia: esse bate, enche a garra e o arranca. Os outros nem
  batem, e a garra deles não sobe nele; batem em outro alvo, se houver, ou esperam prontos. Antes, todos batiam na areia à toa,
  e a garra enchia.
