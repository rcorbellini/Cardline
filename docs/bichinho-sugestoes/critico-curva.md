# O crítico com rendimento decrescente no lugar do teto (análise, 23/11/2026)

> **Decisão do dono (23/11/2026): a opção A.** As faixas valem só para o crítico do golpe (o poder continua sem crítico),
> na arena, no treinador e na defesa (`petpower.crit`, `CRIT_BANDS`); o painel do Treino mostra o bruto e o custo do
> próximo ponto. O tanque do fim fica para uma análise própria.
>
> **Pedido do dono (23/11/2026),** que veio da sugestão #3 da caixa: o painel "Os números da build" do Treino mostra o
> crítico e avisa do teto de 50%. A ideia é trocar o teto duro por faixas no crítico efetivo, e ver o quanto isso favorece
> uma build e o que compensa as outras. Não é uma sugestão da caixa: não tem status nem resposta. **Nada foi mudado no
> jogo.** A régua é `scripts/bichinho_critico.py`.

## 1. O resumo

- **A curva do dono, sozinha, é segura e quase neutra.** No triângulo dos arquétipos ela mexe 1 a 3 pontos (dentro do
  ruído de ±4) no meio e no fim, e uns 6 no fim alto, sempre a favor do golpe. No muro e no covil, nada (+0 nível; o
  covil, +2 a +5% de dano, sem mudar o grau). Ela não quebra o triângulo nem a roda.
- **Mas ela não é a "ajuda do golpe" que parece:** o crítico bruto vem quase todo da destreza (`destreza/500`), que
  todo bichinho tem. No uso real, quem tem mais crítico é um arcano (403% bruto), não o golpe (228%). A curva vale para
  todos os lados; o golpe ganha mais só porque o crítico dele multiplica mais (o Golpe letal, `critdmg`).
- **O desequilíbrio de hoje não é do crítico:** no fim, o **tanque domina** (vence o golpe 84% e o arcano 72%; a régua é
  70 a 78%), e entre os bichinhos de verdade a luta do fim acaba em 2,6 s, no estouro do poder.
- **O compensador de cada build não é a mesma curva em todos os tetos.** Medido: a curva na guarda e nos espinhos quebra
  o triângulo (o tanque vai a 92% contra o golpe), e a curva no piso do poder também (o arcano vai a 94% contra o tanque
  no meio). O que acerta o arcano é um número que já existe (degrau 1): a guarda e a defesa seguram menos do poder.
- **O crítico no arcano** (o poder critando, com a curva dura desde o 1%) ajuda o arcano contra o tanque (o tanque cai
  de 72% para 61% no fim, com 300% de bruto), mas o mesmo ponto de destreza passa a servir aos dois lados, e ele come a vantagem do golpe sobre o
  arcano (54→48%). Fica para depois, se ficar.

**Recomendação:** a opção B: a curva do dono no golpe (como ele desenhou) e, como compensador do arcano, o poder passando
mais pela guarda e pela defesa do tanque (`POWER_GUARD` .4→.2, `POWER_ARMOR` .75→.6). O tanque não ganha compensador:
ele é quem já sobra.

## 2. O que existe hoje

**A regra** (`cardline/petarena.py`): `crit = CRIT0 (5%) + destreza/CRIT_D (500) + talentos e itens + 10% do sem
elemento`. Só o golpe comum crita, com `min(.5, crit)` em `strike` (~l. 424), `sheet` e `spar_sheet`. O crítico
multiplica o golpe por `CRIT_K` (2) + `critdmg` (o Golpe letal, o Fio afiado, os únicos e as relíquias de golpe). A
defesa tem a conta própria (`petdefense.fighter`: `destreza/2500 + talentos e itens`, teto de 50%, e o crítico fura
metade da casca).

**O uso de verdade** (`bichinho_critico.py uso`, o banco só lendo, 23/11/2026): 25 bichinhos vivos, 5 ativos e 20
moradores.

| | Quantos | Mediana | Maior | > 50% | > 150% | > 450% |
|---|---|---|---|---|---|---|
| Ativos (com itens) | 5 | 105% | 403% | 3 | 2 | 0 |
| Moradores | 20 | 10% | 41% | 0 | 0 | 0 |

