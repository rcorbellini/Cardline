# O Devorador do abismo, o chefão do Abismo

A lore e a identidade dele, para quem for mexer no desenho, no texto ou na mecânica. O modelo destes arquivos está em
`docs/bichinho-lore/README.md`, e a regra, na bíblia (`docs/bichinho-arte.md`, seção 1, "A identidade vem antes do
desenho"). Chave no código: `devoradorrei` (`petdefense.BOSSES["abismo"]`, `PET_BOSS_ART.devoradorrei`; a chave é a de
antes: o servidor, a relíquia e o Monstrodex usam ela).

## O ponto inicial (o que ele já era)

| O quê | Em 20/11/2026, antes do redesenho |
|---|---|
| O nome | Devorador do abismo: o que devora, e do Abismo. Leva "o" |
| O lugar | o Abismo, a região da fronteira que abre no nível 60: "o fundo de tudo, onde a luz não chega: sombras que desviam e devoradores que se curam. O lugar mais difícil". O chão é de rocha roxa quase preta, com os cogumelos de verde-água, as fendas lilás no paredão, as costelas de um bicho enorme e as poças. É a sobrevivência: as levas vêm de todos os lados. Os vizinhos: a Sombra-viva e o Devorador (o monstrinho) |
| O elemento | sombra |
| A regra | a vida 18 (a maior dos chefões da fronteira), a armadura 0,35, a velocidade 3,2 (devagar); a cada cinco segundos e meio some no escuro por dois (só o poder e o combo acertam), fecha as feridas (1% da vida por segundo) e come quem cai perto dele, o que o cura |
| No evento | apaga a luz: o time erra metade dos golpes |
| A relíquia | a Boca do Devorador: cura 8% do dano que faz |
| O desenho | um ovo roxo de frente, com a boca de retângulo preto e dentes de pente, as pernas de palito, cinco olhos redondos em cima (bravo, vermelhos) e os espinhos da cabeça. Sumindo, ficava transparente, com as bolhas roxas subindo; comendo, uma cruz verde |

O que o dono e quem joga conhecem: o monstro enorme do Abismo, só boca, que some e se cura.

O que estava errado no jeito, e não na identidade:

- **Um ovo com uma boca:** a silhueta era a de qualquer bola. O Devorador é a boca do Abismo, e a boca era um retângulo
  preto num ovo roxo, no chão roxo do Abismo.
- **Roxo no Abismo roxo:** ele se confundia com o chão. Quem olha tem de ver, de longe, que o grande é ele.
- **Não era a Sombra, mas parecia:** os dois somem no escuro, os dois têm olhos e dentes, os dois são escuros. O que
  separava o Devorador da Sombra Faminta era só o ovo.
- **O sumir e o comer eram genéricos:** transparência e uma cruz verde, como os de qualquer um.

## A identidade

O pescador do fundo. O Abismo não tem fundo, e o que mora nele aprendeu a caçar com a única luz que existe lá: uma
isca. O Devorador é o bicho enorme, de casca dura, em que sobrou só o que serve para comer: a boca e a lanterna. Não
tem pressa e não tem pena. A Sombra Faminta come luz; o Devorador come quem vem atrás da luz.

## A lore

No Abismo não há luz nenhuma, e por isso todo mundo que cai lá anda atrás da primeira que vê. O Devorador sabe disso.
Ele tem uma lanterna de âmbar na ponta de uma haste que se curva por cima da cabeça, acesa como uma janela de casa, e
fica parado debaixo dela, de boca aberta, esperando. Quem chega perto da luz já chegou perto demais.

O corpo dele é uma casca de placas, azul-escura como a água do fundo, que se levanta do chão em volta de uma boca enorme
e de dentes que se cruzam. Por baixo da casca é mole, e por isso ele nunca fica de pé por muito tempo: anda de cócoras,
apoiado nas nadadeiras compridas, como um bicho do fundo do mar que subiu para a terra e não esqueceu o jeito.

