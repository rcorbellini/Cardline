# A Rede Neural v2: a análise crítica da ficha, do código e da proposta (19/12/2026)

> O dono (19/12/2026): "Rede neural deveria ser mais sobre como alterar o personagem, e depois aplicado em cada contexto
> [...] não se apegue ao que existe hoje, é uma proposta de v2, não de v1.5 [...] Primeira coisa que pensaria é a ficha do
> bichinho: ela já tem a profundidade necessária de dinamismo pra suportar isso?"

> **A ficha completa (19/12/2026, depois desta análise):** `docs/bichinho-ficha.md`, a espinha dorsal pedida pelo dono.

## Resumo

**Não, a ficha de hoje não sustenta um personagem único.** Ela guarda números (as forças, a raridade, o elemento) e seis
traços sorteados no nascimento que nunca mais mudam. O que ele viveu vira só contagens (vitórias, derrotas, combos com um
amigo) e pesos invisíveis na rede. Não existe memória de acontecimentos, nem escolha do jogador com consequência, nem traço
que nasce da vida dele.

**O problema não é falta de neurônios.** É de modelo. Hoje a "personalidade" mora em dois lugares que não conversam, e a
rede de neurônios é usada como um sorteador de quatro jogadas, só na arena. A v2 precisa separar três coisas:

1. **Quem ele é** (a ficha nova): eixos de personalidade que mudam com a vida, traços conquistados, marcos e relações.
2. **Como ele decide** em cada contexto: um motor de comportamento que lê a ficha e escolhe entre muitas ações, com o
   crédito de cada ação.
3. **O que o muda**: o aprendizado do dia a dia (os hábitos) e os Momentos Formadores (os marcos, com escolhas sem volta).

A rede de neurônios pode continuar como o humor e a expressão (o monitor da Cabeça é bonito e já funciona), mas deixa de ser
quem decide a luta.

Os Momentos Formadores e a ficha nova não dependem dos Talentos v2. Só o uso de habilidades em combate depende, e ele entra
no mesmo motor quando os talentos fecharem.

## 1. A ficha de hoje, peça por peça

| O que forma o bichinho | Onde mora | O que muda depois | O problema |
|---|---|---|---|
| Temperamento: seis traços (guloso, curioso, carinhoso, sensível, valente, dorminhoco), de 0,6 a 1,5 | `petbrain.temperament(seed)` | Nada, a vida inteira | Só polos positivos: não existe o cauteloso, o independente, o impulsivo. Abaixo da média, o traço vira zero na Ficha (`personality`), e metade some. |
| A criação: disciplinado, mimado, arisco ou sereno | `state.style`, trava uma vez | Nada depois de travar | É a única escolha que molda a personalidade, e é indireta (pelo mimo e pelo respeito). |
| Teimosia | `stubborn` (respeito, criação, rede) | Sim | É o único traço vivo. |
| A rede aprendida | `state.learned` (ligações sentido→humor e humor→jogada) | Sim, a cada luta e cuidado | Invisível. Na luta, converge em dias (a régua D: D2 e D7). |
| O que viveu | `wins`, `losses`, `deeds.defense`, `trophies`, `bonds` (combos), `rivals` (dívida), as cicatrizes (`marks`) | Sim | Só contagens. Não há "o dia em que ele salvou o Musgo" nem "o chefão que o derrubou três vezes". |
| O corpo | `quirks` (orelha caída, mancha), a barriga, as cicatrizes | Pouco | É o único lugar onde a história aparece, e é só no desenho. |
| A fase | `stage_of(xp)` e `AGE_WILL` | Sim | Só liga e desliga o quanto os traços agem: o filhote não tem personalidade nenhuma (0). |

**As duas personalidades que não conversam.** A rede usa o temperamento para multiplicar o que sente
(`petbrain._sense_gain`), e decide a jogada na arena, o humor da defesa e a expressão na tela. Todo o resto usa
`pet.personality(...) >= 0,3` em dezenas de regras escritas à mão: o curioso acha 1,5× mais coisas na expedição, o valente
ganha +15% de dano (`petfighter`), o sensível volta para casa, o guloso come a comida, o carinhoso escolhe o Curandeiro
na Reunião, o valente puxa ou recusa aliança na arena. O que o jogador vê na Ficha vem do segundo sistema. O que decide a
luta vem do primeiro. E nenhum dos dois muda com o que ele viveu.

