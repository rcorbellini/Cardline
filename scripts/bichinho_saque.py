"""O saque no muro: o que a defesa rende quando o bichinho para de subir (a sugestão #17 da caixa,
docs/bichinho-sugestoes/17-muro.md).

    uv run python scripts/bichinho_saque.py                  # os bichinhos ativos de hoje, e as regras lado a lado
    uv run python scripts/bichinho_saque.py --volta 6        # o chefão que volta a cada 6 recompensas do muro

Duas partes:
1. **Quem está no muro:** cada bichinho ativo num lugar de defesa, o nível de agora, o recorde, se o time segura o muro
   (`petdefense.holding`), se o muro caiu num nível de chefão (de dez em dez), o teto do item (`petgear.cap`) e o nível em
   que o saque nasce (o recorde mais o começo da fronteira, até o teto).
2. **O dia no muro em cada regra:** os itens, os épicos e lendários, o pó se tudo for desmontado e a experiência, por dia,
   sorteados com o `petgear.make` de verdade:
   - **hoje:** a cada `FARM_EVERY` rodadas, moedas e `FARM_GEAR_CAP` de chance de um item sem a sorte do chefão;
   - **o chefão volta:** a cada `--volta` recompensas do muro, o último chefão vencido (o de dez em dez abaixo do recorde)
     volta e dá o prêmio de chefão: o item com a sorte dele e a experiência de um nível (sem o açaí, a cápsula, a pedra e o
     néctar, que ficam só na subida). As moedas do muro ficam como estão;
   - **a subida** (a referência): o que o mesmo dia daria subindo, um chefão a cada dez níveis.

Abre o banco só para ler (`mode=ro`). O bichinho aparece pelo número, nunca pelo nome do dono. O modelo: o bichinho
acordado o dia inteiro, sozinho; o sono e o chefão de evento (que param as levas) ficam de fora, então os números são o
teto do dia.
"""

from __future__ import annotations

import argparse
import json
import random
import sqlite3
import time
from collections import Counter

from cardline import pet, petdefense, petgear

DAY = 86400.0


