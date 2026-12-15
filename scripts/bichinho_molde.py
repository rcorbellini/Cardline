"""O Elixir do molde no jogo de verdade: para cada bichinho vivo, o investido, os treinos que ele devolve e o que dá de
cada lado (tudo na força que mais rende e tudo na que menos rende). Lê o banco só para ler (`mode=ro`).

    uv run python scripts/bichinho_molde.py [--banco data/cardline.db]
"""
import argparse
import json
import sqlite3

from cardline import pet


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--banco", default="data/cardline.db")
    args = ap.parse_args()
    con = sqlite3.connect(f"file:{args.banco}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    print("conta  nível  total  investido  treinos  melhor força (+pontos)   pior força (pontos)")
    for row in con.execute("SELECT * FROM pets WHERE retired_at IS NULL AND stash IS NULL ORDER BY id"):
        state = json.loads(row["state"])
        if state.get("dead") or "stats" not in state:
            continue
        origin, rates = pet.stat_origin(con, row, state), pet.remold_rates(row, state)
        invested = sum(o["invested"] for o in origin.values())
        units = sum(origin[s]["invested"] / rates[s] for s in pet.STATS)
        best, worst = max(pet.STATS, key=rates.get), min(pet.STATS, key=rates.get)
        print(f"{row['user_id']:>5}  {pet.level_of(state['xp']):>5}  {sum(state['stats'].values()):>5}  {invested:>9}  {units:>7.0f}"
              f"  {pet.STAT_LABELS[best]:<12} {units * rates[best]:>7.0f} ({units * rates[best] - invested:+.0f})"
              f"  {pet.STAT_LABELS[worst]:<12} {units * rates[worst]:>6.0f}")


if __name__ == "__main__":
    main()
