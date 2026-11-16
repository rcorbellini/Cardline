"""A arena: o lugar do mapa onde as lutas acontecem.

- **Quem luta:** quem desafia vai para a arena, e quem foi desafiado é chamado para lá. Os outros bichinhos acordados que
  estão na arena (das contas que quem desafiou pode ver) entram também, até `MAX`: é todo mundo contra todo mundo.
- **Os lados:** quem tem laço (`state.bonds`, os parceiros dos combos) luta do mesmo lado e não se bate. Quem desafiou e
  quem foi desafiado nunca ficam do mesmo lado.
- **As jogadas:** em cada vez, a rede do bichinho escolhe atacar, defender, soltar o poder (pede 50 de garra) ou hesitar,
  como antes; com a garra cheia, o ataque vira o poder. O ataque é o golpe do elemento, com o efeito pequeno dele
  (`petpower.BASIC`); o poder é o do elemento (`petpower.POWERS`), mais forte e com o efeito maior: a Corrente salta para
  mais dois, a Estrela acerta todos, a Onda tira garra. Quem tem parceiro vai no alvo em que ele acabou de soltar o poder,
  e o poder dos dois no mesmo alvo, na mesma volta, vira o combo do par.
- **Os efeitos, em vezes:** queimando, perde vida no começo da vez dele; molhado, fica mais lento e é mais fácil de
  acertar; preso, a guarda não segura; atordoado, perde a vez; marcado, leva mais dano; rachado, a defesa vale menos.

A luta é determinística (a semente de cada um e o número da luta): a página reprisa o que o servidor guardou.
"""

from __future__ import annotations

import random

from . import pet, petbrain, petpower

MAX = 6  # quantos lutam juntos
ROUNDS = 12  # as voltas (em cada uma, cada um joga uma vez)
TURNS = 2  # quantas vezes dura um efeito (o do poder, uma a mais)
FULL = 80  # a garra cheia solta o poder sozinha (a inteligência enche antes)
HP_K, GARRA0 = 2.0, 40  # na arena a vida é o dobro (a luta dura o bastante para o poder sair) e a garra começa em 40
CHAIN_K, STAR_K = .5, .3  # a Corrente nos outros e a Estrela em todos: a fração do golpe


def sides(fighters: list[dict]) -> list[int]:
    """O lado de cada um: quem tem laço com alguém fica do lado dele (os parceiros dos parceiros também). O primeiro
    (quem desafiou) e o segundo (quem foi desafiado) ficam sempre em lados diferentes."""
    n = len(fighters)
    side = list(range(n))

    def root(i: int) -> int:
        while side[i] != i:
            i = side[i]
        return i

    ids = {f["row"]["id"]: i for i, f in enumerate(fighters)}
    for i, f in enumerate(fighters):
        for other, tie in (f["state"].get("bonds") or {}).items():
            j = ids.get(int(other))
            if j is None or not pet.bond_level(tie.get("combos", 0)):
                continue
            a, b = root(i), root(j)
            if a != b and {a, b} != {root(0), root(1)}:
                side[max(a, b)] = min(a, b)
    out = [root(i) for i in range(n)]
    if n > 1 and out[0] == out[1]:
        out[1] = n  # o desafio separa os dois, mesmo parceiros
    return out


def _mark(f: dict, fx: dict, base: float, long: int, log: list[str]) -> None:
    """O efeito do golpe ou do poder em quem levou, em vezes."""
    st = f["st"]
    if "burn" in fx:
        st["burn"] = [TURNS + long, max(1, round(base * fx["burn"][1]))]
        log.append("burn")
    if "slow" in fx:
        st["slow"] = [TURNS + long, fx["slow"][1]]
        log.append("slow")
    if "root" in fx:
        st["root"] = [1 + long, 0]
        log.append("root")
    if "stun" in fx:
        st["stun"] = [1, 0]
        log.append("stun")
    if "vuln" in fx:
        st["vuln"] = [TURNS + long, fx["vuln"][1]]
        log.append("vuln")
    if "crack" in fx:
        st["crack"] = [TURNS + long, fx["crack"][1]]
        log.append("crack")
    if "push" in fx:
        f["garra"] = max(0, f["garra"] - 20)
        log.append("push")


