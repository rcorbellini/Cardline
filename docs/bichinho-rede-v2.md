# A Rede Neural v2: a identidade, o aprendizado e os Momentos Formadores

A proposta consolidada do dono (19/12/2026, "CardLine — Rede Neural v2: identidade, aprendizado e Momentos Formadores")
pede um bichinho que vire um personagem: a personalidade, o treino, as experiências e as escolhas de quem joga produzem
uma trajetória própria, e dois bichinhos de mesma build podem agir diferente. A proposta define problemas, propriedades e
critérios de aceite, não uma arquitetura fechada, e a ordem de entrega é dela (seção 10):

| Etapa | Entrega | Estado |
|---|---|---|
| 0 | Concluir os Talentos v2 e validar o crédito local por habilidade | **Aberta.** A revisão dos talentos teve a entrega 1 (15/12/2026, só legibilidade: `GET /api/pet/talentos/valor`). Nada no código mede o crédito local por habilidade. |
| 1 (P0) | Auditoria e observabilidade do comportamento atual | **Feita aqui** (seções 1 e 2). |
| 2 (P0) | Baseline e régua D; metas e prazo de decisão antes de avançar | **O baseline e a régua estão aqui** (seção 3). As metas são do dono (seção 5). |
| 3 (P0) | Personalidade, crédito por ação, memória, contexto, plasticidade, ensino assíncrono | **Feita no PR #1** (19/12/2026), menos o crédito por habilidade, que espera a etapa 0: a ficha (`petidentity`, `petbirth`, `petbond`), o jeito em cada lugar (`petlean`), o crédito por jogada, os Instintos, os Hábitos, o sono, a fase no aprendizado e o ensino pela reprise (`petmind`). Medidas: a régua D (D2, D5, D7) e a régua da vida (D3, D4, D6, D8, D9: `scripts/bichinho_regua_vida.py`). |
| 4 (P0 dos marcos) | Protótipo dos Momentos Formadores | **Feita no PR #1**: catorze Momentos com Marcas de dois lados, o Juramento, as Paixões, a resposta única (`pet_moments`, a migração 96) e o momento que passa sem resposta. Falta o "falhar com uma habilidade", que espera as habilidades no motor. |
| 5 (P1) | Biografia e aposentadoria | **Feita no PR #1**: a biografia e a Assinatura (`petsignature`), a Saudade para o sucessor (`petlegacy.birth`; sem herança de jeito, a pedido do dono em 20/12); a aposentadoria guarda a ficha inteira. O D12 (descartar e sortear contra criar) depende da economia dos ovos e ficou de fora. |

Fora do escopo, como a proposta pede: as expedições, o conteúdo dos aposentados, o chat social e a economia.

**A análise crítica da ficha, do código e da proposta** (o que a v2 precisa ser, além destas etapas): `docs/bichinho-rede-v2-analise.md`.

## 1. A auditoria: o que hoje muda as decisões (19/12/2026)

A proposta pergunta primeiro se a personalidade, o treino e os elogios mudam decisões de combate. A resposta, lugar por
lugar, está no código e agora também na página e na API (`petbehavior.INFLUENCE`):

- **Arena e desafio** (`petarena.decide`): é o único lugar onde a rede escolhe jogadas. A cada 1,6 s ela escolhe avançar,
  guardar, cercar ou recuar (`petbrain.FIGHT`). O temperamento muda o que ela sente (`petbrain.TRAITS`), o elemento também
  (`ELEMENTS[...]["tune"]`), e o que ela aprendeu muda a escolha. O Valente bate mais forte e o Dorminhoco mais devagar,
  vezes a fase (`pet.will`), fora da rede. A regra troca a escolha em quatro casos: a rede quieta vira avançar, o recuo
  depois de apanhar vira revide, cercar sem garra vira avançar e a guarda cansa depois de uma escolha. **O alvo não passa
  pela personalidade** (`pick`: quem desafiou, o rival, o mais perto e mais ferido).
- **Defesa** (`petfighter`, perfil `defesa`): a rede não escolhe jogadas. O humor da hora (`pet.mind`, `petbrain.drive`) mexe
  nas forças do posto (o foco dá crítico, o alerta dá ritmo, o cansado tira ritmo).
