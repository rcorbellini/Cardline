"""A garra do poder na defesa: o quanto cada bichinho solta o poder e o muro dele (`bichinho_muro.wall`) em cada regra.

- `hoje`: o poder a cada `7 − inteligência ÷ 150` golpes, mais os talentos, com o piso de 2;
- `razao` (a segunda proposta, recusada em 30/11/2026: "você voltou a amarrar tudo em status"): a garra pela inteligência
  sobre a média das seis forças, sem piso;
- `talentos` (a terceira direção): a garra sai só dos talentos e das escolhas, a partir de `arena_tetos.COST0` (8; 6 para
  quem é da trilha do arcano); a inteligência deixa o poder mais forte, não mais frequente, e o Ímpeto e a Cadência põem
  garra no poder (a contrapartida do ritmo, `arena_tetos.CONTRA_RATE`). Um poder por golpe é o mais que dá: o que passaria
  disso vira força do poder (`arena_tetos.cost`).

Desde 30/11/2026 a garra pelos talentos está no jogo: `hoje` já é ela, e `talentos` só roda na régua de antes
(`git checkout b635bae`). Lê o banco só para ler (o administrador e as contas sintéticas); a regra nova vive só aqui, em memória.

    uv run python scripts/bichinho_garra.py
"""

from __future__ import annotations

import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import arena_tetos as T  # noqa: E402
import bichinho_muro as M  # noqa: E402

from cardline import pet, petdefense, petgear  # noqa: E402

ORIG = petdefense.fighter
RULE = "poder=CONTRA_RATE:1;OSIRIS:.77"  # as contrapartidas dos talentos da terceira direção (o mesmo da régua da arena)


def by_ratio(row, state, items, now, owner, place, ctx=None) -> dict:
    """A garra pela razão (a segunda proposta): 7 × a média das forças ÷ a inteligência, 0,85 por golpe a menos dos talentos."""
    f = ORIG(row, state, items, now, owner, place, ctx)
    k = petdefense.kit(row, state, items, now, place, ctx)
    s, m = k["stats"], k["m"]
    sig = sum(s.values()) / 6
    mind = pet.mind(row, state, now) if f["awake"] else {"mods": {}}
    steps = max(0, -m["every"] + round(mind["mods"].get("power", 0.0)))
    f["every"] = 7 * ((sig + 50) / (s["inteligencia"] + 50)) * .85 ** steps
    return f


def by_talents(row, state, items, now, owner, place, ctx=None) -> dict:
    """A garra pelos talentos: `COST0` mais o que os talentos e as escolhas mexem (e o humor), sem a inteligência."""
    f = ORIG(row, state, items, now, owner, place, ctx)
    m = petdefense.kit(row, state, items, now, place, ctx)["m"]
    mind = pet.mind(row, state, now) if f["awake"] else {"mods": {}}
    f["every"], over = T.cost(state, m["every"], round(mind["mods"].get("power", 0.0)))
    f["every"] = round(f["every"])
    f["splash"] = round(f["splash"] * T.OVER_K ** over, 3)
    return f


def runs(label: str, row, st, items, now: float, place: str) -> None:
    out = []
    for mode, fn in (("hoje", ORIG), ("razão", by_ratio)) + ((("talentos", by_talents),) if T.LEGACY else ()):
        T.use(RULE if mode == "talentos" else "hoje")
        petdefense.fighter = fn
        try:
            f = M.fighter(row, st, items, now, place)
            wall = M.wall(place, f)
        finally:
            petdefense.fighter = ORIG
        out.append(f"{mode}: a cada {f['every']:.1f} · {min(f['rate'], 5.0) / f['every'] * 60:4.0f}/min · muro {wall}")
    T.use("hoje")
    print(f"{label:24} " + " | ".join(out))


def main() -> None:
    con = sqlite3.connect("file:data/cardline.db?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    for uid in (1, 68, 69, 70):
        row = con.execute(f"SELECT * FROM pets WHERE user_id = ? AND {pet.LIVE}", (uid,)).fetchone()
        st = pet._open(row, now)
        place = st["place"] if st["place"] in petdefense.OF else "praca"
        runs(f"conta {uid} ({pet.level_of(st['xp'])})", row, st, petgear.worn(con, row["id"]), now, place)
    for b in ("golpe", "tanque", "arcano", "alcance", "veloz"):
        row, st, items = T.build(b, 300, 2000.0)
        runs(f"{b} sintético (300)", row, st, items, T.AB.NOW, "praca")


if __name__ == "__main__":
    main()
