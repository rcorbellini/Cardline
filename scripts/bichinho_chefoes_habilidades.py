"""Quem cada poder de cada chefão prejudica, e se ele está no alvo (08/12/2026, o pedido do dono: "precisa ser algo alinhado
às suas habilidades [...] o número é válido e deve existir, mas precisa ser alinhado com o poder de cada um").

Para cada chefão, na luta solta (`petreunion.fight`), as três builds (tanque, golpe e arcano, cada uma com um elemento neutro
ao chefão) lutam com tudo ligado e, depois, com uma peça desligada por vez. Desde 21/12/2026 (a v2 dos talentos, o dono:
"refazer a régua, mas precisa cobrir o nível 400 também"), as builds são o bichinho da árvore de talentos de verdade nos níveis
60, 120 e 400 (`LEVELS`, `pets_for` com o nível: `petskills.tree_kit`, os itens da faixa da régua da arena, e o tanque com a
Provocação logo depois da Casca, `TANK_ORDER`). Sem nível (`--niveis antes`), o kit de seis talentos do nível 60 de antes da
v2 (`BUILD_KITS`), que os testes de cada mecanismo seguem usando. As peças:

- `lore`: o golpe da lore (`SKILLS`: a tinta, o sopro, o pisão…);
- `momento`: o momento (`petdefense.MOMENTS`);
- `ajuste`: o que só ele tem (`petdefense.BOSS_TUNE`, `QUICK`);
- `defesa`: a defesa e a guarda (`DEFENSE`);
- `golpe`: o golpe de sempre do papel (`KITS[...]["atk"]`);
- `papel`: o que o papel faz além de bater (o Escudo chama, o Curandeiro cura, o Golpe arranca).

Os três contextos:

- `evento`: o chefão de evento sozinho (o covil e a Rainha lutam a mesma luta, em outra escala), fase 1, sem a semana; cada
  build luta sozinha, o trio e o par sem o tanque;
- `reuniao`: ele como irmão da Reunião, com os outros dois de pé (um de cada papel), e uma sala de seis batendo nele (dois de
  cada build; o segundo golpe com o elemento que vence o dele): o dano de cada build é a média dos dois, as quedas são por
  bichinho, e "sem o tanque" é a sala sem os dois tanques;
- `furia`: o mesmo, com os dois irmãos caídos (a fúria de dois).

As medidas de cada contexto (as chaves que os alvos usam, `scripts/bichinho_chefoes_alvos.py`):

- `razao`: o dano do golpe sozinho ÷ o do arcano sozinho (acima de 1, o golpe vale mais);
- `dano`: o dano do trio no chefão numa rodada (a dificuldade: a vida não muda, então o dano é o tempo de queda);
- `quedas`: as quedas por hora do golpe e do arcano no trio (com o tanque); `sem_tanque`: as mesmas sem o tanque (o par);
  `quedas_tanque`: as do tanque no trio;
- `elemento`: o quanto o golpe com o elemento que vence o dele tira a mais que o golpe de elemento neutro, em % (cada um
  dividido pelo dano por segundo da ficha dele, porque o elemento muda as forças; a roda sozinha dá uns +8%);
- `combo`: a parte do dano do trio que sai dos combos, em %;
- só na Reunião e na fúria, da reprise da sala (`watch`, 10/12/2026: os alvos de fúria medem o mecanismo, sem o ruído das
  quedas): `escuro`, a parte da luta em que ele está no escuro e não está comendo, em %; `crias`, a parte dos golpes dos dois
  bichinhos de golpe que acertou uma cria em vez dele, em %;
- por peça P: `ga:P` (o dano que o golpe perde com ela ligada menos o que o arcano perde, em pontos: positivo é contra o
  golpe), `perde:P:<build>` (o dano perdido, em %), `quedas:P` e `sem_tanque:P` (as quedas a mais por hora com ela ligada),
  `elemento:P` e `combo:P` (o quanto ela muda o `elemento` e o `combo`, em pontos), `dano:P` (o dano do trio que ela tira,
  em %).

    uv run python scripts/bichinho_chefoes_habilidades.py                       # os doze, os três contextos
    uv run python scripts/bichinho_chefoes_habilidades.py --so praia --ctx evento
    uv run python scripts/bichinho_chefoes_habilidades.py --conferir             # cada chefão contra o alvo dele, nos três níveis
    uv run python scripts/bichinho_chefoes_habilidades.py --conferir --so praia  # um só
    uv run python scripts/bichinho_chefoes_habilidades.py --conferir --niveis 400 --sementes 16

A conferência roda cada chefão em cada nível num processo (`--procs`). A linha leva o sinal: ✓ passa, ≈ a exceção da Fúria do
golpe ou outra que o dono aceitou (`aceito`), ○ um ponto aberto da ficha (os dois com o porquê, `Excecao` nos alvos), ✗ não passa. A terça, a
manhã e a semana são de bichinhos de verdade e a cabeça da Rainha se confere no 400: entram uma vez, no 400.

O relatório mede tudo com `--sementes`. A conferência mede só as peças e as lutas que os alvos pedem, e a Reunião e a fúria com
`ROOM_SEEDS` vezes as sementes (a sala de seis tem o ruído das quedas): por isso o número de um alvo da Reunião na conferência
pode sair diferente do relatório.
"""

from __future__ import annotations

import argparse
import collections
import contextlib
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cardline import pet  # noqa: E402  (o pet primeiro: a ordem dos imports do jogo)
from cardline import petdefense as D  # noqa: E402
from cardline import petpower  # noqa: E402
from cardline import petreunion as R  # noqa: E402
from scripts.arena_balance import BUILD_KITS, NOW, make  # noqa: E402

TRAINING = {"tanque": "tanque", "golpe": "forte", "arcano": "sabio"}  # o treino de cada build (`arena_balance.make`)
BUILDS = ("tanque", "golpe", "arcano")


def neutral(el: str | None, k: int = 0) -> str:
    """Um elemento que nem vence nem perde para o do chefão (o `k`-ésimo deles, para o trio ter elementos diferentes). Até
    14/12/2026 morava no `bichinho_chefao_golpe.py`, que saiu com o cerco."""
    ok = [e for e in pet.WHEEL if e != el and pet.edge(e, el) == 0 and pet.edge(el, e) == 0] if el in pet.WHEEL else list(pet.WHEEL)
    return ok[k % len(ok)]


PARTS = ("lore", "momento", "ajuste", "defesa", "golpe", "papel")
# na terça, também a mordida sozinha (quem tem `bite` no golpe da lore): separa o que ele segura derrubando do que segura sumindo
TERCA_PARTS = PARTS + ("mordida", "roubo")
CTXS = ("evento", "reuniao", "furia")  # e `terca` (a Reunião de verdade), `manha` (o evento de verdade da Sombra), `semana`
# (as salas de verdade dos eventos e a vida de cada chefão) e `rainha` (a cabeça nova): só com --ctx ou nos alvos
HOUR = 3600.0 / D.LEVEL_TIME  # rodadas por hora
GOLPE, ARCANO, BEATER = 1, 2, 3  # os índices na sala da régua (o 3 é o golpe com o elemento que vence o chefão)
# a conferência mede a sala de seis (a Reunião e a fúria) com tantas vezes as sementes (10/12/2026). Na sala, as quedas fazem
# o ruído: com 8 sementes, a diferença fúria − Reunião do `ga` variava ±10 pontos (0,5% na vida de um bichinho só a mexia em 8
# pontos), e os alvos de fúria, que comparam as duas, passavam ou não pela sorte da amostra. Com 16 vezes, ±3. A conferência
# só roda as lutas e as peças que os alvos pedem (`RUNS`), então custa quase o mesmo que antes
ROOM_SEEDS = 16
# as lutas que cada medida pede (`take`): o dano de cada build sozinha (`solo`), o trio (o dano e as quedas), o par sem o tanque
# (`bare`) e o trio sem os combos (`combo`). Na sala de seis, o `solo` e o trio saem da mesma luta, e com `rec` ela grava a
# reprise (o escuro e as crias, `watch`)
RUNS = {"razao": {"solo"}, "razao_n": {"solo"}, "elemento": {"solo"}, "ga": {"solo"}, "perde": {"solo"}, "dano": {"trio"}, "quedas": {"trio"},
        "quedas_tanque": {"trio"}, "sem_tanque": {"bare"}, "combo": {"trio", "combo"}, "escuro": {"rec"}, "crias": {"rec"}}