def roll(level: int, luck: int, top: int, favor: str | None, n: int, seed: int) -> dict:
    """`n` itens sorteados: a raridade, o pó do desmanche e o tipo."""
    rng = random.Random(seed)
    rar: Counter = Counter()
    po = 0
    for _ in range(n):
        item = petgear.make(rng, level, luck, None, top, favor)
        rar[item["rarity"]] += 1
        po += petgear.scrap_po(item)
    return {"rar": rar, "po": po / n}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--banco", default="data/cardline.db")
    ap.add_argument("--volta", type=int, default=8, help="o chefão volta a cada tantas recompensas do muro (cada uma é FARM_EVERY rodadas)")
    ap.add_argument("--amostra", type=int, default=20000)
    a = ap.parse_args()
    con = sqlite3.connect(f"file:{a.banco}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()

    rounds_day = DAY / petdefense.LEVEL_TIME
    farms_day = rounds_day / petdefense.FARM_EVERY
    print(f"== As regras de hoje: uma rodada a cada {petdefense.LEVEL_TIME:.0f} s ({rounds_day:.0f} por dia); no muro, uma recompensa a cada "
          f"{petdefense.FARM_EVERY} rodadas ({petdefense.FARM_EVERY * petdefense.LEVEL_TIME / 60:.0f} min, {farms_day:.1f} por dia), "
          f"com {petdefense.FARM_GEAR_CAP:.0%} de item\n")

    print("== 1. Quem está no muro")
    print(f"{'bichinho':>8} {'nível':>5} {'lugar':<9} {'muro':>5} {'recorde':>7} {'segura':>6} {'chefão':>6} {'teto':>5} {'saque':>5}")
    rows = []
    for r in con.execute("SELECT p.id, p.user_id, p.state, d.place, d.level, d.best, d.state AS dstate FROM pets p"
                         " JOIN pet_defense d ON d.user_id = p.user_id AND d.since IS NOT NULL"
                         " WHERE p.retired_at IS NULL AND p.place = d.place ORDER BY d.level DESC"):
        st = json.loads(r["state"])
        if st.get("dead"):
            continue
        lv = pet.level_of(st.get("xp", 0))
        top = petgear.cap(lv, now)
        hold = json.loads(r["dstate"]).get("fail", [None])[0] == r["level"]
        start = petdefense.REGIONS.get(r["place"], {}).get("start", 0)
        loot = min(r["best"] + start, top) if top else r["best"] + start
        boss = r["level"] % 10 == 0
        rows.append({"pet": r["id"], "lv": lv, "place": r["place"], "level": r["level"], "best": r["best"], "hold": hold, "top": top, "loot": loot,
                     "last_boss": (r["best"] // 10) * 10 + start})
        print(f"{'#' + str(r['id']):>8} {lv:>5} {r['place']:<9} {r['level']:>5} {r['best']:>7} {'sim' if hold else 'não':>6} {'sim' if boss else '':>6} "
              f"{top or 0:>5} {loot:>5}")

    print(f"\n== 2. O dia no muro (um bichinho, um lugar, acordado o dia todo; o chefão volta a cada {a.volta} recompensas)")
    level, top = 1199, 1992  # um muro de verdade (o mais alto segurando, hoje), para a raridade e o pó
    plain = roll(level, 0, top, None, a.amostra, 1)
    lucky = roll(level, 1, top, None, a.amostra, 2)
    top_r = ("epico", "lendario")
    plain_ep = sum(plain["rar"][k] for k in top_r) / a.amostra
    lucky_ep = sum(lucky["rar"][k] for k in top_r) / a.amostra
    rules = {
        "hoje": (farms_day * petdefense.FARM_GEAR_CAP, plain_ep, plain["po"], 0.0),
        "o chefão volta": (farms_day / a.volta, lucky_ep, lucky["po"], farms_day / a.volta * pet.XP["defesa"]),
        "hoje + o chefão volta": (farms_day * petdefense.FARM_GEAR_CAP + farms_day / a.volta,
                                   None, None, farms_day / a.volta * pet.XP["defesa"]),
        "a subida (referência)": (rounds_day / 10, lucky_ep, lucky["po"], rounds_day * pet.XP["defesa"]),
    }
    print(f"{'regra':<24} {'itens/dia':>9} {'épico+/dia':>10} {'pó/dia':>7} {'xp/dia':>7}")
    for name, (n, ep, po, xp) in rules.items():
        if ep is None:  # a soma das duas fontes
            n1, n2 = farms_day * petdefense.FARM_GEAR_CAP, farms_day / a.volta
            epd, pod = n1 * plain_ep + n2 * lucky_ep, n1 * plain["po"] + n2 * lucky["po"]
        else:
            epd, pod = n * ep, n * po
        print(f"{name:<24} {n:>9.1f} {epd:>10.2f} {pod:>7.0f} {xp:>7.0f}")
    print(f"\n  a raridade do item: sem a sorte do chefão, épico+ {plain_ep:.1%}; com ela, {lucky_ep:.1%}")
    print(f"  a experiência de subir um nível do bichinho: no 44, {_xp_step(44)}; no 166, {_xp_step(166)}; no 228, {_xp_step(228)}")


def _xp_step(lv: int) -> int:
    lo, hi = 0, 10 ** 8
    while lo < hi:
        m = (lo + hi) // 2
        if pet.level_of(m) >= lv + 1:
            hi = m
        else:
            lo = m + 1
    a = lo
    lo, hi = 0, 10 ** 8
    while lo < hi:
        m = (lo + hi) // 2
        if pet.level_of(m) >= lv:
            hi = m
        else:
            lo = m + 1
    return a - lo


if __name__ == "__main__":
    main()
