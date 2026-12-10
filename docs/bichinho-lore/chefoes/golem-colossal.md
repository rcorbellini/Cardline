# O Golem Colossal, o chefão da Pedreira

A lore e a identidade dele, para quem for mexer no desenho, no texto ou na mecânica. O modelo destes arquivos está em
`docs/bichinho-lore/README.md`, e a regra, na bíblia (`docs/bichinho-arte.md`, seção 1, "A identidade vem antes do
desenho"). Chave no código: `golem` (`petdefense.BOSSES["pedreira"]`, `PET_BOSS_ART.golem`).

## O ponto inicial (o que ele já era)

| O quê | Em 19/11/2026, antes do redesenho |
|---|---|
| O nome | Golem Colossal: o golem, a estátua de pedra que anda, e colossal, do tamanho de uma estátua de praça |
| O lugar | a Pedreira, "dá castanhas", de sol, vento e calor, onde se tira pedra. Os vizinhos são de quem cava: a Gosma-de-barro, o Morcego-mineiro, o Besouro-escavador, a Poeirinha, o Cogumelo-de-pedra, a Pedrinha, a Lesma-de-areia, a Toupeira-curandeira e o Tatu-mineiro |
| O elemento | rocha |
| A regra | a maior armadura do vale (0,6: a casca segura mais da metade do golpe; a rachadura do poder da Rocha passa), vida 15 e o mais lento dos chefões do vale (3,0); a cada oito segundos, o pisão atordoa os bichinhos perto |
| No evento | faz o chão tremer: o time fica um segundo sem bater |
| A relíquia | o Núcleo do Golem: segura 10% do dano e devolve 12% a quem bateu |
| Também | as Braçadeiras do Golem, item único da Rocha: "Arrancadas do Golem Colossal; devolvem cada pancada" |
| O desenho | a pilha de bolas cinza de frente (o tronco, a cabeça, os ombros com musgo, os braços e as pernas), os olhos e as runas acesas em verde-água (bravo, laranja) e alguns pixels de rachadura nas fases |

O que o dono e quem joga conhecem: o gigante de pedra cinza da Pedreira, de runas acesas e musgo nos ombros, que pisa
forte. A defesa do dono na Pedreira passa do nível 270.

O que estava errado no jeito, e não na identidade:

- **As bolas:** pedra lavrada é bloco e faceta, não bola; cada bola tinha a sombra de travesseiro (já anotado nos
  problemas conhecidos da bíblia).
- **A runa** saía desenhada embaixo dos pés, e as rachaduras das fases ficavam escondidas.
- **De frente e parado**, e o pisão era um anel genérico, igual ao do mamute.

## A identidade

O guardião que a Pedreira fez para si mesma: um colosso de blocos que ninguém usou, preso por um núcleo e por runas que
os canteiros antigos gravaram. Não odeia ninguém: só obedece à ordem que tem na pedra, guardar a Pedreira. É paciente
como pedra, devagar e impossível de empurrar. Bravo, as runas esquentam; ferido, a pedra racha e o núcleo aparece.

## A lore

Quando a Pedreira ainda era de canteiros, eles separavam os blocos que não serviam para nada: tortos, rachados, com
musgo. Um dia juntaram os piores, cravaram no meio uma pedra que brilha, gravaram as runas da guarda em volta e prenderam
os braços com braçadeiras de ferro. O Golem Colossal levantou e nunca mais sentou.

Os canteiros foram embora, e ele ficou. A cada dez níveis, quando os bichinhos defendem o caminho da Pedreira, ele vem
expulsá-los, devagar. A pedra segura quase todo golpe, e quem bate nela sente de volta (por isso as braçadeiras e o
núcleo devolvem a pancada a quem as carrega). Só a rachadura entra: a pedra que racha deixa o golpe passar. Quem chega
perto leva o pisão: ele levanta os dois punhos e bate no chão, o chão racha em volta, e o bichinho fica tonto.

Bravo, as runas trocam o verde-água pelo laranja da pedra quente. Ferido, o tronco racha de cima a baixo, o núcleo
aparece pela rachadura e cai um pedaço do ombro. Quando cai, os blocos desabam um por cima do outro, e do monte rola o
núcleo, ainda aceso: o Núcleo do Golem. A Pedreira guarda outros, e os blocos se juntam de novo em volta dele.

Gigante, no evento, ele fica no fundo da Pedreira e bate no chão de lá: o tremor atravessa o caminho e chega no time.

## A regra contada pela lore

| A regra (`petdefense`) | Na lore | No desenho |
|---|---|---|
| a maior armadura | a pedra segura quase tudo | blocos grossos de pedra lavrada, em facetas, com as braçadeiras de ferro |
| a rachadura passa | a pedra que racha deixa o golpe entrar | as rachaduras do corpo, que crescem a cada fase |
| o mais lento | paciente como pedra | o andar pesado, os punhos quase no chão |
| o pisão atordoa os perto | ele bate os punhos no chão | os punhos sobem antes, descem na hora, e o chão racha em volta com a poeira e as pedrinhas pulando |
| no evento, o tremor no time | ele bate no chão do fundo | as rachaduras que correm pelo chão até o time |
| as fases (`petBossPhase`) | bravo, as runas esquentam; ferido, a pedra racha | as runas e os olhos laranja; o tronco rachado com o núcleo à vista e o ombro quebrado |
| volta a cada dez níveis | os blocos se juntam de novo em volta do núcleo | — |
| a relíquia segura e devolve o dano | o núcleo que o segura em pé | o núcleo que rola do monte de pedra na queda |

## De onde sai cada parte do desenho

| Da identidade | No desenho |
|---|---|
| o colosso de blocos | os ombros enormes, a cabeça pequena afundada entre eles, os braços longos com os punhos perto do chão e as pernas curtas, em três quartos e virado para onde vai |
| pedra lavrada | cada parte é um bloco de cantos cortados, com o topo claro, a frente no meio-tom e o lado escuro (a luz de cima e da esquerda) |
| as runas da guarda | a runa gravada no peito e os olhos, em verde-água (bravo, laranja) |
| os blocos que ninguém quis | o musgo no topo dos ombros e da cabeça |
| as braçadeiras de ferro | a faixa escura com os rebites em cada antebraço |
| o núcleo | a pedra acesa que aparece pela rachadura quando ferido, e que rola do monte na queda |

## As âncoras (o que não pode mudar sem o dono)

- Ele é o gigante de pedra cinza da Pedreira, lento e pesado, que pisa forte.
- As runas e os olhos acesos (verde-água; bravo, laranja) e o musgo nos ombros.
- Original: nada dos golens de jogos famosos (nem o de pedra com a cabeça redonda, nem o de rochas soltas flutuando); o
  nosso é de blocos lavrados, presos pelas braçadeiras.

## O que mudou

- **19/11/2026:** o redesenho, a partir desta lore. O nome, o cinza, as runas, os olhos acesos, o musgo e o pisão
  ficaram. Saíram as bolas de frente e a runa embaixo dos pés. Entraram os blocos lavrados em três quartos, as
  braçadeiras, as rachaduras que crescem, o núcleo à vista quando ferido, os punhos que sobem antes do pisão e o chão que
  racha, e a queda em monte de pedra com o núcleo rolando. As regras do desenho estão na bíblia (seção 2, "O Golem
  Colossal").
- **10/12/2026:** na luta solta (o evento, o covil, a Reunião e a Rainha), só a rachadura entra: o combo de dois
  bichinhos racha a casca e passa inteiro, e o golpe e o poder de quem bate sozinho resvalam na pedra. No desenho, a fenda
  abre no ponto do acerto com o núcleo das runas aceso por dentro, as lascas de pedra pulam e caem, e em 0,6 s a pedra se
  junta de novo; o número do combo que atravessou sai na cor do núcleo, com a fendinha do lado. O golpe sozinho fica no
  tique cinza, sem fenda. As regras estão na bíblia (seção 8, "A casca do Golem na luta solta: só a rachadura entra").
