"""A árvore v2 e as habilidades do bichinho (a revisão dos talentos, o pedido do dono de 14 e 15/12/2026; a proposta e as
medidas em `docs/bichinho-talentos-v2.md`). **Desligado** (`ON`): o jogo publicado não muda. As réguas ligam com `enable`
(`scripts/bichinho_equilibrio.py --v2 --habilidades`, `scripts/bichinho_talentos_v2.py --v2`).

O dono (15/12/2026): "arcano soltando poder em mais que um alvo ao mesmo tempo com redução de dano ou não, pro golpe talvez
depois de x ataque em um mesmo alvo ele entra em modo fúria e passa a gastar garra pra dar um golpe mais forte e não solta
poder, o tank fica com pele de pedra, dá um dash e estuna quem tá no lugar alvo por x segundos [...] gasta garra com cooldown
mas que dá um efeito diferenciado, podendo ter lvl pra melhorar elas ou único que só desbloqueia".

**A árvore v2** (`TREE`): a faixa pessoal (o talento do galho empurra a faixa do crítico e do alcance de quem investe, e a
pressa e o longe valem inteiros), as fusões (sete talentos a menos), as pedras-chave travadas por pontos no galho e a ordem da
régua. `enable` troca os efeitos em `petpower.TALENTS` (ligar no jogo de verdade seria a `TREE_VERSION` 5, com o refazer).

**As habilidades** (`SKILLS`): o cardápio de cada build (`MENU`); o bichinho leva uma (`state["ability"]`, a escolha de quem
joga; sem escolha, a primeira do cardápio da build dele). Cada uma gasta a garra (`cost`, em vezes o preço do poder) e tem a
recarga dela (`cd`, em segundos). O nó é único (destrava com `NEED` pontos no galho), e os graus vêm dos talentos que já
existem e que hoje só somavam um número (`FEED`): o Letal deixa a Fúria mais forte, a Vastidão abre o Meteoro... A rede
decide quando usar pela população "especial" (o "Golpe especial" de sempre) e por um sentido novo, a ocasião (`occasion`
no campo de luta), que lê a hora certa de cada habilidade.

Os números da habilidade moram aqui e entram na ficha pelo lutador (`petfighter`, a regra do motor único); o campo de luta
(`petarena.brawl`) só executa.
"""

from __future__ import annotations

from collections import Counter

from . import petpower  # o petbrain e o pettalents entram nas funções (o petarena importa este módulo cedo)

ON = False  # as habilidades valem na luta (`enable` liga; com `PUBLISHED`, liga no fim deste módulo)
# a v2 no jogo publicado (o dono, 21/12/2026: "liga junto"): o processo nasce com a árvore v2 e as habilidades. `disable` volta
# ao jogo de antes (a régua `scripts/bichinho_v2_igual.py` e a volta atrás do X3: desligar não apaga nada de ninguém)
PUBLISHED = True
NEED = 10  # os pontos no galho que destravam a habilidade da build

