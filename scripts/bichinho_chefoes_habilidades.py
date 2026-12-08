"""Quem cada poder de cada chefão prejudica, e se ele está no alvo (08/12/2026, o pedido do dono: "precisa ser algo alinhado
às suas habilidades [...] o número é válido e deve existir, mas precisa ser alinhado com o poder de cada um").

Para cada chefão, na luta solta (`petreunion.fight`), as três builds do `arena_balance` (tanque, golpe e arcano, nível 60,
itens épicos, cada uma com um elemento neutro ao chefão) lutam com tudo ligado e, depois, com uma peça desligada por vez:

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
- por peça P: `ga:P` (o dano que o golpe perde com ela ligada menos o que o arcano perde, em pontos: positivo é contra o
  golpe), `perde:P:<build>` (o dano perdido, em %), `quedas:P` e `sem_tanque:P` (as quedas a mais por hora com ela ligada),
  `elemento:P` e `combo:P` (o quanto ela muda o `elemento` e o `combo`, em pontos), `dano:P` (o dano do trio que ela tira,
  em %).

    uv run python scripts/bichinho_chefoes_habilidades.py                       # os doze, os três contextos
    uv run python scripts/bichinho_chefoes_habilidades.py --so praia --ctx evento
    uv run python scripts/bichinho_chefoes_habilidades.py --conferir             # cada chefão contra o alvo dele
    uv run python scripts/bichinho_chefoes_habilidades.py --conferir --so praia  # um só
"""

from __future__ import annotations

import argparse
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
from scripts.bichinho_chefao_golpe import BUILDS, TRAINING, neutral  # noqa: E402

PARTS = ("lore", "momento", "ajuste", "defesa", "golpe", "papel")
CTXS = ("evento", "reuniao", "furia")
HOUR = 3600.0 / D.LEVEL_TIME  # rodadas por hora
GOLPE, ARCANO, BEATER = 1, 2, 3  # os índices na sala da régua (o 3 é o golpe com o elemento que vence o chefão)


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


def pets_for(place: str) -> list[dict]:
    """A sala da régua: o tanque, o golpe e o arcano de elemento neutro e, se houver, o golpe com o elemento que vence."""
    el = D.BOSSES[place].get("element")
    out = []
    for n, b in enumerate(BUILDS):
        row, st, gear = make(11 + n, element=neutral(el, n), level=60, build=TRAINING[b], gear=(30, "epico"), **BUILD_KITS[b])
        out.append(R.brawler(row, st, gear, NOW, place) | {"awake": True, "auto_k": 0})
    win = beater(el)
    if win:
        row, st, gear = make(12, element=win, level=60, build=TRAINING["golpe"], gear=(30, "epico"), **BUILD_KITS["golpe"])
        out.append(R.brawler(row, st, gear, NOW, place) | {"awake": True, "auto_k": 0})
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


def run(place: str, ctx: str, pets: list[dict], room: tuple[int, ...], seeds: int) -> tuple[list[float], list[float]]:
    """O dano no chefão medido (menos a cura dele) e as quedas de cada bichinho da sala, na média das sementes."""
    bros, me = brothers(place, ctx)
    event = R.solo_event(place, {"keys": []}, 1, False) if ctx == "evento" else None
    dealt, falls = [[] for _ in room], [[] for _ in room]
    for s in range(seeds):
        sala = [pets[i] for i in room]
        res = R.fight(sala, [me] * len(sala), [False] * len(sala), bros, f"habilidades:{ctx}:{place}:{room}:{s}", 1.0, event=event)
        net = res["net"][me]  # menos a cura dele (o Curandeiro se refaz; na Reunião, também é o que ele cura em si)
        for j, p in enumerate(res["pets"]):
            dealt[j].append(p["dealt"][me] * net)
            falls[j].append(p["falls"])
    return [statistics.mean(x) for x in dealt], [statistics.mean(x) for x in falls]


def twin(p: dict, k: int) -> dict:
    """O mesmo bichinho com outro número e outra conta (a sala de seis da Reunião)."""
    return dict(p, pet=p["pet"] + 1000 * k, user=p["user"] + 1000 * k)


def take(place: str, ctx: str, pets: list[dict], seeds: int) -> dict:
    """As medidas cruas de uma luta: o dano de cada build, as quedas com e sem o tanque, o elemento e o combo. No evento, cada
    build sozinha (o chefão é um só); na Reunião, uma sala de seis (dois de cada build, o segundo golpe com o elemento que vence
    o chefão, se houver), porque um bichinho sozinho contra três irmãos passa a luta caído."""
    if ctx != "evento":
        return take_room(place, ctx, pets, seeds)
    solo = [run(place, ctx, pets, (i,), seeds)[0][0] for i in range(len(pets))]
    trio_d, falls = run(place, ctx, pets, (0, GOLPE, ARCANO), seeds)
    _, bare = run(place, ctx, pets, (GOLPE, ARCANO), seeds)
    with without("combos", place):
        trio_n, _ = run(place, ctx, pets, (0, GOLPE, ARCANO), seeds)
    return {"solo": solo, "falls": falls, "bare": bare, "trio": sum(trio_d),
            "combo": (1 - sum(trio_n) / sum(trio_d)) * 100 if sum(trio_d) else 0.0}


