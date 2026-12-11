"""A Rainha na Reunião (a fase 2, 11/12/2026): o quanto o prêmio dela soma na economia da semana, conta por conta, contra o
que entrou nos últimos 7 dias. Só lê o banco (`mode=ro`), então roda contra o de produção sem risco.

    uv run python scripts/bichinho_rainha_reuniao.py                 # data/cardline.db
    uv run python scripts/bichinho_rainha_reuniao.py caminho/do.db

O modelo: a Rainha cai uma vez por semana, com as contas que estavam na última Reunião (`pet_reunion.seen`) todas na
queda, cada uma com a parte média (1 / quantas estavam). Pelo dano, cada uma leva o pó de um irmão (`petreunion.queen_po`),
as moedas de um irmão e os fragmentos dela; pela presença, `CRYSTALS` cristal e o ovo da Reunião chocado (a mesma tabela só
do épico para cima: o ovo é o mesmo, nenhum a mais); e um ovo lendário sorteado. Fica de fora: quem chega só para ela (sem
ter lutado nos três) e a semana em que ela não cai (nada a mais). As contas aparecem pelo número.
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import petlair, petreunion  # noqa: E402


def main() -> None:
    path = sys.argv[1] if len(sys.argv) > 1 else "data/cardline.db"
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    last = con.execute("SELECT MAX(rslot) FROM pet_reunion WHERE seen IS NOT NULL").fetchone()[0]
    there = [r["user_id"] for r in con.execute("SELECT user_id FROM pet_reunion WHERE rslot = ? AND seen IS NOT NULL ORDER BY user_id", (last,))]
    share = 1 / max(1, len(there))
    print(f"a última Reunião com presença: {len(there)} contas; a parte média: {share:.0%}")
    print("conta | pó da Rainha | pó/semana |    % | moedas | fragm. | cristal")
    po_new = coins_new = 0
    for u in there:
        wk = con.execute("SELECT SUM(gain) FROM pet_flow WHERE user_id = ? AND res = 'po' AND day >= date('now', '-7 day')", (u,)).fetchone()[0] or 0
        po = petreunion.queen_po(con, u, share)
        coins = petreunion.COINS[0] + int(petreunion.COINS[1] * share)
        frags = max(1, round(petlair.QUEEN_HELP * share))
        po_new += po
        coins_new += coins
        print(f"{u:5} | {po:12} | {wk:9} | {100 * po / wk if wk else 0:4.1f} | {coins:6} | {frags:6} | {petreunion.CRYSTALS:7}")
    po_all = con.execute("SELECT SUM(gain) FROM pet_flow WHERE res = 'po' AND day >= date('now', '-7 day')").fetchone()[0] or 1
    cr_all = con.execute("SELECT SUM(gain) FROM pet_flow WHERE res = 'cristal' AND day >= date('now', '-7 day')").fetchone()[0] or 1
    cr_new = petreunion.CRYSTALS * len(there)
    print(f"pó: +{po_new} na semana, sobre {po_all} ({100 * po_new / po_all:.1f}%)")
    print(f"cristais: +{cr_new} na semana, sobre {cr_all} ({100 * cr_new / cr_all:.0f}%)")
    print(f"moedas: +{coins_new} na semana")
    before, after = petreunion.egg_odds(), petreunion.egg_odds(petreunion.QUEEN_EGG_FROM)
    print("o ovo da Reunião: " + ", ".join(f"{k} {100 * v:.1f}%" for k, v in before.items())
          + " -> chocado pela Rainha: " + ", ".join(f"{k} {100 * v:.1f}%" for k, v in after.items()))
    print("ovos a mais: 1 (o lendário sorteado); os da Reunião são os mesmos")


if __name__ == "__main__":
    main()
