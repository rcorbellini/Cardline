"""A Rainha da terça com a cabeça nova (12/12/2026, a etapa 2): a sala de verdade da Reunião de 08/12/2026 contra as três
cabeças da noite, na ordem em que os filhos caíram, rodada a rodada, com a conta do jogo (`petlive.free_points` da Rainha: a
côncava com `petlair.QUEEN_REF`, somada) e a vida dela (`petlair.QUEEN_POINTS`).

Os jeitos:

- `hoje`: a Rainha de antes (imune ao elemento da cabeça nos primeiros `QUEEN_IMMUNE` segundos da fase, o momento de sempre);
- `nova`: a cabeça nova (`fresh`), presa no momento do filho dela até o time dar a resposta, no máximo os mesmos 20 minutos;
- `presa`: a nova com a mesma sala, sem resposta possível (o momento só acaba no tempo): o preço de ficar presa os 20 minutos,
  sem tirar o dano de ninguém;
- `sem a resposta`: a nova, com a sala sem quem responde a cabeça da frente (o tanque: quem provoca; o elemento: quem vence o
  dela; o golpe: quem tem o Golpe firme; o arcano: quem solta mais de meio poder por segundo; o grupo: sem os combos).

Por cabeça: os minutos presa (até a resposta ou o teto) e os minutos até ela perder o terço; no fim, o tempo até ela cair (ou
a vida que sobra no fim das três horas). A sala é a da rodada de 08/12 com mais bichinhos (`data/regua/lutas-reais.db`, com o
`gain` de cada um, como a régua dos chefões). Só lê os bancos.

    uv run python scripts/bichinho_rainha_cabecas.py                    # as cabeças de 08/12 (a Gosmatriz, o Devorador, o Mamute)
    uv run python scripts/bichinho_rainha_cabecas.py --cabecas pico,dunas,bosque --sementes 3
"""

from __future__ import annotations

import argparse
import collections
import contextlib
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cardline import pet  # noqa: E402  (o pet primeiro: a ordem dos imports do jogo)
from cardline import petdefense as D  # noqa: E402
from cardline import petlair, petpower  # noqa: E402
from cardline import petreunion as R  # noqa: E402
from scripts import bichinho_chefoes_habilidades as H  # noqa: E402

L = D.LEVEL_TIME


def room() -> tuple[list[dict], list[str]]:
    """A sala da terça (a rodada com mais bichinhos, acordados) e as cabeças: os filhos na ordem em que caíram."""
    rows = H.terca_rows()
    best = max(rows, key=lambda r: len(json.loads(r["room"])["pets"]))
    pets = [{k: v for k, v in p.items() if k != "tame"} | {"awake": True} for p in json.loads(best["room"])["pets"]]  # na Rainha, a côncava vai no dano de cada um (não dentro da luta)
    fell: dict[str, int] = {}
    for r in rows:
        for b in json.loads(r["room"])["bros"]:
            if not (b["alive"] and b["hp"] > 0):
                fell.setdefault(b["place"], r["idx"])
    order = sorted(fell, key=lambda p: fell[p])
    last = [b["place"] for b in json.loads(rows[-1]["room"])["bros"] if b["place"] not in fell]
    return pets, order + last


def answers(p: dict, place: str) -> bool:
    """Se o bichinho `p` é quem dá a resposta do momento da cabeça `place` (para a sala sem a resposta)."""
    mo = D.MOMENTS[D.BOSSES[place]["key"]]
    el = D.BOSSES[place].get("element")
    return {"tanque": bool(p.get("taunt")), "elemento": bool(el) and pet.edge(p["element"], el) > 0,
            "golpe": bool(p.get("disrupt")), "arcano": p["rate"] * p.get("gain", 1.0) / p["every"] > .5, "grupo": False}[mo["answer"]]


@contextlib.contextmanager
def no_combo(on: bool):
    keep = petpower.COMBO_CHANCE
    if on:
        petpower.COMBO_CHANCE = 0.0
    try:
        yield
    finally:
        petpower.COMBO_CHANCE = keep


