# Talentos v2: a identidade das builds, antes e depois (16/12/2026)

> O dono (16/12/2026): "nosso pedido inicial não foi focado em balanceio e sim em identidade das build, elas serem perceptíveis e
> relevantes as escolhas dos talentos". O pedido de 14/12 está no topo de `docs/bichinho-talentos-v2.md` (§1). O equilíbrio é a
> grade de proteção: nenhuma identidade vira soberana nem inviável (`docs/bichinho-talentos-v2-rodada3.md`). Este documento é o
> grupo I do checklist (I1 a I10), medido no jogo de hoje (a chave desligada) e na v2 de agora (a chave ligada, com os três ajustes
> de 16/12: a Carapaça que devolve 15%, o Atirador só com a escolha do alvo e a trava do grau III).

## Como medi

`scripts/bichinho_identidade.py` (novo), na régua equilibrada: o bichinho lendário, as forças treinadas iguais, as seis peças
lendárias do conjunto do tipo no nível do item da faixa (4,9 vezes o nível), a árvore de hoje ou a v2 pela ordem da régua.

- **A ficha:** o lutador da arena (o motor único), o elemento maré.
- **A arena:** o ciclo de verdade (160 s com volta, a areia que fecha), **dois de cada build**, os elementos (e, na v2, as
  habilidades) sorteados; 150 rodadas por faixa. De onde vem o dano de cada build (o golpe, o crítico, o poder, os espinhos e o
  reflexo, o fogo e a ferida), "um alvo" (o golpe, o crítico e a ferida), os alvos por poder, os poderes por minuto vivo, a
  distância de cada golpe ÷ o alcance de quem bate, a parte dos golpes que cada build atrai e o dano que ela leva por vida.
- **O muro por jeito de leva:** cada build sozinha, sem os degraus da defesa (os graus e o protegido), com todas as levas de um
  jeito (blindado, esquivo, regenerando, imune), em vezes o muro sem jeito. É o "contra" de cada build na defesa.
- **Os talentos (I5):** cada talento do galho no grau V contra o galho sem ele (os pontos sem gastar), no 400, no número da
  identidade dele; a Vastidão, a Provocação e os Espinhos também na arena (80 rodadas com os dois da build sem o talento).
- **Os caminhos (I6):** dois caminhos dentro do mesmo galho no 220 (no 400 o galho puro fecha, sem escolha dentro dele).

As faixas pedidas (120, 220, 400). Os JSON e os logs ficam em `/tmp/claude-1000/talentos-r3/id/` (hoje) e
`/tmp/claude-1000/talentos-r3/f/` (a v2), fora do git.

## A tabela, por build (hoje → v2)

### I1 · O golpe: muito rápido, um alvo, crítico expressivo, de longe; sofre com muita defesa ou esquiva

| Critério | 120 | 220 | 400 | O alvo proposto |
|---|---|---|---|---|
| Ritmo (golpes/s): golpe · arcano · tanque | 2,31·1,96·1,97 → 2,12·**2,71**·1,53 | 2,10·2,03·1,79 → 2,85·2,78·1,24 | 2,46·1,92·1,69 → 2,67·**2,60**·1,17 | o golpe ≥ 1,3 vez o arcano em toda faixa |
| Alcance: golpe · os outros | 28,1·29,5 → **26,1**·27,5 | 28,1·29,5 → **26,1**·27,5 | 34,7·29,5 → **35,4·27,4** | o golpe ≥ 1,2 vez os outros a partir do 220 |
| Crítico (a chance · o dano a mais): golpe · os outros | 61%+0,3 · 60% → 60%+1,4 · 60% | 66%+1,4 · 65% → 64%+2,0 · 64% | 72%+1,4 · 71% → **81%+2,0 · 70%** | o golpe ≥ 10 pontos acima a partir do 220 |
| O dano em um alvo (golpe, crítico, ferida) | 88% → 89% | 92% → 92% | 96% → 96% | ≥ 85% |
| A parte do crítico no dano | 56% → 63% | 66% → 72% | 62% → 72% | ≥ 60% |
| Distância ÷ alcance (de longe) | 0,70 → 0,74 | 0,70 → 0,73 | 0,80 → 0,77 | ≥ 0,8 (o mais longe das três) |
| Contra a casca (o muro blindado ÷ sem jeito) | 1,00 → 1,00 | 1,00 → 1,00 | 1,00 → 1,00 | o golpe ≤ 0,85, os outros ≥ 0,95 |
| Contra a esquiva (o muro esquivo ÷ sem jeito) | 1,00 → 1,00 | 1,00 → 1,00 | 1,00 → 1,00 | o golpe ≤ 0,85, os outros ≥ 0,95 |

