"""As curvas das forças (a sugestão #53 da caixa, 09/12/2026: docs/bichinho-sugestoes/53-curvas.md).

O crítico tem rendimento decrescente (as faixas, `petpower.CRIT_BANDS`): cada ponto efetivo custa mais bruto. A sugestão
pergunta onde mais isso faz falta (o ritmo, o alcance, a defesa). Esta régua mede, sem mexer no jogo, com o banco só
lendo (`mode=ro`), os bichinhos vivos de nível 30 para cima, com os itens vestidos e os talentos:

- `uso`: o que cada força vira na arena (`petarena.fighter`, que é também o lutador dos chefões, `petreunion.brawler`) e
  na defesa (`petdefense.fighter`): o ritmo, o alcance, os passos, o crítico, o acerto e a esquiva contra o treinador, o
  quanto a defesa segura, e o que os talentos somam (a guarda, os espinhos, o roubo de vida, o eco...), com o teto da
  defesa (`petpower.CAPS`) ao lado. O bichinho aparece pelo número, nunca pelo nome do dono;
- `dobra`: o quanto cada força rende ao dobrar e ao dobrar de novo (×1, ×2, ×4 na força treinada), no dano por segundo e
  na vida que aguenta, na arena e na defesa. Com a força linear, a segunda dobra rende parecido com a primeira; com a
  curva (o crítico), bem menos. É a pergunta da sugestão: onde o número cresce sem que cada ponto valha menos.

- `noite`: a Arena da Noite com os bichinhos de verdade (`--pets`, os da Noite de 09/12/2026), ciclo a ciclo como o jogo
  faz (`pet._round`: as alianças, a luta com volta e a areia que fecha), em três regras do alcance: a de hoje, o alcance de
  todos igual à mediana (o que sobra da vantagem não é do alcance) e o alcance nas faixas do crítico (`REACH_BANDS`). Mostra
  os pontos por ciclo e a parte de cada um, os abates e quantas vezes foi o último em pé.

    uv run python scripts/bichinho_curvas.py uso dobra
    uv run python scripts/bichinho_curvas.py dobra --pet 163
- `foco`: o foco de cada força (o pedido do dono de 10/12/2026: "o que seria o foco desse status"). O que cada build treina
  nos bichinhos de verdade; o quanto +25% em cada força rende a cada build (as builds de `arena_balance.py`: os talentos e as
  escolhas de cada arquétipo e as forças de cada jeito de treinar, no nível 200 com itens 800 lendários); e o poder por
  minuto de cada build na garra de hoje (por golpe) e nas três propostas: `relogio` (a garra enche no tempo, no ritmo do
  centro do nível), `mana` (no tempo, e mais com a inteligência acima da média) e `centro` (por golpe, só até o ritmo do
  centro). O ritmo do centro é o de quem tem a velocidade igual à média das próprias forças.

    uv run python scripts/bichinho_curvas.py noite --pets 72,163,105,178,90 --ciclos 20
    uv run python scripts/bichinho_curvas.py foco

Fica de fora: a rede aprendida (o humor muda o ritmo e o crítico no meio da luta), o tempo do lugar (a régua usa a
Praça para os dois) e o jeito de cada contexto usar o número (a areia da arena cabe o maior alcance, `ZOOM`).
"""

from __future__ import annotations

import argparse
import sqlite3
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import pet, petarena, petdefense, petgear, petpower, pettalents  # noqa: E402

DB = Path.home() / "cardline" / "data" / "cardline.db"
PLACE = "praca"
MIN_LEVEL = 30
LABEL = {"forca": "força", "velocidade": "velocidade", "destreza": "destreza", "inteligencia": "inteligência",
         "defesa": "defesa", "vida": "vida"}


def pets(con: sqlite3.Connection, now: float, only: int | None = None) -> list[tuple]:
    """Os bichinhos vivos de nível `MIN_LEVEL` para cima (ou só `only`), com o estado acordado e os itens vestidos."""
    out = []
    for r in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} ORDER BY id").fetchall():
        if only and r["id"] != only:
            continue
        st = pet._open(r, now)
        if st["dead"] or (st.get("level", 0) < MIN_LEVEL and not only):
            continue
        st = dict(st, sleep=None, trip=None)  # acordado e no lugar: a régua quer o lutador, não a hora
        out.append((r, st, petgear.worn(con, r["id"])))
    return out


