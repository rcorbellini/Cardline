"""Mede o sorteio do chefão de evento: a regra solta de antes (só o vale) e a de ciclos (o vale e a fronteira, sem repetir).

Uso: uv run python scripts/bichinho_evento_sorteio.py [--ciclos 2000] [--banco data/cardline.db] [--hora UNIX]

A parte do sorteio é só conta (função do tempo). Com `--banco`, mede também quanto cada lugar rende de pontos por rodada
no evento (campo e forças normalizados, `EVENT_LEVEL`/`EVENT_STATS`), com os bichinhos vivos do banco, lido só para ler:
a fase 1, sem mecânicas da semana, cada perfil sozinho. O que fica de fora: os grupos, as fases 2 e 3 e os afixos (o
`bichinho_evento_dificuldade.py` cobre esses no vale).
"""
import argparse
import sqlite3
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from cardline import pet, petdefense as defense, petgear  # noqa: E402

WEEK = 28  # trechos de seis horas numa semana


def stats(seq: list[str]) -> dict:
    gaps, last, streak, top, in3 = [], {}, 1, 1, 0
    for i, p in enumerate(seq):
        if p in last:
            gaps.append(i - last[p])
        if p in seq[max(0, i - 3):i]:
            in3 += 1
        streak = streak + 1 if i and seq[i - 1] == p else 1
        top = max(top, streak)
        last[p] = i
    weekly = max(max(Counter(seq[i:i + WEEK]).values()) for i in range(0, len(seq) - WEEK, WEEK))
    n = Counter(seq)
    return {"lugares": len(n), "fatia_min": min(n.values()) / len(seq), "fatia_max": max(n.values()) / len(seq),
            "seguidas_max": top, "repete_nos_3": in3 / len(seq), "intervalo_min": min(gaps), "intervalo_max": max(gaps),
            "max_numa_semana": weekly}


def draw(cycles: int) -> None:
    n = len(defense.event_places()) * cycles
    old = [defense._loose(defense.DRAW_FROM + s) for s in range(n)]
    new = [defense.event_place(defense.DRAW_FROM - 3 + s) for s in range(n + 3)]
    print(f"Sorteio em {n} trechos ({n / 4:.0f} dias):")
    for label, seq in (("antes (solto, vale)", old), ("agora (ciclos, vale e fronteira)", new)):
        s = stats(seq)
        print(f"  {label}: " + ", ".join(f"{k} {round(v, 3) if isinstance(v, float) else v}" for k, v in s.items()))
    t = time.perf_counter()
    for s in range(100_000):
        defense.event_place(defense.DRAW_FROM + s % 5000)
    print(f"  custo: {1e6 * (time.perf_counter() - t) / 100_000:.2f} µs por chamada (com o cache dos ciclos)")


def points(db: str, at: float) -> None:
    pool = []
    with sqlite3.connect(Path(db).resolve().as_uri() + "?mode=ro", uri=True) as con:
        con.row_factory = sqlite3.Row
        for row in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE}"):
            state = pet._open(row, at)
            if state.get("dead"):
                continue
            state["sleep_until"] = 0
            state.pop("trip", None)
            pool.append((row, state, petgear.worn(con, row["id"])))
    print(f"\nPontos por rodada no evento, por lugar ({len(pool)} bichinhos vivos, sozinhos, fase 1, sem afixos):")
    rows = {}
    for place in defense.event_places():
        spec = defense.BOSSES[place]
        event = dict(skill=spec["skill"], key=spec["key"], element=spec.get("element"), phase=1, fury=False, synced=True)
        vals = []
        for row, state, gear in pool:
            f = defense.fighter(row, dict(state, place=place), gear, at, True, place, "evento")
            own = defense.simulate(place, defense.EVENT_LEVEL, [dict(f, owner=True)], event=event, siege=True)["own"]
            vals.append(defense.event_points(defense.boss_felt(spec, 1, {"keys": []}, own["combo"], own["by"], own["solo"])))
        rows[place] = vals
    base = statistics.median(statistics.median(v) for p, v in rows.items() if p not in defense.REGIONS)
    for place, vals in rows.items():
        q = statistics.quantiles(vals, n=4) if len(vals) > 1 else [vals[0]] * 3
        tag = "fronteira" if place in defense.REGIONS else "vale"
        print(f"  {place:9} {tag:9} mediana {statistics.median(vals) / base:5.2f}  quartis {q[0] / base:5.2f}–{q[2] / base:5.2f}"
              f"  (vida {defense.BOSSES[place]['hp']}, casca {defense.BOSSES[place].get('armor', 0)})")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ciclos", type=int, default=2000)
    parser.add_argument("--banco")
    parser.add_argument("--hora", type=float, default=time.time())
    args = parser.parse_args()
    draw(args.ciclos)
    if args.banco:
        points(args.banco, args.hora)


if __name__ == "__main__":
    main()