# --- as habilidades ---------------------------------------------------------------------------------------------------------
# `cost`: a garra, em vezes o preço do poder (`every`); `cd`: a recarga, em segundos; o resto é de cada uma. `sense`: o que a
# ocasião lê (o campo de luta mede). `ref`: de onde veio a ideia (o documento cita a fonte)
SKILLS = {
    # o golpe: um alvo, rápido, crítico
    # a força da Fúria vem mais do Letal (a rodada 3, o A8: no 50, com o Letal I, ela era a soberana do um contra um em cinco
    # elementos; com 1,3 e +8% por grau do Letal, sobra o golpe da maré, e no 400 ela fica em 1,7, quase o 1,75 de antes)
    "furia": {"build": "golpe", "label": "Fúria", "cost": 0.0, "cd": 10.0, "hits": 5, "dur": 6.0, "k": 1.3, "rate": 1.2, "spend": 1.0,
              "sense": "sequencia", "ref": "Frenzy (Diablo II), Enrage e Recklessness (WoW)",
              "text": "Depois de cinco acertos seguidos no mesmo alvo, entra em fúria por seis segundos: cada golpe gasta a garra e bate "
                      "30% mais forte (e mais 8% por grau do Letal), 20% mais rápido, e o poder não sai. Qualquer erro zera a sequência, de onde vier "
                      "(a esquiva, a tinta, o golpe que passa por quem sumiu no escuro). Trocar de alvo ou acabar a garra encerra a fúria."},
    "tiro": {"build": "golpe", "label": "Tiro certeiro", "cost": 1.0, "cd": 8.0, "aim": .8, "k": 1.8,
             "sense": "alvo_esquivo", "ref": "Guided Arrow (Diablo II), Aimed Shot (WoW)",
             "text": "Para e mira por um instante; o tiro não erra, sempre crita e bate 80% mais forte. Levar um atordoamento "
                     "enquanto mira perde o tiro."},
    "cambalhota": {"build": "golpe", "label": "Cambalhota", "cost": .5, "cd": 6.0, "jump": 14.0,
                   "sense": "colado", "ref": "Tumble (Vayne, LoL), Leap (Diablo II)",
                   "text": "Salta para trás, para longe de quem chegou perto, e o golpe seguinte crita."},
    # o arcano: muitos estouros, em área
    "leque": {"build": "arcano", "label": "Leque", "cost": 1.0, "cd": 12.0, "dur": 6.0, "targets": 3, "k": .6,
              "sense": "espalhados", "ref": "Multiple Projectiles (Path of Exile), Chain Lightning e Multishot (Diablo II)",
              "text": "Por seis segundos, cada poder sai em até três inimigos ao mesmo tempo, cada um com 60% da força."},
    "meteoro": {"build": "arcano", "label": "Meteoro", "cost": 2.0, "cd": 10.0, "delay": 1.0, "radius": 1.6, "k": 2.4,
                "sense": "juntos", "ref": "Meteor (Diablo II, Path of Exile)",
                "text": "Guarda dois poderes e chama um meteoro no ponto do alvo: cai um segundo depois, num estouro 60% mais largo "
                        "e 2,4 vezes mais forte. Quem anda rápido sai de baixo."},
    # o estouro leva ao menos o poder que o golpe encheria (`floor`, a rodada 3): com o Foco V a garra enche um poder por golpe, e o
    # Avatar trocava esse poder por 45% dele (o impacto no ciclo era −0,09; com o piso, −0,02, e no 120 nada muda)
    "avatar": {"build": "arcano", "label": "Avatar do elemento", "cost": 1.0, "cd": 15.0, "dur": 6.0, "k": .45, "floor": 1.0, "radius": .6,
               "sense": "no_alcance", "ref": "Avatar of Fire (Path of Exile), Combustion e Metamorphosis (WoW)",
               "text": "Por seis segundos, todo golpe vira um estouro do elemento em área (45% do poder, ou o poder inteiro de quem "
                       "já solta um por golpe), e o poder não sai."},
    # o tanque: aguenta, puxa, controla
    "investida": {"build": "tanque", "label": "Investida de pedra", "cost": 1.0, "cd": 10.0, "stun": 1.0, "radius": 9.0, "guard": .4,
                  "guard_dur": 1.5, "k": 1.0,
                  "sense": "longe", "ref": "Charge e Shockwave (WoW), Leap Slam (Path of Exile), Unstoppable Force (Malphite, LoL)",
                  "text": "Vira pedra (segura 40% a mais por um instante), salta até o alvo e atordoa quem está em volta do ponto."},
    "brado": {"build": "tanque", "label": "Brado", "cost": .5, "cd": 12.0, "reach": 24.0, "taunt": 3.0, "guard": .15,
              "sense": "amigo_apanhando", "ref": "Challenging Shout (WoW), Frenzying Taunt (Rammus, LoL)",
              "text": "Puxa quem está perto, chama todos para ele por três segundos e segura 15% a mais nesse tempo."},
    # quando acaba, devolve a cada um que bateu 15% do que ele pôs na casca, onde ele estiver (`back`, o dono, 16/12/2026: "o dano
    # vem do reflexo"). Em volta, no raio 12 (com `k`), o estouro não pegava ninguém em 84% das vezes; a curva da dose (a rodada 3):
    # 0,15 pega 1,96 por estouro e deixa o triângulo na meta (77 · 79), 0,3 já deixa o tanque com ela vencer o arcano (o contra) e
    # 0,45 a faz soberana no duelo. `back` 0 volta ao estouro em volta (a régua compara com `V2["casca_volta"]`)
    "carapaca": {"build": "tanque", "label": "Carapaça", "cost": 1.0, "cd": 14.0, "dur": 4.0, "cap": .25, "k": .7, "back": .15, "radius": 12.0,
                 "sense": "apanhando", "ref": "Molten Shell (Path of Exile), Holy Shield (Diablo II)",
                 "text": "Uma casca que segura o dano por quatro segundos (até um quarto da vida) e, quando acaba, devolve a cada um "
                         "que bateu nela 15% do que ele pôs, onde ele estiver."},
}
MENU = {b: tuple(k for k, s in SKILLS.items() if s["build"] == b) for b in ("golpe", "arcano", "tanque")}
# a mesma habilidade nos três campos (o P1 dos talentos v2, a regra do motor único: os números vêm da ficha, `sheet`, pelo
# `petfighter`). Na arena a rede decide (o "especial" e a ocasião); na defesa e nos chefões não há rede no meio da luta, então ela
# sai no Automático: pronta (a garra e a recarga) e na ocasião dela, a de cada campo, escrita aqui (a página e o manual leem)
FIELDS = {
    "furia": {"defesa": "Igual: cinco acertos seguidos no mesmo monstrinho.",
              "chefoes": "Igual: cinco acertos seguidos no mesmo chefão (a cria não conta). O golpe que erra na tinta ou passa pelo "
                         "chefão sumido no escuro é um erro como outro: zera a sequência."},
    "tiro": {"defesa": "Igual: o tiro não erra (nem no esquivo) e sempre crita.",
             "chefoes": "Igual: sai sempre que está pronto."},
    "cambalhota": {"defesa": "Sai quando um monstrinho chega para morder: quem mordia perde a mordida. No Forte ninguém chega no posto: não sai.",
                   "chefoes": "Sai quando um chefão o alcança: salta para longe dele."},
    "leque": {"defesa": "Abre com dois ou mais monstrinhos ao alcance.",
              "chefoes": "Abre com dois ou mais alvos ao alcance (os irmãos da Reunião, as crias); contra um chefão sozinho, não sai."},
    "meteoro": {"defesa": "Igual: cai no ponto do monstrinho; quem andou sai de baixo.",
                "chefoes": "Igual: cai no ponto do chefão (e pega as crias e o irmão do lado)."},
    "avatar": {"defesa": "Igual: cada golpe vira um estouro em volta do monstrinho.",
               "chefoes": "Igual: cada golpe vira um estouro em volta do chefão."},
    "investida": {"defesa": "Salta até o monstrinho (no Forte, o posto fica) e atordoa quem está em volta dele.",
                  "chefoes": "Salta até o chefão e o atordoa (até 2 s; de novo logo depois, dura a metade)."},
    "brado": {"defesa": "Quando mordem um amigo: quem está perto morde só nele por três segundos. Sozinho no lugar ele já leva todas, e no Forte ninguém morde o posto: não sai.",
              "chefoes": "Quando um chefão bate num amigo perto dele: os chefões em volta vêm nele por três segundos."},
    "carapaca": {"defesa": "Quando mordem nele: devolve a cada um a parte dele. No Forte ninguém chega no posto: não sai.",
                 "chefoes": "Quando um chefão vem nele: devolve a cada chefão a parte dele."},
}
MODES = ("furia", "leque", "avatar", "ferrao")  # as que abrem um modo por um tempo (as outras saem num golpe só)

