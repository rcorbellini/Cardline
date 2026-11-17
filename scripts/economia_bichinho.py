"""A economia do bichinho, conta por conta: o que cada uma guarda (moedas, pó, pedras, cristais, néctar), o baú por
raridade, o nível e o recorde da defesa. Só lê o banco (`mode=ro`), então roda contra o de produção sem risco.

    uv run python scripts/economia_bichinho.py                 # data/cardline.db
    uv run python scripts/economia_bichinho.py caminho/do.db

Serve para acompanhar a economia com números (docs/bichinho-longo-prazo.md, seção 4.6): a moeda que sobra, os gargalos
(o pó e a pedra) e a moeda rara (o cristal). As contas aparecem pelo número, nunca pelo nome ou pelo e-mail.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import pet, petgear  # noqa: E402


def main() -> None:
    path = sys.argv[1] if len(sys.argv) > 1 else "data/cardline.db"
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    mats: dict[int, dict] = {}
    for r in con.execute("SELECT user_id, key, n FROM pet_mats"):
        mats.setdefault(r["user_id"], {})[r["key"]] = r["n"]
    print(f"{'conta':>5} {'nível':>5} {'moedas':>8} {'pó':>5} {'pedra':>5} {'cristal':>7} {'néctar':>6}  baú (por raridade)          defesa (recorde)")
    for row in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} ORDER BY user_id"):
        st = json.loads(row["state"])
        m = mats.get(row["user_id"], {})
        chest = Counter(r["rarity"] for r in con.execute("SELECT rarity FROM pet_gear WHERE user_id = ?", (row["user_id"],)))
        best = con.execute("SELECT MAX(best) FROM pet_defense WHERE user_id = ?", (row["user_id"],)).fetchone()[0] or 0
        bau = " ".join(f"{k[:3]} {chest[k]}" for k in petgear.ORDER if chest[k])
        print(f"{row['user_id']:>5} {pet.level_of(st.get('xp', 0)):>5} {st.get('coins', 0):>8} {m.get('po', 0):>5} {m.get('pedra', 0):>5}"
              f" {m.get('cristal', 0):>7} {m.get('nectar', 0):>6}  {bau:<28} {best}")
    hall = con.execute("SELECT COUNT(*) FROM pets WHERE retired_at IS NOT NULL AND json_extract(state, '$.released') IS NULL").fetchone()[0]
    print(f"\nNo salão (sem os soltos da reserva): {hall}. Cristais em todas as contas: {sum(m.get('cristal', 0) for m in mats.values())}.")


if __name__ == "__main__":
    main()
