"""Os Momentos Formadores: o que ele viveu e o que o jogador decidiu por ele (o passo F2 da ficha, `docs/bichinho-ficha.md`,
seção 5.1). Os três primeiros: as derrotas seguidas, a primeira grande vitória e o aliado que ele salvou.

O dono (19/12/2026): "quais momentos ele vivenciou que marcou ele? Quais decisões o jogador fez por ele (estilo the
Witcher) que não tem volta e ajudam a moldar". E, sobre o nascimento, a mesma regra vale aqui: nada de bônus por contexto;
o que muda é quem ele é, e quem ele é muda o que ele faz.

- **O detector** lê o que a luta já calcula: o desafio (`pet.battle`) e o ciclo da Arena (`pet._close_cycle`) chamam
  `after_duel` e `after_cycle`. O momento abre quando o padrão aparece: três derrotas seguidas no desafio contra quem tem a
  força dele (as do gap não contam: `EQUAL`), a primeira vitória sobre alguém muito mais forte (`STRONGER`, uma vez na
  vida) e o socorro que segurou de pé um aliado que estava apanhando (a reserva de vida, a cura, o ombro ou a bolha, sem ele
  cair logo depois).
- **A escolha** vale uma vez e não tem volta (`answer`). Cada resposta move os eixos dele (`petidentity.shift`, pela
  plasticidade da fase e pela Emoção: o intenso sente mais) e deixa uma **Marca** (`MARKS`), que tem dois lados como os
  traços de nascença. A Coragem, o Laço, a Curiosidade e a Emoção já pesam na rede; as Marcas entram nas decisões com o
  motor de comportamento (F5), como inclinações.
- **Sem resposta:** depois de `OPEN_DAYS` dias, ele decide sozinho, pelo jeito dele (`settle`): a resposta que mais combina
  com os eixos de agora. O diário diz que foi ele, e a escolha nunca é inventada como sendo do dono.
- **As proteções:** um momento aberto por vez, no mínimo `GAP_DAYS` dias entre um e outro, nunca o mesmo duas vezes
  seguidas, e a grande vitória uma vez só.

Tudo fica em `state.moments` (o aberto, a história, as Marcas, as Paixões e a contagem das derrotas): não há tabela nova.
"""

from __future__ import annotations

from . import petidentity

VERSION = 1
DAY = 86400.0
OPEN_DAYS = 3  # quantos dias o momento espera a resposta do dono
GAP_DAYS = 2  # no mínimo, tantos dias entre um momento e o próximo
EQUAL = 3.0  # a diferença de Poder (`rating`, em dB: 3 é o dobro) até onde o rival tem a força dele
STRONGER = 5.0  # a partir daqui o rival é muito mais forte (mais ou menos o triplo do Poder)
STREAK = 3  # quantas derrotas seguidas contra iguais abrem o momento
SAVE_WINDOW = (3.0, 6.0)  # o aliado apanhava nos segundos antes do socorro e não caiu nos segundos depois
SAVE_SHARE = .15  # a cura, o ombro e a bolha contam a partir de tanto da vida do aliado
PASSION_MAX = 20
BOND_STEPS = (3, 12, 40)  # os combos juntos de cada nível de laço (`pet.BONDS`)
FAMOUS = 16  # a Paixão famosa: ele age por ela mesmo quando não devia
CLOSE_CALL = .15  # vencer com até tanto da vida é por um fio
EASY_RUN = 5  # vitórias seguidas contra quem é bem mais fraco (`EQUAL` abaixo) que abrem o Vencer fácil demais
RIVAL_DEBT = 3  # as derrotas a mais que as vitórias contra o mesmo rival que abrem O rival
COVER_FALL = 3.0  # caiu até tantos segundos depois de cobrir o aliado
HARD_FIGHTS = 10  # desafios contra quem é mais forte que fazem o Calejado
LOSS_RUN = 5  # derrotas seguidas (contra qualquer um) que deixam o Traumatizado
TRAUMA_HEAL = 70.0  # a Confiança (`petbond`) que cura o Traumatizado
LONG_TRIP = 4 * 3600  # a expedição longa
EXPLORER = 8  # expedições longas que fazem o Explorador

