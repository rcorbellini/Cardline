# Talentos v2: o checklist (a partir da revisão 2, 15/12/2026)

O ponto de partida é o documento de revisão (`docs/bichinho-talentos-v2-revisao2.md`, a "revisão 2"). Cada ponto dele virou um
item com um ID que não muda. Um item só fecha com a prova escrita ao lado: o número, o teste, o commit ou a decisão do dono.
Enquanto a chave estiver desligada (`petskills.ON = False`), nada daqui muda o jogo.

**Legenda:** ✅ feito, com a prova · 🔶 em andamento · ⬜ aberto · 🟦 decisão do dono · ⏸️ espera outro item

**Onde:** branch `talentos-refazer`, worktree `~/cardline-talentos`. A proposta está em `docs/bichinho-talentos-v2.md`
(detalhada) e em `docs/bichinho-talentos-v2-condensado.md` (resumida).

## O placar

| Grupo | Itens | ✅ | 🔶 | ⬜ / ⏸️ | 🟦 |
|---|---|---|---|---|---|
| **I · Identidade das builds (o eixo)** | 12 | 5 | 6 | 1 |  |
| R · Reconciliação e fatos | 3 | 3 |  |  |  |
| G · Contrato da garra (P0) | 10 | 10 |  |  |  |
| H · Cada habilidade | 11 | 11 |  |  |  |
| N · Rede neural (anotado: vai para o refactory da rede) | 8 |  |  | 8 |  |
| A · Arena e progressão (P0) | 8 | 8 |  |  |  |
| D · Detector (P0) | 3 | 3 |  |  |  |
| P · Defesa e chefões (P0) | 5 | 3 | 1 | 1 |  |
| C · Continuidade entre gerações (P0) | 10 | 9 | 1 |  |  |
| B · Jogo de verdade (régua B) | 3 | 2 | 1 |  |  |
| V · Diversidade e escolhas | 5 | 5 |  |  |  |
| L · Legibilidade e contrato | 5 | 4 |  | 1 |  |
| M · Migração e legado (P0) | 5 | 5 |  |  |  |
| X · Ativação | 3 | 3 |  |  |  |
| E · Raridade e patrimônio | 2 | 1 |  | 1 |  |
| EB · Economia (iniciativa B, em paralelo) | 6 | 1 |  | 5 |  |

## A ordem de ataque

1. **Rodada 1 (15/12):** R, o contrato da garra (G), M1. ✅ Feita
2. ✅ **Rodada 2 (feita em 15/12, `924aa56`):** as réguas que não dependem da v2: a régua C (as gerações no motor de hoje, o *baseline*) e a régua B (a vida de
   verdade: quanto tempo em cada faixa, quantos chegam ao 400). Pode correr junto com o fim do G.
3. ✅ **Rodada 3 (feita em 16/12, branch `talentos-r3`):** a v2 medida de novo, já com o contrato da garra: A1, A2, A4, D1–D3 e H.
4. **Rodada 4:** a rede (N): o crédito local e o registro de cada uso.
5. **Rodada 5:** as habilidades na defesa e nos chefões (P).
6. **Rodada 6:** a migração (M), a legibilidade (L) e a ativação (X).
8. **A publicação da v2 (o dono, 16/12: "fecha e publica antes os outros itens"):** o combate (I12, P1, P2, P4, P5 e a fotografia com a chave ligada) com o agente do `talentos-r3`; a migração, o legado e a régua C com a v2 (M3–M5, X3, C10, A7, V4) com o agente do `talentos-regua`; depois a página, a API, o manual, o contrato e o `BALANCE` (X1, L4, L5) e a publicação. Ficam anotados, sem bloquear: o grupo N (o refactory da rede), o P3 e o I10 (a etapa 3 do motor único) e a economia (EB e E2, a iniciativa B).
7. ✅ **Fora da fila (no ar em 15/12, `9edc17c`):** a entrega 1 da revisão (só legibilidade do jogo de hoje, sem mexer na luta: o valor efetivo de cada
   talento, a explicação da imunidade) pode ir ao ar antes de tudo, se o dono quiser (L1, L2).

## I · Identidade das builds (o eixo do pedido; o equilíbrio é a grade de proteção)

O pedido do dono (15/12), que vem antes de tudo neste checklist: "o motor foi refeito mas os talentos estão apagados". O
objetivo é cada build ter uma cara **perceptível** e as escolhas de talento serem **relevantes**. O equilíbrio (A, D) só garante
que nenhuma identidade vire soberana nem inviável; ele não é o objetivo. Cada critério compara a v2 com o jogo de hoje, na
mesma régua (`scripts/bichinho_talentos_v2.py ficha identidade peso muro`, com e sem a chave). Os números-alvo são uma
proposta inicial, para o dono validar depois da primeira medida.

