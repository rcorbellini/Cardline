# Os talentos, versão 2: a proposta medida (15/12/2026)

> **Proposta, desligada no jogo.** A primeira rodada (14/12) trouxe o diagnóstico, a árvore v2 e uma "técnica" por build. O dono
> respondeu em 15/12 (seção 1): sim ao pacote da árvore, "mais do mesmo" nas técnicas, e pediu a régua equilibrada e o
> detector da combinação soberana. A segunda rodada (15/12) refez as habilidades (seção 6), pôs tudo no código atrás de uma
> chave desligada (`cardline/petskills.py`, `ON = False`, branch `talentos-refazer`, commits sem push) e mediu com a régua
> equilibrada (seção 13) e o detector (seção 14). Com a chave desligada, a luta é a de hoje (a ficha sai igual, linha por linha;
> 1.176 testes passam).

## Resumo

- **Por que os talentos ficaram apagados** (seção 2): o motor único passou toda build pelos mesmos três amortecedores (o grau,
  a potência da arena e as faixas que valem para todos). No 400, o crítico do golpe é 65%, o dos outros 63%; o golpe bate 2,58
  vezes por segundo, o arcano 2,00; os 80 pontos fecham o galho inteiro e ninguém escolhe nada.
- **A árvore v2** (seção 5, aprovada pelo dono como pacote): a faixa pessoal (o talento empurra a faixa de quem investe), as
  pedras-chave travadas por pontos no galho e sete talentos a menos.
- **As habilidades** (seção 6, refeitas): um cardápio de três por build, uma por bichinho, com garra e recarga, que muda o jeito
  de lutar. O golpe: a **Fúria** (a ideia do dono: depois de 5 acertos no mesmo alvo, a garra vira golpe mais forte e o poder
  não sai), o **Tiro certeiro** e a **Cambalhota**. O arcano: o **Leque** (a ideia do dono: o poder em três alvos, 60% cada), o
  **Meteoro** e o **Avatar do elemento**. O tanque: a **Investida de pedra** (a ideia do dono: vira pedra, salta e atordoa no
  ponto), o **Brado** e a **Carapaça**. Os graus vêm dos talentos de hoje (o Letal na Fúria, a Vastidão no Meteoro).
- **A régua equilibrada** (seção 13): 21 combinações (3 builds × 7 elementos), todas no 400 e no 600, bichinho lendário, seis
  lendários do melhor conjunto do tipo; o um contra um cruzado, a arena de seis sorteada, o muro por jeito de leva e os doze
  chefões. **Com as habilidades, o triângulo do 400 fica na meta: 67% · 78% · 73%** (hoje, na mesma régua, 70% · 73% · 74%).
  **O elemento a favor não vira o par:** quem deve vencer vence de 60% a 72% mesmo com o elemento contra.
- **O detector** (seção 14): hoje há uma soberana (o arcano da maré: vence por muito 11 das 20 no um contra um e o dobro na
  arena de seis), e a arena de seis é toda do arcano. Com as habilidades, o Leque e o Meteoro do arcano passavam do dobro na arena
  de seis. **Duas correções no jeito do dono** (um talento de outra build e um número de habilidade): a pedra Atirador do golpe
  passou a escolher o alvo (não cai na Provocação e vai no mais frágil), e a Carapaça do tanque estoura com 70% do que segurou.
  **Depois delas, nenhuma soberana no 400**, em nenhum dos quatro campos.
- **A alavanca da força do nível e do item** (seção 13.6): cortar a força que cada nível dá (o lendário) ou a do item lendário
  pela metade **quase não mexe no equilíbrio entre as builds** (o triângulo fica de 70% a 78%; a arena de seis segue igual) **nem
  no muro** (menos de 1%: o muro é do poder do item). Ela mexe na distância entre os bichinhos: a lendária vence a comum de 93% a
  100% hoje (seção 13.6).
- **O que fica aberto:** o golpe segue fraco na arena de seis (0,33 do esperado; ele é a build do um contra um e dos chefões: lidera
  10 dos 12); a defesa só separa as builds quando a casca dela seguir a regra da arena (a etapa 3 do motor único); as habilidades
  ainda não estão na defesa nem nos chefões (a etapa 5b); com o protegido em toda leva, quem trava é o tanque, não o arcano.

## 1. O pedido

O dono (14/12/2026): "Precisamos rever nossos talentos, o motor foram refeito mas os talentos estão apagado. [...] o do golpe
precisa atacar muito rápido e ser single target dano expressivo de crítico, sendo atacante range em sua maioria e sofre com
muita defesa ou esquiva no alvo. Arcano precisa soltar muita mágia em área, sendo range em sua mairia, dano contra bichos que
tem muita defesa mas sofrem com imunidade ou alta resistência ao elemento. Tank precisa conseguir resistir muito e puxar os
bichos pra eles, seu dano vem de itens que mudam o dano com base em defesa / reflect de dano e ou builds híbridas que soltam
umas magias, com ausência de dano maior ele sofre pra matar bichos curam ou tem muita vida sozinho. O suporte [...] não é bom
contra ninguém no X1 mas potencializa bastante os outros. Se tiverem talentos mais fortes eles podem ter dependência de pontos
mínimos investimento na categoria. [...] não se limite ao estado atual ou anotações atuais [...] vamos pensar em uma segunda
habilidade, que cada bichinho pode ter, que consome garra (não precisa ser a mesma quantia) e a sua rede neural vai ajudar ele
a decidir quando alternar entre as habilidades."

A resposta à primeira rodada (15/12/2026), palavra por palavra:

1. Árvore: "1 [sim, o pacote], mas você pegou alguma referência externa? Achei bastante mais do mesmo [...]" (a seção 6).
2. Técnica: "Ver resposta anterior a segunda habilidade vai ser por build".
3. Resistência na arena: "Não tenho certeza disso, precisamos medir, mas cuidado ao olhar os números da arena atual, os
   personagens estão muito distante em poder de cada um, precisa medir de forma equilibrada, comparando cruzando build x
   elemento, exemplo build poder ganha de arcano, mas se o arcano tiver elementos favorável sobre o poder, muda algo? Quando vai
   comparar build equilibrada de preferência lvl 400+ todos e com set lendário fechado do seu tipo. Uma coisa que talvez vamos ter
   que mudar é a quantidade de atributo que ganha por lvl ainda mais em lendário, talvez diminuir de todos ou apenas do lendário
   ajudaria nos nos balanceio" (a seção 13).
4. Muralha: "A ideia é assim, vamos fazer as alterações e não aplicar inicialmente, então medimos, com o máximo de senarios
   possível [...] e o que não pode existir, uma combinação soberana, tanto na arena quanto na defesa quanto nos chefes. Existindo
   algo assim criamos um talento pra uma outra melhorar ou ajustamos um talento existente" (a seção 14).

O que isso pede, em régua:

| Build | Identidade (o que a ficha e a luta mostram) | O contra (onde ela sofre) | Onde o contra já mora |
|---|---|---|---|
| Golpe | o ritmo mais alto, o maior alcance, o crítico mais alto e mais forte, um alvo | a casca alta (o golpe pequeno sente mais a casca) e a esquiva | a casca relativa da arena (`petarena.through`), a esquiva da defesa (`dodge`, o esquivo), a guarda do tanque |
| Arcano | muitos estouros, em área, de longe; atravessa a casca | a imunidade e a resistência ao elemento | o protegido da defesa (1.000), a Rainha, o imune dos chefões; **na arena, nada** (seção 5.6) |
| Tanque | aguenta, puxa os outros para ele, bate com a defesa e o reflexo, ou solta umas magias | quem cura e quem tem muita vida | a Lesma, a Curandeira, o Iéti, o chefão regenerativo; na arena, o Vigor e o roubo de vida |
| Suporte | nenhum no um contra um; potencializa os outros | o um contra um | já é assim (`petsupport`); fica como está nesta revisão |

## 2. O diagnóstico, medido

### 2.1 Os três amortecedores

Cada talento passa por três contas antes de chegar à luta (`pettalents.spec_at`, `petfighter.fighter`, `petpower.band`):

1. **o grau:** o V rende `WEIGHTS[5]` = 2,2 vezes o I (o que multiplica, à potência 2,2);
2. **a potência da arena** (`petarena.SOFT`): o que multiplica o golpe, o ritmo e a vida vale à potência 0,7; o poder, 0,65; o
   alcance, 0,5. Desde o pacote 2a (14/12) a defesa luta assim também;
