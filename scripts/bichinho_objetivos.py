"""Os marcos da vida de cada bichinho: quais saíram e em que dia da vida dele (`petgoals.LIFE`, marcados com a hora em
`state["goals"]["life"]`). É a régua para decidir quantos marcos o ovo da despedida vai pedir
(`docs/bichinho-despedida.md`): o ovo não pode sair rápido demais, senão "nascer, subir, aposentar" vira a única
estratégia.

    uv run python scripts/bichinho_objetivos.py            # os vivos e os do salão
    uv run python scripts/bichinho_objetivos.py --vivos

Abre o banco só para ler (`mode=ro`). O bichinho aparece pelo número, nunca pelo nome do dono. Os marcos começaram a
ser marcados em 19/11/2026: um bichinho mais velho que isso marca de uma vez, na primeira leitura, os que já tinha (o dia
dele aparece como o dia da marcação, não o de verdade).
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import pet, petgoals  # noqa: E402


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--banco", default="data/cardline.db")
    p.add_argument("--vivos", action="store_true")
    a = p.parse_args()
    con = sqlite3.connect(f"file:{a.banco}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    where = pet.LIVE if a.vivos else "1"
    by_count: dict[int, list[float]] = {}
    print(f"{'bichinho':>9} {'nível':>5} {'marcos':>6}  os marcos (o dia da vida em que saíram)")
    for r in con.execute(f"SELECT id, state FROM pets WHERE {where}"):
        st = json.loads(r["state"])
        life = (st.get("goals") or {}).get("life") or {}
        if not life:
            continue
        born = st.get("born") or 0
        days = sorted(((at - born) / 86400, k) for k, at in life.items())
        for i, (d, _) in enumerate(days, 1):
            by_count.setdefault(i, []).append(d)
        print(f"{'#' + str(r['id']):>9} {pet.level_of(st.get('xp', 0)):>5} {len(life):>6}  "
              + ", ".join(f"{petgoals.LIFE[k].lower()} (dia {d:.1f})" for d, k in days))
    if by_count:
        print("\no dia da vida em que sai o N-ésimo marco (a mediana; quantos bichinhos chegaram lá):")
        for n in sorted(by_count):
            print(f"  {n:2} marcos: dia {statistics.median(by_count[n]):5.1f}  ({len(by_count[n])})")


if __name__ == "__main__":
    main()
