# CardLine — Talentos v2: análise crítica consolidada — revisão 2

**Data:** 15/12/2026  
**Revisão:** 2 — incorpora o adendo do agente jogador e os critérios adicionais de continuidade geracional.  
**Status:** proposta para discussão e validação; não constitui autorização para ativar a v2 ou modificar o patrimônio dos jogadores.  
**Escopo:** talentos, habilidades, rede neural, combate, progressão ao longo da vida do bichinho, continuidade entre gerações e incentivos econômicos.

## 1. Parecer executivo

A direção da v2 é boa: transformar talentos apagados em decisões de combate, dar identidade às builds, criar habilidades que competem pela garra e preservar a autonomia do bichinho. Recomenda-se manter a proposta conceitual e evoluí-la, mas não ativá-la integralmente antes de validar os bloqueadores deste documento.

A análise original e a análise do agente jogador são complementares, mas ambas precisam incorporar uma premissa fundamental: **a temporada do CardLine é a vida do bichinho, não a vida da conta.** O bichinho morre, os equipamentos e outras conquistas permanecem, e o próximo personagem precisa continuar jogando em um mundo cujo conteúdo já escalou.

Consequentemente, não se deve equilibrar a influência dos equipamentos como se todo personagem começasse uma campanha independente. O patrimônio acumulado existe justamente para amortecer o reinício da progressão individual. Reduzir indiscriminadamente seu poder, impor um novo requisito de nível para equipá-lo, depreciá-lo a cada morte ou reiniciar os recordes conquistados contrariaria essa premissa.

O objetivo revisado é construir um ecossistema de builds que ofereça escolhas reais durante toda a vida, permita superar desafios e preserve a continuidade do investimento entre gerações.

**Princípios de design:**

- Equipamentos e patrimônio dão continuidade à progressão da conta.
- Talentos e habilidades definem como o bichinho combate e oferecem vantagens de especialização.
- Nível, treinamento e aprendizado individual permitem recuperar e ampliar a capacidade de combate ao longo da vida.
- A morte encerra a jornada individual, não as conquistas do jogador.
- A cooperação deve permanecer saudável; receber ajuda não é, por si só, uma falha de design.
- Identidade de build não pode justificar inviabilidade sistemática em conteúdos relevantes.

## 2. Evidências, premissas e limites

Fontes utilizadas:

1. `bichinho-talentos-v2-condensado.md` — proposta experimental de 15/12, incluindo resultados de simulações informados por seu autor.
2. `cardline-analise-critica-talentos-v2.md` — crítica original, com referências ao motor atual.
3. `cardline-talentos-v2-analise-jogador.md` — experiência relatada pelo agente que jogou com Bibi por 11 dias, aproximadamente dos níveis 300 a 400.
4. `Cardline-main (6).zip` — snapshot do código atual, consultado para verificar mecanismos de herança, teto de itens, covil, ferreiro e migração, além das referências da crítica original.
5. `cardline-talentos-v2-analise-jogador-revisada.md` — adendo da seção 7, com revisão do enquadramento econômico, frequência de jogo, arena do sucessor e entregas incrementais.
6. Diretriz do responsável pelo jogo: a vida do bichinho representa a temporada; os itens devem ser herdados e permitir continuidade, sem descartar o esforço anterior.

Os números de desempenho da v2 são **resultados reportados**, não simulações reproduzidas nesta revisão. Os relatos da Bibi são evidência qualitativa e exemplos de jogo real, não estatísticas representativas da população. Não se teve acesso ao branch experimental `talentos-refazer`, aos registros completos das sessões do agente nem aos resultados brutos das simulações. O ZIP não contém `cardline/petskills.py` ou o documento experimental completo referido pela proposta. Recomendações, hipóteses e critérios de aceite novos são explicitamente propostos, não descrições de funcionalidades já implementadas.

## 3. A temporada e as duas camadas de progressão

| Camada | Exemplos | Objetivo |
|---|---|---|
| Permanente — conta | Equipamentos, refinamentos, efeitos, conjuntos, relíquias, recursos, recordes do covil, linhagem | Preservar o esforço acumulado e sustentar as próximas gerações. |
| Individual — bichinho | Nível, talentos investidos, forças treinadas, personalidade, aprendizado, configuração da habilidade | Construir uma identidade e desenvolver capacidade durante a vida. |
| Transição — legado | Herança parcial de forças, lembrança, fusão, volta rápida | Reduzir a regressão e valorizar o histórico sem entregar automaticamente toda a evolução do antecessor. |

A progressão individual não deve ser confundida com a progressão permanente. É desejável que um recém-chegado de conta veterana seja muito mais forte que um recém-chegado de conta nova. Isso não indica automaticamente desequilíbrio de talentos.

### 3.1 O que o código já oferece

| Mecanismo | Evidência no snapshot |
|---|---|
| Equipamentos retornam ao baú | `petgear.release`: na morte/aposentadoria, desvincula os itens do bichinho, sem apagar nível ou investimento. |
| Equipar itens herdados | `petgear.equip`: a função equipa item da conta e não contém requisito de nível do bichinho. Validar também os caminhos de API/UI. |
| Linhagem | `petlegacy.LINEAGE_MAX = 30`, `LINEAGE_K = .01`: bônus de forças de até 30% por linhagem, além de mecanismos próprios de fusão. |
| Herança de forças | `petlegacy.heir_share`: 10% a 25%, conforme linhagem. O caminho de nascimento em `pet.py` aplica a herança quando existe antecessor elegível e não há ativo vivo. Validar a promoção de bichinhos já existentes no rancho/reserva, pois o caminho pode ser diferente. |
| Volta rápida | `petlegacy.catchup_of` e `pet._grow`: XP dobrado até 70% do nível do último bichinho que se foi, ou 85% quando cumpriu todos os marcos. Não é necessariamente o recorde histórico da conta. |
| Lembrança | `petlegacy.memory_of`: apresenta até três talentos elegíveis do antecessor para escolha de um; verificar a migração dos talentos removidos ou absorvidos. |
| Fusão | `petlegacy`: permite formar ovos com legado dos pais; validar a compatibilidade das chaves de talentos e novos pré-requisitos. |
| Recursos e recordes | `pet.py` (bolso da conta), `petgear` (materiais), `petlair` (recordes por conta/chefão). |

Esses mecanismos devem ser tratados como parte do sistema de talentos, não como fatores externos à régua de testes. Não se propõe criar outra camada de herança sem antes medir as existentes.

### 3.2 Manutenção, recuperação e expansão