**I1 🔶.** No 400 a v2 dá ao golpe a cara pedida na ficha: o crítico 11 pontos acima e o dano do crítico +2,0 (hoje: 1 ponto), o
alcance 29% maior (hoje 18%), 96% do dano em um alvo e 72% dele de crítico. Faltam três coisas:

- **o ritmo:** o arcano bate quase tão rápido quanto o golpe no 400 (2,60 contra 2,67) e mais rápido no 120 (2,71 contra 2,12). A
  causa é o **Lançador** (a pedra do arcano: "conjura 50% mais vezes"), que acelera o golpe dele inteiro: sem ele, o arcano bate
  1,74 no 400 e 1,85 no 220;
- **o meio da vida:** no 120 e no 220 o golpe ainda não tem a Águia nem o Certeiro (vêm no fim da ordem), e o alcance e o crítico
  dele são os dos outros. A identidade só aparece completa no 400;
- **o contra na defesa:** o muro não vê a build (I10).

### I2 · O arcano: muita magia em área, de longe; bom contra a defesa; sofre com a imunidade e a resistência

| Critério | 120 | 220 | 400 | O alvo proposto |
|---|---|---|---|---|
| Poderes por minuto vivo (arena): arcano · golpe | 30,8·13,1 → **81,7**·10,4 | 69,2·11,3 → **120,5**·10,1 | 54,5·8,8 → **99,8**·7,8 | o arcano ≥ 5 vezes os outros |
| Alvos por poder no grupo | 1,21 → 1,18 | 1,34 → 1,29 | 1,75 → 1,60 | ≥ 1,8 no 400 e ≥ 1,4 no 220 |
| A parte do poder no dano | 82% → 87% | 95% → 95% | 92% → 94% | ≥ 85% |
| Distância ÷ alcance | 0,69 → 0,71 | 0,70 → 0,72 | 0,70 → 0,74 | — |
| Contra a casca (o muro blindado), comparado ao golpe | 1,00 = 1,00 | 1,00 = 1,00 | 1,00 = 1,00 | a casca pesa nele a metade do que pesa no golpe |
| Contra o imune (o muro imune ÷ sem jeito): arcano · golpe · tanque | 1,00·1,00·1,00 → 1,00·**0,39**·0,99 | 1,00·0,99·0,29 → 1,01·**0,39**·1,00 | 0,99·1,00·**0,00** → 0,99·1,00·**0,00** | o arcano ≤ 0,8, o pior das três |

**I2 🔶.** A frequência é a cara mais forte da v2: o arcano solta de 8 a 12 vezes mais poderes que o golpe (hoje 2 a 6). A área não:
os alvos por poder ficam iguais ou caem um pouco (1,75 → 1,60 no 400), porque os poderes a mais vêm do Lançador e do Foco (mais
estouros, não estouros maiores) e o poder do Leque conta como três poderes de um alvo. E **o contra está invertido**: no muro com
o protegido em toda leva, quem sofre é o tanque (0,00 no 400) e, na v2, o golpe no 120 e no 220 (0,39); o arcano passa como se
não houvesse imune (0,99–1,01). A defesa não tem o "contra" do arcano que o dono descreveu (I10).

### I3 · O tanque: aguenta e puxa; o dano vem da defesa, do reflexo ou de umas magias; sofre contra a cura e a vida grande

| Critério | 120 | 220 | 400 | O alvo proposto |
|---|---|---|---|---|
| Aguenta (o dano que leva por vida): tanque ÷ a média dos outros | 1,56 → 1,54 | 2,12 → 2,14 | 2,44 → **2,44** | ≥ 2 a partir do 220 |
| Atrai (a parte dos golpes da arena que vão nele) | 38% → **32%** | 59% → **39%** | 62% → **42%** | ≥ 50% (dois tanques em seis) |
| O dano dos espinhos e do reflexo | 26% → 18% | 46% → 42% | 57% → 51% | ≥ 50% somando a defesa no golpe (o Bastião) |
| O dano em um alvo (o golpe e o crítico; com o Bastião, a defesa no golpe) | 51% → 65% | 37% → 46% | 30% → 30% | — |
| Contra a cura (o muro regenerando ÷ sem jeito) | 1,00 → 1,00 | 1,00 → 1,00 | 1,00 → 1,00 | o tanque ≤ 0,85, os outros ≥ 0,95 |

