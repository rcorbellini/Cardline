# A Sombra Faminta, a chefona da Gruta

A lore e a identidade dela, para quem for mexer no desenho, no texto ou na mecânica. O modelo destes arquivos está em
`docs/bichinho-lore/README.md`, e a regra, na bíblia (`docs/bichinho-arte.md`, seção 1, "A identidade vem antes do
desenho"). Chave no código: `sombra` (`petdefense.BOSSES["gruta"]`, `PET_BOSS_ART.sombra`).

## O ponto inicial (o que ela já era)

| O quê | Em 19/11/2026, antes do redesenho |
|---|---|
| O nome | Sombra Faminta: a sombra, o escuro que tem forma, e faminta, a que tem fome. Leva "a" (`art: "a"`) |
| O lugar | a Gruta, "escura: dá amoras", de névoa e de tempo nublado, com o teto de estalactites, os cristais, os cogumelos que brilham em verde-água, a tocha e o lago. Os vizinhos quase todos brilham ou vivem do escuro: a Gosma-de-cristal, o Morcego-cego, o Besouro-ametista, o Eco, o Cogumelo-brilhante, o Brilhinho, a Lesma-de-cristal, a Fada-luz e o Tatu-de-quartzo |
| O elemento | sombra |
| A regra | vida 12, armadura 0,2 e a velocidade do meio (4,0); a cada seis segundos, some no escuro por dois (só o poder e o combo acertam); e come quem cai perto dela, o que cura 8% da vida |
| No evento | apaga a luz: o time erra metade dos golpes |
| A relíquia | o Véu da Sombra Faminta: seis pontos a mais de crítico, e o crítico bate 25% mais |
| O desenho | a bola roxa de frente com os espinhos em cima, cinco olhos amarelos que piscam (bravos, vermelhos), o sorriso largo de dentes brancos e as perninhas de tentáculo embaixo. Quando sumia, ficava transparente, com umas bolhas roxas subindo; quando comia, uma cruz verde |

O que o dono e quem joga conhecem: o monstro escuro da Gruta, de muitos olhos amarelos e dentes, que some. A defesa do
dono na Gruta passa do nível 260 (é o quinto lugar que ele mais joga).

O que estava errado no jeito, e não na identidade:

- **A bola roxa com os espinhos na cabeça e o sorriso de dentes de orelha a orelha** é a silhueta de um fantasma famoso
  de um jogo de monstrinhos de bolso. A regra do original (seção 1 da bíblia) não deixa.
- **Roxa na Gruta roxa:** ela se confundia com o chão e com o fundo, e o que a separava era só o contorno preto. Uma
  sombra é a coisa mais escura do lugar.
- **De frente e parada**, e as fases só trocavam a cor dos olhos. O sumir era a transparência de qualquer um, e o comer
  não se via.

## A identidade

A sombra que ficou sem dono. Na Gruta, a luz vem dos cristais e dos cogumelos, e tudo o que passa por lá deixa a sombra
na parede. A Sombra Faminta é feita das sombras que ficaram para trás: o escuro do fundo da Gruta que aprendeu a se
levantar do chão. Não tem raiva, tem fome. É paciente, quieta e gulosa: quer a luz, e quer quem cai. Os olhos dela são
os brilhos que ela já comeu.

## A lore

Quem entra na Gruta leva uma tocha, e a tocha faz a sombra de quem a carrega na parede. Quando a pessoa vai embora, a
sombra às vezes fica. Foram ficando tantas, uma por cima da outra no fundo da Gruta, que o escuro de lá criou peso,
depois mãos, e por fim fome.

A Sombra Faminta come luz. Cada vez que engole um brilho (a ponta de um cristal, um cogumelo aceso, a chama de uma
tocha) ganha um olho, e por isso cada olho dela é de um tamanho. Ela nunca anda: levanta-se da própria sombra no chão e
se puxa para a frente com as mãos compridas, arrastando o resto atrás como um véu.

A cada dez níveis, quando os bichinhos defendem o caminho da Gruta, ela sobe do fundo. Quando quer, afunda de novo na
sombra do chão e passa por baixo dos golpes, e só a força grande de um poder ou de um combo a acerta lá embaixo. Quem cai
perto dela vira comida: a mão da sombra corre pelo chão, puxa o brilho de quem caiu e ela engole. Brava, abre mais olhos
e a boca; ferida, a luz que ela comeu escapa pelos furos, e os olhos se apagam um a um. Quando cai, os brilhos fogem de
volta para os cristais, e o que sobra no chão é o véu, o pano de sombra que ela arrastava: o Véu da Sombra Faminta. O
escuro do fundo da Gruta continua lá, e ela volta.

Gigante, no evento, ela fica no fundo da Gruta e respira a luz do lugar: as chamas e os brilhos correm para a boca dela,
o escuro desce, e o time luta sem enxergar direito.

## A regra contada pela lore

| A regra (`petdefense`) | Na lore | No desenho |
|---|---|---|
| some no escuro (só o poder e o combo acertam) | ela afunda na própria sombra no chão | antes, ela derrete para baixo; escondida, só a sombra no chão andando, com os olhos brilhando nela; depois, sobe de novo |
| come quem cai perto (e se cura) | a mão da sombra puxa o brilho de quem caiu | a sombra que corre pelo chão até quem caiu, o brilho puxado até a boca e os olhos que acendem no gole |
| no evento, apaga a luz (o time erra) | ela respira a luz do lugar | os brilhos correndo para a boca dela, o escuro descendo e a sombra sobre os olhos de cada bichinho |
| as fases (`petBossPhase`) | brava, abre mais olhos e a boca; ferida, a luz escapa | furiosa, cinco olhos vermelhos e a boca aberta; ferida, os furos, os olhos apagados e os brilhos que escapam |
| volta a cada dez níveis | o escuro do fundo da Gruta continua lá | — |
| a relíquia é do crítico | o véu que esconde o golpe até a hora | o véu que cai e fica no chão na queda |

## De onde sai cada parte do desenho

| Da identidade | No desenho |
|---|---|
| o escuro que se levanta do chão | a sombra no chão, que vai com ela e se arrasta atrás; o corpo sobe dela curvado para a frente, como uma onda que vai quebrar, em três quartos e virado para onde vai. Nada de pés |
| a mais escura do lugar | o corpo quase preto, de anil, com o contorno de cima aceso em lilás pela luz dos cristais; contra a Gruta, ela é a silhueta escura |
| as sombras que ficaram para trás | os fiapos que escorrem para trás do alto da cabeça e o véu meio transparente que ela arrasta (dá para ver o chão através dele) |
| os brilhos que ela comeu | os olhos amarelos, cada um de um tamanho, juntos debaixo da beirada da cabeça (brava, vermelhos) |
| a fome | a boca torta, de lado, com os dentes; fechada, uma linha com duas pontas de dente; aberta, o fundo aceso da luz engolida |
| ela se puxa com as mãos | os dois braços compridos e finos, com os dedos longos no chão à frente (o de lá, mais escuro) |

## As âncoras (o que não pode mudar sem o dono)

- Ela é o monstro escuro da Gruta, feminina ("a Sombra Faminta"), que some e que come quem cai.
- Os muitos olhos amarelos (brava, vermelhos) e os dentes.
- Original: nada de bola com espinhos na cabeça e sorriso de orelha a orelha, nem de capuz de pano com mãos de esqueleto
  (os espectros de filme), nem de olhos amarelos sem boca no escuro (os vultos de outros jogos). A nossa sobe da sombra no
  chão e se puxa com as mãos.
- O Devorador do abismo, também de sombra e que também some, é outro bicho: a sombra é a Gruta; o abismo é outra
  história.

## O que mudou

- **19/11/2026:** o redesenho, a partir desta lore. O nome, o escuro, os olhos amarelos (bravos, vermelhos), os dentes,
  o sumir e o comer ficaram. Saíram a bola de frente, os espinhos na cabeça e o sorriso de orelha a orelha. Entraram a
  sombra no chão de onde ela sobe, o corpo curvado em três quartos, os fiapos e o véu, as mãos compridas, a boca torta, as
  fases (mais olhos e a boca aberta; os furos e os olhos apagados), o afundar na sombra, a mão que corre pelo chão até
  quem caiu, a luz respirada no evento e a queda em que os brilhos fogem e fica o véu. As regras do desenho estão na
  bíblia (seção 2, "A Sombra Faminta").
- **09/12/2026:** comer a tira do escuro. Quando alguém cai perto, ela sobe da sombra e come à vista, curvada sobre quem
  caiu; a luz do poder a espanta de volta para o chão, sem comer. É o que a separa do Devorador: ele morde de dentro do
  escuro e caça o mais forte; ela espera os fracos caírem e precisa se mostrar para comer.
- **21/12/2026:** sumir também quebra a Fúria. O golpe que passa por ela no escuro é um erro como outro: zera os acertos
  seguidos de quem vinha juntando a fúria (o dono: todo erro quebra a sequência, de onde vier).
