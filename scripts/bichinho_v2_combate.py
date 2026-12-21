"""O combate da v2 dos talentos nos três campos (a rodada 5: o I12, o P1, o P2, o P4 e o P5 do checklist,
`docs/bichinho-talentos-v2-checklist.md`; os números em `docs/bichinho-talentos-v2-rodada5-combate.md`).

As células são as da régua equilibrada (`bichinho_equilibrio.py`: o lendário no nível, o conjunto do tipo, o item da faixa, a
árvore v2). Cada parte compara a v2 **com** as habilidades na defesa e nos chefões (o P1) e **sem** elas (a ficha da defesa e a
dos chefões sem a habilidade, `petfighter._skill` vazio: a v2 de antes desta rodada, com a garra da v2 nos dois). A arena não
entra aqui: o triângulo e o ciclo são do `bichinho_equilibrio.py` e do `bichinho_habilidades.py`.

As partes:

- `defesa`: o tempo para limpar a leva e a parte morta, por lugar, build e habilidade (a média de três elementos), num nível em
  que todos passam e noutro perto do muro; e o muro de cada habilidade na Praça. O I10 em tempo, agora com a habilidade;
- `imune` (o P2): o muro de cada build e habilidade com o protegido (o de hoje) contra o muro sem ele, com e sem as habilidades:
  a regressão, e quem fica inviável. O muro aqui é em degraus (as rodadas passadas de 1.000 a 2.400, de 50 em 50), porque a
  busca ao meio pula com o ruído de uma rodada só;
- `grupo` (o P4): a Reunião (o trio, a sala de seis de verdade, rodada após rodada até cair o trio ou o teto) com a sala de
  sempre (dois de cada build) e trocando uma vaga de build: as rodadas para vencer, a chance de vencer até o teto, as quedas por
  build, a parte do dano (o prêmio vai pela parte), os golpes dos chefões que o tanque segura e o que cada habilidade fez;
- `real` (o P4 e o P5 no jogo de verdade): os seis bichinhos vivos mais fortes de uma cópia do banco na Reunião, hoje, com a árvore
  e a garra da v2 e com as habilidades: a primeira queda, o trio inteiro e o primeiro uso de cada habilidade do tanque;
- `janela` (o P5): o chefão que cai em segundos. A sala de seis no chefão de evento e na Reunião com o item da faixa e com o item
  mais alto (o herdado): o segundo da queda de cada irmão, o primeiro uso de cada habilidade do tanque e a parte dos golpes dos
  chefões que o tanque segura antes da queda.

    uv run python scripts/bichinho_v2_combate.py defesa imune grupo janela --saida /tmp/combate.json
    uv run python scripts/bichinho_v2_combate.py janela --ajuste garra_inicio=1      # a variante do P5
    uv run python scripts/bichinho_v2_combate.py real --banco /tmp/copia.db --now N   # a cópia: bichinho_v2_igual.py copia
"""

from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import arena_balance as AB  # noqa: E402
import bichinho_equilibrio as EQ  # noqa: E402

from cardline import pet, petdefense, petfighter, petreunion as R, petskills  # noqa: E402

BUILDS = ("golpe", "arcano", "tanque")
ELS = ("mare", "brasa", "rocha")
PLACES = ("praca", "dunas", "abismo", "cidadela", "geleira", "pantano", "forte")
SKIP = {"on": False}


def _install(opts: dict, fields: bool) -> None:
    """A v2 neste processo; `fields` False tira a habilidade da ficha da defesa e da dos chefões (a comparação)."""
    EQ._install(opts)
    if not fields:
        petfighter._skill = lambda f: {}


AJUSTE: dict = {}  # `--ajuste CHAVE=VALOR`: `petpower.V2` só nesta rodada (as variantes: `sobra=0`, `garra_inicio=1`)


def opts() -> dict:
    return {"lever": {"nivel": 1.0, "item": 1.0}, "v2": True, "skills": True, "ajuste": dict(AJUSTE), "mexe": [], "ordem": {}, "item_de": {}}


def make(build: str, el: str, level: int, skill: str | None, seed: int = 7, item: int | None = None):
    spec = EQ.cell(build, el, level, skill=skill)
    if item:
        spec["gear"] = (item, "lendario")
    return AB.make(**dict(spec, seed=seed))


# --- a defesa: o tempo e o muro ------------------------------------------------------------------------------------------------

