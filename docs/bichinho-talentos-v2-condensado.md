# Talentos v2 e as habilidades: tudo num arquivo (15/12/2026)

> **Proposta, ainda desligada no jogo.** Tudo está no código, atrás de uma chave desligada (`cardline/petskills.py`, `ON = False`),
> no branch `talentos-refazer` (commits `1c7431e`, `4840f64`, `abc8337`, `f898f28`, sem push). Com a chave desligada, a luta é a de
> hoje: a ficha sai igual, linha por linha, e os testes do bichinho passam (258). O detalhe completo, com as fontes, está em
> `docs/bichinho-talentos-v2.md`.

## 0. O que já foi decidido e o que falta

**Decidido (15/12):**
- o pacote da árvore;
- a segunda habilidade por build;
- medir tudo antes de ligar, com a régua equilibrada;
- nenhuma combinação soberana na arena, na defesa e nos chefões; quando aparecer uma, a correção é um talento para outra build ou
  o ajuste de um talento.

**Para decidir agora:**

| # | Decisão | Recomendação |
|---|---|---|
| 1 | O cardápio das 9 habilidades (seção 4) | Sim, como está |
| 2 | As duas correções do detector: o Atirador escolhe o alvo e a Carapaça estoura com 70% | Sim |
| 3 | Cortar a força por nível (do lendário ou de todos) | Não agora: não equilibra builds, só encurta a distância entre raridades (seção 6.5) |
| 4 | O golpe fraco na arena de seis (0,33 do esperado) | Aceitar por ora como identidade e rever depois das habilidades na defesa e nos chefões |
| 5 | Resistência ao elemento na arena | Não criar: o elemento a favor não vira nenhum par (seção 6.2) |
| 6 | O imune da defesa pune o tanque, e não o arcano | Decidir junto com a etapa 3 do motor único |
| 7 | A Muralha (o tanque devolve 3% do poder; é um reflexo novo) ou a Precisão do golpe no lugar | A Muralha com 3% |

## 1. O pedido

- **Golpe:** ataca muito rápido, um alvo só, com dano de crítico expressivo, quase sempre de longe. Sofre com muita defesa ou
  esquiva no alvo.
- **Arcano:** muita magia em área, de longe. Vence quem tem muita defesa e sofre com imunidade ou resistência alta ao elemento.
- **Tanque:** resiste muito e puxa os inimigos para ele. O dano vem de itens que usam a defesa, do reflexo ou de builds híbridas
  com magias. Sem dano grande, sofre para matar quem se cura ou tem muita vida.
- **Suporte:** fica para depois.
- **Talentos fortes** podem pedir um investimento mínimo no ramo.
- **A segunda habilidade:** gasta garra, e a rede decide quando alternar. Na segunda rodada você pediu habilidades que mudem o
  jeito de lutar, e não "+x%" (o multicast, a fúria, o dash que atordoa), com ou sem recarga, nó único ou com graus.

## 2. Por que os talentos ficaram apagados (medido)

**Três reduções em cima de cada talento:**
- o peso do grau (o V rende 2,2 vezes o I);
- a potência da arena (o que multiplica o golpe, o ritmo e a vida vale à 0,7; o poder, à 0,65; o alcance, à 0,5). Desde 14/12 a
  defesa luta assim também;
- as faixas do crítico, do ritmo e do alcance. Os itens sobem todas as forças, então todo mundo chega na faixa cara.

| Talento (grau V) | O texto promete | O que chega na ficha do 400 |
|---|---|---|
| Certeiro | +22 de crítico | **+2** (65% contra 63% dos outros, já com o Caçador) |
| Olho de águia | +78% de alcance | +19% (34,5 contra 29) |
| Ímpeto | +36% de ritmo | +24% (2,58 golpes/s contra 2,00) |

**No 400 ninguém escolhe:** os 80 pontos fecham o ramo inteiro.
- O que pesa é dano bruto ou vida: o Firme e o Letal no golpe, o Canalizar e o Brilho no arcano, o Vigor (−48 sem ele) e os
  Espinhos no tanque.
