# Trocar a pedra do lendário (04/12/2026, a ideia do dono)

**Decidido em 05/12/2026:** a opção B, 2 cristais por tentativa e 50% de dar certo com 50% de partir na falha. No jogo
desde o esquema 81 (`petgear.gem_info`, a ação `trocar_pedra`). **Corrigido no mesmo dia pelo dono:** a pedra nova sai
**sorteada** entre as outras cinco (não se escolhe), e a comida rara é a do elemento da pedra **de agora**. Com isso,
chegar a um elemento escolhido leva ~10 tentativas com a proteção (p10 2, p90 22): 20 cristais, 200 comidas e 100
pedras; sem a proteção, o item parte antes em 71% das vezes (`scripts/bichinho_pedra.py`). Onde o texto abaixo fala
em escolher o elemento e pagar com a comida dele, vale esta correção.

O dono: "trocar o elemento de um item lendário, exemplo o bônus de planta pelo bônus de fogo, imagino que deveria gastar
uma boa quantia de fruta do novo elemento, uns cristais e deveria ter chance de quebrar o item com opção de usar o item
que evita de quebrar gastando uns 10 deles por tentativa, mas acho que o item também deveria ao menos mudar a cor pra
ficar coerente com o novo elemento".

## O resumo

- **Não cria recurso, tela nem sorteio.** É uma ação nova da forja do item, a "Trocar a pedra", que gasta três coisas
  que já existem (a comida rara do elemento, o cristal e a pedra de proteção) e usa a mesma regra de risco do refino
  do +10 em diante (50% de dar certo; na falha, 50% de partir, a não ser com a pedra).
- **O que troca é a pedra do item** (`pet_gear.element`), e não o único: os Punhos de Magma continuam de Magma, com
  a lore, o nome, o desenho e o efeito deles. A pedra é o engaste, e passa a mandar na ressonância.
- **Dá ralo a dois estoques que só crescem:** a pedra de proteção (124 a 252 por conta ativa) e a comida rara de cada
  elemento (100 a 250 de cada, por conta ativa).
- **A cor:** a pedra do desenho e a marca do elemento no ícone passam a seguir a pedra do item. O corpo do único fica
  (o material e a paleta são a identidade dele). Vai para o `bichinho-arte`.

## O que existe hoje (medido em 04/12/2026, banco em modo só leitura)

O lendário tem **dois elementos**, e a página quase não mostra a diferença:

| | Onde mora | O que vale | Hoje |
|---|---|---|---|
| **A pedra do item** | `pet_gear.element` (metade dos itens nasce com uma) | `petgear.MATCH`: o poder do item × 1,15 no bichinho do mesmo elemento | no único, **a pedra não aparece**: `petgear.colors` usa as quatro cores do único, a pedra inclusive |
| **O elemento do único** | `petunique.UNIQUES[...]["element"]`, pela lore | a ressonância (`res`), no bichinho do mesmo elemento | fixo; muda só trocando o único inteiro ("trocar o efeito", 3 cristais, sorteio entre os outros do tipo) |

- **Dos 13 únicos vestidos, 3 têm a ressonância ligada e nenhum tem a pedra combinando.** Exemplo do dono: os Punhos
  de Magma (Brasa) com a pedra da Folha, num bichinho do Raio: nem a ressonância nem a pedra valem.
- **O "trocar o efeito" não resolve:** nem todo tipo tem um único de cada elemento (as luvas têm Brasa, Rocha e Rocha;
  não existe luva da Folha), e ele sorteia, não escolhe.

### Quanto cada um vale

| | No muro (nível 60, `bichinho_unicos.py --so muro`) | Na arena (vitória contra a base, 200 lutas) |
|---|---|---|
| A pedra combinando (uma peça) | o poder dos vestidos × 1,15^0,233 = **+3,3%**, perto de 0,4 nível do muro | não entra na arena |
| A pedra combinando (as seis) | +21,6% de poder, perto de 2,7 níveis | — |
| A ressonância | de 0 a +4 níveis (mediana 0%) | **mediana de 68% para 72%**; a Capa do Kraken de 69% para **89%**, as Botas da Carapaça de 65% para 74%, o Coroa das Cinzas de 67% para 74% |