def _clear(job):
    import bichinho_muro as MU
    b, sk, el, place, level = job
    r, st, it = make(b, el, 400, sk)
    f = MU.fighter(r, st, it, AB.NOW, place)
    out = petdefense.simulate(place, level, [f])
    return b, sk, place, level, out["time"], out["kills"] / max(1, out["monsters"]), out["passed"], out.get("skill_uses", [{}])[0]


def _wall(job):
    import bichinho_muro as MU
    b, sk, el, place, protected = job
    keep = petdefense.PROTECTED
    if not protected:
        petdefense.PROTECTED = ((10 ** 9, 2),)  # sem o protegido: um nível que ninguém alcança
    try:
        r, st, it = make(b, el, 400, sk)
        f = MU.fighter(r, st, it, AB.NOW, place)
        # o muro em degraus (a busca ao meio de `bichinho_muro.wall` pula com o ruído de uma rodada): de 1.000 a 2.400, de 50 em
        # 50, a última faixa que ele passa contando as falhas; o "muro" é 1.000 + 50 × as rodadas passadas
        return b, sk, el, place, protected, 1_000 + 50 * sum(petdefense.simulate(place, lv, [f])["passed"] for lv in range(1_000, 2_401, 50))
    finally:
        petdefense.PROTECTED = keep


def _cells() -> list[tuple[str, str]]:
    return [(b, sk) for b in BUILDS for sk in petskills.menu(b)]


def part_defesa(pools, a, out) -> None:
    res = {}
    for name, pool in pools.items():
        jobs = [(b, sk, el, p, lv) for b, sk in _cells() for el in ELS for p in PLACES for lv in a.niveis_defesa]
        got = defaultdict(list)
        uses = defaultdict(Counter)
        for b, sk, p, lv, t, k, ok, u in pool.map(_clear, jobs, chunksize=4):
            got[b, sk, p, lv].append((t, k, ok))
            uses[b, sk, p] += Counter(u)
        res[name] = {f"{b}/{sk}/{p}/{lv}": [statistics.mean(x[i] for x in v) for i in range(3)] for (b, sk, p, lv), v in got.items()}
        res[name + ":usos"] = {f"{b}/{sk}/{p}": dict(c) for (b, sk, p), c in uses.items()}
        walls = list(pool.map(_wall, [(b, sk, el, "praca", True) for b, sk in _cells() for el in ELS], chunksize=1))
        res[name + ":muro"] = {f"{b}/{sk}": math.exp(statistics.mean(math.log(max(1, w)) for bb, ss, _, _, _, w in walls if (bb, ss) == (b, sk)))
                               for b, sk in _cells()}
    out["defesa"] = res
    for lv in a.niveis_defesa:
        print(f"\n== a defesa no nível {lv} (o 400, a média de {', '.join(ELS)}): o tempo para limpar, os mortos ÷ a leva (com as crias e os que se dividem) e, quando alguém não passa, a parte que passa; sem → com as habilidades")
        for p in PLACES:
            row = []
            for b, sk in _cells():
                x, y = res["sem"][f"{b}/{sk}/{p}/{lv}"], res["com"][f"{b}/{sk}/{p}/{lv}"]
                row.append(f"{sk} {x[0]:.0f}→{y[0]:.0f}s {x[1]:.0%}→{y[1]:.0%}" + (f" passa {x[2]:.0%}→{y[2]:.0%}" if min(x[2], y[2]) < 1 else ""))
            print(f"   {p:9} " + " · ".join(row))
    print("\n== o muro na Praça (o 400, em degraus de 50 de 1.000 a 2.400, a média geométrica dos três elementos), sem → com as habilidades")
    for b, sk in _cells():
        print(f"   {b:7} {sk:10} {res['sem:muro'][f'{b}/{sk}']:7.0f} → {res['com:muro'][f'{b}/{sk}']:7.0f}")
    print("\n== os usos por rodada (no nível mais baixo, a soma dos lugares e elementos ÷ rodadas)")
    n = len(ELS)
    for b, sk in _cells():
        tot = Counter()
        for p in PLACES:
            tot += Counter(res["com:usos"].get(f"{b}/{sk}/{p}", {}))
        print(f"   {sk:10} {tot.get(sk, 0) / (n * len(PLACES) * len(a.niveis_defesa)):.1f} por rodada")


