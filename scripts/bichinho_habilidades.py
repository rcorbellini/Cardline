"""As habilidades dos talentos v2 de perto (o checklist, `docs/bichinho-talentos-v2-checklist.md`: o G10 e o H1 a H10).

A régua equilibrada (`bichinho_equilibrio.py`) diz quem vence; esta diz **o que cada habilidade faz de verdade**: quantas vezes
sai, quanto custa, quanta garra se perde, quantos poderes ela sacrifica, quantos alvos pega e o que ela muda no resultado. A
habilidade é a mesma célula da régua equilibrada (a build, o elemento e a habilidade, o lendário, o conjunto do tipo, a árvore
v2), e a medida é **pareada**: a mesma luta, com as mesmas sementes, três vezes, só mudando o jeito de decidir de quem leva a
habilidade (os outros seguem com a rede):

- `rede`: a rede decide, como no jogo (o especial e o sentido da ocasião);
- `nunca`: a habilidade não sai (o especial vira ataque): o que ela muda é a diferença para a `rede`, o **impacto líquido**;
- `sempre`: sai sempre que está pronta: a diferença para a `rede` é o que a rede deixa na mesa (o N3 da rodada 4).

Os dois campos:

- `duelo`: o um contra um (o desafio), contra células sorteadas das três builds;
- `ciclo`: a arena de verdade (a diária e a Noite: 160 s com volta, a areia que fecha e o placar de `petarena.score`), a célula
  e outras cinco sorteadas.

O que sai, por habilidade (o G10): os usos por minuto vivo e a parte das lutas em que ela saiu; a garra de cada uso (em poderes);
a garra perdida no teto enquanto o poder espera (`petskills.capped`); os poderes sacrificados (os da `nunca` menos os da `rede`);
o dano dado e o impacto líquido (a vitória ou os pontos da `rede` menos os da `nunca`). E o de cada uma (o H):

- Fúria: a duração de verdade, os golpes no modo, os erros que quebram a sequência e a duração da luta;
- Tiro certeiro: o dano do tiro ÷ a vida máxima do alvo, os abates de um tiro e os que saem de uma vez da vida cheia;
- Cambalhota: o tempo vivo e o dano por segundo vivo;
- Leque: os alvos por poder e o dano de cada poder do Leque ÷ o de um poder comum;
- Meteoro: os acertos por queda, as quedas sem ninguém e as que não caem (quem chamou caiu antes);
- Avatar: os estouros por modo e os alvos de cada um;
- Investida: os atordoados por salto e o maior atordoamento seguido de um alvo (a corrente de vários tanques);
- Brado: os puxados por grito e quanto os amigos apanham;
- Carapaça: o que ela segura, os acertos do estouro, os estouros que não pegam ninguém e a distância de quem bate.

    PYTHONPATH=. python scripts/bichinho_habilidades.py duelo ciclo --niveis 400 --lutas 24
    PYTHONPATH=. python scripts/bichinho_habilidades.py ciclo --niveis 400 --candidata ferrao --ajuste atirador_alvo=0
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

from cardline import petarena, petskills  # noqa: E402

MODES = ("rede", "nunca", "sempre")


def _install(opts: dict) -> None:
    EQ._install(opts)  # as alavancas, a árvore, as habilidades e as candidatas
    real = petskills.capped

    def counting(f, t, every):  # a garra que o teto tira enquanto o poder espera (o G3), por lutador
        out = real(f, t, every)
        f["_waste"] = f.get("_waste", 0.0) + max(0.0, f["charge"] - out)
        return out
    petskills.capped = counting


def _where(rp: dict, i: int, t: float) -> tuple[float, float]:
    keys = rp["tracks"][i]
    if not keys:
        return (0.0, 0.0)
    prev = keys[0]
    for key in keys:
        if key[0] > t:
            if key[0] == prev[0]:
                return key[1], key[2]
            w = (t - prev[0]) / (key[0] - prev[0])
            return prev[1] + w * (key[1] - prev[1]), prev[2] + w * (key[2] - prev[2])
        prev = key
    return prev[1], prev[2]


def _alive_time(rp: dict, i: int) -> float:
    """O tempo vivo de `i` (com a volta: da entrada à queda, de cada vida)."""
    downs = sorted(d[0] for d in rp["downs"] if d[1] == i)
    ups = sorted(u[0] for u in rp.get("ups", ()) if u[1] == i)
    start, total = 0.0, 0.0
    for d in downs:
        total += max(0.0, d - start)
        nxt = [u for u in ups if u > d]
        start = nxt[0] if nxt else None
        if start is None:
            return total
    return total + max(0.0, rp["time"] - start)


def look(rp: dict, i: int, key: str, fighters: list[dict]) -> dict:
    """O que a habilidade `key` de `i` fez nesta luta, tirado da reprise."""
    mine = [s for s in rp.get("skills", ()) if s[1] == i]
    shots_i = [s for s in rp["shots"] if s[1] == i]
    out: dict = {"usos": 0}
    if key == "furia":
        spans = [(m[0], m[1]) for m in rp["fx"] if m[2] == "furia" and m[3] == i]
        out["usos"] = len(spans)
        out["dur"] = [b - a for a, b in spans]
        out["no_modo"] = sum(1 for s in shots_i if s[4] in (0, 1) and any(a <= s[0] <= b for a, b in spans))
        out["erros"] = sum(1 for s in shots_i if s[4] == 3)
        out["golpes"] = sum(1 for s in shots_i if s[4] in (0, 1, 3))
    elif key == "tiro":
        out["usos"] = len(mine)
        downs = {(d[0], d[1]) for d in rp["downs"]}
        frac, kills, oneshot = [], 0, 0
        for s in mine:
            hit = [h for h in shots_i if abs(h[0] - s[0]) < 1e-6 and h[4] == 1]
            if not hit:
                continue
            h = max(hit, key=lambda h: h[3])
            j = h[2]
            frac.append(h[3] / fighters[j]["hp_max"])
            if (round(h[0], 1), j) in downs:
                kills += 1
                oneshot += h[3] >= .95 * fighters[j]["hp_max"]
        out.update(frac=frac, abates=kills, de_uma_vez=oneshot)
    elif key == "cambalhota":
        out["usos"] = len(mine)
    elif key == "leque":
        out["usos"] = sum(1 for s in mine if s[3] == 0)
        pw = [s for s in mine if s[3] > 0]
        out["poderes"] = len(pw)
        out["alvos"] = [s[3] for s in pw]
        times = {s[0] for s in pw}
        leque_dmg = sum(s[3] for s in shots_i if s[4] == 2 and s[0] in times)
        plain = [s for s in shots_i if s[4] == 2 and s[0] not in times]
        out["dano_por_poder"] = leque_dmg / max(1, len(pw))
        n_plain = len({s[0] for s in plain})
        out["dano_poder_comum"] = sum(s[3] for s in plain) / max(1, n_plain)
    elif key == "meteoro":
        falls = [s for s in mine if s[2] == "meteoro"]
        out["usos"] = len(falls)
        out["acertos"] = [s[3] for s in falls]
        out["chamados"] = sum(1 for m in rp["fx"] if m[2] == "meteoro" and m[3] != i)  # no um contra um, o alvo dele é o outro
    elif key == "avatar":
        spans = [(m[0], m[1]) for m in rp["fx"] if m[2] == "avatar" and m[3] == i]
        out["usos"] = len(spans)
        bursts = [p for p in rp["powers"] if p[1] == i and any(a <= p[0] <= b for a, b in spans)]
        out["estouros"] = len(bursts)
        out["alvos"] = [len(p[5]) for p in bursts]
    elif key == "investida":
        out["usos"] = len(mine)
        out["atordoados"] = [s[3] for s in mine]
        chain = 0.0
        for j in {m[3] for m in rp["fx"] if m[2] == "stun" and m[3] != i}:  # o maior trecho seguido de um alvo atordoado
            spans = sorted((m[0], m[1]) for m in rp["fx"] if m[2] == "stun" and m[3] == j)
            cur_a, cur_b = None, None
            for a, b in spans:
                if cur_b is not None and a <= cur_b + .05:
                    cur_b = max(cur_b, b)
                else:
                    if cur_a is not None:
                        chain = max(chain, cur_b - cur_a)
                    cur_a, cur_b = a, b
            if cur_a is not None:
                chain = max(chain, cur_b - cur_a)
        out["corrente"] = chain
    elif key == "brado":
        out["usos"] = len(mine)
        out["puxados"] = [s[3] for s in mine]
    elif key == "carapaca":
        bursts = [s for s in mine if len(s) > 4]
        out["usos"] = sum(1 for s in mine if len(s) == 4)
        out["estouros"] = len(bursts)
        out["acertos"] = [s[3] for s in bursts]
        out["segurou"] = [s[4] / fighters[i]["hp_max"] for s in bursts]
        dists = []
        for s in bursts:
            me = _where(rp, i, s[0])
            near = [math.hypot(*(a - b for a, b in zip(_where(rp, j, s[0]), me))) for j in range(len(fighters))
                    if j != i and any(sh[1] == j and sh[2] == i and s[0] - 4 <= sh[0] <= s[0] for sh in rp["shots"])]
            if near:
                dists.append(min(near))
        out["dist"] = dists
    elif key == "ferrao":
        spans = [(m[0], m[1]) for m in rp["fx"] if m[2] == "ferrao" and m[3] == i]
        out["usos"] = len(spans)
        out["dano_ferrao"] = sum(s[3] for s in shots_i if s[4] == 11)
    return out


def _fight(job):
    """Uma luta (o duelo ou o ciclo), com a célula da habilidade decidindo do jeito `mode`; devolve o que ela fez."""
    field, focal, others, mode, k, seed0 = job
    now = AB.NOW + k * 3 * 3600
    specs = [focal] + others
    fighters = []
    for i, (name, spec) in enumerate(specs):
        f = petarena.fighter(*AB.make(**dict(spec, seed=seed0 + 13 * k + i)), now)
        fighters.append(f)
    fighters[0]["decide"] = mode
    key = specs[0][0].split("/")[2]
    if field == "duelo":
        side = petarena.pacts(fighters, k, (0, 1))
        winners, rp = petarena.brawl(fighters, side, now, k, petarena.TIME, last=True, hunt=True)
        result = float(0 in winners)
    else:
        side = petarena.pacts(fighters, k, None)
        winners, rp = petarena.brawl(fighters, side, now, k, limit=pet.ROUND_FIGHT, last=True, hunt=False, respawn=pet.RESPAWN)
        acts = petarena.score(rp, side, winners[0])
        mean = sum(a["pontos"] for a in acts) / len(acts) or 1.0
        result = acts[0]["pontos"] / mean
    every = max(1, fighters[0]["every"])
    sk = fighters[0].get("skill") or {}
    # os poderes que ele soltou de verdade: um por instante (o Leque solta em vários no mesmo instante), sem as quedas do Meteoro
    # e sem os estouros do Avatar (que não são poderes: o modo troca o poder por eles)
    falls = {s[0] for s in rp.get("skills", ()) if s[1] == 0 and s[2] == "meteoro"}
    spans = [(m[0], m[1]) for m in rp["fx"] if m[2] == "avatar" and m[3] == 0]
    released = {p[0] for p in rp["powers"] if p[1] == 0 and p[0] not in falls and not any(a <= p[0] < b for a, b in spans)}
    rec = {"cell": specs[0][0], "mode": mode, "k": k, "res": result, "time": rp["time"], "alive": _alive_time(rp, 0),
           "waste": fighters[0].get("_waste", 0.0) / every + fighters[0].get("lost", 0.0),  # e a do teto de dois da garra da v2 "powers": len(released),
           "dealt": sum(s[3] for s in rp["shots"] if s[1] == 0 and s[2] != 0 and s[3] > 0 and s[4] not in (7, 10)),
           "taken": sum(s[3] for s in rp["shots"] if s[2] == 0 and s[1] != 0 and s[3] > 0 and s[4] not in (7,)),
           "cost": (sk.get("garra", 0) / every) if sk else 0.0, "last": float(winners[0] == 0)}
    if field == "ciclo":  # o que os amigos da célula apanham (o Brado protege?)
        mates = [j for j in range(1, len(fighters)) if side[j] == side[0]]
        rec["mates_taken"] = sum(s[3] for s in rp["shots"] if s[2] in mates and s[3] > 0 and s[1] >= 0 and s[4] not in (7, 10))
    rec.update(look(rp, 0, key, fighters))
    return rec


def run(pool, a, field: str, level: int) -> list[dict]:
    cs = EQ.cells(level)
    skilled = [c for c in cs if c[0].count("/") == 2 and (not a.so or c[0].split("/")[2] in a.so)]
    rng = random.Random(level * 7 + a.semente + (0 if field == "duelo" else 1))
    seed0 = 3_000_000 + EQ.SEED_STEP * a.semente
    jobs = []
    k = 100_000 * a.semente
    for focal in skilled:
        for _ in range(a.lutas):
            k += 1
            others = [rng.choice([c for c in cs if c[0] != focal[0]])] if field == "duelo" else rng.sample([c for c in cs if c[0] != focal[0]], 5)
            for mode in MODES:
                jobs.append((field, focal, others, mode, k, seed0))
    return list(pool.map(_fight, jobs, chunksize=3))


def mean(xs) -> float:
    xs = list(xs)
    return statistics.mean(xs) if xs else 0.0


def report(recs: list[dict], field: str, level: int) -> dict:
    by = defaultdict(lambda: defaultdict(list))
    for r in recs:
        by[r["cell"].split("/")[2]][r["mode"]].append(r)
    out = {}
    unit = "a vitória" if field == "duelo" else "os pontos (× a média)"
    print(f"\n== as habilidades no {field}, nível {level}: {unit}; a mesma luta com a rede, sem a habilidade e sempre que pronta")
    print(f"{'habilidade':11} {'rede':>6} {'nunca':>6} {'sempre':>6} {'impacto':>8} {'IC95':>13} {'usos/min':>8} {'saiu':>5} {'garra/uso':>9}"
          f" {'perdida':>7} {'pod.sacr.':>9} {'dano Δ':>7} {'luta s':>6}")
    for key, modes in sorted(by.items()):
        r, n, s_ = modes["rede"], modes["nunca"], modes["sempre"]
        pair = {(x["cell"], x["k"]): x for x in n}
        diffs = [x["res"] - pair[(x["cell"], x["k"])]["res"] for x in r if (x["cell"], x["k"]) in pair]
        se = statistics.stdev(diffs) / math.sqrt(len(diffs)) if len(diffs) > 1 else 0.0
        alive = sum(x["alive"] for x in r) or 1.0
        uses = sum(x["usos"] for x in r)
        fired = mean(x["usos"] > 0 for x in r)
        sac = mean(pair[(x["cell"], x["k"])]["powers"] - x["powers"] for x in r if (x["cell"], x["k"]) in pair)
        dmg = mean(x["dealt"] / max(1.0, pair[(x["cell"], x["k"])]["dealt"]) - 1 for x in r if (x["cell"], x["k"]) in pair)
        row = {"rede": mean(x["res"] for x in r), "nunca": mean(x["res"] for x in n), "sempre": mean(x["res"] for x in s_),
               "impacto": mean(diffs), "ic": 1.96 * se, "usos_min": 60 * uses / alive, "saiu": fired,
               "garra_uso": mean(x["cost"] for x in r), "perdida_min": 60 * sum(x["waste"] for x in r) / alive,
               "sacrificados": sac, "dano": dmg, "luta": mean(x["time"] for x in r)}
        out[key] = row
        print(f"{key:11} {row['rede']:6.2f} {row['nunca']:6.2f} {row['sempre']:6.2f} {row['impacto']:+8.3f} ±{row['ic']:<12.3f}"
              f" {row['usos_min']:8.2f} {row['saiu']:5.0%} {row['garra_uso']:9.2f} {row['perdida_min']:7.2f} {row['sacrificados']:+9.2f}"
              f" {row['dano']:+7.1%} {row['luta']:6.1f}")
    print("   (perdida: a garra que o teto tira enquanto o poder espera, em poderes por minuto vivo; pod.sacr.: os poderes da `nunca` menos"
          " os da `rede`, por luta; dano Δ: o dano dado com a rede ÷ sem a habilidade)")
    detail(by, field)
    return out


def detail(by: dict, field: str) -> None:
    """O que cada habilidade faz de verdade (o H1 a H9), na `rede`."""
    print("   -- o que cada uma faz (com a rede):")
    for key, modes in sorted(by.items()):
        r = modes["rede"]
        if key == "furia":
            dur = [d for x in r for d in x["dur"]]
            miss = sum(x["erros"] for x in r) / max(1, sum(x["golpes"] for x in r))
            print(f"   Fúria: sai em {mean(x['usos'] > 0 for x in r):.0%} das lutas; dura {mean(dur):.1f} s (de {petskills.SKILLS['furia']['dur']:.0f});"
                  f" {mean(x['no_modo'] for x in r if x['usos']):.1f} golpes no modo; erra {miss:.0%} dos golpes; a luta dura {mean(x['time'] for x in r):.1f} s"
                  f" (nas que ela não sai, {mean(x['time'] for x in r if not x['usos']):.1f} s)")
        elif key == "tiro":
            frac = [f for x in r for f in x["frac"]]
            print(f"   Tiro: {sum(x['usos'] for x in r) / max(1, len(r)):.2f} por luta; o tiro tira {mean(frac):.1%} da vida máxima"
                  f" (o maior {max(frac, default=0):.0%}); abates de um tiro {sum(x['abates'] for x in r)}, da vida cheia de uma vez {sum(x['de_uma_vez'] for x in r)}"
                  f" (em {sum(x['usos'] for x in r)} tiros)")
        elif key == "cambalhota":
            n = modes["nunca"]
            print(f"   Cambalhota: {sum(x['usos'] for x in r) / max(1, len(r)):.2f} por luta; vivo {mean(x['alive'] for x in r):.1f} s (sem ela {mean(x['alive'] for x in n):.1f});"
                  f" dano por segundo vivo {mean(x['dealt'] / max(1, x['alive']) for x in r):.0f} (sem ela {mean(x['dealt'] / max(1, x['alive']) for x in n):.0f})")
        elif key == "leque":
            al = [t for x in r for t in x["alvos"]]
            per = mean(x["dano_por_poder"] for x in r if x["poderes"])
            plain = mean(x["dano_poder_comum"] for x in r if x["dano_poder_comum"])
            print(f"   Leque: {mean(x['usos'] for x in r):.2f} modos e {mean(x['poderes'] for x in r):.1f} poderes por luta; {mean(al):.2f} alvos por poder"
                  f" (3 em {mean(t >= 3 for t in al):.0%}); o poder do Leque tira {per / max(1.0, plain):.2f} × o comum")
        elif key == "meteoro":
            ac = [t for x in r for t in x["acertos"]]
            calls = sum(x["chamados"] for x in r) if field == "duelo" else None
            print(f"   Meteoro: {mean(x['usos'] for x in r):.2f} quedas por luta; {mean(ac):.2f} acertos por queda; sem ninguém {mean(t == 0 for t in ac):.0%}"
                  + (f"; chamados que não caíram {1 - len(ac) / max(1, calls):.0%}" if calls else ""))
        elif key == "avatar":
            al = [t for x in r for t in x["alvos"]]
            print(f"   Avatar: {mean(x['usos'] for x in r):.2f} modos por luta; {sum(x['estouros'] for x in r) / max(1, sum(x['usos'] for x in r)):.1f} estouros por modo;"
                  f" {mean(al):.2f} alvos por estouro")
        elif key == "investida":
            at = [t for x in r for t in x["atordoados"]]
            print(f"   Investida: {mean(x['usos'] for x in r):.2f} por luta; {mean(at):.2f} atordoados por salto (ninguém em {mean(t == 0 for t in at):.0%});"
                  f" o maior atordoamento seguido {max((x['corrente'] for x in r), default=0):.1f} s (a média do maior por luta {mean(x['corrente'] for x in r):.1f} s)")
        elif key == "brado":
            pu = [t for x in r for t in x["puxados"]]
            line = f"   Brado: {mean(x['usos'] for x in r):.2f} por luta; {mean(pu):.2f} puxados por grito (ninguém em {mean(t == 0 for t in pu):.0%})"
            if field == "ciclo":
                n = modes["nunca"]
                line += f"; os amigos apanham {mean(x['mates_taken'] for x in r) / max(1.0, mean(x['mates_taken'] for x in n)) - 1:+.0%} com ele"
            print(line)
        elif key == "carapaca":
            ac = [t for x in r for t in x["acertos"]]
            held = [h for x in r for h in x["segurou"]]
            dist = [d for x in r for d in x["dist"]]
            print(f"   Carapaça: {mean(x['usos'] for x in r):.2f} por luta; segura {mean(held):.1%} da vida (o teto {petskills.SKILLS['carapaca']['cap']:.0%});"
                  f" o estouro pega {mean(ac):.2f} (ninguém em {mean(t == 0 for t in ac):.0%}); quem bate nele está a {statistics.median(dist) if dist else 0:.1f}"
                  f" (o raio {petskills.SKILLS['carapaca']['radius']:.0f}; dentro em {mean(d <= petskills.SKILLS['carapaca']['radius'] for d in dist):.0%})")
        elif key == "ferrao":
            print(f"   Ferrão: {mean(x['usos'] for x in r):.2f} modos por luta; o ferrão é {sum(x['dano_ferrao'] for x in r) / max(1.0, sum(x['dealt'] for x in r)):.0%} do dano dele")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("campos", nargs="+", choices=("duelo", "ciclo"))
    p.add_argument("--niveis", default="400")
    p.add_argument("--lutas", type=int, default=16, help="as lutas de cada célula com habilidade, em cada jeito de decidir")
    p.add_argument("--procs", type=int, default=12)
    p.add_argument("--semente", type=int, default=0)
    p.add_argument("--so", action="append", help="só estas habilidades")
    p.add_argument("--candidata", action="append", default=[], help="CHAVE[:A_QUE_SAI]: uma candidata no cardápio (o Ferrão)")
    p.add_argument("--ajuste", action="append", default=[], help="CHAVE=VALOR em `petpower.V2` (atirador_alvo=0...)")
    p.add_argument("--mexe", action="append", default=[], help="HABILIDADE.CAMPO=VALOR")
    p.add_argument("--item-de", action="append", default=[], help="BUILD=NÍVEL (ou todas=NÍVEL): o item herdado, acima da faixa (o H2)")
    p.add_argument("--saida")
    a = p.parse_args()
    mexe = []
    for item in a.mexe:
        key, _, rest = item.partition(".")
        field, _, value = rest.partition("=")
        mexe.append((key, field, float(value)))
    opts = {"lever": {"nivel": 1.0, "item": 1.0}, "v2": True, "skills": True, "mexe": mexe, "so_lendario": False,
            "ajuste": {k: float(v) for k, _, v in (x.partition("=") for x in a.ajuste)}, "candidatas": a.candidata,
            "item_de": {b: int(n) for b, _, n in (x.partition("=") for x in a.item_de)}}
    _install(opts)
    out = {"opts": opts}
    with ProcessPoolExecutor(a.procs, initializer=_install, initargs=(opts,)) as pool:
        for level in (int(x) for x in a.niveis.split(",")):
            for field in a.campos:
                recs = run(pool, a, field, level)
                out.setdefault(field, {})[str(level)] = report(recs, field, level)
                if a.saida:
                    Path(a.saida).write_text(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
