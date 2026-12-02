"""A luta sem limite e a Reunião dos Filhos (02/12/2026): calibra a regra da multidão (`petdefense.CROWD_EXP`), a vida de
cada irmão (`petreunion.HP`) e mede o prêmio contra a economia.

    uv run python scripts/bichinho_reuniao.py                 # tudo
    uv run python scripts/bichinho_reuniao.py multidao        # o chefão de evento com 1 a 30 bichinhos
    uv run python scripts/bichinho_reuniao.py reuniao         # os três irmãos com 1 a 30 bichinhos
    uv run python scripts/bichinho_reuniao.py economia        # o prêmio contra o que cada conta ganha por semana
    uv run python scripts/bichinho_reuniao.py --banco data/cardline.db --exp .59 --hp 130

O modelo:
- **Os bichinhos** são as três builds de `scripts/arena_balance.py` (tanque, golpe e arcano, em rodízio), no evento (as forças
  igualadas e os itens no `EVENT_LEVEL`, como na luta de verdade), cada um com um elemento que nem vence nem perde do
  chefão. A parte de cada um sai da simulação com ele no primeiro posto (`own`), como cada conta grava a dela.
- **A âncora:** o simulado não sabe quanto os bichinhos de verdade batem. O tempo do chefão de evento com 4 bichinhos é
  ancorado na mediana real (lida do banco só para ler; sem banco, 83 min, a de 02/12/2026), e o mesmo fator vale para
  todo N e para a Reunião. A dispersão também é a real: a chance de terminar é a fração das quedas de verdade que, na
  proporção da mediana, caberia na janela.
- **A Reunião:** o time se divide em três pelo foco (o Automático, em média, um terço em cada) e a luta anda de rodada em
  rodada (100 s): cada grupo bate no irmão dele, com as auras dos vivos, a fúria depois da primeira queda e o último ferido;
  quem fica sem irmão passa para o próximo vivo. Ficam de fora o laço, o humor, o Berrante e os momentos de cada um.
- **A economia** lê `pet_flow` (só para ler): o que entra por semana em cada conta, contra o prêmio de uma Reunião.
"""

from __future__ import annotations

import argparse
import sqlite3
import statistics
import sys
from functools import lru_cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import pet, petdefense as D, petreunion as R  # noqa: E402
from scripts.bichinho_chefao_golpe import BUILDS, fighter  # noqa: E402

PLACE = "vulcao"
NS = (1, 2, 3, 4, 6, 8, 12, 16, 20, 30)
NS_REUNION = (2, 4, 8, 30)
REAL_MEDIAN = 83.0  # minutos: a mediana das quedas do evento sincronizado, medida em 02/12/2026 (20 quedas, umas 4 contas)


def team(n: int, place: str) -> list[dict]:
    return [dict(fighter(BUILDS[i % 3], place, "evento", 75, D.EVENT_LEVEL, i, i == 0), pet=1000 + i, user=1000 + i) for i in range(n)]


@lru_cache(maxsize=None)
def own_points(n: int, place: str, key: str, phase: int, aura: tuple = (), fury: bool = False, golpe: bool = False) -> float:
    """A soma das partes (sem a regra da multidão) de `n` bichinhos batendo juntos no chefão `key` (o de `place`) numa rodada."""
    spec = D.BOSSES[place]
    ev = {"skill": spec["skill"], "key": spec["key"], "phase": phase, "element": spec.get("element"), "synced": True, "fury": fury} | D.boss_strike(spec["key"])
    if golpe:
        ev["arcane"] *= R.GOLPE_K
    base = team(n, place)
    total = 0.0
    for i in range(n):
        order = [base[i]] + base[:i] + base[i + 1:]  # cada um no primeiro posto, como a conta dele grava
        res = D.simulate(PLACE, D.EVENT_LEVEL, order, event=ev, siege=True)
        own = res["own"]
        total += D.event_points(D.boss_felt(spec, phase, {"keys": list(aura)}, own["combo"], own["by"] or None, own["solo"]))
    return total


def real_ratios(path: str | None) -> list[float]:
    """As quedas do evento sincronizado em proporção da mediana (do banco, só lendo); sem banco, a medida de 02/12/2026."""
    if path and Path(path).exists():
        con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
        mins = [(done - (slot * D.BOSS_EVERY + D.BOSS_DELAY)) / 60 for slot, done in
                con.execute("SELECT slot, done FROM pet_bosses WHERE owner IS NULL AND sync_v AND done IS NOT NULL AND slot < ?", (R.BASE,))]
        if len(mins) >= 5:
            med = statistics.median(mins)
            return [m / med for m in mins]
    return [62 / 83, 1.0, 124 / 83, 176 / 83]  # o p25, a mediana, o p75 e o máximo de 02/12/2026


def event_minutes(n: int, exp: float) -> float:
    """Os minutos simulados até o chefão de evento cair com `n` bichinhos (a média das três fases)."""
    per_round = statistics.mean(own_points(n, PLACE, D.BOSSES[PLACE]["key"], ph) for ph in (1, 2, 3)) * (D.CROWD_REF / n) ** exp
    return D.BOSS_HP / per_round * D.LEVEL_TIME / 60


