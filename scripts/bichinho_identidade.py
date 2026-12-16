"""A régua da identidade das builds (o grupo I do checklist dos talentos v2, `docs/bichinho-talentos-v2-checklist.md`).

O dono (16/12/2026): "nosso pedido inicial não foi focado em balanceio e sim em identidade das build, elas serem perceptíveis e
relevantes as escolhas dos talentos". O pedido de 14/12 (`docs/bichinho-talentos-v2.md`, §1): o golpe ataca muito rápido, um
alvo, crítico expressivo, de longe, e sofre com muita defesa ou esquiva; o arcano solta muita magia em área, de longe, é bom
contra a defesa e sofre com a imunidade; o tanque aguenta, puxa os bichos, o dano vem da defesa, do reflexo ou de umas magias,
e sofre contra quem cura ou tem muita vida.

A régua é a equilibrada (`bichinho_equilibrio.py`: o lendário, o conjunto do tipo, o item da faixa), com a chave desligada (o
jogo de hoje, a árvore de hoje) ou ligada (`--v2`: a árvore v2 e as habilidades). Cada rodada grava um JSON; a parte `tabela`
junta o de hoje e o da v2 e mostra o antes e o depois de cada critério.

As partes:

- `ficha`: os números da luta de cada build (o ritmo, o alcance, o crítico, os poderes por segundo, o golpe, o poder, a vida, a
  guarda, os espinhos, a fresta) — o I1, o I2 e o I3 na ficha;
- `arena`: o ciclo de verdade (160 s com volta), dois de cada build com elementos (e habilidades) sorteados: de onde vem o dano de
  cada build (o golpe, o crítico, o poder, os espinhos e o reflexo, o fogo e a ferida, o combo), os alvos por poder, os poderes
  por minuto, a distância de cada golpe ÷ o alcance, a parte dos golpes que cada build atrai e quanto aguenta por vida;
- `muro`: o muro de cada build sozinha, sem os degraus da defesa, por jeito de leva (o blindado, o esquivo, o regenerando, o
  imune): quanto cada build perde contra cada jeito, em vezes o muro sem jeito (o contra de cada uma e o I10);
- `talentos`: cada talento do galho no grau V contra o galho sem ele (os pontos ficam sem gastar), no número da identidade dele,
  na ficha (o I5); os que só valem no grupo (a Vastidão, a Provocação, os Espinhos) também na arena;
- `caminhos`: dois caminhos dentro do mesmo galho no 220 (o golpe veloz e o crítico, o arcano de frequência e de área, o tanque de
  proteção e de reflexo): o perfil de luta de cada um (o I6);
- `tabela`: lê os dois JSON (`--hoje A.json --v2-json B.json`) e mostra o antes e o depois.

    PYTHONPATH=. python scripts/bichinho_identidade.py ficha arena muro talentos --saida /tmp/hoje.json
    PYTHONPATH=. python scripts/bichinho_identidade.py ficha arena muro talentos caminhos --v2 --saida /tmp/v2.json
    PYTHONPATH=. python scripts/bichinho_identidade.py tabela --hoje /tmp/hoje.json --v2-json /tmp/v2.json
"""

from __future__ import annotations

import argparse
import json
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

from cardline import pet  # noqa: E402,F401  (o pet antes da arena: o import circular)
import arena_balance as AB  # noqa: E402
import bichinho_equilibrio as EQ  # noqa: E402

from cardline import petarena, petpower, petskills  # noqa: E402

BUILDS = EQ.BUILDS
LEVELS = (120, 220, 400)
KINDS = {0: "golpe", 8: "golpe", 1: "critico", 2: "poder", 4: "ferida", 5: "combo", 6: "salto", 9: "reflexo", 11: "ferrao"}
LEVAS = ("nenhum", "blindado", "esquivo", "regenera", "imune")


AJUSTE: dict = {}  # `--ajuste CHAVE=VALOR`: `petpower.V2` só nesta rodada (as variantes de teste)


def opts(v2: bool) -> dict:
    return {"lever": {"nivel": 1.0, "item": 1.0}, "v2": v2, "skills": v2, "ajuste": dict(AJUSTE), "mexe": [], "ordem": {}, "item_de": {}}


def fighter(spec: dict, seed: int = 7) -> dict:
    return petarena.fighter(*AB.make(**dict(spec, seed=seed)), AB.NOW)