EVERY_RUN = frozenset({"solo", "trio", "bare", "combo"})
SKIP = float("nan")  # a luta que a conferência não rodou (o mesmo objeto sempre: duas medidas sem ela saem iguais)


@contextlib.contextmanager
def without(part: str, place: str):
    """Desliga uma peça do chefão de `place` enquanto dura o bloco (e devolve tudo como estava)."""
    spec = D.BOSSES[place]
    key, role = spec["key"], R.ROLE_OF[place]
    saved = []

    def put(obj, name, value):
        if isinstance(obj, dict):
            saved.append((obj, name, obj.get(name, KeyError)))
            if value is KeyError:
                obj.pop(name, None)
            else:
                obj[name] = value
        else:
            saved.append((obj, name, getattr(obj, name)))
            setattr(obj, name, value)

    if part == "lore":
        skill = R.LORE_SKILL.get(key, spec["skill"])  # o golpe da lore da luta solta
        put(R.SKILLS, skill, dict(R.SKILLS[skill], every=1e9))
    elif part == "mordida":  # só a mordida do golpe da lore (o Devorador), com o roubo de vida dela: o escuro fica
        skill = R.LORE_SKILL.get(key, spec["skill"])
        put(R.SKILLS, skill, dict(R.SKILLS[skill], bite=0.0))
    elif part == "roubo":  # só o roubo de vida da mordida: ela continua derrubando
        skill = R.LORE_SKILL.get(key, spec["skill"])
        put(R.SKILLS, skill, dict(R.SKILLS[skill], drain=0.0))
    elif part == "momento":
        put(D.MOMENTS, key, KeyError)
    elif part == "ajuste":
        put(D.BOSS_TUNE, key, KeyError)
        put(R.QUICK, key, KeyError)
    elif part == "defesa":
        put(R.DEFENSE, key, (0.0, 0.0))
    elif part == "golpe":
        put(R.KITS, role, dict(R.KITS[role], atk=(1e9,) + tuple(R.KITS[role]["atk"][1:])))
    elif part == "papel":
        put(R, {"escudo": "TAUNT_EVERY", "cura": "HEAL_EVERY", "golpe": "DASH"}[role],
            {"escudo": 1e9, "cura": 1e9, "golpe": (1e9, R.DASH[1])}[role])
    elif part == "combos":  # os combos dos bichinhos (para a medida do combo, não é peça do chefão)
        put(petpower, "COMBO_CHANCE", 0.0)
    try:
        yield
    finally:
        for obj, name, value in reversed(saved):
            if isinstance(obj, dict):
                if value is KeyError:
                    obj.pop(name, None)
                else:
                    obj[name] = value
            else:
                setattr(obj, name, value)


def beater(el: str | None) -> str | None:
    """O elemento que vence o do chefão (o primeiro da roda); nenhum na Gosmatriz."""
    return next((e for e in pet.WHEEL if pet.edge(e, el) > 0), None) if el in pet.WHEEL else None


# os níveis da régua dos alvos (21/12/2026, o dono: "refazer a régua, mas precisa cobrir o nível 400 também, que é onde estamos
# medindo o nível na arena"): o bichinho da árvore de talentos de verdade de cada nível (`petskills.tree_kit` com a v2;
# `arena_balance.tree_kit` sem ela), com os itens da faixa da régua da arena (`TREE_LEVELS`)
LEVELS = (60, 120, 400)
# o tanque da régua provoca desde o 60: a ordem da árvore da régua da arena (`petskills.ORDER`) só leva a Provocação no 400, e o
# jeito de vários chefões é "a favor de quem provoca" (o fogo triplo do Dragão em quem não provoca, a língua do Sapo-rei que
# engole quem se oferece, a resposta do tanque no momento e na cabeça da Rainha). Sem ninguém que provoque na sala, a régua não
# mede esse jeito. A Provocação entra logo depois da Casca (no 60, a Casca V e a Provocação II); o resto, na ordem de sempre
TANK_ORDER = ("casca", "provocar", "vigor", "espinhos", "gelo", "guarda_arcana", "bastiao", "muralha", "canalizar", "foco",
              "eco_arcano", "fresta_arcana", "vastidao")


def kit_at(build: str, level: int | None, element: str) -> tuple[dict, int, tuple]:
    """O kit, o nível e os itens do bichinho da régua: com `level`, a árvore de verdade daquele nível e os itens da faixa; sem
    ele, o kit de seis talentos do nível 60 (`BUILD_KITS`, a régua de antes da v2: fica para os testes de cada mecanismo)."""
    if level is None:
        return dict(BUILD_KITS[build]), 60, (30, "epico")
    from cardline import petskills, pettalents
    from scripts import arena_balance as AB
    if str(Path(__file__).resolve().parent) not in sys.path:  # o `petskills.tree_kit` importa a régua da arena pelo nome
        sys.path.append(str(Path(__file__).resolve().parent))
    gear = dict(AB.TREE_LEVELS)[level]
    if pettalents.v2():
        kit = petskills.tree_kit(build, level, element, order=TANK_ORDER if build == "tanque" else None)
    else:
        kit = AB.tree_kit(build, level, first="provocar" if build == "tanque" else None, element=element) | {"element": element}
    return {k: v for k, v in kit.items() if k != "element"}, level, gear


def pets_for(place: str, level: int | None = None) -> list[dict]:
    """A sala da régua: o tanque, o golpe e o arcano de elemento neutro e, se houver, o golpe com o elemento que vence. Com
    `level` (um de `LEVELS`), o bichinho da árvore de verdade daquele nível; sem ele, o kit de antes da v2 (`kit_at`)."""
    el = D.BOSSES[place].get("element")
    out = []
    for n, b in enumerate(BUILDS):
        kit, lv, gear = kit_at(b, level, neutral(el, n))
        row, st, items = make(11 + n, element=neutral(el, n), level=lv, build=TRAINING[b], gear=gear, **kit)
        out.append(R.brawler(row, st, items, NOW, place) | {"awake": True, "auto_k": 0})
    win = beater(el)
    if win:
        kit, lv, gear = kit_at("golpe", level, win)
        row, st, items = make(12, element=win, level=lv, build=TRAINING["golpe"], gear=gear, **kit)
        out.append(R.brawler(row, st, items, NOW, place) | {"awake": True, "auto_k": 0})
    # o dano por segundo de cada um na ficha (o elemento muda as forças: a medida do elemento divide por ele)
    POWER[place] = [p["rate"] * (p["dmg"] * (1 + p["crit"] * (1 + p["critdmg"])) + p["splash"] / p["every"]) for p in out]
    return out