def arena(r, st, items, now, coach: dict | None = None) -> dict:
    """O lutador da arena e o que ele vira contra o treinador (o Professor Apito): o dano por segundo do golpe e do poder,
    a vida que aguenta (a vida pela parte do golpe dele que passa) e os números de relance. Na `dobra`, o treinador é o do
    bichinho de hoje (`coach`): o do jogo é a média das forças dele, e cresceria junto com a força dobrada."""
    f = petarena.fighter(r, st, items, now, PLACE, "pvp")
    c = coach or petarena.coach(st, now, PLACE)
    crit = petpower.crit(f["crit"])
    hit = petarena.hit_chance(f["dex"], c["vel"])
    golpe = f["dmg"] * (1 + crit * (petarena.CRIT_K + f["critdmg"] - 1)) * petarena.through(c["armor"], False, f["dmg"])
    size = f["splash"] * petpower.POWER_K
    poder = size * petarena.through(c["armor"], True, size) / max(1, f["every"])
    passes = petarena.through(f["armor"], False, c["dmg"]) * (1 - f["guard"]) * petarena.hit_chance(c["dex"], f["vel"])
    return {"dps": f["rate"] * (hit * golpe + poder), "ehp": f["hp_max"] / max(passes, 1e-9), "rate": f["rate"],
            "reach": f["reach"], "speed": f["speed"], "crit": crit, "hit": hit, "dodge": 1 - petarena.hit_chance(c["dex"], f["vel"]),
            "hold": 1 - petarena.through(f["armor"], False, c["dmg"]), "every": f["every"], "f": f}


def defense(r, st, items, now, coach: dict | None = None) -> dict:
    """O lutador da defesa (o dono no posto dele): o dano por segundo do golpe e do poder nos monstrinhos sem casca, e a vida
    que aguenta a mordida da sobrevivência (a guarda e a defesa, `petdefense.simulate`, `bite`)."""
    f = petdefense.fighter(r, st, items, now, True, PLACE)
    golpe = f["dmg"] * (1 + f["crit"] * (1 + f["critdmg"]))
    poder = f["splash"] * petpower.POWER_K / max(1, f["every"])
    passes = (1 - f["guard"] + .5 * f.get("spell_guard", 0.0)) * 100 / (100 + .5 * f["defense"])
    return {"dps": f["rate"] * (golpe + poder), "ehp": f["hp"] / max(passes, 1e-9), "rate": f["rate"], "reach": f["reach"],
            "crit": f["crit"], "slow": f["slow"], "every": f["every"], "f": f}


def _q(xs: list[float]) -> str:
    xs = sorted(xs)
    return f"{xs[0]:9.3g} {statistics.median(xs):9.3g} {xs[-1]:9.3g}"


def cmd_uso(con, now, a) -> None:
    rows = pets(con, now, a.pet)
    A = [arena(*x, now) for x in rows]
    D = [defense(*x, now) for x in rows]
    print(f"== o que as forças viram ({len(rows)} bichinhos vivos de nível {MIN_LEVEL}+; menor, mediana e maior)")
    print(f"{'':30} {'menor':>9} {'mediana':>9} {'maior':>9}")
    for label, xs in (("arena: ritmo (golpes/s)", [x["rate"] for x in A]), ("defesa: ritmo (golpes/s)", [x["rate"] for x in D]),
                      ("arena: alcance", [x["reach"] for x in A]), ("defesa: alcance (o caminho tem 100)", [x["reach"] for x in D]),
                      ("arena: passos/s", [x["speed"] for x in A]),
                      ("arena: crítico efetivo", [x["crit"] for x in A]), ("defesa: crítico efetivo", [x["crit"] for x in D]),
                      ("arena: acerto no treinador", [x["hit"] for x in A]), ("arena: esquiva do treinador", [x["dodge"] for x in A]),
                      ("arena: a defesa segura", [x["hold"] for x in A]), ("defesa: lentidão em volta", [x["slow"] for x in D]),
                      ("arena: poder a cada", [x["every"] for x in A]), ("defesa: poder a cada", [x["every"] for x in D])):
        print(f"{label:30} {_q(xs)}")
    print("\n== o que os talentos e os itens somam (na arena, sem teto; na defesa, com o teto de petpower.CAPS)")
    print(f"{'':12} {'arena: maior':>13} {'quantos > teto':>15} {'teto da defesa':>15}")
    for key in ("guard", "thorns", "lifesteal", "echo", "chill", "disrupt", "taunt", "double", "bleed", "critdmg"):
        xs = [x["f"].get(key, 0.0) for x in A]
        cap = petpower.CAPS.get(key)
        over = sum(v > cap for v in xs) if cap else 0
        print(f"{key:12} {max(xs):13.3f} {over if cap else '—':>15} {cap if cap else '—':>15}")