def numbers(f: dict) -> dict:
    """Os números da identidade na ficha de um lutador."""
    gain = f.get("gain", 1.0)
    return {"ritmo": f["rate"], "alcance": f["reach"], "critico": petpower.crit(f["crit"], 100 * f.get("crit_band", 0.0)),
            "critdmg": f["critdmg"], "poder_s": f["rate"] * gain / max(1, f["every"]), "golpe": f["dmg"], "poder": f["splash"],
            "vida": f["hp_max"], "guarda": f["guard"], "espinhos": f["thorns"], "fresta": f.get("pierce", 0.0),
            "fresta_poder": f.get("spell_pierce", 0.0), "eco": f["echo"], "raio": f["radius"], "duplo": f["double"],
            "ferida": f["bleed"], "provoca": f["taunt"], "gelo": f["chill"], "guarda_poder": f.get("spell_guard", 0.0),
            "reflexo": f.get("reflect", 0.0), "defesa_golpe": f.get("def_dmg", 0.0), "efeito": f.get("fx_k", 1.0),
            "marca_poder": f.get("spell_mark", 0.0), "transborda": f.get("overflow_spell", 0.0), "sequencia": f.get("hunt_streak", 0.0),
            "ferida_cedo": f.get("bleed_cashout", 0.0), "revide": f.get("riposte", 0.0), "retoma": f.get("recover_control", 0.0),
            "cura_poder": f.get("spell_heal", 0.0), "aura_lenta": f.get("slow", 0.0), "regen": f.get("regen", 0.0)}


# --- a ficha -------------------------------------------------------------------------------------------------------------

def part_ficha(pool, a, out) -> None:
    print("\n== a ficha (o elemento maré; a média dos sete elementos no crítico e no ritmo dá o mesmo)")
    res = {}
    for level in a.niveis:
        for b in BUILDS:
            n = numbers(fighter(EQ.cell(b, "mare", level)))
            res[f"{level}/{b}"] = n
            print(f"   {level:3} {b:7} ritmo {n['ritmo']:.2f}/s · alcance {n['alcance']:.1f} · crítico {n['critico']:.0%} (+{n['critdmg']:.2f})"
                  f" · poderes/s {n['poder_s']:.2f} · golpe {n['golpe']:.0f} · poder {n['poder']:.0f} · vida {n['vida']:.0f}"
                  f" · guarda {n['guarda']:.2f} · espinhos {n['espinhos']:.2f} · fresta {n['fresta']:.2f}")
    out["ficha"] = res


# --- a arena -------------------------------------------------------------------------------------------------------------

def _round(job):
    """Uma rodada do ciclo de verdade com dois de cada build: a conta de cada build."""
    level, k, v2 = job
    rng = random.Random(k)
    cs = EQ.cells(level)
    picks = []
    for b in ("golpe", "golpe", "arcano", "arcano", "tanque", "tanque"):
        el = rng.choice(EQ.ELEMENTS)
        options = [c for c in cs if c[0].startswith(f"{b}/{el}")]
        picks.append(rng.choice(options))
    now = AB.NOW + k * 3 * 3600
    fs = [petarena.fighter(*AB.make(**dict(spec, seed=500_000 + 13 * k + i)), now) for i, (_, spec) in enumerate(picks)]
    builds = [n.split("/")[0] for n, _ in picks]
    side = petarena.pacts(fs, k, None)
    _, rp = petarena.brawl(fs, side, now, k, limit=pet.ROUND_FIGHT, last=True, hunt=False, respawn=pet.RESPAWN)
    out = {b: Counter() for b in BUILDS}
    dist = {b: [] for b in BUILDS}
    zoom = max(1.0, max(f["reach"] for f in fs) / petarena.ZOOM)

    def where(i, t):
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
    for t, i, j, dmg, kind in rp["shots"]:
        if i < 0 or i == j or dmg <= 0 or kind in (3, 7, 10):
            continue
        b = builds[i]
        out[b]["dano"] += dmg
        out[b]["k:" + KINDS.get(kind, "outro")] += dmg
        out[builds[j]]["levou"] += dmg
        if kind in (0, 1, 8):
            out[builds[j]]["golpes_levados"] += 1
            if len(dist[b]) < 400:
                (x1, y1), (x2, y2) = where(i, t), where(j, t)
                dist[b].append(math.hypot(x1 - x2, y1 - y2) / (fs[i]["reach"] / zoom))
    for p in rp["powers"]:
        out[builds[p[1]]]["poderes"] += 1
        out[builds[p[1]]]["alvos"] += len(p[5])
    downs = Counter(d[1] for d in rp["downs"])
    for i, b in enumerate(builds):
        out[b]["vidas"] += 1 + downs[i]
    alive = [0.0] * 6
    for i in range(6):  # o tempo vivo, com as voltas
        ds = sorted(d[0] for d in rp["downs"] if d[1] == i)
        ups = sorted(u[0] for u in rp.get("ups", ()) if u[1] == i)
        start, tot = 0.0, 0.0
        for d in ds:
            tot += max(0.0, d - start)
            nxt = [u for u in ups if u > d]
            start = nxt[0] if nxt else None
            if start is None:
                break
        if start is not None:
            tot += max(0.0, rp["time"] - start)
        alive[i] = tot
        out[builds[i]]["tempo"] += tot
    return {b: dict(c) for b, c in out.items()}, dist


