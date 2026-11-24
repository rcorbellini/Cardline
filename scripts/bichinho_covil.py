"""O covil chamado (a sugestão #14 da caixa, docs/bichinho-sugestoes/14-covil.md): quanto cada bichinho tira do chefão por
rodada, em quantas rodadas derruba cada grau sozinho e qual é a beira dele (o grau mais alto que cai dentro da hora).

    uv run python scripts/bichinho_covil.py                     # os bichinhos ativos de nível 30 para cima, no lugar de cada um
    uv run python scripts/bichinho_covil.py --lugar vulcao --todos
    uv run python scripts/bichinho_covil.py --calibrar          # também o muro de cada um e a razão que dá o SIEGE_K (lento)

O chefão chamado é o de evento (`petdefense.simulate(siege=True)`): a rodada inteira batendo nele de longe, o golpe e o poder
a `SOLO_K`, o combo inteiro. Aqui o bichinho está sozinho e acordado, com os efeitos de chefão dos únicos ("pvm"), sem as
mecânicas da semana (que tiram até metade: o Blindado com o Curandeiro). A vida do grau é `petlair.tier_hp`.

- **dano/rodada:** o que ele tira do chefão numa rodada (100 s);
- **a beira:** o grau mais alto que ele derruba sozinho dentro da estada (`STAY`), e quantas rodadas leva nele;
- **com `--calibrar`:** o muro dele (`scripts/bichinho_muro.py`) e quantas vidas de monstrinho do nível do muro ele tira por
  rodada. A mediana disso é o `petlair.SIEGE_K` (16 em 23/11/2026).

Abre o banco só para ler (`mode=ro`). O bichinho aparece pelo número, nunca pelo nome do dono.
"""

from __future__ import annotations

import argparse
import copy
import math
import sqlite3
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from cardline import pet, petdefense, petgear, petlair  # noqa: E402


def round_dmg(place: str, f: dict) -> float:
    """O dano de uma rodada no chefão chamado deste lugar (a fase 1, sem as mecânicas da semana)."""
    spec = petdefense.BOSSES[place]
    ev = {"skill": spec["skill"], "key": spec["key"], "phase": 1, "element": spec.get("element")}  # com o momento dele (`petdefense.MOMENTS`)
    res = petdefense.simulate(place, 1, [f], event=ev, siege=True)
    weak = sum(v * petdefense.weakness(spec.get("element"), k) for k, v in res["combo_by"].items()) if res["combo_by"] else res["combo_dmg"]
    return res["solo_dmg"] * petdefense.SOLO_K + weak


def edge(place: str, dmg: float) -> tuple[int, float]:
    """O grau mais alto que cai dentro da estada, e as rodadas nele."""
    cap = petlair.STAY / petdefense.LEVEL_TIME
    t = 0
    while dmg > 0 and petlair.tier_hp(place, t + 1) / dmg <= cap:
        t += 1
    return t, (petlair.tier_hp(place, t) / dmg if t else math.inf)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--banco", default="data/cardline.db")
    ap.add_argument("--lugar", help="o lugar do chefão (padrão: onde cada bichinho está)")
    ap.add_argument("--nivel-min", type=int, default=30)
    ap.add_argument("--todos", action="store_true", help="também os do rancho e da reserva (vivos)")
    ap.add_argument("--calibrar", action="store_true", help="mede o muro de cada um e a razão do SIEGE_K")
    ap.add_argument("--sem-momento", action="store_true", help="sem o momento dos chefões (como era antes de 23/11/2026)")
    a = ap.parse_args()
    if a.sem_momento:
        petdefense.MOMENTS.clear()
    con = sqlite3.connect(f"file:{a.banco}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    print(f"o grau I no nível {petlair.FIRST}, de {petlair.STEP} em {petlair.STEP}; a vida: {petlair.ROUNDS} rodadas de quem segura o muro "
          f"no nível ({petlair.SIEGE_K:g} vidas de monstrinho por rodada); a estada: {petlair.STAY / petdefense.LEVEL_TIME:.0f} rodadas\n")
    head = f"{'bichinho':>8} {'nível':>5} {'lugar':<9} {'dano/rodada':>11} {'beira':>6} {'rodadas':>7}" + (f" {'muro':>5} {'k':>6}" if a.calibrar else "")
    print(head)
    print("-" * len(head))
    ks = []
    for row in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE}").fetchall():
        state = pet._open(row, now)
        if state.get("dead") or (row["place"] in (None, "rancho") and not a.todos):
            continue
        lvl = pet.level_of(state.get("xp", 0))
        if lvl < a.nivel_min:
            continue
        place = a.lugar or (row["place"] if row["place"] in petlair.bosses() else "praca")
        state = copy.deepcopy(state)
        state["sleep_until"] = 0.0
        state.pop("trip", None)
        items = petgear.worn(con, row["id"])
        f = petdefense.fighter(row, state, items, now, True, place, "pvm")
        dmg = round_dmg(place, f)
        t, rounds = edge(place, dmg)
        line = f"{'#' + str(row['id']):>8} {lvl:>5} {place:<9} {dmg:>11.2e} {petlair.roman(t) or '-':>6} {rounds:>7.1f}"
        if a.calibrar:
            import bichinho_muro
            w = bichinho_muro.wall(place, bichinho_muro.fighter(row, state, items, now, place))
            k = dmg / petdefense.hp_at(w)
            ks.append(k)
            line += f" {w:>5} {k:>6.1f}"
        print(line)
    if ks:
        print(f"\na mediana da razão (o SIEGE_K): {statistics.median(ks):.1f}")


if __name__ == "__main__":
    main()
