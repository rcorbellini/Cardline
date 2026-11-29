# A árvore de talentos

Golpe, Tanque e Arcano usam o mesmo saldo. O bichinho ganha um ponto a cada cinco níveis, do 5 ao 400.
Com 80 pontos, dá para completar oito talentos de nove pontos e ainda gastar oito em outros caminhos.

| Sequência | O que o nó faz |
|---|---|
| I → II | Os dois primeiros graus |
| Atributo I → III | +3 pontos no atributo escolhido. Abre o III desse talento. |
| Atributo II → IV → V | +5 pontos. Abre o IV e o V desse talento. |
| Atributo III → Atributo IV | +7 e +9 pontos. Ao fechar o caminho, libera a próxima Escolha Única. |

- **Atributos.** Golpe usa Força ou Destreza, Tanque usa Vida ou Defesa e Arcano usa Inteligência ou Velocidade.
  Os bônus somam valores fixos à base de combate. A Ficha discrimina treino e pontos da árvore. Refazer a árvore
  devolve os pontos que foram gastos nos atributos.
- **Graus e variantes.** A curva acumulada dos efeitos contínuos é 0,7 / 1,2 / 1,6 / 1,9 / 2,2 do efeito-base.
  A bifurcação fica no V. Golpe Firme escolhe Impacto Imediato ou Corte Profundo. Espinhos escolhe Contra-ataque ou
  Guarda Espinhosa. Vastidão escolhe Poder em Área ou Poder Concentrado.
- **Escolhas únicas.** Os seis conjuntos de sempre, com três opções cada, seguem na ordem de O jeito de lutar até
  O mito. Cada talento completo libera o próximo conjunto. A escolha usa a árvore como requisito e tem o efeito
  integral quando ativa. A primeira pode sair no nível 45 e a sexta no 270 ao concentrar os pontos.
- **Refazer e migração.** A versão 72 preserva os graus, atributos, variantes e escolhas feitas. O ponto que foi
  gasto na antiga maestria volta ao saldo. As escolhas ficam guardadas e voltam a valer em ordem, uma por caminho
  completo. O refazer grátis guarda as decisões. O refazer pago apaga as decisões para poder escolher de novo
  conforme os caminhos forem montados.
- **Lembrança e fusão.** Cada herança adianta um dos primeiros pontos. A fusão pode adiantar até dois, um de cada pai.
  Os pontos herdados entram no orçamento e obedecem ao elemento do bichinho.

## Próximas escolhas únicas e lendários

As escolhas que já existem cobrem força bruta e cadência (Fúria, Sol, Cadência e Caçador), sobrevivência e retenção
(Guarda, Colosso, Titã e Montanha) e frequência, alcance ou impacto do poder (Arcano, Estouro, Eco do elemento,
Vidente, Lua e Oráculo). Fênix, Ampulheta, Estrela-guia e Dragão também abrem combinações entre trilhas. Sentinela
continua dando alcance a quem escolheu antes. As propostas
abaixo aproveitam a troca de alvo, as respostas dos chefões e os combos para criar decisões durante a luta.

| Trilha | Escolha única em estudo | Foco e efeito |
|---|---|---|
| Golpe | Pressão | PvP e covil solo. Sustentar golpes no mesmo alvo prepara um golpe que atravessa parte da guarda. Esquiva ou troca de alvo quebra a sequência. |
| Golpe | Abrir Caminho | Defesa e covil em equipe. O primeiro crítico deixa uma abertura que o próximo golpe de um aliado consome. Cada alvo tem um intervalo próprio para receber outra. |
| Tanque | Último Bastião | Defesa solo e PvP. O primeiro golpe que tira uma grande parte da vida ativa guarda por uma janela curta, uma vez por onda ou luta. |
| Tanque | Intercessor | Defesa e covil em equipe. Reforça a guarda de um aliado na próxima investida pesada, gastando a própria guarda temporária. Um ataque recebe uma intervenção. |
| Arcano | Ritual | Covil solo. Diante do mesmo alvo, o próximo poder pode levar mais golpes para carregar e concentrar o impacto em um acerto. |
| Arcano | Conduíte | Defesa e covil em equipe. Participar de um combo estende o efeito elemental no alvo principal, com um teto por combo. |

