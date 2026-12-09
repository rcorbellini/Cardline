"""A experiência do covil (09/12/2026, o dono: "parecia que covil tá dando experiência de mais"): quanto do que cada bichinho
ganhou veio do covil, e o que ele teria com duas regras novas, para a semana e para a vida dele (a conversão).

    uv run python scripts/bichinho_xp_covil.py                    # a semana de 02 a 08/12 e a conversão de cada bichinho ativo
    uv run python scripts/bichinho_xp_covil.py --de 2026-12-02 --ate 2026-12-09

As regras:
- **hoje:** o prêmio do chamado é `20 × worth(grau) × part` (`petlair.prize`), sem teto; antes de 08/12 (o degrau de 50), 20 × o
  grau de então;
- **A (o teto do X):** o `worth` para de crescer no X de antes (10), como a pedra e a relíquia: no máximo 200 por grau;
- **B (A e só o grau novo):** como A, e o grau já vencido (o grau igual ou abaixo do melhor que a conta tinha naquele chefão,
  refeito chamado a chamado) não dá experiência.

A conversão tira do bichinho a diferença entre o que o covil deu e o que daria na regra, e mostra o nível, as forças que o
nível dá (`pet.level_gain`), os pontos de talento (`pettalents.MILESTONES`) e o teto do item (`petgear.cap`). O item que ele
já tem não muda. O baú do covil é da conta: a experiência vai ao bichinho do evento "caiu no grau" mais perto no tempo.
Quando o covil gravado passa da experiência do bichinho (a saúde baixa tirou parte, `pet.grow`), a diferença sai na mesma
proporção. Fica de fora a volta rápida (que dobra).

Abre o banco só para ler (`mode=ro`). Os bichinhos aparecem pelo número e pelo nome, nunca pelo dono.
"""
import argparse
import bisect
import collections
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import pet, petgear, petlair, pettalents  # noqa: E402

X = petlair.TIERS  # o X de antes: 10


def ts(value) -> float:
    return float(value) if not isinstance(value, str) else datetime.fromisoformat(value).timestamp()


def rules(chests: list[dict]) -> list[dict]:
    """A experiência de cada baú do covil com experiência, na regra de hoje (a gravada), na A e na B. O grau de antes de
    08/12 (o degrau de 50) vira o de agora pela conversão de então (5 × grau − 4) para o melhor de cada chefão."""
    cut = min((c["at"] for c in chests if "part" in c["data"]), default=float("inf"))  # o primeiro baú do degrau de 10
    best: dict = collections.defaultdict(int)  # (conta, chefão): o melhor grau, no degrau de agora
    out = []
    for c in sorted(chests, key=lambda c: c["at"]):
        d, key = c["data"], (c["user"], c["data"].get("boss"))
        grade = d.get("grade") or 1
        new_era = c["at"] >= cut
        if new_era:
            lo = d.get("from", grade)
            path = [(g, d.get("part") or 1.0, g > best[key]) for g in range(lo, grade + 1)]
            a = sum(20 * min(X, petlair.worth(g)) * p for g, p, _ in path)
            b = sum(20 * min(X, petlair.worth(g)) * p for g, p, fresh in path if fresh)
            top = grade
        else:  # o degrau de 50: o worth é o próprio grau
            fresh = 5 * grade - 4 > best[key]
            a = 20 * min(X, grade)
            b = a if fresh else 0
            top = 5 * grade - 4
        best[key] = max(best[key], top)
        xp = d.get("xp") or 0
        if xp:
            out.append({**c, "xp": xp, "a": min(xp, a), "b": min(xp, b)})
    return out


def owner_pet(events: dict, user: int, at: float) -> int | None:
    """O bichinho que levou o baú: o do evento "caiu no grau" da conta mais perto no tempo (até 30 min)."""
    times = events.get(user)
    if not times:
        return None
    i = bisect.bisect_left(times, (at,))
    near = [times[j] for j in (i - 1, i) if 0 <= j < len(times)]
    t, pid = min(near, key=lambda e: abs(e[0] - at))
    return pid if abs(t - at) <= 1800 else None