**I3 🔶.** O tanque aguenta 2,4 vezes os outros no 400 (igual a hoje) e metade do dano dele vem do reflexo (51%; hoje 57%). Mas
**ele puxa menos na v2** (62% → 42% dos golpes no 400): o Atirador do golpe escolhe o alvo e ignora a Provocação, então os golpes
vão no mais frágil, não no tanque. É uma identidade (o golpe que escolhe) contra a outra (o tanque que puxa). E o contra dele (a
cura e a vida grande) não aparece na defesa (o muro regenerando ÷ 1,00 para todos).

### I5 · Os talentos apagados (o grau V no número dele, no 400)

| Talento | Hoje | v2 |
|---|---|---|
| Golpe: Firme · Letal · Ponta · Ímpeto · Certeiro · Águia · Duplo · Sangria | +41% · +367% · +100% · +24% · **+1%** · +24% · +440% · +76% | +44% · +122% · +100% · +49% · **+16%** · +36% · +63% · +458% |
| Arcano: Canalizar · Eco · Foco · Fresta · Vastidão · o do elemento · Selo · Transbordo | +54% · +172% · **0%** · +100% · +78% (no grupo +32%) · +181% · +100% · **0%** | +127% · +76% · **0%** · +100% · +78% (no grupo **+21%**) · +181% · +100% · +100% |
| Tanque: Casca · Vigor · Espinhos · Provocar · Pele gelada · Guarda arcana | +71% · +17% · +150% (reflexo no grupo +43%) · +100% (atrai +57%) · +440% · +100% | +86% · +39% · +141% (reflexo +44%) · +100% (atrai **+30%**) · +440% · +100% |
| Os que a v2 funde ou tira | o Talho rápido **0%**, o Ritmo de caça, a Pedra, o Aparo, a Retomada, o Alento | — |

**I5 🔶.** A v2 acende o **Certeiro** (de +1% para +16% de crítico: a faixa pessoal funciona) e o **Transbordo**; o Talho rápido
(apagado hoje) foi fundido na Sangria. Seguem apagados ou fracos:

- **o Foco** (0% nos poderes por segundo no 400, nos dois): no 400 o arcano já solta um poder por golpe sem ele, e o que passa
  disso vira força pelo `GARRA_OVER`, mas o `freq_k` (cada golpe adiantado deixa o poder 15% mais fraco) come a força: sem o
  Foco, o poder do arcano no 400 é 5% **maior** (9.851 contra 9.351). No 220 ele dobra os poderes (1,41 → 2,83 por segundo);
- **a Vastidão no grupo** (+21% nos alvos por poder; o raio sobe 78%, mas pouco disso vira alvo);
- **a Provocação no grupo** (+30% nos golpes atraídos; hoje +57%): o Atirador ignora a Provocação.

### I6 · Os caminhos dentro do galho (o 220, a v2)

| Galho | Caminho | Ritmo | Crítico | Poderes/s | Do dano: crítico · poder · reflexo | Alvos/poder | Dano/s | Aguenta |
|---|---|---|---|---|---|---|---|---|
| Golpe | veloz (Ímpeto e Duplo primeiro) | **2,85** | 64% | 0,29 | 66% · 4% · 4% | 1,17 | 7.102 | 87.810 |
| Golpe | crítico (Letal e Certeiro primeiro) | 1,91 | **75%** | 0,24 | **73%** · 4% · 2% | 1,16 | 7.915 | 89.266 |
| Arcano | frequência (Foco primeiro) | 2,78 | 64% | **2,83** | 0% · 95% · 2% | 1,27 | 11.421 | 101.251 |
| Arcano | área (Vastidão e o do elemento primeiro) | 2,78 | 64% | 1,41 | 2% · 92% · 2% | **1,59** | 10.749 | 100.413 |
| Tanque | proteção (Provocar e Pele gelada primeiro) | 1,24 | 64% | 0,18 | 35% · 12% · 27% | 1,18 | 1.582 | 201.103 |
| Tanque | reflexo (Espinhos primeiro) | 1,24 | 64% | 0,18 | 34% · 11% · **35%** | 1,12 | **2.183** | 198.090 |

