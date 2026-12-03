"""A luta de uma Reunião dos Filhos que já aconteceu, refeita rodada a rodada: quem caiu, quem curou e em quem o golpe caiu.

O jogo grava o dano de cada conta em cada irmão (`pet_boss_hits`) e a hora da queda (`pet_bosses.done`), mas não as quedas
dos bichinhos, a cura nem o alvo do golpe. Esta régua refaz as rodadas (`petdefense.simulate`, com `record`) em cada fase da
luta (quem estava de pé, quem estava no lugar) e conta por bichinho:

- as quedas (o golpe que derruba; ele volta `QUEEN_DOWN` segundos depois);
- o dano levado e a cura, por fonte: o Alento e a Boca (o poder e o golpe que viram vida), o Vigor (a ferida que fecha) e a
  volta depois da queda (a vida cheia);
- o alvo do golpe de cada irmão (`boss_log`): quantas vezes cada um foi o alvo principal, para ver se quem provoca (`taunt`)
  puxa o golpe para si.

O modelo: as forças são as de agora (não as do dia), as fases saem da hora da queda de cada irmão, e quem estava no lugar vem
de `--fases` (sem ela, todos os que bateram estão em todas as fases em que o irmão deles estava de pé). Lê o banco só para
ler (`mode=ro`).

    uv run python scripts/bichinho_reuniao_luta.py                 # a última Reunião
    uv run python scripts/bichinho_reuniao_luta.py --rslot 498978 --saiu 112:15:34 --saiu 114:15:34 --chegou 90:15:11
"""

from __future__ import annotations

import argparse
import collections
import sqlite3
from datetime import datetime, timedelta, timezone

from cardline import pet, petdefense, petgear, petreunion

BRT = timezone(timedelta(hours=-3))


def hhmm(ts: float) -> str:
    return datetime.fromtimestamp(ts, BRT).strftime("%H:%M")


def at_clock(start: float, clock: str) -> float:
    h, m = map(int, clock.split(":"))
    day = datetime.fromtimestamp(start, BRT)
    return day.replace(hour=h, minute=m, second=0).timestamp()


