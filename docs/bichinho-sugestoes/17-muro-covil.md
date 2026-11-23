# O muro e o covil: as sugestões #17, #12 e #14 (23/11/2026)

## 1. O resumo

As três sugestões que falam das "dungeons" são do fim de jogo, e as três apontam para o mesmo lugar: **o que acontece
quando o bichinho para de subir.** A #17 pede um "modo farm" (jogar a maior fase que ele vence, para farmar itens e
experiência). A #12 estranha um bichinho de nível 34 segurando o nível 1.200. A #14 diz que o covil é fácil, que vai só
até o X e que a luta nem aparece.

- **#17: o "modo farm" já existe, mas rende pouco e a página não conta.** É o saque no muro (`petdefense._farm`): parado,
  ele segura o recorde e ganha a cada 50 min. Rende 3,5 itens por dia e nenhuma experiência, contra os 86 itens de um dia
  subindo, e um épico a cada 16 dias. A página ainda diz "a cada dez rodadas" (são 30) e não fala do item. A proposta
  é **o chefão volta** (degrau 3, recontextualizar): o último chefão vencido volta de tempos em tempos e paga o item de
  chefão. O número de itens fica igual, e os épicos rendem 3,7 vezes mais.
- **#12: é de propósito** (uma trava do dono, de 19/11): o item é da conta, e o bichinho novo vem forte pelo baú. O
  teto do item (12 × o nível) segura o resto: o que cai para ele nasce no 528, e o muro dele só anda quando ele sobe de
  nível. Não há nada a mexer, só a explicar.
- **#14: a proposta já existe e espera o dono desde 18/11** (`docs/bichinho-chefoes.md`: os graus além do X). Os números de
  hoje a reforçam: um bichinho de nível 44 já vence o X em todos os chefões. E a luta do covil não é desenhada
  (a página só mostra o texto), embora o servidor já simule a rodada: mostrar é reaproveitar o campo da defesa, um
  trabalho do `bichinho-arte`.

## 2. As sugestões e o problema por trás

| # | Como chegou | O problema |
|---|---|---|
| 17 | "Quando chego no limite de uma dungeon e não consigo mais passar de nível, ainda ganho itens? Parece que não, e o chefe que vem eu não consigo matar. Seria bom um 'modo farm', onde jogo a maior fase que consigo vencer, para farmar itens e experiência; ainda não consegui o set que preciso." | O degrau entre subir e segurar o muro: o saque cai 25 vezes (e os épicos, 90 vezes), e a página não mostra que algo continua caindo. Quando o muro cai num chefão (o 1.200), ele trava a pessoa justo no que ela queria. |
| 12 | "Balanceamento dos mapas da defesa tá estranho: personagem de nível 34, itens até o 800, solando o mapa 1.200." | Quem joga acha que o nível do bichinho devia mandar. Aqui manda o item, por decisão do dono. |
| 14 | "No covil, quando clica em batalhar, ele nem aparece no mapa; não tá uma batalha legal. E o limite de 10 graus dá para solar muito fácil." | Duas coisas: a luta não é desenhada (clareza e arte), e o covil parou no X enquanto o muro anda até o 2.000 (a lacuna "os chefões não desafiam os níveis altos", seção 9 do mapa). |

As três são do fim (do nível 90 em diante, `docs/bichinho-fases.md`), a maior parte da vida.

## 3. O que existe hoje, com números

Banco de 23/11/2026, só leitura (`scripts/bichinho_saque.py`, `bichinho_muro.py`, `bichinho_chefoes.py`).

**Quem está no muro agora** (os bichinhos ativos num lugar de defesa):

| Bichinho | Nível | Muro | Segura? | Num chefão? | Teto do item | O saque nasce no |
|---|---|---|---|---|---|---|
| #12 | 228 | 1.485 | não (subindo) | | 2.736 | 1.484 |
| #72 | 166 | 1.200 | sim | **sim** | 1.992 | 1.199 |
| #105 | 44 | 1.051 | sim | | 528 | **528** |

Dos três, dois estão parados no muro. O #72 segura o 1.200 há umas 21 horas e não ganhou nenhum item do muro: ele teve
15 recompensas, a 12% cada, e a chance de não sair nada era de 15%. Foi azar dentro da regra.

**O dia no muro contra o dia subindo** (um bichinho acordado o dia inteiro, sozinho, com o item sorteado pelo
`petgear.make` de verdade no nível 1.199; o sono e o chefão de evento ficam de fora, então é o teto do dia):