POWER: dict[str, list[float]] = {}


def brothers(place: str, ctx: str) -> tuple[list[dict], int]:
    """Os irmãos da luta e o índice de quem a régua mede: ele sozinho no evento; na Reunião, ele e um de cada outro papel
    (o primeiro do vale de cada um), de pé (`reuniao`) ou caídos (`furia`)."""
    def bro(p: str, k: int, alive: bool) -> dict:
        s = D.BOSSES[p]
        return {"k": k, "place": p, "key": s["key"], "label": s["label"], "element": s.get("element"), "role": R.ROLE_OF[p],
                "hp": R.HP if alive else 0.0, "hp_max": R.HP, "alive": alive}

    if ctx == "evento":
        return [bro(place, 0, True)], 0
    mine = R.ROLE_OF[place]
    out = []
    for k, role in enumerate(R.ORDER):
        p = place if role == mine else next(x for x, r in R.ROLE_OF.items() if r == role)
        out.append(bro(p, k, p == place or ctx == "reuniao"))
    return out, R.ORDER.index(mine)


def run(place: str, ctx: str, pets: list[dict], room: tuple[int, ...], seeds: int,
        seen: dict | None = None) -> tuple[list[float], list[float]]:
    """O dano no chefão medido (menos a cura dele) e as quedas de cada bichinho da sala, na média das sementes. Com `seen`, a
    luta grava a reprise (o que não muda o sorteio) e `seen` recebe o que se mede nela (`watch`)."""
    bros, me = brothers(place, ctx)
    event = R.solo_event(place, {"keys": []}, 1, False) if ctx == "evento" else None
    dealt, falls = [[] for _ in room], [[] for _ in room]
    for s in range(seeds):
        sala = [pets[i] for i in room]
        res = R.fight(sala, [me] * len(sala), [False] * len(sala), bros, f"habilidades:{ctx}:{place}:{room}:{s}", 1.0, event=event,
                      record=seen is not None)
        net = res["net"][me]  # menos a cura dele (o Curandeiro se refaz; na Reunião, também é o que ele cura em si)
        for j, p in enumerate(res["pets"]):
            dealt[j].append(p["dealt"][me] * net)
            falls[j].append(p["falls"])
        if seen is not None:
            watch(res, me, [j for j, i in enumerate(room) if i in GOLPES], seen)
    return [statistics.mean(x) for x in dealt], [statistics.mean(x) for x in falls]


GOLPES = (GOLPE, 4)  # os golpes da sala de seis (`take_room`): o de elemento neutro e o segundo