**O que a régua D mostrou** (`docs/bichinho-rede-v2.md`): a individualidade que existe vem da fiação sorteada da rede, não
dos traços. Só 18% dos bichinhos se afastam do gêmeo neutro, e 60 desafios fazem todos convergirem para o mesmo jeito.

## 2. Cada contexto hoje

| Contexto | Comportamento que existe | O que a personalidade faz | O que falta |
|---|---|---|---|
| Arena e desafio | Avançar, guardar, cercar ou recuar, a cada 1,6 s | O temperamento muda o que a rede sente; o Valente +15% de dano | O alvo é regra fixa. Não escolhe quando usar o poder, não protege o aliado de propósito, não trai a aliança no fim, não desiste nem insiste por orgulho. |
| Contra alguém mais forte | O mesmo da arena | Nada específico | Enfrentar, cansar o outro de longe, procurar um aliado, fugir cedo, "lutar até o fim". Hoje o que muda é só o que a derrota ensina (e ensina errado: o D7). |
| Com aliados | A aliança é um sorteio (o carinhoso puxa, o valente afasta); o combo sai quando dois soltam juntos | Na hora de formar a dupla | Proteger, seguir o líder, guardar o poder para o combo, competir pelo abate, ficar perto do favorito. O laço é só a contagem de combos. |
| Chefões, Reunião, Rainha, covil | Papel (Golpe, Curandeiro, Escudo), foco, fugir do combo no aviso (`ESCAPE`) | No Automático, o traço escolhe o papel; o valente cola e o sensível fica longe | Medo ou respeito de um chefão que já o derrubou, coragem contra o superior, responder ao momento do chefão por iniciativa. A rede não entra. |
| Defesa | Atirar no monstrinho, o humor da hora mexe nas forças | O sensível volta para casa, o dorminhoco cochila, o sereno rende mais | Prioridade de alvo (o protegido, o mais perto da casa, o mais forte), abandonar o posto, segurar o posto por teimosia. Tudo é bônus plano. |
| Clima e lugar | Gostar ou não do tempo pelo elemento; gostando, bate mais forte na defesa | No ócio, o sensível se esconde na tempestade, o dorminhoco cochila na chuva | O clima não deixa marca: quem venceu o Kraken na tempestade não passa a gostar de tempestade. Conforto e medo de lugar não existem. |
| Ócio e vida | Rico: explorar, cheirar, escalar, esconder, socializar, perambular (`habits`, `act`) | Bastante | É a parte mais viva hoje, e mesmo ela não muda com a história. |
| Habilidades e talentos | O poder sai quando a garra enche; o resto é passivo | Nada | Quando soltar, em quem, guardar para o combo ou para o momento do chefão. Depende dos Talentos v2. |

**A leitura:** em quase todo contexto, a personalidade vira número plano (+15%, 1,5×) ou uma regra fixa. A proposta pede
o contrário: "a diferença deve emergir principalmente das decisões, não de bônus artificiais de dano".

## 3. Precisamos de mais neurônios?

Não. A rede tem 354 neurônios e roda 100 ms a cada escolha para decidir entre quatro saídas, com dezesseis sentidos, dos
quais só quatro mudam de uma jogada para outra na luta (o rival, a vantagem, a dor e o vínculo). Mais neurônios dariam mais
custo e mais opacidade, não mais personagem. O que falta:

- **Mais comportamentos:** um vocabulário de ações por contexto (a seção 5), não quatro jogadas para tudo.
- **Uma ficha que muda:** eixos que se movem com o que ele vive e com o que o jogador escolhe, legíveis na página.
- **Memória:** os acontecimentos que importam, com data, contexto e escolha, que mudam o que acontece depois.
- **Crédito por ação:** a régua D mostra que o crédito pelo resultado apaga o personagem em dias.