# (o nome, virtude ou ferida, o lado bom, o custo, como se cura (a ferida))
MARKS = {
    "resiliente": ("Resiliente", "virtude", "Depois de perder, não larga o que funcionava.",
                   "Às vezes insiste no que não está dando certo.", None),
    "aprendeu_a_mudar": ("Aprendeu a mudar", "virtude", "Quando não dá certo, tenta outro jeito.",
                         "Às vezes troca de jeito cedo demais.", None),
    "desacreditado": ("Desacreditado", "ferida", "Não se mete em briga que não precisa.",
                      "Hesita contra quem tem a força dele.", "uma vitória difícil"),
    "confiante": ("Confiante", "virtude", "Encara o mais forte de cabeça erguida.",
                  "Às vezes subestima o perigo.", None),
    "pe_no_chao": ("Pé no chão", "virtude", "Não se ilude com uma vitória.",
                   "Custa a acreditar que pode mais.", None),
    "do_time": ("Do time", "virtude", "Divide as vitórias e luta pelos que estão junto.",
                "Sozinho, rende menos.", None),
    "guardiao": ("Guardião", "virtude", "Larga o alvo para cobrir quem está caindo.",
                 "Às vezes esquece de cuidar de si.", None),
    "primeiro_eu": ("Primeiro eu", "virtude", "Não se arrisca à toa pelos outros.",
                    "Os aliados contam menos com ele.", None),
    # os Momentos de 19/12/2026 (a segunda leva)
    "ousado": ("Ousado", "virtude", "Vai até o fim mesmo quase caindo.", "Às vezes cai por não saber parar.", None),
    "prudente": ("Prudente", "virtude", "Sabe a hora de recuar.", "Às vezes larga a luta que ia ganhar.", None),
    "arrogante": ("Arrogante", "ferida", "Entra em toda luta sem medo.", "Subestima quem parece fraco.",
                  "perder para alguém mais fraco"),
    "jurou_revanche": ("Jurou revanche", "virtude", "Contra o rival, não recua.", "Contra o rival, esquece o resto.", None),
    "desapegado": ("Desapegado", "virtude", "Não carrega derrota de ninguém.", "Não guarda o que aprendeu com o rival.", None),
    "abnegado": ("Abnegado", "virtude", "Cobre o aliado mesmo caindo junto.", "Cai mais vezes.", None),
    # as que vêm de um padrão, sem pergunta (`patterns`)
    "calejado": ("Calejado", "virtude", "Contra o mais forte, cansa de longe em vez de fugir.",
                 "Contra o mais forte, demora a partir para cima.", None),
    "traumatizado": ("Traumatizado", "ferida", "Escapa de luta perdida.", "Recua cedo, ferido.",
                     "tempo e cuidado (a Confiança alta)"),
    "explorador": ("Explorador", "virtude", "Acha mais nas expedições longas.", "Fica fora mais tempo.", None),
    # a terceira leva (19/12/2026): o chefão maior, o recorde de quem veio antes e o fim da vida
    "cacador_de_gigantes": ("Caçador de gigantes", "virtude", "Chega perto do chefão maior e não larga.",
                            "Apanha mais do combo dele.", None),
    "respeita_gigantes": ("Respeita os gigantes", "virtude", "Contra o chefão, fica longe e sai do combo.",
                          "De longe, demora mais a derrubar.", None),
    "dono_do_caminho": ("Dono do próprio caminho", "virtude", "Não vive à sombra de ninguém: depois de perder, tenta outro jeito.",
                        "Às vezes larga o que dava certo.", None),
    "herdeiro": ("Herdeiro", "virtude", "Luta pelo nome de quem veio antes: não foge do mais forte.",
                 "Carrega o peso: insiste quando devia sair.", None),
    "perto_dos_seus": ("Perto dos seus", "virtude", "No fim da vida, fica com o time: cobre quem está do lado.",
                       "Fica mais no posto, longe da aventura.", None),
    "sereno": ("Sereno", "virtude", "Ferido, mantém a calma: a dor pesa menos.", "Menos fome de vitória.", None),
    "ultima_chama": ("A última chama", "virtude", "Vai com tudo enquanto pode, mesmo ferido.", "Cai mais vezes.", None),
}
# o Juramento (seção 5.5 da ficha): uma escolha sem volta, uma vez, do adulto em diante. Não dá força: muda o que ele
# valoriza, e o jeito dele na luta e fora dela segue isso (`petlean`, a chave `juramento:<nome>`).
# (o nome, o que ele passa a valorizar, o epíteto, o que muda)
OATHS = {
    "guardiao": ("Guardião", "Proteger a casa e os aliados.", "o guardião da casa",
                 "Fica no posto, cobre o parceiro na arena e sai mais do combo do chefão."),
    "duelista": ("Duelista", "Vencer de frente.", "o duelista",
                 "Encara o rival na arena e aprende mais com cada luta, a vitória e a derrota."),
    "cacador": ("Caçador", "Derrubar chefões.", "o caçador", "Chega mais perto do chefão e sai mais do combo dele."),
    "andarilho": ("Andarilho", "Conhecer o mundo.", "o andarilho", "Fica mais tempo fora e acha mais nas expedições."),
    "companheiro": ("Companheiro", "Estar com os outros.", "o companheiro", "Sente mais o parceiro perto e o cobre na arena."),
    "livre": ("Livre", "Nada de juramento: decide sozinho.", "o livre", "Larga o lugar à toa mais vezes e obedece um pouco menos."),
}
OATH_STAGES = ("adulto", "veterano")


