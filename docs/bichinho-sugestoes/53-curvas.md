# A sugestão #53: onde mais cabe a curva do crítico

> **As decisões do dono (10/12/2026):**
> 1. **A defesa: a opção A** (sai da vida, com a vida por ponto compensada). Feita no branch `motor-unico`, e espera o
>    reajuste de dois alvos de fúria dos chefões (seção 12) antes de ir ao ar.
> 2. **A lentidão: as faixas no lugar do teto de 50%.** No ar em 10/12/2026 (`petpower.slow`, `SLOW_BANDS`).
> 3. **A velocidade:** o dono pediu a explicação de novo; segue em aberto.
> 4. **O alcance:** medido com a Noite de 09/12 (seção 12): não é o que decide a arena, e não muda.

## 1. O resumo

A sugestão pede o rendimento decrescente do crítico (cada ponto efetivo custa mais bruto) em outras forças, e cita o
ritmo, o alcance e a defesa. A medida (`scripts/bichinho_curvas.py`, os bichinhos vivos de nível 30 para cima, com os
itens e os talentos) mostra que a pergunta certa não é "onde falta curva", e sim "onde cada ponto vale **mais** que o
anterior, ou onde o número bate num teto". Por esse critério:

- **A defesa é a única força que acelera:** dobrar a defesa duas vezes multiplica a vida que aguenta por 2,6 na arena e
  por 4,2 na defesa (o modo). A curva é 3,5 e 3,7, e a linear é 3. Isso acontece porque a defesa conta duas vezes: ela
  soma na vida e também segura o golpe. A conta que segura já tem curva (cada ponto dá a mesma vida a mais), então o que
  acelera é a soma na vida. É o mesmo tanque que já dominava o fim do jogo (`critico-curva.md`).
- **A velocidade é linear,** como a força e a inteligência, mas é a única força que todo bichinho quer: ela multiplica o
  golpe **e** o poder. Dobrá-la rende de 23% a 95% de dano em qualquer build, e para o arcano o poder é de 65% a 95% do
  dano. Isso contraria o contrato de identidade do dono (30/11/2026): "bater mais rápido não solta mais poder". Hoje
  nenhum bichinho tem a velocidade acima da média das próprias forças, então isso é um risco para uma build veloz, e
  ainda não um problema.
- **O alcance tem a própria curva em cada lugar.** Na defesa, o caminho tem 100: um alcance de 348 não vale mais que um
  de 100. Na arena, a areia se ajusta ao maior alcance da luta (`ZOOM`). Com o #163 na areia (alcance de 436, 17 vezes a
  mediana de 26), o alcance dos outros vale 2,7 numa areia de 100. Em 3 dias houve só 16 ciclos com luta, pouco para
  dizer se isso decide a luta.
- **A defesa (o modo) ainda tem um teto duro que todo mundo alcança:** a lentidão em volta para em 50%, e 4 dos 9
  bichinhos já estão nela. É o caso do crítico antes das faixas.
- **A destreza já tem curva** (o crítico e o acerto) e é a força mais fraca no dano: dobrá-la rende de 1% a 14%. Ela não
  precisa de mais curva.

**A recomendação** sobe a escada até o degrau 3 (recontextualizar as faixas do crítico), sem criar nada:
1. a defesa deixa de somar na vida, e a vida por ponto de vida sobe o bastante para o bichinho do meio não perder (degrau 1);
2. o teto da lentidão vira faixas, como foi feito com o crítico (degrau 3);
3. a velocidade e o alcance seguem como estão por enquanto: a velocidade entra no motor único, com a regra do poder que o
   dono já descreveu, e o alcance espera a medida da Noite da Arena de sábado.

As três entram pelo motor único (`docs/bichinho-motor-unico.md`): as curvas moram no lutador, uma vez, e valem em todo
contexto.

## 2. A sugestão e o problema por trás

> "Validar onde mais precisa curva de crescimento mais exponencial tipo o crítico onde cada ponto e crítico efetivo vai
> precisando cada vez mais % de crítico pra subir, de cara eu penso em alguns, velocidade de ataque, range e defesa"

É um pedido de **dose** e de **mecânica** (degraus 1 a 3), no meio e no fim do jogo (do nível 90 em diante, onde as forças
crescem com os itens). Por trás dele há uma intuição certa: no fim do jogo, alguns números crescem sem que cada ponto
valha menos, e uma build passa a valer por todas. O critério para escolher onde pôr a curva:

1. **o número é uma fração** (o crítico, a lentidão, a guarda): somar em linha bate em 100% ou num teto duro, e o teto que
   todo mundo alcança apaga a escolha (`docs/bichinho-arena-tetos.md`);
2. **cada ponto vale mais que o anterior** (a curva acima de 3 na régua): a força domina sozinha;
3. **a força vale para todas as builds** (a que todo mundo quer): ela quebra a roda das escolhas.

O número que só cresce em linha, como a força no golpe, não precisa de curva: cada ponto vale o mesmo, e o próximo ponto
num atributo que já é alto rende menos em proporção.

## 3. O que existe hoje

### O que as forças viram (`bichinho_curvas.py uso`, 09/12/2026; 9 bichinhos vivos de nível 30+)

| | Menor | Mediana | Maior | A curva de hoje |
|---|---|---|---|---|
| Arena: ritmo (golpes/s) | 1,31 | 1,63 | 19,5 | linear, sem teto |
| Defesa: ritmo | 1,22 | 1,53 | 14,2 | linear |
| Arena: alcance | 20 | 26 | 436 | linear; a areia se ajusta ao maior (`ZOOM`) |
| Defesa: alcance (o caminho tem 100) | 12 | 16 | 348 | linear; o caminho limita |
| Arena: passos/s | 10 | 15 | 173 | linear; a areia se ajusta |
| Arena: crítico efetivo | 32% | 51% | 83% | faixas (`CRIT_BANDS`) |
| Defesa: crítico efetivo | 10% | 25% | 63% | faixas |
| Arena: acerto no Apito | 80% | 87% | 96% | a razão destreza ÷ velocidade (curva) |
| Arena: quanto a defesa segura | 25% | 43% | 55% | conforme o golpe que chega (curva) |
| Defesa: lentidão em volta | 17% | 40% | **50%** | **teto duro**: 4 de 9 nele |
| Poder a cada (golpes) | 2 | 7 | 10 | a garra e o que passa vira força |

O que os talentos e os itens somam (a guarda, os espinhos, o roubo de vida, o eco, o gelo...) tem um teto duro na defesa
(`petpower.CAPS`) e nenhum na arena. Hoje só o eco de um bichinho passa do teto (0,67 contra 0,6).

### Dobrar cada força (`bichinho_curvas.py dobra`)

O ganho do ×2 vai do menor ao maior entre os bichinhos (depende da build). A curva é o ganho do ×4 sobre o do ×2: 3 é
linear; abaixo, cada ponto vale menos; acima, cada ponto vale mais.

| Força | Arena: dano ×2 | Curva | Arena: vida ×2 | Curva | Defesa: dano ×2 | Curva | Defesa: vida ×2 | Curva |
|---|---|---|---|---|---|---|---|---|
| Vida | — | — | 1,56–1,90 | 3,00 | — | — | 1,70–1,88 | 3,00 |
| Força | 1,08–1,98 | 3,01 | — | — | 1,04–1,96 | 3,00 | — | — |
| Inteligência | 1,05–1,87 | 3,00 | — | — | 1,03–1,89 | 3,00 | — | — |
| Destreza | 1,01–1,14 | **1,82** | — | — | 1,00–1,08 | **2,27** | — | — |
| Velocidade | **1,26–1,95** | 3,00 | 1,12–1,38 | 3,00 | **1,23–1,94** | 3,00 | — | — |
| Defesa | — | — | 1,38–1,79 | **3,46** | — | — | 1,73–**2,16** | **3,72** |

- A **defesa** é a única acima de 3. Na defesa (o modo), dobrar a defesa pode dar mais que o dobro da vida que aguenta.
- A **velocidade** é a única que rende dano em qualquer build (o menor ganho é 23%; o da força é 4% e o da inteligência,
  3%), porque o ritmo multiplica o golpe e o poder.
- A **destreza** já tem curva, das faixas do crítico e da razão do acerto, e é a que menos rende.

### O poder no dano e a regra do ritmo

| Bichinho | Arena: o poder no dano | Defesa: o poder no dano | Velocidade | A média das forças |
|---|---|---|---|---|
| #105 | 87% | 92% | 373 | 852 |
| #113 (arcano) | 92% | 95% | 117 | 208 |
| #163 | 65% | 85% | 1.197 | 1.476 |
| #175 (arcano) | 77% | 82% | 71 | 119 |
| #114 (golpe) | 7% | 4% | 163 | 244 |

