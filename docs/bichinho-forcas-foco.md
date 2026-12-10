# O foco de cada força, a garra fora do golpe e as curvas do alcance e do ritmo (proposta, 10/12/2026)

O dono (10/12/2026), depois da sugestão #53: "O alcance não pode ser igual pra todos, isso quebraria builds de kite no
pvp, mas o alcance não fica legal quando todos atacam do mapa inteiro, seja na defesa seja no pvp. Mesmo vale pra
velocidade. Quanto à velocidade, precisamos entender que seria o foco desse status. Exemplo: hoje todos precisam de vida,
então ele é um status sem foco em build. [...] Meu receio é quando tem pouco status atrativo pra uma build. Eu gosto da
ideia da garra (nossa mana) estar desvinculada do golpe: hoje isso atrapalha muito, porque uma build de golpe vira
praticamente arcano e fica difícil de balancear, mas preciso de propostas pra isso."

A régua é `scripts/bichinho_curvas.py foco` (o que cada build treina, o quanto cada força rende a cada build e a garra em
cada proposta). **Nada foi mudado no jogo.** As três peças entram pelo motor único (`docs/bichinho-motor-unico.md`), que é
onde o lutador mora uma vez.

## Resumo

- **A velocidade não tem foco: ela é a força de todo mundo.** +25% de velocidade dá de +17% a +22% de dano ao tanque, ao
  golpe e ao arcano, quase o mesmo que a força principal de cada um. A causa é a garra, que enche por golpe nos três
  motores: quem bate mais rápido solta o poder mais vezes. Os arcanos de verdade soltam um poder por golpe (o #72 bate 31
  vezes por segundo e solta 1.895 poderes por minuto).
- **A destreza é a armadilha:** +25% dá de +0% a +4% de dano a qualquer build (o crítico já está nas faixas caras e o
  acerto já passa de 80%). Mesmo assim, o golpe de verdade põe 46% do treino nela.
- **O tanque e o arcano têm uma força só cada um** (a defesa; a inteligência), mais a vida, que é de todos. O golpe tem
  duas (a força e a velocidade).
- **A proposta, em três peças:**
  1. **a garra fora do golpe:** três jeitos, com a recomendação do **relógio** (a garra enche no tempo, no ritmo do
     nível). Com ele, a velocidade passa a ser a força do golpe (no arcano cai de +18% para +9%), e ninguém de hoje perde
     dano;
  2. **uma segunda força para quem tem uma só:** o tanque ganha a defesa no golpe (a regra `def_dmg`, que hoje só um
     lendário único traz). O arcano ganha a destreza se a garra vier dela (a "mão do feitiço"), com um custo para os
     arcanos de hoje;
  3. **as faixas no alcance e no ritmo,** dobrando nos tetos de antes de 30/11 (alcance 45, ritmo 3 golpes/s): o
     especialista segue na frente (o atirador com 1,6 vez o alcance dos outros, o veloz com 1,45 vez o ritmo), quem está
     no meio não muda, e o maior alcance cai de 8,7 para 2,3 vezes a mediana.

## 1. O que existe hoje

### O que +25% em cada força rende a cada build (`foco`; nível 200, itens 800 lendários; o dano e a vida que aguenta, na arena)

| Força | Tanque | Golpe forte | Golpe veloz | Arcano | Atirador |
|---|---|---|---|---|---|
| Vida | vida +24% | vida +22% | vida +22% | vida +22% | vida +22% |
| Força | dano +20% | **dano +24%** | **dano +22%** | dano +4% | **dano +22%** |
| Inteligência | dano +4% | — | dano +1% | **dano +21%** | dano +1% |
| Destreza | dano +3% | dano +4% | dano +4% | dano +1% | dano +2% |
| Velocidade | **dano +18%**, vida +7% | **dano +18%**, vida +7% | **dano +22%**, vida +13% | **dano +18%**, vida +7% | **dano +18%**, vida +7% |
| Defesa | vida +15% | vida +11% | vida +11% | vida +11% | vida +11% |