# o nome que a vida dá (`epithet`): a Marca mais nova que tem nome e não foi curada
EPITHETS = {
    "resiliente": "o que não desiste", "confiante": "o destemido", "guardiao": "o guardião", "do_time": "o do time",
    "ousado": "o ousado", "prudente": "o prudente", "arrogante": "o arrogante", "jurou_revanche": "o vingador",
    "abnegado": "o abnegado", "calejado": "o calejado", "explorador": "o explorador", "aprendeu_a_mudar": "o que se reinventa",
    "cacador_de_gigantes": "o caçador de gigantes", "herdeiro": "o herdeiro", "perto_dos_seus": "o companheiro", "ultima_chama": "a última chama",
}

# o catálogo: o nome, o conflito (nas palavras dele), o que aconteceu e as respostas, cada uma com o que ela diz, os eixos
# que move e a Marca que deixa
MOMENTS = {
    "derrotas": {
        "label": "Derrotas seguidas",
        "ask": "Será que eu sou forte o suficiente?",
        "what": "{name} perdeu {n} seguidas para quem tem a força dele.",
        "choices": {
            "persistir": ("Vamos de novo", "Perder faz parte.", {"coragem": .15, "emocao": -.1}, "resiliente"),
            "repensar": ("Treinar e voltar diferente", "Do mesmo jeito não dá.", {"curiosidade": .15, "disciplina": .1}, "aprendeu_a_mudar"),
            "deixar": ("Não precisa provar nada", "Lutar não é tudo.", {"coragem": -.15, "laco": .1}, "desacreditado"),
        },
    },
    "grande_vitoria": {
        "label": "A primeira grande vitória",
        "ask": "Foi sorte ou fui eu?",
        "what": "{name} venceu {rival}, muito mais forte que ele.",
        "choices": {
            "foi_voce": ("Foi você", "Você é forte.", {"orgulho": .2, "coragem": .1}, "confiante"),
            "sorte": ("Foi sorte, e que sorte", "Ninguém vence sempre.", {"orgulho": -.1, "emocao": -.05}, "pe_no_chao"),
            "juntos": ("Foi a gente junto", "Ninguém vence sozinho.", {"laco": .15, "orgulho": -.05}, "do_time"),
        },
    },
    "por_um_fio": {
        "label": "Por um fio",
        "ask": "Vale arriscar assim?",
        "what": "{name} venceu {rival} com quase nada de vida.",
        "choices": {
            "arriscar": ("Valeu cada segundo", "Até o fim.", {"coragem": .15, "emocao": .05}, "ousado"),
            "cuidado": ("Foi por pouco demais", "Da próxima, recua antes.", {"coragem": -.1, "disciplina": .1}, "prudente"),
        },
    },
    "facil_demais": {
        "label": "Vencer fácil demais",
        "ask": "Alguém aqui me para?",
        "what": "{name} venceu {n} seguidas, sem dificuldade.",
        "choices": {
            "ninguem_para": ("Ninguém te para", "Você é o melhor daqui.", {"orgulho": .2, "coragem": .05}, "arrogante"),
            "respeito": ("Respeite todo mundo", "Amanhã é outro dia.", {"orgulho": -.1, "disciplina": .05}, "pe_no_chao"),
        },
    },
    "rival": {
        "label": "O rival",
        "ask": "Revanche ou deixar para lá?",
        "what": "{name} perdeu {n} vezes a mais do que venceu para {rival}.",
        "choices": {
            "revanche": ("Revanche", "Até vencer.", {"coragem": .1, "orgulho": .1}, "jurou_revanche"),
            "deixa": ("Deixa para lá", "Ele não define você.", {"emocao": -.1, "orgulho": -.05}, "desapegado"),
        },
    },
    "caiu_protegendo": {
        "label": "Caiu protegendo",
        "ask": "Faria de novo?",
        "what": "{name} caiu cobrindo {ally}.",
        "choices": {
            "faria": ("Faria de novo", "Valeu a queda.", {"laco": .15, "coragem": .05}, "abnegado"),
            "primeiro_eu": ("Primeiro você", "Não precisa cair por ninguém.", {"laco": -.1}, "primeiro_eu"),
        },
    },
    "chefao_maior": {
        "label": "O chefão maior",
        "ask": "Eu tremi. Era para tremer?",
        "what": "{name} ajudou a derrubar {boss} no grau {grade}, o maior que ele já enfrentou.",
        "choices": {
            "foi": ("Medo é normal, e você foi", "Coragem não é não ter medo.", {"coragem": .15, "emocao": .05}, "cacador_de_gigantes"),
            "respeito": ("Respeite os gigantes", "Chegar inteiro também é vencer.", {"coragem": -.1, "disciplina": .1}, "respeita_gigantes"),
            "time": ("Ninguém derruba um gigante sozinho", "Foi o time.", {"laco": .15, "orgulho": -.05}, "do_time"),
        },
    },
    "recorde": {
        "label": "Passou de quem veio antes",
        "ask": "Eu sou melhor que ele?",
        "what": "{name} passou do nível {level}, o maior a que {heir} chegou.",
        "choices": {
            "voce": ("Você é você", "Não precisa ser o outro.", {"curiosidade": .15, "orgulho": -.05}, "dono_do_caminho"),
            "orgulho": ("Ele ficaria orgulhoso", "Você carrega o nome dele.", {"laco": .15, "coragem": .05}, "herdeiro"),
            "brilhar": ("Agora é a sua vez", "Mostre do que é capaz.", {"orgulho": .2}, "confiante"),
        },
    },
    "fim": {
        "label": "O fim chegando",
        "ask": "O que fica de mim?",
        "what": "{name} sente que a vida está perto do fim.",
        "choices": {
            "ficar": ("Ficar perto dos seus", "O tempo que resta é com quem está do lado.", {"laco": .1, "disciplina": .05}, "perto_dos_seus"),
            "aproveitar": ("Aproveitar cada dia", "Sem pressa e sem medo.", {"emocao": -.15}, "sereno"),
            "tudo": ("Ir com tudo", "Enquanto der, vale.", {"coragem": .15, "orgulho": .05}, "ultima_chama"),
        },
    },
    "salvou": {
        "label": "Salvou um aliado",
        "ask": "Valeu a pena se arriscar pelo outro?",
        "what": "{name} segurou {ally} de pé quando ia cair.",
        "choices": {
            "ninguem_fica": ("Ninguém fica para trás", "Faria de novo.", {"laco": .2, "coragem": .05}, "guardiao"),
            "cuide_de_si": ("Valeu, mas cuide de você", "Primeiro você inteiro.", {"laco": -.1, "coragem": -.05}, "primeiro_eu"),
        },
    },
}


