"""A árvore de talentos, os pontos por nível e os efeitos que chegam ao combate."""

from __future__ import annotations

from collections import Counter

from . import petpower

MILESTONES = (*range(5, 61, 5), 75, 90, 110, 130, 155, 180)
CAP = len(MILESTONES)
ROMAN = ("", "I", "II", "III", "IV", "V")
WEIGHTS = (0.0, .7, 1.2, 1.6, 1.9, 2.2)
ATTR_GAIN = .04
BRANCHES = ("golpe", "tanque", "arcano")
ATTRIBUTES = {"golpe": (("forca", "Força"), ("destreza", "Destreza")),
              "tanque": (("vida", "Vida"), ("defesa", "Defesa")),
              "arcano": (("inteligencia", "Inteligência"), ("velocidade", "Velocidade"))}
VARIANTS = {
    "firme": {"impacto": ("Impacto imediato", "Reforça o dano da pancada."),
              "corte": ("Corte profundo", "Converte o reforço da pancada em sangramento.")},
    "espinhos": {"devolucao": ("Contra-ataque", "Devolve mais dano a quem bate."),
                 "guarda": ("Guarda espinhosa", "Troca parte do reforço da devolução por guarda.")},
    "vastidao": {"area": ("Poder em área", "Aumenta a área do poder."),
                 "concentrado": ("Poder concentrado", "Concentra o poder em uma área menor para aumentar o impacto.")},
}
DESCRIPTIONS = {
    "duplo": "O golpe comum pode acertar duas vezes.",
    "aguia": "Aumenta o alcance dos golpes.",
    "certeiro": "Aumenta a chance de crítico.",
    "impeto": "Aumenta o ritmo dos golpes.",
    "foco": "Reforça o poder e antecipa o disparo nos graus II e IV.",
    "pedra": "Aumenta a lentidão dos inimigos ao redor.",
    "brilho": "Reforça o impacto do poder.",
    "fogo_vivo": "Prolonga o fogo do golpe e do poder.",
    "mare_cheia": "Prolonga a lentidão da água e reforça o empurrão.",
    "raiz_funda": "O golpe enrosca mais vezes e o cipó prende por mais tempo.",
    "corrente_longa": "Aumenta os saltos do Raio e reforça o estouro no grau V.",
    "pavor": "Prolonga a marca da Sombra.",
    "avalanche": "Prolonga a rachadura e o tremor.",
    "espinhos": "Devolve parte do dano recebido a quem bateu.",
    "casca": "Segura parte do dano recebido.",
    "vigor": "Aumenta a vida e regenera aos poucos durante a luta.",
    "gelo": "Deixa mais lento quem acertar um golpe comum nele.",
    "provocar": "Atrai inimigos com o grau I. Cada grau também reforça a guarda.",
    "firme": "Reforça o golpe comum e enfraquece o poder. Na Arena, o golpe pode tirar garra de quem leva.",
    "sangria": "O golpe comum deixa uma ferida que sangra por três segundos.",
    "letal": "O crítico bate mais forte.",
    "canalizar": "Reforça o poder e enfraquece o golpe comum.",
    "vastidao": "Aumenta a área coberta pelo poder.",
    "eco_arcano": "O impacto do poder às vezes sai com metade da força a mais.",
}


def description(key: str) -> str:
    return DESCRIPTIONS.get(key, petpower.TALENTS[key]["text"])


def new_tree(migrated: bool = False) -> dict:
    return {"version": 1, "free_reset": True, "migrated": migrated, "gates": {}, "variants": {}, "heritage": []}


def migrate(state: dict) -> None:
    """Devolve os pontos devidos pelo nível e guarda os talentos antigos para a linhagem."""
    if state.get("talent_tree"):
        return
    state["talents_before_tree"] = state.get("talents") or []
    state["talents"] = []
    state.pop("offers", None)
    state["talent_tree"] = new_tree(migrated=True)


