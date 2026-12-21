"""A parte de cada build no prêmio da Reunião dos Filhos (21/12/2026, o pedido do dono: "podemos fazer por participação,
precisa colocar em algo pro suporte também"; `docs/bichinho-reuniao-participacao.md`).

A régua roda a luta solta do jogo (`petreunion.fight`, a mesma do fechamento ao vivo) com uma sala de bichinhos de mentira
(`arena_balance.make`, o kit pela árvore: a v1 de `arena_balance.tree_kit` ou, com a v2 ligada, `petskills.tree_kit`), na escala
da Arena e com a conta côncava (`tame`), como a Reunião de verdade, contra trios de um papel cada. Para cada rodada sai, por
bichinho e por irmão, o que entra na parte: o dano (os pontos de hoje), o que segurou (o que levou do irmão que estava em cima
dele, `held`) e o que ajudou (o crédito do suporte, `support`). A parte de cada build sai com a regra de antes (o dano e até um
quinto pelo apoio, `old_rule`, a cópia do `petlive._share_support` que saiu) e com a de agora (`petlive.participation`).

As salas: `quatro` (um de cada), `seis` (dois golpes, dois arcanos, o tanque e o suporte), `sem_tanque` (a de seis sem o
tanque), `so_aguenta` (a de seis com um tanque que não bate: o dano dele zerado) e `dois_tanques`.

    uv run python scripts/bichinho_reuniao_parte.py                    # v1 e v2, os níveis 120 e 400
    uv run python scripts/bichinho_reuniao_parte.py --niveis 400 --sementes 6 --salas seis,so_aguenta

O que fica de fora: o foco de cada conta (todos no Automático), os bichinhos que entram e saem no meio, o Berrante e a
Rainha (a fase 2 paga pelo dano dela, à parte). O total pago não muda com a regra: a parte de cada irmão soma 1.
"""

from __future__ import annotations

import argparse
import collections
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

from cardline import pet  # noqa: E402,F401  (o pet primeiro: a ordem dos imports do jogo)
import arena_balance as AB  # noqa: E402

from cardline import petdefense as D, petlive, petreunion as R  # noqa: E402

LEVELS = {120: (900, "epico"), 400: (1960, "lendario")}
TRAIN = {"golpe": "forte", "arcano": "sabio", "tanque": "tanque", "suporte": "equilibrado"}
ROOMS = {
    "quatro": ("golpe", "arcano", "tanque", "suporte"),
    "seis": ("golpe", "golpe", "arcano", "arcano", "tanque", "suporte"),
    "sem_tanque": ("golpe", "golpe", "arcano", "arcano", "suporte"),
    "so_aguenta": ("golpe", "golpe", "arcano", "arcano", "tanque*", "suporte"),
    "dois_tanques": ("golpe", "arcano", "tanque", "tanque", "suporte"),
    "quatro_aguenta": ("golpe", "arcano", "tanque*", "suporte"),
    "dez": ("golpe", "golpe", "golpe", "arcano", "arcano", "arcano", "tanque", "tanque", "suporte", "suporte"),
}
TRIOS = (("pedreira", "pantano", "vulcao"), ("geleira", "bosque", "pico"), ("dunas", "praia", "abismo"))
ELEMENTS = ("mare", "brasa", "folha", "raio", "pedra", "vento")


def old_rule(points: dict, aid: dict) -> dict:
    """A regra de antes (13/12 a 21/12/2026, `petlive._share_support`): até um quinto dos pontos pelo apoio, na unidade do dano."""
    total, help_ = sum(points.values()), sum(aid.values())
    if total <= 0 or help_ <= 0:
        return points
    pool = min(.2, help_ / (help_ + total))
    return {u: value * (1 - pool) + total * pool * aid.get(u, 0.0) / help_ for u, value in points.items()}


def kit(build: str, level: int, element: str, v2: bool) -> dict:
    if v2 and build != "suporte":
        from cardline import petskills
        return petskills.tree_kit(build, level, element)
    return AB.tree_kit(build, level, element=element)


