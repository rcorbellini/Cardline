"""A árvore de talentos, os pontos por nível e os efeitos que chegam ao combate."""

from __future__ import annotations

from collections import Counter

from . import petpower, petsupport

MILESTONES = tuple(range(5, 401, 5))
CAP = len(MILESTONES)
ROMAN = ("", "I", "II", "III", "IV", "V")
WEIGHTS = (0.0, .7, 1.2, 1.6, 1.9, 2.2)
GATES = {
    "1": (2, 3, "Grau III"),
    "2": (3, 5, "Graus IV e V"),
    "3": (5, 7, "Último atributo"),
    "4": (5, 9, "Escolha única"),
}
TREE_VERSION = 5  # a 5 (14/12/2026): o refazer virou o Elixir do esquecimento, e os grátis guardados viraram um elixir na conta
PATH_SLOTS = tuple(petpower.PATHS)
BRANCHES = ("golpe", "tanque", "arcano", "suporte")
ATTRIBUTES = {"suporte": (("aid_range", "Alcance de ajuda"), ("aid_force", "Força da ajuda")),
              "golpe": (("forca", "Força"), ("destreza", "Destreza")),
              "tanque": (("vida", "Vida"), ("defesa", "Defesa")),
              "arcano": (("inteligencia", "Inteligência"), ("velocidade", "Velocidade"))}