| Etapa | Comportamento desejado |
|---|---|
| Manutenção | O sucessor, usando patrimônio herdado, consegue acessar e sustentar uma parcela relevante do farm já conquistado, sem depender necessariamente de um veterano externo. |
| Recuperação | XP, treino, legado e primeiros talentos recuperam gradualmente a capacidade individual perdida. O novo ciclo não se torna um período de inatividade econômica. |
| Expansão | Ao evoluir e especializar o novo bichinho, o jogador melhora eficiência, enfrenta novas dificuldades, supera recordes e amplia o patrimônio. |

Não se exige que um recém-nascido tenha imediatamente o mesmo desempenho competitivo de um adulto com 80 pontos. Também não se exige que ele volte a farmar conteúdo de iniciante. A diferença aceitável deve ser medida em recursos por hora, tempo de recuperação e capacidade de fazer melhorias permanentes, não apenas em nível ou poder de ficha.

### 3.3 Teto de novos itens e continuidade econômica

O código possui uma regra intencional: `petgear.CAP_K = 12`; `petgear.cap` limita o nível de nascimento de novos itens a 12 vezes o nível do bichinho. `petgear.make` aplica esse teto e o ferreiro também utiliza a régua, limitada pelo recorde de defesa da conta (`pet._smith_top`, `petshop.smith_top`). O limite geral de nível dos itens é 9.999. Itens já existentes não são rebaixados pela regra.

Exemplo teórico de uma conta que encerra a vida de um bichinho de nível 400 com equipamentos de nível 4.800:

| Nível do sucessor | Pontos de talento ordinários | Teto de nascimento de novos itens | % do teto anterior |
|---:|---:|---:|---:|
| 1 | 0 | 12 | 0,25% |
| 50 | 10 | 600 | 12,5% |
| 120 | 24 | 1.440 | 30% |
| 200 | 40 | 2.400 | 50% |
| 280 | 56 | 3.360 | 70% |
| 340 | 68 | 4.080 | 85% |
| 400 | 80 | 4.800 | 100% |

A tabela mostra tetos, não níveis garantidos de drop, tampouco poder real. Os itens herdados continuam com seu nível anterior. A volta rápida pode terminar no nível 280 ou 340, neste exemplo. Se o equipamento anterior já estava no teto, o sucessor só poderá encontrar um item de nível estritamente superior ao alcançar nível suficiente acima de 400 (salvo outra fonte/regra). Equipamentos anteriores abaixo do teto podem voltar a receber combustível útil antes disso.

O teto foi introduzido deliberadamente para controlar a escalada do muro e dos itens. Removê-lo indiscriminadamente poderia reabrir um problema conhecido. Por outro lado, a conta pode conseguir manter o farm de ouro e pó e ainda ficar um longo período sem conseguir elevar suas melhores peças, pois elevar usa combustível de nível superior (`petgear.FUEL`, `elevate_info`).

**Investigar antes de alterar:**

- Quanto tempo o sucessor leva para recuperar a capacidade de farm e o acesso a combustível útil?
- Qual parcela dos drops é útil para melhoria, troca de build ou desmontagem durante a recuperação?
- Ouro, pó, fragmentos, cristais, refinamentos e outros caminhos permanentes compensam o intervalo sem elevação de nível das melhores peças?
- O teto dificulta uma nova identidade porque o jogador precisa substituir peças incompatíveis de uma build anterior?
- A volta rápida é suficiente sob a distribuição real de níveis, duração de vida e frequência de jogo?

Se os dados demonstrarem uma fase excessivamente improdutiva, investigar alternativas limitadas de continuidade (p. ex. ajustar recuperação, assegurar utilidade dos drops, ou distinguir teto de manutenção patrimonial de teto de expansão). Não aprovar automaticamente teto baseado em recorde histórico nem multiplicadores adicionais: essas hipóteses precisam preservar o controle da escalada, evitar arbitragem por troca de ativo e não tornar a evolução individual irrelevante.

**P0 da v2:** provar que a nova árvore e as habilidades não pioram a recuperação e a manutenção do patrimônio. A correção de um problema histórico do teto, caso confirmado, é uma iniciativa própria, salvo se tornar a ativação insegura.

### 3.4 Continuidade em várias vidas e liberdade de mudar de build

Não basta testar uma única transição em que o sucessor alcança o mesmo nível do antecessor. Exemplo hipotético: uma conta deixa peças de nível 4.800 após uma vida encerrada no nível 400. Os três sucessores encerram suas vidas nos níveis 300, 340 e 420, com tetos de novos itens de 3.600, 4.080 e 5.040, respectivamente. Nas duas primeiras vidas, o teto não permite obter combustível de nível superior a 4.800 pelo caminho normal; outros recursos, refinamentos e melhorias podem continuar úteis. O exemplo não demonstra que o problema ocorra em produção nem autoriza remover o teto.

Testar sequências de pelo menos três transições, com vidas mais curtas e diferentes frequências de jogo. Medir dias sem melhoria útil, evolução do patrimônio e possibilidade de recuperar a expansão sem precisar superar o nível histórico em toda geração.

A troca de identidade também precisa ser economicamente viável. Uma conta que acumulou peças de Arcano não deveria ficar condenada a repetir Arcano em todas as vidas. Testar: mesmo ramo/outro elemento (pedras), outro ramo/mesmo elemento (conjuntos), troca simultânea de ramo e elemento, mudança de raridade e promoção de um residente do rancho. Medir custo de adaptação, tempo de recuperação, aproveitamento de peças e impacto no farm. Não exigir que toda peça seja igualmente eficiente em toda build, nem impor conversão gratuita ou descarte de equipamentos. Investigar alternativas apenas se a especialização patrimonial impedir de fato experimentar outras identidades.

## 4. Identidade, legibilidade e escolha de talentos

A proposta diagnostica corretamente três fatores que apagam talentos: peso dos graus, potência reduzida da arena/defesa e faixas de eficiência dos atributos. O exemplo de Certeiro V (texto de +22 de crítico, benefício efetivo reportado de apenas +2 pontos percentuais na ficha do cenário 400) demonstra não apenas um problema de força, mas também de legibilidade.

Preservar as faixas pessoais de crítico/alcance e avaliar a remoção seletiva das reduções de potência para talentos que definem identidade. Contudo, testar com itens herdados muito acima do nível individual: um talento inicial não pode ser inútil justamente porque a conta possui equipamentos avançados, nem liberar um salto descontrolado de poder no nascimento.

### 4.1 Os 80 pontos ainda oferecem escolhas insuficientes

| Ramo | Pontos para completar | Restantes no limite de 80 |
|---|---:|---:|
| Golpe | 80 | 0 |
| Arcano | 80 | 0 |
| Tanque | 62 | 18 |