def book(state: dict) -> dict:
    """O caderno dos momentos no estado (criado na primeira vez)."""
    m = state.get("moments")
    if not m or m.get("v") != VERSION:
        m = state["moments"] = {"v": VERSION, "open": None, "log": [], "marks": {}, "passions": {}, "streak": 0,
                                "diary": [], "last": None, "n": 0}
    for key, v in (("easy", 0), ("hard", 0), ("losses", 0), ("trips", 0)):  # as contagens que chegaram depois
        m.setdefault(key, v)
    return m


def _can_open(m: dict, kind: str, now: float) -> bool:
    if m["open"]:
        return False
    last = m["last"]
    if last and (now - last["at"] < GAP_DAYS * DAY or last["kind"] == kind):
        return False
    return not (kind == "grande_vitoria" and any(e["kind"] == kind for e in m["log"]))


def _offer(state: dict, kind: str, now: float, **ctx) -> dict | None:
    """Abre o momento, se as proteções deixam. Devolve o aberto (para o diário e o aviso)."""
    m = book(state)
    if not _can_open(m, kind, now):
        return None
    m["n"] += 1
    m["open"] = {"id": f"{kind}:{m['n']}", "kind": kind, "at": round(now), "until": round(now + OPEN_DAYS * DAY), "ctx": ctx}
    m["last"] = {"kind": kind, "at": round(now)}
    return m["open"]


def _heal(m: dict, now: float, why: str, keys: tuple[str, ...]) -> None:
    for key, mark in m["marks"].items():
        if key in keys and not mark.get("healed"):
            mark["healed"] = round(now)
            mark["healed_by"] = why


def _earn(state: dict, key: str, now: float, why: str) -> bool:
    """Uma Marca que vem de um padrão, sem pergunta. Fica na história e no diário. Devolve se é nova."""
    m = book(state)
    if key in m["marks"]:
        return False
    m["marks"][key] = {"at": round(now), "from": why}
    m["diary"].append(f"Ficou a marca {MARKS[key][0]}: {why}.")
    return True