**I6 🔶.** No meio da vida os caminhos dão perfis diferentes com força parecida: o golpe veloz bate 49% mais rápido e o crítico
crita 11 pontos a mais, com dano por segundo a 11% um do outro; o arcano de frequência solta o dobro de poderes e o de área pega
25% mais alvos. O tanque se separa menos (o reflexo dá 8 pontos a mais do dano e 38% mais dano por segundo; a proteção não se vê
na ficha: a parte dos golpes que ele atrai fica para a próxima rodada da régua). **No 400 não há caminho dentro do galho**: o
galho puro fecha nos 80 pontos com tudo, e a escolha passa a ser a habilidade (o H) e o híbrido (o V1, com a trava). O
achado é estrutural: a escolha de talento só existe do 50 ao 400.

### I10 · O muro por jeito de leva

| Leva (÷ sem jeito) | Golpe hoje → v2 | Arcano | Tanque |
|---|---|---|---|
| Blindado | 1,00 → 1,00 | 1,00 → 1,00 | 1,00 → 1,00 |
| Esquivo | 1,00 → 1,00 | 1,00 → 1,00 | 1,00 → 1,01 |
| Regenerando | 1,00 → 1,00 | 1,00 → 1,00 | 1,00 → 1,00 |
| Imune (o protegido em toda leva) | 1,00 → 1,00 (0,39 no 120 e no 220) | 0,99 → 0,99 | **0,00 → 0,00** |

**I10 ❌.** O muro segue sem ver a build: a casca, a esquiva e a regeneração da defesa pegam as três igual (1% de diferença), e o
imune pune o tanque (que para no nível 1) em vez do arcano. A causa é conhecida (a proposta, §13.4): a defesa usa a casca como
uma fração fixa (`1 − armor`), não relativa ao tamanho do golpe, e o protegido é imune ao elemento principal de quem bate (o
tanque bate quase só com o golpe do elemento dele). É a etapa 3 do motor único (`docs/bichinho-motor-unico.md`): a defesa passa
a usar a casca da arena (`petarena.through`: o golpe pequeno sente mais) e o imune ao poder, não ao golpe. Os chefões (o outro
campo do I10) são a rodada 5 (P1).

## O placar do grupo I

| ID | Estado | Onde está |
|---|---|---|
| I1 · Golpe | 🔶 | No 400: o crítico (+11 pontos, +2,0 de dano), o alcance (+29%), um alvo (96%) ✅. O ritmo não se separa do arcano (2,67 contra 2,60) ❌. No 120 e no 220 o alcance e o crítico ainda são os dos outros. O contra na defesa não existe (I10) |
| I2 · Arcano | 🔶 | A frequência ✅ (8 a 12 vezes os poderes do golpe). A área não melhora (1,75 → 1,60 alvos por poder no 400) ❌. O contra (o imune) está invertido: pune o tanque e o golpe, não o arcano ❌ |
| I3 · Tanque | 🔶 | Aguenta ✅ (2,4 vezes) e o dano vem do reflexo ✅ (51%, a Carapaça a 15% soma). Puxa menos que hoje (62% → 42% dos golpes no 400) ❌, porque o Atirador ignora a Provocação. O contra (a cura) não existe na defesa |
| I4 · Suporte | ✅ | Fora do escopo (o dono) |
| I5 · Nenhum talento apagado | 🔶 | O Certeiro e o Transbordo acenderam. Seguem fracos: o **Foco** no 400 (0% nos poderes, −5% no poder), a **Vastidão** no grupo (+21% nos alvos), a **Provocação** no grupo (+30% nos golpes atraídos; hoje +57%) |
| I6 · Escolhas relevantes | 🔶 | No 220 os caminhos dão perfis diferentes com força parecida (o golpe veloz e o crítico; o arcano de frequência e de área) ✅; o tanque se separa pouco. No 400 o galho fecha inteiro: a escolha é a habilidade e o híbrido |
| I7 · Talento forte pede investimento | ✅ | A trava do grau III no código (`def7207`), com as pedras de 20 e 40 |
| I8 · A segunda habilidade | 🔶 | O H da rodada 3; a rede que decide é a rodada 4 (N3) |
| I9 · Perceptível | 🔶 | Espera a v2 na página e as contas sintéticas jogando |
| I10 · Nos três campos | ❌ | O muro não vê a build (1% entre as três em todo jeito de leva); os chefões são a rodada 5 |

