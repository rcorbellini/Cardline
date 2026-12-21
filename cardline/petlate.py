"""O fim de jogo do 6.000 (21/12/2026, a proposta do dono: `docs/bichinho-fim-de-jogo-6k.md`). O primeiro corte, num lugar
só (`PLACES`), para medir se quem chega lá paga para manter o lugar modificado antes de abrir para os doze.

O dono: o fim de jogo não pode ser "número maior". O que chega no 6.000 ganha **throughput** (várias levas de uma vez),
**autoria** sobre o lugar (a joia na vaga de todos) e um **recurso do lugar** que monta o item sem subir o teto de força.

- **A chave do lugar** (`has_key`): a conta que passou do nível 6.000 da defesa de um lugar tem a chave dele, para sempre
  (o recorde da defesa nunca desce, `petdefense.load`). Não é item no baú: é o recorde, e a página mostra a chave.
- **As levas juntas** (`STACK`, `stack_of`): com a chave, a conta escolhe quantas levas chama de uma vez nesse lugar (2 no
  6.000, 3 no 8.000; o 4 no 10.000 da proposta espera, porque a vida dos monstrinhos passa do maior número no 8.916). A rodada junta os monstrinhos dos níveis seguidos (`petdefense.simulate`, `stack`), e a
  sala que passa sobe todos esses níveis (`petlive._close_waves`). Falhou, falham todos. O limite é o ritmo, a área e a
  mordida, não o poder: o bichinho de teste aguenta de 3 (golpe) a 5 (arcano) levas juntas, com itens 6.000 ou 8.500
  (`scripts/bichinho_fim_de_jogo.py`).
- **A vaga do lugar** (`SLOTS`, `place_jewel`): uma vaga de todos, onde quem tem a chave encaixa uma **joia** (`JEWELS`).
  Encaixar gasta a joia; ela fica `JEWEL_TIME`, e ninguém tira: só troca por uma de grau igual ou maior, depois da janela
  de proteção (`JEWEL_GUARD`). O lugar mostra quem pôs, qual, o grau e quando acaba.
- **A trava de nível:** a joia só muda as levas do 6.000 para cima (`apply`), e chega à força cheia no 8.000 (`ramp`).
  Abaixo, o lugar é o de sempre: quem está subindo não é travado pela joia de quem está no topo.
- **O pagamento é só em recurso escasso** (`pay`): fragmentos do chefão do lugar, a comida rara do elemento, pó e a pedra
  de proteção. Nenhuma joia paga em moeda.
- **O recurso do lugar** (`essence`): a essência cai nas levas 6.000+ do lugar (mais com joia) e muda o conjunto de uma
  peça para o do lugar (`change_set`), sem mexer no nível, no refino, no efeito e na pedra. É atalho caro, não clique.
- **A joia cai** (`drop`): no chefão (de dez em dez) das levas 6.000+ do lugar; com uma joia na vaga, ela pode vir um grau
  acima. O dono decide depois se ela vem também de outro lugar.
"""

from __future__ import annotations

import math
import random
import sqlite3
import zlib
from datetime import datetime

LATE = 6000  # o marco: a chave, as levas juntas e a vaga do lugar
PLACES = ("pico",)  # o primeiro corte (21/12/2026): um lugar só, medido pela esteira antes de abrir para os doze
STACK = ((6000, 2), (8000, 3))  # o recorde no lugar e quantas levas a conta chama juntas (o 4 no 10.000 da proposta espera: a vida dos monstrinhos estoura no 8.916)
STACK_GAP = 6.0  # cada leva a mais entra tantos segundos depois da anterior (as levas se misturam)
SLOTS = 1  # as vagas de joia de cada lugar (o documento abre mais com os marcos coletivos: fica para depois)
TIERS = 3  # os graus da joia: cada um muda e paga mais
JEWEL_TIME = 24 * 3600.0  # quanto a joia fica encaixada
JEWEL_GUARD = 3 * 3600.0  # a janela de quem pôs: ninguém troca antes
RAMP = 2000  # a joia chega à força cheia em LATE + RAMP (8.000): a leva 6.000 não vira um penhasco perto da 5.999
ESSENCE_DROP = .08  # a chance da essência a cada nível 6.000+ passado no lugar (vezes 1 + o grau da joia)
JEWEL_DROP = .15  # a chance da joia no chefão das levas 6.000+ do lugar
SET_COST = {"comum": 2, "incomum": 3, "raro": 5, "epico": 8, "lendario": 12}  # as essências para mudar o conjunto, pela raridade
SET_COST_LEVEL = 2000  # e mais uma vez esse tanto a cada tantos níveis da peça (a peça 6.000 lendária: 12 × 4 = 48)
SET_COST_REFINE = 10  # e mais uma vez a cada tantos + do refino

