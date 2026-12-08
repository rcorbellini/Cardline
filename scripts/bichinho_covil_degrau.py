"""O degrau do covil (07/12/2026, o dono: "de um lvl pra outro você passa de derrotar o chefe rapidamente para não tirar
nada de dano"; "ou os bichinhos tomam hitkill ou não sentem os ataques"): quantos graus da escada são uma luta de verdade
para cada bichinho, com o degrau de hoje e com os outros.

    uv run python scripts/bichinho_covil_degrau.py --banco ~/cardline/data/cardline.db
    uv run python scripts/bichinho_covil_degrau.py --banco ~/cardline/data/cardline.db --passos 50,25,10 --expoentes 1,.5,.33
    uv run python scripts/bichinho_covil_degrau.py --banco ~/cardline/data/cardline.db --escada 163:pantano

- **A curva contínua:** a luta solta do chamado (`petreunion.fight` com a régua do grau, `lair_ref`, e a vida do grau,
  `ROUNDS × SIEGE_K × hp_at`), num nível de defesa qualquer em vez de só nos graus (de 5 em 5 níveis, em volta da beira de
  cada bichinho), sozinho, a luta inteira de terço em terço (cada terço na fase dele). Dá as rodadas até cair, a vida
  tirada na hora (`petlair.STAY`) e as quedas por rodada.
- **As faixas** (em níveis de defesa): a **luta** (o chefão cai entre 3 e 60 minutos: de 1,8 a 36 rodadas), o **arranhão**
  (não cai na hora, mas sai com de 25% a 99% da vida tirada), as **quedas** (de 0,3 a 5 por rodada: sente o golpe sem cair
  sem parar). Quantos graus cabem em cada faixa é a largura dela ÷ o degrau (`--passos`, em níveis; hoje
  `petlair.STEP`).
- **Os expoentes** (`--expoentes`): a força de verdade contra a régua entra na luta elevada a ele (`q ** e`), ancorada na
  beira de hoje (a força que derruba o grau na hora fica igual). 1 é a regra de hoje; menos que 1 alarga as faixas sem
  mexer na escada (é a conta côncava do chefão de evento, `petdefense.FREE_EXPONENT`, levada ao covil).
- **A escada** (`--escada PET:LUGAR`): o que o bichinho vê grau a grau, perto da beira dele, em cada regra (o tempo, a
  vida tirada, as quedas).
- **Os chamados de verdade** (`--chamados [--desde AAAA-MM-DD]`): quanto cada chamado fechado levou para cair (ou se foi
  embora de pé), pelo grau contra o melhor de antes: a régua para conferir depois de mudar o degrau. Não carrega os
  bichinhos nem simula nada.

O que fica de fora: as mecânicas da semana e o Furioso, a chegada aos poucos, o grupo (a soma das partes: o grupo de forças
iguais sobe a beira em log₃₇ do número de bichinhos), o sono e a fome. Abre o banco só para ler (`mode=ro`). O bichinho
aparece pelo número, nunca pelo nome do dono.
"""

from __future__ import annotations

import argparse
import collections
import math
import sqlite3
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import bichinho_covil_solto as S  # noqa: E402
from cardline import petdefense as D  # noqa: E402
from cardline import petlair, petlive  # noqa: E402
from cardline import petreunion as R  # noqa: E402

L = D.LEVEL_TIME
CAP = S.CAP  # as rodadas da hora do chamado
FIGHT = (1.8, CAP)  # a luta de verdade: de 3 a 60 minutos
SCRATCH = (CAP, 4 * CAP)  # o arranhão: não cai na hora, mas tira de 25% a 99% da vida
FALLS = (.3, 5.0)  # sente o golpe sem cair sem parar
RULE = {"e": 1.0, "anchor": (1.0, 1.0)}  # a regra da luta: o expoente e a âncora (a força de dano e de vida em que nada muda)


def _forced(p: dict, ref: dict, mid: float) -> dict:
    """O `petreunion._forced` com o expoente: a razão de cada eixo vira âncora × (razão ÷ âncora) ** e."""
    fd, fh = p.get("force") or (1.0, 1.0)
    e, (ad, ah) = RULE["e"], RULE["anchor"]
    qd = ad * (fd / ref["dmg"] / ad) ** e
    qh = ah * (fh / ref["hp"] / ah) ** e
    return dict(p, hp_max=mid * qh, q=[qd, qh])


R._forced = _forced


def hp_of(level: float) -> float:
    return petlair.ROUNDS * petlair.SIEGE_K * D.hp_at(level)


