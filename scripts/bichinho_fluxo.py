"""Os três ponteiros da economia do bichinho: moedas, pó e cristal. O que entrou, o que saiu, por onde, e quanto dura o
estoque no ritmo de gasto de agora. Lê a tabela `pet_flow` (petgear.flow), que soma cada torneira e cada ralo por dia,
conta e origem desde 23/11/2026. Só lê o banco (`mode=ro`), então roda contra o de produção sem risco.

    uv run python scripts/bichinho_fluxo.py                    # os últimos 7 dias, data/cardline.db
    uv run python scripts/bichinho_fluxo.py --dias 30
    uv run python scripts/bichinho_fluxo.py --res po --contas  # só o pó, conta por conta
    uv run python scripts/bichinho_fluxo.py --diario           # a série dia a dia (a entrada e a saída de cada um)

Como ler (docs/bichinho-mecanicas.md, seção 8):
- **saída/entrada** perto de 1 é a economia que gira; bem abaixo de 1, o recurso acumula (falta ralo); acima, o estoque
  está sendo queimado (a escassez que vem).
- **dias de estoque** é o saldo das contas dividido pela saída média do dia: muitos dias é moeda sem valor; poucos, gargalo.
- A origem "outro" é uma torneira ou um ralo sem nome: dê um nome a ela no código (`src` do `petgear.give`/`take`/`flow`).

As contas aparecem pelo número, nunca pelo nome ou pelo e-mail.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import pet, petgear  # noqa: E402


def stock(con: sqlite3.Connection) -> dict[str, dict[int, int]]:
    """O saldo de agora de cada conta: as moedas (do ativo e do bolso) e o que a conta guarda (o pó, o cristal)."""
    out: dict[str, dict[int, int]] = {res: defaultdict(int) for res in petgear.FLOW}
    for r in con.execute(f"SELECT user_id, state FROM pets WHERE {pet.LIVE}"):
        out["moedas"][r["user_id"]] += int(json.loads(r["state"]).get("coins") or 0)
    for r in con.execute("SELECT user_id, coins FROM pet_purse"):
        out["moedas"][r["user_id"]] += r["coins"]
    for r in con.execute("SELECT user_id, key, n FROM pet_mats WHERE key IN ('po', 'cristal')"):
        out[r["key"]][r["user_id"]] += r["n"]
    for r in con.execute("SELECT user_id, COUNT(*) AS n FROM pet_gear GROUP BY user_id"):
        out["itens"][r["user_id"]] += r["n"]
    return out


def _n(v: float) -> str:
    return f"{round(v):,}".replace(",", ".")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("db", nargs="?", default="data/cardline.db")
    ap.add_argument("--dias", type=int, default=7, help="a janela, em dias até hoje (padrão 7)")
    ap.add_argument("--res", choices=sorted(petgear.FLOW), help="só um recurso")
    ap.add_argument("--contas", action="store_true", help="a entrada, a saída e o saldo de cada conta")
    ap.add_argument("--conta", type=int, help="só uma conta, pelo número (a do administrador é a 1)")
    ap.add_argument("--dia", help="só um dia (AAAA-MM-DD), em vez da janela")
    ap.add_argument("--diario", action="store_true", help="a série dia a dia")
    a = ap.parse_args()
    con = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    if not con.execute("SELECT 1 FROM sqlite_master WHERE name = 'pet_flow'").fetchone():
        sys.exit("Este banco ainda não tem o registro do fluxo (pet_flow, esquema 62).")
    since = (date.today() - timedelta(days=a.dias - 1)).isoformat()
    rows = con.execute("SELECT * FROM pet_flow WHERE day >= ?", (since,)).fetchall()
    if a.dia:
        rows, since, a.dias = [r for r in rows if r["day"] == a.dia] or con.execute("SELECT * FROM pet_flow WHERE day = ?", (a.dia,)).fetchall(), a.dia, 1
    if a.conta:
        rows = [r for r in rows if r["user_id"] == a.conta]
    first = con.execute("SELECT MIN(day) FROM pet_flow").fetchone()[0]
    days = max(1, min(a.dias, (date.today() - date.fromisoformat(first)).days + 1)) if first else a.dias
    saldo = stock(con)
    if a.conta:
        saldo = {res: defaultdict(int, {u: v for u, v in by.items() if u == a.conta}) for res, by in saldo.items()}
    print(f"Janela: {days} dia(s) com registro, de {max(since, first or since)} a {date.today().isoformat()}. "
          f"Contas com fluxo: {len({r['user_id'] for r in rows})}.")
    for res in ([a.res] if a.res else list(petgear.FLOW)):
        mine = [r for r in rows if r["res"] == res]
        gain, spend = sum(r["gain"] for r in mine), sum(r["spend"] for r in mine)
        held = sum(saldo[res].values())
        ratio = f"{spend / gain:.2f}" if gain else "—"
        cover = f"{held / (spend / days):.0f}" if spend else "∞" if held else "—"
        print(f"\n== {petgear.FLOW[res].upper()} ==  entrou {_n(gain)} · saiu {_n(spend)} · líquido {_n(gain - spend):>} · "
              f"saída/entrada {ratio} · estoque {_n(held)} · dias de estoque {cover}")
        print(f"   por dia: entra {_n(gain / days)}, sai {_n(spend / days)}")
        by: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        for r in mine:
            by[r["src"]][0] += r["gain"]
            by[r["src"]][1] += r["spend"]
        if by:
            print(f"   {'origem':<16} {'entrou':>10} {'%':>4}   {'saiu':>10} {'%':>4}")
            for src, (g, s) in sorted(by.items(), key=lambda kv: -(kv[1][0] + kv[1][1])):
                print(f"   {src:<16} {_n(g):>10} {g * 100 // gain if gain else 0:>3}%   {_n(s):>10} {s * 100 // spend if spend else 0:>3}%")
        if a.contas:
            acc: dict[int, list[int]] = defaultdict(lambda: [0, 0])
            for r in mine:
                acc[r["user_id"]][0] += r["gain"]
                acc[r["user_id"]][1] += r["spend"]
            print(f"   {'conta':>5} {'entrou/dia':>11} {'saiu/dia':>10} {'estoque':>10}")
            for uid in sorted(set(acc) | {u for u, v in saldo[res].items() if v}):
                g, s = acc[uid]
                print(f"   {uid:>5} {_n(g / days):>11} {_n(s / days):>10} {_n(saldo[res][uid]):>10}")
        if a.diario:
            per: dict[str, list[int]] = defaultdict(lambda: [0, 0])
            for r in mine:
                per[r["day"]][0] += r["gain"]
                per[r["day"]][1] += r["spend"]
            for d in sorted(per):
                print(f"   {d}  +{_n(per[d][0]):<10} -{_n(per[d][1])}")


if __name__ == "__main__":
    main()
