"""As inclinações: o motor que faz os traços de nascença e as Marcas mudarem o que ele faz (o passo F5 da ficha,
`docs/bichinho-ficha.md`), começando pela arena e pelo desafio, onde a rede decide as jogadas (`petarena.brawl`).

Os outros lugares (19/12/2026, o dono escolheu "levar"): onde a rede não decide jogadas, o jeito entra pela regra do
lugar, ainda sem mexer em força. Na **defesa** (`defense`), quantas vezes ele insiste no alvo antes de trocar e o quanto
ele larga o posto à toa (o Teimoso insiste e fica, o Inquieto troca de alvo cedo e sai). Nos **chefões** (`boss`), a
distância que ele guarda do chefão e a chance de sair do combo avisado (o Cauteloso fica longe e sai, o Impulsivo cola e
cai), e o Oportunista, no Automático, vai no irmão mais ferido. Na **expedição** (`trip`), o tempo fora, o quanto ele acha
e se ele dá meia-volta no guardião (o Xereta demora e acha mais, o Grudento volta cedo, o Desconfiado não encara o
guardião).

O dono (19/12/2026): "ele nasce com algo que esse algo no contexto de chefe pode ser bom mas no contexto de arena não",
e nada de "+25% de dano". Por isso um traço nunca mexe num número de força: ele muda **a decisão**, de três jeitos.

- **O que ele sente** (`sense`): a vantagem, a dor, o vínculo e o rival que a rede recebe (`pet.senses`). O Impulsivo se
  sente mais forte no começo da luta, o Casca-grossa sente menos a dor, o Solitário não sente o parceiro.
- **Em quem ele vai** (`pick`): o Teimoso não troca de alvo, o Oportunista vai no mais ferido, o Grudento, o Protetor e o
  Guardião cobrem o parceiro, o Esquentado corre atrás de quem o acertou.
- **A regra que ele dobra** (`rules`): o Sangue-frio não revida, o Esquentado revida por mais tempo, o Inquieto larga a
  guarda, o Paciente só cerca com a garra cheia, o Leal sozinho hesita, o Desacreditado hesita contra quem tem a força
  dele.

- **A inclinação** (`nudge`): numa situação certa, uma chance de trocar a jogada que a rede escolheu. O Impulsivo larga a
  guarda na abertura, o Cauteloso recua ferido, o Casca-grossa avança ferido, o Inquieto larga a guarda, o Confiante
  encara o mais forte, o Desacreditado recua contra quem tem a força dele.

A rede continua decidindo; o jeito muda o que ela recebe, a chance de ele seguir a escolha dela e o que a regra faz com
ela. Quando o jeito troca a
jogada, o porquê fica contado como `jeito` (`petbehavior.REASONS`). Os traços valem mesmo escondidos: escondido é só o
que a ficha ainda não mostra. As Marcas curadas não valem mais.

As Marcas também mexem no aprendizado (`learn_scale`): o Resiliente desaprende menos depois de perder (o que funcionava
fica) e o Aprendeu a mudar desaprende mais (troca de jeito mais rápido).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

OPENING = 8.0  # os primeiros segundos da luta, em que o Impulsivo e o Paciente pesam
CROWD = 4  # a partir de tantos de pé na areia, o Exibido tem plateia
HURT = .5  # abaixo de tanto da vida, ele está ferido
FOE_HURT = .35  # abaixo de tanto da vida, o alvo está quase caindo
AHEAD = .65  # a partir de tanto, ele está ganhando

# o que cada traço e cada Marca faz na arena e no desafio. `sense`: o que soma no que ele sente (`open`: só na abertura;
# `crowd`: só com plateia; `alone`: só sem parceiro perto; `mate`: só com parceiro perto; `rival`: contra um rival dele;
# `stronger`: contra quem é mais forte; `equal`: contra quem tem a força dele); `pain`: quanto da dor ele sente;
# `target`: como ele escolhe o alvo; `rules`: as regras que dobram
LEANS = {
    # os traços de nascença (`petbirth.TRAITS`)
    "teimoso": {"target": "sticky"},
    "impulsivo": {"sense": {"open": {"vantagem": .2}}, "nudge": [("open", ("defende", "hesita"), "ataca", .6)]},
    "paciente": {"sense": {"open": {"vantagem": -.15}}, "rules": {"full_charge"}, "nudge": [("open", ("ataca",), "defende", .35)]},
    "grudento": {"sense": {"mate": {"vinculo": .2}}, "target": "cover"},
    "solitario": {"rules": {"no_mate"}},
    "inquieto": {"nudge": [("any", ("defende",), "ataca", .5)]},
    "cauteloso": {"pain": 1.35, "nudge": [("hurt", ("ataca",), "hesita", .35)]},
    "protetor": {"target": "cover"},
    "oportunista": {"target": "wounded", "nudge": [("foe_hurt", ("defende", "hesita"), "ataca", .5)]},
    "casca_grossa": {"pain": .6, "nudge": [("hurt", ("defende", "hesita"), "ataca", .5)]},
    "rancoroso": {"sense": {"rival": {"rival": .2}}, "nudge": [("rival", ("defende", "hesita"), "ataca", .5)]},
    "exibido": {"sense": {"crowd": {"vantagem": .12}}, "nudge": [("crowd", ("defende", "hesita"), "ataca", .35)]},
    "sangue_frio": {"rules": {"no_revenge"}},
    "esquentado": {"rules": {"long_revenge"}, "target": "attacker", "nudge": [("stung", ("defende", "hesita"), "ataca", .6)]},
    "leal": {"rules": {"alone_hesitates"}, "nudge": [("alone", ("ataca",), "defende", .25)]},
    # o Catador larga a briga para catar: mais da metade das jogadas, não revida e sente mais a pancada
    "catador": {"pain": 1.4, "rules": {"no_revenge"}, "nudge": [("any", ("ataca", "defende", "especial"), "hesita", .55)]},
    # as Marcas dos Momentos (`petmoments.MARKS`)
    "desacreditado": {"sense": {"equal": {"vantagem": -.15}}, "rules": {"equal_hesitates"},
                      "nudge": [("equal", ("ataca",), "hesita", .25)]},
    "confiante": {"sense": {"stronger": {"vantagem": .15}}, "nudge": [("stronger", ("defende", "hesita"), "ataca", .5)]},
    "pe_no_chao": {"sense": {"any": {"vantagem": -.05}}, "nudge": [("ahead", ("ataca",), "defende", .2)]},
    "do_time": {"sense": {"mate": {"vinculo": .15}, "alone": {"vantagem": -.05}},
                "nudge": [("mate", ("defende",), "ataca", .35), ("alone", ("ataca",), "defende", .15)]},
    "guardiao": {"target": "cover"},
    "perto_dos_seus": {"target": "cover", "sense": {"mate": {"vinculo": .1}}},
    "primeiro_eu": {"sense": {"mate": {"vinculo": -.2}}, "nudge": [("hurt", ("ataca",), "hesita", .25)]},
    "ousado": {"pain": .8, "nudge": [("hurt", ("hesita",), "ataca", .35)]},
    "prudente": {"nudge": [("hurt", ("ataca",), "hesita", .3)]},
    "arrogante": {"sense": {"any": {"vantagem": .1}}, "nudge": [("foe_weak", ("defende", "hesita"), "ataca", .5)]},
    "jurou_revanche": {"sense": {"rival": {"rival": .3}}, "nudge": [("rival", ("defende", "hesita"), "ataca", .6)]},
    "abnegado": {"target": "cover"},
    "calejado": {"nudge": [("stronger", ("hesita",), "defende", .4)]},
    "traumatizado": {"pain": 1.4, "nudge": [("hurt", ("ataca",), "hesita", .35)]},
    "herdeiro": {"nudge": [("stronger", ("hesita",), "defende", .3)]},
    "sereno": {"pain": .75, "sense": {"ahead": {"vantagem": -.05}}},
    "ultima_chama": {"pain": .8, "nudge": [("hurt", ("hesita", "defende"), "ataca", .3)]},
    # o Juramento (`petmoments.OATHS`)
    "juramento:guardiao": {"target": "cover"},
    "juramento:duelista": {"nudge": [("rival", ("defende", "hesita"), "ataca", .3)]},
    "juramento:companheiro": {"sense": {"mate": {"vinculo": .15}}, "target": "cover"},
}
# a defesa (o posto): quantas vezes a mais (ou a menos) ele insiste no alvo antes de trocar (`petdefense.RETARGET_TRIES`)
# e o quanto ele larga o posto à toa (sai do lugar ou volta para casa quando a defesa vai mal: `pet.autonomy`)
DEFENSE = {
    "perto_dos_seus": {"roam": .7},
    "teimoso": {"retarget": 2, "roam": .7},
    "impulsivo": {"retarget": -1, "roam": 1.4},
    "paciente": {"retarget": 1, "roam": .7},
    "desconfiado": {"retarget": -1},
    "inquieto": {"retarget": -1, "roam": 1.6},
    "xereta": {"retarget": -1, "roam": 1.3},
    "caseiro": {"roam": 1.4},
    "protetor": {"roam": .6},
    "brincalhao": {"roam": 1.3},
    "exibido": {"roam": 1.3},
    "sangue_frio": {"retarget": 1},
    "esquentado": {"retarget": -1, "roam": 1.3},
    "catador": {"retarget": -2, "roam": 1.8},
    "leal": {"roam": .5},
    "casca_grossa": {"roam": .8},
    "juramento:guardiao": {"retarget": 1, "roam": .6},
    "juramento:livre": {"roam": 1.2},
}
# os chefões (a luta solta, `petreunion`): a distância que ele guarda do chefão (`pref`, somada; o valente cola), a chance
# de sair do combo avisado (`escape`, vezes) e, no Automático, se ele larga o papel para ir no irmão mais ferido
BOSS = {
    "teimoso": {"escape": 1.15},
    "impulsivo": {"pref": -.1, "escape": .6},
    "paciente": {"pref": .05, "escape": 1.15},
    "desconfiado": {"pref": .1},
    "grudento": {"pref": .05},
    "cauteloso": {"pref": .1, "escape": 1.3},
    "xereta": {"escape": .85},
    "oportunista": {"wounded": True},
    "casca_grossa": {"pref": -.15},
    "brincalhao": {"escape": .7},
    "catador": {"pref": -.1, "escape": .5},
    "sangue_frio": {"escape": 1.3},
    "esquentado": {"pref": -.15, "escape": .8},
    "confiante": {"pref": -.1, "escape": .85},
    "desacreditado": {"pref": .1},
    "primeiro_eu": {"escape": 1.15},
    "prudente": {"pref": .05, "escape": 1.1},
    "ousado": {"pref": -.05},
    "juramento:guardiao": {"escape": 1.1},
    "cacador_de_gigantes": {"pref": -.1, "escape": .8},
    "respeita_gigantes": {"pref": .1, "escape": 1.25},
    "juramento:cacador": {"pref": -.05, "escape": 1.15},
}
# a expedição: quanto tempo ele fica fora (`hours`, vezes), o quanto ele acha (`luck`, vezes) e se ele dá meia-volta no
# guardião (`avoid`)
TRIP = {
    "desconfiado": {"avoid": True},
    "grudento": {"hours": .7},
    "solitario": {"hours": 1.15},
    "inquieto": {"hours": .85, "luck": 1.15},
    "cauteloso": {"avoid": True},
    "xereta": {"hours": 1.2, "luck": 1.3},
    "casca_grossa": {"hours": 1.25},
    "brincalhao": {"hours": 1.1},
    "exibido": {"hours": .8},
    "leal": {"hours": .8},
    "caseiro": {"hours": .75},
    "catador": {"luck": 1.4},
    "explorador": {"hours": 1.1, "luck": 1.15},
    "juramento:andarilho": {"hours": 1.15, "luck": 1.15},
}
# o rancho (20/12/2026, o dono: "Tem alguma personalidade que melhora ele no rancho?"): o quanto o ofício rende com ele
# morando lá, vezes. O Caseiro rende mais e o Inquieto, que não para quieto, menos
RANCH = {"caseiro": 1.5, "inquieto": .85}
# o que cai na defesa (20/12/2026, o dono: o magic find): a chance da comida do lugar, da rara e do guaraná a cada nível
# novo, vezes. O Catador acha mais, e luta bem pior (`LEANS`, `DEFENSE`, `BOSS`)
LOOT = {"catador": 1.5}
# o mapa (20/12/2026, o dono: "nos mapas normais ele interage mais com mapa (vide praça [...] ela tem limite de interação,
# esse ele poderia ter mais/mais frequente)"): o quanto mais vezes a cena da Praça sai com ele no time (`petintent`)
MAP = {"xereta": 1.5, "inquieto": 1.2, "explorador": 1.2}
LEARN = {"resiliente": .5, "aprendeu_a_mudar": 1.3, "dono_do_caminho": 1.2}  # o quanto da lição de uma derrota fica
LEARN_ALL = {"juramento:duelista": 1.3}  # o quanto de toda lição de luta fica (a vitória e a derrota)  # o quanto da lição de uma derrota fica
EQUAL = 3.0  # a mesma régua dos Momentos (`petmoments.EQUAL`): a diferença de Poder até onde o rival tem a força dele


def sources(state: dict) -> list[str]:
    """Os traços de nascença e as Marcas que valem (as curadas não)."""
    birth = state.get("birth") or {}
    moments = state.get("moments") or {}
    marks = moments.get("marks") or {}
    oath = [f"juramento:{moments['oath']['key']}"] if moments.get("oath") else []
    return list(birth.get("traits") or ()) + [k for k, m in marks.items() if not m.get("healed")] + oath


# O dia e a noite (20/12/2026, o dono: "a noite e dia não ser mais algo apenas estético no jogo [...] usar os eixos
# existentes", "lembrando de fazer um equilíbrio entre ganho e perda"). A noite é a da cena (das 19h às 6h), no horário do
# jogo (UTC-3). Nenhuma camada nova: à noite, a Coragem, a Curiosidade, o Laço e a Emoção pesam mais; de dia, a Disciplina
# e o Orgulho. Cada eixo tem dois lados, então todo bichinho ganha numa hora e perde noutra, e nada mexe no dano:
# - na luta, à noite (`clock_lean`): o ousado avança mais, o cauteloso hesita; o protetor sente mais o parceiro e o
#   independente menos; o intenso sente mais a dor e o estável menos;
# - sozinho (`pet.autonomy`): à noite o experimentador e o independente saem mais, o apegado e o protetor ficam, e o
#   cauteloso volta para casa; de dia o humilde fica no posto com o time e o competitivo larga mais;
# - na expedição que sai à noite, o experimentador acha mais e o apegado menos (`trip`);
# - à noite o intenso fica triste mais depressa e a derrota ensina mais a ele (`pet.advance`, `pet._learn_fight`);
# - de dia, o metódico treina melhor e o impulsivo pior (`pet._ease`), e o competitivo chama o rival mais (`pet._auto_duel`).
TZ = timezone(timedelta(hours=-3))
NIGHT = (19, 6)  # das 19h às 6h, como a cena (`petNight` na página)
NIGHT_K = .3  # o quanto a Coragem vira inclinação à noite, por ponto do eixo


def is_night(ts: float | None) -> bool:
    if ts is None:
        return False
    h = datetime.fromtimestamp(ts, TZ).hour
    return h >= NIGHT[0] or h < NIGHT[1]


def _axes(state: dict) -> dict[str, float] | None:
    ident = state.get("identity")
    if not ident or "seed" not in ident:
        return None
    from . import petidentity
    return petidentity.axes(state, ident["seed"])


def clock_lean(state: dict, ts: float | None) -> dict | None:
    """O jeito que a noite dá na luta, pelos eixos de agora (no formato de `LEANS`). None de dia."""
    if not is_night(ts):
        return None
    ax = _axes(state)
    if not ax:
        return None
    c, laco, e = ax["coragem"], ax["laco"], ax["emocao"]
    out: dict = {"sense": {"mate": {"vinculo": round(.2 * laco, 3)}}, "pain": round(1 + .3 * e, 3), "nudge": []}
    if c > 0:
        out["nudge"].append(("any", ("defende", "hesita"), "ataca", round(NIGHT_K * c, 3)))
    elif c < 0:
        out["nudge"].append(("any", ("ataca",), "hesita", round(NIGHT_K * -c, 3)))
    if laco > .4:
        out["target"] = "cover"
    return out


def night_roam(state: dict, ts: float) -> float:
    """O quanto ele sai do lugar sozinho nesta hora, pelos eixos: à noite o experimentador e o independente saem mais, o
    apegado e o protetor ficam; de dia o humilde fica no posto com o time e o competitivo sai mais."""
    ax = _axes(state)
    if not ax:
        return 1.0
    if is_night(ts):
        return max(.2, 1 + .8 * ax["curiosidade"] - .5 * ax["laco"])
    return max(.4, 1 + .4 * ax["orgulho"])


def knobs(state: dict) -> dict:
    """O jeito dele na luta, juntando os traços e as Marcas e, à noite, os eixos (`clock_lean`, pela hora do estado): o que
    soma no que ele sente (por situação), o peso da dor, como escolhe o alvo e as regras que dobram. De onde veio cada
    coisa fica em `from`."""
    out = {"sense": {}, "pain": 1.0, "target": [], "rules": set(), "nudge": [], "from": []}
    night = clock_lean(state, state.get("at"))
    for key in sources(state) + (["noite"] if night else []):
        lean = night if key == "noite" else LEANS.get(key)
        if not lean:
            continue
        out["from"].append(key)
        for when, adds in lean.get("sense", {}).items():
            slot = out["sense"].setdefault(when, {})
            for channel, v in adds.items():
                slot[channel] = slot.get(channel, 0.0) + v
        out["pain"] *= lean.get("pain", 1.0)
        if lean.get("target") and lean["target"] not in out["target"]:
            out["target"].append(lean["target"])
        out["rules"] |= lean.get("rules", set())
        out["nudge"] += lean.get("nudge", [])
    return out


def situation(t: float, crowd: int, mate: bool, rival: bool, gap: float, hurt: float, foe_hurt: float, ahead: float,
              stung: bool) -> dict[str, bool]:
    """As situações de agora em que o jeito pesa. `hurt` e `foe_hurt` são a vida dele e a do alvo (de 0 a 1), `ahead` a
    vantagem (0,5 é empate) e `stung` se ele apanhou agora há pouco."""
    return {"any": True, "open": t <= OPENING, "crowd": crowd >= CROWD, "mate": mate, "alone": not mate, "rival": rival,
            "stronger": gap >= EQUAL, "equal": abs(gap) <= EQUAL, "hurt": hurt < HURT, "foe_hurt": foe_hurt < FOE_HURT,
            "ahead": ahead > AHEAD, "stung": stung, "foe_weak": gap <= -EQUAL}


def nudge(k: dict, move: str, on: dict[str, bool], roll) -> str | None:
    """A inclinação na jogada que a rede escolheu: a primeira que vale nesta situação e sai no sorteio (`roll`, o sorteio
    da luta) troca a jogada. Devolve a jogada nova, ou None."""
    for when, moves, to, p in k["nudge"]:
        if on.get(when) and move in moves and roll() < p:
            return to
    return None


def felt(k: dict, senses: dict[str, float], on: dict[str, bool]) -> dict[str, float]:
    """O que ele sente com o jeito: soma o que cada situação de agora (`situation`) pede e pesa a dor."""
    out = dict(senses)
    if k["pain"] != 1.0 and "dor" in out:
        out["dor"] = min(1.0, out["dor"] * k["pain"])
    for when, adds in k["sense"].items():
        if on.get(when):
            for channel, v in adds.items():
                out[channel] = max(0.0, min(1.0, out.get(channel, 0.0) + v))
    if "no_mate" in k["rules"]:
        out["vinculo"] = 0.0
    return out


def learn_scale(state: dict, reward: float) -> float:
    """O quanto da lição fica: as Marcas mexem só no que a derrota ensina."""
    scale = 1.0
    for key in sources(state):
        scale *= LEARN_ALL.get(key, 1.0) * (LEARN.get(key, 1.0) if reward < 0 else 1.0)
    return scale


def defense(state: dict) -> dict:
    """O jeito no posto da defesa: quantas tentativas a mais no alvo (`retarget`) e o quanto ele larga o posto (`roam`)."""
    out = {"retarget": 0, "roam": 1.0, "from": []}
    for key in sources(state):
        d = DEFENSE.get(key)
        if d:
            out["from"].append(key)
            out["retarget"] += d.get("retarget", 0)
            out["roam"] *= d.get("roam", 1.0)
    return out


def boss(state: dict) -> dict:
    """O jeito contra os chefões: a distância (`pref`, somada), a chance de sair do combo avisado (`escape`) e se ele vai
    no irmão mais ferido no Automático (`wounded`)."""
    out = {"pref": 0.0, "escape": 1.0, "wounded": False, "from": []}
    for key in sources(state):
        b = BOSS.get(key)
        if b:
            out["from"].append(key)
            out["pref"] += b.get("pref", 0.0)
            out["escape"] *= b.get("escape", 1.0)
            out["wounded"] |= b.get("wounded", False)
    return out


def ranch(state: dict) -> float:
    """O quanto o ofício do rancho rende com ele (`RANCH`)."""
    k = 1.0
    for key in sources(state):
        k *= RANCH.get(key, 1.0)
    return k


def loot(state: dict) -> float:
    """O quanto mais cai para ele na defesa (`LOOT`)."""
    k = 1.0
    for key in sources(state):
        k *= LOOT.get(key, 1.0)
    return k


def roams(state: dict) -> float:
    """O quanto mais vezes ele mexe no mapa (`MAP`): o maior dos traços e das Marcas, não o produto."""
    return max([MAP.get(key, 1.0) for key in sources(state)] or [1.0])


def trip(state: dict, start: float | None = None) -> dict:
    """O jeito na expedição: o tempo fora (`hours`), o quanto acha (`luck`) e se dá meia-volta no guardião (`avoid`). A
    que sai à noite (`start`) acha mais com o experimentador e menos com o apegado (a Curiosidade)."""
    out = {"hours": 1.0, "luck": 1.0, "avoid": False, "from": []}
    ax = _axes(state) if is_night(start) else None
    if ax and ax["curiosidade"]:
        out["luck"] *= max(.5, 1 + .3 * ax["curiosidade"])
        out["from"].append("noite")
    for key in sources(state):
        t = TRIP.get(key)
        if t:
            out["from"].append(key)
            out["hours"] *= t.get("hours", 1.0)
            out["luck"] *= t.get("luck", 1.0)
            out["avoid"] |= t.get("avoid", False)
    return out
