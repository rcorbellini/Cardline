"""O covil por dentro: se o bichinho alcança o chefão, quanto dura a luta e até onde ele iria além do X (a sugestão #14 da
caixa, docs/bichinho-sugestoes/14-covil.md).

    uv run python scripts/bichinho_covil.py                     # os bichinhos ativos de nível 30 para cima, no Pico
    uv run python scripts/bichinho_covil.py --lugar vulcao --todos

Para cada bichinho, pela luta de verdade (`petlair.fight`, sozinho e acordado, com os efeitos de chefão dos únicos):
- **o alcance** dele e a distância do posto dele (o primeiro do meio, `petdefense.SURV_SLOTS[0]`) até onde o chefão para;
- **a luta nos graus I, V e X**, com as mecânicas desta semana e sem nenhuma: se vence, em quantos segundos e quanto da
  vida do chefão ele tirou com o golpe, o poder e os espinhos;
- **além do X:** o maior nível de defesa equivalente que ele vence (de 50 em 50), a régua dos graus sem fim;
- tudo duas vezes: com o chefão onde para hoje (o caminho 4, do outro lado do meio) e **do lado do time** (o caminho que
  chega mais perto do primeiro posto), que é a correção proposta.

Abre o banco só para ler (`mode=ro`). O bichinho aparece pelo número, nunca pelo nome do dono.
"""

from __future__ import annotations

import argparse
import copy
import math
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import pet, petdefense, petgear, petlair  # noqa: E402

KIND = {0: "golpe", 1: "crítico", 2: "poder", 9: "espinhos"}


def near_lane() -> int:
    """O caminho do círculo que para mais perto do primeiro posto."""
    sx, sy = petdefense.SURV_SLOTS[0]
    r = petdefense.SURV_STOP
    return min(range(len(petdefense.SURV_LANES)), key=lambda k: math.hypot(petdefense.SURV_LANES[k][0] * r - sx, petdefense.SURV_LANES[k][1] * r - sy))


def lane_dist(lane: int) -> float:
    sx, sy = petdefense.SURV_SLOTS[0]
    dx, dy = petdefense.SURV_LANES[lane]
    return math.hypot(dx * petdefense.SURV_STOP - sx, dy * petdefense.SURV_STOP - sy)


def fight(place: str, tier: int, f: dict, aff: dict, lane: int | None) -> dict:
    """A luta, com o chefão (e as curandeiras) no caminho `lane` (None: onde para hoje)."""
    setup = petlair.setup
    if lane is not None:
        def moved(place_, tier_, aff_):
            out = setup(place_, tier_, aff_)
            shift = lane - 4
            for m in out["queue"]:
                m["lane"] = (m["lane"] + shift) % len(petdefense.SURV_LANES)
            return out
        petlair.setup = moved
    try:
        res = petlair.fight(place, tier, [copy.deepcopy(f)], aff, record=True)
    finally:
        petlair.setup = setup
    boss = next(t for t in res["tracks"] if t["boss"])
    by: dict[str, float] = {}
    for s in res["shots"]:
        if s[2] == boss["id"] and s[3] > 0:
            k = KIND.get(s[4], "outro")
            by[k] = by.get(k, 0.0) + s[3]
    total = sum(by.values()) or 1.0
    return {"won": res["won"], "time": res["time"], "share": {k: v / total for k, v in by.items()}}


def beyond(place: str, f: dict, aff: dict, lane: int | None) -> int:
    old = petlair.LEVELS
    try:
        best = 0
        for lv in range(old[-1], 5001, 50):
            petlair.LEVELS = (*old, lv)
            if not fight(place, len(old), f, aff, lane)["won"]:
                break
            best = lv
        return best
    finally:
        petlair.LEVELS = old


def cell(r: dict) -> str:
    if not r["won"]:
        return "perde"
    main = max(r["share"], key=r["share"].get) if r["share"] else "?"
    return f"{r['time']:>4.1f}s {main}"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--banco", default="data/cardline.db")
    ap.add_argument("--lugar", default="pico")
    ap.add_argument("--nivel-min", type=int, default=30)
    ap.add_argument("--todos", action="store_true", help="também os do rancho e da reserva (vivos)")
    a = ap.parse_args()
    con = sqlite3.connect(f"file:{a.banco}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    week = petlair.affixes(now)
    calm = {"keys": [], "element": None, "labels": [], "texts": []}
    lane = near_lane()
    print(f"o chefão hoje para no caminho 4, a {lane_dist(4):.2f} do primeiro posto; do lado do time, no caminho {lane}, a {lane_dist(lane):.2f}")
    print(f"mecânicas da semana: {', '.join(week['labels'])}; os graus: {dict(zip(range(1, petlair.TIERS + 1), petlair.LEVELS[1:]))}\n")
    head = f"{'bichinho':>8} {'nível':>5} {'alcance':>7} | {'onde':<10} {'mec.':<6} {'I':>13} {'V':>13} {'X':>13} {'além do X':>9}"
    print(head)
    print("-" * len(head))
    for row in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE}").fetchall():
        state = pet._open(row, now)
        if state.get("dead") or (row["place"] in (None, "rancho") and not a.todos):
            continue
        lvl = pet.level_of(state.get("xp", 0))
        if lvl < a.nivel_min:
            continue
        state = copy.deepcopy(state)
        state["sleep_until"] = 0.0
        state.pop("trip", None)
        f = petdefense.fighter(row, state, petgear.worn(con, row["id"]), now, True, a.lugar, "pvm")
        first = True
        for where, ln in (("hoje", None), ("do lado", lane)):
            for mname, aff in (("semana", week), ("sem", calm)):
                cells = [cell(fight(a.lugar, t, f, aff, ln)) for t in (1, 5, 10)]
                tag = f"{'#' + str(row['id']):>8} {lvl:>5} {f['reach']:>7.2f}" if first else " " * 22
                print(f"{tag} | {where:<10} {mname:<6} {cells[0]:>13} {cells[1]:>13} {cells[2]:>13} {beyond(a.lugar, f, aff, ln):>9}")
                first = False
        print()


if __name__ == "__main__":
    main()