| ID | O dono pediu | Como se vê (o critério proposto) | Estado |
|---|---|---|---|
| I1 | **Golpe:** ataca muito rápido, um alvo, crítico expressivo, de longe; sofre com muita defesa ou esquiva | Na ficha, o golpe tem o maior ritmo, o maior alcance e o maior crítico, com diferença visível (hoje são quase iguais: 2,58 contra 2,00 golpes/s; 65% contra 63% de crítico). A maior parte do dano é em um alvo. Contra a leva blindada e a esquiva, ele perde mais que as outras builds | 🔶 O ritmo é 1,53 vez o do arcano do 220 em diante (`ab83722`) ✅; o crítico e o alvo único ✅. A distância fica em 0,73–0,77 (alvo 0,8) ❌. O contra na defesa ❌ (etapa 3 do motor único) |
| I2 | **Arcano:** muita magia em área, de longe; bom contra muita defesa; sofre com a imunidade e a resistência ao elemento | Muitos poderes, e cada um pega vários alvos no grupo (hoje 1,2 a 1,5). A casca pesa menos nele que no golpe. Contra o protegido e o imune, ele perde mais que as outras | ✅ Na arena: 132–153 poderes por minuto (9 no golpe) e 1,99 alvos por poder. ❌ Na defesa: o contra (o imune) pune pelo elemento |
| I3 | **Tanque:** resiste muito e puxa os bichos; o dano vem da defesa, do reflexo ou de umas magias (o híbrido); sofre contra quem cura ou tem muita vida | É quem mais aguenta e quem atrai a maior parte dos golpes no grupo (hoje 59–62%). A maior parte do dano vem dos espinhos, do reflexo ou da defesa convertida. Contra a cura e a vida grande, ele perde mais que as outras | 🔶 Aguenta 2,4 vezes os outros; 57% do dano vem do reflexo ✅. Atrai 48% dos golpes (alvo 50%). O contra aparece no Abismo (−36% no muro) ✅ |
| I4 | **Suporte:** nenhum no um contra um, potencializa os outros | Fica como está nesta revisão | ✅ Fora do escopo (o dono) |
| I5 | Os talentos não podem ficar "apagados" | Cada talento move, no grau V, o número da identidade dele (o Certeiro o crítico, a Águia o alcance, a Vastidão os alvos por poder), no contexto em que ele vale. Nenhum talento sem efeito medido | ✅ Acesos: o Certeiro, o Foco (+21% de garra), o Lançador (+50% de garra), a Vastidão (2,0 alvos) e a Provocação |
| I6 | A escolha de talentos é relevante | Dentro de um galho, caminhos diferentes dão jeitos diferentes de lutar (o golpe veloz, crítico, anti-esquiva; o arcano de frequência, área, controle; o tanque de proteção, reflexo, defesa no ataque), e não só "mais forte" ou "mais fraco". Liga com o V1 | 🔶 No 220 os caminhos dão perfis diferentes com força parecida (o golpe veloz bate 49% mais rápido que o crítico, e o crítico crita 11 pontos a mais; o arcano de frequência solta o dobro de poderes, e o de área pega 25% mais alvos). No 400 o galho puro fecha inteiro: a escolha vira a habilidade e o híbrido |
| I7 | Talento forte pede investimento mínimo no galho | As pedras de 20 e 40 pontos e a trava do grau III (o dono aprovou) | ✅ As pedras de 20 e 40 e a trava do grau III (`def7207`, atrás da chave; a página diz o que falta) |
| I8 | A segunda habilidade, que gasta garra, e a rede decide quando alternar | As nove habilidades mudam o jeito de lutar (H) e a rede as usa nas ocasiões certas (N3) | 🔶 H quase fechado; o N3 é da rodada 4 |
| I9 | A identidade é **perceptível** para quem joga | Na página (o bloco Na Ficha, L1, no ar), na reprise (o que a habilidade fez, L3) e no jogo de verdade: as contas sintéticas jogam a v2 e dizem se as builds parecem diferentes | 🔶 L1 no ar; o resto espera a v2 |
| I10 | A identidade nos três campos | A arena, a defesa (o muro por jeito de leva: hoje "o muro não vê a build", que espera a etapa 3 do motor único) e os chefões | ❌ A mistura dos lugares (`53aad1a`, atrás da chave) só derruba o tanque (as Dunas 1.665 → 1.397; o Abismo já era assim). Na defesa o dano sai do item e as builds matam igual: o contra do golpe e do arcano espera a etapa 3 do motor único |
| I11 | Decidido pelo dono (16/12): **uma regra só, o lugar é que se ajusta.** Quando o contra de uma build não aparece num contexto (a defesa, um chefão), não se cria regra do lugar nem se mexe no talento para aquele lugar: confere-se que o lugar usa a mesma regra do `petfighter` e ajusta-se o próprio lugar (as levas, a casca, a esquiva, a regeneração e o imune dos monstrinhos, a composição) | 🔶 A regra foi conferida e a mistura medida (a régua C não estaciona: 70% · 67% · 864 níveis por dia). Falta a etapa 3 do motor único |
| I12 | Decidido pelo dono (16/12): **o modelo da garra na v2.** Com mais coisa gastando garra, o golpe e a garra precisam se desligar cada vez mais. O Foco pode encher a garra mais depressa ou aumentar quanto de garra o bichinho guarda (o "segundo poder" era a ideia de outro talento). Desenhar o modelo antes de mexer no Foco e no Lançador | ✅ A garra guarda até dois poderes; a sobra acima do teto, só o Meteoro (o dono, 21/12). Medido: igual à garra perdida (62,8% · 34,3%), porque o poder comum gasta a garra antes do teto; a sobra em todo estouro dava 50,1% e o arcano soberano (`docs/bichinho-talentos-v2-rodada5-combate.md`) |

## R · Reconciliação e fatos (§2, §3.1, §15 passo 1)

| ID | O quê | Estado e prova |
|---|---|---|
| R1 | Trazer o branch para cima da versão publicada | ✅ Rebase limpo sobre `39330a5` (os elixires do molde e do esquecimento), a mesma versão do servidor. Os 4 commits do branch viraram `7780f52`, `e426b2e`, `25f62e1`, `29672bc` |
| R2 | Chave desligada = o jogo de hoje (conferência independente) | ✅ `tests/test_pet.py`: 265 passam (com os 6 do contrato da garra). Nos 9 bichinhos vivos, nos cinco contextos (defesa, arena, evento, Reunião, covil), todo campo das duas versões sai igual; os campos novos do branch saem neutros (0, vazio). As 13 lutas reprisadas (12 duplas e uma arena de seis, sementes fixas) dão a mesma reprise, byte a byte. A régua: `scripts/bichinho_v2_igual.py` (roda de novo a cada rodada) |
| R3 | Conferir no código o que a revisão afirma | ✅ A tabela abaixo |

**O que a revisão afirma, conferido no código publicado (`39330a5`):**