O chão do Abismo é cheio de ossos e as costelas enormes ao fundo são do que ele já comeu. Quem cai perto dele é do
Abismo: o chão se abre, os dentes sobem e fecham. As feridas dele fecham sozinhas, porque a casca cresce sobre elas.
Quando quer, ele apaga a lanterna, e sem a luz, com a casca da cor do fundo, não sobra nada para acertar: só o que é
grande demais para errar, o poder e o combo.

A cada dez níveis, quando os bichinhos defendem o caminho do Abismo, ele sobe do fundo. Bravo, os olhos ficam vermelhos,
a lanterna incha e fica mais quente, e a boca se abre até o fundo da garganta. Ferido, a lanterna racha e falha, e
a casca perde placas. Quando cai, a lanterna é a última coisa a apagar; o corpo afunda de volta no escuro, e o que sobra
no chão é a mandíbula, ainda de boca aberta: a Boca do Devorador. Quem a leva cura um pouco de cada golpe que dá, porque
a boca ainda sabe comer.

No evento, gigante, ele fica no fundo do Abismo e fecha a boca sobre a cena: a escuridão não desce, ela é a mandíbula
dele fechando, de cima e de baixo, com os dentes. Dentro dela, só a lanterna dele continua acesa.

## A regra contada pela lore

| A regra (`petdefense`) | Na lore | No desenho |
|---|---|---|
| some no escuro (só o poder e o combo acertam) | ele apaga a lanterna, e a casca é da cor do fundo | a lanterna se apaga e o corpo vira uma massa quase da cor do chão, com só o brilho dos dentes e do olho; a lanterna volta no fim |
| come quem cai perto (e se cura) | o chão do Abismo tem dentes | a boca do chão: a elipse escura se abre debaixo de quem caiu, os dentes sobem em volta e fecham, e o brilho de quem caiu corre até a lanterna, que incha |
| fecha as feridas | a casca cresce sobre elas | ferido, o corpo tem as rachaduras claras e as placas que faltam, e a lanterna falha |
| a vida e a armadura altas, devagar | a casca de placas; anda de cócoras | o corpo largo e baixo, de placas, apoiado nas nadadeiras, o maior de todos para o tamanho |
| o elemento sombra | o fundo do Abismo | a casca no azul-ardósia do fundo, com o lilás nas sombras; é outro escuro que o da Sombra Faminta (anil quase preto, sem rosto) |
| no evento, apaga a luz (o time erra) | a boca que fecha | a mandíbula de sombra, com os dentes, que fecha de cima e de baixo sobre a cena e abre de novo; dentro, só a lanterna |
| a relíquia que cura no golpe | a boca ainda sabe comer | a mandíbula no chão, com os dentes para cima, e a lanterna se apagando ao lado |
| as fases (`petBossPhase`) | bravo, a lanterna incha e o olho acende; ferido, ela racha | bravo, o olho vermelho, a lanterna maior e mais quente, os espinhos eriçados e a boca aberta; ferido, a lanterna rachada que falha, as placas caídas e as rachaduras claras |

## De onde sai cada parte do desenho

| Da identidade | No desenho |
|---|---|
| o pescador do fundo | a haste fina que sai do alto da cabeça, se curva para a frente por cima da boca, e termina na lanterna de âmbar: é o que se lê primeiro, de longe |
| só a boca | a cabeça enorme, mais da metade do corpo, com a mandíbula de baixo pesada e os dentes que se cruzam (os de cima descem entre os de baixo) |
| a casca dura | o dorso de placas em faixas, com os espinhos de cada junta e a luz da lanterna nas bordas |
| anda de cócoras | as nadadeiras da frente apoiadas no chão, grossas, e as de trás dobradas; o corpo baixo e largo |
| o bicho do fundo do mar | a pele azul-ardósia, a barriga e a garganta pálidas e a fileira de pintas de âmbar no flanco |
| a lanterna | o bulbo de âmbar com o brilho que ilumina a casca por cima e o chão embaixo; faíscas que sobem dela |

## As âncoras (o que não pode mudar sem o dono)

- Ele é o Devorador: a boca grande, de dentes, é o centro do desenho.
- Some no escuro e come quem cai: a isca e a boca do chão contam as duas coisas.
- Bravo, o olho vermelho.
- Escuro, mas não é a Sombra Faminta: o azul-ardósia de casca e a lanterna de âmbar são dele. A Sombra é a silhueta
  quase preta que se levanta do chão.
