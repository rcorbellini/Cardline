"""Os prêmios dos chefões contra o que cada conta ganha (09/12/2026, o pedido do dono: "no evento dos 3 chefes achei pouca
miscelânea que caiu, podia trazer mais comidas raras, pó caiu pouco, remédio nem caiu", e quem ajuda no covil "ganha
algo?"; e a Rainha, "condizente com tempo esperado pra derrotar/dificuldade vs os recursos totais").

    uv run python scripts/bichinho_premios_chefoes.py                  # data/cardline.db, as três partes
    uv run python scripts/bichinho_premios_chefoes.py --so reuniao     # ou ajuda, ou rainha

- **reuniao:** o último baú da Reunião de cada conta (o pó, as moedas, a comida rara e o remédio) contra a renda do dia dela
  (`pet_flow`, os últimos 7 dias), e as opções: o pó pelo grau equivalente ao recorde da defesa (`--po-k`), a comida rara de
  cada irmão que cai (a de um chamado do covil no mesmo grau) e o remédio.
- **ajuda:** os baús de quem ajudou no covil desde `--desde`: os fragmentos, se a conta tem a relíquia deles (sem ela, os
  fragmentos só se guardam), e o pó que a opção dá (`po(grau) × (PISO + K × parte)`), contra o pó da semana da conta.
- **rainha:** de cada conta, as relíquias na 5ª estrela, os fragmentos que faltam e as semanas no ritmo de agora; e o prêmio
  dela contra um chamado do covil no melhor grau. O tempo da luta é da `scripts/bichinho_chefoes_arena.py --so rainha`.

Modelo e limites: a renda é a média dos últimos 7 dias (`pet_flow` só tem moedas, pó e cristal; a comida e o remédio não
têm fluxo guardado, então entram pelo estoque); os fragmentos que entram vêm dos baús (o caminho deles); a conta de quem
ajuda supõe o mesmo número de ajudas. Abre o banco só para ler (`mode=ro`). As contas aparecem pelo número.
"""

from __future__ import annotations

import argparse
import collections
import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import pet  # noqa: E402,F401  (o pet carrega os módulos na ordem certa)
from cardline import petgear, petlair, petreunion  # noqa: E402


