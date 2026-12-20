"""O Nascimento: a parte da ficha travada no ovo (o passo F1 da ficha, `docs/bichinho-ficha.md`, seção 3).

O dono (19/12/2026): "o bichinho precisa continuar tendo um set de características que é travado no nascimento, isso já dá
um norte de que build e em que contexto ele seria bom (arena, pvp, expedição, defesa, chefes, ou até mesmo não serve pra
nada disso e é apenas de coleções, isso é válido, o jogo é um gacha)".

O dono, logo depois (19/12/2026): "ele não deve nascer com bônus na arena ou ganhar algo assim, ele deve nascer com coisas
do personagem e essas coisas que vão representar comportamentos diferentes nos contextos e levam ele a ser melhor ou pior
[...] ele nasce com algo que esse algo no contexto de chefe pode ser bom mas no contexto de arena não, no da defesa talvez".

- **Os Traços de nascença** (`TRAITS`): de dois a quatro por ovo, pelo peso da raridade (`COUNTS`) e um pouco do elemento
  (`bias`). Um traço é um jeito de ser (Teimoso, Impulsivo, Desconfiado, Grudento...), nunca um bônus: não existe "+25%
  nos chefões". Cada um diz o que ele **faz** em cada contexto (`leans`), e o mesmo traço ajuda num e atrapalha noutro:
  o Teimoso segura o posto na defesa e não troca de alvo na arena. Todo traço tem pelo menos um lado bom e um ruim, e a
  raridade dá mais traços (mais personagem), não mais força. O primeiro vem à vista (a pista de quem ele é); os outros
  aparecem quando ele vive um contexto em que o traço pesa (`REVEAL`, `discover`), para ser descoberto jogando.
- **A terra natal e os tempos:** o lugar do mundo de que ele é (`HOMELANDS`), o tempo que ele adora e o que ele detesta,
  além do que o elemento já diz.
- **Onde o jeito rende** (`vocation`): de zero a cinco estrelas em cada contexto (a arena, a defesa, os chefões, a
  expedição, a companhia e a coleção). Não é bônus nenhum: é a leitura de como o que nasceu com ele (os traços, os eixos
  de nascença, o talento em cada força) tende a se sair ali. As faixas (`STAR_CUTS`) foram medidas em 4.000 ovos comuns
  para dar 8% sem estrela, 17% com uma, 25% com duas, 25% com três, 17% com quatro e 8% com cinco. A coleção tem faixas
  fixas, pela raridade e pelo brilho.

Nada disto muda a luta ainda: os traços entram nas decisões com o motor de comportamento (o passo F5), como inclinações
(o que ele tende a fazer), nunca como números somados ao dano. Tudo
sai da semente e do ovo e fica em `state.birth`, igual para sempre; só a lista do que já foi descoberto cresce.
"""

from __future__ import annotations

import random

VERSION = 2
CONTEXTS = {"arena": "Arena", "defesa": "Defesa", "chefoes": "Chefões", "expedicao": "Expedição", "companhia": "Companhia",
            "colecao": "Coleção"}
