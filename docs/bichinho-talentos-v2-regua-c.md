# Talentos v2: a régua C e a régua B, o *baseline* do motor de hoje (rodada 2, 15/12/2026)

A rodada 2 do checklist (`docs/bichinho-talentos-v2-checklist.md`): a continuidade entre gerações (a régua C, itens C1 a C9),
o jogo de verdade (a régua B, B1 a B3), a leitura da arena de seis e da liga (A6) e o teto do item novo (EB1). Tudo medido no
**motor de hoje, com a chave da v2 desligada**. A régua C roda também com a v2 ligada (`--v2`, `petskills.enable()`: todo caso,
o G0 também, sai do kit da árvore v2), e a corrida de prova já passa; a medida da v2 fica para a rodada 3. A régua B lê o jogo
de verdade e não tem chave. Nenhum número do jogo mudou.

A premissa (o dono, 15/12/2026): **a temporada é a vida do bichinho, não a da conta.** O bichinho morre, os itens e os recordes
ficam, e o próximo precisa continuar.

**As réguas** (só leem o banco, `mode=ro`; os números daqui saíram de uma cópia de 15/12, 21h13, esquema 94):

| Régua | O que mede | Comando |
|---|---|---|
| C | O sucessor de cada conta de verdade em cada estágio (G0 a G8), o farm, o teto, as gerações, as frequências, a troca de identidade, o novato | `PYTHONPATH=. python scripts/bichinho_geracoes.py contas casos tempo combustivel geracoes frequencia talentos novato identidade ruido` |
| B | A vida de verdade, o farm por origem, a ajuda de terceiros, humanos e agentes | `PYTHONPATH=. python scripts/bichinho_vida_real.py vida recursos pessoas` |

