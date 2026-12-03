"""A Reunião dos Filhos solta, no formato da Praça: o simulado do pedido do dono (03/12/2026), antes de mexer no jogo.

O dono: "faz o simulado [...] no formato da praça, solta os chefes estilo arena também e solta os bichos estilo arena, onde
tem dois times, os dos chefes e seus summons (quando tem) e o time dos bichinhos; podemos manter o nivelamento em um teste e
outro sem nivelar". E o que cada chefão precisa ser: "se eles ficam em lugar de combo dos chefes e tem um chefe que é
porradeiro precisa doer, se vier mais chefes de porrada precisa doer mais ainda. Se vier chefe que cura precisa ser visível
ele curando ele mesmo ou os outros, se vier chefe tank ele precisa aguentar porrada e até puxar agro pra ele as vezes e quem
tiver no automático fica lá no agro".

O modelo (um protótipo para medir, não o jogo):

- **O campo:** em pé, como a Praça (`FIELD`): os três irmãos entram em cima, os bichinhos chegam por baixo e andam.
- **Os bichinhos:** as forças da arena (`petarena.fighter`: a vida, o golpe, o poder, o ritmo, o alcance, os passos, a
  defesa, a guarda, os espinhos, o Vigor, o roubo de vida, o Alento e a Provocação). Sempre atacando; a personalidade só
  decide a distância (o valente cola, o sensível fica na ponta do alcance). De longe, erra mais (`petarena.FAR_MISS`). O
  poder sai a cada `every` golpes; dois poderes no mesmo irmão em `COMBO_WINDOW` segundos fazem o combo, com a fraqueza do
  irmão (`petdefense.weakness`). Quem cai volta `DOWN` segundos depois, pela entrada.
- **Nivelado:** as forças igualadas do evento (360 pontos, os itens no nível 30, como `petdefense.fighter` com "evento").
- **Os irmãos:** cada um com o kit do papel (`KITS`). O dano deles é medido na vida do bichinho do meio da sala (a mediana),
  então o forte aguenta mais e o fraco cai mais, e todos sentem.
  - O **Escudo** (o tanque): vida em dobro, a guarda, provoca a cada `TAUNT_EVERY` s (quem está no Automático por perto
    vai nele e fica), e blinda os irmãos perto dele.
  - O **Curandeiro**: cura o irmão mais ferido (ou ele mesmo) a cada `HEAL_EVERY` s, à vista; a onda empurra e deixa lento.
  - O **Golpe** (o glass cannon): pouca vida, sente mais, bate muito e vai atrás de quem está mais longe.
  - **O combo dos irmãos** (os vizinhos de pé): avisa (`TELL` s) e cai no bolo mais cheio de bichinhos; quem vê a tempo sai.
    Cada irmão de porrada vivo deixa o combo mais forte (`PUNCH_K`).
  - **A fúria:** cada irmão que cai deixa os vivos mais fortes e mais rápidos (`FURY_DMG`, `FURY_RATE`).
- **A vida dos irmãos:** pela sala (o dano que os presentes fazem, para durar `--minutos`) ou fixa (a da sala nivelada,
  aplicada também sem nivelar: o quanto o nivelamento segura).

O que ficou de fora: os talentos que mudam o efeito do elemento (a queimadura, o gelo, o raio que salta), os momentos de
cada chefão e as invocações (este trio não tem). Lê o banco só para ler.

    uv run python scripts/bichinho_reuniao_livre.py                     # os bichinhos da Reunião de 03/12
    uv run python scripts/bichinho_reuniao_livre.py --minutos 150 --ordens
"""

from __future__ import annotations

import argparse
import collections
import itertools
import math
import random
import sqlite3
import time

from cardline import pet, petarena, petdefense, petgear, petpower, petreunion

