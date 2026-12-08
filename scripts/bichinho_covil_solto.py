"""O chamado do covil na luta solta (07/12/2026): o cerco de hoje contra a luta solta, bichinho a bichinho e chefão a
chefão, com o motor do jogo, e a régua do grau (`petreunion.LAIR_DMG`, `LAIR_HP` e `LAIR_DPS`).

    uv run python scripts/bichinho_covil_solto.py --banco ~/cardline/data/cardline.db                # as tabelas, com as constantes do jogo
    uv run python scripts/bichinho_covil_solto.py --banco ~/cardline/data/cardline.db --calibrar     # mede os três números e usa os medidos
    uv run python scripts/bichinho_covil_solto.py --banco ~/cardline/data/cardline.db --calibrar --grupo
    uv run python scripts/bichinho_covil_solto.py --banco ~/cardline/data/cardline.db --rainha [--vida-rainha 260]

- **O cerco (hoje):** a rodada da luta ao vivo do chamado (`petdefense.simulate` com `siege` e `shared`), o bichinho com o
  kit de verdade (`fighter`, "pvm") e o golpe do chefão no nível do grau (`boss_strike`); a vida cai o que ele faz o chefão
  sentir (`boss_felt`). É a conta que mediu o `petlair.SIEGE_K` (`scripts/bichinho_covil.py`).
- **A solta:** `petreunion.fight` com o chefão de evento sozinho e a régua do grau (`solo_event(..., lair_ref)`), o
  bichinho nivelado (`brawler`) com a força de verdade (`force`), e a vida cai `petlive.free_points`, com a vida do grau
  (`petlair.tier_hp`).
- **A luta inteira:** a vida cai de terço em terço, e cada terço é lutado na fase dele (no cerco, o ritmo do golpe e o
  "ferido"; na solta, a fúria): as rodadas são a soma dos três terços, cada um pela média de `--sementes` rodadas.
- **Os graus:** a beira (o grau mais alto que ele derruba sozinho no cerco dentro da hora, `petlair.STAY`), a beira + 1 e a
  beira + 2 (abaixo do grau: o golpe do chefão derruba), e o grau do muro dele (`scripts/bichinho_muro.py`, no lugar dele).
- **Com `--calibrar`:** `LAIR_DMG` e a vida da régua são a força (o dano por segundo em vezes o do nivelado, e a vida que o
  golpe do cerco sente), em vidas do monstrinho do nível, de quem derruba o grau em `petlair.ROUNDS` rodadas no cerco (a
  mediana de `força × SIEGE_K ÷ o que ele faz o chefão sentir numa rodada`); o `LAIR_HP` é essa vida vezes o fator que
  aproxima as quedas por rodada na beira e nos dois graus acima das do cerco; e o `LAIR_DPS` iguala a mediana das rodadas
  na beira (solta ÷ cerco = 1).
- **Com `--grupo`:** os vizinhos na beira (de dois e de três) e o mais forte com o mais fraco; com `--grupos A*2,B+C` (o número de cada bichinho), os
  que você escolher (`A*2` é o mesmo bichinho em duas contas: o grupo de forças iguais). Na beira do mais forte e na
  seguinte: as rodadas do grupo e as do forte sozinho, as quedas e a parte de cada um, no cerco e na solta.
- **Com `--rainha`** (07/12/2026): a Rainha das Doze no cerco de hoje (o poder arcano dela, a imunidade e as fases) contra a
  luta solta (a forma de cada fase, a régua do nível dela), com cada bichinho levado ao ponto de projeto dela (`queen_point`:
  a mesma build, a força que dá o dano do #12 com tudo no teto), nas 990 ordens de três formas; `--times "A;A+B/0"`
  escolhe os times (`105/0` é ele sem dano, o tanque que só segura) e `--vida-rainha N` experimenta a vida dela na solta.
- **Com `--forca cerco`:** o dano de verdade medido no cerco (o kit de verdade ÷ o nivelado, sem o golpe dele) no lugar do
  de `petreunion.force`. Medido em 07/12/2026, espalha mais a razão (49% dos pares entre a metade e o dobro, contra 55%).

O que fica de fora: as mecânicas da semana e o Furioso (as duas lutas sem elas), o nível da sala no cerco (1, como a régua do
`SIEGE_K`: as gosmas da Gosmatriz nascem pequenas), a chegada aos poucos, o sono e a fome no meio da hora. Abre o banco só
para ler (`mode=ro`). O bichinho aparece pelo número, nunca pelo nome do dono.
"""

from __future__ import annotations

import argparse
import copy
import math
import sqlite3
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from cardline import pet, petgear, petlair, petlive, pettalents  # noqa: E402
from cardline import petdefense as D  # noqa: E402
from cardline import petreunion as R  # noqa: E402

L = D.LEVEL_TIME
CAP = petlair.STAY / L  # as rodadas da hora do chamado
NO_AFF = {"keys": []}
SEEDS = [2]
FORCE = ["jogo"]  # com `--forca cerco`, o dano de verdade medido no cerco no lugar do do jogo (`petreunion.force`)
HP_GRID = (.03, .1, .2, .3, .5, 1.0, 3.0, 10.0, 30.0)  # os fatores do `LAIR_HP` que a calibração experimenta


# --- os bichinhos ---------------------------------------------------------------------------------