VARIANTS = {
    "bolha": {"absorcao": ("Bolha reforçada", "Continua absorvendo dano de qualquer origem por quatro segundos."),
              "manto": ("Manto Elemental", "Substitui a bolha por dois segundos de imunidade ao elemento primário ativo do suporte. Cada aliado pode recebê-lo uma vez por elemento a cada 12 segundos.")},
    "limpar_ferida": {"limpeza": ("Limpeza rápida", "Reduz o intervalo da limpeza para sete segundos."),
                      "revezamento": ("Revezamento", "Ao limpar, cede parte do tempo do próprio ataque ao aliado para ele agir antes.")},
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
    "impeto": "Aumenta o ritmo dos golpes; o poder sai um golpe depois (dois a partir do grau III).",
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
    return {"version": TREE_VERSION, "migrated": migrated, "gates": {}, "variants": {}, "heritage": []}


def migrate(state: dict) -> None:
    """Traz o estado para a árvore por talento, mantendo os graus e o refazer."""
    tree = state.get("talent_tree")
    if not tree:
        state["talents_before_tree"] = state.get("talents") or []
        state["talents"] = []
        state.pop("offers", None)
        state["talent_tree"] = new_tree(migrated=True)
        state.pop("path_due", None)
        return
    if tree["version"] == 1:
        _migrate_gates(state, tree)
    # o refazer grátis de cada bichinho e o completo do reset dos talentos (03/12/2026) saíram em 14/12/2026: quem tinha
    # algum guardado ganhou um Elixir do esquecimento na conta (`db._respec_potions`)
    tree.pop("free_reset", None)
    tree.pop("full_reset", None)
    if tree["version"] < TREE_VERSION:
        tree["version"] = TREE_VERSION
        tree.pop("masteries", None)
        state.pop("path_due", None)


def _migrate_gates(state: dict, tree: dict) -> None:
    ranks = Counter(state["talents"])
    gates = {}
    for branch, old_gates in tree["gates"].items():
        eligible = sorted((key for key in ranks if petpower.TALENTS.get(key, {}).get("build") == branch),
                          key=lambda key: -ranks[key])
        for stage, attr in sorted(old_gates.items()):
            minimum = GATES[stage][0]
            # Replica o portão quando um grau já comprado depende dele. Um portão adiantado vai para o talento mais alto.
            required = [key for key in eligible if ranks[key] > minimum]
            if not required and eligible and ranks[eligible[0]] == minimum:
                required = eligible[:1]
            for key in required:
                gates.setdefault(key, {})[stage] = attr
                if stage == "2":
                    gates[key].setdefault("1", old_gates["1"])
    tree["gates"] = gates


def earned(level: int) -> int:
    return sum(n <= level for n in MILESTONES)


def spent(state: dict) -> int:
    tree = state["talent_tree"]
    return len(state.get("talents") or ()) + sum(len(gates) for gates in tree["gates"].values())


def available(state: dict, level: int) -> int:
    return max(0, earned(level) - spent(state))


def branch_spent(state: dict, build: str) -> int:
    """Os pontos gastos num galho: cada grau dos talentos dele, cada nó de atributo deles e o custo de cada pedra-chave (a
    árvore v2, `petskills`). É a conta que destrava a habilidade e as pedras (o checklist dos talentos v2, G7)."""
    gates = (state.get("talent_tree") or {}).get("gates") or {}
    total = 0
    for key, n in Counter(state.get("talents") or ()).items():
        spec = petpower.TALENTS.get(key) or {}
        if spec.get("build") == build:
            total += n * spec.get("cost", 1) + len(gates.get(key) or {})
    return total


def next_level(level: int, used: int = 0) -> int | None:
    return next((n for i, n in enumerate(MILESTONES, 1) if n > level and i > used), None)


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
    state.pop("path_due", None)


def gate_reason(state: dict, key: str, rank: int, stage: str, points: int) -> str | None:
    gates = state["talent_tree"]["gates"].get(key, {})
    if stage in gates:
        return "Este atributo já foi escolhido."
    required, _, _ = GATES[stage]
    if rank < required:
        return f"Aprenda o grau {ROMAN[required]} deste talento."
    if stage == "4" and "3" not in gates:
        return "Aprenda o atributo anterior deste talento."
    return None if points else "Ganhe mais um ponto de talento."


def talent_reason(state: dict, key: str, rank: int, points: int) -> str | None:
    gates = state["talent_tree"]["gates"].get(key, {})
    if rank >= 3 and "1" not in gates:
        return "Escolha o primeiro nó de atributo deste talento para liberar o grau III."
    if rank >= 4 and "2" not in gates:
        return "Escolha o segundo nó de atributo deste talento para liberar os graus IV e V."
    from . import petskills  # a trava do grau III da árvore v2 (desligada no jogo: `petskills.LIVE` vazio)
    if reason := petskills.rank_lock(state, key, rank, lean(state)):
        return reason
    return None if points else "Ganhe mais um ponto de talento."


def completions(state: dict) -> int:
    gates = (state.get("talent_tree") or {}).get("gates", {})
    return sum("4" in nodes for nodes in gates.values())


def unlocked_paths(state: dict) -> tuple[int, ...]:
    return PATH_SLOTS[:completions(state)]


def active_paths(state: dict) -> list[str]:
    """Os efeitos antigos voltam na mesma ordem, um por caminho concluído."""
    chosen = state.get("paths") or {}
    tree = state.get("talent_tree") or {}
    if tree.get("version", 0) < TREE_VERSION:
        return list(chosen.values())  # as fichas históricas do salão e a bancada antiga
    return [chosen[str(n)] for n in unlocked_paths(state) if str(n) in chosen]


def _talent(key: str, nature: str) -> dict:
    spec = petpower.TALENTS.get(key)
    if not spec or spec.get("element", nature) != nature:
        raise ValueError("Escolha um talento disponível para a natureza do seu bichinho.")
    return spec


def buy_talent(state: dict, level: int, nature: str, arg: str | None) -> tuple[str, int, str | None]:
    key, _, tail = (arg or "").partition(":")
    grade, _, variant = tail.partition(":")
    _talent(key, nature)
    rank = state["talents"].count(key) + 1
    if rank >= len(ROMAN):
        raise ValueError("Este talento já está no grau V. Confira o caminho para o grau único na ficha.")
    if grade != str(rank):
        raise ValueError("O grau deste talento mudou. Abra a ficha de novo e confira os pontos.")
    if reason := talent_reason(state, key, rank, available(state, level)):
        raise ValueError(reason)
    options = VARIANTS.get(key, {}) if rank == 5 else {}
    if options and variant not in options:
        raise ValueError("Escolha uma das versões do grau V para aprender.")
    if variant and not options:
        raise ValueError("A versão especial só pode ser escolhida no grau V.")
    state["talents"].append(key)
    if variant:
        state["talent_tree"]["variants"][key] = variant
    return key, rank, options[variant][0] if variant else None


def buy_gate(state: dict, level: int, nature: str, arg: str | None) -> tuple[str, str, int, str]:
    key, _, tail = (arg or "").partition(":")
    stage, _, attr = tail.partition(":")
    spec = _talent(key, nature)
    labels = dict(ATTRIBUTES[spec["build"]])
    if stage not in GATES or attr not in labels:
        raise ValueError("Escolha um atributo disponível no caminho deste talento.")
    if reason := gate_reason(state, key, state["talents"].count(key), stage, available(state, level)):
        raise ValueError(reason)
    state["talent_tree"]["gates"].setdefault(key, {})[stage] = attr
    return spec["label"], labels[attr], GATES[stage][1], stage


def stats(state: dict) -> dict:
    """Os nós somam pontos fixos à base de combate, como treino que volta ao refazer."""
    values = dict(state["stats"])
    tree = state.get("talent_tree")
    if tree and tree["version"] >= 2:
        for gates in tree["gates"].values():
            for stage, attr in gates.items():
                if attr in values:
                    values[attr] += GATES[stage][1]
    return values


def spec_at(key: str, rank: int, variant: str | None = None) -> dict:
    """Efeito acumulado do grau. Cada inteiro tem marcos próprios para o ponto sempre render."""
    raw = petpower.TALENTS[key]["mod"]
    if key in petsupport.TALENTS:
        out = {petsupport.TALENTS[key][0]: rank}
        if rank == 5 and variant == "manto":
            out["aid_mantle"] = 1
        if rank == 5 and variant == "revezamento":
            out["aid_relay"] = 1
        return out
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
    if rank < 5:
        return out
    deep = weight - WEIGHTS[4]
    if key == "firme" and variant == "corte":
        out.update(dmg=raw["dmg"] ** WEIGHTS[4], bleed=.4 * deep)
    elif key == "espinhos" and variant == "guarda":
        out.update(thorns=raw["thorns"] * WEIGHTS[4], guard=.14 * deep)
    elif key == "vastidao" and variant == "concentrado":
        out.update(radius=raw["radius"] ** (WEIGHTS[4] - deep), focused_spell=.32 * deep)
    return out


def learned_mods(state: dict, gear: list[dict], caps: bool = True) -> dict:
    paths = sorted(active_paths(state))
    ranks = state.get("talents") or []
    tree = state.get("talent_tree")
    if not tree:  # a régua histórica e as fichas antigas do salão mantêm os efeitos da regra de três graus
        return petpower.mods(ranks + paths, gear, caps)
    effects = [spec_at(key, min(rank, 5), tree["variants"].get(key))
               for key, rank in sorted(Counter(ranks).items()) if key in petpower.TALENTS]
    support_nodes = Counter()
    for gates in tree["gates"].values():
        for stage, attr in gates.items():
            if attr in ("aid_range", "aid_force"):
                support_nodes[attr] += GATES[stage][1]
    return petpower.mods(paths, gear + effects + [support_nodes], caps)


def lean(state: dict) -> str | None:
    """O investimento em talentos define a trilha. As escolhas únicas resolvem empates."""
    talents = state.get("talents") or []
    paths = active_paths(state)
    if not state.get("talent_tree"):
        return petpower.lean(talents + paths)
    scores = Counter(petpower.TALENTS[key]["build"] for key in talents if key in petpower.TALENTS)
    best = [key for key in BRANCHES if scores[key] == max(scores.values(), default=0)]
    if len(best) == 1:
        return best[0]
    return petpower.lean([key for key in paths if key in petpower.PATH_OF and petpower.PATH_OF[key][1]["build"] in best])


def effect(key: str, rank: int, variant: str | None = None) -> dict:
    if key in petsupport.TALENTS:
        total = petsupport.grade_text(key, rank)
        if variant:
            total += " " + VARIANTS[key][variant][1]
        return {"total": total, "gain": petsupport.grade_gain(key, rank) if rank > 1 else None}
    current = spec_at(key, rank, variant)
    before = spec_at(key, rank - 1, variant)
    gain = {k: v / before.get(k, 1) if k in petpower.MULT else v - before.get(k, 0) for k, v in current.items()}
    return {"total": ", ".join(petpower._phrases(current)), "gain": ", ".join(petpower._phrases(gain)) if rank > 1 else None}


def variant_view(key: str, variant: str) -> dict:
    label, text = VARIANTS[key][variant]
    return {"key": variant, "label": label, "text": text}


def _node_text(attr: str, label: str, amount: int) -> str:
    if attr == "aid_range":
        return f"+{petpower._pct(amount * .12)} de distância para ajudar aliados."
    if attr == "aid_force":
        return f"+{petpower._pct(amount * .3)}% de força na cura, na bolha, na garra cedida e na abertura."
    return f"+{amount} pontos de {label} na base de combate."


def view(state: dict, level: int, nature: str) -> dict:
    tree = state["talent_tree"]
    ranks = Counter(state["talents"])
    points = available(state, level)
    branches = []
    for build in BRANCHES:
        talents = []
        spent_here = 0
        for key, spec in petpower.TALENTS.items():
            if spec["build"] != build or spec.get("element", nature) != nature:
                continue
            rank = min(ranks[key], 5)
            picked = tree["variants"].get(key)
            variant = picked if rank == 5 else None
            chosen = tree["gates"].get(key, {})
            gates = []
            for stage, (_, amount, opens) in GATES.items():
                reason = gate_reason(state, key, rank, stage, points)
                gates.append({"stage": int(stage), "opens": opens, "chosen": chosen.get(stage), "reason": reason, "can_buy": not reason,
                              "options": [{"key": attr, "label": label, "points": amount,
                                           "text": _node_text(attr, label, amount)} for attr, label in ATTRIBUTES[build]]})
            variants = [variant_view(key, v) | {"effect": effect(key, 5, v)} for v in VARIANTS.get(key, {})]
            next_rank = None
            if rank < 5:
                reason = talent_reason(state, key, rank + 1, points)
                next_rank = {"rank": rank + 1, "roman": ROMAN[rank + 1], "effect": effect(key, rank + 1, picked),
                             "variants": variants if rank == 4 else [], "reason": reason, "can_buy": not reason}
            talents.append({"key": key, "rank": rank, "roman": ROMAN[rank], "build": build, "tier": spec["tier"], "label": spec["label"],
                            "text": description(key), "effect": effect(key, rank, variant) if rank else None,
                            "next": next_rank, "variants": variants, "variant": variant_view(key, variant) if variant else None,
                            "gates": gates, "complete": "4" in chosen, "inherited": tree["heritage"].count(key)})
            spent_here += rank + len(chosen)
        branches.append({"key": build, "label": petpower.BUILDS[build], "spent": spent_here, "talents": talents})
    used = spent(state)
    return {"cap": CAP, "earned": earned(level), "available": points, "spent": used, "next": next_level(level, used),
            "completed": completions(state), "migrated": tree.get("migrated", False), "can_reset": bool(used), "branches": branches}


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