FIELD = (70.0, 110.0)  # a largura e a altura: em pé, como a Praça
DT = .2
STAY = petreunion.STAY
DOWN = 10.0  # quem cai volta tanto depois, pela entrada (o `QUEEN_DOWN` de hoje)
ENTRY = (FIELD[0] / 2, FIELD[1] - 4)
BOSS_R = 6.0  # o tamanho de um irmão: o alcance conta até a borda dele
SEP = 5.0  # a distância mínima entre dois bichinhos
COMBO_WINDOW = 1.2  # dois poderes no mesmo irmão em tanto tempo: o combo
COMBO_K = 1.5
TAUNT_EVERY, TAUNT_FOR, TAUNT_R = 12.0, 8.0, 35.0  # o Escudo chama o Automático: de quanto em quanto, por quanto, até onde
GUARD_R, GUARD_K = 25.0, .7  # o Escudo blinda os irmãos até tanto dele: eles sentem tanto do dano
HEAL_EVERY, HEAL_K, HEAL_R = 5.0, .25, 45.0  # o Curandeiro: de quanto em quanto, a parte do dano que os irmãos levaram desde a
# última cura (a lore dele: "fecham um quarto de cada ferida") e até onde
PAIR_EVERY, TELL, PAIR_R, PAIR_K = 24.0, 2.0, 12.0, .30  # o combo dos irmãos: o ritmo, o aviso, o raio e o dano (da vida do meio)
PUNCH_K = .35  # cada irmão de porrada vivo deixa o combo tanto mais forte
FURY_DMG, FURY_RATE = 1.35, .8  # por irmão caído: o dano dos vivos e o tempo entre os golpes deles
ESCAPE = .55  # a chance de sair do combo no aviso, para o mais rápido (o lento, menos)

# o kit de cada papel: a vida (vezes a parte de cada um), o quanto sente, o alcance, os passos, o golpe (de quanto em quanto,
# quanto da vida do meio, em quantos: "one" ou o raio), o golpe forte (idem) e o jeito de andar
KITS = {
    "escudo": {"hp": 1.8, "taken": .6, "reach": 10.0, "speed": 3.5, "atk": (2.2, .08, 14.0), "big": (10.0, .14, 18.0, "stun"),
               "move": "front", "punch": False},
    "cura": {"hp": 1.0, "taken": 1.0, "reach": 24.0, "speed": 3.5, "atk": (2.6, .06, 22.0), "big": (9.0, .10, 26.0, "push"),
             "move": "back", "punch": False},
    "golpe": {"hp": .6, "taken": 1.3, "reach": 8.0, "speed": 9.0, "atk": (1.2, .13, "one"), "big": (8.0, .38, "far", "dash"),
              "move": "hunt", "punch": True},
}
STUN, PUSH, SLOW, SLOW_FOR = 2.0, 6.0, .4, 4.0


def leveled(state: dict, items: list) -> tuple[dict, list]:
    """As forças igualadas do evento: 360 pontos na mesma proporção, os itens no nível 30."""
    stats = state["stats"]
    total = sum(stats.values()) or 1
    st = state | {"stats": {k: round(petdefense.EVENT_STATS * v / total) for k, v in stats.items()}}
    return st, [dict(i, level=petdefense.EVENT_LEVEL) for i in (items or ())]


def pets_of(con: sqlite3.Connection, pids: list[int], focus: dict[int, str], level: bool, now: float) -> list[dict]:
    out = []
    for pid in pids:
        row = con.execute("SELECT * FROM pets WHERE id = ?", (pid,)).fetchone()
        st = pet._open(row, now)
        st["sleep_until"], st["trip"] = 0, None
        items = petgear.worn(con, pid)
        if level:
            st, items = leveled(st, items)
        f = petarena.fighter(row, st, items, now)
        traits = pet.personality(row["seed"], st)
        pref = max(.35, min(.95, .8 - .4 * traits.get("valente", 0) + .15 * traits.get("sensivel", 0)))
        role = focus.get(row["user_id"], "auto")
        if role == "auto":
            role = petreunion.auto_role(row["seed"], st, pid)
        out.append({"id": pid, "name": row["name"], "user": row["user_id"], "auto": focus.get(row["user_id"], "auto") == "auto", "role": role,
                    "hp_max": f["hp_max"], "dmg": f["dmg"], "splash": f["splash"], "rate": f["rate"], "reach": f["reach"], "speed": f["speed"],
                    "armor": f["armor"], "dex": f["dex"], "crit": min(.75, f["crit"]), "critdmg": f.get("critdmg", 0.0), "every": max(1, f["every"]),
                    "guard": min(.6, f.get("guard", 0.0)), "thorns": f.get("thorns", 0.0), "regen": f.get("regen", 0.0),
                    "lifesteal": f.get("lifesteal", 0.0), "spell_heal": f.get("spell_heal", 0.0), "taunt": f.get("taunt", 0.0),
                    "element": f["element"], "pref": pref, "valente": traits.get("valente", 0)})
    return out