3. **as faixas** (`CRIT_BANDS`, `RATE_BANDS`, `REACH_BANDS`): o crítico vale um por um até 50% e depois cada ponto custa 10, 30,
   50 vezes; o alcance da arena, um por um até 32, depois 2, depois 16. Os itens somam em todas as forças, então **todo mundo
   chega na faixa cara** e o talento de quem investe rende o mesmo que nada.

| Talento (grau V) | O texto promete | Na ficha do 400 (o lutador) |
|---|---|---|
| Certeiro | +22 pontos de crítico | **+2 pontos**, junto com os +15 do Caçador (65% contra 63% dos outros) |
| Olho de águia | +78% de alcance | +19% (34,5 contra 29) |
| Ímpeto | +36% de ritmo | +24% (a potência 0,7); 2,58 golpes por segundo contra 2,00 |
| Letal | +110% no crítico | +110% (soma: não passa pela potência) |
| Vastidão | +78% de raio | +78%, que não vale nada no um contra um (a régua do triângulo) |

### 2.2 A ficha de cada build (as mesmas forças, os itens da faixa, a maré)

`bichinho_talentos_v2.py ficha`, hoje:

| Nível | Build | Golpes/s | Alcance | Crítico | +Crít. | Garra | Golpe | Poder | Vida | Guarda | Espinhos | Raio |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 120 | golpe | 2,25 | 25,4 | 51% | 0,60 | 9 | 261 | 177 | 18.142 | 0 | 0 | 1,0 |
| 120 | arcano | 1,92 | 26,8 | 51% | 0,60 | 4 | 79 | 690 | 18.142 | 0 | 0 | 1,0 |
| 120 | tanque | 1,92 | 26,8 | 51% | 0,60 | 8 | 124 | 244 | 27.592 | 0,27 | 0,28 | 1,0 |
| 400 | golpe | 2,58 | 34,5 | 65% | 1,10 | 10 | 4.028 | 1.196 | 160.459 | 0 | 0 | 1,0 |
| 400 | arcano | 2,00 | 29,0 | 63% | 0 | 1 | 713 | 3.042 | 160.459 | 0 | 0 | 2,49 |
| 400 | tanque | 1,77 | 29,1 | 63% | 0 | 7 | 1.127 | 1.617 | 409.703 | 0,53 | 0,47 | 1,0 |

A identidade que sobrou: o golpe bate mais forte (o golpe 3,6 vezes o do tanque), o arcano solta um poder por golpe (a garra 1)
e o tanque tem 2,55 vezes a vida. O ritmo, o alcance e o crítico, que o dono descreve como a cara do golpe, são quase iguais.

### 2.3 O peso de cada talento no 400 (o galho sem ele, nos seis elementos, 120 lutas por par)

`bichinho_talentos_v2.py peso`. A coluna é o quanto o galho vence o arquétipo que o vence e o que ele vence, sem o talento
(os pontos dele ficam sem gastar). "Quem tem": os 19 bichinhos vivos do nível 20 para cima (9 contas), em algum grau e no V.

| Golpe (25% / 67%) | Sem ele | Quem tem | Arcano (30% / 77%) | Sem ele | Quem tem | Tanque (27% / 74%) | Sem ele | Quem tem |
|---|---|---|---|---|---|---|---|---|
| Firme | −18 / −27 | 1 (1) | Canalizar | −19 / −38 | 6 (3) | Vigor | −20 / −48 | 7 (5) |
| Letal | −18 / −28 | 2 (1) | Brilho | −18 / −36 | 6 (3) | Espinhos | +2 / −45 | 1 (0) |
| Ponta da Lança | −24 / −8 | 0 | Fresta Arcana | −1 / −28 | 0 | Gelo | 0 / −15 | 0 |
| Ímpeto | −13 / −20 | 3 (3) | Eco arcano | −13 / −21 | 6 (3) | Casca | −6 / −7 | 8 (6) |
| Sangria | −15 / −12 | 2 (0) | Alento arcano | −1 / −16 | 2 (2) | Guarda arcana | −7 / 0 | 1 (1) |
| Duplo | −12 / −10 | 3 (2) | Selo arcano | −4 / −11 | 3 (3) | Provocar | −2 / −6 | 2 (1) |
| Ritmo de Caça | −9 / −1 | 1 (1) | o do elemento | −7 / −4 | 2 (1) | Pedra | −2 / −3 | 1 (1) |
| Certeiro | −8 / +1 | 2 (0) | Vastidão | 0 / 0 | 3 (0) | Aparo | +3 / −3 | 1 (1) |
| Olho de águia | −4 / −2 | 3 (1) | Transbordo | 0 / 0 | 2 (0) | Retomada | +2 / −3 | 1 (0) |
| Talho Rápido | 0 / 0 (sem ponto) | 1 (0) | **Foco** | **+6 / +5** | 5 (4) | | | |