# As joias (a seção 3.5 da proposta): o primeiro corte traz uma por família, das que reaproveitam o que a defesa já sabe
# fazer. Ficaram para depois Campeões (o momento do chefão na leva comum, a família da elite), Cerco, Guarda fechada, Fúria
# tardia, Levante (o botão das levas já faz o throughput), Clima fechado, Memória (o cristal de memória não se farma,
# `petlegacy`), Tributo e Desafio do dono.
JEWELS = {
    "mare_cheia": {"label": "Maré cheia", "family": "densidade",
                   "text": "Mais monstrinhos por leva, com metade da vida cada um. Favorece a área (o poder, o eco) e pune o golpe lento.",
                   "pays": "fragmentos do chefão do lugar"},
    "terra_natal": {"label": "Terra natal", "family": "elemento",
                    "text": "Os monstrinhos ganham o elemento do lugar, e parte deles não sente esse elemento. O especialista do outro elemento vira papel.",
                    "pays": "a comida rara do elemento do lugar"},
    "veio": {"label": "Veio", "family": "economia",
             "text": "Os monstrinhos ficam mais fortes, e cada nível paga pó de forja no lugar das moedas.",
             "pays": "pó de forja"},
    "estandarte": {"label": "Estandarte", "family": "social",
                   "text": "Os monstrinhos ficam mais fortes; o prêmio só sai com bichinhos de duas contas ou mais na sala.",
                   "pays": "a pedra de proteção"},
}
MARE_EXTRA = (0, .5, 1.0, 1.5)  # Maré cheia: a fração de monstrinhos a mais por grau (cada um com metade da vida)
TERRA_EVERY = (0, 4, 3, 2)  # Terra natal: um a cada tantos não sente o elemento, por grau
HARDER = (0, 15, 30, 50)  # Veio e Estandarte: os níveis de vida a mais, por grau (na força cheia)
PAY = {"mare_cheia": .5, "terra_natal": .25, "veio": 3.0, "estandarte": .05}  # o que cada nível passado paga, por grau (na força cheia)


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")


def essence_key(place: str) -> str:
    return f"essencia:{place}"


def jewel_key(key: str, tier: int) -> str:
    return f"joia:{key}:{tier}"


def essence_label(place: str) -> str:
    from . import petdefense
    return f"Essência {petdefense.OF[place]}"


def _best(con: sqlite3.Connection, user_id: int, place: str) -> int:
    row = con.execute("SELECT best FROM pet_defense WHERE user_id = ? AND place = ?", (user_id, place)).fetchone()
    return int(row["best"]) if row else 0


def has_key(con: sqlite3.Connection, user_id: int, place: str) -> bool:
    """A chave do lugar: a conta já passou do nível `LATE` da defesa dele (no primeiro corte, só nos `PLACES`)."""
    return place in PLACES and _best(con, user_id, place) >= LATE


def stack_max(best: int) -> int:
    """Quantas levas o recorde no lugar deixa chamar juntas (1 antes do marco)."""
    return max((n for lv, n in STACK if best >= lv), default=1)


def stack_of(place: str, d: dict) -> int:
    """As levas que a conta chama juntas agora nesse lugar: a escolha dela, até o que o recorde deixa."""
    if place not in PLACES:
        return 1
    return max(1, min(int(d["state"].get("stack", 1) or 1), stack_max(d["best"])))