## As correções propostas (a escada) e os números-alvo

Cada uma sobe a escada do mapa (ajustar → ligar → recontextualizar → estender → criar) e fica atrás da chave. Só a do Foco foi
medida nesta rodada; as outras têm a direção e o número que a ficha já mostra, e o equilíbrio se confere depois de cada uma.

1. **O ritmo do golpe (I1) — ajustar a pedra do arcano.** O Lançador ("conjura 50% mais vezes") acelera o golpe inteiro do arcano
   (1,74 → 2,60 por segundo no 400) e apaga a cara do golpe. Ajuste: o Lançador acelera a garra (o poder sai mais cedo), não o
   golpe. O que a ficha já diz: sem o efeito no golpe, o arcano bate 1,74 por segundo e o golpe passa a 1,53 vez ele. O risco:
   no 400 o arcano já solta um poder por golpe (o teto), e o Lançador na garra viraria força, não poderes; o par desta correção é
   a do Foco (abaixo). **O alvo:** o golpe ≥ 1,3 vez o ritmo do arcano em toda faixa.
2. **O "de longe" do golpe (I1) — devolver uma regra que saiu.** O recuo do Atirador que não perde o ritmo: no duelo do 400, ele e
   os 30% colado valiam 6 pontos contra o tanque e 5 contra o arcano (a rodada 3, "Depois das decisões"), e a distância do golpe
   cai de 0,82 para 0,77 do alcance sem a posição. **O alvo:** a distância ÷ alcance do golpe ≥ 0,8 e a maior das três.
3. **O tanque que puxa (I3) — ajustar o Atirador contra a Provocação.** Hoje o Atirador ignora a Provocação inteira, e o tanque
   atrai 42% dos golpes (hoje no jogo, 62%). Ajuste: o Atirador escolhe o alvo, mas a Provocação no grau V (ou o tanque a menos de
   meio alcance dele) ainda o chama. É o contrajogo dos dois: o golpe escolhe, o tanque investido puxa. **O alvo:** o tanque
   atrai ≥ 50% dos golpes com dois tanques em seis.
4. **O Foco apagado (I5) — ajustar o talento.** No 400 o arcano já chega a um poder por golpe sem o Foco, e cada golpe que ele
   ainda adianta tira 15% do poder (o `freq_k`). **Medido** (a variante `V2["foco_teto"]`, `e221c42`, só a ficha): se o `freq_k`
   pesar só no que adianta de verdade, o Foco passa a somar 31% no poder do 400, mas o arcano inteiro sobe 63% (os itens e os
   outros talentos também passavam do teto). Não fica assim: a versão que serve é o Foco do grau V que passa do teto virar um
   segundo poder pela metade (o Eco do Foco), com o resto do teto como hoje. **O alvo:** cada talento no grau V move o número
   dele em ≥ 10% no contexto dele.
5. **A área do arcano (I2) — recontextualizar a Vastidão.** O raio sobe 78%, mas os alvos por poder só 21%: na arena os bichinhos
   não ficam juntos. A Vastidão pode somar alvos ao Leque (já soma 2% por grau) e ao poder comum um salto curto (o que o Transbordo
   faz com a sobra). **O alvo:** ≥ 1,8 alvos por poder no 400 e ≥ 1,4 no 220.
6. **O contra de cada build na defesa (I1, I2, I3, I10) — a etapa 3 do motor único.** A casca da defesa como a da arena (o golpe
   pequeno sente mais: `petarena.through`), o imune ao poder e não ao golpe, e a cura que pesa em quem tem menos dano. Não é da v2:
   é do motor único, e a v2 não a resolve. **Os alvos:** no muro por jeito de leva, o golpe ≤ 0,85 contra o blindado e o esquivo,
   o arcano ≤ 0,8 contra o imune, o tanque ≤ 0,85 contra o regenerando, e as outras duas ≥ 0,95 em cada um.

Os números-alvo são a proposta para o dono validar; a régua de cada um é a da tabela acima (`scripts/bichinho_identidade.py`).
