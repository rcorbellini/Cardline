"""O visual que se compra com moedas: o rastro que ele deixa ao andar e o que fica em volta dele (a aura, as asas). O que a
conta comprou fica com ela (`pet_looks`), como o baú do equipamento; o que cada bichinho usa fica no estado dele
(`state.look`). Nada disso mexe nas forças: é para cada um ficar com a cara do dono.

Alguns não se vendem (`price` 0): vêm das expedições e dos chefões de evento (`give`).
"""

from __future__ import annotations

import sqlite3
from datetime import datetime

from . import petgear

KINDS = {"aura": "Em volta", "rastro": "Rastro"}
LOOKS = {
    # o que fica em volta dele, sem mexer no corpo (03/12/2026, o dono: "auras em volta dele, ou asas espectrais"): as
    # auras giram ou ficam no chão, e as asas ficam atrás das costas (`PET_VEIL_FX`). A lore em
    # docs/bichinho-lore/itens/em-volta.md. O preço é um gasto de verdade para quem guarda centenas de milhares
    "aura_brasa": {"kind": "aura", "label": "Brasa mansa", "price": 25_000},
    "aura_bolhas": {"kind": "aura", "label": "Anel de bolhas", "price": 25_000},
    "aura_estrelas": {"kind": "aura", "label": "Pó de estrela", "price": 40_000},
    "asas_fumaca": {"kind": "aura", "label": "Asas de fumaça", "price": 60_000},
    "asas_luz": {"kind": "aura", "label": "Asas de luz", "price": 80_000},
    # a segunda leva (03/12/2026, o dono: "Pode aplicar e ir pra próxima leva"): os tentáculos e as raízes, o companheiro e o halo
    "tentaculos_sombra": {"kind": "aura", "label": "Tentáculos de sombra", "price": 70_000},
    "tentaculos_mare": {"kind": "aura", "label": "Tentáculos da maré", "price": 70_000},
    "raizes": {"kind": "aura", "label": "Raízes vivas", "price": 50_000},
    "vagalume": {"kind": "aura", "label": "Vagalume", "price": 35_000},
    "orbe": {"kind": "aura", "label": "Orbe guardião", "price": 45_000},
    "halo": {"kind": "aura", "label": "Halo de luz", "price": 55_000},
    # os rastros: o desenho que fica para trás quando ele anda (a página desenha, `PET_TRAIL_FX`)
    "bolhas": {"kind": "rastro", "label": "Rastro de bolhas", "price": 140},
    "folhas": {"kind": "rastro", "label": "Rastro de folhas", "price": 140},
    "coracoes": {"kind": "rastro", "label": "Rastro de corações", "price": 160},
    "notas": {"kind": "rastro", "label": "Rastro de notas", "price": 160},
    "fagulhas": {"kind": "rastro", "label": "Rastro de fagulhas", "price": 180},
    "estrelas": {"kind": "rastro", "label": "Rastro de estrelas", "price": 200},
    "arco_iris": {"kind": "rastro", "label": "Rastro de arco-íris", "price": 420},
    # os que não se vendem: das expedições e dos chefões de evento
    "pegadas": {"kind": "rastro", "label": "Rastro de pegadas", "price": 0},
    "rastro_chefao": {"kind": "rastro", "label": "Rastro do chefão", "price": 0},
}
# A tinta e o chapéu saíram do ateliê (03/12/2026, o dono: "nos novos bichinhos isso não ficou legal, quem comprou
# devolve dinheiro*5 como compensação"). Ficam aqui só para a devolução (`refund`): o preço de cada um, vezes
# `REFUND_TIMES`, volta para quem comprou. Os que não se vendiam (o chapéu de explorador e a coroa do chefão) saem sem
# moedas, porque ninguém pagou por eles.
RETIRED = {
    "tinta_rubi": 180, "tinta_safira": 180, "tinta_esmeralda": 180, "tinta_coral": 220, "tinta_lavanda": 220,
    "tinta_neve": 260, "tinta_noite": 260, "tinta_ouro": 500,
    "bone": 150, "laco": 120, "gorro": 160, "festa": 140, "coroa_flores": 200, "cartola": 260, "bruxa": 280,
    "explorador": 0, "coroa_chefao": 0,
}
REFUND_TIMES = 5


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts).astimezone().isoformat(timespec="seconds")


def owned(con: sqlite3.Connection, user_id: int) -> set[str]:
    return {r[0] for r in con.execute("SELECT key FROM pet_looks WHERE user_id = ?", (user_id,))}


