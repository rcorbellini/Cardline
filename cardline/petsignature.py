"""A Assinatura (a Parte V da ficha, `docs/bichinho-ficha.md` seção 7): o que a ficha inteira vira num olhar.

- **A Constelação** (`constellation`): o desenho único da ficha. O hexágono dos seis eixos de nascença por baixo, o de
  agora por cima, uma estrela para cada Marca (perto do eixo que o Momento dela mexeu), uma linha para cada Paixão (a
  amizade sai do Laço, a rivalidade do Orgulho) e a cor do Juramento. Aqui saem só os pontos, de 0 a 1; o desenho é da
  página (`app.js`).
- **O Lema** (`motto`): uma frase na voz dele, tirada do que manda nele agora: o Juramento, a Marca mais nova que não
  sarou ou, sem nenhuma, o eixo mais forte.
- **A biografia** (`biography`): a vida dele em frases, na ordem em que aconteceu: o ovo, os traços que apareceram, os
  Momentos e o que ele escolheu, as Marcas que vieram de um padrão e as que sararam, o Juramento.

Nada aqui muda o que ele faz: é a leitura da ficha. Nada é guardado: tudo sai do estado de agora, então a Assinatura
acompanha a vida sem migração.
"""

from __future__ import annotations

import math

import numpy as np

from . import petbirth, petidentity, petmoments

VERSION = 1
R_MIN = .18  # o raio do eixo no −1 (o centro fica vazio, para o desenho não virar um ponto)
STAR_R = (1.08, 1.22)  # as estrelas das Marcas ficam por fora do hexágono
PASSION_LEN = (.15, .55)  # o tamanho da linha da Paixão, do 0 ao máximo
# o eixo que cada Marca de padrão mexe (as dos Momentos usam o eixo que a resposta mais moveu)
MARK_AXIS = {"calejado": "coragem", "traumatizado": "emocao", "explorador": "curiosidade"}
OATH_COLORS = {"guardiao": "#4f8fd6", "duelista": "#d9503f", "cacador": "#e0902f", "andarilho": "#3fae74",
               "companheiro": "#d46fa8", "livre": "#9a8fd9"}

# os Lemas: na voz dele, curtos. Um por Juramento, um por Marca e um para cada lado de cada eixo.
OATH_MOTTOS = {
    "guardiao": "Aqui ninguém passa.", "duelista": "De frente, sempre.", "cacador": "Quanto maior, melhor.",
    "andarilho": "Sempre tem mais um caminho.", "companheiro": "Junto é melhor.", "livre": "Eu decido o meu caminho.",
}
MARK_MOTTOS = {
    "resiliente": "Cair faz parte.", "aprendeu_a_mudar": "Se não deu, tento outro jeito.",
    "desacreditado": "Não preciso provar nada.", "confiante": "Pode vir quem for.", "pe_no_chao": "Ninguém vence sempre.",
    "do_time": "Ninguém vence sozinho.", "guardiao": "Ninguém fica para trás.", "primeiro_eu": "Primeiro eu me cuido.",
    "ousado": "Até o fim.", "prudente": "Recuo para voltar mais forte.", "arrogante": "Fácil demais.",
    "jurou_revanche": "Essa conta eu cobro.", "desapegado": "O que passou, passou.", "abnegado": "Caio junto, mas não largo.",
    "calejado": "Já apanhei de gente maior.", "traumatizado": "Melhor não arriscar.", "explorador": "Quero ver o que tem lá.",
    "cacador_de_gigantes": "Quanto maior, mais perto.", "respeita_gigantes": "Gigante se enfrenta de longe.",
    "dono_do_caminho": "O meu caminho é meu.", "herdeiro": "Eu carrego o nome de quem veio antes.",
    "mestre": "O que eu sei não morre comigo.", "sereno": "Cada dia é o bastante.", "ultima_chama": "Enquanto der, eu vou.",
}
AXIS_MOTTOS = {
    "coragem": ("Antes de ir, eu olho.", "Primeiro eu vou, depois eu penso."),
    "laco": ("Eu cuido do meu.", "Quem está comigo, eu protejo."),
    "disciplina": ("Na hora eu vejo.", "Tudo tem a sua hora."),
    "curiosidade": ("Se funciona, para que mudar?", "E se eu tentar assim?"),
    "emocao": ("Nada me tira do lugar.", "Eu sinto tudo."),
    "orgulho": ("O time primeiro.", "Eu vim para ganhar."),
}
TRAIT_STRONG = .45  # a partir daqui o eixo manda nele (o Lema sem Marca nem Juramento)