def after_duel(state: dict, mine: float, theirs: float, won: bool, rival: str, now: float, left: float = 1.0,
               rival_id: str | None = None) -> dict | None:
    """O desafio, um contra um: `mine` e `theirs` são o Poder (`rating`) dele e do rival, `left` a vida que sobrou (de 0 a
    1) e `rival_id` o bichinho do rival. Conta as derrotas seguidas contra iguais, as vitórias fáceis, as lutas contra
    quem é mais forte e a dívida com o rival; cura as feridas e abre o momento quando for a hora."""
    m = book(state)
    gap = theirs - mine
    if gap >= EQUAL:
        m["hard"] += 1
        if m["hard"] >= HARD_FIGHTS:
            _earn(state, "calejado", now, f"lutou {HARD_FIGHTS} vezes contra quem era mais forte")
    if won:
        m["streak"] = m["losses"] = 0
        m["easy"] = m["easy"] + 1 if gap <= -EQUAL else 0
        if gap >= 0:
            _heal(m, now, f"venceu {rival}", ("desacreditado",))
        if gap >= STRONGER:
            return _offer(state, "grande_vitoria", now, rival=rival)
        if left <= CLOSE_CALL:
            return _offer(state, "por_um_fio", now, rival=rival)
        if m["easy"] >= EASY_RUN:
            opened = _offer(state, "facil_demais", now, n=m["easy"])
            if opened:
                m["easy"] = 0
            return opened
        return None
    m["easy"] = 0
    m["losses"] += 1
    if gap <= -EQUAL:
        _heal(m, now, f"perdeu para {rival}", ("arrogante",))
    if m["losses"] >= LOSS_RUN:
        _earn(state, "traumatizado", now, f"perdeu {LOSS_RUN} seguidas")
    debt = ((state.get("rivals") or {}).get(rival_id or "") or {})
    if debt and debt.get("lost", 0) - debt.get("won", 0) >= RIVAL_DEBT:
        opened = _offer(state, "rival", now, rival=rival, n=debt["lost"] - debt.get("won", 0))
        if opened:
            return opened
    if abs(gap) > EQUAL:  # a derrota pelo gap (ou contra quem é muito mais fraco) não conta nas seguidas e não zera
        return None
    m["streak"] += 1
    if m["streak"] >= STREAK:
        opened = _offer(state, "derrotas", now, n=m["streak"])
        if opened:
            m["streak"] = 0
        return opened
    return None


def after_trip(state: dict, length: float, now: float) -> None:
    """A volta de uma expedição: as longas contam para o Explorador."""
    m = book(state)
    if length >= LONG_TRIP:
        m["trips"] += 1
        if m["trips"] >= EXPLORER:
            _earn(state, "explorador", now, f"fez {EXPLORER} expedições longas")


LIFE_END = .85  # a parte da vida em que o fim chegando abre


def after_boss(state: dict, boss_key: str, boss: str, grade: str, new: bool, now: float) -> dict | None:
    """O chefão maior: o primeiro grau novo vencido de cada chefão do covil, uma vez por chefão na vida."""
    if not new:
        return None
    m = book(state)
    seen = m.setdefault("bosses", [])
    if boss_key in seen:
        return None
    opened = _offer(state, "chefao_maior", now, boss=boss, grade=grade)
    if opened:
        seen.append(boss_key)
    return opened


def check_life(state: dict, level: int, now: float) -> dict | None:
    """O que a idade e o nível abrem: passar do nível de quem veio antes (`state.heir_of`) e o fim chegando. Uma vez cada."""
    m = book(state)
    done = m.setdefault("once", [])
    heir = state.get("heir_of") or {}
    if "recorde" not in done and heir.get("level") and level > heir["level"]:
        opened = _offer(state, "recorde", now, heir=heir["name"], level=heir["level"])
        if opened:
            done.append("recorde")
            return opened
    span, born = state.get("span"), state.get("born")
    if "fim" not in done and span and born is not None and now - born >= LIFE_END * span:
        opened = _offer(state, "fim", now)
        if opened:
            done.append("fim")
            return opened
    return None


def lapse(state: dict, now: float, why: str) -> None:
    """O momento aberto quando ele vai para o salão: ninguém escolhe por ele. Fica registrado que passou sem resposta."""
    m = state.get("moments") or {}
    o = m.get("open")
    if o:
        m.setdefault("lapsed", []).append({"id": o["id"], "kind": o["kind"], "at": round(now), "why": why})
        m["open"] = None


def heal_by_care(state: dict, trust: float, now: float) -> None:
    """O Traumatizado sara com tempo e cuidado: a Confiança alta (`petbond.trust`)."""
    m = state.get("moments") or {}
    mark = (m.get("marks") or {}).get("traumatizado")
    if mark and not mark.get("healed") and trust >= TRAUMA_HEAL:
        mark["healed"], mark["healed_by"] = round(now), "o cuidado de todo dia"
        m.setdefault("diary", []).append("A marca Traumatizado sarou: o cuidado de todo dia.")


