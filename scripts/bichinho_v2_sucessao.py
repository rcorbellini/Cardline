"""A sucessão com a v2 (o checklist dos talentos v2, C10, A7 e V4; o resultado em `docs/bichinho-talentos-v2-rodada6-migracao.md`).

Usa a régua C (`scripts/bichinho_geracoes.py`: as contas de verdade, o banco só para ler, o sucessor vestindo os itens do
antecessor) e mede cada parte duas vezes no mesmo processo: com a chave desligada (o jogo de hoje) e com a v2 ligada
(`petskills.enable()`, os talentos pelo kit da árvore v2, `petskills.tree_kit`).

- **rancho** (C10): a sucessão típica. O que está morrendo vai para o rancho; um morador, que já subiu de nível lá, vira o
  ativo. O morador de verdade de cada conta (o de nível mais alto), com as forças, a raridade, o elemento, a linhagem, a volta
  rápida e a lembrança do dia em que nasceu, gasta os pontos no galho do antecessor e veste os itens dele. Mede a chance de
  passar a defesa logo acima do nível da conta, os níveis por dia sozinho, o farm do primeiro dia (a experiência e as moedas,
  na sala e sozinho) e os dias até o nível do antecessor, contra o ovo novo (o G1).
- **semana** (A7): o sucessor (o ovo, do nível 1) no dia 1, 3 e 7, pela experiência por dia da conta e a volta rápida, contra o
  iniciante (o primeiro bichinho de uma conta sem legado no mesmo nível, `bichinho_geracoes.novice`), o adulto (o ativo de
  uma conta do meio) e o sucessor de outra conta no mesmo dia, em duelos da arena; e a arena de seis misturada (dois de cada).
- **comeco** (V4): do 1 ao 49, o que os pontos rendem ao sucessor e a quem começa do zero: os talentos que o kit compra, a
  chance de passar no lugar principal (o sucessor) e o muro da praça (o iniciante), com e sem os talentos, e o duelo do kit
  contra o mesmo sem talentos.

    uv run python scripts/bichinho_v2_sucessao.py rancho semana comeco [--lutas 20] [--pet 72 105]

**O que fica de fora:** o sorteio das forças do ovo (a média), o treino do morador no rancho (ele não treina), a sala ao vivo com
os bichinhos de outras contas, a rede de cada um (nada aprendido) e a Noite. O bichinho aparece pelo número.
"""

from __future__ import annotations

import argparse
import copy
import json
import statistics
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

import bichinho_geracoes as G  # noqa: E402

from cardline import pet, petarena, petdefense, petgear, petskills, pettalents  # noqa: E402

ADULT = 178  # o adulto de referência (o ativo de uma conta do meio: nível 233, comum, tanque)
DAYS = (1, 3, 7)
LEVELS = (1, 10, 20, 30, 40, 49)


def mode() -> str:
    return "v2" if G.OPTS["v2"] else "hoje"


def level_after(days: float, c: int, xp_day: float, start: int = 1) -> int:
    """O nível depois de `days` dias a `xp_day` por dia, com a volta rápida até o nível `c` (o dobro de experiência)."""
    t = G.catchup_time(start, c) + days * max(1.0, xp_day)
    L = start
    while L < 4000 and G.catchup_time(L + 1, c) <= t:
        L += 1
    return L


def with_kit(a: dict, row: dict, st: dict, L: int, build: str | None = None) -> dict:
    """Os pontos do nível `L` gastos pelo kit (o de hoje ou o da v2) no galho `build` (o do antecessor)."""
    k_ = G.kit(build or a["lean"] or "golpe", L, row["element"])
    s = copy.deepcopy(st)
    s.update(talents=list(k_["talents"]), talent_tree=k_["talent_tree"],
             paths={str(10 * (i + 1)): p for i, p in enumerate(k_.get("paths") or ()) if p})
    return s


def bare(st: dict) -> dict:
    s = copy.deepcopy(st)
    s.update(talents=[], talent_tree=pettalents.new_tree(), paths={})
    return s


