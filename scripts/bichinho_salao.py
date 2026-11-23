"""Quem vai para o salão e por onde (a sugestão #10 da caixa, `docs/bichinho-sugestoes/10-gestao-rancho.md`): os soltos
da reserva, os aposentados, os que morreram e os fundidos, por conta e por dia (as rajadas de soltar mostram a reserva
sendo esvaziada); a reserva e os moradores de hoje; e o que cada um da reserva deixaria ao sair, na regra de hoje
(`petlegacy.RELEASE` e as moedas do `pet.release`) e na regra "pelo que viveu" (o da reserva deixa o `RELEASE` mais os
cristais que o nível dele soma acima do nível 1, `crystals_of`).

    uv run python scripts/bichinho_salao.py
    uv run python scripts/bichinho_salao.py --niveis 10,20,30,50     # a tabela da regra "pelo que viveu" por nível

Abre o banco só para ler (`mode=ro`). As contas aparecem por letra, nunca pelo nome.
"""

from __future__ import annotations

import argparse
import collections
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import pet, petlegacy  # noqa: E402

DB = Path(__file__).resolve().parents[1] / "data" / "cardline.db"


def lived(state: dict) -> int:
    """Os cristais da regra "pelo que viveu": o de hoje (`RELEASE`) mais o que o nível soma acima do nível 1."""
    r = state.get("rarity") or "comum"
    return petlegacy.RELEASE.get(r, 0) + max(0, petlegacy.crystals_of(state) - petlegacy.CRYSTAL.get(r, 1))


def xp_for(level: int) -> int:
    x = 0
    while pet.level_of(x) < level:
        x += 1
    return x


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--niveis", default="1,10,20,30,50,100", help="os níveis da tabela da regra pelo que viveu")
    args = ap.parse_args()

    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    rows = con.execute("SELECT id, user_id, retired_at, stash, state FROM pets ORDER BY id").fetchall()
    letter: dict[int, str] = {}
    fate = collections.defaultdict(collections.Counter)
    by_rarity = collections.defaultdict(collections.Counter)
    bursts = collections.Counter()
    stock = []
    for r in rows:
        st = json.loads(r["state"])
        who = letter.setdefault(r["user_id"], chr(65 + len(letter)))
        rar = st.get("rarity") or "sem raridade"
        if r["retired_at"]:
            kind = ("fundido" if st.get("fused_into") else "solto" if (st.get("released") or (st.get("legacy") or {}).get("released"))
                    else "morreu" if st.get("dead") else "aposentado")
            fate[who][kind] += 1
            by_rarity[kind][rar] += 1
            if kind == "solto":
                bursts[(who, r["retired_at"][:10])] += 1
        elif r["stash"]:
            fate[who]["morador" if st.get("job") else "reserva"] += 1
            stock.append((who, rar, pet.level_of(st.get("xp", 0)), "morador" if st.get("job") else "reserva",
                          5 * pet.MON_RARITIES.get(rar, pet.MON_RARITIES["comum"])["stars"],
                          petlegacy.RELEASE.get(rar, 0), lived(st)))
        else:
            fate[who]["ativo"] += 1

    print(f"{len(rows)} bichinhos.")
    print("\n== Por conta ==")
    for who, c in sorted(fate.items()):
        print(f"  {who}: " + ", ".join(f"{k} {v}" for k, v in sorted(c.items())))
    print("\n== Por raridade ==")
    for kind, c in sorted(by_rarity.items()):
        print(f"  {kind}: " + ", ".join(f"{k} {v}" for k, v in c.most_common()))
    print("\n== Soltos por dia (3 ou mais: a reserva sendo esvaziada) ==")
    for (who, day), n in sorted(bursts.items(), key=lambda x: x[0][1]):
        if n >= 3:
            print(f"  {day} conta {who}: {n}")
    print("\n== A reserva de hoje: o que cada um deixaria ao sair ==")
    print("  conta raridade  nível  onde      moedas hoje  cristais hoje  pelo que viveu")
    for who, rar, lv, where, coins, now_c, new_c in sorted(stock, key=lambda x: (x[0], -x[2])):
        print(f"  {who:5} {rar:9} {lv:5}  {where:8} {coins:11}  {now_c:13}  {new_c:14}")
    print(f"  total: {sum(x[4] for x in stock)} moedas hoje; {sum(x[5] for x in stock)} cristais hoje; "
          f"{sum(x[6] for x in stock)} pelo que viveu")
    print("\n== A regra pelo que viveu, por nível (cristais; hoje, no nível 1, é o RELEASE) ==")
    print("  nível   xp   dias (30/dia)  " + "  ".join(f"{r:>8}" for r in petlegacy.CRYSTAL))
    for lv in (int(x) for x in args.niveis.split(",")):
        x = xp_for(lv)
        print(f"  {lv:5} {x:5}  {x / 30:13.1f}  " + "  ".join(f"{lived({'rarity': r, 'xp': x}):8}" for r in petlegacy.CRYSTAL))


if __name__ == "__main__":
    main()
