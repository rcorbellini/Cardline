"""Lê as métricas do bichinho no SQLite em modo somente leitura.

    uv run python scripts/bichinho_metricas.py --dias 7
    uv run python scripts/bichinho_metricas.py --area chefao --dia 2026-11-26
"""

import argparse
import json
import sqlite3
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path


def report(con, start, end, area):
    tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    out = {}
    if area in ("todas", "economia") and "pet_flow" in tables:
        out["economia"] = [dict(row) for row in con.execute(
            "SELECT res, src, SUM(gain) AS entradas, SUM(spend) AS saidas FROM pet_flow"
            " WHERE day >= ? AND day < ? GROUP BY res, src ORDER BY res, src", (start, end))]
    for section in ("feira", "rede"):
        if area in ("todas", section) and "pet_stats" in tables:
            out[section] = [dict(row) for row in con.execute(
                "SELECT key, SUM(n) AS quantidade, SUM(v) AS soma, COUNT(DISTINCT user_id) AS contas"
                " FROM pet_stats WHERE area = ? AND day >= ? AND day < ? GROUP BY key ORDER BY SUM(n) DESC, key",
                (section, start, end))]
    if area in ("todas", "chefao") and "pet_fights" in tables:
        out["chefao"] = []
        for row in con.execute(
            "SELECT ctx, place, boss, level, won, secs, hp, data FROM pet_fights WHERE day >= ? AND day < ? ORDER BY at",
            (start, end),
        ):
            fight = dict(row)
            fight["data"] = json.loads(fight["data"])
            out["chefao"].append(fight)
    if area in ("todas", "arena") and "pet_battles" in tables:
        totals = defaultdict(lambda: {"lutas": 0, "com_metricas": 0, "participacoes": 0,
                                      "dano": 0.0, "cura": 0.0, "segundos_vivo": 0.0,
                                      "quedas": 0, "poderes": 0, "combos_por_lutador": 0})
        for row in con.execute("SELECT log FROM pet_battles WHERE at >= ? AND at < ?", (start, end)):
            log = json.loads(row["log"])
            kind = "ciclo" if log.get("cycle") else "desafio"
            total = totals[kind]
            total["lutas"] += 1
            combat = log.get("combat")
            if combat is None:
                continue
            total["com_metricas"] += 1
            for fighter in combat:
                total["participacoes"] += 1
                for key, source in (("dano", "dealt_total"), ("cura", "healed"), ("segundos_vivo", "alive"),
                                    ("quedas", "downs"), ("poderes", "powers"), ("combos_por_lutador", "combos")):
                    total[key] += fighter[source]
        out["arena"] = dict(totals)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--banco", type=Path, default=Path("data/cardline.db"))
    parser.add_argument("--dias", type=int, default=7)
    parser.add_argument("--dia", type=date.fromisoformat)
    parser.add_argument("--area", choices=("todas", "economia", "chefao", "arena", "feira", "rede"), default="todas")
    args = parser.parse_args()
    if args.dias < 1:
        parser.error("--dias precisa ser pelo menos 1.")
    end = (args.dia or date.today()) + timedelta(days=1)
    start = args.dia or end - timedelta(days=args.dias)
    with sqlite3.connect(args.banco.resolve().as_uri() + "?mode=ro", uri=True) as con:
        con.row_factory = sqlite3.Row
        data = report(con, start.isoformat(), end.isoformat(), args.area)
    print(json.dumps({"inicio": str(start), "fim_exclusivo": str(end), **data}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