# --- C10: o rancho -------------------------------------------------------------------------------------------------------

def residents(con, a: dict, now: float) -> list:
    return [r for r in con.execute("SELECT * FROM pets WHERE user_id = ? AND retired_at IS NULL AND stash IS NOT NULL ORDER BY id",
                                   (a["uid"],)).fetchall()]


def run_rancho(con, now: float, accs: list[dict], out: dict) -> None:
    print(f"\n## C10: o morador do rancho que vira o ativo ({mode()})\n")
    print("| conta | quem sobe | nível | raridade | linhagem / volta rápida (do dia em que nasceu) | lembrança | pontos | talentos |"
          " passa (média) | passa no principal | níveis/dia sozinho | exp. no 1º dia (sala · sozinho) | moedas (sala · sozinho) |"
          " dias até o nível do antecessor | o ovo novo (G1): passa · níveis/dia · dias |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    res = out.setdefault("rancho", {}).setdefault(mode(), {})
    for a in accs:
        rows = residents(con, a, now)
        if not rows:
            continue
        r = max(rows, key=lambda x: json.loads(x["state"]).get("xp", 0))
        st_r = G.awake(pet._open(r, now))
        L = pet.level_of(st_r["xp"])
        row = dict(r)
        s = with_kit(a, row, st_r, L)
        m = G.medir(con, a, row, s, None, now, beira=False)
        c = st_r.get("catchup") or 0
        a2 = dict(a, catchup=c)
        fm = G.farm(a2, L, 1.0, G.solo_k(a, m["sozinho_dia"]))
        days = max(0.0, (G.catchup_time(a["L0"], c) - G.catchup_time(L, c)) / max(1.0, a["xp_day"]))
        row1, st1 = G.sucessor(a, 1)
        m1 = G.medir(con, a, row1, st1, None, now, beira=False)
        d1 = G.days_to(a["L0"], a["catchup"], a["xp_day"])
        memory = st_r.get("memory") or {}
        ratio = lambda k: (fm[k][1] / fm[k][0], fm[k][2] / fm[k][0]) if fm[k][0] else (None, None)  # noqa: E731
        xp, coins = ratio("xp"), ratio("moedas")
        res[a["name"]] = {"pet": r["id"], "L": L, "rarity": st_r.get("rarity"), "lineage": st_r.get("lineage"), "catchup": c,
                          "memory": memory.get("options"), "pontos": m["pontos"], "talentos": m["talentos"], "passa": m["passa"],
                          "principal": m["principal"], "sozinho_dia": m["sozinho_dia"], "xp": xp, "moedas": coins, "dias": days,
                          "g1": {"passa": m1["passa"], "sozinho_dia": m1["sozinho_dia"], "dias": d1}}
        f = lambda v: "—" if v is None else G.pct(v)  # noqa: E731
        print(f"| {a['name']} (nível {a['L0']}) | #{r['id']} | {L} | {st_r.get('rarity')} | {st_r.get('lineage', 0)} / {c} |"
              f" {', '.join(memory.get('options') or []) or '—'} | {m['pontos']} | {m['talentos']} | {G.pct(m['passa'])} | {G.pct(m['principal'])} |"
              f" {m['sozinho_dia']:.0f} | {f(xp[0])} · {f(xp[1])} | {f(coins[0])} · {f(coins[1])} | {days:.1f} |"
              f" {G.pct(m1['passa'])} · {m1['sozinho_dia']:.0f} · {d1:.1f} |")


# --- A7: a primeira semana -----------------------------------------------------------------------------------------------

def duel(specs: list[tuple], n: int, now: float) -> float:
    return G.arena_duel(specs, n, now)


def six(specs: list[tuple], n: int, now: float) -> list[float]:
    """A arena de seis (a rodada, sem desafio): o placar médio de cada um (`petarena.score`) em `n` rodadas."""
    total = [0.0] * len(specs)
    for k in range(n):
        t = now + k * 3 * 3600
        fighters = [petarena.fighter(row, st, items, t) for row, st, items in specs]
        side = petarena.pacts(fighters, k, None)
        winners, rp = petarena.brawl(fighters, side, t, k, petarena.TIME, last=True, hunt=False)
        for i, c in enumerate(petarena.score(rp, side, winners[0] if winners else None)):
            total[i] += c["pontos"] / n
    return total


def successor_on(a: dict, days: float) -> tuple[int, dict, dict]:
    L = level_after(days, a["catchup"], a["xp_day"])
    row, st = G.sucessor(a, L)
    return L, row, st


def run_semana(con, now: float, accs: list[dict], out: dict, n: int) -> None:
    print(f"\n## A7: o sucessor na primeira semana ({mode()}; {n} duelos por par, metade com os papéis trocados)\n")
    adult = next((x for x in accs if x["row"]["id"] == ADULT), None)
    print("| conta | dia | nível | contra o iniciante do mesmo nível | contra o adulto (#178, 233) | contra o sucessor de outra conta (nível) |")
    print("|---|---|---|---|---|---|")
    res = out.setdefault("semana", {}).setdefault(mode(), {})
    for i, a in enumerate(accs):
        b = accs[(i + 1) % len(accs)]
        for d in DAYS:
            L, row, st = successor_on(a, d)
            me = (row, st, a["items"])
            nov = G.novice(a, L)
            vs_nov = duel([me, nov], n, now)
            vs_adult = duel([me, (dict(adult["row"]), adult["st"], adult["items"])], n, now) if adult and adult is not a else None
            Lb, rb, sb = successor_on(b, d)
            rb = dict(rb, id=rb["id"] - 10 ** 5)
            vs_other = duel([me, (rb, sb, b["items"])], n, now)
            res[f"{a['name']}:{d}"] = {"L": L, "novato": vs_nov, "adulto": vs_adult, "outro": vs_other, "outro_L": Lb}
            print(f"| {a['name']} | {d} | {L} | {G.pct(vs_nov)} | {'—' if vs_adult is None else G.pct(vs_adult)} | {G.pct(vs_other)} ({b['name']}, {Lb}) |")
    print("\n**A arena de seis misturada** (o placar médio por rodada: abate 3, ajuda 2, time 1, último 3), no dia 3: dois sucessores"
          " de contas diferentes, o adulto (#178) e outro do meio, e dois iniciantes do nível dos sucessores.\n")
    print("| sucessores | sucessor A | sucessor B | adulto #178 | adulto 2 | iniciante A | iniciante B |")
    print("|---|---|---|---|---|---|---|")
    mids = [x for x in accs if x is not adult and 100 <= x["L0"] <= 240]
    for i, a in enumerate(accs):
        b = accs[(i + 1) % len(accs)]
        if adult is None or a is adult or b is adult or not mids:
            continue
        other = next((x for x in mids if x not in (a, b)), mids[0])
        La, ra, sa = successor_on(a, 3)
        Lb, rb, sb = successor_on(b, 3)
        rb = dict(rb, id=rb["id"] - 10 ** 5)
        na, nb = G.novice(a, La), G.novice(b, Lb)
        nb = (dict(nb[0], id=nb[0]["id"] - 10 ** 5), nb[1], [dict(x, pet_id=nb[0]["id"] - 10 ** 5) for x in nb[2]])
        pts = six([(ra, sa, a["items"]), (rb, sb, b["items"]), (dict(adult["row"]), adult["st"], adult["items"]),
                   (dict(other["row"]), other["st"], other["items"]), na, nb], n, now)
        res[f"seis:{a['name']}+{b['name']}"] = pts
        print(f"| {a['name']} ({La}) + {b['name']} ({Lb}); o 2º adulto {other['name']} | " + " | ".join(f"{p:.1f}" for p in pts) + " |")


# --- V4: do 1 ao 49 ------------------------------------------------------------------------------------------------------

def run_comeco(con, now: float, accs: list[dict], out: dict, n: int) -> None:
    print(f"\n## V4: do 1 ao 49 ({mode()})\n")
    print("| conta (galho) | nível | pontos | o que o kit compra | sucessor: passa no principal (sem talentos) | iniciante: muro da praça (sem talentos) |"
          " duelo do kit contra o mesmo sem talentos: sucessor · iniciante |")
    print("|---|---|---|---|---|---|---|")
    res = out.setdefault("comeco", {}).setdefault(mode(), {})
    for a in accs:
        for L in LEVELS:
            row, st = G.sucessor(a, L)
            plain = bare(st)
            f = lambda s: petdefense.fighter(row, s, a["items"], now, True, a["main"])  # noqa: E731
            start = a["defs"].get(a["main"], (1, 1))[0]
            p_kit, p_bare = G.pace(a["main"], f(st), start), G.pace(a["main"], f(plain), start)
            nrow, nst, nitems = G.novice(a, L) if L > 1 else (*G.sucessor(a, 1, heir=False, catchup=0), [])
            if L == 1:
                nst["lineage"] = 0
                nitems = [{"id": 10 ** 7, "kind": "elmo", "shape": 0, "rarity": "comum", "level": 1, "element": None, "seed": 7,
                           "pet_id": nrow["id"], "refine": 0, "quality": None, "effect": None, "source": "presente"}]
            nf = lambda s: petdefense.fighter(nrow, s, nitems, now, True, "praca")  # noqa: E731
            w_kit, w_bare = G.wall("praca", nf(nst)), G.wall("praca", nf(bare(nst)))
            d_suc = duel([(row, st, a["items"]), (dict(row, id=row["id"] - 1), plain, a["items"])], n, now) if st["talents"] else None
            d_nov = duel([(nrow, nst, nitems), (dict(nrow, id=nrow["id"] - 1), bare(nst), nitems)], n, now) if nst["talents"] else None
            bought = ", ".join(f"{k} {st['talents'].count(k)}" for k in dict.fromkeys(st["talents"])) or "—"
            res[f"{a['name']}:{L}"] = {"pontos": pettalents.earned(L), "kit": st["talents"], "passa": (p_kit, p_bare), "muro": (w_kit, w_bare),
                                       "duelo": (d_suc, d_nov)}
            g = lambda v: "—" if v is None else G.pct(v)  # noqa: E731
            print(f"| {a['name']} ({a['lean']}) | {L} | {pettalents.earned(L)} | {bought} | {G.pct(p_kit)} ({G.pct(p_bare)}) | {w_kit} ({w_bare}) |"
                  f" {g(d_suc)} · {g(d_nov)} |")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("partes", nargs="*", default=["rancho", "semana", "comeco"])
    p.add_argument("--banco", type=Path, default=G.DB)
    p.add_argument("--nivel", type=int, default=80, help="o nível mínimo do antecessor")
    p.add_argument("--pet", type=int, nargs="*", default=[], help="só estes antecessores (o ativo de cada conta)")
    p.add_argument("--lutas", type=int, default=20)
    p.add_argument("--so", choices=("hoje", "v2"), help="só uma das duas rodadas")
    p.add_argument("--saida", type=Path)
    a = p.parse_args()
    con = G.open_db(a.banco)
    now = time.time()
    t0 = time.time()
    out: dict = {"when": now}
    for v2 in (False, True):
        if a.so and a.so != ("v2" if v2 else "hoje"):
            continue
        if v2:
            G.OPTS["v2"] = True
            petskills.enable()
        accs = G.accounts(con, now, a.nivel, a.pet)
        if a.pet and ADULT not in a.pet and "semana" in a.partes:  # o adulto de referência entra sempre na semana
            accs += G.accounts(con, now, 1, [ADULT])
        if "rancho" in a.partes:
            run_rancho(con, now, accs, out)
        if "semana" in a.partes:
            run_semana(con, now, accs, out, a.lutas)
        if "comeco" in a.partes:
            run_comeco(con, now, [x for x in accs if not a.pet or x["row"]["id"] in a.pet], out, a.lutas)
    print(f"\n({time.time() - t0:.0f} s; banco {a.banco.name})")
    if a.saida:
        a.saida.write_text(json.dumps(out, default=str, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