def earned(level: int) -> int:
    return sum(n <= level for n in MILESTONES)


def spent(state: dict) -> int:
    return len(state.get("talents") or ()) + sum(len(gates) for gates in state["talent_tree"]["gates"].values())


def available(state: dict, level: int) -> int:
    return max(0, earned(level) - spent(state))


def next_level(level: int) -> int | None:
    return next((n for n in MILESTONES if n > level), None)


def inherit(state: dict, keys, nature: str) -> None:
    """Cada herança adianta um grau e consome um dos primeiros pontos da vida."""
    talents = state["talents"]
    for key in keys:
        spec = petpower.TALENTS.get(key)
        if spec and spec.get("element", nature) == nature and talents.count(key) < 2:
            talents.append(key)
            state["talent_tree"]["heritage"].append(key)


def reset(state: dict) -> None:
    state["talents"] = []
    state["talent_tree"].update(gates={}, variants={}, heritage=[])


def branch_ranks(ranks: Counter, build: str) -> list[int]:
    return [n for key, n in ranks.items() if petpower.TALENTS.get(key, {}).get("build") == build]


def gate_reason(state: dict, ranks: Counter, build: str, stage: str, points: int) -> str | None:
    gates = state["talent_tree"]["gates"].get(build, {})
    if stage in gates:
        return "Este nó de atributo já foi escolhido."
    if stage == "2" and "1" not in gates:
        return "Escolha o primeiro nó de atributo."
    required = int(stage) + 1
    if max(branch_ranks(ranks, build), default=0) < required:
        return f"Aprenda um talento de grau {ROMAN[required]} nesta trilha."
    return None if points else "Ganhe mais um ponto de talento."


def talent_reason(state: dict, key: str, rank: int, points: int) -> str | None:
    gates = state["talent_tree"]["gates"].get(petpower.TALENTS[key]["build"], {})
    if rank >= 3 and "1" not in gates:
        return "Escolha o primeiro nó de atributo da trilha para liberar o grau III."
    if rank >= 4 and "2" not in gates:
        return "Escolha o segundo nó de atributo da trilha para liberar os graus IV e V."
    return None if points else "Ganhe mais um ponto de talento."


def buy_talent(state: dict, level: int, nature: str, arg: str | None) -> tuple[str, int, str | None]:
    key, _, tail = (arg or "").partition(":")
    grade, _, variant = tail.partition(":")
    spec = petpower.TALENTS.get(key)
    if not spec or spec.get("element", nature) != nature:
        raise ValueError("Escolha um talento disponível na árvore do seu bichinho.")
    rank = state["talents"].count(key) + 1
    if rank >= len(ROMAN):
        raise ValueError("Este talento já está no grau V. Escolha outro.")
    if grade != str(rank):
        raise ValueError("O grau deste talento mudou. Abra a ficha de novo e confira os pontos.")
    if reason := talent_reason(state, key, rank, available(state, level)):
        raise ValueError(reason)
    options = VARIANTS.get(key, {}) if rank == 3 else {}
    if options and variant not in options:
        raise ValueError("Escolha uma das versões do grau III para aprender.")
    if variant and not options:
        raise ValueError("Escolha o próximo grau deste talento na ficha.")
    state["talents"].append(key)
    if variant:
        state["talent_tree"]["variants"][key] = variant
    chosen = state["talent_tree"]["variants"].get(key)
    return key, rank, VARIANTS[key][chosen][0] if chosen else None


def buy_gate(state: dict, level: int, arg: str | None) -> tuple[str, str, str]:
    build, _, tail = (arg or "").partition(":")
    stage, _, attr = tail.partition(":")
    labels = dict(ATTRIBUTES.get(build, ()))
    if attr not in labels or stage not in ("1", "2"):
        raise ValueError("Escolha um atributo disponível na trilha.")
    if reason := gate_reason(state, Counter(state["talents"]), build, stage, available(state, level)):
        raise ValueError(reason)
    state["talent_tree"]["gates"].setdefault(build, {})[stage] = attr
    return petpower.BUILDS[build], labels[attr], "III" if stage == "1" else "IV e V"