def br(n: float) -> str:
    """O número com o ponto do milhar, como na página."""
    return f"{n:,.0f}".replace(",", ".")


def chance(minutes: float, window: float, ratios: list[float]) -> float:
    return sum(r * minutes <= window for r in ratios) / len(ratios)


def multidao(args, ratios: list[float]) -> float:
    anchor = REAL_MEDIAN / event_minutes(4, args.exp)
    print(f"\n== O chefão de evento sem limite (o expoente {args.exp:g}; a âncora: 4 bichinhos caem em {REAL_MEDIAN:g} min) ==")
    print(" N   pontos/rodada (sem a regra)   com a regra   minutos   chance em 3 h   sem a regra: minutos")
    for n in NS:
        raw = statistics.mean(own_points(n, PLACE, D.BOSSES[PLACE]["key"], ph) for ph in (1, 2, 3))
        m = event_minutes(n, args.exp) * anchor
        flat = event_minutes(n, 0.0) * anchor
        print(f"{n:>2}   {raw:>12.3f}                 {raw * (D.CROWD_REF / n) ** args.exp:>9.3f}   {m:>7.0f}   {chance(m, 180, ratios):>11.0%}     {flat:>7.0f}")
    return anchor


TRIO = ("pedreira", "bosque", "vulcao")  # um de cada papel: o Golem (a onda), o Ent e o Dragão (o Golpe, o mesmo do evento medido)
HP_AT = {1: 1.0, 2: .5, 3: .2}  # a vida (em vezes a cheia) que dá cada fase


@lru_cache(maxsize=None)
def group_points(n: int, k: int, alive: tuple, phases: tuple, busy: tuple, power: bool) -> tuple[float, float]:
    """O que `n` bichinhos batendo no irmão `k` tiram numa rodada (a soma das partes, sem a regra da multidão) e quantas
    vezes o grupo cai. Com `power`, os outros irmãos vivos batem também e sai o combo dos chefões (`petreunion.group_event`);
    sem ele, a luta de antes de 03/12/2026 (só o irmão do grupo bate)."""
    bros = [{"k": j, "slot": j, "place": TRIO[j], "key": D.BOSSES[TRIO[j]]["key"], "element": D.BOSSES[TRIO[j]].get("element"),
             "role": R.ORDER[j], "alive": alive[j], "hp": HP_AT[phases[j]], "hp_max": 1.0} for j in range(3)]
    ev = R.group_event(bros[k], bros, set(busy)) if power else {key: v for key, v in R.event_of(bros[k], bros).items() if key not in ("lag", "mo_shift")}
    base = team(n, TRIO[k])
    total = falls = 0.0
    for i in range(n):
        order = [base[i]] + base[:i] + base[i + 1:]
        res = D.simulate(PLACE, D.EVENT_LEVEL, order, event=ev, siege=True)
        own = res["own"]
        total += D.event_points(R.felt(bros[k], bros, own["combo"], own["by"], own["solo"]))
        falls += res["falls"]
    return total, falls / n


