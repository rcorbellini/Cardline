# O item no nível comum: a sugestão #19 (24/11/2026)

## 1. O resumo

A sugestão: "Coloca o `GEAR_DROP` em 0,1: sem item em nível normal, o farm está muito lento. Analisa o acúmulo e o gasto
de pó para entender o impacto no começo e no fim."

O pedido é o sintoma de "o item demora". **A recomendação é não mexer no número** (degrau 1 recusado) e resolver o farm
onde ele trava, no muro, com a proposta que já espera o dono na #17 (o último chefão vencido volta no muro). Os motivos:

- o `GEAR_DROP` só roda quando o nível é **novo**, ou seja, enquanto o bichinho sobe. Quem está **parado no muro** (hoje,
  1 de 4) não recebe nada dele, e é esse que fala em "farm" (a #17 vem de quem está no muro);
- para quem sobe, 0,1 multiplica por dez os itens (de 8,6 para 86 por dia), numa economia onde o pó já sobra.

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
| O item na subida com 0,1 | 86 itens/dia, 535 pó/dia (hoje, subindo, só o chefão: de dez em dez níveis) |
| Com o chefão voltando no muro (#17, a cada 8 recompensas) | 7,1 itens/dia, 0,28 épico ou melhor/dia, 31 pó/dia |

**O pó não é escasso, é o que sobra.** O baú das contas ativas tem de 33 a 60 itens, e o que falta nelas é o épico e o
lendário certo (o "set"), não a quantidade de item.

## 3. A medida por ponto sensível

- **Economia:** com 0,1 o pó de quem sobe passa de ~50 (8,6 itens de chefão a 6,2 de pó) para 535 por dia, sobre um estoque de 66 dias sem
  ralo. O pó perde valor (o ralo é só o elevar).
- **O começo (1 a 30):** é onde 0,1 mais ajuda, e é onde o item menos pesa (o item nasce no teto de 12 × o nível). Ganho
  pequeno, e o baú enche mais depressa (o excedente vira pó).
- **O meio e o fim:** quem está parado no muro não recebe nada do 0,1; quem sobe passa a receber dez vezes mais item.
- **O jogo não se barateia (trava):** o item é o motor do muro (`docs/balanceamento-bichinho.md`). Dez vezes mais item é
  a bola de neve de 16/11 de volta, e o teto do item não a segura sozinho.
- **Arena, chefões, defesa, builds:** não se aplicam por ora, porque a mudança não existe. Se a opção B ou C vier, a
  bateria da arena e o muro passam antes.

## 4. A escada

1. **Ajustar um número:** o 0,1 pedido. Não serve: não alcança quem está parado e inunda quem sobe.
2. **Ligar o que existe:** o chefão que volta no muro (a #17) devolve o item raro onde a pessoa está. É o degrau
   em que a análise para.
3 a 5: não são necessários.

## 5. As opções

| | O que muda | Itens/dia na subida | Épico+/dia no muro | Pó/dia ao subir | Risco |
|---|---|---|---|---|---|
| **A (recomendada)** | nada no `GEAR_DROP`; o chefão volta no muro (#17) | 8,6 | 0,28 | ~53 (no muro, de 9 para 31) | pequeno |
| B | `GEAR_DROP` 0,02 e o chefão volta | ~26 | 0,28 | ~100 | o pó sobra mais |
| C | `GEAR_DROP` 0,1 (o pedido) | 86 | 0,06 (nada muda no muro) | 535 | bola de neve; o pó vale nada |

## 6. O que muda para quem joga

Na A, quem está parado no muro passa a achar o chefão de volta (itens raros, o set) em vez de esperar o próximo nível.
Quem sobe continua como está.

## 7. O que o dono decide

É a mesma decisão da #17: o chefão voltar no muro. Aprovando lá, a #19 fecha com "Não vamos fazer o 0,1; o
farm no muro vem da #17".

## 8. Para conferir

Em 7 dias de `pet_flow` (hoje só há 2), a saída ÷ entrada do pó. Se continuar abaixo de 0,3, o problema é o ralo do
pó, não a torneira, e um ralo novo vai no refino (que já existe), não numa moeda nova.