# as candidatas (a revisão 2 dos talentos, §16: "o Ferrão deve ser uma das primeiras hipóteses de teste para o golpe"). Ficam fora do
# cardápio: a régua põe uma nele só na rodada dela (`candidate`); o jogo nunca vê
CANDIDATES = {
    # o Ferrão: a resposta do golpe à vida grande (o tanque, quem se cura). O dano sai da vida máxima de quem leva, então cresce com
    # ela; a guarda e a casca seguram, os espinhos não voltam (não é golpe). O risco: o chefão de vida enorme (a etapa P1)
    "ferrao": {"build": "golpe", "label": "Ferrão", "cost": 1.0, "cd": 12.0, "dur": 6.0, "pct": .01,
               "sense": "vida_grande", "ref": "Bio-Arcane Barrage (Kog'Maw, LoL)",
               "text": "Por seis segundos, cada golpe que acerta tira também 1% da vida máxima do alvo."},
}
CANDIDATE_FEED = {"ferrao": (("sangria", "pct", .001),)}  # a Sangria, que já é a ferida do golpe, afia o Ferrão
# os graus das habilidades: os talentos de hoje que viram o grau delas (o talento, o número, o quanto cada grau soma)
FEED = {
    "furia": (("letal", "k", .08), ("duplo", "hits", -.2), ("impeto", "dur", .3)),
    "tiro": (("certeiro", "k", .1), ("aguia", "aim", -.04)),
    "cambalhota": (("aguia", "jump", 1.0),),
    "leque": (("eco_arcano", "targets", .2), ("vastidao", "k", .02)),
    "meteoro": (("vastidao", "radius", .08), ("transbordo", "k", .1)),
    "avatar": (("canalizar", "k", .02), ("foco", "dur", .3)),
    "investida": (("gelo", "stun", .06), ("provocar", "radius", .6), ("casca", "guard", .03)),
    "brado": (("provocar", "reach", 1.5), ("casca", "guard", .02)),
    "carapaca": (("guarda_arcana", "cap", .02), ("espinhos", "k", .1)),
}


def menu(build: str) -> tuple:
    return MENU.get(build, ())


