"""O visual que se compra com moedas: a tinta (o tom do corpo), o chapéu e o rastro que ele deixa ao andar. O que a
conta comprou fica com ela (`pet_looks`), como o baú do equipamento; o que cada bichinho usa fica no estado dele
(`state.look`). Nada disso mexe nas forças: é para cada um ficar com a cara do dono.

Alguns não se vendem (`price` 0): vêm das expedições e dos chefões de evento (`give`).
"""

from __future__ import annotations

import sqlite3
from datetime import datetime

from . import petgear

KINDS = {"tinta": "Tinta", "chapeu": "Chapéu", "rastro": "Rastro"}
LOOKS = {
    # as tintas: o tom do corpo (graus), a saturação e a luz; o enfeite e a barriga continuam dele
    "tinta_rubi": {"kind": "tinta", "label": "Tinta rubi", "price": 180, "hsl": (350, .62, .5)},
    "tinta_safira": {"kind": "tinta", "label": "Tinta safira", "price": 180, "hsl": (220, .6, .5)},
    "tinta_esmeralda": {"kind": "tinta", "label": "Tinta esmeralda", "price": 180, "hsl": (145, .55, .45)},
    "tinta_coral": {"kind": "tinta", "label": "Tinta coral", "price": 220, "hsl": (12, .7, .62)},
    "tinta_lavanda": {"kind": "tinta", "label": "Tinta lavanda", "price": 220, "hsl": (275, .45, .66)},
    "tinta_neve": {"kind": "tinta", "label": "Tinta neve", "price": 260, "hsl": (210, .12, .82)},
    "tinta_noite": {"kind": "tinta", "label": "Tinta noite", "price": 260, "hsl": (245, .35, .28)},
    "tinta_ouro": {"kind": "tinta", "label": "Tinta ouro", "price": 500, "hsl": (45, .85, .55)},
    # os chapéus: as três cores (escura, cor, clara)
    "bone": {"kind": "chapeu", "label": "Boné", "price": 150, "colors": ("#1f3f8a", "#3a6ad0", "#8ab0f0")},
    "laco": {"kind": "chapeu", "label": "Laço", "price": 120, "colors": ("#8a1830", "#e0344d", "#ff9ab0")},
    "gorro": {"kind": "chapeu", "label": "Gorro de lã", "price": 160, "colors": ("#8a2a1a", "#d8503a", "#f4f0e6")},
    "festa": {"kind": "chapeu", "label": "Chapéu de festa", "price": 140, "colors": ("#2a6ad0", "#f2c14e", "#ffffff")},
    "coroa_flores": {"kind": "chapeu", "label": "Coroa de flores", "price": 200, "colors": ("#2e7a3a", "#f48fb1", "#fff176")},
    "cartola": {"kind": "chapeu", "label": "Cartola", "price": 260, "colors": ("#141418", "#2c2c34", "#c8323c")},
    "bruxa": {"kind": "chapeu", "label": "Chapéu de bruxa", "price": 280, "colors": ("#1e0e30", "#4a2a6a", "#f2c14e")},
    # os rastros: o desenho que fica para trás quando ele anda (a página desenha)
    "bolhas": {"kind": "rastro", "label": "Rastro de bolhas", "price": 140},
    "folhas": {"kind": "rastro", "label": "Rastro de folhas", "price": 140},
    "coracoes": {"kind": "rastro", "label": "Rastro de corações", "price": 160},
    "notas": {"kind": "rastro", "label": "Rastro de notas", "price": 160},
    "fagulhas": {"kind": "rastro", "label": "Rastro de fagulhas", "price": 180},
    "estrelas": {"kind": "rastro", "label": "Rastro de estrelas", "price": 200},
    "arco_iris": {"kind": "rastro", "label": "Rastro de arco-íris", "price": 420},
    # os que não se vendem: das expedições
    "explorador": {"kind": "chapeu", "label": "Chapéu de explorador", "price": 0, "colors": ("#5a4220", "#c8a060", "#f0dca0")},
    "pegadas": {"kind": "rastro", "label": "Rastro de pegadas", "price": 0},
    # os que não se vendem: dos chefões de evento
    "coroa_chefao": {"kind": "chapeu", "label": "Coroa do chefão", "price": 0, "colors": ("#8a5a00", "#f2b632", "#e0344d")},
    "rastro_chefao": {"kind": "rastro", "label": "Rastro do chefão", "price": 0},
}
COVERS = frozenset({"bone", "gorro", "festa", "cartola", "bruxa", "explorador"})  # os chapéus que cobrem o alto da cabeça (tiram as orelhas e o enfeite)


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
    """O que o desenho precisa: a tinta, o chapéu (e as cores dele) e o rastro."""
    look = state.get("look") or {}
    paint, hat, trail = (LOOKS.get(look.get(k) or "") for k in ("tinta", "chapeu", "rastro"))
    return {"paint": paint["hsl"] if paint else None, "hat": look.get("chapeu") if hat else None,
            "hat_colors": hat["colors"] if hat else None, "trail": look.get("rastro") if trail else None}


def catalog(con: sqlite3.Connection, user_id: int, state: dict) -> list[dict]:
    """A vitrine da loja: tudo o que existe, o que a conta tem e o que ele usa agora."""
    mine, look = owned(con, user_id), state.get("look") or {}
    return [{"key": k, "kind": v["kind"], "kind_label": KINDS[v["kind"]], "label": v["label"], "price": v["price"], "owned": k in mine,
             "worn": look.get(v["kind"]) == k, "hsl": v.get("hsl"), "colors": v.get("colors")} for k, v in LOOKS.items()]


def forget(con: sqlite3.Connection, user_id: int) -> None:
    con.execute("DELETE FROM pet_looks WHERE user_id = ?", (user_id,))