def sheet(xp: float, rarity: str) -> dict:
    level = pet.level_of(xp)
    return {"level": level, "gain": pet.level_gain(rarity, level), "talents": sum(1 for n in pettalents.MILESTONES if n <= level),
            "cap": petgear.cap(level, float("inf")) or level}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--banco", default="data/cardline.db")
    ap.add_argument("--de", default="2026-12-02")
    ap.add_argument("--ate", default="2026-12-09")
    args = ap.parse_args()
    con = sqlite3.connect(Path(args.banco).resolve().as_uri() + "?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    chests = [{"user": r["user_id"], "at": ts(r["at"]), "data": json.loads(r["data"])}
              for r in con.execute("SELECT user_id, at, data FROM pet_chests WHERE kind = 'covil'")]
    paid = rules(chests)
    events: dict = collections.defaultdict(list)
    for r in con.execute("SELECT user_id, pet_id, at FROM pet_events WHERE kind = 'boss' AND text LIKE '%caiu no grau%' AND pet_id IS NOT NULL"):
        events[r["user_id"]].append((ts(r["at"]), r["pet_id"]))
    for v in events.values():
        v.sort()
    lo = datetime.fromisoformat(args.de + "T00:00:00-03:00").timestamp()
    hi = datetime.fromisoformat(args.ate + "T00:00:00-03:00").timestamp()

    # a semana: toda a experiência que entrou nos baús, por conta, e o covil em cada regra
    week = collections.defaultdict(collections.Counter)
    for r in con.execute("SELECT user_id, kind, at, data FROM pet_chests"):
        if not lo <= ts(r["at"]) < hi:
            continue
        d = json.loads(r["data"])
        x = d.get("xp") or 0
        if r["kind"] == "defesa":
            x += d.get("levels", 0) * pet.XP["defesa"]
        if r["kind"] == "reuniao":
            x += sum(b.get("xp") or 0 for b in d.get("bros", []))
        if r["kind"] != "covil":
            week[r["user_id"]]["outros"] += x
    for c in paid:
        if lo <= c["at"] < hi:
            for k in ("xp", "a", "b"):
                week[c["user"]][k] += c[k]
    print(f"## A semana ({args.de} a {args.ate}): a experiência que entrou, por conta\n")
    print(f"{'conta':>5} | {'fora do covil':>13} | {'covil hoje':>10} {'A':>8} {'B':>8} | {'total hoje':>10} {'A':>8} {'B':>8}")
    for u, w in sorted(week.items(), key=lambda kv: -(kv[1]["xp"] + kv[1]["outros"])):
        o = w["outros"]
        print(f"{u:>5} | {o:>13,.0f} | {w['xp']:>10,.0f} {w['a']:>8,.0f} {w['b']:>8,.0f} | {o + w['xp']:>10,.0f} {o + w['a']:>8,.0f} {o + w['b']:>8,.0f}")

    # a conversão: cada bichinho ativo, com a experiência do covil refeita na regra
    by_pet = collections.defaultdict(collections.Counter)
    lost = collections.Counter()
    for c in paid:
        pid = owner_pet(events, c["user"], c["at"])
        if pid is None:
            lost["xp"] += c["xp"]
            continue
        for k in ("xp", "a", "b"):
            by_pet[pid][k] += c[k]
    print(f"\n## A conversão: o bichinho ativo com o covil de toda a vida refeito (sem dono achado: {lost['xp']:,.0f} de experiência)\n")
    print(f"{'bichinho':<20} | {'xp':>7} {'covil':>7} | {'nível hoje':>10} {'A':>5} {'B':>5} | {'forças/nível hoje':>17} {'A':>5} {'B':>5}"
          f" | {'talentos':>8} {'A':>3} {'B':>3} | {'teto item':>9} {'A':>6} {'B':>6}")
    for r in con.execute(f"SELECT id, name, state FROM pets WHERE {pet.LIVE} ORDER BY id"):
        st = json.loads(r["state"])
        if r["id"] not in by_pet and pet.level_of(st.get("xp", 0)) < 30:
            continue
        rar, xp, cv = st.get("rarity", "comum"), st.get("xp", 0), by_pet[r["id"]]
        # o baú grava o prêmio, e o bichinho pode ter levado menos (a saúde baixa tira, `pet.grow`): se o covil passa da
        # experiência dele, a diferença de cada regra sai na mesma proporção
        k = min(1.0, xp / cv["xp"]) if cv["xp"] else 1.0
        now = sheet(xp, rar)
        a = sheet(max(0.0, xp - (cv["xp"] - cv["a"]) * k), rar)
        b = sheet(max(0.0, xp - (cv["xp"] - cv["b"]) * k), rar)
        print(f"#{r['id']:<4}{r['name'][:14]:<15} | {xp:>7,.0f} {cv['xp']:>7,.0f} | {now['level']:>10} {a['level']:>5} {b['level']:>5}"
              f" | {now['gain']:>17} {a['gain']:>5} {b['gain']:>5} | {now['talents']:>8} {a['talents']:>3} {b['talents']:>3}"
              f" | {now['cap']:>9,} {a['cap']:>6,} {b['cap']:>6,}")


if __name__ == "__main__":
    main()