def candidate(key: str, replaces: str | None = None) -> None:
    """Põe uma candidata (`CANDIDATES`) no cardápio da build dela, só neste processo (a régua): no lugar de `replaces`, ou como
    mais uma opção."""
    spec = CANDIDATES[key]
    SKILLS[key] = dict(spec)
    FEED[key] = CANDIDATE_FEED.get(key, ())
    MENU[spec["build"]] = tuple(k for k in MENU[spec["build"]] if k not in (replaces, key)) + (key,)


def chosen(state: dict, lean: str | None) -> str | None:
    """A habilidade que ele leva: a escolhida, se é do cardápio da build dele e o galho tem `NEED` pontos; sem escolha, a
    primeira do cardápio. Os pontos do galho são os da árvore na página (`pettalents.branch_spent`: os graus, os nós de
    atributo e as pedras), a mesma conta das pedras (o contrato da garra, G7)."""
    from . import pettalents
    if not ON or lean not in MENU:
        return None
    if pettalents.branch_spent(state, lean) < NEED:
        return None
    key = state.get("ability")  # a escolha de quem joga (`pet.act("habilidade")`); o `skill` do estado é o treino
    return key if key in MENU[lean] else MENU[lean][0]


# --- o contrato da garra (o checklist dos talentos v2, G1 a G8: docs/bichinho-talentos-v2-checklist.md) ----------------------
# A regra de cada habilidade com a garra mora aqui; o campo de luta (`petarena.brawl`) só pergunta. Nada daqui vale para quem não
# tem habilidade: o jogo de hoje não muda.
HOLD = ("furia", "avatar")  # os modos em que o poder não sai (a Fúria troca a garra por golpes; o Avatar, por estouros)


def saving(f: dict, t: float) -> bool:
    """Ele junta a garra para o Meteoro: escolheu o "especial" e a recarga está pronta. Enquanto junta, o poder espera e ele não
    solta junto com o amigo (a garra guardada não some num combo, G6)."""
    sk = f.get("skill")
    return bool(sk) and sk["key"] == "meteoro" and f.get("stance") == "especial" and t >= f.get("sk_ready", 0.0)


def holds_power(f: dict, t: float) -> bool:
    """O poder espera: no modo que segura o poder (a Fúria, o Avatar) ou juntando para o Meteoro."""
    if not f.get("skill"):
        return False
    return (f.get("sk_mode") in HOLD and t < f.get("sk_until", 0.0)) or saving(f, t)


# o contra de cada build pelo lugar (o dono, 16/12/2026: "a forma de balancear é alterando o lugar e não o talento"): a mistura das
# levas de cada lugar puxa para os monstrinhos que já são de lá (`petdefense.WAVES`, o peso de cada tipo). Peça "lugar" da v2 (o
# jogo não liga); a régua compara com `V2["lugar"] = 0`
PLACE_MIX = {
    "dunas": {"escaravelho": 4, "mumia": 1},  # a casca grossa que guarda os vizinhos: o contra do golpe
    "abismo": {"devorador": 4, "sombraviva": 1},  # a vida enorme que se cura: o contra do tanque
    "cidadela": {"harpia": 4, "nuvenzinha": 1},  # os que voam rápido e espalhados: o estouro em área pega menos (o arcano)
}


def place_mix(place: str) -> dict | None:
    """A mistura das levas do lugar na v2 (`PLACE_MIX`), ou None (a de hoje)."""
    if "lugar" not in LIVE or not petpower.V2.get("lugar", 1.0):
        return None
    return PLACE_MIX.get(place)


GARRA_TOP = 2  # o modelo da garra da v2 (o dono, 16/12/2026, a opção 1): todos guardam até tantos poderes


def garra_model() -> float:
    """O modelo da garra: 1, a v2 (o poder sai pela garra, sem esperar o golpe; o Lançador acelera a garra; o que passa de um poder
    por golpe enche a garra; o teto de `GARRA_TOP` poderes para todos); 0, o de hoje. Liga com a peça "garra" da v2; a régua
    compara com `V2["garra"]` (0, 1 ou 2, a variante do teto de um poder)."""
    return petpower.V2.get("garra", 1.0 if "garra" in LIVE else 0.0)


# o protegido (o P2 dos talentos v2): a habilidade segue a regra de sempre, a do golpe e a do poder. O protegido não sente quem tem
# o elemento dele (`petdefense.shielded`): o que é golpe não o fere, o que é estouro pega os vizinhos dele, e o combo com um amigo
# passa. Nada novo a decorar: a frase de cada uma vai para a leva protegida do bestiário (a página e a API, `petdefense.bestiary`)
IMMUNE = {
    "furia": "A Fúria não fere esse protegido: troque de alvo (a fúria acaba).",
    "tiro": "O Tiro certeiro não fere esse protegido.",
    "cambalhota": "A Cambalhota salta dele como de qualquer um.",
    "leque": "O Leque vai primeiro nos outros; nesse protegido, nada.",
    "meteoro": "O Meteoro pega quem está em volta desse protegido; nele, nada.",
    "avatar": "O estouro do Avatar pega quem está em volta desse protegido; nele, nada.",
    "investida": "A Investida não fere nem atordoa esse protegido; os outros em volta, sim.",
    "brado": "O Brado não chama esse protegido.",
    "carapaca": "A Carapaça não devolve nada a esse protegido.",
}


