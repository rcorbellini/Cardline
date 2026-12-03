"""O golpe que tira vida dos chefões (docs/bichinho-chefoes-golpe.md): o quanto cada build perde, quantas vezes cai e onde
fica a beira do covil, com e sem o golpe, sem abrir o banco.

    uv run python scripts/bichinho_chefao_golpe.py                 # o evento e o covil, as três builds
    uv run python scripts/bichinho_chefao_golpe.py --equip 900     # o nível dos itens (épicos) das builds do covil
    uv run python scripts/bichinho_chefao_golpe.py --one 30 --area 9   # outros pesos para o golpe (calibrar)

As builds são as de `scripts/arena_balance.py` (`BUILD_KITS`, nível `--nivel`), cada uma com um elemento que nem vence
nem perde para o do chefão (a roda fica de fora: ela pesa igual nas três). Duas lutas:

- **O evento** (as forças igualadas, `EVENT_STATS`, itens no `EVENT_LEVEL`): os pontos de uma rodada de cada build
  sozinha e de cada uma no trio (tanque, golpe e arcano juntos), antes e depois, e as quedas na rodada.
- **O covil** (as forças de verdade, itens `--equip` épicos): a beira de cada build sozinha (o grau mais alto que cai
  dentro da hora), antes e depois, e as quedas por rodada nela. A beira é a régua do muro dos chefões: um grau são 50
  níveis de defesa.

O modelo: a fase 1, sem as mecânicas da semana, sem o laço, a rede no meio (`mood` .5) e sem amigos de fora no covil.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import pet, petdefense as D, petlair  # noqa: E402
from scripts.arena_balance import BUILD_KITS, NOW, make  # noqa: E402

TRAINING = {"tanque": "tanque", "golpe": "forte", "arcano": "sabio"}
BUILDS = ("tanque", "golpe", "arcano")


def neutral(el: str | None, k: int = 0) -> str:
    """Um elemento que nem vence nem perde para o do chefão (o `k`-ésimo deles, para o trio ter elementos diferentes)."""
    ok = [e for e in pet.WHEEL if e != el and pet.edge(e, el) == 0 and pet.edge(el, e) == 0] if el in pet.WHEEL else list(pet.WHEEL)
    return ok[k % len(ok)]


def fighter(build: str, place: str, ctx: str, level: int, equip: int, k: int = 0, owner: bool = True) -> dict:
    el = neutral(D.BOSSES[place].get("element"), k)
    row, state, gear = make(11 + BUILDS.index(build), element=el, level=level, build=TRAINING[build], gear=(equip, "epico"), **BUILD_KITS[build])
    f = D.fighter(row, state, gear, NOW, owner, place, ctx)
    return f


def event(place: str, strike: bool, level: int | None) -> dict:
    spec = D.BOSSES[place]
    ev = {"skill": spec["skill"], "key": spec["key"], "phase": 1, "element": spec.get("element")}
    return ev | (D.boss_strike(spec["key"], level) if strike and hasattr(D, "boss_strike") else {})  # (sem ele: o código de antes)


def felt(place: str, combo_by: dict, combo: float, solo: float) -> float:
    el = D.BOSSES[place].get("element")
    weak = sum(v * D.weakness(el, key) for key, v in combo_by.items()) if combo_by else combo
    return weak + solo * D.SOLO_K


def team_round(place: str, team: list[dict], strike: bool, level: int | None, sim_level: int) -> tuple[float, int]:
    """O que o time inteiro tira do chefão numa rodada, e as quedas."""
    res = D.simulate(place, sim_level, team, event=event(place, strike, level), siege=True)
    return felt(place, res["combo_by"], res["combo_dmg"], res["solo_dmg"]), res.get("falls", 0)


def edge_tier(place: str, f: dict) -> int:
    """A beira de antes (sem o golpe): o grau mais alto que cai sozinho dentro da hora."""
    dmg = team_round(place, [f], False, None, 1)[0]
    cap, t = petlair.STAY / D.LEVEL_TIME, 0
    while dmg > 0 and petlair.tier_hp(place, t + 1) / dmg <= cap and t < 200:
        t += 1
    return t


COMPS = {"tanque+golpe+arcano": ("tanque", "golpe", "arcano"), "golpe+golpe+arcano": ("golpe", "golpe", "arcano"),
         "arcano+arcano+golpe": ("arcano", "arcano", "golpe")}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--nivel", type=int, default=75)
    ap.add_argument("--equip", default="300,450,600,750,900,1050", help="os níveis dos itens (épicos) do covil: a média deles anda pela beira")
    ap.add_argument("--one", type=float, help="BOSS_ONE")
    ap.add_argument("--area", type=float, help="BOSS_AREA")
    ap.add_argument("--mordida", type=float, help="EVENT_BITE")
    ap.add_argument("--so", choices=("evento", "covil"))
    ap.add_argument("--chefao", help="só estes lugares, separados por vírgula (praia,vulcao)")
    ap.add_argument("--ajuste", action="append", default=[], metavar='CHAVE=JSON',
                    help='troca o BOSS_TUNE de um chefão: --ajuste \'kraken={"ink": [.75, 4], "push": 1.5, "drag": [5, 2]}\' ({} tira)')
    a = ap.parse_args()
    for aj in a.ajuste:
        key, _, val = aj.partition("=")
        D.BOSS_TUNE[key] = json.loads(val)
    if a.chefao:
        keep = a.chefao.split(",")
        for place in [p for p in D.BOSSES if p not in keep]:
            D.BOSSES.pop(place)
    for arg, name in ((a.one, "BOSS_ONE"), (a.area, "BOSS_AREA"), (a.mordida, "EVENT_BITE")):
        if arg is not None:
            setattr(D, name, arg)
    if hasattr(D, "BOSS_ONE"):
        print(f"o golpe: {D.BOSS_ONE:g} mordidas no alvo (+{D.BOSS_SPRAY:.0%} nos outros) ou {D.BOSS_AREA:g} em todos; fora {D.QUEEN_DOWN:g} s;"
              f" a mordida do evento {D.EVENT_BITE:g}\n")

    if a.so != "covil":
        print("O evento (forças igualadas): o que fica do dano de antes (as quedas na rodada)")
        head = f"{'chefão':<20} {'golpe':<5} " + " ".join(f"{'só ' + b:>11}" for b in BUILDS) + " " + " ".join(f"{k:>19}" for k in COMPS) + "  melhor trio (depois)"
        print(head + "\n" + "-" * len(head))
        tot = {k: [0.0, 0.0] for k in [*BUILDS, *COMPS]}
        wins = dict.fromkeys(COMPS, 0)
        wins_before = dict.fromkeys(COMPS, 0)
        for place, spec in D.BOSSES.items():
            cells, after_c, before_c = [], {}, {}
            for b in BUILDS:
                f = fighter(b, place, "evento", a.nivel, 30)
                (before, _), (after, falls) = team_round(place, [f], False, None, D.EVENT_LEVEL), team_round(place, [f], True, None, D.EVENT_LEVEL)
                tot[b][0] += before
                tot[b][1] += after
                cells.append(f"{after / before:>7.0%} {falls:>2}x")
            for name, comp in COMPS.items():
                team = [fighter(b, place, "evento", a.nivel, 30, k, k == 0) for k, b in enumerate(comp)]
                (before, _), (after, falls) = team_round(place, team, False, None, D.EVENT_LEVEL), team_round(place, team, True, None, D.EVENT_LEVEL)
                tot[name][0] += before
                tot[name][1] += after
                after_c[name], before_c[name] = after, before
                cells.append(f"{after / before:>15.0%} {falls:>2}x")
            best = max(after_c, key=after_c.get)
            wins[best] += 1
            wins_before[max(before_c, key=before_c.get)] += 1
            print(f"{spec['label']:<20} {getattr(D, 'BOSS_SHAPE', {}).get(spec['key'], '-'):<5} " + " ".join(cells) + f"  {best} (+{after_c[best] / sorted(after_c.values())[-2] - 1:.0%})")
        print(f"{'média (soma)':<26} " + " ".join(f"{v[1] / v[0]:>{11 if k in BUILDS else 19}.0%}" for k, v in tot.items()))
        print("o melhor trio em quantos chefões: antes " + ", ".join(f"{k} {n}" for k, n in wins_before.items())
              + "; depois " + ", ".join(f"{k} {n}" for k, n in wins.items()) + "\n")

    if a.so != "evento":
        equips = [int(x) for x in a.equip.split(",")]
        print(f"O covil (nível {a.nivel}, itens {a.equip} épicos), sozinho no grau da beira de antes: o que fica do dano, e as quedas"
              " por rodada (média dos itens); em níveis do muro, o que se perde (+10% de dano é perto de 1,3 nível)")
        head = f"{'chefão':<20} {'golpe':<5} " + " ".join(f"{b:>22}" for b in BUILDS) + "  quem tira mais, antes → depois"
        print(head + "\n" + "-" * len(head))
        lost = {b: [] for b in BUILDS}
        best_n = {"antes": dict.fromkeys(BUILDS, 0), "depois": dict.fromkeys(BUILDS, 0)}
        for place, spec in petlair.bosses().items():
            cells, abs_b, abs_a = [], {}, {}
            for b in BUILDS:
                ks, fs, sb, sa = [], [], 0.0, 0.0
                for eq in equips:
                    f = fighter(b, place, "pvm", a.nivel, eq)
                    t = max(1, edge_tier(place, f))
                    lv = petlair.level(t)
                    before = team_round(place, [f], False, lv, lv)[0]
                    after, falls = team_round(place, [f], True, lv, lv)
                    ks.append(after / before if before else 1.0)
                    fs.append(falls)
                    sb += math.log(max(before, 1e-300))
                    sa += math.log(max(after, 1e-300))
                abs_b[b], abs_a[b] = sb, sa
                k = math.exp(sum(math.log(max(x, 1e-6)) for x in ks) / len(ks))
                lv_lost = -math.log(k) / math.log(D.GROWTH)
                lost[b].append(lv_lost)
                cells.append(f"{k:>7.0%} {sum(fs) / len(fs):>4.1f}x {lv_lost:>5.1f} nív")
            wb, wa = max(abs_b, key=abs_b.get), max(abs_a, key=abs_a.get)
            best_n["antes"][wb] += 1
            best_n["depois"][wa] += 1
            print(f"{spec['label']:<20} {getattr(D, 'BOSS_SHAPE', {}).get(spec['key'], '-'):<5} " + " ".join(f"{c:>22}" for c in cells) + f"  {wb} → {wa}")
        print("quem tira mais sozinho (com os mesmos itens), em quantos chefões: " + "; ".join(
            f"{k} " + ", ".join(f"{b} {n}" for b, n in v.items()) for k, v in best_n.items()))
        print("níveis do muro perdidos (média; o pior): " + ", ".join(f"{b} {sum(v) / len(v):.1f}; {max(v):.1f}" for b, v in lost.items())
              + f" (um grau: {petlair.STEP} níveis)")


if __name__ == "__main__":
    main()
