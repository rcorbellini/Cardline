"""O quanto cada chefão do lugar (o de evento e o chamado no covil, a mesma luta) muda a luta: o dano de uma rodada do time
com o ataque dele e sem ataque nenhum, e quanto do dano veio do combo e quanto do golpe e do poder (que chegam a `SOLO_K`).

    uv run python scripts/bichinho_chefao_luta.py            # os três bichinhos ativos mais fortes, juntos
    uv run python scripts/bichinho_chefao_luta.py --time 1   # o mais forte sozinho

Se o ataque tira pouco, o chefão é um saco de pancada: nada que o time faz ou escolhe muda o resultado. A fase 1 e a 3
(ferido, ataque mais depressa), sem as mecânicas da semana. Abre o banco só para ler; o bichinho aparece pelo número.
"""

from __future__ import annotations

import argparse
import copy
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import pet, petdefense, petgear  # noqa: E402


def round_dmg(place: str, team: list[dict], skill: str | None, stage: int) -> tuple[float, float]:
    """(o dano no chefão numa rodada, a parte do combo)."""
    spec = petdefense.BOSSES[place]
    ev = {"skill": skill or "nada", "phase": stage, "element": spec.get("element")}
    res = petdefense.simulate(place, 1, team, event=ev, siege=True)
    combo = sum(v * petdefense.weakness(spec.get("element"), k, stage) for k, v in res["combo_by"].items()) if res["combo_by"] else res["combo_dmg"]
    solo = res["solo_dmg"] * petdefense.SOLO_K * (1.25 if stage == 3 else 1.0)
    return combo + solo, combo


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--banco", default="data/cardline.db")
    ap.add_argument("--time", type=int, default=3, help="quantos bichinhos (os mais fortes) batem juntos")
    a = ap.parse_args()
    con = sqlite3.connect(f"file:{a.banco}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    pool = []
    for row in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE}").fetchall():
        state = pet._open(row, now)
        if state.get("dead") or row["place"] in (None, "rancho"):
            continue
        state = copy.deepcopy(state)
        state["sleep_until"] = 0.0
        state.pop("trip", None)
        pool.append((pet.level_of(state.get("xp", 0)), row, state, petgear.worn(con, row["id"])))
    pool.sort(key=lambda p: -p[0])
    pool = pool[:a.time]
    print("time:", ", ".join(f"#{r['id']} (nível {lv}, {s.get('element') or 'neutro'})" for lv, r, s, _ in pool))
    head = f"{'chefão':<24} {'ataque':<10} {'f1 tira':>8} {'f3 tira':>8} {'combo':>6}"
    print(head + "\n" + "-" * len(head))
    for place, spec in petdefense.BOSSES.items():
        team = [petdefense.fighter(r, s, it, now, True, place, "pvm") for _, r, s, it in pool]
        out = []
        for stage in (1, 3):
            base, _ = round_dmg(place, team, None, stage)
            hit, combo = round_dmg(place, team, spec["skill"], stage)
            out.append((1 - hit / base if base else 0.0, combo / hit if hit else 0.0))
        print(f"{spec['label']:<24} {spec['skill']:<10} {out[0][0]:>7.0%} {out[1][0]:>8.0%} {out[0][1]:>6.0%}")


if __name__ == "__main__":
    main()