- **Chefões, Reunião, Rainha e covil** (`petreunion`): a rede não entra. No Automático, o traço mais forte escolhe o papel
  (`petreunion.AUTO`), e o valente cola no chefão enquanto o sensível fica na ponta do alcance.
- **Treino**: a rede decide obedecer ou teimar. O elogio e a bronca (`pet._pet`, `pet._scold`) aprendem no rastro desse treino,
  por `pet.JUDGE` (10 minutos), e **só nas ligações que levam a obedecer e a teimar**: não chegam à luta. O `liked` que o
  agente jogador via (1,22, 0,89, 0,75) é o quanto ele gostou do carinho (`pet.fondness` vezes o hábito): mexe no mimo e no
  costume (`_mold`, o sentido que puxa o humor), não é o tamanho de um ensino.
- **O aprendizado da luta é pelo resultado global** (`pet.battle` e `pet._close_cycle`): no desafio, o rastro da luta
  inteira ganha +0,3 para quem vence e −0,3 para quem perde; na arena, +0,03 só para o campeão da rodada, e −0,03 para os
  outros (cinco de seis). Toda jogada usada é reforçada ou enfraquecida junto, boa ou não: é o problema da seção 6.1 da
  proposta, e o caso D7 mostra o tamanho dele.

O que a medida de 11/12/2026 (`docs/bichinho-motor-unico.md`, seção 14) já dizia em vitórias continua valendo: na arena,
pesam o Valente, o Dorminhoco e o que a rede aprendeu; os outros traços ficam no ruído.

## 2. A observabilidade (a etapa 1, entregue)

Nada disto muda a luta: as decisões são contadas ao lado do que já acontecia, sem sorteio novo (as lutas saem iguais).

- **`GET /api/pet/comportamento`** (do ativo, ou `?pet=ID` de outro da conta; no escopo `bichinho` do token e no OpenAPI):
  - `influence`: o mapa da seção 1;
  - `probe`, a sonda: a rede dele diante das mesmas seis situações de luta (`petbehavior.SITUATIONS`: parelha, na frente,
    perdendo, muito ferido, com o parceiro perto, contra o rival), descansado e alimentado, 20 vezes cada, em três camadas:
    o **gêmeo neutro** (a mesma semente, sem temperamento nem elemento), a **natureza** e o **agora** (com o que aprendeu).
    As tendências que a proposta pede (`TENDENCIES`: ir para a briga, guardar, cercar e juntar garra, recuar, ficar com o
    parceiro, recuar quando ferido) saem dela, com quanto vem da natureza e quanto do aprendido e se a diferença passa do
    ruído (duas vezes o erro padrão e pelo menos 5 pontos). A sonda é determinística: dois bichinhos de mesma build se
    comparam por ela, sem depender de uma luta só;
  - `decisions`: as decisões de luta dos últimos 14 dias, por lugar: o que a rede escolheu, o que valeu, as trocas pela
    regra com o porquê, a parte que foi escolha dele e a guarda com o parceiro perto. Abaixo de 60 decisões, a resposta diz
    que a amostra é pequena. Separa a preferência do impedimento da regra, como a proposta pede;
  - `teaching`: o ensino dos últimos 14 dias por origem (elogio, bronca, mini jogo, desafio, rodada da arena), com a
    recompensa e as ligações que mais mudaram, e os últimos 12 elogios, broncas e mini jogos um a um, com a decisão do treino
    a que se ligaram.
- **A página**: Treino → Cabeça → Ver atividade → **Na luta** mostra as tendências com o neutro ao lado, as lutas dos últimos
  dias e o ensino; o mapa fica em "O que pesa em cada lugar".
- **O custo:** a sonda roda 360 vezes a rede (uns 0,75 s, em cache pela rede); o caderno (`state.behavior`) guarda contagens
  por dia, uns 20 números por dia de luta, e só 14 dias. Nenhum tick é guardado, e não há tabela nova nem migração.
- **O manual** (Barras e cuidados → A personalidade) diz onde a rede decide.

## 3. O baseline da régua D (19/12/2026)

