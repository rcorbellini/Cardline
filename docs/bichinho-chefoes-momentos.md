# O momento de cada chefão (23/11/2026)

**Decidido pelo dono em 23/11/2026: a opção B, os doze.** Pode ficar mais difícil, e num chefão uma build valer mais que
outra é de propósito (o jokenpô). Os momentos que entraram, com a medida, estão em "O que entrou", no fim; a tabela dos três
abaixo é a da proposta.

O pedido do dono: "os chefes cada um deveria ter alguma mecânica diferente, exemplo a ave some da tela e fica soltando raio
e depois volta [...] o escorpião poderia se enterrar e fazer algo, o de pedra podia ficar imune a todos os golpes por um
certo tempo. Hoje eles tão um saco de pancada que ficam lá apanhando até acabar."

## O resumo

Cada chefão do lugar (o de evento e o chamado no covil, a mesma luta) ganha **um momento**: de 30 em 30 s ele faz a coisa
dele, e o time que tem a resposta certa (o grupo, o elemento ou o tanque) passa por ela, e quem não tem perde a janela. Os
momentos são montados com três peças que a simulação já tem (o sumir, a casca e o ataque de longe) e uma janela de
castigo (o `vuln`, que já existe no golpe do raio). Nada de recurso, tela ou chefão novo.

## O que existe hoje, medido

`uv run python scripts/bichinho_chefao_luta.py` (o dano de uma rodada com o ataque do chefão e sem ataque nenhum, nos
bichinhos ativos de verdade, 23/11/2026):

| Chefão | Ataque | O ataque tira (fase 1) | (fase 3) | O combo no dano (3 juntos) |
|---|---|---|---|---|
| Gosmatriz | divide | 0% (−3%) | 0% | 42% |
| Dragão de Brasa | sopro | 18% | 30% | 34% |
| Kraken | tinta | 5% | 11% | 41% |
| Ent Ancião | raiz | **0%** | **0%** | 49% |
| Ave-trovão Gigante | arrancada | 5% | 9% | 36% |
| Sombra Faminta | some | 4% | 10% | 41% |
| Sapo-rei | tinta | 6% | 12% | 52% |
| Mamute de gelo | pisão | 7% | 16% | 39% |
| Escorpião-rei | sopro | 17% | 28% | 34% |
| Grifo da tempestade | arrancada | 3% | 10% | 35% |
| Devorador do abismo | some | 5% | 12% | 43% |
| Golem Colossal | pisão | 6% | 14% | 52% |