- O que é identidade não pesa: o Certeiro, a Águia, a Vastidão e o Transbordo mexem de 0 a 8 pontos.
- O Foco atrapalha no 400: o ramo vence 5 a 6 pontos a mais sem ele.
- No tanque, cinco de nove talentos não mudam nada. Nos bichinhos de verdade, 15 de 22 talentos de tanque são a Casca e o Vigor.

**A arena de seis (hoje):**
- no 400, o arcano vence 70%, o tanque 23% e o golpe 7%;
- todo mundo bate da mesma distância, de 0,72 a 0,82 do próprio alcance;
- o poder do arcano pega só 1,2 a 1,5 alvo, mas sai de 58 a 74 vezes por minuto;
- o tanque já puxa (atrai 60% dos golpes) e já bate com os espinhos (40% do dano dele).

**A defesa não separa as builds:** o muro das três fica a menos de 2% uma da outra, com qualquer leva. A casca da defesa é uma
fração fixa, que pega o golpe e o poder do mesmo jeito.

## 3. A árvore v2 (você aprovou o pacote)

**As regras:**
- **Faixa pessoal:** o talento alarga a faixa do crítico e do alcance só de quem investe. A pressa do Ímpeto e o alcance da Águia
  valem inteiros, sem a potência da arena.
- **Pedras-chave:** duas por ramo, uma pedindo 20 pontos no ramo e outra 40, a 4 pontos cada. Mudam uma regra e cobram por isso.
- **Grau III de um talento de outro ramo pede 20 pontos naquele ramo** (as camadas do WoW clássico). Sem essa trava, o golpe com
  Vigor derrubou o tanque contra o golpe para 33%.
- **O ramo puro fecha nos 80.** O tanque fecha com 62 e sobram 18 para as magias: o híbrido.
- **Ficam:** os graus I a V, os nós de atributo, as variantes do V e o refazer.

**Golpe:**

| Talento | Na v2 |
|---|---|
| Firme, Letal | iguais |
| Ímpeto | pressa +20% inteira, golpe 8% menor (mais golpes, menores, que sentem mais a casca) |
| Certeiro | +5 de crítico e a faixa do crítico 5 pontos mais larga |
| Olho de águia | alcance +15% inteiro e a faixa do alcance mais larga |
| Ponta da Lança | 0,22 (V: 48%) |
| Duplo | absorve o Ritmo de Caça (1 em 10 dobra, e os acertos seguidos no mesmo alvo somam) |
| Sangria | absorve o Talho Rápido |
| **Atirador** (pedra, 20) | fica na ponta do alcance e recua sem perder o ritmo; colado, bate 30% menos; **escolhe o alvo** (não cai na Provocação e vai no mais frágil) |
| **Execução** (pedra, 40) | crítico +60%, vida −10% |
| *Precisão* (alternativa à Execução) | nunca erra e nunca crita (a resposta ao esquivo); ainda não medida |

**Arcano:**

| Talento | Na v2 |
|---|---|
| Canalizar | absorve o Brilho: poder +75%, golpe −20% |
| Eco, Foco, Fresta, Vastidão, o do elemento, Selo, Transbordo | iguais (o Selo é o candidato a sair) |
| Alento arcano | sai (2 bichinhos têm; os pontos voltam) |
| **Lançador** (pedra, 20) | conjura 50% mais vezes, cada estouro 15% menor |
| **Sobrecarga** (pedra, 40) | o poder crita (metade da chance do crítico), vida −10% |

**Tanque:**

| Talento | Na v2 |
|---|---|
| Casca, Espinhos, Provocar, Guarda arcana | iguais (os Espinhos não mudam: a sua trava de 11/12) |
| Vigor | absorve a Retomada |
| Pele gelada | absorve a Pele de pedra |
| Aparo | sai e vira o Bastião |
| **Bastião** (pedra, 20) | o golpe soma 40% da defesa; bate 15% mais devagar |
| **Muralha** (pedra, 40) | devolve 3% do poder; bate 10% mais devagar (com 15%, o tanque vencia as duas builds) |