class Pet:
    """Um bichinho do banco: o lutador do cerco (o kit de verdade) e o da solta (o nivelado, com a força), por lugar."""

    def __init__(self, row: dict, state: dict, items: list, now: float, level: int):
        self.row, self.state, self.items, self.now, self.level = row, state, items, now, level
        self.id, self.user = row["id"], row["user_id"]
        self.home = row["place"] if row["place"] in petlair.bosses() else "praca"
        self.lean = pettalents.lean(state) or "-"
        self.k, self.kd = 1.0, 1.0  # a força levada a outro ponto (`scaled`): o dano, o poder e a vida, vezes `k`; o dano, mais `kd`
        self._c: dict = {}

    def siege(self, place: str) -> dict:
        if ("c", place) not in self._c:
            self._c["c", place] = D.fighter(self.row, self.state, self.items, self.now, False, place, "pvm")
        f = self._c["c", place]
        kd = self.k * self.kd
        return f if self.k == self.kd == 1 else dict(f, dmg=f["dmg"] * kd, splash=f["splash"] * kd, hp=f["hp"] * self.k)

    def scaled(self, k: float, kd: float = 1.0) -> "Pet":
        """O mesmo bichinho com a força (o dano, o poder e a vida) vezes `k`, nas duas lutas: a mesma build, noutro ponto. `kd`
        mexe só no dano (o tanque que só segura)."""
        twin = Pet(self.row, self.state, self.items, self.now, self.level)
        twin._c = {key: v for key, v in self._c.items() if key[0] in ("c", "s")}
        twin.k, twin.kd = self.k * k, self.kd * kd
        return twin

    def free(self, place: str) -> dict:
        if ("s", place) not in self._c:
            m = R.brawler(self.row, self.state, self.items, self.now, place) | {"awake": True}
            m["force"] = R.force(self.row, self.state, self.items, self.now, place)
            if FORCE[0] == "cerco":  # o dano medido no cerco: o kit de verdade ÷ o nivelado, na mesma luta, sem o golpe dele
                lev = D.fighter(self.row, self.state, self.items, self.now, False, place, "evento")
                m["force"] = [siege_felt(place, self.siege(place)) / siege_felt(place, lev), m["force"][1]]
            self._c["s", place] = m
        m = self._c["s", place]
        return m if self.k == self.kd == 1 else dict(m, force=[m["force"][0] * self.k * self.kd, m["force"][1] * self.k])

    def clone(self, k: int) -> "Pet":
        """O mesmo bichinho com outro número e outra conta (k = 0 é ele mesmo)."""
        if not k:
            return self
        twin = Pet(dict(self.row, id=self.id + 100_000 * k, user_id=self.user + 100_000 * k), self.state, self.items, self.now, self.level)
        twin._c = {key: v for key, v in self._c.items() if key[0] in ("edge", "wall")}
        return twin

    def wall(self) -> int:
        if "wall" not in self._c:
            import bichinho_muro
            self._c["wall"] = bichinho_muro.wall(self.home, bichinho_muro.fighter(self.row, self.state, self.items, self.now, self.home))
        return self._c["wall"]


def load(db: str, now: float, level_min: int, everyone: bool) -> list[Pet]:
    """Os bichinhos vivos de nível `level_min` para cima, fora do rancho (com `everyone`, também os de lá), acordados."""
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    out = []
    for row in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} ORDER BY id").fetchall():
        st = pet._open(row, now)
        if st.get("dead") or (row["place"] in (None, "rancho") and not everyone):
            continue
        lvl = pet.level_of(st.get("xp", 0))
        if lvl < level_min:
            continue
        st = copy.deepcopy(st)
        st["sleep_until"] = 0.0
        st.pop("trip", None)
        out.append(Pet(dict(row), st, petgear.worn(con, row["id"]), now, lvl))
    return out


# --- as duas lutas --------------------------------------------------------------------------------

def siege_round(place: str, pets: list[Pet], tier: int, phase: int, seed: int) -> tuple[list[float], list[int]]:
    """Uma rodada do cerco de hoje: o quanto cada bichinho tira da vida do grau e as quedas dele."""
    spec = D.BOSSES[place]
    ev = {"skill": spec["skill"], "key": spec["key"], "phase": phase, "element": spec.get("element")} | D.boss_strike(spec["key"], petlair.level(tier))
    res = D.simulate(place, 1, [p.siege(place) for p in pets], event=ev, siege=True, seed=f"covil-solto:{seed}", shared=True)
    felt = [D.boss_felt(spec, phase, NO_AFF, b["combo"], b["by"] or None, b["solo"]) for b in res["by_post"]]
    return felt, [b["falls"] for b in res["by_post"]]


def siege_felt(place: str, f: dict) -> float:
    """O quanto um lutador faz o chefão sentir numa rodada do cerco, sem o golpe dele (sem quedas), na fase 1."""
    spec = D.BOSSES[place]
    ev = {"skill": spec["skill"], "key": spec["key"], "phase": 1, "element": spec.get("element")}
    out = []
    for s in range(SEEDS[0]):
        b = D.simulate(place, 1, [f], event=ev, siege=True, seed=f"covil-forca:{s}", shared=True)["by_post"][0]
        out.append(D.boss_felt(spec, 1, NO_AFF, b["combo"], b["by"] or None, b["solo"]))
    return statistics.fmean(out) or 1.0