def dps(p: dict) -> float:
    """O dano por segundo de um bichinho num irmão, sem errar, sem defesa e sem combo: a régua da vida dos irmãos."""
    return p["rate"] * (p["dmg"] * (1 + p["crit"] * (1 + p["critdmg"])) + p["splash"] / p["every"])


def fight(pets: list[dict], trio: list[str], hp_unit: float, order: list[int] | None, salt: int, ref: float = .5) -> dict:
    """A luta inteira (até os três caírem ou a Reunião acabar). `order`: a ordem forçada de todos; sem ela, o foco de cada um."""
    rng = random.Random(salt)
    W, H = FIELD
    lives = sorted(p["hp_max"] for p in pets)  # a vida de referência do golpe dos irmãos: a mediana (`ref` .5) ou mais em cima
    mid_hp = lives[min(len(lives) - 1, round(ref * (len(lives) - 1)))]
    bros = []
    for k, place in enumerate(trio):
        b = petdefense.BOSSES[place]
        kit = KITS[petreunion.ORDER[k]]
        bros.append({"k": k, "role": petreunion.ORDER[k], "label": b["label"], "element": b.get("element"), "kit": kit,
                     "hp_max": hp_unit * kit["hp"], "hp": hp_unit * kit["hp"], "x": W * (.2 + .3 * k), "y": 14.0, "down": None,
                     "cd": 1.0 + k, "big": 4.0 + 2 * k, "taunt": TAUNT_EVERY, "heal": HEAL_EVERY, "healed": 0.0, "taken": 0.0,
                     "stun": 0.0, "target": None})
    for i, p in enumerate(pets):
        p.update(x=W * (.15 + .7 * i / max(1, len(pets) - 1)), y=H - 6.0, hp=p["hp_max"], down_until=None, cd=rng.uniform(0, .8), hits=0,
                 pulled=0.0, stun=0.0, slow=0.0, push=None, dealt=0.0, taken=0.0, healed=0.0, falls=0, biggest=0.0, combos=0, pulls=0)
    log = collections.Counter()
    powers: list[tuple] = []  # (tempo, irmão, bichinho, elemento)
    tell = None  # o combo dos irmãos no ar: (hora do estouro, x, y, força)
    pair_cd, pair_next = PAIR_EVERY, 0
    t = 0.0

    def alive() -> list[dict]:
        return [b for b in bros if b["down"] is None]

    def up() -> list[dict]:
        return [p for p in pets if p["down_until"] is None]

    def fury() -> int:
        return sum(1 for b in bros if b["down"] is not None)

    def dist(a: dict, b: dict) -> float:
        return math.hypot(a["x"] - b["x"], a["y"] - b["y"])

    def hurt(p: dict, amount: float, kind: str) -> None:
        amount *= (1 - p["guard"]) * petarena.through(p["armor"], kind != "golpe", amount / max(1.0, p["hp_max"]) * 100)
        p["hp"] -= amount
        p["taken"] += amount
        p["biggest"] = max(p["biggest"], amount / p["hp_max"])
        log[f"dano:{kind}"] += amount
        if p["hp"] <= 0:
            p["falls"] += 1
            p["down_until"] = t + DOWN
            p["hp"] = 0.0

    def aim(p: dict) -> dict | None:
        live = alive()
        if not live:
            return None
        if p["pulled"] > t and bros[0]["down"] is None:
            return bros[0]
        if order:
            return next(bros[k] for k in order if bros[k]["down"] is None)
        k = petreunion.ORDER.index(p["role"])
        return next(bros[j] for j in list(range(k, 3)) + list(range(k)) if bros[j]["down"] is None)

    while t < STAY and alive():
        t += DT
        fz = fury()
        # --- os bichinhos ---
        for p in pets:
            if p["down_until"] is not None:
                if t >= p["down_until"]:
                    p.update(down_until=None, hp=p["hp_max"], x=ENTRY[0] + rng.uniform(-15, 15), y=ENTRY[1])
                continue
            if p["regen"]:
                before = p["hp"]
                p["hp"] = min(p["hp_max"], p["hp"] + p["hp_max"] * p["regen"] * DT)
                p["healed"] += p["hp"] - before
            b = aim(p)
            if b is None:
                break
            if p["push"]:  # empurrado pela onda: anda para trás, sem bater
                p["y"] = min(H - 2, p["y"] + PUSH * DT * 2)
                p["push"] -= DT
                if p["push"] <= 0:
                    p["push"] = None
                continue
            if t < p["stun"]:
                continue
            gap = dist(p, b) - BOSS_R
            want = p["reach"] * p["pref"]
            step = p["speed"] * (1 - (SLOW if t < p["slow"] else 0.0)) * DT
            if gap > want or gap < want * .6:
                d = max(1e-6, dist(p, b))
                sign = 1 if gap > want else -1
                p["x"] += (b["x"] - p["x"]) / d * step * sign
                p["y"] += (b["y"] - p["y"]) / d * step * sign
            for q in pets:  # ninguém em cima do outro
                if q is not p and q["down_until"] is None:
                    d = dist(p, q)
                    if d < SEP:
                        p["x"] += (p["x"] - q["x"]) / max(d, .1) * (SEP - d) * .3
                        p["y"] += (p["y"] - q["y"]) / max(d, .1) * (SEP - d) * .3
            p["x"], p["y"] = min(W - 2, max(2, p["x"])), min(H - 2, max(20, p["y"]))
            p["cd"] -= DT
            gap = dist(p, b) - BOSS_R
            if p["cd"] > 0 or gap > p["reach"]:
                continue
            p["cd"] += 1 / p["rate"]
            far = max(0.0, gap / p["reach"] - .5) / .5 * petarena.FAR_MISS
            if rng.random() > petarena.hit_chance(p["dex"], 60.0) * (1 - far):
                log["errou"] += 1
                continue
            crit = 1 + p["critdmg"] + 1 if rng.random() < p["crit"] else 1.0
            edge = petarena.EDGE[pet.edge(p["element"], b["element"])]
            guard = GUARD_K if b["k"] != 0 and bros[0]["down"] is None and dist(b, bros[0]) <= GUARD_R else 1.0
            amount = p["dmg"] * crit * edge * b["kit"]["taken"] * guard
            p["hits"] += 1
            if p["hits"] % p["every"] == 0:  # o poder, e o combo com o de outro no mesmo irmão
                power = p["splash"] * edge * b["kit"]["taken"] * guard
                mate = next((x for x in reversed(powers) if x[1] == b["k"] and x[2] != p["id"] and t - x[0] <= COMBO_WINDOW), None)
                if mate:
                    key = petpower.key(p["element"], mate[3])
                    power *= COMBO_K * petdefense.weakness(b["element"], key, 3 if len(alive()) == 1 else 1)
                    p["combos"] += 1
                    log["combos"] += 1
                powers.append((t, b["k"], p["id"], p["element"]))
                amount += power
                if p["spell_heal"]:
                    p["hp"] = min(p["hp_max"], p["hp"] + power * p["spell_heal"])
                    p["healed"] += power * p["spell_heal"]
            if p["lifesteal"]:
                p["hp"] = min(p["hp_max"], p["hp"] + amount * p["lifesteal"])
                p["healed"] += amount * p["lifesteal"]
            b["hp"] -= amount
            b["taken"] += amount
            p["dealt"] += amount
            if b["hp"] <= 0 and b["down"] is None:
                b["down"], b["hp"] = t, 0.0
        powers = [x for x in powers if t - x[0] <= COMBO_WINDOW]
        # --- os irmãos ---
        live_pets = up()
        for b in alive():
            kit = b["kit"]
            rate_k = FURY_RATE ** fz
            dmg_k = FURY_DMG ** fz
            if not live_pets or t < b["stun"]:
                continue
            # o tanque chama o Automático para ele
            if b["role"] == "escudo":
                b["taunt"] -= DT
                if b["taunt"] <= 0:
                    b["taunt"] = TAUNT_EVERY
                    for p in live_pets:
                        if p["auto"] and dist(p, b) <= TAUNT_R:
                            p["pulled"] = t + TAUNT_FOR
                            p["pulls"] += 1
                            log["puxados"] += 1
            # o Curandeiro cura à vista
            if b["role"] == "cura":
                b["heal"] -= DT
                if b["heal"] <= 0:
                    b["heal"] = HEAL_EVERY
                    near = [x for x in alive() if dist(x, b) <= HEAL_R]
                    low = min(near, key=lambda x: x["hp"] / x["hp_max"])
                    wound = sum(x["taken"] - x.setdefault("seen", 0.0) for x in near)
                    for x in near:
                        x["seen"] = x["taken"]
                    gain = min(low["hp_max"] - low["hp"], wound * HEAL_K)
                    low["hp"] += gain
                    b["healed"] += gain
                    log[f"cura:{low['role']}"] += gain
            # o andar: o tanque na frente dos irmãos, o Curandeiro atrás, o Golpe caça
            tgt = b["target"] if b["target"] in live_pets else None
            if kit["move"] == "hunt" or tgt is None:
                taunters = [p for p in live_pets if p["taunt"] and dist(p, b) <= kit["reach"] * petarena.TAUNT_REACH + BOSS_R]
                if taunters:
                    tgt = max(taunters, key=lambda p: p["taunt"])
                elif kit["move"] == "hunt":
                    tgt = max(live_pets, key=lambda p: (p["y"], p["id"]))  # o mais longe: quem bate de trás
                else:
                    tgt = min(live_pets, key=lambda p: dist(p, b))
                b["target"] = tgt
            goal = tgt
            if kit["move"] == "back":  # fica atrás, longe dos bichinhos
                want = (b["x"], 12.0)
                d = math.hypot(want[0] - b["x"], want[1] - b["y"])
            if kit["move"] == "front" or kit["move"] == "hunt":
                d = dist(b, goal) - BOSS_R
                if d > kit["reach"] * .8:
                    step = kit["speed"] * DT * (1.6 if fz else 1.0)
                    b["x"] += (goal["x"] - b["x"]) / max(1e-6, d + BOSS_R) * step
                    b["y"] += (goal["y"] - b["y"]) / max(1e-6, d + BOSS_R) * step
            # o golpe de sempre
            b["cd"] -= DT
            if b["cd"] <= 0:
                b["cd"] = kit["atk"][0] * rate_k
                if kit["atk"][2] == "one":
                    if dist(b, tgt) - BOSS_R <= kit["reach"]:
                        hurt(tgt, kit["atk"][1] * mid_hp * dmg_k, "golpe")
                else:
                    for p in live_pets:
                        if dist(b, p) - BOSS_R <= kit["atk"][2]:
                            hurt(p, kit["atk"][1] * mid_hp * dmg_k, "onda")
                            if p["thorns"]:
                                b["hp"] -= p["thorns"] * kit["atk"][1] * mid_hp * .1
            # o golpe forte (o pisão que atordoa, a onda que empurra, a arrancada no de trás)
            b["big"] -= DT
            if b["big"] <= 0:
                b["big"] = kit["big"][0] * rate_k
                if kit["big"][3] == "dash":
                    far_p = max(live_pets, key=lambda p: dist(p, b))
                    b["x"], b["y"] = far_p["x"], far_p["y"] - BOSS_R
                    hurt(far_p, kit["big"][1] * mid_hp * dmg_k, "arrancada")
                else:
                    for p in live_pets:
                        if dist(b, p) - BOSS_R <= kit["big"][2]:
                            hurt(p, kit["big"][1] * mid_hp * dmg_k, kit["big"][3])
                            if kit["big"][3] == "stun":
                                p["stun"] = t + STUN
                            else:
                                p["push"], p["slow"] = 1.0, t + SLOW_FOR
            b["x"], b["y"] = min(W - 4, max(4, b["x"])), min(H - 4, max(6, b["y"]))
        # --- o combo dos irmãos: avisa e cai no bolo ---
        pairs = [pr for pr in petreunion.PAIRS if bros[pr[0]]["down"] is None and bros[pr[1]]["down"] is None]
        if tell and t >= tell[0]:
            _, cx, cy, force = tell
            for p in up():
                if math.hypot(p["x"] - cx, p["y"] - cy) <= PAIR_R:
                    hurt(p, force, "combo")
                    log["no combo"] += 1
            tell = None
        if pairs and not tell:
            pair_cd -= DT
            if pair_cd <= 0:
                pair_cd = PAIR_EVERY * (.75 if fz else 1.0)
                live_pets = up()
                if live_pets:
                    center = max(live_pets, key=lambda p: sum(1 for q in live_pets if dist(p, q) <= PAIR_R))
                    punch = sum(1 for b in alive() if b["kit"]["punch"])
                    force = PAIR_K * mid_hp * (1 + PUNCH_K * punch) * FURY_DMG ** fz
                    tell = (t + TELL, center["x"], center["y"], force)
                    for p in live_pets:  # quem vê o aviso a tempo sai do raio
                        if math.hypot(p["x"] - center["x"], p["y"] - center["y"]) <= PAIR_R and rng.random() < ESCAPE * min(1.0, p["speed"] / 10) * (1 - .5 * p["valente"]):
                            p["x"] += PAIR_R * (1 if p["x"] >= center["x"] else -1)
                            log["saiu do combo"] += 1
                pair_next += 1
    return {"t": t, "falls": {b["label"]: b["down"] for b in bros}, "bros": bros, "pets": pets, "log": log}