Na defesa (o modo), os números são parecidos (a velocidade dá de +17% a +21% de dano a todas). A vida já conta a defesa
fora dela, como no branch `motor-unico` (a sugestão #53).

### O que cada build treina (os bichinhos vivos de nível 30+, a parte de cada força no treino, sem os itens)

| Build | Quantos | Vida | Força | Inteligência | Destreza | Velocidade | Defesa |
|---|---|---|---|---|---|---|---|
| Arcano | 3 | 17% | 12% | **34%** | 12% | 13% | 13% |
| Golpe | 1 | 10% | 15% | 9% | **46%** | 11% | 9% |
| Tanque | 3 | **30%** | 12% | 10% | 13% | 13% | **23%** |
| Sem arquétipo | 2 | 19% | 20% | 32% | 9% | 8% | 12% |

### A garra

Nos três motores (`petarena.brawl`, `petdefense.simulate`, `petreunion.fight`), cada golpe enche um ponto, e o poder sai a
cada 8 (6 na trilha do arcano, menos com os talentos, até um por golpe). Na arena, a dor, a guarda e o recuo também enchem.
O arcano de verdade está no piso: um poder a cada 1 ou 2 golpes. Para ele, o ritmo é o número de poderes.

### O alcance e o ritmo de verdade

O maior alcance da arena é 437 (o #163), 8,7 vezes a mediana; o da defesa é 348, num caminho de 100. O maior ritmo é 31,6
golpes por segundo (o #72); a mediana é 1,6. Na Noite de 09/12, com o alcance de todos igual, os dois líderes seguem com 85%
dos pontos (`docs/bichinho-sugestoes/53-curvas.md`): o alcance não decide a luta, mas o mapa inteiro ao alcance tira o
sentido do kite e da posição.

## 2. O que os jogos ensinam

- **O ataque e o feitiço com velocidades separadas:** no Path of Exile, a velocidade de ataque só muda os ataques, e o
  feitiço tem a velocidade de conjuração dele ([o wiki: Attack speed](https://www.poewiki.net/wiki/Attack_speed),
  [Cast speed](https://www.poewiki.net/wiki/Cast_speed)), e a mana regenera no tempo ([o tópico de mecânicas](https://www.pathofexile.com/forum/view-thread/11707),
  antigo). É a garra fora do golpe: bater mais rápido não carrega o feitiço.
- **A destreza que acelera o feitiço:** no Dark Souls, a destreza encurta o tempo de conjurar até um ponto, e depois para
  de render ([o wiki: Dexterity](https://darksouls.wikidot.com/dexterity), [o Sage Ring do Dark Souls 3](https://darksouls3.wiki.fextralife.com/Sage+Ring)).
  É a "mão do feitiço" da opção C: a destreza vira força de quem solta poder.
- **As faixas no secundário:** o número sempre sobe, e cada faixa rende menos ([Maxroll](https://maxroll.gg/wow/resources/stat-diminishing-returns)).
  É a curva do crítico e da lentidão, agora no alcance e no ritmo.

## 3. A escada

- **Ligar o que existe (degrau 2):** a defesa no golpe (`def_dmg`) e o ritmo do centro (o cálculo de 30/11,
  `docs/bichinho-arena-tetos.md`, seção 10) já existem.
- **Recontextualizar (degrau 3):** as faixas do crítico e da lentidão (`petpower.band`) servem ao alcance e ao ritmo. A
  garra continua a mesma (o mesmo preço, os mesmos talentos), e só muda o que a enche.
- **Criar:** nada. Não entra recurso, força nem tela.

## 4. A proposta

### 4.1 O foco de cada força (o alvo)

| Força | Hoje | O foco proposto |
|---|---|---|
| Vida | todos | todos (a base, como a resistência de um MMO); o tanque quer mais |
| Força | o golpe | o golpe |
| Velocidade | **todos** (o ritmo enche a garra) | o golpe e o kite: o ritmo do golpe, os passos e a esquiva |
| Destreza | ninguém (+0% a +4%) | o kite (o alcance, com a curva) e, na opção C, o arcano (a garra) |
| Inteligência | o arcano | o arcano: a força do poder |
| Defesa | o tanque | o tanque: segura, deixa lento e, com a regra do tanque, bate |

### 4.2 A garra fora do golpe

| | Como enche | O foco que sai | Arena: +25% (arcano) | Quem já joga (o dano na arena) |
|---|---|---|---|---|
| Hoje | por golpe | a velocidade serve a todos | inteligência +21%, velocidade +18%, destreza +1% | — |
| **A. O relógio (recomendada)** | no tempo, no ritmo do centro do nível (o ritmo de quem tem a velocidade igual à média das próprias forças); o preço segue o dos talentos e da trilha (8, 6...) | a velocidade vira do golpe; a inteligência segue sendo a força do poder (a decisão de 30/11) | inteligência **+27%**, velocidade +9%, destreza +2% | ninguém perde: de ×1,00 a ×1,68 (quem tem a velocidade abaixo da média ganha poder) |
| B. A mana | no tempo, e mais com a inteligência acima da média | a inteligência vira a força e a frequência do poder | a inteligência vira tudo | o arcano de ×2 a ×5 sem recalibrar: pede baixar o poder; contraria "a inteligência deixa o poder mais forte, não mais frequente" (30/11) |
| C. A mão do feitiço | no tempo, e mais com a destreza acima da média | a destreza vira a segunda força do arcano | inteligência +17%, **destreza +20%**, velocidade +6% | os arcanos de hoje perdem de 4% a 23% (treinaram pouca destreza, e o treino não se refaz); o golpe de destreza alta ganha 15% em poder |

No golpe, as três quase não mudam o dano (o poder é de 4% a 7% do dano dele), mas o golpe veloz solta 40% menos poderes:
**ele para de virar arcano** (os combos e os efeitos do elemento saem do poder). Medido no golpe veloz sintético: de 62 para
38 poderes por minuto.

**Recomendação: A**, porque desvincula sem tirar nada de quem já treinou e mantém a decisão de 30/11. Se o arcano precisar de
uma segunda força, C vem depois, como uma etapa própria e com a explicação na página (ou com a mistura das duas: metade do
relógio, metade da destreza).

### 4.3 A segunda força de quem tem uma só

- **O tanque, a defesa no golpe:** a regra `def_dmg` (hoje só um lendário único traz, com 20%) passa a ser da trilha do
  tanque. Com 25%, o dano do tanque sobe 1,45 vez e +25% de defesa passa a dar +8% de dano (com 50%: ×1,90 e +12%). É a
  ideia do dono ("o item que dá dano com defesa"), sem depender do item. O que muda no triângulo (o tanque já vence o golpe
  em 88% no nível 60) precisa da bateria antes: pode pedir para baixar os espinhos.
- **O arcano:** com A, ele fica com a inteligência (+27%) e a vida. A segunda força dele é C. O crítico do poder pela destreza
  (a `spell_crit`) não serve: medido, +25% de destreza daria +1% a +2% (o crítico do arcano já está nas faixas caras).

### 4.4 As faixas no alcance e no ritmo

Até a dobra, cada ponto vale inteiro; da dobra até 1,5 vez ela, custa 3 por ponto; até 2 vezes, 6; depois, 10. A dobra fica
nos tetos de antes de 30/11, que eram duros e agora seriam faixas: o alcance 45 na arena e 35 na defesa (um terço do
caminho) e o ritmo de 3 golpes por segundo nos dois.

| Quem | Alcance na arena | Alcance na defesa | Ritmo na arena |
|---|---|---|---|
| Tanque, golpe forte e arcano (nível 200) | 34 a 35 (igual) | 18 a 19 (igual) | 3,1 a 3,6 → 3,0 a 3,2 |
| Golpe veloz (nível 200) | 34 (igual) | 18 | **8,3 → 4,6** (1,45 vez os outros) |
| Atirador (nível 200) | **72 → 54** (1,6 vez os outros) | 35 (igual) | 3,6 → 3,2 |
| #72 (nível 492) | 237 → 88 | 118 → 58 | 31,6 → 7,5 |
| #163 (nível 428) | 437 → 109 | 348 → 86 | 19,5 → 6,3 |
| Os outros sete de verdade | de 22 a 67 → de 22 a 52 | iguais | iguais |

Na arena, o maior alcance cai de 8,7 para 2,3 vezes a mediana, e o alcance do bichinho do meio na areia (100 de largura,
que se ajusta ao maior alcance) vai de 5 para 19. A forma das faixas e as dobras são números para calibrar com a bateria.

## 5. Os pontos sensíveis

| Ponto | O efeito |
|---|---|
| A economia e a energia | não se aplicam |
| O começo, o meio e o fim | o começo não muda (ninguém passa das dobras); o fim sente a curva do ritmo e do alcance e a garra |
| A defesa (o muro) | a garra A não tira dano de ninguém; as faixas no ritmo tiram de 3 a 4 vezes o ritmo dos dois arcanos do topo, o que dá uns 15 a 19 níveis de muro (o muro anda no logaritmo: conta de bolso, a medida vem com a escolha) |
| Os chefões | a garra muda os combos (eles saem do poder): a vida dos chefões e os alvos do `bichinho-chefoes` precisam da régua de novo |
| A arena (o PvP) | o kite e o veloz seguem na frente, menos; o tanque com a defesa no golpe pede a bateria do triângulo |
| As builds e as escolhas | o objetivo: a velocidade deixa de ser de todos, e o tanque (e o arcano, com C) ganha uma segunda força |
| Quem já joga | A: ninguém perde. C: os arcanos perdem de 4% a 23%. As faixas: os dois do topo perdem ritmo e alcance |
| A complexidade | nada novo; as faixas viram a curva de tudo, e a garra segue com o mesmo preço |

## 6. As etapas (dentro do motor único, cada uma num commit, com o antes e o depois)

1. A garra escolhida (A, B ou C), nos três motores de uma vez: o lutador único é o lugar dela.
2. As faixas no ritmo e no alcance (`petpower.band`, as dobras), com a bateria da arena e o muro.
3. A defesa no golpe para o tanque, com a bateria do triângulo.
4. A régua dos chefões (`tests/test_chefoes_identidade.py`) e a vida deles, com o `bichinho-chefoes`.

## 7. Os riscos

- **A recusa de 30/11** ("os números de quem já joga caíam"): as faixas tiram ritmo e alcance dos dois bichinhos do topo. A
  garra A não tira de ninguém.
- **A decisão de 30/11** ("a inteligência deixa o poder mais forte, não mais frequente"): a opção B a desfaz; A e C, não.
- **Os combos e os efeitos do elemento** saem do poder: a garra muda o ritmo deles na defesa e nos chefões.
- **A amostra:** 9 bichinhos de nível 30+ e as builds sintéticas da `arena_balance.py`.

## 8. O que o dono decide

1. A garra: **A (o relógio)**, B (a mana) ou C (a mão do feitiço)?
2. O tanque com a defesa no golpe (a regra `def_dmg` na trilha dele)?
3. As faixas no alcance e no ritmo, com as dobras nos tetos de antes (45 / 35 e 3 golpes por segundo)?
4. O arcano com uma força só (a inteligência) está bom, ou a segunda força (C) vem numa etapa própria?