RARITY_RANK = {"comum": 0.0, "incomum": .25, "raro": .5, "epico": .75, "lendario": 1.0}
TALENT_EXTRA = {"comum": 0.0, "incomum": .1, "raro": .2, "epico": .4, "lendario": .6}  # o que a raridade soma no talento (`pet.MON_RARITIES`)
FIGHTS = ("arena", "defesa", "chefoes", "expedicao")  # os contextos de jogo; sem estrela neles, ele nasceu para a coleção
# quantos traços (2, 3, 4), pela raridade: o raro tem mais personagem, não mais força
COUNTS = {
    "comum": (.55, .4, .05),
    "incomum": (.4, .5, .1),
    "raro": (.25, .55, .2),
    "epico": (.15, .5, .35),
    "lendario": (.05, .45, .5),
}
# o catálogo: (o nome, quem ele é, o que ele faz em cada contexto (+1 ajuda, -1 atrapalha), os elementos que o trazem mais).
# Todo traço tem um lado bom e um ruim; nenhum soma força
TRAITS = {
    "teimoso": ("Teimoso", "Não larga uma ideia.", {
        "defesa": (1, "segura o posto mesmo perdendo"),
        "chefoes": (1, "insiste no plano e não se desmancha com a fúria"),
        "arena": (-1, "não troca de alvo quando devia"),
        "companhia": (-1, "obedece menos no treino"),
    }, ("rocha",)),
    "impulsivo": ("Impulsivo", "Age antes de pensar.", {
        "arena": (1, "abre a luta antes de todo mundo"),
        "chefoes": (-1, "cai no golpe que o chefão avisou"),
        "defesa": (-1, "larga o posto para correr atrás"),
    }, ("brasa", "raio")),
    "paciente": ("Paciente", "Espera o momento certo.", {
        "chefoes": (1, "guarda o poder para a janela"),
        "defesa": (1, "aguenta o cerco sem se afobar"),
        "arena": (-1, "deixa os outros começarem e perde a iniciativa"),
    }, ("rocha", "folha")),
    "desconfiado": ("Desconfiado", "Não confia em ninguém de primeira.", {
        "defesa": (1, "percebe o perigo antes"),
        "expedicao": (1, "fareja a armadilha no caminho"),
        "companhia": (-1, "demora a criar laço"),
        "chefoes": (-1, "coopera pouco com os aliados"),
    }, ("sombra",)),
    "grudento": ("Grudento", "Não sai de perto de quem gosta.", {
        "companhia": (1, "o laço cresce rápido"),
        "chefoes": (1, "fica junto do aliado e puxa os combos"),
        "expedicao": (-1, "sofre longe de casa"),
        "arena": (-1, "no todos contra todos, se expõe pelo amigo"),
    }, ("mare",)),
    "solitario": ("Solitário", "Gosta da própria companhia.", {
        "arena": (1, "no todos contra todos, só pensa nele"),
        "expedicao": (1, "viaja sozinho sem se abalar"),
        "chefoes": (-1, "ignora o grupo"),
        "companhia": (-1, "não faz questão de carinho"),
    }, ("sombra", "brasa")),
    "inquieto": ("Inquieto", "Não para quieto.", {
        "expedicao": (1, "anda mais e acha mais"),
        "arena": (1, "não fica parado para apanhar"),
        "defesa": (-1, "abandona o posto"),
        "companhia": (-1, "não tem paciência para o treino"),
    }, ("raio",)),
    "cauteloso": ("Cauteloso", "Mede o risco antes de tudo.", {
        "expedicao": (1, "volta inteiro da trilha difícil"),
        "chefoes": (1, "sai da frente do golpe forte"),
        "arena": (-1, "recua cedo demais"),
    }, ("mare", "folha")),
    "xereta": ("Xereta", "Mete o focinho em tudo.", {
        "expedicao": (1, "acha o que ninguém acha"),
        "defesa": (-1, "se distrai com qualquer barulho"),
        "chefoes": (-1, "vai mexer no que não devia"),
    }, ("folha",)),
    "protetor": ("Protetor", "Cuida do mais fraco.", {
        "defesa": (1, "não deixa ninguém passar"),
        "chefoes": (1, "cobre o aliado ferido"),
        "arena": (-1, "perde tempo cobrindo quem não é dele"),
    }, ("rocha", "mare")),
    "oportunista": ("Oportunista", "Vai no mais fácil.", {
        "arena": (1, "finaliza o ferido"),
        "chefoes": (-1, "larga o chefão para pegar o fácil"),
        "companhia": (-1, "os aliados confiam menos nele"),
    }, ("sombra",)),
    "casca_grossa": ("Casca-grossa", "Não sente a dor.", {
        "defesa": (1, "aguenta apanhar"),
        "chefoes": (1, "não se assusta com a pancada"),
        "arena": (-1, "não percebe que está ferido e não recua"),
        "expedicao": (-1, "ignora o cansaço e volta esgotado"),
    }, ("rocha",)),
    "brincalhao": ("Brincalhão", "Leva tudo na brincadeira.", {
        "companhia": (1, "o laço cresce rápido"),
        "expedicao": (1, "o mau tempo não o abala"),
        "defesa": (-1, "não leva o posto a sério"),
        "chefoes": (-1, "perde o aviso do chefão"),
    }, ("mare", "folha")),
    "rancoroso": ("Rancoroso", "Não esquece quem o venceu.", {
        "arena": (1, "volta mais firme contra o mesmo rival"),
        "companhia": (-1, "guarda a bronca por dias"),
    }, ("brasa", "sombra")),
    "exibido": ("Exibido", "Quer plateia.", {
        "arena": (1, "cresce com gente olhando"),
        "expedicao": (-1, "sozinho na trilha, perde o ânimo"),
        "defesa": (-1, "acha o posto chato"),
    }, ("raio", "brasa")),
    "sangue_frio": ("Sangue-frio", "Não se abala com nada.", {
        "chefoes": (1, "lê o combo sem pânico"),
        "defesa": (1, "não se apavora sob cerco"),
        "arena": (-1, "não tem a fúria que vira uma luta"),
        "companhia": (-1, "devolve pouco carinho"),
    }, ("rocha", "sombra")),
    "esquentado": ("Esquentado", "Pega fogo fácil.", {
        "arena": (1, "a fúria vira a luta"),
        "chefoes": (-1, "persegue quem o acertou e sai do plano"),
        "defesa": (-1, "sai do posto para revidar"),
    }, ("brasa",)),
    # o Caseiro (20/12/2026, o dono: "Tem alguma personalidade que melhora ele no rancho?"): rende mais no ofício do rancho
    # (`petlean.RANCH`), mas fica menos fora na expedição e larga o posto da defesa para voltar
    "caseiro": ("Caseiro", "Gosta de casa.", {
        "companhia": (1, "fica perto e cuida do rancho"),
        "expedicao": (-1, "volta cedo da trilha"),
        "defesa": (-1, "larga o posto para voltar para casa"),
    }, ("folha", "rocha")),
    # o Catador (20/12/2026, o dono: "melhorar o magic find, ou seja ele melhora chance dos drop de item mas piora
    # significativamente (bastante mesmo) a batalha dele de forma geral"): acha mais na expedição e na defesa
    # (`petlean.TRIP`, `petlean.LOOT`), e larga a briga para catar (`petlean.LEANS`, `DEFENSE`, `BOSS`)
    "catador": ("Catador", "Pega tudo o que brilha.", {
        "expedicao": (1, "acha o dobro do que os outros acham"),
        "arena": (-1, "larga a briga para catar o que caiu"),
        "defesa": (-1, "sai do posto atrás do que brilha"),
        "chefoes": (-1, "vira as costas para o chefão para pegar o que caiu"),
    }, ("sombra", "raio")),
    "leal": ("Leal", "Segue o dono.", {
        "companhia": (1, "faz o que você pede"),
        "defesa": (1, "fica onde você mandou"),
        "arena": (-1, "sozinho, não sabe decidir"),
        "expedicao": (-1, "não se aventura sem você"),
    }, ("mare", "folha")),
}
# os opostos não nascem juntos
EXCLUDES = ({"impulsivo", "paciente"}, {"impulsivo", "cauteloso"}, {"grudento", "solitario"}, {"inquieto", "paciente"},
            {"sangue_frio", "esquentado"}, {"leal", "solitario"}, {"desconfiado", "brincalhao"}, {"teimoso", "leal"}, {"caseiro", "inquieto"})