def part_imune(pools, a, out) -> None:
    """O P2: o muro com o protegido (o de hoje: do nível 1.000 em diante) e sem ele, na Praça, por build e habilidade."""
    res = {}
    for name, pool in pools.items():
        got = list(pool.map(_wall, [(b, sk, el, "praca", prot) for b, sk in _cells() for el in ELS for prot in (True, False)], chunksize=1))
        res[name] = {f"{b}/{sk}/{el}/{int(prot)}": w for b, sk, el, _, prot, w in got}
    out["imune"] = res
    print("\n== o protegido (P2): o muro na Praça com o protegido ÷ sem ele, por habilidade e elemento (sem → com as habilidades)")
    for b, sk in _cells():
        row = []
        for el in ELS:
            r0 = res["sem"][f"{b}/{sk}/{el}/1"] / max(1, res["sem"][f"{b}/{sk}/{el}/0"])
            r1 = res["com"][f"{b}/{sk}/{el}/1"] / max(1, res["com"][f"{b}/{sk}/{el}/0"])
            row.append(f"{el} {res['sem'][f'{b}/{sk}/{el}/1']:.0f}→{res['com'][f'{b}/{sk}/{el}/1']:.0f} ({r0:.2f}→{r1:.2f})")
        print(f"   {b:7} {sk:10} " + " · ".join(row))


# --- os chefões em grupo (P4) e a janela do tanque (P5) ---------------------------------------------------------------------

SLOTS = {"2·2·2": ("golpe", "golpe", "arcano", "arcano", "tanque", "tanque"),
         "golpe no lugar do tanque": ("golpe", "golpe", "golpe", "arcano", "arcano", "tanque"),
         "arcano no lugar do tanque": ("golpe", "golpe", "arcano", "arcano", "arcano", "tanque"),
         "tanque no lugar do golpe": ("golpe", "arcano", "arcano", "tanque", "tanque", "tanque"),
         "tanque no lugar do arcano": ("golpe", "golpe", "arcano", "tanque", "tanque", "tanque"),
         "arcano no lugar do golpe": ("golpe", "arcano", "arcano", "arcano", "tanque", "tanque"),
         "golpe no lugar do arcano": ("golpe", "golpe", "golpe", "arcano", "tanque", "tanque"),
         "sem tanque": ("golpe", "golpe", "golpe", "arcano", "arcano", "arcano")}


def _bro(place: str, k: int, hp: float = R.HP) -> dict:
    s = petdefense.BOSSES[place]
    return {"k": k, "place": place, "key": s["key"], "label": s["label"], "element": s.get("element"), "role": R.ROLE_OF[place],
            "hp": hp, "hp_max": R.HP, "alive": hp > 0}


def trios() -> list[list[str]]:
    """Os trios da Reunião: um de cada papel, girando pelos lugares de cada papel."""
    by = defaultdict(list)
    for p, role in R.ROLE_OF.items():
        by[role].append(p)
    n = max(len(v) for v in by.values())
    return [[by[role][k % len(by[role])] for role in R.ORDER] for k in range(n)]


def room(slots: tuple, seed: int, level: int = 400, item: int | None = None, leveled: bool = False, place: str = "praia") -> list[dict]:
    rng = random.Random(seed)
    out = []
    for n, b in enumerate(slots):
        el = rng.choice(EQ.ELEMENTS)
        sk = rng.choice(petskills.menu(b))
        r, st, it = make(b, el, level, sk, seed=900 + 31 * seed + n, item=item)
        p = R.brawler(r | {"id": 100 + n}, st, it, AB.NOW, place, leveled) | {"awake": True, "auto_k": n % 3, "build": b}
        out.append(p)
    return out


def _absorbed(rp: dict, builds: list[str], until: float | None = None) -> tuple[float, float]:
    """Dos golpes dos chefões (não as crias nem o combo), os que caíram nos tanques e o total."""
    tank = tot = 0.0
    for h in rp["hits"]:
        if h[1] < 0 or h[1] >= 10 or (until is not None and h[0] > until):
            continue
        for i, dmg in h[3]:  # contados em golpes (o dano depende da guarda de quem leva: o tanque leva menos por golpe)
            tot += 1
            tank += builds[i] == "tanque"
    return tank, tot