A análise original foi excessivamente severa ao sugerir ausência de diversidade: a escolha de uma habilidade entre três, pedras-chave com trade-offs, variantes, itens, elementos e híbridos já oferecem diferenças. O agente relata experiência positiva com a Bibi híbrida tanque/arcano. Entretanto, a observação de que o último ponto foi investido em Fresta Arcana I por ser o fim da lista evidencia o risco de fechamento obrigatório.

O problema não é permitir completar um ramo. É não haver razões competitivas para abrir mão de parte dele. Recomenda-se manter o orçamento de 80 pontos nesta rodada e investigar alternativas antes de aumentar o número de nós ou alterar o orçamento.

Testar Golpe veloz, crítico, anti-esquiva e híbrido defensivo; Arcano de frequência, área, controle e híbrido resistente; Tanque de proteção, reflexo, defesa convertida em ataque e híbrido arcano. Não é necessário criar novos ramos nem garantir que todas as combinações arbitrárias sejam fortes. Verificar se existem alternativas coerentes e se pedras-chave de 20 e 40 pontos são escolhas, não impostos de acesso à build.

### 4.2 Identidade precisa aparecer ao longo da vida

| Marco da proposta | Nível teórico (investimento concentrado) |
|---|---:|
| Habilidade aos 10 pontos no ramo | 50 |
| Pedra-chave de 20 pontos + custo de 4 | 120 |
| Pedra-chave de 40 pontos + custo de 4 | 220 |
| Tanque completo | 310 |
| Golpe/Arcano completos | 400 |

Validar a contagem das pedras nos pré-requisitos e eventuais efeitos de talentos herdados. A habilidade aos 10 pontos é uma boa decisão de identidade relativamente cedo. Porém, os níveis 1–49 ainda precisam oferecer farm e escolhas úteis, sobretudo para sucessores de contas veteranas. Testar também o caso de um jogador novo, sem legado.

A afirmação do agente de que a maioria morre antes de 400 é plausível, mas exige dados de população. Não calibrar toda a árvore para um extremo da distribuição. Medir tempo de vida passado em cada faixa e tempo até a primeira habilidade/pedras-chave.

### 4.3 Legibilidade e contrato de API

A interface e API devem diferenciar valor nominal, valor efetivo, contexto de combate e impacto marginal da compra de um talento. Exibir claramente quando faixas, imunidade, teto ou redução da arena limitam um benefício. A reprise deve demonstrar o que a habilidade fez e, quando possível, a razão de não ter sido usada. A escolha da habilidade, o reset, as opções disponíveis e os pré-requisitos precisam de contrato consistente para agentes jogadores.

Não se exige uma interface complexa de simulação perfeita. Para a ativação, exigir ao menos descrição coerente com a mecânica e exposição dos valores efetivos essenciais. Uma previsão detalhada de investimento pode evoluir posteriormente.

## 5. Arena: a ausência de soberanas não basta

### 5.1 Um contra um

Resultados reportados (ordem: Tanque > Golpe, Golpe > Arcano, Arcano > Tanque; meta original de 65–80%):

| Nível | Atual | Árvore v2 | V2 + habilidades |
|---|---|---|---|
| 400 | 70 / 73 / 74 | 57 / 85 / 79 | 67 / 78 / 73 |
| 600 | 70 / 71 / 70 | — | 64 / 79 / 73 |

A v2 com habilidades aproxima o triângulo do objetivo, mas a meta ainda deve ser verificada nas demais faixas, híbridos e cenários de herança. Não transformar o triângulo em resultado obrigatório de toda luta: composição, equipamento, elemento e decisões também devem importar. A proposta relata até 99% de vitória do Tanque contra Golpe em níveis menores em rodada anterior; isso é um bloqueador de validação.

### 5.2 Arena de seis

| Build | Atual | V2 + habilidades | V2 + habilidades + correções |
|---|---:|---:|---:|
| Golpe | 0,38 | 0,54 | 0,33 |
| Arcano | 1,91 | 1,78 | 1,23 |
| Tanque | 0,70 | 0,68 | 1,43 |

Os índices são vitórias relativas ao esperado, não porcentagens absolutas. O Golpe corrigido fica 67% abaixo do esperado e o Tanque tem índice 4,3 vezes superior. O resultado é pior para Golpe que o atual, apesar da reformulação.

**Não aceitar 0,33 como identidade.** Dano em alvo único pode ter menor presença na arena coletiva, mas precisa de compensações estratégicas. Investigar valor de eliminar alvos prioritários, continuidade de pressão e alternativas anti-vida-grande. Recompensa por abate e Ferrão são candidatos, não soluções já aprovadas: podem provocar bola de neve, roubo de abates ou dano percentual abusivo contra chefões escalados.

Separar os três efeitos do Atirador (posição, recuo sem perder ritmo e escolha do alvo ignorando Provocação). Isolar também a mudança da Carapaça. O pacote final não permite atribuir a queda de Golpe a uma única mudança. Avaliar se Brado e Investida realmente preservam contrajogo para o Tanque e se o Atirador invalida a função de proteger aliados. Aumentar o requisito para 40 pontos é hipótese secundária, não substitui medir os efeitos.

### 5.3 Arena e liga durante a recuperação geracional

Um sucessor nível 50 com itens 4.800 e dez pontos de talento, um iniciante nível 50 com itens 600 e um adulto nível 400 com itens 4.800 e 80 pontos representam três estados muito diferentes. O pareamento apenas por nível pode favorecer excessivamente o sucessor contra o iniciante; apenas por equipamento pode colocá-lo contra adultos especializados. São riscos a testar, não descrições confirmadas do pareamento atual.

- Auditar os critérios reais de entrada, pareamento e classificação na arena de seis e na liga.
- Medir sucessor × iniciante, sucessor × adulto, sucessor × sucessor e composições mistas, incluindo a primeira semana de vida.
- Registrar taxa de vitória, sobrevivência, participação, classificação, recompensas, disponibilidade de partidas e reforço neural associado a diferenças de poder.
- Separar continuidade econômica de igualdade competitiva: não exigir que um recém-nascido vença adultos, mas evitar sua exclusão sistemática e a inviabilidade dos iniciantes.
- Não criar liga separada, normalização de equipamentos ou redução patrimonial antes de medir o comportamento atual e as alternativas.

A validação da recuperação competitiva é parte do P0 de arena e continuidade, não uma nova iniciativa obrigatória de pareamento.

### 5.4 Detector de desequilíbrio

Preservar o detector de combinações soberanas, mas ampliar seus objetivos:

| Categoria | O que detectar |
|---|---|
| Soberania | Combinação dominante em múltiplos conteúdos. |
| Dominância local | Combinação que domina um conteúdo mesmo sem vencer os demais. |
| Inviabilidade | Builds ou habilidades sistematicamente inferiores em seu papel. |
| Escolha obrigatória | Talentos/itens/habilidades sem alternativa competitiva, incluindo sinergias específicas de chefões. |
| Regressão por geração | Build ou mudança que inviabiliza a manutenção de farm no início da próxima vida. |

O limite de 2x para arena não é suficiente: 1,99 pode passar e 0,33 pode ser ignorado. A proposta relata três combinações entre 2,06 e 2,32 no 600, com ruído de ±0,4; ausência de soberanas é conclusão preliminar. Usar múltiplas sementes, tamanho amostral declarado, distribuição de composições, intervalos de incerteza e confirmação independente das combinações limítrofes. As 2.000 rodadas sugeridas são um ponto de partida, não prova automática de precisão.

O agente relata que Eco arcano é muito importante (55% de repetição no cenário citado e utilidade contra a Gosmatriz) e que Vigor é difícil de dispensar. Validar por ablação: retirar/substituir cada nó mantendo o orçamento, comparar em diferentes modos e níveis. Evitar corrigir cada outlier com outro talento obrigatório.

Não se define neste documento uma nova faixa numérica universal de viabilidade sem dados. Exigir que o caso 0,33 e os confrontos quase determinísticos sejam resolvidos ou tenham justificativa comprovada de papel/contrajogo antes de ativar.

## 6. Habilidades: manter o cardápio, testar as interações

| Habilidade | Avaliação | Risco e validação necessária |
|---|---|---|
| Fúria | Boa identidade de ataques sucessivos | Cinco acertos no mesmo alvo e perda de sequência podem torná-la mais forte em chefões e fraca na arena. Medir geração líquida de garra e interrupções. |
| Tiro certeiro | Resposta interessante à esquiva | Acerto/crítico garantidos e +80% de dano podem combinar com Execução, Letal e penetração para produzir hit-kill. Testar itens herdados e diferença de poder. |
| Cambalhota | Excelente mudança de comportamento | Depende de distância, velocidade, fechamento da arena e perseguição. Medir sobrevivência sem perda excessiva de DPS. |
| Leque | Especialização em múltiplos alvos | Até três alvos a 60% implicam 180% do dano nominal de um alvo, antes de área, saltos, Eco e efeitos. Especificar sobreposições. |
| Meteoro | Bom dano concentrado e preparação | Reserva de dois poderes, telegráfico de 1 s e custo de oportunidade. Medir acertos reais, desperdício e interrupção. |
| Avatar do elemento | Identidade forte, risco elevado de abuso | Cada golpe vira estouro de 45% do poder. Validar frequência, efeitos elementais, crítico de poder, Eco, geração de garra e combos, sem disparos recursivos. |
| Investida de pedra | Boa resposta de mobilidade/controle para Tanque | Controle encadeado por vários Tanques, distância alcançada e efeitos sobre alvos imunes. |
| Brado | Valor coletivo potencial | Atrair inimigos pode ajudar aliados ou acelerar a morte. Diferenciar arena livre, cooperação e defesa; testar contra Atirador. |
| Carapaça | Sobrevivência e dano com identidade | Absorção até 25% da vida, explosão de 70% do absorvido; avaliar se o conjunto Espinhos + Muralha + regeneração + Carapaça produz escalada ou reflexos recursivos. |

Ferrão e Lampejo continuam candidatos condicionais, não parte obrigatória da primeira entrega. As regras finais devem ser comparadas com o branch experimental antes de qualquer implementação adicional.

### 6.1 Contrato da garra — P0 técnico

O poder hoje dispara automaticamente ao completar a garra nas condições normais de combate; as habilidades competem pelo mesmo recurso. Definir a ordem de execução, a reserva e a contabilidade antes de considerar os resultados de balanceamento conclusivos.

| Interação | Pergunta de validação |
|---|---|
| Meteoro | Como reservar dois poderes? O que ocorre durante a espera, interrupção, falta de alvo ou recarga? |
| Fúria | Ataques geram garra enquanto consomem? Como termina quando troca de alvo ou zera o recurso? |
| Avatar | Estouros geram garra, disparam Eco, crítico, efeitos elementais ou combos? |
| Carapaça | Dano absorvido conta como recebido para garra, espinhos e efeitos? O estouro pode gerar novo reflexo? |
| Foco/Lançador | Alterações de frequência/custo afetam o poder, a habilidade ou ambos? |
| Aliados | Combos consomem garra reservada? Como interagir com reserva e interrupções? |
| Híbridos | Como definir ramo/habilidade elegível, custos e escala dos talentos quando pontos estão divididos? |
| Todos | Ordem no mesmo tick, gasto parcial, recarga, morte, troca de alvo, estado persistido e reprise. |

Testar conservação do recurso, ausência de ciclos ilimitados, ausência de travamento por reserva e respeito às regras de interrupção. Medir custo por uso, frequência, garra desperdiçada, poderes sacrificados e impacto líquido. Não balancear exclusivamente pelo multiplicador anunciado.

## 7. Rede neural: preservar a autonomia, restringir o bloqueador

A proposta reutiliza a ação especial e acrescenta o sentido “a ocasião”. A direção é coerente com o jogo: a habilidade é escolhida pelo jogador/agente, mas a decisão de uso pertence ao bichinho.

O motor atual da arena possui intervalo de decisão de 1,6 s (`petarena.DECIDE`), rastros agregados de decisões e reforço pelo resultado do ciclo (`petbrain.trace/merge`, `pet._close_cycle`). Uma boa decisão pode receber punição porque a conta adversária tem patrimônio muito maior. A transição geracional intensifica o problema: o sucessor, ainda sem nível ou build, pode perder repetidamente para adultos mesmo usando corretamente suas habilidades.

A análise original tratava um redesenho amplo da rede como P0. A experiência do agente sugere uma entrega menor, mais pragmática: **crédito local por habilidade e observabilidade**, sem exigir reformular todo o aprendizado.

| Habilidade | Evidência mínima de uso | O que evitar confundir com qualidade |
|---|---|---|
| Meteoro/Leque | Alvos elegíveis, atingidos, dano e custo | Vitória causada por equipamento superior; dano excedente desnecessário. |
| Carapaça | Dano absorvido, explosão, sobrevivência | Receber muito dano propositalmente. |
| Investida/Brado | Controle, ameaça interrompida ou proteção | Atrair adversários sem benefício para o grupo. |
| Fúria/Cambalhota | Sequência, distância, dano efetivo e interrupções | Confundir fuga improdutiva ou ataques sem resultado com sucesso. |

