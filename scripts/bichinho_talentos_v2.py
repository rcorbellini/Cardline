"""A régua da revisão dos talentos (o pedido do dono de 14/12/2026, `docs/bichinho-talentos-v2.md`): o quanto cada build tem
identidade, medido no jogo de verdade (o lutador único e a arena), antes e depois da proposta.

O dono (14/12/2026): o golpe "precisa atacar muito rápido e ser single target, dano expressivo de crítico, sendo atacante range
em sua maioria e sofre com muita defesa ou esquiva"; o arcano "precisa soltar muita magia em área, sendo range [...] dano
contra bichos que têm muita defesa, mas sofrem com imunidade ou alta resistência ao elemento"; o tanque "precisa resistir
muito e puxar os bichos pra ele, seu dano vem de itens que mudam o dano com base em defesa / reflexo [...] sofre pra matar
bichos que curam ou têm muita vida".

As partes (o bichinho de mentira de `arena_balance.make`, o kit pela árvore de `arena_balance.tree_kit`, as mesmas forças):

- `ficha`: os números da luta de cada build em cada faixa (o ritmo, o alcance, o crítico, a garra, o golpe, o poder, a vida, a
  defesa, a guarda): o quanto as builds se separam na ficha;
- `identidade`: a arena de seis (dois de cada build, elementos sorteados), como a Noite: de onde vem o dano de cada build (o
  golpe, o crítico, o poder, os espinhos, o fogo e a ferida), quantos o poder pega, a distância de cada golpe ÷ o alcance de
  quem bate, os poderes por minuto, quem atrai os golpes (a parte dos golpes recebidos) e os abates;
- `peso`: o galho inteiro no 400 sem cada talento (os pontos dele ficam sem gastar), contra os dois arquétipos do triângulo;
- `muro`: o muro de cada build (sozinho, o item de cada faixa) em cada lugar: quem a defesa favorece onde (o blindado, o
  esquivo, a cura, a vida grande);
- `escolha` (com `--v2`): a segunda técnica, a decisão da rede contra o acaso (a mesma luta com a rede e com a moeda).

Com `--v2`, a proposta (`cardline/petskills.py`, desligada no jogo) entra por cima, só nesta rodada.

    PYTHONPATH=. python scripts/bichinho_talentos_v2.py ficha identidade
    PYTHONPATH=. python scripts/bichinho_talentos_v2.py peso --lutas 120
    PYTHONPATH=. python scripts/bichinho_talentos_v2.py identidade muro --v2
"""

from __future__ import annotations

import argparse
import math
import random
import statistics
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import arena_balance as AB  # noqa: E402
import bichinho_muro as MU  # noqa: E402

from cardline import pet, petarena, petdefense, petpower, pettalents  # noqa: E402

BUILDS3 = ("golpe", "arcano", "tanque")
FOES = {"golpe": ("tanque", "arcano"), "arcano": ("golpe", "tanque"), "tanque": ("arcano", "golpe")}  # a primeira vence: perde; a segunda: vence
KIND = {0: "golpe", 1: "crítico", 2: "poder", 4: "fogo/ferida", 5: "combo", 6: "salto", 8: "guardado", 9: "espinhos"}
V2: tuple = ()  # as peças do protótipo ligadas (`--v2`, `--pecas`)
TUNE: dict = {}


def setup(pieces: tuple, tune: dict) -> None:
    global V2, TUNE
    V2, TUNE = tuple(pieces), dict(tune)
    if V2:
        from cardline import petskills
        petskills.enable(tuple(x for x in V2 if x in petskills.PIECES))
        petpower.V2.update({k: v for k, v in TUNE.items() if k != "_mexe"})
        if "resist" in V2:
            petpower.V2.setdefault("resist", .8)
    if "tira" in TUNE:
        petpower.V2["tira"] = TUNE["tira"]
    for key, field, value in TUNE.get("_mexe", ()):
        petpower.TALENTS[key]["mod"][field] = value


def _init(pieces: tuple, tune: dict) -> None:
    setup(pieces, tune)
    if tune.get("leva"):  # o muro com um jeito de leva só, em todas as levas que podem ter jeito (`petdefense.MODS`)
        key = tune["leva"]
        petdefense.MODS.clear()
        if key != "nenhum":
            petdefense.MODS[key] = {"blindado": {"label": "blindado", "from": 1, "armor": .2},
                                    "esquivo": {"label": "esquivo", "from": 1, "dodge": .15},
                                    "gigante": {"label": "gigante", "from": 1, "hp": 2.0, "speed": .8}}[key]


def kit(build: str, level: int, element: str, skip: tuple = ()) -> dict:
    if "pedras" in V2 or "fusoes" in V2:
        from cardline import petskills
        return petskills.tree_kit(build, level, element, skip)
    return AB.tree_kit(build, level, None, skip, element)