def arena(pool, level: int, n: int, v2: bool, base: int = 0) -> dict:
    rows = list(pool.map(_round, [(level, base + k, v2) for k in range(n)], chunksize=2))
    tot = {b: sum((Counter(r[0][b]) for r in rows), Counter()) for b in BUILDS}
    dist = {b: [d for r in rows for d in r[1][b]] for b in BUILDS}
    taken = sum(tot[b]["golpes_levados"] for b in BUILDS) or 1
    res = {}
    for b in BUILDS:
        c = tot[b]
        dmg = c["dano"] or 1
        share = {k[2:]: v / dmg for k, v in c.items() if k.startswith("k:")}
        res[b] = {"dano_s": c["dano"] / max(1.0, c["tempo"]), "partes": share,
                  "um_alvo": share.get("golpe", 0) + share.get("critico", 0) + share.get("ferida", 0),
                  "alvos_poder": c["alvos"] / max(1, c["poderes"]), "poderes_min": 60 * c["poderes"] / max(1.0, c["tempo"]),
                  "dist_alcance": statistics.median(dist[b]) if dist[b] else 0.0, "atrai": c["golpes_levados"] / taken,
                  "aguenta": c["levou"] / max(1, c["vidas"])}
    return res


def show_arena(level: int, res: dict) -> None:
    print(f"   {level}: " + " | ".join(
        f"{b}: dano/s {r['dano_s']:.0f}, um alvo {r['um_alvo']:.0%}, crít {r['partes'].get('critico', 0):.0%}, poder {r['partes'].get('poder', 0):.0%},"
        f" reflexo {r['partes'].get('reflexo', 0):.0%}, alvos/poder {r['alvos_poder']:.2f}, poderes/min {r['poderes_min']:.1f},"
        f" dist÷alc {r['dist_alcance']:.2f}, atrai {r['atrai']:.0%}, aguenta {r['aguenta']:.0f}" for b, r in res.items()))


def part_arena(pool, a, out) -> None:
    print(f"\n== a arena (o ciclo de verdade, dois de cada build), {a.rodadas} rodadas")
    for level in a.niveis:
        res = arena(pool, level, a.rodadas, a.v2)
        out.setdefault("arena", {})[str(level)] = res
        show_arena(level, res)


# --- o muro por jeito de leva ----------------------------------------------------------------------------------------------

def part_muro(pool, a, out) -> None:
    print("\n== o muro por jeito de leva (sem os degraus da defesa; a média geométrica da maré e da brasa), em vezes o muro sem jeito")
    for level in a.niveis:
        jobs = [(f"{b}/{e}", EQ.cell(b, e, level), "praca", leva) for b in BUILDS for e in ("mare", "brasa") for leva in LEVAS]
        got = {(n, leva): w for n, leva, w in pool.map(EQ._wall, jobs, chunksize=1)}
        res = {}
        for b in BUILDS:
            geo = {leva: math.exp(statistics.mean(math.log(max(1, got[f"{b}/{e}", leva])) for e in ("mare", "brasa"))) for leva in LEVAS}
            res[b] = {leva: geo[leva] for leva in LEVAS}
        out.setdefault("muro", {})[str(level)] = res
        print(f"   {level}: " + " | ".join(f"{b} {res[b]['nenhum']:.0f} (" + ", ".join(f"{lv} {res[b][lv] / res[b]['nenhum']:.2f}" for lv in LEVAS[1:]) + ")"
                                        for b in BUILDS))


# --- o tempo para limpar a leva, por lugar e por build (o I10 medido em tempo; o dono, 16/12/2026) -----------------------------
PLACES = ("praca", "dunas", "abismo", "cidadela", "geleira", "pantano", "pico", "vulcao")