def free_round(place: str, pets: list[Pet], tier: int, phase: int, seed: int) -> tuple[list[float], list[int]]:
    """Uma rodada da solta: o quanto cada bichinho tira da vida do grau (`petlive.free_points`) e as quedas dele."""
    spec = D.BOSSES[place]
    ev = R.solo_event(place, NO_AFF, phase, False, R.lair_ref(petlair.level(tier)))
    bros = [{"k": 0, "slot": 0, "place": place, "key": spec["key"], "label": spec["label"], "element": spec.get("element"),
             "role": R.ROLE_OF[place], "hp": 1.0, "hp_max": 1.0, "alive": True, "power": 1.0}]
    members = [p.free(place) for p in pets]
    n = len(members)
    res = R.fight(members, [0] * n, [True] * n, bros, f"covil-solto:{seed}", 1.0, L, event=ev)
    a = {"pets": members, "crowd": n, "event": ev, "hp_max": petlair.tier_hp(place, tier)}
    total = sum(petlive.free_points(a, res, L).values())  # a conta do jogo (por conta); a parte de cada bichinho, na mesma proporção
    dealt = [sum(r["dealt"]) for r in res["pets"]]
    whole = sum(dealt) or 1.0
    return [total * d / whole for d in dealt], [r["falls"] for r in res["pets"]]


def course(fn, place: str, pets: list[Pet], tier: int) -> dict:
    """A luta inteira no grau: as rodadas até a vida acabar (de terço em terço, cada terço na fase dele), as quedas por
    rodada e a parte de cada bichinho."""
    H = petlair.tier_hp(place, tier)
    rounds, falls, parts = 0.0, [0.0] * len(pets), [0.0] * len(pets)
    for phase in (1, 2, 3):
        got = [fn(place, pets, tier, phase, s) for s in range(SEEDS[0])]
        each = [statistics.fmean(g[0][i] for g in got) for i in range(len(pets))]
        fell = [statistics.fmean(g[1][i] for g in got) for i in range(len(pets))]
        team = sum(each)
        if team <= 0:
            return {"rounds": math.inf, "falls": fell, "parts": [0.0] * len(pets)}
        r = H / 3 / team
        rounds += r
        falls = [f + x * r for f, x in zip(falls, fell)]
        parts = [p + x * r for p, x in zip(parts, each)]
    return {"rounds": rounds, "falls": [f / rounds for f in falls], "parts": [p / H for p in parts]}


def edge(place: str, p: Pet) -> int:
    """A beira no cerco: o grau mais alto que ele derruba sozinho dentro da hora (a fase 1, como `scripts/bichinho_covil.py`).
    0 se nem o grau I cai."""
    if ("edge", place) not in p._c:
        p._c["edge", place] = _edge(place, p)
    return p._c["edge", place]


def _edge(place: str, p: Pet) -> int:
    def ok(t: int) -> bool:
        d = siege_round(place, [p], t, 1, 0)[0][0]
        return d > 0 and petlair.tier_hp(place, t) / d <= CAP
    if not ok(1):
        return 0
    lo, hi = 1, 2
    while ok(hi):
        lo, hi = hi, hi * 2
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if ok(mid) else (lo, mid)
    return lo


# --- as tabelas -----------------------------------------------------------------------------------

def q(x: float) -> str:
    """Um número de rodadas ou uma razão, curto."""
    if x == math.inf:
        return "∞"
    if x >= 1e4 or (0 < x < .01):
        return f"{x:.0e}"
    return f"{x:.2f}" if x < 10 else f"{x:.0f}"


def spread(xs: list[float]) -> str:
    xs = [x for x in xs if 0 < x < math.inf]
    if not xs:
        return "-"
    return f"{q(statistics.median(xs))} ({q(min(xs))}–{q(max(xs))})"


def tiers(xs: list[int]) -> str:
    """A beira de um bichinho nos chefões: um número só, ou o menor e o maior."""
    return str(min(xs)) if min(xs) == max(xs) else f"{min(xs)}–{max(xs)}"


def solo(pets: list[Pet], places: list[str], extra: int = 2) -> list[dict]:
    """Cada bichinho sozinho contra cada chefão, na beira e acima dela, e no grau do muro."""
    rows = []
    for p in pets:
        wall = p.wall()
        tw = (wall - petlair.FIRST) // petlair.STEP + 1
        for place in places:
            te = edge(place, p)
            tiers = {"beira": max(1, te)} | {f"beira+{k}": max(1, te) + k for k in range(1, extra + 1)}
            if 1 <= tw < max(1, te):
                tiers["muro"] = tw
            r = {"pet": p, "place": place, "edge": te, "wall": wall, "tw": tw}
            for name, t in tiers.items():
                c, s = course(siege_round, place, [p], t), course(free_round, place, [p], t)
                r[name] = {"tier": t, "siege": c["rounds"], "free": s["rounds"], "fs": c["falls"][0], "ff": s["falls"][0],
                           "ratio": s["rounds"] / c["rounds"] if c["rounds"] < math.inf and s["rounds"] < math.inf else math.nan}
            rows.append(r)
    return rows


def free_edge(place: str, p: Pet, start: int) -> int:
    """A beira na solta, perto da do cerco: o grau mais alto que ele derruba sozinho dentro da hora (a fase 1)."""
    def ok(t: int) -> bool:
        d = free_round(place, [p], t, 1, 0)[0][0]
        return d > 0 and petlair.tier_hp(place, t) / d <= CAP
    t = max(1, start)
    if not ok(t):
        while t > 1 and not ok(t - 1):
            t -= 1
        return t - 1 if t > 1 else 0
    while ok(t + 1):
        t += 1
    return t


