# A garra no tempo (a garra A): a proposta medida (11/12/2026)

> **Decidido e no ar (11/12/2026):** o dono aprovou B ("ok pra b"), na versão B' que eu tinha recomendado (o ritmo do
> centro, com a sobra do piso virando força do poder). A regra está em `petpower.GARRA_CENTRO` (`centered`, `garra_gain`),
> nos três motores e no lutador único; a Ficha mostra o poder em segundos (`petarena.power_secs`). O relógio puro (A) saiu
> do código. A régua compara com a garra antiga: `bichinho_matriz.py --garra antiga`.

> O dono escolheu a garra A em 10/12/2026 ("o relógio": a garra enche no ritmo do centro do nível, e não no ritmo de cada
> um; `docs/bichinho-forcas-foco.md`, seção 4.2). Em 11/12: "se no 400 não tem dominante tá bom, durante o caminho não é
> um problema, vamos partir pra proposta da garra no tempo".

## Resumo

- **O que a garra A quer:** que a velocidade deixe de decidir quantos poderes saem. Hoje cada golpe enche um ponto da
  garra, então quem bate mais rápido solta mais poderes, seja golpe, tanque ou arcano.
- **Medi dois jeitos de fazer isso,** nas três réguas (a matriz das builds e dos elementos, as personalidades, o muro da
  defesa) e nos bichinhos de verdade:
  - **o relógio puro:** a garra enche no tempo, batendo ou não;
  - **o ritmo do centro:** a garra continua enchendo no golpe, mas cada golpe vale o ritmo do centro dividido pelo ritmo
    dele. Quem bate mais rápido que o centro enche menos por golpe, e quem bate mais devagar, mais. O poder sai no ritmo do
    centro, como no relógio, e a garra só enche batendo.
- **O relógio puro quebra o fim do jogo:** no 400, o golpe passa a vencer o arcano em 82%, o arcano cai para 57% contra o
  tanque, e duas combinações viram dominantes. A garra que enche parada (guardando, recuando, andando) dá poder de graça ao
  tanque, e a garra cheia entre um golpe e outro vira alvo do Golpe Firme, que tira garra.
- **O ritmo do centro mantém o fim do jogo na meta:** no 400, 76%, 77% e 70% (hoje: 75%, 65% e 77%). O arcano da maré
  vence com folga 12 das 20 outras combinações, uma acima do limite (hoje, 9).
- **Na defesa e na personalidade, nada muda de verdade:** o muro dos bichinhos de verdade muda menos de 1%, e os jeitos que
  pesam são os mesmos de hoje.
- **A recomendação, depois da pergunta do dono sobre o #72:** B', o ritmo do centro com o piso inteiro (seção 4.1). Antes: É o degrau 2 da escada (ligar): o preço da garra (8, 6 na trilha do arcano, menos
  os talentos) fica como está, e o que passa de um poder por golpe vira força do poder (`GARRA_OVER`), como hoje.

## 1. O que existe hoje

Nos três motores (`petarena.brawl`, `petdefense.simulate`, `petreunion.fight`), cada golpe enche um ponto, e o poder sai
quando a garra chega ao preço (`petpower.garra`: 8, ou 6 na trilha do arcano, menos o que os talentos adiantam, até um poder
por golpe). Na arena, apanhar, guardar e recuar também enchem.

**Nos bichinhos de verdade** (nível 30 ou mais, com os itens vestidos), o relógio e o ritmo do centro dão o mesmo número de
poderes por segundo (o ritmo do centro dividido pelo preço, até um por golpe):

| Bichinho | Trilha | A velocidade ÷ a média das forças | Os poderes na arena (vezes os de hoje) | Na defesa |
|---|---|---|---|---|
| #105 (nível 358) | arcano | 0,41 | ×2,06 | ×2,01 |
| #178 (119) | tanque | 0,43 | ×1,60 | ×1,54 |
| #114 (127) | golpe | 0,57 | ×1,37 | ×1,34 |
| #112 (125) | tanque | 0,59 | ×1,31 | ×1,28 |
| #113 (103) | arcano | 0,60 | ×1,31 | ×1,28 |
| #163 (434) | arcano | 0,79 | ×1,25 | ×1,25 |
| #72 (505) | arcano | 0,90 | ×1,00 (já solta um por golpe) | ×1,10 |
| #73 (66) | — | 1,27 | ×0,90 | ×0,91 |
| #12 (400) | golpe | 1,53 | ×0,69 | ×0,70 |