Medido com `petunique.mods` sem a ressonância contra com ela; o resto igual (o bichinho do elemento do único, itens
280 épicos, o kit e o treino do estilo). Fica de fora: o chefão (o `pvm`) e o efeito da pedra nas outras peças.

**A leitura:** a troca vale pouco no muro e bastante na arena, pela ressonância. É um ajuste fino de quem já tem o
lendário certo no tipo certo, não um salto de força. O preço pode ser alto sem virar armadilha, porque ninguém precisa
dela para andar.

### Os estoques que pagariam

| Recurso | Estoque por conta ativa | Entra | Sai hoje |
|---|---|---|---|
| Pedra de proteção | 124, 239, 252 (as três maiores); 29 a 43 nas outras | ~7 a 14 por dia (o estoque ÷ 18 dias; o chefão de evento sempre dá uma) | só o refino do +10 em diante, uma por tentativa |
| Comida rara do elemento | 100 a 250 de cada elemento nas contas antigas; 1 a 12 na mais nova | 20% por pipeline, a Ilha, o rancho | comer (uma por vez) |
| Cristal de memória | **1 a 2** | ~2 por dia no total do jogo (a despedida 48%, a devolução 33%, a Reunião 14%) | o "trocar o efeito" (21 de 27 que entraram, em 12 dias) |

O cristal é o gargalo de verdade: com 3 por tentativa, hoje ninguém tenta nem uma vez.

## O que os jogos do gênero ensinam

- **Path of Exile, o Chromatic Orb:** troca a cor dos engastes de um item, com sorteio e custo que cresce; o item fica o
  mesmo, só muda o encaixe. É o que aqui é a pedra. https://www.poewiki.net/wiki/Chromatic_Orb
- **Diablo 3/4, o Mystic (a ocultista) e o Kanai:** troca uma propriedade, nunca o lendário em si; a identidade do
  único não muda (o mesmo princípio do Chromatic Orb: muda o encaixe, não o item).
- **O refino com quebra (Ragnarok, MapleStory, Lost Ark):** o risco de partir só funciona quando a proteção existe e
  custa; sem proteção ao alcance, vira armadilha e afasta quem tem pouco. https://irowiki.org/wiki/Refinement_System

## A escada

1. **Ajustar um número:** não resolve; não existe jeito de mudar a pedra.
2. **Ligar o que existe:** a forja já tem o risco que parte (o refino do +10 em diante, `REFINE_CHANCE`, `BREAK`) e a
   proteção (a pedra); o "trocar o efeito" já cobra cristais (`petlegacy.EFFECT_COST`). Tudo reaproveitado.
3. **Recontextualizar:** a comida rara do elemento ganha um segundo uso (o ralo que faltava), e a pedra do item passa a
   mandar na ressonância.
4. **Estender (parou aqui):** a forja ganha uma ação, "Trocar a pedra", no mesmo painel do refino e do "trocar o efeito".
5. **Criar:** nada. Nenhum recurso, tela, sorteio nem constante de família nova.

## As opções

| | A. Só a pedra | **B. A pedra manda na ressonância (recomendada)** | C. Trocar o único pelo do elemento |
|---|---|---|---|
| O que muda | `element` do item: o × 1,15 no poder | o `element` do item, e a ressonância passa a olhar ele (não a lore) | o único inteiro, pelo do elemento escolhido |
| Vale | +3,3% de poder por peça; nada na arena | o de A, mais a ressonância: +4 pp de mediana na arena, até +20 | o que o outro único valer |
| A identidade | intacta | intacta: a lore conta de onde ele veio; a pedra, a quem ele serve | quebra: não existe luva da Folha |
| Problema | o dono pediu o "bônus de planta"; o que ele sente é a ressonância, e A não a mexe | quem já tem a ressonância pela lore e a pedra de outro elemento a perderia: pede a conversão | não atende metade dos pares tipo × elemento |

**A recomendação é B**, com a conversão uma vez: **a pedra de cada único de hoje vira o elemento da lore dele**, e o
único novo nasce com essa pedra. Ninguém perde (nenhum vestido tem a pedra combinando hoje; os 3 com ressonância a
mantêm), e o lendário passa a ter um elemento só, visível, que se troca na forja.

