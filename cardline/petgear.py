"""O equipamento do bichinho: um item por vez, de seis tipos, cada um com três desenhos, um material por raridade e um
nível. O baú é da conta: os itens ficam quando o bichinho morre ou se aposenta, e o próximo usa.

- **O tipo** (`KINDS`) dá a força principal e o lugar no corpo (petart): o elmo na cabeça (defesa), os óculos nos olhos
  (inteligência), o lenço no pescoço (destreza), o amuleto no peito (vida), as luvas nas mãos (força) e as botas nos pés
  (velocidade). Cada tipo tem três desenhos (o gorro, o elmo e a coroa).
- **A raridade** (`RARITIES`): comum, incomum, raro, épico e lendário. Ela escolhe o material (couro, bronze, prata,
  cristal, ouro…), multiplica o poder e dá os bônus a mais, em outras forças.
- **O nível** vem de onde o item foi achado (o tamanho da pipeline, o nível da defesa) e sobe na forja, com moedas. O
  bônus nas forças cresce devagar com o nível; o poder (o que pesa na defesa dos lugares) cresce como os monstrinhos de
  lá, então o item achado num nível alto vale lá.
- **O elemento** (metade dos itens tem um) é a pedra do item: no bichinho do mesmo elemento, o poder sobe.

O nome sai das partes: "Coroa de ouro da Sombra", "Luvas de couro". As moedas são as do bichinho (`state.coins`).
"""

from __future__ import annotations

import random
import sqlite3
from datetime import datetime

STATS = ("vida", "forca", "inteligencia", "destreza", "velocidade", "defesa")
STAT_LABELS = {"vida": "vida", "forca": "força", "inteligencia": "inteligência", "destreza": "destreza",
               "velocidade": "velocidade", "defesa": "defesa"}
KINDS = {  # o tipo: o nome, a força principal e os três desenhos (na ordem do petart)
    "elmo": {"label": "Elmo", "stat": "defesa", "shapes": ("Gorro", "Elmo", "Coroa")},
    "oculos": {"label": "Óculos", "stat": "inteligencia", "shapes": ("Óculos", "Viseira", "Monóculo")},
    "lenco": {"label": "Lenço", "stat": "destreza", "shapes": ("Lenço", "Cachecol", "Capa")},
    "amuleto": {"label": "Amuleto", "stat": "vida", "shapes": ("Colar", "Amuleto", "Medalha")},
    "luvas": {"label": "Luvas", "stat": "forca", "shapes": ("Luvas", "Braçadeiras", "Manoplas")},
    "botas": {"label": "Botas", "stat": "velocidade", "shapes": ("Botas", "Sandálias", "Grevas")},
}
RARITIES = {  # o peso no sorteio (em mil), o quanto multiplica o bônus e o poder, e quantos bônus a mais
    "comum": {"label": "Comum", "weight": 560, "power": 1.0, "extras": 0},
    "incomum": {"label": "Incomum", "weight": 270, "power": 1.25, "extras": 1},
    "raro": {"label": "Raro", "weight": 120, "power": 1.6, "extras": 1},
    "epico": {"label": "Épico", "weight": 42, "power": 2.1, "extras": 2},
    "lendario": {"label": "Lendário", "weight": 8, "power": 2.8, "extras": 3},
}
ORDER = tuple(RARITIES)
MATERIALS = {  # o material de cada raridade: o nome e as três cores (a escura, a cor e a clara)
    "comum": (("de couro", "#4a2c18", "#8e5a34", "#c98f5c"), ("de pano", "#33344a", "#646a8a", "#a3a9c9"),
              ("de madeira", "#3a2610", "#7a5228", "#b9864e")),
    "incomum": (("de bronze", "#4e2c0c", "#b06a26", "#eaa461"), ("de cobre", "#4a200e", "#bd5a36", "#f39a72")),
    "raro": (("de prata", "#444c5a", "#a7b3c3", "#eef4fb"), ("de aço", "#262d36", "#6c7a8c", "#b9c6d6")),
    "epico": (("de cristal", "#22336a", "#6a8ae8", "#c6d6ff"), ("de ametista", "#34164e", "#9a58d6", "#dcb6ff")),
    "lendario": (("de ouro", "#6a4600", "#e3a812", "#fff1a6"), ("de âmbar", "#7a2e00", "#ff8c1a", "#ffe08a")),
}
GEMS = {"brasa": "#ff5a3a", "mare": "#3ab4ff", "folha": "#5adc5a", "raio": "#ffe23a", "sombra": "#c45aff", "rocha": "#5ae2d2"}
GEM_NONE = "#f2f2ff"
OF_ELEMENT = {"brasa": "da Brasa", "mare": "da Maré", "folha": "da Folha", "raio": "do Raio", "sombra": "da Sombra",
              "rocha": "da Rocha"}