**O que os jogos ensinam:** RimWorld e Dwarf Fortress fazem personagens únicos com traços legíveis, memórias com peso e
humor que soma as memórias, e cada ação é escolhida por utilidade (o quanto ela vale para quem ele é, agora). The Sims
faz o mesmo com necessidades. Nenhum usa uma rede para decidir. A rede faz sentido para o humor que pulsa na tela (é o que
ela faz bem aqui), não para a política de luta.

## 4. A ficha v2: quem ele é

Cinco camadas, todas guardadas no estado, todas visíveis na página e na API:

1. **A natureza (o nascimento).** Seis eixos bipolares, de −1 a +1, sorteados com distribuições que se sobrepõem:
   - **Coragem:** cauteloso ↔ ousado;
   - **Laço:** independente ↔ protetor;
   - **Disciplina:** impulsivo ↔ metódico;
   - **Curiosidade:** apegado ao que conhece ↔ experimentador;
   - **Emoção:** estável ↔ intenso (sente mais as vitórias e as derrotas, e aprende mais com elas);
   - **Orgulho:** humilde ↔ competitivo.

   O nascimento também sorteia a **plasticidade** de cada eixo (o quanto ele ainda pode se mover). É ela que evita o
   reroll: nascer cauteloso não é sentença, e o bichinho "perfeito" não se vê no ovo. Os seis traços de hoje viram leituras
   dos eixos (o valente é coragem alta, o carinhoso é laço alto), então nada do que existe se perde.
2. **Os traços conquistados (o crescimento).** Nascem da vida, não do sorteio, quando um padrão se repete: **Calejado**
   (perdeu muito para mais fortes e continuou lutando), **Guardião** (salvou aliados várias vezes), **Caçador de chefões**,
   **Filho da tempestade** (as melhores lutas foram na tempestade), **Medo do Kraken** (derrubado por ele três vezes),
   **Inseparável de Musgo**. Cada um muda decisões em contextos certos, nunca é bônus plano. Podem amadurecer (o Medo do
   Kraken vira Respeito ao Kraken depois de uma vitória).
3. **Os marcos (os Momentos Formadores).** Acontecimentos raros, com data, contexto, o conflito, a escolha do jogador e o
   efeito: um empurrão nos eixos, um traço aberto ou fechado e uma marca que muda o que vem depois. É a biografia.
4. **Os hábitos (o aprendizado contínuo).** Por contexto e situação, o quanto cada ação deu certo para ele, com o crédito
   da ação (não da luta), com piso, com esquecimento lento e com a taxa de aprender que a fase e a Emoção decidem.
5. **As relações.** Com cada bichinho (confiança, rivalidade, lutas juntos, salvamentos, alianças traídas), com cada
   chefão (medo ou respeito) e com cada lugar e clima (conforto).

O humor de agora (a rede de neurônios) fica por cima, como hoje: o momento, não o caráter.

## 5. Como ele se comporta em cada contexto (o catálogo)