| Ativo | Nível | Arquétipo | Bruto | Da destreza | Dos talentos e itens | Hoje | Na curva do dono |
|---|---|---|---|---|---|---|---|
| #72 | 174 | arcano | 403% | 312% | 86% | 50% | 68,4% |
| #12 | 233 | golpe | 228% | 155% | 68% | 50% | 62,6% |
| #90 | 84 | — | 105% | 95% | 5% | 50% | 55,5% |
| #105 | 54 | arcano | 50% | 35% | 10% | 50% | 49,6% |

Ninguém chega a 450% (os 70% efetivos). O teto de hoje joga fora 4/5 do crítico do #72 e 3/4 do #12.

**Os outros tetos** (os ativos, o bruto contra o teto): o ritmo passa em 2 de 5 (até 16,6 golpes/s contra o teto de 3);
o alcance em 2 (até 105 contra 45); o poder está no piso de 4 golpes em 4 de 5 (o bruto do #72 é −28); a guarda passa em
1 (0,38 contra 0,35) e os espinhos em 1 (0,49 contra 0,25). **No fim, todo mundo bate em todos os tetos de "quantas
vezes"** (o ritmo, o crítico, o piso do poder, o alcance) e a luta se decide no que não tem teto: o tamanho do golpe e do
poder, a vida e a defesa.

**Onde cada arquétipo encosta** (os kits de `arena_balance.py`, `ficha`):

| Arquétipo | O teto que trava | No nível 60 | No 200 com itens 1000 lendários |
|---|---|---|---|
| Golpe | o crítico (50%) | bruto 49% | 175% |
| Tanque | a guarda (35%) e os espinhos (25%) | 35% e 38% | 47% e 53% (o bruto para em 60%, `petpower.CAPS`) |
| Arcano | o piso do poder (4 golpes) | bruto 0 | −5 |

Os três batem no teto já no meio. A diferença: o crítico bruto do golpe cresce sem fim (a destreza sobe com o nível e
o item); o do tanque para em 60% (o `CAPS` de cima); o do arcano é em golpes inteiros, e um golpe a menos vale 25% mais
poder.

## 3. O que os jogos do gênero ensinam

- **O rendimento decrescente por faixas** é o desenho dos atributos secundários de um MMO grande: até 30% sem perda,
  depois cada faixa rende menos que a anterior, com um teto final. O ponto é o mesmo do dono: o número continua subindo,
  e o jogador vê que vale menos ([Maxroll: Stat Diminishing Returns](https://maxroll.gg/wow/resources/stat-diminishing-returns),
  [warcraft.wiki.gg: Combat rating system](https://warcraft.wiki.gg/wiki/Combat_rating_system)).
- **A lição que vem junto:** lá a curva vale para todos os atributos secundários de uma vez, porque todos vêm da mesma
  fonte (o item). Aqui, o crítico vem de uma força que todo bichinho tem (a destreza); por isso a curva dele não é de uma
  build só. O que separa as builds é o que multiplica o crítico (o `critdmg`), e esse não tem teto.

## 4. A escada

Parou no **degrau 1 (ajustar um número)** para os dois lados:
- **O golpe:** a curva troca a forma de um número que existe (o teto `min(.5, x)`) por faixas. Não nasce recurso, tela
  ou regra; o painel do Treino já mostra o bruto e o efetivo.
- **O arcano:** dois números que já fazem esse papel (`POWER_GUARD` e `POWER_ARMOR`, o "arcano vence o tanque" do
  triângulo).
- **A mesma função para os três tetos** (degrau 4, estender) foi medida e **não serve** (seção 5): o bruto da guarda e dos
  espinhos é pequeno e o tanque já sobra; o piso do poder é em golpes inteiros, e um golpe já vira o jogo.
- **O crítico no arcano** (degrau 4, estender o crítico ao poder): mede bem contra o tanque, mas faz a destreza servir aos
  dois lados (o sinal de "bônus que vale para todos os lados quebra a roda", do mapa).

## 5. A medida (o triângulo)

`bichinho_critico.py arena --lutas 160`: quanto o primeiro vence; os kits de `arena_balance.BUILD_KITS`; metade das
lutas com os papéis trocados; o ruído é de uns ±4 pontos. A meta: cada lado vence o fraco dele entre uns 55 e 78% (o
tanque vence o golpe, o golpe vence o arcano, o arcano vence o tanque).

| Cena | Par | Hoje (teto) | A: curva do dono | Curva + tanque na curva | Curva + piso do poder na curva | Curva + arcano crita | **B: curva + poder passa (.2/.6)** |
|---|---|---|---|---|---|---|---|
| Meio (60) | tanque × golpe | 68% | 67% | **77%** | 67% | 66% | 68% |
| | arcano × tanque | 61% | 61% | 58% | **94%** | 61% | 72% |
| | golpe × arcano | 57% | 58% | 58% | **40%** | 58% | 54% |
| Fim (90, itens 280 épicos) | tanque × golpe | **84%** | **83%** | **92%** | **85%** | 81% | **82%** |
| | arcano × tanque | **28%** | **28%** | **26%** | 59% | 29% | 38% |
| | golpe × arcano | 54% | 55% | 55% | 36% | 54% | 52% |
| Fim alto (200, itens 1000 lendários) | tanque × golpe | 74% | 72% | **83%** | 70% | 73% | 72% |
| | arcano × tanque | **26%** | **24%** | **22%** | 43% | 28% | 36% |
| | golpe × arcano | 49% | 55% | 54% | 32% | 55% | 52% |

Em negrito o que sai da régua. Com o crítico bruto dado a um lado (`--bruto`, no fim):

| Fim (90) | Hoje | A: curva | Curva + arcano crita |
|---|---|---|---|
| golpe com 300% de bruto: tanque × golpe | 84% | 81% | 76% |
| golpe com 300%: golpe × arcano | 54% | 59% | 58% |
| arcano com 300%: arcano × tanque | 28% | 29% | 39% |
| arcano com 300%: golpe × arcano | 54% | 54% | 48% |

**O que a tabela diz:**
1. **A curva do dono (A)** é o golpe ganhando 1 a 6 pontos, nunca saindo da régua por causa dela. O golpe com 300% de
   bruto ganha 3 a 5 pontos. Ela é segura, e é pouco: o crítico de 50% para 65% vale +13% no dano do golpe (com o
   multiplicador de 2,5, de 1,75 para 1,98 vezes).
2. **O triângulo do fim já está torto hoje,** e não pelo crítico: o tanque vence os dois. A curva não conserta, e nenhum
   compensador do tanque cabe: a curva na guarda e nos espinhos leva o tanque a 92% contra o golpe.
3. **O piso do poder na curva** é forte demais: um golpe a menos no poder leva o arcano a 94% contra o tanque no meio e
   vira o golpe × arcano (40%). Descartado.
4. **O poder passando mais pela guarda e pela defesa (B)** é o compensador do arcano: só mexe no par arcano × tanque
   (meio 61→72%, fim 28→38%, fim alto 26→36%), o golpe × arcano fica onde estava. Com .1/.5 o meio vai a 81% (quebra);
   .2/.6 é a dose.
5. **O arcano critando** ajuda contra o tanque só quando o bruto é alto (28→39% com 300%), e aí come o golpe × arcano
   (54→48%): o mesmo ponto de destreza servindo aos dois lados.

**Os bichinhos de verdade** (`reais --lutas 200`): o #72 (arcano, 174) vence o #12 (golpe, 233) em 99% com o teto, 98% com
a curva e 98% com o arcano critando. A luta acaba em 2,6 s: o poder do #72 (4.070, a cada 4 golpes a 3 por segundo)
derruba o #12 antes de o golpe dele contar. Os outros pares são 100% para o de nível mais alto em todas as regras.

**O muro e o covil** (`muro`, o crítico da defesa na mesma curva): o #12 (bruto 99% na defesa) vai de 2.868 a 2.868; o
#72 (148%), de 1.200 a 1.200. No covil, +4,5% e +2,1% de dano por rodada, sem mudar o grau (46 e 12). O muro anda no
item; o crítico é ruído lá. (O −2,8% do #90 é o humor da rede, que a régua ainda não soma no bruto.)

## 6. As opções

| | O que é | Prós | Contras |
|---|---|---|---|
| **A: só a curva do dono** | as faixas no crítico do golpe, na arena e na defesa | o que o dono desenhou; o bruto passa a valer; sem risco medido | não compensa ninguém: o tanque continua dono do fim |
| **B: a curva + o poder passa mais pelo tanque** (recomendada) | A, mais `POWER_GUARD` .4→.2 e `POWER_ARMOR` .75→.6 | o arcano volta a vencer o tanque no meio (72%) e encosta no fim (38%); o golpe × arcano não muda | o fim ainda é do tanque (o tanque × golpe segue em 82%); pede outra análise |
| **C: a curva + o arcano crita** (curva dura desde o 1%: 10% de efetivo custam 100% de bruto) | o poder crita pela mesma conta, mais dura | a ideia do dono; ajuda o arcano de bruto alto | a destreza vira de todos; o golpe perde a vantagem dele sobre o arcano; quem já domina a arena (o #72, 403% de bruto) ganha mais (~20% de crítico no poder, o poder ×1,4) |

## 7. Os pontos sensíveis

- **A economia:** nada entra nem sai. A destreza e os itens de crítico (Mira, conjunto do Pico) passam a valer além dos
  50%, e o refazer e a forja ganham mais um motivo, sem recurso novo.
- **A energia:** não se aplica (nenhuma fonte).
- **O começo, o meio e o fim:** o começo não muda (ninguém passa de 50% antes do nível ~60). O meio quase nada. O fim
  ganha o "número que continua subindo" no crítico.
- **A progressão:** não mexe na experiência nem nos talentos. O Golpe certeiro III e a Estrela-guia, hoje jogados fora no
  fim, voltam a render pouco (o certo para uma curva).
- **A defesa:** +0 nível de muro nos dois que passam de 50% na defesa.
- **Os chefões:** o covil, +2 a +5% de dano por rodada, sem mudar o grau.
- **A arena:** A não quebra nada; B corrige a ponta arcano × tanque do meio e melhora a do fim; C come o golpe × arcano.
- **As builds:** a curva não cria a "única que vale"; a curva nos três tetos criaria (o tanque, ou o arcano no meio).
- **O tempo trabalhando, a personalidade e o social:** não se aplicam (a regra da luta; quem é desafiado não perde nada).
- **Quem já joga:** sem conversão: a regra vale na hora, e só para cima (ninguém perde crítico). O #72 e o #12 sobem
  de 50% para 68% e 63%.
- **A complexidade:** nada novo. Uma função de curva (a mesma do painel) no lugar de um `min`.

## 8. O que muda para quem joga

- O crítico passa de 50% com custo: o painel "Os números da build" deixa de avisar "o que passa disso não rende" e
  passa a mostrar o bruto, o efetivo e quanto custa o próximo ponto ("acima de 60%, cada ponto custa 30 do bruto").
- Com B, o arcano bate mais forte no tanque (a guarda segura 20% do poder em vez de 40%).

## 9. As etapas (cada uma num commit, se o dono aprovar)

1. **A curva:** `petarena.crit_eff(raw)` com as faixas numa constante (`CRIT_BANDS`), usada em `strike`, `sheet`,
   `spar_sheet` e no `petdefense.fighter` (a defesa tem o teto próprio de 50%). `petarena.build` devolve o bruto, o
   efetivo e o custo da faixa; o aviso do teto em `petBuildHtml` (`cardline/web/app.js`, ~l. 10167) vira a linha da
   faixa. O teste: o efetivo cresce com o bruto, nunca passa de 100%, e o de 50% para baixo fica igual.
2. **O arcano (B):** `POWER_GUARD` .2 e `POWER_ARMOR` .6; o texto da Ficha (`hold_power`) já sai da mesma conta. O teste:
   o poder passa mais pela guarda que antes, e o golpe não muda. A bateria inteira da arena e a régua de antes e depois.
3. **O mapa e as decisões:** `docs/bichinho-mecanicas.md` (o crítico e o triângulo) e `docs/decisoes.md`.

## 10. Os riscos

- **O kit de mentira não é o fim de verdade:** os arquétipos têm as forças iguais; os ativos de verdade têm o ritmo, o
  alcance e o poder muito acima dos tetos, e a luta deles acaba no estouro do poder. A curva quase não aparece lá.
- **O tanque dono do fim** fica como está em A e B: é a próxima análise (o que no tanque escala com o nível e o item: a
  vida e a defesa, que não têm teto).
- **Poucos jogadores:** 5 ativos, 2 acima de 150% de bruto. A régua de uma semana depois é a mesma (`uso`).

## 11. O que o dono decide

1. **A, B ou C.** A recomendação é **B**.
2. **A curva vale na defesa também?** (a medida diz que é neutra no muro e no covil; a recomendação é sim, para o painel
   e a luta dizerem o mesmo número).
3. **Abrir a análise do tanque no fim** (ele vence o golpe 84% e o arcano 72% no nível 90 com itens).