O bichinho aparece pelo número. As contas sintéticas aparecem pelo nome: `@lucasandrade` (#112), `@biafontes` (#113, a "Bibi"
da revisão) e `@caiomenezes` (#114).

## O resumo

- **O sucessor mantém o conteúdo desde o nível 1.** Vestindo os itens, ele passa a defesa com 93% da chance do antecessor
  (82% a 100%) e derruba 98% a 100% dos chamados do covil. No motor de hoje, o farm é do patrimônio: o nível, os talentos, o
  galho, o elemento, a raridade e a herança das forças quase não pesam na defesa e no covil.
- **O que cai são as moedas do desmanche**, porque o item novo nasce no teto de 12 vezes o nível: 27% no nível 1, 59% no 50, 92%
  no 120. Para quem faz mais de 1.800 de experiência por dia, isso dura 1 a 2 dias; para quem faz de 125 a 391, de 2 a 29.
- **O problema de longo prazo é a expansão, não a manutenção.** Abaixo de ~1.000 de experiência por dia nenhuma geração volta a
  elevar a melhor peça; acima disso, o patrimônio converge e a 3ª geração só expande nos últimos dias. Uma vida curta tira a
  expansão da seguinte (a volta rápida vem do último que se foi).
- **A vida de verdade se parte em duas** pela experiência por dia: 4 de 9 ativos chegam ao 400, 5 vivem a vida inteira entre
  o 120 e o 260. A 1ª habilidade (o 50) chega em 0 a 8 dias (mediana 1,7) e cobre 95% a 100% da vida de todos.
- **Os talentos só decidem na arena**, e a arena não separa ninguém: o sucessor de uma conta veterana vence 100% dos duelos
  contra o novato da mesma idade, e no ciclo todo não campeão aprende para trás.
- **Para a v2:** o P0 da continuidade deve passar com folga (a v2 mexe no que quase não pesa no farm) e pode fechar cedo na
  rodada 3; o esforço vai para a arena. As metas propostas e as quatro decisões do dono estão nas §13 e §15.

## 1. A amostra e o modelo

**A amostra:** os 9 bichinhos ativos com nível 80 ou mais (todos os ativos de hoje): 3 veteranos (#72, nível 554, lendário;
#105, 409, comum; #163, 464, lendário), 3 humanos no meio (#90, 139, lendário; #178, 189; #179, 87) e as 3 contas sintéticas
(111 a 135). É a população inteira, não uma amostra dela, e é pequena: os números dizem como estas contas estão, não uma
estatística do jogo.

**O sucessor** (`sucessor`): o mesmo elemento, raridade e galho do G0, vestindo os itens do G0 (`petgear.equip` não pede
nível). As forças: as do ovo (14 por força, a média do sorteio, vezes o `boost` da raridade), a herança (`heir_share` da
linhagem que a conta terá), os níveis (`level_gain`) e o treino na fração do tempo que ele levou até o nível dele. Os talentos
pelo kit da régua da arena (o galho concentrado). A rede nova, sem laços.

**As medidas de cada caso:**

- **A chance de passar sozinho** uma rodada da defesa logo acima do nível da conta, em cada lugar em que ela tem nível (12
  níveis, de 30 em 30, uma rodada cada; `petdefense.simulate` com o lutador do jogo). Dela saem **os níveis por dia sozinho**
  no melhor lugar: cada falha segura a conta 30 rodadas no muro (`WALL_RETRY`).
- **A beira do covil** em cada um dos 12 chefões (`bichinho_covil_grau.Covil`), e a parte dos chamados dos últimos 7 dias que
  ele derrubaria sozinho.
- **O farm de 24 h**, por recurso, contra o G0, em dois limites. **Na sala de hoje:** a defesa sobe como subia (a sala passa e
  toda conta até o nível dela sobe um, `petlive._close_waves`). **Sozinho:** a defesa sobe os níveis por dia sozinho (até uma
  rodada a cada 100 s, 864 por dia), contra os níveis que a conta subiu por dia. Nos dois, o item novo nasce no teto do nível
  dele (`petgear.cap`, 12 × o nível): as moedas do desmanche caem com o teto, o pó do desmanche vem da raridade e fica. O
  covil próprio fica na parte dos chamados que ele derruba.
- **O combustível útil por dia**: os itens dos chefões da defesa que elevariam um vestido (comum, incomum ou raro, do mesmo
  tipo, de nível acima do vestido).

**O que fica de fora:** o sorteio das forças do ovo (a média); a sala ao vivo com os bichinhos de outras contas além do
limite "na sala de hoje"; as mecânicas da semana do covil; o sono, a fome e o humor da hora (ele mede acordado); a Reunião e a
Noite em detalhe (contam como as outras origens); o refino feito com o pó guardado; a experiência por dia como constante (a
da conta nos últimos 7 dias). O "sozinho" vale enquanto houver um lugar fácil logo acima do nível da conta; depois, ele sobe o que a força cresce.

**A incerteza:** o primeiro nível que o bichinho não passa sozinho (o muro da régua do muro) muda muito com a sorte da
rodada onde há níveis difíceis no caminho (os especiais, os protegidos, que passam 3 vezes em 10 entre níveis que passam
sempre). Com 8 sortes, o G0 do #105 vai de 1.015 a 4.129 no mesmo lugar; o #72 vai de 3.264 a 3.276, a Bibi de 669 a 675. Por
isso a régua C mede **a chance de passar** uma rodada logo acima do nível da conta (12 níveis em cada lugar, ±4 pontos na média
dos 13 lugares) e não o muro, e deixa o muro firme (a maioria de três sortes) só para o novato, como ordem de grandeza. Os duelos
da arena são 20 por par (±22 pontos no meio). A beira do covil é a da régua do covil (`bichinho_covil_grau.Covil`).

## 2. C1 e C2: o sucessor em cada estágio

O resumo das 9 contas (a mediana e, entre parênteses, o menor e o maior; tudo contra o G0 da mesma conta, na mesma régua):

| Caso | Contas | Dias até ele (mediana) | Moedas | Pó | Fragmentos | Chance de passar | Beira do covil (Δ graus) | Chamados que derruba |
|---|---|---|---|---|---|---|---|---|
| G1 (nível 1) | 9 | 0 | **27%** (15%–53%) | 100% (99%–100%) | 100% (98%–100%) | 93% (82%–100%) | −3 (−6 a 0) | 100% (98%–100%) |
| G2 (50) | 9 | 2,2 | **59%** (42%–86%) | 100% | 100% | 94% (89%–109%) | −1 (−4 a 0) | 100% (98%–100%) |
| G3a (120) | 7 | 2,1 | 92% (62%–100%) | 100% | 100% | 100% (95%–113%) | 0 (−3 a +2) | 100% |
| G3b (220) | 3 | 3,8 | 87% (87%–100%) | 100% | 100% | 102% (95%–123%) | −1 (−2 a 0) | 100% |
| G4a (70% do G0) | 9 | 7,4 | 96% (76%–100%) | 100% | 100% | 100% (91%–116%) | 0 (−2 a 0) | 100% |
| G4b (85%) | 9 | 13,4 | 99% (88%–100%) | 100% | 100% | 100% (94%–127%) | 0 (−1 a +1) | 100% |
| G5 (100%) | 9 | 20,3 | 100% | 100% | 100% | 100% (97%–120%) | 0 (0 a +2) | 100% |

O farm "na sala" e o "sozinho" saíram iguais em todos os casos: todas as contas têm algum lugar em que passam sempre logo acima
do nível delas (os lugares em que a conta está baixa), e ali sobem os 864 níveis do dia. **A defesa dos veteranos é limitada
pelo relógio (uma rodada a cada 100 s), não pela força.** O que fica de fora: o nível do lugar fácil é mais baixo, e o item do
chefão de lá rende menos no desmanche (para o G0; para o sucessor, o teto já corta).

Por conta, as moedas do sucessor contra as do G0 (o resto fica em 100%):

| Conta | Exp/dia | G1 | G2 (dias) | G3a, 120 (dias) | G4a, 70% (dias) |
|---|---|---|---|---|---|
| #72 | 4.118 | 36% | 59% (0,2) | 85% (1,0) | 100% (7,4) |
| #163 | 2.601 | 25% | 42% (0,3) | 62% (1,5) | 100% (8,6) |
| #105 | 2.965 | 27% | 45% (0,3) | 65% (1,3) | 96% (6,0) |
| #178 | 1.846 | 29% | 69% (0,5) | 94% (2,1) | 96% (2,5) |
| #179 | 355 | 53% | 81% (2,4) | — | 86% (3,3) |
| #90 | 266 | 28% | 86% (3,2) | 100% (19,3) | 98% (10,1) |
| #112 (@lucasandrade) | 391 | 15% | 51% (2,2) | 92% (13,5) | 78% (6,5) |
| #114 (@caiomenezes) | 185 | 15% | 48% (4,6) | 94% (29,3) | 76% (13,1) |
| #113 (@biafontes) | 125 | 18% | 64% (6,8) | — | 83% (14,4) |

**C1 e C2, o que mostram:**

- **O conteúdo fica inteiro desde o nascimento.** O sucessor de nível 1, vestindo os itens, passa a defesa com 93% da chance do
  G0 (82% a 100%) e derruba 98% a 100% dos chamados do covil que o G0 derrubava sozinho; a beira do covil cai 0 a 6 graus. No
  motor de hoje, o patrimônio é quase tudo: as forças do sucessor de nível 1 são 14% a 20% das do G0 e quase não pesam.
- **A regressão é das moedas, e curta.** As moedas do desmanche dos itens da defesa caem para 15% a 53% no nível 1 (o item
  nasce no teto de 12), e voltam com o nível: 42% a 86% no 50, 62% a 100% no 120. Para os veteranos, isso é um dia ou dois; para
  quem faz 125 a 391 de experiência por dia, são de 2 a 29 dias. O pó, os fragmentos e a experiência (que dobra com a volta
  rápida) ficam inteiros.
- **A dependência de ajuda já existe no G0** e não muda com o sucessor: 7 das 9 contas não passam sozinhas no lugar principal
  (a sala as carrega lá), e 3 (#112, #114, #179) não derrubam sozinhas nenhum dos chamados que fizeram na semana (os ajudantes
  derrubam). O G0 do #90 passa sozinho 9% das rodadas logo acima do nível dele.
- **A observabilidade:** a conta não vê nada disso hoje. A página não diz quanto do muro vem dos itens nem que o item novo
  nasce no teto do nível (o L2 do checklist).

## 3. C9: o talento do começo e o salto ao nascer

O sucessor com os talentos do kit contra ele mesmo sem nenhum talento, com os mesmos itens; e na arena (20 duelos por par,
metade com os lados trocados, a luta do jogo), contra o G0, contra ele mesmo sem talentos e contra o novato do mesmo nível
(o primeiro bichinho de uma conta sem legado, §5).

| Conta | Caso | Chance de passar (sem talentos) | Beira do covil (sem) | Arena: contra o G0 | Arena: com talentos contra sem | Arena: contra o novato |
|---|---|---|---|---|---|---|
| #72 | G1 (1) | 85% (85%) | 286 (286) | 0% | — | 100% |
| #72 | G2 (50) | 86% (86%) | 288 (286) | 0% | 100% | 100% |
| #72 | G3 (120) | 89% (88%) | 290 (286) | 0% | 100% | 100% |
| #72 | G3 (220) | 90% (90%) | 290 (287) | 0% | 100% | 100% |
| #105 | G1 (1) | 60% (60%) | 417 (417) | 0% | — | 100% |
| #105 | G2 (50) | 72% (65%) | 418 (417) | 0% | 100% | 100% |
| #105 | G3 (120) | 76% (72%) | 420 (418) | 0% | 100% | 100% |
| #105 | G3 (220) | 82% (71%) | 422 (418) | 5% | 100% | 100% |
| #113 (@biafontes) | G1 (1) | 57% (57%) | 10 (10) | 0% | — | 100% |
| #113 (@biafontes) | G2 (50) | 58% (58%) | 12 (11) | 0% | 100% | 0% |

- **Na defesa e no covil, os talentos do começo quase não pesam:** de 0 a 7 pontos na chance de passar no 50 e de 0 a 2 graus
  na beira do covil; no 220 do #105, 11 pontos. É o risco que a revisão apontou (§4): com os itens herdados, o talento do
  começo fica inútil no farm. No motor de hoje isso já acontece, e acontece também com o adulto: o farm é dos itens.
- **Na arena, os talentos pesam tudo:** com os 10 pontos, o sucessor vence o mesmo sucessor sem talentos em 100% dos duelos,
  em todos os níveis medidos. A arena é o único lugar em que a escolha do começo decide alguma coisa.
- **O salto ao nascer existe, mas só contra quem não tem legado:** o sucessor de nível 1 do #72 e do #105 vence 100% dos duelos
  contra o novato de nível 1 e nunca vence o antecessor (0% a 5%). O da Bibi, com itens de 567 a 680, perde para o novato de
  50 (épicos no 480): a raridade dos itens dela é mais baixa. Como a arena não separa ninguém (§11), o sucessor de uma conta
  veterana pega o iniciante da mesma idade no mesmo grupo.
- A amostra: 20 duelos por par dão um intervalo de ±22 pontos (95%) no meio e cabem os 0% e 100% com folga; 12 rodadas por lugar
  em 13 lugares dão ±4 pontos na chance média de passar.

## 4. C4 e G7: a troca de identidade e a troca pela reserva

O sucessor no 50 e no 220 com os itens do G0, trocando uma coisa de cada vez; e os moradores de verdade da reserva promovidos
(G7), com os itens do G0, a volta rápida e a linhagem que eles guardaram do dia em que nasceram.

| Conta | Caso | Nível | Chance de passar | Beira do covil | Δ beira | Chamados que derruba |
|---|---|---|---|---|---|---|
| #72 (arcano, brasa, lendário) | o mesmo | 50 · 220 | 86% · 90% | 288 · 290 | — | 100% |
| | outro elemento (raio) | 50 · 220 | 85% · 90% | 288 · 290 | 0 · 0 | 100% |
| | outro galho (golpe) | 50 · 220 | 86% · 90% | 286 · 288 | −2 · −2 | 100% |
| | outro galho e elemento | 50 · 220 | 85% · 90% | 286 · 288 | −2 · −2 | 100% |
| | comum | 50 · 220 | 85% · 89% | 288 · 290 | 0 · 0 | 100% |
| | sem a herança das forças | 50 · 220 | 85% · 89% | 286 · 290 | −2 · 0 | 100% |
| | 7 moradores da reserva (37 a 83) | — | 51% a 91% | 280 a 287 | — | 100% |
| #105 (arcano, maré, comum) | o mesmo | 50 · 220 | 72% · 82% | 418 · 422 | — | 97% · 98% |
| | outro elemento (folha) | 50 · 220 | 73% · 84% | 418 · 422 | 0 · 0 | 97% · 98% |
| | outro galho (golpe) | 50 · 220 | 64% · 67% | 417 · 420 | −1 · −2 | 97% · 98% |
| | outro galho e elemento | 50 · 220 | 63% · 68% | 418 · 420 | 0 · −2 | 97% · 98% |
| | sem a herança das forças | 50 · 220 | 62% · 84% | 416 · 421 | −2 · −1 | 97% · 98% |
| | 2 moradores da reserva (77 e 129) | — | 54% · 76% | 414 · 416 | — | 97% |
| #113 (@biafontes) e #179 | todas as trocas, no 50 | 50 | 58% (#113) · 89% (#179), iguais em todas | iguais | 0 | iguais |

- **Trocar o elemento ou a raridade não muda o farm; ficar sem a herança das forças custa de 0 a 10 pontos no 50 e nada no
  220.** Trocar o galho custa de 0 a 15 pontos na chance de passar
  (o arcano do #105 virando golpe: 82% para 67% no 220) e até 2 graus no covil. Os itens servem a qualquer identidade: a conta
  não fica presa ao galho de antes. A especialização patrimonial não impede experimentar outra identidade (§3.4 da revisão).
- **A troca pela reserva (G7) funciona:** o morador promovido, de qualquer raridade e sem volta rápida nem herança (ele nasceu
  com um ativo vivo, o achado da rodada 1), passa de 51% a 91% e derruba os mesmos chamados. O que ele perde (a volta rápida e
  a herança calculadas no dia em que nasceu) pesa na experiência e na arena, não no farm.

## 5. C5: o primeiro bichinho de uma conta sem legado

O primeiro bichinho de uma conta sem legado, com o galho e o elemento do #72: no nível 1, o presente (um comum de nível 1); do
50 em diante, seis épicos a 80% do teto (o que uma conta sem legado alcança elevando o que cai; o #179, de 8 dias, veste até
77% do teto dele). O muro firme (a maioria de três sortes) no lugar principal, e a beira mediana do covil.

| Nível | Itens | Muro do novato | Beira do novato | O sucessor do #72 no mesmo nível: muro, beira |
|---|---|---|---|---|
| 1 | 1 comum de nível 1 | 20 | 0 | 3.199, 286 |
| 50 | 6 épicos no 480 | 610 | 2 | 3.200, 288 |
| 120 | 6 épicos no 1.152 | 1.390 | 80 | 3.200, 290 |
| 220 | 6 épicos no 2.112 | 2.239 | 190 | 3.229, 290 |

O novato sobe com o teto dos itens: o muro dele acompanha o nível do item (610 com itens de 480, 2.239 com itens de 2.112). A
progressão do começo existe e é dele (o 1 ao 49 farma a defesa baixa e não alcança o covil). O sucessor do veterano começa
onde o novato chega no nível 300 ou mais. O muro firme ainda tem a sorte dos níveis difíceis (§1): leia como a ordem de
grandeza.

## 6. C6 e EB1: o teto do item novo e o combustível

A regra (`petgear.cap`, `CAP_K = 12`): o item novo nasce no `min(nível do chefão, 12 × nível do bichinho)`. O elevar usa um
comum, incomum ou raro do mesmo tipo e de nível mais alto que o vestido (`petgear.FUEL`, `elevate_info`). As cinco perguntas
da revisão (§3.3), com a experiência por dia de cada conta:

| Conta | Vestidos (nível) | Teto do G0 | Combustível no baú | Combustível/dia do G0 | Nível do 1º combustível | Dias até ele | Dias até servir em todas as peças |
|---|---|---|---|---|---|---|---|
| #72 | 2.000–5.450 | 6.648 | 5 | 6,0 | 167 | 1,7 | 12,2 (nível 455) |
| #163 | 3.924–4.808 | 5.568 | 1 | 0,3 | 328 | 8,9 | 16,3 (401) |
| #105 | 3.712–4.406 | 4.908 | 7 | 1,6 | 310 | 7,9 | 12,7 (368) |
| #178 | 980–2.000 | 2.268 | 6 | 11,4 | 82 | 1,1 | 5,1 (167) |
| #112 (@lucasandrade) | 742–1.344 | 1.620 | 16 | 37,6 | 62 | 3,2 | 11,5 (113) |
| #114 (@caiomenezes) | 649–670 | 1.572 | 18 | 24,4 | 55 | 5,4 | 5,6 (56) |
| #113 (@biafontes) | 567–680 | 1.332 | 40 | 11,4 | 48 | 6,3 | 8,5 (57) |
| #90 | 424–510 | 1.668 | 13 | 17,1 | 36 | 1,8 | 2,4 (43) |
| #179 | 20–804 | 1.044 | 31 | 18,1 | 2 | 0,0 | 4,9 (68) |

1. **Quanto tempo até o combustível útil:** de 0 a 9 dias com a experiência de hoje (2% a 20% de uma vida de 45 dias). O
   veterano demora mais porque os itens dele estão perto do teto (`κ`, o vestido sobre o teto do G0: 0,76 a 0,85 no #105 e no
   #163). **Quem tem menos experiência por dia demora muito mais:** com itens de 4.000 (o 1º combustível no nível 334), são
   74 dias a 400 de experiência por dia (a vida inteira), 30 a 1.000 e 12 a 2.500.
2. **Quanto dos drops serve:** o sucessor do veterano não ganha nenhum combustível até o teto passar do vestido (0 por dia no
   G1, no G2 e no G3a do #105 e do #163). Mas **o próprio G0 dos veteranos já quase não ganha**: 0,3 por dia no #163 e 1,6 no
   #105, porque o vestido está perto do teto dele. O teto não é um problema do sucessor: é do patrimônio perto do teto, em
   qualquer geração.
3. **Se o resto compensa:** o pó, os fragmentos e o que vem do covil ficam inteiros (a beira do covil quase não muda, §2). O
   que cai é **a moeda do desmanche dos itens da defesa** (a maior origem de moedas do jogo): 27% das moedas no nível 1 (15% a 53%), 59% no 50 (42% a 86%) e 92% no 120 (62% a 100%), §2. O combustível para elevar fica em
zero até o teto passar o vestido.
4. **Se atrapalha mudar de build:** não, no motor de hoje. O item vale pelo nível dele, e trocar o galho, o elemento ou a
   raridade mexe pouco na defesa e no covil (§4).
5. **Se a volta rápida basta:** para a manutenção, sim, e ela nem é o que segura o farm (são os itens). Para a expansão, não:
   ela acaba em 70% do nível do último (85% com todos os marcos), e com `κ` acima de 0,7 o teto do fim da volta rápida (12 ×
   0,7 × nível) ainda fica abaixo do vestido. O #105 só ganha o 1º combustível no 310, depois da volta rápida (286).

**O que isso diz:** a regressão do sucessor, no motor de hoje, é **econômica e curta** (as moedas do desmanche nos primeiros
dias), não de conteúdo. O teto morde a expansão de toda geração que vive perto dele, e morde mais quem tem pouca experiência
por dia. Corrigir o teto é a iniciativa B (EB1), não um bloqueador da v2.

## 7. C3 e G8: várias gerações e as frequências de jogo

### Várias gerações (G8)

Três vidas seguidas a partir dos três veteranos de verdade, com o nível, os itens, a linhagem e a folga `κ` de cada um. A
experiência por dia constante na vida inteira (a da conta e as de 400, 1.000 e 2.500); as vidas de 62/62/62, 45/45/45, 62/10/62
(a do meio, curta) e 80/30/80 dias. O patrimônio (o nível médio vestido) cresce quando `κ × 12 × nível` passa dele.

| Experiência por dia | O patrimônio cresce? | Dias sem expandir (vidas de 62: 1ª · 2ª · 3ª) | A volta rápida da 3ª geração (62/62/62 · 62/10/62) |
|---|---|---|---|
| 400 | Nunca, nas três contas e em todas as vidas | 62 · 62 · 62 | 201–206 · 84 |
| 1.000 | O #72 (κ 0,45) nunca; o #105 e o #163 só na 1ª vida de 62 ou 80 dias, e o #105 um pouco nas seguintes; nas vidas de 45, nunca | 49–62 · 58–62 · 61–62 | 325–332 · 143 |
| 2.500 | Sim, a 1ª bem; a 2ª e a 3ª só nos últimos dias; nunca logo depois da vida curta | 19–33 · 51–55 · 59–60 | 538–546 · 242 |
| A da conta (2.601 a 4.118) | Sim, do mesmo jeito | 16–23 · 50–52 · 59 | 550–716 · 247–322 |

- **Abaixo de ~1.000 de experiência por dia, o patrimônio para.** A conta mantém o farm (os itens ficam), mas nenhuma geração
  volta a elevar as melhores peças pelo caminho normal. Hoje, 5 dos 9 ativos estão aí (125 a 391 por dia, §8).
- **Acima disso, o patrimônio converge.** A 1ª vida leva o patrimônio até perto de `κ × 12 ×` o nível em que ela termina; a
  seguinte só expande se passar desse nível, e passa pouco (a mesma experiência por dia, a mesma vida). Na 3ª geração, 59 a 61
  dos 62 dias são sem expandir. O teto amarra o patrimônio ao nível que uma vida alcança: é o desenho de 19/11 funcionando, e
  é também o que a revisão chamou de "muito tempo sem elevar as melhores peças".
- **A vida curta derruba as duas seguintes.** A volta rápida é 70% do nível do **último** que se foi (`petlegacy.catchup_of`;
  até 19/11/2026 era 70% do maior nível da conta). Uma vida de 10 dias no meio de duas de 62 faz a 3ª nascer com a volta até o
  84–266, contra 201–716 sem ela, e a 3ª termina 70 a 120 níveis abaixo. É a regressão cumulativa que a revisão temia (§3.4).
- **A herança das forças cresce de 13% a 23%** em três gerações com a linhagem. Ela pesa pouco: o muro do sucessor quase não
  depende das forças (§2).

### As frequências de jogo (C3)

O que depende de interagir, no motor de hoje: a defesa anda sozinha (a varredura do servidor credita a sala de todos,
`pet.sweep`); o covil próprio pede um chamado por chefão, um chefão por lugar de cada vez, e o chefão chamado cai em 0 a 2
minutos (cabem 12 chamados numa interação); a comida (a barra esvazia em 48 h) pede 1 interação a cada 2 dias. O resto (a
expedição, a Reunião, a ajuda no covil dos outros) anda com o bichinho no lugar.

| Conta (chamados/dia) | 2 interações por dia | 6 | 24 | 96 |
|---|---|---|---|---|
| #72 (58,9) | moedas 86%, pó 66%, fragmentos 41%, experiência 63% | 100% | 100% | 100% |
| As outras 8 (0 a 18,7) | 100% | 100% | 100% | 100% |

**A frequência quase não pesa no motor de hoje:** com 2 interações por dia, 8 das 9 contas farmam o mesmo; só a que chama
59 chefões por dia perde (e a 6 por dia já recupera tudo). O que separa as contas é o patrimônio e a sala, não a frequência
(§10). Os perfis de 2, 6, 24 e 96 da revisão são ilustrativos: a frequência humana medida é de 6 a 15 horas com ação por dia
(§10). O que fica de fora: a comida rara que os chamados gastam (a régua supõe que ela não falta) e o tempo de trocar de
lugar.

## 8. B2: a vida de verdade

Os marcos de nível do diário ("chegou ao nível N", de 5 em 5), de 17 bichinhos que passaram do 50 (os ativos, a reserva e o
salão). As faixas que caíram antes de 09/12 andaram com a experiência do covil sem teto, mais depressa que hoje.

| Faixa | Bichinhos | Mediana (dias) | Menor | Maior | Depois de 09/12 (mediana, n) |
|---|---|---|---|---|---|
| 1–50 (a 1ª habilidade da v2, galho concentrado) | 16 | 1,7 | 0,0 | 7,7 | 7,7 (1) |
| 50–120 (a pedra de 20, mais o custo) | 9 | 6,4 | 0,6 | 18,1 | 12,3 (3) |
| 120–220 (a pedra de 40, mais o custo) | 4 | 3,6 | 0,1 | 13,2 | — |
| 220–400 | 4 | 6,4 | 2,5 | 19,4 | 10,1 (3) |

Do nascimento ao 400: 3,4, 20,6, 24,0 e 31,0 dias (os 4 que chegaram). **Nenhuma vida acabou de velhice ainda** (o jogo tem
35 dias e a vida vai de 45 a 80). As 4 vidas que acabaram: duas mortes de fome com 5 e 6 dias (nível 1 e 4) e duas saídas do
ativo com 11 e 23 dias (63 e 56).

**A projeção** (cada ativo até o fim da vida dele, na experiência por dia dos últimos 7 dias, com a volta rápida):

| Bichinho | Nível hoje | Exp/dia | Nível no fim | A parte da vida com o 50 · 120 · 220 · 400 |
|---|---|---|---|---|
| #72 | 554 | 4.118 | 1.139 | 100% · 98% · 84% · 81% |
| #163 | 464 | 2.601 | 1.005 | 100% · 99% · 99% · 97% |
| #105 | 409 | 2.965 | 809 | 97% · 87% · 82% · 69% |
| #178 | 189 | 1.846 | 588 | 98% · 93% · 82% · 48% |
| #90 | 139 | 266 | 240 | 98% · 78% · 16% · 0% |
| #179 | 87 | 355 | 240 | 98% · 74% · 15% · 0% |
| #112 (@lucasandrade) | 135 | 391 | 256 | 96% · 77% · 24% · 0% |
| #114 (@caiomenezes) | 131 | 185 | 199 | 96% · 80% · 0% · 0% |
| #113 (@biafontes) | 111 | 125 | 153 | 95% · 54% · 0% · 0% |

**4 de 9 chegam ao 400** (3 já chegaram). A população se parte em duas, pela experiência por dia: acima de ~1.800 por dia
todos passam do 400 com folga (e do 800); abaixo de ~400 por dia, ninguém chega nem ao 260. Não há ninguém no meio. A frase "a
maioria morre antes do 400" vale para a metade de baixo, e é a experiência por dia que decide, não a vida.

**O que isso diz para a v2:** a 1ª habilidade (o 50) está em 95% a 100% da vida de todos; a pedra de 20 (o 120), em 54% a
99%; a pedra de 40 (o 220) é de quem está na metade de cima. A árvore precisa ser boa no 120–260 para a metade de baixo, que
vive a vida inteira ali.

## 9. B1: o que entra, de onde, e a ajuda de terceiros

`pet_flow` dos últimos 7 dias, por dia, e a parte de cada grupo de origens; a defesa por `pet_rounds` (6 dias).

| Conta | Moedas/dia | Da defesa | Do covil próprio | Pó/dia | Do covil próprio | De ajudar no covil dos outros | Níveis da defesa/dia | Subidos no nível de outra conta |
|---|---|---|---|---|---|---|---|---|
| #163 | 296.655 | 67% | 26% | 9.846 | 61% | 23% | 625 | 31% |
| #72 | 249.374 | 59% | 23% | 9.004 | 58% | 21% | 858 | 43% |
| #105 | 198.509 | 65% | 23% | 6.294 | 67% | 9% | 313 | 41% |
| #178 | 121.204 | 86% | 5% | 1.543 | 41% | 17% | 680 | 65% |
| #112 (@lucasandrade) | 112.485 | 98% | 1% | 1.152 | 5% | 70% | 359 | 55% |
| #114 (@caiomenezes) | 62.059 | 96% | 2% | 714 | 9% | 66% | 113 | 61% |
| #90 | 33.976 | 97% | — | 311 | — | 26% | 228 | 32% |
| #113 (@biafontes) | 33.954 | 100% | — | 297 | — | 71% | 136 | 0% |
| #179 | 22.832 | 73% | 1% | 344 | 1% | 36% | 46 | 89% |

- **As moedas são da defesa** (59% a 100%), e dentro dela, do desmanche dos itens dos chefões: das 8,0 milhões de moedas da
  semana, 4,8 milhões são `desmanche:chefao`. É a origem que o teto do item novo corta (o item nasce no `min(nível do chefão,
  12 × nível do bichinho)`).
- **O pó é do covil**: o próprio, para os veteranos (58% a 67%); o de ajudar, para os pequenos e as contas sintéticas (66% a
  71%). Os fragmentos também são do covil.
- **A ajuda de terceiros** pesa mais em quem está embaixo: a defesa subida no nível de outra conta vai de 31% a 43% nos
  veteranos e de 55% a 89% nos pequenos.
- **A participação:** os chamados do covil vão de 0 a 58,9 por dia; o chefão chamado cai na mediana em 0 a 2 minutos. Os
  chefões de evento (32 com dano na semana) viveram 49 min na mediana (p10 30, p90 138), **nenhum caiu em menos de 1 minuto**,
  com 3 contas com dano na mediana; 12 participações ficaram com menos de 1% do dano. O "caiu em 0 min" do relato da Bibi
  não aparece na semana inteira; o problema do EB2 é a participação pequena, não o tempo.

## 10. B3: humanos e agentes

As ações por dia saem de `pet_stats` (área `uso`, sem as telas de ver); as horas com ação, dos eventos que a pessoa dispara
(talento, troca, berrante, presente, encontro, expedição que parte, desafio); "pelo token" é a parte desses eventos que veio da
API.

| Conta | Quem | Ações/dia | Horas com ação/dia | Pelo token | Exp/dia | Pó/dia | Pó de ajudar | Defesa carregada |
|---|---|---|---|---|---|---|---|---|
| #72 | humano | 1.393 | 15,4 | 0% | 4.118 | 9.004 | 21% | 43% |
| #178 | humano | 164 | 14,1 | 88% | 1.846 | 1.543 | 17% | 65% |
| #163 | humano | 159 | 6,2 | 0% | 2.601 | 9.846 | 23% | 31% |
| #105 | humano | 153 | 10,6 | 93% | 2.965 | 6.294 | 9% | 41% |
| #179 | humano | 70 | 9,3 | 84% | 355 | 344 | 36% | 89% |
| #90 | humano | 0 (sem dados) | 1,2 | 0% | 266 | 311 | 26% | 32% |
| #114 (@caiomenezes) | agente | 12 | 2,4 | 33% | 185 | 714 | 66% | 61% |
| #112 (@lucasandrade) | agente | 9 | 2,0 | 35% | 391 | 1.152 | 70% | 55% |
| #113 (@biafontes) | agente | 7 | 2,8 | 0% | 125 | 297 | 71% | 0% |

- **Os agentes jogam muito menos que os humanos** na última semana: 7 a 12 ações e 2 a 3 horas com ação por dia, contra 70 a
  1.393 ações e 6 a 15 horas. As contas sintéticas têm só 4 dias de dados na semana (elas ficaram paradas). "A Bibi jogava de
  hora em hora" não vale para esta semana.
- **Três humanos automatizam** (84% a 93% dos eventos pelo token). A frequência de jogo humana de hoje é de "a cada hora",
  não de "duas vezes por dia".
- **O que separa os dois grupos é a experiência por dia** (125 a 391 nos agentes, 1.846 a 4.118 nos humanos de cima), e ela
  vem da defesa e do covil, não das ações (§7, as frequências).
- **Os agentes vivem do covil dos outros:** 66% a 71% do pó deles é de ajudar. A comparação com os humanos não separa a
  frequência do patrimônio: os agentes têm itens de 567 a 1.344, os veteranos de 2.000 a 5.450.

## 11. A6: como a arena de seis e a liga escolhem

Lido no código publicado (`pet.arena_people`, `arena_round`, `arena_tally`, `arena_pay`, `arena_champions`, `_close_cycle`,
`battle`, `_fight_block`; `petleague.points`, `prize`). É a base do A7.

| Pergunta | No código |
|---|---|
| Quem entra no ciclo | Quem está no lugar Arena, acordado, fora da expedição e com saúde 30 ou mais, ou o morador do rancho posto lá (`arena_post`). Um por conta. Na Noite da Arena, só os escalados |
| Quem luta com quem | **Sem nível e sem equipamento:** os presentes, na ordem do número do bichinho, entram no primeiro grupo (até 6) em que todos se veem (`feed.visible`, os amigos). O grupo precisa de 2 contas e ninguém dele pode ter lutado um ciclo nos últimos 3 min. O lado de cada um sai das alianças (`petarena.pacts`: o laço, o rival, os inimigos em comum) |
| A classificação | O placar do ciclo (`petarena.POINTS`: abate 3, ajuda 2, estar no time de quem abateu 1, o último em pé 3), somado no dia. A liga paga 1 ponto a cada 20 ciclos lutados e 1 a cada 300 do placar, cada ciclo contando até 30. Cada ponto da Arena paga 30 moedas e 1,5 de pó, por fora do teto de 15 dos desafios |
| O campeão do dia | O 1º do placar no grupo das contas que lutaram juntas, entre quem lutou 20 ciclos ou mais. Leva o troféu: no dia seguinte, a defesa dele e a de quem defende junto anda mais depressa |
| Os desafios | Qualquer conta visível, sem nível nem equipamento; até 5 por dia (`BATTLES_DAY`), 3 contra o mesmo (`RIVAL_DAY`). Quem é desafiado só ganha |
| O aprendizado | No ciclo, o campeão aprende `+ROUND_LEARN` (0,03) e **todos os outros `−ROUND_LEARN`**, no rastro inteiro. No desafio, ±0,3 |

**O que isso diz para o A7:** o sucessor de nível 1 com itens de 4.800 entra no mesmo grupo de quem ele vê, seja um adulto de
400 ou um iniciante de 50. Nada protege o iniciante do sucessor nem o sucessor do adulto. E a rede de quem não vence o ciclo
aprende para trás em todo ciclo: um sucessor num grupo de adultos aprende −0,03 por ciclo, por causa da diferença de poder e
não da decisão dele (o mesmo problema do N2). Na régua C, o sucessor de nível 1 do #72 venceu 0% dos duelos contra o G0 e 100%
contra o novato de nível 1 (§3).

## 12. C7: o sucessor comum de um patrimônio lendário

O #72 é lendário. O sucessor comum dele, no nível 50, com os mesmos itens (§4, a linha "comum"): a mesma chance de passar (85%
contra 86%), a mesma beira do covil (288) e os mesmos chamados derrubados (100%). Na defesa e no covil, **a raridade do
sucessor não pesa nada** com o patrimônio de um lendário: a conta não precisa de outro lendário para continuar farmando. Onde
ela pesa é na arena (o multiplicador inicial de 1,0 contra 2,0 e o ganho por nível de 1,0 contra 2,5, `pet.MON_RARITIES`), e
lá o sucessor de nível baixo já perde para o adulto de qualquer raridade (§3). Não apaga o valor do lendário já conquistado:
ele está na vida, nos cristais, na fusão e na arena.

## 13. C8: a proposta de metas

As hipóteses da revisão (§12) contra o *baseline*, por recurso. Elas são do "farm relativo", e o farm do sucessor se parte em
duas coisas que andam muito diferente: o conteúdo (a defesa, o covil, o pó, os fragmentos) e as moedas do desmanche.

| Estágio | Hipótese da revisão | Conteúdo, pó e fragmentos hoje | Moedas hoje | Quem fica de fora |
|---|---|---|---|---|
| Recém-chegado equipado (G1) | 70–85% | 93% a 100% (82% a 100%) | **27%** (15%–53%) | Ninguém no conteúdo; todos nas moedas |
| 1ª habilidade (G2, o 50) | 80–90% | 94% a 100% | **59%** (42%–86%) | As moedas dos veteranos (42% a 59%) |
| Desenvolvimento (120–220) | 90–100% | 100% | 87% a 92% (62%–100%) | O #105 e o #163 no 120 (62% a 65%) |
| Adulto (70% a 100%) | 100% ou mais | 100% | 96% a 100% (76%–100%) | As contas de 125 a 391 de exp/dia no 70% (76% a 83%) |
| Fim da vida (expansão) | Oportunidade de expandir | — | — | **Abaixo de ~1.000 de exp/dia, nenhuma geração expande; acima, a 3ª geração expande só nos últimos 1 a 3 dias da vida (§7)** |

**Os casos que não recuperam:** nenhum no conteúdo. Nas moedas, todos recuperam, mas o tempo vai de 1 dia (os veteranos, até o
120) a 29 dias (o #114, a 185 de exp/dia, até o 120). Na expansão do patrimônio, as 5 contas abaixo de 400 de exp/dia nunca
expandem, e a vida curta (10 dias) tira a expansão da geração seguinte (a volta rápida vem do último que se foi).

**A proposta de metas** (para o dono aprovar; cada uma diz o que a régua C cobra):

1. **Manutenção (bloqueia a v2):** a v2 não pode deixar o sucessor pior que o de hoje. Mediana da chance de passar do G1 ≥ 90% do
   G0 e nenhuma conta abaixo de 80%; a beira do covil a no máximo 6 graus do G0; ≥ 98% dos chamados que o G0 derrubava. É o
   *baseline* menos o ruído (±4 pontos na chance, ±1 grau na beira).
2. **Recuperação das moedas (fica com a EB1, não bloqueia a v2):** hoje 27% no nível 1 e 59% no 50. A recomendação é aceitar a
   curva por enquanto: para quem joga como a metade de cima, ela some em 1 a 2 dias; e a v2 só precisa não piorá-la (as
   moedas do G2 ≥ 55% na mediana). Se o dono quiser a faixa da revisão (70% no recém-chegado), o degrau é "ligar o que
   existe": o desmanche do item do chefão da defesa pagar pelo nível do chefão (o `worth`), não pelo nível do item que nasceu
   no teto. O teto do item fica, e nenhum recurso novo entra. Precisa da medida da escalada das moedas antes (a régua da
   economia).
3. **Expansão (é a iniciativa B, EB1):** a meta é dizer quanto da vida uma geração passa podendo elevar a melhor peça. Hoje é 0%
   abaixo de ~1.000 de exp/dia e 2% a 5% na 3ª geração acima disso. A revisão pede não aprovar teto pelo recorde nem
   multiplicador sem medir; a régua C já mede (`geracoes`). O número da meta é do dono.
4. **O valor da especialização:** hoje os talentos valem de 0 a 11 pontos na chance de passar e 0 a 2 graus no covil, e tudo
   na arena (§3). A meta da v2 não pode ser "a habilidade melhora o farm", porque o farm é dos itens: a v2 se mede na arena e
   nos chefões (o papel de cada build), e no farm só precisa não piorar (a meta 1).

## 14. O que muda na proposta v2 e na ordem do checklist

1. **No motor de hoje, o farm é do patrimônio, não do bichinho.** O sucessor de nível 1 mantém 93% da chance de passar e
   98% a 100% dos chamados do covil. O nível, os talentos, o galho, o elemento, a raridade e a herança das forças mexem pouco
   na defesa e no covil (§2 a §4, §12). **Para a v2, isso é bom e ruim:** o P0 da continuidade (não piorar o farm do
   sucessor) deve passar com folga, porque a v2 mexe no que quase não pesa no farm; e o objetivo de "talentos que viram
   decisão de combate" só aparece na arena e nos chefões em grupo. **A ordem:** rodar a régua C com `--v2` logo no começo da
   rodada 3 (é uma corrida só, ~10 min) e fechar o P0 da continuidade cedo; o esforço da rodada 3 vai para a arena (A1–A4).
2. **A defesa dos veteranos é limitada pelo relógio** (uma rodada a cada 100 s), não pela força: em algum lugar a conta passa
   sempre logo acima do nível dela. A força a mais não vira mais farm na defesa; vira farm no covil (o grau) e na arena.
3. **A regressão do sucessor é das moedas e é curta**: 27% no nível 1, 59% no 50, 92% no 120. A causa é uma só: o item novo
   nasce no teto de 12 vezes o nível, e o desmanche paga pelo nível do item. É EB1, e o degrau mínimo é "ligar o que existe"
   (§13, meta 2).
4. **O patrimônio para abaixo de ~1.000 de experiência por dia e converge acima disso.** 5 dos 9 ativos estão abaixo. A
   expansão é o problema de longo prazo, não a manutenção (§6, §7).
5. **A vida curta derruba a próxima:** a volta rápida vem do último que se foi (desde 19/11; antes era o maior nível da
   conta). Isso é uma volta: não se propõe desfazer sem o dono pedir; fica registrado como achado da régua C.
6. **A arena não separa ninguém e ensina para trás quem perde por poder.** O sucessor de uma conta veterana vence o novato da
   mesma idade em 100% dos duelos, e no ciclo da arena todo bichinho que não é o campeão aprende −0,03 no rastro inteiro. O A7
   precisa medir isso, e o **N2 (o crédito local) passa a valer também para o ciclo da arena de hoje**, não só para as
   habilidades da v2.
7. **A população se parte em duas pela experiência por dia** (125 a 391 contra 1.846 a 4.118): 4 de 9 chegam ao 400. A metade
   de baixo vive a vida inteira entre o 120 e o 260: a árvore v2 precisa ter escolhas boas nessa faixa (o V4 e a pedra de 40
   só para a metade de cima).
8. **Os agentes não representam o humano de hoje:** 7 a 12 ações e 2 a 3 horas por dia contra 70 a 1.393 ações e 6 a 15 horas;
   três humanos automatizam pelo token. O B3 compara, mas o relato da Bibi não generaliza para a frequência de jogo.
9. **O chefão de evento que cai em 0 min não apareceu na semana** (32 chefões, mediana de 49 min, nenhum abaixo de 1 min). O
   EB2 é a participação (3 contas com dano na mediana), não a queda instantânea.
10. **A herança das forças, a troca pela reserva e o "sem herança" quase não mudam o farm** (§4): o achado da rodada 1 (a
    herança só vale para quem nasce sem ativo vivo) é real, mas pesa pouco no PvE. Pesa na arena, que é onde as forças contam.

## 15. O que o dono decide

1. **A meta de manutenção como bloqueador da v2** (a meta 1 da §13: o G1 com ≥ 90% da chance de passar do G0 na mediana,
   nenhuma conta abaixo de 80%, a beira a no máximo 6 graus, ≥ 98% dos chamados). **Recomendo aprovar:** é o jogo de hoje
   menos o ruído, e a v2 não deve piorar o que já está bom.
2. **As moedas do sucessor (27% no nível 1, 59% no 50).** (a) Aceitar a curva de hoje e só cobrar que a v2 não piore
   (**recomendado**: some em 1 a 2 dias para quem joga como a metade de cima); (b) levar à EB1 o desmanche pelo nível do chefão,
   sem mexer no teto do item, para chegar perto dos 70% da revisão.
3. **A expansão do patrimônio parada abaixo de ~1.000 de exp/dia, e a 3ª geração expandindo só no fim da vida.** (a) É o
   desenho do teto de 19/11 e fica (o farm se mantém); (b) é problema e vira a prioridade da EB1, com a meta de quanto da vida
   uma geração passa podendo elevar a melhor peça (**recomendado**: a régua já mede, e é o que a revisão chama de "muito tempo
   sem elevar"). Em nenhum dos dois casos bloqueia a v2.
4. **O aprendizado do ciclo da arena** (todo não campeão aprende −0,03, mesmo perdendo por poder). Recomendo tratá-lo junto do
   N2, já para o jogo de hoje, e só depois decidir se o pareamento da arena muda (sem liga nivelada, que é trava).