def room_pets(names: tuple, level: int, v2: bool, place: str) -> list[dict]:
    out = []
    for n, name in enumerate(names):
        build = name.rstrip("*")
        el = ELEMENTS[n % len(ELEMENTS)]
        k = kit(build, level, el, v2)
        row, st, gear = AB.make(100 + n, element=k.pop("element", el), level=level, build=TRAIN[build], gear=LEVELS[level], **k)
        m = R.brawler(row, st, gear, AB.NOW, place, level=False)
        m["tame"] = R.tame(m)
        if name.endswith("*"):  # o que só aguenta: não bate
            m.update(dmg=0.0, splash=0.0, thorns=0.0)
        m |= {"awake": True, "user": 100 + n, "auto_k": 0, "build": name}
        out.append(m)
    return out


def bros_of(trio: tuple) -> list[dict]:
    return [{"k": k, "place": p, "key": D.BOSSES[p]["key"], "label": D.BOSSES[p]["label"], "element": D.BOSSES[p].get("element"),
             "role": R.ROLE_OF[p], "hp": R.HP, "hp_max": R.HP, "alive": True} for k, p in enumerate(trio)]


def measure(names: tuple, level: int, v2: bool, seeds: int) -> dict:
    """A parte média de cada build na sala (antes e depois), o que cada uma segurou e ajudou, e as quedas."""
    acc = collections.defaultdict(lambda: collections.defaultdict(list))
    for trio in TRIOS:
        pets = room_pets(names, level, v2, trio[0])
        bros = bros_of(trio)
        crowd = D.crowd_k(len(pets))
        for s in range(seeds):
            aim = [p["auto_k"] for p in pets]
            res = R.fight(pets, [s % 3] * len(pets), [True] * len(pets), bros, f"parte:{trio}:{s}", crowd)
            points = {p["user"]: [r["dealt"][k] * res["net"][k] * b_["pts"] for k, b_ in enumerate(res["bros"])]
                      for p, r in zip(pets, res["pets"])}
            held = {p["user"]: list(r["held"]) for p, r in zip(pets, res["pets"])}
            aid = {p["user"]: r.get("support", 0.0) for p, r in zip(pets, res["pets"])}
            total_dmg = sum(sum(r["dealt"]) for r in res["pets"])
            for k in range(len(R.ORDER)):
                pts = {u: v[k] for u, v in points.items()}
                if sum(pts.values()) <= 0:
                    continue
                tot = sum(pts.values())
                old = pts
                if total_dmg and sum(aid.values()):
                    ratio = tot / total_dmg
                    old = old_rule(pts, {u: v * ratio for u, v in aid.items()})
                new = {u: sum(v.values()) for u, v in petlive.participation(pts, {u: h[k] for u, h in held.items()}, aid).items()}
                took = sum(r["took"][k] for r in res["pets"]) or 1.0
                for p, r in zip(pets, res["pets"]):
                    u, b = p["user"], p["build"]
                    acc[b]["antes"].append(old[u] / tot)
                    acc[b]["depois"].append(new[u] / tot)
                    acc[b]["dano"].append(pts[u] / tot)
                    acc[b]["levou"].append(r["took"][k] / took)
                    acc[b]["segurou"].append(held[u][k] / (sum(h[k] for h in held.values()) or 1.0))
                    acc[b]["ajudou"].append(aid[u] / (sum(aid.values()) or 1.0))
            for p, r in zip(pets, res["pets"]):
                acc[p["build"]]["quedas"].append(r["falls"])
    count = collections.Counter(names)
    return {b: {k: statistics.mean(v) for k, v in cols.items()} | {"n": count[b]} for b, cols in acc.items()}