| Afirmação | No código | Observação |
|---|---|---|
| Os itens voltam ao baú na morte ou na aposentadoria | ✅ `petgear.release` | |
| Vestir item herdado não pede nível | ✅ `petgear.equip` não confere nível; as três chamadas em `pet.py` também não | |
| A linhagem vale até 30% | ✅ `LINEAGE_MAX = 30`, `LINEAGE_K = .01` | |
| A herança das forças vai de 10% a 25% | ✅ `HEIR .10 + .01 × linhagem`, até `.25` | **Achado:** só vale para quem nasce sem ativo vivo (`pet.hatch`). Quem nasce com ativo vivo vai para a reserva sem herança, e a troca (`pet.swap`) não recalcula nada |
| A volta rápida vai até 70% (ou 85%) do nível do último que se foi | ✅ `CATCHUP .7`, `CATCHUP_FULL .85` | **Achado:** a volta rápida, a linhagem e a lembrança são calculadas no nascimento (`petlegacy.birth`). Quem sai da reserva leva as do dia em que nasceu, mesmo que outro tenha morrido depois |
| A lembrança mostra até 3 talentos do último | ✅ `MEMORY = 3` | **Achado:** ela filtra por `petpower.TALENTS`. Na v2 os sete que saem continuam em `TALENTS` (o protótipo não os apaga), então a lembrança ofereceria talento aposentado. Vira o item M4 |
| O teto do item novo é 12 vezes o nível | ✅ `CAP_K = 12` desde 19/11; `LEVEL_MAX = 9999`; o combustível do elevar é comum, incomum ou raro | |
| O imune olha o elemento principal de quem bate | ✅ `petdefense.shielded`: todo o dano daquele posto (golpe e poder) | O combo passa |
| O covil paga quem chamou pelo grau, não pela parte do dano | ✅ `petlair._grade` (o grau novo, o recorde, a repetição); a parte (`share`) só vai para o texto | Quem ajuda ganha pó pela parte (`help_po`) |
| A raridade (tabela da §11) | ✅ `pet.MON_RARITIES`, igual à tabela | |
| A rede decide a cada 1,6 s e aprende pelo resultado da rodada | ✅ `petarena.DECIDE = 1.6`; o campeão aprende `+ROUND_LEARN` e os outros `−ROUND_LEARN`, no rastro inteiro (`pet._close_cycle`) | É a base do item N2 (o crédito local) |
| A `TREE_VERSION 5` já existe | ✅ É a do Elixir do esquecimento (`39330a5`) | A v2 será a 6 (item M1) |

## G · Contrato da garra (P0 técnico, §6.1)

Como o protótipo se comportava, lido no código (`petarena.brawl`), e a regra que ficou. A regra mora em `petskills` (`saving`,
`holds_power`, `ceiling`, `capped`, `joins_combo`; `pettalents.branch_spent`); o campo de luta só pergunta. Quem não tem
habilidade não passa por nenhuma delas: o jogo de hoje fica igual (R2). Os testes que provam uma correção falham no código de
antes; os que guardam um comportamento que já estava certo passam nos dois.

| ID | Interação | O que o protótipo faz | O problema | A regra proposta | Estado |
|---|---|---|---|---|---|
| G1 | Meteoro: guardar dois poderes | Com o "especial" e a recarga pronta, o golpe sai e o poder espera; a garra sobe até 2 poderes, e o meteoro sai. Se a rede sai do "especial", o poder volta a sair (não trava). Quem soltou morre antes da queda: o meteoro não cai | Nenhum travamento | Fica assim | ✅ Guarda: `test_the_meteor_saving_never_locks_the_power` |
| G2 | Fúria: gasta e enche | Cada golpe enche a garra (`gain`) e a fúria tira 1; o líquido é `gain − 1` por golpe. Acaba sem garra ou trocando de alvo. O poder não sai | A reprise mostrava o fim previsto, não o de verdade | Fica assim; a reprise marca o fim de verdade | ✅ `test_the_fury_holds_the_power_from_the_hit_that_opens_it` |
| G3 | Avatar: os estouros | O golpe vira um estouro (`fire`): pega o Eco, o crítico do poder, o efeito do elemento, a Corrente, o Transbordo e o reflexo da Muralha; não pega combo e não enche garra pelo estouro. **A garra do golpe continua enchendo sem teto** enquanto o poder não sai | **Banco de garra:** ao fim dos 6 s, os poderes guardados saem um atrás do outro | Enquanto o poder espera (a Fúria, o Avatar, o Meteoro), a garra não passa do máximo (`petskills.capped`) | ✅ Corrigido: `test_the_garra_stays_between_zero_and_the_top_with_every_skill` (as nove habilidades; falha no código de antes) |
| G4 | Carapaça: o dano segurado | O que a casca segura não chega à vida: não enche a garra da dor, não dispara os Espinhos nem o reflexo. O estouro é do tipo espinho (`kind 9`): passa pela guarda de quem leva e não volta como espinho nem reflexo | Nenhum ciclo | Fica assim: o estouro é o retorno, sem contar duas vezes | ✅ Guarda: `test_the_shell_burst_and_the_reflections_do_not_loop`. Achado para o H9 |
| G5 | Foco e Lançador | O preço da habilidade é `custo × every`: o Foco barateia o poder e a habilidade juntos. O Lançador acelera o ritmo, enchendo os dois mais depressa, e diminui o estouro | Nenhum | Fica assim (a regra está aqui; a ficha mostra no L1) | ✅ |
| G6 | Combo do amigo e a garra guardada | Quem entra no combo de um amigo **zera** a garra | **O Meteoro guardando dois poderes perde tudo** num combo | Quem segura o poder (a Fúria, o Avatar, juntando para o Meteoro) não entra no combo do amigo (`petskills.joins_combo`); para o resto, nada muda | ✅ Corrigido: `test_the_meteor_saving_does_not_vanish_in_a_friends_combo` (falha no código de antes) |
| G7 | Híbridos | A habilidade é a da build que manda (`lean`, o galho com mais graus). Os 10 pontos da habilidade contam só os graus; as pedras do protótipo contam graus e nós de atributo | **Duas contas diferentes** para "pontos no galho" | Uma conta só: os graus, os nós de atributo e o custo das pedras (`pettalents.branch_spent`, a mesma da página). A habilidade destrava mesmo com 10 pontos (o nível 50, com o galho concentrado), como a revisão assume (§4.2) | ✅ Corrigido: `test_the_branch_points_count_grades_attribute_nodes_and_stones` |
| G8 | Ordem e estado | A ordem de quem bate é sorteada a cada passo. A habilidade toma o lugar do golpe daquele passo. O estado é por vida (volta zerado na volta à areia), e a reprise leva `skills` e as marcas | **O modo era lido antes da habilidade sair:** no golpe que abria a Fúria, o poder ainda saía | O modo vale desde o golpe que o abre | ✅ Corrigido (o mesmo teste do G2, que falha no código de antes) |
| G9 | Os testes | Conservação (a garra nunca negativa nem acima do máximo), nenhum ciclo sem fim, a reserva nunca trava, o combo não come a reserva, a fúria segura o poder desde o primeiro golpe | | | ✅ 6 testes novos (`tests/test_pet.py`, o fim do arquivo); 265 passam |
| G10 | A medida | Custo por uso, frequência, garra desperdiçada, poderes sacrificados, impacto líquido | | Entra na régua da rodada 3 | ✅ As cinco métricas de custo e uso em `scripts/bichinho_habilidades.py`, nos dois campos |

