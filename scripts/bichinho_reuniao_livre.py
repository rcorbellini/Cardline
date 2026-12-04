"""A Reunião dos Filhos solta, no formato da Praça: a régua da luta do jogo (`petreunion.fight`), rodada a rodada.

O dono pediu a luta solta (03/12/2026): "solta os chefes estilo arena também e solta os bichos estilo arena, onde tem dois
times, os dos chefes e seus summons (quando tem) e o time dos bichinhos"; e depois "vamos nivelar e executar". Esta régua
roda uma Reunião inteira com o motor do jogo, como a soma das rodadas de todas as contas: a cada `LEVEL_TIME` segundos, a
sala luta um trecho (`petreunion.fight`), e o dano de cada bichinho em cada irmão, menos o que a cura devolveu, tira a vida
dele com a regra da multidão (`petdefense.crowd_k`), como em `petreunion.play`.

- **A sala:** os bichinhos que bateram numa Reunião (`--rslot`, sem ela a última com dano), com as forças da arena
  niveladas (`petreunion.brawler`) e o foco que cada conta escolheu nela.
- **O trio:** o da próxima Reunião (`--trio proxima`, o padrão) ou o daquela Reunião (`--trio sala`).
- **A vida dos irmãos:** `petreunion.HP_UNIT`. Com `--calibrar`, a régua acha a que faz a luta da sala, com o foco do dia,
  levar `--minutos`.

O que ficou de fora: os momentos de cada chefão, a varredura (a sala muda quando alguém chega ou dorme) e a diferença de
sorteio entre as contas (no jogo, cada conta simula a rodada dela). Lê o banco só para ler.

    uv run python scripts/bichinho_reuniao_livre.py                       # a próxima Reunião, com a sala da última
    uv run python scripts/bichinho_reuniao_livre.py --calibrar --minutos 120 --ordens
    uv run python scripts/bichinho_reuniao_livre.py --salas                # a ninhada na sala grande e na pequena
"""

from __future__ import annotations

import argparse
import collections
import itertools
import sqlite3
import statistics
import time

from cardline import pet, petdefense, petgear, petreunion as R


def room_of(con: sqlite3.Connection, rslot: int, place: str, now: float) -> tuple[list[dict], dict[int, str]]:
    """Os bichinhos que bateram na Reunião `rslot` (com as forças de agora, nivelados) e o foco de cada conta nela."""
    slots = [R.slot_of(rslot, k) for k in range(len(R.ORDER))]
    pids = [r[0] for r in con.execute(f"SELECT DISTINCT pet_id FROM pet_boss_hits WHERE slot IN ({','.join('?' * len(slots))}) ORDER BY pet_id", slots)]
    pets = []
    for pid in pids:
        row = con.execute("SELECT * FROM pets WHERE id = ?", (pid,)).fetchone()
        st = pet._open(row, now)
        st["sleep_until"], st["trip"] = 0, None
        pets.append(R.brawler(row, st, petgear.worn(con, pid), now, place) | {"awake": True, "seed": row["seed"], "st": st})
    focus = {r["user_id"]: r["focus"] for r in con.execute("SELECT user_id, focus FROM pet_reunion WHERE rslot = ? AND focus IS NOT NULL", (rslot,))}
    return pets, focus


def reunion(pets: list[dict], focus: dict[int, str], trio: list[str], salt: str, order: list[int] | None = None) -> dict:
    """Uma Reunião inteira, rodada a rodada. `order`: todos na mesma ordem de derrubada; sem ela, o foco de cada conta."""
    bros = [{"k": k, "slot": k, "place": b, "key": petdefense.BOSSES[b]["key"], "label": petdefense.BOSSES[b]["label"],
             "element": petdefense.BOSSES[b].get("element"), "role": R.ROLE_OF[b], "hp": R.HP, "hp_max": R.HP, "alive": True, "done": None}
            for k, b in enumerate(trio)]
    crowd = petdefense.crowd_k(len(pets))
    auto = [focus.get(p["user"], "auto") == "auto" for p in pets]
    tot = [collections.Counter() for _ in pets]
    log = collections.Counter()
    biggest = [0.0] * len(pets)
    brood: list[float] = []
    t, n = 0.0, 0
    while t < R.STAY and any(b["alive"] for b in bros):
        alive = [b["k"] for b in bros if b["alive"]]
        aim = []
        for p, a in zip(pets, auto):
            if order:
                aim.append(next(k for k in order if k in alive))
                continue
            role = R.auto_role(p["seed"], p["st"], p["pet"]) if a else focus[p["user"]]
            k = R.ORDER.index(role)
            aim.append(next(j for j in list(range(k, 3)) + list(range(k)) if j in alive))
        res = R.fight(pets, aim, [a and not order for a in auto], bros, f"{salt}:{n}", crowd)
        log.update(res["log"])
        brood += res["brood"]
        for b in bros:
            if not b["alive"]:
                continue
            dealt = sum(p["dealt"][b["k"]] for p in res["pets"])
            b["hp"] -= dealt * res["net"][b["k"]] * R.HP * crowd / (R.HP_UNIT * R.KITS[b["role"]]["hp"])
            if b["hp"] <= 0:
                b.update(hp=0.0, alive=False, done=t + petdefense.LEVEL_TIME)
        for i, p in enumerate(res["pets"]):
            tot[i].update(falls=p["falls"], taken=p["taken"], healed=p["healed"], pulls=p["pulls"], combos=len(p["combos"]),
                          dealt=sum(p["dealt"]))
            biggest[i] = max(biggest[i], p["biggest"])
        t += petdefense.LEVEL_TIME
        n += 1
    return {"t": t, "bros": bros, "tot": tot, "biggest": biggest, "log": log, "auto": auto, "brood": brood}