def _clear(job):
    import bichinho_muro as MU
    from cardline import petdefense
    b, el, place, level = job
    r, st, it = AB.make(**dict(EQ.cell(b, el, 400), seed=7))
    f = MU.fighter(r, st, it, AB.NOW, place)
    out = petdefense.simulate(place, level, [f])
    return b, el, place, out["time"], out["kills"] / max(1, out["monsters"]), out["passed"]


def part_tempo(pool, a, out) -> None:
    level = a.nivel_tempo
    print(f"\n== o tempo para limpar a leva no nível {level} (o 400, a média da maré, da brasa e da rocha): segundos, e a parte morta")
    jobs = [(b, el, p, level) for b in BUILDS for el in ("mare", "brasa", "rocha") for p in PLACES]
    got = defaultdict(list)
    for b, el, p, t, k, ok in pool.map(_clear, jobs, chunksize=1):
        got[b, p].append((t, k, ok))
    res = {}
    for p in PLACES:
        res[p] = {b: {"tempo": statistics.mean(x[0] for x in got[b, p]), "mortos": statistics.mean(x[1] for x in got[b, p]),
                      "passa": statistics.mean(x[2] for x in got[b, p])} for b in BUILDS}
        print(f"   {p:9} " + " | ".join(f"{b} {res[p][b]['tempo']:.0f} s ({res[p][b]['mortos']:.0%}{'' if res[p][b]['passa'] == 1 else ', passa ' + format(res[p][b]['passa'], '.0%')})" for b in BUILDS))
    out.setdefault("tempo", {})[str(level)] = res


# --- cada talento no número dele (I5) --------------------------------------------------------------------------------------
# o número da identidade de cada talento, na ficha (e, para os que só valem no grupo, na arena)
OWN = {
    "firme": "golpe", "letal": "critdmg", "ponta_lanca": "fresta", "impeto": "ritmo", "certeiro": "critico", "aguia": "alcance",
    "duplo": "duplo", "sangria": "ferida", "canalizar": "poder", "eco_arcano": "eco", "foco": "poder_s", "fresta_arcana": "fresta_poder",
    "vastidao": "raio", "selo_arcano": "marca_poder", "transbordo": "transborda", "casca": "guarda", "vigor": "vida",
    "espinhos": "espinhos", "provocar": "provoca", "gelo": "gelo", "guarda_arcana": "guarda_poder", "elemento": "efeito",
    # a árvore de hoje (os que a v2 fundiu ou tirou)
    "ritmo_caca": "sequencia", "talho_rapido": "ferida_cedo", "brilho": "poder", "pedra": "aura_lenta", "retomada": "retoma",
    "alento_arcano": "cura_poder", "aparo": "revide", "mira": "alcance",
}
GROUP = {"vastidao": ("arcano", "alvos_poder"), "provocar": ("tanque", "atrai"), "espinhos": ("tanque", "reflexo")}


def _kit_without(build: str, level: int, element: str, key: str, v2: bool) -> dict:
    if v2:
        return petskills.tree_kit(build, level, element, (key,))
    return AB.tree_kit(build, level, None, (key,), element)


def part_talentos(pool, a, out) -> None:
    level = 400
    print(f"\n== cada talento no grau V contra o galho sem ele (os pontos sem gastar), no {level}: o número dele")
    res = {}
    order = petskills.ORDER if a.v2 else AB.TREE_ORDER
    for b in BUILDS:
        base_spec = EQ.cell(b, "mare", level)
        base = numbers(fighter(base_spec))
        for key in order[b]:
            field = OWN.get(key)
            if key == "elemento":
                key = AB.ELEMENT_TALENT.get("mare")
            if not key or key not in petpower.TALENTS or petpower.TALENTS[key].get("tier") == "pedra":
                continue
            if petpower.TALENTS[key].get("build") != b:
                continue
            field = field or OWN.get(key)
            if not field:
                continue
            spec = dict(base_spec, **_kit_without(b, level, "mare", key, a.v2))
            n = numbers(fighter(spec))
            with_, without = base[field], n[field]
            move = (with_ - without) / abs(without) if without else (1.0 if with_ else 0.0)
            res[key] = {"build": b, "numero": field, "com": with_, "sem": without, "move": move}
    for key, (b, field) in GROUP.items():  # no grupo: a arena com os dois da build sem o talento
        if key not in res or a.sem_grupo:
            continue
        with ProcessPoolExecutor(a.procs, initializer=_init_without, initargs=(opts(a.v2), key, b)) as pool_local:
            without = arena(pool_local, level, a.rodadas_grupo, a.v2, base=900_000)
        with_ = arena(pool, level, a.rodadas_grupo, a.v2, base=900_000)
        w, wo = (with_[b]["partes"].get("reflexo", 0) if field == "reflexo" else with_[b][field],
                 without[b]["partes"].get("reflexo", 0) if field == "reflexo" else without[b][field])
        res[key].update(grupo=field, grupo_com=w, grupo_sem=wo, grupo_move=(w - wo) / abs(wo) if wo else 1.0)
    out["talentos"] = res
    for key, r in res.items():
        flag = "APAGADO" if abs(r["move"]) < .10 and abs(r.get("grupo_move", 0)) < .10 else ""
        extra = f"; no grupo ({r['grupo']}) {r['grupo_sem']:.2f} → {r['grupo_com']:.2f} ({r['grupo_move']:+.0%})" if "grupo" in r else ""
        print(f"   {r['build']:7} {key:14} {r['numero']:13} {r['sem']:.3g} → {r['com']:.3g} ({r['move']:+.0%}){extra} {flag}")