def sheet(build: str, level: int, gear: tuple, element: str = "mare") -> dict:
    r, st, it = AB.make(7, level=level, gear=gear, **kit(build, level, element))
    return petarena.fighter(r, st, it, AB.NOW)


def part_ficha(pool, a) -> None:
    print("\n== a ficha de cada build na arena (as mesmas forças; o elemento maré)")
    print(f"{'nível':>5} {'build':7} {'golpe/s':>7} {'alcance':>7} {'crítico':>7} {'+crít':>5} {'garra':>5} {'golpe':>8} {'poder':>8}"
          f" {'vida':>7} {'defesa':>6} {'guarda':>6} {'espinho':>7} {'raio':>5}")
    for level, gear in AB.TREE_LEVELS:
        for b in BUILDS3:
            f = sheet(b, level, gear)
            print(f"{level:5} {b:7} {f['rate']:7.2f} {f['reach']:7.1f} {petpower.crit(f["crit"], 100 * f.get("crit_band", 0.0)):7.0%} {f['critdmg']:5.2f} {f['every']:5d} {f['dmg']:8.0f}"
                  f" {f['splash']:8.0f} {f['hp_max']:7.0f} {f['armor']:6.0f} {f['guard']:6.2f} {f['thorns']:7.2f} {f['radius']:5.2f}")


def _six(job):
    """Uma rodada da arena de seis (dois de cada build), sem desafio, até sobrar um; a reprise vira a conta de cada build."""
    level, gear, k, _ = job
    rng = random.Random(k)
    els = [rng.choice(pet.WHEEL) for _ in range(6)]
    builds = ["golpe", "golpe", "arcano", "arcano", "tanque", "tanque"]
    now = AB.NOW + k * 3 * 3600
    fighters = [petarena.fighter(*AB.make(1000 + 7 * k + i, level=level, gear=gear, **kit(b, level, els[i])), now)
                for i, b in enumerate(builds)]
    side = petarena.pacts(fighters, k, None)
    winners, rp = petarena.brawl(fighters, side, now, k, petarena.TIME, last=True, hunt=False)
    out = {b: Counter() for b in BUILDS3}
    dists = {b: [] for b in BUILDS3}

    def where(i: int, t: float):
        keys = rp["tracks"][i]
        prev = keys[0]
        for key in keys:
            if key[0] > t:
                if key[0] == prev[0]:
                    return key[1], key[2]
                w = (t - prev[0]) / (key[0] - prev[0])
                return prev[1] + w * (key[1] - prev[1]), prev[2] + w * (key[2] - prev[2])
            prev = key
        return prev[1], prev[2]
    reach = [f["reach"] / max(1.0, max(g["reach"] for g in fighters) / petarena.ZOOM) for f in fighters]
    for t, i, j, dmg, kind in rp["shots"]:
        if i < 0 or kind in (3, 7, 10) or dmg <= 0:
            if kind == 3 and i >= 0:
                out[builds[i]]["errou"] += 1
            continue
        b = builds[i]
        out[b]["dano"] += dmg
        out[b]["k:" + KIND.get(kind, str(kind))] += dmg
        out[builds[j]]["levou"] += dmg
        if kind in (0, 1, 8):
            out[builds[j]]["golpes_levados"] += 1
            out[b]["golpes"] += 1
            (x1, y1), (x2, y2) = where(i, t), where(j, t)
            dists[b].append(math.hypot(x1 - x2, y1 - y2) / reach[i])
    for p in rp["powers"]:
        b = builds[p[1]]
        out[b]["poderes"] += 1
        out[b]["alvos"] += len(p[5])
    for tt, i, tech, n in rp.get("skills", ()):
        out[builds[i]]["tecnicas"] += 1
        out[builds[i]]["tec_alvos"] += n
    for t, i in rp["downs"]:
        out[builds[i]]["caiu"] += 1
    out[builds[winners[0]]]["venceu"] += 1
    life = {b: 0.0 for b in BUILDS3}
    for i, b in enumerate(builds):
        end = next((d[0] for d in rp["downs"] if d[1] == i), rp["time"])
        life[b] += end
    for b in BUILDS3:
        out[b]["tempo"] += life[b]
    return out, dists


