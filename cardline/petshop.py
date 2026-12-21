"""A feira que cresce (17/11/2026, o dono: "o ferreiro está inútil; quem sabe uma forma de upar ele e ele começar a dar
itens melhores; os níveis da loja precisam ter limite pelo nível do personagem, e os últimos precisam ter chance, mesmo
pequena, real de vir algo bom, como o gamble do Diablo"). A proposta está em `docs/bichinho-feira-rancho-dex.md`.

- **O nível de cada barraca** (a quitanda, o boticário e o ferreiro), de 1 a 10, é da conta (`pet_mats`, chave
  `loja:<barraca>`). Sobe com moedas e um material da barraca (`invest`), e só até o que o bichinho de agora deixa
  (`cap`: um a cada 15 níveis dele). Com recursos sobrando, o bichinho novo não leva a barraca ao topo.
- **O ferreiro**: o estoque cresce (4 a 8), o nível varia em volta do que o bichinho veste (`smith_level`), a raridade melhora (o épico de 2% a perto de 13%); a encomenda (nível 3,
  o tipo; nível 5, também a pedra); a pedra de proteção (nível 7, uma por semana); e **a aposta** (nível 8 a 10, como a
  Kadala do Diablo 3): um item do tipo escolhido, às cegas, com chance pequena e real de lendário (um único).
- **A quitanda**: a comida rara de cada elemento (nível 5) e o bolo (nível 8). O bolo é um por dia; a rara, três de
  cada por dia, cada compra o triplo da anterior (500, 1.500, 4.500), e no nível 9 uma quarta (13.500) (07/12/2026, o
  dono: "triplicando o valor a cada nova compra (isso não impacta no valor de revenda)"). E compra de volta
  as comidas que ela vende. No nível 3, paga 30% do preço nas comuns e raras e 15% nas épicas. No 7, 70% e 30%.
- **O ateliê** (23/11/2026, o dono): sobe só com moedas. No nível 3 vende o baú de 80 lugares; no 5, o de 100; no 7, o
  de 120; no 9, o de 140 (os dois últimos de 03/12/2026, o dono: "vamos criar de 120, 140 e redistribuir eles nos lvl do
  ateliê"). Cada baú é uma compra única da conta (`pet_mats`, chave `bau`: quantos lugares), e caro (`CHESTS`). Desde
  03/12/2026 ele vende só o rastro: a tinta e o chapéu saíram (`petlook.RETIRED`).
- **O boticário**: o remédio forte (nível 3), o tônico (nível 5), o açaí (nível 6, um por dia; nível 9, dois) e o
  terceiro remédio do dia em cada cota (nível 8, pelo triplo do segundo; 14/12/2026, o dono: "vai liberar mais um no
  limite de compra de remédio, custando 3* o valor do último remédio"). O
  açaí entra nos mesmos 3 energéticos do dia do guaraná (`pet.BOOST_DAY`): quem compra o açaí leva um guaraná a menos.
  É o pedido do dono (18/11/2026, "de forma controlada e só conforme for upando"): o máximo de energia da loja por dia
  vai de 105 para 170 no nível 6 e 235 no 9.
"""

from __future__ import annotations

import random
import sqlite3
from datetime import datetime

from . import pet, petgear, petmetrics