O motor de comportamento escolhe a ação que mais vale para ele, agora: `valor = o objetivo do lugar + a personalidade + o
hábito + a relação + o humor + um pouco de acaso`. O objetivo do lugar vem primeiro (a proposta: "o objetivo do conteúdo
orienta a ação; a personalidade diferencia como alcançá-lo"), então ninguém foge da arena para sempre nem se mata no chefão.

| Contexto | As ações possíveis | O que puxa cada uma |
|---|---|---|
| Arena | Escolher o alvo (o ferido, o mais forte, o rival, quem ameaça o aliado); finalizar; recuar e voltar; provocar; guardar a garra para a janela; soltar o poder cedo; trair a aliança no fim ou cumprir | Coragem, Orgulho, Disciplina, Laço, rivalidades |
| Contra alguém mais forte | Enfrentar; cansar de longe; procurar o aliado; recuar cedo; "lutar até o fim" | Coragem, Orgulho, Calejado, o medo daquele rival |
| Com aliados | Proteger quem está ferido; seguir o líder; segurar o poder para o combo; disputar o abate; ficar perto do favorito | Laço, Disciplina, Orgulho, a relação com aquele aliado |
| Chefão | O papel; responder ao momento do chefão (fugir do aviso, interromper, segurar o combo); insistir ou recuar quando o chefão enfurece | Coragem, Disciplina, o medo ou o respeito daquele chefão, Caçador de chefões |
| Defesa | Qual monstrinho primeiro (o protegido, o mais perto da casa, o mais forte); segurar ou abandonar o posto; cochilar | Disciplina, Coragem, Emoção, o conforto do lugar |
| Clima e lugar | Render mais ou menos, arriscar mais ou menos, gostar de ir ou não | O conforto aprendido (não só o elemento) |
| Habilidades (com os Talentos v2) | Quando soltar, em quem, guardar para o combo ou para a janela do chefão, área ou alvo único, cura e escudo no aliado | Disciplina, Laço, Curiosidade (experimentar outro talento) |

**As perguntas do dono, respondidas pela v2:**
- *Como ele se comporta no clima X?* Pela natureza do elemento e pelo conforto que a vida deu: o que venceu na tempestade
  arrisca mais nela; o que foi derrubado nela fica tenso.
- *Com aliados?* Pelo Laço e pela relação com cada um: o protetor larga o alvo para salvar o amigo; o independente faz o
  dele; o competitivo disputa o abate até com o aliado.
- *Contra o chefão?* Pela Coragem e pela memória daquele chefão.
- *Na arena contra mais fortes?* Pela Coragem, pelo Orgulho e pelo Calejado: um insiste, um cansa de longe, um chama ajuda.

## 6. Os Momentos Formadores e as escolhas sem volta

**O motor:** o jogo já grava tudo o que precisa (as lutas, os chefões, as quedas, os combos). Um detector lê esses
acontecimentos e, quando um padrão relevante aparece, abre um momento com um id único, o contexto e as opções. O momento é
resolvido uma vez só (idempotente, também com duas chamadas da API ao mesmo tempo). Enquanto espera, o bichinho segue a
vida (descansa, treina, defende): o idle não para.

**O primeiro catálogo (três, contrastantes, para validar antes de crescer):**
1. **Derrotas seguidas** contra adversários do mesmo nível (as do gap não contam: o D7). "Será que eu sou forte o
   suficiente?" Quatro respostas, como a proposta: persistir, adaptar, poupar-se e endurecer.
2. **Salvou um aliado** (ou caiu protegendo alguém). "Valeu a pena?" Proteger sempre, proteger só quem é próximo, ou
   cuidar de si primeiro.
3. **A primeira vitória contra alguém muito mais forte.** "Foi sorte ou fui eu?" Humildade ou ambição.

**O que a escolha faz:** empurra os eixos (dentro da plasticidade), abre ou fecha um traço, muda a taxa de aprender alguma
coisa e deixa uma marca que muda os momentos seguintes (quem escolheu persistir e perdeu de novo recebe "Insistir ou
repensar?"; quem escolheu adaptar recebe outro caminho). A mesma escolha pesa diferente conforme quem ele já é (o intenso
sente mais). Nunca é bônus de força.

**As escolhas sem volta, além dos momentos (o estilo The Witcher):**
- **A criação** (já existe) passa a empurrar os eixos, não só a pôr um rótulo.
- **O juramento na vida adulta:** o caminho que o jogador escolhe para ele (guardião, duelista, caçador de chefões,
  explorador). Muda o que ele valoriza nos hábitos e quais momentos aparecem.
- **O mentor:** quem o ensinou (um bichinho da conta ou de um amigo) deixa um pouco do próprio jeito nele.
- **O rival jurado:** aceitar ou recusar o desafio de quem o humilhou.
- **A aposentadoria:** quando e por quê; a biografia fica inteira.

**As proteções:** um momento por tantos dias de vida, nunca o mesmo seguido, gatilhos que não contam derrotas armadas
(entre contas do mesmo dono ou contra quem é muito mais forte), e nenhum "guia de respostas certas": o efeito depende do
histórico.

**Sem resposta:** a proposta proíbe inventar o consentimento do jogador. A opção que sugiro: o momento fica aberto por
alguns dias; se ninguém responder, ele se resolve pelo próprio jeito do bichinho ("ele decidiu sozinho") e isso também
vira marco. É uma decisão sua (seção 9).

## 7. A crítica da proposta

**O que ela acerta:** a observabilidade primeiro, evitar bônus planos, as escolhas permanentes, as distribuições que se
sobrepõem (contra o reroll), as proteções contra exploração, medir por oportunidade e não por vitória.

**O que falta ou atrapalha:**
1. **Ela não define a ficha.** Tudo depende de "personalidade", mas ela nunca diz quais são os eixos, o que os move e como
   aparecem. Sem isso, cada etapa vira investigação.
2. **Ela mantém a rede neural como o mecanismo.** "Não assumir que editar pesos neurais seja a solução" está certo, mas o
   resto do texto continua pensando em plasticidade de pesos. A v2 fica mais simples e legível com a ficha separada da
   rede.
3. **"Não presumir" e "investigar" em quase todo parágrafo.** O baseline já respondeu as perguntas centrais. Sem decisões
   concretas, a investigação não termina (a própria proposta pede um portão).
4. **A dependência dos Talentos v2 está larga demais.** Só o uso de habilidades depende deles. A ficha, o motor de
   comportamento (alvo, posição, aliados, chefão) e os Momentos Formadores podem vir antes.
5. **Os contextos dela são lugares** (arena, defesa, covil, Reunião). Faltam as situações que mais criam personagem: o
   clima, o aliado específico, o chefão específico, o mais forte.
6. **O vocabulário de ações nunca aparece.** Sem saber o que ele pode fazer em cada contexto, não há como a personalidade
   ser visível.

## 8. O plano do refactor (nesta ordem)

Cada passo passa antes pelo agente `bichinho-design` (a escada do reaproveitamento) e pela régua D, com o antes e o depois.

| Passo | O que entrega | Depende de |
|---|---|---|
| R1. A ficha v2 (**feito em 19/12/2026**: `petidentity`, a página Quem ele é e `pet.identity`; os traços conquistados ficam para o R3, junto com os marcos que os abrem; `pet.sensitivity`, `pet.fondness` e o gosto da comida ainda leem o temperamento pela semente, o que vale enquanto nada move os eixos, e passam para a ficha no R3) | Os seis eixos com plasticidade (migrados do temperamento de hoje: nada se perde), os traços de hoje como leituras dos eixos, `personality()` unificado num lugar só, a página "Quem ele é" (eixos, traços, marcos, relações) e a API | Nada |
| R2. O motor de comportamento | O valor de cada ação por contexto, começando pela arena (alvo, posição, aliado, recuo) no lugar das quatro jogadas da rede, com crédito por ação, piso e esquecimento; depois a defesa (prioridade de alvo) e os chefões (o papel e as respostas) | R1 |
| R3. Os Momentos Formadores | O detector, a tabela dos momentos (o evento, as opções, a escolha, quando), os três primeiros momentos, as marcas e o juramento adulto | R1 (o efeito nos eixos) |
| R4. As habilidades | Quando e como usar cada talento, no mesmo motor | Os Talentos v2 e R2 |
| R5. A biografia e a aposentadoria | O diário que mostra como ele se tornou quem é; o aposentado guarda tudo | R3 |

O que sai: os bônus planos de personalidade (o +15% do Valente, os 1,5× da expedição) viram comportamento, e a rede deixa
de decidir a luta. O humor e a expressão continuam com ela.

R1 e R3 mexem no esquema (os eixos no estado e uma tabela nova dos momentos): a migração vai num PR para você revisar,
com o teste da migração e o backup antes de publicar.

## 9. O que o dono decide

1. **Os seis eixos** da seção 4 (ou outros), e se a ficha mostra os números ou só as palavras.
2. **A rede de neurônios:** fica só no humor e na expressão (recomendado) ou sai de vez.
3. **O momento sem resposta:** se resolve pelo jeito dele depois de alguns dias (recomendado) ou fica aberto até a
   aposentadoria.
4. **O juramento adulto:** entra no R3 ou fica para depois.
5. **A ordem:** R1, R2 e R3 antes dos Talentos v2 (recomendado), com R4 quando eles fecharem.
