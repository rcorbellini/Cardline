# Chamar amigos no chefão de mundo: a sugestão #18 (24/11/2026)

> **Atualização de 24/11/2026:** o dono decidiu a #18 contra a recomendação desta análise (os ecos). Valem a seção 14 (a
> decisão e o desenho fechado) e a medida de antes (seções 1 a 3, 8 e 11). As seções 6, 7, 9, 10 e 12 ficam como registro
> do que foi proposto e vencido: o eco, os 90 minutos, os 20 de energia e o "2 por dia" não entram.

## 1. O resumo

A sugestão: "Pode ter uma função 'chamar amigos' para quando estiver tendo um chefe de mundo, nós consigamos derrotá-lo com
os amigos que temos, pois hoje, por exemplo, apareceu um Ent Ancião, mas não tinha nenhum amigo para me ajudar, então eu
fiquei um tempão batendo sozinho sem causar dano algum."

A pessoa viu certo, e a medida acha três coisas embaixo do pedido:

1. **"Sem dano algum" é quase literal.** O dano não é zero (um bichinho de nível 14 bate 4,7 × 10⁴ por rodada), mas a vida do
   chefão de evento hoje é 1,2 × 10⁹⁴, e o time dele tira 10⁻⁸⁶% dela. A página diz "menos de 0,1% do dano" e, no cartão,
   "sozinho, o golpe machuca pouco": é muito mais do que pouco, e a pessoa não tem como saber disso. É um problema de **clareza**.
2. **A causa é a vida, não a falta de amigo.** A vida do chefão de evento é 40 rodadas do maior dano recente de quem jogou
   (`BOSS_ROUNDS` × o maior `peak` dos últimos 8 chefões). Um bichinho só (o #12, nível 236) define a vida para todos, e o
   segundo mais forte (nível 177) está 10⁵² vezes abaixo dele. Nem o #12, sozinho, derruba o Ent em 3 horas (91% da vida).
   O chefão só cai com o #12 e o time dele no lugar, e foi o que faltou no Ent de 23/11: ele não caiu.
3. **Chamar amigos resolve para quem tem laço com um forte, e só para esses.** Pelo desenho que o dono deu (os amigos do
   laço, que depois voltam sozinhos), 5 das 7 contas com bichinho de nível 10 ou mais derrubam o chefão em 90 minutos.
   As 2 mais novas (níveis 13 e 14) têm laço só com bichinhos médios, e não ganham nada.

**A recomendação:** a opção B, dentro do desenho do dono. O botão "Chamar amigos" no cartão do chefão de evento traz, como
**ecos**, os bichinhos de laço (cópias, sem tirar ninguém do lugar dele) por 90 minutos, e o cartão passa a dizer a verdade (a
parte A). Degrau 3 da escada: a defesa já põe amigos nos postos que sobram (`petdefense.team`), o laço já pesa no combo, e o
chamado do covil já tem o custo (20 de energia). Nada de recurso novo.

## 2. A sugestão e o problema por trás dela

- **O pedido:** poder derrotar o chefão de mundo quando não há amigo no lugar.
- **O problema:** a ajuda de hoje é a de quem **por acaso** está no mesmo lugar, acordado, na mesma janela de 3 horas. O
  chefão de evento aparece num lugar sorteado a cada 6 horas (`boss_at`), e quem joga pouco, ou tem os amigos em outro
  lugar, bate sozinho. O texto da página não conta que sozinho não adianta.
- **Fase:** o meio e o fim (o chefão de evento só cai com bichinhos do nível 66 para cima). **Sistema:** o chefão de evento
  (família dos chefões) e o social.
- **Classificação:** clareza (a página) mais mecânica (degrau 3). Não é defeito: o jogo faz o que o código diz.

## 3. O que existe hoje, com números

Medido em 24/11/2026, só lendo o banco (`mode=ro`), com `scripts/bichinho_chamar_amigos.py` (novo). Os bichinhos aparecem
pelo número.

**O chefão de evento (`petdefense`):** a cada 6 h, num lugar sorteado, por 3 h; as levas param e o time bate nele. O golpe e o
poder chegam a `SOLO_K` = 15% (o combo chega inteiro, e o combo pede dois postos). A vida é `max(25.000, 40 × o maior peak)`.
O prêmio, quando cai: moedas (60 + até 240 pela parte), um bolo, uma cápsula, uma pedra, fragmentos (3 + até 12) e o visual,
para **todo** bichinho que bateu, por pouco que seja.

**O uso:**

| O que | Número |
|---|---|
| Bichinhos ativos | 8, em 8 contas |
| Laços (do ponto de vista de cada ativo) com o amigo ainda ativo | 26: 2 Conhecidos, 4 Parceiros, 20 Inseparáveis; mais 10 com amigo que já saiu |
| Contas com ao menos um amigo ativo no laço | 7 de 8 (6 com um Inseparável) |
| Laços com amigo de outra conta | 26 de 26: o laço só nasce de combo com quem está no lugar |
| Laços com os moradores do rancho da própria conta | 0 (a defesa só soma quem é de outra conta) |
| Chefões de evento (50 vezes no ar, desde 16/11) | 39 com alguém batendo, 36 caíram, 3 foram embora (o Ent de 23/11, a Gruta da mesma manhã e o Vulcão, com 71% da vida) |
| Chefões com uma conta só batendo | 16 (15 caíram) |
| Contas que já bateram em um chefão de evento | 5 de 8 (as 2 mais novas nunca bateram) |
| Registros de quem bateu com menos de 0,0001% da vida | 4 de 73 |
| Prêmios de chefão de evento pagos | 68 em 12,5 dias, 5,4 por dia |

**O Ent de 23/11 (10h às 13h, o que a pessoa viveu):** duas contas bateram, com 10²² e 10⁴⁰ de dano, contra uma vida de
10⁷⁵,⁷ (fixada pelo maior dano dos 8 chefões de antes). Ele foi embora com 100% da vida.

**A luta de hoje, no Ent (a fase 1, sem a mecânica da semana, uma rodada de 100 s; a vida de um chefão novo hoje, 1,2 × 10⁹⁴):**

| Bichinho | Nível | Dano por rodada, sozinho | Vida tirada em 3 h | Rodadas até cair (cabem 108) |
|---|---|---|---|---|
| #12 | 236 | 1,0 × 10⁹² | 91% | 119 |
| #72 | 177 | 1,6 × 10³⁹ | 10⁻⁵¹% | 10⁵⁵ |
| #90 | 88 | 1,5 × 10²¹ | 10⁻⁶⁹% | 10⁷³ |
| #105 | 66 | 1,4 × 10³⁴ | 10⁻⁵⁶% | 10⁶⁰ |
| #114 | 21 | 2,3 × 10⁶ | 10⁻⁸⁴% | 10⁸⁸ |
| #112 | 14 | 4,7 × 10⁴ | 10⁻⁸⁶% | 10⁹⁰ |
| #113 | 13 | 2,2 × 10⁶ | 10⁻⁸⁴% | 10⁸⁸ |

O muro anda no logaritmo da força, então a distância é de uns 1.000 níveis de defesa entre o #12 e o #72 (os itens, que
chegam a 12 × o nível). Nenhuma ajuda de quem está abaixo do #12 tira a vida do chefão. A régua da vida (40 rodadas) é boa para
o #12 com amigos (cai em 36 a 43 rodadas, uns 65 minutos), e quase ninguém mais joga nessa régua.

**A economia do prêmio:** as moedas do chefão de lugar foram 1.560 em dois dias contra 2,2 milhões que entraram (nada). O que
pesa é a cápsula (2.000 moedas na máquina), a pedra e o bolo. As contas do topo têm 122, 62, 20 e 93 pedras paradas; as 3 mais
novas, 1, 0 e 3. Ou seja, o prêmio extra cairia nas contas que têm o estoque cheio, menos numa.

