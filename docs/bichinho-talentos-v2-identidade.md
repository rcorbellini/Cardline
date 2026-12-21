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

## I12 · O modelo da garra na v2 (16/12, a segunda resposta do dono)

> O dono: "o segundo poder era uma proposta de outro talento [...] como no talento v2 vamos ter mais coisa que gasta garra, temos
> que desvincular cada vez mais golpe × garra; ele [o Foco] poderia encher mais rápido a garra ou aumentar a quantidade de garra
> que o personagem pode ter, se ele já tá enchendo muito; precisa pensar nesse v2 como fica a garra e como ele vai influenciar nela".

**O "segundo poder" da proposta** é o **Eco arcano** ("1 em 4 repete pela metade", §5.3 da proposta): o poder que sai de novo,
mais fraco. O Selo arcano ("o segundo poder no mesmo alvo") e o Meteoro ("guarda dois poderes", §6.2) são os outros dois que
falam de um segundo poder. O que eu propus na primeira resposta ("o Foco que passa do teto vira um segundo poder pela metade")
era trazer o Eco para dentro do Foco: duplica um talento que existe e não resolve a garra. Saiu.

### O inventário (lido no código: `petarena.brawl`, `petfighter`, `petpower.garra`, `petskills`)

| | Hoje (a chave desligada) | Na v2 |
|---|---|---|
| **Enche: o golpe** | cada tentativa de golpe (acerto ou erro) enche `centro ÷ o ritmo dele` (o ritmo do centro, `GARRA_CENTRO`, 11/12): a garra por segundo é a mesma para o rápido e o lento, mas só corre enquanto ele bate | igual |
| **Enche: a dor** | cada 12% da vida perdida (`PAIN_CHARGE`) dá um ponto, até o máximo (`full`) | igual |
| **Enche: o fôlego** | guardando, um ponto a cada 1,5 s; recuando, a cada 2,5 s (`GUARD_CHARGE`, `BACK_CHARGE`), até o máximo | igual |
| **Enche: a ajuda** | o suporte dá garra a quem ele ajuda (`gain_for`) | igual |
| **O preço do poder** (`every`) | 8 golpes (o arcano 6, `GARRA_ARCANO`), menos o Foco (um a menos por grau), a Ampulheta e o Oráculo (as escolhas), mais o Ímpeto e a Cadência | o mesmo, e o Lançador acelera o golpe inteiro do arcano (×1,5: a garra por segundo sobe junto) |
| **O teto** | `full` (o preço do poder) para a dor e o fôlego; **o golpe não tem teto**: a sobra fica para o próximo poder | o mesmo, mais o contrato (G3): quem segura o poder (a Fúria, o Avatar, juntando para o Meteoro) não passa do máximo da habilidade |
| **O que passa de um poder por golpe** | vira força do poder (`GARRA_OVER` 1,1 por golpe), e cada golpe adiantado deixa o poder 15% mais fraco (`freq_k`): a conta líquida é uma perda (0,935 por golpe a mais) | igual: por isso o Foco no 400 não muda os poderes e tira 5% do poder (o I5) |
| **Gasta: o poder** | o preço inteiro, a sobra fica | igual |
| **Gasta: o combo** | quem solta junto com o amigo zera a garra | quem segura o poder não entra (G6) |
| **Gasta: as habilidades** | — | o Tiro, o Leque, o Avatar, a Investida e a Carapaça, um poder; a Cambalhota e o Brado, meio; o Meteoro guarda dois; a Fúria entra de graça e gasta um ponto por golpe no modo |
| **Tira de quem leva** | o Golpe firme (um ponto, às vezes) e o empurrão da maré (um ponto) | igual |

**O que o inventário mostra:** a garra já é quase do relógio (a mesma por segundo para todos, desde 11/12), mas ela ainda corre
pelo golpe (só enche enquanto ele bate) e **o poder só sai no lugar de um golpe** (um por golpe, no máximo). Por isso: o Lançador,
para dar "mais magia", tem de acelerar o golpe do arcano (e apaga o ritmo do golpe, o I1); o Foco, quando o arcano já solta um por
golpe, não tem o que fazer (o I5); e a sobra vira força com perda.

## I11 e I10 · Uma regra só, e o lugar é que se ajusta (16/12)

> O dono: "Não é pra ficar colocando regras diferentes pra lugares diferentes, o motor único foi construído pra isso, a forma de
> balancear é alterando o lugar e não o talento".

### A regra de hoje, lida no código (a defesa contra a arena)