def _reunion(job):
    """Uma Reunião inteira: rodada após rodada, a vida dos irmãos passa de uma para a outra, até cair o trio ou o teto."""
    name, slots, seed, cap = job
    trio = trios()[seed % len(trios())]
    pets = room(slots, seed)
    builds = [p["build"] for p in pets]
    hp = [R.HP] * 3
    falls, dealt = Counter(), Counter()
    tank = tot = 0.0
    uses = Counter()
    stunned = 0.0
    rounds = cap
    for rnd in range(cap):
        res = R.fight([dict(p) for p in pets], [k % 3 for k in range(6)], [False] * 6, [_bro(p, k, hp[k]) for k, p in enumerate(trio)],
                      f"grupo:{seed}:{rnd}", 1.0, record=True)
        cur = {b["k"]: 0.0 if b["down"] is not None else max(0.0, b["hp"]) for b in res["bros"]}
        hp = [cur.get(k, 0.0) for k in range(3)]
        for i, p in enumerate(res["pets"]):
            falls[builds[i]] += p["falls"]
            dealt[builds[i]] += sum(p["dealt"])
        a_, b_ = _absorbed(res["replay"], builds)
        tank, tot = tank + a_, tot + b_
        uses += Counter({k[4:]: v for k, v in res["log"].items() if k.startswith("hab:")})
        stunned += res["log"].get("chefão atordoado", 0.0)
        if all(h <= 0 for h in hp):
            rounds = rnd + 1
            break
    return name, seed, rounds, rounds < cap or all(h <= 0 for h in hp), dict(falls), dict(dealt), tank / max(1.0, tot), dict(uses), stunned


def part_grupo(pools, a, out) -> None:
    res = {}
    for name, pool in pools.items():
        jobs = [(v, slots, s, a.teto) for v, slots in SLOTS.items() for s in range(a.sementes)]
        got = defaultdict(list)
        for v, s, rounds, won, falls, dealt, tank, uses, stunned in pool.map(_reunion, jobs, chunksize=1):
            got[v].append((rounds, won, falls, dealt, tank, uses, stunned))
        res[name] = {}
        for v, rows in got.items():
            n = len(rows)
            slots = SLOTS[v]
            per = Counter(slots)
            dealt = Counter()
            falls = Counter()
            uses = Counter()
            for r_ in rows:
                dealt += Counter(r_[3])
                falls += Counter(r_[2])
                uses += Counter(r_[5])
            total = sum(dealt.values()) or 1.0
            rounds = sum(r_[0] for r_ in rows)
            res[name][v] = {"rodadas": statistics.mean(r_[0] for r_ in rows), "vence": sum(r_[1] for r_ in rows) / n,
                            "vence_3": sum(r_[1] and r_[0] <= 3 for r_ in rows) / n,
                            "quedas_h": {b: 3600 * falls[b] / (per[b] * rounds * petdefense.LEVEL_TIME) for b in per},
                            "parte": {b: dealt[b] / total / per[b] for b in per}, "tanque_segura": statistics.mean(r_[4] for r_ in rows),
                            "usos_rodada": {k: x / rounds for k, x in uses.items()}, "atordoado_rodada": sum(r_[6] for r_ in rows) / rounds}
    out["grupo"] = res
    print(f"\n== a Reunião (P4): a sala de seis no 400, {a.sementes} Reuniões por sala, o teto de {a.teto} rodadas; sem → com as habilidades")
    for v in SLOTS:
        x, y = res["sem"][v], res["com"][v]
        print(f"   {v:26} rodadas {x['rodadas']:.1f}→{y['rodadas']:.1f} · vence {x['vence']:.0%}→{y['vence']:.0%} (em até 3: {x['vence_3']:.0%}→{y['vence_3']:.0%})"
              f" · o tanque segura {x['tanque_segura']:.0%}→{y['tanque_segura']:.0%}"
              f" · quedas/h por bichinho " + ", ".join(f"{b} {x['quedas_h'][b]:.1f}→{y['quedas_h'][b]:.1f}" for b in BUILDS if b in x["quedas_h"])
              + " · a parte de cada um " + ", ".join(f"{b} {x['parte'][b]:.0%}→{y['parte'][b]:.0%}" for b in BUILDS if b in x["parte"]))
    y = res["com"]["2·2·2"]
    print("   na sala de sempre, os usos por rodada: " + ", ".join(f"{k} {x:.1f}" for k, x in sorted(y["usos_rodada"].items()))
          + f"; o chefão atordoado {y['atordoado_rodada']:.1f} s por rodada")