def give(con: sqlite3.Connection, user_id: int, key: str, now: float) -> bool:
    """Dá um visual para a conta (o da expedição, o do chefão). Devolve se era novo."""
    if key not in LOOKS:
        return False
    return con.execute("INSERT OR IGNORE INTO pet_looks(user_id, key, at) VALUES (?, ?, ?)", (user_id, key, _iso(now))).rowcount > 0


def act(con: sqlite3.Connection, row: sqlite3.Row, state: dict, arg: str | None, now: float) -> str:
    """Comprar, usar ou tirar: `arg` é "comprar:chave", "usar:chave" ou "tirar:tipo". Devolve a frase."""
    verb, _, key = (arg or "").partition(":")
    look = state.setdefault("look", {})
    if verb == "tirar":
        if key not in KINDS or not look.get(key):
            raise ValueError("Ele não está usando isso.")
        label = LOOKS[look.pop(key)]["label"]
        return f"{row['name']} tirou: {label.lower()}."
    spec = LOOKS.get(key)
    if spec is None:
        raise ValueError("Esse visual não existe.")
    mine = owned(con, row["user_id"])
    if verb == "comprar":
        if key in mine:
            raise ValueError("Você já tem esse. Use em vez de comprar de novo.")
        if not spec["price"]:
            raise ValueError("Esse não se vende: vem das expedições e dos chefões.")
        if state["coins"] < spec["price"]:
            raise ValueError(f"Faltam moedas: {spec['label']} custa {spec['price']}.")
        state["coins"] -= spec["price"]
        petgear.flow(con, row["user_id"], "moedas", -spec["price"], "estilo")
        give(con, row["user_id"], key, now)
        look[spec["kind"]] = key
        return f"Comprado e já em uso: {spec['label'].lower()}."
    if verb == "usar":
        if key not in mine:
            raise ValueError("Compre antes de usar.")
        look[spec["kind"]] = key
        return f"{row['name']} agora usa: {spec['label'].lower()}."
    raise ValueError("Escolha comprar, usar ou tirar.")


def sprite_args(state: dict) -> dict:
    """O que o desenho precisa: o rastro. A tinta e o chapéu saíram (`RETIRED`), e o desenho fica sem eles."""
    key = (state.get("look") or {}).get("rastro")
    return {"trail": key if key in LOOKS else None}


def veil(state: dict) -> str | None:
    """O que ele leva em volta (a aura ou as asas), para a página desenhar; fica fora do `petart.sprite`."""
    key = (state.get("look") or {}).get("aura")
    return key if key in LOOKS else None


def refund(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> bool:
    """Devolve, uma vez, a tinta e o chapéu que a conta comprou: o preço vezes `REFUND_TIMES`, nas moedas do bichinho
    ativo. Tira os dois do corpo dele e da conta. Devolve se mudou alguma coisa."""
    look = state.get("look") or {}
    moved = False
    for kind in ("tinta", "chapeu"):
        if kind in look:
            look.pop(kind)
            moved = True
    keys = [r[0] for r in con.execute("SELECT key FROM pet_looks WHERE user_id = ?", (row["user_id"],)) if r[0] in RETIRED]
    if not keys:
        return moved
    coins = REFUND_TIMES * sum(RETIRED[k] for k in keys)
    con.executemany("DELETE FROM pet_looks WHERE user_id = ? AND key = ?", [(row["user_id"], k) for k in keys])
    if coins:
        state["coins"] = int(state.get("coins") or 0) + coins
        petgear.flow(con, row["user_id"], "moedas", coins, "estilo")
    state["look_refund"] = {"coins": coins, "at": _iso(now)}
    return True


def catalog(con: sqlite3.Connection, user_id: int, state: dict) -> list[dict]:
    """A vitrine da loja: tudo o que existe, o que a conta tem e o que ele usa agora."""
    mine, look = owned(con, user_id), state.get("look") or {}
    return [{"key": k, "kind": v["kind"], "kind_label": KINDS[v["kind"]], "label": v["label"], "price": v["price"], "owned": k in mine,
             "worn": look.get(v["kind"]) == k, "hsl": v.get("hsl"), "colors": v.get("colors")} for k, v in LOOKS.items()]


def forget(con: sqlite3.Connection, user_id: int) -> None:
    con.execute("DELETE FROM pet_looks WHERE user_id = ?", (user_id,))
