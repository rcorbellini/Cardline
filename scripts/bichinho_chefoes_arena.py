"""Os chefões de todos na escala da Arena (08/12/2026, a opção A; o dono: "essa escala de grandeza quebra o jogo, mas acho
que opção A pode resolver, mede pra nós"; e da Rainha: "ela deve bater do jeito que ela é").

A força de verdade na régua da defesa cresce 1,088 vezes por nível de item, e os bichinhos ficam a mais de 100 ordens de
grandeza um do outro: o chefão de força fixa serve só a quem está perto dela. A Arena mistura todo mundo com o Poder dos
itens em logaritmo (`petarena.fighter`). Esta régua põe os bichinhos de verdade (as forças e os itens deles, sem nivelar:
`petreunion.brawler(level=False)`) na luta solta dos chefões de todos e compara com a de hoje (nivelada).

    uv run python scripts/bichinho_chefoes_arena.py --banco ~/cardline/data/cardline.db                 # tudo
    uv run python scripts/bichinho_chefoes_arena.py --banco ~/cardline/data/cardline.db --so evento,rainha

- **A ficha:** o dano por segundo e a vida de cada bichinho na luta solta, hoje (nivelado) e na escala da Arena, com a
  força na escala do muro (o perfil do covil ÷ o nivelado, em log10) ao lado.
- **O chefão de evento:** a sala com todos os bichinhos e cada um sozinho, em quatro chefões (um de cada defesa). Os pontos
  de cada conta por rodada são a conta côncava do evento (`petdefense.free_points`, o expoente `FREE_EXPONENT`), com a
  referência da A calibrada para a sala de todos tirar o mesmo de hoje (a vida de cada um, `event_hp`, não muda). O golpe do chefão se
  mede pela vida do bichinho do meio da sala, como hoje.
- **A Reunião:** o trio (`--trio`) contra a sala de todos, no Automático, a luta inteira. Hoje (nivelada, a vida cai o dano
  de verdade, `HP_UNIT`), a A com a mesma conta (a vida recalibrada para a sala de todos levar o mesmo tempo) e a A com a
  conta côncava do evento (cada conta, em cada irmão, por rodada).
- **A Rainha:** os times pelas contas mais fortes (a mais forte, as duas, as três, todas), na escala da Arena, com o golpe
  de tamanho fixo (`mid`: ela bate do jeito que ela é, seja qual for a sala) e a conta côncava. As três formas, com a
  imunidade dos primeiros 20 minutos de cada fase. A vida é a que deixa o time das três mais fortes no limiar das três horas.
- **A estabilidade:** em cada chefão, a sala de todos sem a conta mais forte e com ela em dobro (o "alguém pegou um item a
  mais" exagerado): quanto o tempo muda.

O que fica de fora: as mecânicas da semana, os momentos de cada chefão no evento (entram pela luta), o Berrante, a chegada
aos poucos, o sono e a fome. A sala é a de todos os bichinhos ativos (fora do rancho) de hoje. Lê o banco só para ler
(`mode=ro`). O bichinho aparece pelo número, nunca pelo nome do dono.
"""

from __future__ import annotations

import argparse
import collections
import math
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import copy  # noqa: E402
import sqlite3  # noqa: E402
from dataclasses import dataclass, field  # noqa: E402

from cardline import pet, petgear, pettalents  # noqa: E402
from cardline import petdefense as D  # noqa: E402
from cardline import petlair  # noqa: E402
from cardline import petreunion as R  # noqa: E402


@dataclass
class Pet:
    """Um bichinho do banco, acordado e em casa (até 14/12/2026 vinha do `bichinho_covil_solto.py`, que saiu com o cerco)."""

    row: dict
    state: dict
    items: list
    now: float
    level: int
    lean: str = "-"
    id: int = 0
    user: int = 0
    _c: dict = field(default_factory=dict)


def load(db: str, now: float, level_min: int) -> list[Pet]:
    """Os bichinhos vivos de nível `level_min` para cima, fora do rancho, acordados."""
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    out = []
    for row in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} ORDER BY id").fetchall():
        st = pet._open(row, now)
        if st.get("dead") or row["place"] in (None, "rancho"):
            continue
        lvl = pet.level_of(st.get("xp", 0))
        if lvl < level_min:
            continue
        st = copy.deepcopy(st)
        st["sleep_until"] = 0.0
        st.pop("trip", None)
        out.append(Pet(dict(row), st, petgear.worn(con, row["id"]), now, lvl, pettalents.lean(st) or "-", row["id"], row["user_id"]))
    return out