def take_room(place: str, ctx: str, pets: list[dict], seeds: int) -> dict:
    sala = pets[:3] + [twin(pets[0], 1), twin(pets[BEATER] if len(pets) > BEATER else pets[GOLPE], 1), twin(pets[ARCANO], 1)]
    dealt, falls = run(place, ctx, sala, tuple(range(6)), seeds)
    _, bare = run(place, ctx, sala, (1, 2, 4, 5), seeds)
    with without("combos", place):
        none, _ = run(place, ctx, sala, tuple(range(6)), seeds)
    per = [(dealt[0] + dealt[3]) / 2, dealt[1], (dealt[2] + dealt[5]) / 2] + ([dealt[4]] if len(pets) > BEATER else [])
    if len(pets) <= BEATER:
        per[GOLPE] = (dealt[1] + dealt[4]) / 2
    return {"solo": per, "falls": [(falls[0] + falls[3]) / 2, (falls[1] + falls[4]) / 2, (falls[2] + falls[5]) / 2],
            "bare": [(bare[0] + bare[2]) / 2, (bare[1] + bare[3]) / 2], "trio": sum(dealt),
            "combo": (1 - sum(none) / sum(dealt)) * 100 if sum(dealt) else 0.0}


def metrics(raw: dict, place: str) -> dict:
    """As medidas de um contexto, com as chaves dos alvos."""
    base = raw["base"]

    def flat(r: dict) -> dict:
        s = r["solo"]
        return {"razao": s[GOLPE] / s[ARCANO] if s[ARCANO] else 0.0, "dano": r["trio"], "quedas_tanque": r["falls"][0] * HOUR,
                "quedas": (r["falls"][1] + r["falls"][2]) * HOUR, "sem_tanque": sum(r["bare"]) * HOUR,
                "elemento": (s[BEATER] / POWER[place][BEATER] / (s[GOLPE] / POWER[place][GOLPE]) - 1) * 100
                if len(s) > BEATER and s[GOLPE] else 0.0, "combo": r["combo"]}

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


def measure(place: str, ctx: str, seeds: int) -> tuple[dict, dict]:
    """As medidas cruas (com tudo ligado e sem cada peça que muda alguma coisa) e as medidas com as chaves dos alvos."""
    pets = pets_for(place)
    raw = {"base": take(place, ctx, pets, seeds)}
    for part in PARTS:
        with without(part, place):
            off = take(place, ctx, pets, seeds)
        if off != raw["base"]:
            raw[part] = off
    return raw, metrics(raw, place)


def fmt(xs: list[float], k: float = 1.0, d: int = 0) -> str:
    return " / ".join(f"{x * k:.{d}f}" for x in xs)


def report(place: str, ctx: str, raw: dict, m: dict) -> None:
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


def check(place: str, seeds: int, cache: dict | None = None) -> list[tuple[str, str, str, float, str, float, bool]]:
    """Cada alvo do chefão de `place` (`scripts/bichinho_chefoes_alvos.py`) contra a medida de agora: (o que diz, o contexto,
    a medida, o valor, a operação, o limite, se passa)."""
    from scripts.bichinho_chefoes_alvos import ALVOS
    key = D.BOSSES[place]["key"]
    out = []
    cache = {} if cache is None else cache
    def get(ctx: str, metric: str) -> float | None:
        if ctx not in cache:
            cache[ctx] = measure(place, ctx, seeds)[1]
        return cache[ctx].get(metric)

    for text, ctx, metric, op, limit in ALVOS.get(key, ()):
        value = get(ctx, metric)
        if isinstance(limit, tuple):  # o limite é outra medida (o contexto, a medida e o quanto a mais)
            ref = get(limit[0], limit[1])
            limit = None if ref is None else ref + (limit[2] if len(limit) > 2 else 0.0)
        ok = value is not None and limit is not None and OPS[op](value, limit)
        out.append((text, ctx, metric, value if value is not None else float("nan"), op, limit if limit is not None else float("nan"), ok))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--so", help="só estes lugares, separados por vírgula")
    ap.add_argument("--ctx", help="só estes contextos (evento, reuniao, furia), separados por vírgula")
    ap.add_argument("--sementes", type=int, default=8)
    ap.add_argument("--conferir", action="store_true", help="cada chefão contra o alvo dele")
    a = ap.parse_args()
    places = a.so.split(",") if a.so else list(D.event_places())
    if a.conferir:
        total = passed = 0
        for place in places:
            rows = check(place, a.sementes)
            if not rows:
                print(f"## {D.BOSSES[place]['label']}: sem alvo\n")
                continue
            ok = sum(r[-1] for r in rows)
            total, passed = total + len(rows), passed + ok
            print(f"## {D.BOSSES[place]['label']}: {ok} de {len(rows)}\n")
            print("| | o alvo | contexto | medida | agora | o limite |")
            print("|---|---|---|---|---|---|")
            for text, ctx, metric, value, op, limit, good in rows:
                print(f"| {'✓' if good else '✗'} | {text} | {ctx} | `{metric}` | {value:.2f} | {op} {limit:g} |")
            print()
        print(f"No total: {passed} de {total} alvos.")
        return
    ctxs = a.ctx.split(",") if a.ctx else list(CTXS)
    print("Quem cada peça de cada chefão prejudica. O dano perdido é o de cada build sozinha com a peça ligada; as quedas são"
          " as do golpe e do arcano, por hora, a mais com ela ligada.\n")
    for place in places:
        spec = D.BOSSES[place]
        print(f"## {spec['label']} ({R.ROLE_OF[place]}, {R.defense_kind(spec['key'])})\n")
        for ctx in ctxs:
            raw, m = measure(place, ctx, a.sementes)
            report(place, ctx, raw, m)


if __name__ == "__main__":
    main()
