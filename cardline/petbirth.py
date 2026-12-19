"""O Nascimento: a parte da ficha travada no ovo (o passo F1 da ficha, `docs/bichinho-ficha.md`, seção 3).

O dono (19/12/2026): "o bichinho precisa continuar tendo um set de características que é travado no nascimento, isso já dá
um norte de que build e em que contexto ele seria bom (arena, pvp, expedição, defesa, chefes, ou até mesmo não serve pra
nada disso e é apenas de coleções, isso é válido, o jogo é um gacha)".

- **Os Dons e os Defeitos** (`GIFTS`): de um a três Dons e de zero a dois Defeitos por ovo, pelo peso da raridade
  (`COUNTS`) e um pouco do elemento (`bias`). Cada um tem o contexto em que pesa. O primeiro Dom vem à vista (a pista de
  quem ele é); os outros ficam escondidos até o contexto deles acontecer na vida dele (`REVEAL`, `discover`), para o
  potencial ser descoberto jogando e não lido no ovo.
- **A terra natal e os tempos:** o lugar do mundo de que ele é (`HOMELANDS`), o tempo que ele adora e o que ele detesta,
  além do que o elemento já diz.
- **A Vocação** (`vocation`): de zero a cinco estrelas em cada contexto (a arena, a defesa, os chefões, a expedição, a
  companhia e a coleção), tirada só do que nasce com ele (o talento em cada força, os eixos de nascença, a raridade, os
  Dons e os Defeitos, o brilho e o jeito do corpo). As faixas (`STAR_CUTS`) foram medidas em 4.000 ovos comuns para
  dar 8% sem estrela, 17% com uma, 25% com duas, 25% com três, 17% com quatro e 8% com cinco; o raro tende a mais. A
  coleção tem faixas fixas, pela raridade e pelo brilho.

Nada disto muda a luta ainda: os Dons e os Defeitos entram nas decisões com o motor de comportamento (o passo F5). Tudo
sai da semente e do ovo e fica em `state.birth`, igual para sempre; só a lista do que já foi descoberto cresce.
"""

from __future__ import annotations

import random

VERSION = 1
CONTEXTS = {"arena": "Arena", "defesa": "Defesa", "chefoes": "Chefões", "expedicao": "Expedição", "companhia": "Companhia",
            "colecao": "Coleção"}