| | A arena (`petarena`) | A defesa (`petdefense`) | A mesma regra? |
|---|---|---|---|
| **A casca** | relativa ao tamanho do golpe (`through`: segura `a ÷ (a + 5 × golpe)`): o golpe pequeno sente mais, o grande fura; o poder sente menos (`POWER_ARMOR`) | uma fração fixa do golpe (`1 − casca`, até 0,8, mais a do tatu vizinho); **o poder não sente a casca** ("o estouro, sem casca nem esquiva") | **não** |
| **A esquiva** | a chance de acertar pela destreza contra a velocidade (`aim`), no golpe; o poder não erra | uma chance fixa do monstrinho (`dodge`, até 0,5), só no golpe | **não** (a forma), sim (só no golpe) |
| **A regeneração** | o Vigor e o roubo de vida dos bichinhos | a do monstrinho (o Iéti, o Devorador, o jeito "regenerando"), parada pelo fogo e pelo golpe forte | são coisas diferentes (os bichinhos contra os monstrinhos) |
| **O imune** | não existe (só a resistência do mesmo elemento, `V2["resist"]`, em teste) | o protegido não sente **nada** de quem tem o elemento dele: o golpe, o poder, os efeitos e os espinhos; o combo passa | — |
| **Os números do bichinho** | o lutador (`petfighter`, o perfil `arena`) | o mesmo lutador, com o perfil `defesa` (o item inteiro em vez do logaritmo, o crítico pelas faixas, a vida dos postos) | o motor é um só; o perfil é a dívida (`docs/bichinho-motor-unico.md`) |

