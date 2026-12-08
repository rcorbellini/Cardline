# A sugestão #49: o baú cheio que desmonta sem dizer o quê

## 1. O resumo

Com o baú de itens cheio, o jogo desmonta um item a cada drop e quase nunca diz qual. A medida mostrou um problema
maior que o pedido: **a regra queima o item melhor**. O item novo raro ou melhor só desloca um comum ou incomum fora de
uso; quem tem o baú cheio de raros (5 das 11 contas com itens) perde o novo, seja ele um épico ou um lendário. Em oito
dias, só na defesa (o único lugar que avisa), viraram pó **185 raros, 18 épicos e 4 lendários**.

A recomendação para no degrau 2 da escada (ligar o que existe): o deslocamento que já existe passa a escolher o pior
item fora de uso **de raridade menor que a do novo**, e o diário, o boletim da hora e o baú do lugar, que já existem,
passam a listar o que entrou e o que saiu. Nenhum recurso, tela ou sistema novo.

## 2. A sugestão e o problema por trás

> "Quando o baú está cheio, um item novo raro desloca o pior comum sem uso, e um comum é desmontado na hora — e o jogo
> nunca diz qual item se perdeu. Numa manhã a defesa trouxe 6 itens com o baú cheio e o boletim só diz '2 itens', sem
> listar quais. Sugiro registrar no diário qual item entrou, qual saiu, e listar o loot da defesa."

O pedido é de clareza. Por trás dele há três coisas:

1. **Defeito de contagem:** o boletim (`petreport`) e o caixote do lugar (`petchest.defense`) só contam o item que
   entrou. O que virou pó some da conta: 6 drops viram "2 itens".
2. **Aviso desigual e barulhento:** só a defesa avisa, e só o raro ou melhor que virou pó, com uma linha por item (282
   linhas numa conta). O comum desmontado, o item deslocado e tudo o que vem do muro, do covil e da Rainha somem calados.
3. **A regra queima o melhor:** o deslocamento só olha comum e incomum. Com o baú cheio de raros, o épico novo (até o
   da garantia, `petgear.pity`) vira pó, e o raro velho fica.

## 3. O que existe hoje (banco de produção, só leitura, 08/12/2026)