def after_cycle(state: dict, i: int, replay: dict, ratings: list[float], names: list[str], champ: int, now: float) -> dict | None:
    """O ciclo da Arena, do lado de `i`: o campeão que venceu alguém muito mais forte na areia e o socorro que segurou um
    aliado de pé."""
    if i == champ and ratings and max(r for j, r in enumerate(ratings) if j != i) - ratings[i] >= STRONGER:
        j = max((j for j in range(len(ratings)) if j != i), key=lambda j: ratings[j])
        opened = _offer(state, "grande_vitoria", now, rival=names[j])
        if opened:
            return opened
    fell = fell_covering(replay, i)
    if fell is not None:
        opened = _offer(state, "caiu_protegendo", now, ally=names[fell])
        if opened:
            return opened
    ally = saved(replay, i)
    if ally is not None:
        return _offer(state, "salvou", now, ally=names[ally], ally_index=ally)
    return None


def fell_covering(replay: dict, i: int) -> int | None:
    """O aliado que `i` cobria quando caiu: o ombro (`cover`) ou a reserva para ele, e a queda dele logo depois."""
    downs = [d[0] for d in replay.get("downs", ()) if d[1] == i]
    for t, src, j, kind, *_ in replay.get("support") or ():
        if src == i and j != i and kind in ("cover", "reserve") and any(t <= d <= t + COVER_FALL for d in downs):
            return j
    return None


def saved(replay: dict, i: int) -> int | None:
    """O aliado que `i` segurou de pé: a reserva de vida (o salvamento de quem cairia), ou a cura, o ombro ou a bolha grandes
    enquanto ele apanhava, sem ele cair logo depois. Devolve o índice do aliado (o primeiro), ou None."""
    hp = replay.get("hp_max") or []
    before, after = SAVE_WINDOW
    for t, src, j, kind, amount, *_ in replay.get("support") or ():
        if src != i or j == i:
            continue
        if kind != "reserve":
            if kind not in ("heal", "cover", "shield") or j >= len(hp) or amount < SAVE_SHARE * hp[j]:
                continue
            if not any(t - before <= s[0] <= t and s[2] == j and s[1] != j and s[3] > 0 for s in replay.get("shots", ())):
                continue
        if any(t < d[0] <= t + after and d[1] == j for d in replay.get("downs", ())):
            continue
        return j
    return None


def answer(state: dict, seed: int, stage: str, choice: str, now: float, by: str = "dono") -> dict:
    """A escolha: vale uma vez e não tem volta. Move os eixos, deixa a Marca (e, no aliado salvo, a Paixão por ele) e
    guarda na história. `by` é quem escolheu: o dono ou ele mesmo (`settle`)."""
    m = book(state)
    o = m["open"]
    if not o:
        raise ValueError("Não há momento esperando resposta.")
    moment = MOMENTS[o["kind"]]
    if choice not in moment["choices"]:
        raise ValueError("Essa resposta não é deste momento.")
    label, says, shifts, mark = moment["choices"][choice]
    moved = {}
    for axis, delta in shifts.items():
        moved[axis] = petidentity.shift(state, seed, axis, delta, f"momento:{o['id']}", now, stage)
    m["marks"].setdefault(mark, {"at": round(now), "from": o["id"]})
    if o["kind"] == "salvou" and choice == "ninguem_fica":
        p = m["passions"].setdefault(o["ctx"]["ally"], {"kind": "amizade", "v": 0, "since": round(now)})
        p["v"] = min(PASSION_MAX, p["v"] + 4)
    if o["kind"] == "rival" and choice == "revanche":
        p = m["passions"].setdefault(o["ctx"]["rival"], {"kind": "rivalidade", "v": 0, "since": round(now)})
        p["v"] = min(PASSION_MAX, p["v"] + 6)
    entry = {"id": o["id"], "kind": o["kind"], "at": o["at"], "chosen_at": round(now), "choice": choice, "by": by,
             "ctx": o["ctx"], "moved": moved, "mark": mark}
    m["log"].append(entry)
    m["open"] = None
    return entry


def own_choice(state: dict, seed: int, kind: str) -> str:
    """O que ele escolheria sozinho: a resposta que mais combina com quem ele é agora (os eixos de agora vezes o que cada
    resposta move). Sempre a mesma para o mesmo jeito."""
    now = petidentity.axes(state, seed)
    choices = MOMENTS[kind]["choices"]
    return max(choices, key=lambda c: (sum(now[a] * d for a, d in choices[c][2].items()), c))


def settle(state: dict, seed: int, stage: str, name: str, now: float) -> dict | None:
    """O momento que esperou `OPEN_DAYS` dias sem resposta: ele decide sozinho, pelo jeito dele. A linha do diário fica
    guardada para o próximo gravar (`diary`)."""
    m = state.get("moments")
    o = (m or {}).get("open")
    if not o or now < o["until"]:
        return None
    choice = own_choice(state, seed, o["kind"])
    entry = answer(state, seed, stage, choice, o["until"], by="ele")
    m["diary"].append(line(name, entry, MOMENTS[entry["kind"]]))
    return entry


