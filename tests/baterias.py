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
    ("numeros", "Números do jogo (balanceamento e economia)",
     "a fotografia das constantes da luta, da progressão e da economia e a ficha do lutador das builds da régua; mudar "
     "pede a aprovação do dono (tests/numeros/)",
     ("numeros",)),
    ("covil", "Covil",
     "o covil pelo grau: o chamado, a comida de cada grau, o salto, a experiência e o prêmio",
     ("lair", "covil")),
    ("evento", "Evento e chefões",
     "o chefão de evento, a Reunião dos Filhos, a Rainha, as relíquias, o berrante, as sessões do painel e a Grande Ruptura",
     ("event", "boss", "reunion", "queen", "relic", "chefoes", "petsessions", "petcall", "horn", "rupture", "petrupture",
      "ruptura", "brother")),
    ("arena", "Arena",
     "a arena contínua e o desafio: o ritmo, o alcance, a garra, as alianças, o suporte, o troféu e a Noite da Arena",
     ("arena", "challenge", "alliance", "champion", "trophy", "suporte_arena", "garra")),
    ("defesa", "Defesa",
     "a defesa dos lugares: o muro, as levas, os monstrinhos, o forte, a sobrevivência, a caça e a defesa ao vivo",
     ("defense", "petdefense", "defesa", "wall", "wave", "monster", "fort", "survival", "hunt", "frontier")),
    ("economia", "Economia (entrada e saída de recursos)",
     "o que entra e sai: moedas, pó, itens, o baú, a feira, o ferreiro, o refino, o elevar, os elixires e o fluxo",
     ("chest", "coin", "dust", "shop", "smith", "feira", "market", "apothecary", "flow", "economy", "scrap", "refin",
      "elevate", "loot", "prize", "nectar", "elixir", "forge", "gem", "atelier", "pocket", "metricas", "pays", "league")),
    ("arte", "Bichinho: arte e corpo",
     "os sprites, as camadas e as poses, as espécies, o visual comprado, a cara dos únicos e a leitura de cada corpo",
     ("sprite", "art", "petlayers", "folha", "leitura", "outline", "body", "appearance", "atlas", "frame", "portrait",
      "rabo", "cuia", "thunder", "golem", "dante", "serpente", "leiteiro", "jougofix", "species", "armor", "aura", "color",
      "pixel", "manifest", "selection", "strike")),
    ("contrato", "Bichinho: token, contrato, manual e chat",
     "o que os programas e as outras contas alcançam: as rotas e o token, o OpenAPI, o manual, o chat, a agenda, o boletim, "
     "as contas sintéticas e as migrações do banco",
     ("token", "petopenapi", "petmanual", "petchat", "chat", "petagenda", "report", "bots", "route", "migrat", "schema",
      "deleting", "stream", "recursao", "lever", "design", "player", "human", "accounts")),
    ("cuidado", "Bichinho: cuidado e vida",
     "o cuidado do dia a dia: a comida, o carinho e a bronca, a rede que aprende, a personalidade, o sono, a doença, a morte e "
     "o que fica de quem se vai",
     ("network", "praise", "scolding", "stimulus", "care", "food", "sick", "dies", "death", "sadness", "sweep", "shiny",
      "guarana", "acai", "playing", "personality", "mood", "legacy", "fusion", "farewell", "medicine", "sleeping", "health",
      "seed", "nature", "element", "gesture", "first", "wakes")),
    ("forca", "Bichinho: força (treino, talentos, itens e lutador)",
     "o que deixa o bichinho forte: o treino, a experiência e o nível, as formas, a árvore de talentos, os itens e os únicos, "
     "e a ficha do lutador (o ritmo, o alcance, o crítico, o combo)",
     ("training", "experience", "level", "talent", "tree", "form", "album", "stage", "growing", "gear", "equipment", "item",
      "legendary", "unique", "quality", "assimilation", "spear", "rate", "reach", "fighter", "single", "crit", "slow", "root",
      "power", "combo", "partners", "walking", "build", "sheet", "coach", "loadout", "six", "eighty", "competing", "mantle",
      "aid", "support", "overkill", "command")),
    ("lugares", "Bichinho: lugares, rancho e rotina",
     "a vida fora de casa: os lugares e o clima, a praça, o rancho e os moradores, as expedições e o guardião, a reserva, a "
     "troca e as metas do dia, da semana e da vida",
     ("place", "home", "ranch", "resident", "expedition", "trip", "trail", "island", "guardian", "weather", "capsule",
      "swap", "reserve", "posts", "team", "quota", "goals", "milestone", "life", "monstrodex", "spin", "square", "praca",
      "touching", "who", "looking", "server", "two", "autosave", "round", "no")),
    ("bichinho", "Bichinho: o resto",
     "o que não cai em nenhuma das baterias do bichinho acima",
     ()),
    ("cartas", "Cartas e site",
     "o núcleo do cardline: o reconhecimento, as pipelines, o overlay, a narração, a coleção, as contas e a página",
     ()),
]
KEYS = [key for key, *_ in BATTERIES]
# os arquivos do bichinho: só eles vão para as baterias do jogo (o "refine" do reconhecimento e o "album" das cartas não)
PET_FILES = ("pet", "bichinho", "praca", "suporte", "chefoes", "covil", "defesa", "gear", "numeros")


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
