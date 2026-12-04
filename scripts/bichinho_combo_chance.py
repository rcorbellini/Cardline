"""A chance do combo (`petpower.COMBO_CHANCE`, 04/12/2026, o dono: "o combo não ser em 100% das vezes [...] alternar
entre poder solo e bombado"): o quanto cada chance mexe no chefão de evento, nos momentos de grupo, no protegido, na
arena e nas duplas. Não abre o banco: as builds são as de `scripts/arena_balance.py` e o jogo roda em memória.

    uv run python scripts/bichinho_combo_chance.py                     # 100%, 50% e a de hoje
    uv run python scripts/bichinho_combo_chance.py --chances 1,.35,.25 --so evento,protegido

As partes (`--so`):
- **evento:** as três builds no nível 75 (`scripts/bichinho_chefao_golpe.py`), em dupla, trio e seis, nos doze chefões,
  com `--sementes` sorteios: o dano que o chefão sente numa rodada (relativo à primeira chance; o chefão dura o inverso),
  os combos por rodada e por poder, a parte do combo no dano; e o momento do Golem e do Kraken (dois combos o quebram):
  quanto dura e quantas vezes o time quebra.
- **duplas:** o dano de cada dupla de builds no chefão (a régua da estratégia que domina: o par de arcanos, que solta o
  poder a cada golpe, não pode virar a única coisa que vale a pena).
- **protegido:** o pior caso (docs/bichinho-imunes.md): um bichinho de Raio defendendo em casa (o Pico), com a força
  escalada para o muro sem a proteção ficar perto do 2300, sozinho e com gêmeos (o mesmo elemento: só o combo passa no
  protegido); as vidas perdidas e quantos níveis passam em cada faixa (um em quatro, um em três, um em dois).
- **arena:** ciclos de seis lutadores (nível 60, itens 280 épicos): os combos por ciclo e a parte da ajuda no placar.

O modelo: a fase 1 do chefão, sem as mecânicas da semana, sem o laço, a rede no meio. O sorteio do combo é o da rodada
(`combo_rng`): a mesma rodada dá sempre o mesmo; as sementes mudam o nível da rodada.
"""

from __future__ import annotations

import argparse
import itertools
import statistics
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import pet, petarena, petdefense as D, petpower  # noqa: E402
from scripts.arena_balance import BUILD_KITS, NOW, make  # noqa: E402
from scripts.bichinho_chefao_golpe import event, felt, fighter  # noqa: E402

TEAMS = {"dupla": ("golpe", "arcano"), "trio": ("tanque", "golpe", "arcano"), "seis": ("tanque", "golpe", "arcano") * 2}
TRAINING = {"tanque": "tanque", "golpe": "forte", "arcano": "sabio"}
MOMENTS = ("pedreira", "praia")  # o Golem e o Kraken: o momento que pede o grupo (dois combos o quebram)
BANDS = {"1000-1499 (1 em 4)": range(1003, 1500, 25), "1500-1999 (1 em 3)": range(1503, 2000, 25), "2000-2299 (1 em 2)": range(2003, 2300, 25)}
HOME = "pico"


def _boss(args):
    chance, place, comp, seeds = args
    petpower.COMBO_CHANCE = chance
    out = []
    for s in range(seeds):
        fs = [fighter(b, place, "evento", 75, 30, k, k == 0) for k, b in enumerate(comp)]
        r = D.simulate(place, D.EVENT_LEVEL + s, fs, event=event(place, True, None), siege=True)
        out.append((felt(place, r["combo_by"], r["combo_dmg"], r["solo_dmg"]), r["powers"], sum(r["combos"].values()), r["combo_dmg"],
                    [m[1] - m[0] for m in r["moments"]], sum(m[2] == "resposta" for m in r["moments"]), len(r["moments"])))
    return out


def evento(pool, chances: list[float], seeds: int) -> None:
    print("== O chefão de evento (nível 75, itens 30, os doze chefões)")
    for name, comp in TEAMS.items():
        res = {c: dict(zip(D.BOSSES, pool.map(_boss, [(c, p, comp, seeds) for p in D.BOSSES]))) for c in chances}
        mean = lambda c, p, k: statistics.mean(x[k] for x in res[c][p])  # noqa: E731
        base = sum(mean(chances[0], p, 0) for p in D.BOSSES)
        print(f"-- {name} ({'+'.join(comp)})")
        for c in chances:
            dmg = sum(mean(c, p, 0) for p in D.BOSSES)
            pw, nc = sum(mean(c, p, 1) for p in D.BOSSES), sum(mean(c, p, 2) for p in D.BOSSES)
            cd = sum(mean(c, p, 3) for p in D.BOSSES)
            print(f"  {c:>4.0%}: dano {dmg / base:5.0%} (o chefão dura {base / dmg:4.2f}x) · poderes/rodada {pw / 12:5.1f} · combos/rodada {nc / 12:5.1f}"
                  f" ({nc / max(pw, 1):3.0%} dos poderes) · o combo no dano {cd / dmg:3.0%}")
        for p in MOMENTS:
            cells = []
            for c in chances:
                o = res[c][p]
                durs = [d for x in o for d in x[4]]
                broke = sum(x[5] for x in o) / max(1, sum(x[6] for x in o))
                cells.append(f"{c:.0%}: {statistics.mean(durs) if durs else 0:3.1f} s, quebra {broke:3.0%}")
            print(f"  {D.BOSSES[p]['label']:<15} " + " · ".join(cells))