### O custo (recomendado)

| Por tentativa | Número | De onde vem |
|---|---|---|
| Comida rara do elemento novo | 20 | `RARE_OF[novo]` |
| Cristais de memória | **2** | o `EFFECT_COST` é 3; com 2 a primeira troca cabe em ~2 dias de quem joga muito |
| Moedas | as do refino do +10 do item (`refine_info`) | moeda sobra; entra só para não ser de graça |
| Chance de dar certo | 50% | `REFINE_CHANCE[10]` |
| Na falha, sem proteção | 50% de partir (25% das tentativas) | `BREAK` |
| A proteção | **10 pedras** por tentativa: na falha, o item fica | a ideia do dono |

**Na média, por troca que dá certo (2 tentativas, com a proteção):** 40 comidas raras, 4 cristais e 20 pedras. Para a
conta com 239 pedras e 150 de cada fruta, são 12 trocas de pedras, 3 a 7 de frutas e **o cristal manda o ritmo** (uma
troca a cada ~2 dias). Sem a proteção, 1 em 4 tentativas parte o lendário (a Reunião dá um lendário por semana, a uma
pessoa só).

Não deixa: trocar para a pedra que ele já tem, trocar a relíquia, trocar o épico (o dono pediu o lendário; o épico fica
para depois, se fizer falta).

## O que muda para quem joga

- O lendário mostra o elemento da pedra, com a cor dela no desenho e a marca no ícone, e "a pedra combina" quando é a do
  bichinho.
- Na forja do lendário, "Trocar a pedra": escolhe o elemento, vê o custo e a chance, e marca "Proteger com 10 pedras".
- A ressonância passa a se chamar pelo elemento da pedra ("Ressonância da Folha"), e ela liga com o bichinho desse
  elemento.

## A arte (para o `bichinho-arte`)

Mostrar que **a pedra é encaixada no item e é dela o elemento**, sem mudar quem o único é: a quarta cor (a pedra, hoje
fixa pela lore em `UNIQUES[...]["colors"][3]`) passa a vir de `petgear.GEMS[item.element]`, e a marca do elemento no
ícone segue a pedra. Avaliar se a peça pede um brilho leve do elemento novo para ler no celular (a pedra são poucos
pixels em 24×24), e a animação da troca: dar certo, falhar com a pedra segurando, partir.

## As etapas (cada uma num commit)

1. A conversão (o `gem_v` da pedra dos únicos) e o único novo nascendo com a pedra da lore; a ressonância olhando a
   pedra (`petunique.mods` recebe o elemento do item). Teste: quem tinha a ressonância continua com ela.
2. A ação `pedra:<elemento>[:proteger]` em `pet.py` (`gear`), com a origem `trocar_pedra` no fluxo dos cristais e das
   moedas; os testes do custo, da falha com proteção e da quebra sem ela (com `petgear.ROLL` fixo).
3. A cor da pedra (`petgear.colors`) e a tela (com o `bichinho-arte`).
4. O manual, o contrato das automações, o mapa e o `docs/decisoes.md`.

## Os riscos

- **O tanque fica mais fácil de montar.** A Capa do Kraken com a ressonância vai de 69% para 89% na arena, e hoje ela
  só liga no tanque da Maré. Com a troca, qualquer tanque chega lá. O teto não sobe, mas o acesso sim; o tanque já vence
  o golpe em 98% das lutas sem único. Rodar `scripts/bichinho_unicos.py --cruzado` e `arena_balance.py` depois da etapa 1.
- **O cristal fica mais disputado** com o "trocar o efeito". Se a troca não for usada em duas semanas, o custo dela é o
  primeiro número a descer; se o "trocar o efeito" sumir do fluxo, é ela que comeu.
- **Partir o lendário dói.** O aviso antes da tentativa sem a proteção precisa ser claro (como o do refino).

## O que o dono decide

1. **B ou A:** a pedra manda na ressonância (recomendado) ou só no × 1,15 do poder.
2. **O cristal por tentativa:** 2 (recomendado), 3 (o mesmo do "trocar o efeito"; hoje ninguém tem 3) ou 1.
3. **A chance:** 50% e 50% de partir (a regra do +10 do refino, recomendado), ou mais branda (70% e 50%).