SHOPS = ("quitanda", "boticario", "ferreiro", "atelie")
TOP = 10
CAP_EVERY = 15  # um nível de barraca a cada tantos níveis do bichinho
COINS = {2: 5_000, 3: 12_000, 4: 25_000, 5: 45_000, 6: 75_000, 7: 120_000, 8: 180_000, 9: 260_000, 10: 360_000}  # as moedas de cada nível
MATERIAL = {  # o que cada barraca pede além das moedas, pelo nível de destino
    "ferreiro": ("po", lambda n: 15 * n * n, "de pó de forja"),
    "quitanda": ("rara", lambda n: n - 1, "comidas raras (de qualquer elemento)"),
    "boticario": ("remedio", lambda n: 2 * n, "remédios"),
    "atelie": None,  # só moedas
}
UNLOCKS = {  # o que cada nível abre, em palavras (a página)
    "ferreiro": {1: "o Berrante de laço: chama os bichinhos dos amigos de laço para o chefão (um por semana)", 2: "um item a mais no estoque", 3: "a encomenda: um item por dia do tipo e conjunto escolhidos", 4: "mais épicos",
                 5: "a encomenda com a pedra escolhida", 6: "mais épicos", 7: "a pedra de proteção e o Berrante do rancho, um de cada por semana",
                 8: "a aposta: às cegas, com chance de lendário (0,5%)", 9: "a aposta com 1% de lendário", 10: "a aposta com 2% de lendário, e o prêmio: a Prateleira de Mestre, um lugar a mais de item no rancho"},
    "quitanda": {3: "a compra das comuns e raras por 30% do preço e das épicas por 15%", 5: "a comida rara de cada elemento, três de cada por dia (cada uma o triplo da anterior)",
                 7: "a compra das comuns e raras por 70% do preço e das épicas por 30%", 8: "o bolo de festa, um por dia",
                 9: "a quarta comida rara de cada elemento por dia",
                 10: "o prêmio: a Cornucópia, o dobro de comida rara por dia (oito de cada; da quinta em diante o preço triplica de novo)"},
    "atelie": {3: "o baú de 80 lugares (uma vez por conta)", 5: "o baú de 100 lugares (uma vez por conta)",
               7: "o baú de 120 lugares (uma vez por conta)", 9: "o baú de 140 lugares (uma vez por conta)",
               10: "o prêmio: o Baú Dobrado, o dobro do espaço do baú que você tem (o de 140 vira 280)"},
    "boticario": {3: "o remédio forte (+80 de saúde)", 5: "o tônico (saúde e alegria)",
                  6: "o açaí, um por dia (no lugar de um dos três guaranás), e o Elixir do avesso, um por semana (troca de lugar os dois elementos do bichinho)",
                  8: "o terceiro remédio do dia em cada cota (o comum; o forte e o tônico), pelo triplo do segundo",
                  9: "dois açaís por dia", 10: "o prêmio: o Leito de Ervas, uma vaga a mais de morador no rancho"},
}
PRIZES = {  # o prêmio de quem leva a barraca ao nível 10 (18/12/2026, o dono: "prêmios pra quem chegar no lvl 10 de cada feirante, coisas únicas")
    "ferreiro": ("A Prateleira de Mestre", "um lugar a mais de item no rancho"),
    "boticario": ("O Leito de Ervas", "uma vaga a mais de morador no rancho"),
    "quitanda": ("A Cornucópia", "o dobro de comida rara por dia (8 de cada), e da quinta em diante o preço triplica de novo"),
    "atelie": ("O Baú Dobrado", "o dobro do espaço do baú, sempre sobre o baú de agora"),
}
ACAI_PRICE = 4_000  # o açaí do boticário (dobra como o guaraná, pelos energéticos já comprados no dia)
ACAI_DAY = {6: 1, 9: 2}  # quantos açaís por dia, pelo nível do boticário
MED_EXTRA_LEVEL = 8  # o nível do boticário que vende o terceiro remédio do dia em cada cota (`pet.MED_DAY` + 1)
MED_EXTRA_STEP = 3  # o remédio a mais custa o triplo do anterior (o segundo é o dobro do primeiro): 1, 2 e 6 vezes o preço
RARE_PRICE, CAKE_PRICE = 500, 3_000  # o preço base (o da primeira do dia e o da venda de volta)
RARE_DAY = {5: 3, 9: 4, 10: 8}  # quantas de cada comida rara a quitanda vende por dia, pelo nível dela
RARE_BEYOND = 4  # o teto de antes do prêmio (`RARE_DAY[9]`): da quinta compra do dia em diante, o preço triplica de novo
RARE_STEP = 3  # cada compra da mesma rara no dia custa o triplo da anterior (a venda de volta fica no `RARE_PRICE`)
STONE_PRICE = 25_000
GAMBLE = {8: (.005, .10), 9: (.01, .15), 10: (.02, .20)}  # a aposta: a chance de lendário e de épico, pelo nível
GAMBLE_DAY = 3
# o Berrante de laço (sugestão #18, 24/11/2026; o nome e um por semana desde 09/12/2026, o dono: "vender apenas 1 por semana e
# dar um nome composto pra ele igual aos outros"). Eram dois por dia (três no ferreiro 4): o chamado virou a decisão da semana
BERRANTE_PRICE = 4_500
BERRANTE_LABEL = "Berrante de laço"
# o Berrante do rancho (09/12/2026, o pedido do dono: "precisa liberar em lvl mais alto do ferreiro e precisa de um valor que vai
# fazer alguém pensar bem antes de ter que usar ele"): leva até três moradores da conta para o chefão (`petcall.ranch_call`).
# As contas mais ricas ganham de 170 a 285 mil moedas por dia (`scripts/bichinho_berrante_rancho.py`, `economia_bichinho.py`)
RANCH_HORN, RANCH_HORN_LABEL = "berrante_rancho", "Berrante do rancho"
RANCH_HORN_PRICE, RANCH_HORN_LEVEL = 300_000, 7


HORNS = {"berrante_reforco": ("Berrante de reforço", 4_500), "berrante_comando": ("Berrante de comando", 4_500)}


def horn_stock(con: sqlite3.Connection, user_id: int, state: dict, now: float) -> dict:
    bought = daily(state, pet._day(now))["n"]
    mats = petgear.mats(con, user_id)
    return {key: {"label": label, "price": price if not bought.get(key) else None, "have": mats.get(key, 0)}
            for key, (label, price) in HORNS.items()}