def report(rows: list[dict], pets: list[Pet], places: list[str]) -> None:
    keys = ["beira", "beira+1", "beira+2", "muro"]
    print("\n## Cada bichinho (a mediana dos chefões, e o menor e o maior entre parênteses)\n")
    print("as rodadas para derrubar o grau sozinho, no cerco e na solta, e a razão (solta ÷ cerco); as quedas por rodada na luta inteira\n")
    print(f"{'bichinho':>8} {'nível':>5} {'trilha':<7} {'muro':>5} {'beira':>5} | {'cerco':>6} {'solta':>6} {'razão':<18} | "
          f"{'quedas beira':>13} {'beira+1':>11} {'beira+2':>11} | {'razão no muro':<18}")
    for p in pets:
        mine = [r for r in rows if r["pet"] is p]
        e = [r["beira"] for r in mine]
        fall = {k: (statistics.median([r[k]["fs"] for r in mine if k in r] or [0]), statistics.median([r[k]["ff"] for r in mine if k in r] or [0])) for k in keys[:3]}
        muro = [r["muro"]["ratio"] for r in mine if "muro" in r]
        print(f"{'#' + str(p.id):>8} {p.level:>5} {p.lean:<7} {mine[0]['wall']:>5} {tiers([r['edge'] for r in mine]):>5} | "
              f"{q(statistics.median([x['siege'] for x in e])):>6} {q(statistics.median([x['free'] for x in e])):>6} {spread([x['ratio'] for x in e]):<18} | "
              f"{fall['beira'][0]:>5.1f} → {fall['beira'][1]:<5.1f} {fall['beira+1'][0]:>4.1f} → {fall['beira+1'][1]:<4.1f} "
              f"{fall['beira+2'][0]:>4.1f} → {fall['beira+2'][1]:<4.1f} | {spread(muro) if muro else '-':<18}")
    print("\n## Cada chefão (a mediana dos bichinhos que derrubam o grau I)\n")
    print("o tempo na beira em vezes o do chefão do meio do mesmo bichinho (no cerco e na solta), a razão e as quedas\n")
    rel: dict[tuple, float] = {}
    for p in pets:
        mine = [r for r in rows if r["pet"] is p and r["edge"] >= 1]
        for side in ("siege", "free"):
            per = {r["place"]: r["beira"][side] / statistics.median([x["beira"][side] for x in mine]) for r in mine} if mine else {}
            for place, v in per.items():
                rel[p.id, place, side] = v
    print(f"{'chefão':<13} {'defesa':<12} | {'tempo cerco':>11} {'solta':>6} | {'razão na beira':<18} {'beira+1':<18} | {'quedas beira':>13} {'beira+1':>11}")
    for place in places:
        mine = [r for r in rows if r["place"] == place and r["edge"] >= 1]
        if not mine:
            continue
        key = D.BOSSES[place]["key"]
        tc = statistics.median([rel[r["pet"].id, place, "siege"] for r in mine])
        tf = statistics.median([rel[r["pet"].id, place, "free"] for r in mine])
        f0 = (statistics.median([r["beira"]["fs"] for r in mine]), statistics.median([r["beira"]["ff"] for r in mine]))
        f1 = (statistics.median([r["beira+1"]["fs"] for r in mine]), statistics.median([r["beira+1"]["ff"] for r in mine]))
        print(f"{key:<13} {R.defense_kind(key):<12} | {tc:>11.2f} {tf:>6.2f} | {spread([r['beira']['ratio'] for r in mine]):<18} {spread([r['beira+1']['ratio'] for r in mine]):<18} | "
              f"{f0[0]:>5.1f} → {f0[1]:<5.1f} {f1[0]:>4.1f} → {f1[1]:<4.1f}")
    good = [r for r in rows if r["edge"] >= 1]
    print("\n## Cada trilha (bichinho × chefão)\n")
    for lean in sorted({p.lean for p in pets}):
        mine = [r for r in good if r["pet"].lean == lean]
        if mine:
            print(f"- {lean:<7}: a razão na beira {spread([r['beira']['ratio'] for r in mine])}, as quedas na beira+1 "
                  f"{statistics.median([r['beira+1']['fs'] for r in mine]):.1f} → {statistics.median([r['beira+1']['ff'] for r in mine]):.1f}")
    allr = {k: [r[k]["ratio"] for r in good if k in r] for k in keys}
    print("\n## Todos (bichinho × chefão, quem derruba o grau I)\n")
    for k in keys:
        xs = [x for x in allr[k] if x == x]
        if xs:
            inside = sum(1 for x in xs if .5 <= x <= 2) / len(xs)
            band = lambda f: 0 if f < 1 else 1 if f < 5 else 2  # noqa: E731  (quase não cai, cai às vezes, só cai)
            same = [band(r[k]["fs"]) == band(r[k]["ff"]) for r in good if k in r]
            print(f"- {k:<8}: a razão {spread(xs)}; entre a metade e o dobro: {inside:.0%} de {len(xs)}; as quedas na mesma faixa "
                  f"(menos de 1, de 1 a 5, 5 ou mais por rodada): {sum(same) / len(same):.0%}")
    moved = collections_count(good)
    print(f"- a beira na solta (o grau mais alto que cai sozinho na hora) contra a do cerco: {moved}")