A leitura:
- **o que pesa é dano bruto ou vida:** no golpe, o Firme e o Letal; no arcano, o Canalizar e o Brilho (os dois são "o poder mais
  forte"); no tanque, o Vigor e os Espinhos. É o "só +x%" que o dono sente;
- **o que é identidade não pesa:** o Certeiro, a Águia, a Vastidão e o Transbordo. Os dois do arcano não pesam porque a régua é
  um contra um: área não vale nada com um inimigo só;
- **o Foco é armadilha no 400:** o arcano já solta um poder por golpe; o Foco só deixa o poder mais fraco (`FREQ_K`);
- **no tanque, cinco de nove não mudam nada** (a Casca, o Provocar, a Pedra, o Aparo, a Retomada), e os bichinhos de verdade
  confirmam: das 22 vezes que um vivo tem talento de tanque, 15 são a Casca e o Vigor. O Gelo, que pesa, ninguém tem;
- **as escolhas únicas** dos vivos: a Lua (7), a Fúria, a Cadência e a Fênix (5 cada), a Montanha (4). São as de número maior,
  sem regra nova (o item 10 do motor único: a Montanha e a Lua dominam).

### 2.4 A arena de seis: como cada build luta de verdade

`bichinho_talentos_v2.py identidade`: dois golpes, dois arcanos e dois tanques, os elementos sorteados, até sobrar um (a Noite
é assim), 240 rodadas. "Dist. ÷ alc.": a distância mediana de cada golpe comum dividida pelo alcance de quem bateu. "Atrai": a
parte dos golpes comuns recebidos.

| Nível | Build | Vence | Dano/s | Golpe | Crítico | Poder | Espinhos | Fogo e ferida | Alvos por poder | Poderes/min | Dist. ÷ alc. | Atrai |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 60 | golpe | 11% | 140 | 32% | 45% | 12% | 2% | 6% | 1,26 | 10,7 | 0,73 | 31% |
| 60 | arcano | 22% | 117 | 6% | 9% | 72% | 3% | 4% | 1,22 | 21,9 | 0,73 | 30% |
| 60 | tanque | **67%** | 73 | 25% | 33% | 30% | 3% | 6% | 1,22 | 9,7 | 0,72 | 39% |
| 200 | golpe | 7% | 2.313 | 17% | 66% | 6% | 1% | 8% | 1,21 | 12,5 | 0,72 | 16% |
| 200 | arcano | **76%** | 3.154 | 0% | 0% | 94% | 1% | 2% | 1,27 | 74,1 | 0,72 | 24% |
| 200 | tanque | 17% | 787 | 13% | 24% | 16% | 38% | 7% | 1,22 | 9,6 | 0,74 | 59% |
| 400 | golpe | 7% | 10.959 | 13% | 61% | 3% | 1% | 22% | 1,17 | 9,1 | 0,82 | 12% |
| 400 | arcano | **70%** | 11.903 | 0% | 0% | 91% | 1% | 6% | 1,48 | 58,4 | 0,71 | 26% |
| 400 | tanque | 23% | 2.715 | 8% | 19% | 14% | 44% | 12% | 1,13 | 7,4 | 0,73 | 62% |

- **todo mundo bate da mesma distância** (0,72 a 0,82 do próprio alcance): é a regra dos 80% do andar (`walk`), o item 27;
- **o poder do arcano pega 1,2 a 1,5 alvo:** a área existe, mas pouca. O que ele tem é volume: 58 a 74 poderes por minuto (o
  item 26, "cadenciado", é o começo: 22 por minuto no 60);
- **o tanque já puxa** (atrai 59% a 62% dos golpes) e já bate com os espinhos (38% a 44% do dano dele). A identidade do tanque
  existe; o que falta é ele escolher.
- **o golpe não tem lugar no grupo** (7% de vitórias do 120 ao 400): ele vai no tanque que provoca, morre nos espinhos, e o
  arcano fecha a rodada.

### 2.5 A defesa: o muro não vê a build

`bichinho_talentos_v2.py muro`: o muro de cada kit sozinho (a média de três elementos), o 60 com os itens 280 épicos, cada leva
forçada a ter um jeito só (`--leva`):

| Leva | Golpe (praça · dunas · abismo) | Arcano | Tanque |
|---|---|---|---|
| sem jeito | 370 · 323 · 293 | 371 · 323 · 295 | 371 · 320 · 296 |
| blindado (casca +0,2) | 365 · 320 · 293 | 369 · 320 · 296 | 372 · 320 · 295 |
| esquivo (15%) | 363 · 320 · 292 | 373 · 320 · 296 | 373 · 320 · 295 |
| gigante | 359 · 318 · 285 | 360 · 322 · 288 | 364 · 319 · 285 |

O contra existe no sentido certo (o blindado tira 5 níveis do golpe e 2 do arcano; o esquivo, 7 do golpe e nenhum do arcano),
mas é miúdo: a casca da defesa é uma fração fixa (`1 − armor`) que pega o golpe e o poder do mesmo jeito, e o talento pesa de 0%
a 4% no muro (a decisão A, o item inteiro na defesa). No 120 e no 400 os três param no mesmo degrau: o protegido do 1.000 e o
marco do 2.000. **A identidade na defesa espera a etapa 3 do motor único** (o golpe único: a casca relativa ao tamanho do golpe,
`through`, e o poder sentindo menos a casca, `POWER_ARMOR`, também no lugar).

## 3. O que os jogos ensinam

- **A faixa que iguala é o problema do teto.** No Diablo II, a imunidade é a resistência acima de 100%, e só duas fontes a
  quebram, com um quinto da força: quem investe na quebra (a Convicção, o Baixar Resistência) é o único que passa. A barreira
  vale para todos, a saída é do investimento ([maxroll, imunidades](https://maxroll.gg/d2/resources/immunities);
  [Diablo Wiki, Conviction](https://diablo-archive.fandom.com/wiki/Conviction_(Diablo_II))). A faixa pessoal é a mesma ideia
  no avesso: a faixa é de todos, e o talento empurra a de quem investiu.
- **O arcano contra a imunidade, o golpe contra a casca.** O Diablo II faz do arquétipo de área (a feiticeira) a vítima dos
  imunes ao elemento dela, e a resposta é o segundo elemento ou o golpe físico de um aliado
  ([PureDiablo, imunidades](https://purediablo.com/d2wiki/Immunities)). É o protegido da defesa, que já temos.
- **Pontos mínimos no galho.** O WoW clássico abre cada camada da árvore com 5 pontos no galho e põe o talento de 31 pontos no
  topo ([Warcraft Wiki, Talent tree](https://warcraft.wiki.gg/wiki/Talent_tree)). O Last Epoch pede 20 pontos na base antes da
  maestria ([maxroll, passivas](https://maxroll.gg/last-epoch/resources/passives-and-skills)). O Grim Dawn trava as
  constelações fortes por afinidade, ganha completando as menores ([Grim Dawn, devoção](https://www.grimdawn.com/guide/character/devotion)).
  O Diablo IV pede um tanto de um atributo no raio do glifo para o bônus extra
  ([maxroll, paragon](https://maxroll.gg/d4/resources/paragon-boards)).
- **A pedra-chave muda a regra e cobra.** No Path of Exile, o Resolute Technique faz o golpe nunca errar e nunca critar
  ([poedb](https://poedb.tw/us/Resolute_Technique)); as pedras-chave são regras com contrapartida, não números
  ([PoE Wiki, passivas](https://www.poewiki.net/wiki/Passive)).
- **O tanque que bate com a defesa.** O bárbaro de espinhos do Diablo IV empilha armadura e espinhos, e o dano vem dela
  ([Icy Veins](https://icy-veins.com/d4/guides/thorns-barbarian-build)). A fraqueza conhecida: sem dano direto, sofre contra o
  que se cura.
- **Duas habilidades num recurso, decididas por regra.** No Teamfight Tactics a habilidade sai com a mana cheia, e a mana
  enche batendo e apanhando; o tanque enche mais apanhando, o conjurador ganha mana no tempo
  ([Riot, papéis e mana](https://teamfighttactics.leagueoflegends.com/en-us/news/game-updates/roles-revamped-and-item-changes/)).
  No Monster Rancher a "garra" (guts) paga técnicas de custos diferentes, e a IA escolhe a técnica pela distância e pela garra
  ([LegendCup, a IA do MR2](https://legendcup.com/mr2researchaiprocessing.php); [manual](https://www.koeitecmoamerica.com/manual/mrdx/mr2/en/3300.html)).
  Os gambits do Final Fantasy XII e as táticas do Dragon Age são "se a condição, então a ação", em ordem
  ([StrategyWiki, gambits](https://strategywiki.org/wiki/Final_Fantasy_XII/Gambits);
  [Prima, táticas](https://primagames.com/eguides/dragon-age-origins-awakening-eguide/essentials/the-party/tactics)).
  O nosso fica entre os dois: a condição é um sentido (a ocasião), e quem pesa é a rede com o humor e o que aprendeu, não uma
  lista fixa.

## 4. A escada

1. **Ajustar um número** (o Certeiro de 10 para 30 pontos, a potência 0,7 para 1): não serve. O número maior bate na mesma
   faixa e todo mundo segue igual; tirar a potência para todos reabre o "talento que soma sem fim" de 30/11.
2. **Ligar o que existe:** em parte. A regra do lendário (a defesa no golpe, `def_dmg`; o reflexo do poder, `reflect`; o poder que
   crita, `spell_crit`) já existe e vira pedra-chave sem código novo de luta.
3. **Recontextualizar:** a população "especial" da rede vira a técnica; o protegido da defesa vira a resistência da arena; a
   escolha única vira pedra-chave do galho; o puxão do combo Ímã (`pull`) e a provocação do suporte (`aid_taunt`) viram o Ímã
   do tanque.
4. **Estender:** a faixa (`petpower.band`) ganha um deslocamento por talento; o talento ganha `need` (os pontos no galho); a rede
   ganha um sentido (a ocasião). **É aqui que a proposta para.**
5. **Criar:** a técnica é a única coisa nova de verdade (uma ação a mais na luta). Ela entra na família "o golpe e o poder do
   bichinho" e, em troca, saem sete talentos (seção 5) e a escolha única vira pedra (seção 5.7, se o dono quiser).

## 5. A árvore v2

### 5.1 As regras

- **A faixa pessoal** (o degrau 4): `petpower.band(raw, bands, unit, shift)`. O talento soma `crit_band` (pontos de crítico) ou
  `reach_band` (alcance) e desloca os topos da faixa só para ele. A pressa do Ímpeto (`haste`) e o longe da Águia (`far`)
  multiplicam fora da potência da arena: valem inteiros. Nada muda para quem não investe.
- **As pedras-chave:** duas por galho, a primeira pede 20 pontos no galho, a segunda 40, cada uma custa 4 pontos e tem um grau
  só. Mudam a regra e cobram (seções 5.2 a 5.4).
- **O galho puro fecha nos 80:** oito talentos (72 pontos) e as duas pedras (8). O tanque fecha com 62 e tem 18 para as magias
  (o híbrido do dono). Quem quer misturar abre mão de uma pedra.
- **O risco do híbrido, medido:** o Vigor é o talento mais forte do jogo (−48 no tanque sem ele). Numa rodada do protótipo em que
  o golpe punha os 7 pontos que sobravam no Vigor, o tanque caiu de 75% para 33% contra o golpe. **A trava recomendada:** o grau
  III em diante de um talento pede 20 pontos no galho dele (as camadas do WoW clássico). O híbrido leva os graus I e II de fora.
- **Fica:** os graus I a V, os nós de atributo (`GATES`), as variantes do V, o refazer.

### 5.2 O golpe: rápido, de longe, um alvo, crítico

| Talento | Hoje | v2 | Degrau |
|---|---|---|---|
| Firme | golpe +25%, poder −20%, tira garra | igual (tirar garra é a resposta do golpe ao arcano) | — |
| Letal | crítico +50% | igual | — |
| Ímpeto | ritmo +15% (potência 0,7), poder um golpe depois | **pressa +20% inteira**, o golpe 8% menor, poder um golpe depois: mais golpes, menores, que sentem mais a casca | 4 |
| Certeiro | +10 pontos de crítico (vira 2) | **+5 pontos e a faixa do crítico 5 pontos mais larga** (o V: 11) | 4 |
| Olho de águia | alcance +30% (potência 0,5) | **longe +15% inteiro, faixa do alcance 2 mais larga** | 4 |
| Ponta da Lança | a fresta do crítico, 0,2636 (V: 58%) | **0,22** (V: 48%): com o crítico maior, a fresta menor segura o tanque | 1 |
| Duplo | 1 em 5 dobra | **funde o Ritmo de Caça:** 1 em 10 dobra, e acertos seguidos no mesmo alvo somam (um alvo) | 3 |
| Sangria | ferida de 25% | **funde o Talho Rápido:** o crítico adianta a ferida | 3 |
| **Atirador** (pedra, 20) | — | fica na ponta do alcance e recua sem perder o ritmo; colado (menos de meio alcance) bate 30% mais fraco; **escolhe o alvo**: não cai na Provocação e vai no mais frágil ao alcance (a correção do detector, seção 14) | 4 |
| **Execução** (pedra, 40) | — | crítico +60%; vida −10% | 2 (o número do Letal) |
| *Precisão* (pedra 40, alternativa) | — | nunca erra (a esquiva não pega), nunca crita: o golpe que desistiu do crítico para vencer o esquivo (o Resolute Technique) | 4 (não medida) |

### 5.3 O arcano: muitos estouros, em área, contra a casca

| Talento | Hoje | v2 | Degrau |
|---|---|---|---|
| Canalizar | poder +35%, golpe −20% | **funde o Brilho:** poder +75% no grau I (o efeito dos dois), golpe −20% | 3 |
| Eco arcano | 1 em 4 repete pela metade | igual | — |
| Foco | o poder um golpe antes | igual, e a armadilha do 400 fica dita na ficha (o que passa de um por golpe vira força, `GARRA_OVER`) | — |
| Fresta Arcana | atravessa a guarda | igual | — |
| Vastidão | raio +30% | igual (vale na arena de muitos, na defesa e nos chefões; no um contra um, nada) | — |
| o do elemento | estica o efeito | igual | — |
| Selo arcano | o segundo poder no mesmo alvo | igual (fica para fechar os 80; o candidato a sair na implementação) | — |
| Transbordo | a sobra passa para outro | igual | — |
| Alento arcano | cura com o poder | **sai** (−1 / −16; 2 bichinhos, os pontos voltam) | — |
| **Lançador** (pedra, 20) | — | conjura 50% mais vezes, cada estouro 15% menor (a conta sobe 28%): "muita magia" (o item 26) | 4 |
| **Sobrecarga** (pedra, 40) | — | o poder crita (a regra do lendário, metade da chance do crítico); vida −10% | 2 |

### 5.4 O tanque: aguenta, puxa, bate com a defesa

| Talento | Hoje | v2 | Degrau |
|---|---|---|---|
| Casca | guarda +10% | igual | — |
| Vigor | vida +10%, regenera | **funde a Retomada** (cura o que perdeu preso) | 3 |
| Espinhos | devolve 15% | igual (a trava de 11/12) | — |
| Provocar | chama os outros | igual | — |
| Pele gelada | quem bate fica lento | **funde a Pele de pedra** (a lentidão em volta) | 3 |
| Guarda arcana | segura mais poder, menos golpe | igual (a resposta escolhida ao arcano) | — |
| Aparo | prepara o golpe depois da pancada | **sai, e vira o Bastião** (o item 7: a defesa no golpe, com contrapeso) | 2 |
| **Bastião** (pedra, 20) | — | o golpe soma 40% da defesa (`def_dmg`, a regra do lendário); bate 15% mais devagar | 2 |
| **Muralha** (pedra, 40) | — | devolve 3% do poder (`reflect`, a regra do lendário); bate 10% mais devagar | 2 |
| magias (18 pontos) | — | o Canalizar e o Foco: o tanque híbrido do dono | — |

A Muralha foi medida em três doses: com 15% de reflexo, o arcano cai para 35% contra o tanque e o tanque vira dominante (vence
os dois); com 5%, 58%; com 3%, de 63% a 66%. O reflexo é a pedra mais perigosa da proposta.

### 5.5 O suporte

Fica como está. A técnica dele é a ajuda que já gasta a garra (`petsupport`, `cast_aid`); nenhuma pedra nesta revisão.

### 5.6 A resistência elemental na arena

Hoje, na arena, o elemento só pesa ±8% (`EDGE`) e a Guarda arcana do tanque. O contra que o dono pede para o arcano não existe.
Três jeitos:

- **A. O mesmo elemento resiste ao poder** (o protegido da defesa, na dose da arena; o degrau 3): o poder no bichinho da mesma
  natureza de quem soltou pega 80%. Medido no protótipo: o arcano contra o tanque do mesmo elemento cai de 71% para 61%, e o golpe
  contra o arcano do mesmo elemento sobe de 80% para 97%. **A régua de hoje mede o espelho** (os dois lados do mesmo elemento),
  então ela vê o pior caso; a matriz (`bichinho_matriz.py`) mede o resto.
- **B. A Guarda arcana vira "resistência":** o tanque que quer o contra do arcano escolhe (já é assim; o protótipo mantém).
- **C. Nada novo na arena:** a imunidade é da defesa e dos chefões (o protegido, a Rainha). O arcano sofre onde o PvE é dele.

**A recomendação: C agora, A depois da matriz.** A resistência do espelho penaliza quem joga com um elemento só, que é o
começo de todo mundo; e a Guarda arcana (B) já é o contra escolhido.

### 5.7 As escolhas únicas viram pedras (opcional)

As escolhas únicas (`PATHS`, uma por talento completo) são hoje +25% e +60% sem regra, e duas dominam (a Montanha, a Lua). O
passo natural é a pedra substituir a escolha: as seis vagas viram as pedras do galho (duas a quatro por galho, cada uma com o
`need` dela), e a escolha volta no refazer pago como hoje. Junta dois sistemas num (o orçamento de complexidade). **Não está no
protótipo:** ele mede as escolhas de hoje por cima.

## 6. As habilidades (refeito em 15/12/2026, depois da resposta do dono)

> **O dono (15/12/2026):** "Achei bastante mais do mesmo, exemplo que esperava ver, arcano soltando poder em mais que um alvo ao
> mesmo tempo com redução de dano ou não, pro golpe talvez depois de x ataque em um mesmo alvo ele entra em modo fúria e passa a
> gastar garra pra dar um golpe mais forte e não solta poder, o tank fica com pele de pedra, dá um dash e estuna quem tá no lugar
> alvo por x segundos [...] gasta garra com cooldown mas que dá um efeito diferenciado, podendo ter lvl pra melhorar elas ou único
> que só desbloqueia." E: "a segunda habilidade vai ser por build".

A primeira versão (a Rajada, a Chuva, o Ímã) e as pedras eram multiplicadores com outro nome. Aqui cada habilidade muda **o que o
bichinho faz**: anda para outro lugar, muda de modo, deixa de soltar o poder, espera para acertar, pega vários. Todas estão no
código, desligadas (`cardline/petskills.py`, `ON = False`), e medidas na régua equilibrada (seção 13).

### 6.1 As regras de todas

- **Por build** (o dono): cada build tem um cardápio de três (`petskills.MENU`); o bichinho leva **uma**, a que quem joga
  escolher (`state["skill"]`). Sem escolha, a primeira do cardápio.
- **Nó único que destrava:** a habilidade abre com 10 pontos no galho (`NEED`). Não há "grau da habilidade" à parte: **os graus
  vêm dos talentos que já existem** e que hoje só somam um número (`FEED`, o degrau 3, recontextualizar). O Letal deixa a Fúria
  mais forte; a Vastidão abre o Meteoro; o Provocar alarga a Investida. O talento que não pesava passa a pesar na habilidade.
- **Garra e recarga:** cada uma gasta a garra (em vezes o preço do poder) e tem um tempo de recarga. O poder segue saindo sozinho
  com a garra cheia; a habilidade sai quando a rede escolhe o "especial" (a população "Golpe especial", que já existe) e ela está
  pronta. As que "guardam" (o Meteoro, de dois poderes) seguram o poder enquanto o especial dura.
- **A rede decide pela ocasião:** um sentido novo (`ocasiao`, oito neurônios no fim dos sentidos), lido de um jeito por
  habilidade (a coluna "Quando"), ligado ao "especial" (+1,2) e contra o "ataca" (−0,3). O humor segue pesando (o foco e o
  brincalhão puxam o especial, o cansado puxa a hesitação), e o elogio e a bronca ensinam a ligação, como as outras da luta.
- **Na página:** a habilidade fica na Ficha (o nome, a garra, a recarga e o que os talentos somam), escolhida na árvore (o nó da
  build, com o cardápio). A reprise ganha `skills` (o tempo, quem, qual, quantos pegou) e, nos modos, a marca do tempo dele
  (`fx`: a fúria, o leque, o avatar, o aviso do meteoro). O desenho de cada uma é do `bichinho-arte` (abaixo, o que mostrar).

### 6.2 O cardápio

| Build | Habilidade | O que faz | Garra · recarga | Os graus (os talentos que a alimentam) | O contra natural | Quando (a ocasião) | De onde vem |
|---|---|---|---|---|---|---|---|
| Golpe | **Fúria** (a ideia do dono) | Depois de 5 acertos seguidos no mesmo alvo, entra em fúria por 6 s: cada golpe gasta 1 de garra e bate 50% mais forte e 20% mais rápido, e **o poder não sai**. Trocar de alvo ou acabar a garra encerra | nada para entrar (a sequência é o preço) · 10 s | Letal (+5% por grau), Duplo (−0,2 acerto por grau), Ímpeto (+0,3 s por grau) | **a esquiva** (cada erro zera a sequência) e **a Provocação** (troca o alvo e acaba a fúria) | os acertos seguidos no alvo | Frenzy (Diablo II), Enrage e Recklessness (WoW), Bloodthirst |
| Golpe | **Tiro certeiro** | Para e mira 0,8 s; o tiro não erra, sempre crita e bate 80% mais forte. Atordoado enquanto mira, perde o tiro | 1 poder · 8 s | Certeiro (+10% por grau), Águia (−0,04 s de mira por grau) | **a casca e a guarda** (é um golpe só, e a guarda segura); o atordoamento (a Investida do tanque) | o alvo que ele erra (o esquivo) e o ferido | Guided Arrow (Diablo II), Aimed Shot (WoW) |
| Golpe | **Cambalhota** | Salta para trás, para longe de quem chegou perto, e o golpe seguinte crita | meio poder · 6 s | Águia (+1 de salto por grau) | quem tem mais alcance que ele, e o Brado (puxa de volta) | alguém a menos de meio alcance | Tumble (Vayne, LoL), Leap (Diablo II) |
| Arcano | **Leque** (a ideia do dono) | Por 6 s, cada poder sai em até 3 inimigos ao mesmo tempo, cada um com 60% da força | 1 poder · 12 s | Eco arcano (+0,2 alvo por grau), Vastidão (+2% por grau) | **um alvo só** (no um contra um, é 60% de um poder) e a imunidade (cada estouro é do elemento) | dois ou mais no alcance | Multiple Projectiles (PoE), Chain Lightning e Multishot (Diablo II), o "+1 projétil" dos sobreviventes (Vampire Survivors, Brotato) |
| Arcano | **Meteoro** | Guarda dois poderes e chama um meteoro no ponto do alvo: cai 1 s depois, 60% mais largo e 2,4 vezes mais forte | 2 poderes · 10 s | Vastidão (+8% de raio por grau), Transbordo (+0,1 por grau) | **quem anda rápido** (sai de baixo) e a imunidade | os inimigos juntos perto do alvo | Meteor (Diablo II, Path of Exile) |
| Arcano | **Avatar do elemento** | Por 6 s, todo golpe vira um pequeno estouro do elemento (45% do poder, em área), e o poder não sai: "muita magia" | 1 poder · 15 s | Canalizar (+2% por grau), Foco (+0,3 s por grau) | **a imunidade e a resistência** (tudo é do elemento), a guarda arcana | inimigos ao alcance | Avatar of Fire (Path of Exile), Combustion e Metamorphosis (WoW) |
| Tanque | **Investida de pedra** (a ideia do dono) | Vira pedra (segura 40% a mais por 1,5 s), salta até o alvo e atordoa quem está a 9 do ponto por 1 s | 1 poder · 10 s | Pele gelada (+0,06 s por grau), Provocar (+0,6 de raio por grau), Casca (+3% por grau) | **a cura e a vida grande** (ela não mata: abre a janela para os outros) | o alvo batendo de fora do alcance dele, ou um amigo apanhando | Charge e Shockwave (WoW), Leap Slam (PoE), Unstoppable Force (Malphite, LoL) |
| Tanque | **Brado** | Puxa quem está a até 24 para perto, chama todos para ele por 3 s e segura 15% a mais nesse tempo | meio poder · 12 s | Provocar (+1,5 de alcance por grau), Casca (+2% por grau) | quem não precisa chegar perto (o arcano de longe pega de qualquer jeito) e a cura | um amigo apanhando | Challenging Shout (WoW), Frenzying Taunt (Rammus, LoL) |
| Tanque | **Carapaça** | Uma casca segura o dano por 4 s (até um quarto da vida) e, quando acaba, estoura em volta com 70% do que segurou (a correção do detector; era 100%): o dano do tanque vem do que ele aguentou | 1 poder · 14 s | Guarda arcana (+2% de teto por grau), Espinhos (+10% do estouro por grau) | **quem não bate nele** (sem dano levado, nada estoura) e quem se afasta | muitos batendo nele, a vida caindo | Molten Shell (Path of Exile), Holy Shield (Diablo II) |

**Ficam fora, por ora:** o suporte (a ajuda dele já gasta a garra, `petsupport`) e as variações que o dono abriu ("pode haver mais
desses estilo"): o Ferrão (cada golpe tira uma fração da vida máxima, a resposta do golpe à vida grande; o W da Kog'Maw no LoL) e o
Lampejo (o arcano some e reaparece longe, o Teleport do Diablo II). Entram quando a régua mostrar a falta.

**O que o `bichinho-arte` desenha:** a Fúria (o bichinho vermelho, com os riscos mais rápidos, enquanto dura), o Tiro (a mira
parada, a linha que acerta), a Cambalhota (o salto para trás), o Leque (o poder que sai em três), o Meteoro (o círculo do aviso e
a queda), o Avatar (o corpo na cor do elemento), a Investida (o salto de pedra e as estrelas do atordoado), o Brado (as linhas que
puxam), a Carapaça (a casca que racha e estoura). E o nó da habilidade na árvore, com o cardápio.

### 6.3 Como mede

`scripts/bichinho_equilibrio.py --habilidades`: cada célula da régua equilibrada vira três (a build, o elemento e a habilidade):
63 contra 63 no um contra um, e a arena de seis com elas. A defesa e os chefões ainda não têm as habilidades (a etapa 5b); lá a
régua mede a árvore v2 sem elas.

## 7. As medidas da primeira rodada (14/12, a régua de sempre, a técnica de antes)

**O triângulo** (`bichinho_talentos_v2.py triangulo`, 240 lutas por par, os seis elementos, as mesmas forças): tanque>golpe ·
golpe>arcano · arcano>tanque. A meta: 50–85 no 60, 55–85 no 120, 60–85 no 200, 65–80 no 400.

| Nível | Hoje | v2 sem a técnica | v2 com a técnica (primeira dose) |
|---|---|---|---|
| 60 | 58 · 92 · **8** | 60 · 72 · 52 | 34 · 90 · 53 |
| 120 | 82 · 77 · 43 | 91 · 53 · 67 | 83 · 70 · 68 |
| 200 | 85 · 53 · 72 | **99** · 52 · 65 | **99** · 65 · 68 |
| 400 | 75 · 67 · 77 (ok) | **73 · 70 · 66 (ok)** | 57 · 80 · 71 |

**A ficha do 400** (a maré): o golpe 3,12 golpes/s (era 2,58), alcance 37,1 (34,5), crítico 75% (65%), crítico +1,70; o arcano 3,01
estouros/s (2,00), poder 2.526 cada (3.042), raio 2,49; o tanque 1,36 golpe/s (1,77), poder 3.003 (1.617: as magias), vida
376.804 (409.703). Os outros dois ficam nos 63% de crítico: **a diferença de 2 pontos virou 12**.

**A arena de seis** (vitórias golpe / arcano / tanque, 240 rodadas):

| Nível | Hoje | v2 sem a técnica | v2 com a técnica | e o Atirador escolhendo o alvo |
|---|---|---|---|---|
| 60 | 11 / 22 / 67 | 16 / 25 / 59 | 27 / 46 / 27 | — |
| 120 | 7 / 19 / 74 | 8 / 25 / 66 | 15 / 32 / 52 | — |
| 200 | 7 / 76 / 17 | 9 / 70 / 21 | 6 / 72 / 21 | 5 / 46 / 49 |
| 400 | 7 / 70 / 23 | 13 / 61 / 26 | 12 / 62 / 26 | 8 / 42 / 50 |

**A defesa:** o muro dos três kits com a v2 (o 60, cada leva) fica igual ao de hoje (±4 níveis em todos os casos; seção 2.5). A
v2 não piora a defesa e também não a separa.

**As peças, uma por vez no 400** (o que cada uma faz no triângulo): só a faixa pessoal, 68 · 79 · 75 (na meta); a faixa sem a
Águia, 69 · 74 · 75; sem o Certeiro, 76 · 73 · 75. Com o Brilho fora e o Canalizar só um pouco maior (1,4 no grau I), o arcano cai
para 20% contra o tanque: a fusão tem de levar o efeito dos dois. A Ponta da Lança em 0,22 leva o tanque contra o golpe de 57%
para 74%.

## 8. O que fica aberto (e por quê)

- **O golpe em grupo:** na arena de seis ele fica de 0,31 a 0,54 do esperado em toda régua. Ele é a build do um contra um e dos
  chefões. Se o dono quiser o golpe vivo na Noite, o próximo passo é dar a ele um jeito de sobreviver no grupo (a Cambalhota mais
  barata, ou o Atirador escolhendo também quem está batendo nele), medido na arena de seis.
- **A arena de seis no 600** ainda tem três células perto do dobro (o tanque da brasa, o arcano da maré com o Leque), no limite
  do ruído de 1.000 rodadas. Refazer com 2.000 antes de ligar.
- **As habilidades na defesa e nos chefões** (a etapa 5b): a regra do motor único pede a mesma habilidade nos três campos. Até lá,
  o detector mede a defesa e os chefões pela árvore v2 sem elas.
- **A defesa não vê a build:** espera a etapa 3 do motor único (a casca relativa ao tamanho do golpe). E o protegido hoje pune o
  tanque, não o arcano (seção 13.4).
- **O tanque no meio do caminho** (rodada 1: 91% e 99% contra o golpe no 120 e no 200) ainda não foi medido na régua equilibrada,
  que é só do 400 e do 600.

## 9. As etapas (cada uma num commit, com o antes e o depois)

Feitas no branch `talentos-refazer` (sem push, desligadas no jogo):
- `1c7431e`: a árvore v2 e as habilidades no código (`petskills`), com os testes;
- `4840f64`: a régua equilibrada e a régua da identidade (`bichinho_equilibrio.py`, `bichinho_talentos_v2.py`);
- `abc8337`: as correções do detector (o Atirador escolhe o alvo, a Carapaça a 70%).

Para ligar, na ordem:
1. **As habilidades na defesa e nos chefões** (a etapa 5b), com a régua de cada campo.
2. **A régua no meio** (o 120 e o 200 na régua equilibrada) e a arena de seis do 600 com 2.000 rodadas.
3. **A árvore v2 no jogo** (`TREE_VERSION` 5, o refazer completo grátis; a seção 10) e a escolha da habilidade na tela da árvore.
4. **As habilidades no jogo**, com o desenho do `bichinho-arte`, o manual, o contrato e o BALANCE.
5. **A defesa vê a build:** a etapa 3 do motor único.
6. **As escolhas únicas viram pedras** (se o dono quiser).

## 10. A migração, o manual, o contrato, a página e o BALANCE

- **Quem já tem pontos:** `TREE_VERSION` 5 e um refazer completo grátis (o mesmo da versão 4, em 03/12: `full_reset`), que devolve
  os talentos e as escolhas únicas. Os pontos dos talentos fundidos vão para o talento que ficou (o Brilho para o Canalizar, até o
  V; o que passar volta como ponto livre); os dos que saem voltam livres. **Nada do que a build investiu se perde:** os pontos
  voltam e o refazer não custa.
- **O manual** (`petmanual.py`): as seções dos talentos, das escolhas únicas e da luta (a técnica e a garra dela);
  `scripts/manual_bichinho.py --conferir`.
- **O contrato** (`petopenapi.py`): a ficha ganha `tecnica` e as pedras; a árvore, o `need`; a reprise, `techs`. Sobe a `VERSION`.
- **A página:** a árvore com as pedras e a trava; a Ficha com a técnica; a reprise com a técnica (o `bichinho-arte`).
- **O BALANCE** (`petmetrics`): sobe em cada etapa; as métricas ganham a técnica (quantas, de quem, quantos alvos) e a escolha da
  rede (`rede`, `aplica:arena:especial` já existe).
- **O mapa** (`docs/bichinho-mecanicas.md`): a família "o golpe e o poder do bichinho" ganha a técnica; a árvore, as pedras.

## 11. O que o dono decide

Decidido em 15/12: o pacote da árvore (sim), a segunda habilidade por build, e medir tudo antes de ligar, sem combinação soberana.

1. **O cardápio das habilidades** (seção 6.2; três por build, uma por bichinho, destrava com 10 pontos no galho, os graus vindos
   dos talentos de hoje): **recomendo como está**, com as três ideias dele no centro (a Fúria, o Leque, a Investida).
2. **As duas correções do detector** (o Atirador escolhe o alvo; a Carapaça a 70%): **recomendo sim.** Sem elas, o arcano lidera a
   arena de seis; com elas, nenhuma combinação lidera dois campos no 400 nem no 600.
3. **A alavanca da força do nível:** ela não equilibra as builds nem mexe no muro; ela encurta a distância entre raridades.
   **Recomendo não mexer agora** (a raridade "vale a vida toda" é trava dele, e mexer pede a conversão de quem já tem). Se ele
   quiser encurtar a distância, a dose medida é só no lendário, pela metade (a lendária vence a comum em 71% a 74%, era 93% a 100%).
4. **O golpe fraco em grupo** (0,33 na arena de seis): **recomendo aceitar por ora** como identidade (o golpe é a build do um contra
   um e dos chefões) e decidir depois da etapa 5b, com a Noite medida.
5. **O imune que pune o tanque e não o arcano** (seção 13.4): uma decisão de desenho da defesa, para a etapa 3 do motor único.
6. **A resistência elemental na arena:** a régua cruzada mostra que o elemento a favor não vira o par; **recomendo não criar.**

## 12. As réguas e o código

- **A régua equilibrada:** `PYTHONPATH=. python scripts/bichinho_equilibrio.py conjuntos matriz seis muro chefoes raridade
  --niveis 400,600 [--v2] [--habilidades] [--item-forca K] [--nivel-forca K] [--so-lendario] [--mexe leque.k=0.45]
  [--ajuste chave=valor] --saida ARQ.json`, e o detector: `... soberana --ler ARQ.json`. A matriz com as habilidades (63 células)
  leva uns 10 minutos por nível com 14 processos.
- **A régua da identidade:** `PYTHONPATH=. python scripts/bichinho_talentos_v2.py ficha identidade peso muro triangulo escolha
  [--v2 | --pecas faixas,fusoes,pedras,habilidades]`.
- **O código:** `cardline/petskills.py` (a chave, o cardápio, os graus, a árvore v2, o sentido da ocasião); os ganchos em
  `petpower` (a faixa com deslocamento), `petfighter` (a ficha: a pressa, o longe, as faixas pessoais, o Lançador, a habilidade) e
  `petarena` (as habilidades, o Atirador). Os testes: `tests/test_pet.py` (a chave desligada, o cardápio e os graus, o que cada
  habilidade faz na luta).

## 13. A régua equilibrada (15/12/2026)

`scripts/bichinho_equilibrio.py`. Os números da arena de hoje não servem de régua: os bichinhos de verdade estão muito longe um do
outro em força (o dono). Aqui ninguém é de verdade.

### 13.1 Como é montada

- **A célula:** uma build (golpe, arcano, tanque) num elemento (os seis e o sem elemento): 21 células; com as habilidades, cada
  célula vira três (63).
- **Todos iguais no resto:** o nível 400 e o 600; o bichinho lendário (as forças de cada nível pela raridade, `pet.level_gain`: 2,5
  por nível); as forças treinadas iguais (`equilibrado`); os talentos pela árvore (a de hoje ou a v2); as seis peças lendárias no
  nível da faixa (1.960 e 2.940), a qualidade média, a pedra do elemento dele (`petgear.MATCH`) e **o conjunto do tipo dela**.
- **O conjunto do tipo:** cada conjunto lendário tem uma build (`petgear.SETS`). A régua mediu cada um contra as outras duas builds
  sem conjunto, nos seis elementos, e ficou com o melhor de cada:

  | Build | Conjuntos do tipo (a vitória contra as outras duas) | O escolhido |
  |---|---|---|
  | Golpe | Dunas 73% · Vulcão 72% · Praça 69% · Pico 59% | **Dunas** (a ferida, o crítico mais forte, o golpe +20% e o crítico) |
  | Arcano | Abismo 71% · Gruta 69% · Cidadela 67% · Pântano 64% | **Abismo** (o roubo de vida, o poder, o eco) |
  | Tanque | Bosque 62% · Pedreira 57% · Geleira 54% · Praia 53% · Forte 51% | **Bosque** (a regeneração, a vida, os espinhos) |

- **As partes:** o um contra um (cada par de células, 16 lutas, metade com os papéis trocados), a arena de seis (seis células
  sorteadas a cada rodada, até sobrar um; 600 a 2.000 rodadas), o muro (cada célula sozinha, **sem os degraus da defesa**: os
  graus dos marcos e o protegido param todo mundo no mesmo nível, então a régua tira os dois e força um jeito de leva em toda leva:
  sem jeito, blindado, esquivo, regenerando, imune) e os doze chefões de evento (nivelados: a única luta que já iguala as forças).

### 13.2 O um contra um, cruzado

O triângulo (tanque>golpe · golpe>arcano · arcano>tanque, a média de todas as combinações de elemento):

| Nível | Hoje | Árvore v2 | Árvore v2 com as habilidades |
|---|---|---|---|
| 400 | 70% · 73% · 74% | 57% · 85% · 79% | **67% · 78% · 73%** |
| 600 | 70% · 71% · 70% | — | **64% · 79% · 73%** (com as correções da seção 14; 10 lutas por par) |

**O elemento a favor muda o par?** A vitória de quem deve vencer, pela relação do elemento dele com o do outro (400):

| Par | Hoje: a favor · contra · neutro · o mesmo | Com as habilidades |
|---|---|---|
| tanque > golpe | 76% · 61% · 72% · 63% | 72% · 61% · 67% · 68% |
| golpe > arcano | 81% · 67% · 73% · 71% | 85% · 72% · 79% · 79% |
| arcano > tanque | 78% · 60% · 72% · 75% | 81% · 60% · 73% · 74% |

**Não vira.** O elemento contra tira de 10 a 18 pontos, e quem deve vencer segue vencendo (de 60% a 72%). Na mesma build, o
elemento a favor vence de 57% a 61% (o tanque é o avesso: o elemento a favor perde 54% a 60%, porque o tanque do elemento forte
tem o golpe mais forte contra os espinhos do outro). É o que o dono já tinha escrito em 11/12 ("pender pode, dominar não").

**A árvore v2 sem as habilidades** passa da meta (o golpe vence o arcano em 85%, o tanque vence o golpe só em 57%): com o
conjunto lendário do golpe (o crítico mais forte das Dunas) por cima da faixa pessoal, o golpe fica forte demais no um contra
um. **As habilidades devolvem o triângulo:** a Investida e o Brado do tanque alcançam o golpe que fica longe, e o Meteoro e o
Leque dão ao arcano o que fazer contra ele.

As mais fortes com as habilidades (a vitória média contra as 63): o golpe da maré com a Fúria 67%, o tanque da brasa com a
Carapaça 65%, o golpe da folha e o da brasa com a Fúria 65% e 64%; as mais fracas: o arcano da brasa e o do raio com o Avatar,
32% e 34%, e o tanque da rocha e o da folha com a Investida, 35% e 36%.

### 13.3 A arena de seis

A vitória em vezes a esperada (1 = um sexto das rodadas em que a célula entrou), por build:

| Régua | Golpe | Arcano | Tanque | Acima do dobro |
|---|---|---|---|---|
| Hoje, 400 | 0,38 | **1,91** | 0,70 | 4 (arcano da maré 2,57, sem elemento, rocha, folha) |
| Hoje, 600 | 0,40 | **2,05** | 0,60 | 5 arcanos |
| Árvore v2, 400 | 0,34 | **2,03** | 0,62 | 5 arcanos (maré 2,85) |
| Com as habilidades, 400 | 0,54 | **1,78** | 0,68 | 8 (o Leque e o Meteoro: o arcano da rocha com o Leque 2,68) |
| Com as habilidades e as correções (seção 14), 400 | 0,33 | 1,23 | 1,43 | **nenhuma** (a maior, 1,99) |

O arcano manda na arena de seis em toda régua: o poder dele não leva espinho, e a Provocação manda os golpes para os espinhos do
tanque. O golpe é a build do um contra um e dos chefões; em grupo, ele fica de 0,33 a 0,54 do esperado.

### 13.4 O muro, por jeito de leva

O 400, a Praça, sem os degraus; a média geométrica das sete células de cada build, em níveis:

| Build | Sem jeito | Blindado | Esquivo | Regenerando | Imune (um em dois) |
|---|---|---|---|---|---|
| Golpe, hoje · v2 | 2.345 · 2.338 | 2.344 · 2.341 | 2.341 · 2.340 | 2.343 · 2.341 | 2.345 · 2.334 |
| Arcano, hoje · v2 | 2.375 · 2.386 | 2.375 · 2.382 | 2.374 · 2.382 | 2.371 · 2.381 | 2.370 · 2.369 |
| Tanque, hoje · v2 | 2.320 · 2.320 | 2.317 · 2.323 | 2.315 · 2.322 | 2.317 · 2.324 | **7 · 11** |

- **A defesa não separa as builds** (2% entre a melhor e a pior), e o jeito da leva quase não mexe: a casca e a esquiva da defesa
  pegam o golpe e o poder igual (a fração fixa, `1 − armor`). O contra que o dono descreve (o golpe sofre com a casca e a esquiva)
  só aparece quando a defesa usar a casca da arena (`through`: o golpe pequeno sente mais), a etapa 3 do motor único.
- **O imune pega o tanque, não o arcano:** com o protegido em toda leva, o tanque sozinho para no nível 1 a 11 (ele fica batendo
  no protegido do elemento dele), e o golpe e o arcano passam como sem ele. O dono pediu o contrário (o arcano sofre com a
  imunidade). Na defesa de verdade o protegido só aparece do 1.000 em diante, um em quatro, e a resposta pensada é um amigo de
  outro elemento; mas, hoje, quem mais sofre com ele é quem tem menos dano.
- No 600, igual (3.458 · 3.482 · 3.435 sem jeito; o tanque 5 no imune).

### 13.5 Os chefões de evento (nivelados)

O dano de cada célula sozinha no chefão, em vezes a média das 21, na média dos doze:

| Régua | Golpe | Arcano | Tanque | Chefões liderados (golpe · arcano · tanque) |
|---|---|---|---|---|
| Hoje (400 e 600: nivelado, o mesmo) | **2,37** | 0,57 | 0,05 | 12 · 0 · 0 |
| Árvore v2 | **1,95** | 0,99 | 0,06 | 10 · 2 (o Kraken e a Sombra) · 0 |

Hoje o golpe lidera os doze, inclusive os três anti-golpe (o Kraken, a Gosmatriz, a Sombra). Com a v2, o arcano passa a liderar
dois dos anti-golpe, como a ficha dos chefões pede (`docs/bichinho-chefoes-identidade.md`: "a guarda alta, o arcano é a
resposta"); a Gosmatriz segue do golpe. O tanque sozinho não tira nada (é a build que segura: no chefão, ele vale na sala).

### 13.6 A alavanca: a força do nível e a do item

O dono: "talvez vamos ter que mudar a quantidade de atributo que ganha por lvl, ainda mais em lendário, talvez diminuir de todos
ou apenas do lendário". Há duas leituras, e as duas foram medidas no 400, na árvore de hoje:

- **a força do nível pela raridade do bichinho** (`pet.MON_RARITIES[...]["level"]`: o lendário ganha 2,5 em cada força por nível,
  o comum 1);
- **a força do item lendário** (`petgear.PCT["lendario"]`: o lendário soma 60% da força treinada no atributo principal).

Como toda célula é lendária e veste lendários, "só do lendário" e "de todos" são a mesma régua entre as builds; a diferença
aparece entre bichinhos de raridade diferente (a última tabela).

| Variante | Um contra um | Arena de seis (golpe · arcano · tanque) | Muro sem jeito (golpe · arcano · tanque) | Soberanas |
|---|---|---|---|---|
| Hoje (100%) | 70% · 73% · 74% | 0,38 · 1,91 · 0,70 | 2.345 · 2.375 · 2.320 | o arcano da maré |
| O item lendário a 75% | 70% · 72% · 73% | 0,38 · 1,98 · 0,63 | 2.340 · 2.370 · 2.319 | quatro arcanos na arena de seis |
| O item lendário a 50% | 73% · 74% · 74% | 0,41 · 1,90 · 0,68 | 2.334 · 2.365 · 2.316 | o tanque da brasa (um contra um), dois arcanos |
| A força do nível a 75% | 74% · 70% · 74% | 0,34 · 1,96 · 0,69 | 2.340 · 2.371 · 2.317 | cinco arcanos na arena de seis |
| A força do nível a 50% | 78% · 70% · 78% | 0,36 · 2,02 · 0,61 | 2.325 · 2.362 · 2.313 | quatro arcanos na arena de seis |

**A alavanca não equilibra as builds:** o triângulo fica de 70% a 78%, e a arena de seis segue do arcano em todas. **Ela também
não mexe no muro** (menos de 1%): o muro é do poder do item (`petgear.GROWTH` por nível do item), não das forças. Cortar a força
do nível pela metade empurra o triângulo para cima (78%), porque a faixa pessoal e as faixas de todos passam a pesar mais.

**Onde ela mexe é na distância entre os bichinhos** (a lendária contra a comum, a mesma build, o mesmo elemento, os mesmos itens,
24 lutas por par nos seis elementos):

| Variante | Força treinada (lendária · comum) | A lendária vence (golpe · arcano · tanque) |
|---|---|---|
| Hoje | 6.912 · 3.318 | 100% · 93% · 93% |
| A força do nível a 50% em todos | 3.918 · 2.124 | 99% · 93% · 88% |
| A força do nível a 50% só no lendário | 3.918 · 3.318 | **74% · 71% · 73%** |

O nível pela raridade sozinho já decide a luta entre iguais em tudo o mais. **Cortar só a do lendário** (de 2,5 para 1,25 por nível)
leva a lendária de 93%–100% para 71%–74%: ela segue à frente, sem decidir sozinha. A raridade "vale a vida toda" (uma trava do dono, a
seção 6 do mapa): mexer nela é decisão dele, com a conversão de quem já tem (`rarity_v`).

## 14. O detector da combinação soberana (15/12/2026)

### 14.1 O critério

A combinação é a build e o elemento, com qualquer habilidade e as pedras (a habilidade é escolha de quem joga). Ela **lidera** um
campo quando:

- **no um contra um:** ninguém a vence (a vitória dela fica acima de 45% contra todas) ou ela vence por 75% ou mais mais da metade
  das outras (a régua `dominantes` de 11/12);
- **na arena de seis:** vence o dobro (ou mais) das rodadas esperadas;
- **no muro:** passa 1% mais níveis que a segunda (uns 24 níveis no 2.400), num jeito de leva;
- **nos chefões:** tira 10% mais que a segunda, num chefão.

Ela é **soberana** quando lidera dois campos ou mais (o critério do dono: "tanto na arena quanto na defesa quanto nos chefes").
`bichinho_equilibrio.py soberana --ler ARQ`.

### 14.2 O que apareceu e como foi corrigido

| Régua (400) | Soberanas | Lideram um campo |
|---|---|---|
| Hoje | **o arcano da maré** (o um contra um, 11 de 20 por muito; a arena de seis, 2,57) | três arcanos na arena de seis; seis golpes em chefões |
| Hoje, 600 | **o arcano da maré** (o mesmo) | quatro arcanos na arena de seis; seis golpes em chefões |
| Com as habilidades | **o arcano da sombra** (a arena de seis com o Leque e o Meteoro, 2,08 e 2,24; o chefão da Gruta, 1,17×) | quatro arcanos na arena de seis (o Leque 2,28 a 2,78); cinco golpes em chefões |
| Com as habilidades e as correções | **nenhuma** | seis em chefões (cinco golpes, o arcano da sombra na Gruta) |
| Com as habilidades e as correções, 600 | **nenhuma** | três na arena de seis, entre 2,06 e 2,32 (o tanque da brasa com a Carapaça e com a Investida, o arcano da maré com o Leque; 1.000 rodadas, ±0,4) |

As correções, no jeito do dono ("criamos um talento pra uma outra melhorar ou ajustamos um talento existente"), cada uma medida na
arena de seis (2.000 rodadas, a régua mais ruidosa):

1. **Tirar força do Leque** (de 60% para 45% por alvo): **não resolve** (o arcano segue com 1,76; o Meteoro toma o lugar do Leque).
   O que faz o arcano mandar na arena de seis não é a habilidade.
2. **Um talento de outra build: o Atirador do golpe escolhe o alvo** (a pedra do golpe; não cai na Provocação e vai no mais frágil
   ao alcance, pela vida, a guarda e os espinhos). É a resposta do golpe ao arcano em grupo, sem tocar no arcano: o arcano cai de 1,78
   para 1,10. Mas o tanque sem elemento com a Carapaça sobe para 2,26.
3. **Ajustar a habilidade que subiu: a Carapaça estoura com 70% do que segurou** (era 100%). Com 2 e 3 juntos: golpe 0,33 ·
   arcano 1,23 · tanque 1,43, **nenhuma acima do dobro** (a maior, o arcano da rocha com o Leque, 1,99).

O um contra um não muda com as duas (o Atirador só escolhe o alvo quando há mais de um; a Carapaça quase não sai no um contra um),
e a defesa e os chefões também não (as duas são da arena). As duas estão no código (o commit das correções).

### 14.3 O que o detector ainda não vê

- **As habilidades na defesa e nos chefões:** ainda não estão lá (a etapa 5b). O muro e os chefões desta seção são da árvore v2
  sem elas.
- **O golpe nos chefões:** lidera dez dos doze, tirando de 1,9 a 2,4 vezes a média. Pelo critério ele não é soberano (na arena de
  seis é o mais fraco), e é o desenho (o golpe de um alvo é a build do chefão; o arcano, dos anti-golpe). Se o dono quiser o
  chefão mais dividido, a correção do jeito dele é um talento do arcano contra o alvo único, não tirar do golpe.
- **O ruído:** a arena de seis com 600 rodadas tem uns ±0,3 no "vezes o esperado" de cada célula; as conclusões desta seção são de
  2.000 rodadas.

## As fontes

- Diablo II, as imunidades: https://maxroll.gg/d2/resources/immunities, https://purediablo.com/d2wiki/Immunities,
  https://diablo-archive.fandom.com/wiki/Conviction_(Diablo_II)
- Diablo IV, o paragon e os glifos: https://maxroll.gg/d4/resources/paragon-boards; os espinhos do bárbaro:
  https://icy-veins.com/d4/guides/thorns-barbarian-build
- World of Warcraft, as camadas da árvore: https://warcraft.wiki.gg/wiki/Talent_tree
- Last Epoch, as passivas e a maestria: https://maxroll.gg/last-epoch/resources/passives-and-skills
- Grim Dawn, a devoção e a afinidade: https://www.grimdawn.com/guide/character/devotion
- Path of Exile, as passivas e o Resolute Technique: https://www.poewiki.net/wiki/Passive, https://poedb.tw/us/Resolute_Technique
- Teamfight Tactics, a mana por papel: https://teamfighttactics.leagueoflegends.com/en-us/news/game-updates/roles-revamped-and-item-changes/
- Monster Rancher 2, a garra (guts) e a IA: https://legendcup.com/mr2researchaiprocessing.php,
  https://www.koeitecmoamerica.com/manual/mrdx/mr2/en/3300.html
- Final Fantasy XII, os gambits: https://strategywiki.org/wiki/Final_Fantasy_XII/Gambits
- Dragon Age, as táticas: https://primagames.com/eguides/dragon-age-origins-awakening-eguide/essentials/the-party/tactics
- As habilidades (seção 6): o Frenzy do bárbaro (Diablo II): https://diablo.fandom.com/wiki/Frenzy_(Diablo_II); as habilidades
  do guerreiro (Charge, Shockwave, Challenging Shout, Recklessness, Enrage): https://warcraft.wiki.gg/wiki/Warrior_abilities e
  https://icy-veins.com/wow-classic/warrior-dps-pve-spell-summary; o Avatar of Fire (Path of Exile):
  https://www.poewiki.net/wiki/Avatar_of_Fire; o Leap Slam (o salto que derruba ao cair): https://poedb.tw/us/Eruptor; a Vaal
  Molten Shell (a casca que segura e estoura): https://poe-vault.com/guides/molten-strike-juggernaut-passive-skill-tree-gem-links.
  O Guided Arrow e o Multishot da amazona, o Chain Lightning, o Meteor e o Teleport da feiticeira (Diablo II), o Tumble da Vayne,
  o Frenzying Taunt do Rammus e o Unstoppable Force do Malphite (League of Legends) e o "+1 projétil" do Vampire Survivors e do
  Brotato são citados pelo nome, como referência de mecânica.