- Original: o pescador-abissal é um bicho de verdade, e daí vem só a ideia (a haste com a isca). Nenhum personagem de
  outro jogo foi usado: o que é só dele é a casca de placas que anda de cócoras e a boca do chão.

## O que mudou

- **20/11/2026:** o redesenho, a partir desta lore. O nome, o Abismo, a boca, os dentes, o sumir, o comer, o olho
  vermelho quando bravo e a relíquia (a Boca) ficaram. Saíram o ovo roxo, a boca de retângulo, os cinco olhos redondos e
  os espinhos da cabeça. Entraram o corpo de placas que anda de cócoras, a lanterna na haste, a boca de dentes que se
  cruzam, as fases no corpo, o sumir que apaga a lanterna, o comer com a boca do chão, a mandíbula que fecha a cena no
  evento e a queda em que fica a mandíbula. A cor (o azul-ardósia com a lanterna de âmbar) é decisão de gosto, para o
  dono confirmar. As regras do desenho estão na bíblia (seção 2, "O Devorador do abismo").
- **09/12/2026:** na luta contra ele gigante (o evento, o covil, a Rainha e a Reunião), o escuro dele ganha a boca. O dono,
  depois da Reunião de 08/12: ele ia atrás das contas fortes e nem fazia cócega; e, sobre trocar o escuro pela mordida, "o
  momento sombra é o que a tela toda ficava escuro e aparecia a mordida? Aquele poder era legal e bem único dele, não gosto
  da ideia de remover". Então ficam os dois juntos: a cada sete segundos ele apaga a luz por um segundo e meio (fora de alcance) e, no
  escuro, morde quem mais ameaça e arranca um pedaço da vida dele, e a casca não segura: o pescador do fundo come o que
  protege. A mordida deixa a fome (a ideia do dono, o corta-cura que ninguém tem): quem foi mordido não se cura por catorze
  segundos, e não enche a vida antes da próxima mordida. O pedaço que ele arranca vira vida dele: o pescador que se farta (o
  dono: "isso ajuda ele a ser um atacante único"). Ele segura a sala derrubando e se fartando, não se escondendo: o sumir é
  curto. Na luta solta ele não come mais quem cai (isso é da Sombra, e os dois juntos o deixavam imortal na Reunião); na defesa do caminho, o chão do Abismo continua com dentes. Continua o atacante frágil da
  Reunião, e o momento dele (A fome) continua comendo o poder e o combo, agora em todo contexto. No desenho, é o pescador do
  fundo caçando no escuro dele: a isca sai da lanterna e para em cima de quem ele escolheu, a boca dele fecha sobre a cena
  (os dentes nas bordas, e dentro só a lanterna e a luz da isca acesas), a cabeça dele abre em volta de quem a luz achou e
  fecha, e ele segue sumido, com a lanterna apagada; quem foi mordido leva a boquinha dele presa na ponta da vida, que come a
  cura quando ela sobe (a bíblia, seção 8, "O escuro, a boca e a fome do Devorador na luta solta").
- **21/12/2026:** o escuro também quebra a Fúria. O golpe que passa por ele sumido é um erro como outro: zera os acertos
  seguidos de quem vinha juntando a fúria (o dono: todo erro quebra a sequência, de onde vier).
- **21/12/2026:** no escuro, ele sai de cena de verdade (o dono: "quando o chefão sai de cena de verdade, o bichinho não
  bate nele e a garra não sobe"). Com a lanterna apagada e a casca da cor do fundo, ninguém o acha, nem o poder: quem o tinha
  de alvo bate em outro (o irmão à vista, na Reunião) ou espera pronto até a lanterna voltar. O "só o que é grande demais para
  errar, o poder e o combo" vale agora só na defesa do caminho. O escuro segue curto (1,5 s): ele segura a sala derrubando e se
  fartando. Com isso, o golpe que passava por ele sumido (o erro que quebrava a Fúria) deixa de existir: ninguém bate no escuro.