def tier_of(level: int) -> int:
    """O grau do covil que equivale a um nível de defesa (o mesmo `petlair.level` ao contrário), no mínimo o I."""
    return max(1, 1 + (level - petlair.FIRST) // petlair.STEP)


def per_day(con: sqlite3.Connection, res: str, days: int) -> dict[int, float]:
    out: dict[int, float] = collections.defaultdict(float)
    for r in con.execute("SELECT user_id, SUM(gain) g FROM pet_flow WHERE res = ? AND day >= date('now', ?) GROUP BY user_id",
                         (res, f"-{days} days")):
        out[r["user_id"]] = r["g"] / days
    return out


def bests(con: sqlite3.Connection) -> dict[int, int]:
    return {r[0]: r[1] or 0 for r in con.execute("SELECT user_id, MAX(best) FROM pet_defense GROUP BY user_id")}


def reunion(con: sqlite3.Connection, days: int, po_k: float) -> None:
    po_day, coin_day, best = per_day(con, "po", days), per_day(con, "moedas", days), bests(con)
    last = {}
    for r in con.execute("SELECT user_id, at, data FROM pet_chests WHERE kind = 'reuniao' ORDER BY at"):
        last[r["user_id"]] = json.loads(r["data"])
    print("## A Reunião: o último baú de cada conta contra a renda do dia\n")
    print("conta | pó do baú  pó/dia  (dias) | moedas do baú  moedas/dia  (dias) | rara remédio | pó na opção (dias) | rara na opção")
    for u, d in sorted(last.items()):
        po, coins = (d.get("mats") or {}).get("po", 0), d.get("coins", 0)
        rare = sum(v for k, v in (d.get("items") or {}).items() if k in petreunion.pet.RARE_OF.values())
        med = sum(v for k, v in (d.get("items") or {}).items() if k in petreunion.pet.MEDS)
        g = tier_of(best.get(u, 0))
        new_po = sum(max(petreunion.PO[0] + int(petreunion.PO[1] * b["share"]), round(petlair.po(g) * (po_k + b["share"])))
                     for b in d.get("bros", []) if b.get("fell"))
        new_rare = sum(petlair.rare_food(g) for b in d.get("bros", []) if b.get("fell"))
        pd, cd = po_day.get(u, 0), coin_day.get(u, 0)
        print(f"{u:>5} | {po:>10}  {pd:>6.0f}  ({po / pd if pd else 0:>4.1f}) | {coins:>13}  {cd:>10.0f}  ({coins / cd if cd else 0:>4.2f}) |"
              f" {rare:>4} {med:>7} | {new_po:>8} ({new_po / pd if pd else 0:>4.1f}) | {new_rare:>4} (grau {g})")
    print(f"\n(a opção do pó: por irmão que cai, o maior entre o de hoje e `petlair.po(grau do recorde) × ({po_k} + a parte)`;"
          " a rara: a de um chamado do covil no mesmo grau, do elemento de cada irmão)\n")
    print("o estoque de comida rara e de remédio de cada conta (as raras são o que o covil come):")
    for r in con.execute(f"SELECT user_id, state FROM pets WHERE {pet.LIVE} ORDER BY user_id"):
        it = json.loads(r["state"]).get("items", {})
        rare = sum(it.get(k, 0) for k in pet.RARE_OF.values())
        med = sum(it.get(k, 0) for k in pet.MEDS)
        print(f"  {r['user_id']:>4}: {rare:>5} raras, {med:>3} remédios")


def helpers(con: sqlite3.Connection, since: str, floor: float, k: float) -> None:
    po_day = per_day(con, "po", 7)
    owned = collections.defaultdict(set)
    for r in con.execute("SELECT user_id, effect FROM pet_gear WHERE kind = ?", (petgear.RELIC,)):
        owned[r["user_id"]].add(r["effect"])
    rows = collections.defaultdict(lambda: {"n": 0, "share": 0.0, "frags": 0, "useless": 0, "po": 0.0})
    for r in con.execute("SELECT user_id, at, data FROM pet_chests WHERE kind = 'covil' AND at >= strftime('%s', ?)", (since,)):
        d = json.loads(r["data"])
        if not d.get("helper") or d.get("queen"):
            continue
        x = rows[r["user_id"]]
        f = sum(v for kk, v in (d.get("mats") or {}).items() if kk.startswith("frag:"))
        x["n"] += 1
        x["share"] += d.get("share", 0)
        x["frags"] += f
        x["useless"] += f if d.get("boss") not in owned[r["user_id"]] else 0
        if f:  # o mesmo portão dos fragmentos: o grau novo, ou os primeiros chamados do dia de quem chamou
            x["po"] += petlair.po(d.get("grade") or 1) * (floor + k * d.get("share", 0))
    print(f"## Quem ajuda no covil, desde {since}\n")
    print("conta | ajudas  parte média | fragmentos  sem a relíquia | pó na opção  pó/semana da conta  (+%)")
    weeks = max(1.0, (con.execute("SELECT julianday('now') - julianday(?)", (since,)).fetchone()[0]) / 7)
    for u, x in sorted(rows.items(), key=lambda kv: -kv[1]["n"]):
        wk = po_day.get(u, 0) * 7
        add = x["po"] / weeks
        print(f"{u:>5} | {x['n']:>6}  {x['share'] / x['n']:>11.2f} | {x['frags']:>10}  {x['useless']:>13} | {add:>11.0f}  {wk:>18.0f}"
              f"  ({100 * add / wk if wk else 0:>4.0f}%)")
    total = sum(x["po"] for x in rows.values()) / weeks
    entra = sum(po_day.values()) * 7
    print(f"\no pó a mais por semana, em todas as contas: {total:.0f} ({100 * total / entra:.1f}% do pó que entra; piso {floor}, k {k})")


def queen(con: sqlite3.Connection, since: str) -> None:
    frag_in = collections.defaultdict(collections.Counter)
    for r in con.execute("SELECT user_id, data FROM pet_chests WHERE at >= strftime('%s', ?)", (since,)):
        for kk, v in (json.loads(r["data"]).get("mats") or {}).items():
            if kk.startswith("frag:") and kk != "frag:rainha":
                frag_in[r["user_id"]][kk] += v
    weeks = max(1.0, (con.execute("SELECT julianday('now') - julianday(?)", (since,)).fetchone()[0]) / 7)
    stock = collections.defaultdict(dict)
    for r in con.execute("SELECT user_id, key, n FROM pet_mats WHERE key LIKE 'frag:%'"):
        stock[r["user_id"]][r["key"]] = r["n"]
    lair = {r[0]: r[1] for r in con.execute("SELECT user_id, MAX(best) FROM pet_lairs GROUP BY user_id")}
    print("## A Rainha das Doze: o caminho até ela\n")
    print("conta | relíquias  na 5ª | fragmentos que faltam  guardados  entram/semana | semanas | um chamado no melhor grau: pó")
    for u in sorted(set(stock) | set(frag_in)):
        stars = {}
        for r in con.execute("SELECT * FROM pet_gear WHERE user_id = ? AND kind = ?", (u, petgear.RELIC)):
            if r["effect"] in petgear.SET_BOSS:
                stars[r["effect"]] = max(stars.get(r["effect"], 0), petgear.refine_of(r))
        need = sum(petgear.STAR_FRAG * s for e in petgear.SET_BOSS for s in range(max(1, stars.get(e, 0)), petgear.STARS_MAX))
        have = sum(v for kk, v in stock[u].items() if kk != "frag:rainha")
        wk = sum(frag_in[u].values()) / weeks
        left = max(0, need - have)
        print(f"{u:>5} | {len(stars):>9}  {sum(s >= petgear.STARS_MAX for s in stars.values()):>4} | {need:>21}  {have:>9}  {wk:>13.0f} |"
              f" {left / wk if wk else float('inf'):>7.1f} | {petlair.po(lair[u]) if u in lair else 0:>6}")
    print(f"\no prêmio de quem chama: o pó de {petlair.QUEEN_PO_CALLS} chamados no melhor grau (no mínimo {petlair.QUEEN_PO}), {petlair.QUEEN_CRYSTALS} cristais, {petlair.QUEEN_FRAGS} fragmentos dela"
          f" (a 5ª estrela da relíquia dela pede {sum(petgear.STAR_FRAG * s for s in range(1, petgear.STARS_MAX))}), um lendário no teto,"
          f" {petlair.QUEEN_RELIC:.0%} da relíquia lendária, a pedra e o ovo lendário; o custo: as doze relíquias na 5ª estrela (somem,"
          f" a vestida também) e {petlair.QUEEN_ENERGY} de energia")
    print(f"quem ajuda: {petlair.QUEEN_HELP} × a parte em fragmentos dela, o pó (`petlair.help_po`) e {petlair.QUEEN_HELP_RELIC:.0%} da relíquia lendária;"
          f" a relíquia de quem chama vem garantida na {petlair.QUEEN_PITY}ª vitória sem ela")
    cr = con.execute("SELECT SUM(gain) FROM pet_flow WHERE res = 'cristal' AND day >= date('now', '-7 days')").fetchone()[0] or 0
    print(f"os cristais que entraram nos últimos 7 dias, em todas as contas: {cr}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("db", nargs="?", default="data/cardline.db")
    ap.add_argument("--so", choices=("reuniao", "ajuda", "rainha"))
    ap.add_argument("--dias", type=int, default=7)
    ap.add_argument("--desde", default="2026-12-02")
    ap.add_argument("--po-k", type=float, default=.5, help="a base do pó da Reunião, em chamados do covil por irmão")
    ap.add_argument("--piso", type=float, default=.1, help="o pó de quem ajuda sem dano, em chamados do covil")
    ap.add_argument("--k", type=float, default=.4, help="o pó de quem ajuda pela parte, em chamados do covil")
    a = ap.parse_args()
    con = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    if a.so in (None, "reuniao"):
        reunion(con, a.dias, a.po_k)
        print()
    if a.so in (None, "ajuda"):
        helpers(con, a.desde, a.piso, a.k)
        print()
    if a.so in (None, "rainha"):
        queen(con, a.desde)


if __name__ == "__main__":
    main()
