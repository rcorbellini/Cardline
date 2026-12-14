"""Quem ganha na Arena de verdade, dia a dia (25/11/2026, o dono: "quem tá ganhando mais, quais status totais de cada um,
quais elementos, quais lvl, quais itens, como tavam as alianças"). Lê os ciclos da arena contínua (`pet._round`) do banco,
só para ler (`mode=ro`).

    uv run python scripts/bichinho_arena_dia.py                 # os últimos 7 dias
    uv run python scripts/bichinho_arena_dia.py --dias 1        # só hoje
    uv run python scripts/bichinho_arena_dia.py --dia 2026-11-24
    uv run python scripts/bichinho_arena_dia.py --dias 1 --desde 2026-12-10T14:28   # só depois de uma publicação
    uv run python scripts/bichinho_arena_dia.py --desde 2026-12-12T20:00 --ate 2026-12-12T22:00   # uma Noite da Arena
    uv run python scripts/bichinho_arena_dia.py --banco "$SCRATCH/copia/data/cardline.db"

As partes:
1. **O placar:** cada bichinho com os ciclos, os pontos por ciclo, quantas vezes foi o último em pé, os abates, as ajudas
   e o "time" (o aliado de quem derrubou).
2. **A ficha:** o nível, o par de elementos (com o Elixir do avesso, a afinidade na frente), o arquétipo, as forças com os
   itens, os itens (a raridade e o nível médio), a vida, o golpe por segundo e o poder. Desde 25/11 cada ciclo grava a ficha
   de quem lutou (`sheets`); antes disso, a ficha é a de hoje (marcada com *), montada com `petarena.fighter`.
3. **Por elemento, por arquétipo e por faixa de nível:** os pontos por ciclo e a chance de ser o último em pé, contra o
   esperado (1 em cada N lutadores).
4. **As alianças:** quem caiu junto no mesmo lado, quantas vezes, e quanto o lado venceu.
5. **O ritmo:** quanto dura cada vida (de entrar ou voltar até cair), quando cai o primeiro e quantas quedas por ciclo.
   É a régua de "a luta está rápida". Vem do `pace` gravado (desde 25/11) ou das reprises que ainda estão no banco.

Os bichinhos aparecem pelo número e pelo nome do bichinho, nunca pelo nome do dono. O modelo: só os ciclos da arena
contínua (os desafios de um contra um ficam de fora); a liga e o troféu do dia seguem as regras do jogo, não este script.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import statistics
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from itertools import combinations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import pet, petarena, petgear, petpower  # noqa: E402

BANDS = ((1, 29), (30, 59), (60, 99), (100, 149), (150, 199), (200, 10_000))
RAR = {"comum": 0, "incomum": 1, "raro": 2, "epico": 3, "lendario": 4}


def band(level: int) -> str:
    lo, hi = next(b for b in BANDS if b[0] <= level <= b[1])
    return f"{lo}+" if hi > 1000 else f"{lo}-{hi}"


def today_sheet(con: sqlite3.Connection, pet_id: int, now: float) -> dict | None:
    """A ficha de hoje de um bichinho (para os ciclos de antes do `sheets`), com a mesma conta da luta."""
    row = con.execute("SELECT * FROM pets WHERE id = ?", (pet_id,)).fetchone()
    if row is None:
        return None
    st = pet._stored(row, now)
    items = list(petgear.worn(con, row["id"]))
    f = petarena.fighter(row, {"element2": None, **st}, items, now)
    return petarena.sheet(f) | {"pet": row["id"], "user": row["user_id"], "level": pet.level_of(st.get("xp", 0)), "element": f["element"],
                                "element2": f["element2"], "swap": bool(st.get("swap")), "stats": {k: round(v) for k, v in f["stats"].items()},
                                "gear": [[g["kind"], g["rarity"], g["level"]] for g in items if g["kind"] in petgear.KINDS],
                                "relics": len([g for g in items if g["kind"] == petgear.RELIC]), "today": True}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--banco", default="data/cardline.db")
    p.add_argument("--dias", type=int, default=7, help="quantos dias para trás, contando hoje (padrão 7)")
    p.add_argument("--dia", help="um dia só (AAAA-MM-DD)")
    p.add_argument("--desde", help="só os ciclos desde esta hora (AAAA-MM-DDTHH:MM), para o antes e o depois de uma publicação")
    p.add_argument("--ate", help="só os ciclos até esta hora (AAAA-MM-DDTHH:MM): com `--desde`, uma janela (a Noite da Arena)")
    a = p.parse_args()
    con = sqlite3.connect(f"file:{a.banco}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    if a.dia:
        start = datetime.fromisoformat(a.dia)
        end = start + timedelta(days=1)
    else:
        end = datetime.now() + timedelta(days=1)
        start = (datetime.now() - timedelta(days=a.dias - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
    if a.desde:
        start = datetime.fromisoformat(a.desde)
    if a.ate:
        end = datetime.fromisoformat(a.ate)
    rows = con.execute("SELECT id, at, a_pet, a_user, log FROM pet_battles WHERE json_extract(log, '$.cycle') = 1 AND at >= ? AND at < ? ORDER BY id",
                       (start.isoformat(), end.isoformat())).fetchall()
    if not rows:
        print("Nenhum ciclo da arena nesse período.")
        return
    names = {r["id"]: r["name"] for r in con.execute("SELECT id, name FROM pets")}

    # 1. o placar, por bichinho
    tally: dict[int, Counter] = defaultdict(Counter)
    sheets: dict[int, dict] = {}  # a ficha mais nova de cada um (a gravada no ciclo)
    seen_sheet: dict[int, list[dict]] = defaultdict(list)  # todas as fichas, para as médias por elemento e arquétipo
    allies: Counter = Counter()
    allies_won: Counter = Counter()
    paces: list[dict] = []
    per_cycle = []  # (os pets do ciclo, o campeão)
    for r in rows:
        log = json.loads(r["log"])
        pets = {int(u): pid for u, pid in (log.get("pets") or {}).items()}
        champ = r["a_pet"]
        per_cycle.append((list(pets.values()), champ))
        for u, sc in (log.get("scores") or {}).items():
            pid = pets.get(int(u))
            if pid is None:
                continue
            t = tally[pid]
            t["ciclos"] += 1
            t.update({k: v for k, v in sc.items()})
            t["campeao"] += pid == champ
            t["lutadores"] += len(pets)
        sh = log.get("sheets")
        side = None
        if sh:
            for s in sh:
                sheets[s["pet"]] = s
                seen_sheet[s["pet"]].append(s)
            side = {s["pet"]: s["side"] for s in sh}
        elif log.get("fighters"):
            side = {f["pet"]: f["side"] for f in log["fighters"]}
        if side:
            win_side = side.get(champ)
            for x, y in combinations(sorted(side), 2):
                if side[x] == side[y]:
                    allies[(x, y)] += 1
                    allies_won[(x, y)] += side[x] == win_side
        if log.get("pace"):
            paces.append(log["pace"])
        elif log.get("replay"):
            paces.append(pet.arena_pace(log["replay"], len(log.get("fighters") or pets)))
    for pid in tally:
        if pid not in sheets:
            s = today_sheet(con, pid, now)
            if s:
                sheets[pid] = s
                seen_sheet[pid].append(s)

    days = sorted({r["at"][:10] for r in rows})
    print(f"== A Arena de {days[0]} a {days[-1]}: {len(rows)} ciclos, {len(tally)} bichinhos")
    print("   (* = a ficha de hoje: o ciclo é de antes de a ficha ser gravada)\n")

    # 1 e 2: o placar com a ficha
    print("== 1 e 2. Quem ganha, e como ele é")
    head = (f"{'#':>4} {'nome':12} {'ciclos':>6} {'pts/c':>6} {'último':>7} {'esper.':>6} {'abate':>6} {'ajuda':>6} {'time':>5} | "
            f"{'nív':>4} {'par':14} {'arquét.':8} {'vida':>6} {'dps':>6} {'poder':>6} {'cada':>4} {'crít':>5} | forças (com itens) | itens")
    print(head)
    order = sorted(tally, key=lambda pid: -tally[pid]["pontos"] / max(1, tally[pid]["ciclos"]))
    for pid in order:
        t, s = tally[pid], sheets.get(pid) or {}
        c = max(1, t["ciclos"])
        expected = t["ciclos"] / max(1, t["lutadores"] / t["ciclos"]) if t["ciclos"] else 0
        pair = f"{s.get('element', '?')}+{s.get('element2') or '-'}" + ("~" if s.get("swap") else "")
        gear = s.get("gear") or []
        gtext = (f"{len(gear)} peças, nív {round(statistics.mean(g[2] for g in gear))}, "
                 + ",".join(f"{n}{k[0]}" for k, n in sorted(Counter(g[1] for g in gear).items(), key=lambda kv: -RAR.get(kv[0], 0)))
                 + (f", {s['relics']} relíq." if s.get("relics") else "")) if gear else "sem itens"
        st = s.get("stats") or {}
        stats = " ".join(f"{k[:3]} {st[k]}" for k in pet.STATS if k in st)
        mark = "*" if s.get("today") else " "
        print(f"{pid:>4} {names.get(pid, '?')[:12]:12} {t['ciclos']:>6} {t['pontos'] / c:>6.1f} {t['campeao']:>4} {t['campeao'] / c:>3.0%} {expected / c:>6.0%} "
              f"{t['abate'] / c:>6.2f} {t['ajuda'] / c:>6.2f} {t['time'] / c:>5.2f} | {s.get('level', 0):>3}{mark} {pair:14} {str(s.get('lean') or '-'):8} "
              f"{s.get('hp', 0):>6} {s.get('dps', 0):>6} {s.get('power', 0):>6} {s.get('every', 0):>4} {s.get('crit', 0):>5.0%} | {stats} | {gtext}")
    print("   pts/c: os pontos por ciclo; último: quantas vezes foi o último em pé e a fração; esper.: a fração esperada com todos")
    print("   iguais (1 em cada N lutadores do ciclo); abate, ajuda e time: por ciclo; ~: com o Elixir do avesso\n")

    # 3. por elemento, arquétipo e faixa de nível
    def group(key) -> None:
        agg: dict[str, Counter] = defaultdict(Counter)
        for pid, t in tally.items():
            s = sheets.get(pid)
            if not s:
                continue
            k = key(s)
            agg[k]["ciclos"] += t["ciclos"]
            agg[k]["pontos"] += t["pontos"]
            agg[k]["campeao"] += t["campeao"]
            agg[k]["lutadores"] += t["lutadores"]
            agg[k]["bichos"] += 1
        for k, g in sorted(agg.items(), key=lambda kv: -kv[1]["pontos"] / max(1, kv[1]["ciclos"])):
            c = max(1, g["ciclos"])
            exp = g["ciclos"] / max(1, g["lutadores"] / c) / c
            print(f"   {k:14} {g['bichos']:>3} bichos · {g['ciclos']:>5} ciclos · {g['pontos'] / c:5.1f} pts/c · último {g['campeao'] / c:4.0%} (esperado {exp:4.0%})")

    print("== 3. Por elemento que lidera")
    group(lambda s: s.get("element") or "neutro")
    print("== 3. Por arquétipo")
    group(lambda s: s.get("lean") or "sem")
    print("== 3. Por faixa de nível")
    group(lambda s: band(s.get("level", 1)))
    print("== 3. Pela raridade mais alta dos itens")
    group(lambda s: max((g[1] for g in s.get("gear") or []), key=lambda k: RAR.get(k, 0), default="sem itens"))
    print()

    # 4. as alianças
    print("== 4. As alianças (do mesmo lado no começo do ciclo)")
    if not allies:
        print("   Sem o lado gravado nesse período (os ciclos gravam a ficha desde 25/11; antes, só os de reprise guardada).")
    for (x, y), n in allies.most_common(12):
        print(f"   #{x} {names.get(x, '?')[:12]:12} + #{y} {names.get(y, '?')[:12]:12} {n:>4} vezes juntos · o lado venceu {allies_won[(x, y)] / n:4.0%}")
    print()

    # 5. o ritmo
    print("== 5. O ritmo da luta (cada ciclo tem 3 min: quem cai volta em 10 s, e nos 20 s finais a areia fecha)")
    if not paces:
        print("   Sem reprise nem ritmo gravado nesse período.")
    else:
        lives = [x["life"] for x in paces if x.get("life")]
        firsts = [x["first"] for x in paces if x.get("downs")]
        downs = [x["downs"] for x in paces]
        q = lambda v: statistics.quantiles(v, n=4) if len(v) >= 4 else [min(v), statistics.median(v), max(v)]  # noqa: E731
        print(f"   {len(paces)} ciclos medidos")
        if lives:
            l1, l2, l3 = q(lives)
            print(f"   uma vida dura {l2:.1f} s (metade entre {l1:.1f} e {l3:.1f} s)")
        if firsts:
            f1, f2, f3 = q(firsts)
            print(f"   o primeiro cai em {f2:.1f} s (metade entre {f1:.1f} e {f3:.1f} s)")
        print(f"   {statistics.median(downs):.0f} quedas por ciclo (de {min(downs)} a {max(downs)})")


if __name__ == "__main__":
    main()