Essas seis escolhas são propostas. A primeira rodada mede cada uma contra as escolhas existentes na Arena, no muro e
no covil, com e sem aliados. No covil entram o dano por rodada, o grau alcançado e as respostas nas janelas do chefão.

Para os lendários, vale testar Defesa como base do ataque, dividir o impacto do poder em pulsos, trocar a descarga por
um golpe crítico e uma alternativa de suporte em que a descarga protege a casa ou um aliado em vez de causar dano.
A régua de conversão mede o valor de empilhar Defesa. A de pulsos mede dano total, alcance e gatilhos por descarga. A
do golpe crítico mede a cadência, a interação com Golpe Letal e o custo de abrir mão dos efeitos arcanos. As variantes
e talentos desta árvore usam eventos do combate, então dá para decidir quais eventos cada item dispara ao prototipá-lo.

## Balanço da árvore

### Escolhas únicas pelos caminhos, versão 72

Na comparação de duas fichas com os mesmos equipamentos, a suspensão temporária de escolhas reduziu o dano direto
por rodada no Covil. O grau solo se manteve. Em 64 duelos por par com seis épicos no teto de equipamento, a taxa
de vitória do Tanque contra Arcano no nível 400 passou de 23% para 38%. Sem itens, Golpe manteve vantagem sobre Arcano.

### Árvore por talento, versão 71

Com os atributos por talento e o grau único, o Arcano concentrado ganhou espaço no fim do jogo.
A Arena passou a aproveitar 55% da guarda e 85% da defesa no cálculo do poder, com o teto de guarda de 35%.
No piloto de 64 duelos por par com seis épicos no teto, no nível 400, Tanque venceu Arcano em 23% das lutas
com nós de Vida e em 34% com nós de Defesa. Antes do ajuste, as taxas foram 6% e 14%. O ajuste é da Arena.

### Primeira árvore, publicada na versão 70

A árvore é testada com equipamentos atuais. A bancada `scripts/bichinho_talentos.py --regra arvore --arena --niveis
60,120,240` compara puro, híbrido e a regra antiga. `--equipamento 1920` veste seis épicos nas duas fichas.

No piloto de nível 240, em 80 duelos por par com as mesmas forças de base e seis épicos, Tanque venceu Golpe em 81%,
Tanque venceu Arcano em 46% e Golpe venceu Arcano em 48%. A perda de uma garra inicial quando a ficha passava do piso
de quatro golpes na Arena foi corrigida. No muro, uma ficha de Golpe de nível 266, com os mesmos itens, foi de
2.913 a 2.896 no Pico e de 2.842 a 2.835 no Abismo. No covil solo, a mesma ficha fez de 68% a 76% do dano direto anterior por rodada em três chefões. O grau projetado continuou em 47.

## Diagnóstico e propostas anteriores (25/11/2026)

O dono: "conforme vai upando e pegando 3 lvl em talento da sua build, vai acabando as opções e te obrigando a pegar as
outras; depois de bastante lvl todo mundo fica meio que igual. As escolhas únicas amenizam isso, mas ainda tem um
sentimento não muito legal com os talentos." Ele trouxe uma ideia (a árvore no estilo do Diablo 2) e pediu ao menos uma
proposta independente dela.

A régua: `uv run python scripts/bichinho_talentos.py [--regra aprofundar] [--arena]`. O modelo é quem escolhe sempre pela
build dele, com a oferta de verdade (`petpower.offer`), a média de 40 sementes, a maré e nada de refazer. Os itens, o treino
e a personalidade ficam de fora. A arena usa 60 lutas, nas mesmas forças e sem itens.