def immune_text(state: dict, lean: str | None) -> str | None:
    """O que a habilidade dele faz no protegido que não o sente (a frase do `IMMUNE`), ou None (sem a v2 ou sem habilidade)."""
    key = chosen(state, lean)
    return IMMUNE[key] if key else None


# a sobra da garra (o I12, o dono aprovou em 16/12/2026: "a garra que passa do teto vira estouro ou um Meteoro maior, em vez de se
# perder"). O que passa do teto de dois poderes fica guardado, até `SURPLUS_TOP` poderes. No jogo (`surplus_mode` 2, o dono em
# 21/12/2026) só o Meteoro a gasta, num meteoro maior; a régua mede o 1 (todo estouro leva) e o 0 (se perde) com `V2["sobra"]`
SURPLUS_TOP = 1.0


def overflow(f: dict, top: float, every: int, key: str = "charge") -> float:
    """A garra acima de `top` vira sobra (`f["surplus"]`, em poderes, até `SURPLUS_TOP`): devolve o que se perdeu, em poderes. A
    garra fica no teto. `key` é onde o campo de luta guarda a garra (a arena, `charge`; a defesa e os chefões, `hits`)."""
    if f[key] <= top:
        return 0.0
    extra = (f[key] - top) / every
    f[key] = top
    mode = surplus_mode()
    if not mode or mode == 2 and (f.get("skill") or {}).get("key") != "meteoro":
        return extra
    keep = min(extra, max(0.0, petpower.V2.get("sobra_top", SURPLUS_TOP) - f.get("surplus", 0.0)))  # a régua mede outros tetos
    f["surplus"] = f.get("surplus", 0.0) + keep
    return extra - keep


def surplus_mode() -> float:
    """O jeito da sobra (`V2["sobra"]`): 0, a garra acima do teto se perde; 1, vira o próximo estouro de qualquer um; 2, só o
    Meteoro a guarda (o Meteoro maior)."""
    # o padrão é o 2 (o dono, 21/12/2026: "vamos tentar com a ideia do só o meteoro guarda"). Medido no triângulo (220 e 400, 1.323
    # pares): igual ao 0 até a casa decimal (62,8% no golpe > arcano do 400), porque com a garra da v2 o poder comum gasta a garra
    # antes do teto; o 1 (todo estouro) derrubava o mesmo número para 50,1% e fazia o arcano soberano
    return petpower.V2.get("sobra", 2.0 if "garra" in LIVE else 0.0)


def take_surplus(f: dict, burst: bool = False) -> float:
    """A sobra guardada sai no estouro que sai agora (em poderes, somada ao tamanho dele) e zera. `burst`: o poder comum e o
    estouro do Avatar, que só a levam no jeito 1."""
    if burst and surplus_mode() != 1:
        return 0.0
    extra = f.get("surplus", 0.0)
    if extra:
        f["surplus"] = 0.0
        f["surplus_out"] = f.get("surplus_out", 0.0) + extra  # a régua mede quanto da sobra virou estouro
    return extra


def ceiling(f: dict, every: int) -> float:
    """O máximo de garra: o preço do poder (no modelo da v2, `GARRA_TOP` poderes), ou o da habilidade que guarda mais (o Meteoro
    guarda dois poderes)."""
    sk = f.get("skill")
    base = every * GARRA_TOP if garra_model() == 1 else every
    return max(base, sk["garra"]) if sk else base


def capped(f: dict, t: float, every: int) -> float:
    """A garra depois de um golpe: enquanto o poder espera, ela não passa do máximo (sem isso, os seis segundos do Avatar
    guardavam poderes que saíam um atrás do outro no fim, G3). Quem não tem habilidade fica como hoje."""
    return min(ceiling(f, every), f["charge"]) if holds_power(f, t) else f["charge"]


def joins_combo(f: dict, t: float) -> bool:
    """Pode soltar junto com o amigo (o combo zera a garra de quem entra): não no modo que segura o poder nem juntando para o
    Meteoro (G6)."""
    return not holds_power(f, t)