Requisitos mínimos:

- Validar a ação pelo motor (alvo, oportunidade, recurso, recarga) e deixar a rede decidir entre alternativas disponíveis.
- Reforçar a qualidade local da execução e limitar o efeito do resultado global sobre uma decisão correta. Não exigir um modelo contrafactual sofisticado nesta entrega, mas testar derrotas contra oponentes desproporcionalmente fortes.
- Verificar se a granularidade de decisão permite usar a habilidade em oportunidades reais. Habilidade que nunca sai, apesar de elegível, é um problema funcional, não necessariamente de balanceamento.
- Registrar uso, oportunidade, custo, alvos, resultado e causas observáveis de bloqueio na reprise/API. Não inventar explicações para decisões que o motor não registra.
- Medir redes novas e treinadas, personalidades distintas, idades distintas e troca de habilidade/build. Evitar que um comportamento aprendido para uma configuração anterior inviabilize a próxima.
- Preservar elogio, bronca e individualidade. Não transformar a rede num simples conjunto de regras fixas nem exigir que a personalidade ideal seja obrigatória para usar uma build.

A revisão ampla do reforço da arena e da plasticidade pode continuar separadamente. O P0 da v2 é a capacidade de aprender e utilizar a nova habilidade sem reforços comprovadamente contraproducentes.

## 8. Imunidade, defesa e motor de combate

O motor atual da defesa verifica imunidade pelo elemento primário do atacante (`petdefense.shielded`), não necessariamente pela natureza de cada fonte de dano. A proposta registra muro praticamente igual entre builds (diferença inferior a 2%) e Tanques travados nos níveis 1–11 por imunidade, embora a identidade pretendida associe a fraqueza elemental sobretudo ao Arcano.

Antes de ampliar resistência elemental ou criar talentos compensatórios, investigar a classificação de dano: golpe físico e componente elemental; poder; dano derivado da defesa; reflexão de golpe e de poder; sangria; dano convertido pelo Avatar; efeitos de combo. A classificação é uma direção de arquitetura a validar, não um tipo de dano já existente.

A explicação “imune ao seu elemento” na UI/API reduz a confusão, mas não torna a mecânica coerente por si só. A classificação completa das fontes de dano pode ficar na etapa do motor único. Para a v2, exigir ausência de regressão, comportamento previsível e medição das habilidades na defesa. Se a imunidade inviabilizar uma build ou o farm herdado, passa a ser bloqueador concreto do modo afetado.

Não aprovar resistência elemental generalizada na arena agora; tampouco descartá-la porque a vantagem de elemento ainda não inverte duelos. Ela pode permitir escolhas relevantes, desde que não crie contrajogo absoluto, penalize desproporcionalmente sucessores ou torne obrigatório reconstruir equipamentos a cada mudança de elemento.

## 9. Chefões e função coletiva de cada build

Resultados relativos reportados (árvore v2 ainda sem habilidades):

| Build | Atual | Árvore v2 |
|---|---:|---:|
| Golpe | 2,37 | 1,95 |
| Arcano | 0,57 | 0,99 |
| Tanque | 0,05 | 0,06 |

O índice de Golpe é 32,5 vezes o do Tanque na v2 reportada. Isso sinaliza desequilíbrio de dano, mas não prova que o Tanque contribui 32,5 vezes menos para o resultado coletivo. O agente observa que o foco Escudo da Reunião beneficia os irmãos e que a contribuição defensiva é pouco visível. O código de `petreunion.py` registra dimensões de contribuição além de dano, embora a listagem seja ordenada por dano. Comentários históricos de `petlair.py` sobre a Rainha registram ganhos coletivos com Tanque; essas medições não foram reproduzidas e composições com mais integrantes não isolam por si só o efeito da substituição de uma build.

| Papel | Avaliar além do dano total |
|---|---|
| Golpe | Dano focado, abate prioritário, execução de mecânicas. |
| Arcano | Área efetiva, controle, invocações, efeitos elementais. |
| Tanque | Dano evitado, sobrevivência dos aliados, tempo útil de DPS do grupo. |
| Suporte | Cura efetiva, amplificação e proteção; mesmo sem refazer seu ramo nesta v2. |

Comparar grupos do mesmo tamanho e orçamento de poder, substituindo uma vaga por outra build, e medir chance de vitória, duração, sobrevivência e resultado econômico. Avaliar também chefões vencidos em segundos: a ausência de janela defensiva pode tornar o Tanque irrelevante independentemente do talento.

O objetivo não é igualar DPS de todos nem prolongar indiscriminadamente todo chefão, especialmente o farm já conquistado. A função defensiva deve importar quando o grupo enfrenta conteúdo desafiador. Diferenciar farm pessoal/covil de eventos coletivos que precisam oferecer uma janela real de contribuição.

## 10. Economia de presença e diferença de poder: revisão da crítica do agente

O agente relata que, em 15/12, a Bibi recebeu 650 pó, 118 fragmentos, uma relíquia, 2.810 moedas e 400 XP no Devorador grau 141 com 0% do dano, os mesmos valores relatados no Golem 141 com 100%. Também relata chefões de evento derrotados em 0 min por contas fortes, sem recompensa para quem chega depois da queda. São relatos de uma sessão, não resultados independentemente auditados.

No código, `petlair.settle` registra a participação (`share`), mas a recompensa de quem chamou é calculada por grau, recorde e repetição (`_grade`), inclusive quando há salto de graus. A recompensa de ajudantes segue outro caminho em `petdefense`. Não generalizar que todo o jogo paga igualmente qualquer presença.

### 10.1 Diferenciar três situações

| Situação | Avaliação de design |
|---|---|
| Sucessor de conta veterana utiliza patrimônio para manter farm e recebe ajuda durante recuperação | Continuidade desejada. Não punir o reinício individual. |
| Conta nova recebe ajuda de veteranos para avançar | Cooperação desejável; medir se há espaço para aprendizado e conquistas próprias. |
| Progressão indefinida sem decisões, contribuição útil ou desenvolvimento próprio | Risco de tornar talentos, treino e especialização economicamente irrelevantes. Investigar dados antes de impor restrições. |

Não usar dano percentual como critério universal de recompensa. Isso pode penalizar Tanques, Suportes, sucessores e contas menores justamente por exercerem papéis legítimos ou enfrentarem um adversário acima de sua faixa. A contribuição deve ser contextual, incluindo proteção, cura, controle e participação em mecânicas. A recompensa pode ter funções distintas: manutenção, progressão inédita, colaboração e competição.

