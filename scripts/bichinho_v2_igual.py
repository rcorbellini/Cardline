"""A chave desligada é o jogo de hoje (o item R2 do checklist dos talentos v2, `docs/bichinho-talentos-v2-checklist.md`).

A árvore v2 e as habilidades moram no código atrás de uma chave desligada (`cardline/petskills.py`, `ON = False`). Esta régua
prova que, desligada, a luta é a da versão publicada: as fichas de todos os bichinhos vivos nos cinco contextos (a defesa, a
arena, o evento nivelado, a Reunião e o covil), umas lutas da arena reprisadas com sementes fixas (12 duplas e uma arena de
seis, a reprise inteira num hash) e, desde a rodada 5 (as habilidades na defesa e nos chefões), uma rodada da defesa de cada um dos
mais fortes na sobrevivência e no Forte, o chefão de evento e a Reunião, também num hash.

O código vem do `PYTHONPATH` (o script não põe a própria pasta no caminho), então a mesma régua roda contra a versão publicada e
contra o branch. Os dois lados leem a mesma cópia do banco e o mesmo instante:

    uv run python scripts/bichinho_v2_igual.py copia /tmp/copia.db
    PYTHONPATH=~/cardline-releases/<commit> uv run python scripts/bichinho_v2_igual.py gerar /tmp/copia.db /tmp/publicada.json --now N
    PYTHONPATH=. uv run python scripts/bichinho_v2_igual.py gerar /tmp/copia.db /tmp/branch.json --now N
    uv run python scripts/bichinho_v2_igual.py comparar /tmp/publicada.json /tmp/branch.json

O campo que só existe no branch tem de sair neutro (0 ou vazio); o campo das duas versões tem de sair igual. O bichinho aparece
pelo número, nunca pelo nome do dono.
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import sqlite3
import sys
import time
from pathlib import Path

DB = Path.home() / "cardline" / "data" / "cardline.db"
PLACE = "praca"
SKIP = {"row", "state", "item", "items", "kit", "mind", "traits", "stats"}  # o que não é número da luta


def _clean(d: dict) -> dict:
    return {k: round(v, 9) if isinstance(v, float) else v for k, v in sorted(d.items()) if k not in SKIP}


def cmd_copia(a) -> None:
    """Uma cópia do banco, só lendo o de verdade (os dois lados leem a mesma)."""
    src = sqlite3.connect(f"file:{a.banco}?mode=ro", uri=True)
    dst = sqlite3.connect(a.destino)
    src.backup(dst)
    dst.close()
    print(f"cópia em {a.destino}; o instante para os dois lados: --now {int(time.time())}")


def cmd_gerar(a) -> None:
    from cardline import pet, petarena, petdefense, petgear, petreunion
    try:  # com a v2 publicada (`petskills.PUBLISHED`), a chave liga ao importar: a régua desliga para medir o jogo de antes
        from cardline import petskills
        if hasattr(petskills, "disable"):
            petskills.disable()
    except ImportError:
        pass
    now = float(a.now)
    con = sqlite3.connect(f"file:{a.banco}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    rows = []
    for r in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} ORDER BY id").fetchall():
        st = pet._open(r, now)
        if not st["dead"]:
            rows.append((r, dict(st, sleep_until=0.0, trip=None), petgear.worn(con, r["id"])))
    sheets = {str(r["id"]): {
        "defesa": _clean(petdefense.fighter(r, st, items, now, True, PLACE)),
        "arena": _clean(petarena.fighter(r, st, items, now, PLACE, "pvp")),
        "evento": _clean(petreunion.brawler(r, st, items, now, PLACE, level=True)),
        "reuniao": _clean(petreunion.brawler(r, st, items, now, PLACE, level=False)),
        "covil": _clean(petreunion.brawler(r, st, items, now, PLACE, level=False, profile="covil")),
    } for r, st, items in rows}
    strong = sorted(rows, key=lambda x: -x[1].get("level", 0))[:8]
    fights = {}
    for n, (x, y) in enumerate(list(itertools.combinations(range(len(strong)), 2))[:12]):
        fs = [petarena.fighter(*strong[k][:3], now, petarena.ARENA) for k in (x, y)]
        won, replay = petarena.brawl(fs, [0, 1], now, 1000 + n, last=True)
        fights[f"par{n}"] = [won, hashlib.sha256(json.dumps(replay, sort_keys=True, default=str).encode()).hexdigest()]
    if len(strong) >= 6:
        fs = [petarena.fighter(*strong[k][:3], now, petarena.ARENA) for k in range(6)]
        won, replay = petarena.brawl(fs, list(range(6)), now, 4242, last=True, hunt=False)
        fights["seis"] = [won, hashlib.sha256(json.dumps(replay, sort_keys=True, default=str).encode()).hexdigest()]
    # a defesa e os chefões (o P1 da rodada 5 pôs as habilidades nos dois campos): uma rodada da defesa de cada um dos mais fortes, em
    # dois lugares (a sobrevivência e o Forte), e a luta dos chefões (o evento sozinho e a Reunião do trio), tudo com semente fixa
    digest = lambda obj: hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()  # noqa: E731
    new = ("took", "held")  # a conta da participação (o que cada um levou e segurou): só registra, não muda a luta

    def plain(res: dict) -> dict:
        return {k: ([{f: v for f, v in p.items() if f not in new} for p in v] if k == "pets" else v) for k, v in res.items() if k != "bros"}
    for k, (r, st, items) in enumerate(strong):
        for place in ("praca", "forte"):
            f = petdefense.fighter(r, st, items, now, True, place)
            lv = max(1, int(st.get("level", 1)) * 4)
            fights[f"defesa{k}:{place}"] = digest(petdefense.simulate(place, lv, [f], record=True, seed=f"igual{k}"))
    room = [petreunion.brawler(r, st, items, now, "praia", level=True) | {"awake": True, "auto_k": 0} for r, st, items in strong[:6]]
    if room:
        def bro(place: str, k: int) -> dict:
            b = petdefense.BOSSES[place]
            return {"k": k, "place": place, "key": b["key"], "label": b["label"], "element": b.get("element"),
                    "role": petreunion.ROLE_OF[place], "hp": petreunion.HP, "hp_max": petreunion.HP, "alive": True}
        n = len(room)
        ev = petreunion.fight([dict(p) for p in room], [0] * n, [False] * n, [bro("praia", 0)], "igual", 1.0, record=True,
                              event=petreunion.solo_event("praia", {"keys": []}, 1, False))
        fights["evento"] = digest(plain(ev))
        trio = [next(x for x, r_ in petreunion.ROLE_OF.items() if r_ == role) for role in petreunion.ORDER]
        re_ = petreunion.fight([dict(p) for p in room], [k % 3 for k in range(n)], [False] * n, [bro(p, k) for k, p in enumerate(trio)],
                               "igual", 1.0, record=True)
        fights["reuniao"] = digest(plain(re_))
    Path(a.saida).write_text(json.dumps({"pets": len(sheets), "sheets": sheets, "fights": fights}, sort_keys=True, default=str))
    print(f"{len(sheets)} bichinhos, {len(fights)} lutas -> {a.saida}")


def cmd_comparar(a) -> None:
    x, y = json.loads(Path(a.antes).read_text()), json.loads(Path(a.depois).read_text())
    differ, extra = [], set()
    for pid, ctxs in x["sheets"].items():
        for ctx, sx in ctxs.items():
            sy = y["sheets"].get(pid, {}).get(ctx, {})
            differ += [(pid, ctx, k) for k in sx if sx[k] != sy.get(k)]
            extra |= {(k, json.dumps(sy[k])) for k in set(sy) - set(sx)}
    same = sum(x["fights"][k] == y["fights"].get(k) for k in x["fights"])
    print(f"bichinhos: {x['pets']} e {y['pets']}")
    print(f"campos das duas versões que diferem: {len(differ)}")
    for pid, ctx, k in differ[:20]:
        print(f"  #{pid} {ctx}: {k}")
    print("campos só no segundo (os valores que aparecem):", ", ".join(sorted(f"{k}={v}" for k, v in extra)) or "nenhum")
    print(f"lutas iguais: {same} de {len(x['fights'])}")
    sys.exit(0 if not differ and same == len(x["fights"]) and x["pets"] == y["pets"] else 1)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("copia")
    c.add_argument("destino")
    c.add_argument("--banco", default=str(DB))
    g = sub.add_parser("gerar")
    g.add_argument("banco")
    g.add_argument("saida")
    g.add_argument("--now", required=True)
    k = sub.add_parser("comparar")
    k.add_argument("antes")
    k.add_argument("depois")
    a = ap.parse_args()
    {"copia": cmd_copia, "gerar": cmd_gerar, "comparar": cmd_comparar}[a.cmd](a)


if __name__ == "__main__":
    main()