def buy_horn(con: sqlite3.Connection, row: sqlite3.Row, state: dict, key: str, now: float) -> int:
    label, price = HORNS[key]
    bought = daily(state, pet._day(now))["n"]
    if bought.get(key):
        raise pet.Limit(f"O {label} de hoje acabou. Amanhã tem outro.")
    if state["coins"] < price:
        raise ValueError(f"Faltam moedas para comprar o {label}: custa {price}.")
    state["coins"] -= price
    bought[key] = 1
    petgear.flow(con, row["user_id"], "moedas", -price, key)
    petgear.give(con, row["user_id"], key, 1, "comprado")
    return price


def week_of(now: float) -> int:
    """A semana de agora como número (ano e semana ISO: 202648), para os limites da conta que viram na segunda."""
    y, w, _ = datetime.fromtimestamp(now).isocalendar()
    return y * 100 + w


def week_open(con: sqlite3.Connection, user_id: int, key: str, now: float) -> bool:
    """Se a feira ainda vende o `key` desta semana para a conta (o limite é da conta, não do bichinho: `<key>_semana`)."""
    return petgear.mats(con, user_id).get(f"{key}_semana", 0) != week_of(now)


def _week_sold(con: sqlite3.Connection, user_id: int, key: str, now: float) -> None:
    con.execute("INSERT INTO pet_mats(user_id, key, n) VALUES (?, ?, ?) ON CONFLICT(user_id, key) DO UPDATE SET n = excluded.n",
                (user_id, f"{key}_semana", week_of(now)))
ELIXIR = "elixir"  # o Elixir do avesso (a sugestão #20, 24/11/2026): inverte o par de elementos do bichinho (`pet.lead`)
ELIXIR_LEVEL = 6  # o nível do boticário que vende
ELIXIR_PRICE = 20_000  # um por semana por conta: o limite é o custo de verdade, porque as moedas sobram
# os elixires do refazer (14/12/2026, o dono): o do molde redistribui as forças investidas (`pet.remold`), e o do
# esquecimento toma o lugar do refazer da árvore (o grátis e o pago, de moedas e pó). Cada um sai um por semana por conta,
# em qualquer nível do boticário: o refazer era de todos, e o preço e a semana são a trava ("o refazer é caro de verdade")
MOLDE, ESQUECER = "molde", "esquecimento"
POTIONS = {  # a chave -> o nome, o nível do boticário que vende e o preço
    ELIXIR: ("Elixir do avesso", ELIXIR_LEVEL, ELIXIR_PRICE),
    MOLDE: ("Elixir do molde", 1, 400_000),
    ESQUECER: ("Elixir do esquecimento", 1, 400_000),
}
# o baú maior do ateliê: os lugares -> (o nível que vende, o preço). O de 120 e o de 140 (03/12/2026) seguem a subida do
# de 80 para o de 100 (o preço dobra a cada 20 lugares, mais ou menos): a semana da economia toda soma uns 3,5 milhões de
# moedas, e as contas mais ricas guardam perto de 900 mil
CHESTS = {80: (3, 80_000), 100: (5, 200_000), 120: (7, 400_000), 140: (9, 750_000)}
SELL = {3: .3, 7: .7}
SELL_EPIC = {3: .15, 7: .3}  # as épicas têm preço alto e são um prêmio para usar no bichinho


def has_prize(con: sqlite3.Connection, user_id: int, shop: str) -> bool:
    """Se a conta levou essa barraca ao nível 10 (o prêmio do feirante)."""
    return level(con, user_id, shop) >= TOP


def level(con: sqlite3.Connection, user_id: int, shop: str) -> int:
    return max(1, petgear.mats(con, user_id).get(f"loja:{shop}", 1))


def levels(con: sqlite3.Connection, user_id: int) -> dict[str, int]:
    """O nível de cada barraca, de uma vez (a cena da feira desenha cada uma pelo nível dela)."""
    mats = petgear.mats(con, user_id)
    return {k: max(1, mats.get(f"loja:{k}", 1)) for k in SHOPS}