def stats(state: dict) -> dict:
    """Os nós dão atributos apenas em combate, sem virar forças permanentes do treino."""
    values = dict(state["stats"])
    gates = (state.get("talent_tree") or {}).get("gates", {})
    for attr, n in Counter(attr for gated in gates.values() for attr in gated.values()).items():
        values[attr] += n * max(1, round(values[attr] * ATTR_GAIN))
    return values


def spec_at(key: str, rank: int, variant: str | None = None) -> dict:
    """Efeito acumulado do grau. Cada inteiro tem marcos próprios para o ponto sempre render."""
    raw = petpower.TALENTS[key]["mod"]
    if not rank:
        return {name: petpower.NO_MOD[name] for name in raw}
    weight = WEIGHTS[rank]
    out = {name: value ** weight if name in petpower.MULT else value * weight for name, value in raw.items()}
    if key == "foco":
        out.update(every=(0, -1, -1, -2, -2)[rank - 1], splash=(1.02, 1.04, 1.06, 1.08, 1.10)[rank - 1])
    elif key == "corrente_longa":
        out.update(chain=(1, 2, 3, 4, 4)[rank - 1], splash=(1.0, 1.0, 1.0, 1.0, 1.06)[rank - 1])
    elif key == "raiz_funda":
        out["basic_chance"] = .2 + .1 * weight
    elif key == "provocar":
        out["taunt"] = 1
    if rank < 3:
        return out
    deep = weight - WEIGHTS[2]
    if key == "firme" and variant == "corte":
        out.update(dmg=raw["dmg"] ** WEIGHTS[2], bleed=.20 * deep)
    elif key == "espinhos" and variant == "guarda":
        out.update(thorns=raw["thorns"] * WEIGHTS[2], guard=.07 * deep)
    elif key == "vastidao" and variant == "concentrado":
        out.update(radius=raw["radius"] ** (WEIGHTS[2] - deep), focused_spell=.19 * deep)
    return out


def learned_mods(state: dict, gear: list[dict]) -> dict:
    paths = sorted((state.get("paths") or {}).values())
    ranks = state.get("talents") or []
    tree = state.get("talent_tree")
    if not tree:  # a régua histórica e as fichas antigas do salão mantêm os efeitos da regra de três graus
        return petpower.mods(ranks + paths, gear)
    effects = [spec_at(key, min(n, 5), tree["variants"].get(key)) for key, n in sorted(Counter(ranks).items()) if key in petpower.TALENTS]
    return petpower.mods(paths, gear + effects)


def lean(state: dict) -> str | None:
    """O investimento em talentos define a trilha. As escolhas únicas resolvem empates."""
    talents = state.get("talents") or []
    paths = list((state.get("paths") or {}).values())
    if not state.get("talent_tree"):
        return petpower.lean(talents + paths)
    scores = Counter(petpower.TALENTS[key]["build"] for key in talents if key in petpower.TALENTS)
    best = [key for key in BRANCHES if scores[key] == max(scores.values(), default=0)]
    if len(best) == 1:
        return best[0]
    return petpower.lean([key for key in paths if key in petpower.PATH_OF and petpower.PATH_OF[key][1]["build"] in best])


def effect(key: str, rank: int, variant: str | None = None) -> dict:
    current = spec_at(key, rank, variant)
    before = spec_at(key, rank - 1, variant)
    gain = {k: v / before.get(k, 1) if k in petpower.MULT else v - before.get(k, 0) for k, v in current.items()}
    return {"total": ", ".join(petpower._phrases(current)), "gain": ", ".join(petpower._phrases(gain)) if rank > 1 else None}


def variant_view(key: str, variant: str) -> dict:
    label, text = VARIANTS[key][variant]
    return {"key": variant, "label": label, "text": text}


