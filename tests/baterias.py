"""As baterias de teste: cada teste cai em uma só, pela primeira regra que casa com o arquivo e o nome dele.

A esteira do GitHub (`.github/workflows/testes.yml`) roda uma bateria por passo, com o resultado de cada uma no resumo do
PR (`scripts/ci/bateria.py`). Na máquina, `uv run -q pytest -q --bateria arena` roda só uma, e `--bateria todas` lista
quantos testes caem em cada.

A ordem importa: o teste do chefão no covil é do covil, e o do baú do chefão é do evento. Teste novo entra sozinho na
bateria certa quando o nome diz do que ele trata (`test_the_lair_...`, `test_..._arena_...`). Fora dos arquivos do bichinho
(`PET_FILES`), tudo é "cartas" (o núcleo do cardline); dentro, o que não casa com nada fica em "bichinho".
"""

from __future__ import annotations

import re

# (chave, título, o que cobre, as palavras que casam com "arquivo::nome", em minúsculas)
BATTERIES: list[tuple[str, str, str, tuple[str, ...]]] = [
    ("covil", "Covil",
     "o covil pelo grau: o chamado, a comida de cada grau, o salto, a experiência e o prêmio",
     ("lair", "covil")),
    ("evento", "Evento e chefões",
     "o chefão de evento, a Reunião dos Filhos, a Rainha, as relíquias, o berrante, as sessões do painel e a Grande Ruptura",
     ("event", "boss", "reunion", "queen", "relic", "chefoes", "petsessions", "petcall", "horn", "rupture", "petrupture", "ruptura",
      "brother")),
    ("arena", "Arena",
     "a arena contínua e o desafio: o ritmo, o alcance, a garra, as alianças, o suporte, o troféu e a Noite da Arena",
     ("arena", "challenge", "alliance", "champion", "trophy", "suporte_arena", "garra")),
    ("defesa", "Defesa",
     "a defesa dos lugares: o muro, as levas, os monstrinhos, o forte, a sobrevivência, a caça e a defesa ao vivo",
     ("defense", "petdefense", "defesa", "wall", "wave", "monster", "fort", "survival", "hunt", "frontier")),
    ("economia", "Economia (entrada e saída de recursos)",
     "o que entra e sai: moedas, pó, itens, o baú, a feira, o ferreiro, o refino, o elevar, os elixires e o fluxo",
     ("chest", "coin", "dust", "shop", "smith", "feira", "market", "apothecary", "flow", "economy", "scrap", "refin",
      "elevate", "loot", "prize", "nectar", "elixir", "forge", "gem", "atelier", "pocket", "metricas")),
    ("bichinho", "Bichinho (o resto)",
     "o resto do bichinho: o cuidado, a rede, as formas, os talentos, os lugares, a arte, o manual e o contrato do token",
     ()),
    ("cartas", "Cartas e site",
     "o núcleo do cardline: o reconhecimento, as pipelines, o overlay, a narração, a coleção, as contas e a página",
     ()),
]
KEYS = [key for key, *_ in BATTERIES]
# os arquivos do bichinho: só eles vão para as baterias do jogo (o "refine" do reconhecimento e o "album" das cartas não)
PET_FILES = ("pet", "bichinho", "praca", "suporte", "chefoes", "covil", "defesa", "gear")


def battery_of(nodeid: str) -> str:
    """A bateria de um teste pelo `nodeid` do pytest (`tests/test_pet.py::test_...[param]`).

    O arquivo decide primeiro (`test_petdefense_specials.py` é da defesa, mesmo no teste do chefão), e depois o nome. Cada
    palavra casa com o começo de uma palavra do nome ("wall" casa com "walls", não com "swallow")."""
    path, _, name = re.sub(r"\[.*\]$", "", nodeid.lower()).partition("::")
    stem = path.rsplit("/", 1)[-1].removesuffix(".py")
    if not any(word in stem for word in PET_FILES):
        return "cartas"
    for text in (stem, name):
        tokens = re.split(r"[^a-z0-9]+", text)
        for key, _title, _what, words in BATTERIES:
            if any(token.startswith(word) for word in words for token in tokens):
                return key
    return "bichinho"