def _scaled(st: dict, stat: str, k: float) -> dict:
    return dict(st, stats=dict(st["stats"], **{stat: st["stats"][stat] * k}))


def cmd_dobra(con, now, a) -> None:
    rows = pets(con, now, a.pet)
    print(f"== dobrar cada força (×2) e dobrar de novo (×4), em {len(rows)} bichinhos: o dano por segundo (dps) e a vida que aguenta\n"
          f"   (vida). O ganho do ×2 é o menor e o maior entre eles (depende da build: o arcano não usa a força). A curva é o ganho do\n"
          f"   ×4 sobre o do ×2, a mediana dos bichinhos em que a força pesa: 3 é linear (cada ponto vale o mesmo); abaixo de 3, cada\n"
          f"   ponto vale menos (o crítico, nas faixas); acima de 3, cada ponto vale MAIS que o anterior")
    coaches = [petarena.coach(st, now, PLACE) for _, st, _ in rows]
    what = {"forca": "golpe", "velocidade": "ritmo, passos, esquiva", "destreza": "alcance, crítico, acerto",
            "inteligencia": "poder", "defesa": "defesa, lentidão", "vida": "vida"}
    for name, fn in (("arena (e os chefões)", arena), ("defesa", defense)):
        base = [fn(*x, now, c) for x, c in zip(rows, coaches)]
        keep = [i for i, b in enumerate(base) if b["dps"] > 0]  # quem está fora da luta (dormindo de verdade) não entra
        print(f"\n-- {name}")
        print(f"{'força':14} {'dps ×2':>11} {'curva':>6} {'vida ×2':>11} {'curva':>6}   o que ela move")
        for stat in pet.STATS:
            got = {k: [fn(r, _scaled(st, stat, k), it, now, c) for (r, st, it), c in zip(rows, coaches)] for k in (2.0, 4.0)}
            cols = []
            for key in ("dps", "ehp"):
                g2 = [got[2.0][i][key] / base[i][key] for i in keep]
                g4 = [got[4.0][i][key] / base[i][key] for i in keep]
                curves = [(b4 - 1) / (b2 - 1) for b2, b4 in zip(g2, g4) if b2 - 1 > .05]
                cols += [f"{min(g2):5.2f}–{max(g2):<5.2f}", f"{statistics.median(curves):6.2f}" if curves else f"{'—':>6}"]
            print(f"{LABEL[stat]:14} {cols[0]:>11} {cols[1]} {cols[2]:>11} {cols[3]}   {what[stat]}")


REACH_BANDS = petpower.CRIT_BANDS  # o alcance nas faixas do crítico, lido em unidades de alcance: até 50 inteiro, depois cada ponto custa 10, 30...


def band(raw: float, bands: tuple) -> float:
    """O efetivo de um bruto nas faixas (`petpower.crit`, em unidades em vez de porcentagem): cada faixa custa `cost` do
    bruto por ponto; depois da última, o custo dela."""
    pts, left, low = 0.0, max(0.0, raw), 0
    for top, cost in bands:
        span = (top - low) * cost
        if left <= span:
            return pts + left / cost
        pts, left, low = top, left - span, top
    return pts + left / bands[-1][1]