## H · Cada habilidade (§6, a tabela)

| ID | Habilidade | O que validar | Estado |
|---|---|---|---|
| H1 | Fúria | Mais forte nos chefões e fraca na arena? A garra líquida e as interrupções. **Achado do G:** ela pede luta longa; num um contra um de 5,4 s ela não saiu (5 erros em 11 golpes quebram a sequência) | ✅ Sai em 75% dos duelos e é a que mais pesa no um contra um (+0,107); no ciclo dura 2,8 s porque o alvo troca (é o desenho). No 50 era soberana: a força base foi a 1,3 e +8% por grau do Letal |
| H2 | Tiro certeiro | Morte de um golpe com Execução, Letal e a fresta; itens herdados muito acima | ✅ Nenhuma morte de um tiro, nem com o item herdado (o maior tirou 47% da vida, em 616 tiros) |
| H3 | Cambalhota | Sobrevive sem perder dano demais? A distância, a velocidade, a areia que fecha, a perseguição | ✅ +5% de tempo vivo com o mesmo dano por segundo |
| H4 | Leque | Três alvos a 60% são 180% de um poder; dizer o que soma por cima (área, Corrente, Eco, efeito) | ✅ Pega 2,26 alvos; cada poder vale 1,75 do comum. A mais forte da arena (+0,17), sem ser soberana |
| H5 | Meteoro | Acertos de verdade, desperdício, interrupção | ✅ Acerta 2,58 por queda, sem queda vazia |
| H6 | Avatar | Frequência, efeitos do elemento, crítico do poder, Eco, garra, combos; nenhum disparo em cadeia (o G3 é o primeiro passo) | ✅ Defeito corrigido: com o Foco V, trocava um poder inteiro por 45% (ciclo −0,092). Agora o estouro leva ao menos o poder que o golpe encheria (`cdd3796`) |
| H7 | Investida | Atordoamento em cadeia com vários tanques; a distância; o alvo imune | ✅ Atordoa 1,21 por salto; o maior atordoamento seguido de um alvo é 3,8 s |
| H8 | Brado | Na arena livre, no grupo e na defesa; contra o Atirador | ✅ Puxa 1,82 por grito, mas os amigos apanham só 1% menos |
| H9 | Carapaça | Espinhos, Muralha, regeneração e Carapaça juntos: sobe sem parar? Volta em ciclo? (o G4 diz que não volta). **Achado do G:** o estouro sai em volta do tanque com raio 12, e quem bate de longe fica a uns 21–30 dele (0,72 a 0,82 do alcance): o estouro só pega quem chega perto. Medir quanto ele acerta de verdade | ✅ Decidido pelo dono e feito (`f13cd31`): cada um recebe de volta 15% do que pôs na casca. Os estouros vazios caem de 84% para 7%, o arcano ainda vence a Carapaça (65%) e não sobra nenhuma soberana; 0,3 já deixa duas |
| H10 | O Leque, especificado | O que soma e o que não soma, escrito na ficha e no manual | ✅ Cada alvo leva um poder completo a 60%, com área, Eco e efeito; o combo sai uma vez só |
| H11 | Ferrão e Lampejo | Candidatos. O Ferrão é a primeira hipótese para o golpe contra a vida grande (§16) | ✅ Anotado: o Ferrão não sobe o último em pé, e o A3 foi decidido pela vitória contando o placar (vai com o refactory da rede) |

## N · Rede neural (P0, §7)

**Decidido pelo dono (16/12):** o grupo N fica só anotado. Vem a seguir um refactory completo da rede neural e do comportamento do bichinho, e estes itens (o crédito local, o registro de cada uso, a vitória contando o placar do A3, o N8) entram nele. A v2 é publicada sem a rodada 4.