`scripts/bichinho_regua_d.py` mede decisões, não vitórias: a sonda de cada bichinho, com várias sementes, e o que as lutas
fazem com ela. Os números abaixo são de `d1 --bichinhos 200` e de `d2 d7 --bichinhos 24 --lutas 60` (o golpe da árvore, na
maré; o D2 no nível 120; o D7 do 60 contra o 200).

### D1: mesma build, naturezas diferentes (200 bichinhos)

| Tendência | Média | p10 a p90 | Longe do próprio gêmeo neutro | Reteste |
|---|---|---|---|---|
| Ir para a briga | 58% | 38% a 73% | 10% | 0,97 |
| Guardar | 22% | 12% a 44% | 5% | 0,97 |
| Cercar e juntar garra | 0% | 0% a 0% | 0% | — |
| Recuar | 20% | 15% a 27% | 1% | 0,87 |
| Ficar com o parceiro | 92% | 75% a 100% | 12% | 0,95 |
| Recuar quando muito ferido | 96% | 85% a 100% | 6% | 0,82 |

**A leitura:**
- **Há individualidade estável:** de 38% a 73% de ir para a briga na mesma build, e o reteste com outras sementes repete o
  jeito de cada um (0,82 a 0,97).
- **Ela vem da fiação, não do temperamento:** só 18% dos bichinhos se afastam do próprio gêmeo neutro em alguma tendência.
  O que os separa são as sinapses sorteadas pela semente (`petbrain._weights`), as mesmas no gêmeo. O temperamento (os seis
  traços) quase não muda a jogada; a personalidade que quem joga vê na Ficha pesa pouco na decisão.
- **Ninguém nasce cercando:** cercar só aparece pelo que a rede aprende.

### D2: a mesma natureza, histórias diferentes (24 sementes, 60 desafios contra o mesmo nível)

| História | Briga | Guarda | Cercar | Recuo | Parceiro | Recuo ferido |
|---|---|---|---|---|---|---|
| Antes das lutas | 58% | 23% | 0% | 19% | 90% | 95% |
| Sempre vence | 46% | 44% | 0% | 10% | 54% | 40% |
| Sempre perde | 0% | 6% | 3% | 0% | 35% | 0% |
| De verdade (58% de vitórias) | 56% | 9% | 9% | 3% | 16% | 15% |

**A leitura:** o placar decide a direção. A mesma jogada é reforçada numa história e apagada na outra. Na história de
verdade, em 60 desafios, recuar quando muito ferido cai de 95% para 15%, e ficar com o parceiro, de 90% para 16%: os jeitos
de se preservar e de proteger somem, e todos convergem para o mesmo jeito. É a convergência para uma política única que a
proposta quer evitar (seção 5), e acontece em dias de jogo, não em meses.

### D7: o sucessor contra o adulto superior (24 sementes, 60 desafios do 60 contra o 200)

| Contra | Vitórias | Briga (antes → 20 → 60) | Recuo ferido (antes → 20 → 60) |
|---|---|---|---|
| O adulto do 200 | 0% | 58% → 1% → 0% | 95% → 80% → 28% |
| O gêmeo do 60 | 56% | 58% → 49% → 46% | 95% → 19% → 12% |

**A leitura:** com 20 derrotas pelo gap de poder, o sucessor para de escolher ir para a briga (a rede fica quieta, e a
regra o manda para a briga mesmo assim). A soma das ligações de luta dele cai para −6,1. A lição errada que a proposta
temia (seção 6.1) acontece hoje, e rápido. A troca pela regra (a rede quieta vira avançar) esconde isso na luta, por isso a
contagem de decisões separa a escolha da rede do que valeu.

## 4. As etapas que faltam (proposta, para o dono decidir)

Tudo daqui para baixo muda o comportamento e passa pelo agente `bichinho-design` (a escada do reaproveitamento) antes de
entrar.

**Etapa 3, o aprendizado (o que o baseline pede primeiro):**
1. **O crédito por ação**, no lugar do resultado global: cada decisão ganha a nota local dela, como a proposta exemplifica
   (o golpe que pegou o alvo, a guarda que segurou dano, o recuo que salvou a vida, o cercar que virou poder). O lutador já
   tem esses números em cada passo (`petarena.brawl`: `hurt`, `shots`, os poderes); o rastro passa a guardar a nota por
   jogada, e a recompensa sai dela, com o resultado da luta como um peso pequeno. Isso ataca o D2 e o D7 juntos.