def part_identidade(pool, a) -> None:
    print("\n== a identidade na arena de seis (2 golpes, 2 arcanos, 2 tanques; os elementos sorteados; até sobrar um)")
    levels = [x for x in AB.TREE_LEVELS if x[0] in a.niveis]
    for level, gear in levels:
        rows = list(pool.map(_six, [(level, gear, k, V2) for k in range(a.lutas)]))
        tot = {b: sum((r[0][b] for r in rows), Counter()) for b in BUILDS3}
        dists = {b: [d for r in rows for d in r[1][b]] for b in BUILDS3}
        print(f"\n-- nível {level} ({a.lutas} rodadas)")
        print(f"{'build':7} {'vence':>6} {'dano/s':>7} {'golpe':>6} {'crít':>6} {'poder':>6} {'espinho':>7} {'fogo/fer':>8} {'combo':>6}"
              f" {'alvos/poder':>11} {'poder/min':>9} {'dist÷alc':>8} {'atrai':>6} {'erra':>5}")
        hits_taken = sum(tot[b]["golpes_levados"] for b in BUILDS3) or 1
        for b in BUILDS3:
            c = tot[b]
            dmg = c["dano"] or 1
            share = lambda k: c["k:" + k] / dmg  # noqa: E731
            print(f"{b:7} {c['venceu'] / a.lutas:6.0%} {c['dano'] / max(1, c['tempo']):7.0f} {share('golpe') + share('guardado'):6.0%}"
                  f" {share('crítico'):6.0%} {share('poder'):6.0%} {share('espinhos'):7.0%} {share('fogo/ferida'):8.0%} {share('combo'):6.0%}"
                  f" {c['alvos'] / max(1, c['poderes']):11.2f} {60 * c['poderes'] / max(1, c['tempo']):9.1f}"
                  f" {statistics.median(dists[b]) if dists[b] else 0:8.2f} {c['golpes_levados'] / hits_taken:6.0%}"
                  f" {c['errou'] / max(1, c['errou'] + c['golpes']):5.0%}")


def _duel(job):
    specs, k = job[:2]
    return AB.fight(specs, k)


