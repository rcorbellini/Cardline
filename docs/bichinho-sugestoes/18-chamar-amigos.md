# Chamar amigos no chefão de mundo: a sugestão #18 (24/11/2026)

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