**Suporte:** fica como está.

**A migração:** a árvore sobe de versão (`TREE_VERSION` 5) com um refazer completo grátis, como o de 03/12. Os pontos dos talentos
absorvidos vão para o que ficou, e os dos que saem voltam livres. Ninguém perde o que investiu.

## 4. As habilidades (a segunda habilidade, por build)

**As regras de todas:**
- **Cardápio por build:** três habilidades por build, e o bichinho leva uma, escolhida por quem joga.
- **Destrava com 10 pontos no ramo.** Não existe grau à parte: os graus vêm dos talentos de hoje que só somavam número (o Letal
  fortalece a Fúria, a Vastidão alarga o Meteoro). O talento que não pesava passa a pesar.
- **Garra e recarga:** cada habilidade gasta garra e tem um tempo de recarga. O poder segue saindo sozinho com a garra cheia.
- **Quem decide é a rede:** a habilidade sai quando ela escolhe o "Golpe especial", que já existe. Um sentido novo, "a ocasião",
  diz quando a hora é boa. O humor pesa, e o elogio e a bronca ensinam.
- **Na página:** a habilidade aparece na Ficha e no nó da árvore, e a reprise mostra quando ela saiu e quantos pegou. O desenho é
  do `bichinho-arte`.

| Build | Habilidade | O que faz | Garra · recarga | Talentos que a sobem | O contra | Quando a rede usa | Referência |
|---|---|---|---|---|---|---|---|
| Golpe | **Fúria** (sua ideia) | depois de 5 acertos seguidos no mesmo alvo, entra em fúria por 6 s: cada golpe gasta 1 de garra e sai +50% e 20% mais rápido; **o poder não sai**. Trocar de alvo ou zerar a garra encerra | a sequência · 10 s | Letal, Duplo, Ímpeto | a esquiva (o erro zera a sequência) e a Provocação (troca o alvo) | acertos seguidos | Frenzy (Diablo II), Enrage (WoW) |
| Golpe | **Tiro certeiro** | mira 0,8 s; o tiro não erra, sempre crita e bate +80%; atordoado enquanto mira, perde o tiro | 1 poder · 8 s | Certeiro, Águia | casca, guarda e atordoamento | o alvo esquivo ou ferido | Guided Arrow (Diablo II), Aimed Shot (WoW) |
| Golpe | **Cambalhota** | salta para longe de quem chegou perto, e o golpe seguinte crita | ½ poder · 6 s | Águia | quem alcança mais, e o Brado | alguém a menos de meio alcance | Tumble (Vayne, LoL) |
| Arcano | **Leque** (sua ideia) | por 6 s, cada poder sai em até 3 alvos, com 60% da força em cada | 1 poder · 12 s | Eco, Vastidão | alvo único e imunidade | dois ou mais no alcance | Multiple Projectiles (Path of Exile), Chain Lightning (Diablo II) |
| Arcano | **Meteoro** | guarda dois poderes; o meteoro cai 1 s depois, 60% mais largo e 2,4 vezes mais forte | 2 poderes · 10 s | Vastidão, Transbordo | quem anda rápido e a imunidade | inimigos juntos | Meteor (Diablo II e Path of Exile) |
| Arcano | **Avatar do elemento** | por 6 s, todo golpe vira um estouro pequeno em área (45% do poder), e o poder não sai | 1 poder · 15 s | Canalizar, Foco | imunidade, resistência e Guarda arcana | inimigos ao alcance | Avatar of Fire (Path of Exile), Metamorphosis (WoW) |
| Tanque | **Investida de pedra** (sua ideia) | vira pedra (+40% de guarda por 1,5 s), salta até o alvo e atordoa quem está a até 9 por 1 s | 1 poder · 10 s | Pele gelada, Provocar, Casca | cura e vida grande (ela abre a janela, não mata) | o alvo de fora do alcance, ou um amigo apanhando | Charge e Shockwave (WoW), Leap Slam (Path of Exile) |
| Tanque | **Brado** | puxa quem está a até 24, chama todos para ele por 3 s e segura +15% nesse tempo | ½ poder · 12 s | Provocar, Casca | o arcano de longe e a cura | um amigo apanhando | Challenging Shout (WoW) |
| Tanque | **Carapaça** | segura o dano por 4 s (até ¼ da vida) e estoura em volta com **70%** do que segurou | 1 poder · 14 s | Guarda arcana, Espinhos | quem não bate nele e quem se afasta | muitos batendo nele | Molten Shell (Path of Exile) |

