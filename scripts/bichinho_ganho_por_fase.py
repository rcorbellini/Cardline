"""O efeito do ganho por fase (o PR #16) nos bichinhos que já existem: quanto cada um sobe por dia (as fotos do dia,
`pet_snapshots`), o que os próximos 30 dias dariam nas forças pela regra de antes e pela de agora, e a diferença que fica
para sempre entre quem passou do 200 e do 400 antes da regra (guarda o `level_got`) e quem chega lá depois.

Só lê o banco (`mode=ro`). As contas aparecem pelo número.

    uv run python scripts/bichinho_ganho_por_fase.py --banco data/cardline.db --dias 30
"""
from __future__ import annotations

import argparse
import json
import math
import sqlite3

LEVEL_GAIN = 1.0
RARITY = {"comum": 1.0, "incomum": 1.25, "raro": 1.5, "epico": 2.0, "lendario": 2.5}  # pet.MON_RARITIES[...]["level"]
BANDS = ((1, 1.0), (100, 1.0), (200, .5), (400, .1))  # o PR #16: pet.GAIN_LEVELS × pet.LEVEL_STAGE_GAIN


def gain(rarity: str, level: int, by_stage: bool) -> float:
    per = LEVEL_GAIN * RARITY.get(rarity, 1.0)
    if not by_stage:
        return (max(1, level) - 1) * per
    total = 0.0
    edges = [b[0] for b in BANDS] + [math.inf]
    for (start, k), end in zip(BANDS, edges[1:]):
        n = min(level, end - 1) - max(2, start) + 1
        total += max(0, n) * k
    return total * per


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    a.add_argument("--banco", default="data/cardline.db")
    a.add_argument("--dias", type=int, default=30, help="a projeção, em dias")
    args = a.parse_args()
    con = sqlite3.connect(f"file:{args.banco}?mode=ro", uri=True)
    days = [d for (d,) in con.execute("SELECT DISTINCT day FROM pet_snapshots ORDER BY day DESC LIMIT 8")]
    if len(days) < 2:
        raise SystemExit("Faltam fotos do dia (pet_snapshots) para medir o ritmo.")
    last, first = days[0], days[-1]
    span = len(days) - 1
    snap = {d: {pid: json.loads(data) for pid, data in con.execute("SELECT pet_id, data FROM pet_snapshots WHERE day = ?", (d,))}
            for d in (first, last)}
    print(f"o ritmo: de {first} a {last} ({span} dias); a projeção: {args.dias} dias\n")
    print("conta  pet  raridade   nível  nív/dia  força média  +forças em 30 d (antes → agora)  % da força  gap p/ quem chega depois")
    for pid, s in sorted(snap[last].items(), key=lambda kv: -kv[1]["level"]):
        if s["level"] < 100:
            continue
        uid = con.execute("SELECT user_id FROM pets WHERE id = ?", (pid,)).fetchone()[0]
        before = snap[first].get(pid, s)
        per_day = (s["level"] - before["level"]) / span
        rar = s.get("rarity", "comum")
        lv, to = s["level"], s["level"] + round(per_day * args.dias)
        old = gain(rar, to, False) - gain(rar, lv, False)
        new = gain(rar, to, True) - gain(rar, lv, True)
        force = sum(s["stats"].values()) / max(1, len(s["stats"]))
        gap = gain(rar, lv, False) - gain(rar, lv, True)  # o que ele guardou a mais que um igual que chega a este nível depois
        print(f"{uid:>5} {pid:>4}  {rar:<9} {lv:>6} {per_day:>8.1f} {force:>12.0f}  {old:>12.0f} → {new:<12.0f}"
              f"      {old / force:>5.0%} → {new / force:<5.0%}  {gap:>6.0f} ({gap / force:.0%})")


if __name__ == "__main__":
    main()