def _point(i: int, r: float, n: int = 6) -> tuple[float, float]:
    a = -math.pi / 2 + 2 * math.pi * i / n
    return round(.5 + .5 * r * math.cos(a), 4), round(.5 + .5 * r * math.sin(a), 4)


def _radius(v: float) -> float:
    return R_MIN + (1 - R_MIN) * (v + 1) / 2


def _mark_axis(key: str, mark: dict, log: list[dict]) -> str:
    if key in MARK_AXIS:
        return MARK_AXIS[key]
    entry = next((e for e in log if e.get("id") == mark.get("from")), None)
    moved = (entry or {}).get("moved") or {}
    if moved:
        return max(moved, key=lambda a: abs(moved[a]))
    return "coragem"


def constellation(state: dict, seed: int) -> dict:
    """Os pontos do desenho, de 0 a 1 (o centro em 0,5): os dois hexágonos, as estrelas, as Paixões e a cor."""
    ident = petidentity.of(state, seed)
    now = petidentity.axes(state, seed)
    keys = petidentity.AXIS_KEYS
    m = state.get("moments") or {}
    log = m.get("log") or []
    rng = np.random.default_rng([seed, 37])  # o mesmo bichinho, o mesmo desenho
    jitter = rng.uniform(-.28, .28, 64)
    stars = []
    for n, (key, mark) in enumerate(sorted((m.get("marks") or {}).items(), key=lambda kv: kv[1]["at"])):
        i = keys.index(_mark_axis(key, mark, log))
        r = STAR_R[0] + (STAR_R[1] - STAR_R[0]) * ((n * .37) % 1)
        x, y = _point(i + jitter[n % 64], r)
        label, kind, *_ = petmoments.MARKS[key]
        stars.append({"key": key, "label": label, "kind": kind, "healed": bool(mark.get("healed")), "x": x, "y": y})
    lines = []
    for n, (who, p) in enumerate(sorted(petmoments.passions(state).items(), key=lambda kv: -kv[1]["v"])[:8]):
        i = keys.index("orgulho" if p["kind"] == "rivalidade" else "laco")
        base = _radius(now[keys[i]])
        span = PASSION_LEN[0] + (PASSION_LEN[1] - PASSION_LEN[0]) * p["v"] / petmoments.PASSION_MAX
        side = (n // 2 + 1) * (.12 if n % 2 else -.12)
        x1, y1 = _point(i, base)
        x2, y2 = _point(i + side, min(1.3, base + span))
        lines.append({"who": who, "kind": p["kind"], "value": p["v"], "x1": x1, "y1": y1, "x2": x2, "y2": y2})
    oath = m.get("oath")
    return {
        "axes": [{"key": k, "label": a[1], "x": _point(i, 1.0)[0], "y": _point(i, 1.0)[1]} for i, (k, a) in enumerate(zip(keys, petidentity.AXES))],
        "born": [dict(zip(("x", "y"), _point(i, _radius(ident["base"][k])))) for i, k in enumerate(keys)],
        "now": [dict(zip(("x", "y"), _point(i, _radius(now[k])))) for i, k in enumerate(keys)],
        "stars": stars, "passions": lines,
        "color": OATH_COLORS[oath["key"]] if oath else None,
    }


def motto(state: dict, seed: int) -> dict:
    """O Lema: o Juramento, a Marca mais nova que não sarou ou o eixo mais forte, com de onde veio."""
    m = state.get("moments") or {}
    oath = m.get("oath")
    if oath:
        return {"text": OATH_MOTTOS[oath["key"]], "from": f"do Juramento ({petmoments.OATHS[oath['key']][0]})"}
    marks = sorted(((mk["at"], k) for k, mk in (m.get("marks") or {}).items() if not mk.get("healed")), reverse=True)
    if marks:
        key = marks[0][1]
        return {"text": MARK_MOTTOS[key], "from": f"da Marca {petmoments.MARKS[key][0]}"}
    now = petidentity.axes(state, seed)
    key = max(now, key=lambda k: abs(now[k]))
    if abs(now[key]) < TRAIT_STRONG:
        return {"text": "Ainda estou descobrindo quem eu sou.", "from": "da ficha, que ainda não tem um eixo forte"}
    label, low, high = next((a[1], a[2], a[3]) for a in petidentity.AXES if a[0] == key)
    return {"text": AXIS_MOTTOS[key][now[key] > 0], "from": f"{'do' if key in ('laco', 'orgulho') else 'da'} {label} ({high if now[key] > 0 else low})"}


def _and(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " e " + items[-1]


def biography(state: dict, seed: int, name: str, places: dict) -> list[dict]:
    """A vida dele em frases, na ordem: cada uma com quando (`at`, em segundos) e o texto."""
    out = []
    birth = state.get("birth") or {}
    born = state.get("born") or 0.0
    if birth:
        home = places.get(birth["home"], {}).get("label", birth["home"])
        first = [petbirth.TRAITS[t][0] for t, at in birth["found"].items() if at <= born]
        hidden = len(birth["traits"]) - len(first)
        rest = "" if not hidden else " e com um traço que ainda não mostrou" if hidden == 1 else f" e com {hidden} traços que ainda não mostrou"
        heir = state.get("heir_of") or {}
        after = f" Veio depois de {heir['name']}{', o Mestre, e trouxe um pouco do que ele aprendeu' if heir.get('mestre') else ''}." if heir else ""
        out.append({"at": born, "kind": "nasceu",
                    "text": f"{name} saiu do ovo com a terra natal em {home}: {_and(first) if first else 'sem nada à vista'}{rest}.{after}"})
        for key, at in sorted(birth["found"].items(), key=lambda kv: kv[1]):
            if at > born:
                out.append({"at": at, "kind": "traco", "text": f"Mostrou que é {petbirth.TRAITS[key][0]}: {petbirth.TRAITS[key][1].rstrip('.')}."})
    m = state.get("moments") or {}
    for e in m.get("log") or []:
        moment = petmoments.MOMENTS[e["kind"]]
        label, says, *_ = moment["choices"][e["choice"]]
        who = "Ele decidiu sozinho" if e["by"] == "ele" else "Você disse a ele"
        out.append({"at": e.get("chosen_at", e["at"]), "kind": "momento",
                    "text": f"{moment['what'].format(name=name, **e['ctx'])} {who}: \"{label}\". Ficou a Marca {petmoments.MARKS[e['mark']][0]}."})
    for key, mk in (m.get("marks") or {}).items():
        if key in MARK_AXIS:  # as de padrão (as dos Momentos já estão na linha do Momento)
            out.append({"at": mk["at"], "kind": "marca", "text": f"Ficou a Marca {petmoments.MARKS[key][0]}: {mk.get('from', 'a vida')}."})
        if mk.get("healed"):
            out.append({"at": mk["healed"], "kind": "sarou", "text": f"A Marca {petmoments.MARKS[key][0]} sarou: {mk.get('healed_by', 'o tempo')}."})
    for x in m.get("lapsed") or []:
        out.append({"at": x["at"], "kind": "sem_resposta",
                    "text": f"O momento \"{petmoments.MOMENTS[x['kind']]['label']}\" ficou sem resposta: ninguém escolheu por ele."})
    oath = m.get("oath")
    if oath:
        o = petmoments.OATHS[oath["key"]]
        out.append({"at": oath["at"], "kind": "juramento", "text": f"Jurou ser {o[0]}: {o[1].rstrip('.').lower()}. Não tem volta."})
    out.sort(key=lambda x: x["at"])
    return out


def view(state: dict, seed: int, name: str, places: dict) -> dict:
    """A Assinatura para a página e a API: a Constelação, o Lema, o epíteto e a biografia."""
    title = petmoments.epithet(state)
    return {"constellation": constellation(state, seed), "motto": motto(state, seed),
            "epithet": title, "title": f"{name}, {title}" if title else name,
            "biography": biography(state, seed, name, places)}
