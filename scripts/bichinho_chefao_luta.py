"""O quanto cada chefão do lugar (o de evento e o chamado no covil, a mesma luta) muda a luta: o dano de uma rodada com o
ataque e o momento dele (`petdefense.MOMENTS`), contra o mesmo chefão parado, e o mesmo com a resposta do momento.

    uv run python scripts/bichinho_chefao_luta.py            # os três bichinhos ativos mais fortes, juntos, e o mais forte sozinho
    uv run python scripts/bichinho_chefao_luta.py --antes    # sem os momentos (o saco de pancada de 23/11/2026)

As colunas dizem quanto o chefão tira do dano (negativo: o time bate mais que no parado, pela janela):
- **só, sem**: o mais forte sozinho, com o elemento do chefão (que não vence o dele);
- **só, com**: o mesmo, com o elemento que vence o do chefão (a resposta "elemento");
- **trio, sem**: os três juntos, com o elemento do chefão, sem quem provoca;
- **trio, tanque**: o mesmo, com o mais fraco provocando (a resposta "tanque").
O grupo é a diferença entre o só e o trio; o golpe e o arcano aparecem nos bichinhos de cada build (este time é o que há).
A fase 1, sem as mecânicas da semana. Abre o banco só para ler; o bichinho aparece pelo número.
"""

from __future__ import annotations

import argparse
import json
import copy
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import pet, petdefense, petgear  # noqa: E402


NO_STRIKE = [False]  # sem o golpe que tira vida (`--sem-golpe`: a luta de antes de 30/11/2026)
LEVEL = [1]  # o nível da defesa do mais forte (a vida das gosmas da ninhada sai dele)


def round_dmg(place: str, team: list[dict], live: bool, stage: int = 1) -> float:
    """O dano no chefão numa rodada; `live` falso é o chefão parado (sem ataque e sem momento)."""
    spec = petdefense.BOSSES[place]
    ev = {"skill": spec["skill"] if live else "nada", "key": spec["key"] if live else None, "phase": stage, "element": spec.get("element")}
    if live and not NO_STRIKE[0]:  # o golpe que tira vida (30/11/2026): no evento, a mordida do evento
        ev |= petdefense.boss_strike(spec["key"])
    res = petdefense.simulate(place, LEVEL[0], team, event=ev, siege=True)
    combo = sum(v * petdefense.weakness(spec.get("element"), k, stage) for k, v in res["combo_by"].items()) if res["combo_by"] else res["combo_dmg"]
    return combo + res["solo_dmg"] * petdefense.SOLO_K * (1.25 if stage == 3 else 1.0)


def loss(place: str, team: list[dict]) -> float:
    base = round_dmg(place, team, False)
    return 1 - round_dmg(place, team, True) / base if base else 0.0


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--banco", default="data/cardline.db")
    ap.add_argument("--antes", action="store_true", help="sem os momentos")
    ap.add_argument("--sem-golpe", action="store_true", help="sem o golpe que tira vida (a onda ou o poder num só)")
    ap.add_argument("--chefao", help="só estes lugares, separados por vírgula (praia,vulcao)")
    ap.add_argument("--ajuste", action="append", default=[], metavar='CHAVE=JSON',
                    help='troca o BOSS_TUNE de um chefão: --ajuste \'kraken={"ink": [.75, 4], "push": 1.5, "drag": [5, 2]}\' ({} tira)')
    a = ap.parse_args()
    for aj in a.ajuste:
        key, _, val = aj.partition("=")
        petdefense.BOSS_TUNE[key] = json.loads(val)
    if a.chefao:
        keep = a.chefao.split(",")
        for place in [p for p in petdefense.BOSSES if p not in keep]:
            petdefense.BOSSES.pop(place)
    NO_STRIKE[0] = a.sem_golpe
    if a.antes:
        petdefense.MOMENTS.clear()
    con = sqlite3.connect(f"file:{a.banco}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    pool = []
    for row in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE}").fetchall():
        state = pet._open(row, now)
        if state.get("dead") or row["place"] in (None, "rancho"):
            continue
        state = copy.deepcopy(state)
        state["sleep_until"] = 0.0
        state.pop("trip", None)
        pool.append((pet.level_of(state.get("xp", 0)), row, state, petgear.worn(con, row["id"])))
    pool.sort(key=lambda p: -p[0])
    pool = pool[:3]
    LEVEL[0] = max((r["level"] for r in petdefense.records(con, pool[0][1]["user_id"]).values()), default=1)
    print(f"nível da defesa: {LEVEL[0]}")
    print("time:", ", ".join(f"#{r['id']} (nível {lv})" for lv, r, s, _ in pool))
    head = f"{'chefão':<22} {'momento':<17} {'resposta':<9} {'só, sem':>8} {'só, com':>8} {'trio, sem':>9} {'trio, tanque':>12}"
    print(head + "\n" + "-" * len(head))
    for place, spec in petdefense.BOSSES.items():
        team = [petdefense.fighter(r, s, it, now, True, place, "pvm") for _, r, s, it in pool]
        el = spec.get("element")
        weak = next((e for e in pet.WHEEL if el in pet.WHEEL and pet.edge(e, el) > 0), None)
        solo = [dict(team[0], element=el if el in pet.WHEEL else team[0]["element"])]  # sem a resposta: o elemento do próprio chefão
        solo_ans = [dict(team[0], element=weak)] if weak else solo
        trio = [dict(f, taunt=0.0, element=el if el in pet.WHEEL else f["element"]) for f in team]
        tank = trio[:-1] + [dict(trio[-1], taunt=1.0)]
        mo = petdefense.MOMENTS.get(spec["key"], {})
        print(f"{spec['label']:<22} {mo.get('label', '-'):<17} {mo.get('answer', '-'):<9} {loss(place, solo):>7.0%} {loss(place, solo_ans):>8.0%} "
              f"{loss(place, trio):>9.0%} {loss(place, tank):>12.0%}")


if __name__ == "__main__":
    main()