def set_stack(con: sqlite3.Connection, user_id: int, place: str, n: int, now: float) -> dict:
    """Escolhe quantas levas a conta chama juntas no lugar (vale na próxima rodada que ela abrir)."""
    from . import petdefense
    if place not in petdefense.OF:
        raise ValueError("Esse lugar não tem defesa.")
    if place not in PLACES:
        raise ValueError(f"As levas juntas, por enquanto, só valem na defesa {petdefense.OF[PLACES[0]]}.")
    d = petdefense.load(con, user_id, place, now)
    top = stack_max(d["best"])
    if top < 2:
        raise ValueError(f"Passe do nível {LATE:,} da defesa {petdefense.OF[place]} para chamar levas juntas.".replace(",", "."))
    if not 1 <= int(n) <= top:
        raise ValueError(f"Seu recorde aqui deixa chamar de 1 a {top} levas juntas.")
    d["state"]["stack"] = int(n)
    petdefense.store(con, d, now)
    return {"place": place, "stack": int(n), "max": top}


# --- a vaga do lugar ------------------------------------------------------------------------------

def ramp(level: int) -> float:
    """A força da joia na leva do nível `level`: nada abaixo de `LATE`, cheia em `LATE + RAMP`."""
    if level < LATE:
        return 0.0
    return min(1.0, (level - LATE + 1) / RAMP)


def jewel_at(con: sqlite3.Connection, place: str, now: float) -> dict | None:
    """A joia encaixada no lugar agora (None: a vaga está vazia ou a joia acabou)."""
    row = con.execute("SELECT * FROM pet_place_jewels WHERE place = ? AND slot = 0 AND until > ?", (place, now)).fetchone()
    if row is None:
        return None
    return {"key": row["jewel"], "tier": row["tier"], "user_id": row["user_id"], "placed_at": row["placed_at"],
            "until": row["until"], "guard_until": row["guard_until"]}


def place_jewel(con: sqlite3.Connection, user_id: int, place: str, key: str, tier: int, now: float) -> dict:
    """Encaixa uma joia na vaga do lugar. Só quem tem a chave; gasta a joia; com uma joia lá, só uma de grau igual ou maior
    troca, e só depois da janela de quem pôs. Ninguém tira: ela acaba sozinha."""
    from . import petdefense, petgear
    if place not in petdefense.OF:
        raise ValueError("Esse lugar não tem defesa.")
    if key not in JEWELS or not 1 <= int(tier) <= TIERS:
        raise ValueError("Essa joia não existe.")
    if place not in PLACES:
        raise ValueError(f"A vaga de joia, por enquanto, só existe na defesa {petdefense.OF[PLACES[0]]}.")
    if key == "terra_natal" and not _element(place):
        raise ValueError("A Terra natal pede um lugar com elemento.")
    if not has_key(con, user_id, place):
        raise ValueError(f"Passe do nível {LATE:,} da defesa {petdefense.OF[place]} para encaixar joias aqui.".replace(",", "."))
    now_jewel = jewel_at(con, place, now)
    if now_jewel is not None:
        if int(tier) < now_jewel["tier"]:
            raise ValueError(f"A joia de lá é de grau {now_jewel['tier']}: troque por uma de grau igual ou maior.")
        if now < now_jewel["guard_until"]:
            mins = math.ceil((now_jewel["guard_until"] - now) / 60)
            raise ValueError(f"Quem pôs a joia de lá tem a vaga por mais {mins} min. Tente depois.")
    if not petgear.take(con, user_id, jewel_key(key, int(tier)), 1, "joia"):
        raise ValueError(f"Você não tem {JEWELS[key]['label']} de grau {tier}.")
    con.execute("INSERT INTO pet_place_jewels(place, slot, jewel, tier, user_id, placed_at, until, guard_until)"
                " VALUES (?, 0, ?, ?, ?, ?, ?, ?) ON CONFLICT(place, slot) DO UPDATE SET jewel = excluded.jewel,"
                " tier = excluded.tier, user_id = excluded.user_id, placed_at = excluded.placed_at, until = excluded.until,"
                " guard_until = excluded.guard_until",
                (place, key, int(tier), user_id, now, now + JEWEL_TIME, now + JEWEL_GUARD))
    return jewel_at(con, place, now)


def _element(place: str) -> str | None:
    from . import pet
    return pet.PLACES.get(place, {}).get("element")