## Resumo

- **O problema é real e tem data:** a build se esgota entre os níveis 90 e 120. Daí em diante a oferta só traz talentos de
  fora, e no 285 todo bichinho tem os 57 níveis de talento: são iguais. Os talentos de dois arquétipos se separam até o 120
  e voltam a zero no 300.
- **O achado que muda a conversa:** a mistura forçada é **mais forte** que a build pura. No 240, o bichinho de hoje (com os
  talentos de fora) vence o mesmo arquétipo só com os da build em 85% (golpe) a 100% (tanque e arcano) das lutas. O tanque
  puro não tem dano. Ou seja, o "obrigado a pegar" também é o que segura o triângulo.
- **Por isso, encher uma build só (a árvore do D2 ou "subir além do III") quebra a arena:** o golpe puro vence o tanque puro
  em 98% e o arcano puro em 100%.
- **A recomendação** (o degrau "estender"): o eco das escolhas únicas. Do nível 70 em diante, a cada dez níveis, uma das
  escolhas que ele já fez sobe para II e depois III, com a conta que já existe (`RANK_K`). A identidade passa a crescer
  com o nível, sem talento, recurso nem tela nova. Antes de ir ao ar, o peso do II e do III precisa de uma calibragem.

## O que existe hoje, com números

- O talento vem a cada 5 níveis, numa oferta de 3 (o do elemento e mais dois), e sobe até o III (o II rende 60% e o III,
  40%; `petpower.RANK_K`).
- **O tamanho de cada build:** o golpe tem 7 talentos (21 níveis), o tanque 6 (18) e o arcano 5, mais o do elemento (18).
  São 57 níveis de talento no total.
- A escolha única vem a cada 10 níveis, até o 60 (seis, com três caminhos cada). Do 60 em diante não há mais escolha única.
- **No banco (só para ler):** o bichinho nível 239 tem 47 talentos, os 21 de golpe e mais 26 de fora (15 de arcano e 11 de
  tanque).
- **No muro:** os talentos e as escolhas, juntos, valem 16 níveis de 2.874 (`bichinho_muro.py --variantes sem_talentos`).
  Na defesa quase não pesam: quem pesa é o item. **O sentimento é de identidade e de arena, não de força na defesa.**

**Os talentos de quem escolhe pela build (hoje):**

| Nível | Tanque (da build / de fora) | Golpe | Arcano |
|---|---|---|---|
| 60 | 7,6 / 4,4 | 8,4 / 3,6 | 8,7 / 3,3 |
| 120 | 14,6 / 9,4 | 16,7 / 7,3 | 15,2 / 8,8 |
| 180 | 17,5 / 18,5 | 20,4 / 15,6 | 17,7 / 18,3 |
| 240 | 17,9 / 30,1 | 21,0 / 27,0 | 18,0 / 30,0 |
| 300 | 18 / 39 | 21 / 36 | 18 / 39 |

Todo talento de fora é forçado: a oferta não tinha nenhum da build.

**A distância entre os arquétipos** (a soma do |log| das razões dos mods; 0 quer dizer iguais):

| Nível | Só os talentos (tan×gol · tan×arc · gol×arc) | Com as escolhas únicas |
|---|---|---|
| 60 | 4,1 · 4,0 · 4,6 | 30 · 36 · 13 |
| 120 | 6,1 · 6,1 · 7,7 | 32 · 38 · 16 |
| 240 | 2,9 · 2,7 · 3,7 | 29 · 34 · 12 |
| 300 | **0 · 0 · 0** | 26 · 32 · 8 |

As escolhas únicas são o que ainda separa as builds, e o dono acertou nisso. Mesmo assim, a distância entre o golpe e o
arcano cai de 16 para 8.

## O que os jogos do gênero ensinam