def line(name: str, entry: dict, moment: dict) -> str:
    label, says, _, mark = moment["choices"][entry["choice"]]
    who = f"{name} decidiu sozinho" if entry["by"] == "ele" else "Você respondeu"
    return f"{moment['label']}: {who}: \"{label}. {says}\" Ficou a marca {MARKS[mark][0]}."


def opened_line(name: str, o: dict) -> str:
    moment = MOMENTS[o["kind"]]
    return f"Um momento para {name}: {moment['what'].format(name=name, **o['ctx'])} \"{moment['ask']}\""


def view(state: dict, name: str, now: float) -> dict:
    """Os momentos para a página e a API: o aberto (com as respostas e até quando espera), a história, as Marcas e as
    Paixões."""
    m = state.get("moments") or {}
    o = m.get("open")
    out = {"open": None, "log": [], "marks": [], "passions": []}
    if o:
        moment = MOMENTS[o["kind"]]
        out["open"] = {"id": o["id"], "kind": o["kind"], "label": moment["label"], "ask": moment["ask"],
                       "what": moment["what"].format(name=name, **o["ctx"]), "until": o["until"],
                       "hours_left": max(0, round((o["until"] - now) / 3600)),
                       "choices": [{"key": k, "label": c[0], "says": c[1],
                                    "moves": [{"axis": a, "sign": 1 if d > 0 else -1} for a, d in c[2].items()],
                                    "mark": MARKS[c[3]][0]} for k, c in moment["choices"].items()]}
    for e in reversed(m.get("log", [])):
        moment = MOMENTS[e["kind"]]
        c = moment["choices"][e["choice"]]
        out["log"].append({"id": e["id"], "kind": e["kind"], "label": moment["label"], "at": e["at"],
                           "what": moment["what"].format(name=name, **e["ctx"]), "choice": c[0], "says": c[1],
                           "by": e["by"], "mark": MARKS[e["mark"]][0], "moved": e["moved"]})
    for key, mk in (m.get("marks") or {}).items():
        label, kind, good, cost, cure = MARKS[key]
        out["marks"].append({"key": key, "label": label, "kind": kind, "good": good, "cost": cost, "cure": cure,
                             "healed": bool(mk.get("healed")), "at": mk["at"]})
    for who, p in sorted(passions(state).items(), key=lambda kv: -kv[1]["v"]):
        word = {"rivalidade": "Rivalidade com", "saudade": "Saudade de", "respeito": "Respeito por"}.get(p["kind"], "Amizade por")
        out["passions"].append({"kind": p["kind"], "label": f"{word} {who}", "who": who, "value": round(p["v"]), "max": PASSION_MAX,
                                "famous": p["v"] >= FAMOUS, "cooling": p.get("cooling", False), "turned": p.get("turned", False)})
    out["epithet"] = epithet(state)
    return out


# as relações vivas (19/12/2026, o dono: "aquelas relações também são voláteis?"): a amizade esfria sem convívio e esquenta
# de novo quando eles voltam a lutar juntos; a rivalidade esfria sem se enfrentarem e, vencida muitas vezes, vira respeito;
# a amizade que o derruba muitas vezes vira rivalidade; a saudade e as Paixões dos Momentos diminuem devagar, sem sumir
WARM_GRACE = 7  # dias juntos de folga antes de a amizade começar a esfriar
COOL_DAYS = 21  # e em quantos dias, depois da folga, ela esfria até o piso
FRIEND_FLOOR = .3  # o que fica de uma amizade antiga
RIVAL_COOL = 60  # a rivalidade sem se enfrentarem cai pela metade em tantos dias, e para aí
RESPECT_AT = 3  # vitórias a mais que as derrotas contra o mesmo que viram respeito
LONG_FLOOR = .4  # o que fica da saudade e das Paixões dos Momentos
LONG_DAYS = 60  # e em quantos dias elas chegam lá


def _cool(days: float, grace: float, span: float, floor: float) -> float:
    return max(floor, min(1.0, 1 - (days - grace) / span)) if days > grace else 1.0


