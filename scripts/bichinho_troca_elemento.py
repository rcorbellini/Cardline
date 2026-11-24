"""A troca do elemento do poder (a sugestão #20 da caixa, docs/bichinho-sugestoes/20-troca-elemento.md).

    uv run python scripts/bichinho_troca_elemento.py                  # os bichinhos vivos, no lugar de cada um
    uv run python scripts/bichinho_troca_elemento.py --lugar vulcao   # todos no mesmo lugar

Para cada bichinho vivo, o muro da defesa (`bichinho_muro.wall`) com o poder da natureza (como é hoje) e com cada um dos
seis elementos no lugar do primário, a natureza passando a segundo (o que a sugestão pede). Mostra se algum elemento
vence os outros (a escolha dominante) e quanto vale cada troca em níveis de muro. Só lê o banco (`mode=ro`); os
bichinhos aparecem pelo número. O modelo: o bichinho sozinho e acordado, com os itens e talentos dele; fica de fora a
arena (a roda de lá usa o mesmo `edge`, mas o pedra-papel-tesoura dos arquétipos pede a bateria de `arena_balance.py`).
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from bichinho_muro import fighter, wall  # noqa: E402

from cardline import pet, petdefense, petgear, petpower  # noqa: E402


CHOSEN: list = [None]  # o elemento que o poder usa (a troca só do poder); None: como é hoje
_orig = petpower.spiced


def _spiced(element, second, k):
    e = CHOSEN[0]
    return _orig(element, second, k) if e is None else _orig(e, element if e != element else second, k)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--banco", default="data/cardline.db")
    p.add_argument("--lugar", help=f"o lugar da defesa (padrão: onde cada um está; os lugares: {', '.join(petdefense.OF)})")
    a = p.parse_args()
    con = sqlite3.connect(f"file:{a.banco}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    print(f"{'#':>4} {'nível':>5} {'natureza':9} {'2º':8} {'lean':8} {'lugar':8} {'hoje':>6} | " + " ".join(f"{e:>6}" for e in pet.WHEEL))
    for row in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} AND user_id IN (SELECT user_id FROM pets WHERE {pet.LIVE}) ORDER BY id"):
        state = pet._open(row, now)
        place = a.lugar or (state["place"] if state["place"] in petdefense.OF else "praca")
        items = petgear.worn(con, row["id"])
        f = fighter(row, state, items, now, place)
        if row["element"] not in pet.WHEEL:
            continue
        base = wall(place, f)
        out = []
        for e in pet.WHEEL:
            g = dict(f)
            g["element"], g["element2"] = e, (row["element"] if e != row["element"] else f["element2"])
            out.append(wall(place, g))
        petpower.spiced = _spiced
        only = []
        for e in pet.WHEEL:
            CHOSEN[0] = e
            only.append(wall(place, f))
        CHOSEN[0] = None
        petpower.spiced = _orig
        lean = petpower.lean(f["talents"]) or "-"
        print(f"{row['id']:>4} {pet.level_of(state.get('xp', 0)):>5} {row['element']:9} {str(f['element2'] or '-'):8} {lean:8} {place:8} {base:>6} | "
              + " ".join(f"{w:>6}" for w in out))
        print(f"{'':>4} {'só o efeito do poder':>51} | " + " ".join(f"{w:>6}" for w in only))


if __name__ == "__main__":
    main()