- **O Diablo 2 (as sinergias da 1.10)** deu o resultado que se esperava: todos os pontos numa árvore só, um personagem de
  uma dimensão e os "one point wonders" (um ponto só, de passagem). Quem jogou propôs como conserto o teto por habilidade
  ou um bônus da árvore inteira por ponto investido, no lugar da sinergia de cada habilidade.
  [Diablo Wiki: Synergy](https://diablo2.diablowiki.net/Synergy) ·
  [Crítica das árvores do D2 (RPG Codex)](https://mail.rpgcodex.net/forums/threads/a-critique-of-diablo-2-style-skills-trees.151048) ·
  [Blizzard: as sinergias precisam de teto](https://us.forums.blizzard.com/en/d2r/t/skill-synergies-need-a-hard-points-cap/105198) ·
  [GamesBeat: limitar as escolhas deixou o D2 mais divertido](https://gamesbeat.com/branching-out-how-limiting-skill-choices-made-diablo-2-more-fun/)
- **O Last Epoch** escolhe a especialização e deixa entrar só até a metade das outras árvores: a mistura existe, mas tem
  teto. [Maxroll: passives](https://maxroll.gg/last-epoch/resources/passives-and-skills) ·
  [Icy Veins: os pontos passivos](https://www.icy-veins.com/last-epoch/passive-points)
- **A lição para o bichinho:** com a regra certa, o jogador mistura. A identidade vem de poucas escolhas grandes que não
  voltam (o keystone, a especialização), e não de muitos pontos pequenos.

## A escada

1. **Ajustar um número** (o `TALENT_RANKS` maior, só na build). Foi medido e quebra: o golpe puro vence o tanque puro em
   98% e o arcano puro em 100% no 240. O tanque puro perde do tanque de hoje em 100% das lutas. Não serve sozinho.
2. **Ligar** (quando a oferta não tem nada da build, uma opção "o nível vira treino na força da build", que existe hoje como
   "+2 em tudo" em `pet._settle`). Serve para tirar o "obrigado", mas não devolve a identidade. É a opção B.
3. **Recontextualizar:** a escolha única é a peça que já dá identidade. Ela continua depois do 60, aprofundando o que ele
   escolheu.
4. **Estender:** o eco das escolhas cabe na conta que já existe (`petpower.mods` já trata a mesma chave repetida como II e
   III). **A recomendação para aqui.**
5. **Criar** (a árvore): só entra se 1 a 4 não servirem, e 4 serve.

## As opções

### A. O eco das escolhas únicas (a recomendação)

- **A regra:** do nível 70 ao 180, a cada 10 níveis, a escolha única volta como "aprofundar": uma das seis que ele já fez
  sobe um nível (até o III). São 12 aprofundamentos. Quem escolhe é sempre o dono, como hoje.
- **O que se reaproveita:** os `PATHS` (sem caminho novo), o `RANK_K` e o `mods` (a chave repetida já rende o II e o III),
  o `due_paths`, a tela da escolha e o `lean`.
- **O que muda no código:** `state["paths"]` passa a guardar o nível, e a escolha nova é "qual aprofundar".
- **O pilar:** a personalidade (é a decisão que marca quem ele é). Também ajuda o fim do jogo, do 90 em diante, que é a
  maior parte da vida e o trecho com menos coisa nova (`docs/bichinho-fases.md`).

**Antes e depois** (no II e no III, com o `RANK_K` de hoje, 0,6 e 0,4):

| Nível | A distância hoje (tan×gol · tan×arc · gol×arc) | Com o eco |
|---|---|---|
| 120 | 32 · 38 · 16 | 48 · 58 · 21 |
| 240 | 29 · 35 · 12 | 55 · 66 · 20 |
| 300 | 26 · 32 · 8 | 52 · 63 · 17 |

| Arena, nível 240 | Hoje | Com o eco (0,6 / 0,4) |
|---|---|---|
| Tanque contra golpe | 53% | **97%** |
| Tanque contra arcano | 63% | 65% |
| Golpe contra arcano | 57% | 40% |
| Contra o mesmo arquétipo de hoje | — | tanque 100%, golpe 83%, arcano 97% |

**O risco medido:** com o peso de hoje, o tanque passa a dominar. A Montanha e o Colosso no III somam muita vida, guarda e
espinhos. A calibragem antes de ir ao ar é um número só: o II e o III da escolha rendem menos que os do talento (algo
como 0,3 e 0,2), ou a vida e a guarda das escolhas de tanque não dobram. Essa calibragem passa pela validação forte (a
bateria da arena, o muro e a tabela).

### B. Nunca mais "obrigado" (ligar)

- **A regra:** a oferta sempre traz um da build enquanto existir, e quando a build está toda no III, uma das três opções
  vira "o treino da build" (as forças do arquétipo, no lugar do "+2 em tudo" que o `_settle` já dá quando não há o que
  aprender). Pegar um talento de fora vira escolha, e não obrigação.
- **O ganho:** acaba com o "obrigado" de uma vez.
- **O custo:** a medida diz que o de fora é o mais forte (85% a 100%), então o treino precisa render tanto quanto ele para
  não virar armadilha. A identidade não volta: quem escolhe bem continua misturando.
- **Uso:** sozinha resolve pouco. Junto com a A, é um complemento barato.

### C. A árvore do dono (a análise crítica)

**O que ela acerta:**
- "Investir em X fortalece o que já investi": o sentimento de construir.
- Muitos níveis em cada talento: aprofundar e não só alargar, que é a decisão de 12/11/2026.
- A ligação com o elemento e com a rede.

**O que a medida e a pesquisa dizem contra:**
1. **A sinergia empurra para uma árvore só, e uma árvore só quebra o triângulo aqui.** O tanque puro perde 100% e o golpe
   puro ganha de todos. No D2 deu o mesmo resultado: um personagem de uma dimensão.
2. **A camada que ela enriquece quase não pesa:** os talentos valem 16 de 2.874 níveis no muro. Para a árvore valer o
   esforço, os talentos precisam pesar mais, e isso mexe no item, no muro e na arena de uma vez.
3. **O custo de equilibrar** são 3 árvores com "muitas opções" (de 30 a 45 talentos novos, contra os 18 de hoje) e uma
   matriz de sinergias. É o degrau "criar" em cheio, contra o pedido de 18/11.
4. **O refazer é caro** (trava do dono): numa árvore com sinergia, o erro custa mais, e a pressão para baratear o refazer
   volta.
5. **"Sinergia com a rede":** a rede já escolhe o talento do teimoso (`petpower.preferred`). O resto seria mais uma regra
   escondida.

**O que dá para aproveitar sem a árvore:** o bônus da árvore inteira por ponto, que é o conserto que os jogadores do D2
propuseram. É um efeito pequeno por talento da build, somado pelo `lean`. Ele cabe no `mods` como uma linha, e eu só o
mediria depois da A.

### D. A teia (na linha do Path of Exile 2, pedida pelo dono em 25/11/2026)

**O que o PoE2 faz** ([Maxroll](https://maxroll.gg/poe2/resources/poe-2-passive-tree-and-dual-specialization) ·
[Mobalytics](https://mobalytics.gg/poe-2/guides/passive-skill-tree) · [poe2wiki](https://poe2wiki.net/wiki/Passive_tree)):
- Uma teia só, com a mesma árvore para todos, e a identidade vem de onde se começa e de para onde se anda.
- Três tamanhos de nó: o pequeno (um atributo ou um número), o notável (o efeito com nome) e o keystone (a regra que muda o
  jogo, quase sempre com um custo).
- **Ninguém pega tudo:** os pontos da vida inteira cobrem uma fração pequena da árvore. Misturar é andar, e andar custa os
  pontos dos nós do caminho.
- Os pontos do conjunto de arma: um segundo jogo de pontos, que troca junto com a arma.

**A peça de lá que já existe aqui:**

| No PoE2 | No bichinho hoje |
|---|---|
| O keystone (a regra com custo) | A escolha única (a Fúria bate mais e alcança menos; o Arcano solta antes e bate menos) |
| O notável | O talento (I, II, III) |
| O nó pequeno, de atributo | "O nível vira treino" (`pet._settle`, +2 em todas as forças quando não há o que aprender) |
| O ponto de partida da classe | O arquétipo para onde ele pende (`petpower.lean`) |

**A teia, no degrau "recontextualizar":**
- Os 18 talentos e o do elemento ficam numa roda de três regiões (tanque, golpe e arcano), sem nenhum talento novo.
- Entre os talentos ficam as pontes: nós pequenos com as forças da região (vida e defesa; força e destreza; inteligência).
  É o treino que o `_settle` já dá, só que posto no mapa.
- As escolhas únicas viram os keystones no fundo de cada região. A ponte entre duas regiões custa pontos que não rendem
  nada da build.
- **O que se cria:** a lista de quem liga com quem (um dicionário no `petpower`) e uma tela (a teia, do `bichinho-arte`).

**A crítica, com a medida que já temos:**
1. **No PoE, a teia funciona porque ninguém pega tudo.** Aqui são 60 pontos no 300 para 57 níveis de talento: 105% do que
   existe. Com as pontes, a soma passa de 110 nós, e a conta fica perto de metade. Mesmo assim, quem vive até o 600 pega
   tudo de novo. O ponto passa a vir só até um nível, ou mais devagar, ou os nós pequenos não acabam nunca (o treino).
2. **A mistura é o mais forte** (85% a 100% no 240). A ponte cara só atrasa a convergência e não a impede, a não ser que o
   nó pequeno da própria região (a força da build) valha tanto quanto o talento de fora. Esse número decide tudo, e só a
   bateria acha o valor dele.
3. **O PoE2 cobra pouco para desfazer** (ouro por nó): errar é barato e experimentar faz parte do jogo. Aqui o refazer caro
   é decisão do dono. Uma teia com o refazer caro pune quem ainda está aprendendo o mapa.
4. **O segundo conjunto de pontos** (um para a defesa, outro para a arena) não vale: o item já tem o efeito por contexto
   (`petunique`, PvE, PvM e PvP).
5. **O que ela tem de bom e as outras não têm:** a mistura vira caminho e escolha visível ("vou buscar a Sangria do outro
   lado"), e isso resolve o "obrigado" de verdade, melhor que a opção B.

**Onde ela fica na recomendação:** é a B (o treino da build como opção) desenhada no espaço, com o custo de andar. Ela
pede uma tela nova e a calibragem do nó pequeno. Se for o caminho, a ordem é a A (o eco, que dá a identidade) e depois a
teia no lugar da B. A régua precisa de `--regra teia` antes de qualquer código.

## As etapas (se a A for aprovada)

1. **A régua no repositório** (`scripts/bichinho_talentos.py`, feita) e a medida com o eco em pesos menores, até o
   triângulo do 240 ficar entre 40% e 60%.
2. **A regra e a tela:** a escolha que aprofunda, a migração do `paths` para guardar o nível (sem perder o que existe) e
   o texto da Ficha (`rank_effect`). Os testes vão no `test_pet.py`, junto com o mapa e as decisões.
3. **(Opcional) A B,** se depois da A ainda aparecer o "obrigado".

## O que o dono decide

1. **A, B, A+B ou a árvore** (a recomendação: A, com a B depois se precisar).
2. **Até que nível o eco vai** (a recomendação: do 70 ao 180, um por década, 12 no total).
3. **Se o II e o III da escolha podem render menos que os do talento** (a calibragem que segura o tanque).