def fighters_of(con: sqlite3.Connection, pids: list[int], place: str, now: float) -> list[dict]:
    out = []
    for n, pid in enumerate(pids):
        row = con.execute("SELECT * FROM pets WHERE id = ?", (pid,)).fetchone()
        st = pet._open(row, now)
        st["place"], st["trip"] = place, None  # o lugar daquela hora (o chamado já voltou para casa)
        st["sleep_until"] = min(st.get("sleep_until") or 0.0, now - 1)
        out.append(petdefense.fighter(row, st, petgear.worn(con, pid), now, n == 0, place, "evento"))
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", default="data/cardline.db")
    ap.add_argument("--rslot", type=int, help="a hora do começo / 3600 (sem ela, a última Reunião com dano)")
    ap.add_argument("--chegou", action="append", default=[], help="PET:HH:MM, quando o bichinho chegou (o chamado)")
    ap.add_argument("--saiu", action="append", default=[], help="PET:HH:MM, quando o bichinho saiu")
    a = ap.parse_args()
    con = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    if a.rslot is None:
        top = con.execute("SELECT MAX(slot) FROM pet_bosses WHERE slot >= ?", (petreunion.BASE,)).fetchone()[0]
        if top is None:
            raise SystemExit("Nenhuma Reunião com dano no banco.")
        a.rslot = (top - petreunion.BASE) // 4
    rv = petreunion.spec(a.rslot * 3600.0)
    place, start = rv["place"], rv["start"]
    bros_db = [con.execute("SELECT * FROM pet_bosses WHERE slot = ?", (s,)).fetchone() for s in rv["slots"]]
    done = {k: (r["done"] if r and r["done"] else rv["end"]) for k, r in enumerate(bros_db)}
    hits = con.execute(f"SELECT h.*, p.name FROM pet_boss_hits h LEFT JOIN pets p ON p.id = h.pet_id WHERE h.slot IN "
                       f"({','.join('?' * len(rv['slots']))})", rv["slots"]).fetchall()
    pids = sorted({h["pet_id"] for h in hits})
    names = {h["pet_id"]: h["name"] for h in hits}
    came = {int(p): at_clock(start, c) for p, c in (x.split(":", 1) for x in a.chegou)}
    left = {int(p): at_clock(start, c) for p, c in (x.split(":", 1) for x in a.saiu)}

    cuts = sorted({start, *done.values(), *came.values(), *left.values()})
    cuts = [c for c in cuts if start <= c <= max(done.values())]
    print(f"# A Reunião de {datetime.fromtimestamp(start, BRT):%d/%m %Hh} em {place}")
    for k, b in enumerate(rv["trio"]):
        print(f"- {petdefense.BOSSES[b]['label']} ({petreunion.ORDER[k]}): caiu às {hhmm(done[k])}, {(done[k] - start) / 60:.0f} min")
    tot = collections.defaultdict(collections.Counter)
    for a0, b0 in zip(cuts, cuts[1:]):
        if b0 - a0 < 1:
            continue
        mid = (a0 + b0) / 2
        alive = {k for k in done if done[k] > mid}
        here = [p for p in pids if came.get(p, start) <= mid < left.get(p, 1e18)]
        if not alive or not here:
            continue
        fs = fighters_of(con, here, place, mid)
        bros = [{"k": k, "slot": s, "place": b, "key": petdefense.BOSSES[b]["key"], "label": petdefense.BOSSES[b]["label"], "art": "o",
                 "element": petdefense.BOSSES[b].get("element"), "role": petreunion.ORDER[k], "hp": 50.0, "hp_max": 100.0, "done": None,
                 "alive": k in alive} for k, (b, s) in enumerate(zip(rv["trio"], rv["slots"]))]
        aim = petreunion.targets(con, rv, fs, bros)
        rounds = (b0 - a0) / petdefense.LEVEL_TIME
        print(f"\n## {hhmm(a0)}–{hhmm(b0)} ({rounds:.1f} rodadas), de pé: " + ", ".join(bros[k]["label"] for k in sorted(alive)))
        for k in sorted(set(aim)):
            group = [f for f, x in zip(fs, aim) if x == k]
            res = petdefense.simulate(place, petdefense.EVENT_LEVEL, group, record=True,
                                      event=petreunion.group_event(bros[k], bros, set(aim)), siege=True)
            falls = collections.Counter(o[1] for o in res.get("post_out", []))
            back = {o[1] for o in res.get("post_out", []) if o[2] is not None}
            taken, healed = collections.Counter(), collections.Counter()
            for _, mid_, slot, dmg in res.get("bites", []):
                if dmg > 0:
                    taken[slot] += dmg
                else:
                    healed[slot] -= dmg
            mains = collections.Counter(b[5] for b in res.get("boss_log", []) if len(b) > 5 and isinstance(b[5], int))
            print(f"  no {bros[k]['label']}:")
            for i, f in enumerate(group):
                hp = (res.get("post_hp") or [0] * len(group))[i]
                back_hp = hp * sum(1 for o in res.get("post_out", []) if o[1] == i and o[2] is not None)
                print(f"    {names.get(f['pet'], f['pet']):10s} vida {hp:>9,}  quedas {falls[i]:>2}/rodada  levou {taken[i]:>12,.0f}"
                      f"  curou {healed[i] - back_hp:>11,.0f} (+{back_hp:,.0f} na volta)  alvo do golpe {mains[i]:>2}x"
                      f"  provoca {f.get('taunt', 0):.2f}  alento {f.get('spell_heal', 0):.2f}  roubo {f.get('lifesteal', 0):.2f}"
                      f"  vigor {f.get('regen', 0):.4f}")
                c = tot[f["pet"]]
                c["rodadas"] += rounds
                c["quedas"] += falls[i] * rounds
                c["levou"] += taken[i] * rounds
                c["curou"] += (healed[i] - back_hp) * rounds
                c["alvo"] += mains[i] * rounds
    print("\n## No total (estimado)")
    for pid, c in sorted(tot.items(), key=lambda x: -x[1]["quedas"]):
        print(f"- {names.get(pid, pid)}: {c['quedas']:.0f} quedas em {c['rodadas']:.0f} rodadas; levou {c['levou']:,.0f}, curou {c['curou']:,.0f};"
              f" alvo do golpe {c['alvo']:.0f}x")


if __name__ == "__main__":
    main()