def _window(job):
    """A janela do tanque: uma rodada, a hora em que cada irmão cai e o que o tanque fez antes."""
    ctx, item, seed = job
    if ctx == "evento":
        place = list(R.ROLE_OF)[seed % len(R.ROLE_OF)]
        pets = room(SLOTS["2·2·2"], seed, item=item, leveled=True, place=place)
        res = R.fight([dict(p) for p in pets], [0] * 6, [False] * 6, [_bro(place, 0)], f"janela:{seed}", 1.0, record=True,
                      event=R.solo_event(place, {"keys": []}, 1, False))
        hp = petdefense.event_hp(place)
        # o evento não cai na rodada: o segundo em que a sala de seis tira a vida dele, pelos pontos da conta côncava de cada conta
        per_s = petdefense.free_points(sum(sum(p["dealt"]) for p in res["pets"]) / 6) * 6 / max(1.0, res["t"])
        downs = [hp / per_s if per_s else None]
    else:
        trio = trios()[seed % len(trios())]
        pets = room(SLOTS["2·2·2"], seed, item=item)
        res = R.fight([dict(p) for p in pets], [k % 3 for k in range(6)], [False] * 6, [_bro(p, k) for k, p in enumerate(trio)],
                      f"janela:{seed}", 1.0, record=True)
        downs = [d[0] for d in res["replay"]["bro_downs"]]
    builds = [p["build"] for p in pets]
    first = min(downs) if downs and downs[0] is not None else None
    firsts = {}
    for s in res["replay"].get("skills", []):
        if builds[s[1]] == "tanque":
            firsts.setdefault(s[2], s[0])
    tank, tot = _absorbed(res["replay"], builds, first)
    return ctx, item, seed, first, firsts, tank / max(1.0, tot), res["t"]


def part_janela(pools, a, out) -> None:
    res = {}
    items = [None] + [int(x) for x in a.itens.split(",")]
    pool = pools["com"]
    jobs = [(ctx, it, s) for ctx in ("evento", "reuniao") for it in items for s in range(a.sementes)]
    got = defaultdict(list)
    for ctx, it, s, first, firsts, share, t in pool.map(_window, jobs, chunksize=1):
        got[ctx, it].append((first, firsts, share, t))
    print("\n== a janela do tanque (P5): a primeira queda de um chefão, o primeiro uso de cada habilidade do tanque e o quanto ele segurou antes")
    for (ctx, it), rows in got.items():
        downs = [r_[0] for r_ in rows if r_[0] is not None]
        fs = defaultdict(list)
        for r_ in rows:
            for k, v in r_[1].items():
                fs[k].append(v)
        before = {k: sum(1 for r_ in rows if r_[0] is not None and k in r_[1] and r_[1][k] <= r_[0])
                  / max(1, sum(1 for r_ in rows if r_[0] is not None and k in r_[1])) for k in fs}  # das rodadas em que ela saiu
        key = f"{ctx}/{it or 'faixa'}"
        res[key] = {"queda_mediana": statistics.median(downs) if downs else None, "cai_na_rodada": len(downs) / len(rows),
                    "primeiro_uso": {k: statistics.median(v) for k, v in fs.items()}, "usa_antes_da_queda": before,
                    "tanque_segura": statistics.mean(r_[2] for r_ in rows)}
        q = res[key]
        print(f"   {key:22} a primeira queda: {('%.0f s' % q['queda_mediana']) if q['queda_mediana'] else 'não cai'} (cai na rodada {q['cai_na_rodada']:.0%})"
              f" · o primeiro uso: " + ", ".join(f"{k} {v:.0f} s" for k, v in sorted(q["primeiro_uso"].items()))
              + " · usa antes da queda: " + ", ".join(f"{k} {v:.0%}" for k, v in sorted(before.items()))
              + f" · o tanque segura {q['tanque_segura']:.0%}")
    out["janela"] = res


def _real(job):
    """A sala de verdade (os seis bichinhos vivos de nível mais alto, numa cópia do banco) na Reunião: o jogo de hoje (`hoje`), a
    árvore e a garra da v2 sem as habilidades nos chefões (`arvore`) e com elas (`v2`)."""
    import sqlite3
    from cardline import petgear, pettalents
    banco, now, mode, seed = job
    if mode != "hoje":
        petskills.enable()
        if mode == "arvore":
            petfighter._skill = lambda f: {}
    con = sqlite3.connect(f"file:{banco}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    rows = []
    for r in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} ORDER BY id").fetchall():
        st = pet._open(r, now)
        if not st["dead"]:
            rows.append((r, dict(st, sleep_until=0.0, trip=None), petgear.worn(con, r["id"])))
    strong = sorted(rows, key=lambda x: -x[1].get("level", 0))[:6]
    room_ = [R.brawler(r, st, it, now, "praia", level=False) | {"awake": True, "auto_k": k % 3, "build": pettalents.lean(st) or "outro"}
             for k, (r, st, it) in enumerate(strong)]
    trio = trios()[seed % len(trios())]
    res = R.fight([dict(p) for p in room_], [k % 3 for k in range(len(room_))], [False] * len(room_), [_bro(p, k) for k, p in enumerate(trio)],
                  f"real:{seed}", 1.0, record=True)
    downs = sorted(d[0] for d in res["replay"]["bro_downs"])
    tank = {}
    for x in res["replay"].get("skills", []):
        if room_[x[1]]["build"] == "tanque":
            tank.setdefault(x[2], x[0])
    return mode, seed, downs, tank, [p.get("skill", {}).get("key") if p.get("skill") else None for p in room_]


