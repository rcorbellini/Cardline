"""A defesa ao vivo, numa sala só por lugar: a régua da proposta (docs/bichinho-defesa-sala.md).

Mede, sem mexer no jogo, três perguntas com os bichinhos de verdade:

1. **Todo lugar em sobrevivência** (o dono, 09/12/2026): o muro de cada um sozinho, no mapa de hoje e com o lugar dele
   virando sobrevivência (o Forte fica com o cristal), com e sem o protegido.
2. **A sala com cada um no próprio nível** (a opção B): os monstrinhos da cena são os do nível mais alto da sala, e o golpe,
   o poder e a vida de cada outro bichinho entram na escala do nível dele (vezes a vida do nível da sala dividida pela vida
   do nível dele). Sozinho, é a conta de hoje. O `--teto X` é o limite da ajuda: ninguém ajuda como se estivesse mais de X
   níveis abaixo do próprio muro (sem ele, quem acabou de chegar, longe do muro, empurraria o veterano).
3. **O protegido de cada bichinho:** o monstrinho é protegido para quem tem o elemento dele, na dose do nível de cada um
   (um em quatro do 1000, um em três do 1500, um em dois do 2000), e não na do nível da sala. Sozinho, é o de hoje.

    uv run python scripts/bichinho_defesa_sala.py                     # os vivos, sozinhos e nos grupos de agora
    uv run python scripts/bichinho_defesa_sala.py --so-sozinho
    uv run python scripts/bichinho_defesa_sala.py --grupo pico:163,113 --teto 20

Como ler os grupos: "hoje" é cada conta subindo sozinha com os outros ajudando no nível dela (o golpe de verdade de cada um);
"B" é a sala subindo junta, +1 para todos a cada rodada que passa, a partir dos níveis de agora, até a sala falhar. O número
de B é o nível em que cada um para.

Abre o banco só para ler (`mode=ro`). Todos acordados, com a hora fixa do começo (o humor da rede muda de hora em hora).
O bichinho aparece pelo número, nunca pelo nome do dono. O muro anda no logaritmo da força (`petdefense.GROWTH`): o dobro
da força vale perto de 10 níveis, e uma diferença de um ou dois níveis é ruído do sorteio da rodada.
"""

from __future__ import annotations

import argparse
import copy
import importlib.util
import math
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from cardline import pet, petgear  # noqa: E402

TOP = 20_000
# o gancho: cada monstrinho guarda a posição dele na leva (`wi`), e o protegido passa a ser decidido por bichinho (`_PROT`)
WI_AT = '            if guard and i % guard == guard - 1:'
WI = '            one["wi"] = i\n' + WI_AT
SHIELD_AT = '        return bool(m.get("immune")) and 0 <= i < len(posts) and posts[i][1]["element"] == m["immune"]'
SHIELD = '        return 0 <= i < len(posts) and _PROT(m, posts[i][1])'
# a mordida do protegido na sobrevivência, vezes `_PBITE` (o protegido que ninguém do time derruba morde até o fim)
BITE_AT = '        if m.get("rush"):\n'
BITE = '        if m.get("immune") or m.get("cand"):\n            bulk *= _PBITE[0]\n' + BITE_AT


def _load(name: str, survival_all: bool):
    """Uma cópia de `petdefense` com o gancho (o jogo de verdade não muda). Com `survival_all`, todo lugar de defesa
    menos o Forte vira sobrevivência."""
    src = (ROOT / "cardline" / "petdefense.py").read_text()
    if src.count(WI_AT) != 1 or src.count(SHIELD_AT) != 1 or src.count(BITE_AT) != 1:
        raise SystemExit("o `roster`, o `shielded` ou o `bite` de petdefense mudou: ajuste o gancho deste script")
    spec = importlib.util.spec_from_loader(f"cardline._sala_{name}", loader=None)
    mod = importlib.util.module_from_spec(spec)
    mod.__package__ = "cardline"
    sys.modules[spec.name] = mod
    exec(compile(src.replace(WI_AT, WI).replace(SHIELD_AT, SHIELD).replace(BITE_AT, BITE), f"petdefense({name})", "exec"), mod.__dict__)
    if survival_all:
        mod.SURVIVAL = tuple(p for p in mod.OF if p not in mod.FORTS)
    mod._PBITE = [1.0]
    mod._MODE = ["sala"]  # "sala": o protegido do nível da sala (o de hoje); "cada": o de cada bichinho; "nenhum"
    orig = mod.roster

    def roster(place: str, level: int) -> list[dict]:
        out = orig(place, level)
        if mod._MODE[0] == "sala":
            return out
        for m in out:
            m.pop("immune", None)
            if mod._MODE[0] == "cada" and "wi" in m and not m.get("boss") and place not in mod.FORTS:
                m["cand"] = m["element"]
        return out

    def prot(m: dict, f: dict) -> bool:
        if mod._MODE[0] == "sala":
            return bool(m.get("immune")) and f["element"] == m["immune"]
        if not m.get("cand") or f["element"] != m["cand"]:
            return False
        g = next((n for lv, n in mod.PROTECTED if f.get("lvl", 0) >= lv), 0)
        return bool(g) and m["wi"] % g == g - 1

    mod.roster = roster
    mod._PROT = prot
    return mod