def cmd_noite(con, now, a) -> None:
    from cardline import petarena as ar
    ids = [int(x) for x in a.pets.split(",")]
    rows = {r["id"]: (r, st, it) for r, st, it in pets(con, now) if r["id"] in ids}
    rows = [rows[i] for i in ids if i in rows]
    base = [ar.fighter(r, st, it, now, ar.ARENA) for r, st, it in rows]
    mid = statistics.median(f["reach"] for f in base)
    rules = {"hoje": lambda f: f["reach"], f"todos com {mid:.0f}": lambda f: mid, "faixas": lambda f: band(f["reach"], REACH_BANDS)}
    print(f"== a Noite refeita ({len(rows)} bichinhos, {a.ciclos} ciclos de {pet.ROUND_EVERY // 60} min por regra; o alcance de cada um em cada regra)")
    print("   " + "  ".join(f"#{r['id']}: " + " / ".join(f"{fn(f):.0f}" for fn in rules.values()) for (r, _, _), f in zip(rows, base)))
    for name, fn in rules.items():
        got = {r["id"]: Counter() for r, _, _ in rows}
        for c in range(a.ciclos):
            fighters = [dict(ar.fighter(r, st, it, now, ar.ARENA), state=st) for r, st, it in rows]
            for f in fighters:
                f["reach"] = fn(f)
            salt = 900_000 + c
            side = ar.pacts(fighters, salt, None)
            winners, replay = ar.brawl(fighters, side, now, salt, limit=pet.ROUND_FIGHT, last=True, hunt=False, respawn=pet.RESPAWN)
            acts = ar.score(replay, side, winners[0] if winners else None)
            total = sum(x["pontos"] for x in acts) or 1
            for (r, _, _), x in zip(rows, acts):
                got[r["id"]].update(pontos=x["pontos"], abate=x["abate"], ultimo=x["ultimo"], parte=x["pontos"] / total)
        print(f"\n-- {name}")
        print(f"{'bichinho':10} {'pontos/ciclo':>13} {'parte':>7} {'abates/ciclo':>13} {'último em pé':>13}")
        for (r, _, _) in rows:
            g = got[r["id"]]
            print(f"#{r['id']:<9} {g['pontos'] / a.ciclos:13.1f} {g['parte'] / a.ciclos:7.0%} {g['abate'] / a.ciclos:13.1f} {g['ultimo']:13}")


def _center(f: dict, st: dict, k: float) -> float:
    """O ritmo do centro: o de quem tem a velocidade igual à média das próprias forças (os mesmos talentos e itens)."""
    stats = st["stats"]
    mean = sum(stats.values()) / len(stats)
    return f["rate"] * (1 + mean / k) / (1 + stats["velocidade"] / k)


def garra_options(f: dict, st: dict, k: float) -> dict[str, float]:
    """Os poderes por segundo na garra de hoje e nas três propostas."""
    stats = st["stats"]
    mean = sum(stats.values()) / len(stats)
    c = _center(f, st, k)
    every = max(1, f["every"])
    return {"hoje": f["rate"] / every, "relogio": c / every, "mana": c * stats["inteligencia"] / mean / every,
            "centro": min(f["rate"], c) / every}


KITS = {"tanque": ("tanque", "tanque"), "golpe forte": ("golpe", "forte"), "golpe veloz": ("golpe", "veloz"),
        "arcano": ("arcano", "sabio"), "atirador": ("golpe", "atirador")}