GROWTH = 1.07  # o quanto o poder cresce por nível
MATCH = 1.15  # o item do mesmo elemento do bichinho
CHEST = 60  # quantos itens cabem no baú
LEVEL_MAX = 9999


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")


def roll_rarity(rng: random.Random, luck: int = 0) -> str:
    """A raridade do item achado. `luck` 1 (a carta rara, o chefão) tira o comum e dobra as chances do resto."""
    keys = list(ORDER[luck:]) if luck else list(ORDER)
    weights = [RARITIES[k]["weight"] * (2 if luck and k != keys[0] else 1) for k in keys]
    return rng.choices(keys, weights)[0]


def make(rng: random.Random, level: int, luck: int = 0, element: str | None = None) -> dict:
    """Um item novo (ainda fora do baú): o tipo, o desenho, a raridade, o nível, a pedra e a semente dos detalhes."""
    kind = rng.choice(list(KINDS))
    return {"kind": kind, "shape": rng.randrange(3), "rarity": roll_rarity(rng, luck), "level": max(1, min(LEVEL_MAX, int(level))),
            "element": element if element is not None else rng.choice([None, *GEMS]) if rng.random() < .5 else None,
            "seed": rng.randrange(2 ** 31)}


def material(item) -> tuple[str, str, str, str]:
    options = MATERIALS[item["rarity"]]
    return options[item["seed"] % len(options)]


def name(item) -> str:
    shape = KINDS[item["kind"]]["shapes"][item["shape"] % 3]
    tail = f" {OF_ELEMENT[item['element']]}" if item["element"] in OF_ELEMENT else ""
    return f"{shape} {material(item)[0]}{tail}"


def colors(item) -> list[str]:
    """As quatro cores do equipamento no desenho (petart.palette): a escura, a cor, a clara e a pedra."""
    _, dark, base, light = material(item)
    return [dark, base, light, GEMS.get(item["element"], GEM_NONE)]


def bonus(item) -> dict[str, int]:
    """O que o item soma nas forças: a principal do tipo e, da raridade incomum em diante, as outras sorteadas."""
    mult, level = RARITIES[item["rarity"]]["power"], item["level"]
    main = KINDS[item["kind"]]["stat"]
    out = {main: round(mult * (3 + .5 * level))}
    rest = [s for s in STATS if s != main]
    random.Random(item["seed"]).shuffle(rest)
    for stat in rest[:RARITIES[item["rarity"]]["extras"]]:
        out[stat] = round(mult * (1.2 + .25 * level))
    return out


def power(item, element: str | None = None) -> float:
    """O peso do item na defesa: cresce com o nível como os monstrinhos, e mais no bichinho do mesmo elemento."""
    if not item:
        return 1.0
    value = RARITIES[item["rarity"]]["power"] * GROWTH ** item["level"]
    return value * (MATCH if element and item["element"] == element else 1.0)


def forge_cost(item) -> int:
    """O preço de subir um nível na forja: cresce com o nível e com a raridade."""
    return round((25 + 10 * item["level"] ** 1.5) * RARITIES[item["rarity"]]["power"])


STOCK = 4  # quantos itens o ferreiro da feira tem por dia
STOCK_ODDS = {"comum": 50, "incomum": 30, "raro": 15, "epico": 5}  # o lendário não se vende: só se acha


def stock(user_id: int, day: str, level: int) -> list[dict]:
    """O estoque do dia do ferreiro, para uma conta: o mesmo o dia todo (abrir de novo não sorteia outro), do nível do
    bichinho, um pouco acima ou abaixo."""
    rng = random.Random(f"ferreiro:{user_id}:{day}")
    out = []
    for _ in range(STOCK):
        item = make(rng, max(1, level + rng.randint(-2, 3)))
        item["rarity"] = rng.choices(list(STOCK_ODDS), list(STOCK_ODDS.values()))[0]
        out.append(item)
    return out