2. **O gap de poder**: a derrota para quem tem muito mais Poder dos itens ensina pouco ou nada (o D7).
3. **Teto de deriva e esquecimento**: a ligação aprendida volta devagar para o meio quando não é usada, e cada jogada fica
   com um piso, para nenhum jeito sumir (o recuo ferido e o parceiro do D2).
4. **A plasticidade pela fase**: o filhote aprende mais rápido e o idoso guarda mais (hoje a taxa é a mesma em todas, e a
   fase só pesa no Valente e no Dorminhoco).
5. **O temperamento que pesa**: hoje a fiação decide mais que os traços (D1). Ligar os traços às ligações de luta (o
   valente puxa a briga, o sensível o recuo, o carinhoso o parceiro), na escala da fiação.
6. **O ensino deliberado na luta**: o elogio e a bronca de uma jogada da reprise (a janela, o efeito e os limites que a
   proposta pede), pela página e pela API, no mesmo contrato.

**Etapa 4, os Momentos Formadores:** começar por um só, a sequência de derrotas relevantes na arena (a seção 7.1), com N
medido no baseline (o D7 sugere que as derrotas pelo gap não contem), o evento guardado com um id e resolvido uma vez só
(idempotente), o bichinho que descansa ou treina enquanto espera, e a escolha que muda o jeito de aprender (não um bônus de
força). Precisa de tabela própria (o evento, a escolha, quando), com a migração revisada pelo dono.

## 5. O que o dono decide

1. **As metas da etapa 2**: o quanto de convergência aceitar (por exemplo, nenhuma tendência abaixo de 5% depois de 60 lutas
   de verdade), o quanto o sucessor pode perder em 60 derrotas pelo gap, e quantos bichinhos devem se afastar do gêmeo
   neutro pelo temperamento (hoje 18%).
2. **A etapa 0**: se os Talentos v2 da proposta são a revisão dos talentos em andamento (a entrega 1 de 15/12) e o que
   conta como validar o crédito local por habilidade.
3. **A ordem da etapa 3**: o baseline sugere o crédito por ação e o gap primeiro, porque a deriva acontece em dias.

## 6. A régua da vida (19/12/2026, `scripts/bichinho_regua_vida.py`, 12 sementes, 30 desafios)

- **D3, o mesmo começo e respostas diferentes às derrotas seguidas (adultos):** "Não precisa provar nada" (o Desacreditado)
  muda as jogadas de um jeito que se repete: avança 45% contra 59% do gêmeo, guarda mais, e recua em todas as sementes.
  "Treinar e voltar diferente" avança um pouco mais (64%). "Vamos de novo" (o Resiliente) quase não muda as jogadas em 30
  desafios: o efeito dele é no aprendizado (desaprende menos depois de perder), e o eixo do adulto anda pouco.
- **D4, a mesma resposta em históricos diferentes (jovens):** "Vamos de novo" move a Coragem de +0,03 a +0,10 e a Emoção
  de −0,07 a −0,03, pela plasticidade e pela Emoção de cada um. O efeito no avançar, contra o próprio gêmeo, vai de −4% a
  +26%: a mesma escolha pesa diferente em cada um.
- **D6, a frequência de jogo:** com os limites do dia (5 desafios e 3 ensinos), quem joga 24 vezes por dia aprende o mesmo
  que quem joga 96; parado na arena (480 rodadas por dia), o casual aprende 90% do que o intenso aprende.
- **D8, a transferência:** a luta só mexe nas ligações de luta (85 de 85); o humor da defesa e o jeito nos chefões e na
  expedição não leem essas ligações.
- **D9, a mudança de build:** quem foi golpe e virou tanque termina perto do gêmeo que sempre foi tanque (avançar 56% contra
  58%, guardar 40% contra 35%). O recuar fica em 5% e o cercar em 0% nos dois (o cercar já é 0% antes das lutas, na sonda).
- **D12** (descartar e sortear de novo contra criar) depende da economia dos ovos e ficou de fora.