def wins(pool, x: str, y: str, level: int, gear: tuple, n: int, skip: tuple = ()) -> float:
    out = []
    els = pet.WHEEL
    each = max(2, n // len(els))
    for idx, el in enumerate(els):
        drop = tuple(AB.ELEMENT_TALENT.get(el) if s == "elemento" else s for s in skip)
        specs = [dict(level=level, gear=gear, seed=1 + 100 * idx, **kit(x, level, el, drop)),
                 dict(level=level, gear=gear, seed=1 + 100 * idx, **kit(y, level, el))]
        out.append(AB.battery(pool, specs, each)["win"])
    return statistics.mean(out)


def part_peso(pool, a) -> None:
    level, gear = AB.TREE_LEVELS[3]
    print(f"\n== o galho inteiro no {level} sem cada talento (os pontos ficam sem gastar), nos seis elementos, {a.lutas} lutas por par")
    for b in BUILDS3:
        lose, win = FOES[b]
        base = (wins(pool, b, lose, level, gear, a.lutas), wins(pool, b, win, level, gear, a.lutas))
        print(f"\n-- {b}: contra {lose} (deve perder) / contra {win} (deve vencer)")
        print(f"{'(o galho inteiro)':26} {base[0]:5.0%} / {base[1]:4.0%}")
        for key in AB.TREE_ORDER[b]:
            r = (wins(pool, b, lose, level, gear, a.lutas, (key,)), wins(pool, b, win, level, gear, a.lutas, (key,)))
            print(f"{'sem ' + key:26} {r[0]:5.0%} / {r[1]:4.0%}   ({100 * (r[0] - base[0]):+.0f} / {100 * (r[1] - base[1]):+.0f})")


def _wall(job):
    build, level, gear, place, el, _ = job
    r, st, it = AB.make(7, level=level, gear=gear, **kit(build, level, el))
    f = MU.fighter(r, st, it, AB.NOW, place)
    return build, place, el, MU.wall(place, f)


PLACES = ("praca", "dunas", "abismo", "cidadela", "geleira", "pantano")


def part_muro(pool, a) -> None:
    level, gear = next(x for x in AB.TREE_LEVELS if x[0] == a.niveis[0])
    print(f"\n== o muro de cada build sozinho no {level} (itens {gear[0]} {gear[1]}), a média geométrica de três elementos")
    els = ("brasa", "mare", "rocha")
    places = ("praca", "dunas", "abismo") if a.leva else PLACES
    jobs = [(b, level, gear, p, e, V2) for b in BUILDS3 for p in places for e in els]
    got = defaultdict(list)
    for b, p, e, w in pool.map(_wall, jobs):
        got[(b, p)].append(w)
    print(f"{'build':7} " + " ".join(f"{p:>9}" for p in places) + (f"   (as levas: {a.leva})" if a.leva else ""))
    for b in BUILDS3:
        print(f"{b:7} " + " ".join(f"{math.exp(statistics.mean(math.log(max(1, x)) for x in got[(b, p)])):9.0f}" for p in places))


SIDES = (("tanque", "golpe"), ("golpe", "arcano"), ("arcano", "tanque"))
TRIANGLE = {60: (.50, .85), 120: (.55, .85), 200: (.60, .85), 400: (.65, .80)}


def part_triangulo(pool, a) -> None:
    print(f"\n== o triângulo pela árvore ({'protótipo: ' + '+'.join(V2) if V2 else 'a de hoje'}), nos seis elementos, {a.lutas} lutas por par")
    for level, gear in [x for x in AB.TREE_LEVELS if x[0] in a.niveis]:
        w = [wins(pool, x, y, level, gear, a.lutas) for x, y in SIDES]
        low, high = TRIANGLE[level]
        ok = all(low <= x <= high for x in w)
        print(f"   nível {level:3}: tanque>golpe {w[0]:4.0%} · golpe>arcano {w[1]:4.0%} · arcano>tanque {w[2]:4.0%}   meta {low:.0%} a {high:.0%}  {'ok' if ok else 'FORA'}")


def _tech(job):
    """Uma rodada da arena de seis com a técnica, devolvendo quem venceu e as técnicas de cada build."""
    level, gear, k, mode = job
    from cardline import petpower as P
    P.V2["decide"] = mode
    out, _ = _six((level, gear, k, None))
    return out


def part_escolha(pool, a) -> None:
    """A rede contra a moeda: a mesma arena de seis, com a técnica decidida pela rede (com o sentido da ocasião), pela moeda (a
    mesma frequência), sempre que dá e nunca."""
    if "habilidades" not in V2:
        raise SystemExit("a parte `escolha` pede --v2 (as habilidades)")
    for level, gear in [x for x in AB.TREE_LEVELS if x[0] in a.niveis]:
        print(f"\n-- a técnica no nível {level}: a vitória de cada build na arena de seis ({a.lutas} rodadas por jeito de decidir)")
        for mode in ("rede", "acaso", "sempre", "nunca"):
            rows = list(pool.map(_tech, [(level, gear, k, mode) for k in range(a.lutas)]))
            tot = {b: sum((r[b] for r in rows), Counter()) for b in BUILDS3}
            print(f"   {mode:7} " + " · ".join(f"{b} {tot[b]['venceu'] / a.lutas:4.0%} ({60 * tot[b]['tecnicas'] / max(1, tot[b]['tempo']):.1f}/min,"
                                            f" {tot[b]['tec_alvos'] / max(1, tot[b]['tecnicas']):.1f} alvos)" for b in BUILDS3))


PARTS = {"ficha": part_ficha, "identidade": part_identidade, "peso": part_peso, "muro": part_muro, "triangulo": part_triangulo,
         "escolha": part_escolha}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("parts", nargs="+", choices=list(PARTS))
    p.add_argument("--lutas", type=int, default=60)
    p.add_argument("--procs", type=int, default=12)
    p.add_argument("--niveis", default="120,400")
    p.add_argument("--v2", action="store_true", help="a proposta inteira (`cardline/petskills.py`) por cima")
    p.add_argument("--pecas", help="só estas peças do protótipo, separadas por vírgula (faixas, fusoes, pedras, tech, resist)")
    p.add_argument("--ajuste", action="append", default=[], help="CHAVE=VALOR: um número do protótipo (resist=0.8, chuva_k=2.2...)")
    p.add_argument("--mexe", action="append", default=[], help="TALENTO.CAMPO=VALOR: o grau I do talento, só nesta rodada")
    p.add_argument("--leva", choices=("nenhum", "blindado", "esquivo", "gigante"), help="o muro com um jeito de leva só")
    p.add_argument("--tira", default="", help="talentos que a régua do protótipo não compra (atirador,bastiao...)")
    a = p.parse_args()
    a.niveis = [int(x) for x in a.niveis.split(",")]
    from cardline import petskills
    pieces = tuple(a.pecas.split(",")) if a.pecas else petskills.PIECES if a.v2 else ()
    tune = {}
    for item in a.ajuste:
        k, _, v = item.partition("=")
        tune[k] = v if v in ("rede", "acaso", "sempre", "nunca") else float(v)
    if a.tira:
        tune["tira"] = tuple(a.tira.split(","))
    if a.leva:
        tune["leva"] = a.leva
    for item in a.mexe:
        key, _, rest = item.partition(".")
        field, _, value = rest.partition("=")
        tune.setdefault("_mexe", []).append((key, field, float(value)))
    setup(pieces, tune)
    with ProcessPoolExecutor(a.procs, initializer=_init, initargs=(pieces, tune)) as pool:
        for part in a.parts:
            PARTS[part](pool, a)


if __name__ == "__main__":
    main()