L = D.LEVEL_TIME
NO_AFF = {"keys": []}
SEEDS = [2]
CROWD = [False]  # a regra da multidão do evento na Rainha (`--multidao`)
CALIBRATE = [False]  # `--calibrar`: mede o `HP_UNIT` e a vida da Rainha
PLACES = ("vulcao", "praia", "pantano", "geleira")  # frágil, anti-golpe, equilibrado, tanque
IMMUNE_ROUNDS = round(D.QUEEN_IMMUNE / L)


def member(p: Pet, place: str, real: bool, k: int = 0) -> dict:
    """O bichinho na luta solta: nivelado (hoje) ou de verdade (a A). `k` faz um gêmeo em outra conta."""
    m = R.brawler(p.row, p.state, p.items, p.now, place, level=not real) | {"awake": True, "seed": p.row["seed"], "st": p.state}
    if k:
        m |= {"pet": m["pet"] + 100_000 * k, "user": m["user"] + 100_000 * k}
    return m


def pts(d: float, ref: float, n: int) -> float:
    """A conta côncava do evento: os pontos de uma conta numa rodada."""
    return (d / ref) ** D.FREE_EXPONENT * D.crowd_k(n) if d > 0 else 0.0


# --- o chefão sozinho (o de evento e a Rainha) --------------------------------------------------

TAKEN: dict[int, list[float]] = collections.defaultdict(list)  # a vida que cada bichinho perdeu por rodada, em vezes a dele (a Rainha)


def solo_round(members: list[dict], place: str, phase: int, seed: int, mid: float | None = None, immune: list | None = None) -> tuple[dict, dict]:
    """Uma rodada do chefão de `place` sozinho: o dano de cada conta (depois da cura dele) e as quedas de cada bichinho."""
    spec = D.BOSSES[place]
    ev = R.solo_event(place, NO_AFF, phase, False, None, immune)
    if mid:
        ev = ev | {"mid": mid}
    bros = [{"k": 0, "slot": 0, "place": place, "key": spec["key"], "label": spec["label"], "element": spec.get("element"),
             "role": R.ROLE_OF[place], "hp": 1.0, "hp_max": 1.0, "alive": True, "power": 1.0}]
    n = len(members)
    res = R.fight(members, [0] * n, [True] * n, bros, f"chefoes-arena:{place}:{phase}:{seed}", 1.0, L, event=ev)
    own: dict[int, float] = collections.defaultdict(float)
    falls = {}
    for m, r in zip(members, res["pets"]):
        own[m["user"]] += sum(r["dealt"]) * res["net"][0]
        falls[m["pet"]] = r["falls"]
        TAKEN[m["pet"]].append(r["taken"] / m["hp_max"])
    return own, falls


def solo_avg(members: list[dict], place: str, mid: float | None = None, immune: list | None = None, phases=(1, 2, 3)) -> tuple[dict, dict]:
    """A média das rodadas nas fases e nas sementes: o dano por conta e as quedas por bichinho."""
    own: dict[int, float] = collections.defaultdict(float)
    falls: dict[int, float] = collections.defaultdict(float)
    n = 0
    for ph in phases:
        for s in range(SEEDS[0]):
            o, f = solo_round(members, place, ph, s, mid, immune)
            for u, d in o.items():
                own[u] += d
            for pid, x in f.items():
                falls[pid] += x
            n += 1
    return {u: d / n for u, d in own.items()}, {pid: x / n for pid, x in falls.items()}


def total(own: dict, ref: float, n: int) -> float:
    return sum(pts(d, ref, n) for d in own.values())


def minutes(hp: float, per_round: float) -> float:
    return hp / per_round * L / 60 if per_round > 0 else math.inf


def fmt_min(m: float, cap: float | None = None) -> str:
    if m == math.inf or (cap and m > 20 * cap):
        return "nunca"
    return f"{m / 60:.1f} h" if m >= 120 else f"{m:.0f} min"


# --- a ficha ---------------------------------------------------------------------------------------

