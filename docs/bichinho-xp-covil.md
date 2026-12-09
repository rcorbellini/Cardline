# A experiência do covil (09/12/2026)

O pedido do dono: "parecia que covil tá dando experiência de mais... comparado a todo rotimo de jogo, isso pode tá ajudando a
quebrar o jogo". A régua: `uv run python scripts/bichinho_xp_covil.py [--de AAAA-MM-DD --ate AAAA-MM-DD]` (só lê o banco).

## O que existia

O chamado pagava `20 × worth(grau) × parte` de experiência, sem teto, no grau novo e na repetida do melhor. Antes de 08/12, 20
vezes o grau de então. Um chamado no grau 300 dava 1.216 de experiência. A defesa dá 1 por nível, o chefão de evento 60 por
queda e a Reunião 60 por irmão.

## A semana de 02 a 08/12 (a experiência que entrou nos baús)

| Conta | Fora do covil | Covil hoje | A (teto do X) | B (teto e só o grau novo) |
|---|---|---|---|---|
| a que mais chama | 8.396 | 94.345 (92%) | 20.300 | 20.300 |
| a segunda | 10.148 | 52.244 (84%) | 26.400 | 21.420 |
| a terceira | 7.739 | 27.840 (78%) | 6.400 | 0 |
| a mais forte sem covil | 3.279 | 0 | 0 | 0 |

A experiência vira nível, o nível vira o teto do item (`petgear.cap`, 12 vezes o nível) e o item vira força e grau: a bola de
neve que deixou as contas acima do nível 340 e as abaixo do 125, sem ninguém no meio.

## A conversão (medida e recusada)

Refazendo o covil da vida de cada bichinho ativo pela B: de 482 para 363, de 342 para 203 e de 419 para 158 níveis. As forças
que o nível dá caem até 63%, e o muro não muda (3.195 → 3.193, 3.680 → 3.679, 3.840 → 3.840: `bichinho_muro.py` com
`forcas:F`): a força está nos itens, de 2.300 a 4.900, que ficam. A conversão tiraria os talentos (de 80 para 31 na maior
queda: um refazer de graça) e deixaria o teto do item abaixo dos itens que ele usa. O dono escolheu a B sem conversão.

## Conferir em 16/12

A semana de 09 a 15/12 na régua: o covil de cada conta perto da coluna B e a distância para as contas sem covil.
