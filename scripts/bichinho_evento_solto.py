"""O chefão de evento na luta solta: a régua do cerco de hoje contra a luta solta com um chefão só, pelo tamanho da sala.

O pedido do dono (05/12/2026): o chefão de evento sai do cerco (`petdefense.simulate` com `siege`, os bichinhos parados
nos postos) e passa a lutar na luta solta da Reunião (`petreunion.fight`, todos andando no campo, como na arena), com um
chefão só. A análise está em `docs/bichinho-chefoes-luta.md` ("O chefão de evento na luta solta"). Esta régua mede as duas
lutas com o motor do jogo, rodada a rodada, e acha os números da conta da vida que mantêm o tempo de queda de hoje.

- **A sala:** os bichinhos vivos do banco (só para ler), acordados, em salas de 1, 3, 6 e 10 (a de 10 repete o do meio,
  com outro número: o banco tem nove). Os eventos são as próximas `--por` aparições de cada chefão, com as mecânicas da
  semana sorteadas de verdade (`petlair.roll_affixes(f"evento:{trecho}")`).
- **O cerco (hoje):** a rodada da luta ao vivo (`petlive._run` e `_close_boss`): `simulate(siege, shared)` com o kit do
  evento (`fighter`, "evento"), e cada conta tira `event_points(boss_felt(a parte dela)) × crowd_k(N)` da vida
  (`BOSS_HP`). A fase sai da vida (de terço em terço), e o Furioso vale na segunda metade da estada.
- **A solta (a proposta):** `petreunion.fight` com um irmão só (o papel da lore dele, `ROLE_OF`), os bichinhos como na
  Reunião (`brawler`, nivelados igual). A fase vira a fúria (um irmão caído de mentira por terço perdido e mais um no
  Furioso), sem o "ferido" (a fraqueza ao combo na fase 1). O dano de cada bichinho no chefão passa, contado depois da luta
  pela reprise, pelo momento dele (`MOMENTS`: a casca no que entra, o ataque do momento em quem ele pega e a janela de
  castigo), pela tinta grossa do Kraken (`BOSS_TUNE`), pelas mecânicas da semana e, com as opções, pela casca do chefão,
  pelo kit inteiro da arena e pelo peso de cada tipo de dano. Cada conta tira `(dano / ref) ** exp × crowd_k(N)` da mesma
  vida, e cada queda que o escuro come devolve `--come` segundos do dano da sala na rodada.

Com `--motor` (07/12/2026), a solta é a luta do jogo (`petreunion.fight` com o chefão de evento, `solo_event`): o momento,
a semana, a fase, o `BOSS_TUNE`, o kit inteiro e a defesa de cada chefão (`petreunion.DEFENSE`) já estão nela, e sem `--ref`
e `--exp` a conta é a do jogo (`FREE_REFERENCE`, `FREE_EXPONENT`). Sem `--motor`, fica o protótipo de 05/12 (o momento e a
semana contados depois da luta, pela reprise), com as opções dele.

O que ficou de fora: a chegada aos poucos (a sala está inteira desde o começo), o troféu da Arena, o Berrante, o sono e
a fome no meio da estada.

    uv run python scripts/bichinho_evento_solto.py --motor --chefoes --builds          # o jogo de agora contra o cerco
    uv run python scripts/bichinho_evento_solto.py --motor --calibrar --expoentes .3,.33,.35
    uv run python scripts/bichinho_evento_solto.py --motor --builds --defesa kraken=0:.9,golem=400:.85   # outra defesa
"""

from __future__ import annotations

import argparse
import collections
import contextlib
import math
import sqlite3
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import pet, petarena, petgear, petlair, petpower
from cardline import petdefense as D
from cardline import petreunion as R

DB = "data/cardline.db"  # só para ler (`mode=ro`); de um worktree, passe `--db` com o do diretório principal
ROUNDS = int(D.BOSS_STAY // D.LEVEL_TIME)  # as rodadas da estada (3 h)
LONG = 6 * ROUNDS  # até onde a conta anda sem o corte da estada (para medir quem não derruba em 3 h)
CENTER = 1  # o chefão sozinho fica no meio do campo (o irmão do meio)


# --- os bichinhos ---------------------------------------------------------------------------------

def load(db: str, now: float) -> list[tuple]:
    """Os bichinhos vivos (fora do salão e da reserva), acordados e fora da expedição, com os itens que vestem."""
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    out = []
    for row in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} ORDER BY id"):
        st = pet._open(row, now)
        if st.get("dead"):
            continue
        st["sleep_until"], st["trip"] = 0, None
        out.append((dict(row), st, petgear.worn(con, row["id"])))
    return out


def clone(entry: tuple, k: int) -> tuple:
    """O mesmo bichinho com outro número e outra conta (para a sala de 10)."""
    row, st, gear = entry
    return dict(row, id=row["id"] + 10_000 * k, user_id=row["user_id"] + 10_000 * k, name=row["name"] + f" ({k + 1})"), st, gear