BIAS = 2.0  # o elemento dobra o peso dos traços dele
HOMELANDS = ("praia", "bosque", "pico", "gruta", "pedreira", "vulcao", "pantano", "geleira", "dunas")
WEATHERS = ("sol", "nublado", "chuva", "tempestade", "neve", "nevoa", "calor", "vento")
# o nome do jeito pelo tempo que ele adora (20/12/2026, o dono: "deve ser um pra cada tipo de clima mesmo [...] o calorento
# gosta de lugar com sol"): o que ele sente com o tempo está em `pet.weather_feel`
WEATHER_NAMES = {"sol": "Solar", "nublado": "Sombrio", "chuva": "Chuvoso", "tempestade": "Tempestuoso", "neve": "Friorento",
                 "nevoa": "Brumoso", "calor": "Calorento", "vento": "Ventoso"}
# o que revela um traço escondido: um contexto em que ele pesa aconteceu na vida (o estado já conta isso)
REVEAL = {
    "arena": lambda st: st.get("wins", 0) + st.get("losses", 0) > 0,
    "defesa": lambda st: (st.get("deeds") or {}).get("defense", 0) > 0,
    "expedicao": lambda st: bool(st.get("trip")) or bool((st.get("stay") or {}).get("finds")),
    "companhia": lambda st: bool(st.get("bonds")) or st.get("level", 1) >= 10,
    "chefoes": lambda st: st.get("level", 1) >= 60,
    "colecao": lambda st: True,
}
STAR_CUTS = {  # medidos em 4.000 ovos comuns (`scripts/bichinho_vocacao.py --medir`): o valor a partir do qual vale cada estrela
    "arena": (0.127, 0.25, 0.376, 0.497, 0.628),
    "defesa": (0.112, 0.237, 0.352, 0.469, 0.588),
    "chefoes": (0.098, 0.22, 0.341, 0.457, 0.576),
    "expedicao": (0.169, 0.287, 0.393, 0.506, 0.621),
    "companhia": (0.03, 0.144, 0.264, 0.384, 0.515),
    # a coleção não se mede nos comuns (quase todos valem zero nela): as faixas são fixas, pela raridade, o brilho, os olhos de
    # duas cores. O comum sem nada não tem estrela; o lendário brilhante tem cinco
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


# os traços que chegaram depois do catálogo (20/12/2026): saem num sorteio à parte, que troca o último traço do ovo, para
# os ovos de antes continuarem iguais (somar um traço ao sorteio principal mudaria os traços de quase todos). A chance é
# a de um traço do catálogo aparecer num ovo (~13%), dobrada no elemento dele, como no sorteio principal
LATE = {"caseiro": .13, "catador": .06}  # o Catador é raro: luta muito pior


def roll(seed: int, rarity: str, element: str) -> dict:
    """O que o ovo traz: os traços, a terra natal e os tempos (onde o jeito rende é calculado depois, com o resto do
    nascimento). Sempre o mesmo para a mesma semente, raridade e elemento."""
    rng = random.Random(f"{seed}:nascimento")
    first = {k: v for k, v in TRAITS.items() if k not in LATE}
    traits = _pick(rng, first, rng.choices((2, 3, 4), COUNTS.get(rarity, COUNTS["comum"]))[0], element, set())
    for key, share in LATE.items():
        late = random.Random(f"{seed}:nascimento:{key}")
        keep = set(traits[:-1])
        if late.random() < share * (BIAS if element in TRAITS[key][3] else 1.0) and key not in traits \
                and not any(key in ex and keep & (ex - {key}) for ex in EXCLUDES):
            traits = traits[:-1] + [key]
    likes, hates = rng.sample(WEATHERS, 2)
    return {"traits": traits, "home": rng.choice(HOMELANDS), "likes": likes, "hates": hates}


def _n(apt: dict[str, float], extra: float, *stats: str) -> float:
    """O talento nascido nas forças, de 0 a 1, sem o que a raridade soma (`extra`): a Vocação é o jeito, não a força."""
    return sum(min(1.0, max(0.0, apt[s] - extra - .6)) for s in stats) / len(stats)


# --- onde ele rende hoje (19/12/2026, o dono: "precisa ser algo volátil": ele nasce tendendo para algo, mas o que muda nele o
# deixa melhor para um lugar e pior para outro). A mesma conta do nascimento, com os eixos de agora, as Marcas que não
# sararam e o Juramento, e o porquê de cada nota. Continua leitura: nada aqui muda o que ele faz.
# o que cada Marca e cada Juramento pesa em cada lugar (como os traços: de dois lados, nunca bônus)
MARK_FIT = {
    "resiliente": {"arena": (1, "não larga o que funciona"), "chefoes": (-1, "insiste no que não dá certo")},
    "aprendeu_a_mudar": {"arena": (1, "tenta outro jeito"), "defesa": (-1, "troca de plano cedo")},
    "desacreditado": {"companhia": (1, "não se mete em briga à toa"), "arena": (-1, "hesita contra iguais")},
    "confiante": {"arena": (1, "encara o mais forte"), "chefoes": (-1, "subestima o perigo")},
    "pe_no_chao": {"defesa": (1, "não se ilude"), "arena": (-1, "custa a crer que pode mais")},
    "do_time": {"companhia": (1, "luta pelos que estão junto"), "arena": (-1, "sozinho, rende menos")},
    "guardiao": {"defesa": (1, "cobre quem está caindo"), "arena": (-1, "larga o alvo")},
    "primeiro_eu": {"arena": (1, "não se arrisca à toa"), "companhia": (-1, "os aliados contam menos com ele")},
    "ousado": {"arena": (1, "vai até o fim"), "chefoes": (-1, "não sabe parar")},
    "prudente": {"chefoes": (1, "sabe a hora de recuar"), "arena": (-1, "larga luta que ia ganhar")},
    "arrogante": {"chefoes": (1, "entra sem medo"), "arena": (-1, "subestima quem parece fraco")},
    "jurou_revanche": {"arena": (1, "não recua contra o rival"), "defesa": (-1, "esquece o posto pelo rival")},
    "desapegado": {"companhia": (1, "não carrega derrota"), "arena": (-1, "não guarda o que aprendeu com o rival")},
    "abnegado": {"companhia": (1, "cobre o aliado até o fim"), "arena": (-1, "cai mais vezes")},
    "calejado": {"chefoes": (1, "cansa o mais forte de longe"), "arena": (-1, "demora a partir para cima")},
    "traumatizado": {"chefoes": (1, "sai cedo do combo"), "arena": (-1, "recua cedo, ferido")},
    "explorador": {"expedicao": (1, "acha mais nas longas"), "defesa": (-1, "fica fora mais tempo")},
    "cacador_de_gigantes": {"chefoes": (1, "chega perto do chefão maior"), "defesa": (-1, "corre atrás do grande")},
    "respeita_gigantes": {"chefoes": (1, "sai do combo"), "arena": (-1, "de longe, demora a derrubar")},
    "dono_do_caminho": {"arena": (1, "tenta o próprio jeito"), "companhia": (-1, "não segue ninguém")},
    "herdeiro": {"arena": (1, "não foge do mais forte"), "chefoes": (-1, "insiste quando devia sair")},
    "perto_dos_seus": {"companhia": (1, "cobre quem está do lado"), "expedicao": (-1, "fica mais no posto")},
    "sereno": {"chefoes": (1, "ferido, mantém a calma"), "arena": (-1, "menos fome de vitória")},
    "ultima_chama": {"arena": (1, "vai com tudo"), "chefoes": (-1, "cai mais vezes")},
}
OATH_FIT = {
    "guardiao": {"defesa": (1, "fica no posto"), "expedicao": (-1, "não gosta de sair")},
    "duelista": {"arena": (1, "vencer de frente"), "companhia": (-1, "pensa na própria luta")},
    "cacador": {"chefoes": (1, "vive para os chefões"), "defesa": (-1, "larga o posto pelo chefão")},
    "andarilho": {"expedicao": (1, "quer conhecer o mundo"), "defesa": (-1, "não para no posto")},
    "companheiro": {"companhia": (1, "estar com os outros"), "arena": (-1, "luta pelos outros, não pelo título")},
    "livre": {"expedicao": (1, "decide sozinho para onde ir"), "companhia": (-1, "obedece menos")},
}
# os eixos que cada lugar lê, com o peso (a mesma conta de `scores`)
AXIS_FIT = {"arena": (("coragem", .2), ("orgulho", .15)), "defesa": (("disciplina", .2),), "chefoes": (("coragem", .15), ("laco", .1)),
            "expedicao": (("curiosidade", .35),), "companhia": (("laco", .45), ("orgulho", -.15))}
TALENT_FIT = {"arena": (.4, ("forca", "velocidade", "destreza")), "defesa": (.45, ("defesa", "vida")),
              "chefoes": (.4, ("inteligencia", "vida")), "expedicao": (.2, ("velocidade",))}
STAT_WORDS = {"forca": "força", "velocidade": "velocidade", "destreza": "destreza", "defesa": "defesa", "vida": "vida",
              "inteligencia": "inteligência"}


def today(state: dict, seed: int, apt: dict[str, float]) -> dict:
    """Onde o jeito dele rende hoje: a nota de cada lugar com os eixos de agora (`petidentity`), as Marcas que não sararam e
    o Juramento, as estrelas de hoje e as do ovo, e o porquê (cada parte com o quanto somou ou tirou). Os traços escondidos
    entram na conta sem nome."""
    from . import petidentity, petmoments
    birth = state.get("birth")
    if not birth:
        return {}
    axes = petidentity.axes(state, seed)
    base = scores(apt, axes, state.get("rarity", "comum"), birth["traits"], bool(state.get("shiny")), state.get("quirks") or {})
    m = state.get("moments") or {}
    marks = [k for k, mk in (m.get("marks") or {}).items() if not mk.get("healed")]
    oath = (m.get("oath") or {}).get("key")
    x = TALENT_EXTRA.get(state.get("rarity", "comum"), 0.0)
    out = {}
    for c, label in CONTEXTS.items():
        why = []
        if c in TALENT_FIT:
            w, stats_ = TALENT_FIT[c]
            words = [STAT_WORDS[s] for s in stats_]
            why.append({"from": "talento", "label": f"Talento em {', '.join(words[:-1]) + ' e ' + words[-1] if len(words) > 1 else words[0]}",
                        "delta": round(w * _n(apt, x, *stats_), 3)})
        if c == "expedicao":
            why.append({"from": "talento", "label": "Talento em vida", "delta": round(.15 * _n(apt, x, "vida"), 3)})
        for axis, w in AXIS_FIT.get(c, ()):
            v = axes[axis]
            name, low, high = next((a[1], a[2], a[3]) for a in petidentity.AXES if a[0] == axis)
            if abs(v) >= .05:
                why.append({"from": "eixo", "label": f"{name}: {high if v > 0 else low}", "delta": round(w * v / 2, 3)})
        for t in birth["traits"]:
            if c in TRAITS[t][2]:
                sign, text = TRAITS[t][2][c]
                seen = t in birth["found"]
                why.append({"from": "traco", "label": f"{TRAITS[t][0]}: {text}" if seen else "Um traço que ele ainda não mostrou",
                            "delta": .1 * sign})
        value = base[c]
        for k in marks:
            if c in MARK_FIT.get(k, {}):
                sign, text = MARK_FIT[k][c]
                value += .1 * sign
                why.append({"from": "marca", "label": f"Marca {petmoments.MARKS[k][0]}: {text}", "delta": .1 * sign})
        if oath and c in OATH_FIT.get(oath, {}):
            sign, text = OATH_FIT[oath][c]
            value += .1 * sign
            why.append({"from": "juramento", "label": f"Juramento {petmoments.OATHS[oath][0]}: {text}", "delta": .1 * sign})
        if c == "colecao":
            why = [{"from": "ovo", "label": "A raridade, o brilho e os olhos de duas cores", "delta": round(base[c], 3)}]
        why = [w for w in why if abs(w["delta"]) >= .005]
        now = stars(c, value)
        out[c] = {"label": label, "stars": now, "born": birth["vocation"][c], "change": now - birth["vocation"][c],
                  "value": round(value, 3), "why": sorted(why, key=lambda w: -abs(w["delta"]))}
    return out


def scores(apt: dict[str, float], axes: dict[str, float], rarity: str, traits: list[str], shiny: bool,
           quirks: dict) -> dict[str, float]:
    """Como o jeito de nascença tende a se sair em cada contexto, de 0 a perto de 1 (o que vira as estrelas): a leitura dos
    traços (o que ajuda menos o que atrapalha ali), dos eixos e do talento, não um bônus."""
    a = {k: (v + 1) / 2 for k, v in axes.items()}
    rar = RARITY_RANK.get(rarity, 0.0)
    x = TALENT_EXTRA.get(rarity, 0.0)
    add = {c: .1 * sum(TRAITS[t][2].get(c, (0, ""))[0] for t in traits) for c in CONTEXTS}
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
    value = scores(apt, axes, state.get("rarity", "comum"), rolled["traits"], bool(state.get("shiny")),
                   state.get("quirks") or {})
    state["birth"] = birth = {"v": VERSION, "seed": seed, "element": element, **rolled,
                              "vocation": {c: stars(c, v) for c, v in value.items()},
                              "found": {rolled["traits"][0]: state.get("born", 0.0)}}
    return birth


def discover(state: dict, now: float) -> list[str]:
    """Os traços escondidos aparecem quando ele vive um contexto em que eles pesam. Devolve os novos."""
    birth = state.get("birth")
    if not birth:
        return []
    new = []
    for key in birth["traits"]:
        if key not in birth["found"] and any(REVEAL[c](state) for c in TRAITS[key][2]):
            birth["found"][key] = round(now)
            new.append(key)
    return new


def view(state: dict, places: dict, weathers: dict) -> dict:
    """O Nascimento para a página e a API: onde o jeito rende em estrelas, com o porquê (os traços à vista que ajudam e
    que atrapalham em cada contexto), os traços (os escondidos só com os contextos que os revelam), a terra natal e os
    tempos."""
    birth = state.get("birth")
    if not birth:
        return {}
    seen = [t for t in birth["traits"] if t in birth["found"]]

    def trait(key: str) -> dict:
        label, text, leans, _ = TRAITS[key]
        if key not in birth["found"]:
            return {"hidden": True, "reveal": [CONTEXTS[c] for c in CONTEXTS if c in leans]}
        return {"hidden": False, "key": key, "label": label, "text": text,
                "leans": [{"context": c, "context_label": CONTEXTS[c], "sign": leans[c][0], "text": leans[c][1]}
                          for c in CONTEXTS if c in leans]}

    def why(c: str) -> list[dict]:
        return [{"trait": TRAITS[t][0], "sign": TRAITS[t][2][c][0], "text": TRAITS[t][2][c][1]} for t in seen if c in TRAITS[t][2]]

    voc = birth["vocation"]
    top = max(voc[c] for c in CONTEXTS if c != "colecao")
    if max(voc[c] for c in FIGHTS) <= 1:
        best_at = "a coleção" if voc["colecao"] >= 2 else "viver em paz"
    else:
        best = [CONTEXTS[c] for c in CONTEXTS if c != "colecao" and voc[c] == top]
        best_at = " e ".join([", ".join(best[:-1]), best[-1]] if len(best) > 1 else best)
    return {
        "best_at": best_at,
        "vocation": [{"key": c, "label": label, "stars": voc[c], "why": why(c)} for c, label in CONTEXTS.items()],
        "traits": [trait(k) for k in birth["traits"]],
        "home": {"key": birth["home"], "label": places.get(birth["home"], {}).get("label", birth["home"])},
        "likes": {"key": birth["likes"], "label": weathers.get(birth["likes"], birth["likes"]), "name": WEATHER_NAMES.get(birth["likes"])},
        "hates": {"key": birth["hates"], "label": weathers.get(birth["hates"], birth["hates"])},
    }