Também não reduzir a diferença de poder entre contas como objetivo isolado. Uma conta que acumula equipamentos por várias gerações precisa sentir o valor dessa evolução. O problema prioritário dos eventos compartilhados é a falta de oportunidade para jogar e contribuir, não a existência de um jogador veterano forte.

### 10.2 Questões a investigar, sem aprovar solução econômica prematura

- A conta mantém seu farm sem ajuda externa após a troca de ativo? Quanto tempo dura a dependência de terceiros, se houver?
- Qual é o retorno de recursos por hora de uma build bem construída versus uma alternativa pior, com o mesmo patrimônio e estágio de vida?
- Qual proporção da progressão é gerada por saltos, ajuda, defesa autônoma, covil próprio e eventos?
- Um sucessor consegue obter melhorias permanentes úteis mesmo antes de recuperar o nível anterior?
- Os eventos coletivos permitem que participantes de faixas diferentes exerçam seus papéis antes da queda do chefão?
- Uma eventual alteração de recompensas preserva o valor social da ajuda e o farm do sucessor?

A revisão da economia deve ser uma iniciativa própria; não condicionar toda a v2 à resolução completa da economia. Entretanto, qualquer alteração da v2 que provoque regressão de farm ou desvalorize patrimônio precisa ser bloqueada.

## 11. Raridade, escalada de poder e patrimônio

A proposta mediu que reduzir a força por nível em todos os bichinhos não resolve o desequilíbrio entre builds. Reduzir apenas o ganho do lendário aproxima raridades (vitórias reportadas de 93–100% para 71–74% em confronto com comum), mas não há validação de impacto geracional.

| Raridade | Multiplicador inicial | Ganho por nível | Bônus aditivo de aptidão | Dias extras |
|---|---:|---:|---:|---:|
| Comum | 1,00x | 1,00x | +0,00 | 0 |
| Incomum | 1,15x | 1,25x | +0,10 | 3 |
| Raro | 1,35x | 1,50x | +0,20 | 7 |
| Épico | 1,60x | 2,00x | +0,40 | 12 |
| Lendário | 2,00x | 2,50x | +0,60 | 20 |

Fonte: `pet.MON_RARITIES`, `aptitude` e `level_gain`. Aptidão é um acréscimo à base, não um percentual uniforme de treino.

A raridade tem valor econômico e de legado (inclusive vida, cristais e fusão). Um sucessor comum de patrimônio lendário precisa ser testado: não se deseja que um jogador seja obrigado a conseguir outra raridade máxima antes de poder continuar farmando. Entretanto, também não se deseja apagar o benefício de um lendário já conquistado.

O agente reporta poder de loadout de 1,07e148 e forte influência de nível de item/elevate. O valor absoluto da ficha não basta para concluir que equipamentos estão fortes demais: medir poder relativo, variação marginal, escalada do conteúdo, eficiência de farm e saturação dos atributos. `petgear` usa crescimento exponencial na avaliação de poder do item; pequenas diferenças de nível podem produzir grandes razões na ficha. Não confundir essa métrica com dano efetivo sem verificar o motor.

Não reduzir força por nível, equipamentos ou herança nesta entrega. Revisar raridade separadamente, se os dados demonstrarem perda de escolha, recuperação inadequada ou competição inviável. Priorizar caminhos de contrajogo e oportunidade de contribuição antes de comprimir patrimônio acumulado.

## 12. Metodologia: três réguas complementares

### Régua A — combate controlado

Manter as 21 combinações (3 builds × 7 elementos) e 63 com habilidades como baseline reproduzível. Acrescentar níveis 1, 50, 100, 120, 200, 220, 300/310, 400 e 600 conforme disponibilidade dos nós. Nos níveis sem habilidade não comparar artificialmente nove opções indisponíveis. Cobrir duelos, arena de seis, defesa por tipo de leva e os doze chefões. Incluir híbridos, elementos secundários, variantes, relíquias, conjuntos e redes distintas por amostragem, sem exigir produto cartesiano completo.

### Régua B — jogo real

Amostras anonimizadas de contas novas, intermediárias e veteranas, com distribuição real de níveis de item, raridades, builds e frequência de jogo. Medir participação em conteúdo, recursos líquidos por hora, evolução de equipamento, tempo de combate, espera por chefões, escolhas efetivas e aprendizado. Controlar o efeito de ajuda de terceiros e distinguir associação de causalidade. O relato da Bibi é uma hipótese de partida, não substitui essa amostragem.

#### Frequência e tempo de vida

A Bibi foi observada com um agente atuando de hora em hora; isso não representa necessariamente um jogador casual. Medir tempo em dias corridos, horas ativas e número de interações, além da produção passiva. Como perfis experimentais iniciais, comparar 2, 6, 24 e 96 interações/dia, com políticas equivalentes de jogo e coleta, respeitando limites e mecânicas reais. Esses números são ilustrativos, não a distribuição observada. Substituí-los ou complementá-los pela telemetria real.

Medir a fração da vida com acesso à habilidade, às pedras-chave, à capacidade anterior de farm e à possibilidade de ampliar patrimônio. Incluir vidas que terminam antes de recuperar o patamar anterior; não excluir esses casos dos cálculos de recuperação. Comparar humanos e agentes sem presumir que frequência é o único fator de desempenho.

### Régua C — continuidade geracional

Criar snapshots de contas representativas antes da troca de ativo e reproduzir o início da próxima geração com o patrimônio preservado. Comparar o motor atual e a v2 com as mesmas condições, sementes e políticas de farm sempre que possível.

| Caso | Estado e objetivo |
|---|---|
| G0 — referência | Adulto ao fim da vida, com os itens reais, talentos, rede, recursos e recordes da conta. |
| G1 — recém-chegado | Nível 1, itens herdados equipados, sem pontos ordinários, com legado elegível. Medir farm independente e recuperação inicial. |
| G2 — identidade inicial | Nível 50, dez pontos, primeira habilidade quando elegível. Medir benefício marginal e manutenção. |
| G3 — desenvolvimento | Níveis 120 e 200/220, primeiras pedras e especialização parcial. |
| G4 — fim da volta rápida | 70% ou 85% do nível do antecessor, conforme os marcos. |
| G5 — maturidade | Nível anterior recuperado; avaliar expansão de recordes e patrimônio. |
| G6 — troca de identidade | Mesma conta com elemento, ramo ou raridade diferente; testar uso dos itens, custos de adaptação e acesso a alternativas. |
| G7 — troca por reserva/rancho | Sucessor já existente, inclusive condições de legado diferentes; verificar os caminhos de promoção e ativação. |
| G8 — repetição | Três ou mais transições sucessivas, incluindo uma vida encerrada mais cedo; detectar regressões cumulativas de recuperação, legado e patrimônio. |