| ID | O quê | Estado |
|---|---|---|
| N1 | O motor valida a ação (alvo, ocasião, garra, recarga), e a rede escolhe entre as que estão disponíveis | ⬜ |
| N2 | O crédito local por habilidade: o resultado da rodada inteira pesa menos sobre uma decisão certa. Testar derrotas contra quem é muito mais forte | ⬜ |
| N3 | A escolha a cada 1,6 s deixa a habilidade sair nas ocasiões de verdade? A habilidade disponível que nunca sai é defeito, não equilíbrio | ⬜ Achado da rodada 3: no duelo, a rede deixa na mesa o Avatar (+0,16), o Tiro (+0,09) e a Fúria (+0,04) |
| N4 | O registro: uso, ocasião, custo, alvos, resultado e o motivo de não ter saído, na reprise e na API | ⬜ |
| N5 | Medir redes novas e treinadas, personalidades, idades e a troca de habilidade ou de build | ⬜ |
| N6 | Manter o elogio, a bronca e o jeito de cada um | ⬜ |
| N8 | Decidido pelo dono (15/12), **no jogo de hoje e na v2**: o aprendizado e os pontos da arena rendem menos a cada vez que o mesmo adversário derruba o mesmo bichinho (como o ouro de quem morre muito no LoL): ser derrubado uma vez ensina uma coisa, ser derrubado vinte vezes ensina outra. O aprendizado leva em conta a distância de nível (e de força) antes de atribuir. Hoje todo bichinho que não vence o ciclo aprende −0,03. Desenho pelo `bichinho-design`, junto com o N2 | ⬜ Rodada 4 |
| N7 | A ocasião do Ímã e do Brado: na rodada 1 a rede puxou menos que o acaso (ela lia "amigo apanhando"; o certo é "inimigos perto de mim") | ⬜ |

## A · Arena e progressão (P0, §5)

| ID | O quê | Estado |
|---|---|---|
| A1 | O triângulo em todas as faixas (1, 50, 100, 120, 200, 220, 300/310, 400, 600), nos híbridos e com herança | ✅ Na meta no 400 e no 600, onde vale o critério do dono (11/12: "se no 400 não tem dominante tá bom, durante o caminho não é um problema"; 16/12: o 220 "ok se no 400 equilibra"). As faixas de baixo ficam registradas (o 220, o 310, o 50 e o 1–100) |
| A2 | **Bloqueador:** o tanque vencia o golpe em até 99% no meio (120 e 200, rodada 1) | ✅ No 200, de 97% para 79–80%: na régua o golpe chegava ao 200 sem a Ponta da Lança; com ela em 3º, nada se perde contra o arcano nem no ciclo. Nenhum número do jogo mudou (`a5c895a`) |
| A3 | **Bloqueador:** o golpe em 0,33 na arena de seis. A revisão recusa isso como identidade. Testar o valor de derrubar o alvo prioritário, a pressão contínua e a resposta à vida grande (o Ferrão, a recompensa por abate) | ✅ Decidido pelo dono (16/12): o golpe fica sendo quem derruba (0,99 no placar do ciclo, 53% dos abates). A vitória passa a contar também o 1º do placar, e a rede aprende pelo placar: a implementação vai com o N2 e o N8 (rodada 4). O 0,33 era o último em pé numa arena sem volta |
| A4 | Separar os três efeitos do Atirador (a posição, o recuo sem perder o ritmo, a escolha do alvo) e isolar a Carapaça a 70% | ✅ Feito (`0341fc5`): só a escolha do alvo. O recuo valia uns 6 pontos contra o tanque e 5 contra o arcano; sem ele, a distância do golpe cai de 0,82 para 0,77 do alcance, e no 310 o tanque vence o golpe em 92% |
| A5 | O Brado e a Investida mantêm contrajogo? O Atirador anula quem protege os amigos? | ✅ O Atirador não anula o Brado (a chamada é lida antes da escolha do alvo). O Brado e a Investida ficam neutros no placar e têm contrajogo: o alcance de 24 do puxão e o teto de 2 s do atordoamento |
| A6 | Ler como a arena de seis e a liga escolhem quem entra, quem luta com quem e a classificação | ✅ A arena e os desafios não olham nível nem equipamento: entram juntos os que se veem como amigos. No ciclo, quem não é o campeão aprende −0,03 (`docs/bichinho-talentos-v2-regua-c.md` §11) |
| A7 | O sucessor contra o iniciante, contra o adulto e contra outro sucessor, e os grupos mistos, na primeira semana | ✅ A v2 não muda a estrutura (74 de 78 duelos iguais). O sucessor veterano vencer todos é da arena de hoje: vai com o N2/N8 (o dono, 21/12) (`docs/bichinho-talentos-v2-rodada6-migracao.md`) |
| A8 | Os confrontos quase certos (acima de 90%) resolvidos ou justificados | ✅ Decidido pelo dono (16/12): aceitar. Os pares acima de 90% (17–43% de cada lado) são todos a favor do triângulo, e o lado fraco tem resposta na própria build (`2d25020`) |

## D · Detector (P0, §5.4)

| ID | O quê | Estado |
|---|---|---|
| D1 | As categorias novas: domínio local, inviabilidade (o 0,33), escolha obrigatória e regressão entre gerações, além da soberania | ✅ O domínio local com intervalo, a inviabilidade, a escolha obrigatória e a origem dos pares quase certos |
| D2 | A estatística: várias sementes, a amostra declarada, o intervalo de incerteza e a confirmação das combinações na beira (o 600: 2,06 a 2,32) | ✅ Duas sementes de 1.000 rodadas: o placar bate (±0,01); o último em pé sem volta varia 0,2. Nenhuma célula acima do dobro com o intervalo inteiro acima de 2, nem no 600 |
| D3 | A ablação: tirar cada nó com o mesmo orçamento (o Eco e o Vigor primeiro), em cada modo e nível | ✅ O Vigor manda fora do galho: trocar quase qualquer nó do golpe ou do arcano por Vigor e Casca vence a gêmea (55–67%). O Eco não é obrigatório. A trava do grau III (o grau III de outro galho pede 20 pontos), que o dono aprovou no pacote da árvore, não estava no código: a fazer, atrás da chave, e medir de novo |

