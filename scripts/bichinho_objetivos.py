"""Os marcos da vida de cada bichinho: quais saíram e em que dia da vida dele (`petgoals.LIFE`, marcados com a hora em
`state["goals"]["life"]`). É a régua para decidir quantos marcos o ovo da despedida vai pedir
(`docs/bichinho-despedida.md`): o ovo não pode sair rápido demais, senão "nascer, subir, aposentar" vira a única
estratégia.

    uv run python scripts/bichinho_objetivos.py            # os vivos e os do salão
    uv run python scripts/bichinho_objetivos.py --vivos
    uv run python scripts/bichinho_objetivos.py --sorteio --a-partir 2026-12-01   # com que frequência cada objetivo sai
    uv run python scripts/bichinho_objetivos.py --ovo --troca seis=girar           # quantos bichinhos chegam aos 5 marcos com a troca

Abre o banco só para ler (`mode=ro`). O bichinho aparece pelo número, nunca pelo nome do dono. Os marcos começaram a
ser marcados em 19/11/2026: um bichinho mais velho que isso marca de uma vez, na primeira leitura, os que já tinha (o dia
dele aparece como o dia da marcação, não o de verdade).
"""

from __future__ import annotations

import argparse
from datetime import datetime
import json
import sqlite3
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import pet, petgoals  # noqa: E402


def sorteio(a_partir: str, contas: int = 2000, dias: int = 30) -> None:
    """Com que frequência cada objetivo sai no sorteio do dia e da semana (contas fictícias, sem banco). A régua do peso:
    um objetivo que sai em metade dos dias é um que o jogador vê em metade dos dias."""
    from datetime import date, timedelta
    start = date.fromisoformat(a_partir)
    day_hits, week_hits = {}, {}
    for uid in range(1, contas + 1):
        for d in range(dias):
            ts = datetime.combine(start + timedelta(days=d), datetime.min.time()).timestamp() + 12 * 3600
            day, week = petgoals.picks(uid, ts, True)
            for k in day:
                day_hits[k] = day_hits.get(k, 0) + 1
            for k in week:
                week_hits[k] = week_hits.get(k, 0) + 1
    print(f"o sorteio a partir de {a_partir} ({contas} contas, {dias} dias; a frequência de cada um)")
    print("  do dia:    " + "  ".join(f"{k} {day_hits.get(k, 0) / (contas * dias):.0%}" for k in sorted(petgoals.DAILY)))
    print("  da semana: " + "  ".join(f"{k} {week_hits.get(k, 0) / (contas * dias):.0%}" for k in sorted(petgoals.WEEKLY))
          + "  (a parte dos dias em que o objetivo da semana está na lista)")


OVO_MARCOS = 5  # quantos dos marcos da vida pedem o ovo da despedida (proposta em docs/bichinho-despedida.md)
GIROS_VIDA = 250  # o marco "girar" (o dono, 23/11/2026): os giros da máquina que o bichinho precisa dar na vida


def ovo(con: sqlite3.Connection, troca: dict[str, str]) -> None:
    """Quantos bichinhos (os do salão e os vivos) chegam aos marcos do ovo com a troca de marcos (`antigo=novo`). O marco
    novo "girar" conta só se o bichinho deu `GIROS_VIDA` giros (os eventos de cada giro, desde o nascimento)."""
    antes = depois = total = 0
    for r in con.execute("SELECT id, state FROM pets"):
        st = json.loads(r["state"])
        life = set((st.get("goals") or {}).get("life") or {})
        if not life:
            continue
        total += 1
        spins = con.execute("SELECT COUNT(*) FROM pet_events WHERE pet_id = ? AND kind = 'decor' AND text LIKE 'Saiu da cápsula%'",
                            (r["id"],)).fetchone()[0]
        novo = set()
        for velho, new in troca.items():
            if velho in life:
                life.discard(velho)
                novo.add(new)
        if "girar" in novo and spins >= GIROS_VIDA:
            life.add("girar")
        life |= novo - {"girar"}
        n_antes = len((st.get("goals") or {}).get("life") or {})
        antes += n_antes >= OVO_MARCOS
        depois += len(life) >= OVO_MARCOS
        print(f"  #{r['id']:>4}: {n_antes} marcos hoje -> {len(life)} com a troca ({spins} giros)")
    print(f"\nos que chegam a {OVO_MARCOS} marcos: hoje {antes} de {total} com marcos; com a troca {depois}.")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--banco", default="data/cardline.db")
    p.add_argument("--vivos", action="store_true")
    p.add_argument("--sorteio", action="store_true", help="a frequência de cada objetivo no sorteio (sem banco)")
    p.add_argument("--a-partir", default="2026-11-22", help="a data do sorteio (AAAA-MM-DD)")
    p.add_argument("--ovo", action="store_true", help="quantos chegam aos marcos do ovo com a troca")
    p.add_argument("--troca", default="", help="a troca de marcos, `antigo=novo` (ex.: seis=girar)")
    a = p.parse_args()
    if a.sorteio:
        sorteio(a.a_partir)
        return
    con = sqlite3.connect(f"file:{a.banco}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    if a.ovo:
        ovo(con, dict(t.split("=", 1) for t in a.troca.split(",") if "=" in t))
        return
    where = pet.LIVE if a.vivos else "1"
    by_count: dict[int, list[float]] = {}
    print(f"{'bichinho':>9} {'nível':>5} {'marcos':>6}  os marcos (o dia da vida em que saíram)")
    for r in con.execute(f"SELECT id, state FROM pets WHERE {where}"):
        st = json.loads(r["state"])
        life = (st.get("goals") or {}).get("life") or {}
        if not life:
            continue
        born = st.get("born") or 0
        days = sorted(((at - born) / 86400, k) for k, at in life.items())
        for i, (d, _) in enumerate(days, 1):
            by_count.setdefault(i, []).append(d)
        print(f"{'#' + str(r['id']):>9} {pet.level_of(st.get('xp', 0)):>5} {len(life):>6}  "
              + ", ".join(f"{petgoals.LIFE[k].lower()} (dia {d:.1f})" for d, k in days))
    if by_count:
        print("\no dia da vida em que sai o N-ésimo marco (a mediana; quantos bichinhos chegaram lá):")
        for n in sorted(by_count):
            print(f"  {n:2} marcos: dia {statistics.median(by_count[n]):5.1f}  ({len(by_count[n])})")


if __name__ == "__main__":
    main()