| Regra | Itens/dia | Épico ou lendário/dia | Pó/dia (se desmontar tudo) | Experiência/dia |
|---|---|---|---|---|
| Segurando o muro (hoje) | 3,5 | 0,06 (um a cada 16 dias, fora a garantia de 40) | 9 | 0 |
| Subindo (a referência) | 86 | 5,3 | 535 | 864 |

O item do muro sai sem a sorte do chefão: 1,6% de épico ou melhor, contra 6,1% com ela.

**A experiência:** a defesa dá 1 por nível novo (`pet.XP["defesa"]`), e o bichinho pede 54 para subir do 44, 146 do 166
e 185 do 228. A defesa nunca foi a fonte da experiência: o treino, as pipelines e o covil são. O muro sem experiência não
muda muito a vida de ninguém, e mexer na experiência pede a validação forte.

**Os conjuntos:** o #72 veste sete peças do Pico (as seis e a relíquia), e o #20, seis. Fechar o conjunto é possível. O
que custa é a peça que o lugar não puxa: cada lugar puxa o tipo dele em 79% e cada outro em 4%
(`scripts/bichinho_drops.py`). Com 3,5 itens por dia, a peça que falta de um tipo leva umas semanas.

**O #12 (o bichinho jovem forte):** o #105, de nível 44, segura o 1.024 no Bosque. Sem os itens, seriam 16. Tudo vem do
baú da conta. O teto, porém, faz o saque nascer no 528, então nada do que cai empurra o muro dele: o muro só volta a
andar quando o teto passar do muro (perto do nível 88). Ele não cresce sem fim, e a trava de 19/11 ("o bichinho novo
pode vir mais forte pelos itens do baú") vale como está.

**O covil** (`bichinho_chefoes.py`, as mecânicas desta semana são Curandeiro e Furioso):

| Bichinho | Nível | Grau mais alto que vence sozinho |
|---|---|---|
| #12 | 228 | X em todos |
| #72 | 166 | X em todos |
| #105 | 44 | X em todos |
| #90 | 80 | IX |

O grau X equivale ao nível 650 da defesa, e os muros de hoje vão do 1.024 ao 1.485. Três contas usam o covil: uma tem o X
nos doze chefões, outra em três. A luta é simulada com a rodada inteira (`petlair.fight`, `record=True`), mas a rota
devolve só o texto (`petlair.attempt`), e a página mostra a frase do resultado (`petLairFight`). Por isso "ele nem aparece
no mapa".

## 4. O que os jogos do gênero ensinam

- **O que você já venceu continua pagando.** Nos idle de saque, a recompensa parada segue a fase mais funda vencida
  ([AFK Journey: o estágio alcançado decide o rendimento parado](https://www.gameleap.com/articles/afk-journey-best-afk-rewards-tips-for-fast-progression)).
  Aqui é o saque no muro, que já nasce no recorde.
- **O chefão vencido vira o prêmio de consolação.** Nas Greater Rifts do Diablo III, quem estoura o tempo ainda pode
  matar o guardião e levar o saque, "um prêmio de consolação"
  ([o fórum da Blizzard](https://us.forums.blizzard.com/en/d3/t/help-i-am-giving-up/860);
  [a Maxroll, a mecânica das fendas](https://maxroll.gg/d3/resources/greater-rift-explained)). É o argumento do chefão que
  volta: o muro não dá o próximo chefão, mas o último vencido continua pagando.
- **A escada sem fim no fim do jogo:** os graus além do X (`docs/bichinho-chefoes.md`, com o Poço do Diablo IV).

## 5. A escada

1. **Ajustar um número:** subir o `FARM_GEAR_CAP` dá mais itens fracos (sem a sorte do chefão) e mais pó. Não conta à
   pessoa o que acontece, e não resolve o chefão que trava o 1.200. Serve só como dose.
2. **Ligar:** a página já tem o recorde e o "segura"; falta ligar o texto ao saque. Isso é a clareza (abaixo), que entra
   em qualquer opção.
3. **Recontextualizar (onde a proposta para):** o chefão de dez em dez da defesa, que hoje só aparece uma vez na subida,
   volta no muro como a revanche. É o mesmo bicho (`petdefense.BOSSES`) e o mesmo prêmio de chefão (`_reward`, o item com
   a sorte dele e a garantia do épico), só que noutro momento. A lore não muda: o chefão do lugar continua o dono dele e
   volta para retomar a passagem.
4. **Estender:** o "modo farm" ao pé da letra (escolher um nível mais baixo e subir de novo) seria uma variação da defesa.
   Está nas opções e não é a recomendação.
5. **Criar:** nada. Nenhum recurso, nenhuma tela e nenhum sistema novo.

## 6. As opções

**Em todas, a clareza** (é defeito, e eu corrijo sem esperar a decisão): o texto do recorde passa a dizer o que o muro
rende de verdade, "a cada 50 minutos, moedas e, às vezes, um item do nível X (uns 3 por dia)", no lugar de "a cada dez
rodadas rende um pouco", que está errado (`FARM_EVERY` é 30).

| | A. Só a clareza e a dose | **B. O chefão volta (recomendo)** | C. O "modo farm": escolher o nível |
|---|---|---|---|
| O que é | o texto certo; o `FARM_GEAR_CAP` de 12% para 24% | no muro, o último chefão vencido volta a cada 8 recompensas (6 h 40) e dá o prêmio de chefão: o item com a sorte do chefão, entrando na garantia, e a experiência de um nível. O sorteio de 12% sai, e as moedas do muro ficam | a pessoa escolhe recuar a defesa para um nível que vence, e a subida dali paga tudo de novo |
| Degrau | 1 | 3 | 4 |
| Itens por dia no muro | 3,5 → 7 | 3,5 → 3,6 | 3,5 → até 86 |
| Épico ou melhor por dia | 0,06 → 0,11 | 0,06 → **0,22** (um a cada 4,5 dias) | → até 5,3 |
| Pó por dia (se desmontar tudo) | 9 → 18 | 9 → 22 | → até 535 (o covil inteiro dá ~514) |
| Experiência por dia | 0 | 0 → 4 | → até 864 |
| O que a pessoa vê | o texto | "o chefão volta em 2 h" no cartão da defesa, com hora certa (é previsível, não é um sorteio) | um seletor de nível |
| Risco | quase nenhum; o pó dobra, mas é pouco | baixo: o pó a mais é 3% do covil, e não entra energia (o açaí, a cápsula, a pedra e o néctar ficam só na subida) | quebra a economia: o pó e os itens inundam, e o muro deixa de importar |

**Por que B:** é o pedido da #17 ("jogar a maior fase que consigo vencer para farmar") feito com o que já existe. O
número de itens não muda, então a economia e o teto continuam como o dono aprovou em 17/11. Muda a qualidade, e a
espera vira uma hora marcada, que se mostra na página e tira a dúvida do "ainda ganho itens?". E o chefão que trava o
muro (o 1.200) para de ser só uma parede: o anterior (o 1.190) volta e paga.

**A dose de B** é um número dentro do que o dono aprovar: a cada 8 recompensas (3,6 itens por dia, o número de hoje) ou
a cada 4 (7,2 itens por dia, 0,44 épico, 45 de pó). Recomendo 8, que não mexe na quantidade.

**A experiência no muro** (o outro pedido da #17) fica como está: os 4 por dia de B são simbólicos. A defesa não é a
fonte da experiência, e mudar isso pede a bateria da arena e o muro (as travas).

## 7. Os pontos sensíveis (a opção B)

| Ponto | O efeito |
|---|---|
| A economia | o pó sobe 13 por dia por lugar parado (3% do covil por dia); as moedas, nada; os itens, a mesma quantidade |
| A energia | nada: o prêmio do chefão que volta não tem o açaí |
| O começo, o meio e o fim | só o fim (quem para no muro); no começo e no meio, o bichinho ainda sobe |
| A progressão | o épico mais cedo empurra o muro (o item manda nele); 0,16 épico a mais por dia é pouco perto da subida (5,3) |
| A defesa | o muro anda um pouco mais rápido parado; o teto (12 × o nível) segura o resto |
| Os chefões | o de dez em dez ganha um segundo papel (a revanche); o covil e o de evento não mudam |
| A arena | nada (o item já é da conta e a arena já o usa) |
| As builds | nada: o tipo do item segue o lugar (`favored`), como hoje |
| O tempo trabalhando | o muro rende um pouco mais que hoje; não compete com as expedições, que são dos moradores |
| A personalidade e o social | o amigo no lugar continua empurrando o muro; o chefão que volta é do dono da defesa |
| Quem já joga | nenhuma conversão: o contador do muro (`farmed`) já existe; o próximo chefão sai na próxima conta da defesa |
| A complexidade | nenhuma peça nova: o chefão da defesa ganha um contexto, e o sorteio de 12% sai |

## 8. O que muda para quem joga

- **Já (a clareza):** o cartão da defesa diz que, parado no muro, ele segura o recorde e, a cada 50 minutos, ganha
  moedas e às vezes um item do nível do recorde.
- **Com B:** parado no muro, o último chefão que ele venceu volta de tempos em tempos (com a hora no cartão) e deixa um
  item de chefão, com mais chance de épico. Quem trava num chefão (o 1.200) continua ganhando do anterior.
- **#12:** nada muda; a resposta explica o teto.
- **#14:** se o dono aprovar os graus além do X, o covil passa do X, com o prêmio crescendo; e a luta passa a ser
  desenhada no campo (o `bichinho-arte`).

## 9. As etapas (cada uma num commit)

1. **A clareza do muro** (sem decisão): o texto do recorde (`app.js`, o `d.holding`), com o 50 min e o item. Feita
   nesta análise.
2. **O chefão volta** (se o dono aprovar B): `petdefense._farm` troca o sorteio de `FARM_GEAR_CAP` pelo chefão a cada
   `BOSS_BACK` recompensas, com o `petgear.make(..., luck=1)`, a garantia e um nível de experiência; o `view` devolve
   quanto falta; o cartão mostra "o chefão volta em…"; o teste em `tests/test_pet.py` (parado no muro, o chefão volta e
   deixa item de chefão; subindo, não); o mapa e as decisões.
3. **O covil desenhado** (o `bichinho-arte`): a rota do covil devolve a rodada que já simula (`fight(record=True)`), e a
   página a reprisa no campo da defesa, como o treinador e a arena já fazem. O que ele precisa mostrar: o chefão grande no
   caminho, o time batendo, a vida dele caindo e a mecânica da semana em ação (o curandeiro curando, o espelho
   devolvendo), porque hoje a pessoa não vê por que venceu nem por que perdeu.
4. **Os graus além do X** (se o dono aprovar `docs/bichinho-chefoes.md`): a proposta já tem as etapas.

## 10. Os riscos

- **B rende menos que o pedido:** quem quer o "modo farm" ao pé da letra (a subida de novo) pode achar pouco. A resposta
  explica por quê, e a dose (8 ou 4) é a alavanca se o uso mostrar que ficou pouco.
- **A garantia do épico** (`PITY`, 40) já conta os itens do muro: com B, ela sai pelo mesmo número de itens, e só a sorte
  do chefão é a mais.
- **Conferir uma semana depois** (se B entrar): os épicos que saíram do muro, o pó (`scripts/bichinho_fluxo.py --res po`)
  e se os muros das contas paradas andaram (`scripts/bichinho_saque.py`).

## 11. O que o dono decide, e os rascunhos das respostas

1. **#17:** A, **B** (recomendo, a cada 8 recompensas) ou C.
2. **#14:** os graus além do X (`docs/bichinho-chefoes.md`, de 18/11), que estão esperando; e o covil desenhado, que vai
   ao `bichinho-arte`.
3. **#12:** a resposta "não", pela trava de 19/11.

**Agora (status "Em análise"):**
- **#17:** "Em análise. No muro ele continua ganhando: a cada 50 minutos, moedas e às vezes um item do nível do recorde
  (uns 3 por dia). Mas rende bem menos que subir, e a página não contava isso; o texto já foi corrigido. Estamos medindo
  um jeito de o último chefão que ele venceu voltar no muro e pagar como chefão, que é o modo farm que você pediu, sem
  inundar a economia."
- **#14:** "Em análise. Medimos: bichinhos do nível 44 para cima já vencem o grau X em todos os chefões. Já existe uma
  proposta de graus depois do X, com o prêmio crescendo, que vai para a decisão. E a luta hoje só mostra o texto: vamos
  desenhá-la no campo, como a defesa."
- **#12:** "Em análise. O item é da conta, então um bichinho novo pode usar o que o anterior juntou: é de propósito. O
  que segura é o teto: o item que cai para ele nasce até 12 vezes o nível dele, então o muro só volta a andar quando ele
  sobe. Vamos confirmar e responder."

**Depois da decisão (rascunhos):**
- **#17 com B:** "Vamos fazer, um pouco diferente do pedido: em vez de escolher a fase, o último chefão que ele venceu volta
  no muro de tempos em tempos e deixa um item de chefão, com mais chance de épico. O cartão mostra quando ele volta. Não
  vamos repetir a subida inteira, porque isso inundaria os itens e o pó. Obrigado pela ideia!"
- **#12:** "Não vamos mudar: é de propósito. O equipamento é da conta, e o bichinho novo pode usar o que o anterior juntou.
  O item que cai nasce até 12 vezes o nível dele, então, para o muro andar de novo, ele precisa subir de nível."