def sheet(state: dict, lean: str | None, every: int) -> dict | None:
    """Os números da habilidade na ficha (o lutador): os do catálogo com os graus dos talentos que a alimentam, e a garra
    dela em pontos."""
    key = chosen(state, lean)
    if not key:
        return None
    spec = dict(SKILLS[key])
    ranks = Counter(state.get("talents") or [])
    for talent, field, per in FEED.get(key, ()):
        spec[field] = spec[field] + per * min(5, ranks[talent])
    if "hits" in spec:
        spec["hits"] = max(2, round(spec["hits"]))
    if "targets" in spec:
        spec["targets"] = int(spec["targets"])
    spec.update(key=key, garra=max(0, round(spec["cost"] * every)) if spec["cost"] else 0)
    for drop in ("text", "ref", "label", "build"):
        spec.pop(drop, None)
    return spec


# --- a árvore v2 -------------------------------------------------------------------------------------------------------------
STONE_COST = 4  # cada pedra-chave custa tantos pontos (o galho puro fecha nos 80 com as duas)
FAIXAS = {  # a faixa pessoal: o grau I (os graus seguem `pettalents.WEIGHTS`)
    "impeto": {"haste": 1.2, "dmg": .92, "every": 1},  # a pressa fora da potência; o golpe menor (o veloz sente a casca)
    "aguia": {"far": 1.15, "reach_band": 2.0},  # o longe fora da potência e a faixa do alcance mais larga para quem investe
    "certeiro": {"crit": .05, "crit_band": .05},  # a faixa do crítico: o grau V leva o 1 por 1 de 50% a 61%
    "ponta_lanca": {"pierce": .22},  # a fresta do crítico, menor: com a faixa pessoal, o golpe crita mais (era 0,2636)
}
# a Vastidão soma alvos de verdade (o dono, 16/12/2026): além do raio, o poder pega mais `spread` inimigos perto do alvo (a parte
# inteira sempre, a fração na sorte), cada um com `SPREAD_K` do estouro. `SPREAD_ON` liga na v2 (a régua troca com
# `V2["vastidao_alvo"]`)
WIDE = {"vastidao": {"radius": 1.3, "spread": .45}}  # o grau V soma 0,99: um alvo a mais
SPREAD_K, SPREAD_ON = .5, 1.0  # ligada na v2: no 400, 2,00 alvos por poder no grupo (eram 1,59)
FUSED = {
    "duplo": {"double": .1, "hunt_streak": .025},  # o Ritmo de Caça entra no Duplo
    "sangria": {"bleed": .25, "bleed_cashout": .1},  # o Talho Rápido entra na Sangria
    "canalizar": {"splash": 1.75, "dmg": .8},  # o Brilho entra no Canalizar (o efeito dos dois num talento só)
    "gelo": {"chill": .2, "slow": 1.4},  # a Pele de pedra entra na Pele gelada
    "vigor": {"hp": 1.1, "regen": .002, "recover_control": .07},  # a Retomada entra no Vigor
}
RETIRED = ("ritmo_caca", "talho_rapido", "brilho", "pedra", "retomada", "alento_arcano", "aparo")
W1 = .7  # `pettalents.WEIGHTS[1]`: o grau I rende tanto (a pedra tem um grau só e vale inteira)
STONES = {  # a primeira pede 20 pontos no galho; a segunda, 40. O efeito inteiro (o grau I rende `WEIGHTS[1]`)
    "atirador": {"build": "golpe", "need": 20, "label": "Atirador", "mod": {"atirador": 1.0},
                 "text": "Escolhe o alvo: vai no mais frágil ao alcance (a vida, a guarda e os espinhos) e não cai na Provocação."},
    "execucao": {"build": "golpe", "need": 40, "label": "Execução", "mod": {"critdmg": .6 / W1, "hp": .9 ** (1 / W1)}},
    "lancador": {"build": "arcano", "need": 20, "label": "Lançador", "mod": {"caster": .5 / W1}},
    "sobrecarga": {"build": "arcano", "need": 40, "label": "Sobrecarga", "mod": {"spell_crit": .5 / W1, "hp": .9 ** (1 / W1)}},
    "bastiao": {"build": "tanque", "need": 20, "label": "Bastião", "mod": {"def_dmg": .4 / W1, "haste": .85 ** (1 / W1)}},
    "muralha": {"build": "tanque", "need": 40, "label": "Muralha", "mod": {"reflect": .03 / W1, "haste": .9 ** (1 / W1)}},
}
ORDER = {  # a ordem da régua: o galho, as pedras quando o galho deixa (`need`), e, no tanque, o que sobra nas magias
    # o golpe leva a Ponta da Lança (o contra da guarda) antes do Ímpeto e do Certeiro: sem ela, no 200 o tanque o vencia em 97%; com
    # ela, 79%, sem perder nada contra o arcano (a rodada 3, o item A2)
    "golpe": ("firme", "letal", "ponta_lanca", "impeto", "certeiro", "aguia", "duplo", "sangria", "atirador", "execucao"),
    "arcano": ("canalizar", "eco_arcano", "foco", "fresta_arcana", "vastidao", "elemento", "selo_arcano", "transbordo", "lancador", "sobrecarga"),
    # o tanque leva as magias com o que sobra (o híbrido do dono); com a trava do grau III, cada uma para no II e os pontos que sobram
    # vão para a próxima
    "tanque": ("casca", "vigor", "espinhos", "provocar", "gelo", "guarda_arcana", "bastiao", "muralha", "canalizar", "foco",
               "eco_arcano", "fresta_arcana", "vastidao"),
}
# o V5 da revisão 2 (avaliar): os talentos de identidade sem a potência reduzida da arena. O número que define a build (o golpe
# do Firme, o poder do Canalizar, a vida do Vigor) passa para o campo que multiplica inteiro (`dmg_id`...); o resto do talento
# fica como está. Só a régua liga (`enable(("identidade",))`), fora das peças da v2
IDENTITY = {"firme": ("dmg", "dmg_id"), "canalizar": ("splash", "splash_id"), "vigor": ("hp", "hp_id")}
# a Provocação que chama até o Atirador (o dono, 16/12/2026): a partir deste tanto de `taunt` (o Provocar no grau V soma 1,0). None:
# o Atirador nunca cai na Provocação. Medido no 400 (o ciclo, dois de cada build): o tanque atrai 64% dos golpes (era 42%)
TAUNT_SHOOTER: float | None = 1.0
# e só quando o tanque está a até tanto do alcance do Atirador (a Provocação de sempre chama até 1,5). Com 1,5, o tanque atraía 64%
# mas o arcano mandava no último em pé (o golpe preso no tanque: o placar dele 0,84, o arcano da maré com o Leque 2,97 [2,37–3,57]);
# com 0,6, o tanque atrai 49%, o placar do golpe fica em 0,92 e nenhuma célula passa do dobro com o intervalo inteiro
TAUNT_SHOOTER_REACH = .6
# a trava do grau III (a proposta, §5.1; o dono aprovou no pacote da árvore e pediu em 16/12/2026): o grau III em diante de um
# talento de outro galho pede `LOCK_NEED` pontos no galho dele. Sem ela, o Vigor V era o melhor talento de qualquer build (a
# ablação da rodada 3): o híbrido leva os graus I e II de fora, e o III só se investir no galho de verdade
LOCK_RANK, LOCK_NEED = 3, 20
PIECES = ("faixas", "fusoes", "pedras", "habilidades", "trava", "garra", "lugar")
LIVE: set[str] = set()