TODAY = _load("hoje", False)
SURV = _load("sobrevivencia", True)


def log_hp(D, place: str, shown: int) -> float:
    """O logaritmo da vida de um monstrinho no nível exibido do lugar (a fronteira e o grau inclusos), como no `roster`."""
    region = D.REGIONS.get(place)
    level = shown + (region["start"] if region else 0)
    return math.log(D.BASE_HP) + (level + D.grade_hp(shown) - 1) * math.log(D.GROWTH)


def scaled(D, place: str, f: dict, room: int, own: int, real: int) -> dict:
    """O bichinho na sala do nível `room`, com a escala do nível `own` (o dele, ou o do teto): o golpe, o poder e a vida.
    O protegido de cada um vai pelo nível de verdade (`real`)."""
    k = math.exp(log_hp(D, place, room) - log_hp(D, place, own))
    return f | {"dmg": f["dmg"] * k, "splash": f["splash"] * k, "hp": f["hp"] * k, "lvl": real}


def wall(D, place: str, make) -> int:
    """O primeiro nível que não passa: dobra até falhar e depois corta ao meio. `make(level)` dá o time daquele nível."""
    passes = lambda lv: D.simulate(place, lv, make(lv))["passed"]  # noqa: E731
    lo, hi = 0, 1
    while hi <= TOP and passes(hi):
        lo, hi = hi, hi * 2
    if hi > TOP:
        return TOP + 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if passes(mid) else (lo, mid)
    return hi