def measure_event(names: tuple, level: int, v2: bool, seeds: int) -> dict:
    """O chefão de evento (a mesma conta do covil e da Rainha, `petlive.free_points`): cada chefão de um trio sozinho, a sala
    nivelada como no evento, antes (o dano e o apoio) e depois (a participação)."""
    acc = collections.defaultdict(lambda: collections.defaultdict(list))
    real = petlive.participation
    for trio in TRIOS:
        for place in trio:
            pets = [R.brawler(*AB.make(100 + n, element=ELEMENTS[n % 6], level=level, build=TRAIN[nm.rstrip("*")], gear=LEVELS[level],
                                       **{k: v for k, v in kit(nm.rstrip("*"), level, ELEMENTS[n % 6], v2).items() if k != "element"}),
                              AB.NOW, place) | {"awake": True, "user": 100 + n, "auto_k": 0, "build": nm} for n, nm in enumerate(names)]
            for p in pets:
                if p["build"].endswith("*"):
                    p.update(dmg=0.0, splash=0.0, thorns=0.0)
            bro = bros_of((place,))
            event = R.solo_event(place, {"keys": []}, 1, False)
            a = {"pets": pets, "crowd": D.crowd_k(len(pets)), "event": event, "hp_max": R.EVENT_HP}
            for s in range(seeds):
                res = R.fight(pets, [0] * len(pets), [False] * len(pets), bro, f"parte-evento:{place}:{s}", 1.0, event=event)
                petlive.participation = lambda p_, h_, a_: {u: {"dano": v} for u, v in p_.items()}
                try:
                    raw = petlive.free_points(a, res, petlive.L)
                finally:
                    petlive.participation = real
                new = petlive.free_points(a, res, petlive.L)
                own = {p["user"]: sum(r["dealt"]) * res["net"][0] for p, r in zip(pets, res["pets"])}
                aid = {p["user"]: r.get("support", 0.0) for p, r in zip(pets, res["pets"])}
                tot = sum(raw.values())
                if tot <= 0:
                    continue
                old = old_rule(raw, {u: v * tot / sum(own.values()) for u, v in aid.items()}) if sum(aid.values()) else raw
                held = {p["user"]: sum(r["held"]) for p, r in zip(pets, res["pets"])}
                for p, r in zip(pets, res["pets"]):
                    u, b = p["user"], p["build"]
                    acc[b]["antes"].append(old[u] / tot)
                    acc[b]["depois"].append(new.get(u, 0.0) / tot)
                    acc[b]["dano"].append(raw[u] / tot)
                    acc[b]["levou"].append(sum(r["took"]) / (sum(sum(x["took"]) for x in res["pets"]) or 1.0))
                    acc[b]["segurou"].append(held[u] / (sum(held.values()) or 1.0))
                    acc[b]["ajudou"].append(aid[u] / (sum(aid.values()) or 1.0))
                    acc[b]["quedas"].append(r["falls"])
    return {b: {k: statistics.mean(v) for k, v in cols.items()} for b, cols in acc.items()}


def paid(slots: list) -> str:
    """O total pago pelos três irmãos (todos caídos) com a parte de cada um em cada irmão, pela conta do baú (`petreunion._pay`):
    as moedas, os fragmentos e o pó (no grau X, o mesmo para todos: o pó pelo grau é o recorde de cada conta)."""
    from cardline import petlair
    coins = frags = po = 0
    for pts in slots:
        whole = sum(pts.values()) or 1.0
        for v in pts.values():
            share = v / whole
            coins += R.COINS[0] + int(R.COINS[1] * share)
            frags += 3 + int(12 * share + .5)
            po += max(R.PO[0] + int(R.PO[1] * share), round(petlair.po(10) * (R.PO_K + share)))
    br = lambda n: f"{n:,}".replace(",", ".")
    return f"{br(coins)} moedas, {br(po)} de pó (no grau X) e {frags} fragmentos"