def ficha(pets: list[Pet]) -> None:
    print("\n## A ficha: cada bichinho na luta solta, hoje (nivelado) e na escala da Arena (a A)\n")
    dps = lambda m: m["rate"] * (m["dmg"] + m["splash"] / max(1, m["every"]))  # noqa: E731
    rows = []
    for p in pets:
        lev, real = member(p, "praca", False), member(p, "praca", True)
        lair = R.brawler(p.row, p.state, p.items, p.now, "praca", level=False, profile="covil")  # a escala do muro (o covil)
        rows.append((p, dps(lev), lev["hp_max"], dps(real), real["hp_max"], math.log10(max(dps(lair) / max(dps(lev), 1e-300), 1e-300))))
    med_l = statistics.median(r[1] for r in rows)
    med_r = statistics.median(r[3] for r in rows)
    print(f"{'bichinho':>8} {'nível':>5} {'trilha':<7} | {'hoje: dano/s':>12} {'vida':>7} {'÷ meio':>7} | {'A: dano/s':>11} {'vida':>9} {'÷ meio':>8} | muro (log10)")
    for p, dl, hl, dr, hr, lf in sorted(rows, key=lambda r: r[3]):
        print(f"{'#' + str(p.id):>8} {p.level:>5} {p.lean:<7} | {dl:>12.0f} {hl:>7.0f} {dl / med_l:>7.2f} | {dr:>11.0f} {hr:>9.0f} {dr / med_r:>8.2f} | {lf:>6.1f}")


# --- o chefão de evento ----------------------------------------------------------------------------

def evento(pets: list[Pet], places: list[str]) -> float:
    """Devolve a referência da A (a da conta côncava) que deixa a sala de todos com o mesmo de hoje."""
    print("\n## O chefão de evento\n")
    ref0 = D.FREE_REFERENCE
    cells = {}
    for place in places:
        for real in (False, True):
            room = [member(p, place, real) for p in pets]
            own, falls = solo_avg(room, place)
            solo = {}
            for p, m in zip(pets, room):
                o, f = solo_avg([m], place)
                solo[p.id] = (o.get(m["user"], 0.0), f.get(m["pet"], 0.0))
            cells[place, real] = {"own": own, "falls": falls, "solo": solo, "room": room}
    k = statistics.median(total(cells[pl, True]["own"], ref0, len(pets)) / total(cells[pl, False]["own"], ref0, len(pets)) for pl in places)
    ref_a = ref0 * k ** (1 / D.FREE_EXPONENT)
    print(f"a referência da conta côncava: hoje {ref0:,.0f}; na A, {ref_a:,.0f} (a sala de todos tira o mesmo de hoje, na mediana dos chefões)")
    print(f"a vida: {D.BOSS_HP} pontos vezes a de cada chefão (`EVENT_HP_K`); {len(pets)} bichinhos na sala de todos\n")
    print(f"{'bichinho':>8} {'nível':>5} | {'sozinho hoje':>12} {'na A':>8} | {'parte na sala: hoje':>19} {'A':>6} | {'quedas por rodada na sala: hoje':>31} {'A':>5}")
    for p in sorted(pets, key=lambda p: -p.level):
        sh, sa, ph, pa, fh, fa = [], [], [], [], [], []
        for place in places:
            for real, ref, sol, par, fal in ((False, ref0, sh, ph, fh), (True, ref_a, sa, pa, fa)):
                c = cells[place, real]
                d, _ = c["solo"][p.id]
                sol.append(minutes(D.event_hp(place), pts(d, ref, 1)))
                tot = total(c["own"], ref, len(pets))
                par.append(pts(c["own"].get(p.user, 0.0), ref, len(pets)) / tot if tot else 0.0)
                fal.append(c["falls"].get(p.id, 0.0))
        print(f"{'#' + str(p.id):>8} {p.level:>5} | {fmt_min(statistics.median(sh)):>12} {fmt_min(statistics.median(sa)):>8} | "
              f"{statistics.median(ph):>19.0%} {statistics.median(pa):>6.0%} | {statistics.median(fh):>31.1f} {statistics.median(fa):>5.1f}")
    print("\na sala de todos (o tempo até cair, na mediana dos chefões), e a estabilidade:")
    top = max(pets, key=lambda p: cells[places[0], True]["own"].get(p.user, 0.0))
    for name, real, ref in (("hoje", False, ref0), ("A", True, ref_a)):
        base = statistics.median(minutes(D.event_hp(pl), total(cells[pl, real]["own"], ref, len(pets))) for pl in places)
        alt = []
        for drop in (True, False):
            ts = []
            for pl in places:
                room = [m for m in cells[pl, real]["room"] if m["user"] != top.user] if drop else \
                    cells[pl, real]["room"] + [member(top, pl, real, 1)]
                own, _ = solo_avg(room, pl, phases=(2,))
                ts.append(minutes(D.event_hp(pl), total(own, ref, len(room))))
            alt.append(statistics.median(ts))
        print(f"- {name:<4}: todos {fmt_min(base)}; sem o mais forte (#{top.id}) {fmt_min(alt[0])}; com ele em dobro {fmt_min(alt[1])}")
    return ref_a


