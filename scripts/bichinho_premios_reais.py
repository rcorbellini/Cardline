"""Os prêmios dos chefões como o jogo de verdade os paga: lê as arcas (`pet_chests`) dos últimos dias e mede o que um
prêmio novo daria com as mesmas lutas (a mesma parte do dano, o mesmo grau, o mesmo recorde). Nasceu na revisão dos PRs de
20/12/2026 (#10, #18, #20 e #21): a régua da economia da esteira joga uma conta de referência que chama o covil uma vez
por dia e quase nunca bate num chefão de evento, e o jogo de verdade é outro (o covil é a maior torneira do pó).

- **covil:** quantos chamados sobem um grau novo, quantos repetem e quantos são de quem ajudou; a parte do dano de quem
  chama (quantos com quase nada); e o pó, as moedas e as chances da pedra, da relíquia e do ovo de quem chama, pela regra
  da main, do #10 (metade fixa e metade pela parte), do #18 (25% no grau novo, 12,5% no repetido, a semana inteira mais
  25%) e dos dois juntos.
- **evento:** quantas contas batem em cada chefão de evento e quantos caem; as moedas da main (60 + 240 × a parte) e as do
  #20 (duas horas da defesa no recorde da conta no lugar, metade fixa), e o que a Hora dos Chefes (#21) somaria com o #20,
  com os doze chefões numa noite.

Só lê o banco (`mode=ro`).

    uv run python scripts/bichinho_premios_reais.py --banco data/cardline.db --dias 7
"""
from __future__ import annotations

import argparse
import collections
import json
import sqlite3
import time

# a régua do #20 (petdefense.event_prize): LEVEL_TIME e COIN_TOP da defesa
LEVEL_TIME, COIN_TOP = 100.0, 10 ** 9


def defense_hour(worth: int) -> int:
    return round(3600 / LEVEL_TIME) * (1 + min(max(0, worth), COIN_TOP) // 10)


def cut(share: float) -> float:
    return .5 + .5 * min(1.0, max(0.0, share))


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    a.add_argument("--banco", default="data/cardline.db")
    a.add_argument("--dias", type=float, default=7)
    args = a.parse_args()
    con = sqlite3.connect(f"file:{args.banco}?mode=ro", uri=True)
    try:
        from cardline import petdefense
        global LEVEL_TIME, COIN_TOP
        LEVEL_TIME, COIN_TOP = petdefense.LEVEL_TIME, petdefense.COIN_TOP
        starts = {p: r.get("start", 0) for p, r in petdefense.REGIONS.items()}
    except Exception:  # noqa: BLE001 - sem o pacote, a conta de 100 s por nível
        starts = {}
    since = time.time() - args.dias * 86400
    days = args.dias

    # --- o covil ---
    kinds: collections.Counter = collections.Counter()
    po = collections.Counter()
    cuts = []
    week_rel = collections.Counter()
    for (raw,) in con.execute("SELECT data FROM pet_chests WHERE kind = 'covil' AND at > ?", (since,)):
        d = json.loads(raw)
        if d.get("helper"):
            kinds["quem ajudou"] += 1
            continue
        new = bool(d.get("part"))
        kinds["grau novo" if new else "repetido"] += 1
        p = (d.get("mats") or {}).get("po", 0)
        k = cut(d.get("share") or 0.0)
        cuts.append(k)
        base = .2 if new else 1.0  # a parte de hoje
        full = p / base  # o prêmio inteiro (a régua)
        po["main"] += p
        po["#10"] += full * base * k
        po["#18"] += full * (.25 if new else .125)
        po["#10+#18"] += full * (.25 if new else .125) * k
        if new:  # a chance da semana (pedra, relíquia e ovo) no grau novo
            week_rel["main"] += .2
            week_rel["#10"] += .2 * k
            week_rel["#18"] += 1.25
            week_rel["#10+#18 (se a parte do dano também cortar a semana)"] += 1.25 * k
    callers = kinds["grau novo"] + kinds["repetido"]
    print(f"## O covil, {days:g} dias\n")
    print("chamados:", dict(kinds))
    if callers:
        low = sum(1 for k in cuts if k < .525)
        print(f"quem chama com menos de 5% do dano: {low} de {callers} ({low / callers:.0%}); a parte média do prêmio pelo #10: {sum(cuts) / callers:.0%}")
        print("\no pó de quem chama, por dia:")
        for k, v in po.items():
            print(f"  {k:<10} {v / days:>10.0f}  ({v / max(1, po['main']):.0%} da main)")
        print("\nas chances da semana (pedra, relíquia, ovo) no grau novo, vezes a de hoje (o peso somado):")
        for k, v in week_rel.items():
            print(f"  {k:<58} {v / max(1e-9, week_rel['main']):>5.1f}×")

    # --- o chefão de evento ---
    best = {(u, p): b for u, p, b in con.execute("SELECT user_id, place, best FROM pet_defense")}
    main_coins = new_coins = n = 0
    xp_main = xp_new = 0
    per_boss: collections.Counter = collections.Counter()
    for uid, place, raw in con.execute("SELECT user_id, place, data FROM pet_chests WHERE kind = 'chefao' AND at > ?", (since,)):
        d = json.loads(raw)
        share = d.get("share") or 0.0
        worth = best.get((uid, place), 0) + starts.get(place, 0)
        k = cut(share)
        main_coins += 60 + round(240 * share)
        new_coins += max(60 + round(240 * share), round(2 * defense_hour(worth) * k))
        xp_main += 60
        xp_new += max(60, round(120 * k))
        n += 1
        per_boss[d.get("boss")] += 1
    print(f"\n## O chefão de evento, {days:g} dias\n")
    print(f"arcas: {n} ({n / days:.1f} por dia)")
    if n:
        print(f"moedas por arca: main {main_coins / n:.0f} → #20 {new_coins / n:.0f}; por dia (todas as contas): {main_coins / days:.0f} → {new_coins / days:.0f}")
        print(f"experiência por arca: main {xp_main / n:.0f} → #20 {xp_new / n:.0f}")
        avg = new_coins / n
        print(f"a Hora dos Chefes (#21) com o #20: uma conta que bate nos 12 leva ~{12 * avg:.0f} moedas só das arcas dos chefões "
              f"(main: ~{12 * main_coins / n:.0f}), fora o baú da Hora")
    flows = con.execute("SELECT 1 FROM sqlite_master WHERE name = 'pet_flows'").fetchone()
    if flows:
        print("\n(o fluxo por fonte está em scripts/bichinho_painel.py --parte economia)")


if __name__ == "__main__":
    main()