def terca(every: int) -> None:
    """A terça de verdade (a Reunião de 08/12/2026 na Praça, sete bichinhos, `data/regua/lutas-reais.db`), refeita com o motor de
    hoje (`petlive._run`): a parte de cada bichinho nos três irmãos, antes e depois, e o que cada um segurou e ajudou."""
    import bichinho_chefoes_habilidades as H
    key = H.TERCA
    rows = H.terca_rows(key)[::every]
    F = {"kind": "reuniao", "key": key, "place": rows[0]["place"]}
    tot = collections.defaultdict(lambda: collections.Counter())
    slot_old = [collections.Counter() for _ in R.ORDER]  # a parte de cada um em cada irmão, como o baú a lê (`pet_boss_hits`)
    slot_new = [collections.Counter() for _ in R.ORDER]
    for r in rows:
        a, res = petlive._args(F, r), petlive._run(F, r)
        B = {b["k"]: b for b in res["bros"]}
        pts = collections.defaultdict(lambda: [0.0] * 3)
        held = collections.defaultdict(lambda: [0.0] * 3)
        aid, who = collections.Counter(), {}
        for p, x in zip(a["pets"], res["pets"]):
            who[p["user"]] = p["pet"]
            for k in B:
                pts[p["user"]][k] += x["dealt"][k] * res["net"][k] * B[k]["pts"]
                held[p["user"]][k] += x["held"][k]
            aid[p["user"]] += x.get("support", 0.0)
        total_dmg = sum(sum(x["dealt"]) for x in res["pets"])
        for k in B:
            points = {u: pts[u][k] for u in who}
            if sum(points.values()) <= 0:
                continue
            old = old_rule(points, {u: v * sum(points.values()) / total_dmg for u, v in aid.items()}) if total_dmg and sum(aid.values()) else points
            new = petlive.participation(points, {u: held[u][k] for u in who}, aid)
            for u in who:
                slot_old[k][who[u]] += old[u]
                slot_new[k][who[u]] += sum(new[u].values())
                c = tot[who[u]]
                c["antes"] += old[u]
                c["depois"] += sum(new[u].values())
                for name, v in new[u].items():
                    c[name] += v
                c["held"] += held[u][k]
                c["aid"] += aid[u] / len(B)
    whole = sum(c["antes"] for c in tot.values()) or 1.0
    held_t = sum(c["held"] for c in tot.values()) or 1.0
    aid_t = sum(c["aid"] for c in tot.values()) or 1.0
    print(f"\n### A terça de 08/12/2026 refeita ({len(rows)} rodadas, uma a cada {every}), a parte de cada bichinho nos três irmãos")
    print("| bichinho | antes | depois | pelo dano | pelo que segurou | pelo que ajudou | o que segurou (da sala) | o que ajudou (da sala) |\n|---|---|---|---|---|---|---|---|")
    for pid, c in sorted(tot.items(), key=lambda e: -e[1]["antes"]):
        print(f"| #{pid} | {c['antes'] / whole:.1%} | {c['depois'] / whole:.1%} | {c['dano'] / whole:.1%} | {c['segurou'] / whole:.1%} |"
              f" {c['ajudou'] / whole:.1%} | {c['held'] / held_t:.1%} | {c['aid'] / aid_t:.1%} |")
    for name, slots in (("antes", slot_old), ("depois", slot_new)):
        print(f"- o que o baú paga nos três irmãos, {name}: " + paid(slots))
    print(f"- a soma das partes: antes {sum(c['antes'] for c in tot.values()):.2f}, depois {sum(c['depois'] for c in tot.values()):.2f} pontos")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--niveis", default="120,400")
    ap.add_argument("--sementes", type=int, default=4)
    ap.add_argument("--salas", default=",".join(ROOMS))
    ap.add_argument("--v2", choices=("ambas", "sim", "nao"), default="ambas")
    ap.add_argument("--ctx", default="reuniao", help="reuniao, evento ou terca (a Reunião de verdade de 08/12, com o motor de hoje)")
    ap.add_argument("--cada", type=int, default=3, help="na terça, uma rodada a cada tantas")
    a = ap.parse_args()
    if a.ctx == "terca":
        terca(a.cada)
        return
    modes = {"ambas": (False, True), "sim": (True,), "nao": (False,)}[a.v2]
    for v2 in modes:
        if v2:
            from cardline import petskills
            petskills.enable()
        for level in (int(x) for x in a.niveis.split(",")):
            for name in a.salas.split(","):
                r = (measure_event if a.ctx == "evento" else measure)(ROOMS[name], level, v2, a.sementes)
                print(f"\n### {a.ctx}: {name}, nível {level}, v2 {'ligada' if v2 else 'desligada'} (a parte de cada bichinho, a média dos três irmãos)")
                print("| build | antes | depois | o dano | o que levou | o que segurou | o que ajudou | quedas por rodada |\n|---|---|---|---|---|---|---|---|")
                for b, c in r.items():
                    print(f"| {b} | {c['antes']:.1%} | {c['depois']:.1%} | {c['dano']:.1%} | {c['levou']:.1%} | {c['segurou']:.1%} | {c['ajudou']:.1%} | {c['quedas']:.2f} |")


if __name__ == "__main__":
    main()