O time é o dos três mais fortes (#12, #72, #90); sozinho, o #12 perde de 0% a 17% na fase 1. Três coisas saem daí:
- **o saco de pancada é real:** o chefão tira menos de um quinto, e nada que o time escolha muda isso;
- **12 chefões, 7 ataques:** cinco pares têm o mesmo ataque (o Escorpião é o Dragão com outro nome);
- **dois não fazem nada no evento:** a raiz cura monstrinhos do caminho (no evento não há), e as gosmas da Gosmatriz caem
  antes de atrapalhar.
- e o "some" da Sombra, no evento, só cega: o sumir de verdade (`hide`) só existe na defesa.

O modelo: uma rodada de 100 s, a fase 1 e a 3, sem as mecânicas da semana, os itens que cada um veste, o efeito de chefão
dos únicos ("pvm"). Ficou de fora a Rainha das Doze (ela veste as formas e herda o que vier).

## O que os jogos do gênero ensinam

O ciclo de todo chefão que se lembra: **avisa, reage, castiga** — o ataque se anuncia, o jogador responde, e vem a
janela em que o chefão fica exposto ([Salt & Steel, boss design](https://salt-and-steel.pages.dev/docs/15/boss-design);
[Game Developer, "Boss design: tips from a combat designer"](https://gamedeveloper.com/design/opinion-boss-design---tips-from-a-combat-designer),
o "hold"). A imunidade é comum, mas irrita quando é só espera ([o tópico do Warframe](https://forums.warframe.com/topic/1189158-boss-fights-with-invulnerable-phases-should-be-removed)):
ela precisa de uma resposta que funcione, não de paciência ([TV Tropes, Puzzle Boss](https://tvtropes.org/pmwiki/pmwiki.php/Main/PuzzleBoss)).
Num idle, a "reação" não é o dedo: é **quem está no lugar** (o elemento, o tanque, o amigo). É a mesma regra do protegido
do 1000, que o dono deu: "o motivo de ser imune a um elemento é precisar de ajuda de alguém".

## A escada

1. **Ajustar um número:** resolve só os dois que não fazem nada (a raiz cura o próprio Ent, as gosmas com mais vida). Não
   faz o chefão ter um jeito.
2. **Ligar:** a resposta de cada momento é algo que a pessoa já tem: o combo (o grupo), a roda (o elemento), o `taunt` (o
   tanque, que já vale contra a Rainha).
3. **Recontextualizar (onde parou):** o sumir (`hide`), a casca (a imunidade da Rainha e do protegido, o Blindado da
   semana), o atordoar e o `vuln` saem da defesa e do golpe e vão para o chefão de evento.
4. **Estender:** um campo `moment` em `petdefense.BOSSES` e um ramo no `event_turn`.
5. **Criar:** nada. Sem recurso, sem tela, sem chefão. O que sai: o ataque igual entre pares deixa de existir.

## Os três que o dono pediu

| Chefão | O momento (a cada 30 s) | A resposta (quem tem passa) | O castigo |
|---|---|---|---|
| **Ave-trovão** (Pico) | a **tempestade**: sai da tela por 8 s; ninguém acerta (nem o combo), e lá de cima cai um raio por segundo num bichinho (1,5 s sem bater) | **o tanque**: os raios vão em quem provoca, como na Rainha | volta sem fôlego: 4 s levando 50% a mais |
| **Escorpião-rei** (Dunas) | **enterrado**: 10 s debaixo da areia; o golpe não acha; sai debaixo do mais forte, e o ferrão atordoa ele e quem está perto (3 s) | **o elemento**: o poder e o combo de quem vence o dele (a Maré vence a Brasa) acham o escorpião na areia, com a fraqueza de sempre | quem o achou o arranca antes: 4 s exposto (+50%) |
| **Golem Colossal** (Pedreira) | **a casca**: 10 s imune ao golpe e ao poder | **o grupo**: o combo atravessa (como no protegido) e cada combo racha; 3 combos quebram a casca antes | a casca quebrada: 5 s levando 50% a mais (a rachadura que o texto dele já promete) |

Cada um pede uma resposta diferente: o tanque, a roda e o amigo. São as três builds e o social, sem coisa nova.

**A conta, sem rodar ainda** (o ciclo de 30 s, a fração do tempo em que o dano entra):
- Ave sem tanque: 18 s normais + 8 s parados + 4 s a 1,5 → 24/30 do tempo, menos uns 8 raios: **perto de −30%**; com tanque,
  **−10%**.
- Escorpião sem Maré: 16 s + 10 s parados + o ferrão: **perto de −40%**; com Maré, **perto de 0%**.
- Golem sozinho: o golpe e o poder param 10 s, a casca nunca quebra: **−33%**; em três com combos, a casca cai em uns 4 s e
  a janela paga: **perto de 0% a +10%**.

A meta da calibragem: o time com a resposta fica entre −5% e +10% do de hoje (o covil não fica mais difícil para quem
monta o time certo), e o sem resposta perde de 25% a 40% (um grau do covil, mais ou menos). A medida de verdade, antes e
depois, é o `scripts/bichinho_chefao_luta.py` com uma coluna por resposta, e o `scripts/bichinho_covil.py` para a beira.

## As opções

| | O que é | A favor | Contra |
|---|---|---|---|
| **A** | Só os três pedidos (Ave, Escorpião, Golem) | rápido; testa a ideia | os outros nove continuam saco de pancada; o Grifo e o Dragão viram a "versão chata" do irmão |
| **B (recomendo)** | Os doze, em três etapas: os três pedidos; depois os dois que não fazem nada (o Ent fecha as feridas no meio da luta, menos queimando: a resposta é a Brasa; as gosmas da Gosmatriz protegem a mãe até caírem: o castigo é a mãe sozinha); depois os pares (o Grifo, o Dragão, o Sapo, o Mamute, o Devorador) com um momento da mesma lista e outra resposta | cada chefão com um jeito; a Rainha das Doze ganha os momentos das formas de graça | quatro ou cinco commits; a calibragem do covil uma vez no fim |
| C | Só mudar números (o ataque mais forte, mais vezes) | o menor movimento | o dano sobe, mas continua sem escolha: é o mesmo saco, mais caro |

Recomendo **B**, começando por A como a primeira etapa: as peças são as mesmas para todos, e o que se aprende na
calibragem da Ave, do Escorpião e do Golem serve aos outros.

## As etapas (cada uma num commit)

1. O campo `moment` em `BOSSES`, o ramo no `simulate` (siege) e o registro no `boss_log` para a reprise; a Ave, o
   Escorpião e o Golem; a régua com a coluna "com a resposta"; testes do comportamento (sumiu, ninguém acerta; o tanque
   puxa o raio; a Maré acha o enterrado; o combo racha a casca).
2. A arte, com o `bichinho-arte` (abaixo). O momento só vai ao ar junto com o desenho dele: sem o aviso, é castigo sem
   motivo.
3. O Ent e a Gosmatriz.
4. Os cinco pares.
5. A calibragem: o covil (`petlair.SIEGE_K`) e a Rainha (os momentos dentro da imunidade dela) medidos antes e depois.

## O que o bichinho-arte precisa mostrar

- **o aviso** (1 s antes): a ave abre as asas, o escorpião cava, o golem se encolhe;
- **a Ave fora da tela:** a sombra dela passando no chão e os raios caindo de cima;
- **o Escorpião enterrado:** o montinho de areia que anda até quem ele vai picar;
- **a casca do Golem:** a pedra fechando, uma rachadura por combo e o estouro;
- **a janela:** o chefão cansado (o mesmo sinal para os três, para a pessoa aprender uma vez).

## Os riscos

- **O chefão de evento já cai sempre** (o `BOSS_ROUNDS` ajusta a vida pelo pico das rodadas de antes): os momentos baixam
  o pico, e a vida do próximo baixa junto. No evento, o efeito é o ritmo, não a dificuldade; no covil, com a vida fixa
  pelo grau, é a dificuldade.
- **Quem joga sozinho:** o Golem pune quem não tem amigo. A janela de 10 s em 30 s nunca para a luta inteira, e o
  Escorpião e a Ave têm resposta de uma conta só.
- **A Rainha:** imune ao elemento da forma e com o momento da forma ao mesmo tempo pode passar do ponto. Medir na etapa 5.
- **A defesa de dez em dez:** fica como está (o chefão anda no caminho, e o ataque dele já pesa). O momento é do chefão
  de evento e do chamado.

## O que o dono decide

1. A, B ou C (recomendo B, começando pelos três).
2. Se o covil pode ficar até um grau mais difícil para quem não tem a resposta (a meta acima), ou se a vida do grau
   compensa a perda média.
3. A resposta de cada um: o tanque na Ave, a Maré no Escorpião, o grupo no Golem (a proposta), ou outra.

## O que entrou (23/11/2026)

Os doze, em `petdefense.MOMENTS` (o momento de 30 em 30 s, a primeira vez aos 12 s da rodada). A medida
(`uv run python scripts/bichinho_chefao_luta.py`, os três ativos mais fortes e o #12 sozinho; "sem" com o elemento do
próprio chefão; o quanto o chefão tira do dano de uma rodada, contra ele parado):

| Chefão | Momento | Resposta | Só, sem | Só, com o elemento | Trio, sem | Trio, com tanque |
|---|---|---|---|---|---|---|
| Gosmatriz | A ninhada (4 gosmas a protegem) | arcano | 33% | 33% | 15% | 15% |
| Dragão de Brasa | Fôlego de fogo (no que mais bate) | tanque | 38% | 37% | 41% | **12%** |
| Kraken | Nuvem de tinta (2 combos limpam) | grupo | 34% | 30% | **8%** | 8% |
| Ent Ancião | Raiz funda (só quem vence a Folha corta) | elemento | 24% | **−6%** | 24% | 24% |
| Ave-trovão | Tempestade (some; raios) | tanque | 43% | 41% | 32% | **18%** |
| Sombra Faminta | Apagão (o golpe não acha) | arcano | 22% | 27% | 17% | 17% |
| Sapo-rei | A língua (engole o que mais bate) | tanque | 35% | 36% | 35% | **5%** |
| Mamute de gelo | Nevasca (um terço do ritmo) | elemento | 18% | **4%** | 13% | 13% |
| Escorpião-rei | Enterrado (3 acertos arrancam; o ferrão) | elemento | 49% | **11%** | 47% | 47% |
| Grifo | Escudo de vento (o poder e o combo desviam) | golpe | 20% | 21% | 2% | 2% |
| Devorador | A fome (come o combo e o poder) | golpe | 8% | 7% | 7% | 7% |
| Golem | Casca de pedra (2 combos quebram) | grupo | 29% | 28% | **2%** | 2% |

Antes: de 0% a 18%. O que ficou de fora: o golpe e o arcano não dá para medir com builds de verdade, porque os três
ativos do topo são do mesmo jeito (o Grifo e o Devorador perdem pouco para eles, e a Sombra e a Gosmatriz mais). O combo
de dois para quebrar a casca sai de 3 em 3 s num time forte e de 8 em 8 s num fraco (`tests`: forças 400 contra 60). O
covil: a beira não mudou para nenhum ativo (`scripts/bichinho_covil.py` e `--sem-momento`).

## O fim pela resposta, nos doze (12/12/2026)

A cabeça nova da Rainha (aprovada pelo dono em 11/12) só cansa quando o time dá a resposta do momento do filho dela, e até
então só quatro momentos acabavam pela resposta (o Kraken e o Golem com dois combos, o Escorpião e o Ent com três acertos de
quem vence o elemento). Os oito outros ganharam o fim deles, a partir da resposta que já tinham, sem golpe novo, e o fim vale
em todo contexto da luta solta (o dono: "não gosto de algo exclusivo em algum lugar"):

| Momento | A resposta | Acaba antes com |
|---|---|---|
| Tempestade (Ave-trovão) | o tanque | oito raios em quem provoca |
| Fôlego de fogo (Dragão) | o tanque | três sopros em quem provoca |
| A língua (Sapo-rei) | o tanque | a língua em quem provoca |
| Escudo de vento (Grifo) | o golpe | três golpes firmes de perto (a chance do Golpe firme de cada golpe, somada) |
| A fome (Devorador) | o golpe | três golpes firmes de perto |
| Nevasca (Mamute) | o elemento | três acertos de quem vence a Maré |
| Apagão (Sombra) | o arcano | quatro poderes do mesmo bichinho |
| A ninhada (Gosmatriz) | o arcano | quatro poderes do mesmo bichinho, nela ou na ninhada (no cerco, segue a ninhada que cai) |

O número de cada um saiu da medida: mexer pouco no evento e na Reunião (o dano do trio de 0,96 a 1,07 vez o de antes; a Ave
com três raios deixava a Reunião 14% mais fácil). As medidas estão na ficha dos chefões ("A cabeça nova da Rainha e o fim pela
resposta"). A Gosmatriz, a Sombra e o Sapo-rei seguem sem o momento na luta solta (o golpe da lore é o momento deles), menos
na cabeça presa da Rainha.