def apply(queue: list[dict], place: str, level: int, jewel: dict | None) -> list[dict]:
    """A leva do nível `level` com a joia do lugar (a trava: só do `LATE` para cima, na força de `ramp`)."""
    k = ramp(level)
    if not jewel or k <= 0 or jewel["key"] not in JEWELS:
        return queue
    from . import petdefense
    t, key = int(jewel["tier"]), jewel["key"]
    out = [dict(m) for m in queue]
    if key == "mare_cheia":  # mais deles, com metade da vida cada um: a fração a mais cresce com a força da joia
        extra = MARE_EXTRA[t] * k
        crowd, acc = [], 0.0
        for m in out:
            if m.get("boss"):
                crowd.append(m)
                continue
            m["hp"] *= .5
            crowd.append(m)
            acc += extra
            while acc >= 1:
                acc -= 1
                crowd.append(dict(m, t=round(m["t"] + .3, 2)))
        return sorted(crowd, key=lambda m: m["t"])
    if key == "terra_natal":  # o elemento do lugar em todos, e um a cada tantos não sente esse elemento
        home = _element(place)
        if not home:
            return out
        every = max(1, round(TERRA_EVERY[t] / k)) if k > 0 else 0
        n = 0
        for m in out:
            if m.get("boss"):
                continue
            m["element"] = home
            n += 1
            if every and n % every == 0:
                m["immune"] = home
        return out
    # Veio e Estandarte: a leva tem a vida de tantos níveis acima
    extra = HARDER[t] * k
    if extra > 0:
        scale = petdefense.GROWTH ** extra
        for m in out:
            m["hp"] *= scale
            if m.get("minion"):
                m["minion"] *= scale
    return out


# --- o que rende -----------------------------------------------------------------------------------

def _roll(rng: random.Random, x: float) -> int:
    """`x` em inteiro, com a parte quebrada na sorte (0,3 dá 1 três vezes em dez)."""
    whole = int(x)
    return whole + (rng.random() < x - whole)


def coins_off(place: str, level: int, jewel: dict | None) -> bool:
    """O Veio troca as moedas do nível pelo pó."""
    return bool(jewel) and jewel.get("key") == "veio" and place in PLACES and ramp(level) > 0


def pay(con: sqlite3.Connection, user_id: int, place: str, level: int, jewel: dict | None, accounts: int, at: float) -> dict[str, int]:
    """O que a joia paga por um nível 6.000+ passado no lugar (só recurso escasso). Devolve o que entrou, por chave."""
    from . import pet, petdefense, petgear
    k = ramp(level)
    if place not in PLACES or not jewel or k <= 0 or jewel["key"] not in JEWELS:
        return {}
    key, t = jewel["key"], int(jewel["tier"])
    if key == "estandarte" and accounts < 2:  # o ponto de encontro: sozinho, o Estandarte não paga
        return {}
    rng = random.Random(zlib.crc32(f"joia:{user_id}:{place}:{level}:{key}:{t}".encode()))
    n = _roll(rng, PAY[key] * t * k)
    if n <= 0:
        return {}
    if key == "mare_cheia":
        res = f"frag:{petdefense.BOSSES[place]['key']}"
        petgear.give(con, user_id, res, n, "joia")
        return {res: n}
    if key == "terra_natal":
        res = pet.RARE_OF[_element(place)]
        return {res: n}  # comida: entra no estado do bichinho (quem chama soma em `state["items"]`)
    if key == "veio":
        petgear.give(con, user_id, "po", n, "joia")
        return {"po": n}
    petgear.give(con, user_id, "pedra", n, "joia")
    return {"pedra": n}


def drop(con: sqlite3.Connection, user_id: int, place: str, level: int, jewel: dict | None, at: float) -> dict[str, int]:
    """O que o lugar deixa a cada nível 6.000+ passado: a essência (mais com joia) e, no chefão, às vezes uma joia."""
    from . import petgear
    if place not in PLACES or level < LATE:
        return {}
    rng = random.Random(zlib.crc32(f"lugar:{user_id}:{place}:{level}".encode()))
    out: dict[str, int] = {}
    t = int(jewel["tier"]) if jewel else 0
    if rng.random() < ESSENCE_DROP * (1 + t):
        petgear.give(con, user_id, essence_key(place), 1, "defesa")
        out[essence_key(place)] = 1
    if level % 10 == 0 and rng.random() < JEWEL_DROP:
        key = rng.choice([k for k in JEWELS if k != "terra_natal" or _element(place)])
        tier = min(TIERS, t + 1) if t and rng.random() < .5 else 1
        petgear.give(con, user_id, jewel_key(key, tier), 1, "defesa")
        out[jewel_key(key, tier)] = 1
    return out