**Ficaram de fora, por ora:**
- o Ferrão: cada golpe tira uma fração da vida máxima. É a resposta do golpe à vida grande, como o W da Kog'Maw (LoL);
- o Lampejo: o arcano some e reaparece longe, como o Teleport (Diablo II).

Entram se a régua mostrar a falta.

**A rede contra o acaso:** com a rede escolhendo, a área pega de 25% a 43% mais alvos do que escolhendo no acaso. Isso foi medido
na técnica da primeira rodada, que guardava dois poderes, como o Meteoro.

## 5. Onde a ideia veio de outros jogos

- **Pontos mínimos no ramo:** o WoW clássico abre cada camada com 5 pontos no ramo; o Last Epoch pede 20 pontos na base antes da
  maestria; o Grim Dawn trava as constelações fortes por afinidade.
- **A pedra que muda a regra e cobra:** as pedras-chave do Path of Exile (o Resolute Technique: nunca erra, nunca crita).
- **A faixa pessoal:** a imunidade do Diablo II vale para todos, e só quem investe na quebra passa. Aqui é o contrário: a faixa
  vale para todos, e o talento empurra a de quem investiu.
- **O tanque que bate com a defesa:** o bárbaro de espinhos do Diablo IV. A fraqueza é a mesma: sofre contra quem se cura.
- **Duas ações pagas com um recurso só, escolhidas por condição:** a mana do Teamfight Tactics, a garra (guts) e a IA do Monster
  Rancher, os gambits do Final Fantasy XII e as táticas do Dragon Age. Aqui, quem pesa a condição é a rede, com o humor e o que ela
  aprendeu.

Os links estão em `docs/bichinho-talentos-v2.md`, seções 3 e "As fontes".

## 6. A régua equilibrada

### 6.1 Como é montada

- **21 combinações:** 3 builds × 7 elementos; 63 com as habilidades.
- **Todos iguais no resto:**
  - os níveis 400 e 600;
  - o bichinho lendário, com as forças treinadas iguais;
  - seis peças lendárias no nível da faixa, cada uma com a pedra do elemento dele;
  - o conjunto do tipo de cada build, o melhor medido: Dunas (golpe), Abismo (arcano), Bosque (tanque).
- **Os campos medidos:**
  - um contra um, cruzado;
  - arena de seis, sorteada, de 600 a 2.000 rodadas;
  - o muro, por jeito de leva (sem jeito, blindado, esquivo, regenerando, imune);
  - os doze chefões de evento.

### 6.2 Um contra um

Ordem: tanque>golpe · golpe>arcano · arcano>tanque. Meta: 65–80%.

| Nível | Hoje | Árvore v2 | v2 + habilidades |
|---|---|---|---|
| 400 | 70 · 73 · 74 | 57 · 85 · 79 | **67 · 78 · 73** |
| 600 | 70 · 71 · 70 | — | **64 · 79 · 73** |

- A árvore sozinha deixa o golpe forte demais no um contra um. **As habilidades devolvem o triângulo:** a Investida e o Brado
  alcançam o golpe que fica longe.
- **O elemento a favor não vira o par.** O elemento contra tira de 10 a 18 pontos, e quem deve vencer segue com 60% a 72%.

### 6.3 Arena de seis

A coluna é a vitória em vezes a esperada; 1 é a parte justa.