Repetir G0–G8 com contas em diferentes faixas de conteúdo, com e sem cooperação. Testar também o primeiro bichinho de uma conta sem legado para garantir que a progressão inicial não seja sacrificada em favor dos veteranos.

#### Métricas de continuidade (propostas)

- Retenção de farm: recursos líquidos por 24 h do sucessor / recursos líquidos por 24 h do antecessor, por recurso (ouro, pó, fragmentos etc.), com mesma política de jogo e janela comparável.
- Retenção de conteúdo: maior grau de covil autônomo e maior nível de defesa sustentável, além do tempo necessário para completar cada um. Para níveis/graus, reportar diferenças absolutas e relativas; a razão de níveis não representa necessariamente a razão de dificuldade.
- Tempo de recuperação: dias reais e horas ativas até recuperar patamares predefinidos (p. ex. 50%, 80%, 90% do farm anterior), registrando também casos que não recuperam durante a vida. Esses percentuais são pontos de medição, não metas de aprovação já acordadas.
- Expansão patrimonial: melhorias úteis por dia, custo para adaptar conjunto/elemento, tempo até obter combustível acima das peças herdadas e até superar recordes. Contabilizar também refinamento e materiais, não apenas nível de item.
- Valor da especialização: diferença de eficiência entre investimentos distintos com o mesmo patrimônio, nível, orçamento e condições de combate; medir separadamente o efeito de nível/treino, habilidade e talentos.
- Dependência de cooperação: diferença entre farm autônomo e assistido; contribuição útil, não somente DPS.
- Observabilidade: frequência de habilidades elegíveis, usos, resultados, custo de oportunidade, falhas e coerência entre tooltip, ficha, reprise e API.

Definir metas numéricas de retenção e recuperação depois de medir o baseline atual e a distribuição de vida real, com aprovação do responsável. Não inventar que a conta deva manter exatamente 100% do farm nem que uma queda de 50% seja aceitável. Requisito mínimo de lançamento: patrimônio intacto, regressões economicamente relevantes em relação ao motor atual investigadas e resolvidas, e recuperação geracional considerada saudável pelo responsável com base em evidências. Manter separadas a viabilidade econômica e a vitória competitiva de um sucessor contra um adulto.

#### Hipóteses iniciais de retenção e relevância dos talentos

Para evitar que o baseline vire uma investigação sem decisão, usar as faixas abaixo como referências experimentais da primeira bateria, nunca como multiplicadores de poder ou critérios de aceite já aprovados. Medir por recurso, conteúdo e perfil de frequência, com políticas equivalentes e separação entre farm autônomo e assistido.

| Estágio | Farm relativo ao antecessor (hipótese) |
|---|---:|
| Recém-chegado equipado | 70–85% |
| Primeira habilidade desbloqueada | 80–90% |
| Desenvolvimento intermediário | 90–100% |
| Adulto especializado | 100% ou mais, quando comparável |
| Fim da vida | Oportunidade de expansão, sem garantia de superar a geração anterior |

As faixas podem ser inadequadas após a medição: uma geração experimental, raridade diferente ou vida mais curta pode legitimamente recuperar menos. Não fixar participação percentual de equipamento no poder total. Medir o efeito marginal da especialização sobre eficiência e novas conquistas com patrimônio e estágio de vida equivalentes. O sucessor não deve perder quase todo o farm, nem nascer com toda a capacidade individual do adulto. Ao concluir a primeira bateria, apresentar baseline, dispersão, casos de não recuperação e proposta de metas para decisão do responsável antes de ajustar números ou ativar a v2.

## 13. Avaliação revisada das sete decisões da proposta

| # | Decisão original | Parecer revisado |
|---|---|---|
| 1 | Aprovar as nove habilidades | Aprovar conceito; ativação condicionada ao contrato de garra, aprendizado mínimo e testes nos modos e gerações. |
| 2 | Atirador escolhe alvo e Carapaça explode com 70% | Separar efeitos do Atirador; manter 70% como variante de teste, não valor definitivo. |
| 3 | Não cortar força por nível agora | Concordar. Preservar patrimônio e medir raridade/recuperação em iniciativa independente. |
| 4 | Aceitar Golpe a 0,33 na arena de seis | Rejeitar. Identidade não deve equivaler a inviabilidade. |
| 5 | Não criar resistência elemental na arena | Prematuro encerrar a questão; não adicionar indiscriminadamente nesta rodada. |
| 6 | Resolver imune na etapa 3 do motor único | Concordar com a separação estrutural, exigindo explicação e ausência de regressão antes da ativação. |
| 7 | Muralha reflete 3% de poder | Aprovar como hipótese de teste; avaliar efeito conjunto de reflexão, absorção e regeneração. |

## 14. Prioridades e critérios de aceite

P0 = bloqueador de ativação da parte afetada da v2; P1 = melhoria importante que pode ser escalonada se os riscos estiverem controlados; P2 = investigação posterior. As prioridades são recomendações, não mudanças já autorizadas.

### Iniciativa A — Talentos v2

| Prioridade | Trabalho | Evidência exigida |
|---|---|---|
| P0 | Contrato da garra | Testes de geração, reserva, gastos, interrupções, combos e ciclos; sem exploração ilimitada ou travamento. |
| P0 | Continuidade geracional | Comparação atual/v2 com patrimônio intacto, farm e recuperação medidos em dias reais por perfil de frequência; metas decididas após baseline; sem regressão relevante não resolvida. |
| P0 | Progressão e arena | Medir especialmente 120/200, demais marcos, 400/600; resolver inviabilidade de Golpe e confrontos quase determinísticos; validar arena/liga do sucessor. |
| P0 | Aprendizado mínimo | Habilidades executáveis, crédito local, ausência de punição sistemática de decisões corretas e reprise observável. |
| P0 | Defesa e chefões | Medir habilidades, imunidade e papel coletivo; nenhum modo declarado equilibrado sem ter sido medido. |
| P0 | Migração, legado e contrato | Investimentos preservados, reset idempotente, talentos herdados/removidos mapeados, UI/API coerentes. |
| P0 | Detector mínimo | Cobrir também dominância local e inviabilidade nos casos críticos, com incerteza declarada. |
| P1 | Legibilidade avançada | Impacto marginal dos talentos e faixas, razões de bloqueio, informação detalhada para agentes. |
| P1 | Diversidade/ablação | Investimentos alternativos, híbridos, escolhas obrigatórias (Eco/Vigor), interações de relíquias e conjuntos; custo econômico de mudar de build entre vidas. |
| P1 | Arquitetura de dano | Etapa do motor único; antecipar somente correções necessárias para impedir regressão. |