def passions(state: dict, now: float | None = None) -> dict[str, dict]:
    """As Paixões por quem ele conhece, vivas: a amizade dos laços (6 por nível) esfria sem convívio; a rivalidade (4 por
    derrota a mais que vitória) esfria sem se enfrentarem e, vencida, vira respeito; quando os dois existem pelo mesmo, vale o
    saldo (a amizade que o derruba vira rivalidade); as dos Momentos e a saudade diminuem devagar. Pelo nome. `now`: sem ele,
    a hora do estado."""
    now = state.get("at", 0.0) if now is None else now
    day = lambda t: max(0.0, (now - (t or now)) / DAY)  # noqa: E731
    friend: dict[str, dict] = {}
    for tie in (state.get("bonds") or {}).values():
        level = sum(tie.get("combos", 0) >= n for n in BOND_STEPS)
        if level and tie.get("name"):
            k = _cool(day(tie.get("seen")), WARM_GRACE, COOL_DAYS, FRIEND_FLOOR)
            v = min(PASSION_MAX, 6 * level) * k
            if v > friend.get(tie["name"], {}).get("v", 0):
                friend[tie["name"]] = {"v": v, "cooling": k < 1}
    rival: dict[str, dict] = {}
    respect: dict[str, float] = {}
    for g in (state.get("rivals") or {}).values():
        if not g.get("name"):
            continue
        debt = g.get("lost", 0) - g.get("won", 0)
        if debt > 0:
            k = max(.5, 1 - day(g.get("at")) / RIVAL_COOL)
            rival[g["name"]] = {"v": min(PASSION_MAX, 4 * debt) * k, "cooling": k < 1}
        elif -debt >= RESPECT_AT:
            respect[g["name"]] = min(PASSION_MAX, 4 * -debt)
    out: dict[str, dict] = {}
    for who in set(friend) | set(rival):  # o saldo: a amizade que o derruba muitas vezes vira rivalidade
        net = friend.get(who, {}).get("v", 0) - rival.get(who, {}).get("v", 0)
        if net > 0:
            out[who] = {"kind": "amizade", "v": net, "cooling": friend[who]["cooling"], "turned": who in rival}
        elif net < 0:
            out[who] = {"kind": "rivalidade", "v": -net, "cooling": rival[who]["cooling"], "turned": who in friend}
    for who, v in respect.items():
        if who not in out:
            out[who] = {"kind": "respeito", "v": v, "cooling": False, "turned": True}
    for who, p in ((state.get("moments") or {}).get("passions") or {}).items():  # as dos Momentos e a saudade
        k = _cool(day(p.get("since")), 0 if p["kind"] == "saudade" else 14, LONG_DAYS, LONG_FLOOR)
        v = p["v"] * k
        cur = out.get(who)
        if cur is None or (cur["kind"] == p["kind"] and v > cur["v"]):
            out[who] = {"kind": p["kind"], "v": v, "cooling": k < 1, "turned": False}
        elif cur["kind"] == p["kind"]:
            cur["v"] = min(PASSION_MAX, cur["v"] + v / 2)
    return {who: {**p, "v": round(p["v"], 1)} for who, p in out.items() if p["v"] >= .5}


def friends(state: dict, at_least: float = 8) -> set[str]:
    """Os nomes dos bichinhos por quem ele tem Amizade forte: na arena, ele cobre quem está batendo neles."""
    return {who for who, p in passions(state).items() if p["kind"] == "amizade" and p["v"] >= at_least}


def epithet(state: dict) -> str | None:
    """O nome que a vida deu: a Marca mais nova com nome e não curada; o Juramento, quando não há nenhuma."""
    marks = (state.get("moments") or {}).get("marks") or {}
    named = sorted(((mk["at"], k) for k, mk in marks.items() if k in EPITHETS and not mk.get("healed")), reverse=True)
    if named:
        return EPITHETS[named[0][1]]
    oath = (state.get("moments") or {}).get("oath")
    return OATHS[oath["key"]][2] if oath else None


def can_swear(state: dict, stage: str) -> bool:
    return stage in OATH_STAGES and not (state.get("moments") or {}).get("oath")


def swear(state: dict, key: str, stage: str, now: float) -> dict:
    """O Juramento: uma vez, do adulto em diante, e não tem volta."""
    if key not in OATHS:
        raise ValueError("Esse juramento não existe.")
    if stage not in OATH_STAGES:
        raise ValueError("O Juramento é do adulto em diante.")
    m = book(state)
    if m.get("oath"):
        raise ValueError(f"Ele já jurou ser {OATHS[m['oath']['key']][0]}. O Juramento não tem volta.")
    m["oath"] = {"key": key, "at": round(now)}
    return m["oath"]


def oath_view(state: dict, stage: str) -> dict:
    oath = (state.get("moments") or {}).get("oath")
    choices = [{"key": k, "label": o[0], "values": o[1], "changes": o[3]} for k, o in OATHS.items()]
    if oath:
        o = OATHS[oath["key"]]
        return {"sworn": {"key": oath["key"], "label": o[0], "values": o[1], "changes": o[3], "at": oath["at"]}, "open": False,
                "choices": choices}
    return {"sworn": None, "open": stage in OATH_STAGES, "choices": choices}
