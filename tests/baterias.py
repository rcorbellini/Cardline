"""As baterias de teste: cada teste cai em uma só.

A esteira do GitHub (`.github/workflows/testes.yml`) roda uma bateria por check, com o resultado de cada uma no resumo do PR
(`scripts/ci/bateria.py`). Na máquina, `uv run -q pytest -q --bateria cartas` roda só uma, e `--bateria todas` lista quantos
testes caem em cada. Desde que o bichinho mudou para o aidlepets (22/12/2026), o cardline tem uma bateria só: o núcleo.
"""

from __future__ import annotations

# (chave, título, o que cobre, as palavras que casam com "arquivo::nome", em minúsculas)
BATTERIES: list[tuple[str, str, str, tuple[str, ...]]] = [
    ("cartas", "Cartas e site",
     "o núcleo do cardline: o reconhecimento, as pipelines, o overlay, a narração, a coleção, as contas e a página",
     ()),
]
KEYS = [key for key, *_ in BATTERIES]


def battery_of(nodeid: str) -> str:
    """A bateria de um teste pelo `nodeid` do pytest: hoje, sempre a do núcleo."""
    return "cartas"