Quem treina pouca velocidade (os arcanos, os tanques, o golpe de força) solta mais poderes; quem treina muita (o golpe
veloz) solta menos. Para o golpe, o poder é uma parte pequena do dano e toma o lugar de um golpe: soltar menos poderes é
bater mais.

## 2. O que os jogos ensinam

- **A barra do especial costuma misturar o tempo e a ação:** no Overwatch, a carga do especial vem do dano e da cura que o
  herói faz e de um pouco que enche sozinha, igual para todos; o custo de cada especial é que muda
  ([Ultimate ability, Overwatch Wiki](https://overwatch.fandom.com/wiki/Ultimate_ability);
  [a conta da carga, Dexerto](https://www.dexerto.com/overwatch/this-overwatch-fan-made-graph-breaks-down-each-heros-ultimate-charge-time-256196)).
- **Nos idle de batalha automática, a energia vem da luta:** no AFK Arena, de bater, de apanhar e de derrubar; o que é
  esquivado ou bloqueado não dá energia ([as mecânicas escondidas, AFK.Guide](https://afk.guide/?p=1739)).
- **A lição para cá:** encher só no tempo tira o vínculo com a luta (quem fica parado guardando carrega de graça); encher
  só no golpe faz o mais rápido dominar o especial. O ritmo do centro fica no meio: conta no golpe e no preço de todos.

## 3. A escada

- **Ajustar um número:** não alcança. O preço da garra é o mesmo para todos da trilha, e a velocidade multiplica.
- **Ligar o que existe (o ritmo do centro, a recomendação):** o preço continua; cada golpe vale o ritmo do centro dividido
  pelo dele (a mesma conta do ritmo, `petpower.cadence`, com a velocidade na média das forças). O que passa de um poder por
  golpe vira força do poder (`petpower.GARRA_OVER`, como hoje). Apanhar, guardar e recuar seguem enchendo como hoje.
- **Estender (o relógio puro):** a garra passa a encher no tempo. Pede regras novas para o que acontece parado, atordoado e
  com a garra cheia; medido, piora o fim do jogo.
- **Criar:** nada.

## 4. As opções, medidas

As réguas: `scripts/bichinho_matriz.py` com a garra de cada opção (na proposta, um experimento desligado no jogo; desde que
B' entrou, `--garra hoje` é ela e `--garra antiga` é a de um ponto por golpe). A matriz pela média das 49 combinações de elemento de cada par de builds; "forças
iguais" compara só os talentos; "o treino de cada um" põe o tanque na vida e na defesa, o golpe na força, na velocidade ou
na destreza, e o arcano na inteligência (`--treino natural`).

**As forças iguais** (tanque>golpe · golpe>arcano · arcano>tanque; 40 lutas por par, 1.960 por lado):

| | Nível 120 | Nível 400 | Dominantes no 400 |
|---|---|---|---|
| Hoje | 78 · 70 · 40 | 75 · 65 · 77 | nenhuma |
| A. O relógio puro | 81 · 64 · 47 | **78 · 82 · 57** | o tanque da brasa e o arcano da maré |
| **B. O ritmo do centro** | **78 · 73 · 46** | **76 · 77 · 70** | o arcano da maré (12 das 20; hoje, 9) |

**O treino de cada um** (24 lutas por par), no 400: o tanque contra o golpe forte, o veloz e o atirador · o golpe forte, o
veloz e o atirador contra o arcano · o arcano contra o tanque:

| | Nível 120 | Nível 400 |
|---|---|---|
| Hoje | 81/87/99 · 52/56/24 · 75 | 93/97/99 · 62/61/42 · 96 |
| A. O relógio puro | 86/87/100 · 39/49/18 · 83 | 94/97/99 · 68/83/54 · 89 |
| B. O ritmo do centro | 84/84/100 · 39/58/18 · 86 | 94/97/99 · 61/68/41 · 95 |

**A personalidade** (cada jeito contra o gêmeo neutro, 160 lutas): com B, os jeitos que pesam são os de hoje (o Valente, o
Dorminhoco, a rede que guarda e a que cerca). A rede que cerca dá ao arcano 74% no 120 (hoje, 76%) e 53% no 400 (hoje, 45%).
Com A, a rede que recua derruba o arcano para 29% no 400 (hoje, 57%): parado, o relógio enche, mas ele não solta.

**O muro da defesa** (os bichinhos de verdade): com B, de −1% a +1% (o #12 de 3.588 para 3.592, o #72 de 3.289 para 3.280,
o #163 de 4.233 para 4.240, o #114 de 803 para 796, o #178 de 1.060 para 1.069; o #105 fica no teto da Praça, 4.000). Com A,
o mesmo. Na defesa, o muro quase não depende de quantos poderes saem.

**A leitura:**
- **B entrega o que a garra A promete sem mexer no fim do jogo:** os três lados na meta no 400, e o arcano um pouco melhor
  contra o tanque no 120 (de 40% para 46%), onde ele é fraco.
- **O arcano da maré passa do limite por uma combinação** (12 das 20 com folga, o limite é 10): é o elemento que já mais
  vence (a lentidão e o empurrão), e fica para o número da Maré cheia, se o dono quiser o limite exato.
- **O tanque do treino de cada um domina no 400 nas três garras** (vence qualquer golpe por mais de 90%): é a régua do
  treino, e não da garra. Fica nas lacunas, com a ressalva de que o golpe aparece em três treinos e pesa mais na conta.

## 4.1 O arcano do topo (#72): a pergunta do dono

> O dono (11/12/2026): "qual desses formatos fortalece mais o [#72], que é nosso principal arcano? Ele deveria não ser
> penalizado com esse ajuste".

O #72 já solta um poder por golpe (o piso). Com B, a sobra da garra dele (o golpe vale 1,10) quase não rende (`GARRA_OVER`:
+1% de força), enquanto os outros que treinaram pouca velocidade passam a soltar mais poderes. Daí a variante **B', o piso
inteiro:** quem já solta um poder por golpe transforma a sobra inteira em força do poder (o #72: +10%). É a conta coerente
com B: o poder de todos segue o ritmo do centro, em mais poderes (quem está acima do piso) ou em força (quem está nele).

Os bichinhos de verdade (`bichinho_matriz.py reais --pets 72,163,105,12,178,114`): os duelos (60 por par) dão o mesmo nas
quatro garras para o #72 (vence o #105, o #12, o #178 e o #114 sempre; perde do #163 sempre). Na arena contínua com os seis
(40 ciclos):

| O #72 | Pontos por ciclo | A parte | Abates por ciclo | Último em pé |
|---|---|---|---|---|
| Hoje | 68,4 | 27% | 21,0 | 4 |
| A. O relógio puro | 49,7 (−27%) | 21% | 13,6 | 0 |
| B. O ritmo do centro | 62,6 (−8%) | 24% | 18,8 | 1 |
| **B'. O ritmo do centro, o piso inteiro** | **67,4 (−1%)** | **25%** | **20,4** | **6** |

**B' na matriz do 400:** com as forças iguais, 76 · 72 · 74 e nenhuma dominante (melhor que B, que tinha o arcano da maré
no limite). Com o treino de cada um, o arcano só de inteligência no piso ganha de 50% a 74% de força no poder, e o golpe
passa a perder dele (46%, 52% e 30%; hoje, 62%, 61% e 42%). Nos bichinhos de verdade, hoje só o #72 está no piso; o #105
(a velocidade 0,41 da média) ganharia o dobro de força se chegasse lá.

## 4.2 Contra os chefões (a pergunta do dono, 11/12/2026: "e como fica contra chefes?")

A luta dos chefões (`petreunion.fight`: o evento, o covil, a Reunião e a Rainha) ganhou o mesmo experimento: cada golpe vale o
ritmo do centro ÷ o próprio, com a sobra guardada. Lá o poder **soma** ao golpe (o golpe sai inteiro e o poder vem junto); na
arena e na defesa, ele **toma o lugar** do golpe. Por isso, nos chefões, mais poderes é ganho puro, e menos é perda pura.

Os bichinhos de verdade (`bichinho_matriz.py chefoes --pets 72,163,105,12,178,114 --sementes 6`), o dano no chefão com B ÷ o
de hoje, na média dos doze chefões (B e B' dão o mesmo: nos chefões, o #72 solta o poder a cada 3 golpes, longe do piso):

| | #72 | #163 | #105 | #12 (golpe veloz) | #178 (tanque) | #114 (golpe) |
|---|---|---|---|---|---|---|
| O evento (nivelado, sozinho) | ×1,12 | ×1,28 | ×1,44 | ×1,01 | ×1,08 | ×1,02 |
| A Reunião (de verdade, a sala junta) | ×1,06 | ×1,15 | ×1,94 | ×0,93 | ×1,16 | ×1,01 |

- **O #72 bate mais em todos os chefões** (+12% no evento, +6% na Reunião); a parte dele no dano da sala cai de 69% para
  66%, porque os outros sobem mais.
- **A sala inteira tira 12% a mais** na Reunião (de ×1,00 a ×1,36, conforme o chefão): os chefões ficam mais fáceis. A vida
  deles e os alvos (`bichinho_chefoes_habilidades.py --conferir`) pedem a régua de novo, com o `bichinho-chefoes` (a etapa 2).
- **O golpe veloz perde um pouco na Reunião** (o #12, −7%): ele solta menos poderes, e lá o poder não volta em golpe.
- **Com o motor único:** a montagem da ficha já é uma só (a etapa 1, com zero diferença), e a garra entraria nela uma vez,
  para os três laços de luta. O que mudaria estes números são as regras que o motor único ainda vai juntar de propósito, e
  esta é uma delas: o poder soma ao golpe nos chefões e o substitui na arena e na defesa (`docs/bichinho-motor-unico.md`, a
  tabela das contas e o item 24 do checklist).

## 5. O que muda para quem joga (com B)

- **O poder sai no ritmo do centro:** cada golpe enche mais a garra de quem treinou pouca velocidade e menos a de quem
  treinou muita. A ficha passa a mostrar "o poder sai a cada X golpes" com o X de cada um (o #12, de 11 para 16; o #105, de 4
  para 2).
- **Quem ganha poderes:** os arcanos, os tanques e o golpe de força (de ×1,25 a ×2,06). **Quem solta menos:** o golpe veloz
  (o #12, 31% menos), que em troca bate mais golpes comuns.
- **O manual** (seção da luta) e a ajuda da ficha explicam a regra; o changelog conta.

## 6. As etapas (cada uma num commit, com o antes e o depois)

1. **A regra nos três motores** (a arena, a defesa e a Reunião), no lutador único (`petfighter`: o ritmo do centro no kit) e
   com o paralelo em zero; a ficha, o manual e o contrato das automações; os testes do comportamento.
2. **Os chefões** (`bichinho-chefoes`): a régua dos alvos (`bichinho_chefoes_habilidades.py --conferir`) e o Kraken, cuja
   tinta mexe na garra.
3. **Depois de dias no ar:** o painel por versão (`bichinho_painel.py --versao`) e a matriz de novo.

## 7. Os riscos

- **O número que cai na ficha do golpe veloz** (a trava de 30/11: não baixar o número visível de quem já joga): o poder do
  #12 sai a cada 16 golpes, e não 11. O dano dele não cai (o golpe comum toma o lugar do poder).
- **O centro usa a média das forças** (a trava de 30/11 recusou "a média das forças como centro do nível" para a escala da
  arena); aqui ela só diz o ritmo da garra, como na escolha do dono de 10/12.
- **A amostra:** os bichinhos de verdade de nível alto são poucos (14 vivos de nível 30+, 4 acima do 300).

## 8. O que o dono decide

1. **B', o ritmo do centro com o piso inteiro (recomendada depois da pergunta do #72)**, B, A, ou ficar como hoje?
2. Com B': o arcano de muita inteligência no piso fica forte contra o golpe na régua do treino de cada um. Fica como está
   (hoje só o #72 está no piso, e ganha 10%), ou a força do piso ganha um teto (por exemplo, a metade da sobra)?