def _on(f: dict, kind: str) -> float:
    """O efeito que ainda vale: o tanto dele (preso e atordoado, 1)."""
    v = f["st"].get(kind)
    if not v or v[0] <= 0:
        return 0.0
    return 1.0 if kind in ("root", "stun") else v[1]


def _hit(me: dict, foe: dict, power: float, rng: random.Random) -> int:
    """O dano num alvo: o elemento, a marca, a defesa (rachada vale menos) e a guarda (presa não segura)."""
    guard = foe["guard"] and not _on(foe, "root")
    defense = foe["stats"]["defesa"] * (_on(foe, "crack") or 1.0)
    return max(1, round(power * pet.matchup(me, foe) * (1 + _on(foe, "vuln")) * rng.uniform(.85, 1.15) * 100 / (100 + defense * .8)
                        * (.5 if guard else 1)))


def brawl(fighters: list[dict], side: list[int], now: float, salt: int) -> tuple[list[int], list[dict]]:
    """A luta de todos contra todos, volta a volta. Devolve quem venceu (os do lado que sobrou) e as jogadas."""
    rng = random.Random(f"{':'.join(str(f['row']['seed']) for f in fighters)}:{salt}")
    n = len(fighters)
    for f in fighters:
        f["hp_max"] = round(f["hp_max"] * HP_K)
        f["hp"], f["st"], f["garra"] = f["hp_max"], {}, max(f["garra"], GARRA0)
    log: list[dict] = []

    def alive() -> list[int]:
        return [i for i in range(n) if fighters[i]["hp"] > 0]

    def snap(entry: dict) -> dict:
        entry.update(hp=[f["hp"] for f in fighters], garra=[f["garra"] for f in fighters])
        log.append(entry)
        return entry

    for turn in range(ROUNDS):
        order = sorted(alive(), key=lambda i: (-fighters[i]["stats"]["velocidade"] * (1 - _on(fighters[i], "slow")), i))
        powered: dict[int, list[int]] = {}  # quem soltou o poder em quem, nesta volta (para o combo)
        for i in order:
            me = fighters[i]
            if me["hp"] <= 0:
                continue
            foes = [j for j in alive() if side[j] != side[i]]
            if not foes:
                break
            burn = 0
            if _on(me, "burn"):  # o fogo queima no começo da vez
                burn = min(me["hp"], me["st"]["burn"][1])
                me["hp"] -= burn
            stunned = bool(_on(me, "stun"))
            for kind in list(me["st"]):
                me["st"][kind][0] -= 1
                if me["st"][kind][0] <= 0:
                    del me["st"][kind]
            if me["hp"] <= 0:
                snap({"who": i, "move": "queimou", "burn": burn, "down": [i]})
                continue
            if stunned:
                snap({"who": i, "move": "tonto", "burn": burn})
                continue
            # o alvo: no que o parceiro acabou de soltar o poder (o combo); senão, quem desafiou e quem foi desafiado se
            # procuram, e os outros vão no rival, se ele está, ou no mais fraco
            rivals = me["state"].get("rivals") or {}
            focus = [j for j in foes if any(side[w] == side[i] for w in powered.get(j, []))]  # o parceiro acabou de soltar o poder nele
            pick = focus or [j for j in foes if (i, j) in ((0, 1), (1, 0))] or [j for j in foes if str(fighters[j]["row"]["id"]) in rivals]
            target = pick[0] if pick else min(foes, key=lambda j: (fighters[j]["hp"] / fighters[j]["hp_max"], j))
            foe = fighters[target]
            me["guard"] = False
            me["garra"] = min(100, me["garra"] + 12)
            ahead = .5 + (me["hp"] / me["hp_max"] - foe["hp"] / foe["hp_max"]) / 2 + .1 * pet.edge(me["element"], foe["element"])
            felt = pet.senses(me["state"], now, rival=1.0, vantagem=pet._clamp(ahead, 0, 1))
            activity = pet._brain(me["row"], me["state"], felt, salt * 64 + turn * 8 + i, ms=120)
            move = activity.winner(petbrain.FIGHT) or "hesita"
            me["trace"] = petbrain.merge(me["trace"], petbrain.trace(activity, move))
            if move == "especial" and me["garra"] < 50:
                move = "ataca"
            if move == "ataca" and me["garra"] >= FULL - min(40, me["stats"]["inteligencia"] / 10):  # a garra cheia transborda no poder
                move = "especial"
            if move == "defende" and me["guards"] >= 2:  # a guarda cansa
                move = "ataca"
            me["guards"] = me["guards"] + 1 if move == "defende" else 0
            entry: dict = {"who": i, "to": target, "move": move, "hit": False, "dmg": 0, "fx": [], "extra": [], "combo": None, "burn": burn,
                           "edge": 0, "down": []}
            if move == "defende":
                me["guard"] = True
                me["garra"] = min(100, me["garra"] + 8)
            elif move in ("ataca", "especial"):
                special = move == "especial"
                if special:
                    me["garra"] -= 50
                chance = (.85 if special else .75) + (me["stats"]["destreza"] - foe["stats"]["velocidade"]) / 400
                chance += .1 * _on(foe, "slow") + (.15 if _on(foe, "root") else 0)
                if rng.random() < pet._clamp(chance, .35, .95):
                    base = (8 + me["stats"]["inteligencia"] * .3) * 1.4 if special else 6 + me["stats"]["forca"] * .22
                    dmg = _hit(me, foe, base, rng)
                    entry.update(hit=True, edge=pet.edge(me["element"], foe["element"]))
                    el = me["element"] or "neutro"
                    if special:
                        fx = dict(petpower.power(el)["fx"])
                        hops = fx.pop("chain", 0)
                        mates = [j for j in powered.get(target, []) if side[j] == side[i]]
                        if mates:  # o combo: o poder do parceiro no mesmo alvo, nesta volta
                            c = petpower.combo(fighters[mates[0]]["element"], me["element"])
                            cfx = dict(c["fx"])
                            dmg = round(dmg * petpower.COMBO_K / petpower.POWER_K * (1 + cfx.pop("bonus", 0.0)))
                            hops += cfx.pop("chain", 0) // 3
                            fx |= cfx
                            entry["combo"] = c["key"]
                        powered.setdefault(target, []).append(i)
                        _mark(foe, fx, base, 1, entry["fx"])
                        others = [j for j in foes if j != target]
                        if el == "raio" or hops:  # a Corrente salta para mais dois (no combo, mais)
                            for j in others[:max(2, hops)]:
                                extra = _hit(me, fighters[j], base * CHAIN_K, rng)
                                fighters[j]["hp"] = max(0, fighters[j]["hp"] - extra)
                                entry["extra"].append([j, extra])
                        elif el == "neutro":  # a Estrela acerta todos
                            for j in others:
                                extra = _hit(me, fighters[j], base * STAR_K, rng)
                                fighters[j]["hp"] = max(0, fighters[j]["hp"] - extra)
                                entry["extra"].append([j, extra])
                    else:
                        hit = petpower.basic(el)
                        fx = dict(hit["fx"])
                        if fx.pop("chain", 0):  # a faísca pula para mais um
                            others = [j for j in foes if j != target]
                            if others:
                                extra = _hit(me, fighters[others[0]], base * petpower.BASIC_CHAIN, rng)
                                fighters[others[0]]["hp"] = max(0, fighters[others[0]]["hp"] - extra)
                                entry["extra"].append([others[0], extra])
                        if fx and rng.random() < hit.get("chance", 1.0):
                            _mark(foe, fx, base, 0, entry["fx"])
                    foe["hp"] = max(0, foe["hp"] - dmg)
                    entry["dmg"] = dmg
            entry["down"] = [j for j in [target, *(e[0] for e in entry["extra"])] if fighters[j]["hp"] <= 0 and j != i]
            entry["down"] = sorted(set(entry["down"]))
            snap(entry)
        if len({side[i] for i in alive()}) <= 1:
            break
    left = alive()
    if not left:
        return [1], log
    score: dict[int, float] = {}
    for i in left:
        score[side[i]] = score.get(side[i], 0.0) + fighters[i]["hp"] / fighters[i]["hp_max"]
    best = max(score.values())
    win = min((s for s, v in score.items() if v == best), key=lambda s: (s != side[1], s))  # no empate, vence o lado de quem foi desafiado
    return [i for i in range(n) if side[i] == win], log