def _span(xs: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """Os trechos de tempo juntos, sem sobrepor."""
    out: list[tuple[float, float]] = []
    for a, b in sorted(xs):
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def watch(res: dict, me: int, golpes: list[int], seen: dict) -> None:
    """O que a reprise de uma luta mostra do mecanismo (10/12/2026, o dono: os alvos de fúria medem o mecanismo, sem o ruído das
    quedas), somado em `seen`:
    - `escuro`: os segundos em que ele está no escuro e não está comendo (o golpe não o acha), e os da luta;
    - `crias`: os golpes dos bichinhos de golpe que acertaram uma cria, e os que acertaram ele (a cria segura o golpe)."""
    rp, end = res["replay"], res["t"]
    dark = _span([(a, min(b, end)) for a, k, b in rp["hides"] if k == me])
    meals = _span([(a, b) for a, k, b, _ in rp["meals"] if k == me])
    hidden = sum(b - a for a, b in dark) - sum(max(0.0, min(b, d) - max(a, c)) for a, b in dark for c, d in meals)
    seen["dark"] = seen.get("dark", 0.0) + hidden
    seen["time"] = seen.get("time", 0.0) + end
    landed = [x for x in rp["shots"] if x[1] in golpes and x[3] in (0, 1, 2, 5)]  # o golpe, o crítico, o poder e o combo que acertaram
    seen["on_brood"] = seen.get("on_brood", 0) + sum(1 for x in landed if x[2] >= 10)
    seen["on_me"] = seen.get("on_me", 0) + sum(1 for x in landed if x[2] == me)


def twin(p: dict, k: int) -> dict:
    """O mesmo bichinho com outro número e outra conta (a sala de seis da Reunião)."""
    return dict(p, pet=p["pet"] + 1000 * k, user=p["user"] + 1000 * k)


def take(place: str, ctx: str, pets: list[dict], seeds: int, runs: frozenset = EVERY_RUN) -> dict:
    """As medidas cruas de uma luta: o dano de cada build, as quedas com e sem o tanque, o elemento e o combo. No evento, cada
    build sozinha (o chefão é um só); na Reunião, uma sala de seis (dois de cada build, o segundo golpe com o elemento que vence
    o chefão, se houver), porque um bichinho sozinho contra três irmãos passa a luta caído. `runs` diz quais lutas rodar
    (`RUNS`); a que fica de fora sai como `SKIP`."""
    if ctx != "evento":
        return take_room(place, ctx, pets, seeds, runs)
    solo = [run(place, ctx, pets, (i,), seeds)[0][0] for i in range(len(pets))] if "solo" in runs else [SKIP] * len(pets)
    trio_d, falls = run(place, ctx, pets, (0, GOLPE, ARCANO), seeds) if runs & {"trio", "combo"} else ([SKIP] * 3, [SKIP] * 3)
    bare = run(place, ctx, pets, (GOLPE, ARCANO), seeds)[1] if "bare" in runs else [SKIP] * 2
    combo = SKIP
    if "combo" in runs:
        with without("combos", place):
            trio_n, _ = run(place, ctx, pets, (0, GOLPE, ARCANO), seeds)
        combo = (1 - sum(trio_n) / sum(trio_d)) * 100 if sum(trio_d) else 0.0
    return {"solo": solo, "falls": falls, "bare": bare, "trio": sum(trio_d) if runs & {"trio", "combo"} else SKIP, "combo": combo}


def take_room(place: str, ctx: str, pets: list[dict], seeds: int, runs: frozenset = EVERY_RUN) -> dict:
    sala = pets[:3] + [twin(pets[0], 1), twin(pets[BEATER] if len(pets) > BEATER else pets[GOLPE], 1), twin(pets[ARCANO], 1)]
    seen: dict | None = {} if "rec" in runs else None
    full = bool(runs & {"solo", "trio", "combo", "rec"})
    dealt, falls = run(place, ctx, sala, tuple(range(6)), seeds, seen) if full else ([SKIP] * 6, [SKIP] * 6)
    bare = run(place, ctx, sala, (1, 2, 4, 5), seeds)[1] if "bare" in runs else [SKIP] * 4
    combo = SKIP
    if "combo" in runs:
        with without("combos", place):
            none, _ = run(place, ctx, sala, tuple(range(6)), seeds)
        combo = (1 - sum(none) / sum(dealt)) * 100 if sum(dealt) else 0.0
    per = [(dealt[0] + dealt[3]) / 2, dealt[1], (dealt[2] + dealt[5]) / 2] + ([dealt[4]] if len(pets) > BEATER else [])
    if len(pets) <= BEATER:
        per[GOLPE] = (dealt[1] + dealt[4]) / 2
    out = {}
    if seen is not None:  # o escuro (em % da luta) e as crias (em % dos golpes que acertaram a cria ou ele)
        out = {"escuro": seen["dark"] / seen["time"] * 100 if seen["time"] else 0.0,
               "crias": seen["on_brood"] / max(1, seen["on_brood"] + seen["on_me"]) * 100}
    return out | {"solo": per if full else [SKIP] * len(per),
            "falls": [(falls[0] + falls[3]) / 2, (falls[1] + falls[4]) / 2, (falls[2] + falls[5]) / 2] if full else [SKIP] * 3,
            "bare": [(bare[0] + bare[2]) / 2, (bare[1] + bare[3]) / 2] if "bare" in runs else [SKIP] * 2,
            "trio": sum(dealt) if full else SKIP, "combo": combo}


def metrics(raw: dict, place: str) -> dict:
    """As medidas de um contexto, com as chaves dos alvos."""
    base = raw["base"]

    def flat(r: dict) -> dict:
        s = r["solo"]
        return {"razao": s[GOLPE] / s[ARCANO] if s[ARCANO] else 0.0, "dano": r["trio"], "quedas_tanque": r["falls"][0] * HOUR,
                "quedas": (r["falls"][1] + r["falls"][2]) * HOUR, "sem_tanque": sum(r["bare"]) * HOUR,
                "elemento": (s[BEATER] / POWER[place][BEATER] / (s[GOLPE] / POWER[place][GOLPE]) - 1) * 100
                if len(s) > BEATER and s[GOLPE] else 0.0, "combo": r["combo"],
                "escuro": r.get("escuro", SKIP), "crias": r.get("crias", SKIP)}

    out = flat(base)
    for part in PARTS:
        off = raw.get(part)
        if off is None:
            continue
        on_, off_ = flat(base), flat(off)
        loss = [(1 - a / b) * 100 if b else 0.0 for a, b in zip(base["solo"], off["solo"])]
        out[f"ga:{part}"] = loss[GOLPE] - loss[ARCANO]
        for i, b in enumerate(BUILDS):
            out[f"perde:{part}:{b}"] = loss[i]
        out[f"dano:{part}"] = (1 - on_["dano"] / off_["dano"]) * 100 if off_["dano"] else 0.0
        for k in ("quedas", "sem_tanque", "elemento", "combo"):
            out[f"{k}:{part}"] = on_[k] - off_[k]
    return out


# --- a terça de verdade (09/12/2026, o insumo da Reunião de 08/12) ------------------------------------------------------
# a Reunião guarda cada rodada em `pet_live` (a sala, as entradas e o resultado): o contexto `terca` reproduz as rodadas de uma
# Reunião de verdade (`TERCA`, a chave da luta) com o motor de agora (`petlive._run`), com os bichinhos de verdade na escala da
# Arena, e mede o irmão do lugar. Só lê o banco (`mode=ro`)
TERCA = "reuniao:499102"  # a Praça, 08/12/2026: o Mamute, a Gosmatriz e o Devorador, sete bichinhos
# a cópia fixa das lutas de verdade da régua (fora do git): a terça de 08/12 (as 176 rodadas, tiradas do backup de antes do
# esquema 90) e a manhã de 09/12 da Sombra (`REAL`). O `pet_live` apaga as rodadas antigas a cada luta nova (`petlive`, KEEP), e
# a régua lendo o banco vivo perdia a terça aos poucos (10/12/2026: sobravam 67). Luta nova na régua? Copie as rodadas para cá
TERCA_DB = "data/regua/lutas-reais.db"
TERCA_EVERY = 3  # uma rodada a cada tantas (a de 08/12 tem 176)
# a garra no ritmo do centro (`petpower.GARRA_CENTRO`, 11/12/2026): o quanto cada golpe enche a garra (`gain`) sai das forças, e a
# rodada guardada não as tem. Sem ele, a luta refeita não via a garra: a `noite` saía 98,3% com ela ligada e desligada, e a de
# verdade, com o `gain` de cada um, era 77,8%. O `gain` de cada bichinho sai do estado de hoje dele, no banco de produção (só para
# ler; a proporção da velocidade nas forças muda devagar), e na Reunião a conta côncava (`tame`) se refaz com ele
LIVE_DB = Path.home() / "cardline" / "data" / "cardline.db"
_RAW: dict = {}
_ROWS: dict = {}


PACOTE1 = ("pierce",)  # os campos da ficha que nasceram com o pacote 1 (a rodada guardada antes dele não os tem)


def _today(ids: set, place: str, level: bool) -> dict[int, dict]:
    """A ficha de hoje de cada bichinho de `ids` na luta dos chefões (vazio sem o banco), com o crítico bruto ao lado
    (`crit_raw`, o do lutador antes das faixas)."""
    if not ids or not LIVE_DB.exists():
        return {}
    import sqlite3
    import time
    from cardline import petfighter, petgear
    con = sqlite3.connect(f"file:{LIVE_DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now, out = time.time(), {}
    try:
        for row in con.execute(f"SELECT * FROM pets WHERE id IN ({','.join('?' * len(ids))})", sorted(ids)).fetchall():
            st = dict(pet._open(row, now), sleep_until=0.0, trip=None)
            items = petgear.worn(con, row["id"])
            out[row["id"]] = R.brawler(row, st, items, now, place, level=level)
            lv_st, lv_items = petfighter.leveled(st, items) if level else (st, items)
            out[row["id"]]["crit_raw"] = petfighter.fighter(row, lv_st, lv_items, now, place, "arena", "pvm")["crit"]
    finally:
        con.close()
    return out


def _with_garra(rows: list, key: str) -> list:
    """As rodadas guardadas com o que a ficha de cada bichinho não tem, tirado da de hoje: o `gain` da garra (e, na Reunião, a
    conta côncava refeita com ele) e as regras do pacote 1 do motor único (15/12/2026). A ficha guardada antes do pacote 1 (sem
    o `pierce`) tem o crítico bruto até 75% e a guarda até 0,6: o crítico passa às faixas (o bruto guardado, abaixo do teto; no
    teto, o bruto de hoje) e a guarda no teto, à de hoje; o que só a ficha nova tem (o crítico que atravessa, o efeito do
    elemento) sai da de hoje."""
    import json
    ids: set = set()
    for r in rows:
        ids |= {p["pet"] for p in json.loads(r["room"]).get("pets", ())}
        ids |= {e[2]["pet"] for e in json.loads(r["inputs"]) if e[1] == "entra" and isinstance(e[2], dict)}
    today = _today(ids, rows[0]["place"], not key.startswith("reuniao:")) if rows else {}
    if not today:
        return rows

    def fill(p: dict) -> None:
        now = today.get(p["pet"])
        if now is None:
            return
        if "pierce" not in p:  # a ficha de antes do pacote 1
            p["crit"] = petpower.crit(p["crit"] if p["crit"] < .75 - 1e-9 else max(.75, now["crit_raw"]))
            if p.get("guard", 0.0) >= .6 - 1e-9:
                p["guard"] = max(p["guard"], now["guard"])
            for k in PACOTE1:
                if k in now:
                    p[k] = now[k]
        if "gain" not in p and petpower.GARRA_CENTRO:
            p["gain"] = now["gain"]
            if "tame" in p:
                p["tame"] = R.tame(p)

    out = []
    for r in rows:
        room, inputs = json.loads(r["room"]), json.loads(r["inputs"])
        for p in room.get("pets", ()):
            fill(p)
        for e in inputs:
            if e[1] == "entra" and isinstance(e[2], dict):
                fill(e[2])
        out.append(dict(r) | {"room": json.dumps(room), "inputs": json.dumps(inputs)})
    return out


def terca_rows(key: str = TERCA) -> list:
    if key not in _RAW:
        import sqlite3
        db = Path(__file__).resolve().parent.parent / TERCA_DB
        if not db.exists():  # num worktree, o banco é o da pasta principal
            db = Path.home() / "cardline" / TERCA_DB
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        con.row_factory = sqlite3.Row
        _RAW[key] = con.execute("SELECT * FROM pet_live WHERE fight = ? AND result IS NOT NULL ORDER BY idx", (key,)).fetchall()
    tag = (key, petpower.GARRA_CENTRO)
    if tag not in _ROWS:
        _ROWS[tag] = _with_garra(_RAW[key], key)
    return _ROWS[tag]


def take_terca(place: str, key: str = TERCA) -> dict | None:
    """As rodadas da terça com o irmão de `place` de pé: o dano que cada irmão (e o combo dos vizinhos) faz nos bichinhos, as
    quedas que cada um causa, o pedaço da vida do bichinho mais forte que cada golpe dele tira, e o dano da sala nele."""
    import json
    from cardline import petlive
    rows = [r for r in terca_rows(key)[::TERCA_EVERY]]
    out = {"rounds": 0, "by": collections.Counter(), "falls": collections.Counter(), "strong": [], "taken": 0.0, "hours": 0.0,
           "healed": 0.0, "starved": 0.0, "pace": {}}
    me = None
    for r in rows:
        bros = json.loads(r["room"])["bros"]
        F = {"kind": "reuniao", "key": key, "place": r["place"]}
        res = petlive._run(F, r, record=True)
        up = tuple(b["k"] for b in bros if b["alive"] and b["hp"] > 0)
        pace = out["pace"].setdefault(up, [0, collections.Counter()])  # os pontos de vida que a sala tira de cada irmão por rodada
        pace[0] += 1
        for b in res["bros"]:
            if b["k"] in up:
                pace[1][b["k"]] += sum(p["dealt"][b["k"]] for p in res["pets"]) * res["net"][b["k"]] * b["pts"]
        k = next((b["k"] for b in bros if b["place"] == place and b["alive"] and b["hp"] > 0), None)
        if k is None:
            continue
        me = k
        rp = res["replay"]
        hp = rp["hp_max"]
        top = max(range(len(hp)), key=lambda i: hp[i]) if hp else None
        last: dict[int, int] = {}
        for t, src, kind, got in sorted(rp["hits"], key=lambda h: h[0]):
            who = src if src in (0, 1, 2) else ("combo" if src == -1 else "crias")
            for i, dmg in got:
                out["by"][who] += dmg
                last[i] = who
                if who == k and i == top and hp[top]:
                    out["strong"].append(dmg / hp[top])
        for t, i in rp["downs"]:
            out["falls"][last.get(i, "?")] += 1
        out["taken"] += sum(p["dealt"][k] for p in res["pets"]) * res["net"][k]  # menos o que ele cura em si
        out["healed"] += sum(p["healed"] for p in res["pets"])
        out["starved"] += sum(p.get("starved", 0.0) for p in res["pets"])
        out["rounds"] += 1
        out["hours"] += r["length"] / 3600.0
    if not out["rounds"]:
        return None
    out["me"] = me
    out["night"] = night(out["pace"], json.loads(terca_rows(key)[0]["room"])["bros"])
    out["night_real"] = len(terca_rows(key))
    return out


def night(pace: dict, bros: list[dict]) -> int:
    """A noite inteira no motor de agora: os irmãos começam com a vida da primeira rodada guardada e, rodada a rodada, perdem o
    que a sala tira de cada um com os que estão de pé (a média das rodadas refeitas). Um grupo de pé que a noite de verdade não
    teve usa o mais parecido. Devolve as rodadas até o último cair (no máximo três vezes a noite de verdade)."""
    hp = {b["k"]: b["hp"] for b in bros if b["alive"] and b["hp"] > 0}
    rate = {up: {k: v / n for k, v in c.items()} for up, (n, c) in pace.items()}
    n = 0
    while hp and n < 3 * len(terca_rows()):
        up = tuple(sorted(hp))
        r = rate.get(up) or max(rate.items(), key=lambda kv: (len(set(kv[0]) & set(up)), -len(kv[0])))[1]
        for k in list(hp):
            hp[k] -= r.get(k, 0.0)
            if hp[k] <= 0:
                del hp[k]
        n += 1
    return n


def metrics_terca(raw: dict) -> dict:
    """As medidas da terça, com as chaves dos alvos: `pressao` (a parte do dano nos bichinhos que vem dele, em %), `combo` (a do
    combo dos vizinhos), `quedas` (as quedas que ele causa por hora), `forte` (o pedaço da vida do bichinho mais forte por golpe
    dele, em %, na média), `dano` (o dano da sala nele por rodada, menos o que ele cura em si), `fome` (a cura da sala que a
    fome do Devorador segurou, em % da que ela faria) e `noite` (a noite inteira refeita, em % das rodadas da de verdade); por peça P, `noite:P` (o quanto a peça alonga a noite; com
    `mordida`, a mordida sozinha, e `roubo`, o roubo de vida dela; `noite:derruba` é a mordida sem o roubo); por peça P, `pressao:P`, `quedas:P`, `forte:P` e `dano:P`."""
    def flat(r: dict) -> dict:
        tot = sum(r["by"].values()) or 1.0
        return {"pressao": r["by"][r["me"]] / tot * 100, "combo": r["by"]["combo"] / tot * 100,
                "quedas": r["falls"][r["me"]] / max(r["hours"], 1e-9), "forte": (statistics.mean(r["strong"]) * 100 if r["strong"] else 0.0),
                "dano": r["taken"] / r["rounds"],
                "fome": r["starved"] / max(1e-9, r["healed"] + r["starved"]) * 100,
                "noite": r["night"] / r["night_real"] * 100}
    out = flat(raw["base"])
    for part in TERCA_PARTS:
        off = raw.get(part)
        if off is None:
            continue
        a, b = out, flat(off)
        for k in ("pressao", "quedas", "forte"):
            out[f"{k}:{part}"] = a[k] - b[k]
        out[f"dano:{part}"] = (1 - a["dano"] / b["dano"]) * 100 if b["dano"] else 0.0
        out[f"noite:{part}"] = a["noite"] - b["noite"]  # o quanto a peça alonga a noite (em % da de verdade)
    if "noite:mordida" in out and "noite:roubo" in out:  # a mordida segura derrubando e curando: o que fica sem o roubo
        out["noite:derruba"] = out["noite:mordida"] - out["noite:roubo"]
    return out


# --- o evento de verdade (09/12/2026): a luta guardada de um chefão de evento, refeita pelo motor de agora ----------------
# a Sombra da manhã de 09/12/2026 (a Gruta, com o Curandeiro e o Blindado da semana): na fase 3 (abaixo de um terço), a fúria
# derrubava os fracos quase 19 vezes por rodada e a comida e as curandeiras curavam mais do que ela levava. O contexto `manha`
# mede a fase 3: `comida` (o que ela come, em % do dano que leva), `susto` (a parte da refeição que o poder espantou, em % do
# que ela comeria) e `sobra` (o dano que fica nela, em %). Só lê o banco (`mode=ro`)
REAL = {"gruta": "chefao:83186"}


def take_real(place: str) -> dict | None:
    from cardline import petlive
    key = REAL.get(place)
    if not key:
        return None
    out = collections.Counter()
    for r in terca_rows(key):
        F = {"kind": "chefao", "key": key, "place": r["place"], "free": True}
        a = petlive._args(F, r)
        if not a["pets"] or a["event"].get("phase") != 3:
            continue
        res = petlive._run(F, r)
        b = res["bros"][0]
        out["rounds"] += 1
        out["taken"] += b["taken"]
        out["healed"] += b["healed"]
        out["eaten"] += res["log"]["comeu"]
        out["lost"] += res["log"]["comida perdida"]
    return dict(out) if out["rounds"] else None


def metrics_real(r: dict) -> dict:
    tk = r["taken"] or 1.0
    return {"comida": r["eaten"] / tk * 100, "susto": r["lost"] / max(1e-9, r["eaten"] + r["lost"]) * 100,
            "sobra": (tk - r["healed"]) / tk * 100}


# --- as salas de verdade do evento (11/12/2026): o "como tava" da vida de cada chefão --------------------------------------
# a garra no ritmo do centro (`petpower.GARRA_CENTRO`) solta mais poderes de quem treinou pouca velocidade, e na luta solta o
# poder soma ao golpe: as salas de verdade derrubavam o chefão de evento de 6% a 13% mais depressa. O trio da régua quase não
# sente (o arcano dele já solta um poder por golpe, e o golpe e o tanque treinam a velocidade perto da média: de 1% a 2% de
# pontos), e a faixa da dificuldade (`dano`) segue a dele (`GARRA_K`). A vida de cada chefão (`petdefense.EVENT_HP_K`, o dono:
# "ok na subida da vida se for pra compensar a dificuldade e manter como tava") devolve o tempo de queda das salas de verdade, e
# o contexto `semana` confere: as salas dos eventos de 07 a 11/12/2026 (quem bateu em cada um, `pet_boss_hits`; o #19, que
# morreu, sai da sala dele), com os bichinhos de hoje (o banco de produção, só para ler), refeitas com a garra e a vida do jogo
# e sem a garra com a vida de antes (`BOSS_HP`), nas três fases. `queda` é o tempo de queda de agora em % do de antes (a média
# geométrica das salas, cada uma pelos eventos que teve), e `desvio`, a distância dele aos 100%
SEMANA = (((163, 105, 72, 178), 4), ((105, 72, 178), 3), ((72, 178), 3), ((163, 105, 72), 2), ((105, 72, 113), 1),
          ((163, 72, 178), 1), ((72, 113, 178), 1), ((163, 90, 72, 178), 1), ((105, 72, 112, 114, 178, 179), 1),
          ((163, 105, 72, 112, 178, 179), 1), ((163, 105, 72, 114, 178, 179), 1))
SEMANA_EVERY = 4  # as sementes da semana: as da régua ÷ tanto (a de 8 dá 2; as onze salas, nas três fases, pagam o ruído)
# o pacote 1 do motor único (15/12/2026): o bichinho contra o chefão segue a regra da arena, e a vida de cada chefão compensa
# (`petdefense.EVENT_HP_K`). As salas sem a garra também mudaram com ele: o tempo de queda delas, depois ÷ antes do pacote (64
# sementes, o banco parado). A régua divide a sala sem a garra por este fator, e a queda segue comparada com a de antes da garra e
# do pacote: o "como tava" das duas regras dos bichinhos
MOTOR_SEMANA = {
    "reigosma": .970, "saporei": .982, "mamute": .980, "escorpiao": .983, "grifo": 1.025, "devoradorrei": 1.005,
    "dragao": 1.003, "kraken": .967, "ent": .980, "avetrovao": 1.003, "sombra": .978, "golem": .984,
}
_LIVE: dict = {}


def _live_pets(ids: set) -> dict:
    """Os bichinhos de `ids` como estão hoje no banco de produção (só para ler), acordados: (a linha, o estado, os itens)."""
    import sqlite3
    import time
    from cardline import petgear
    want = set(ids) - set(_LIVE)
    if want and LIVE_DB.exists():
        con = sqlite3.connect(f"file:{LIVE_DB}?mode=ro", uri=True)
        con.row_factory = sqlite3.Row
        now = time.time()
        try:
            for row in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} AND id IN ({','.join('?' * len(want))})", sorted(want)).fetchall():
                st = pet._open(row, now)
                if not st.get("dead"):
                    _LIVE[row["id"]] = (row, dict(st, sleep_until=0.0, trip=None), petgear.worn(con, row["id"]), now)
        finally:
            con.close()
    return {i: _LIVE[i] for i in ids if i in _LIVE}


def take_semana(place: str, seeds: int) -> dict | None:
    """O tempo de queda (numa vida de um ponto) de cada sala da semana, sem a garra e com ela: a conta côncava do evento
    (`free_points`, com a regra da multidão), um terço da vida em cada fase."""
    live = _live_pets({i for room, _ in SEMANA for i in room})
    if not live:
        return None
    spec = D.BOSSES[place]
    bros = [{"k": 0, "place": place, "key": spec["key"], "label": spec["label"], "element": spec.get("element"),
             "role": R.ROLE_OF[place], "hp": 1.0, "hp_max": 1.0, "alive": True}]
    keep, out = petpower.GARRA_CENTRO, []
    try:
        for room, weight in SEMANA:
            ids = [i for i in room if i in live]
            if not ids:
                continue
            t = {}
            for garra in (False, True):
                petpower.GARRA_CENTRO = garra
                pets = [R.brawler(live[i][0], live[i][1], live[i][2], live[i][3], place) | {"awake": True} for i in ids]
                n = len(pets)
                t[garra] = 0.0
                for phase in (1, 2, 3):
                    ev = R.solo_event(place, {"keys": []}, phase, False)
                    dealt = [0.0] * n
                    for s in range(seeds):
                        res = R.fight(pets, [0] * n, [True] * n, bros, f"semana:{place}:{','.join(map(str, ids))}:{phase}:{s}", 1.0, event=ev)
                        for j, p in enumerate(res["pets"]):
                            dealt[j] += sum(p["dealt"]) * res["net"][0] / seeds
                    pts = sum(D.free_points(d) for d in dealt) * D.crowd_k(n)
                    t[garra] += (1 / 3) / pts if pts > 0 else float("inf")
            out.append((weight, t[False], t[True]))
    finally:
        petpower.GARRA_CENTRO = keep
    return {"rooms": out, "hp_k": D.EVENT_HP_K.get(spec["key"], 1.0), "motor_k": MOTOR_SEMANA.get(spec["key"], 1.0)} if out else None


def metrics_semana(r: dict) -> dict:
    import math
    w = sum(x for x, _, _ in r["rooms"])
    if any(math.isinf(off) or math.isinf(on) for _, off, on in r["rooms"]):  # uma sala que não o derruba: sem medida
        return {"queda": math.inf, "desvio": math.inf}
    # a sala sem a garra e sem o pacote 1: a de agora sem a garra ÷ o que o pacote mudou nela (`MOTOR_SEMANA`)
    q = math.exp(sum(x * math.log(on * r["hp_k"] * r.get("motor_k", 1.0) / off) for x, off, on in r["rooms"]) / w) * 100
    return {"queda": q, "desvio": abs(q - 100)}


# --- a cabeça nova da Rainha (12/12/2026, a etapa 2) ------------------------------------------------------------------------
# a cabeça da frente entra presa no momento do filho dela, um atrás do outro e imune ao elemento dela, e só cansa quando o time
# dá a resposta daquele momento (o dono: "bater muito não abre a cabeça"). O contexto `rainha` mede, com a sala da régua no
# evento (o trio e o golpe que vence o elemento, presa com o teto de 20 minutos): `abre`, o segundo da rodada em que a cabeça
# cansa, na média das sementes (sem abrir, 1e9); `presa_sem`, em quantas sementes, em %, a sala sem quem dá a resposta (sem o
# tanque, sem quem vence o elemento, sem o golpe firme, sem o arcano; no grupo, sem os combos) fica com ela presa a rodada toda
def responds(p: dict, place: str) -> bool:
    """Se o bichinho da régua dá a resposta do momento do chefão de `place` (a sala sem a resposta tira esse)."""
    el = D.BOSSES[place].get("element")
    return {"tanque": bool(p.get("taunt")), "elemento": bool(el) and pet.edge(p["element"], el) > 0, "golpe": bool(p.get("disrupt")),
            "arcano": p["every"] <= 2, "grupo": False}[D.MOMENTS[D.BOSSES[place]["key"]]["answer"]]


def take_rainha(place: str, seeds: int, level: int | None = None) -> dict:
    spec = D.BOSSES[place]
    el = spec.get("element")
    pets = pets_for(place, level)
    bros, me = brothers(place, "evento")
    ev = R.solo_event(place, {"keys": []}, 1, False, None, [el, D.QUEEN_IMMUNE] if el else None) | {"fresh": D.QUEEN_IMMUNE}

    def opened(sala: list[dict], tag: str) -> list[float | None]:
        return [R.fight(sala, [me] * len(sala), [False] * len(sala), bros, f"rainha:{tag}:{place}:{s}", 1.0, event=ev)["opened"]
                for s in range(seeds)]

    full = opened(pets, "com")
    grupo = D.MOMENTS[spec["key"]]["answer"] == "grupo"
    with without("combos", place) if grupo else contextlib.nullcontext():
        bare = opened([p for p in pets if not responds(p, place)], "sem")
    return {"abre": statistics.mean(x if x is not None else 1e9 for x in full),
            "presa_sem": 100.0 * sum(x is None for x in bare) / len(bare)}


def measure(place: str, ctx: str, seeds: int, need: tuple | None = None, level: int | None = None) -> tuple[dict, dict]:
    """As medidas cruas (com tudo ligado e sem cada peça que muda alguma coisa) e as medidas com as chaves dos alvos. `need`
    (as peças e as lutas, `wants`) limita o que se mede no evento, na Reunião e na fúria; sem ele, tudo. `level` é o nível da
    régua (`pets_for`): vale no evento, na Reunião, na fúria e na Rainha; a terça, a manhã e a semana têm os bichinhos de verdade."""
    if ctx == "manha":
        base = take_real(place)
        return ({}, {}) if base is None else ({"base": base}, metrics_real(base))
    if ctx == "rainha":
        base = take_rainha(place, seeds, level)
        return {"base": base}, dict(base)
    if ctx == "semana":
        base = take_semana(place, max(1, seeds // SEMANA_EVERY))
        return ({}, {}) if base is None else ({"base": base}, metrics_semana(base))
    if ctx == "terca":
        base = take_terca(place)
        if base is None:
            return {}, {}
        raw = {"base": base}
        bites = R.SKILLS[R.LORE_SKILL.get(D.BOSSES[place]["key"], D.BOSSES[place]["skill"])].get("bite")
        for part in TERCA_PARTS if bites else PARTS:
            with without(part, place):
                raw[part] = take_terca(place)
        return raw, metrics_terca(raw)
    parts, runs = need if need is not None else (PARTS, EVERY_RUN)
    pets = pets_for(place, level)
    raw = {"base": take(place, ctx, pets, seeds, runs)}
    for part in PARTS:
        if part not in parts:
            continue
        with without(part, place):
            off = take(place, ctx, pets, seeds, runs)
        if off != raw["base"]:
            raw[part] = off
    return raw, metrics(raw, place)


def wants(metric: str) -> tuple[str | None, set[str]]:
    """A peça (ou nenhuma) e as lutas que a medida `metric` do evento, da Reunião ou da fúria pede (`RUNS`)."""
    head, _, rest = metric.partition(":")
    return (rest.split(":")[0] or None) if rest else None, RUNS[head]


def fmt(xs: list[float], k: float = 1.0, d: int = 0) -> str:
    return " / ".join(f"{x * k:.{d}f}" for x in xs)


def report(place: str, ctx: str, raw: dict, m: dict) -> None:
    if ctx == "semana":
        if not m:
            print("### semana\n\n- sem as salas (o banco de produção)\n")
            return
        b = raw["base"]
        print(f"### semana ({len(b['rooms'])} salas, a vida {b['hp_k']:.3f} vez a de antes)\n")
        print(f"- a garra sozinha encurta a queda {statistics.fmean(off / on for _, off, on in b['rooms']):.3f} vez (a média das salas);"
              f" com a vida, a queda fica em {m['queda']:.1f}% da de antes\n")
        return
    if ctx == "terca":
        if not m:
            print("### terca\n\n- ele não estava na Reunião guardada\n")
            return
        b = raw["base"]
        print(f"### terca ({TERCA}, {b['rounds']} rodadas, o irmão {b['me']})\n")
        print(f"- a parte dele no dano que os bichinhos levam: {m['pressao']:.0f}% (o combo dos vizinhos: {m['combo']:.0f}%); as quedas que ele"
              f" causa: {m['quedas']:.0f} por hora; cada golpe dele tira {m['forte']:.2f}% da vida do bichinho mais forte;"
              f" o dano da sala nele: {m['dano']:,.0f} por rodada\n")
        print("| peça | pressão (pontos) | quedas por hora | o golpe no forte (pontos) | o dano da sala nele |")
        print("|---|---|---|---|---|")
        for part in PARTS:
            if f"pressao:{part}" in m:
                print(f"| {part} | {m[f'pressao:{part}']:+.0f} | {m[f'quedas:{part}']:+.0f} | {m[f'forte:{part}']:+.2f} | {m[f'dano:{part}']:+.0f}% |")
        print()
        return
    base = raw["base"]
    mean = statistics.mean(base["solo"][:3]) or 1.0
    print(f"### {ctx}\n")
    print(f"- o dano sozinho (tanque / golpe / arcano, em vezes a média): {fmt([x / mean for x in base['solo'][:3]], d=2)};"
          f" golpe ÷ arcano {m['razao']:.2f}")
    print(f"- as quedas por hora (tanque / golpe / arcano) no trio: {fmt(base['falls'], HOUR)}; sem o tanque (golpe / arcano):"
          f" {fmt(base['bare'], HOUR)}")
    print(f"- o elemento que vence o dele: {m['elemento']:+.0f}% no golpe; o combo: {m['combo']:.0f}% do dano do trio;"
          f" o dano do trio numa rodada: {m['dano']:,.0f}\n")
    print("| peça | o dano perdido (tanque / golpe / arcano) | golpe − arcano | quedas a mais no trio | sem o tanque | elemento | combo |")
    print("|---|---|---|---|---|---|---|")
    for part in PARTS:
        if f"ga:{part}" not in m:
            continue
        print(f"| {part} | {' / '.join(f'{m[f'perde:{part}:{b}']:+.0f}%' for b in BUILDS)} | {m[f'ga:{part}']:+.0f} |"
              f" {m[f'quedas:{part}']:+.0f} | {m[f'sem_tanque:{part}']:+.0f} | {m[f'elemento:{part}']:+.0f} | {m[f'combo:{part}']:+.0f} |")
    print()


OPS = {">=": lambda a, b: a >= b, "<=": lambda a, b: a <= b, ">": lambda a, b: a > b, "<": lambda a, b: a < b}


Row = tuple  # (o que diz, o contexto, a medida, o valor, a operação, o limite, se passa, a nota)


def check(place: str, seeds: int, cache: dict | None = None, skip: tuple = (), level: int | None = None) -> list[Row]:
    """Cada alvo do chefão de `place` no nível `level` da régua (`scripts/bichinho_chefoes_alvos.py`, `alvos`) contra a medida
    de agora: (o que diz, o contexto, a medida, o valor, a operação, o limite, se passa, a nota). Mede só as peças e as lutas
    que os alvos pedem, e a sala de seis (a Reunião e a fúria) com `ROOM_SEEDS` vezes as sementes.

    O alvo com a exceção daquele nível (`Excecao`: a Fúria do golpe, aceita pelo dono em 21/12/2026, ou um ponto aberto) passa
    mesmo fora do limite, desde que não piore além da folga da medida que a exceção registrou (`hoje`); a nota diz qual é. Sem
    `level`, a régua de antes da v2 (o kit de seis talentos do nível 60 e a faixa de 08/12)."""
    from scripts.bichinho_chefoes_alvos import RAZAO_NIVEL, alvos
    key = D.BOSSES[place]["key"]
    out = []
    cache = {} if cache is None else cache
    targets = [t for t in alvos(key, level) if t[1] not in skip and not (isinstance(t[4], tuple) and t[4][0] in skip)]
    need: dict[str, tuple[set, set]] = {}
    for _, ctx, metric, _, limit, _ in targets:
        for c, m in ((ctx, metric),) + (((limit[0], limit[1]),) if isinstance(limit, tuple) else ()):
            if c in CTXS:
                part, runs = wants(m)
                parts_, runs_ = need.setdefault(c, (set(), set()))
                parts_.update({part} - {None})
                runs_.update(runs)

    def get(ctx: str, metric: str) -> float | None:
        if metric == "razao_n":  # a razão em vezes a do chefão do meio do nível (`RAZAO_NIVEL`)
            r = get(ctx, "razao")
            return None if r is None or level not in RAZAO_NIVEL else r / RAZAO_NIVEL[level]
        if ctx not in cache:
            n = seeds * (ROOM_SEEDS if ctx in ("reuniao", "furia") else 1)
            cache[ctx] = measure(place, ctx, n, (need[ctx][0], frozenset(need[ctx][1])) if ctx in need else None, level)[1]
        return cache[ctx].get(metric)

    for text, ctx, metric, op, limit, exc in targets:
        value = get(ctx, metric)
        if isinstance(limit, tuple):  # o limite é outra medida (o contexto, a medida e o quanto a mais)
            ref = get(limit[0], limit[1])
            limit = None if ref is None else ref + (limit[2] if len(limit) > 2 else 0.0)
        ok = value is not None and limit is not None and OPS[op](value, limit)
        note = ""
        if not ok and exc is not None and value is not None:
            # a exceção vale até a folga: o valor não se afasta do limite mais que a folga além do que ela registrou
            worse = value < exc.hoje - exc.folga(metric) if op in (">=", ">") else value > exc.hoje + exc.folga(metric)
            ok, note = not worse, (f"piorou além da exceção ({exc.hoje:g}): " if worse else "") + f"{exc.tipo}: {exc.porque}"
        out.append((text, ctx, metric, value if value is not None else float("nan"), op,
                    limit if limit is not None else float("nan"), ok, note))
    return out


def _check_job(args: tuple) -> tuple[str, int | None, list[Row]]:
    place, seeds, level, skip = args
    return place, level, check(place, seeds, skip=skip, level=level)


def conferir(places: list[str], seeds: int, levels: tuple, skip: tuple = (), procs: int | None = None) -> dict:
    """A conferência dos alvos de `places` em cada nível de `levels`, em paralelo: {(lugar, nível): as linhas de `check`}."""
    import multiprocessing
    from concurrent.futures import ProcessPoolExecutor
    jobs = [(p, seeds, lv, skip) for lv in levels for p in places]
    # spawn, e não fork: dentro de um processo com threads (a suíte rodando na publicação, ao lado do servidor), o fork
    # copia uma trava presa e o processo filho espera para sempre
    with ProcessPoolExecutor(procs, mp_context=multiprocessing.get_context("spawn")) as ex:
        return {(p, lv): rows for p, lv, rows in ex.map(_check_job, jobs)}


def mark(ok: bool, note: str) -> str:
    """O sinal da linha: passa, a exceção aceita (a da Fúria e a que o dono aceitou), o ponto aberto ou não passa."""
    if not ok:
        return "✗"
    return "✓" if not note else ("≈" if note.startswith(("furia", "aceito")) else "○")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--so", help="só estes lugares, separados por vírgula")
    ap.add_argument("--ctx", help="só estes contextos (evento, reuniao, furia), separados por vírgula")
    ap.add_argument("--sementes", type=int, default=8)
    ap.add_argument("--conferir", action="store_true", help="cada chefão contra o alvo dele")
    ap.add_argument("--niveis", default=",".join(map(str, LEVELS)),
                    help="os níveis da régua (a árvore de verdade de cada um); `antes`: o kit de antes da v2")
    ap.add_argument("--procs", type=int, help="os processos da conferência (padrão: um por núcleo)")
    a = ap.parse_args()
    places = a.so.split(",") if a.so else list(D.event_places())
    levels = tuple(None if x == "antes" else int(x) for x in a.niveis.split(","))
    if a.conferir:
        res = conferir(places, a.sementes, levels, procs=a.procs)
        print("✓ passa · ≈ a exceção aceita (a Fúria do golpe e o que o dono aceitou, 21/12/2026) · ○ ponto aberto (a decidir) · ✗ não passa\n")
        print("| Chefão | " + " | ".join(f"nível {lv or 'antes'}" for lv in levels) + " |")
        print("|---|" + "---|" * len(levels))
        for place in places:
            cells = []
            for lv in levels:
                rows = res[(place, lv)]
                n = collections.Counter(mark(r[6], r[7]) for r in rows)
                cells.append(f"{n['✓']} de {len(rows)}" + "".join(f" · {n[k]} {k}" for k in "≈○✗" if n[k]))
            print(f"| {D.BOSSES[place]['label']} | " + " | ".join(cells) + " |")
        print()
        total = passed = 0
        for lv in levels:
            for place in places:
                rows = res[(place, lv)]
                total, passed = total + len(rows), passed + sum(r[6] for r in rows)
                print(f"## {D.BOSSES[place]['label']}, nível {lv or 'antes'}\n")
                print("| | o alvo | contexto | medida | agora | o limite | a nota |")
                print("|---|---|---|---|---|---|---|")
                for text, ctx, metric, value, op, limit, good, note in rows:
                    print(f"| {mark(good, note)} | {text} | {ctx} | `{metric}` | {value:.2f} | {op} {limit:g} | {note} |")
                print()
        print(f"No total: {passed} de {total} alvos (com as exceções).")
        return
    ctxs = a.ctx.split(",") if a.ctx else list(CTXS)
    print("Quem cada peça de cada chefão prejudica. O dano perdido é o de cada build sozinha com a peça ligada; as quedas são"
          " as do golpe e do arcano, por hora, a mais com ela ligada.\n")
    for lv in levels:
        for place in places:
            spec = D.BOSSES[place]
            print(f"## {spec['label']} ({R.ROLE_OF[place]}, {R.defense_kind(spec['key'])}), nível {lv or 'antes'}\n")
            for ctx in ctxs:
                raw, m = measure(place, ctx, a.sementes, level=lv)
                report(place, ctx, raw, m)


if __name__ == "__main__":
    main()