def course(pets: list[dict], heads: list[str], mode: str, seed: int, only: int | None = None) -> dict:
    """A Rainha inteira, rodada a rodada: a vida (de 1), o tempo e, por cabeça, os segundos presa e os segundos até o terço.
    Com `only`, só a cabeça `only` (1 a 3), do começo do terço dela até perdê-lo."""
    n = only or 1
    life = petlair.QUEEN_POINTS if only else petlair.queen_hp(heads)  # a vida da noite pelas cabeças; a cabeça sozinha, na de antes
    hp, t, since, opened, idx = 1.0 - (n - 1) / 3, 0.0, 0.0, None, 0
    out = {"presa": [0.0, 0.0, 0.0], "cabeca": [0.0, 0.0, 0.0], "opened": [None, None, None]}
    while t < petlair.QUEEN_STAY - 1e-6 and hp > 0:
        place = heads[n - 1]
        spec = D.BOSSES[place]
        el = spec.get("element")
        sala = [p for p in pets if not (mode == "sem a resposta" and answers(p, place))] or pets[:1]
        cap = max(0.0, since + D.QUEEN_IMMUNE - t)
        ev = R.solo_event(place, {"keys": []}, 1, False, None, [el, cap] if el and (mode == "hoje" or opened is None) else None)
        if mode != "hoje" and opened is None and cap > 0:
            ev["fresh"] = cap
        ev |= {"mid": petlair.QUEEN_MID, "queen": True}
        bros = [{"k": 0, "slot": 0, "place": place, "key": spec["key"], "label": spec["label"], "element": el, "role": R.ROLE_OF[place],
                 "hp": 1.0, "hp_max": 1.0, "alive": True, "power": 1.0}]
        k = len(sala)
        mo = D.MOMENTS[spec["key"]]
        end = mo.get("end")
        if mode == "presa":
            mo["end"] = {}
        try:
            with no_combo(mode == "sem a resposta" and mo["answer"] == "grupo"):
                res = R.fight(sala, [0] * k, [True] * k, bros, f"rainha-cabecas:{seed}:{idx}", 1.0, L, event=ev)
        finally:
            mo["end"] = end
        own: dict[int, float] = collections.defaultdict(float)
        for p, r in zip(sala, res["pets"]):
            own[p["user"]] += sum(r["dealt"]) * res["net"][0]
        pts = sum((d / petlair.QUEEN_REF) ** D.FREE_EXPONENT for d in own.values() if d > 0)
        if "fresh" in ev:
            presa = res["opened"] if res.get("opened") is not None else min(L, cap)
            out["presa"][n - 1] += presa
            if res.get("opened") is not None:
                opened = t + res["opened"]
                out["opened"][n - 1] = opened - since
        elif mode == "hoje":
            out["presa"][n - 1] += min(L, cap)
        hp -= pts / life
        out["cabeca"][n - 1] += L
        t += L
        idx += 1
        m = 1 if hp > 2 / 3 else 2 if hp > 1 / 3 else 3
        if m > n and hp > 0:
            if only:
                break
            n, since, opened = m, t, None
    return out | {"t": t, "hp": max(0.0, hp)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--cabecas", help="os lugares das três cabeças, na ordem (sem ele, as de 08/12)")
    ap.add_argument("--sementes", type=int, default=2)
    ap.add_argument("--jeitos", default="hoje,nova,presa,sem a resposta")
    ap.add_argument("--cada", action="store_true", help="também cada cabeça sozinha (o terço dela, do começo)")
    ap.add_argument("--doze", action="store_true", help="cada uma das doze cabeças sozinha (com --cada)")
    a = ap.parse_args()
    pets, heads = room()
    if a.cabecas:
        heads = a.cabecas.split(",")
    print(f"a sala de 08/12: {len(pets)} bichinhos ({', '.join('#' + str(p['pet']) for p in pets)}); as cabeças: "
          + ", ".join(f"{D.BOSSES[h]['label']} ({D.MOMENTS[D.BOSSES[h]['key']]['answer']})" for h in heads))
    for p in heads:
        who = [f"#{x['pet']}" for x in pets if answers(x, p)]
        print(f"  quem responde {D.BOSSES[p]['label']}: {', '.join(who) or ('os combos' if D.MOMENTS[D.BOSSES[p]['key']]['answer'] == 'grupo' else 'ninguém')}")
    print(f"\n{'jeito':>15} | {'cai em':>8} | {'vida no fim':>11} | " + " | ".join(f"{D.BOSSES[h]['label'][:16]:>26}" for h in heads))
    print(f"{'':>15} | {'':>8} | {'':>11} | " + " | ".join(f"{'presa / a cabeça (min)':>26}" for _ in heads))
    for mode in a.jeitos.split(","):
        runs = [course(pets, heads, mode, s) for s in range(a.sementes)]
        t = statistics.fmean(r["t"] for r in runs)
        left = statistics.fmean(r["hp"] for r in runs)
        fell = all(r["hp"] <= 0 for r in runs)
        cells = []
        for j in range(3):
            pr = statistics.fmean(r["presa"][j] for r in runs) / 60
            ch = statistics.fmean(r["cabeca"][j] for r in runs) / 60
            cells.append(f"{pr:>11.1f} / {ch:>5.1f}" if ch else f"{'—':>19}")
        print(f"{mode:>15} | {(f'{t / 3600:.2f} h' if fell else 'não cai'):>8} | {left:>10.0%} | " + " | ".join(f"{c:>26}" for c in cells))
    if not a.cada:
        return
    print(f"\ncada cabeça sozinha, o terço dela (minutos; presa / até perder o terço; '>180' é não perder em três horas):")
    print(f"{'a cabeça':>22} | {'a resposta':>10} | " + " | ".join(f"{m:>17}" for m in a.jeitos.split(",")))
    for place in (D.QUEEN_FORMS + ("praca",) if a.doze else heads):
        cells = []
        for mode in a.jeitos.split(","):
            runs = [course(pets, [place] * 3, mode, s, only=1) for s in range(a.sementes)]
            pr = statistics.fmean(r["presa"][0] for r in runs) / 60
            ch = statistics.fmean(r["cabeca"][0] for r in runs) / 60
            done = all(r["hp"] <= 2 / 3 for r in runs)
            cells.append(f"{pr:>6.1f} / {(f'{ch:.0f}' if done else '>180'):>8}")
        print(f"{D.BOSSES[place]['label'][:22]:>22} | {D.MOMENTS[D.BOSSES[place]['key']]['answer']:>10} | " + " | ".join(f"{c:>17}" for c in cells))


if __name__ == "__main__":
    main()