RARITY_RANK = {"comum": 0.0, "incomum": .25, "raro": .5, "epico": .75, "lendario": 1.0}
TALENT_EXTRA = {"comum": 0.0, "incomum": .1, "raro": .2, "epico": .4, "lendario": .6}  # o que a raridade soma no talento (`pet.MON_RARITIES`)
FIGHTS = ("arena", "defesa", "chefoes", "expedicao")  # os contextos de jogo; sem estrela neles, ele nasceu para a coleção
# quantos Dons (1, 2, 3) e quantos Defeitos (0, 1, 2), pela raridade
COUNTS = {
    "comum": ((.6, .35, .05), (.3, .5, .2)),
    "incomum": ((.45, .45, .1), (.4, .45, .15)),
    "raro": ((.3, .5, .2), (.5, .4, .1)),
    "epico": ((.15, .55, .3), (.6, .35, .05)),
    "lendario": ((.05, .5, .45), (.75, .25, 0.0)),
}
# o catálogo: (o nome, o que faz, o contexto em que pesa, os elementos que o trazem mais)
GIFTS = {
    "faro": ("Faro", "Acha o caminho das coisas boas: escolhe melhor a trilha na expedição.", "expedicao", ("folha",)),
    "sangue_frio": ("Sangue-frio", "Não se abala com a fúria do chefão e lê o aviso do combo antes.", "chefoes", ("rocha", "sombra")),
    "olho_de_aguia": ("Olho de águia", "Escolhe o alvo certo de longe: o ferido, o que ameaça o aliado.", "arena", ("raio", "sombra")),
    "coracao_de_bando": ("Coração de bando", "Rende mais com os aliados que conhece e puxa os combos.", "companhia", ("mare",)),
    "lobo_solitario": ("Lobo solitário", "Rende mais sozinho: o desafio um contra um é o dele.", "arena", ("brasa", "sombra")),
    "pe_de_vento": ("Pé de vento", "Recua e volta na hora certa.", "arena", ("raio",)),
    "muralha_nata": ("Muralha nata", "Segura o posto mesmo perdendo.", "defesa", ("rocha",)),
    "filho_da_tempestade": ("Filho da tempestade", "O mau tempo o anima.", "expedicao", ("raio", "mare")),
    "sono_leve": ("Sono leve", "Cochila menos na defesa e acorda com o perigo.", "defesa", ()),
    "estomago_de_ferro": ("Estômago de ferro", "Come de tudo sem enjoar; a comida rara rende mais nele.", "companhia", ("folha",)),
    "memoria_longa": ("Memória longa", "Aprende devagar e esquece mais devagar ainda.", "chefoes", ("rocha",)),
    "aprendiz_rapido": ("Aprendiz rápido", "Aprende rápido e esquece rápido.", "arena", ("raio",)),
    "carisma": ("Carisma", "Os outros bichinhos se aliam mais com ele.", "companhia", ("mare", "folha")),
    "instinto_de_caca": ("Instinto de caça", "Persegue o ferido e finaliza.", "arena", ("brasa",)),
    "calma_de_pedra": ("Calma de pedra", "O humor oscila menos.", "defesa", ("rocha", "folha")),
    "olhos_de_vitrine": ("Olhos de vitrine", "Nasceu bonito: brilha na vitrine e na coleção.", "colecao", ()),
}
FLAWS = {
    "medo_de_altura": ("Medo de altura", "Evita o Pico e rende menos lá.", "expedicao", ("mare",)),
    "glutao": ("Glutão", "Pensa em comida no meio da luta.", "companhia", ()),
    "distraido": ("Distraído", "Às vezes perde a janela do poder.", "chefoes", ("folha",)),
    "esquentado": ("Esquentado", "Persegue quem o acertou, mesmo quando não devia.", "arena", ("brasa",)),
    "medroso_do_escuro": ("Medroso do escuro", "A noite e a Gruta pesam nele.", "expedicao", ("raio", "folha")),
    "ciumento": ("Ciumento", "Rende menos quando o dono cuida de outro.", "companhia", ()),
    "desajeitado": ("Desajeitado", "Erra mais no mini jogo.", "defesa", ("rocha",)),
    "friorento": ("Friorento", "O frio e a neve o derrubam.", "expedicao", ("brasa",)),
}
EXCLUDES = ({"lobo_solitario", "coracao_de_bando"}, {"memoria_longa", "aprendiz_rapido"}, {"sono_leve", "calma_de_pedra"})
BIAS = 2.0  # o elemento dobra o peso dos Dons e dos Defeitos dele
HOMELANDS = ("praia", "bosque", "pico", "gruta", "pedreira", "vulcao", "pantano", "geleira", "dunas")
WEATHERS = ("sol", "nublado", "chuva", "tempestade", "neve", "nevoa", "calor", "vento")
# o que revela um Dom ou Defeito escondido: o contexto dele aconteceu na vida (o estado já conta isso)
REVEAL = {
    "arena": lambda st: st.get("wins", 0) + st.get("losses", 0) > 0,
    "defesa": lambda st: (st.get("deeds") or {}).get("defense", 0) > 0,
    "expedicao": lambda st: bool(st.get("trip")) or bool((st.get("stay") or {}).get("finds")),
    "companhia": lambda st: bool(st.get("bonds")) or st.get("level", 1) >= 10,
    "chefoes": lambda st: st.get("level", 1) >= 60,
    "colecao": lambda st: True,
}
# os pesos de cada contexto na Vocação (o talento em cada força, de 0 a 1; os eixos, de 0 a 1; a raridade; o resto)
STAR_CUTS = {  # medidos em 4.000 ovos comuns (`scripts/bichinho_vocacao.py --medir`): o valor a partir do qual vale cada estrela
    "arena": (0.269, 0.349, 0.43, 0.517, 0.612),
    "defesa": (0.184, 0.271, 0.356, 0.439, 0.536),
    "chefoes": (0.197, 0.274, 0.348, 0.421, 0.506),
    "expedicao": (0.168, 0.266, 0.356, 0.447, 0.552),
    "companhia": (0.132, 0.227, 0.333, 0.437, 0.532),
    # a coleção não se mede nos comuns (quase todos valem zero nela): as faixas são fixas, pela raridade, o brilho, os olhos de
    # duas cores e os Olhos de vitrine. O comum sem nada não tem estrela; o lendário brilhante tem cinco
    "colecao": (0.05, 0.15, 0.3, 0.5, 0.7),
}


def _pick(rng: random.Random, pool: dict, n: int, element: str, taken: set[str]) -> list[str]:
    out: list[str] = []
    for _ in range(n):
        keys = [k for k in pool if k not in taken and not any(k in ex and taken & (ex - {k}) for ex in EXCLUDES)]
        if not keys:
            break
        weights = [BIAS if element in pool[k][3] else 1.0 for k in keys]
        k = rng.choices(keys, weights)[0]
        out.append(k)
        taken.add(k)
    return out


def roll(seed: int, rarity: str, element: str) -> dict:
    """O que o ovo traz: os Dons, os Defeitos, a terra natal e os tempos (a Vocação é calculada depois, com o resto do
    nascimento). Sempre o mesmo para a mesma semente, raridade e elemento."""
    rng = random.Random(f"{seed}:nascimento")
    gifts_w, flaws_w = COUNTS.get(rarity, COUNTS["comum"])
    taken: set[str] = set()
    gifts = _pick(rng, GIFTS, rng.choices((1, 2, 3), gifts_w)[0], element, taken)
    flaws = _pick(rng, FLAWS, rng.choices((0, 1, 2), flaws_w)[0], element, taken)
    likes, hates = rng.sample(WEATHERS, 2)
    return {"gifts": gifts, "flaws": flaws, "home": rng.choice(HOMELANDS), "likes": likes, "hates": hates}