def climb(D, place: str, fs: list[dict], levels: list[int], walls: list[int], cap: int | None) -> int:
    """A opção B: quantas rodadas a sala passa a partir dos níveis de agora, todos subindo +1 juntos. A cena é a do nível
    mais alto; os outros entram na escala do nível deles (com o teto, nunca mais de `cap` níveis abaixo do próprio muro)."""
    def passes(n: int) -> bool:
        lv = [x + n for x in levels]
        room = max(lv)
        team = []
        for f, own, w in zip(fs, lv, walls):
            eff = max(own, w - cap) if cap is not None else own
            team.append(scaled(D, place, f, room, eff, own))
        return D.simulate(place, room, team)["passed"]
    if not passes(0):
        return 0
    lo, hi = 0, 1
    while hi <= TOP and passes(hi):
        lo, hi = hi, hi * 2
    if hi > TOP:
        return TOP
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if passes(mid) else (lo, mid)
    return hi


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--banco", default="data/cardline.db")
    p.add_argument("--grupo", action="append", default=[], help="lugar:bichinho,bichinho,... (sem isto: os grupos de agora)")
    p.add_argument("--teto", type=int, action="append", help="o limite da ajuda na B, em níveis abaixo do muro (pode repetir)")
    p.add_argument("--mordida", type=float, action="append", default=[],
                   help="sozinho: o muro na sobrevivência com a mordida do protegido vezes K (pode repetir)")
    p.add_argument("--so-sozinho", action="store_true")
    p.add_argument("--so-grupos", action="store_true")
    a = p.parse_args()
    caps = a.teto or [10, 30]

    con = sqlite3.connect(f"file:{a.banco}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    pets = {}
    for row in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} ORDER BY id"):
        st = copy.deepcopy(pet._open(row, now))
        st["sleep_until"] = 0.0
        st.pop("trip", None)
        levels = {r["place"]: r["level"] for r in con.execute("SELECT place, level FROM pet_defense WHERE user_id = ?", (row["user_id"],))}
        pets[row["id"]] = (row, st, petgear.worn(con, row["id"]), levels)

    def fighter(D, n: int, place: str, owner: bool = True) -> dict:
        row, st, worn, _ = pets[n]
        return D.fighter(row, st, worn, now, owner, place)

    def level(n: int, place: str) -> int:
        return pets[n][3].get(place, 1)

    solo: dict[tuple[int, str], int] = {}

    def solo_wall(D, n: int, place: str, mode: str, bite: float = 1.0) -> int:
        key = (id(D), n, place, mode, bite)
        if key not in solo:
            D._MODE[0] = mode
            D._PBITE[0] = bite
            f = fighter(D, n, place)
            solo[key] = wall(D, place, lambda lv: [f | {"lvl": lv}])
            D._PBITE[0] = 1.0
        return solo[key]

    if not a.so_grupos:
        print("## Sozinho: o muro no mapa de hoje e com o lugar virando sobrevivência\n")
        print(f"{'bichinho':>8} {'elem':6} {'lugar':9} {'mapa hoje':>9} {'nível':>6} {'muro hoje':>9} {'sobreviv.':>9} {'dif':>6} "
              f"{'sem prot.':>9} {'prot. pesa':>10}" + "".join(f" {'mordida x' + format(k, 'g'):>12}" for k in a.mordida))
        for n, (row, st, _, levels) in pets.items():
            place = st["place"] if st["place"] in TODAY.OF else max(levels, key=levels.get) if levels else None
            if not place:
                continue
            t0 = time.time()
            today = solo_wall(TODAY, n, place, "sala")
            surv = solo_wall(SURV, n, place, "sala")
            bare = solo_wall(SURV, n, place, "nenhum")
            print(f"{n:>8} {row['element'] or '-':6} {place:9} {TODAY.map_type(place):>9} {level(n, place):>6} {today:>9} {surv:>9} "
                  f"{surv - today:>+6} {bare:>9} {surv - bare:>+10}"
                  + "".join(f" {solo_wall(SURV, n, place, 'sala', k) - surv:>+12}" for k in a.mordida)
                  + f"   ({time.time() - t0:.0f} s)", flush=True)

    if a.so_sozinho:
        return
    groups = []
    for g in a.grupo:
        place, ids = g.split(":")
        groups.append((place, [int(x) for x in ids.split(",")]))
    if not groups:
        here: dict[str, list[int]] = {}
        for n, (_, st, _, _) in pets.items():
            if st["place"] in TODAY.OF:
                here.setdefault(st["place"], []).append(n)
        groups = [(pl, ids) for pl, ids in sorted(here.items()) if len(ids) > 1]

    for place, ids in groups:
        ids = sorted(ids, key=lambda n: -level(n, place))
        print(f"\n## {place}: {', '.join(f'#{n} ({pets[n][0]['element']}, nível {level(n, place)})' for n in ids)}\n")
        t0 = time.time()
        # hoje: cada conta sobe sozinha, com os outros ajudando no nível dela (o golpe de verdade de cada um)
        rows = []
        for D, label in ((TODAY, "mapa de hoje"), (SURV, "sobrevivência")):
            D._MODE[0] = "sala"
            for n in ids:
                me = fighter(D, n, place)
                others = [fighter(D, o, place, False) for o in ids if o != n][:D.HELPERS]
                w = wall(D, place, lambda lv: [me | {"lvl": lv}, *others])
                rows.append((label, n, solo_wall(D, n, place, "sala"), w))
        print(f"{'como é hoje':16} {'bichinho':>8} {'sozinho':>8} {'com o grupo':>11}")
        for label, n, s, w in rows:
            print(f"{label:16} {n:>8} {s:>8} {w:>11}")
        # B: a sala sobe junta, na sobrevivência, com o protegido da sala ou o de cada um, sem teto e com os tetos
        walls = [solo_wall(SURV, n, place, "cada") for n in ids]
        levels = [level(n, place) for n in ids]
        print(f"\nB, a sala junta (sobrevivência), a partir dos níveis {levels}; o muro de cada um sozinho: {walls}")
        print(f"{'protegido':10} {'teto':>6} {'rodadas':>8}  onde cada um para")
        for mode in ("sala", "cada"):
            SURV._MODE[0] = mode
            fs = [fighter(SURV, n, place) for n in ids]
            for cap in [None, *caps]:
                n_ = climb(SURV, place, fs, levels, walls, cap)
                print(f"{mode:10} {cap if cap is not None else '-':>6} {n_:>8}  " + ", ".join(f"#{i} {x + n_}" for i, x in zip(ids, levels)), flush=True)
        print(f"({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