def reunion_minutes(n: int, hp: float, exp: float, anchor: float, window: float = R.STAY / 60, split: bool = True,
                    power: bool = True) -> tuple[float, int, float]:
    """Os minutos (já ancorados) até os três caírem com `n` bichinhos, quantos caíram na janela e as quedas de cada bichinho
    por hora. `split`: o time dividido em três pelo foco (o Automático, em média); sem ele, todos no mesmo (o Escudo, depois
    o Curandeiro, depois o Golpe)."""
    life = [hp] * 3
    groups = [n // 3 + (1 if k < n % 3 else 0) for k in range(3)] if split else [n, 0, 0]
    t, step, rounds, falls = 0.0, D.LEVEL_TIME / 60 * anchor, 0, 0.0
    k_n = (D.CROWD_REF / n) ** exp
    while t < window and any(h > 0 for h in life):
        alive = tuple(h > 0 for h in life)
        size = [0, 0, 0]
        for k, g in enumerate(groups):  # o grupo do irmão caído passa para o próximo vivo
            j = next(j for j in list(range(k, 3)) + list(range(k)) if alive[j])
            size[j] += g
        busy = tuple(k for k in range(3) if size[k])
        phases = tuple(3 if sum(alive) == 1 else D.phase({"hp": max(0.0, life[k]), "hp_max": hp}) for k in range(3))
        for k in busy:
            share, down = group_points(size[k], k, alive, phases, busy, power)
            life[k] -= share * k_n
            falls += down
        rounds += 1
        t += step
    return t, sum(h <= 0 for h in life), falls / n / max(1, rounds) * 3600 / D.LEVEL_TIME


def reuniao(args, ratios: list[float], anchor: float) -> None:
    power = not args.sem_poder
    print(f"\n== A Reunião dos Filhos (a vida de cada irmão {args.hp:g} pontos; o chefão comum tem {D.BOSS_HP:g}; a janela {R.STAY / 3600:g} h; "
          f"{'com o poder de todos e o combo dos chefões' if power else 'antes: só o irmão do grupo bate'}) ==")
    print(" N   dividido em três: minutos   caem   chance   quedas/bichinho/h   |   todos no mesmo foco: minutos   chance")
    for n in NS_REUNION:
        m, _, falls = reunion_minutes(n, args.hp, args.exp, anchor, window=10_000, power=power)  # sem a janela: quanto levaria
        _, fell, _ = reunion_minutes(n, args.hp, args.exp, anchor, power=power)  # na janela: quantos caem
        one, _, _ = reunion_minutes(n, args.hp, args.exp, anchor, window=10_000, split=False, power=power)
        print(f"{n:>2}   {m:>18.0f}         {fell}/3   {chance(m, R.STAY / 60, ratios):>5.0%}   {falls:>12.1f}        |   {one:>23.0f}   {chance(one, R.STAY / 60, ratios):>6.0%}")


def economia(args) -> None:
    print("\n== O prêmio contra a economia (pet_flow, os últimos 14 dias, só lendo) ==")
    if not args.banco or not Path(args.banco).exists():
        print("sem banco: passe --banco data/cardline.db")
        return
    con = sqlite3.connect(f"file:{args.banco}?mode=ro", uri=True)
    days = [r[0] for r in con.execute("SELECT DISTINCT day FROM pet_flow ORDER BY day DESC LIMIT 14")]
    weeks = max(1.0, len(days) / 7)
    rows = con.execute(f"SELECT user_id, res, SUM(gain) FROM pet_flow WHERE day IN ({','.join('?' * len(days))}) GROUP BY user_id, res", days).fetchall()
    per: dict = {}
    for uid, res, gain in rows:
        per.setdefault(uid, {})[res] = gain / weeks
    share = 1 / 4  # a parte de quem bate junto com outras três contas
    coins = 3 * (R.COINS[0] + R.COINS[1] * share)
    po = 3 * (R.PO[0] + R.PO[1] * share)
    items = con.execute("SELECT SUM(gain) FROM pet_flow WHERE res = 'itens' AND src = 'chefao'").fetchone()[0] or 0
    scrap_c = con.execute("SELECT SUM(gain) FROM pet_flow WHERE res = 'moedas' AND src = 'desmanche:chefao'").fetchone()[0] or 0
    scrap_p = con.execute("SELECT SUM(gain) FROM pet_flow WHERE res = 'po' AND src = 'desmanche:chefao'").fetchone()[0] or 0
    item_c, item_p = (scrap_c / items, scrap_p / items) if items else (0, 0)
    print(f"Uma Reunião inteira, por conta (a parte de 1/4 em cada irmão): {br(coins)} moedas, {br(po)} de pó, 3 itens "
          f"(desmontados, uns {br(3 * item_c)} moedas e {br(3 * item_p)} de pó), 1 ovo raro ou melhor e {R.CRYSTALS} cristal")
    print("conta   moedas/semana   pó/semana   cristal/semana   a Reunião em moedas   em pó   em cristal")
    tot = {"moedas": 0.0, "po": 0.0, "cristal": 0.0}
    for uid, g in sorted(per.items()):
        for k in tot:
            tot[k] += g.get(k, 0.0)
        c, p_, cr = g.get("moedas", 0.0), g.get("po", 0.0), g.get("cristal", 0.0)
        print(f"{uid:>5}   {br(c):>13}   {br(p_):>9}   {cr:>14.1f}   {(coins + 3 * item_c) / c if c else 0:>18.1%}   {(po + 3 * item_p) / p_ if p_ else 0:>5.0%}   "
              f"{'+' + str(R.CRYSTALS) if cr == 0 else f'{R.CRYSTALS / cr:.0%}':>10}")
    n = len(per) or 1
    print(f"todas as contas: o cristal entra {tot['cristal']:.1f} por semana; com {n} contas nos três, +{n * R.CRYSTALS} ({n * R.CRYSTALS / tot['cristal'] if tot['cristal'] else 0:.0%})")
    print(f"o ovo: {', '.join(f'{k} {v:.1%}' for k, v in R.egg_odds().items())}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("partes", nargs="*", default=["multidao", "reuniao", "economia"])
    ap.add_argument("--banco", default="data/cardline.db")
    ap.add_argument("--exp", type=float, default=D.CROWD_EXP)
    ap.add_argument("--hp", type=float, default=R.HP)
    ap.add_argument("--sem-poder", action="store_true", help="a Reunião de antes de 03/12/2026: só o irmão do grupo bate, sem o combo dos chefões")
    args = ap.parse_args()
    ratios = real_ratios(args.banco)
    print(f"as quedas reais em proporção da mediana: {len(ratios)} ({', '.join(f'{r:.2f}' for r in sorted(ratios)[:3])}...)")
    anchor = multidao(args, ratios) if "multidao" in args.partes or "reuniao" in args.partes else 1.0
    if "reuniao" in args.partes:
        reuniao(args, ratios, anchor)
    if "economia" in args.partes:
        economia(args)


if __name__ == "__main__":
    main()
