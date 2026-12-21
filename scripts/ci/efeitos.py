"""A fotografia dos efeitos: o que cada recurso faz no bichinho e quanto cada necessidade cai com o tempo.

O pedido do dono (20/12/2026): "os recursos e como eles afetam a fome, a energia etc. dos personagens também precisam ser
medidos". As constantes já estavam na fotografia do balanceamento; o efeito de usar, não. Esta fotografia roda as funções do
próprio jogo num bichinho de teste (sem banco, com a semente e a hora fixas) e guarda o resultado em
`tests/numeros/efeitos.json` (do dono, no CODEOWNERS). Mudou o que um item faz, ou a fórmula do tempo, muda a fotografia.

- **Usar cada item da sacola** (`pet._eat`): o bichinho com a fome, a alegria e a energia em 40 e a saúde em 50, e o que
  muda na fome, na alegria, na energia, na saúde, na experiência, nos dias de vida, nas forças, na afinidade e no mimo.
  O guaraná também entra uma segunda vez seguida (rende menos e tira mais saúde) e o néctar, a quarta vez (sem dias).
- **Os itens do rancho** (`petranch.effects`), nos três níveis: o quanto mudam o descanso, a fome, a alegria, a cura, a
  velhice e o enjoo, e o que fazem de tempos em tempos.
- **O tempo** (`pet.advance`): seis horas acordado e seis dormindo no rancho, para cada elemento; um dia sem comida e um dia
  triste; e seis horas acordado em cada lugar, com o que ele acha lá.
"""

from __future__ import annotations

import copy

NOW = 1_796_612_400.0  # segunda, 07/12/2026, 00 h no fuso do jogo
SEED = 7
LEVEL = 50
BARS = ("food", "joy", "energy", "health", "spoil")
RANCH = {"rest": "a energia volta ×", "food": "a fome cai ×", "joy": "a alegria cai ×", "heal": "sara ×",
         "fresh": "o carinho enjoa ×", "age": "parte do tempo que não envelhece"}
RESIDENTS = {"work": "trabalho ×", "xp": "experiência ×", "meal": "comida ×", "el": "elemento ×"}
NAMES = {"food": "fome", "joy": "alegria", "energy": "energia", "health": "saúde", "spoil": "mimo", "xp": "experiência"}


def _pet(element: str = "neutro", **bars) -> tuple[dict, dict]:
    from cardline import pet

    st = pet._fresh(dict.fromkeys(pet.STATS, 10), NOW, SEED)
    st.update({"xp": pet.xp_for(LEVEL), "food": 40.0, "joy": 40.0, "energy": 40.0, "health": 50.0, "items": {}} | bars)
    return {"name": "Regua", "seed": SEED, "element": element}, st


def _delta(before: dict, after: dict) -> dict:
    """O que mudou, com o nome de cada barra (só o que mudou)."""
    from ci_norm import norm

    from cardline import pet

    out = {NAMES[k]: after[k] - before[k] for k in (*BARS, "xp") if after[k] != before[k]}
    if after["span"] != before["span"]:
        out["dias de vida"] = (after["span"] - before["span"]) / pet.DAY
    out |= {f"força: {pet.STAT_LABELS[s].lower()}": after["stats"][s] - before["stats"][s] for s in pet.STATS
            if after["stats"][s] != before["stats"][s]}
    out |= {f"afinidade {e}": after["aff"].get(e, 0) - before["aff"].get(e, 0) for e in sorted(set(after["aff"]) | set(before["aff"]))
            if after["aff"].get(e, 0) != before["aff"].get(e, 0)}
    return norm(out)


def items() -> dict:
    """Usar cada item da sacola uma vez (e as repetições que rendem diferente)."""
    from cardline import pet

    out = {}
    for key in pet.ITEMS:
        row, st = _pet()
        repeats = {"guarana": 2, "nectar": 4}.get(key, 1)
        st["items"][key] = repeats
        for n in range(1, repeats + 1):
            st.update(food=40.0, joy=40.0, energy=40.0, health=50.0)  # cada vez parte das mesmas barras: só o costume fica
            before = copy.deepcopy(st)
            pet._eat(row, st, key, NOW + (n - 1) * 60, {})
            if n == 1 or n == repeats:
                label = pet.ITEMS[key]["label"] + ("" if n == 1 else f" · a {n}ª vez seguida")
                out[f"usar · {label}"] = _delta(before, st)
    return out


def ranch() -> dict:
    """O que cada item do rancho faz com ele em casa, nos três níveis."""
    from ci_norm import norm

    from cardline import petranch

    out = {}
    for key, spec in petranch.ITEMS.items():
        for level in (1, 2, 3):
            fx = petranch.effects([[key, level]], "neutro")
            out[f"rancho · {spec['label']} · nível {level}"] = norm({
                RANCH[k]: v for k, v in fx.items() if k in RANCH and v != petranch.NONE[k]}
                | ({"de tempos em tempos (o que, a cada quantas horas)": [[w, h, a] for _k, w, h, a in fx["timed"]]} if fx["timed"] else {})
                | ({"costume": fx["mold"]} if fx["mold"] else {})
                | {f"moradores: {RESIDENTS[k]}": v for k, v in fx["res"].items() if v not in (1.0, {})})
    return out


def _time(element: str, hours: float, place: str = "rancho", sleep: bool = False, **bars) -> dict:
    from cardline import pet

    _row, st = _pet(element, **({"food": 70.0, "joy": 70.0, "energy": 50.0, "health": 80.0} | bars))
    st["place"] = place
    st["stay"] = {"at": NOW, "finds": 0}
    if sleep:
        st["sleep_until"] = NOW + hours * pet.HOUR
    before = copy.deepcopy(st)
    pet.advance(st, NOW + hours * pet.HOUR, element)
    out = _delta(before, st)
    if st["items"]:
        out["achados"] = dict(sorted(st["items"].items()))
    if st["dead"]:
        out["morreu"] = st["dead"]["cause"]
    return out


def decay() -> dict:
    """Quanto cada necessidade cai (ou volta) com o tempo."""
    from cardline import pet

    out = {}
    for element in ("neutro", *pet.ELEMENTS):
        out[f"tempo · 6 h acordado no rancho · {element}"] = _time(element, 6)
        out[f"tempo · 6 h dormindo no rancho · {element}"] = _time(element, 6, sleep=True, energy=20.0)
    out["tempo · 24 h sem comida · neutro"] = _time("neutro", 24, food=0.0)
    out["tempo · 24 h triste · neutro"] = _time("neutro", 24, joy=0.0)
    for place in pet.PLACES:
        out[f"tempo · 6 h acordado · {place} · neutro"] = _time("neutro", 6, place)
    return out


def effects() -> dict:
    return items() | ranch() | decay()
