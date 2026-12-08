"""O alvo de cada chefão (08/12/2026, o pedido do dono): o que a régua (`scripts/bichinho_chefoes_habilidades.py`) tem de
medir para dizer que ele é quem a ficha diz (`docs/bichinho-chefoes-identidade.md`, "O alvo de cada um").

Cada alvo é (o que diz, o contexto, a medida, a operação, o limite). O contexto é `evento`, `reuniao` ou `furia`; a medida é
uma das chaves da régua (o docstring dela as lista); o limite é um número ou outra medida, (contexto, medida[, quanto a mais]).
Quem define e muda os alvos é o agente `bichinho-chefoes`; o dono decide o jeito.
"""

from __future__ import annotations

ALVOS: dict[str, list[tuple]] = {}
