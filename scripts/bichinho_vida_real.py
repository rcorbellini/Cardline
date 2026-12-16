"""A régua B: o jogo de verdade (o checklist dos talentos v2, itens B1 a B3; a revisão 2, §4.2 e §12).

O que a régua C (`bichinho_geracoes.py`) simula, esta lê do jogo: como os bichinhos vivem de verdade, de onde vem o que cada
conta ganha e quanto disso depende de outras contas, e como os humanos e os agentes jogam. Só lê o banco (`mode=ro`).

    PYTHONPATH=. python scripts/bichinho_vida_real.py vida recursos pessoas
    PYTHONPATH=. python scripts/bichinho_vida_real.py vida --saida /tmp/vida.json

As partes:

- `vida` (B2): os marcos de nível de cada bichinho que já foi o ativo (os eventos "chegou ao nível N", de 5 em 5 até o 400,
  desde a curva de 11/11/2026), o tempo até o 50 (os 10 pontos da primeira habilidade da v2, com o galho concentrado), o
  120 e o 220 (as pedras de 20 e 40 pontos, mais o custo) e o 400, o tempo em cada faixa e as vidas que acabaram (a morte, a
  aposentadoria e a despedida do ativo). Ninguém viveu a vida inteira ainda (45 a 80 dias; o jogo tem 35): a parte projeta o
  nível no fim da vida de cada ativo pela experiência por dia dos últimos 7 dias, e conta quantos chegam ao 400.
- `recursos` (B1): por conta, o que entra por dia (7 dias, `pet_flow`) e de onde; a ajuda de terceiros separada (a defesa
  carregada pela sala, `pet_rounds`: os níveis subidos com a sala no nível de outra conta; o pó e os fragmentos de ajudar no
  covil dos outros; o chefão de evento); a participação (os chamados do covil, os chefões de evento, os ciclos da Arena, os
  desafios); o tempo de luta e a espera pelos chefões de evento.
- `pessoas` (B3): os humanos e as três contas sintéticas (`@lucasandrade`, `@biafontes`, `@caiomenezes`) lado a lado: as
  ações e as horas com ação por dia, o nível, a experiência, o farm e o quanto vem de outras contas.

O que fica de fora: as contas sem bichinho ativo; o relógio do bichinho na reserva (o tempo não passa lá, e os marcos de
quem nasceu na reserva contam do primeiro marco, não do nascimento); as regras que mudaram no caminho (a experiência do covil
sem teto até 09/12/2026 deixou os marcos de antes mais rápidos que os de hoje: a parte diz quais faixas caíram antes dessa
data). A amostra é pequena (9 contas com ativo, 3 delas sintéticas): os números são da população de hoje, não uma
estatística. O bichinho aparece pelo número; as contas que não são as sintéticas não aparecem pelo nome.
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import statistics
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import pet  # noqa: E402

DB = Path.home() / "cardline" / "data" / "cardline.db"
DAY = 86400.0
WEEK = 7
SYNTH = {68: "@lucasandrade", 69: "@biafontes", 70: "@caiomenezes"}
MARKS = (50, 120, 220, 400)  # a primeira habilidade (10 pontos), as pedras (20 e 40 pontos, mais o custo) e o 400
BANDS = ((1, 50), (50, 120), (120, 220), (220, 400))
COVIL_XP_CAP = datetime(2026, 12, 9).timestamp()  # a experiência do covil ganhou teto (docs/bichinho-xp-covil.md)
VIEWS = {"ver", "glance", "chest", "market", "wardrobe", "noite.report", "lair.view", "defense.view", "call.preview",
         "call.ranch_preview", "call.reinforce_preview"}


def open_db(path: Path) -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def ts(iso: str) -> float:
    return datetime.fromisoformat(iso).timestamp()


def name(uid: int, pid: int | None = None) -> str:
    base = f"#{pid}" if pid else f"conta {uid}"
    return base + (f" ({SYNTH[uid]})" if uid in SYNTH else "")


def pct(x: float) -> str:
    return f"{100 * x:.0f}%"


def q(xs: list[float], p: float) -> float:
    xs = sorted(xs)
    if not xs:
        return float("nan")
    k = (len(xs) - 1) * p
    lo = int(k)
    return xs[lo] + (xs[min(lo + 1, len(xs) - 1)] - xs[lo]) * (k - lo)


# --- B2: a vida ----------------------------------------------------------------------------------------------------------

def milestones(con: sqlite3.Connection) -> dict[int, dict[int, float]]:
    """Os marcos de nível de cada bichinho: o nível e a hora do evento."""
    out: dict[int, dict[int, float]] = defaultdict(dict)
    for r in con.execute("SELECT pet_id, at, text FROM pet_events WHERE kind = 'level' ORDER BY at"):
        m = re.search(r"nível (\d+)", r["text"])
        if m:
            out[r["pet_id"]].setdefault(int(m.group(1)), ts(r["at"]))
    return out


def xp_rate(con: sqlite3.Connection, now: float) -> dict[int, float]:
    """A experiência por dia de cada conta nos últimos 7 dias (`pet_flow`, `xp`)."""
    day0 = time.strftime("%Y-%m-%d", time.localtime(now - WEEK * DAY))
    return {r["user_id"]: r["g"] / WEEK for r in con.execute(
        "SELECT user_id, SUM(gain) g FROM pet_flow WHERE res = 'xp' AND day >= ? GROUP BY user_id", (day0,))}


def project(xp: float, rate: float, days: float, catchup: int) -> int:
    """O nível no fim da vida, com a experiência por dia de agora (a volta rápida dobra abaixo dela)."""
    for _ in range(int(max(0.0, days))):
        xp += rate * (2.0 if pet.level_of(xp) < catchup else 1.0)
    return pet.level_of(xp)


def reach_day(xp: float, rate: float, lived: float, left: float, catchup: int, level: int) -> float | None:
    """O dia da vida em que ele chega ao `level`, na experiência por dia de agora (None: não chega antes do fim)."""
    d = lived
    while pet.level_of(xp) < level:
        if d >= lived + left or rate <= 0:
            return None
        xp += rate * (2.0 if pet.level_of(xp) < catchup else 1.0)
        d += 1
    return d


def run_vida(con: sqlite3.Connection, now: float, out: dict) -> None:
    ms = milestones(con)
    rate = xp_rate(con, now)
    rows = {r["id"]: r for r in con.execute("SELECT * FROM pets")}
    print("\n## B2: a vida de verdade\n")
    print("Os marcos de cada bichinho que já passou do 50, contados do primeiro marco (o 5) para quem nasceu na reserva e do"
          " nascimento para os outros. Dias corridos; o * marca a faixa que caiu antes de 09/12/2026 (a experiência do covil sem teto).\n")
    print("| bichinho | raridade | situação | nível | até o 50 | até o 120 | até o 220 | até o 400 | 1–50 | 50–120 | 120–220 | 220–400 |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    table = {}
    for pid, m in sorted(ms.items(), key=lambda x: -max(x[1])):
        r = rows.get(pid)
        if r is None or max(m) < 50:
            continue
        st = json.loads(r["state"])
        born = ts(r["born_at"])
        first = m.get(5, born)
        start = first if first - born > 2 * DAY else born  # nasceu na reserva e ficou lá: conta do primeiro marco
        t = {L: (m[L] - start) / DAY for L in MARKS if L in m}
        band = {}
        for a, b in BANDS:
            ta = start if a == 1 else m.get(a)
            if ta is not None and b in m:
                band[f"{a}-{b}"] = ((m[b] - ta) / DAY, m[b] < COVIL_XP_CAP)
        sit = "salão" if r["retired_at"] else "reserva" if r["stash"] else "ativo"
        lvl = pet.level_of(st.get("xp", 0))
        table[pid] = {"user": r["user_id"], "rarity": st.get("rarity"), "sit": sit, "level": lvl, "to": t,
                      "bands": {k: v[0] for k, v in band.items()}, "old": {k: v[1] for k, v in band.items()}}
        cell = lambda L: f"{t[L]:.1f}" if L in t else "—"  # noqa: E731
        bcell = lambda k: (f"{band[k][0]:.1f}" + ("*" if band[k][1] else "")) if k in band else "—"  # noqa: E731
        print(f"| {name(r['user_id'], pid)} | {st.get('rarity')} | {sit} | {lvl} | " + " | ".join(cell(L) for L in MARKS) + " | "
              + " | ".join(bcell(f"{a}-{b}") for a, b in BANDS) + " |")
    out["marcos"] = table
    # as vidas que acabaram (a morte, a aposentadoria e a despedida do ativo; a despedida da reserva e a fusão não são vidas)
    print("\n**As vidas que acabaram** (a morte e a saída do ativo; quem saiu da reserva ou virou fusão não conta):\n")
    print("| bichinho | como | dias de vida | nível no fim |")
    print("|---|---|---|---|")
    ended = []
    for r in con.execute("SELECT * FROM pets WHERE retired_at IS NOT NULL ORDER BY retired_at"):
        st = json.loads(r["state"])
        lg = st.get("legacy") or {}
        if st.get("fused_into") or st.get("released") or lg.get("released") or not lg:
            continue
        how = "morreu (" + st["dead"]["cause"] + ")" if st.get("dead") else "saiu do ativo"
        days = (ts(r["retired_at"]) - ts(r["born_at"])) / DAY
        lvl = pet.level_of(st.get("xp", 0))
        ended.append({"pet": r["id"], "how": how, "days": days, "level": lvl})
        print(f"| {name(r['user_id'], r['id'])} | {how} | {days:.0f} | {lvl} |")
    out["vidas_encerradas"] = ended
    # a projeção: cada ativo até o fim da vida dele, na experiência por dia de agora
    print("\n**A projeção até o fim da vida** (o ativo de cada conta; a experiência por dia dos últimos 7 dias, constante):\n")
    print("| bichinho | raridade | nível hoje | dias vividos | dias que faltam | exp/dia | nível no fim (projeção) | chega ao 400? |"
          " a parte da vida com o 50 · 120 · 220 · 400 |")
    print("|---|---|---|---|---|---|---|---|---|")
    proj = []
    for r in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} ORDER BY id"):
        st = pet._open(r, now)
        if st.get("dead"):
            continue
        lvl = pet.level_of(st.get("xp", 0))
        lived = (now - st["born"]) / DAY
        left = (st["born"] + st["span"] - now) / DAY
        rr = rate.get(r["user_id"], 0.0)
        end = project(st.get("xp", 0), rr, left, st.get("catchup", 0))
        m = ms.get(r["id"], {})
        start = st["born"]
        span = lived + left
        share = {}
        for L in MARKS:  # o dia em que chegou (o marco no diário) ou em que chegaria (a projeção)
            d = (m[L] - start) / DAY if L in m else (0.0 if lvl >= L else reach_day(st.get("xp", 0), rr, lived, left, st.get("catchup", 0), L))
            share[L] = min(1.0, max(0.0, (span - d) / span)) if d is not None else 0.0
        proj.append({"pet": r["id"], "user": r["user_id"], "level": lvl, "lived": lived, "left": left, "rate": rr, "end": end, "share": share})
        print(f"| {name(r['user_id'], r['id'])} | {st.get('rarity')} | {lvl} | {lived:.0f} | {left:.0f} | {rr:.0f} | {end} | {'sim' if end >= 400 else 'não'} |"
              f" {' · '.join(pct(share[L]) for L in MARKS)} |")
    reach = sum(p["end"] >= 400 for p in proj)
    print(f"\n{reach} de {len(proj)} ativos chegam ao 400 na projeção ({sum(p['level'] >= 400 for p in proj)} já chegaram).")
    out["projecao"] = proj
    # o tempo em cada faixa, de todos
    print("\n**O tempo em cada faixa** (dias; mediana e extremos dos bichinhos que passaram por ela):\n")
    print("| faixa | bichinhos | mediana | menor | maior | depois de 09/12 (mediana, n) |")
    print("|---|---|---|---|---|---|")
    for a, b in BANDS:
        k = f"{a}-{b}"
        xs = [v["bands"][k] for v in table.values() if k in v["bands"]]
        new = [v["bands"][k] for v in table.values() if k in v["bands"] and not v["old"][k]]
        if xs:
            print(f"| {a}–{b} | {len(xs)} | {statistics.median(xs):.1f} | {min(xs):.1f} | {max(xs):.1f} | "
                  + (f"{statistics.median(new):.1f} ({len(new)})" if new else "—") + " |")


# --- B1: os recursos e a ajuda -------------------------------------------------------------------------------------------

GROUPS = {  # as origens do fluxo em grupos: o que é da conta, o que depende de outra conta e o que é da sala
    "defesa (a sala)": ("defesa", "desmanche:chefao", "desmanche:muro", "desmanche:defesa", "chefao", "muro", "desmanche"),
    "covil próprio": ("covil", "desmanche:covil", "ver"),
    "ajudar no covil dos outros": ("covil:ajuda",),
    "chefão de evento": ("chefao_lugar",),
    "Reunião e Noite": ("reuniao", "desmanche:reuniao", "noite", "reuniao:rainha"),
    "liga e Arena": ("liga", "desafio"),
    "expedição e rancho": ("expedicao", "oficio", "maquina", "trouxa"),
    "ajudar na defesa dos outros": ("ajuda",),
}


def group_of(src: str) -> str:
    for g, keys in GROUPS.items():
        if src in keys:
            return g
    return "o resto"


def carried(con: sqlite3.Connection, now: float) -> dict[int, Counter]:
    """Os níveis da defesa que cada conta subiu nos últimos 6 dias, pela sala: sozinha, no nível dela com outras contas na
    sala (`dono`) e no nível de outra conta (`carregada`); e as rodadas em que segurou."""
    out: dict[int, Counter] = defaultdict(Counter)
    for r in con.execute("SELECT data FROM pet_rounds WHERE at >= ?", (now - 6 * DAY,)):
        d = json.loads(r["data"] or "{}")
        us = d.get("users") or {}
        owner = next((p.get("user") for p in (d.get("pets") or {}).values() if p.get("owner")), None)
        for u, x in us.items():
            u = int(u)
            gain = (x.get("to") or 0) - (x.get("from") or 0)
            if gain > 0:
                out[u]["sozinha" if len(us) == 1 else "dona" if owner == u else "carregada"] += gain
            else:
                out[u]["segurou"] += 1
    return out


def run_recursos(con: sqlite3.Connection, now: float, out: dict) -> None:
    day0 = time.strftime("%Y-%m-%d", time.localtime(now - WEEK * DAY))
    actives = {r["user_id"]: r["id"] for r in con.execute(f"SELECT user_id, id FROM pets WHERE {pet.LIVE}")}
    flows: dict = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))
    for r in con.execute("SELECT user_id, res, src, SUM(gain) g FROM pet_flow WHERE day >= ? GROUP BY user_id, res, src", (day0,)):
        flows[r["user_id"]][r["res"]][r["src"]] += r["g"] / WEEK
    car = carried(con, now)
    print("\n## B1: o que entra por dia, de onde, e quanto depende de outras contas\n")
    res_out = {}
    for res in ("moedas", "po", "itens", "xp"):
        print(f"\n**{res}** (por dia, 7 dias; a parte de cada grupo de origens):\n")
        groups = list(GROUPS) + ["o resto"]
        print("| conta | por dia | " + " | ".join(groups) + " |")
        print("|---|---|" + "---|" * len(groups))
        for uid in sorted(actives):
            f = flows[uid][res]
            tot = sum(f.values())
            if not tot:
                continue
            by = Counter()
            for src, v in f.items():
                by[group_of(src)] += v
            res_out.setdefault(uid, {})[res] = {"total": tot, **{g: by[g] / tot for g in groups}}
            print(f"| {name(uid, actives[uid])} | {tot:,.0f} | " + " | ".join(pct(by[g] / tot) if by[g] else "—" for g in groups) + " |")
    print("\n**A defesa: os níveis subidos (6 dias) pela sala**\n")
    print("| conta | níveis/dia | sozinha | no nível dela, com outras contas na sala | no nível de outra conta (carregada) | rodadas seguradas/dia |")
    print("|---|---|---|---|---|---|")
    for uid in sorted(actives):
        c = car.get(uid, Counter())
        t = c["sozinha"] + c["dona"] + c["carregada"]
        res_out.setdefault(uid, {})["sala"] = dict(c)
        if t or c["segurou"]:
            print(f"| {name(uid, actives[uid])} | {t / 6:.0f} | {pct(c['sozinha'] / t) if t else '—'} | {pct(c['dona'] / t) if t else '—'} |"
                  f" {pct(c['carregada'] / t) if t else '—'} | {c['segurou'] / 6:.0f} |")
    # a participação e o tempo de luta
    since = now - WEEK * DAY
    print("\n**A participação** (por dia, 7 dias):\n")
    print("| conta | chamados do covil | covil: minutos até cair (mediana) | ajudou no covil dos outros | chefões de evento com dano | ciclos da Arena | desafios |")
    print("|---|---|---|---|---|---|---|")
    for uid in sorted(actives):
        calls = con.execute("SELECT t0, done FROM pet_bosses WHERE owner = ? AND tier > 0 AND t0 >= ?", (uid, since)).fetchall()
        mins = [(c["done"] - c["t0"]) / 60 for c in calls if c["done"] and c["t0"]]
        helped = con.execute("SELECT COUNT(*) FROM pet_chests WHERE user_id = ? AND kind = 'covil' AND at >= ? AND json_extract(data, '$.helper') = 1",
                             (uid, since)).fetchone()[0]
        ev = con.execute("SELECT COUNT(*) FROM pet_boss_hits h JOIN pet_bosses b ON b.slot = h.slot WHERE h.user_id = ? AND b.owner IS NULL"
                         " AND b.starts_at >= ? AND h.dmg > 0", (uid, datetime.fromtimestamp(since).astimezone().isoformat(timespec="seconds"))).fetchone()[0]
        cyc = 0
        for (sc,) in con.execute("SELECT json_extract(log, '$.scores') FROM pet_battles WHERE at >= ? AND json_extract(log, '$.cycle') = 1",
                                 (datetime.fromtimestamp(since).astimezone().isoformat(timespec="seconds"),)):
            cyc += str(uid) in json.loads(sc or "{}")
        duels = con.execute("SELECT COUNT(*) FROM pet_battles WHERE a_user = ? AND at >= ? AND json_extract(log, '$.round') IS NOT 1",
                            (uid, datetime.fromtimestamp(since).astimezone().isoformat(timespec="seconds"))).fetchone()[0]
        res_out.setdefault(uid, {})["part"] = {"calls": len(calls) / WEEK, "mins": statistics.median(mins) if mins else None,
                                                "helped": helped / WEEK, "events": ev / WEEK, "cycles": cyc / WEEK, "duels": duels / WEEK}
        print(f"| {name(uid, actives[uid])} | {len(calls) / WEEK:.1f} | {statistics.median(mins) if mins else float('nan'):.0f} | {helped / WEEK:.1f} |"
              f" {ev / WEEK:.1f} | {cyc / WEEK:.0f} | {duels / WEEK:.1f} |")
    # a espera pelos chefões de evento: quanto duram e quem chega a bater
    print("\n**Os chefões de evento** (7 dias): quanto cada um durou e quantas contas bateram\n")
    durs, crowd, tiny = [], [], 0
    for b in con.execute("SELECT slot, starts_at, done FROM pet_bosses WHERE owner IS NULL AND done IS NOT NULL"):
        start = ts(b["starts_at"])  # a hora de chegada é texto; a da queda, número
        if start < since:
            continue
        hits = con.execute("SELECT user_id, dmg FROM pet_boss_hits WHERE slot = ? AND dmg > 0", (b["slot"],)).fetchall()
        if not hits:
            continue
        durs.append(max(0.0, b["done"] - start) / 60)
        crowd.append(len(hits))
        tot = sum(h["dmg"] for h in hits)
        tiny += sum(h["dmg"] / tot < .01 for h in hits)
    if durs:
        print(f"{len(durs)} chefões com dano: a vida até cair, mediana {statistics.median(durs):.0f} min (p10 {q(durs, .1):.0f}, p90 {q(durs, .9):.0f});"
              f" {sum(d < 1 for d in durs)} caíram em menos de 1 min; contas com dano por chefão, mediana {statistics.median(crowd):.0f};"
              f" {tiny} participações com menos de 1% do dano.")
        out["eventos"] = {"n": len(durs), "mins": durs, "crowd": crowd, "tiny": tiny}
    out["recursos"] = res_out


# --- B3: humanos e agentes -----------------------------------------------------------------------------------------------

def run_pessoas(con: sqlite3.Connection, now: float, out: dict) -> None:
    acts: dict = defaultdict(lambda: defaultdict(int))
    days: dict = defaultdict(set)
    for r in con.execute("SELECT day, user_id, key, n FROM pet_stats WHERE area = 'uso'"):
        days[r["user_id"]].add(r["day"])
        if r["key"] not in VIEWS:
            acts[r["user_id"]][r["day"]] += r["n"]
    # as horas com ação: só os eventos que a pessoa (ou o programa dela) dispara; a defesa, a Arena, a expedição que volta e
    # o que o bichinho faz sozinho também escrevem no diário, e não contam
    hours: dict = defaultdict(lambda: defaultdict(set))
    api: Counter = Counter()
    tot: Counter = Counter()
    for r in con.execute("SELECT user_id, at, via FROM pet_events WHERE at >= ? AND (kind IN ('talent','stash','call','gift','playdate')"
                         " OR (kind = 'trip' AND text LIKE '%partiu%')"
                         " OR (kind = 'battle' AND text LIKE '% desafiou %'))",
                         (datetime.fromtimestamp(now - WEEK * DAY).astimezone().isoformat(timespec="seconds"),)):
        hours[r["user_id"]][r["at"][:10]].add(r["at"][11:13])
        tot[r["user_id"]] += 1
        api[r["user_id"]] += r["via"] == "api"
    rate = xp_rate(con, now)
    day0 = time.strftime("%Y-%m-%d", time.localtime(now - WEEK * DAY))
    po = {r["user_id"]: r["g"] / WEEK for r in con.execute("SELECT user_id, SUM(gain) g FROM pet_flow WHERE res = 'po' AND day >= ? GROUP BY user_id", (day0,))}
    help_po = {r["user_id"]: r["g"] / WEEK for r in con.execute(
        "SELECT user_id, SUM(gain) g FROM pet_flow WHERE res = 'po' AND src = 'covil:ajuda' AND day >= ? GROUP BY user_id", (day0,))}
    car = carried(con, now)
    print("\n## B3: humanos e agentes\n")
    print("| conta | quem joga | dias de dados | ações/dia (sem as telas) | horas com ação/dia | pelo token | nível | idade (dias) | exp/dia | pó/dia | pó de ajudar | defesa carregada |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    rows = {}
    for r in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} ORDER BY user_id"):
        uid = r["user_id"]
        st = pet._open(r, now)
        nd = len(days.get(uid, ())) or 1
        a = sum(acts[uid].values()) / nd
        h = statistics.fmean(len(x) for x in hours[uid].values()) if hours.get(uid) else 0.0
        c = car.get(uid, Counter())
        t = c["sozinha"] + c["dona"] + c["carregada"]
        kind = "agente" if uid in SYNTH else "humano"
        rows[uid] = {"kind": kind, "acts": a, "hours": h, "level": pet.level_of(st.get("xp", 0)), "age": (now - st["born"]) / DAY,
                     "xp": rate.get(uid, 0.0), "po": po.get(uid, 0.0), "help_po": help_po.get(uid, 0.0) / max(1.0, po.get(uid, 0.0)),
                     "carried": c["carregada"] / t if t else 0.0, "days": len(days.get(uid, ())),
                     "api": api[uid] / tot[uid] if tot[uid] else 0.0}
        x = rows[uid]
        print(f"| {name(uid, r['id'])} | {kind} | {x['days']} | {a:.0f} | {h:.1f} | {pct(x['api'])} | {x['level']} | {x['age']:.0f} | {x['xp']:.0f} | {x['po']:,.0f} |"
              f" {pct(x['help_po'])} | {pct(x['carried'])} |")
    out["pessoas"] = rows


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("partes", nargs="*", default=["vida", "recursos", "pessoas"])
    p.add_argument("--banco", type=Path, default=DB)
    p.add_argument("--saida", type=Path)
    a = p.parse_args()
    con = open_db(a.banco)
    now = time.time()
    out: dict = {"when": now}
    if "vida" in a.partes:
        run_vida(con, now, out)
    if "recursos" in a.partes:
        run_recursos(con, now, out)
    if "pessoas" in a.partes:
        run_pessoas(con, now, out)
    if a.saida:
        a.saida.write_text(json.dumps(out, default=str, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