_BEFORE: dict = {}  # o jogo de antes da v2 (os talentos, a rede e as regras do protótipo), guardado no primeiro `enable`
_BRAIN = ("SENSES", "POPS", "SIZE", "START", "N", "WIRING", "PLASTIC", "LABELS", "LATE")


def enable(pieces=PIECES) -> None:
    """Liga a árvore v2 e as habilidades neste processo (o jogo publicado liga ao importar, `PUBLISHED`; as réguas escolhem as
    peças)."""
    global ON
    if not LIVE and not ON:
        import copy
        from . import petbrain
        _BEFORE.update(talents=copy.deepcopy(petpower.TALENTS), v2=dict(petpower.V2),
                       brain={k: copy.copy(getattr(petbrain, k)) for k in _BRAIN})
    LIVE.update(pieces)
    T = petpower.TALENTS
    if "faixas" in pieces:
        for key, mod in FAIXAS.items():
            T[key]["mod"] = dict(mod)
    if "fusoes" in pieces:
        for key, mod in {**FUSED, **WIDE}.items():
            T[key]["mod"] = dict(mod)
    if "pedras" in pieces:
        for key, spec in STONES.items():
            T[key] = {"tier": "pedra", "build": spec["build"], "need": spec["need"], "cost": STONE_COST, "label": spec["label"], "text": spec.get("text", ""),
                      "trait": "valente", "mod": dict(spec["mod"]), "mark": "estrela", "tree_only": True}
    if "identidade" in pieces:
        for key, (field, whole) in IDENTITY.items():
            mod = dict(T[key]["mod"])
            if field in mod:
                mod[whole] = mod.pop(field)
            T[key]["mod"] = mod
    if "habilidades" in pieces:
        ON = True
        _sense()