def collections_count(rows: list[dict]) -> str:
    diffs = []
    for r in rows:
        fe = free_edge(r["place"], r["pet"], r["edge"])
        diffs.append(fe - r["edge"])
    n = len(diffs)
    same = sum(1 for d in diffs if d == 0)
    up = sum(1 for d in diffs if d > 0)
    down = sum(1 for d in diffs if d < 0)
    return f"a mesma em {same}/{n}, um grau acima em {up}, abaixo em {down} (de {min(diffs):+d} a {max(diffs):+d})"


# --- a calibração ---------------------------------------------------------------------------------

def calibrate(pets: list[Pet], places: list[str]) -> None:
    """Mede `LAIR_DMG` e `LAIR_HP` (a força de quem derruba o grau em `ROUNDS` rodadas no cerco), o fator do `LAIR_HP` que
    aproxima as quedas na beira e nos dois graus acima, e o `LAIR_DPS` que iguala a mediana das rodadas na beira. Grava nas constantes do
    módulo (a solta das tabelas usa os medidos)."""
    unit_d, unit_h, cells = [], [], []
    for p in pets:
        for place in places:
            te = edge(place, p)
            if te < 1:
                continue
            felt = statistics.fmean(siege_round(place, [p], te, 1, s)[0][0] for s in range(SEEDS[0]))
            fd, fh = p.free(place)["force"]
            unit_d.append(fd * petlair.SIEGE_K / felt)
            unit_h.append(fh * petlair.SIEGE_K / felt)
            cells.append((p, place, te))
    R.LAIR_DMG, base_h = statistics.median(unit_d), statistics.median(unit_h)
    print(f"LAIR_DMG = {R.LAIR_DMG:.4g} (a força de dano de quem derruba o grau em {petlair.ROUNDS} rodadas no cerco; "
          f"de {min(unit_d):.3g} a {max(unit_d):.3g} entre bichinho × chefão, {len(unit_d)})")
    print(f"a vida dele: {base_h:.4g} (de {min(unit_h):.3g} a {max(unit_h):.3g})")
    siege_f = {k: statistics.median([course(siege_round, pl, [p], te + k)["falls"][0] for p, pl, te in cells]) for k in (0, 1, 2)}
    print(f"\nas quedas por rodada no cerco (mediana): beira {siege_f[0]:.2f}, beira+1 {siege_f[1]:.2f}, beira+2 {siege_f[2]:.2f}")
    print(f"{'fator':>6} {'LAIR_HP':>9} | {'beira':>6} {'beira+1':>8} {'beira+2':>8}")
    best = None
    for k in HP_GRID:
        R.LAIR_HP = base_h * k
        got = {j: statistics.median([course(free_round, pl, [p], te + j)["falls"][0] for p, pl, te in cells]) for j in (0, 1, 2)}
        err = sum(abs(math.log((got[j] + .1) / (siege_f[j] + .1))) for j in (0, 1, 2))
        print(f"{k:>6g} {R.LAIR_HP:>9.3g} | {got[0]:>6.2f} {got[1]:>8.2f} {got[2]:>8.2f}")
        if best is None or err < best[0]:
            best = (err, k)
    R.LAIR_HP = base_h * best[1]
    R.LAIR_DPS = 1.0
    ratios = [course(free_round, pl, [p], te)["rounds"] / course(siege_round, pl, [p], te)["rounds"] for p, pl, te in cells]
    R.LAIR_DPS = 1 / statistics.median(ratios)
    print(f"\nLAIR_HP = {R.LAIR_HP:.4g} (o fator {best[1]:g}: as quedas na beira, na beira+1 e na beira+2 mais perto das do cerco)")
    print(f"LAIR_DPS = {R.LAIR_DPS:.4g} (a mediana das rodadas na beira, solta ÷ cerco, igual a 1)")


# --- o grupo --------------------------------------------------------------------------------------

def teams(pets: list[Pet], spec: str | None) -> list[list[Pet]]:
    """Os grupos: os de `spec` ("B+C,A+D"), ou os vizinhos na beira (de dois e de três) e o mais forte com o mais
    fraco, entre os que derrubam o grau I. O mais forte vem primeiro."""
    by_id = {p.id: p for p in pets}
    rank = lambda p: statistics.median(edge(pl, p) for pl in petlair.bosses())  # noqa: E731
    if spec:  # "A*2" é o mesmo bichinho duas vezes, em contas diferentes (o grupo de forças iguais)
        out = []
        for t in spec.split(","):
            team = []
            for x in t.split("+"):
                pid, _, n = x.partition("*")
                team += [by_id[int(pid)].clone(k) for k in range(int(n or 1))]
            out.append(sorted(team, key=rank, reverse=True))
        return out
    ranked = sorted([p for p in pets if rank(p) >= 1], key=rank, reverse=True)
    out = [ranked[i:i + 2] for i in range(len(ranked) - 1)] + [ranked[i:i + 3] for i in range(len(ranked) - 2)]
    return out + [[ranked[0], ranked[-1]]] if len(ranked) > 2 else out