def view(state: dict, level: int, nature: str) -> dict:
    tree = state["talent_tree"]
    ranks = Counter(state["talents"])
    points = available(state, level)
    branches = []
    for build in BRANCHES:
        group = tree["gates"].get(build, {})
        gates = []
        for stage, opens in (("1", "III"), ("2", "IV e V")):
            reason = gate_reason(state, ranks, build, stage, points)
            gates.append({"stage": int(stage), "opens": opens, "chosen": group.get(stage), "reason": reason, "can_buy": not reason,
                          "options": [{"key": attr, "label": label, "text": f"+{round(ATTR_GAIN * 100)}% de {label.lower()} em combate (pelo menos 1)."}
                                      for attr, label in ATTRIBUTES[build]]})
        talents = []
        for key, spec in petpower.TALENTS.items():
            if spec["build"] != build or spec.get("element", nature) != nature:
                continue
            rank = min(ranks[key], 5)
            variant = tree["variants"].get(key)
            next_rank = None
            if rank < 5:
                reason = talent_reason(state, key, rank + 1, points)
                next_rank = {"rank": rank + 1, "roman": ROMAN[rank + 1], "effect": effect(key, rank + 1, variant),
                             "variants": [variant_view(key, v) | {"effect": effect(key, 3, v)} for v in VARIANTS.get(key, {})] if rank == 2 else [],
                             "reason": reason, "can_buy": not reason}
            talents.append({"key": key, "rank": rank, "roman": ROMAN[rank], "build": build, "tier": spec["tier"],
                            "label": spec["label"], "text": description(key), "effect": effect(key, rank, variant) if rank else None,
                            "next": next_rank, "variant": variant_view(key, variant) if variant else None,
                            "inherited": tree["heritage"].count(key)})
        branches.append({"key": build, "label": petpower.BUILDS[build], "spent": sum(branch_ranks(ranks, build)) + len(group),
                         "gates": gates, "talents": talents})
    used = spent(state)
    return {"cap": CAP, "earned": earned(level), "available": points, "spent": used, "next": next_level(level),
            "migrated": tree.get("migrated", False), "free_reset": tree["free_reset"], "can_reset": bool(used), "branches": branches}


def ranged(multiplier: float, distance: float, reach: float) -> float:
    return 1 + multiplier * (2 * min(1.0, distance / max(reach, 1.0)) - 1)


def streak(memory: dict, target: int, power: float) -> float:
    if not power:
        return 0.0
    n = min(3, memory.get("streak", 0)) if target == memory.get("streak_target") else 0
    memory.update(streak_target=target, streak=n + 1)
    return n * power


def bleed_cut(mark: list | None, now: float, src: int, fraction: float) -> float:
    """Adianta uma parte da ferida do próprio atacante e encurta a duração pelo mesmo valor."""
    if not fraction or not mark or mark[0] <= now or mark[2] != src:
        return 0.0
    seconds = (mark[0] - now) * fraction
    mark[0] -= seconds
    return seconds * mark[1]


def ready_riposte(memory: dict, fighter: dict, damage: float, maximum: float) -> None:
    if fighter.get("riposte") and damage >= .08 * maximum:
        memory["riposte"] = max(memory.get("riposte", 0.0), min(fighter["dmg"] * .35, damage * fighter["riposte"]))


def control_recovery(memory: dict, controlled: bool, hp: float, fraction: float) -> float:
    if not fraction:
        return 0.0
    if controlled:
        memory.setdefault("controlled_hp", hp)
        return 0.0
    return max(0.0, memory.pop("controlled_hp", hp) - hp) * fraction


def spell_multiplier(memory: dict, fighter: dict, target: int) -> float:
    extra = fighter.get("focused_spell", 0.0)
    if fraction := fighter.get("spell_mark"):
        if memory.pop("spell_target", None) == target:
            extra += fraction
        else:
            memory["spell_target"] = target
    return 1 + extra