# --- a Reunião -------------------------------------------------------------------------------------

OLD_HP_UNIT = 3_330_000.0  # a vida de um irmão de vida 1 na Reunião nivelada (até 08/12/2026)


def reuniao(pets: list[Pet], trio: list[str]) -> None:
    """A Reunião de hoje (nivelada, `OLD_HP_UNIT`) contra a do jogo na A (os de verdade, com o dano pela conta côncava dentro
    da luta, `petreunion.tame`, e a vida `petreunion.HP_UNIT`), na sala de todos, sem a conta mais forte e com ela em dobro.
    Com `--calibrar`, o `HP_UNIT` que leva a sala de todos ao tempo de hoje."""
    print(f"\n## A Reunião dos Filhos: {', '.join(D.BOSSES[b]['label'] for b in trio)}, contra a sala de todos, no Automático\n")

    def run(real: bool, unit: float, room_pets: list, twins: int = 0) -> dict:
        place = trio[0]
        members = [member(p, place, real) for p in room_pets] + ([member(room_pets[0], place, real, 1)] if twins else [])
        if real:
            for m in members:
                m["tame"] = R.tame(m)
        bros = [{"k": k, "slot": k, "place": b, "key": D.BOSSES[b]["key"], "label": D.BOSSES[b]["label"],
                 "element": D.BOSSES[b].get("element"), "role": R.ROLE_OF[b], "hp": R.HP, "hp_max": R.HP, "alive": True, "done": None}
                for k, b in enumerate(trio)]
        crowd = D.crowd_k(len(members))
        share: dict[int, float] = collections.defaultdict(float)
        falls: dict[int, float] = collections.defaultdict(float)
        keep, R.HP_UNIT = R.HP_UNIT, unit  # a vida de dentro da luta (quem cai no meio da rodada) é a mesma
        t, n = 0.0, 0
        try:
            while t < R.STAY * 2 and any(b["alive"] for b in bros):
                alive = [b["k"] for b in bros if b["alive"]]
                aim = []
                for m in members:
                    k = R.ORDER.index(R.auto_role(m["seed"], m["st"], m["pet"] % 100_000))
                    aim.append(next(j for j in list(range(k, 3)) + list(range(k)) if j in alive))
                res = R.fight(members, aim, [True] * len(members), bros, f"chefoes-arena:reuniao:{n}", crowd)
                for b in bros:
                    if not b["alive"]:
                        continue
                    got: dict[int, float] = collections.defaultdict(float)
                    for m, r in zip(members, res["pets"]):
                        got[m["user"]] += r["dealt"][b["k"]] * res["net"][b["k"]] * R.HP * crowd / (unit * R.KITS[b["role"]]["hp"])
                    for u, x in got.items():
                        share[u] += min(x, b["hp"])
                    b["hp"] -= sum(got.values())
                    if b["hp"] <= 0:
                        b.update(hp=0.0, alive=False, done=t + L)
                for m, r in zip(members, res["pets"]):
                    falls[m["pet"]] += r["falls"]
                t += L
                n += 1
        finally:
            R.HP_UNIT = keep
        whole = sum(share.values()) or 1.0
        return {"t": max(b["done"] for b in bros) if all(not b["alive"] for b in bros) else math.inf,
                "share": {u: x / whole for u, x in share.items()}, "falls": {pid: x / max(1, n) for pid, x in falls.items()}}

    base = run(False, OLD_HP_UNIT, pets)
    unit = R.HP_UNIT
    if CALIBRATE[0]:  # a vida que leva a sala de todos ao mesmo tempo de hoje
        lo, hi = unit / 1e3, unit * 1e3
        for _ in range(18):
            x = math.sqrt(lo * hi)
            lo, hi = (lo, x) if run(True, x, pets)["t"] > base["t"] else (x, hi)
        unit = math.sqrt(lo * hi)
        print(f"o HP_UNIT medido: {unit:,.0f} (no jogo, {R.HP_UNIT:,.0f})")
    game = run(True, unit, pets)
    print(f"a vida: hoje {OLD_HP_UNIT:,.0f} no dano nivelado; na A, {unit:,.0f} no dano pela conta côncava (`TAME_REF` {R.TAME_REF:g})\n")
    print(f"{'bichinho':>8} {'nível':>5} | {'parte: hoje':>11} {'A':>6} | {'quedas por rodada: hoje':>23} {'A':>5}")
    for p in sorted(pets, key=lambda p: -p.level):
        print(f"{'#' + str(p.id):>8} {p.level:>5} | {base['share'].get(p.user, 0):>11.0%} {game['share'].get(p.user, 0):>6.0%} | "
              f"{base['falls'].get(p.id, 0):>23.1f} {game['falls'].get(p.id, 0):>5.1f}")
    top = max(pets, key=lambda p: base["share"].get(p.user, 0))
    rest = [p for p in pets if p.user != top.user]
    print(f"\no tempo da sala de todos e a estabilidade (sem o mais forte, #{top.id}, e com ele em dobro):")
    for name, real, u in (("hoje", False, OLD_HP_UNIT), ("A", True, unit)):
        a_ = base["t"] if not real else game["t"]
        b_ = run(real, u, rest)["t"]
        c_ = run(real, u, [top] + rest, twins=1)["t"]
        print(f"- {name:<4}: todos {fmt_min(a_ / 60, R.STAY / 60)}; sem ele {fmt_min(b_ / 60, R.STAY / 60)}; com ele em dobro {fmt_min(c_ / 60, R.STAY / 60)}")