def took(res: dict) -> float:
    return max(b["done"] for b in res["bros"]) if all(not b["alive"] for b in res["bros"]) else R.STAY * 1.5


def show(title: str, pets: list[dict], focus: dict[int, str], res: dict, verbose: bool = True) -> None:
    downs = sorted((b["done"], b["label"], R.ROLES[b["role"]]["label"]) for b in res["bros"] if b["done"] is not None)
    seq = " → ".join(f"{label} ({role}) {d / 60:.0f} min" for d, label, role in downs) or "nenhum caiu"
    left = [b["label"] for b in res["bros"] if b["alive"]]
    print(f"\n### {title}\n- as quedas: {seq}" + (f"; de pé no fim ({R.STAY / 3600:.0f} h): {', '.join(left)}" if left else ""))
    if not verbose:
        return
    total = sum(c["dealt"] for c in res["tot"]) or 1
    hours = res["t"] / 3600
    print("| bichinho | foco | parte do dano | quedas por hora | maior golpe levado (da vida) | cura (vidas) | puxado pelo Escudo | combos |")
    print("|---|---|---|---|---|---|---|---|")
    for p, c, big, a in sorted(zip(pets, res["tot"], res["biggest"], res["auto"]), key=lambda x: -x[1]["dealt"]):
        role = focus.get(p["user"], "auto")
        print(f"| {p['name']} | {'Automático' if a else R.ROLES[role]['label']} | {c['dealt'] / total * 100:.0f}% | {c['falls'] / hours:.1f} |"
              f" {big * 100:.0f}% | {c['healed'] / p['hp_max']:.1f} | {c['pulls']} | {c['combos']} |")
    lg = res["log"]
    dmg = {k.split(":")[1]: v for k, v in lg.items() if k.startswith("dano:")}
    tot = sum(dmg.values()) or 1
    print("- o dano dos irmãos nos bichinhos: " + ", ".join(f"{k} {v / tot * 100:.0f}%" for k, v in sorted(dmg.items(), key=lambda kv: -kv[1])))
    heal = {k.split(":")[1]: v for k, v in lg.items() if k.startswith("cura:")}
    print("- a cura do Curandeiro (pontos de vida, de 100 por irmão): " + (", ".join(f"no {R.ROLES[k]['label']} {v:.0f}" for k, v in heal.items()) or "nenhuma")
          + (f"; o que o escuro comeu: {lg['comeu']:.0f}" if lg["comeu"] else ""))
    print(f"- o combo dos irmãos: {lg['no combo']} acertos em bichinhos, {lg['saiu do combo']} saíram a tempo; as crias: {lg['crias']};"
          f" os combos dos bichinhos: {lg['combos']}; no escuro (o golpe que não acertou): {lg['no escuro']}")
    crias(res)


def crias(res: dict) -> None:
    """A ninhada da Gosmatriz: quanto cada cria vive (do nascer ao estourar, ou ao fim da rodada), quem a derruba (o golpe
    nela ou o poder em área) e quanto da luta a mãe passou protegida (enquanto houver uma, ela sente a metade)."""
    life, lg = sorted(res["brood"]), res["log"]
    if not life:
        print("- as crias: nenhuma nasceu")
        return
    print(f"- as crias: {len(life)}, vivem {statistics.median(life):.1f} s (a mediana; {sum(x < 1 for x in life) / len(life) * 100:.0f}% menos de 1 s,"
          f" {sum(x >= 3 for x in life) / len(life) * 100:.0f}% 3 s ou mais); derrubadas no golpe {lg['crias no golpe']}, na área {lg['crias na área']};"
          f" a ninhada de pé {lg['ninhada de pé'] / max(1.0, res['t']) * 100:.0f}% da luta")


def dps(p: dict) -> float:
    return p["rate"] * (p["dmg"] + p["splash"] / p["every"])