## 4. O que os jogos do gênero ensinam

- **O laço que paga em dano:** em Pokémon GO, quem luta o chefão de raid com um amigo ganha um bônus de dano pelo nível da
  amizade (3% a 10%), e a amizade sobe lutando junto ([Bulbapedia, Raid Battle](https://bulbapedia.bulbagarden.net/wiki/Raid);
  [Friends](https://bulbapedia.bulbagarden.net/wiki/Friends_(GO))). Aqui o laço já paga 15% por nível no combo. A raid
  remota, com o passe, leva quem está longe à luta, e o convidado remoto bate mais fraco que o presencial
  ([Niantic, raid remota](https://niantic.helpshift.com/hc/faq/2487-joining-raids-remotely)): é a ideia do eco, e a pista de
  que quem vem de longe pode custar algo a quem chama.
- **O chefão que ninguém derruba sozinho não pode ser um muro mudo:** no Hydra do Raid: Shadow Legends, o prêmio é por faixa
  de dano de cada um, e a queda dobra a recompensa ([Hellhades](https://hellhades.com/hydra-clan-boss-rewards/);
  [Plarium](https://plarium.com/forum/en/raid-shadow-legends/843_news/31090_update-highlights-5-00/)). Quem bate e o chefão
  sobrevive recebe algo pelo que fez. Aqui, quem bate e o chefão vai embora fica sem nada, e sem dizer por quê.

## 5. A escada

1. **Ajustar um número:** a vida do chefão de evento (40 rodadas do maior dano) é o que deixa o chefão fora de alcance de
   todos menos um. Mexer nela é rebaixar o chefão para o fraco (a trava "o jogo está fácil: não baratear"; o dono pediu a vida
   pela força de quem joga, em 16/11) e não resolve a pessoa sem amigo forte. **Não vale sozinho.** Só o texto do cartão e a
   página (a parte A) cabem aqui.
2. **Ligar o que existe:** o laço (`pet.BONDS`, `state["bonds"]`) já diz quem é amigo de quem, e `petdefense.team` já sabe pôr
   amigos nos três postos que sobram. Ligar os dois por um botão é o passo certo.
3. **Recontextualizar (onde parei):** a ajuda que hoje exige estar no mesmo lugar passa a vir por um chamado, com o mesmo
   time, os mesmos postos e a mesma conta do combo. A torção: o amigo vem como eco, sem sair do lugar dele. O custo e o limite
   do chamado vêm do covil (`petlair.ENERGY` = 20).
4. **Estender:** não usei.
5. **Criar:** não preciso. Sem recurso, loja, sorteio ou chefão novo.

## 6. As opções

| | A. Só dizer a verdade | B. Chamar os amigos do laço (recomendo) | C. Convocar os bichinhos de verdade |
|---|---|---|---|
| O que é | o cartão mostra o dano real e quanto falta, e diz quem do laço ajudaria | o botão traz os amigos do laço como ecos por 90 min, e o cartão diz a verdade | o bichinho do amigo sai do lugar dele e vem ao seu, e volta depois |
| Degrau | 1 e 3 | 3 | 5 (convite e aceite) |
| Quem vem | ninguém | até 3 ecos, pelo laço (Conhecidos em diante), os mais fortes primeiro | os mesmos, de verdade |
| O amigo | não sente nada | não sente nada (uma linha no diário dele) | para a defesa, a Arena ou a expedição por 90 min, e precisa aceitar |
| Quem derruba o Ent em 90 min | ninguém a mais | 5 de 7 (os 2 mais novos ficam de fora) | os mesmos 5 |
| Prêmio a mais por dia | 0 | até +7 com 1 chamado por dia (2,3 vezes o de hoje) e +14 com 2 (3,6 vezes), se todos chamarem | o mesmo |
| Risco | a pessoa entende e continua sozinha | o prêmio fácil para quem tem laço com o forte | quem é chamado perde (a trava "quem é desafiado nunca perde nada") |

**Por que B:** é a leitura do dono ("o botão se baseia na relação, eles voltam sozinhos") sem quebrar a trava social. C é o
sentido literal de "voltam para o lugar deles", mas tiraria o #12 da Arena, onde ele soma o placar do dia, e pede um aceite
(um sistema de convites). Com ecos, "voltar sozinho" é de graça: eles nunca saíram.

### A medida de B (o Ent, 1,2 × 10⁹⁴ de vida, 90 min = 54 rodadas)

| Bichinho | Amigos que vêm | Vida tirada em 90 min | Rodadas até cair |
|---|---|---|---|
| #12 (236) | #72, #105, #90 (os 3 Inseparáveis) | cai | 37,9 |
| #72 (177) | #12, #105, #90 | cai | 37,8 |
| #90 (88) | #12, #72, #105 | cai | 39,1 |
| #105 (66) | #12, #72, #90 | cai | 43,3 |
| #114 (21) | #12, #72, #105 | cai | 36,5 |
| #112 (14) | #72 (Parceiro), #114 (Conhecido) | 10⁻⁵¹% | nunca |
| #113 (13) | #105 | 10⁻⁵⁶% | nunca |

- **Até 3 amigos, laço 1 em diante:** 5 de 7 derrubam. **Só 1 amigo (o mais forte):** #12 e #72 derrubam; o #90 cai em 49
  rodadas (cabe nos 54); o #105 tira 53% e o #114, 80% (não caem). **Só laço 3, até 2:** 5 de 7, e o #112 fica sem amigo.
  Dois amigos bastam, e o terceiro dá margem.
- **Com 1 hora (36 rodadas), só 1 de 7 cai** (o #114, em 35,7; os outros, em 38 a 43). Por isso 90 minutos: metade da estada,
  54 rodadas, 1,25 a 1,5 vez a conta de 40 rodadas.
- **No Vulcão** (o outro extremo): o #12 sozinho cai em 105 rodadas (cabe nas 108), e com os amigos, 5 de 7 caem em 42 a 50.
- **Os moradores do rancho da própria conta no lugar dos amigos** (`luta --moradores`): 0 laços, e ajudam só o #12 (de 119 para 62
  rodadas). Nenhum cai em 90 minutos. Não servem.

**O que B não faz:** quem tem laço só com bichinhos médios (#112, #113) continua de fora. O laço é de quem esteve junto, e o
forte fica na Arena. A parte A conta isso a ele (quem do laço é forte e onde está), e a saída é entrar num lugar com um forte.

## 7. O desenho de B

- **Onde:** só no chefão de evento. O covil chamado tem a vida pelo grau e a Rainha das Doze foi calibrada com o time de
  verdade; com ecos, os dois perderiam a régua.
- **Quem vem:** os postos que sobram depois de quem está no lugar de verdade (`HELPERS` = 3). Os amigos são os do laço do
  bichinho (nível 1 em diante, `state["bonds"]`), ativos (`pet.LIVE`) e de contas que a pessoa pode ver (`feed.visible`, como
  hoje); o laço mais alto primeiro, depois o mais forte (a mesma ordem de `team`). O eco é o amigo como ele está (equipamento,
  elemento, forças, traços), acordado; o laço pesa no combo como hoje.
- **Quanto fica:** 90 minutos, ou até o chefão cair ou ir embora. **Volta sozinho:** o eco some, e não há o que restaurar.
- **O custo e o limite:** 20 de energia (`petlair.ENERGY`), 1 chamado por chefão e 2 por dia por conta. Se não cair, o chamado
  foi gasto (como no covil). A página mostra antes a estimativa ("seus amigos tirariam uns 100% da vida em 90 min") e não deixa
  gastar quando o time tira menos de 1%.
- **O que o eco não faz:** não aumenta o laço (só quem esteve lá de verdade o faz crescer); o dano do time com eco não entra no
  `peak` que define a vida dos próximos chefões (senão um time de ecos sobe a vida de todos por 2 dias).
- **O amigo:** uma linha no diário dele ("foi chamado para ajudar contra o Ent"), sem prêmio (não é torneira).
- **A conta do dano:** como hoje, cada conta grava o dano do time inteiro (a sugestão #13), então o eco dilui a parte de quem
  bateu de verdade (até 150 moedas e 8 fragmentos por chefão, medido). Recomendo fazer o #13 antes, ou o eco fica fora da conta
  das partes.

## 8. Os pontos sensíveis

| Ponto | O efeito |
|---|---|
| A economia | o prêmio do chefão (cápsula, pedra, bolo, fragmentos, visual) pode subir de 5,4 para até 12,4 por dia (1 chamado) ou 19,4 (2), se todos chamarem todo dia; as moedas são 1.560 em 2 dias (nada). O estoque de pedra é grande no topo e curto nas 3 mais novas, que ganham mais. Medir de novo em uma semana (`scripts/bichinho_chamar_amigos.py premio`) |
| A energia | não cria fonte: o chamado gasta 20 (um ralo). Sem auditoria das fontes |
| O começo, o meio e o fim | o chefão de evento é do meio e do fim; o começo não muda (as 3 mais novas só ganham com laço forte) |
| A progressão | não mexe na experiência, nos talentos nem nos itens |
| A defesa | os 3 postos livres do chefão de evento passam a ter ecos; a defesa normal (as levas) não muda |
| Os chefões | só o de evento muda; o covil e a Rainha ficam como estão |
| A arena | nada: o eco é só no chefão de evento (o laço pesa na arena só pelo pacto, que não muda) |
| As builds e as escolhas | o time de ecos é por laço e força, sem escolha: a build do amigo traz o elemento e a resposta do momento do chefão (o tanque, o golpe, o arcano); vale uma conferência com `bichinho_chefao_luta.py` na etapa 2 |
| O tempo trabalhando | não compete: o chamado é ativo (20 de energia, 1 clique) |
| A personalidade e o social | o eco leva o jeito do amigo (os traços entram na `fighter`); o social continua leve: o amigo não perde nada nem precisa aceitar |
| Quem já joga | nada a converter: o laço de cada um já existe |
| A complexidade | nenhuma peça nova: o botão liga o laço à ajuda da defesa, com o custo do covil |

## 9. O que muda para quem joga

- **A página fala a verdade:** "O seu time tira 0,0000…% da vida dele. Ele só cai com bichinhos fortes batendo juntos" e, se
  há amigo do laço que ajudaria, o botão.
- **O botão:** no cartão do chefão de evento, "Chamar amigos (20 de energia)", com a estimativa e o prazo. Os amigos chegam ao
  campo como cópias e saem depois de 90 minutos.
- **Quem tem laço só com bichinhos fracos:** a página diz que os amigos não bastam e o que fazer (ir ao lugar de um forte).

## 10. As etapas (cada uma num commit)

1. **A verdade no cartão:** `boss_view` devolve o dano real, quanto tiraria em 3 h e se alguém do laço ajudaria; o texto do
   cartão e o de "Você bateu…" mudam (o `app.js` fica para quem estiver nele; a parte visual vai ao `bichinho-arte`).
2. **O eco:** a rota do chamado, o estado do chamado (a hora de fim, o chefão), `petdefense.team` com os ecos, a trava de
   energia e de limite, o `peak` sem ecos, a assinatura da rodada com os ecos (para não reaproveitar a de antes). Testes em
   `tests/test_pet.py` (o chamado põe o amigo no posto, o laço pesa, o eco some no prazo, o amigo não muda, o limite vale).
3. **A tela:** o eco chegando e o selo no posto (o `bichinho-arte`: mostrar que o amigo veio de longe e some depois, e quanto
   falta de tempo, porque a cópia precisa parecer emprestada, não um bichinho a mais).
4. **O mapa e as decisões:** `docs/bichinho-mecanicas.md` (o chefão de evento, o social) e `docs/decisoes.md`. **Conferir em
   uma semana:** os chamados, os prêmios por dia e as quedas (a mesma régua).

## 11. Os riscos

- **O prêmio fácil:** quem tem laço com o forte ganha o prêmio do chefão por 20 de energia. Hoje já ganha, se estiver no
  lugar. O teto de 2 por dia e o custo seguram; se o prêmio sobrar, a dose é o prêmio, não o botão.
- **O chamado gasto sem cair:** a estimativa antes e o bloqueio abaixo de 1% evitam.
- **A dependência do #12:** quase tudo depende de um bichinho. Se ele morrer, o laço dele sai (3 laços de hoje já são de quem
  saiu) e o chamado perde a razão até outro forte aparecer. A vida pela força do mais forte é a raiz, e fica fora desta
  proposta (o dono pediu em 16/11).
- **O dano do eco na conta das partes:** o #13 resolve.

## 12. O que o dono decide, e a resposta para a caixa

1. **Ecos ou bichinhos de verdade?** Recomendo ecos (B): "voltam para o lugar deles" fica de graça, e ninguém perde nada.
2. **O prêmio de quem chama:** o mesmo de quem bateu (recomendo; até +7 a +14 por dia no pior caso) ou só moedas e fragmentos?
3. **O custo e o limite:** 20 de energia e 2 por dia (recomendo), 90 minutos de duração.
4. **Os 2 mais novos ficam de fora** (laço só com médios): aceito, com a página dizendo como chegar lá?
5. **O #13 antes do eco?** Recomendo.

**Rascunho, com B aprovado (342 caracteres):** "Você tinha razão: o Ent tinha uma vida enorme e o seu time tirava quase nada, e a
página só dizia "pouco". Vamos fazer, do nosso jeito: um botão para chamar os bichinhos amigos do seu laço, que ajudam por um
tempo e voltam sozinhos ao lugar deles, sem custo para eles. A página também vai mostrar quanto a sua luta rende. Obrigado
pela ideia!"

## 13. O que entrou no mapa

Só a régua nova, `scripts/bichinho_chamar_amigos.py` (`uso`, `luta`, `premio`), na seção 8 do mapa. A mecânica entra na tabela
da seção 3 e na família dos chefões no commit da etapa 2.

## 14. Decisão do dono e desenho fechado (24/11/2026)

### 14.1 A decisão, nas palavras dele

"O chamar os amigo, gosto de limite mas não de forma preguiçosa, se tem limite precisa de um item que vende na loja e com
limite de venda, e com custo gasta o item e vem os jogadores amigo reais, nada de eco; se o jogador quiser tirar ele tira
de lá, mas no fim do chefe eles voltam sozinho (caso o jogador já não tenha tirado de lá); os loot seguem iguais como se os
jogadores tivessem ido lá normal."

E, sobre a tela: "quem for usar precisa ter visão de quem é que vai vir, pra não gastar item e vir ninguém (isso não
deveria acontecer) ou gastar o item achando que viria vários e vir um fraco (isso só pode acontecer caso o jogador tiver
visão que é isso que acontece ao usar o item)."

**Sem bloqueio.** Nenhuma trava do mapa (seção 6) cai: a energia não é tocada (o custo é um item de moedas), nada vai à
pipeline, ninguém é desafiado (o chamado não é duelo), o jogo não barateia (o berrante é ralo de moedas). Há um ponto que
é do dono e não da análise: o amigo que está na Arena (14.5, decisão 1).

**O que muda em relação à seção 7:** sai o eco, sai a duração de 90 minutos, sai a energia, sai o "2 por dia por conta"
(vira o limite de venda do item). O amigo é o bichinho de verdade, vai ao lugar do chefão e fica até o chefão cair ou ir
embora. Com isso, o `peak`, o dano e o prêmio deixam de ser um problema do eco: o amigo chamado é um amigo que está lá.

### 14.2 A escada (onde parou)

1. **Ajustar um número:** não resolve (a vida do chefão é a raiz, e o dono não quer baratear).
2. **Ligar o que existe (parei aqui, quase tudo):** o chamado é só *mover o bichinho do amigo ao lugar do chefão* com a viagem
   que já existe (`pet._travel`: sai da defesa de lá, entra na de cá, de graça) e *deixar o resto como está*: `petdefense.team`
   já põe os bichinhos acordados de contas que se veem no mesmo lugar, a rodada de cada conta já grava o dano da conta dela
   (`_boss_hit`), `collect_boss` já paga quem bateu. O prêmio "igual ao de quem foi normalmente" é de graça: é o mesmo
   caminho, sem uma linha nova.
3. **Recontextualizar:** o item com limite de venda é o molde da pedra de proteção do ferreiro (`petshop.stone`: moedas, nível
   da barraca, limite por período) e do açaí (preço que dobra no dia). O custo e o limite saem do que a feira já faz.
4. **Estender / 5. Criar:** o que sobra de novo é só (a) o item, (b) o estado `called` no bichinho do amigo, (c) a prévia, (d)
   a volta sozinha. Nenhuma tabela, nenhum sorteio, nenhum chefão, nenhuma tela além do painel do chamado.

**O orçamento de complexidade:** entra um material da conta (`berrante`, uma chave de `pet_mats`, como a pedra: é o item que o
dono pediu; sem ele o limite seria "preguiçoso"). Sai: o plano de energia, os ecos e o `peak` especial que eu propunha. O
limite de venda reaproveita o contador do dia do ferreiro (`petshop.daily`). Pilar: o social leve (o laço paga em ajuda de
verdade) e o idle (o chamado é uma decisão ativa de 1 clique).

### 14.3 O item: o Berrante

| | |
|---|---|
| Nome | **Berrante** (o chamado do rancho: o corno que se toca para juntar a boiada; não é o apito, que é do Professor Apito) |
| Onde se vende | **Ferreiro (Mestre Bigorna), nível 1** da barraca: o bronze do berrante é dele. Todo mundo tem acesso (sem nível de barraca: o teto do bichinho trancaria as contas novas); se compra na Feira, com o bichinho lá, como tudo (`_at_market`) |
| Preço | **6.000 moedas o primeiro do dia, 12.000 o segundo** (dobra como o guaraná e o açaí) |
| Limite de venda | **2 por dia por conta** (o contador do dia do ferreiro, `petshop.daily(state, dia)["n"]["berrante"]`) e **no máximo 2 guardados** (`BERRANTE_HOLD`): sem estoque para juntar e soltar de uma vez |
| Onde fica | `pet_mats`, chave `berrante` (da conta, sobrevive à morte do bichinho; não é comida nem entra na sacola) |
| Serve para | chamar, num chefão de evento no ar, até 3 bichinhos de amigos de laço Parceiros ou mais; **um berrante por chamado, um chamado por chefão** |

**Por que global não:** um limite global (todo mundo disputando N berrantes por dia) cria corrida e deixa de fora quem joga
pouco; o limite por conta mede a mesma coisa (quantos chamados a conta faz) sem frustrar. O abuso entre contas (14.8) não é
segurado pelo limite: é segurado por já ser grátis hoje.

**A medida do preço** (24/11, `scripts/economia_bichinho.py` e `scripts/bichinho_fluxo.py --res moedas --contas`, 2 dias de
registro, 8 contas; o perfil é o do banco, e a conta 37, que vende comida em massa, é um caso fora da curva):

| Conta | Moedas hoje | Entra por dia | 1 berrante (6.000) em dias de renda | O 2º do dia (12.000) |
|---|---|---|---|---|
| 1 (nível 236) | 117.969 | 63.258 | 0,1 | 0,2 |
| 5 (66) | 275.659 | 41.964 | 0,1 | 0,3 |
| 37 (177) | 134.520 | 1.011.070 | 0,01 | 0,01 |
| 20 (88) | 86.927 | 5.818 | 1,0 | 2,1 |
| 70 (21) | 4.310 | 2.365 | 2,5 | 5,1 (não compra) |
| 68 (14) | 830 | 564 | 10,6 (não compra) | não compra |
| 69 (13) | 692 | 556 | 10,8 (não compra) | não compra |

- **O preço vem do prêmio:** o que dá para comprar na feira do prêmio do chefão é a cápsula (2.000 na máquina) e o bolo (6.000
  na quitanda, 4.200 na venda de volta), mais perto de 200 moedas: uns 6.400. A pedra (25.000 na barraca, 100% parada nas
  contas do topo: 122, 62, 20 e 93) e os fragmentos são a margem. 6.000 é o preço do que se vê; a margem só vem se o chefão
  cair, e é por isso que a prévia diz se ele cai.
- **O ralo:** no pior dia (7 contas, 2 chamados cada) saem 126.000 moedas contra 975.000 que saem hoje por dia (as barracas, a
  aposta e o baú): 13% a mais, e quase tudo de contas que já têm estoque. Não cria falta: as 3 contas mais novas (estoque de 692
  a 4.310) levam de 2 a 11 dias de renda por um berrante, e são justamente as que só têm amigos fracos (14.6).
- **Os prêmios por dia** (`scripts/bichinho_chamar_amigos.py premio`): hoje 5,4; com 1 chamado por dia por conta, até 12,4; com 2,
  até 19,4, se todas as 7 contas chamassem todo dia. O teto estrutural é 4 chefões por dia, e um chefão cai uma vez: um chamado
  traz o grupo todo para o mesmo prêmio. Medir de novo em 7 dias.

### 14.4 O estado: onde fica o "chamado" (sem mudar o esquema)

**O `SCHEMA_VERSION` fica em 65, sem migração.** O estado do bichinho já é JSON (`pets.state`); as chaves novas são lidas com
`.get` (o bichinho de antes não tem nenhuma). A busca de quem está chamado usa `json_extract`, como a da Arena
(`arena_post`), numa tabela de poucas linhas.

No bichinho do **amigo chamado** (`state["called"]`):

```
{"by": <user_id de quem chamou>, "by_handle": "@fulano", "slot": <chefão>, "place": "bosque",
 "from": "praca", "at": <ts>, "until": <ts do fim do chefão>}
```

No bichinho **de quem chamou** (`state["call"]`): `{"slot": N, "at": ts, "pets": [ids], "paid": 6000}` (o limite de um chamado
por chefão e o "quem eu chamei" do painel). No bichinho do amigo que se tirou: `state["called_off"] = slot` (não é
chamado de novo neste chefão). O berrante e o contador do dia: `pet_mats["berrante"]` e `state["shop"]["n"]["berrante"]`.

**Quem pode chamar quem** (a função única `petdefense.callables`, usada pela prévia e pelo chamado; a mesma ordem do time):

| Regra | Por quê |
|---|---|
| quem chama: o ativo, acordado, **no lugar do chefão**, e ainda sem chamado neste chefão | o amigo não vai ao lugar vazio; o botão "Ir para o Bosque" aparece (ir não gasta energia) |
| o chefão é o de evento, vivo (o covil e a Rainha já têm o chamado deles) | escopo do pedido ("chefe de mundo") |
| o amigo: **laço Parceiros ou mais** (12 combos, `bond_level >= 2`) | medido: Conhecidos (laço 1) não acrescenta nenhum time que derrube (as 5 de 7 contas são as mesmas com 1+ ou 2+; só 2 laços vivos de nível 1); o laço 2 é uma prova melhor de amizade |
| as duas contas se veem (`feed.visible` nos dois sentidos) | senão o amigo não faria combo com quem chamou, e o prêmio dele seria só o golpe (15%); o laço já nasceu de ver |
| o amigo é o ativo (`pet.LIVE`), vivo, **acordado**, sem expedição, com o lugar aberto (`locked_for`), que **não está lá** e que **não se tirou deste chefão** | quem não pode lutar não é chamado; quem já está lá já ajuda sem berrante |
| o amigo luta de verdade (`fighter(...)["dmg"] > 0`: saudável) | doente não luta (`HEALTH_BANDS`) |
| ordem: laço mais alto, depois `dmg × rate`, depois o número | a de `team`, com o laço no lugar de "quem eu sigo" |
| quantos: **até 3** (`HELPERS`); quem chama marca de 1 a 3 | os postos livres do time; as escolhas são dela |

`petdefense.team` muda uma linha: os bichinhos com `called.by == quem joga` e o mesmo `slot` vão antes dos outros ajudantes.
Assim o chamado nunca perde o posto para um fraco que já estava lá.

### 14.5 O que o amigo vê, como tira o bichinho, e o que ele larga

**Ao ser chamado**, a conta do amigo recebe um aviso no sino (`notify.add`, kind `pet`, vai ao celular como os outros): "@fulano
chamou {Bichinho} para o {Chefão}, {no Bosque}. Ele fica até o chefão cair ou ir embora (às 13:00) e volta sozinho para
{a Praça}. O prêmio é o de quem foi sozinho." O link abre o Bichinho, onde o ativo mostra a faixa **"Chamado por @fulano:
volta às 13:00. [Tirar de lá]"** e, no diário, a linha da chegada. **Não há consentimento antes**: é a escolha do dono (gosta
do limite, e quem é chamado sai quando quiser). O que segura o excesso é: laço 2+, o berrante, um chamado por chefão, e
**no máximo uma vez por chefão por amigo** (depois de "Tirar de lá", ele não é chamado de novo neste chefão): são 4 chamados
possíveis por dia para o amigo, só dos amigos de laço.

**Tirar de lá** é a ação `voltar_chamado` do `pet.act` (não é rota nova: `POST /api/pet/act`). Não passa pelo "ir" comum, de
propósito: o "ir" tem o teimoso que empaca (25%) e fica depois da trava do sono, e o dono pediu que o jogador *tire quando
quiser*. Ela fica antes dessas travas (como o `acordar`): leva o bichinho de volta ao `from` (`_travel`, que acerta a defesa
dos dois lugares), apaga `called`, grava `called_off`, e escreve a linha no diário dele e no de quem chamou. Texto: "{Bichinho}
voltou para {a Praça}. Neste chefão ele não é chamado de novo."

**Se o amigo foi embora em seguida, o berrante volta:** se o último chamado sai antes da primeira rodada de defesa (100 s,
`LEVEL_TIME`), o berrante é devolvido a quem chamou (`petgear.give(..., "berrante", 1, "chamado_devolvido")`, uma vez) e a
linha do diário diz isso. Depois da primeira rodada, o amigo contribuiu e o berrante fica gasto. Isso fecha "gastar o item e
não vir ninguém" também para o caso do amigo que se tira na hora, e a prévia avisa dessa regra.

**O que o bichinho chamado fazia, e como se resolve cada caso** (a prévia mostra isso por amigo, na linha "O que ele larga"):

| O que ele fazia | O que acontece | Perde algo? |
|---|---|---|
| defendia um lugar (o caso comum) | `_travel` fecha a defesa de lá até agora (`petdefense.leave`: tudo o que rendeu fica pago) e a de lá só volta a contar na chegada (`arrive`); o nível e o recorde ficam | só as rodadas de lá enquanto está fora (no máximo as 3 h do chefão; medido: a defesa inteira de 8 contas rendeu 87.000 moedas em 2 dias, 3% da entrada), pagas pelo prêmio do chefão. Na chegada, as levas do lugar do chefão param e ele só bate no chefão. Quem defendia junto com ele lá segue com os que sobram: nada é perdido, só anda mais devagar, e ninguém fica "sem proteção" (a defesa não é atacada quando ninguém olha) |
| estava no muro, parado no recorde | o mesmo: o saque de segurar (3,5 itens por dia, medido) pausa | ~0,4 item por 3 h |
| estava **na Arena** (o ativo, com o lugar `arena`) | **decisão 1 do dono**. Chamável: a prévia diz "larga a Arena: deixa de lutar uns 60 ciclos (3 h), ~3,6 pontos da liga e a corrida do título do dia" e volta para a Arena sozinho (`from = arena`) | sim, o tempo: ~110 moedas e 5 de pó em pontos (`pet.ARENA_PAY`), e o risco do título. Hoje o #12 e o #90 estão lá |
| o **morador** na Arena ou no rancho | **não é chamado** (só o ativo) | não |
| estava dormindo (ou acorda no meio) | dormindo **não é chamável** (a prévia diz "dorme até as 14:20"); se dorme *depois* de chegar, fica lá dormindo e volta no fim | não |
| estava doente, morto, em expedição legada | não é chamável (a prévia diz o motivo); se morre lá, o `_bury` normal vale e `called` some com ele | não |
| já estava no lugar do chefão | não precisa de berrante: já ajuda (a prévia o mostra em "já está lá") | não |
| luta em curso | não existe luta em curso no ativo fora da Arena (o duelo é um ciclo de 3 min da Arena, que ele larga no ciclo seguinte: `arena_people` lê o lugar) | não |

**O retorno automático** (`pet._call_home`, na mesma conta de onde a defesa anda, antes do `petdefense.advance`: na varredura
de 10 min (`pet.sweep`) e na abertura da página (`pet.view`, linha ~2987)): se `called` existe e o chefão caiu (`pet_bosses.done`)
ou passou do `until`, o bichinho volta ao `from` por `_travel` e `called` some, com a linha "{Bichinho} voltou para {a
Praça}: o {Chefão} caiu/foi embora". A volta *conta as rodadas até agora antes de sair* (`leave` chama `advance`): o dano de
antes da queda entra no prêmio, mesmo que a conta chegue depois (a regra que `_boss_hit` já tem). Em até 10 min depois do fim
ele ainda defende o lugar do chefão (rende o que esse lugar rende), até a varredura.

**Os casos de borda:**

| Caso | Resolução |
|---|---|
| o chefão vai embora sem cair | a volta vale igual (passou do `until`); o prêmio é o de quem foi sozinho: nenhum, só a linha "foi embora com N% da vida" que já existe |
| o amigo dormiu lá | continua lá dormindo e volta no fim; a prévia não prevê (é escolha dele) |
| o amigo morreu lá | `_bury` como sempre; `called` sai com o estado; o prêmio, se bateu antes da queda, vai para a conta dele |
| o amigo tinha a expedição de antes (legado do ativo) | não é chamável |
| o amigo trocou de ativo ou soltou o chamado (`swap`, `release`, `retire`, fusão) | quem sai do ativo limpa `called`; na troca para a reserva o lugar volta ao `from`, em silêncio, sem defesa |
| o amigo foi para outro lugar por conta dele (um treino, o "ir", a autonomia) | `_travel` limpa `called` (sem `called_off`): ele está onde decidiu, e ninguém o puxa de volta |
| o amigo foi tirado e a quem chamou sobrou ninguém | o chamado fica gasto (saiu depois da 1ª rodada) ou volta (antes dela) |
| quem chamou apagou a conta, morreu ou saiu | o amigo fica até o fim do chefão (o chamado é do chefão, não de quem chamou) e volta; `by_handle` é só texto |
| a conta do amigo foi apagada | `pet.forget` apaga o bichinho; nada a restaurar; quem chamou já pagou (o preview não prevê isso) |
| o servidor reiniciou no meio | tudo está no banco; o `_call_home` é idempotente e a próxima varredura (10 min) devolve quem passou do fim. Sem relógio na memória |
| dois chamam o mesmo amigo | o segundo vê "já está lá" (ele já ajuda): um berrante só |
| o chefão de evento de outro lugar começa | o `until` é o fim *deste* chefão; os eventos duram 3 h a cada 6 h, nunca se sobrepõem |

### 14.6 A prévia (o requisito de ver antes de gastar)

**A rota é só leitura:** `GET /api/pet/chamado` (sem parâmetros, para o chefão de evento do lugar do bichinho ativo). Ela
chama a *mesma* `petdefense.callables` e a *mesma* conta do time que o chamado e a rodada usam: o que se vê é o que vem, na
mesma ordem. Devolve:

```
{"boss": {"label", "place", "ends_at", "hp_pct": <% de vida que sobra>, "time_left_min", "rounds_left"},
 "cost": {"item": "berrante", "have": n, "price_today": 6000, "sold_left_today": n, "hold_max": 2, "can_pay": bool,
          "buy_hint": "Ferreiro, na Feira"},
 "friends": [{"pet", "name", "handle", "level", "element", "element2", "bond": {"level", "label", "combos"},
              "doing": "defende a Gruta (recorde 1.268)" | "está na Arena" | ...,
              "leaves": "para a defesa da Gruta até 13:00; volta sozinho",
              "help": {"pct_of_remaining": <% da vida que ele sozinho tiraria até o fim>, "verdict": "forte|ajuda|pouco|nada"},
              "can": bool, "why_not": "dorme até 14:20" | "não te vê" | "já está lá" | "se tirou deste chefão" | "doente" | ...,
              "comes": bool}],             # só os `can` e dentro do limite de 3 (os marcados por padrão)
 "team": {"without": {"pct_of_remaining", "falls": bool, "rounds_needed"},
          "with":    {"pct_of_remaining", "falls": bool, "rounds_needed"}, "verdict": "derruba|ajuda|pouco|nada"},
 "can_call": bool, "why_not": [...], "refund_rule": "o berrante volta se todos saírem antes da 1ª rodada (100 s)"}
```

**As contas da prévia:** a vida que sobra do chefão agora (`boss_life`), o tempo até o fim dele (`ends_at`, e a queda se vier
antes), e o dano de cada conta como a rodada faz: para quem chama e para cada amigo marcado, o time dessa conta (`team`, com os
outros presentes) somado rodada a rodada, porque hoje cada conta grava o dano do time dela (a #13), e é assim que a vida cai de
verdade. A prévia não supõe um mundo mais justo do que o que acontece: se a #13 mudar a regra, a prévia muda junto, porque
lê a mesma função. Os dois cálculos (sem os amigos e com eles) usam as rodadas que cabem até o fim do chefão.

**O "forte, ajuda, pouco, nada"** (a parte 4 do pedido; pela fração da vida que sobra, no tempo que resta):

| Veredito | A fração | O que a tela diz |
|---|---|---|
| derruba (do time) | o time com eles cai antes do fim | "Com eles, o Ent cai em uns 70 minutos (você sozinho: nunca)" |
| forte (de um amigo) | tira 20% ou mais da vida que sobra | "tira 91% da vida dele sozinho" |
| ajuda | de 1% a 20% | "tira uns 6%: ajuda, mas não derruba" |
| pouco | de 0,01% a 1% | "tira menos de 1%: quase nada" |
| nada | abaixo de 0,01% | "não muda nada: o golpe dele é 10⁵⁵ vezes menor que a vida do chefão" (a regra do dono: a pessoa vê, e decide) |

Hoje, medido: com #12, #72, #105 e #90 (todos laço 3 entre si), 5 dos 7 ativos derrubam o Ent (cai em 36 a 43 rodadas de 108);
as 2 mais novas (#112, #113) só têm amigos "nada" (9 × 10⁻⁵²% e 2 × 10⁻⁵⁶%): a prévia diz isso, e o botão pede o "entendi" (14.7).

### 14.7 O botão, a recusa e a confirmação (garantir que o item não se perde)

**O botão "Chamar amigos (1 berrante)" do cartão do chefão de evento:**

| Situação | O botão | O texto |
|---|---|---|
| nenhum amigo chamável | **desabilitado** | "Nenhum amigo seu pode vir agora" + a lista com o motivo de cada um (a lista é a própria prévia) |
| sem berrante | desabilitado | "Você não tem berrante. O Ferreiro vende (6.000 moedas, 2 por dia)." |
| o bichinho não está no lugar | "Ir para o Bosque" | "O chamado é no lugar do chefão. Ir não gasta energia." |
| time "derruba" ou "ajuda" | habilitado | a lista e o veredito |
| time "pouco" ou "nada" | habilitado **só depois de um "entendi: eles não derrubam"** marcado | a lista, em vermelho, com o número |

**A garantia (item nunca gasto com zero chamáveis, e só se pelo menos um vier):**

1. A rota que gasta é `POST /api/pet/chamado` com `{"slot": N, "pets": [ids marcados], "ver": "<hash da prévia>", "entendi": bool}`.
   Ela **recalcula `callables` na hora**. Se não há nenhum marcado que ainda possa vir, recusa (409) **antes de tocar no berrante**.
2. É **tudo ou nada, numa transação** (`with con:`): tira o berrante (`petgear.take`, que não gasta sem saldo), move cada amigo marcado
   (`UPDATE pets SET state=? WHERE id=? AND state=?`, como o `sweep`: se o amigo mexeu no bichinho agora, a gravação não pega) e
   grava os dois estados e os avisos. Se qualquer passo falha, a transação desfaz tudo, o berrante inclusive. O número de amigos
   que vieram é o dos marcados: nunca zero, porque 1 é o mínimo para começar.
3. **O que acontece se entre a prévia e a confirmação alguém sumir ou for tirado** (a escolha, a mais simples e a mais justa):
   **o servidor recusa o chamado inteiro (409), não gasta nada e devolve a prévia nova**, e a pessoa confirma de novo vendo a lista
   atual. O motivo: um chamado parcial (cobrar o berrante e trazer 1 de 3) é exatamente "achei que vinham vários e veio um fraco"
   sem a pessoa ter visto; e devolver o berrante pelos que faltaram pediria uma conta de reembolso por amigo, mais regras e mais
   testes. Com "tudo ou nada" a promessa é uma só: **vem exatamente a lista que você viu**. O mesmo vale se o veredito do time
   mudou de classe (por exemplo, o chefão perdeu muita vida e agora "ajuda" virou "derruba", ou o tempo acabou): o `ver` não
   bate, 409, a prévia nova, a confirmação de novo. Quem aparecer *depois* da prévia (um amigo que acordou) não entra sem ser visto.
4. Depois de chamar, o amigo pode se tirar (14.5): o berrante volta se isso acontecer antes da 1ª rodada, e a prévia avisa.

### 14.8 O dano e o prêmio (e a #13)

- **Cada conta grava o SEU dano, do jeito de hoje**, porque o amigo chamado é um bichinho que está lá: a conta dele roda `advance`
  (na varredura de 10 min, ou quando o dono abre a página), monta o time dele e grava em `pet_boss_hits` da conta dele. Quem chamou
  não grava nada pelo amigo. **Sem dano duplicado e sem prêmio de graça por causa do chamado:** não há uma segunda gravação; o que
  existe é a conta de sempre.
- **O prêmio é o do caminho normal** (`collect_boss`): moedas pela parte, +60 de experiência, o bolo, a cápsula, a pedra, os
  fragmentos pela parte e o visual, para quem bateu, paga na varredura 20 min depois da queda (`BOSS_SETTLE`), mesmo que o amigo
  não abra o jogo. Nem a mais nem a menos que quem foi sozinho: o que o amigo ganha é o que ganharia se tivesse ido.
- **Depende da #13?** Não para funcionar nem para ser justo com a regra do dono. A #13 é um defeito que já existe com amigos
  presentes: cada conta grava o dano do time dela (as partes saem iguais; o chefão sente o time uma vez por conta). O chamado
  *leva mais gente ao mesmo lugar*, então usa mais essa regra: com 4 contas, a vida cai por volta de 3 a 4 vezes o time. Isso
  encurta a queda e deixa o chefão mais fácil quando se chama. A prévia usa a conta real (14.6), então não promete o que não
  acontece. **Recomendo fazer a #13 (a parte A) antes**, para que quem chamou um amigo fraco não o veja levar a mesma parte
  variável que o forte (até 150 moedas e 8 fragmentos, medido), mas não bloqueia.
- **O `peak` e a vida dos próximos chefões:** como o amigo é real, o dano dele entra no `peak` como o de qualquer presente. O time
  chamado pode subir o `peak` (o pico de uma conta num chefão sobe a vida dos próximos 8): hoje o `peak` já vem do #12. Medir de
  novo em 7 dias (se o `hp_max` dos chefões subiu depois de um chamado).

### 14.9 O abuso

| O abuso | O que segura |
|---|---|
| contas que combinam para farmar o prêmio (uma compra o berrante e chama as outras) | **nada que o chamado acrescente**: hoje qualquer conta já manda o bichinho ao lugar do chefão de graça (a viagem não gasta energia) e leva o prêmio igual. O berrante não abre uma torneira nova de prêmio; abre o chefão a quem não tem amigo no lugar. O limite de venda mede o ralo de moedas, não o prêmio |
| puxar o amigo toda hora | o laço 2+ (12 combos, a prova de quem esteve junto), uma vez por chefão por amigo, o "Tirar de lá" sem teimoso, e o berrante a 6.000 e 12.000 (2 por dia) |
| chamar um bichinho que está parado para ele "ganhar de graça" | ele ganha o que ganharia indo sozinho, e o berrante é de quem chama: é o que o dono quis |
| juntar berrantes e soltar tudo num chefão bom | o teto de 2 guardados e 1 chamado por chefão |
| chamar e tirar o amigo para ele perder a 1ª rodada | o berrante volta antes da 1ª rodada (14.5); depois dela, o amigo contribuiu |
| o berrante para vender (ele não se vende de volta) | a quitanda só compra comida; o berrante não é comida e não tem preço de venda |
| trocar de bichinho para zerar o contador do dia | o contador é do estado do bichinho (como a aposta e a encomenda, mesma folga); a troca custa o bichinho. Se aparecer, a dose é mover o contador para a conta |

### 14.10 Os pontos sensíveis (a seção 2 do README, uma linha cada)

- **A economia:** ralo de 6.000 e 12.000 moedas (até 13% do que sai por dia); os prêmios sobem de 5,4 para até 12,4 a 19,4 por dia no
  pior caso; as moedas do chefão são 1.560 em 2 dias (nada). Medir de novo em 7 dias com `bichinho_chamar_amigos.py premio` e `bichinho_fluxo.py`.
- **A energia:** não se aplica; o berrante não dá nem poupa energia (sem auditoria das fontes).
- **O começo, o meio e o fim:** é do meio e do fim (o chefão de evento só cai do nível 66 em diante); o começo (as 2 contas mais novas) só
  ganha se tiver amigo forte, e a prévia diz o que ganha antes do gasto.
- **A progressão:** não mexe na experiência, nos talentos nem no item.
- **A defesa:** o amigo chamado larga a defesa do lugar dele por até 3 h (a prévia conta); a defesa do lugar do chefão não muda.
- **Os chefões:** só o de evento; o covil e a Rainha ficam. A vida cai mais rápido quando o grupo chama (a #13 conta), e o `peak` pode subir.
- **A arena:** só se o amigo está lá (decisão 1); o placar e a liga não mudam de regra.
- **As builds:** o time é por laço e força, mas **quem chama escolhe de 1 a 3 pela prévia**, que traz o elemento e a build; o tanque, o
  golpe ou o arcano de cada um decidem o momento do chefão (rodar `bichinho_chefao_luta.py` com o time real na etapa 2).
- **O tempo trabalhando:** o idle perde 1 a 3 h do amigo e ganha o prêmio; é uma decisão ativa de quem chama.
- **A personalidade e o social:** o amigo vem com o jeito dele; a autonomia dele pode tirá-lo de lá (14.5); social leve: o aviso, a saída
  quando quiser e uma vez por chefão. Quem é desafiado (duelo) nunca perde nada: o chamado não é duelo.
- **Quem já joga:** sem conversão (o estado novo é opcional, o laço de cada um já existe).
- **A complexidade:** entra o berrante (uma chave de `pet_mats`, a prévia e o estado `called`); sai o plano dos ecos.

### 14.11 As etapas (cada uma num commit, só quando o dono mandar implementar)

1. **A régua e a verdade no cartão:** o `scripts/bichinho_chamar_amigos.py` ganha `previa` (a lista do 14.6 com o time real, sem eco) e
   `preco` (a tabela do 14.3 com a renda por dia de cada conta); `petdefense.boss_view` passa a dar o dano real, quanto o time tira do
   que sobra até o fim e se algum amigo de laço ajudaria (o texto do cartão e o de "Você bateu…" mudam; a parte visual vai à arte). Sem
   regra nova.
2. **O berrante e a feira:** `petgear.MATS` ganha `berrante`; `petshop.berrante` (o preço que dobra, o limite de 2 por dia e de 2
   guardados), a ação `berrante` no `pet.act` (na Feira), a linha no painel do ferreiro (`smith_more`) e o texto de `UNLOCKS`.
3. **A prévia e o chamado:** `petdefense.callables`, `GET /api/pet/chamado`, `POST /api/pet/chamado` (tudo ou nada, 409 com a prévia
   nova), o estado `called` / `call`, a linha no `team`, o aviso no sino, os dois diários.
4. **A volta:** `pet._call_home` (na varredura e no `view`), a ação `voltar_chamado` (o "Tirar de lá", com o berrante devolvido antes da
   1ª rodada, `called_off`), a limpeza em `swap`, `release`, `retire`, fusão, `_travel` e na morte.
5. **A tela:** o painel do chamado, a faixa "Chamado por…" e o botão (o `bichinho-arte`, abaixo).
6. **O mapa e as decisões:** `docs/bichinho-mecanicas.md` (o chefão de evento, a feira, o social, a seção 6 e as lacunas), `docs/decisoes.md` e o
   registro desta pasta. **Conferir em 7 dias:** os chamados por dia, os berrantes vendidos, as quedas, os amigos que se tiraram, o `hp_max`
   dos chefões (o `peak`) e o prêmio por dia.

### 14.12 A arte que se pede ao `bichinho-arte`

- O **ícone do Berrante** (item da feira, no painel do ferreiro e na mochila) e a lore de Mestre Bigorna, que ainda não tem arquivo em
  `docs/bichinho-lore/personagens/` (o berrante vem da forja dele; o Professor Apito tem o apito, e os dois não se confundem).
- A **tela da prévia**: a lista dos amigos (retrato, nome, nível, elemento, laço, o que faz hoje, o que larga) com o veredito em cores que
  não dependam só da cor (forte, ajuda, pouco, nada), o total do time sem e com eles, o custo, e o botão em seus estados (desabilitado
  com o motivo, "entendi", habilitado).
- O **efeito de chegada**: o amigo chegando de longe ao posto, e o selo no posto que mostra "chamado, volta às 13:00" (a cópia não
  existe mais: é o bichinho dele, mas ele não é do lugar), e a faixa "Chamado por @fulano [Tirar de lá]" no ativo.
- A **volta**: a saída do lugar do chefão quando o chefão cai ou vai embora.

### 14.13 Os testes (em `tests/test_pet.py`, o comportamento)

- o berrante: preço dobra, limite de 2 por dia, no máximo 2 guardados, só na Feira, sem moedas não compra; sobrevive à morte do bichinho;
- `callables`: só laço 2+, só quem se vê nos dois sentidos, não lista dormindo, doente, expedição, lugar fechado, já lá, quem se tirou;
  a ordem é a do `team`; nunca mais de 3;
- a prévia não escreve nada no banco (uma foto do banco antes e depois, igual) e tem a mesma lista e a mesma ordem que o chamado traz;
- **zero chamáveis:** o `POST` recusa e o saldo do berrante não muda; sem berrante, recusa sem mexer em ninguém;
- **tudo ou nada:** se um dos marcados foi tirado entre a prévia e o `POST`, 409, o berrante intacto e ninguém se mexeu; se o `ver` não
  bate, o mesmo; uma falha no meio desfaz o berrante;
- o chamado move os bichinhos reais (lugar, `called`, `call`, a defesa de antes paga), avisa o amigo, e o time de quem chamou os traz nos
  primeiros postos;
- cada conta grava o próprio dano e o prêmio é o mesmo de quem foi sozinho (comparar com um bichinho que foi por conta própria);
- a volta: o chefão cai, e o amigo volta ao `from` (inclusive `arena`) na varredura; o chefão que vai embora, o mesmo; reiniciar (reabrir a
  conexão) no meio e voltar; a volta idempotente; o dano de antes da queda entra no prêmio mesmo com a conta chegando depois;
- "Tirar de lá": funciona com o teimoso (o `ir` empacaria) e com o bichinho dormindo; grava `called_off`; não pode ser chamado de novo
  neste chefão; o berrante volta se saiu antes da 1ª rodada e não volta depois;
- as bordas: morte, troca de ativo, o amigo que foi treinar (`called` limpo), conta apagada de quem chamou (o amigo volta no fim), o
  amigo já no lugar, dois chamando o mesmo;
- `SCHEMA_VERSION` não muda e um bichinho sem `called` abre como antes.

### 14.14 Os riscos

- **O #12 na Arena:** é o único que derruba o Ent hoje. Sem a decisão 1, a prévia diz "nada" a quase todos.
- **O amigo que dorme ou se tira:** o chamado fica gasto se ele contribuiu uma rodada e saiu; a prévia avisa que isso é possível.
- **A vida cai rápido com o grupo (a #13):** o chefão fica mais fácil quando se chama. Recomendo a #13 antes.
- **O `peak` sobe:** a vida dos próximos chefões acompanha o grupo chamado; conferir em 7 dias.
- **A autonomia do amigo:** o bichinho com a personalidade que age sozinho pode sair do chefão antes do fim (então o `called` some); entra na
  prévia como "ele pode sair sozinho" só se a medida mostrar que acontece.

### 14.15 O que o dono decide (no máximo três) e o rascunho da resposta

1. **O amigo na Arena é chamável?** Recomendo **sim, com o custo à vista** na prévia (larga a Arena por até 3 h: uns 3,6 pontos de liga e o
   risco do título do dia) e a volta para a Arena sozinha. Sem isso, o #12 (o único que derruba o Ent hoje) e o #90 ficam fora e o chamado
   não ajuda ninguém. A alternativa (não chamável) não perde nada e deixa o chamado sem uso com o ranking de hoje.
2. **Os valores:** 6.000 moedas o primeiro e 12.000 o segundo do dia, 2 por dia por conta, 2 guardados (recomendo; o número é só dose, e
   decido com a medida de 7 dias se o dono não quiser opinar).
3. **A #13 antes?** Recomendo **sim** (a parte de cada um), para que o amigo fraco chamado não leve a mesma parte variável que o forte.

**Rascunho da resposta (406 caracteres):** "Você tinha razão: o Ent tinha uma vida enorme e o seu time tirava quase nada. Vamos fazer,
do nosso jeito: o Ferreiro vai vender o Berrante (limite por dia). Antes de usar, você vê quem vem (os amigos do laço, de verdade, com
quanto cada um ajuda). Eles ficam até o chefão cair ou ir embora e voltam sozinhos; o prêmio é o de quem foi sozinho, e quem é
chamado pode sair quando quiser. Obrigado pela ideia!"


## 15. As alterações do dono e o que foi feito (24/11/2026)

**Valem sobre a seção 14** (o resto da 14 segue):

1. **Não é chamável quem está na Arena nem em expedição**, e nem quem está lutando num chefão (o de evento, o chamado do covil
   ou já chamado por outro). Só os bichinhos em **defesa normal**, parados num lugar. Isso substitui a recomendação da 14.5 e
   a decisão 1 da 14.15: a prévia mostra o motivo ("está na Arena", "está em expedição", "está em outro chefão") e **não custa
   pontos de liga**. A volta é só a defesa do lugar de antes: nunca "volta para a Arena".
2. **O Berrante não tem máximo guardado** (sai o `BERRANTE_HOLD`); o limite de venda é 2 por dia por conta. O primeiro do dia
   custa **4.500** (não 6.000); o segundo, **12.000**. Medida (`bichinho_chamar_amigos.py preco`, 2 dias): no pior dia, as 7 contas
   que jogam gastam 115.500 moedas, 12% das 975.000 que saem por dia (eram 13% com 6.000); as três contas mais novas levam de
   2 a 11 dias de renda.
3. Seguem: só os bichinhos reais dos amigos de laço (Parceiros ou mais, até 3), o `voltar_chamado` a qualquer hora, a volta no
   fim do chefão (`petcall.home`, na varredura e ao abrir a página), o prêmio e o dano por conta, a prévia só de leitura, o
   tudo ou nada com 409, o "entendi" e o sino e o diário. **O esquema não muda** (65).

**Onde ficou no código:** `petshop.berrante`, `petcall` (prévia, chamado, volta, "Tirar de lá"), `petdefense.team` (os
chamados nos primeiros postos), `petdefense.forecast` e `boss_felt` (a conta da prévia, a mesma da rodada), as rotas
`/api/pet/chamado`, a ação `voltar_chamado`, `tests/test_petcall.py`, e a tela no cartão do evento (`petCallOpen`).

**Desvios do desenho (e porquê):**

- A prévia aceita `?pets=1,2` (os marcados): sem isso, "quem chama marca de 1 a 3" não teria como ver o veredito de cada
  escolha. O `ver` é da seleção marcada.
- O ganho de cada amigo é o que a conta dele tira sozinha da vida (`help`), não o marginal exato com os outros: cada conta
  grava e tira a sua parte, então a soma do time é exata; a de cada um é a dele.
- A prévia vale o chefão de agora (a fase e a imunidade dele não mudam na conta até o fim): no pior caso a fase furiosa ou
  ferida muda um pouco o número, nunca o sentido.
- "Voltar o berrante" grava no estado de quem chamou por comparação (se ele estiver sendo cuidado na hora, o reembolso
  espera a próxima tentativa; o amigo já voltou).
- A parte "o cartão do chefão mostra o dano real" (a etapa 1) ficou dentro da prévia, não no cartão de todos (o cartão é lido
  a cada abertura da página e a conta custa uma simulação por conta).
- A tela é funcional, sem arte: o que falta está em `docs/bichinho-arte.md`.

## 16. Ajustes depois do uso (24/11/2026)

O dono usou e achou duas faltas:
1. **O chamado só valia para o chefão de evento**, e quem chamou um chefão no covil não via o botão. Agora a prévia e o chamado
   valem para o chefão do lugar de quem chama (`petcall._boss_for`): o de evento ou o chamado no covil, por qualquer conta.
   A previsão, o dano por conta, o prêmio e a volta sozinha já eram os mesmos nos dois.
2. **O preço pelo nível do ferreiro** (pedido do dono): no nível 4 da barraca, o segundo berrante do dia sai pelo preço do
   primeiro (4.500) e entra um terceiro pelo preço caro (12.000): `petshop.BERRANTE_HIGH`. No pior dia, uma conta gasta 21.000
   em vez de 16.500; as 7 contas que jogam, 147.000 (15% das 975.000 que já saem por dia, contra 12% antes). A página diz onde
   se compra ("barraca do Ferreiro, na Feira") e o que o nível 4 abre.

**Conferir em 01/12:** quantos berrantes foram comprados por dia e por nível do ferreiro (`pet_flow`, src `berrante`).