As diferenças da casca e da esquiva são do motor único (a etapa 3: a defesa com a casca da arena). O commit `b3e9666` ("o muro
com a regra da arena na defesa", da outra sessão) já mede a defesa com os campos da arena; não mexi.

### Por que o imune pune o tanque e o golpe, e não o arcano

O protegido (`petdefense.shielded`) é imune ao bichinho do elemento dele, no golpe e no poder. Sozinho no muro, a diferença vem
de como cada build mata, não da regra:

1. **O arcano mata em área.** O estouro no protegido faz 0, mas pega os vizinhos (cada um é conferido à parte), e o arcano não
   fica parado num alvo: a leva cai em volta do protegido.
2. **O golpe e o tanque matam um por vez.** Eles escolhem o alvo e ficam nele; só trocam de alvo depois do nível 1.000 do que a
   pessoa vê (`can_retarget`) e com as tentativas que o humor dá (`RETARGET_TRIES`). No 120 e no 220 o muro do golpe fica entre 760
   e 1.330 (por isso 0,39: ele para no protegido); no 400 (2.345) ele já troca e passa.
3. **O dano do tanque é o reflexo**, e o protegido também não sente os espinhos de quem é do elemento dele (o `hurt` confere o
   escudo em todo tipo de dano menos o combo): o tanque sozinho não tem o que fazer contra ele e para no nível 1.

### Por que o muro "não vê a build"

O muro conta níveis, e a vida dos monstrinhos cresce **7,5% por nível** (`GROWTH` 1,075). Qualquer contra que seja uma fração fixa
some na conta: perder 20% do dano (a casca do blindado no golpe) custa `log 1,25 ÷ log 1,075` ≈ **3 níveis** de um muro de 2.345;
a esquiva de 15%, uns 2. O ruído da régua é de ±10 níveis. Medido (o 400, a v2, em níveis a menos que sem jeito): o golpe −5 no
blindado e −3 no esquivo; o arcano −4 e −4; o tanque 0 e +14. **Nenhum jeito de leva separa as builds em níveis.**

Isso muda o que o I10 pode pedir: no muro (o recorde em níveis), o contra de uma build só aparece se for **grande** (perder metade
do dano são 10 níveis) ou se travar (o protegido para quem não tem outro jeito de matar). Onde o contra aparece de verdade é no
tempo: quanto cada build leva para limpar uma leva do lugar, o que vira farm por hora.

### O modelo proposto e as três opções medidas

**O que fica igual em todas:** a garra corre no ritmo do centro (a mesma por segundo para o rápido e o lento), mais a dor, o fôlego
e a ajuda; o poder e a habilidade dividem o mesmo pote; o contrato da garra (G1 a G8) vale.

**O que muda (as opções, atrás da chave, `V2["garra"]`):**

| | 0 · hoje na v2 | **1 · o poder sai pela garra** (a recomendada) | 2 · um poder por golpe, a sobra vira força |
|---|---|---|---|
| O Lançador | acelera o golpe do arcano (×1,5) | acelera a **garra** (×1,5), não o golpe | acelera a garra |
| O que passa de um poder por golpe (o Foco, os itens) | vira força com perda (`GARRA_OVER` contra o `freq_k`) | **enche a garra** (o Foco enche mais depressa) | vira força (a regra de hoje), sem perda |
| O teto | o golpe sem teto (a sobra guardada), a dor e o fôlego no preço de um poder | **dois poderes** para todos (a garra perdida acima disso a régua conta) | um poder |
| Quantos poderes por golpe | um | **até dois**: com a garra cheia de dois, sai o segundo no mesmo golpe | um |
| O papel do Foco | adiantar; no 400, nada (o teto já chegou) | adiantar e, passado o teto de um por golpe, encher a garra: **mais poderes, cada um com a força de hoje** | adiantar; passado o teto, força |

**Medido** (o 400; a ficha e o ciclo, dois de cada build, 200 rodadas; o duelo, 6 lutas por par só com os pares do arcano):

| | 0 · hoje na v2 | 1 · pela garra | 2 · a sobra vira força |
|---|---|---|---|
| O ritmo do arcano (golpes/s) · o do golpe | 2,60 · 2,67 (**1,03×**) | 1,74 · 2,67 (**1,53×**) | 1,74 · 2,67 (1,53×) |
| A garra por golpe do arcano (em poderes) | 1,02 | 2,04 | 1,00 (a sobra vira força) |
| A força de cada poder | 9.351 | 6.881 | 14.026 |
| Os poderes por minuto do arcano (o ciclo) · do golpe | 97 · 8,4 | **135** · 8,5 | 78 · 8,1 |
| O dano por segundo do arcano no ciclo | 45,8 mil | 47,0 mil (+3%) | 51,9 mil (+13%) |
| O duelo: golpe > arcano · arcano > tanque | 74% · 78% | 63% · 81% | 58% · **90%** |
| O contrato da garra | o golpe sem teto | teto de dois poderes; nada trava (o poder sai na garra cheia) | teto de um |

**A recomendada é a 1.** É a única em que as duas identidades aparecem juntas: o golpe é o mais rápido (1,53 vez o arcano) e o
arcano é o que mais solta magia (135 poderes por minuto, 16 vezes o golpe), com a mesma força de hoje (o dano por segundo +3%).
O Foco passa a fazer o que o nome diz em toda faixa (mais poderes, não mais força), e a garra tem teto para todos (o G). O
custo: no duelo o arcano sobe contra o golpe (63% para o golpe, abaixo da meta de 65) e a régua precisa medir o ciclo e as
habilidades que guardam garra (o Meteoro) com o teto de dois. A 2 deixa o arcano soberano contra o tanque (90%) e com menos
magia (78 por minuto). A 0 é a de hoje: o Lançador apaga o ritmo do golpe.

**O que o dono decide:** o modelo (a 1, recomendada), e se o teto de dois poderes vale para todos ou só para quem tem o Foco no V
("guardar mais", a outra leitura da ideia dele). Depois disso, a régua inteira (o triângulo, o ciclo, as habilidades) com o
modelo ligado.

## O recuo do Atirador, a Provocação e a Vastidão (16/12, a segunda resposta do dono)

Cada um ligado sozinho por cima do anterior, medido pela identidade (o ciclo do 400, dois de cada build, 200 rodadas) e depois pelo
equilíbrio (a matriz do triângulo com os três ligados, 8 lutas por par; a arena de seis no fim desta seção).

| | O que mede | Antes | Depois | O alvo |
|---|---|---|---|---|
| **O recuo do Atirador** (`76a7a8b`) | a distância do golpe ÷ o alcance (a arena) | 0,78 | 0,77 | ≥ 0,8 ❌ |
| | o dano por segundo do golpe na arena | 35,6 mil | 37,9 mil (+6%) | — |
| | o duelo do 400: tanque > golpe · golpe > arcano | 77% · 68% | **70% · 74%** | 65–80 ✅ |
| **A Provocação no grau V chama o Atirador** (`4ef7647`) | os golpes que o tanque atrai | 42% | **64%** | ≥ 50% ✅ |
| | o dano por segundo do tanque (o reflexo) | 6,5 mil | 10,1 mil | — |
| **A Vastidão soma um alvo** (`90dee57`) | os alvos por poder do arcano no grupo | 1,59 | **2,00** | ≥ 1,8 ✅ |
| | o dano por segundo do arcano | 45,8 mil | 47,9 mil (+5%) | — |

- **O recuo devolve o golpe ao duelo**, mas não o leva mais longe: na arena ele bate à mesma distância (0,77; com a posição na
  ponta era 0,82). O alvo de 0,8 só volta com a posição, que o dono deixou fora. Fica a pergunta para ele: a distância é o número
  certo do "de longe", ou o recuo (o golpe que não perde o ritmo quando o outro chega) já é a cara pedida?
- **A Provocação** resolve o conflito do I3 do jeito do dono (o tanque investido puxa até o golpe que escolhe): o tanque volta a
  atrair mais que no jogo de hoje (64% contra 62%), e o golpe perde 8% do dano na arena (ele bate no tanque). No I5, a Provocação no V
  agora move os golpes atraídos em +22 pontos (42% → 64%) só pela regra nova, além do que ela já fazia.
- **A Vastidão** passa de 1,59 para 2,00 alvos por poder, com o dano subindo só 5% (o alvo a mais leva metade do estouro). O tanque
  híbrido, que leva a Vastidão no II, também pega mais (1,22 → 1,48).

**A arena de seis com os três ligados mostrou um problema, e a Provocação foi ajustada** (`4ef7647` → o commit seguinte). Com a
Provocação do V chamando o Atirador a até 1,5 do alcance dele, o golpe ficava preso nos espinhos do tanque e o arcano mandava no
fim. Separado (800 a 1.000 rodadas do ciclo, o 400; o placar golpe · arcano · tanque, e o último em pé sem volta do arcano):

| A Provocação do V chama o Atirador a até | Atrai (o tanque) | Placar | Último em pé sem volta: arcano · a célula maior |
|---|---|---|---|
| nunca (como era) | 42% | 0,96 · 1,05 · 0,98 | 1,30 · o tanque da sombra com a Carapaça 2,51 [1,83–3,19] |
| 1,5 do alcance (a Provocação de sempre) | 64% | **0,84 · 1,16** · 0,99 | **1,88** · o arcano da maré com o Leque **2,97 [2,37–3,57]** (e 2,76 [2,17–3,35] no 600) |
| 1,0 | 59% | 0,87 · 1,14 · 0,99 | 1,74 · 2,78 [2,13–3,43] |
| **0,6 (fica)** | **49%** | **0,92 · 1,09 · 0,99** | **1,48** · 2,34 [1,70–2,98], na beira |
| (a 1,5, mas sem a Vastidão) | — | 0,86 · 1,15 · 0,99 | 1,82 · o arcano da folha com o Leque 2,71 [2,07–3,36] |

A causa é a Provocação, não a Vastidão (sem a Vastidão o placar fica igual). A 1,5 o arcano da maré com o Leque passa do dobro com
o intervalo inteiro na semente 0 e no 600 (o domínio local confirmado, a regra do D2); a 0,6 nenhuma célula fica acima do dobro com
o intervalo inteiro, o tanque atrai 49% (o alvo era 50%) e o golpe fica com 0,92 do placar. **Fica 0,6**: o tanque investido puxa o
Atirador que chega perto dele, não o que está longe.

**O triângulo com os três ligados** (8 lutas por par, semente 0; a Provocação ainda a 1,5, o duelo quase não muda com ela):

| Nível | Antes do recuo (16/12, os três ajustes) | Com o recuo | Com o recuo, a Provocação e a Vastidão | Acima de 90% (de 441) |
|---|---|---|---|---|
| 310 | 92 · 60 · 73 | 90 · 66 · 73 | **90 · 67 · 73** | 204 · 66 · 93 |
| 400 | 77 · 68 · 78 | 70 · 74 · 78 | **70 · 74 · 78** | 49 · 99 · 135 |
| 600 | 74 · 66 · 76 | 67 · 73 · 77 | **67 · 73 · 77** | 37 · 92 · 127 |

O 400 e o 600 na meta (65–80). O 310 segue o do tanque completo contra o golpe incompleto (90%), aberto desde a rodada 3. Lideram o
um contra um, na beira (22 a 25 de 42), o golpe da folha e da maré com a Fúria e o arcano da rocha e da sombra com o Avatar no 400;
nenhuma lidera dois campos.

### As propostas no lugar, medidas (o muro por lugar e a régua C)

Três propostas, cada uma só um número de lugar que já existe (`scripts/bichinho_lugar.py`, sem mexer no jogo), medidas no muro de
cada build em seis lugares (a v2, o 400, `bichinho_talentos_v2.py muro`) e na régua C (`bichinho_geracoes.py casos`, as 9 contas da
cópia do banco, a chave desligada; a média dos casos G0 a G5):

| Proposta | O que muda | Régua C: passa · G1–G3 · no principal · níveis/dia sozinho · moedas |
|---|---|---|
| hoje | — | 70% · 67% · 22% · 864 · 100% |
| `jeitos` | o blindado (casca 0,3) e o esquivo (0,2) desde o nível 1, em toda leva que pode ter jeito | 70% · 67% · 22% · 864 · 100% |
| `casca` | a casca e a esquiva de todos os monstrinhos 1,5 vez | 70% · 67% · 22% · 864 · 100% |
| `protegido` | o protegido do nível 300 em diante, um a cada três (hoje do 1.000, um a cada quatro) | 68% · **63%** · 21% · **813** · 100% |

**O muro por lugar** (o 400, a média de três elementos; hoje → com o protegido do 300):

| Lugar | Golpe | Arcano | Tanque |
|---|---|---|---|
| Praça | 2.069 → 2.070 | 2.069 → 2.076 | 2.022 → 2.063 |
| Dunas | 1.681 → **1.073** | 1.689 → 1.084 | 1.665 → **675** |
| **Abismo** | 2.000 → 2.000 | 2.018 → 2.020 | **1.280** → 1.992 |
| Cidadela | 2.020 → 2.021 | 2.029 → 2.030 | 1.997 → 2.003 |
| Geleira | 1.754 → 1.080 | 1.757 → 1.090 | 1.699 → 1.080 |
| Pântano | 2.060 → 2.061 | 2.070 → 2.091 | 2.058 → 2.056 |

**O que as medidas dizem:**

1. **A casca e a esquiva maiores não aparecem em lugar nenhum** (o muro e a régua C iguais, ±1%). É a conta do `GROWTH`: um
   fator fixo vira poucos níveis.
2. **O lugar já mostra um contra, e é o do tanque:** no **Abismo** (o Devorador: vida 3 vezes e regenera; a Sombra-viva: esquiva
   0,35), o tanque para em 1.280 e os outros em 2.000 (−36%). É o "sofre contra quem cura ou tem muita vida" do pedido, feito
   só pela mistura do lugar (`WAVES`). O jeito do dono funciona onde o lugar é **feito** do contra, não onde ele leva um pouco dele.
3. **O protegido mais cedo pune pelo elemento, não pela build:** ele derruba o muro das Dunas e da Geleira para as três (os lugares
   em que 70% dos monstrinhos são do elemento da casa, e dois dos três elementos medidos batem com eles), e o tanque mais (675). Na
   régua C, o sucessor passa menos cedo (G1 a G3, 67% → 63%) e sobe menos sozinho (864 → 813 níveis por dia); o farm não estaciona
   (as moedas 100%), mas o começo fica mais duro.

**A proposta (a decisão do dono):**

- **O lugar do contra de cada build**, pela mistura que já existe (`WAVES`): o Abismo segue sendo o do tanque; um lugar "da casca"
  para o golpe (as Dunas, com o Escaravelho e o Tatu em peso, que guardam os vizinhos); e o do arcano é o mais difícil, porque pela
  regra única o imune é do elemento (pune quem é do elemento dele, de qualquer build), e o arcano passa por matar em volta. Medir a
  mistura das Dunas com o golpe é o próximo passo, com a régua C conferindo que o sucessor do golpe não estaciona lá.
- **O I10 medido em tempo, não em níveis:** o muro (o recorde) esconde todo contra que não trava. O farm vem do tempo de limpar a
  leva no nível da conta: a régua do I10 deve ser o tempo por leva de cada build em cada lugar, no nível em que ela farma.
- **O protegido do 300** não: pune o elemento, endurece o começo do sucessor e não dá a cara do arcano.

## A garra da v2, a opção 1 (16/12, a decisão do dono)

**O que entrou (`ab83722`, a peça "garra" da v2, desligada no jogo):** o poder sai pela garra, sem esperar o golpe (até dois no
golpe, e a garra cheia solta o resto entre um golpe e outro, no alvo ao alcance); o Lançador acelera a garra, não o golpe; o que
passa de um poder por golpe (o Foco, os itens) enche a garra; todos guardam até dois poderes (`petskills.GARRA_TOP`). A régua
compara com `V2["garra"] = 0` (o de antes).

**O contrato da garra refeito (G1 a G9):**

| | Com o modelo da v2 | A prova |
|---|---|---|
| Conservação | a garra nunca negativa e nunca acima de dois poderes, por qualquer fonte (o golpe, a dor, o fôlego, a ajuda) | `test_the_garra_stays_between_zero_and_the_top_with_every_skill`, agora nos dois modelos (as nove habilidades) |
| Nenhum ciclo sem fim | o estouro da Carapaça e os reflexos seguem sem voltar; o poder pela garra gasta a garra | `test_the_shell_burst_and_the_reflections_do_not_loop` |
| A reserva do Meteoro | junta dois poderes (o teto dele é o mesmo de todos); quem junta não solta pela garra nem entra no combo | `test_the_meteor_saving_never_locks_the_power`, `..._does_not_vanish_in_a_friends_combo` |
| A Fúria e o Avatar seguram o poder | quem segura o poder não solta pela garra (`holds_power`) e não passa do teto | `test_the_fury_holds_the_power_from_the_hit_that_opens_it` e o de conservação |
| O poder sem esperar o golpe | um bichinho que bate devagar e enche três poderes por golpe solta mais no modelo novo | `test_the_v2_garra_releases_the_power_without_waiting_for_a_hit` (novo) |
| O Lançador | acelera a garra, não o golpe | `test_the_v2_launcher_speeds_the_garra_not_the_blow` (novo) |

**A identidade com a garra nova** (o 400; a ficha e o ciclo, dois de cada build, 150 rodadas):

| | Antes (o modelo de hoje na v2) | Com a garra nova | O alvo |
|---|---|---|---|
| O ritmo do golpe ÷ o do arcano: 120 · 220 · 400 | 0,78 · 1,03 · 1,03 | **1,17 · 1,54 · 1,53** | ≥ 1,3 (✅ do 220 em diante; no 120 o golpe ainda não tem o Ímpeto V) |
| Os poderes por minuto do arcano (o golpe): 120 · 220 · 400 | 82 · 121 · 100 (10) | **91 · 153 · 132** (9–11) | ≥ 5 vezes o golpe ✅ |
| Os alvos por poder do arcano (o 400) | 2,00 | 1,99 | ≥ 1,8 ✅ |
| O Foco no grau V (a garra por segundo, em poderes) | 0% | **+21%** (2,93 → 3,54) | ≥ 10% ✅ (o I5 acende) |
| O Lançador (a garra por segundo; o ritmo) | o ritmo +50% | **a garra +50%** (2,36 → 3,54), o ritmo igual (1,74) | ✅ |
| O dano por segundo do arcano no ciclo | 46–48 mil | 49,3 mil | — |
| Os golpes que o tanque atrai | 49% | 48% | ≥ 50% 🔶 |

## O contra pelo lugar (16/12, a decisão do dono)

**O que entrou (`53aad1a`, a peça "lugar" da v2, desligada no jogo):** a mistura das levas de três lugares puxa para os monstrinhos
que já são de lá (`petskills.PLACE_MIX`, lida em `petdefense.roster`): as **Dunas** para o Escaravelho (casca 0,55 que guarda os
vizinhos: o contra pensado para o golpe), o **Abismo** para o Devorador (vida 3 vezes e regenera: o do tanque) e a **Cidadela** para a
Harpia (voa rápida e espalhada: o estouro em área pega menos, o do arcano). Nenhum chefão mudou; o protegido segue no 1.000.

**O tempo para limpar a leva** (o I10 medido em tempo: o 400, a v2, a média de três elementos, no nível 1.900, perto do muro; o tempo da
rodada e a parte das rodadas em que a casa aguenta), antes → depois da mistura:

| Lugar | Golpe | Arcano | Tanque |
|---|---|---|---|
| praca | 100 s, passa 100% → 100 s, 100% | 100 s, passa 100% → 100 s, 100% | 100 s, passa 100% → 100 s, 100% |
| dunas | 100 s, passa 67% → 92 s, 67% | 100 s, passa 67% → 90 s, 67% | 100 s, passa 0% → 96 s, 67% |
| abismo | 90 s, passa 100% → 90 s, 100% | 90 s, passa 100% → 91 s, 100% | 92 s, passa 100% → 95 s, 100% |
| cidadela | 89 s, passa 100% → 100 s, 100% | 89 s, passa 100% → 100 s, 100% | 92 s, passa 100% → 100 s, 67% |
| geleira | 91 s, passa 67% → 91 s, 67% | 91 s, passa 67% → 91 s, 67% | 93 s, passa 33% → 93 s, 33% |
| pantano | 79 s, passa 100% → 79 s, 100% | 80 s, passa 100% → 80 s, 100% | 85 s, passa 100% → 85 s, 100% |
| pico | 92 s, passa 100% → 92 s, 100% | 90 s, passa 100% → 90 s, 100% | 96 s, passa 100% → 96 s, 100% |
| vulcao | 90 s, passa 67% → 90 s, 67% | 90 s, passa 67% → 90 s, 67% | 92 s, passa 67% → 92 s, 67% |
**O muro por lugar** (o 400, a v2, a média de três elementos), antes → depois:

| Lugar | Golpe | Arcano | Tanque |
|---|---|---|---|
| Praça | 2.069 → 2.069 | 2.069 → 2.071 | 2.022 → 2.022 |
| Dunas | 1.681 → 1.725 | 1.689 → 1.737 | 1.665 → **1.397** |
| Abismo | 2.000 → 2.000 | 2.018 → 2.002 | **1.280 → 1.278** |
| Cidadela | 2.020 → 2.024 | 2.029 → 2.035 | 1.997 → 2.010 |
| Geleira | 1.754 → 1.754 | 1.757 → 1.763 | 1.699 → 1.699 |
| Pântano | 2.060 → 2.060 | 2.070 → 2.077 | 2.058 → 2.058 |

**A régua C com a mistura** (as 9 contas, a chave desligada, os casos G0 a G5): passa 70% → 70%; G1 a G3 67% → 67%; no principal
22% → 21%; os níveis por dia sozinho 864 → 864; as moedas 100%. **O farm do sucessor não estaciona.**

**O que as medidas dizem:**

1. **O tempo também não separa as builds.** Num nível em que todos passam (900), a rodada dura o que a leva leva para entrar (69 a
   91 s para as três, a diferença é o tanque mais lento em 5 a 15 s); perto do muro (1.900), quem não passa é decidido pelo elemento
   (o protegido do 1.000 em diante), não pela build. As três builds matam igual na defesa.
2. **A mistura só mexe no tanque.** As Dunas da casca grossa derrubam o tanque (1.665 → 1.397), não o golpe (1.681 → 1.725); a
   Cidadela das Harpias não pega o arcano. O tanque é o único com o dano baixo na defesa, então qualquer lugar mais duro pega ele.
3. **A causa não é o lugar:** na defesa o dano do bichinho sai do item (o perfil `defesa`, o item inteiro), e a casca e a esquiva
   são frações fixas; a build quase não mexe no quanto ele mata. Pela regra única, o lugar só consegue mostrar um contra que o motor
   da defesa já enxergue. É a etapa 3 do motor único (a defesa com a casca relativa ao tamanho do golpe e o perfil da arena), da
   outra sessão (`b3e9666` mede isso).

**A recomendação:** ficar com o Abismo (o contra do tanque, que já existia e a mistura confirma) e **não** ligar a mistura das Dunas e
da Cidadela agora: elas punem o tanque, não a build que deviam. O contra do golpe e do arcano na defesa espera a etapa 3 do motor
único; quando ela vier, a mesma régua (`bichinho_identidade.py tempo` e o muro por lugar) mede as Dunas e a Cidadela de novo. Um
chefão não foi preciso.

### O equilíbrio com a garra nova (a grade de proteção)

**O triângulo** (8 lutas por par, semente 0; antes = a v2 com o recuo, a Provocação colada e a Vastidão, sem a garra nova):

| Nível | Antes | Com a garra nova | Acima de 90% (de 441) |
|---|---|---|---|
| 120 | 58 · 53 · 66 | 58 · **49** · 72 | 22 · 19 · 58 |
| 200 | 80 · 57 · 71 | 79 · **46** · 80 | 100 · 24 · 148 |
| 220 | 76 · 46 · 83 | 75 · **34** · **90** | 77 · 31 · **239** |
| 310 | 90 · 67 · 73 | 90 · 55 · 77 | 205 · 35 · 145 |
| 400 | 70 · 74 · 78 | 70 · **63** · **81** | 46 · 40 · 168 |
| 600 | 67 · 73 · 77 | 67 · **64** · **81** | 38 · 50 · 153 |

**A arena de seis** (o 400, 1.000 rodadas por semente): o placar 0,92 · 1,09 · 0,99 (semente 0) e 0,92 · 1,09 · 0,98 (semente 1),
iguais ao de antes da garra (0,92 · 1,09 · 0,99). No último em pé sem volta, o arcano da maré com o Leque passa do dobro nas duas
sementes (2,16 [1,59–2,74] e 2,33 [1,76–2,90]), sempre com o intervalo cruzando o 2: **na beira, não confirmado** (a regra do D2).
Nenhuma soberana: as que lideram o um contra um (o arcano com o Avatar e o Meteoro, de 22 a 26 de 42) não lideram outro campo.

**O arcano ficou mais forte no duelo**, mais no meio da vida: o golpe vence o arcano em 63–64% no 400 e no 600 (abaixo da meta de
65), e em **34% no 220** (já era 46%: a Sobrecarga do 220, agora com a garra que solta mais). O arcano vence o tanque em 81%, um
ponto acima da meta, e em 90% no 220. Na arena (o placar) nada mudou.

**A correção pela identidade do golpe (como o dono pediu), tentada:** o Golpe firme já é o contra do arcano no golpe (quebra a
concentração e tira garra). Com mais força nele (a chance de 0,2 para 0,3 e 0,45 por grau), o golpe contra o arcano fica igual
(220: 34% → 35–36%; 400: 63% → 63–64%; 6 lutas por par). Tirar um ponto de garra não pesa contra quem enche dois poderes. **Não há
correção limpa no golpe com o que existe; fica em 63%** no 400, como o dono deixou. O que segura o 220 é a Sobrecarga (a rodada 3:
sem ela no 220, o triângulo volta). Ela é do arcano, e mexer nela seria frear o arcano, o que o dono não quer: fica para ele.

### As nove habilidades com a garra nova (o G10; o 400, 56 lutas e 56 rodadas por habilidade, pareadas)

| Habilidade | Duelo: impacto | Ciclo: placar · impacto | Garra por uso | Garra perdida no teto (poderes/min vivo) |
|---|---|---|---|---|
| Fúria | **+0,179** (±0,101) | 0,89 · +0,016 | 0 | 0 |
| Tiro certeiro | +0,071 (±0,084) | 0,94 · +0,026 | 1 | 0 |
| Cambalhota | 0 (sai em 11%) | 0,88 · −0,016 | 0,5 | 0 |
| Leque | 0 (um alvo) | **1,15 · +0,110** (±0,043) | 1 | **31** |
| Meteoro | 0 | 1,04 · −0,013 | 2 | **35** |
| Avatar | +0,018 (±0,061) | 1,06 · **−0,048** (±0,036) | 1 | **82** |
| Investida | −0,018 | 0,98 · +0,038 | 1 | 0 |
| Brado | −0,036 | 1,01 · +0,004 | 0,5 | 0 |
| Carapaça | +0,054 | 1,04 · +0,034 | 1 | 0 |

**O que muda com a garra nova:** a garra perdida agora existe e é do arcano. Ele enche 3,5 poderes por segundo de garra, e o teto de
dois transborda enquanto ele segura o poder (o Avatar, 82 poderes por minuto; o Meteoro juntando, 35) ou quando solta mais devagar
do que enche (o Leque, 31). O Avatar volta a ficar levemente negativo no ciclo (−0,048), porque os seis segundos segurando o poder
agora custam a garra que transborda. As do golpe e do tanque não perdem garra. **A proposta (para a próxima rodada, não mexi):** o
Avatar e o Meteoro, que seguram o poder, guardam até o teto deles e o resto vira estouro (o Avatar) ou o meteoro maior (o Meteoro),
em vez de transbordar; é a regra do G3 com o teto de dois.

## O placar do grupo I (16/12, depois da garra e do lugar)

| ID | Estado | O número |
|---|---|---|
| I1 · Golpe | 🔶 | Ritmo 1,53 vez o do arcano (do 220 em diante; 1,17 no 120) ✅, crítico +11 pontos e +2,0 de dano ✅, um alvo 96% ✅; a distância 0,73–0,77 (o alvo 0,8) ❌; o contra na defesa não existe (I10) |
| I2 · Arcano | ✅ na arena · ❌ na defesa | 132–153 poderes por minuto (12 a 16 vezes o golpe), 1,99 alvos por poder; o contra (o imune, a resistência) não aparece na defesa |
| I3 · Tanque | 🔶 | Aguenta 2,4 vezes, 57% do dano vem do reflexo ✅; atrai 48% (o alvo 50%) 🔶; o contra dele aparece no Abismo (−36% no muro) ✅ |
| I4 · Suporte | ✅ | Fora do escopo |
| I5 · Nenhum apagado | ✅ | O Certeiro (+16%), o Foco (+21% na garra), o Lançador (+50% na garra), a Vastidão (+25% nos alvos no grupo) e a Provocação acesos |
| I6 · Escolhas relevantes | 🔶 | Os caminhos do 220 dão perfis diferentes; no 400 o galho fecha (a escolha é a habilidade e o híbrido) |
| I7 · Investimento | ✅ | A trava do grau III e as pedras |
| I8 · Segunda habilidade | 🔶 | O H e o G10 medidos; a rede é a rodada 4 |
| I9 · Perceptível | 🔶 | Espera a v2 na página |
| I10 · Os três campos | ❌ | A defesa não separa as builds (nem em níveis nem em tempo); a mistura só mexe no tanque. Espera a etapa 3 do motor único |
| I11 · Uma regra, o lugar se ajusta | 🔶 | A regra conferida, a mistura no código atrás da chave e medida, a régua C sem estacionar; o lugar não consegue mostrar o contra do golpe e do arcano enquanto a defesa não vê a build |
| I12 · O modelo da garra | ✅ | A opção 1 é regra da v2 (`ab83722`), o contrato G refeito nos testes; ficam a garra perdida do arcano e o golpe > arcano em 63% |
