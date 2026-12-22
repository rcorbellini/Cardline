"""O painel do equilíbrio do bichinho: lê as métricas (petmetrics) e mostra o que os jogos com equilíbrio vivo acompanham
(09/12/2026, o dono: "precisamos colocar máximo de métrica possível pra poder ter balanceamento correto"). Só lê o banco
(`mode=ro`). As contas aparecem pelo número, nunca pelo nome.

    uv run python scripts/bichinho_painel.py                      # os últimos 7 dias, tudo
    uv run python scripts/bichinho_painel.py --dias 1 --parte defesa
    uv run python scripts/bichinho_painel.py --versao 2026-12-09b   # só o que veio de uma versão do equilíbrio

As partes:
- **defesa** (a curva de dificuldade, como a taxa de passar por fase dos jogos de fase): por lugar e faixa de nível, as
  rodadas, quantas passaram, quantas seguraram sem lutar (o muro), as quedas por rodada e o tempo da leva; e, por conta, as
  rodadas no muro e os níveis por dia.
- **builds** (o desempenho por jeito de lutar, como a taxa de vitória por personagem): o dano por segundo, a parte de cada
  canal no dano, as quedas por rodada e o recebido, pelo jeito de lutar (a foto do dia) e pelo elemento.
- **carregar**: quantas subidas de cada conta vieram de uma sala acima do nível dela (o amigo que leva).
- **economia** (as torneiras e os ralos, como o relatório mensal de economia dos jogos online): por recurso, o que entrou
  e saiu, de onde e para onde, e o saldo por dia.
- **hora** (a Hora dos Chefes, `cardline/pethora.py`, desde 21/12/2026; o dono: "deixar farmar os chefes [...] se sobrar muito
  Gold aí vemos alguma forma de contornar"): por dia com Hora, as contas que levaram moedas dela, as moedas dos chefões
  (`hora_chefoes`) e do baú (`hora`), a mediana e o p90 por conta, e quantos dias de moedas da própria conta a Hora valeu
  (a Hora sobre a mediana diária da conta nos outros dias da janela); e as lutas dos chefões dela (quantos caíram e o tempo).
- **estoque**: a distribuição do que as contas guardam (a mediana, o p90 e o maior), da foto do dia.
- **uso**: as contas ativas por dia, as rotas mais chamadas e a energia gasta em cada coisa.
- **motor** (o motor único, `cardline/petfighter.py`, desde 10/12/2026): por entrada (a defesa, a arena, os chefões), quem
  respondeu (o motor de hoje ou o lutador único), quantas fichas o paralelo conferiu no jogo de verdade, quantas diferiram
  e em que campo, os erros e o tempo de cada motor na mesma ficha; e quantas rodadas, lutas de chefão e ciclos da arena
  cada motor calculou. Com `--motor`, as partes da defesa, das builds e do carregar ficam só com as rodadas daquele motor
  (o que veio antes de 10/12 conta como `antigo`).

Como ler: mediana e p90, nunca só a média (uma conta que joga muito puxa a média). Compare sempre a mesma parte antes e
depois de uma mudança, pela versão (`--versao`) ou pelo motor (`--motor antigo`, `--motor defesa`, `--motor unico`).
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import statistics
import time
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHANNELS = ("golpe", "critico", "poder", "combo", "salto", "fogo", "sangria", "espinhos")
MOTOR: str | None = None  # --motor: só as rodadas daquele motor (petfighter.stage)
MOTOR_SQL = " AND COALESCE(json_extract(data, '$.motor'), 'antigo') = ?"


def pct(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    values = sorted(values)
    return values[min(len(values) - 1, int(q * len(values)))]


def band(level: int | None, size: int) -> str:
    if level is None:
        return "muro"
    lo = level // size * size
    return f"{lo}-{lo + size - 1}"


def defense(con: sqlite3.Connection, since: str, ver: str | None, size: int) -> None:
    print("## A defesa: a curva de dificuldade\n")
    where, args = "day >= ?", [since]
    if ver:
        where, args = where + " AND ver = ?", args + [ver]
    if MOTOR:
        where, args = where + MOTOR_SQL, args + [MOTOR]
    rows = con.execute(f"SELECT * FROM pet_rounds WHERE {where} ORDER BY at", args).fetchall()
    if not rows:
        print("(nenhuma rodada no período)\n")
        return
    cell: dict[tuple, list] = defaultdict(list)
    for r in rows:
        cell[(r["place"], band(r["level"], size))].append(r)
    print(f"{'lugar':10} {'níveis':11} {'rodadas':>8} {'passou':>7} {'muro':>6} {'quedas/rod':>10} {'leva (s)':>9} {'contas':>7}")
    for (place, b), rs in sorted(cell.items(), key=lambda kv: (kv[0][0], kv[0][1] == "muro", int(kv[0][1].split("-")[0]) if kv[0][1] != "muro" else 0)):
        fought = [r for r in rs if not r["held"]]
        passed = sum(1 for r in fought if r["passed"])
        print(f"{place:10} {b:11} {len(rs):>8} {passed / len(fought) if fought else 0:>7.0%} {sum(r['held'] for r in rs) / len(rs):>6.0%} "
              f"{statistics.mean(r['falls'] or 0 for r in fought) if fought else 0:>10.2f} "
              f"{statistics.median(r['secs'] or 0 for r in fought) if fought else 0:>9.0f} {statistics.mean(r['users'] for r in rs):>7.1f}")
    # por conta: as rodadas em cada resultado e os níveis por dia
    per: dict[str, Counter] = defaultdict(Counter)
    days: dict[str, set] = defaultdict(set)
    for r in rows:
        for u, o in json.loads(r["data"]).get("users", {}).items():
            per[u][o["outcome"]] += 1
            per[u]["níveis"] += o["to"] - o["from"]
            days[u].add(r["day"])
    print(f"\n{'conta':>6} {'rodadas':>8} {'passou':>7} {'muro':>6} {'segurou':>8} {'níveis/dia':>11}")
    for u, c in sorted(per.items(), key=lambda kv: -sum(kv[1].values())):
        total = c["passou"] + c["muro"] + c["segurou"]
        print(f"{u:>6} {total:>8} {c['passou'] / total:>7.0%} {c['muro'] / total:>6.0%} {c['segurou'] / total:>8.0%} {c['níveis'] / len(days[u]):>11.0f}")
    print()


def builds(con: sqlite3.Connection, since: str, ver: str | None) -> None:
    print("## As builds: o desempenho por jeito de lutar e por elemento (rodadas lutadas da defesa)\n")
    lean = {}  # o jeito de lutar de cada bichinho, da foto mais recente
    for r in con.execute("SELECT pet_id, data FROM pet_snapshots WHERE day >= ? ORDER BY day", (since,)):
        lean[str(r["pet_id"])] = json.loads(r["data"]).get("lean") or "sem"
    where, args = "day >= ? AND held = 0", [since]
    if ver:
        where, args = where + " AND ver = ?", args + [ver]
    if MOTOR:
        where, args = where + MOTOR_SQL, args + [MOTOR]
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in con.execute(f"SELECT data, secs FROM pet_rounds WHERE {where}", args):
        for pid, p in json.loads(r["data"]).get("pets", {}).items():
            st = p.get("stats") or {}
            dealt = sum(st.get(k, 0) for k in CHANNELS)
            row = {"dps": dealt / max(1.0, r["secs"] or 1.0), "falls": p.get("falls", 0), "taken": st.get("recebido", 0), "dealt": dealt,
                   "kills": st.get("abatidos", 0), "blocked": st.get("bloqueado", 0), "ch": {k: st.get(k, 0) for k in CHANNELS}}
            groups[f"jeito:{lean.get(pid, '?')}"].append(row)
            groups[f"elemento:{p.get('element') or '?'}"].append(row)
    if not groups:
        print("(nenhuma rodada lutada no período)\n")
        return
    print(f"{'grupo':18} {'rodadas':>8} {'dano/s p50':>11} {'p90':>9} {'quedas/rod':>10} {'abates':>7} {'segurados':>9}  canais")
    for g, rs in sorted(groups.items()):
        dps = [x["dps"] for x in rs]
        ch = Counter()
        for x in rs:
            ch.update(x["ch"])
        tot = sum(ch.values()) or 1
        mix = " ".join(f"{k} {v / tot:.0%}" for k, v in ch.most_common(4) if v)
        print(f"{g:18} {len(rs):>8} {pct(dps, .5):>11.3g} {pct(dps, .9):>9.3g} {statistics.mean(x['falls'] for x in rs):>10.2f} "
              f"{statistics.mean(x['kills'] for x in rs):>7.1f} {statistics.mean(x['blocked'] for x in rs):>9.1f}  {mix}")
    print()


def carry(con: sqlite3.Connection, since: str, ver: str | None) -> None:
    print("## Carregar: as subidas de cada conta numa sala acima do nível dela\n")
    where, args = "day >= ? AND passed = 1", [since]
    if ver:
        where, args = where + " AND ver = ?", args + [ver]
    if MOTOR:
        where, args = where + MOTOR_SQL, args + [MOTOR]
    up: dict[str, Counter] = defaultdict(Counter)
    for r in con.execute(f"SELECT level, data FROM pet_rounds WHERE {where}", args):
        for u, o in json.loads(r["data"]).get("users", {}).items():
            if o["outcome"] == "passou":
                up[u]["subiu"] += 1
                if o["from"] < r["level"]:
                    up[u]["carregada"] += 1
                    up[u]["distância"] += r["level"] - o["from"]
    if not up:
        print("(nenhuma subida no período)\n")
        return
    print(f"{'conta':>6} {'subidas':>8} {'carregada':>10} {'distância média':>16}")
    for u, c in sorted(up.items(), key=lambda kv: -kv[1]["subiu"]):
        print(f"{u:>6} {c['subiu']:>8} {c['carregada'] / c['subiu']:>10.0%} {c['distância'] / c['carregada'] if c['carregada'] else 0:>16.0f}")
    print()


def economy(con: sqlite3.Connection, since: str) -> None:
    print("## A economia: as torneiras e os ralos de cada recurso\n")
    rows = con.execute("SELECT res, src, SUM(gain) g, SUM(spend) s, COUNT(DISTINCT day) d FROM pet_flow WHERE day >= ? GROUP BY res, src", (since,)).fetchall()
    days = max(1, con.execute("SELECT COUNT(DISTINCT day) FROM pet_flow WHERE day >= ?", (since,)).fetchone()[0] or 1)
    by: dict[str, list] = defaultdict(list)
    for r in rows:
        by[r["res"]].append(r)
    print(f"{'recurso':22} {'entrou/dia':>11} {'saiu/dia':>10} {'saldo/dia':>10}  maiores torneiras · maiores ralos")
    for res, rs in sorted(by.items(), key=lambda kv: -sum(r["g"] + r["s"] for r in kv[1])):
        g, s_ = sum(r["g"] for r in rs), sum(r["s"] for r in rs)
        taps = ", ".join(f"{r['src']} {r['g'] / days:.0f}" for r in sorted(rs, key=lambda r: -r["g"])[:3] if r["g"])
        drains = ", ".join(f"{r['src']} {r['s'] / days:.0f}" for r in sorted(rs, key=lambda r: -r["s"])[:3] if r["s"])
        print(f"{res:22} {g / days:>11.0f} {s_ / days:>10.0f} {(g - s_) / days:>+10.0f}  {taps or '-'} · {drains or '-'}")
    print()


def hour(con: sqlite3.Connection, since: str) -> None:
    print("## A Hora dos Chefes: o ouro que ela solta\n")
    srcs = ("hora_chefoes", "hora")
    rows = con.execute("SELECT day, user_id, src, SUM(gain) g FROM pet_flow WHERE day >= ? AND res = 'moedas' AND src IN (?, ?)"
                       " GROUP BY day, user_id, src", (since, *srcs)).fetchall()
    if not rows:
        print("Nenhuma moeda da Hora na janela.\n")
        return
    other: dict[int, dict[str, int]] = defaultdict(lambda: defaultdict(int))  # as moedas de cada conta, por dia, sem a Hora
    for r in con.execute("SELECT day, user_id, SUM(gain) g FROM pet_flow WHERE day >= ? AND res = 'moedas' AND src NOT IN (?, ?)"
                         " GROUP BY day, user_id", (since, *srcs)):
        other[r["user_id"]][r["day"]] += r["g"]
    by: dict[str, dict[int, dict[str, int]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(int)))
    for r in rows:
        by[r["day"]][r["user_id"]][r["src"]] += r["g"]
    print(f"{'dia':10} {'contas':>6} {'chefões':>9} {'baú':>8} {'mediana':>8} {'p90':>8} {'dias de moedas (mediana · p90)':>32}")
    for day, users in sorted(by.items()):
        totals = [sum(v.values()) for v in users.values()]
        worth = []  # a Hora em dias de moedas da própria conta (a mediana dos outros dias dela na janela)
        for uid, v in users.items():
            days = [g for d, g in other[uid].items() if d != day]
            if days and statistics.median(days) > 0:
                worth.append(sum(v.values()) / statistics.median(days))
        print(f"{day:10} {len(users):>6} {sum(v['hora_chefoes'] for v in users.values()):>9} {sum(v['hora'] for v in users.values()):>8}"
              f" {statistics.median(totals):>8.0f} {pct(totals, .9):>8.0f} {f'{pct(worth, .5):.1f} · {pct(worth, .9):.1f}' if worth else '-':>32}")
    fights = con.execute("SELECT won, secs FROM pet_fights WHERE ctx = 'hora_fim' AND day >= ?", (since,)).fetchall()
    if fights:
        fell = [f["secs"] / 60 for f in fights if f["won"]]
        word = "luta" if len(fights) == 1 else "lutas"
        print(f"\nOs chefões da Hora: {len(fights)} {word}, {len(fell)} caíram" + (f", em {statistics.median(fell):.0f} min (mediana)" if fell else "") + ".")
    print()


def stock(con: sqlite3.Connection) -> None:
    print("## O estoque: o que as contas guardam (a foto do dia mais recente)\n")
    day = con.execute("SELECT MAX(day) FROM pet_snapshots").fetchone()[0]
    if not day:
        print("(nenhuma foto ainda: a primeira sai na varredura depois das 4h)\n")
        return
    vals: dict[str, list[float]] = defaultdict(list)
    for r in con.execute("SELECT data FROM pet_snapshots WHERE day = ?", (day,)):
        d = json.loads(r["data"])
        vals["moedas"].append(d.get("coins", 0))
        vals["nível"].append(d.get("level", 0))
        vals["poder dos itens"].append(d.get("power", 0))
        for k, v in (d.get("mats") or {}).items():
            if k in ("po", "pedra", "nectar", "cristal") or k.startswith("frag:"):
                vals[k].append(v)
        for k, v in (d.get("items") or {}).items():
            vals[f"item:{k}"].append(v)
        top = max(((x["level"], p) for p, x in (d.get("defense") or {}).items()), default=(0, None))
        vals["maior nível de defesa"].append(top[0])
    print(f"foto de {day}\n")
    print(f"{'o quê':24} {'contas':>7} {'mediana':>10} {'p90':>10} {'maior':>10}")
    for k, v in sorted(vals.items()):
        print(f"{k:24} {len(v):>7} {pct(v, .5):>10.4g} {pct(v, .9):>10.4g} {max(v):>10.4g}")
    print()


def usage(con: sqlite3.Connection, since: str) -> None:
    print("## O uso: as contas ativas, as rotas e a energia\n")
    active = con.execute("SELECT day, COUNT(DISTINCT user_id) n FROM pet_stats WHERE area = 'uso' AND day >= ? GROUP BY day ORDER BY day", (since,)).fetchall()
    if active:
        print("contas ativas por dia: " + ", ".join(f"{r['day'][5:]} {r['n']}" for r in active))
    routes = con.execute("SELECT key, SUM(n) n FROM pet_stats WHERE area = 'uso' AND day >= ? GROUP BY key ORDER BY n DESC LIMIT 12", (since,)).fetchall()
    if routes:
        print("as rotas mais chamadas: " + ", ".join(f"{r['key']} {r['n']}" for r in routes))
    energy = con.execute("SELECT key, SUM(n) n, SUM(v) v FROM pet_stats WHERE area = 'energia' AND day >= ? GROUP BY key ORDER BY v DESC", (since,)).fetchall()
    if energy:
        print("a energia gasta: " + ", ".join(f"{r['key'].removeprefix('gasto:')} {r['v']:.0f} ({r['n']} vezes)" for r in energy))
    if not (active or routes or energy):
        print("(nada no período)")
    print()


def motor(con: sqlite3.Connection, since: str) -> None:
    print("## O motor único: quem respondeu, o paralelo e o tempo\n")
    cells: dict[str, list[float]] = defaultdict(lambda: [0, 0.0])
    for r in con.execute("SELECT key, SUM(n) n, SUM(v) v FROM pet_stats WHERE area = 'motor' AND day >= ? GROUP BY key", (since,)):
        cells[r["key"]] = [r["n"], r["v"]]
    entries = sorted({k.split(":")[1] for k in cells})
    for entry in entries:
        old, new = cells[f"usa:{entry}:antigo"], cells[f"usa:{entry}:unico"]
        checked, bad = cells[f"confere:{entry}"][0], cells[f"difere:{entry}"][0]
        ms = {m: cells[f"ms:{entry}:{m}"] for m in ("antigo", "unico")}
        times = ", ".join(f"{m} {c[1] / c[0]:.2f} ms" for m, c in ms.items() if c[0])
        print(f"{entry}: respondeu o de hoje {old[0]:.0f}, o lutador {new[0]:.0f}; o paralelo conferiu {checked:.0f} fichas, "
              f"{bad:.0f} diferiram" + (f"; na mesma ficha: {times}" if times else ""))
        fields = sorted(((k.split(":", 2)[2], c[0]) for k, c in cells.items() if k.startswith(f"campo:{entry}:")), key=lambda x: -x[1])
        if fields:
            print("   os campos que diferiram: " + ", ".join(f"{f} {n:.0f}" for f, n in fields[:12]))
        for kind, what in (("erro", "erros no paralelo"), ("falha", "falhas do lutador (o de hoje respondeu)")):
            if cells[f"{kind}:{entry}"][0]:
                print(f"   {what}: {cells[f'{kind}:{entry}'][0]:.0f}")
    tags = [("as rodadas da defesa", "SELECT COALESCE(json_extract(data, '$.motor'), 'antigo') m, COUNT(*) n FROM pet_rounds WHERE day >= ? GROUP BY m"),
            ("as lutas de chefão", "SELECT COALESCE(json_extract(data, '$.motor'), 'antigo') m, COUNT(*) n FROM pet_fights WHERE day >= ? GROUP BY m"),
            ("os ciclos e desafios da arena", "SELECT COALESCE(json_extract(log, '$.motor'), 'antigo') m, COUNT(*) n FROM pet_battles WHERE substr(at, 1, 10) >= ? GROUP BY m")]
    for label, sql in tags:
        rows = con.execute(sql, (since,)).fetchall()
        if rows:
            print(f"{label}, por motor: " + ", ".join(f"{r['m']} {r['n']}" for r in rows))
    if not cells:
        print("(o paralelo ainda não rodou no período: ele entra com a publicação de 10/12/2026)")
    print()


PARTS = {"defesa": defense, "builds": builds, "carregar": carry, "economia": economy, "hora": hour, "estoque": stock, "uso": usage, "motor": motor}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--banco", default=str(ROOT / "data" / "cardline.db"))
    p.add_argument("--dias", type=int, default=7)
    p.add_argument("--parte", action="append", choices=sorted(PARTS), help="só estas partes (pode repetir)")
    p.add_argument("--versao", help="só as linhas desta versão do equilíbrio (petmetrics.BALANCE)")
    p.add_argument("--faixa", type=int, default=100, help="o tamanho da faixa de nível na curva da defesa")
    p.add_argument("--motor", help="só as rodadas deste motor (antigo, unico ou as entradas trocadas, como defesa+arena)")
    a = p.parse_args()
    global MOTOR
    MOTOR = a.motor
    con = sqlite3.connect(f"file:{a.banco}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    since = (date.fromtimestamp(time.time()) - timedelta(days=a.dias - 1)).isoformat()
    print(f"# O painel do bichinho, desde {since}" + (f", versão {a.versao}" if a.versao else "") + (f", motor {a.motor}" if a.motor else "") + "\n")
    for name in a.parte or list(PARTS):
        fn = PARTS[name]
        if name in ("defesa",):
            fn(con, since, a.versao, a.faixa)
        elif name in ("builds", "carregar"):
            fn(con, since, a.versao)
        elif name in ("economia", "hora", "uso", "motor"):
            fn(con, since)
        else:
            fn(con)


if __name__ == "__main__":
    main()