| Régua (400) | Golpe | Arcano | Tanque | Acima do dobro |
|---|---|---|---|---|
| Hoje | 0,38 | **1,91** | 0,70 | 4 arcanos |
| v2 + habilidades | 0,54 | **1,78** | 0,68 | 8 (Leque e Meteoro) |
| v2 + habilidades + correções | 0,33 | 1,23 | 1,43 | **nenhuma** (a maior: 1,99) |

### 6.4 Defesa e chefões (a árvore v2 ainda sem as habilidades)

- **O muro:** as builds ficam a menos de 2% uma da outra em qualquer leva.
- **O imune trava o tanque** (ele para no nível 1 a 11), e não o arcano.
- **A defesa só vai separar as builds** quando a casca dela seguir a regra da arena (a etapa 3 do motor único).

**Chefões de evento:**

| | Golpe | Arcano | Tanque | Chefões que cada um lidera |
|---|---|---|---|---|
| Hoje | 2,37 | 0,57 | 0,05 | 12 · 0 · 0 |
| v2 | 1,95 | 0,99 | 0,06 | 10 · 2 · 0 |

Na v2, o arcano passa a liderar o Kraken e a Sombra, os anti-golpe, como a ficha dos chefões pede.

### 6.5 A alavanca da força (sua pergunta)

| Variante (400) | Um contra um | Arena de seis (golpe · arcano · tanque) | Muro |
|---|---|---|---|
| Hoje | 70 · 73 · 74 | 0,38 · 1,91 · 0,70 | — |
| Item lendário a 50% | 73 · 74 · 74 | 0,41 · 1,90 · 0,68 | −0,5% |
| Força por nível a 50% | 78 · 70 · 78 | 0,36 · 2,02 · 0,61 | −0,9% |

**Não equilibra builds nem mexe no muro**, que vem do poder do item. O que muda é a distância entre raridades (mesma build e mesmos
itens; a lendária contra a comum):

| | A lendária vence |
|---|---|
| Hoje | 93–100% |
| Força por nível a 50% em todos | 88–99% |
| **Força por nível a 50% só no lendário** | **71–74%** |

## 7. O detector de combinação soberana

**O que é liderar um campo:**
- **um contra um:** ninguém vence a combinação acima de 55%, ou ela vence por 75% ou mais mais da metade das outras;
- **arena de seis:** vence o dobro do esperado;
- **muro:** passa 1% mais níveis que a segunda;
- **chefões:** tira 10% mais que a segunda.

**Soberana é quem lidera dois campos ou mais.**

**O que apareceu:**

| Régua | Soberana |
|---|---|
| Hoje (400 e 600) | o arcano da maré (um contra um e arena de seis) |
| Com as habilidades | o arcano da sombra (arena de seis com o Leque e o Meteoro, e o chefão da Gruta) |
| Com as habilidades e as correções | **nenhuma** no 400 nem no 600 |

**Como foi corrigido:**
1. Tirar força do Leque **não resolveu**: o Meteoro tomou o lugar dele.
2. **Um talento de outra build:** o Atirador do golpe passou a escolher o alvo. O arcano caiu de 1,78 para 1,10, mas o tanque com a
   Carapaça subiu para 2,26.
3. **O ajuste de uma habilidade:** a Carapaça passou a estourar com 70% (era 100%).

**Ainda falta ver:**
- as habilidades na defesa e nos chefões;
- o 600 com 2.000 rodadas, porque três combinações ficaram entre 2,06 e 2,32 com ruído de ±0,4;
- os níveis 120 e 200, onde na primeira rodada o tanque vencia o golpe em até 99%.

## 8. Os próximos passos, na ordem (cada um num commit, ainda desligado)

1. Levar as habilidades à defesa e aos chefões e medir de novo, com o detector nos três campos.
2. Medir os níveis 120 e 200 na régua equilibrada, e a arena de seis do 600 com 2.000 rodadas.
3. Ligar a árvore v2: o refazer grátis e a escolha da habilidade na tela.
4. Ligar as habilidades, com a arte, o manual, o contrato das automações e o `BALANCE`.
5. Fazer a defesa ver a build (a etapa 3 do motor único).
6. Opcional: as escolhas únicas viram pedras e juntam dois sistemas num.
