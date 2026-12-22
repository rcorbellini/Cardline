"""A balança da arena: simula muitas lutas entre bichinhos de mentira e mostra o que pesa (o nível, o elemento, o jeito
de treinar, as escolhas únicas, os talentos, o equipamento, o laço) e como a luta corre (o tempo, os poderes, os combos
e os jeitos que a rede escolhe). Não toca no banco.

    uv run python scripts/arena_balance.py                 # todos os cenários
    uv run python scripts/arena_balance.py nivel elemento  # só esses
    uv run python scripts/arena_balance.py --lutas 60 --procs 8
    uv run python scripts/arena_balance.py inverte         # o par invertido: a+b contra b+a, em cada arquétipo
    uv run python scripts/arena_balance.py ritmo           # o ritmo da arena contínua: a vida e a primeira queda, com mais vida
    uv run python scripts/arena_balance.py royale          # todos contra todos até sobrar um: o tempo e o lugar de quem vence
    uv run python scripts/arena_balance.py qualidade       # a qualidade dos atributos do lendário: o perfeito contra o médio
    uv run python scripts/arena_balance.py triangulo       # o triângulo peça a peça: cada escolha e cada talento tirado (só pedindo)
    uv run python scripts/arena_balance.py suporte --lutas 12  # a árvore sozinha e a disputa das duplas
    uv run python scripts/arena_balance.py arvore          # o triângulo pela árvore de talentos, em cada faixa de nível, com os itens

As metas e os números da última medição estão em docs/decisoes.md ("A Arena em tempo real" e "A rodada da arena"): dois iguais, perto de
50%; a luta de dois dura de 20 a 30 s e quase nunca chega no tempo; o elemento forte vence uns 70 a 78%; os jeitos de
treinar e as escolhas únicas ficam entre uns 35 e 65% um contra o outro. Mudou um número da arena, rode de novo.
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import pet, petarena, petbrain, petfighter, petgear, petpower, petsupport, pettalents, petunique  # noqa: E402

petfighter.SHADOW_SECS = float("inf")  # a bateria não confere o lutador ao lado: o paralelo é do jogo de verdade

NOW = 1_790_000_000.0
BUILDS = {  # o treino: quanto a mais, em vezes o nível, cada força ganha
    "equilibrado": dict.fromkeys(pet.STATS, .35),
    "forte": {"forca": 2.0},
    "veloz": {"velocidade": 2.0},
    "sabio": {"inteligencia": 2.0},
    "tanque": {"vida": 1.0, "defesa": 1.0},
    "atirador": {"destreza": 2.0},
}


BUILD_KITS = {  # o que cada arquétipo leva no nível 60: seis talentos (com o II) e as escolhas únicas dele
    "tanque": {"talents": ("espinhos", "espinhos", "casca", "provocar", "vigor", "gelo"), "paths": ("guarda", "eco", "colosso", "tita", "lua", "montanha")},
    "golpe": {"talents": ("firme", "firme", "sangria", "letal", "duplo", "certeiro"), "paths": ("furia", "cadencia", "cacador", "fenix", "sol", "dragao")},
    "arcano": {"talents": ("canalizar", "canalizar", "eco_arcano", "vastidao", "foco", "brilho"), "paths": ("arcano", "estouro", "vidente", "ampulheta", "lua", "oraculo")},
}


# a árvore de talentos (a versão 4, de 03/12/2026; todo bichinho vivo usa): um ponto a cada cinco níveis, e cada talento vai do
# grau I ao V com os nós de atributo no caminho (o nó 1 libera o III, o 2 libera o IV e o V, o 3 e o 4 fecham o caminho e abrem
# uma escolha única). Os kits de `BUILD_KITS` são da regra de antes (cada talento repetido somava inteiro e as seis escolhas já
# valiam no nível 60): o triângulo medido com eles não é o do jogo. `tree_kit` gasta os pontos como os bichinhos de verdade
# (10/12/2026: um talento até fechar o caminho, os pontos que sobram no próximo), na ordem de `TREE_ORDER`. A Ponta da Lança
# (11/12/2026: a fresta do crítico, a resposta do golpe ao tanque) entra como o terceiro do golpe, depois do Firme e do Duplo
TREE_ORDER = {"golpe": ("firme", "duplo", "ponta_lanca", "letal", "certeiro", "sangria", "impeto", "aguia", "ritmo_caca", "talho_rapido"),
              "tanque": ("casca", "vigor", "espinhos", "provocar", "gelo", "pedra", "aparo", "retomada", "guarda_arcana"),
              "arcano": ("canalizar", "brilho", "eco_arcano", "foco", "selo_arcano", "fresta_arcana", "vastidao", "alento_arcano", "elemento",
                         "transbordo")}
# "elemento": o talento do elemento do bichinho (a Maré cheia na maré, o Fogo vivo na brasa...), o nono do arcano. Até 11/12/2026
# a régua não tinha: o arcano do 400 deixava 8 dos 80 pontos sem gastar (o dono: "acho que o arcano tá com talentos a menos"),
# e os arcanos de verdade gastam todos (o #72 tem o Fogo vivo no V). A Fresta Arcana (11/12/2026, o décimo do arcano) entra
# como o sexto, depois do Selo: a peça contra o tanque, que o arcano pega quando o núcleo fecha; o Transbordo fica por último
ELEMENT_TALENT = {spec["element"]: key for key, spec in petpower.TALENTS.items() if spec.get("element")}
# O suporte fecha os oito talentos (72 pontos); os oito restantes no teto entram no Firme.
TREE_ORDER["suporte"] = (*petsupport.TALENTS, "firme")
SUPPORT_PATHS = ("dupla_confianca", "cupula_emergencia", "tomar_frente", "tita", "mare_socorro", "ultimo_de_pe")
TREE_ATTR = {"suporte": "aid_force", "golpe": "forca", "tanque": "vida", "arcano": "inteligencia"}  # onde vão os nós de atributo
TREE_STEPS = ("grau", "grau", "1", "grau", "2", "grau", "grau", "3", "4")  # o caminho de um talento até fechar
TREE_LEVELS = ((60, (280, "epico")), (120, (900, "epico")), (200, (800, "lendario")), (400, (1960, "lendario")))  # as faixas, com os itens de cada uma


def tree_order(build: str, element: str = "mare") -> tuple:
    """A ordem de `TREE_ORDER` com o talento do elemento no lugar de "elemento" (sem ele no elemento que não tem)."""
    return tuple(ELEMENT_TALENT.get(element) if k == "elemento" else k for k in TREE_ORDER[build] if k != "elemento" or element in ELEMENT_TALENT)


def tree_kit(build: str, level: int, first: str | None = None, skip: tuple = (), element: str = "mare") -> dict:
    """O kit de `build` no nível `level` pela árvore: os pontos gastos na ordem de `TREE_ORDER` (com `first` na frente: a revisão
    dos talentos; sem os de `skip`: o quanto cada um pesa no galho), e as escolhas únicas de `BUILD_KITS`, que valem uma por
    caminho fechado. O bichinho é do `element`; o talento de um elemento só (o Fogo vivo, a Maré cheia...) em `first` leva o
    elemento dele, e os talentos dos outros elementos ficam de fora."""
    if first and petpower.TALENTS[first].get("element"):
        element = petpower.TALENTS[first]["element"]
    own = tree_order(build, element)
    order = ((first,) if first else ()) + tuple(k for k in own if k != first and k not in skip
                                                 and petpower.TALENTS[k].get("element", element) == element)
    points, talents, gates = pettalents.earned(level), [], {}
    for key in order:
        for step in TREE_STEPS:
            if not points:
                break
            if step == "grau":
                talents.append(key)
            else:
                gates.setdefault(key, {})[step] = TREE_ATTR[petpower.TALENTS[key]["build"]]
            points -= 1
    variants = {key: next(iter(options)) for key, options in pettalents.VARIANTS.items() if talents.count(key) == 5}
    return {"talents": tuple(talents), "talent_tree": pettalents.new_tree() | {"gates": gates, "variants": variants},
            "paths": SUPPORT_PATHS if build == "suporte" else BUILD_KITS[build]["paths"],
            "element": element}


def make(seed: int, element: str = "mare", level: int = 30, build: str = "equilibrado", paths: tuple = (), talents: tuple = (),
         gear: tuple | None = None, element2: str | None = None, bonds: dict | None = None, mood: float = .5, relic: tuple | None = None,
         rivals: dict | None = None, talent_tree: dict | None = None, unique: str | None = None, learned: dict | None = None):
    """Um bichinho de mentira: as forças do nível e do treino, as escolhas, os talentos e, em `gear`, o nível e a raridade
    dos seis itens. `mood` espalha o que a rede aprendeu (0: nada; 1: muito), para os jeitos variarem como na vida; `learned`
    dá o que ela aprendeu, ligação por ligação (a régua da personalidade, `bichinho_matriz.py`). Com `unique` (uma chave de
    `petunique.UNIQUES`), a peça daquele tipo vira o lendário único (a regra dele vale)."""
    stats = {s: 15 + pet.level_gain("comum", level) for s in pet.STATS}  # o começo de 15 e o que os níveis dão (pela fase)
    for s, k in BUILDS[build].items():
        stats[s] += round(k * level)
    st = pet._fresh(stats, NOW, seed)
    rng = random.Random(seed)
    drawn = {f"{a}>{b}": round(rng.uniform(-mood, mood), 3) for a, b in petbrain.PLASTIC
             if b in petbrain.FIGHT and a not in petbrain.LATE and rng.random() < .5}
    # as ligações das populações que entraram depois (a ocasião da v2, `petbrain.LATE`) sorteiam à parte: sem isso, ligar a v2
    # trocava os itens de todo bichinho da régua (a mesma `rng` sorteia as sementes dos itens logo abaixo), e o "antes e depois"
    # media outro bichinho, não a regra nova (21/12/2026: na régua dos chefões, o arcano ganhava +24% e o golpe −6% só disso)
    late = random.Random(f"{seed}:late")
    drawn |= {f"{a}>{b}": round(late.uniform(-mood, mood), 3) for a, b in petbrain.PLASTIC
              if b in petbrain.FIGHT and a in petbrain.LATE and late.random() < .5}
    learned = drawn if learned is None else learned
    if pettalents.v2():  # com a v2, os talentos que saíram viram o que os absorveu, como na conversão de cada árvore viva
        # (`pettalents._to_v2`): sem isso, o kit da régua com o Brilho levava o Brilho inteiro por cima do Canalizar que já o tem
        talents = tuple(t for t in (pettalents.current(k) for k in talents) if t)
    st.update(xp=pet.xp_for(level), food=80.0, joy=80.0, energy=90.0, health=100.0, element2=element2, talents=list(talents),
              paths={str(10 * (i + 1)): p for i, p in enumerate(paths) if p}, learned=learned, bonds=bonds or {}, rivals=rivals or {})
    if talent_tree is not None:
        st["talent_tree"] = talent_tree
    row = {"id": seed, "user_id": seed, "name": f"P{seed}", "element": element, "seed": seed}
    items = []
    if gear:  # (o nível, a raridade[, a qualidade de todos os atributos do lendário, e o refino])
        lvl, rarity, *more = gear
        quality, refine = (more + [None, 0])[:2]
        for k, kind in enumerate(petgear.KINDS):
            items.append({"id": seed * 10 + k, "kind": kind, "shape": 0, "rarity": rarity, "level": lvl, "element": None,
                          "seed": rng.randrange(2 ** 31), "pet_id": seed, "refine": refine,
                          "quality": json.dumps(dict.fromkeys(pet.STATS, quality)) if quality is not None else None})
    if unique:
        kind = petunique.UNIQUES[unique]["kind"]
        for it in items:
            if it["kind"] == kind:
                it.update(rarity="lendario", effect=unique)
    if relic:  # `relic`: (o efeito, as estrelas), no sétimo lugar
        items.append({"id": seed * 10 + 9, "kind": petgear.RELIC, "shape": 0, "rarity": "lendario", "level": 650, "element": None,
                      "seed": seed, "pet_id": seed, "effect": relic[0], "refine": relic[1], "source": "covil"})
    return row, st, items


def fight(specs: list[dict], k: int, limit: float = petarena.TIME, hunt: bool = True) -> dict:
    """Uma luta como a do jogo, até sobrar um: o primeiro desafia o segundo (com `hunt`) ou a rodada da arena, sem desafio
    (sem `hunt`). O tempo anda de três em três horas, para o tempo do lugar variar."""
    now = NOW + k * 3 * 3600
    fighters = [petarena.fighter(*make(**{x: v for x, v in s.items() if x != "spice"}), now) for s in specs]
    for f, s in zip(fighters, specs):  # `spice`: outra fração do tempero do arcano (só para quem pende para o arcano)
        if "spice" in s and f["spice"]:
            f["spice"] = s["spice"] if s["spice"] is not None else f["spice"]
    side = petarena.pacts(fighters, k, (0, 1) if hunt else None)
    winners, rp = petarena.brawl(fighters, side, now, k, limit, last=True, hunt=hunt)
    stances: Counter = Counter()  # o tempo em cada jeito, somado de todos
    for i in range(len(fighters)):
        mine = [s for s in rp["stances"] if s[1] == i]
        end = next((d[0] for d in rp["downs"] if d[1] == i), rp["time"])
        for a, b in zip(mine, mine[1:] + [[end, i, None]]):
            stances[a[2]] += max(0.0, min(b[0], end) - a[0])
    return {"winners": winners, "time": rp["time"], "powers": Counter(p[1] for p in rp["powers"]), "combos": len(rp["combos"]),
            "stances": stances, "hp": [round(h / m, 2) for h, m in zip(rp["hp"], rp["hp_max"])], "hp_max": rp["hp_max"],
            "shots": len(rp["shots"]), "fx": Counter(m[2] for m in rp["fx"]), "side": side, "breaks": len(rp["breaks"]),
            "closed": rp["time"] > limit}


def pacts_with(fighters: list[dict], k: int, care: float) -> list[int]:
    """As alianças da rodada; com `care`, todos com o carinhoso no máximo (o pior caso para a mesma aliança repetir)."""
    if not care:
        return petarena.pacts(fighters, k, None)
    real = pet.personality
    pet.personality = lambda seed, state: {**real(seed, state), "carinhoso": care, "valente": 0.0}
    try:
        return petarena.pacts(fighters, k, None)
    finally:
        pet.personality = real


def _pace(job):
    """Um ciclo da arena contínua, como `pet._round`, com a vida de todos vezes `hp`; devolve o ritmo (`pet.arena_pace`)."""
    specs, k, hp = job
    now = NOW + k * 3 * 3600
    fighters = [petarena.fighter(*make(**dict(s, seed=1000 + 7 * k + i)), now) for i, s in enumerate(specs)]
    for f in fighters:
        f["hp_max"] = round(f["hp_max"] * hp)
    side = petarena.pacts(fighters, k, None)
    _, rp = petarena.brawl(fighters, side, now, k, limit=pet.ROUND_FIGHT, last=True, hunt=False, respawn=pet.RESPAWN)
    return pet.arena_pace(rp, len(fighters))


def _run(job):
    specs, k, *limit = job
    return fight(specs, k, *limit)


def battery(pool, specs: list[dict], n: int, swap: bool = True) -> dict:
    """`n` lutas de `specs[0]` contra `specs[1]`; com `swap`, metade com os papéis trocados (quem desafia) e as sementes
    novas a cada luta. Devolve quanto o primeiro vence e como a luta correu."""
    jobs = []
    for k in range(n):
        s = [dict(x, seed=x.get("seed", 1) * 1000 + k * 7 + i) for i, x in enumerate(specs)]
        if swap and k % 2:
            s[0], s[1] = s[1], s[0]
        jobs.append((s, k))
    out = list(pool.map(_run, jobs))
    wins = 0
    for k, r in enumerate(out):
        first = 1 if swap and k % 2 else 0
        wins += first in r["winners"]
    return {"win": wins / n, "time": statistics.median(r["time"] for r in out), "time_max": max(r["time"] for r in out),
            "timeout": sum(r["closed"] for r in out) / n,
            "powers": statistics.mean(sum(r["powers"].values()) / len(specs) for r in out),
            "combos": statistics.mean(r["combos"] for r in out), "stances": sum((r["stances"] for r in out), Counter()),
            "fx": sum((r["fx"] for r in out), Counter()), "hp_max": out[0]["hp_max"]}


def line(label: str, r: dict) -> str:
    st = r["stances"]
    total = sum(st.values()) or 1
    mix = " ".join(f"{k[:3]} {st[k] / total:.0%}" for k in petarena.STANCES if st[k])
    return (f"{label:<38} vence {r['win']:5.0%} · {r['time']:5.1f}s (máx {r['time_max']:.0f}, a areia fechou {r['timeout']:.0%})"
            f" · poderes {r['powers']:.1f} · combos {r['combos']:.1f} · {mix}")


def support_match(job):
    """Times do mesmo nível e equipamento, com lados fixados para medir a ajuda durante a aliança."""
    level, gear, roles, k = job
    training = {"golpe": "forte", "arcano": "sabio", "tanque": "tanque", "suporte": "equilibrado"}
    half = len(roles) // 2
    fighters = []
    wheel = list(pet.WHEEL)
    now = NOW + k * 3 * 3600
    for i, role in enumerate(roles):
        element = wheel[(k + i % half) % len(wheel)]
        kit = tree_kit(role, level, element=element)
        trained = make(7 * k + i + 1, level=level, gear=gear, build=training[role], **kit)
        fighters.append(petarena.fighter(*trained, now))
    if k % 2:
        fighters = fighters[half:] + fighters[:half]
    side = [0] * half + [1] * half
    winners, replay = petarena.brawl(fighters, side, now, k, last=half == 1)
    return side[winners[0]] == k % 2, bool(replay.get("support")), replay["time"]


def support_battery(pool, n):
    """O 1×1 contra o triângulo e as mesmas duplas trocando um dos integrantes."""
    for level, gear in TREE_LEVELS:
        cases = [("suporte", rival) for rival in ("golpe", "tanque", "arcano")]
        if level in (120, 400):
            cases.extend((first, "golpe", "tanque", "arcano") for first in ("golpe", "suporte"))
            cases.append(("suporte", "suporte", "tanque", "arcano"))
            cases.extend((first, "arcano", "golpe", "tanque") for first in ("golpe", "suporte"))
        for roles in cases:
            rows = list(pool.map(support_match, ((level, gear, roles, k) for k in range(n))))
            wins, help_count, times = zip(*rows)
            half = len(roles) // 2
            pair = " + ".join(roles[:half]) + " contra " + " + ".join(roles[half:])
            print(f"Nível {level}, {pair}: {sum(wins)}/{n} vitórias, {sum(help_count)} lutas com ajuda, "
                  f"duração mediana {statistics.median(times):.1f} s", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("only", nargs="*")
    ap.add_argument("--lutas", type=int, default=40)
    ap.add_argument("--procs", type=int, default=8)
    a = ap.parse_args()
    n = a.lutas
    want = lambda name: not a.only or name in a.only  # noqa: E731
    with ProcessPoolExecutor(a.procs) as pool:
        if "suporte" in a.only:
            support_battery(pool, n)
        if want("espelho"):
            print("== dois iguais (a semente muda o temperamento)")
            for level in (3, 15, 30, 60, 90):
                r = battery(pool, [{"level": level}, {"level": level}], n, swap=False)
                print(line(f"nível {level} (vida {r['hp_max'][0]})", r))
            r = battery(pool, [{"level": 30, "gear": (90, "raro")}, {"level": 30, "gear": (90, "raro")}], n, swap=False)
            print(line("nível 30 com itens 90 raros", r))
            r = battery(pool, [{"level": 70, "gear": (280, "epico")}, {"level": 70, "gear": (280, "epico")}], n, swap=False)
            print(line("nível 70 com itens 280 épicos", r))
        if want("qualidade"):
            print("== a qualidade dos atributos do lendário (nível 90, seis lendários no 900, +15; o primeiro contra o segundo)")
            for a_q, b_q in ((100, 50), (50, 0), (100, 0), (75, 50)):
                for build in ("equilibrado", "forte"):
                    specs = [{"level": 90, "build": build, "gear": (900, "lendario", q, 15)} for q in (a_q, b_q)]
                    print(line(f"{a_q} contra {b_q} ({build})", battery(pool, specs, n)))
        if want("nivel"):
            print("== o nível")
            for level, gap in ((5, 3), (15, 5), (30, 5), (30, 10), (30, 20), (60, 10)):
                print(line(f"{level + gap} contra {level}", battery(pool, [{"level": level + gap}, {"level": level}], n)))
        if want("kit"):
            print("== o que cada elemento faz sozinho (contra um sem elemento, nível 30; e em quatro, todos contra todos)")
            for el in pet.WHEEL:
                print(line(f"{el} contra neutro", battery(pool, [{"element": el}, {"element": "neutro"}], n)))
        if want("elemento"):
            print("== o elemento (o primeiro vence o segundo)")
            for strong, weak in (("mare", "brasa"), ("brasa", "folha"), ("folha", "rocha"), ("rocha", "raio"), ("raio", "mare"), ("sombra", "sombra")):
                print(line(f"{strong} contra {weak}", battery(pool, [{"element": strong}, {"element": weak}], n)))
            print(line("mare+brasa(2º) contra folha", battery(pool, [{"element": "mare", "element2": "brasa"}, {"element": "folha"}], n)))
            print(line("mare 25 contra brasa 30", battery(pool, [{"element": "mare", "level": 25}, {"element": "brasa"}], n)))
        if want("treino"):
            print("== o jeito de treinar (nível 30)")
            names = list(BUILDS)
            for i, x in enumerate(names):
                for y in names[i + 1:]:
                    print(line(f"{x} contra {y}", battery(pool, [{"build": x}, {"build": y}], n)))
        if want("escolha"):
            print("== as escolhas únicas (nível 60, o resto igual)")
            for tier, spec in petpower.PATHS.items():
                opts = list(spec["options"])
                for i, x in enumerate(opts):
                    for y in opts[i + 1:]:
                        base = {"level": 60}
                        r = battery(pool, [dict(base, paths=(x,)), dict(base, paths=(y,))], n)
                        print(line(f"{tier}: {x} contra {y}", r))
        if want("talento"):
            print("== os talentos (nível 30: seis talentos contra nenhum)")
            for t in petpower.TALENTS:
                el = petpower.TALENTS[t].get("element") or "mare"
                r = battery(pool, [{"element": el, "talents": (t, t)}, {"element": el}], n)
                print(line(f"{t} II", r))
            r = battery(pool, [{"talents": ("duplo", "foco", "brilho", "impeto", "aguia", "certeiro")}, {}], n)
            print(line("seis talentos contra nenhum", r))
        if want("itens"):
            print("== o equipamento (nível 30)")
            for gear in ((30, "comum"), (90, "raro"), (90, "epico"), (90, "lendario"), (200, "epico")):
                print(line(f"itens {gear[0]} {gear[1]} contra nada", battery(pool, [{"gear": gear}, {}], n)))
            print(line("itens 90 lendários contra 90 raros", battery(pool, [{"gear": (90, "lendario")}, {"gear": (90, "raro")}], n)))
            print(line("nível 30 + itens 90 contra nível 45", battery(pool, [{"gear": (90, "raro")}, {"level": 45}], n)))
        if want("reliquia"):
            print("== as relíquias (nível 60, o arquétipo de cada uma, itens 280 épicos): a lendária da Rainha das Doze contra a melhor de chefão do estilo")
            for build, legend, best in (("tanque", "escama", "golem"), ("tanque", "escama", "mamute"), ("golpe", "garra", "sombra"),
                                        ("golpe", "garra", "escorpiao"), ("arcano", "olho", "grifo"), ("arcano", "olho", "devoradorrei")):
                base = dict(level=60, gear=(280, "epico"), **BUILD_KITS[build])
                for stars in (1, 5):
                    r = battery(pool, [dict(base, relic=(legend, stars)), dict(base, relic=(best, 5))], n)
                    print(line(f"{legend} {stars}★ contra {best} 5★", r))
                r = battery(pool, [dict(base, relic=(best, 5)), base], n)
                print(line(f"{best} 5★ contra nenhuma", r))
        if want("build"):
            print("== os arquétipos (nível 60, as mesmas forças; talentos e escolhas de cada um)")
            for name, (x, y) in {"tanque contra golpe": ("tanque", "golpe"), "tanque contra arcano": ("tanque", "arcano"),
                                 "golpe contra arcano": ("golpe", "arcano"), "tanque contra nada": ("tanque", None),
                                 "golpe contra nada": ("golpe", None), "arcano contra nada": ("arcano", None)}.items():
                r = battery(pool, [dict(level=60, **BUILD_KITS[x]), dict(level=60, **(BUILD_KITS[y] if y else {}))], n)
                print(line(name, r))
        if want("arvore"):
            print("== o triângulo pela árvore de talentos (o kit de `tree_kit`, as mesmas forças, os itens de cada faixa): o primeiro vence o segundo")
            for level, gear in TREE_LEVELS:
                cells = []
                for x, y in (("tanque", "golpe"), ("golpe", "arcano"), ("arcano", "tanque")):
                    r = battery(pool, [dict(level=level, gear=gear, **tree_kit(x, level)), dict(level=level, gear=gear, **tree_kit(y, level))], n)
                    cells.append(f"{x} > {y} {r['win']:4.0%} ({r['time']:3.0f} s)")
                print(f"   nível {level:3} ({pettalents.earned(level):2} pontos, itens {gear[0]} {gear[1]}): " + " · ".join(cells))
        if "triangulo" in a.only:  # só pedindo: o triângulo peça a peça (10/12/2026, a rodada do motor único)
            print("== o triângulo peça a peça (nível 60, as mesmas forças): a vitória do primeiro com o kit inteiro e sem cada")
            print("   peça de um dos dois; a peça que mais mexe é a que decide o par (o arcano vence o tanque e perde do golpe)")
            for x, y in (("golpe", "arcano"), ("tanque", "golpe"), ("tanque", "arcano")):
                base = battery(pool, [dict(level=60, **BUILD_KITS[x]), dict(level=60, **BUILD_KITS[y])], n)["win"]
                print(f"{x} contra {y}: {base:.0%} com tudo")
                for who in (x, y):
                    kit, cells = BUILD_KITS[who], []
                    for i, path in enumerate(kit["paths"]):
                        cut = dict(kit, paths=tuple("" if j == i else p for j, p in enumerate(kit["paths"])))
                        r = battery(pool, [dict(level=60, **(cut if who == x else BUILD_KITS[x])), dict(level=60, **(cut if who == y else BUILD_KITS[y]))], n)
                        cells.append(f"{path} {r['win'] - base:+.0%}")
                    for i, tal in enumerate(dict.fromkeys(kit["talents"])):
                        cut = dict(kit, talents=tuple(t for t in kit["talents"] if t != tal))
                        r = battery(pool, [dict(level=60, **(cut if who == x else BUILD_KITS[x])), dict(level=60, **(cut if who == y else BUILD_KITS[y]))], n)
                        cells.append(f"{tal} {r['win'] - base:+.0%}")
                    print(f"   sem cada peça do {who}: " + " · ".join(cells))
        if want("tempero"):
            print("== o tempero do arcano na arena (nível 60, o arcano da maré com cada segundo elemento; a vitória do arcano)")
            print("   o triângulo: o arcano vence o tanque e perde do golpe; sem segundo elemento é a linha de base")
            for spice in (0.0, None, .5):  # None: a regra de hoje (`petarena.SPICE`, com o peso de cada elemento)
                cells = []
                for foe in ("tanque", "golpe", "arcano"):
                    wins = []
                    for second in ("brasa", "folha", "raio", "sombra", "rocha"):
                        me = dict(level=60, element="mare", element2=second, spice=spice, **BUILD_KITS["arcano"])
                        wins.append(battery(pool, [me, dict(level=60, element="mare", **BUILD_KITS[foe])], n)["win"])
                    cells.append(f"{foe} {statistics.mean(wins):4.0%} ({min(wins):.0%} a {max(wins):.0%})")
                print(("o de hoje" if spice is None else f"tempero {spice:4.0%}").ljust(14) + " · contra " + " · ".join(cells))
            for second in ("brasa", "folha", "raio", "sombra", "rocha"):
                me = dict(level=60, element="mare", element2=second, **BUILD_KITS["arcano"])
                r = [battery(pool, [me, dict(level=60, element="mare", **BUILD_KITS[foe])], n)["win"] for foe in ("tanque", "golpe")]
                print(f"   o de hoje ({petarena.SPICE_EL.get(second, petarena.SPICE):.0%}), segundo {second}".ljust(36) + f" · contra o tanque {r[0]:4.0%} · contra o golpe {r[1]:4.0%}")
        if want("inverte"):
            print("== o par invertido (o Elixir do avesso, 24/11/2026): a vitória de a+b e de b+a contra os seis elementos,")
            print("   nível 60, o mesmo arquétipo dos dois lados (o rival sem segundo elemento); a diferença é o que a troca rende")
            for build in ("arcano", "golpe", "tanque"):
                lead: dict = {}
                for i, e1 in enumerate(pet.WHEEL):
                    for e2 in pet.WHEEL[i + 1:]:
                        wr = {}
                        for x, y in ((e1, e2), (e2, e1)):
                            me = dict(level=60, element=x, element2=y, **BUILD_KITS[build])
                            wr[x] = statistics.mean(battery(pool, [me, dict(level=60, element=foe, **BUILD_KITS[build])], n)["win"] for foe in pet.WHEEL)
                            lead.setdefault(x, []).append(wr[x])
                        print(f"   {build:7} {e1}+{e2} {wr[e1]:4.0%} · {e2}+{e1} {wr[e2]:4.0%} · a diferença {abs(wr[e1] - wr[e2]):4.0%}")
                print(f"   {build:7} a média de quem lidera: " + " · ".join(f"{e} {statistics.mean(v):.0%}" for e, v in lead.items()))
        if want("ritmo"):
            print("== o ritmo da arena contínua (o ciclo de verdade: volta em 10 s, a areia fecha no fim; a régua de")
            print("   scripts/bichinho_arena_dia.py): quanto dura uma vida e quando cai o primeiro, com a vida de hoje e com mais")
            groups = {
                "4 do nível 30": [dict(level=30, element=e, **BUILD_KITS[b]) for e, b in (("brasa", "tanque"), ("mare", "golpe"), ("raio", "arcano"), ("folha", "golpe"))],
                "4 do nível 60, itens 280 épicos": [dict(level=60, element=e, gear=(280, "epico"), **BUILD_KITS[b]) for e, b in (("brasa", "tanque"), ("mare", "golpe"), ("raio", "arcano"), ("folha", "golpe"))],
                "4 do nível 120, itens 900 épicos": [dict(level=120, element=e, gear=(900, "epico"), **BUILD_KITS[b]) for e, b in (("brasa", "tanque"), ("mare", "golpe"), ("raio", "arcano"), ("folha", "golpe"))],
                "como a produção: 20, 90, 125 e 238": [dict(level=20, element="brasa", gear=(240, "raro")), dict(level=90, element="brasa", gear=(300, "epico"), **BUILD_KITS["golpe"]),
                                                       dict(level=125, element="rocha", gear=(780, "epico"), **BUILD_KITS["tanque"]), dict(level=238, element="raio", gear=(1960, "lendario"), **BUILD_KITS["golpe"])],
            }
            for hp in (1.0, 1.5, 2.0, 3.0):
                for label, specs in groups.items():
                    out = list(pool.map(_pace, [(specs, k, hp) for k in range(max(8, n // 4))]))
                    lives = [x["life"] for x in out if x["life"]]
                    firsts = [x["first"] for x in out if x["downs"]]
                    print(f"   vida x{hp:<3} {label:36} uma vida {statistics.median(lives) if lives else 0:5.1f} s · o primeiro cai em "
                          f"{statistics.median(firsts) if firsts else 0:5.1f} s · {statistics.median(x['downs'] for x in out):3.0f} quedas por ciclo")
        if want("grupo"):
            print("== em grupo (nível 30)")
            pair = {"1": {"name": "?", "combos": 40}}
            a2 = [{"seed": 1, "element": "mare", "bonds": {"2": {"name": "?", "combos": 40}}}, {"seed": 3, "element": "raio"},
                  {"seed": 2, "element": "brasa", "bonds": pair}]
            jobs = [([dict(s, seed=s["seed"]) for s in a2], k) for k in range(n)]
            out = list(pool.map(_run, jobs))
            print(f"{'dupla com laço contra um':<38} vence {sum(0 in r['winners'] for r in out) / n:5.0%}"
                  f" · {statistics.median(r['time'] for r in out):5.1f}s · combos {statistics.mean(r['combos'] for r in out):.1f}")
            four = [{"seed": 1, "element": "mare"}, {"seed": 2, "element": "brasa"}, {"seed": 3, "element": "folha"}, {"seed": 4, "element": "raio"}]
            jobs = [([dict(s, seed=s["seed"] * 100 + k) for s in four], k) for k in range(n)]
            out = list(pool.map(_run, jobs))
            print(f"{'quatro, todos contra todos':<38} quem desafia vence {sum(0 in r['winners'] for r in out) / n:4.0%}"
                  f" · {statistics.median(r['time'] for r in out):5.1f}s · poderes {statistics.mean(sum(r['powers'].values()) / 4 for r in out):.1f}")
        if want("rancor"):
            print("== o rancor: um campeão contra cinco que perderam dele (a dívida em derrotas a mais), todos contra todos, aliança sem teto")
            for level, top in ((30, 45), (30, 60), (30, 90)):
                for debt in (0, 1, 2, 4):
                    jobs = []
                    for k in range(n):
                        champ = 7000 + k
                        owe = {str(champ): {"name": "Campeão", "lost": debt, "won": 0}} if debt else {}
                        specs = [{"seed": champ, "level": top, "element": "brasa", "build": "forte"}]
                        specs += [{"seed": 8000 + k * 10 + i, "level": level, "element": pet.WHEEL[(i + k) % len(pet.WHEEL)], "rivals": owe} for i in range(5)]
                        jobs.append((specs, k, petarena.TIME, False))
                    out = list(pool.map(_run, jobs))
                    gang = sum(any(0 not in g and len(g) >= 3 for g in petarena.allies(r["side"])) for r in out) / n
                    print(f"campeão nível {top} contra cinco do {level}, dívida {debt}".ljust(52)
                          + f" · o campeão vence {sum(0 in r['winners'] for r in out) / n:4.0%}"
                          + f" · {statistics.median(r['time'] for r in out):5.1f}s (máx {max(r['time'] for r in out):.0f})"
                          + f" · bando de 3+ sem ele {gang:4.0%}")
        if want("royale"):
            print("== a rodada da arena: todos contra todos até sobrar um, sem desafio (adultos iguais; as alianças sorteadas)")
            for level in (30, 60):
                for size in (3, 4, 6):
                    jobs = [([{"seed": (i + 1) * 1000 + k, "level": level, "element": pet.WHEEL[(i + k) % len(pet.WHEEL)]}
                              for i in range(size)], k, petarena.TIME, False) for k in range(n)]
                    out = list(pool.map(_run, jobs))
                    seats = Counter(w for r in out for w in r["winners"])
                    share = " ".join(f"{seats[i] / n:.0%}" for i in range(size))
                    pacted = sum(bool(petarena.allies(r["side"])) for r in out) / n
                    print(f"nível {level}, {size} na areia".ljust(24)
                          + f" · {statistics.median(r['time'] for r in out):5.1f}s (máx {max(r['time'] for r in out):.0f})"
                          + f" · a areia fechou {sum(r['closed'] for r in out) / n:4.0%} · com aliança {pacted:4.0%}"
                          + f" · cada lugar vence {share}")
            print("== as alianças, rodada após rodada (os mesmos bichinhos, adultos; a última aliança fica guardada)")
            for size in (3, 4, 6):
                for care in (0.0, 1.0):
                    rounds, same, any_pact, pairs = 60, 0, 0, Counter()
                    people = [make(seed=50 + i, level=30) for i in range(size)]
                    for _, st, _ in people:
                        st["pact"] = None
                    prev = None
                    for k in range(rounds):
                        fs = [petarena.fighter(r, st, it, NOW) for r, st, it in people]
                        side = pacts_with(fs, k, care)
                        now_pairs = frozenset(frozenset(g) for g in petarena.allies(side))
                        any_pact += bool(now_pairs)
                        same += bool(now_pairs) and now_pairs == prev
                        pairs.update(now_pairs)
                        prev = now_pairs
                        for i, (r, st, _) in enumerate(people):
                            st["pact"] = [fs[j]["row"]["id"] for g in petarena.allies(side) if i in g for j in g if j != i] or None
                    print(f"{size} na areia, {'todos carinhosos' if care else 'temperamento da semente'}".ljust(40)
                          + f" · com aliança {any_pact / rounds:4.0%} · a mesma da rodada de antes {same / max(1, any_pact):4.0%}"
                          + f" · duplas diferentes {len(pairs)} · a mais comum {max(pairs.values(), default=0) / max(1, any_pact):4.0%}")


if __name__ == "__main__":
    main()