def show(title: str, res: dict, verbose: bool = True) -> None:
    downs = sorted((v, k) for k, v in res["falls"].items() if v is not None)
    seq = " → ".join(f"{k} {v / 60:.0f} min" for v, k in downs) or "nenhum caiu"
    left = [b["label"] for b in res["bros"] if b["down"] is None]
    print(f"\n### {title}\n- as quedas: {seq}" + (f"; de pé no fim: {', '.join(left)}" if left else ""))
    if not verbose:
        return
    total = sum(p["dealt"] for p in res["pets"]) or 1
    mins = res["t"] / 60
    print(f"| bichinho | foco | parte do dano | quedas por hora | maior golpe levado (da vida) | curou | puxado pelo tanque |")
    print("|---|---|---|---|---|---|---|")
    for p in sorted(res["pets"], key=lambda p: -p["dealt"]):
        print(f"| {p['name']} | {'auto: ' if p['auto'] else ''}{p['role']} | {p['dealt'] / total * 100:.0f}% | {p['falls'] / max(mins / 60, 1e-6):.1f} |"
              f" {p['biggest'] * 100:.0f}% | {p['healed'] / max(1, p['hp_max']):.1f} vidas | {p['pulls']}× |")
    lg = res["log"]
    dmg = {k.split(":")[1]: v for k, v in lg.items() if k.startswith("dano:")}
    tot = sum(dmg.values()) or 1
    print("- o dano dos irmãos: " + ", ".join(f"{k} {v / tot * 100:.0f}%" for k, v in sorted(dmg.items(), key=lambda kv: -kv[1])))
    heal = {k.split(":")[1]: v for k, v in lg.items() if k.startswith("cura:")}
    print(f"- a cura do Curandeiro: " + (", ".join(f"no {k} {v / res['bros'][petreunion.ORDER.index(k)]['hp_max'] * 100:.0f}% da vida dele" for k, v in heal.items()) or "nenhuma"))
    print(f"- o combo dos irmãos: {lg['no combo']} acertos em bichinhos, {lg['saiu do combo']} saíram a tempo; os combos dos bichinhos: {lg['combos']}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", default="data/cardline.db")
    ap.add_argument("--minutos", type=float, default=120.0, help="o tempo que a luta da sala (com o foco do dia) deve levar: a vida dos irmãos sai daí")
    ap.add_argument("--ordens", action="store_true", help="também as seis ordens forçadas")
    a = ap.parse_args()
    con = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    rv = petreunion.spec(498978 * 3600.0)  # a Reunião de 03/12: Golem (Escudo), Kraken (Curandeiro), Ave-trovão (Golpe)
    pids = [12, 72, 105, 90, 112, 114]
    today = {1: "cura", 37: "cura", 5: "cura"}  # o foco de cada conta naquele dia (as outras no Automático)
    print("# A Reunião solta, no formato da Praça (o simulado de 03/12/2026)")
    print(f"Os bichinhos da Reunião de 03/12 ({len(pids)}) e o trio dela. A vida dos irmãos é a que faz a luta da sala, com o foco do dia, levar uns {a.minutos:.0f} min.")
    units = {}
    for level in (True, False):  # a vida pela sala: o tamanho que faz a luta medida (com o foco do dia) levar `--minutos`
        room = pets_of(con, pids, today, level, now)
        unit = sum(dps(p) for p in room) * a.minutos * 60 / sum(KITS[r]["hp"] for r in petreunion.ORDER)
        for _ in range(6):
            res = fight(pets_of(con, pids, today, level, now), rv["trio"], unit, None, 1)
            took = res["t"] if all(b["down"] is not None for b in res["bros"]) else STAY * 1.5
            unit *= a.minutos * 60 / took
        units[level] = unit
    for level in (True, False):
        tag = "nivelado" if level else "sem nivelar"
        print(f"\n## {tag.capitalize()}")
        sample = pets_of(con, pids, today, level, now)
        print("| bichinho | vida | golpe | ritmo | alcance | dano por segundo | personalidade (distância) |")
        print("|---|---|---|---|---|---|---|")
        for p in sample:
            print(f"| {p['name']} | {p['hp_max']:,.0f} | {p['dmg']:,.0f} | {p['rate']:.2f} | {p['reach']:.0f} | {dps(p):,.0f} | {p['pref']:.2f} do alcance |")
        for hp_tag, unit in (("vida pela sala", units[level]), ("vida fixa (a da sala nivelada)", units[True])):
            if level and hp_tag.startswith("vida fixa"):
                continue
            show(f"{tag}, {hp_tag}, o foco do dia", fight(pets_of(con, pids, today, level, now), rv["trio"], unit, None, 1))
            show(f"{tag}, {hp_tag}, todos no Automático", fight(pets_of(con, pids, {}, level, now), rv["trio"], unit, None, 2), verbose=False)
            if not level and not hp_tag.startswith("vida fixa"):  # o golpe pelo forte: o segundo mais forte da sala como régua
                show(f"{tag}, {hp_tag}, o foco do dia, o golpe dos irmãos pela vida do segundo mais forte", fight(pets_of(con, pids, today, level, now), rv["trio"], unit, None, 1, ref=.8))
            if a.ordens:
                for order in itertools.permutations(range(3)):
                    res = fight(pets_of(con, pids, {}, level, now), rv["trio"], unit, list(order), 3)
                    names = " → ".join(petreunion.ORDER[k] for k in order)
                    show(f"{tag}, {hp_tag}, todos na ordem {names}", res, verbose=False)
                    print(f"  quedas dos bichinhos: {sum(p['falls'] for p in res['pets'])}")


if __name__ == "__main__":
    main()