def free_at(place: str, p: S.Pet, level: float, phase: int, seed: int) -> tuple[float, float]:
    """Uma rodada da solta num nível qualquer: o quanto ele tira da vida do grau e as quedas."""
    spec = D.BOSSES[place]
    ev = R.solo_event(place, S.NO_AFF, phase, False, R.lair_ref(level))
    bros = [{"k": 0, "slot": 0, "place": place, "key": spec["key"], "label": spec["label"], "element": spec.get("element"),
             "role": R.ROLE_OF[place], "hp": 1.0, "hp_max": 1.0, "alive": True, "power": 1.0}]
    m = p.free(place)
    res = R.fight([m], [0], [True], bros, f"covil-degrau:{seed}", 1.0, L, event=ev)
    a = {"pets": [m], "crowd": 1, "event": ev, "hp_max": hp_of(level)}
    return sum(petlive.free_points(a, res, L).values()), res["pets"][0]["falls"]


def course_at(place: str, p: S.Pet, level: float, seeds: int) -> dict:
    """A luta inteira num nível: as rodadas até cair (de terço em terço), a vida tirada na hora e as quedas por rodada."""
    key = ("deg", place, round(level, 2), RULE["e"])
    if key in p._c:
        return p._c[key]
    H = hp_of(level)
    rounds, falls = 0.0, 0.0
    for phase in (1, 2, 3):
        got = [free_at(place, p, level, phase, s) for s in range(seeds)]
        dmg, fell = statistics.fmean(g[0] for g in got), statistics.fmean(g[1] for g in got)
        if dmg <= 0:
            rounds = math.inf
            falls = fell
            break
        r = H / 3 / dmg
        rounds += r
        falls += fell * r
    out = {"rounds": rounds, "falls": falls / rounds if 0 < rounds < math.inf else falls,
           "taken": 1.0 if rounds <= CAP else (CAP / rounds if rounds < math.inf else 0.0)}
    p._c[key] = out
    return out


def edge_level(place: str, p: S.Pet, seeds: int) -> float | None:
    """O nível de defesa em que ele derruba o chefão em exatamente uma hora, com a regra de hoje (o expoente 1)."""
    e0 = RULE["e"]
    RULE["e"] = 1.0
    try:
        lo, hi = 1.0, 2.0
        if course_at(place, p, 1.0, 1)["rounds"] > CAP:
            return None
        while course_at(place, p, hi, 1)["rounds"] <= CAP:
            lo, hi = hi, hi * 2
        for _ in range(14):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if course_at(place, p, mid, 1)["rounds"] <= CAP else (lo, mid)
        return lo
    finally:
        RULE["e"] = e0


def anchor(pets: list[S.Pet], places: list[str], seeds: int) -> tuple[float, float]:
    """A força de dano e a de vida (em vezes a régua) de quem derruba o chefão em uma hora, a mediana dos pares: a âncora do
    expoente, para que a beira de cada um fique perto de onde está."""
    qs, hs = [], []
    for p in pets:
        for place in places:
            le = edge_level(place, p, seeds)
            if le is None:
                continue
            p._c["edge_lv", place] = le
            fd, fh = p.free(place)["force"]
            qs.append(fd / R.lair_ref(le)["dmg"])
            hs.append(fh / R.lair_ref(le)["hp"])
    return (statistics.median(qs) if qs else 1.0), (statistics.median(hs) if hs else 1.0)


def widths(place: str, p: S.Pet, seeds: int, span: tuple[int, int], step: int) -> dict:
    """A largura de cada faixa, em níveis de defesa, pela curva de `step` em `step` níveis em volta da beira."""
    le = p._c.get(("edge_lv", place))
    if le is None:
        return {}
    pts = []
    for off in range(span[0], span[1] + 1, step):
        lv = le + off
        if lv < 1:
            continue
        pts.append((off, course_at(place, p, lv, seeds)))
    inside = lambda band, x: band[0] <= x <= band[1]  # noqa: E731
    return {"fight": step * sum(1 for _, c in pts if inside(FIGHT, c["rounds"])),
            "scratch": step * sum(1 for _, c in pts if SCRATCH[0] < c["rounds"] <= SCRATCH[1]),
            "falls": step * sum(1 for _, c in pts if inside(FALLS, c["falls"])),
            "edge": le, "pts": pts}