# --- a Rainha --------------------------------------------------------------------------------------

def rainha(pets: list[Pet], ref_a: float, grid: list[float]) -> None:
    forms = [D.queen_form(1, n) for n in (1, 2, 3)]
    print(f"\n## A Rainha das Doze, na escala da Arena, com o golpe de tamanho fixo: as formas {', '.join(D.BOSSES[f]['label'] for f in forms)}\n")
    best: dict[int, Pet] = {}
    for p in pets:  # o bichinho mais forte de cada conta
        if p.user not in best or p.level > best[p.user].level:
            best[p.user] = p
    strength = {}
    for u, p in best.items():
        own, _ = solo_avg([member(p, forms[0], True)], forms[0], phases=(1,))
        strength[u] = own.get(u, 0.0)
    order = sorted(best, key=lambda u: -strength[u])
    teams = [("a mais forte", order[:1]), ("as duas", order[:2]), ("as três", order[:3]), ("todas", order)]
    top3 = [member(best[u], forms[0], True) for u in order[:3]]
    life = statistics.median(m["hp_max"] for m in top3)
    print(f"as contas, da mais forte: {', '.join('#' + str(best[u].id) for u in order)}; a vida do meio das três mais fortes: {life:,.0f}\n")

    def course(team: list[int], mid: float) -> tuple[float, list[float]]:
        """Os pontos por rodada (com e sem a imunidade) em cada fase e as quedas por rodada de cada um."""
        rates, falls = [], collections.defaultdict(list)
        for form in forms:
            members = [member(best[u], form, True) for u in team]
            el = D.BOSSES[form].get("element")
            o_imm, f_imm = solo_avg(members, form, mid, [el, L], phases=(1,))
            o_free, f_free = solo_avg(members, form, mid, None, phases=(2, 3))
            if CROWD[0]:  # com a regra da multidão do evento
                rates.append((total(o_imm, ref_a, len(members)), total(o_free, ref_a, len(members))))
            else:  # a conta do jogo (`petlive.free_points` da Rainha): a côncava com `petlair.QUEEN_REF`, somada
                q = lambda o: sum((d / petlair.QUEEN_REF) ** D.FREE_EXPONENT for d in o.values() if d > 0)  # noqa: E731
                rates.append((q(o_imm), q(o_free)))
            for pid in f_free:
                falls[pid].append((f_imm.get(pid, 0) + 2 * f_free[pid]) / 3)
        return rates, [statistics.fmean(v) for v in falls.values()]

    def hours(rates: list[tuple[float, float]], hp: float) -> float:
        t = 0.0
        for r_imm, r_free in rates:
            part = hp / 3
            first = min(part, r_imm * IMMUNE_ROUNDS)
            t += (first / r_imm if r_imm > 0 else (IMMUNE_ROUNDS if part > 0 else 0)) + ((part - first) / r_free if r_free > 0 else math.inf)
        return t * L / 3600

    who = " ".join(f"#{best[u].id}({best[u].lean[:3]})" for u in order[:3])
    print(f"{'o golpe dela':>14} | {'a vida (pontos)':>15} | " + " | ".join(f"{name:>13}" for name, _ in teams) +
          f" | o time das três, {who}: as quedas por rodada e a vida perdida por rodada (em vidas dele)")
    for g in grid:
        mid = g * life
        TAKEN.clear()
        runs = {name: course(team, mid) for name, team in teams[2:3]}
        lost = [statistics.fmean(TAKEN[best[u].id]) for u in order[:3]]
        runs |= {name: course(team, mid) for name, team in teams if name != "as três"}
        r3 = runs["as três"][0]
        hp = 0.0
        lo, hi = 1e-6, 1e9  # a vida que deixa as três no limiar das três horas
        for _ in range(60):
            hp = math.sqrt(lo * hi)
            lo, hi = (hp, hi) if hours(r3, hp) < petlair.QUEEN_STAY / 3600 else (lo, hp)
        cells = []
        for name, _ in teams:
            h = hours(runs[name][0], hp)
            cells.append(f"{h:>11.1f} h" if h < 30 else f"{'nunca':>13}")
        print(f"{g:>10.1f}× vida | {hp:>15.1f} | " + " | ".join(cells) + f" | {' '.join(f'{x:.1f}' for x in runs['as três'][1])}"
              f" · {' '.join(f'{x:.1f}' for x in lost)}")
    TAKEN.clear()  # a regra do jogo: o golpe `QUEEN_MID` e a vida `QUEEN_POINTS`
    runs = {name: course(team, petlair.QUEEN_MID) for name, team in teams[2:3]}
    lost = [statistics.fmean(TAKEN[best[u].id]) for u in order[:3]]
    runs |= {name: course(team, petlair.QUEEN_MID) for name, team in teams if name != "as três"}
    cells = [f"{h:>11.1f} h" if (h := hours(runs[name][0], petlair.QUEEN_POINTS)) < 30 else f"{'nunca':>13}" for name, _ in teams]
    print(f"{'no jogo':>14} | {petlair.QUEEN_POINTS:>15.1f} | " + " | ".join(cells) + f" | {' '.join(f'{x:.1f}' for x in runs['as três'][1])}"
          f" · {' '.join(f'{x:.1f}' for x in lost)}  (o golpe {petlair.QUEEN_MID:,.0f} = {petlair.QUEEN_MID / life:.1f}× a vida do meio)")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--banco", default="data/cardline.db")
    ap.add_argument("--nivel-min", type=int, default=1)
    ap.add_argument("--so", default="ficha,evento,reuniao,rainha")
    ap.add_argument("--lugares", default=",".join(PLACES))
    ap.add_argument("--trio", default="geleira,pantano,vulcao", help="os três da Reunião, pelo lugar (um de cada papel)")
    ap.add_argument("--golpe", default="1,3,10,30", help="o golpe da Rainha, em vezes a vida do meio das três contas mais fortes")
    ap.add_argument("--sementes", type=int, default=2)
    ap.add_argument("--calibrar", action="store_true", help="mede o HP_UNIT da Reunião na A")
    ap.add_argument("--multidao", action="store_true", help="a Rainha com a regra da multidão do evento (sem ela, o time soma)")
    a = ap.parse_args()
    SEEDS[0] = a.sementes
    CROWD[0] = a.multidao
    CALIBRATE[0] = a.calibrar
    pets = load(a.banco, time.time(), a.nivel_min)
    print(f"{len(pets)} bichinhos ativos (fora do rancho), de {len({p.user for p in pets})} contas")
    parts = a.so.split(",")
    if "ficha" in parts:
        ficha(pets)
    ref_a = D.FREE_REFERENCE
    if "evento" in parts or "rainha" in parts:
        ref_a = evento(pets, a.lugares.split(","))
    if "reuniao" in parts:
        reuniao(pets, a.trio.split(","))
    if "rainha" in parts:
        rainha(pets, ref_a, [float(x) for x in a.golpe.split(",")])


if __name__ == "__main__":
    main()