## P · Defesa e chefões (P0, §8, §9)

| ID | O quê | Estado |
|---|---|---|
| P1 | As habilidades na defesa e nos chefões: a mesma habilidade nos três campos (a regra do motor único) | ✅ As nove saem na defesa e nos chefões pelo motor único (`petskills.FIELDS`, `petfighter._skill`), com testes (`docs/bichinho-talentos-v2-rodada5-combate.md`) |
| P2 | A imunidade: nenhuma regressão, um comportamento previsível e a explicação na página e na API. Se inviabilizar uma build ou o farm herdado, vira bloqueador | ✅ Seguem a regra do protegido; a frase entra no bestiário. Golpe e arcano 0,98–1,00; o tanque cai até 5 pontos, viável (`docs/bichinho-talentos-v2-rodada5-combate.md`) |
| P3 | A classificação das fontes de dano (golpe, poder, dano da defesa, reflexo, sangria, Avatar, combo). É a direção para a etapa 3 do motor único, não para a v2 | ⬜ |
| P4 | Os chefões em grupo: o mesmo tamanho e o mesmo orçamento, trocando uma vaga de build. A chance de vencer, a duração, quem sobrevive e o prêmio; o papel de cada build além do dano | 🔶 Medido: o tanque segura 50% dos golpes (eram 41%); o prêmio passa a ser pela participação (50/30/20, o dono, 21/12; `docs/bichinho-reuniao-participacao.md`). ✅ O arcano acertado (`v2-arcano`: o "a mais" era a régua; ×0,96/×0,93 no 220/400). ✅ A régua dos alvos mede a árvore v2 nos níveis 60, 120 e 400, com check na esteira: 371 de 374, 17 exceções da Fúria e 26 pontos abertos que não pioram (`v2-alvos`; `docs/bichinho-chefoes-identidade.md`, pontos 17 e 18). ✅ A Fúria contra os chefões (o dono, 21/12): todo erro quebra a sequência, também a tinta e o escuro; o que ela ainda pesa no 400 (a razão do Kraken 1,21, da Sombra 2,71) fica aceito ("o golpe é focado em chefe"). ✅ A Fúria na arena, aceita com uma guarda (o dono: "ok se o tanque segue vencendo"): o tanque vence o golpe em 70,7% (±1,5) no 400 (a meta, 65% a 80%), e o golpe com a Fúria em 59% (o Brado 55%, a Carapaça 64%, a Investida 58%). Se o tanque contra o golpe cair abaixo de 65%, a saída anotada é dar ao tanque uma habilidade parecida com a tinta, que faça o golpe errar (o erro quebra a Fúria); não está feita (ponto 17 da ficha dos chefões) |
| P5 | O chefão que cai em segundos não tem janela para o tanque | ✅ O tanque tem janela (a 1ª habilidade entre 2 e 9 s; a 1ª queda mais cedo aos 21 s) (`docs/bichinho-talentos-v2-rodada5-combate.md`) |

## C · Continuidade entre gerações (P0, §3, régua C)

| ID | O quê | Estado |
|---|---|---|
| C1 | Os casos G0 a G8 (o adulto, o recém-chegado, o 50, o 120 e o 200, o fim da volta rápida, a maturidade, a troca de identidade, a troca pela reserva, três vidas seguidas), no motor de hoje e na v2 | ✅ G0–G5 nas 9 contas ativas, G6–G7 em 4, G8 nas 3 veteranas, no motor de hoje. O sucessor de nível 1 com os itens passa a defesa com 93% da chance do antecessor (82%–100%) e derruba 98%–100% dos chamados do covil (`docs/bichinho-talentos-v2-regua-c.md` §2; `scripts/bichinho_geracoes.py casos`). A régua mede a chance de passar logo acima do nível da conta, não o muro: o muro do mesmo bichinho foi de 1.015 a 4.129 só trocando a semente |
| C2 | As métricas: o farm retido, o conteúdo retido, o tempo de recuperação, a expansão do patrimônio, o valor da especialização, a dependência de ajuda, a observabilidade | 🔶 Medidos o farm retido por recurso, o conteúdo, a recuperação, a expansão, a especialização e a ajuda (`docs/bichinho-talentos-v2-regua-c.md`). Falta a observabilidade das habilidades (espera o N4) |
| C3 | Três transições ou mais, vidas curtas, frequências de 2, 6, 24 e 96 interações por dia | ✅ Três vidas seguidas a 400, 1.000 e 2.500 de experiência por dia, com uma vida curta no meio; 2, 6, 24 e 96 interações por dia (`docs/bichinho-talentos-v2-regua-c.md` §7) |
| C10 | O caminho do rancho, que o dono lembrou (15/12): o que está morrendo vai para o rancho e para as expedições, e um do rancho, que já subiu de nível lá, vira o principal. Medir esse caminho como a sucessão típica: o nível com que ele chega, a herança e a lembrança (que ficam as do dia em que nasceu, achado da rodada 1) e o farm nos primeiros dias | ✅ A v2 não muda o caminho do rancho (−3 a +2 pontos); o que pesa é de hoje (o morador nasce sem a volta rápida) (`docs/bichinho-talentos-v2-rodada6-migracao.md`) |
| C4 | A troca de identidade: o mesmo galho com outro elemento, outro galho com o mesmo elemento, os dois, outra raridade, a promoção de quem mora no rancho | ✅ Trocar elemento ou raridade não muda o farm; trocar o galho custa 0 a 15 pontos (`docs/bichinho-talentos-v2-regua-c.md` §4) |
| C5 | O primeiro bichinho de uma conta sem legado | ✅ O novato sem legado: muro 20 no nível 1, 610 no 50, 2.239 no 220 (ordem de grandeza; `docs/bichinho-talentos-v2-regua-c.md` §5) |
| C6 | O teto do item novo: as cinco perguntas da §3.3 (quanto tempo até o combustível útil, quanto dos drops serve, se o resto compensa, se atrapalha mudar de build, se a volta rápida basta) | ✅ As cinco perguntas da §3.3 respondidas (`docs/bichinho-talentos-v2-regua-c.md` §6). O teto morde quem tem o patrimônio perto dele em qualquer geração: os veteranos já ganham 0,3 a 1,6 combustível por dia |
| C7 | O sucessor comum com o patrimônio de um lendário | ✅ O sucessor comum do lendário #72 farma igual (85% contra 86%, a mesma beira do covil; `docs/bichinho-talentos-v2-regua-c.md` §12) |
| C8 | O baseline vira uma proposta de metas para o dono (as faixas 70–85%, 80–90%… são só hipóteses de partida) | ✅ Decidido pelo dono (15/12): o critério **não** é o sucessor passar a defesa como o antecessor. É o farm **nunca estacionar**: desde o primeiro dia ele ganha experiência e recursos e consegue colaborar, inclusive entrando nos lugares dos outros e farmando em grupo. O que bloqueia a v2 é um sucessor travado por semanas, sem experiência nem nada. A régua C mede os dias quase sem ganho (sozinho e em grupo) e a participação em grupo desde o nível 1 |
| C9 | O talento do começo não pode ser inútil por causa dos itens herdados, nem dar um salto de poder ao nascer | ✅ Os talentos do começo valem 0 a 7 pontos na defesa e 0 a 2 graus no covil, mas decidem os duelos da arena (`docs/bichinho-talentos-v2-regua-c.md` §3). Nenhum salto de poder ao nascer |