class Pool:
    """Os bichinhos como lutador do cerco (`fighter`, "evento") e da solta (`brawler`), por lugar."""

    def __init__(self, entries: list[tuple], now: float):
        self.entries, self.now = entries, now
        self._f: dict = {}

    def cerco(self, i: int, place: str) -> dict:
        key = ("c", i, place)
        if key not in self._f:
            row, st, gear = self.entries[i]
            self._f[key] = D.fighter(row, st, gear, self.now, False, place, "evento")
        return self._f[key]

    def solta(self, i: int, place: str) -> dict:
        key = ("s", i, place)
        if key not in self._f:
            row, st, gear = self.entries[i]
            b = R.brawler(row, st, gear, self.now, place) | {"awake": True}
            # o que a luta solta ainda deixa de fora do kit da arena (o Eco do arcano, a Sangria e o Duplo do golpe), para
            # `--kit-inteiro` contar depois da luta, como a arena conta
            total = sum(st["stats"].values()) or 1
            lv = st | {"stats": {k: round(D.EVENT_STATS * v / total) for k, v in st["stats"].items()}}
            f = petarena.fighter(row, lv, [dict(x, level=D.EVENT_LEVEL) for x in (gear or ())], self.now, place, "pvm")
            self._f[key] = b | {"x_echo": f["echo"], "x_bleed": f["bleed"], "x_double": f["double"], "x_disrupt": f["disrupt"]}
        return self._f[key]


# --- os eventos -----------------------------------------------------------------------------------