def _init_without(o: dict, key: str, build: str) -> None:
    EQ._install(o)
    keep = EQ.cell

    def cell_without(b, element, lv, gearset="tipo", skill=None):
        spec = keep(b, element, lv, gearset, skill)
        if b == build:
            spec.update(_kit_without(b, lv, element, key, o["v2"]))
        return spec
    EQ.cell = cell_without


# --- os caminhos dentro do galho (I6) ----------------------------------------------------------------------------------------
PATHS = {
    "golpe": {"veloz": ("firme", "impeto", "duplo", "aguia", "ponta_lanca", "letal", "certeiro", "sangria", "atirador", "execucao"),
              "critico": ("firme", "letal", "certeiro", "ponta_lanca", "sangria", "aguia", "impeto", "duplo", "atirador", "execucao")},
    "arcano": {"frequencia": ("canalizar", "foco", "eco_arcano", "fresta_arcana", "selo_arcano", "transbordo", "vastidao", "elemento", "lancador", "sobrecarga"),
               "area": ("canalizar", "vastidao", "elemento", "eco_arcano", "transbordo", "fresta_arcana", "foco", "selo_arcano", "lancador", "sobrecarga")},
    "tanque": {"protecao": ("casca", "vigor", "provocar", "gelo", "guarda_arcana", "espinhos", "bastiao", "muralha", "canalizar", "foco"),
               "reflexo": ("casca", "espinhos", "vigor", "guarda_arcana", "gelo", "provocar", "bastiao", "muralha", "canalizar", "foco")},
}


def _path_round(job):
    level, k, build, name, order = job
    petskills.ORDER[build] = tuple(order)
    return _round((level, k, True))


def part_caminhos(pool, a, out) -> None:
    if not a.v2:
        return
    level = 220
    print(f"\n== os caminhos dentro do galho no {level} (a v2): o perfil de luta de cada um ({a.rodadas_grupo} rodadas do ciclo)")
    res = {}
    for build, paths in PATHS.items():
        for name, order in paths.items():
            keep = petskills.ORDER[build]
            petskills.ORDER[build] = order
            try:
                n = numbers(fighter(EQ.cell(build, "mare", level)))
            finally:
                petskills.ORDER[build] = keep
            rows = list(pool.map(_path_round, [(level, 700_000 + k, build, name, order) for k in range(a.rodadas_grupo)], chunksize=2))
            c = sum((Counter(r[0][build]) for r in rows), Counter())
            dmg = c["dano"] or 1
            prof = {"ritmo": n["ritmo"], "critico": n["critico"], "poder_s": n["poder_s"], "alcance": n["alcance"],
                    "parte_critico": c["k:critico"] / dmg, "parte_poder": c["k:poder"] / dmg, "parte_reflexo": c["k:reflexo"] / dmg,
                    "alvos_poder": c["alvos"] / max(1, c["poderes"]), "atrai": c["golpes_levados"], "dano_s": c["dano"] / max(1.0, c["tempo"]),
                    "aguenta": c["levou"] / max(1, c["vidas"])}
            res[f"{build}/{name}"] = prof
            print(f"   {build:7} {name:11} ritmo {prof['ritmo']:.2f} · crítico {prof['critico']:.0%} · poderes/s {prof['poder_s']:.2f}"
                  f" · do dano: crít {prof['parte_critico']:.0%}, poder {prof['parte_poder']:.0%}, reflexo {prof['parte_reflexo']:.0%}"
                  f" · alvos/poder {prof['alvos_poder']:.2f} · dano/s {prof['dano_s']:.0f} · aguenta {prof['aguenta']:.0f}")
    out["caminhos"] = res