Com a regra "o poder acompanha o ritmo só até o ritmo do centro do nível" (o de quem tem a velocidade igual à média das
próprias forças, a terceira linha da tabela da garra em `docs/bichinho-arena-tetos.md`, seção 10), **nenhum bichinho de hoje
muda** (0,0%: todos têm a velocidade abaixo da média). Na dobra, a velocidade ×4 passa de 2,40 para 2,14 vezes o dano na
arena e de 2,27 para 2,01 na defesa: o golpe continua crescendo inteiro, e o poder para de acompanhar.

### O uso

Os bichinhos medidos são os vivos de nível 30 para cima (9). Na arena, houve 16 ciclos com luta em 3 dias. O #163 (o de
alcance 436) lutou 7, venceu 2 e caiu 1,6 vez por ciclo, contra 4 a 13 dos outros. A amostra é pequena demais para
decidir. A Noite da Arena de sábado (das 20h às 22h, 40 ciclos) dá a amostra.

## 4. O que os jogos ensinam

- **As faixas no secundário:** o MMO grande faz o atributo secundário render menos a cada faixa, com o número sempre
  subindo e o jogador vendo que vale menos ([Maxroll: Stat Diminishing Returns](https://maxroll.gg/wow/resources/stat-diminishing-returns)).
  É o modelo das faixas do crítico, e o mesmo vale para a lentidão.
- **A defesa que dá a mesma vida por ponto:** a conta `a ÷ (a + k)` do Path of Exile e dos MOBAs faz cada ponto de defesa
  dar a mesma vida efetiva a mais (linear na vida que aguenta), e por isso não precisa de faixa. O que acelera é somar a
  defesa em dois lugares (a vida e a redução), que é o caso daqui.
- **O ritmo que multiplica tudo:** nos jogos de ação, a velocidade de ataque multiplica o golpe e tudo o que sai "a cada
  golpe". Por isso eles a dão em doses menores que o dano, ou tiram do ritmo o que sai a cada golpe (a carga do poder). A
  regra do poder até o ritmo do centro é este segundo caminho, e foi o dono quem a pediu: "a build que aumenta a velocidade
  [deve diminuir] o ganho de garra, senão eu viro um spammer de golpe e poder" (30/11/2026).

## 5. A escada

- **Degrau 1 (ajustar um número):** a defesa deixa de somar na vida (`petarena.HP_DEF` e `petdefense.SURV_DEF` vão a 0) e
  a vida por ponto de vida sobe (`HP_VIDA` de 2 para 2,32 e `SURV_VIDA` de 3 para 3,64), para a mediana não mudar.
- **Degrau 3 (recontextualizar):** as faixas do crítico (`petpower.crit`, `CRIT_BANDS`) viram a curva das frações que hoje
  têm teto duro: a lentidão em volta da defesa e os tetos de `petpower.CAPS`. "Os tetos deveriam ser a exceção da exceção"
  (o dono, 30/11/2026).
- **A regra do poder e da velocidade** já foi medida em 30/11 (a garra cheia até o ritmo do centro do nível) e entra no
  motor único. Não há sistema novo, só o mesmo lutador com a regra que o dono descreveu.
- **Criar:** nada.

## 6. As opções

### A defesa (a força que acelera)

| | O que faz | A curva (arena / defesa) | Quem sente |
|---|---|---|---|
| **A (recomendada)** | a defesa deixa de somar na vida; a vida por ponto de vida sobe para a mediana não mudar | 3,49 → **3,00** / 3,72 → **3,00** | de −9% a +9% de vida que aguenta (tabela abaixo) |
| B | faixas na defesa, como no crítico | abaixo de 3 | todo tanque perde muito: duas curvas em cima da mesma força |
| C | nada | 3,49 / 3,72 | o tanque segue dominando o fim |

A vida que aguenta, por bichinho, com a opção A:

| Bichinho | Defesa ÷ vida | Arena | Defesa (o modo) |
|---|---|---|---|
| #105 | 0,56 | +6,5% | +8,7% |
| #163 | 0,74 | +5,9% | +7,7% |
| #112 (tanque) | 0,56 | +2,3% | +3,1% |
| #90 | 0,67 | +0,6% | +0,8% |
| #114 (golpe) | 0,94 | −0,9% | −1,3% |
| #175 (arcano) | 0,89 | −5,0% | −8,4% |
| #113 (arcano) | 0,77 | −5,5% | −8,7% |
| #178 (tanque) | 1,17 | −5,9% | −7,8% |

O muro anda no logaritmo da força: −8% de vida é menos de um nível de muro, e só nos lugares em que o bichinho apanha (o
Bosque e o Abismo). A validação forte vem com a escolha: o triângulo das builds (`arena_balance.py`) e o muro das contas
(`bichinho_muro.py`).

### A lentidão em volta (o teto que todo mundo alcança)

| | O que faz | Quem sente |
|---|---|---|
| **A (recomendada)** | o teto de 50% vira faixas, com a mesma forma do crítico | os 4 bichinhos no teto ganham um pouco de lentidão; ninguém perde |
| B | nada | a defesa a mais não vira lentidão a partir dos 50% |

### A velocidade (a que todo mundo quer)

| | O que faz | Quem sente |
|---|---|---|
| **A (recomendada)** | no motor único, o poder acompanha o ritmo só até o ritmo do centro do nível; o golpe continua inteiro | ninguém hoje (0,0%); a build veloz no futuro deixa de soltar poder como o arcano |
| B | faixas no ritmo | o golpe veloz que o dono quer ("rápido na batida") perde, e os números de quem já joga caem (recusado em 30/11) |
| C | nada | a velocidade segue valendo para todas as builds |

### O alcance

**A recomendação é medir antes de decidir:** a Noite da Arena de sábado dá a amostra (o placar de cada bichinho com e sem o
de alcance alto na areia, `scripts/bichinho_arena_dia.py`). Se o alcance decidir a luta, as duas saídas são: faixas no
alcance (volta em parte o teto de 45 que o dono tirou em 30/11) ou a areia se ajustar a um alcance de referência, e não ao
maior. Na defesa, o caminho já limita, e não há nada a fazer.

## 7. Os pontos sensíveis

| Ponto | O efeito |
|---|---|
| A economia | não se aplica: nenhum recurso entra nem sai |
| A energia | não se aplica |
| O começo, o meio e o fim | o começo não muda (as forças são pequenas); o meio e o fim sentem a defesa (±9%) e a lentidão |
| A progressão | não mexe na experiência, nos talentos nem no peso do item |
| A defesa | a vida que aguenta varia de −9% a +9% (menos de um nível de muro, só no Bosque e no Abismo); a lentidão sobe um pouco para quem está no teto |
| Os chefões | a vida dos bichinhos na Reunião e na Rainha varia como na arena; o golpe dos chefões é uma fração da vida do bichinho do meio, e a mediana não muda |
| A arena (o PvP) | o tanque de defesa alta perde de 6% a 8% de vida: na direção do problema medido (o tanque domina o fim); a medida do triângulo vem com a escolha |
| As builds e as escolhas | a defesa deixa de ser a força que acelera; a velocidade deixa de ser a força de todas as builds (quando passar da média); a destreza segue fraca e fica de olho |
| O tempo trabalhando | não se aplica |
| A personalidade e o social | não se aplica |
| Quem já joga | muda o número de quem já tem bichinho (±9%); não precisa de conversão, porque a conta é feita na hora, mas a página explica |
| A complexidade | nada novo: as faixas do crítico passam a servir a mais de um número, e os tetos duros saem |

## 8. O que muda para quem joga

- Cada ponto de defesa passa a valer o mesmo que o anterior; a vida passa a render um pouco mais por ponto.
- A lentidão em volta, na defesa, continua subindo depois dos 50%, devagar.
- A Ficha mostra a curva de cada número (o bruto e o custo do próximo ponto, como já faz no crítico).

## 9. As etapas

Entram pelo motor único (`docs/bichinho-motor-unico.md`, etapa 4), cada uma num commit, com teste do comportamento:
1. a defesa fora da vida, com a vida compensada, na arena, nos chefões e na defesa;
2. as faixas no lugar do teto da lentidão e dos `petpower.CAPS`;
3. a regra do poder até o ritmo do centro;
4. o alcance, se a medida de sábado pedir.

## 10. Os riscos

- **Quem já joga:** a opção A da defesa muda a vida de todos (±9%). O dono já recusou uma proposta que baixava os números de
  quem já joga (30/11). Aqui a mediana fica igual, e quem perde é a defesa maior que a vida, o tanque que dominava o fim.
- **A amostra:** 9 bichinhos de nível 30+. As contas sintéticas (`bichinho_contas.py`) e as builds da `arena_balance.py`
  completam a medida na entrega.
- **A destreza fraca** pode virar a escolha que ninguém faz. Ela não ganha curva nova, e fica na lista do que se acompanha.

## 11. O que o dono decide, e a resposta para a caixa

1. A defesa: A (fora da vida, com a vida compensada), B ou C?
2. A lentidão: as faixas no lugar do teto?
3. A velocidade: a regra do poder até o ritmo do centro, no motor único?
4. O alcance: medir no sábado antes de decidir?

**A resposta de agora (`analise`):** "Em análise. Medimos cada força dobrando e dobrando de novo. Só a defesa faz cada ponto
valer mais que o anterior, porque soma na vida e também segura o golpe. A velocidade vale para todas as builds porque
acelera o golpe e o poder. O alcance tem a curva do lugar. A lentidão da defesa bate num teto de 50%. As propostas estão
com a equipe."

## 12. Depois do dono (10/12/2026)

### O alcance, com a Noite de 09/12

A Noite chamada pelo painel (22h às 24h, 42 ciclos) foi decidida por dois bichinhos: o #72 (alcance 226) fez 87 pontos por
ciclo e 1.072 abates, e o #163 (alcance 436), 67 pontos e 812 abates; os outros três (alcance de 21 a 56) fizeram de 1 a 3
pontos por ciclo e um abate somados. Para separar o alcance da força, a régua (`bichinho_curvas.py noite`) refaz a Noite com
os cinco, 40 ciclos por regra, como o jogo faz (as alianças, a luta com volta e a areia que fecha):

| Regra | #72 | #163 | #105 | #178 | #90 | Os dois líderes | Abates dos outros três, por ciclo |
|---|---|---|---|---|---|---|---|
| Hoje | 71% | 27% | 2% | 1% | 0% | **98%** | 0,0 |
| Todos com o alcance 56 (a mediana) | 58% | 27% | 8% | 3% | 4% | **85%** | 0,3 |
| O alcance nas faixas do crítico | 65% | 22% | 8% | 2% | 4% | **87%** | 0,6 |

Com o mesmo alcance para todos, os dois seguem com 85% dos pontos e quase todos os abates: quem decide é a força (eles são
de nível 427 e 488; os outros, de 98 a 351), e isso é a trava "sem liga nivelada". O alcance não muda.

### A lentidão nas faixas (no ar)

A lentidão em volta, na defesa, passa a `petpower.slow`: as faixas do crítico (`SLOW_BANDS`, a mesma `CRIT_BANDS`). Até 50%
fica igual; 150% de bruto dão 60%, 300% dão 65%. Nos bichinhos de nível 30+, a mediana foi de 40% para 51% e o maior, de
50% para 64%. O muro na Praça (a régua `bichinho_muro.py`, a versão no ar contra a nova): igual em 8 de 9 bichinhos; o #163
vai de 3.973 para 3.952 (a leva mais lenta às vezes não termina no tempo da rodada). A arena e os chefões não usam essa
lentidão.

### A defesa fora da vida (no ar, 10/12/2026)

Feita como a opção A: `petarena.HP_VIDA` 2 → 2,32 e `petdefense.SURV_VIDA` 3 → 3,64, sem a defesa na vida. A curva da defesa
vai a 3,00 (era 3,46 na arena e 3,72 na defesa). Antes e depois:

- **O muro** (a versão no ar contra a nova, no Bosque, no Abismo e na Praça): igual em 21 de 27 casos; no resto, de −21 a +3
  níveis (menos de 1% do muro).
- **A arena** (`arena_balance.py build treino`, 160 lutas por par): tudo dentro do ruído de ±4 a ±6 pontos. O tanque contra o
  golpe fica em 88% (já estava, é o problema antigo do fim) e o tanque contra o atirador vai de 74% para 79%.
- **Os chefões** (`tests/test_chefoes_identidade.py`, a régua do agente `bichinho-chefoes`): com 8 sementes, dois alvos de
  fúria pareciam cair (o Kraken e a Sombra Faminta). Era o ruído da sala de seis: a diferença fúria − Reunião variava ±10
  pontos. Com a sala medida com 16 vezes as sementes (`ROOM_SEEDS`), 107 de 117 alvos antes e depois, alvo por alvo, e nenhum
  chefão mudou. O dono, no mesmo dia: "a defesa dava vida também? Se sim, é bug e pode ajustar".

### O ritmo e o alcance pelo foco (no ar, 10/12/2026)

O dono, depois do conserto da rajada: o alcance de fora a fora da tela "é um erro, mesmo com os talentos, mesmo com muito
status, mas todos terem o mesmo alcance é um erro, o talento deve ser relevante"; o ritmo de antes "não deveria ser atingível
mesmo com talento e muito status", e "quem investe em velocidade de forma significativa e tem status precisa ter velocidade
bem maior que quem não investe, caso contrário a build de golpe não fica viável". E: "tudo bem perder força, era bug".

**O que a medida mostrou** (`scripts/bichinho_curvas.py faixas`, os bichinhos vivos de nível 30+ e as builds da bateria):

- os dois do topo (o #72 e o #163) têm a velocidade abaixo da média das próprias forças (0,84 e 0,87 vez a média) e batiam
  23 e 19,6 golpes por segundo: os itens somam em todas as forças, e o ritmo crescia com o número absoluto;
- só faixas no número absoluto não separam quem investe: no nível 200, o golpe veloz ficava 1,3 vez o ritmo dos outros;
- a defesa batia no máximo um golpe por passo (5 por segundo) e arredondava o ritmo para baixo: de 2,5 a 4,9 golpes por
  segundo dava o mesmo, e lá o golpe veloz não batia mais que o golpe forte.

**A regra** (degrau 3, recontextualizar: as faixas do crítico e o `GARRA_OVER` da garra):

1. **O foco** (`petpower.focus_k`, `FOCUS_MEAN` 400): até a média das forças chegar a 400 (o nível 100 a 120 de quem treina e
   veste o normal), nada muda. Dali em diante, o ritmo é o de antes vezes 400 ÷ a média, e o alcance e os passos contam a
   força nessa mesma conta. Vale a parte da velocidade e da destreza nas forças, não o tamanho delas.
2. **As faixas com teto que ninguém alcança** (`petpower.band` com `unit`): o ritmo vale inteiro até 4 golpes por segundo, e o
   teto, 5 (um por passo da luta, o que a defesa e os chefões já faziam), pede 15,5 de bruto. O alcance tem as faixas de cada
   tela: na arena, inteiro até 32 e teto 45 (os rivais começam a 76 um do outro); na defesa, inteiro até 30 e teto 55 (os
   monstrinhos aparecem a 100 do meio). O talento entra antes das faixas e conta inteiro abaixo da dobra.
3. **O que as faixas tiram do ritmo vira força** no golpe e no poder (`petpower.cadence`), como a garra que passa de um por
   golpe: o golpe veloz bate o que a animação acompanha e não perde dano.
4. **O mesmo ritmo dos golpes nos três motores:** o que sobra do passo passa para o próximo golpe e, pronto e sem bater, ele
   não guarda golpe. A defesa deixa de arredondar o ritmo para baixo, e a Reunião deixa de soltar os golpes da caminhada. Na
   Reunião, isso deixava dois alvos de fúria abaixo do limite: a Gosmatriz ("furiosa, as crias pesam mais no golpe") e a Sombra
   ("furiosa, some mais"), numa medida que as quedas embaralham, e nenhum número delas os devolvia. O dono escolheu (10/12/2026)
   que os dois medem o mecanismo: o tempo no escuro da Sombra e a parte do golpe que a cria segura (`docs/bichinho-chefoes-identidade.md`,
   ponto de melhoria 15).

**Antes e depois** (a versão no ar, d6ca2ec, contra a nova):

| Quem | Ritmo (arena) | Alcance (arena / defesa) | Dano contra o do golpe forte (arena / defesa) |
|---|---|---|---|
| #72 (nível 495, arcano) | 23,1 → 1,7 | 208 / 106 → 27 / 17 | — |
| #163 (nível 429, arcano, talento de alcance ×2,6) | 19,6 → 1,4 | 438 / 349 → 37 / 38 | — |
| Os outros sete de verdade (nível 66 a 356) | de 1,3 a 3,2 → de 0,7 a 2,0 | iguais, ou o kite no teto (o #114: 40 / 32) | — |
| Golpe veloz, nível 200 | 8,3 → 4,2 (2 vezes o golpe forte) | 34 / 18 → 25 / 13 | 0,87 / 0,82 → 0,82 / 0,77 |
| Golpe veloz, nível 490 | 18,6 → 4,1 (2,4 vezes) | 61 / 30 → 24 / 13 | 0,93 / 0,90 → 0,88 / 0,85 |
| Arcano, nível 200 / 490 | 3,5 / 6,8 → 1,9 / 1,6 | — | 0,52 / 0,80 → 0,49 / 0,76 (nível 200) |
| Atirador, nível 200 / 490 | — | 72 / 35 → 40 / 24; 154 / 73 → 40 / 24 | igual (0,42 / 0,37) |
| Tanque | 3,1 / 6,0 → 1,8 / 1,4 | — | igual (0,12 / 0,07) |
| Nível 60, todas as builds | igual | igual | igual |

O dano por segundo de todas as builds do nível 200 cai uns 40%, e o do nível 490, uns 70% (o ritmo de quem não investia).
O golpe veloz perde a mesma fatia que as outras: contra o tanque, o arcano e o atirador, o lugar dele não muda, e contra o
golpe forte fica 5 pontos abaixo (a média de quem treina velocidade sai uns 6% maior que a de quem treina força).

- **O muro** (`bichinho_muro.py`, a Praça ou o lugar de cada um): o #72 vai de 3.845 para 3.824, o #163 de 3.981 para 3.964,
  e os outros sete variam de −6 a +3 níveis. O muro do topo vem do poder dos itens, não do ritmo.

- **O duelo do topo** (`bichinho_curvas.py duelo --pets 72,163`, o desafio de 10/12 refeito, 20 lutas): na primeira medida,
  com uma versão anterior das faixas e o #72 de antes do treino da tarde, cada um vivia 47 s. Refeito com a versão no ar
  (54faba8) e os bichinhos de agora: **22,8 s**, dentro da meta de 20 a 30 s (era 1,2 s com a rajada e 4,8 s sem ela). Essa
  medida tem muito ruído: 20 lutas de dois mudam alguns segundos de uma rodada para outra.

### A vida com menos poder do item (medido, não aplicado, 10/12/2026)

O dono: "talvez devêssemos aplicar menos poder do item a vida/defesa? E talvez isso envolva rebalanceio dos chefes / defesa".
Na arena, a vida cresce `1 ÷ POWER_HP` por ponto de Poder dos itens; a escala ganhou faixas (`petarena.LIFE_BANDS`, hoje
sem dobra), e a régua `bichinho_curvas.py vida` refaz a Arena com os bichinhos de verdade em cada forma.

- **Os chefões e a defesa não mudariam:** o evento, a Reunião e a Rainha nivelam os itens (o Poder de todos fica entre 14 e
  17), e a defesa usa outra vida (`SURV_HP0`, `SURV_VIDA`). Qualquer forma com a dobra acima de 20 só mexe na Arena, na Noite
  e no desafio.
- **A Arena de verdade** (`bichinho_arena_dia.py --dias 2`, 773 ciclos, quase todos antes do foco): uma vida dura 59 s. Quem
  mais luta são os bichinhos de nível 68 a 126, que o foco quase não mexeu: a luta longa é anterior.
- **Os do meio** (#90, #178, #112, #113, #114, #179, 12 ciclos por forma): 50,7 s hoje; com a escala inteira até 100 e depois
  1 ÷ 1,3, 46,4 s; 1 ÷ 1,6, 41,9 s; inteira até 50 e depois a metade, 36,6 s; até 30 e depois um terço, **27,1 s**; um quarto,
  25,1 s; até 20 e depois um sexto, 19,7 s.
- **O topo** com "até 30 e depois um terço": o duelo do #72 contra o #163 vai de 22,8 s para **7,0 s**. Lá quem derruba são as
  forças (o #72 tem 12.837 de inteligência com os itens), não a vida dos itens; cortar a vida devolve a rajada que o dono não
  quer.

Por isso a escala fica como está. A vida longa dos do meio e a curta do topo vêm da mesma conta (as forças crescem com os
itens e derrubam; a vida cresce com o Poder deles) e pedem uma regra que acompanhe a diferença de força, não o Poder dos
itens: fica para a conversa com o dono.