def duplas(pool, chances: list[float]) -> None:
    print("\n== As duplas no chefão de evento (o dano de uma rodada, em milhares; entre parênteses, os combos)")
    comps = list(itertools.combinations_with_replacement(("tanque", "golpe", "arcano"), 2))
    for c in chances:
        cells = []
        for comp in comps:
            o = list(pool.map(_boss, [(c, p, comp, 1) for p in D.BOSSES]))
            cells.append(f"{'+'.join(comp)} {sum(x[0][0] for x in o) / 12 / 1000:,.0f}k ({sum(x[0][2] for x in o) / 12:.0f})")
        print(f"  {c:>4.0%}: " + " | ".join(cells))


def _home(el: str, build: str, owner: bool = True, seed: int = 11) -> dict:
    row, st, items = make(seed, element=el, level=120, build=TRAINING[build], gear=(600, "epico"), **BUILD_KITS[build])
    return D.fighter(row, st, items, NOW, owner, HOME)


def _wall(fs: list[dict], lo: int = 1, hi: int = 6000) -> int:
    """O muro pelos níveis terminados em 3 (fora dos do chefão do lugar, de 10 em 10)."""
    run = lambda n: D.simulate(HOME, 10 * n + 3, fs)["passed"]  # noqa: E731
    lo, hi = lo // 10, hi // 10
    if not run(lo):
        return 10 * lo + 3
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if run(mid) else (lo, mid)
    return 10 * hi + 3


def _calib() -> float:
    """O fator da força que põe o muro sem a proteção perto do 2300."""
    keep, D.PROTECTED = D.PROTECTED, ()
    f, lo, hi = _home("raio", "golpe"), 1.0, 1e90
    for _ in range(70):
        mid = (lo * hi) ** .5
        lo, hi = (mid, hi) if _wall([dict(f, dmg=f["dmg"] * mid, splash=f["splash"] * mid)]) < 2300 else (lo, mid)
    D.PROTECTED = keep
    return lo


def _guard(args):
    chance, k, twins = args
    petpower.COMBO_CHANCE = chance
    f = _home("raio", "golpe")
    f = dict(f, dmg=f["dmg"] * k, splash=f["splash"] * k)
    fs = [f] + [dict(f, owner=False)] * twins
    out = {}
    for name, levels in BANDS.items():
        rs = [D.simulate(HOME, lv, fs) for lv in levels]
        out[name] = (statistics.mean(r["lives_max"] - r["lives"] if r["passed"] else r["lives_max"] for r in rs), statistics.mean(r["passed"] for r in rs),
                     rs[0]["lives_max"])
    return out


def protegido(pool, chances: list[float]) -> None:
    k = _calib()
    print(f"\n== O protegido, o pior caso: um elemento só (Raio) em casa (o Pico), muro sem a proteção perto do 2300 (força x{k:.1e})")
    for twins in (0, 1, 2):
        for c in (chances if twins else chances[:1]):
            o = _guard((c, k, twins))
            who = "sozinho" if not twins else f"+{twins} gêmeo{'s' if twins > 1 else ''}, {c:.0%}"
            print(f"  {who:<16} " + " · ".join(f"{n}: perde {x[0]:4.1f}/{x[2]} vidas, passa {x[1]:3.0%}" for n, x in o.items()))


def _cycle(args):
    chance, k = args
    petpower.COMBO_CHANCE = chance
    builds, els = ("tanque", "golpe", "arcano") * 2, ("mare", "brasa", "folha", "rocha", "raio", "sombra")
    now = NOW + k * 3 * 3600
    fs = [petarena.fighter(*make(1000 + 7 * k + i, element=els[(i + k) % 6], level=60, build=TRAINING[b], gear=(280, "epico"), **BUILD_KITS[b]), now)
          for i, b in enumerate(builds)]
    side = petarena.pacts(fs, k, None)
    win, rp = petarena.brawl(fs, side, now, k, limit=pet.ROUND_FIGHT, last=True, hunt=False, respawn=pet.RESPAWN)
    tot = Counter()
    for c in petarena.score(rp, side, win[0] if len(win) == 1 else None):
        tot.update(c)
    return len(rp["powers"]), len(rp["combos"]), tot


def arena(pool, chances: list[float], n: int) -> None:
    print(f"\n== A arena: {n} ciclos de seis (nível 60, itens 280 épicos)")
    for c in chances:
        rows = list(pool.map(_cycle, [(c, k) for k in range(n)]))
        pw, cb = sum(r[0] for r in rows), sum(r[1] for r in rows)
        tot = sum((r[2] for r in rows), Counter())
        pts = sum(tot[x] * petarena.POINTS[x] for x in petarena.POINTS) or 1
        print(f"  {c:>4.0%}: combos/ciclo {cb / n:4.1f} ({cb / max(pw, 1):3.0%} dos poderes) · ajudas/ciclo {tot['ajuda'] / n:4.1f}"
              f" · a ajuda no placar {2 * tot['ajuda'] / pts:3.0%} · pontos/ciclo {pts / n:5.1f}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--chances", default=f"1,.5,{petpower.COMBO_CHANCE}", help="as chances do combo, a primeira é a régua do dano")
    ap.add_argument("--so", default="evento,duplas,protegido,arena", help="as partes, separadas por vírgula")
    ap.add_argument("--sementes", type=int, default=4)
    ap.add_argument("--ciclos", type=int, default=30)
    ap.add_argument("--procs", type=int, default=8)
    a = ap.parse_args()
    chances = [float(x) for x in a.chances.split(",")]
    want = a.so.split(",")
    with ProcessPoolExecutor(a.procs) as pool:
        if "evento" in want:
            evento(pool, chances, a.sementes)
        if "duplas" in want:
            duplas(pool, chances)
        if "protegido" in want:
            protegido(pool, chances)
        if "arena" in want:
            arena(pool, chances, a.ciclos)


if __name__ == "__main__":
    main()