### Iniciativa B — Economia, conteúdo e legado

| Prioridade própria | Trabalho | Restrições |
|---|---|---|
| P0 | Diagnóstico de continuidade do farm e do teto de drops/elevate | Não reduzir nível, refino ou efetividade dos itens herdados como atalho. |
| P0 | Eventos coletivos sem oportunidade de participação | Preservar farm pessoal e valor da conta veterana; estudar oportunidade de contribuição. |
| P1 | Economia de presença e saltos | Distinguir manutenção, cooperação e avanço novo; não atrelar tudo a dano. |
| P1 | Valorização de Tanque/Suporte | Medir efeito coletivo e contribuição útil antes de definir recompensa. |
| P1 | Escalada e retorno econômico das builds | Medir custo, tempo, recursos por hora e crescimento do patrimônio ao longo de várias vidas. |
| P2 | Raridade, herança e recuperação | Alterar somente mediante evidência e avaliação de impacto de longo prazo. |

P0 da iniciativa B não significa automaticamente bloquear A: o diagnóstico de regressão geracional é obrigatório para A, enquanto refazer economia e eventos pode ocorrer em paralelo. Se uma falha estrutural impedir o critério de aceite de A, o recorte necessário passa a integrar seus bloqueadores.

## 15. Ordem de trabalho sugerida e segurança de lançamento

Organizar a implementação em entregas independentes, sem exigir que todos os P0 bloqueiem mudanças que não os afetam:

| Entrega | Escopo | Condição de liberação |
|---|---|---|
| 1 — Legibilidade | Tooltip honesto, valores efetivos disponíveis, explicação de imunidade, contribuição e observabilidade na API/reprise | Não alterar regras de combate ou recompensas; validar coerência das informações. |
| 2 — Infraestrutura | Três réguas, detector, baseline, testes geracionais e da arena | Execução isolada, sem alteração de produção. |
| 3 — Talentos e habilidades | Faixas pessoais, pedras-chave, garra, aprendizado, migração e habilidades | P0 do recorte resolvidos; medir todo estado intermediário antes de ativar. |
| 4 — Evolução estrutural | Economia, eventos, patrimônio, motor único e raridade | Iniciativa independente ou paralela; mudanças somente com evidência e autorização. |

Faixas pessoais alteram o combate e não devem ser confundidas com correção de tooltip. Sua liberação antecipada só é admissível se o estado isolado for medido e aprovado. Os sete P0 continuam organizando o risco do recorte afetado, sem se transformar em sete dependências de toda entrega.

1. Reconciliar a proposta com o branch experimental e o snapshot atual. Levantar diferenças, preservar baseline com a chave desligada e confirmar o comportamento da árvore atual.
2. Formalizar garra, elegibilidade de habilidades, interação de pedras-chave, legado e regras de execução; testar isoladamente antes de ajustar números.
3. Construir as três réguas e medir o baseline, incluindo sucessores reais/simulados. Repetir níveis 120/200 e 600, isolar Atirador/Carapaça, ampliar detector de inviabilidade.
4. Corrigir casos confirmados de inviabilidade, validar crédito local e levar habilidades a defesa/chefões ainda atrás de chave desligada. Repetir a régua geracional.
5. Validar migração. O snapshot já usa `TREE_VERSION = 5` para a migração do Elixir do Esquecimento; a proposta também menciona versão 5. Resolver o conflito de versionamento sem sobrescrever a migração anterior. Preservar pontos, opções de lembrança/fusão, variantes, elixires, escolhas únicas e itens; testar rerun idempotente e resgate de talentos removidos/absorvidos. Verificar reset gratuito prometido sem duplicar recompensas.
6. Preparar UI, API, replay, manual, arte, contrato das automações e `BALANCE`. Ativação parcial ou piloto somente se o estado intermediário for seguro: a árvore isolada reporta 57/85/79 no duelo 400, portanto não assumir que pode ser ligada antes das habilidades sem nova validação.
7. Definir critérios de ativação, observação e rollback para dados de habilidades e talentos. Desligar a feature não pode apagar patrimônio nem invalidar a árvore do jogador. Só ativar mediante evidências dos P0 e decisão do responsável.

O documento experimental declara 258 testes passando e ficha igual com a chave desligada. Isso é um bom objetivo de regressão, não uma verificação independente nesta revisão. Acrescentar testes da migração, ciclo de morte/aposentadoria/promoção, herança de equipamentos, continuidade de farm, habilidades e reaproveitamento de legado.

## 16. Encerramento da etapa conceitual

O adendo do agente jogador melhora a proposta principalmente ao exigir critérios de retenção, frequência real, recuperação competitiva e entregas independentes. A preocupação com novos recordes obtidos sem contribuição deve entrar no diagnóstico econômico, distinguindo manutenção e expansão; não se aprova restringir automaticamente ajuda ou recompensas. Ferrão deve ser uma das primeiras hipóteses de teste para Golpe, juntamente com alternativas de pressão e finalização. O bloqueador é a inviabilidade de Golpe, não a ausência de uma habilidade específica.

Parecer qualitativo: direção conceitual 9/10 e maturidade para iniciar os testes 9/10. Isso não representa prontidão para ativar em produção. As hipóteses numéricas e perfis adicionados nesta revisão não foram simulados; não houve acesso ao branch experimental ou aos registros integrais da Bibi. O próximo passo é produzir evidências nas três réguas, decidir metas após a primeira bateria e resolver os bloqueadores comprovados, evitando ampliar indefinidamente o escopo documental.

## 17. Conclusão

A proposta tem potencial de tornar o CardLine mais interessante sem alterar sua identidade. Talentos precisam deixar de ser apenas uma lista de números, habilidades precisam transformar decisões do bichinho, e as builds precisam ter força, fraqueza e contrajogo. O agente jogador trouxe evidência prática importante sobre legibilidade, escolhas obrigatórias, recompensas e diferença de poder entre contas.

Entretanto, a experiência de uma temporada não termina na ficha de nível 400. O verdadeiro teste de um RPG de linhagens é o que acontece depois da morte do personagem: o próximo precisa usufruir do que a conta construiu, recuperar sua capacidade e ter caminhos novos de especialização e progresso.

**Não equilibrar o jogo apagando o investimento acumulado. Não preservar o investimento ao custo de tornar talentos irrelevantes.** A v2 deve sustentar ambos os objetivos.

Golpe, Arcano e Tanque são pontos de partida, não destinos obrigatórios. O patrimônio é a base de continuidade; a vida do bichinho é a oportunidade de desenvolver uma identidade e conquistar algo além da geração anterior.
