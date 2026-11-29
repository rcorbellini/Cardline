"""O Monstrodex (17/11/2026, o dono: "e o álbum dos monstrinhos, como funciona? Poderíamos ter algo como um Pokédex"). A
proposta está em `docs/bichinho-feira-rancho-dex.md`.

- **As espécies:** o corpo (`petart.BODIES`, 9) e o elemento (os 6 da roda e o sem elemento) dão 63 espécies. Cada uma
  é **vista** (um bichinho dela numa conta que você vê) ou **criada** (um bichinho seu, de qualquer tempo).
- **A pesquisa de cada espécie** (1 a 5, como o Pokémon Legends: Arceus): criar (1), chegar a jovem (2), a adulto (3),
  a veterano (4) e ter uma forma rara ou um brilhante dela (5).
- **Os marcos da conta**, pelas espécies criadas, pagos uma vez (`pet_mats`, chave `dex:<marco>`): 25% dá cristais de
  memória; 50%, cápsulas; 75%, uma vaga a mais de morador no rancho; 100%, o amuleto brilhante, o dobro da chance de
  brilhante no gacha.
- **As formas raras** continuam no álbum de sempre (`pet.album`), embaixo.
"""

from __future__ import annotations

import json
import sqlite3
import zlib

from . import feed, pet, petart, petgear

ELEMENTS = ("brasa", "mare", "folha", "raio", "sombra", "rocha", "neutro")  # a roda (pet.WHEEL) e o sem elemento
MILESTONES = ((25, "cristal", 10, "10 cristais de memória"), (50, "capsulas", 5, "5 cápsulas da máquina do rancho"),
              (75, "vaga", 1, "uma vaga a mais de morador no rancho"), (100, "amuleto", 1, "o amuleto brilhante: o dobro da chance de brilhante"))
STAGE_RANK = {"filhote": 1, "jovem": 2, "adulto": 3, "veterano": 4}


def species_key(body: str, element: str, variants: bool = False) -> str:
    if body == petart.petcuia.BODY and not variants:
        body = "anfibio"
    return f"{body}:{element}"


def total() -> int:
    return len(petart.BODIES) * len(ELEMENTS)


def _research(con: sqlite3.Connection, user_id: int, variants: bool) -> dict[str, int]:
    """O nível de pesquisa de cada espécie que a conta já criou (1 a 5)."""
    out: dict[str, int] = {}
    for r in con.execute("SELECT element, state FROM pets WHERE user_id = ?", (user_id,)):
        st = json.loads(r["state"])
        key = species_key(st.get("body") or "bolota", r["element"] if r["element"] in ELEMENTS else "neutro", variants)
        rank = STAGE_RANK.get(pet.stage_of(st.get("xp", 0))[0], 1)
        if st.get("rare_form") or st.get("shiny"):
            rank = 5
        out[key] = max(out.get(key, 0), rank)
    return out


def research(con: sqlite3.Connection, user_id: int) -> dict[str, int]:
    return _research(con, user_id, variants=False)


def seen(con: sqlite3.Connection, viewer, *, variants: bool = False) -> set[str]:
    """As espécies vistas: as dos bichinhos vivos das contas que a pessoa pode ver."""
    ids = feed.visible(con, viewer) - {viewer.id}
    if not ids:
        return set()
    out = set()
    for r in con.execute(f"SELECT element, state FROM pets WHERE {pet.LIVE} AND user_id IN ({','.join('?' * len(ids))})", tuple(ids)):
        st = json.loads(r["state"])
        out.add(species_key(st.get("body") or "bolota", r["element"] if r["element"] in ELEMENTS else "neutro", variants))
    return out


def has(con: sqlite3.Connection, user_id: int, reward: str) -> bool:
    return bool(petgear.mats(con, user_id).get(f"dex:{reward}"))


def settle(con: sqlite3.Connection, row: sqlite3.Row, state: dict, now: float) -> bool:
    """Paga os marcos que a conta alcançou e ainda não recebeu (uma vez cada), com a linha no diário."""
    pct = 100 * len(research(con, row["user_id"])) / total()
    paid = False
    for need, reward, n, text in MILESTONES:
        if pct >= need and not has(con, row["user_id"], reward):
            petgear.give(con, row["user_id"], f"dex:{reward}", 1)
            if reward == "cristal":
                petgear.give(con, row["user_id"], "cristal", n, "dex")
            elif reward == "capsulas":
                state["capsules"] = state.get("capsules", 0) + n
            pet._event(con, row, "gear", f"O Monstrodex chegou a {need}% das espécies: {text}.", now)
            paid = True
    return paid


def view(con: sqlite3.Connection, viewer) -> dict:
    """O Monstrodex para a página: cada espécie (vista, criada, a pesquisa e o desenho das criadas), o total e os marcos."""
    mine = _research(con, viewer.id, variants=True)
    looked = seen(con, viewer, variants=True)
    variant = species_key(petart.petcuia.BODY, "mare", variants=True)
    cuia = mine.get(variant, 0)
    saw_cuia = variant in looked
    rows = []
    for body, body_label in petart.BODIES.items():
        for el in ELEMENTS:
            key = species_key(body, el)
            has_cuia = key == "anfibio:mare" and bool(cuia or saw_cuia)
            rank = max(mine.get(key, 0), cuia if has_cuia else 0)
            label = petart.petcuia.LABEL if has_cuia else body_label
            item = {"key": key, "body": label, "element": el, "of": petgear.OF_ELEMENT.get(el, "sem elemento"), "rank": rank,
                    "seen": rank > 0 or key in looked or has_cuia}
            if rank:  # o desenho só das criadas
                item["sprite"] = petart.sprite(zlib.crc32(key.encode()), el, "adulto", poses=("idle",),
                                               body=petart.petcuia.BODY if cuia and has_cuia else body)
            rows.append(item)
    made = sum(row["rank"] > 0 for row in rows)
    return {"species": rows, "made": made, "seen": sum(r["seen"] for r in rows), "total": total(),
            "pct": round(100 * made / total()), "max_rank": 5,
            "milestones": [{"need": need, "text": text, "done": has(con, viewer.id, reward)} for need, reward, _, text in MILESTONES]}