def events(now: float, per: int) -> list[tuple[int, str, dict]]:
    """`per` aparições de cada chefão, do trecho de agora em diante: o trecho, o lugar e as mecânicas da semana dele."""
    out, seen = [], collections.Counter()
    slot = int(now // D.BOSS_EVERY)
    places = D.event_places()
    while any(seen[p] < per for p in places):
        place = D.event_place(slot)
        if seen[place] < per:
            seen[place] += 1
            out.append((slot, place, petlair.roll_affixes(f"evento:{slot}")))
        slot += 1
    return out


# --- o cerco (hoje) -------------------------------------------------------------------------------

def cerco_round(pool: Pool, room: tuple, slot: int, place: str, aff: dict, phase: int, fury: bool) -> tuple[list, float]:
    """Uma rodada do cerco, como a luta ao vivo de hoje: o quanto cada conta faz o chefão sentir (antes dos pontos) e as
    quedas do bichinho dela (e a vida que ele recupera na rodada: nada, no cerco)."""
    spec = D.BOSSES[place]
    fighters = [pool.cerco(i, place) for i in room]
    ev = {"skill": spec["skill"], "key": spec["key"], "phase": phase, "element": spec.get("element"), "fury": fury,
          "synced": True, "slot": slot} | D.boss_strike(spec["key"])
    res = D.simulate(place, D.EVENT_LEVEL, fighters, event=ev, siege=True, seed=f"chefao:{slot}:" + D.signature(fighters), shared=True)
    return [(D.boss_felt(spec, phase, aff, b["combo"], dict(b["by"]) or None, b["solo"]), 0.0, 0.0, b["falls"]) for b in res["by_post"]], 0.0


# --- a solta (a proposta) -------------------------------------------------------------------------

@contextlib.contextmanager
def no_wounded():
    """Sem o "ferido": a fraqueza ao combo sai na fase 1 (o chefão sozinho seria sempre o "último de pé")."""
    real = D.weakness
    D.weakness = lambda element, key, stage=1: real(element, key, 1)
    try:
        yield
    finally:
        D.weakness = real


def gate(spec: dict, mo: dict | None, pets: list[dict], shots: list, rng_t: float) -> tuple[list[float], dict]:
    """O momento do chefão, contado depois da luta pela reprise (a casca no que entra, o ataque do momento e a janela de
    castigo, como `mo_k` e `mo_hit` do cerco). Devolve o fator de cada tiro e o que aconteceu (para a régua)."""
    k = [1.0] * len(shots)
    info = collections.Counter()
    if mo is None:
        return k, info
    el = spec.get("element")
    beats = [pet.edge(p["element"], el) > 0 for p in pets]
    taunt = [i for i, p in enumerate(pets) if p.get("taunt")]
    strong = max(range(len(pets)), key=lambda i: (pets[i]["rate"] * (pets[i]["dmg"] + pets[i]["splash"] / pets[i]["every"]), -i))
    kind_of = {0: "hit", 1: "hit", 2: "power", 5: "combo"}
    start = D.MOMENT_FIRST
    while start < rng_t:
        end, count = start + mo["len"], 0
        inside = [n for n, s in enumerate(shots) if start <= s[0] < end]
        endc = mo.get("end", {})
        for n in inside:  # acaba antes com a resposta (os combos, os acertos de quem vence o elemento dele)
            s = shots[n]
            if endc.get("combo") and s[3] == 5 or endc.get("pass") and beats[s[1]] and mo.get("pass") == "weak":
                count += 1
            if count >= endc.get("combo", endc.get("pass", 1e9)):
                end = s[0]
                info["resposta"] += 1
                break
        else:
            info["tempo"] += 1
        sp = mo.get("strike")
        hit: dict[int, tuple[float, str, float]] = {}  # quem o ataque do momento pega: até quando e o quê
        if sp:
            if sp.get("taunt") and taunt:
                aim = [taunt[0]]
            elif sp["target"] == "all":
                aim = [i for i in range(len(pets)) if not (sp.get("spare_weak") and beats[i])]
            elif sp["target"] == "strong":
                aim = [strong]
            else:  # o sorteado: cada ataque num, em rodízio
                aim = list(range(len(pets)))
            reach = end + sp["secs"]
            for i in aim:
                share = 1.0 if sp["target"] != "rand" or (sp.get("taunt") and taunt) else min(1.0, sp["secs"] / sp["each"] / len(pets))
                hit[i] = (reach, sp["kind"], share * sp.get("k", 1.0) if sp["kind"] == "slow" else share)
        if mo.get("sting") and end >= start + mo["len"]:  # ninguém achou a resposta: o ferrão no mais forte e nos vizinhos
            for i in ([strong] + ([j for j in range(len(pets)) if abs(j - strong) == 1] if mo["sting"].get("splash") else [])):
                hit[i] = (end + mo["sting"]["secs"], "stun", 1.0)
        for n, s in enumerate(shots):
            t, i, kind = s[0], s[1], kind_of.get(s[3])
            if kind is None:
                continue
            if start <= t < end:
                if not (mo.get("pass") == "weak" and beats[i]):
                    k[n] *= mo.get("block", {}).get(kind, 1.0)
            elif end <= t < end + mo["window"][0]:
                k[n] *= 1 + mo["window"][1]
            if i in hit and (start if sp else end) <= t < hit[i][0]:
                _, fx, share = hit[i]
                if fx == "stun":
                    k[n] *= 1 - share
                elif fx == "blind" and kind == "hit":
                    k[n] *= 1 - share * (D.BOSS_TUNE.get(spec["key"], {}).get("ink", (.5,))[0])
                elif fx == "slow":
                    k[n] /= max(1.0, share)
        start += D.MOMENT_EVERY
    return k, info


def merged(spec: dict) -> dict | None:
    """O momento do chefão na solta: a Gosmatriz e a Sombra já têm o golpe da lore igual ao momento (a ninhada, o escuro),
    então o momento é o golpe dela (não vem duas vezes)."""
    return None if spec["skill"] in ("divide", "some") else D.MOMENTS.get(spec["key"])


MID_REF: float | None = None  # com `--vida-ref`: o golpe do chefão medido por uma vida fixa, e não pela do meio da sala
SHELL = False  # com `--casca`: a casca do chefão (`BOSSES[...]["armor"]`, a da defesa) segura o golpe, e o crítico fura a metade (`CRIT_PIERCE`)
HP_BY: dict[str, float] = {}  # com `--vida-chefao`: a vida de um chefão na solta, em vezes `BOSS_HP` (o lugar dele)
WHOLE = False  # com `--kit-inteiro`: o Eco, a Sangria e o Duplo contados na solta (a luta solta ainda não os tem)
WEIGHTS = (1.0, 1.0, 1.0)  # com `--pesos`: o quanto do golpe, do poder e do combo chega no chefão na solta (como `petdefense.SOLO_K` no cerco)


def value(entry: tuple, solta: bool) -> float:
    """O dano de uma conta na rodada: no cerco, o que o chefão sente; na solta, o golpe, o poder e o combo com os pesos."""
    return sum(v * w for v, w in zip(entry[:3], WEIGHTS)) if solta else entry[0]
TUNE = True  # a tinta grossa e o enrosco do Kraken (`BOSS_TUNE`) levados à solta (contados depois da luta, pela reprise)
EAT_SECS = 2.5  # o escuro come quem cai perto: cada queda devolve tantos segundos do dano da sala na rodada (como a cria, `BROOD["hp"]`)


def solta_round(pool: Pool, room: tuple, slot: int, place: str, aff: dict, phase: int, fury: bool) -> tuple[list, float]:
    """Uma rodada da luta solta com o chefão sozinho: o dano de cada conta nele (o momento e a semana contados), as quedas
    e quantos ele comeu (o escuro: quem cai perto dele; cada um devolve `EAT_SECS` do dano da sala na rodada)."""
    spec = D.BOSSES[place]
    pets = [pool.solta(i, place) for i in room]
    n = len(pets)
    if MID_REF:  # a régua do golpe numa vida fixa: dormindo, de fora da luta, eles só mudam a vida do meio
        pets = pets + [dict(pets[0], pet=-1 - j, user=-1 - j, hp_max=MID_REF, awake=False) for j in range(2 * n + 1)]
    fz = (phase - 1) + (1 if fury else 0)
    bros = [{"k": CENTER, "place": place, "key": spec["key"], "label": spec["label"], "element": spec.get("element"),
             "role": R.ROLE_OF[place], "hp": R.HP, "hp_max": R.HP, "alive": True}]
    bros += [{"k": 2 + j, "place": place, "key": spec["key"], "role": "escudo", "alive": False} for j in range(fz)]  # a fúria
    with no_wounded():
        res = R.fight(pets, [CENTER] * len(pets), [True] * len(pets), bros, f"chefao:{slot}:{phase}:{int(fury)}", 1e-9, record=True)
    pets, res["pets"] = pets[:n], res["pets"][:n]
    shots = [s for s in res["replay"]["shots"] if s[2] == CENTER and s[3] in (0, 1, 2, 5)]
    k, _ = gate(spec, merged(spec), pets, shots, res["t"])
    keys = set(aff["keys"])
    hold = (.6 if "blindado" in keys else 1.0) * (.8 if "espelho" in keys else 1.0)
    heal = .75 if "curandeiro" in keys else 1.0
    tune = D.BOSS_TUNE.get(spec["key"], {}) if TUNE else {}
    if tune.get("ink") or tune.get("drag"):  # a tinta grossa (erra mais que a metade, por mais tempo) e o golpe enroscado depois
        inked = collections.defaultdict(list)
        for t0, i, fx, _ in res["replay"]["fx"]:
            if fx == "blind" and i < n:
                inked[i].append(t0)
        ink, drag = tune.get("ink", (.5, 0.0)), tune.get("drag", (0.0, 1.0))
        for m, s_ in enumerate(shots):
            if s_[3] in (0, 1):
                for t0 in inked.get(s_[1], ()):
                    if t0 <= s_[0] < t0 + ink[1]:
                        k[m] *= (1 - ink[0]) / .5
                    if t0 <= s_[0] < t0 + drag[0]:
                        k[m] /= drag[1]
    if WHOLE:  # o Duplo (bate de novo), a Sangria (a ferida que sangra o golpe de novo), o Eco (o poder se repete pela metade)
        # e a força do estouro (`petpower.POWER_K`, que a arena e a defesa põem no poder)
        for m, s_ in enumerate(shots):
            p = pets[s_[1]]
            k[m] *= (1 + p["x_double"]) * (1 + p["x_bleed"]) if s_[3] in (0, 1) else petpower.POWER_K * (1 + .5 * p["x_echo"]) if s_[3] in (2, 5) else 1.0
    if SHELL:  # a casca segura o golpe como na defesa (o crítico acha a fresta); o poder e o combo passam
        armor = spec.get("armor", 0.0)
        for m, s_ in enumerate(shots):
            if s_[3] == 0:
                k[m] *= 1 - armor
            elif s_[3] == 1:
                k[m] *= 1 - armor * D.CRIT_PIERCE
    hit, power, combo = [0.0] * len(pets), [0.0] * len(pets), [0.0] * len(pets)
    for s, f in zip(shots, k):
        if s[3] in (0, 1):
            hit[s[1]] += s[4] * f * hold * heal
        elif s[3] == 2:
            power[s[1]] += s[4] * f * hold * heal
        else:
            combo[s[1]] += s[4] * f * heal
    if "imune" in keys and aff.get("element"):  # o combo com o elemento da semana: a fatia dele, pela conta dos combos
        for i, p in enumerate(res["pets"]):
            if p["combos"]:
                combo[i] *= 1 - .75 * sum(aff["element"] in ck.split("+") for ck, _ in p["combos"]) / len(p["combos"])
    b = res["bros"][0]
    eaten = res["log"]["comeu"]  # (a reprise arredonda a vida comida, e aqui ela é minúscula: a vida de verdade é a do banco)
    net = max(0.0, 1 - (b["healed"] - eaten) / b["taken"]) if b["taken"] else 1.0  # a cura dele (o Curandeiro), sem o que comeu
    return [(a * net, b * net, c * net, p["falls"]) for a, b, c, p in zip(hit, power, combo, res["pets"])], len(res["replay"]["eats"])


def solta_motor(pool: Pool, room: tuple, slot: int, place: str, aff: dict, phase: int, fury: bool) -> tuple[list, float]:
    """Uma rodada da luta solta com o motor do jogo (`--motor`, 07/12/2026): `petreunion.fight` com o chefão de evento
    sozinho (`event`), que já leva o momento, a semana, a casca, o kit inteiro e o `BOSS_TUNE`. O dano de cada conta é o
    dela no chefão, menos a cura dele (`net`, com o que o escuro comeu)."""
    spec = D.BOSSES[place]
    pets = [pool.solta(i, place) for i in room]
    n = len(pets)
    bros = [{"k": 0, "place": place, "key": spec["key"], "label": spec["label"], "element": spec.get("element"),
             "role": R.ROLE_OF[place], "hp": 1.0, "hp_max": 1.0, "alive": True}]
    event = R.solo_event(place, aff, phase, fury)
    res = R.fight(pets, [0] * n, [True] * n, bros, f"chefao:{slot}:{phase}:{int(fury)}", 1.0, event=event)
    net = res["net"][0]
    return [(sum(p["dealt"]) * net, 0.0, 0.0, p["falls"]) for p in res["pets"]], 0.0


# --- a vida ---------------------------------------------------------------------------------------

class Course:
    """As rodadas de um evento, guardadas por fase e Furioso (a mesma sala e o mesmo trecho dão a mesma luta)."""

    def __init__(self, fn, pool: Pool, room: tuple, slot: int, place: str, aff: dict):
        self.fn, self.args, self.solta, self.place = fn, (pool, room, slot, place, aff), fn is solta_round, place
        self.cache: dict = {}

    def round(self, phase: int, fury: bool) -> tuple[list, float]:
        if (phase, fury) not in self.cache:
            self.cache[(phase, fury)] = self.fn(*self.args, phase, fury)
        return self.cache[(phase, fury)]


def fall(course: Course, n: int, aff: dict, ref: float, exp: float, hp: float, crowd_exp: float) -> tuple[int, list[float], list[int]]:
    """As rodadas até cair (ou `LONG`), a parte de cada conta e as quedas de cada bichinho até ali."""
    if course.solta:  # a vida de cada chefão na solta: a do jogo (`event_hp`, a garra; 11/12/2026) e, com `--vida-chefao`, a que tira
        # o excesso do papel dele
        hp *= D.event_hp(course.place) / D.BOSS_HP * HP_BY.get(course.place, 1.0)
    life, part, falls = hp, [0.0] * n, [0] * n
    crowd = (D.CROWD_REF / max(1, n)) ** crowd_exp
    fury_ok = "furioso" in aff["keys"]
    for r in range(1, LONG + 1):
        phase = 1 if life > hp * 2 / 3 else 2 if life > hp / 3 else 3
        got, regain = course.round(phase, fury_ok and r > ROUNDS // 2)
        pts = [(d / ref) ** exp * crowd if d > 0 else 0.0 for d in (value(x, course.solta) for x in got)]
        for i, (p, x) in enumerate(zip(pts, got)):
            f = x[3]
            part[i] += p
            falls[i] += f
        life = min(hp, life - sum(pts) * (1 - regain * EAT_SECS / D.LEVEL_TIME))
        if life <= 0:
            return r, part, falls
    return LONG, part, falls


# --- as salas -------------------------------------------------------------------------------------

def rooms(entries: list[tuple], pool: Pool) -> dict[str, tuple]:
    """As salas pela força (o quanto cada um tira sozinho no cerco, a mediana dos lugares do vale): 1, 3, 6 e 10."""
    vale = [p for p in D.event_places() if p not in D.REGIONS]
    power = {}
    for i in range(len(entries)):
        power[i] = statistics.median(cerco_round(pool, (i,), 0, p, {"keys": []}, 1, False)[0][0][0] for p in vale)
    order = sorted(power, key=power.get, reverse=True)
    mid = order[len(order) // 2]
    names = lambda idx: ", ".join(entries[i][0]["name"] for i in idx)
    out = {
        f"1 forte ({names(order[:1])})": tuple(order[:1]),
        f"1 do meio ({names([mid])})": (mid,),
        f"1 fraco ({names(order[-2:-1])})": tuple(order[-2:-1]),
        f"3 ({names([order[0], order[3], order[-2]])})": (order[0], order[3], order[-2]),
        f"3 sem o forte ({names(order[3:6])})": tuple(order[3:6]),
        "6 (os seis mais fortes)": tuple(order[:6]),
        "6 sem o forte": tuple(order[1:7]),
        f"10 (os {len(order)} e o do meio de novo)": tuple(order) + (len(entries),),  # o do meio de novo entra no fim (`clone`)
    }
    return {k: v for k, v in out.items() if len(set(v)) == len(v)}, power, order


# --- a régua --------------------------------------------------------------------------------------

def measure(fn, pool: Pool, room: tuple, evs: list, ref: float, exp: float, hp: float, crowd_exp: float,
            courses: dict | None = None) -> list[tuple[str, int, list[float], list[int]]]:
    out = []
    for slot, place, aff in evs:
        key = (fn.__name__, room, slot)
        if courses is not None and key in courses:
            c = courses[key]
        else:
            c = Course(fn, pool, room, slot, place, aff)
            if courses is not None:
                courses[key] = c
        r, part, falls = fall(c, len(room), aff, ref, exp, hp, crowd_exp)
        out.append((place, r, part, falls))
    return out


def summary(res: list) -> tuple[float, float]:
    """A mediana do tempo (min) e o quanto cai dentro da estada."""
    rounds = sorted(r for _, r, _, _ in res)
    return statistics.median(rounds) * D.LEVEL_TIME / 60, sum(r <= ROUNDS for r in rounds) / len(rounds)


def fmt_t(m: float) -> str:
    return f"{m:.0f} min" if m <= ROUNDS * D.LEVEL_TIME / 60 else f"> 3 h ({m / 60:.1f} h)"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", default=DB)
    ap.add_argument("--por", type=int, default=3, help="as aparições de cada chefão (o padrão: 3, 36 eventos)")
    ap.add_argument("--ref", type=float, help="a referência da solta (o dano de um ponto por rodada)")
    ap.add_argument("--exp", type=float, default=D.EVENT_EXPONENT, help="o expoente da solta")
    ap.add_argument("--crowd", type=float, default=D.CROWD_EXP, help="o expoente da multidão da solta")
    ap.add_argument("--calibrar", action="store_true", help="acha a referência (para cada expoente) que mantém o tempo de hoje")
    ap.add_argument("--expoentes", type=lambda v: [float(x) for x in v.split(",")], default=[.23, .3, .35, .4, .45, .5],
                    help="com --calibrar: os expoentes, separados por vírgula")
    ap.add_argument("--multidoes", type=lambda v: [float(x) for x in v.split(",")], default=[D.CROWD_EXP],
                    help="com --calibrar: os expoentes da multidão, separados por vírgula")
    ap.add_argument("--chefoes", action="store_true", help="também o tempo de cada chefão, nas duas lutas")
    ap.add_argument("--builds", action="store_true", help="as builds (tanque, golpe, arcano) do arena_balance, nas duas lutas")
    ap.add_argument("--pesos", type=lambda v: tuple(float(x) for x in v.split(",")), default=(1.0, 1.0, 1.0),
                    help="na solta, o quanto do golpe, do poder e do combo chega no chefão (G,P,C; o padrão: 1,1,1)")
    ap.add_argument("--vida-chefao", default="", help="na solta, a vida de cada chefão em vezes a de todos (geleira=.75,pico=1.2)")
    ap.add_argument("--casca", action="store_true", help="na solta, a casca do chefão (a da defesa) segura o golpe")
    ap.add_argument("--kit-inteiro", action="store_true", help="na solta, conta o Eco, a Sangria e o Duplo (o kit da arena)")
    ap.add_argument("--sem-tune", action="store_true", help="na solta, sem a tinta grossa e o enrosco do Kraken")
    ap.add_argument("--come", type=float, default=2.5, help="na solta, os segundos do dano da sala que cada queda comida devolve")
    ap.add_argument("--vida-ref", type=float, help="na solta, o golpe do chefão medido por esta vida (e não pela do meio da sala)")
    ap.add_argument("--motor", action="store_true", help="na solta, o motor do jogo (`petreunion.fight` com `event`), sem nada contado depois")
    ap.add_argument("--defesa", default="", help="na solta (com --motor), a defesa e a guarda de cada chefão: chave=defesa:guarda, ou todos=defesa:guarda")
    a = ap.parse_args()
    for x in (y for y in a.defesa.split(",") if y):  # a defesa e a guarda de cada chefão (`petreunion.DEFENSE`), para medir outras
        key, _, val = x.partition("=")
        arm, _, grd = val.partition(":")
        for k in (list(R.DEFENSE) if key == "todos" else [key]):
            R.DEFENSE[k] = (float(arm), float(grd or 0.0))
    if a.motor and a.ref is None and not a.calibrar and a.exp == D.EVENT_EXPONENT:  # sem nada pedido: as constantes do jogo
        a.ref, a.exp = D.FREE_REFERENCE, D.FREE_EXPONENT
    if a.motor:  # a solta de verdade: o momento, a semana, a casca e o kit já estão no motor
        globals()["solta_round"] = solta_motor
    global MID_REF, EAT_SECS, WEIGHTS, TUNE, WHOLE, SHELL, HP_BY
    HP_BY = {k: float(v) for k, v in (x.split("=") for x in a.vida_chefao.split(",") if x)}
    MID_REF, EAT_SECS, WEIGHTS, TUNE, WHOLE, SHELL = a.vida_ref, a.come, a.pesos, not a.sem_tune, a.kit_inteiro, a.casca
    now = time.time()
    entries = load(a.db, now)
    pool = Pool(entries, now)
    sets, power, order = rooms(entries, pool)
    entries.append(clone(entries[order[len(order) // 2]], 1))  # o do meio de novo, para a sala de 10
    pool = Pool(entries, now)
    evs = events(now, a.por)
    print(f"# O chefão de evento: o cerco de hoje contra a luta solta ({len(evs)} eventos, {len(entries) - 1} bichinhos do banco)\n")
    print("| bichinho | nível | build | sozinho no cerco (pontos por rodada) | dano por segundo na solta |\n|---|---|---|---|---|")
    from cardline import pettalents
    for i in order:
        row, st, _ = entries[i]
        b = pool.solta(i, "vulcao")
        dps = b["rate"] * (b["dmg"] + b["splash"] / b["every"])
        print(f"| {row['name']} | {pet.level_of(st['xp'])} | {pettalents.lean(st) or '—'} | {D.event_points(power[i]):.2f} | {dps:,.0f} |")
    courses: dict = {}
    base = {name: measure(cerco_round, pool, room, evs, D.EVENT_REFERENCE, D.EVENT_EXPONENT, D.BOSS_HP, D.CROWD_EXP, courses)
            for name, room in sets.items()}

    def solta(ref: float, exp: float, crowd: float) -> dict:
        return {name: measure(solta_round, pool, room, evs, ref, exp, D.BOSS_HP, crowd, courses) for name, room in sets.items()}

    def error(ref: float, exp: float, crowd: float) -> tuple[float, float]:
        """A diferença do tempo (o log da razão) entre a solta e o cerco: a média e o espalhado entre as salas."""
        got = solta(ref, exp, crowd)
        logs = [math.log(statistics.median(r for _, r, _, _ in got[n]) / statistics.median(r for _, r, _, _ in base[n])) for n in sets]
        return statistics.mean(logs), max(abs(x - statistics.mean(logs)) for x in logs)

    if a.calibrar:
        print("\n| expoente | multidão | referência | o maior desvio de uma sala (da média) | a razão de cada sala (solta / cerco) |\n|---|---|---|---|---|")
        for crowd in a.multidoes:
            for exp in a.expoentes:
                lo, hi = 1.0, 1e9
                for _ in range(40):
                    ref = math.sqrt(lo * hi)
                    m, _ = error(ref, exp, crowd)
                    lo, hi = (ref, hi) if m < 0 else (lo, ref)  # a solta rápida demais: a referência sobe
                m, spread = error(ref, exp, crowd)
                got = solta(ref, exp, crowd)
                ratio = [statistics.median(r for _, r, _, _ in got[n]) / statistics.median(r for _, r, _, _ in base[n]) for n in sets]
                print(f"| {exp:g} | {crowd:g} | {ref:,.0f} | {math.exp(spread) * 100 - 100:.0f}% | {' / '.join(f'{x:.2f}' for x in ratio)} |")
        return
    ref = a.ref
    if ref is None:  # a referência que deixa a mediana do tempo igual à de hoje, com o expoente pedido
        lo, hi = 1.0, 1e9
        for _ in range(40):
            ref = math.sqrt(lo * hi)
            m, _ = error(ref, a.exp, a.crowd)
            lo, hi = (ref, hi) if m < 0 else (lo, ref)
    now_ = solta(ref, a.exp, a.crowd)
    print(f"\nA solta: referência {ref:,.0f}, expoente {a.exp:g}, multidão {a.crowd:g}, vida {D.BOSS_HP:g}\n")
    print("| a sala | o cerco (hoje): tempo, cai em 3 h | a solta: tempo, cai em 3 h | quedas por hora (cerco → solta), do mais forte ao mais fraco | a parte de cada conta (cerco → solta) |")
    print("|---|---|---|---|---|")
    for name, room in sets.items():
        (tb, wb), (ts, ws) = summary(base[name]), summary(now_[name])
        hours_b = sum(r for _, r, _, _ in base[name]) * D.LEVEL_TIME / 3600
        hours_s = sum(r for _, r, _, _ in now_[name]) * D.LEVEL_TIME / 3600
        fb = [sum(x[3][i] for x in base[name]) / hours_b for i in range(len(room))]
        fs = [sum(x[3][i] for x in now_[name]) / hours_s for i in range(len(room))]
        pb = [sum(x[2][i] for x in base[name]) for i in range(len(room))]
        ps = [sum(x[2][i] for x in now_[name]) for i in range(len(room))]
        share = lambda p: [x / (sum(p) or 1) * 100 for x in p]
        falls = ", ".join(f"{x:.0f} → {y:.0f}" for x, y in zip(fb, fs)) if len(room) <= 6 else f"média {statistics.mean(fb):.1f} → {statistics.mean(fs):.1f}"
        parts = ", ".join(f"{x:.0f}% → {y:.0f}%" for x, y in zip(share(pb), share(ps))) if len(room) > 1 else "—"
        if len(room) > 6:
            parts = f"o maior {max(share(pb)):.0f}% → {max(share(ps)):.0f}%, o menor {min(share(pb)):.0f}% → {min(share(ps)):.0f}%"
        print(f"| {name} | {fmt_t(tb)}, {wb * 100:.0f}% | {fmt_t(ts)}, {ws * 100:.0f}% | {falls} | {parts} |")
    if a.chefoes:
        print("\n| chefão | o papel | o cerco: 1 do meio, 3, 6 (min) | a solta: 1 do meio, 3, 6 (min) | a razão da solta (a vida que iguala) |"
              " quedas por hora, sozinho e na sala de 6 (cerco → solta) |\n|---|---|---|---|---|---|")
        names = [n for n in sets if n.startswith(("1 do meio", "3 (", "6 (os"))]

        def per_hour(res: list, place: str) -> float:
            got = [x for x in res if x[0] == place]
            return sum(sum(x[3]) / len(x[3]) for x in got) / (sum(x[1] for x in got) * D.LEVEL_TIME / 3600)

        for place in D.event_places():
            cb = [statistics.median(r for p, r, _, _ in base[n] if p == place) * D.LEVEL_TIME / 60 for n in names]
            cs = [statistics.median(r for p, r, _, _ in now_[n] if p == place) * D.LEVEL_TIME / 60 for n in names]
            k = math.exp(statistics.mean(math.log(x / y) for x, y in zip(cb, cs)))
            spec = D.BOSSES[place]
            fl = " / ".join(f"{per_hour(base[n], place):.0f} → {per_hour(now_[n], place):.0f}" for n in (names[0], names[2]))
            print(f"| {spec['label']} | {R.ROLES[R.ROLE_OF[place]]['label']} | {' / '.join(f'{x:.0f}' for x in cb)} | {' / '.join(f'{x:.0f}' for x in cs)} | {k:.2f} | {fl} |")
    if a.builds:
        builds(now, ref, a.exp)


def builds(now: float, ref: float, exp: float) -> None:
    """As três builds do `arena_balance` (nível 60, itens épicos, nivelados pelo evento), cada uma com um elemento neutro ao
    chefão: sozinhas (os pontos por rodada) e juntas no trio (a parte de cada uma e as quedas por hora), nas duas lutas,
    na fase 1, sem as mecânicas da semana."""
    from scripts.arena_balance import BUILD_KITS, NOW, make
    from scripts.bichinho_chefao_golpe import BUILDS, TRAINING, neutral
    now = NOW
    print("\n| chefão | a resposta | sozinha, cerco (tanque / golpe / arcano, pontos por rodada) | sozinha, solta | no trio, a parte (cerco → solta) | no trio, quedas por hora (cerco → solta) |")
    print("|---|---|---|---|---|---|")
    tot = collections.defaultdict(list)
    for place in D.event_places():
        entries = []
        for n, b in enumerate(BUILDS):
            row, st, gear = make(11 + n, element=neutral(D.BOSSES[place].get("element"), n), level=60, build=TRAINING[b],
                                 gear=(30, "epico"), **BUILD_KITS[b])
            entries.append((row, st, gear))
        pool = Pool(entries, now)
        solo_c, solo_s = [], []
        for i in range(3):
            c = statistics.mean(cerco_round(pool, (i,), s, place, {"keys": []}, 1, False)[0][0][0] for s in range(3))
            s_ = statistics.mean(value(solta_round(pool, (i,), s, place, {"keys": []}, 1, False)[0][0], True) for s in range(3))
            solo_c.append(D.event_points(c))
            solo_s.append((s_ / ref) ** exp)
        trio_c = [cerco_round(pool, (0, 1, 2), s, place, {"keys": []}, 1, False)[0] for s in range(3)]
        trio_s = [solta_round(pool, (0, 1, 2), s, place, {"keys": []}, 1, False)[0] for s in range(3)]
        pc = [sum(D.event_points(r[i][0]) for r in trio_c) for i in range(3)]
        ps = [sum((value(r[i], True) / ref) ** exp for r in trio_s) for i in range(3)]
        fc = [sum(r[i][3] for r in trio_c) / 3 * 36 for i in range(3)]
        fs = [sum(r[i][3] for r in trio_s) / 3 * 36 for i in range(3)]
        for i, b in enumerate(BUILDS):
            tot[b].append((solo_c[i] / statistics.mean(solo_c), solo_s[i] / statistics.mean(solo_s)))
        spec = D.BOSSES[place]
        mo = D.MOMENTS.get(spec["key"], {})
        print(f"| {spec['label']} | {mo.get('answer', '—')} | {' / '.join(f'{x:.2f}' for x in solo_c)} | {' / '.join(f'{x:.2f}' for x in solo_s)} |"
              f" {' / '.join(f'{x / sum(pc) * 100:.0f}→{y / sum(ps) * 100:.0f}%' for x, y in zip(pc, ps))} |"
              f" {' / '.join(f'{x:.0f}→{y:.0f}' for x, y in zip(fc, fs))} |")
    print("\n- a build sozinha em vezes a média das três (a média dos doze chefões), cerco → solta: "
          + ", ".join(f"{b} {statistics.mean(x for x, _ in v):.2f} → {statistics.mean(y for _, y in v):.2f}" for b, v in tot.items()))


if __name__ == "__main__":
    main()