def disable() -> None:
    """Volta ao jogo de antes da v2 neste processo: os talentos, a rede e as regras do protótipo como eram antes do primeiro
    `enable`. As árvores que já converteram voltam à 5 na leitura (`pettalents._from_v2`)."""
    global ON
    import copy
    from . import petbrain
    if _BEFORE:
        petpower.TALENTS.clear()
        petpower.TALENTS.update(copy.deepcopy(_BEFORE["talents"]))
        petpower.V2.clear()
        petpower.V2.update(_BEFORE["v2"])
        for k, v in _BEFORE["brain"].items():
            setattr(petbrain, k, copy.copy(v))
        petbrain._weights.cache_clear()
        petbrain._layout.cache_clear()
        _BEFORE.clear()
    ON = False
    LIVE.clear()


def _sense() -> None:
    """A ocasião: uma população a mais nos sentidos, no fim (as ligações de cada bichinho sorteiam na mesma ordem), ligada ao
    "especial" e contra o "ataca". Aprende com o elogio e a bronca, como as outras da luta."""
    from . import petbrain as b
    if "ocasiao" in b.SENSES:
        return
    b.SENSES = b.SENSES + ("ocasiao",)
    b.POPS = b.SENSES + b.MOODS + b.EXPRESS + b.DECIDE + b.FIGHT
    b.SIZE["ocasiao"] = 8
    b.START = {p: sum(b.SIZE[q] for q in b.POPS[:i]) for i, p in enumerate(b.POPS)}
    b.N = sum(b.SIZE.values())
    b.WIRING[("ocasiao", "especial")] = 1.2
    b.WIRING[("ocasiao", "ataca")] = -.3
    b.PLASTIC = tuple(k for k in b.WIRING if k[1] in b.DECIDE + b.FIGHT)
    b.LABELS["ocasiao"] = "Ocasião"
    b.LATE = b.LATE + ("ocasiao",)
    b._weights.cache_clear()
    b._layout.cache_clear()


def rank_lock(state: dict, key: str, rank: int, own: str | None) -> str | None:
    """Por que o grau `rank` de `key` ainda não pode (a trava do grau III), ou None. `own` é o galho do bichinho (o `lean`); o
    talento do próprio galho não trava. Desligada (fora de `LIVE`), nada muda."""
    from . import pettalents
    spec = petpower.TALENTS.get(key) or {}
    if "trava" not in LIVE or rank < LOCK_RANK or spec.get("build") in (None, own):
        return None
    have = pettalents.branch_spent(state, spec["build"])
    if have >= LOCK_NEED:
        return None
    return (f"O grau III de um talento de outro galho pede {LOCK_NEED} pontos no galho dele "
            f"({have} de {LOCK_NEED} no galho {spec['build']}).")


def tree_kit(build: str, level: int, element: str, skip: tuple = (), order: tuple | None = None) -> dict:
    """O kit da régua pela árvore v2: o galho na ordem de `ORDER` (ou de `order`; nove pontos por talento; a pedra assim que o
    galho tem o `need` dela, a `STONE_COST` pontos) e as escolhas únicas de hoje."""
    import arena_balance as AB  # a régua (scripts/) está no caminho de quem chama
    from . import pettalents
    points, talents, gates, in_branch = pettalents.earned(level), [], {}, 0
    spent: Counter = Counter()  # os pontos em cada galho (a trava do grau III olha o galho do talento)
    skip = tuple(skip) + tuple(petpower.V2.get("tira", ()))
    order = ORDER[build] if order is None else order
    stones = [k for k in order if k in petpower.TALENTS and petpower.TALENTS[k].get("tier") == "pedra" and k not in skip]
    for key in order:
        if key == "elemento":
            key = AB.ELEMENT_TALENT.get(element)
        if not key or key in skip or key not in petpower.TALENTS:
            continue
        spec = petpower.TALENTS[key]
        if spec.get("element", element) != element or spec.get("tier") == "pedra":
            continue
        for step in AB.TREE_STEPS:
            if not points:
                break
            if step == "grau":
                if "trava" in LIVE and spec["build"] != build and talents.count(key) + 1 >= LOCK_RANK and spent[spec["build"]] < LOCK_NEED:
                    break  # a trava do grau III: o talento de fora para no II (e no nó que vem antes do III)
                talents.append(key)
            else:
                gates.setdefault(key, {})[step] = AB.TREE_ATTR[spec["build"]]
            points -= 1
            spent[spec["build"]] += 1
            in_branch += spec["build"] == build
            while stones and in_branch >= petpower.TALENTS[stones[0]]["need"] and points >= STONE_COST:
                talents.append(stones.pop(0))
                points -= STONE_COST
                in_branch += STONE_COST
    variants = {key: next(iter(options)) for key, options in pettalents.VARIANTS.items() if talents.count(key) == 5}
    return {"talents": tuple(talents), "talent_tree": pettalents.new_tree() | {"gates": gates, "variants": variants},
            "paths": AB.BUILD_KITS[build]["paths"], "element": element}


if PUBLISHED:
    enable()