# --- a tabela do antes e do depois ---------------------------------------------------------------------------------------------

def part_tabela(a) -> None:
    hoje, v2 = json.loads(Path(a.hoje).read_text()), json.loads(Path(a.v2_json).read_text())
    for level in (str(x) for x in LEVELS):
        print(f"\n== {level}: hoje → v2")
        for b in BUILDS:
            fh, fv = hoje["ficha"].get(f"{level}/{b}"), v2["ficha"].get(f"{level}/{b}")
            ah, av = hoje.get("arena", {}).get(level, {}).get(b), v2.get("arena", {}).get(level, {}).get(b)
            if fh and fv:
                print(f"   {b:7} ficha: ritmo {fh['ritmo']:.2f}→{fv['ritmo']:.2f} · alcance {fh['alcance']:.1f}→{fv['alcance']:.1f}"
                      f" · crítico {fh['critico']:.0%}→{fv['critico']:.0%} · poderes/s {fh['poder_s']:.2f}→{fv['poder_s']:.2f}"
                      f" · vida {fh['vida']:.0f}→{fv['vida']:.0f}")
            if ah and av:
                print(f"           arena: um alvo {ah['um_alvo']:.0%}→{av['um_alvo']:.0%} · alvos/poder {ah['alvos_poder']:.2f}→{av['alvos_poder']:.2f}"
                      f" · poderes/min {ah['poderes_min']:.1f}→{av['poderes_min']:.1f} · reflexo {ah['partes'].get('reflexo', 0):.0%}→{av['partes'].get('reflexo', 0):.0%}"
                      f" · atrai {ah['atrai']:.0%}→{av['atrai']:.0%} · dist÷alc {ah['dist_alcance']:.2f}→{av['dist_alcance']:.2f}")
        mh, mv = hoje.get("muro", {}).get(level), v2.get("muro", {}).get(level)
        if mh and mv:
            for b in BUILDS:
                print(f"   {b:7} muro (÷ sem jeito): " + " · ".join(f"{lv} {mh[b][lv] / mh[b]['nenhum']:.2f}→{mv[b][lv] / mv[b]['nenhum']:.2f}" for lv in LEVAS[1:]))


PARTS = {"ficha": part_ficha, "arena": part_arena, "muro": part_muro, "talentos": part_talentos, "caminhos": part_caminhos,
         "tempo": part_tempo}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("parts", nargs="+", choices=list(PARTS) + ["tabela"])
    p.add_argument("--v2", action="store_true", help="a árvore v2 e as habilidades (a chave ligada só nesta rodada)")
    p.add_argument("--niveis", default=",".join(map(str, LEVELS)))
    p.add_argument("--rodadas", type=int, default=150, help="as rodadas do ciclo na parte arena")
    p.add_argument("--rodadas-grupo", type=int, default=80, help="as rodadas do ciclo nos talentos do grupo e nos caminhos")
    p.add_argument("--procs", type=int, default=15)
    p.add_argument("--nivel-tempo", type=int, default=900, help="o nível da defesa da parte tempo")
    p.add_argument("--sem-grupo", action="store_true", help="nos talentos, só a ficha (sem a arena dos talentos do grupo)")
    p.add_argument("--ajuste", action="append", default=[], help="CHAVE=VALOR em `petpower.V2` (as variantes de teste)")
    p.add_argument("--saida")
    p.add_argument("--hoje")
    p.add_argument("--v2-json")
    a = p.parse_args()
    if "tabela" in a.parts:
        part_tabela(a)
        return
    a.niveis = [int(x) for x in a.niveis.split(",")]
    AJUSTE.update({k: float(v) for k, _, v in (x.partition("=") for x in a.ajuste)})
    o = opts(a.v2)
    EQ._install(o)
    out = json.loads(Path(a.saida).read_text()) if a.saida and Path(a.saida).exists() else {}
    print(f"a régua da identidade: {'a v2 (a chave ligada)' if a.v2 else 'o jogo de hoje (a chave desligada)'}")
    with ProcessPoolExecutor(a.procs, initializer=EQ._install, initargs=(o,)) as pool:
        for part in a.parts:
            PARTS[part](pool, a, out)
            if a.saida:
                Path(a.saida).write_text(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
