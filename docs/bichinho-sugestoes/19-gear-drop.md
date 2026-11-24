# O item no nível comum: a sugestão #19 (24/11/2026)

## 1. O resumo

A sugestão: "Coloca o `GEAR_DROP` em 0,1: sem item em nível normal, o farm está muito lento. Analisa o acúmulo e o gasto
de pó para entender o impacto no começo e no fim."

O pedido é o sintoma de "o item demora". **A recomendação é não mexer no número agora** (ele é pouco grave, mas não ajuda quem está parado) e resolver o farm
onde ele trava, no muro, com a proposta que já espera o dono na #17 (o último chefão vencido volta no muro). Os motivos:

- o `GEAR_DROP` só roda quando o nível é **novo**, ou seja, enquanto o bichinho sobe. Quem está **parado no muro** (hoje,
  1 de 4) não recebe nada dele, e é esse que fala em "farm" (a #17 vem de quem está no muro);
- para quem sobe, 0,1 não é grave: o chefão já dá item em 1 nível de cada 10, e o 0,1 soma 10% nos outros 9. Dá cerca de
  1,9 vez os itens (de 86 para 164 por dia, subindo sem parar) e +200 de pó por dia, que a economia aguenta. O ganho
  existe, mas é de item comum (1,6% de épico), e o que falta a quem pede é o raro.

## 2. O que existe hoje, medido (24/11/2026, banco de produção só lido)

`scripts/economia_bichinho.py`, `bichinho_fluxo.py --res po`, `bichinho_saque.py` e `bichinho_po.py`.

| O quê | Número |
|---|---|
| O pó que entra / sai por dia (4 contas, 2 dias de registro) | 1.116 / 242 (saída ÷ entrada: 0,22) |
| O estoque de pó | 16.017, ou 66 dias no ritmo de gasto |
| As torneiras do pó | covil 44%, desmanche 41%, expedição 7%, ofício 2%, objetivos 2% |
| O único ralo do pó | o elevar (100% da saída); o refino e o refazer quase não foram usados |
| Quem está parado no muro (4 bichinhos ativos) | só o #72 (nível 174, gruta, 1.220); os outros 3 (#12 vulcão 1.761, #105 vulcão 572, #90 abismo 36) ainda sobem |
| O item no muro hoje | 3,5 itens/dia, 0,06 épico ou melhor/dia, 9 pó/dia |
| Subindo sem parar, hoje (só o chefão, 1 nível em 10) | 86 itens/dia, 5,3 épico+/dia, 535 pó/dia |
| Subindo sem parar, com 0,1 | ~164 itens/dia (1,9×), ~6,5 épico+/dia, ~735 pó/dia (+200: 78 itens comuns a 2,6 de pó) |
| Com o chefão voltando no muro (#17, a cada 8 recompensas) | 7,1 itens/dia, 0,28 épico ou melhor/dia, 31 pó/dia |

**O pó não é escasso, é o que sobra.** O baú das contas ativas tem de 33 a 60 itens, e o que falta nelas é o épico e o
lendário certo (o "set"), não a quantidade de item.

## 3. A medida por ponto sensível

- **Economia:** com 0,1 o pó de quem sobe passa de 535 para ~735 por dia (+38%), sobre um estoque de 66 dias sem
  ralo. O pó perde valor (o ralo é só o elevar).
- **O começo (1 a 30):** é onde 0,1 mais ajuda, e é onde o item menos pesa (o item nasce no teto de 12 × o nível). Ganho
  pequeno, e o baú enche mais depressa (o excedente vira pó).
- **O meio e o fim:** quem está parado no muro não recebe nada do 0,1; quem sobe passa a receber 1,9 vez o item.
- **O jogo não se barateia (trava):** o item é o motor do muro (`docs/balanceamento-bichinho.md`). Quase o dobro de
  item comum pesa pouco, mas é um passo na direção de 16/11 (a bola de neve), e a medida do muro com a bateria fica
  para o dia em que o 0,1 for pedido de verdade.
- **Arena, chefões, defesa, builds:** não se aplicam por ora, porque a mudança não existe. Se a opção B ou C vier, a
  bateria da arena e o muro passam antes.

## 4. A escada

1. **Ajustar um número:** o 0,1 pedido. Não serve: não alcança quem está parado e inunda quem sobe.
2. **Ligar o que existe:** o chefão que volta no muro (a #17) devolve o item raro onde a pessoa está. É o degrau
   em que a análise para.
3 a 5: não são necessários.

## 5. As opções

| | O que muda | Itens/dia subindo | Épico+/dia no muro | Pó/dia subindo | Risco |
|---|---|---|---|---|---|
| **A (recomendada)** | nada no `GEAR_DROP`; o chefão volta no muro (#17) | 86 | 0,28 | 535 (no muro, de 9 para 31) | pequeno |
| B | `GEAR_DROP` 0,03 e o chefão volta | ~100 | 0,28 | ~600 | pequeno, mas não ajuda quem está no muro |
| C | `GEAR_DROP` 0,1 (o pedido) | ~164 | 0,06 (nada muda no muro) | ~735 | médio: o ganho é item comum |

## 6. O que muda para quem joga

Na A, quem está parado no muro passa a achar o chefão de volta (itens raros, o set) em vez de esperar o próximo nível.
Quem sobe continua como está.

## 7. O que o dono decide

É a mesma decisão da #17: o chefão voltar no muro. Aprovando lá, a #19 fecha com "Não vamos fazer o 0,1; o
farm no muro vem da #17".

## 8. Para conferir

Em 7 dias de `pet_flow` (hoje só há 2), a saída ÷ entrada do pó. Se continuar abaixo de 0,3, o problema é o ralo do
pó, não a torneira, e um ralo novo vai no refino (que já existe), não numa moeda nova.

## 9. O ouro e o pó de ontem (23/11/2026, `bichinho_fluxo.py`, o primeiro dia do registro)

Só há 2 dias de registro, e o de 24/11 é parcial. As contas 68 a 70 são as de teste e ficam fora dos números.

| | Ouro | Pó |
|---|---|---|
| Entrou / saiu ontem | 170.706 / 6.746 (0,04) | 1.951 / 484 (0,25) |
| Estoque das 4 contas | 512 mil (144 dias de gasto) | 16 mil (66 dias) |
| De onde entra | desmanche 52%, defesa 29%, máquina 7% | covil 44%, desmanche 41%, expedição 7% |
| Por onde sai | só o elevar (94%, uma conta) e a feira de comida | só o elevar (uma conta) |
| Ferreiro (estoque), barracas, aposta | **nenhuma compra** | **nenhum gasto** |

A conta 37 (a única parada no muro): entrou 64.651 de ouro (44 mil de desmanche, 10 mil da defesa, 1,6 mil do covil) e
933 de pó (640 do covil). Tem 103 mil de ouro e 6,3 mil de pó, e o ferreiro no 6.

O que sai disso: **ouro e pó sobram, e os ralos que existem ninguém usa.** O ferreiro vende, todo dia, itens no teto do
bichinho (um épico custa uns 64 mil no nível 1.760; no ferreiro 6 são 6 itens por dia, 8% de épico). A aposta pede o
ferreiro 8 (mais 300 mil de ouro e 1.695 de pó). O baú nenhuma vez recebeu item de "ferreiro". Aumentar a chance de
item no muro não resolve falta de ouro, porque não há falta.