def set_cost(item) -> int:
    """As essências para mudar o conjunto de uma peça: pela raridade, o nível e o refino (o lendário +12 custa muito mais
    que o épico cru)."""
    from . import petgear
    base = SET_COST[item["rarity"]]
    return base * (1 + int(item["level"]) // SET_COST_LEVEL) * (1 + petgear.refine_of(item) // SET_COST_REFINE)


def change_set(con: sqlite3.Connection, user_id: int, item_id: int, place: str, now: float) -> dict:
    """Muda o conjunto de uma peça para o do lugar, pagando a essência dele. Nível, refino, efeito e pedra ficam."""
    from . import petdefense, petgear
    if place not in PLACES:
        raise ValueError(f"Por enquanto, só a Essência {petdefense.OF[PLACES[0]]} muda o conjunto.")
    item = petgear.own(con, user_id, item_id)
    if item["kind"] == petgear.RELIC:
        raise ValueError("A relíquia é do conjunto do chefão dela: não muda.")
    if petgear.set_of(item) == place:
        raise ValueError(f"Essa peça já é do Conjunto {petgear.SETS[place]['label']}.")
    cost = set_cost(item)
    if not petgear.take(con, user_id, essence_key(place), cost, "conjunto"):
        raise ValueError(f"Mudar o conjunto dessa peça pede {cost} de {essence_label(place)}.")
    con.execute("UPDATE pet_gear SET set_key = ? WHERE id = ?", (place, item_id))
    return {"item": item_id, "set": place, "spent": cost}


# --- a página --------------------------------------------------------------------------------------

def _author(con: sqlite3.Connection, viewer, user_id: int) -> str:
    """Quem pôs a joia, pelo @: quem a conta não vê aparece sem nome."""
    from . import auth, feed
    if viewer is not None and (viewer.id == user_id or user_id in feed.visible(con, viewer)):
        u = auth.get_user(con, user_id)
        if u is not None:
            return f"@{u.handle}" if getattr(u, "handle", None) else (u.name or "alguém")
    return "alguém"


def view(con: sqlite3.Connection, viewer, user_id: int, place: str, now: float) -> dict | None:
    """O fim de jogo do lugar para a página: a chave, as levas juntas, a vaga e o que a conta guarda dele."""
    from . import petdefense, petgear
    if place not in PLACES:
        return None
    d = petdefense.load(con, user_id, place, now)
    jewel = jewel_at(con, place, now)
    mats = petgear.mats(con, user_id)
    mine = [{"key": k, "tier": t, "label": JEWELS[k]["label"], "n": mats.get(jewel_key(k, t), 0)}
            for k in JEWELS for t in range(1, TIERS + 1) if mats.get(jewel_key(k, t), 0)]
    return {
        "place": place, "from": LATE, "key": d["best"] >= LATE, "best": d["best"],
        "stack": stack_of(place, d), "stack_max": stack_max(d["best"]),
        "stack_next": next(({"level": lv, "n": n} for lv, n in STACK if d["best"] < lv), None),
        "jewel": None if jewel is None else {
            "key": jewel["key"], "label": JEWELS[jewel["key"]]["label"], "tier": jewel["tier"], "text": JEWELS[jewel["key"]]["text"],
            "pays": JEWELS[jewel["key"]]["pays"], "by": _author(con, viewer, jewel["user_id"]), "mine": jewel["user_id"] == user_id,
            "placed_at": _iso(jewel["placed_at"]), "until": _iso(jewel["until"]), "guard_until": _iso(jewel["guard_until"]),
            "guarded": now < jewel["guard_until"]},
        "jewels": mine,
        "catalog": [{"key": k, **v} for k, v in JEWELS.items() if k != "terra_natal" or _element(place)],
        "essence": {"key": essence_key(place), "label": essence_label(place), "n": mats.get(essence_key(place), 0)},
        "ramp_full": LATE + RAMP,
    }


def jewel_snapshot(con: sqlite3.Connection, place: str, now: float) -> dict | None:
    """A joia como a sala guarda (o que muda a leva e o que paga), sem quem pôs."""
    if place not in PLACES:
        return None
    j = jewel_at(con, place, now)
    return None if j is None else {"key": j["key"], "tier": j["tier"]}