def _n(apt: dict[str, float], extra: float, *stats: str) -> float:
    """O talento nascido nas forças, de 0 a 1, sem o que a raridade soma (`extra`): a Vocação é o jeito, não a força."""
    return sum(min(1.0, max(0.0, apt[s] - extra - .6)) for s in stats) / len(stats)


def scores(apt: dict[str, float], axes: dict[str, float], rarity: str, gifts: list[str], flaws: list[str], shiny: bool,
           quirks: dict) -> dict[str, float]:
    """O valor de nascença em cada contexto, de 0 a perto de 1 (o que vira as estrelas)."""
    a = {k: (v + 1) / 2 for k, v in axes.items()}
    rar = RARITY_RANK.get(rarity, 0.0)
    x = TALENT_EXTRA.get(rarity, 0.0)
    add = {c: .12 * sum(GIFTS[g][2] == c for g in gifts) - .1 * sum(FLAWS[f][2] == c for f in flaws) for c in CONTEXTS}
    return {  # a raridade só pesa na coleção: nos outros, a Vocação diz o jeito, e a força da raridade já vem nas forças
        "arena": .4 * _n(apt, x, "forca", "velocidade", "destreza") + .2 * a["coragem"] + .15 * a["orgulho"] + add["arena"],
        "defesa": .45 * _n(apt, x, "defesa", "vida") + .2 * a["disciplina"] + add["defesa"],
        "chefoes": .4 * _n(apt, x, "inteligencia", "vida") + .15 * a["coragem"] + .1 * a["laco"] + add["chefoes"],
        "expedicao": .35 * a["curiosidade"] + .2 * _n(apt, x, "velocidade") + .15 * _n(apt, x, "vida") + add["expedicao"],
        "companhia": .45 * a["laco"] + .15 * (1 - a["orgulho"]) + add["companhia"],
        "colecao": .6 * rar + .2 * shiny + .15 * bool(quirks.get("odd")) + add["colecao"],
    }


def stars(context: str, value: float) -> int:
    return sum(value >= cut for cut in STAR_CUTS[context])


def ensure(state: dict, seed: int, element: str, apt: dict[str, float], axes: dict[str, float]) -> dict:
    """Grava o nascimento no estado, uma vez: o que o ovo trouxe e a Vocação (o de antes da ficha ganha o dele, pela
    semente e pela raridade). `axes` são os eixos de nascença (`petidentity`), `apt` o talento em cada força."""
    birth = state.get("birth") or {}
    if birth.get("v") == VERSION and birth.get("seed") == seed:
        return birth
    rolled = roll(seed, state.get("rarity", "comum"), element)
    value = scores(apt, axes, state.get("rarity", "comum"), rolled["gifts"], rolled["flaws"], bool(state.get("shiny")),
                   state.get("quirks") or {})
    state["birth"] = birth = {"v": VERSION, "seed": seed, "element": element, **rolled,
                              "vocation": {c: stars(c, v) for c, v in value.items()},
                              "found": {rolled["gifts"][0]: state.get("born", 0.0)} if rolled["gifts"] else {}}
    return birth


def discover(state: dict, now: float) -> list[str]:
    """Os Dons e os Defeitos escondidos cujo contexto já aconteceu na vida dele passam a aparecer. Devolve os novos."""
    birth = state.get("birth")
    if not birth:
        return []
    new = []
    for key in birth["gifts"] + birth["flaws"]:
        context = (GIFTS.get(key) or FLAWS[key])[2]
        if key not in birth["found"] and REVEAL[context](state):
            birth["found"][key] = round(now)
            new.append(key)
    return new


def view(state: dict, places: dict, weathers: dict) -> dict:
    """O Nascimento para a página e a API: a Vocação em estrelas, os Dons e os Defeitos (os escondidos só como "?", com o
    contexto que os revela), a terra natal e os tempos."""
    birth = state.get("birth")
    if not birth:
        return {}

    def item(key: str, kind: str) -> dict:
        label, text, context, _ = (GIFTS if kind == "dom" else FLAWS)[key]
        seen = key in birth["found"]
        return {"kind": kind, "context": context, "context_label": CONTEXTS[context], "hidden": not seen,
                **({"key": key, "label": label, "text": text} if seen else {})}

    voc = birth["vocation"]
    top = max(voc.values())
    if max(voc[c] for c in FIGHTS) <= 1:
        born_for = "a coleção" if voc["colecao"] >= 2 else "viver em paz"
    else:
        best = [CONTEXTS[c] for c in CONTEXTS if voc[c] == top]
        born_for = " e ".join([", ".join(best[:-1]), best[-1]] if len(best) > 1 else best)
    return {
        "born_for": born_for,
        "vocation": [{"key": c, "label": label, "stars": voc[c]} for c, label in CONTEXTS.items()],
        "gifts": [item(k, "dom") for k in birth["gifts"]],
        "flaws": [item(k, "defeito") for k in birth["flaws"]],
        "home": {"key": birth["home"], "label": places.get(birth["home"], {}).get("label", birth["home"])},
        "likes": {"key": birth["likes"], "label": weathers.get(birth["likes"], birth["likes"])},
        "hates": {"key": birth["hates"], "label": weathers.get(birth["hates"], birth["hates"])},
    }