def group(pets: list[Pet], places: list[str], spec: str | None) -> None:
    """Cada grupo na beira do mais forte e na seguinte: as rodadas (o grupo e o forte sozinho), as quedas e a parte de cada
    um, no cerco e na solta (a mediana dos chefões)."""
    print("\n## O grupo (a mediana dos chefões; o grau é a beira do mais forte, e a seguinte)\n")
    print(f"{'quem':<16} {'grau':<7} | {'grupo: cerco':>12} {'solta':>7} | {'forte sozinho: cerco':>20} {'solta':>7} | "
          f"{'quedas por rodada (cerco → solta)':<40} | a parte de cada um (cerco → solta)")
    for team in teams(pets, spec):
        for k in (0, 1):
            rs, rf, ss, sf, fs, ff, ps, pf = [], [], [], [], [], [], [], []
            for place in places:
                t = max(1, edge(place, team[0])) + k
                c, s = course(siege_round, place, team, t), course(free_round, place, team, t)
                c0, s0 = course(siege_round, place, team[:1], t), course(free_round, place, team[:1], t)
                rs.append(c["rounds"])
                rf.append(s["rounds"])
                ss.append(c0["rounds"])
                sf.append(s0["rounds"])
                fs.append(c["falls"])
                ff.append(s["falls"])
                ps.append(c["parts"])
                pf.append(s["parts"])
            med = lambda xs, i: statistics.median([x[i] for x in xs])  # noqa: E731
            falls = "  ".join(f"#{p.id} {med(fs, i):.1f}→{med(ff, i):.1f}" for i, p in enumerate(team))
            parts = "  ".join(f"#{p.id} {med(ps, i):.0%}→{med(pf, i):.0%}" for i, p in enumerate(team))
            print(f"{'+'.join('#' + str(p.id) for p in team):<16} {'beira' + ('+1' if k else ''):<7} | {q(statistics.median(rs)):>12} "
                  f"{q(statistics.median(rf)):>7} | {q(statistics.median(ss)):>20} {q(statistics.median(sf)):>7} | {falls:<40} | {parts}")


# --- a Rainha das Doze ----------------------------------------------------------------------------
# `--rainha` (07/12/2026): a Rainha na luta solta contra o cerco de hoje. Os bichinhos do banco ou passam dela num instante ou
# não chegam perto (o grau dela é o do nível 3.270, e cada grau é 37 vezes a vida), então cada um vai ao ponto de projeto dela
# (`scaled`): a força vezes o que leva o dano dele no cerco a `SIEGE_K` vidas do monstrinho do nível dela por rodada (o #12
# com tudo no teto, 23/11/2026: 5 × 10¹⁰⁴), a mesma build. Cada forma (as onze com elemento) em cada fase, com a imunidade e
# sem, dá o quanto o time tira por rodada; a luta inteira é a de cada ordem de três formas (as 990), de terço em terço, os
# primeiros `QUEEN_IMMUNE` segundos de cada fase com a imunidade.

QUEEN_AT = "praca"  # onde ela desce na medida (a forma é que traz o golpe, o papel, o momento e a defesa)
QUEEN_CAP = petlair.QUEEN_STAY / L  # as rodadas das três horas
FREE_ROUNDS = [None]  # com `--vida-rainha N`: a vida dela na solta, em rodadas do nivelado na régua (o cerco fica com o `QUEEN_ROUNDS` de hoje)


def queen_siege(form: str, pets: list[Pet], phase: int, shield: bool, seed: int, arcane: bool = True) -> tuple[list[float], list[int]]:
    """Uma rodada do cerco de hoje contra a Rainha na forma `form`: o quanto cada um tira e as quedas."""
    spec = D.BOSSES[form]
    ev = {"skill": spec["skill"], "key": spec["key"], "phase": phase, "element": spec["element"]}
    if arcane:  # o poder dela: `QUEEN_ARCANE` mordidas do nível dela a cada `QUEEN_EVERY` s, cheio em quem provoca
        ev["arcane"] = D.QUEEN_ARCANE * D.hp_at(petlair.QUEEN_LEVEL) * D.ATK_K
    if shield:
        ev["immune"] = spec["element"]
    res = D.simulate(QUEEN_AT, 1, [p.siege(QUEEN_AT) for p in pets], event=ev, siege=True, seed=f"rainha:{seed}", shared=True)
    boss = dict(spec, immune=spec["element"] if shield else None)
    return ([D.boss_felt(boss, phase, NO_AFF, b["combo"], b["by"] or None, b["solo"]) for b in res["by_post"]],
            [b["falls"] for b in res["by_post"]])


def queen_free(form: str, pets: list[Pet], phase: int, shield: bool, seed: int) -> tuple[list[float], list[int]]:
    """Uma rodada da solta contra a Rainha na forma `form` (o papel, o golpe, o momento e a defesa dele), na régua dela."""
    spec = D.BOSSES[form]
    ref = R.lair_ref(petlair.QUEEN_LEVEL) | {"rounds": FREE_ROUNDS[0] or petlair.QUEEN_ROUNDS}
    ev = R.solo_event(form, NO_AFF, phase, False, ref, [spec["element"], L] if shield else None)
    bros = [{"k": 0, "slot": 0, "place": form, "key": spec["key"], "label": spec["label"], "element": spec["element"],
             "role": R.ROLE_OF[form], "hp": 1.0, "hp_max": 1.0, "alive": True, "power": 1.0}]
    members = [p.free(QUEEN_AT) for p in pets]
    n = len(members)
    res = R.fight(members, [0] * n, [True] * n, bros, f"rainha:{seed}", 1.0, L, event=ev)
    a = {"pets": members, "crowd": n, "event": ev, "hp_max": petlair.queen_hp()}
    total = sum(petlive.free_points(a, res, L).values())
    dealt = [sum(r["dealt"]) for r in res["pets"]]
    whole = sum(dealt) or 1.0
    return [total * d / whole for d in dealt], [r["falls"] for r in res["pets"]]