## B · Jogo de verdade (régua B, §12)

| ID | O quê | Estado |
|---|---|---|
| B1 | Amostra sem nomes: a participação, os recursos por hora, o equipamento, o tempo de luta, a espera pelos chefões, as escolhas e o aprendizado, separando a ajuda | 🔶 De onde vem cada recurso, a ajuda separada, a participação, o tempo de luta e a espera nos chefões de evento (`docs/bichinho-talentos-v2-regua-c.md`; `scripts/bichinho_vida_real.py`). Faltam a evolução do equipamento, as escolhas e o aprendizado |
| B2 | A vida de verdade: o tempo em cada faixa de nível, até a primeira habilidade e as pedras, e quantos morrem antes do 400 | ✅ Mediana de 1,7 dia até o 50; 4 dos 9 ativos chegam ao 400; a metade que joga menos vive entre o 120 e o 260 (`docs/bichinho-talentos-v2-regua-c.md` §8) |
| B3 | Os humanos e os agentes comparados (a Bibi jogava de hora em hora) | ✅ Agentes: 7 a 12 ações e 2 a 3 horas com ação por dia; humanos: 70 a 1.393 ações e 6 a 15 horas (`docs/bichinho-talentos-v2-regua-c.md` §10) |

## V · Diversidade e escolhas (§4)

| ID | O quê | Estado |
|---|---|---|
| V1 | As variantes de cada build têm alternativa coerente (o golpe veloz, crítico, anti-esquiva, híbrido defensivo; o arcano de frequência, área, controle, híbrido resistente; o tanque de proteção, reflexo, defesa no ataque, híbrido arcano) | ✅ Com a trava do grau III, o híbrido defensivo encolheu pela metade (o golpe sem o Certeiro contra o tanque: 70% → 50%; o puro, 26%) e empata no ciclo: é alternativa coerente, sem mandar |
| V2 | As pedras são escolha, não pedágio | ✅ Nenhuma pedra é pedágio. O Atirador e a Muralha são escolha de verdade (−0,17 e −0,14 no ciclo sem elas). A Execução, o Bastião, o Lançador e a Sobrecarga perdem para o Vigor |
| V3 | A contagem dos pontos para as pedras e a habilidade, com os talentos herdados (a lembrança) | ✅ Com o G7: uma conta só; o talento herdado é um grau e conta como tal |
| V4 | Do 1 ao 49: farm e escolhas úteis para o sucessor e para quem começa do zero | ✅ Do 1 ao 49 o farm não depende do talento; a v2 sobe o piso da arena, sem escolha nova antes do 50 (`docs/bichinho-talentos-v2-rodada6-migracao.md`) |
| V5 | A faixa pessoal e tirar a potência reduzida só dos talentos de identidade (avaliar) | ✅ Resposta: não. Sem a potência reduzida nos talentos de identidade, o poder do arcano sobe 54%, o triângulo vai a 73 · 61 · 87 e quatro arcanos ficam soberanos |

## L · Legibilidade e contrato (§4.3, entrega 1)

| ID | O quê | Estado |
|---|---|---|
| L1 | Na página e na API: o valor do texto, o valor de verdade, o contexto e o quanto o próximo ponto rende | ✅ No ar em 15/12 (`9edc17c`, a entrega 1): o bloco Na Ficha no detalhe do talento, hoje e com o próximo grau, e `GET /api/pet/talentos/valor` (escopo `bichinho`, OpenAPI 2026.12.15.2). Teste: `test_each_talent_shows_what_it_really_moves_in_the_sheet`; nos 9 bichinhos vivos a resposta sai sem erro |
| L2 | Dizer quando a faixa, a imunidade, o teto ou a potência reduzida limitam um talento | ✅ No ar em 15/12 (`9edc17c`): a faixa do crítico (o custo do próximo ponto acima de 50%); a imunidade no porquê do muro (`wall.shut_out`) e na leva protegida, com o nome dele (quem não tem elemento não recebe: o protegido sai da roda). O teto e a potência reduzida aparecem no número da Ficha, sem frase própria (fica para o L5) |
| L3 | A reprise mostra o que a habilidade fez e, quando der, por que não saiu | ⏸️ O porquê de não ter saído vai com o refactory da rede (N4); a marca do que a habilidade fez entra na reprise com o X1 |
| L4 | O contrato das automações: escolher a habilidade, o refazer, as opções, os pré-requisitos (pelo token do escopo `bichinho`, no OpenAPI) | ✅ A ação `habilidade`, a pedra-chave e o refazer grátis no contrato; testado pelo token do escopo `bichinho` |
| L5 | Mínimo para ligar: a descrição bate com a mecânica, e os valores essenciais aparecem | ✅ O manual diz a árvore nova com os números de `petskills`; a página mostra a garra e a recarga de cada habilidade |