def salas(pets: list[dict]) -> None:
    """A ninhada pelo tamanho da sala: só a Gosmatriz, todos mirando nela (as crias no caminho), na sala inteira e em pedaços
    dela, do mais forte (pelo dano por segundo) ao mais fraco. A sala pequena não pode passar a luta nas crias."""
    by = sorted(pets, key=dps, reverse=True)
    rooms = {"a sala inteira": pets, f"o mais forte sozinho ({by[0]['name']})": by[:1], f"o mais fraco sozinho ({by[-1]['name']})": by[-1:],
             "o mais forte e os três mais fracos": by[:1] + by[-3:], "os quatro mais fracos": by[-4:]}
    print("\n| a sala (só a Gosmatriz) | ela cai em | a cria vive (mediana) | menos de 1 s | a ninhada de pé |\n|---|---|---|---|---|")
    for name, room in rooms.items():
        took_, life, stand = [], [], []
        for s in range(3):
            res = reunion(room, {}, ["praca"], f"sala:{name}:{s}", [0])
            took_.append(took(res))
            life += res["brood"]
            stand.append(res["log"]["ninhada de pé"] / res["t"])
        life.sort()
        print(f"| {name} | {statistics.median(took_) / 60:.0f} min | {statistics.median(life) if life else 0:.1f} s |"
              f" {sum(x < 1 for x in life) / max(1, len(life)) * 100:.0f}% | {statistics.mean(stand) * 100:.0f}% |")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", default="data/cardline.db")
    ap.add_argument("--rslot", type=int, help="a Reunião da sala (a hora do começo / 3600); sem ela, a última com dano")
    ap.add_argument("--trio", choices=("proxima", "sala"), default="proxima", help="o trio da próxima Reunião ou o daquela da sala")
    ap.add_argument("--minutos", type=float, default=120.0, help="com --calibrar: o tempo que a luta da sala, com o foco do dia, deve levar")
    ap.add_argument("--calibrar", action="store_true", help="acha o HP_UNIT que faz a luta levar --minutos (sem ela, usa o do jogo)")
    ap.add_argument("--ordens", action="store_true", help="também as seis ordens, com todos na mesma")
    ap.add_argument("--salas", action="store_true", help="também a ninhada pelo tamanho da sala (só a Gosmatriz)")
    a = ap.parse_args()
    con = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    if a.rslot is None:
        top = con.execute("SELECT MAX(slot) FROM pet_bosses WHERE slot >= ?", (R.BASE,)).fetchone()[0]
        if top is None:
            raise SystemExit("Nenhuma Reunião com dano no banco.")
        a.rslot = (top - R.BASE) // 4
    rv = R.spec(R.next_start(now)) if a.trio == "proxima" else R.spec(a.rslot * 3600.0)
    pets, focus = room_of(con, a.rslot, rv["place"], now)
    trio = rv["trio"]
    print(f"# A Reunião solta: a sala de {a.rslot} ({len(pets)} bichinhos) contra {', '.join(petdefense.BOSSES[b]['label'] for b in trio)} "
          f"({rv['place']})")
    if a.calibrar:
        for _ in range(8):
            got = statistics.median(took(reunion(pets, focus, trio, f"cal:{s}")) for s in range(3))
            R.HP_UNIT *= a.minutos * 60 / got
        print(f"- HP_UNIT calibrado: {R.HP_UNIT:,.0f} (a luta da sala, com o foco do dia, em {a.minutos:.0f} min)")
    print(f"- HP_UNIT: {R.HP_UNIT:,.0f}; a regra da multidão com {len(pets)}: {petdefense.crowd_k(len(pets)):.2f}")
    print("\n| bichinho | vida | golpe | poder (a cada) | ritmo | alcance | distância |")
    print("|---|---|---|---|---|---|---|")
    for p in pets:
        print(f"| {p['name']} | {p['hp_max']:,.0f} | {p['dmg']:,.0f} | {p['splash']:,.0f} ({p['every']}) | {p['rate']:.2f} | {p['reach']:.0f} | {p['pref']:.2f} |")
    for s in range(2):
        show(f"o foco do dia (sorteio {s + 1})", pets, focus, reunion(pets, focus, trio, f"dia:{s}"), verbose=s == 0)
    show("todos no Automático", pets, {}, reunion(pets, {}, trio, "auto"), verbose=False)
    if a.ordens:
        print("\n| ordem | tempo | quedas dos bichinhos |\n|---|---|---|")
        for order in itertools.permutations(range(3)):
            res = reunion(pets, {}, trio, "ordem", list(order))
            names = " → ".join(R.ROLES[R.ORDER[k]]["label"] for k in order)
            print(f"| {names} | {took(res) / 60:.0f} min | {sum(c['falls'] for c in res['tot'])} |")
    if a.salas:
        salas(pets)


if __name__ == "__main__":
    main()
