"""Guarda a terça inteira (a Reunião dos Filhos e a Rainha das Doze) numa cópia à parte, para medir com calma depois.

O banco apaga as rodadas da luta ao vivo dois dias depois (`petlive.KEEP`) e o baú aberto uma semana depois
(`petchest.KEEP`). Esta cópia fica com tudo o que a avaliação pede, para a luta e para o prêmio:

- as rodadas das duas lutas (`pet_live`: a sala com as forças da hora, as ações e o resultado; com a mesma versão do
  código, cada rodada se refaz igual, com a réplica, a hora em que cada cabeça cansou e quem deu a resposta);
- os chefões (`pet_bosses`: a vida, a queda, as cabeças, a fase e o `open_at`) e a parte de cada conta (`pet_boss_hits`);
- a Reunião de cada conta (`pet_reunion`), a oferenda (`pet_mats` `oferenda:<rslot>`) e os ovos da noite (`pet_eggs`);
- os baús da noite (`pet_chests`: o da Reunião e a arca da Rainha, com a parte, as cabeças e o ovo), o fluxo do dia
  (`pet_flow`), o diário dos chefões (`pet_events` do tipo `boss`, com o relato) e os nascimentos até três dias depois
  (`born`: o ovo da noite chocado).

Rode duas vezes: na madrugada de quarta (a Rainha já foi) e antes das 16h de quinta (as rodadas da Reunião saem depois).

Só lê o banco de verdade. A cópia vai para `data/regua/terca-<dia>.db` (fora do git: tem dados das contas).

    uv run python scripts/bichinho_guardar_terca.py                 # a última terça que já começou
    uv run python scripts/bichinho_guardar_terca.py --dia 2026-12-15
"""

from __future__ import annotations

import argparse
import datetime as dt
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from cardline import pet  # noqa: E402,F401  (o pet primeiro: a ordem dos imports do jogo)
from cardline import petdefense, petreunion  # noqa: E402

DATA = Path.home() / "cardline" / "data"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dia", help="o dia da terça (AAAA-MM-DD, horário de Brasília); sem ele, a última que já começou")
    ap.add_argument("--banco", type=Path, default=DATA / "cardline.db")
    a = ap.parse_args()
    if a.dia:
        tz = dt.timezone(dt.timedelta(hours=-3))
        start = petreunion.next_start(dt.datetime.fromisoformat(a.dia).replace(tzinfo=tz).timestamp())
    else:
        start = petreunion.next_start(time.time() - 7 * 86400)
    rv = petreunion.spec(start)
    rslot, slots = rv["rslot"], list(rv["slots"])
    queen = petreunion.queen_slot(rslot)
    t0, t1 = start - 3 * 86400, start + 86400  # a janela da noite: o selo no mapa antes, a Rainha e os baús depois
    day = dt.datetime.fromtimestamp(start, dt.timezone(dt.timedelta(hours=-3))).date()
    dest = DATA / "regua" / f"terca-{day.isoformat()}.db"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.unlink(missing_ok=True)
    src = sqlite3.connect(f"file:{a.banco}?mode=ro", uri=True)
    out = sqlite3.connect(dest)
    every = slots + [queen]
    marks = ",".join("?" * len(every))
    days = [(day + dt.timedelta(days=k)).isoformat() for k in (-2, -1, 0, 1)]
    picks = {
        "pet_live": ("fight IN (?, ?)", [f"reuniao:{rslot}", f"chefao:{queen}"]),
        "pet_bosses": (f"slot IN ({marks})", every),
        "pet_boss_hits": (f"slot IN ({marks})", every),
        "pet_reunion": ("rslot = ?", [rslot]),
        "pet_mats": ("key LIKE ?", [f"oferenda:{rslot}%"]),
        "pet_eggs": ("warm = ? OR at BETWEEN ? AND ?", [rslot, start, t1]),
        # o baú da Reunião e a arca da Rainha (no covil, marcada `reunion_queen`)
        "pet_chests": ("(kind = 'reuniao' OR (kind = 'covil' AND data LIKE '%\"reunion_queen\": true%')) AND at BETWEEN ? AND ?", [start, t1]),
        "pet_flow": (f"day IN ({','.join('?' * len(days))})", days),
        # o diário dos chefões e os nascimentos (o ovo da noite chocado nos dias seguintes); o `at` é texto ISO
        "pet_events": ("kind IN ('boss', 'born') AND at BETWEEN ? AND ?", [petdefense._iso(t0), petdefense._iso(start + 3 * 86400)]),
    }
    print(f"a terça de {day} (rslot {rslot}, {rv['place']}, os três: {', '.join(rv['trio'])}) -> {dest}")
    for table, (where, args) in picks.items():
        sql = src.execute("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)).fetchone()
        if sql is None:
            print(f"  {table}: não existe neste banco")
            continue
        out.execute(sql[0])
        cols = [r[1] for r in src.execute(f"PRAGMA table_info({table})")]  # pelo nome: a ordem num banco migrado é outra
        rows = src.execute(f"SELECT {', '.join(cols)} FROM {table} WHERE {where}", args).fetchall()
        out.executemany(f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", rows)
        print(f"  {table}: {len(rows)}")
    out.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
    out.executemany("INSERT INTO meta VALUES (?, ?)", [("rslot", str(rslot)), ("queen_slot", str(queen)), ("start", str(start)),
                                                       ("saved_at", str(time.time()))])
    out.commit()
    out.close()


if __name__ == "__main__":
    main()