## M · Migração e legado (P0, §15 passo 5)

| ID | O quê | Estado |
|---|---|---|
| M1 | A versão da árvore: a 5 já é a do Elixir do esquecimento; a v2 será a **6**, sem mexer na migração da 5 | ✅ Decidido no código (a 6 ainda não existe) |
| M2 | O refazer da v2: desde 14/12 o refazer é o Elixir do esquecimento (400 mil, um por semana). A árvore muda debaixo de quem joga, então precisa de um refazer gratuito, uma vez | ✅ Decidido pelo dono (15/12): refazer **automático** na `TREE_VERSION` 6, uma vez (a implementação entra no M3) |
| M3 | Guardar os pontos, a lembrança, a fusão, as variantes, os elixires, as escolhas únicas e os itens; migração que roda duas vezes sem estrago; os talentos fundidos e os que saem resgatados; o refazer sem prêmio duplicado | ✅ `d23256d`: 60 fichas vivas, 0 inválidas, idempotente; o refazer grátis uma vez (`docs/bichinho-talentos-v2-rodada6-migracao.md`) |
| M4 | A lembrança e a fusão com os talentos que saem (a lembrança filtra por `TALENTS`) | ✅ A lembrança e a fusão traduzem na leitura (`pettalents.remembered`) (`docs/bichinho-talentos-v2-rodada6-migracao.md`) |
| M5 | Os testes da morte, da aposentadoria, da promoção, da herança dos itens, do farm e do legado | ✅ O teste da vida inteira com a v2 ligada (`docs/bichinho-talentos-v2-rodada6-migracao.md`) |

## X · Ativação (§15, passos 6 e 7)

| ID | O quê | Estado |
|---|---|---|
| X1 | A página, a API, a reprise, o manual, a arte, o contrato das automações e o `BALANCE` | ✅ A página (a habilidade, as pedras, o refazer grátis; conferida no celular e no computador), a API, o manual e o contrato (`a1b0ce2`, `162e926`, `bf1ff42`). ⬜ O `BALANCE` e a fotografia dos números, no PR |
| X2 | Ligar por partes só se a parte for segura. A árvore sozinha deu 57 · 85 · 79 no 400: **não ligar a árvore antes das habilidades** sem medir de novo | ✅ O dono (21/12): liga junto, tudo de uma vez (`petskills.PUBLISHED`) |
| X3 | O critério de ligar, a observação e a volta atrás. Desligar não apaga o patrimônio nem invalida a árvore de ninguém | ✅ Liga, converte, desliga, liga: nada se perde (teste); `petskills.disable()` é a volta atrás (`docs/bichinho-talentos-v2-rodada6-migracao.md`) |

## E · Raridade e patrimônio (§11)

| ID | O quê | Estado |
|---|---|---|
| E1 | Não cortar a força por nível, o equipamento nem a herança nesta entrega | ✅ As duas análises concordam (a decisão 3) |
| E2 | Medir o poder relativo, o ganho de cada nível de item e a saturação das forças (o Poder de 1,07e148 não é o dano de verdade) | ⬜ |

## EB · Economia (iniciativa B: corre em paralelo e não bloqueia a v2, a não ser que a v2 piore o farm)

| ID | Prioridade | O quê | Estado |
|---|---|---|---|
| EB1 | P0 | O farm do sucessor e o teto dos drops e do elevar | ✅ Diagnóstico (`docs/bichinho-talentos-v2-regua-c.md` §6). Decidido pelo dono (15/12): elevar a melhor peça depois da troca **não é preocupação imediata**: os itens herdados já são fortes, e o que importa é subir o nível e os talentos do novo. A expansão do patrimônio desce para P2. As moedas do desmanche do sucessor ficam como estão (o dono, 15/12): a v2 só não pode piorar |
| EB2 | P0 | O chefão de evento que cai em 0 min e não deixa ninguém participar | ⬜ |
| EB3 | P1 | O prêmio de quem esteve presente e dos saltos de grau (a Bibi com 0% do dano levou o mesmo prêmio) | ⬜ |
| EB4 | P1 | O valor do tanque e do suporte (a contribuição além do dano) | ⬜ |
| EB5 | P1 | O retorno econômico de cada build ao longo de várias vidas | ⬜ |
| EB6 | P2 | A raridade, a herança e a recuperação | ⬜ |

## As sete decisões, revistas (§13)

| # | Decisão | A revisão diz | No checklist |
|---|---|---|---|
| 1 | O cardápio das 9 habilidades | Aprova o conceito; ligar depende do G, do N e das medidas | G, N, H |
| 2 | O Atirador escolhe o alvo; a Carapaça a 70% | Separar os efeitos do Atirador; os 70% ficam como variante de teste | A4 |
| 3 | Não cortar a força por nível | De acordo | E1 ✅ |
| 4 | O golpe a 0,33 na arena de seis | **Recusa**: identidade não é inviabilidade | A3 (bloqueador) |
| 5 | Sem resistência ao elemento na arena | Cedo para fechar; não criar agora | Medir na rodada 3 |
| 6 | O imune na etapa 3 do motor único | De acordo, com explicação e nenhuma regressão antes de ligar | P2, P3 |
| 7 | A Muralha com 3% | Hipótese de teste; medir o reflexo, a casca e a regeneração juntos | H9 |