def cap(pet_level: int) -> int:
    """O nível mais alto de barraca que um bichinho desse nível deixa subir."""
    return min(TOP, 1 + max(0, pet_level) // CAP_EVERY)


def next_cost(shop: str, now_level: int) -> dict | None:
    """O que o próximo nível pede (None no topo)."""
    n = now_level + 1
    if n > TOP:
        return None
    key, qty, label = MATERIAL[shop] or (None, lambda _: 0, "")
    return {"to": n, "coins": COINS[n], "material": key, "qty": qty(n), "label": label, "opens": UNLOCKS[shop].get(n)}


def invest(con: sqlite3.Connection, row: sqlite3.Row, state: dict, shop: str) -> str:
    """Sobe a barraca um nível: gasta as moedas e o material. Barra no teto do bichinho, com o motivo."""
    if shop not in SHOPS:
        raise ValueError("Essa barraca não sobe de nível.")
    now_level = level(con, row["user_id"], shop)
    cost = next_cost(shop, now_level)
    if cost is None:
        raise ValueError(f"{pet.STALLS[shop]['label']} já está no nível {TOP}, o máximo.")
    top = cap(pet.level_of(state["xp"]))
    if cost["to"] > top:
        raise ValueError(f"{row['name']} ainda é pequeno para isso: no nível {pet.level_of(state['xp'])}, ele deixa a barraca chegar ao "
                         f"nível {top}. O próximo vem no nível {CAP_EVERY * (cost['to'] - 1)} dele.")
    if state["coins"] < cost["coins"]:
        raise ValueError(f"Faltam moedas: o nível {cost['to']} pede {cost['coins']}.")
    key, qty = cost["material"], cost["qty"]
    if key is None:
        pass
    elif key == "po":
        if not petgear.take(con, row["user_id"], "po", qty, "barracas"):
            raise ValueError(f"Falta pó de forja: o nível {cost['to']} pede {qty}. O pó vem de desmontar itens.")
    else:
        pool = list(pet.RARE_OF.values()) if key == "rara" else ["remedio"]
        if sum(state["items"].get(k, 0) for k in pool) < qty:
            raise ValueError(f"Faltam {cost['label']}: o nível {cost['to']} pede {qty}.")
        left = qty
        for k in sorted(pool, key=lambda x: -state["items"].get(x, 0)):  # gasta primeiro das que ele tem mais
            used = min(left, state["items"].get(k, 0))
            state["items"][k] = state["items"].get(k, 0) - used
            left -= used
            if not left:
                break
    state["coins"] -= cost["coins"]
    petgear.flow(con, row["user_id"], "moedas", -cost["coins"], "barracas")
    con.execute("INSERT INTO pet_mats(user_id, key, n) VALUES (?, ?, ?) ON CONFLICT(user_id, key) DO UPDATE SET n = excluded.n",
                (row["user_id"], f"loja:{shop}", cost["to"]))
    petmetrics.count(con, row["user_id"], "feira", f"barraca:{shop}:{cost['to']}", v=pet.level_of(state["xp"]))
    if key is not None:
        petmetrics.count(con, row["user_id"], "feira", f"material:{shop}:{key}", n=qty)
    return f"{pet.STALLS[shop]['label']} subiu para o nível {cost['to']}" + (f": agora tem {cost['opens']}." if cost["opens"] else ".")


# --- o ferreiro -----------------------------------------------------------------------------------

def stock_size(lvl: int) -> int:
    return petgear.STOCK + (lvl - 1) // 2


def odds(lvl: int) -> dict[str, float]:
    """A raridade do estoque pelo nível do ferreiro (o lendário não se vende)."""
    epic = 2 + 1.2 * (lvl - 1)
    rare = 15 + 2 * (lvl - 1)
    common = max(10, 53 - 5 * (lvl - 1))
    return {"comum": common, "incomum": max(0.0, 100 - common - rare - epic), "raro": rare, "epico": epic}


# o nível do que o ferreiro faz (07/12/2026, o dono: "hoje praticamente todos estão vindo como upgrade; faz uma
# porcentagem só vir, alterna mais os níveis"). Ele fazia tudo no teto do item (12 × o nível do bichinho), e os bichinhos
# vestem de 30% a 100% do teto (a mediana, 52%), então quase tudo passava o vestido. Agora o nível parte do que o bichinho
# veste no mesmo lugar: com a chance `SMITH_UP` (`ORDER_UP` na encomenda), entre o vestido e o teto; senão, entre
# `SMITH_LOW` do vestido e ele (não passa). O lugar vazio sempre ganha a seta: perto do teto, como antes
SMITH_UP = .3
ORDER_UP = .5  # a encomenda é paga e do tipo escolhido: metade das vezes vale a troca
SMITH_LOW = .7
SMITH_FLOOR = .25  # quem veste abaixo disto do teto (o item do começo) é tratado como o lugar vazio: o ferreiro não faz sucata


# o teto do ferreiro (11/12/2026, o dono: "o ferreiro não pode, ele tá atalhando tempo de farm"): o ferreiro faz até o
# teto do bichinho (12 × o nível dele) e também até o recorde da defesa da conta (o nível mais alto já passado, com o
# começo da região, como o item da defesa conta), mais uma folga pequena (`SMITH_MARGIN`, no mínimo `SMITH_SLACK`
# níveis) para destravar o muro. Antes ele fazia no teto do bichinho, e quem tinha bichinho alto e defesa atrasada
# comprava item de 2 vezes o recorde (um épico 5.450 da aposta com a defesa em 2.857). A simulação do muro (docs/decisoes.md):
# com os itens cortados no recorde exato o muro para perto dele (0,97 a 1,10 × o recorde); com 10% a mais, anda.
# O covil, a Rainha e a defesa ficam como estão: o covil e a defesa rendem o nível que se venceu
SMITH_MARGIN = 1.1
SMITH_SLACK = 50


def defense_record(con: sqlite3.Connection, user_id: int) -> int:
    """O recorde da defesa da conta: o nível mais alto já passado num lugar, mais o começo da região dele (0 sem defesa)."""
    from . import petdefense  # aqui dentro: petdefense importa a feira pelo pet
    rows = con.execute("SELECT place, best FROM pet_defense WHERE user_id = ?", (user_id,)).fetchall()
    return max([r[1] + petdefense.REGIONS.get(r[0], {}).get("start", 0) for r in rows if r[1]] or [0])


def smith_top(con: sqlite3.Connection, user_id: int, top: int) -> int:
    """O nível mais alto do que o ferreiro faz (o estoque, a encomenda e a aposta): o teto do bichinho (`top`), sem
    passar do recorde da defesa da conta mais a folga."""
    record = defense_record(con, user_id)
    level = max(1, min(int(top), max(int(record * SMITH_MARGIN), record + SMITH_SLACK)))
    return petgear.late_level(level)  # a segurada depois do 6.000: o ferreiro segue a régua do drop (21/12/2026)


def smith_level(rng: random.Random, top: int, worn: int | None, up: float = SMITH_UP) -> int:
    """O nível de um item do ferreiro: passa o vestido no mesmo lugar (`worn`) com a chance `up`, até o teto; senão fica
    entre `SMITH_LOW` do vestido e ele. Sorteia sempre dois números, para o resto do estoque não mudar com o vestido."""
    roll, u = rng.random(), rng.random()
    top = max(1, int(top))
    if not worn or worn < top * SMITH_FLOOR:  # o lugar vazio (ou quase): qualquer item é melhor
        return max(1, round(top * (.85 + .15 * u)))
    if worn < top and roll < up:
        return worn + 1 + int(u * (top - worn))
    hi = max(1, min(worn, top))
    lo = max(1, int(hi * SMITH_LOW))
    return min(hi, lo + int(u * (hi - lo + 1)))


def stock(user_id: int, day: str, item_level: int, lvl: int, worn: dict[str, int] | None = None) -> list[dict]:
    """O estoque do dia: o mesmo o dia todo (o tipo, a raridade e a pedra), mais itens e melhores com o nível do ferreiro.
    O nível parte do que o bichinho veste em cada lugar (`worn`, o tipo -> o nível): só uma parte passa (`smith_level`)."""
    rng = random.Random(f"ferreiro:{user_id}:{day}")
    o = odds(lvl)
    out = []
    for _ in range(stock_size(lvl)):
        item = petgear.make(rng, item_level)
        item["level"] = smith_level(rng, item_level, (worn or {}).get(item["kind"]))
        item["rarity"] = rng.choices(list(o), list(o.values()))[0]
        out.append(petgear.uniquify(item) | {"source": "ferreiro"})
    return out


def daily(state: dict, day: str) -> dict:
    """O que já se comprou hoje na feira que tem limite por dia (a encomenda, a aposta, as comidas)."""
    d = state.get("shop") or {}
    if d.get("day") != day:
        d = {"day": day, "n": {}, "week": d.get("week"), "stone": d.get("stone")}
        state["shop"] = d
    return d


def order_price(item_level: int) -> int:
    level = max(1, min(petgear.LEVEL_MAX, item_level))
    return 3 * petgear.price({"level": level, "rarity": "comum"}) // 2


def order(con: sqlite3.Connection, row: sqlite3.Row, state: dict, kind: str, element: str | None,
          item_level: int, now: float, set_key: str = "praca", worn: int | None = None) -> dict:
    """Um item por dia do tipo e conjunto escolhidos. No nível 5 também se pode escolher a pedra."""
    lvl = level(con, row["user_id"], "ferreiro")
    if lvl < 3:
        raise ValueError("A encomenda abre no nível 3 do ferreiro.")
    if kind not in petgear.KINDS:
        raise ValueError("Escolha o tipo do item.")
    if set_key not in petgear.SETS:
        raise ValueError("Escolha o conjunto do item.")
    if element and lvl < 5:
        raise ValueError("Escolher a pedra abre no nível 5 do ferreiro.")
    day = pet._day(now)
    d = daily(state, day)
    if d["n"].get("encomenda"):
        raise pet.Limit("Uma encomenda por dia. Amanhã tem outra.")
    rng = random.Random(f"encomenda:{row['user_id']}:{day}")
    o = odds(lvl)
    item = petgear.make(rng, item_level, 0, element if element in petgear.GEMS else None)
    item.update(kind=kind, rarity=rng.choices(list(o), list(o.values()))[0], level=smith_level(rng, item_level, worn, ORDER_UP))
    item.pop("effect", None)  # a raridade final da encomenda vai só até épico
    price = order_price(item_level)
    if state["coins"] < price:
        raise ValueError(f"Faltam moedas: a encomenda sai por {price}.")
    if petgear.full(con, row["user_id"]):
        raise ValueError("O baú está cheio. Desmonte um item para abrir lugar.")
    state["coins"] -= price
    petgear.flow(con, row["user_id"], "moedas", -price, "encomenda")
    d["n"]["encomenda"] = 1
    source = f"ferreiro:encomenda:{set_key}"
    item_id = petgear.add(con, row["user_id"], item, source, now)
    return item | {"id": item_id, "pet_id": None, "source": source, "price": price}


def gamble(con: sqlite3.Connection, row: sqlite3.Row, state: dict, kind: str, item_level: int, now: float, roll=None) -> dict:
    """A aposta (ferreiro no nível 8 a 10, como a Kadala do Diablo 3): paga e leva um item do tipo escolhido, às cegas.
    A chance de lendário é pequena e real (0,5% a 2%), e o lendário é um único."""
    lvl = level(con, row["user_id"], "ferreiro")
    if lvl < 8:
        raise ValueError("A aposta abre no nível 8 do ferreiro.")
    if kind not in petgear.KINDS:
        raise ValueError("Escolha o tipo do item.")
    day = pet._day(now)
    d = daily(state, day)
    if d["n"].get("aposta", 0) >= GAMBLE_DAY:
        raise pet.Limit(f"São {GAMBLE_DAY} apostas por dia. Amanhã tem mais.")
    price = gamble_price(item_level)
    if state["coins"] < price:
        raise ValueError(f"Faltam moedas: a aposta custa {price}.")
    if petgear.full(con, row["user_id"]):
        raise ValueError("O baú está cheio. Desmonte um item para abrir lugar.")
    legend, epic = GAMBLE[lvl]
    r = (roll or random.random)()
    rarity = "lendario" if r < legend else "epico" if r < legend + epic else "raro" if r < legend + epic + .5 else "incomum"
    rng = random.Random()
    item = petgear.make(rng, item_level)
    item.update(kind=kind, rarity=rarity)
    item = petgear.uniquify(item)
    state["coins"] -= price
    petgear.flow(con, row["user_id"], "moedas", -price, "aposta")
    d["n"]["aposta"] = d["n"].get("aposta", 0) + 1
    source = "ferreiro:aposta"
    item_id = petgear.add(con, row["user_id"], item, source, now)
    return item | {"id": item_id, "pet_id": None, "source": source, "price": price}


def berrante_price(con: sqlite3.Connection, user_id: int, now: float) -> int | None:
    """O que o Berrante de laço custa agora, ou None se o da semana já foi vendido."""
    return BERRANTE_PRICE if week_open(con, user_id, "berrante", now) else None


def berrante(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> int:
    """Compra o Berrante de laço do ferreiro (de qualquer nível): gasta as moedas e põe um na conta, que o guarda sem teto. O
    limite é um por semana por conta. Devolve o preço."""
    price = berrante_price(con, row["user_id"], now)
    if price is None:
        raise pet.Limit(f"O ferreiro vende um {BERRANTE_LABEL} por semana. Na segunda tem outro.")
    if state["coins"] < price:
        raise ValueError(f"Faltam moedas: o {BERRANTE_LABEL} custa {price}.")
    state["coins"] -= price
    petgear.flow(con, row["user_id"], "moedas", -price, "berrante")
    _week_sold(con, row["user_id"], "berrante", now)
    petgear.give(con, row["user_id"], "berrante", 1, "comprado")
    return price


def ranch_horn_price(con: sqlite3.Connection, user_id: int, now: float) -> int | None:
    """O que o Berrante do rancho custa agora, ou None antes do nível do ferreiro ou com o da semana já vendido."""
    ok = level(con, user_id, "ferreiro") >= RANCH_HORN_LEVEL and week_open(con, user_id, RANCH_HORN, now)
    return RANCH_HORN_PRICE if ok else None


def ranch_horn(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> int:
    """Compra o Berrante do rancho (ferreiro 7): um por semana por conta, guardado na conta sem teto. Devolve o preço."""
    if level(con, row["user_id"], "ferreiro") < RANCH_HORN_LEVEL:
        raise ValueError(f"O {RANCH_HORN_LABEL} abre no nível {RANCH_HORN_LEVEL} do ferreiro.")
    if not week_open(con, row["user_id"], RANCH_HORN, now):
        raise pet.Limit(f"O ferreiro vende um {RANCH_HORN_LABEL} por semana. Na segunda tem outro.")
    if state["coins"] < RANCH_HORN_PRICE:
        raise ValueError(f"Faltam moedas: o {RANCH_HORN_LABEL} custa {RANCH_HORN_PRICE}.")
    state["coins"] -= RANCH_HORN_PRICE
    petgear.flow(con, row["user_id"], "moedas", -RANCH_HORN_PRICE, RANCH_HORN)
    _week_sold(con, row["user_id"], RANCH_HORN, now)
    petgear.give(con, row["user_id"], RANCH_HORN, 1, "comprado")
    return RANCH_HORN_PRICE


def gamble_price(item_level: int) -> int:
    return 15_000 + 40 * item_level


def stone(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> int:
    """A pedra de proteção do ferreiro (nível 7): uma por semana."""
    if level(con, row["user_id"], "ferreiro") < 7:
        raise ValueError("A pedra de proteção abre no nível 7 do ferreiro.")
    week = datetime.fromtimestamp(now).strftime("%G-%V")
    d = daily(state, pet._day(now))
    if d.get("stone") == week:
        raise pet.Limit("Uma pedra por semana. Na segunda tem outra.")
    if state["coins"] < STONE_PRICE:
        raise ValueError(f"Faltam moedas: a pedra custa {STONE_PRICE}.")
    state["coins"] -= STONE_PRICE
    petgear.flow(con, row["user_id"], "moedas", -STONE_PRICE, "pedra")
    d["stone"] = week
    petgear.give(con, row["user_id"], "pedra", 1)
    return STONE_PRICE


# --- a quitanda e o boticário -----------------------------------------------------------------------

def extra_items(con: sqlite3.Connection, user_id: int, shop: str) -> dict[str, int]:
    """O que a barraca vende a mais pelo nível: a chave e o preço (as de limite diário, uma por dia)."""
    lvl = level(con, user_id, shop)
    if shop == "quitanda":
        return ({k: RARE_PRICE for k in pet.RARE_OF.values()} if lvl >= 5 else {}) | ({"bolo": CAKE_PRICE} if lvl >= 8 else {})
    if shop == "boticario":
        return (({"remedio_forte": pet.ITEMS["remedio_forte"]["price"]} if lvl >= 3 else {}) | ({"tonico": pet.ITEMS["tonico"]["price"]} if lvl >= 5 else {})
                | ({"acai": ACAI_PRICE} if acai_day(lvl) else {}))
    return {}


def acai_day(lvl: int) -> int:
    """Quantos açaís o boticário desse nível vende por dia (0 antes do nível 6)."""
    return max([n for need, n in ACAI_DAY.items() if lvl >= need], default=0)


def med_day(lvl: int) -> int:
    """Quantos remédios o boticário desse nível vende por dia em cada cota (o comum; o forte com o tônico)."""
    return pet.MED_DAY + (lvl >= MED_EXTRA_LEVEL)


def med_k(bought: int) -> int:
    """O quanto o remédio custa a mais pelos já comprados hoje na cota: o dobro até `pet.MED_DAY`, depois o triplo."""
    base = pet.MED_DAY - 1
    return 2 ** min(bought, base) * MED_EXTRA_STEP ** max(0, bought - base)


def sell_rate(lvl: int, *, epic: bool = False) -> float:
    """Quanto do preço a quitanda desse nível paga pela comida que compra de volta (0 antes do nível 3)."""
    rates = SELL_EPIC if epic else SELL
    return max((r for need, r in rates.items() if lvl >= need), default=0.0)


def food_prices() -> dict[str, int]:
    """O preço de cada comida da quitanda, a de todo nível (a base da venda): as de todo dia, a rara de cada elemento e
    o bolo. A ração (de graça), os remédios, os energéticos e o néctar (que nunca se vende) ficam de fora."""
    return ({k: pet.ITEMS[k]["price"] for k in pet.STALLS["quitanda"]["items"] if pet.ITEMS[k]["price"]}
            | {k: RARE_PRICE for k in pet.RARE_OF.values()} | {"bolo": CAKE_PRICE})


def sell_offer(con: sqlite3.Connection, user_id: int) -> dict[str, int]:
    """O que a quitanda paga hoje por cada comida que compra (vazio antes do nível 3)."""
    lvl = level(con, user_id, "quitanda")
    rate = sell_rate(lvl)
    epic_rate = sell_rate(lvl, epic=True)
    return {k: max(1, int(p * (epic_rate if pet.ITEMS[k].get("rarity") == "epica" else rate)))
            for k, p in food_prices().items()} if rate else {}


def sell(con: sqlite3.Connection, row: sqlite3.Row, state: dict, item: str) -> tuple[str, int]:
    """Vende uma comida da sacola para a quitanda: some uma, entram as moedas. Devolve o nome e o quanto rendeu."""
    offer = sell_offer(con, row["user_id"])
    if not offer:
        raise ValueError("A quitanda só compra comida a partir do nível 3.")
    if item not in offer:
        raise ValueError("A quitanda não compra isso: só as comidas que ela vende.")
    if state["items"].get(item, 0) < 1:
        raise ValueError(f"{row['name']} não tem {pet.ITEMS[item]['label'].lower()} para vender.")
    state["items"][item] -= 1
    state["coins"] += offer[item]
    petgear.flow(con, row["user_id"], "moedas", offer[item], "feira_venda")
    return pet.ITEMS[item]["label"], offer[item]


def daily_items() -> set[str]:
    """As comidas da quitanda de nível alto, com limite por dia (`day_limit`)."""
    return set(pet.RARE_OF.values()) | {"bolo"}


def rare_day(lvl: int) -> int:
    """Quantas de cada comida rara a quitanda desse nível vende por dia (0 antes do nível 5)."""
    return max([n for need, n in RARE_DAY.items() if lvl >= need], default=0)


def day_limit(con: sqlite3.Connection, user_id: int, key: str) -> int:
    """Quantas dessa comida de nível alto a quitanda vende por dia: a rara pelo nível, o bolo uma."""
    return rare_day(level(con, user_id, "quitanda")) if key in pet.RARE_OF.values() else 1


def day_k(key: str, bought: int) -> int:
    """O quanto a comida de nível alto custa a mais pelas já compradas hoje: a rara triplica a cada uma, o bolo não muda."""
    if key not in pet.RARE_OF.values():
        return 1
    return RARE_STEP ** bought * (RARE_STEP if bought >= RARE_BEYOND else 1)


# --- os elixires do boticário (o do avesso e os do refazer) ------------------------------------------

def elixir_open(con: sqlite3.Connection, user_id: int, now: float, key: str = ELIXIR) -> bool:
    """Se o boticário ainda vende esse elixir desta semana para a conta (o limite é da conta, não do bichinho)."""
    return week_open(con, user_id, key, now)


def elixir(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float, key: str = ELIXIR) -> int:
    """Compra um elixir no boticário: um de cada por semana por conta, guardado na conta sem teto. Devolve o preço."""
    if key not in POTIONS:
        raise ValueError("O boticário não vende esse elixir.")
    label, need, price = POTIONS[key]
    if level(con, row["user_id"], "boticario") < need:
        raise ValueError(f"O {label} abre no nível {need} do boticário.")
    if not elixir_open(con, row["user_id"], now, key):
        raise pet.Limit(f"O boticário vende um {label} por semana. Na segunda tem outro.")
    if state["coins"] < price:
        raise ValueError(f"Faltam moedas: o {label} custa {price}.")
    state["coins"] -= price
    petgear.flow(con, row["user_id"], "moedas", -price, key)
    _week_sold(con, row["user_id"], key, now)
    petgear.give(con, row["user_id"], key, 1, "comprado")
    return price


def elixirs(con: sqlite3.Connection, user_id: int, now: float) -> list[dict]:
    """Os três elixires para a página do boticário: o nome, o nível, o preço, se a semana ainda tem e quantos a conta guarda."""
    mats = petgear.mats(con, user_id)
    return [{"key": k, "label": label, "level": need, "price": price, "week": elixir_open(con, user_id, now, k), "have": mats.get(k, 0)}
            for k, (label, need, price) in POTIONS.items()]


# --- o ateliê -------------------------------------------------------------------------------------

def chests(con: sqlite3.Connection, user_id: int) -> list[dict]:
    """Os baús maiores do ateliê para a página: os lugares, o preço, o nível que vende e se já é seu (o maior cobre os
    menores)."""
    have, lvl = petgear.chest_base(con, user_id), level(con, user_id, "atelie")
    return [{"size": size, "price": price, "level": need, "open": lvl >= need, "owned": have >= size}
            for size, (need, price) in CHESTS.items()]


def buy_chest(con: sqlite3.Connection, row: sqlite3.Row, state: dict, size: int) -> int:
    """Compra um baú maior no ateliê, uma vez por conta. Devolve o preço."""
    if size not in CHESTS:
        raise ValueError("O ateliê não tem esse baú.")
    need, price = CHESTS[size]
    if level(con, row["user_id"], "atelie") < need:
        raise ValueError(f"O baú de {size} lugares abre no nível {need} do ateliê.")
    if petgear.chest_base(con, row["user_id"]) >= size:
        raise ValueError(f"Seu baú já tem {petgear.chest_base(con, row['user_id'])} lugares.")
    if state["coins"] < price:
        raise ValueError(f"Faltam moedas: o baú de {size} lugares custa {price}.")
    state["coins"] -= price
    petgear.flow(con, row["user_id"], "moedas", -price, "bau")
    con.execute("INSERT INTO pet_mats(user_id, key, n) VALUES (?, 'bau', ?) ON CONFLICT(user_id, key) DO UPDATE SET n = excluded.n",
                (row["user_id"], size))
    return price


def view(con: sqlite3.Connection, user_id: int, state: dict) -> dict:
    """O nível de cada barraca para a página: o de agora, o teto pelo bichinho, o próximo e o que ele abre."""
    top = cap(pet.level_of(state["xp"]))
    return {k: {"level": level(con, user_id, k), "top": TOP, "cap": top, "prize": {"name": PRIZES[k][0], "text": PRIZES[k][1], "won": has_prize(con, user_id, k)}, "next": next_cost(k, level(con, user_id, k)),
                "unlocks": [{"level": n, "text": t} for n, t in sorted(UNLOCKS[k].items())]} for k in SHOPS}