def cmd_foco(con, now, a) -> None:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import arena_balance as AB
    print("== o que cada build treina hoje (os bichinhos vivos de nível 30+; a parte de cada força no treino, sem os itens)")
    by: dict[str, list] = {}
    for r, st, it in pets(con, now):
        by.setdefault(pettalents.lean(st) or "sem arquétipo", []).append(st["stats"])
    print(f"{'build':14} {'n':>2} " + " ".join(f"{LABEL[s][:7]:>8}" for s in pet.STATS))
    for lean, rows in sorted(by.items()):
        share = {s: statistics.mean(x[s] / sum(x.values()) for x in rows) for s in pet.STATS}
        print(f"{lean:14} {len(rows):2} " + " ".join(f"{share[s]:8.0%}" for s in pet.STATS))

    print("\n== o quanto +25% em cada força rende a cada build (o dano por segundo e a vida que aguenta, em %; nível 200, itens 800 lendários)")
    for name, (kit, train) in KITS.items():
        row, st, items = AB.make(7, level=200, build=train, gear=(800, "lendario"), **{k: v for k, v in AB.BUILD_KITS[kit].items()})
        c = petarena.coach(st, now, PLACE)
        A0, D0 = arena(row, st, items, now, c), defense(row, st, items, now, c)
        cells = []
        for stat in pet.STATS:
            up = dict(st, stats=dict(st["stats"], **{stat: st["stats"][stat] * 1.25}))
            A1, D1 = arena(row, up, items, now, c), defense(row, up, items, now, c)
            cells.append((A1["dps"] / A0["dps"] - 1, A1["ehp"] / A0["ehp"] - 1, D1["dps"] / D0["dps"] - 1, D1["ehp"] / D0["ehp"] - 1))
        print(f"\n-- {name} (o talento do {kit}, o treino {train})")
        print(f"{'força':14} {'arena dano':>10} {'arena vida':>10} {'defesa dano':>11} {'defesa vida':>11}")
        for stat, (ad, av, dd, dv) in zip(pet.STATS, cells):
            print(f"{LABEL[stat]:14} {ad:+10.0%} {av:+10.0%} {dd:+11.0%} {dv:+11.0%}")

    print("\n== a garra: os poderes por minuto na arena (hoje, por golpe) e nas propostas; e o dano por segundo de cada uma, em vezes o de hoje")
    print(f"{'quem':22} {'golpes/s':>8} {'a cada':>6} " + " ".join(f"{k:>8}" for k in ("hoje", "relogio", "mana", "centro")) + "   dano: " + " ".join(f"{k:>7}" for k in ("relogio", "mana", "centro")))

    def show(label, f, st, c):
        g = garra_options(f, st, petarena.RATE_V)
        size = f["splash"] * petpower.POWER_K * petarena.through(c["armor"], True, f["splash"] * petpower.POWER_K)
        crit = petpower.crit(f["crit"])
        golpe = f["rate"] * f["dmg"] * (1 + crit * (petarena.CRIT_K + f["critdmg"] - 1)) * petarena.through(c["armor"], False, f["dmg"])
        dps = lambda pw: golpe + pw * size  # noqa: E731
        print(f"{label:22} {f['rate']:8.2f} {f['every']:6} " + " ".join(f"{g[k] * 60:8.1f}" for k in ("hoje", "relogio", "mana", "centro"))
              + "   dano: " + " ".join(f"{dps(g[k]) / dps(g['hoje']):7.2f}" for k in ("relogio", "mana", "centro")))

    for name, (kit, train) in KITS.items():
        row, st, items = AB.make(7, level=200, build=train, gear=(800, "lendario"), **{k: v for k, v in AB.BUILD_KITS[kit].items()})
        show(name, petarena.fighter(row, st, items, now, PLACE, "pvp"), st, petarena.coach(st, now, PLACE))
    for r, st, it in pets(con, now):
        show(f"#{r['id']} ({pettalents.lean(st) or '—'}, nv {st.get('level', 0)})", petarena.fighter(r, st, it, now, PLACE, "pvp"), st,
             petarena.coach(st, now, PLACE))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("parts", nargs="*", default=["uso", "dobra"])
    p.add_argument("--pet", type=int, help="só este bichinho (o número)")
    p.add_argument("--pets", default="72,163,105,178,90", help="a Noite: os bichinhos (os números)")
    p.add_argument("--ciclos", type=int, default=20, help="a Noite: os ciclos de cada regra")
    a = p.parse_args()
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    for part in a.parts:
        {"uso": cmd_uso, "dobra": cmd_dobra, "noite": cmd_noite, "foco": cmd_foco}[part](con, now, a)
        print()


if __name__ == "__main__":
    main()