def queen_point(p: Pet) -> Pet:
    """O bichinho no ponto de projeto da Rainha: a força vezes o que leva o dano dele no cerco (sozinho, sem o poder dela, na
    mediana das formas) a `SIEGE_K` vidas do monstrinho do nível dela por rodada."""
    full = p if p.kd == 1 else p.scaled(1.0, 1 / p.kd)  # o tanque que só segura vai ao ponto pela força inteira dele
    felt = statistics.median(statistics.fmean(queen_siege(f, [full], 1, False, s, False)[0][0] for s in range(SEEDS[0])) for f in D.QUEEN_FORMS)
    return p.scaled(petlair.SIEGE_K * D.hp_at(petlair.QUEEN_LEVEL) / felt)


def bites(p: Pet) -> float:
    """Quantas mordidas de um monstrinho do nível dela ele aguenta no cerco (a vida com a defesa e a guarda)."""
    f = p.siege(QUEEN_AT)
    return f["hp"] * (100 + .5 * f["defense"]) / 100 / (1 - min(.6, f["guard"] + f.get("spell_guard", 0.0))) / (D.hp_at(petlair.QUEEN_LEVEL) * D.ATK_K)


def queen_rates(fn, pets: list[Pet]) -> dict:
    """O quanto o time tira por rodada e as quedas dele, por forma, fase e imunidade (a média das sementes)."""
    out = {}
    for form in D.QUEEN_FORMS:
        for phase in (1, 2, 3):
            for shield in (True, False):
                got = [fn(form, pets, phase, shield, s) for s in range(SEEDS[0])]
                out[form, phase, shield] = (statistics.fmean(sum(g[0]) for g in got), statistics.fmean(sum(g[1]) for g in got))
    return out


def queen_course(rates: dict, forms: tuple) -> tuple[float, float, float]:
    """Uma Rainha com as três formas `forms`: as rodadas até cair, a vida tirada nas três horas e as quedas por rodada."""
    H, win = petlair.queen_hp(), D.QUEEN_IMMUNE / L
    t, done, life3, falls = 0.0, 0.0, None, 0.0
    for i, form in enumerate(forms, 1):
        need = H / 3
        for shield, span in ((True, win), (False, math.inf)):
            r, f = rates[form, i, shield]
            dt = min(span, need / r) if r > 0 else span
            if life3 is None and t + dt >= QUEEN_CAP:
                life3 = (done + r * (QUEEN_CAP - t)) / H
            t, done, need, falls = t + dt, done + r * dt if dt < math.inf else done, need - r * dt if dt < math.inf else need, falls + f * min(dt, 1e9)
            if need <= 1e-9 * H or dt == math.inf:
                break
        if t == math.inf:
            break
    return t, life3 if life3 is not None else 1.0, falls / t if 0 < t < math.inf else math.nan


def queen_teams(pets: list[Pet], spec: str | None) -> list[list[Pet]]:
    """Os times: os de `spec` ("A;A+B;A+C+B/0"; `B/0` é ele sem dano, o tanque que só segura), ou, pela trilha, o
    arcano, o golpe e o tanque sozinhos, em dois e em três, com e sem o tanque."""
    by_id = {p.id: p for p in pets}
    if spec:
        out = []
        for t in spec.split(";"):
            team = []
            for x in t.split("+"):
                pid, _, kd = x.partition("/")
                team.append(by_id[int(pid)] if not kd else by_id[int(pid)].scaled(1.0, max(1e-6, float(kd))))
            out.append(team)
        return out
    lean = lambda k: sorted([p for p in pets if p.lean == k], key=lambda p: -p.level)  # noqa: E731
    arc, gol, tan = lean("arcano"), lean("golpe"), lean("tanque")
    picks = [[arc[0]], [arc[1]], [gol[0]], [tan[0]],
             [arc[0], arc[1]], [arc[0], gol[0]], [arc[0], tan[0]], [gol[0], tan[0]],
             [arc[0], arc[1], gol[0]], [arc[0], gol[0], tan[0]], [arc[1], gol[0], tan[1] if len(tan) > 1 else tan[0]],
             [arc[0], arc[1], gol[0], tan[0]]]
    return [t for t in picks if len({p.id for p in t}) == len(t)]