`petgear.add`: cheio, o comum ou incomum novo vira pó na hora; o raro ou melhor desloca o pior comum ou incomum fora de
uso (`ORDER BY rarity = 'incomum', level, id`); sem nenhum, o novo vira pó (o lendário garantido da Reunião entra mesmo
assim, `force`). O desmanche paga as moedas e o pó do manual (a sugestão #19).

| Conta | Itens / cabem | Comum e incomum fora de uso | Raros | Itens que entraram em 7 dias | Desmontados em 7 dias |
|---|---|---|---|---|---|
| A | 60 / 60 | 0 | 49 | 131 | 131 |
| B (sintética) | 60 / 60 | 0 | 39 | 160 | 152 |
| C (sintética) | 60 / 60 | 0 | 43 | 171 | 162 |
| D (sintética) | 60 / 60 | 0 | 34 | 252 | 229 |
| E | 60 / 60 | 0 | 42 | 169 | 109 |
| F | 100 / 100 | 14 | 43 | 455 | 401 |
| adm. | 114 / 120 | 2 | 0 | 690 | 639 |

O fluxo (`pet_flow`, `res = 'itens'`) não separa o desmanche automático do manual, então a coluna dos desmontados soma os
dois. O aviso "O baú estava cheio" desde 01/12: 185 raros, 18 épicos e 4 lendários.

## 4. O que os jogos do gênero ensinam

- **Os ARPGs de loot** (Diablo, Path of Exile) não destroem o drop com a mochila cheia: ele fica no chão, à vista, e o
  filtro de itens esconde o fraco por uma regra que a pessoa escreveu
  ([PoE Wiki, Item filter](https://www.poewiki.net/wiki/Item_filter)). O que se perde, perde-se por escolha e à vista.
- No idle não há ninguém olhando o chão, então o desmanche automático cabe; o que os ARPGs ensinam é a ordem: o filtro
  descarta o fraco, nunca o raro.

O argumento: o desmanche automático fica, desde que a regra descarte o pior e o registro mostre o que saiu.

## 5. A escada

1. **Ajustar um número:** não há número que resolva; um baú maior só adia (o ateliê já vende).
2. **Ligar o que existe (parou aqui):** o deslocamento já existe e passa a olhar todas as raridades menores que a do
   novo; o diário (`pet._event`), o boletim (`petreport`) e o caixote do lugar (`petchest`, que já tem o `gone` e o
   `scrapped` da Reunião) passam a dizer o que entrou e o que saiu.
3. a 5. Não precisa: nenhum recurso, tela ou regra nova.

## 6. As opções

| | A. Só dizer | **B. Dizer e proteger o melhor (recomendada)** | C. B e um cadeado por item |
|---|---|---|---|
| O que muda | o boletim, o caixote e uma linha por hora no diário listam o que entrou e saiu | A, e o novo desloca o pior fora de uso de raridade menor (raridade, depois nível, depois o mais antigo) | B, e o item com cadeado nunca é deslocado |
| Épico e lendário que viram pó (8 dias, só a defesa) | 22 | 0 enquanto houver um raro ou pior fora de uso | 0 |
| Raro que vira pó por um épico | 0 | ~2 por dia, somando todas as contas | o mesmo, fora os trancados |
| Pó a menos por troca | 0 | 12 (o épico dava 20, o raro dá 8; refinado, devolve a metade do refino) | o mesmo |
| Coisa nova | nada | nada | uma coluna e um botão no item |

O pó e as moedas sobram (a sugestão #19: entram 1.116 de pó e saem 242 por dia), então a perda da opção B não pesa. O
cadeado (C) protege o raro guardado para um conjunto, mas é uma regra e um botão a mais: fica para quando alguém pedir,
porque o diário já vai dizer qual raro saiu.

## 7. Os pontos sensíveis

- **A economia:** B troca ~12 de pó por troca e poucas moedas; o pó sobra. A não muda nada.
- **A energia:** não se aplica.
- **O começo, o meio e o fim:** o baú enche no meio e no fim; o começo nem chega a 60.
- **A progressão:** B só guarda o épico e o lendário que já caíram; não muda a chance, o peso nem a experiência.
- **A defesa, os chefões e a arena:** mais épicos guardados podem subir a força de quem não olha o baú; quem olha já
  desmontava o raro para guardar o épico. Efeito pequeno, a conferir com o muro uma semana depois.
- **As builds:** não se aplica.
- **O idle:** é a favor do idle: quem não abre o baú deixa de perder o melhor.
- **A personalidade e o social:** não se aplica.
- **Quem já joga:** sem conversão; a regra vale para o próximo drop.
- **A complexidade:** zero sistema, recurso ou tela; o diário perde linhas (uma por hora em vez de uma por item).

## 8. O que muda para quem joga

- O boletim da hora conta os itens que chegaram, os que entraram e os que viraram pó, pelo nome.
- O caixote do lugar mostra os que viraram pó (hoje só os que entraram).
- Uma linha por hora no diário quando o baú cheio desmonta algo, com os nomes, em vez de uma linha por item.
- Com B: o épico e o lendário novos tiram o lugar do pior raro (ou pior) fora de uso, em vez de virarem pó.

## 9. As etapas

1. `petgear.add` devolve o que aconteceu (entrou, virou pó, deslocou qual); a defesa, o muro, o covil, a Rainha e a
   Reunião levam isso ao boletim, ao caixote e a uma linha por hora no diário. Testes em `tests/test_pet.py`.
2. (B) O deslocamento por raridade menor. Teste: baú cheio de raros, um épico novo entra e o pior raro sai.
3. O manual (`petmanual.py`, "O baú"), o OpenAPI se o dado mudar, o mapa e as decisões.

## 10. Os riscos

- Deslocar o raro que a pessoa guardava para um conjunto (B). Mitigação: a linha do diário diz qual saiu; o cadeado (C)
  fica guardado como resposta se isso aparecer.
- Uma linha de diário por hora ainda pode ser muita para quem tem quatro lugares; junta por hora e por lugar, como o
  boletim.

## 11. O que o dono decide

A (só dizer), **B (dizer e proteger o melhor)** ou C (B com cadeado).

Rascunho da resposta (`fazer`, com B): "Vamos fazer, e um pouco além. O boletim e o baú do lugar passam a listar o que
chegou, o que entrou e o que virou pó, pelo nome. E achamos um problema por trás: com o baú cheio de raros, o épico ou o
lendário novo virava pó. Agora o item novo tira o lugar do pior item guardado de raridade menor, e o diário diz qual
saiu. Obrigado pela ideia!"

## 12. A decisão e a entrega (08/12/2026)

O dono escolheu a opção B. Entregue num commit: `petgear.spare_for` e `lost_text`, o `lost` do `petgear.add`, o boletim
(`scrapped`, `dusted`), o baú do lugar (`dusted`, na página com `petDusted`), o covil, a Rainha (agora com `force`) e a
Reunião. **Conferir em 15/12** com a mesma régua: os épicos e lendários guardados nas contas cheias, o fluxo dos itens
(`pet_flow`) e o pó.