def part_real(pools, a, out) -> None:
    if not a.banco:
        raise SystemExit("a parte real pede --banco (uma cópia: scripts/bichinho_v2_igual.py copia) e --now")
    res = {}
    print(f"\n== a sala de verdade na Reunião (os seis de nível mais alto, {a.sementes} rodadas, uma por trio): a primeira queda e o trio inteiro")
    with ProcessPoolExecutor(1) as one:  # cada modo num processo novo: a chave muda o módulo
        for mode in ("hoje", "arvore", "v2"):
            rows = [one.submit(_real, (a.banco, float(a.now), mode, s)).result() for s in range(a.sementes)] if mode == "hoje" else None
            if rows is None:
                with ProcessPoolExecutor(1) as fresh:
                    rows = list(fresh.map(_real, [(a.banco, float(a.now), mode, s) for s in range(a.sementes)]))
            first = [r_[2][0] for r_ in rows if r_[2]]
            trio = [r_[2][-1] for r_ in rows if len(r_[2]) == 3]
            tank = defaultdict(list)
            for r_ in rows:
                for k, v in r_[3].items():
                    tank[k].append(v)
            res[mode] = {"primeira": statistics.median(first) if first else None, "com_queda": len(first) / len(rows),
                         "trio": statistics.median(trio) if trio else None, "trio_cai": len(trio) / len(rows),
                         "tanque": {k: statistics.median(v) for k, v in tank.items()}, "habilidades": rows[0][4]}
            q = res[mode]
            print(f"   {mode:7} a primeira queda {q['primeira'] or 0:.0f} s (em {q['com_queda']:.0%}) · o trio inteiro {q['trio'] or 0:.0f} s"
                  f" (em {q['trio_cai']:.0%}) · o primeiro uso do tanque: " + (", ".join(f"{k} {v:.0f} s" for k, v in q["tanque"].items()) or "—")
                  + f" · as habilidades: {q['habilidades']}")
    out["real"] = res


PARTS = {"defesa": part_defesa, "imune": part_imune, "grupo": part_grupo, "janela": part_janela, "real": part_real}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("parts", nargs="+", choices=list(PARTS))
    p.add_argument("--niveis-defesa", default="900,1900")
    p.add_argument("--sementes", type=int, default=12)
    p.add_argument("--teto", type=int, default=36, help="as rodadas da Reunião (uma hora de rodadas de 100 s)")
    p.add_argument("--itens", default="3920,5880", help="os itens mais altos na janela do tanque (o da faixa é 1.960)")
    p.add_argument("--ajuste", action="append", default=[], help="CHAVE=VALOR em `petpower.V2` (sobra=0, garra_inicio=1)")
    p.add_argument("--procs", type=int, default=7)
    p.add_argument("--banco", help="a parte real: uma cópia do banco (só lendo)")
    p.add_argument("--now", help="a parte real: o instante")
    p.add_argument("--saida")
    a = p.parse_args()
    a.niveis_defesa = [int(x) for x in a.niveis_defesa.split(",")]
    AJUSTE.update({k: float(v) for k, _, v in (x.partition("=") for x in a.ajuste)})
    out = json.loads(Path(a.saida).read_text()) if a.saida and Path(a.saida).exists() else {}
    o = opts()
    with ProcessPoolExecutor(a.procs, initializer=_install, initargs=(o, False)) as sem, \
            ProcessPoolExecutor(a.procs, initializer=_install, initargs=(o, True)) as com:
        pools = {"sem": sem, "com": com}
        for part in a.parts:
            PARTS[part](pools, a, out)
            if a.saida:
                Path(a.saida).write_text(json.dumps(out, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