def queen(pets: list[Pet], spec: str | None) -> None:
    import itertools
    print(f"\n## A Rainha das Doze: o nível {petlair.QUEEN_LEVEL}, {petlair.QUEEN_ROUNDS} rodadas de vida, as três horas são "
          f"{QUEEN_CAP:.0f} rodadas; a imunidade, {D.QUEEN_IMMUNE / L:.0f} rodadas de cada fase\n")
    tag = lambda p: (p.id, p.kd)  # noqa: E731
    point = {tag(p): queen_point(p) for p in {tag(p): p for t in queen_teams(pets, spec) for p in t}.values()}
    print("cada bichinho no ponto de projeto dela (a mesma build, a força levada ao dano do #12 com tudo no teto):")
    for p in point.values():
        print(f"- #{p.id} ({p.lean}, {p.siege(QUEEN_AT)['element']}): a força vezes {p.k:.1e}; aguenta {bites(p):,.0f} mordidas do nível dela "
              f"(o poder dela são {D.QUEEN_ARCANE:g} a cada {D.QUEEN_EVERY:g} s)")
    orders = list(itertools.permutations(D.QUEEN_FORMS, 3))
    print(f"\nas {len(orders)} ordens de três formas; as rodadas (a mediana, e de 10% a 90%), quantas caem nas três horas, a vida tirada "
          f"nas três horas e as quedas do time por rodada\n")
    print(f"{'time':<26} | {'rodadas: cerco':>21} {'solta':>21} | {'cai em 3 h':>11} | {'vida em 3 h':>12} | {'quedas':>11}")
    per_form: dict = {}
    for team in queen_teams(pets, spec):
        members = [point[tag(p)] for p in team]
        rs, rf = queen_rates(queen_siege, members), queen_rates(queen_free, members)
        cs = [queen_course(rs, o) for o in orders]
        cf = [queen_course(rf, o) for o in orders]
        for form in D.QUEEN_FORMS:
            per_form.setdefault(form, []).append((rs[form, 1, False][0], rf[form, 1, False][0], len(team)))

        def band(xs: list[float]) -> str:
            xs = sorted(xs)
            return f"{q(statistics.median(xs))} ({q(xs[len(xs) // 10])}–{q(xs[9 * len(xs) // 10])})"
        name = "+".join(f"#{p.id}{p.lean[0]}" + ("/0" if p.kd < 1 else "") for p in team)
        fall3 = (sum(c[0] <= QUEEN_CAP for c in cs) / len(cs), sum(c[0] <= QUEEN_CAP for c in cf) / len(cf))
        print(f"{name:<26} | {band([c[0] for c in cs]):>21} {band([c[0] for c in cf]):>21} | {fall3[0]:>4.0%} → {fall3[1]:<4.0%} | "
              f"{statistics.median(c[1] for c in cs):>4.0%} → {statistics.median(c[1] for c in cf):<5.0%} | "
              f"{statistics.median(c[2] for c in cs):>4.1f} → {statistics.median(c[2] for c in cf):<4.1f}")
    print("\ncada forma: o tempo na fase 1, sem a imunidade, em vezes o da forma do meio (a mediana dos times)\n")
    print(f"{'forma':<13} {'defesa':<12} {'elemento':<8} | {'cerco':>6} {'solta':>6}")
    rel = {}
    for side in (0, 1):
        for i in range(len(next(iter(per_form.values())))):
            mid = statistics.median(1 / per_form[f][i][side] for f in per_form if per_form[f][i][side] > 0)
            for f in per_form:
                rel.setdefault((f, side), []).append((1 / per_form[f][i][side]) / mid if per_form[f][i][side] > 0 else math.inf)
    for form in D.QUEEN_FORMS:
        key = D.BOSSES[form]["key"]
        print(f"{key:<13} {R.defense_kind(key):<12} {D.BOSSES[form]['element']:<8} | {statistics.median(rel[form, 0]):>6.2f} {statistics.median(rel[form, 1]):>6.2f}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--banco", default="data/cardline.db")
    ap.add_argument("--nivel-min", type=int, default=30)
    ap.add_argument("--todos", action="store_true", help="também os do rancho")
    ap.add_argument("--lugares", help="os chefões, pelo lugar (padrão: os doze)")
    ap.add_argument("--sementes", type=int, default=2, help="as rodadas de cada fase (a média)")
    ap.add_argument("--calibrar", action="store_true")
    ap.add_argument("--grupo", action="store_true")
    ap.add_argument("--grupos", help='os grupos, pelo número dos bichinhos ("B+C,A*2": A*2 é ele duas vezes); padrão: os vizinhos na beira')
    ap.add_argument("--forca", choices=("jogo", "cerco"), default="jogo", help="a força de dano: a do jogo (`petreunion.force`) ou a medida no cerco")
    ap.add_argument("--rainha", action="store_true", help="a Rainha das Doze, no ponto de projeto dela (em vez do covil)")
    ap.add_argument("--times", help='os times da Rainha, pelo número ("A;A+B;A+C+B"); padrão: pela trilha')
    ap.add_argument("--vida-rainha", type=float, help="as rodadas da vida dela na solta (o `petlair.QUEEN_ROUNDS` proposto; o cerco fica com o de hoje)")
    ap.add_argument("--dmg", type=float)
    ap.add_argument("--hp", type=float)
    ap.add_argument("--dps", type=float)
    a = ap.parse_args()
    SEEDS[0] = a.sementes
    FORCE[0] = a.forca
    now = time.time()
    pets = load(a.banco, now, a.nivel_min, a.todos)
    places = a.lugares.split(",") if a.lugares else list(petlair.bosses())
    for name, v in (("LAIR_DMG", a.dmg), ("LAIR_HP", a.hp), ("LAIR_DPS", a.dps)):
        if v is not None:
            setattr(R, name, v)
    if a.rainha:
        FREE_ROUNDS[0] = a.vida_rainha
        queen(pets, a.times)
        return
    print(f"{len(pets)} bichinhos, {len(places)} chefões; o grau: {petlair.ROUNDS} rodadas de quem segura o muro no nível "
          f"({petlair.SIEGE_K:g} vidas de monstrinho por rodada), a hora: {CAP:.0f} rodadas; um grau a mais é "
          f"{D.hp_at(petlair.STEP + 1) / D.hp_at(1):.0f} vezes a vida")
    if a.calibrar:
        calibrate(pets, places)
    print(f"\nas constantes: LAIR_DMG {R.LAIR_DMG:.4g}, LAIR_HP {R.LAIR_HP:.4g}, LAIR_DPS {R.LAIR_DPS:.4g}")
    report(solo(pets, places), pets, places)
    if a.grupo or a.grupos:
        group(pets, places, a.grupos)


if __name__ == "__main__":
    main()