def show_ladder(p: S.Pet, place: str, steps: list[int], exps: list[float], seeds: int) -> None:
    """A escada que ele vê: os graus em volta da beira, em cada regra."""
    le = p._c.get(("edge_lv", place)) or edge_level(place, p, seeds)
    if le is None:
        print(f"#{p.id} não derruba o grau I no {place}")
        return
    print(f"\n## A escada do #{p.id} (nível {p.level}, {p.lean}) no {place}: a beira de hoje no nível de defesa {le:.0f}\n")
    for e in exps:
        RULE["e"] = e
        for s in steps:
            g0 = int((le - petlair.FIRST) // s) + 1
            print(f"- expoente {e:g}, um grau a cada {s} níveis ({D.hp_at(s + 1) / D.hp_at(1):.2g}× a vida):")
            lo = max(1, g0 - (3 if s >= 50 else 8))
            hi = g0 + (3 if s >= 50 else 8)
            for g in range(lo, hi + 1):
                lv = petlair.FIRST + s * (g - 1)
                c = course_at(place, p, lv, seeds)
                when = f"{c['rounds'] * L / 60:6.1f} min" if c["rounds"] <= CAP else "  não cai"
                print(f"    grau {g:>4} (nível {lv:>5}): {when}, tira {c['taken']:>4.0%} da vida, {c['falls']:>4.1f} quedas por rodada")
    RULE["e"] = 1.0


def calls(db: str, since: str | None) -> None:
    """Os chamados fechados do covil: o tempo até cair, no geral e pelo grau contra o melhor que a conta já tinha
    derrubado naquele lugar (o grau novo é o +1)."""
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    t_min = time.mktime(time.strptime(since, "%Y-%m-%d")) if since else 0.0
    best: dict[tuple, int] = collections.defaultdict(int)
    cuts = ((5, "até 5 min"), (15, "5 a 15"), (30, "15 a 30"), (60.1, "30 a 60"))
    bucket = lambda m: "não caiu" if m is None else next(lab for top, lab in cuts if m < top)  # noqa: E731
    by: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    total: collections.Counter = collections.Counter()
    for r in con.execute("SELECT owner, place, tier, t0, t1, done FROM pet_bosses WHERE tier > 0 AND t0 IS NOT NULL ORDER BY t0"):
        key = (r["owner"], r["place"])
        rel = r["tier"] - best[key]
        if r["done"] is not None:
            mins = (r["done"] - r["t0"]) / 60
            best[key] = max(best[key], r["tier"])
        elif r["t1"] and r["t1"] < now:
            mins = None
        else:
            continue
        if r["t0"] < t_min:
            continue
        b = bucket(mins)
        total[b] += 1
        by["abaixo do melhor" if rel < 0 else "o melhor" if rel == 0 else "o grau novo" if rel == 1 else "dois ou mais acima"][b] += 1
    n = sum(total.values())
    labels = [lab for _, lab in cuts] + ["não caiu"]
    print(f"{n} chamados fechados{' desde ' + since if since else ''}, pelo tempo até cair\n")
    print(f"{'':<20} " + " ".join(f"{lab:>10}" for lab in labels))
    print(f"{'todos':<20} " + " ".join(f"{total[lab] / n:>10.0%}" for lab in labels) if n else "nenhum")
    for k in ("abaixo do melhor", "o melhor", "o grau novo", "dois ou mais acima"):
        c = by[k]
        m = sum(c.values())
        if m:
            print(f"{k + f' ({m})':<20} " + " ".join(f"{c[lab] / m:>10.0%}" for lab in labels))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--banco", default="data/cardline.db")
    ap.add_argument("--nivel-min", type=int, default=30)
    ap.add_argument("--lugares", default="vulcao,praia,pantano,geleira", help="os chefões, pelo lugar (um de cada defesa: frágil, anti-golpe, equilibrado, tanque)")
    ap.add_argument("--sementes", type=int, default=1)
    ap.add_argument("--passos", default=f"{petlair.STEP},25,10", help="o degrau entre um grau e o seguinte, em níveis de defesa")
    ap.add_argument("--expoentes", default="1,.5,.33")
    ap.add_argument("--varre", default="-200:150:5", help="de quanto a quanto em volta da beira, e de quanto em quanto (níveis)")
    ap.add_argument("--escada", help="PET:LUGAR, a escada que ele vê em cada regra")
    ap.add_argument("--marcas", default="-100,-50,0,25,50,100", help="os níveis em volta da beira das tabelas de quedas e de tempo")
    ap.add_argument("--chamados", action="store_true", help="só os chamados de verdade: o tempo até cair")
    ap.add_argument("--desde", help="com --chamados, só os de AAAA-MM-DD em diante")
    a = ap.parse_args()
    if a.chamados:
        calls(a.banco, a.desde)
        return
    now = time.time()
    pets = [p for p in S.load(a.banco, now, a.nivel_min, False)]
    places = a.lugares.split(",")
    steps = [int(x) for x in a.passos.split(",")]
    exps = [float(x) for x in a.expoentes.split(",")]
    lo, hi, st = (int(x) for x in a.varre.split(":"))
    RULE["anchor"] = anchor(pets, places, a.sementes)
    print(f"{len(pets)} bichinhos, {len(places)} chefões; a âncora do expoente: a força de dano {RULE['anchor'][0]:.3g}× a régua "
          f"(quem derruba na hora, hoje), a de vida {RULE['anchor'][1]:.3g}×")
    print(f"as faixas: a luta (cai em 3 a 60 min), o arranhão (não cai, tira de 25% a 99%), as quedas (de {FALLS[0]:g} a {FALLS[1]:g} por rodada)")
    if a.escada:
        pid, place = a.escada.split(":")
        p = next(x for x in pets if x.id == int(pid))
        show_ladder(p, place, steps, exps, a.sementes)
        return
    rows = {}
    for e in exps:
        RULE["e"] = e
        for p in pets:
            for place in places:
                w = widths(place, p, a.sementes, (lo, hi), st)
                if w:
                    rows[e, p.id, place] = w
    print("\n## A largura de cada faixa, em níveis de defesa (a mediana dos pares bichinho × chefão)\n")
    print(f"{'expoente':>8} | {'luta':>5} {'arranhão':>8} {'quedas':>6} | " + " | ".join(f"graus a cada {s:>2}: luta arranh. quedas" for s in steps))
    for e in exps:
        ws = [w for (ee, _, _), w in rows.items() if ee == e]
        f, sc, fa = (statistics.median([w[k] for w in ws]) for k in ("fight", "scratch", "falls"))
        cells = " | ".join(f"{'':>13}{f / s:>4.1f} {sc / s:>7.1f} {fa / s:>6.1f}" for s in steps)
        print(f"{e:>8g} | {f:>5.0f} {sc:>8.0f} {fa:>6.0f} | {cells}")
    print("\n## A beira em cada expoente (o nível mais alto que cai na hora), contra a de hoje, em níveis de defesa\n")
    for e in exps:
        moved = []
        for (ee, _, _), w in rows.items():
            if ee != e:
                continue
            ok = [o for o, c in w["pts"] if c["rounds"] <= CAP]
            moved.append(max(ok) if ok else lo)
        print(f"- expoente {e:g}: a mediana {statistics.median(moved):+.0f} (de {min(moved):+d} a {max(moved):+d}; um grau de hoje é {petlair.STEP})")
        if e != 1:
            for lean in sorted({p.lean for p in pets}):
                xs = []
                for (ee, pid, _), w in rows.items():
                    if ee == e and next(p for p in pets if p.id == pid).lean == lean:
                        ok = [o for o, c in w["pts"] if c["rounds"] <= CAP]
                        xs.append(max(ok) if ok else lo)
                if xs:
                    print(f"    {lean:<7}: {' '.join(f'{x:+d}' for x in sorted(xs))}")
    print("\n## Por trilha: as quedas por rodada em volta da beira (a mediana), em cada expoente\n")
    offs = [int(x) for x in a.marcas.split(",")]
    print(f"{'trilha':<7} {'expoente':>8} | " + " ".join(f"{o:>+6d}" for o in offs))
    for lean in sorted({p.lean for p in pets}):
        for e in exps:
            cells = []
            for o in offs:
                xs = [dict(w["pts"]).get(o, {}).get("falls") for (ee, pid, _), w in rows.items()
                      if ee == e and next(p for p in pets if p.id == pid).lean == lean]
                xs = [x for x in xs if x is not None]
                cells.append(f"{statistics.median(xs):>6.1f}" if xs else f"{'-':>6}")
            print(f"{lean:<7} {e:>8g} | " + " ".join(cells))
    print("\n## O tempo para derrubar em volta da beira (a mediana, em minutos; ∞ não cai na hora)\n")
    print(f"{'expoente':>8} | " + " ".join(f"{o:>+7d}" for o in offs))
    for e in exps:
        cells = []
        for o in offs:
            xs = [dict(w["pts"]).get(o, {}).get("rounds") for (ee, _, _), w in rows.items() if ee == e]
            xs = [x for x in xs if x is not None]
            m = statistics.median(xs) if xs else math.nan
            cells.append(f"{m * L / 60:>7.1f}" if m <= CAP else f"{'∞':>7}")
        print(f"{e:>8g} | " + " ".join(cells))


if __name__ == "__main__":
    main()
