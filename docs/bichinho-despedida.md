# A despedida como estratégia (proposta, 19/11/2026)

O dono: "a mecânica de morte do bicho deve fazer parte do jogo e não como coisa ruim; quero que seja até uma estratégia
válida: acelerar a morte dele para conseguir mais cristais para o próximo fazer algo mais fácil, e escolher prolongar a
vida do que realmente você aposta (usando os itens que dão vida). Para essa mecânica funcionar, precisamos que a morte
recompense mais além do cristal, e talvez outra fonte de ter mais pets (algo controlado)". E: o limite dos itens de vida
fica para depois.

## O resumo

- **Acelerar já existe** (aposentar, a qualquer hora, de graça) e **já rende mais por dia**: morrer cedo dá muito mais
  cristal por dia de vida que viver muito. O que segura hoje é só a falta de ovos (um por pipeline).
- **Por isso, a fonte nova de bichinhos precisa de trava:** sem ela, "nascer, subir um dia, aposentar" vira a única
  coisa que vale.
- **A proposta (A):** a despedida passa a dar três coisas além do cristal, todas de peças que já existem (a fusão, a volta
  rápida, os objetivos da vida), e o ovo novo vem da própria despedida, só para quem cumpriu os objetivos da vida. Assim
  as duas estratégias valem: a vida curta rende rápido, a longa rende fundo.

## O que existe hoje

| Peça | O que dá | Mora em |
|---|---|---|
| Aposentar | o bichinho vai para o salão quando a pessoa quiser, sem custo | `pet.retire` |
| O cristal da despedida | raridade × (1 + nível ÷ 50) | `petlegacy.crystals_of` |
| A linhagem | 1 ponto no adulto, 2 no veterano, +1 no nível 100: 1% nas forças de cada um que nasce depois (até 30) | `petlegacy.lineage_of` |
| A herança das forças | o próximo começa com 10% das forças do último (até 25%, pela linhagem) | `petlegacy.heir_share` |
| A volta rápida | o dobro de experiência até 70% do maior nível da conta | `petlegacy.catchup_of` |
| A fusão | dois do salão viram um ovo, com o talento mais forte de cada um e o "+" | `petlegacy` |
| Os ovos | um por pipeline (abertura ou cadastro); a reserva guarda até 12 | `pet.derive`, `pet.RESERVE` |
| O dia de vida | a iguaria (50 mil moedas) | `pet.ITEMS` |

**Os números** (19/11, banco só leitura): 83 bichinhos no salão (67 do administrador); todas as contas fizeram 144
pipelines com ovo possível, umas 2 por dia somadas.

**O cristal por dia de vida** (um raro; o ritmo do bichinho do administrador; "com objetivos" supõe um marco da vida a
cada 30 níveis, 2 cristais cada, até 10):

| Despedida no nível | Dia | Cristais | Por dia | Com objetivos | Por dia |
|---|---|---|---|---|---|
| 30 | 0,9 | 6 | **6,8** | 8 | 9,1 |
| 60 | 3,0 | 9 | 3,1 | 13 | 4,4 |
| 100 | 7,2 | 12 | 1,7 | 18 | 2,5 |
| 200 | 24 | 20 | 0,8 | 32 | 1,3 |
| 300 | 49 | 28 | 0,6 | 48 | 1,0 |

A vida curta ganha de longe por dia. Só não vira a estratégia única porque o ovo depende das pipelines.

## O que os jogos do gênero ensinam

- **O Monster Rancher:** o monstro que se aposenta ou morre vira a base do próximo (a combinação herda as forças). A
  despedida é a parte boa do ciclo, não a punição.
- **O prestige dos jogos idle** (Pecorella, *The Math of Idle Games*, no mapa): recomeçar cedo rende pouco, recomeçar
  tarde rende muito, e o jogador escolhe o momento. A curva do prêmio é que faz a escolha ser interessante.

## A escada

1. **Ajustar:** a fórmula do cristal (o peso do nível e o dos objetivos) é um número.
2. **Ligar:** os objetivos da vida (aprovados) pagam na despedida; o ovo da despedida liga a fonte de bichinhos aos
   objetivos.
3. **Recontextualizar:** o que a fusão dá (um talento do pai) e a volta rápida viram a herança da despedida.
4. **Criar:** nada.

## As opções

### A. A despedida que dá o próximo (recomendo)

- **O cristal:** o da raridade e do nível, mais o dos objetivos da vida (2 por marco, aprovado).
- **Uma lembrança:** o próximo bichinho escolhe um talento do que se foi para já nascer sabendo (é o que a fusão faz,
  agora na despedida).
- **A volta rápida pela vida que foi:** o dobro de experiência até 70% do nível do que se foi (hoje é do maior da conta);
  com todos os objetivos da vida, até 85%.
- **O ovo da despedida:** quem cumpriu pelo menos 5 dos 10 objetivos da vida deixa um ovo na reserva, da raridade dele
  ou uma abaixo. É a fonte nova e controlada: no máximo um por vida, e uma vida de 5 objetivos leva dias (o nível 60
  chega no dia 3).
- **Por que as duas estratégias valem:** a vida curta (5 objetivos, uns 3 dias) dá um ovo, cristal rápido e uma
  lembrança; a vida longa (os 10) dá mais cristal, a volta rápida mais alta e o mesmo ovo. A curta nunca fica sem ovo, e
  a longa rende mais por bichinho.

| | Hoje | Com A |
|---|---|---|
| O que a despedida dá | cristal, linhagem, herança das forças | e mais: o cristal dos objetivos, um talento, a volta rápida até 85%, o ovo |
| Ovos fora das pipelines | 0 (a fusão gasta dois) | 1 por vida com 5 objetivos ou mais |
| A vida curta mais rápida que vale o ovo | — | uns 3 dias (5 objetivos) |

### B. O ovo pelos objetivos da semana

- Um ovo por semana para quem cumprir os objetivos da semana. A fonte fica ligada ao jogar, não à despedida.
- Mais previsível, mas não liga a morte à estratégia: o ovo vem igual para quem vive muito ou pouco.

### C. O ovo na máquina do rancho

- A cápsula ganha uma chance pequena de ovo (o gacha que existe).
- Barato de fazer, mas é sorte, não escolha; e a cápsula já tem muitas fontes.

## Os riscos

- **O laço da vida curta:** se 5 objetivos saírem em um dia, o ovo vira farm. Os 5 têm de pedir dias (o Abismo, o nível
  60, um grau do covil) e se medem antes.
- **O cristal:** com os objetivos, até 48 por vida longa. Um cubo de raro para épico custa 6; se for muito, 1 por marco.
- **A reserva:** 12 vagas; o ovo da despedida não entra com ela cheia (o aviso diz para soltar ou fundir).
- **Os itens de vida:** prolongar sem limite fica para depois, como o dono pediu.

## As etapas

Entram junto com os objetivos (`docs/bichinho-objetivos.md`), porque a faixa da vida é a mesma:
1. Os objetivos de hoje e da semana.
2. A faixa da vida, com a despedida nova (o cristal, a lembrança, a volta rápida, o ovo).
3. A tela (o agente `bichinho-arte`) e a régua do cristal por vida.

## O que o dono decide

1. A, B ou C (recomendo A).
2. Quantos objetivos da vida pedem o ovo (5 de 10).
3. O talento herdado (a lembrança) e a volta rápida até 85%: sim ou não.