def price(item) -> int:
    """O preço no ferreiro: cresce com o nível e bem mais com a raridade."""
    return round((60 + 12 * item["level"]) * RARITIES[item["rarity"]]["power"] ** 1.5)


def scrap_value(item) -> int:
    """As moedas de desmontar um item."""
    return round((3 + item["level"]) * RARITIES[item["rarity"]]["power"])


def describe(item, element: str | None = None) -> dict:
    """O item para a página: o nome, a raridade, o nível, os bônus, o poder e as cores do ícone."""
    add = bonus(item)
    return {"id": item["id"], "kind": item["kind"], "kind_label": KINDS[item["kind"]]["label"], "shape": item["shape"] % 3,
            "name": name(item), "rarity": item["rarity"], "rarity_label": RARITIES[item["rarity"]]["label"], "level": item["level"],
            "element": item["element"], "stat": KINDS[item["kind"]]["stat"],
            "bonus": [{"stat": s, "label": STAT_LABELS[s], "value": v} for s, v in add.items()],
            "power": round(power(item, element), 2), "match": bool(element and item["element"] == element),
            "colors": colors(item), "pet_id": item["pet_id"], "forge": forge_cost(item), "scrap": scrap_value(item),
            "source": item["source"]}


# --- o baú ----------------------------------------------------------------------------------------

def items(con: sqlite3.Connection, user_id: int) -> list[sqlite3.Row]:
    return con.execute("SELECT * FROM pet_gear WHERE user_id = ? ORDER BY id", (user_id,)).fetchall()


def worn(con: sqlite3.Connection, pet_id: int) -> sqlite3.Row | None:
    """O item que o bichinho está usando."""
    return con.execute("SELECT * FROM pet_gear WHERE pet_id = ?", (pet_id,)).fetchone()


def add(con: sqlite3.Connection, user_id: int, item: dict, source: str, now: float) -> int | None:
    """Põe um item no baú. Cheio, o baú desmonta o pior comum ou incomum que não está em uso para abrir lugar; sem
    nenhum assim, o item novo não entra (devolve None)."""
    count = con.execute("SELECT COUNT(*) FROM pet_gear WHERE user_id = ?", (user_id,)).fetchone()[0]
    if count >= CHEST:
        spare = con.execute("SELECT id FROM pet_gear WHERE user_id = ? AND pet_id IS NULL AND rarity IN ('comum', 'incomum')"
                            " ORDER BY rarity = 'incomum', level, id LIMIT 1", (user_id,)).fetchone()
        if spare is None:
            return None
        con.execute("DELETE FROM pet_gear WHERE id = ?", (spare["id"],))
    cur = con.execute("INSERT INTO pet_gear(user_id, kind, shape, rarity, level, element, seed, found_at, source)"
                      " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                      (user_id, item["kind"], item["shape"], item["rarity"], item["level"], item["element"], item["seed"],
                       _iso(now), source))
    return cur.lastrowid


def own(con: sqlite3.Connection, user_id: int, item_id: int) -> sqlite3.Row:
    row = con.execute("SELECT * FROM pet_gear WHERE id = ? AND user_id = ?", (item_id, user_id)).fetchone()
    if row is None:
        raise LookupError("Esse item não está no seu baú.")
    return row


def equip(con: sqlite3.Connection, user_id: int, item_id: int, pet_id: int) -> sqlite3.Row:
    """Veste o item no bichinho (o que ele usava volta para o baú)."""
    row = own(con, user_id, item_id)
    con.execute("UPDATE pet_gear SET pet_id = NULL WHERE pet_id = ?", (pet_id,))
    con.execute("UPDATE pet_gear SET pet_id = ? WHERE id = ?", (pet_id, row["id"]))
    return own(con, user_id, item_id)


def release(con: sqlite3.Connection, pet_id: int) -> None:
    """O bichinho que morre ou se aposenta devolve o item ao baú."""
    con.execute("UPDATE pet_gear SET pet_id = NULL WHERE pet_id = ?", (pet_id,))


def forget(con: sqlite3.Connection, user_id: int) -> None:
    con.execute("DELETE FROM pet_gear WHERE user_id = ?", (user_id,))
