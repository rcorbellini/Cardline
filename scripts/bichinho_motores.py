"""Os contextos da luta lado a lado (o motor único, docs/bichinho-motor-unico.md).

Desde 14/12/2026 o bichinho vira um lutador só (`cardline/petfighter.py`), com um perfil por contexto: a defesa
(`petdefense.fighter`: as levas, o Forte, a caça e o chefão de cada dez níveis), a arena (`petarena.fighter`: a Arena, a Noite
e o Professor Apito) e os chefões (`petreunion.brawler`: nivelado no chefão de evento e no covil, de verdade na Reunião e na
Rainha). Esta régua mostra os números de cada contexto para os bichinhos vivos (o banco só lendo, `mode=ro`): o que o perfil
ainda faz diferente, a dívida que as etapas 4 a 6 apagam.

- `fichas`: por bichinho, o golpe, o poder (e de quantos em quantos golpes), o ritmo, o crítico efetivo, o alcance e a vida
  em cada contexto. Os números da defesa crescem em exponencial com o item: saem em notação científica;
- `regras`: as regras que mudam de um contexto para outro e o valor delas (a roda, o crítico, o acerto, a sorte no dano).

A troca (10 a 14/12/2026) tinha mais duas partes, `paralelo` (o lutador contra os três motores de antes, campo a campo) e
`refaz` (as mesmas lutas pelos dois, com as mesmas sortes): saíram com os motores de antes (o commit da saída as tem).

    uv run python scripts/bichinho_motores.py
    uv run python scripts/bichinho_motores.py fichas --pet 163

O bichinho aparece pelo número, nunca pelo nome do dono. Fica de fora: o humor da rede (na defesa ele entra na ficha; na
arena e nos chefões, no meio da luta) e o tempo do lugar (a régua usa a Praça).
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import pet, petarena, petdefense, petgear, petpower, petreunion, pettalents  # noqa: E402

DB = Path.home() / "cardline" / "data" / "cardline.db"
PLACE = "praca"
MIN_LEVEL = 30


def pets(con: sqlite3.Connection, now: float, only: int | None = None) -> list[tuple]:
    out = []
    for r in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE} ORDER BY id").fetchall():
        if only and r["id"] != only:
            continue
        st = pet._open(r, now)
        if st["dead"] or (st.get("level", 0) < MIN_LEVEL and not only):
            continue
        out.append((r, dict(st, sleep_until=0.0, trip=None), petgear.worn(con, r["id"])))  # acordado e no lugar
    return out


def _n(x: float) -> str:
    return f"{x:9.3g}" if abs(x) < 1e6 else f"{x:9.2e}"


def cmd_fichas(con, now, a) -> None:
    print("== o mesmo bichinho em cada motor (o golpe e o poder antes da defesa de quem leva; o crítico efetivo)")
    print(f"{'contexto':22} {'golpe':>9} {'poder':>9} {'a cada':>6} {'ritmo':>6} {'crítico':>7} {'alcance':>8} {'vida':>9}")
    for r, st, items in pets(con, now, a.pet):
        lean = pettalents.lean(st) or "—"
        print(f"\n#{r['id']} · nível {st.get('level', 0)} · {lean} · {pet.lead(r, st)[0] or 'neutro'}")
        d = petdefense.fighter(r, st, items, now, True, PLACE)
        ar = petarena.fighter(r, st, items, now, PLACE, "pvp")
        ev = petreunion.brawler(r, st, items, now, PLACE, level=True)
        re = petreunion.brawler(r, st, items, now, PLACE, level=False)
        rows = (("defesa (levas)", d["dmg"], d["splash"], d["every"], d["rate"], d["crit"], d["reach"], d["hp"]),
                ("arena, Noite e Apito", ar["dmg"], ar["splash"], ar["every"], ar["rate"], petpower.crit(ar["crit"]), ar["reach"], ar["hp_max"]),
                ("evento e covil (nivel.)", ev["dmg"], ev["splash"], ev["every"], ev["rate"], ev["crit"], ev["reach"], ev["hp_max"]),
                ("Reunião e Rainha", re["dmg"], re["splash"], re["every"], re["rate"], re["crit"], re["reach"], re["hp_max"]))
        for name, dmg, spl, every, rate, crit, reach, hp in rows:
            print(f"{name:22} {_n(dmg)} {_n(spl)} {every:6} {rate:6.2f} {crit:7.1%} {reach:8.1f} {_n(hp)}")
        force = petreunion.force(r, st, items, now, PLACE)
        print(f"{'covil: a força':22} o dano {force[0]:.3g} vezes o do nivelado (medido no lutador da defesa), a vida {force[1]:.3g}")


def cmd_regras(con, now, a) -> None:
    print("== as regras que mudam de um motor para outro (o valor de hoje)")
    rows = (
        ("a roda: forte / fraco", "1,30 / 0,75 (+0,10 do 2º)",
         f"{petarena.EDGE[1]} / {petarena.EDGE[-1]} (+0,05 do 2º)", f"{petarena.EDGE[1]} / {petarena.EDGE[-1]} (sem o 2º)"),
        ("o crítico", "faixas (destreza/2500)", f"faixas ({petarena.CRIT0:.0%} + destreza/{petarena.CRIT_D:.0f})",
         "sem faixas, até 75%"),
        ("o acerto", "a esquiva do monstrinho", f"destreza ÷ (destreza + {petarena.HIT_K} × velocidade)", "contra a velocidade 60"),
        ("o item", "multiplica inteiro (exponencial no nível)", f"logaritmo ({petarena.GEAR_K} por potência de dez)",
         "nivelado (evento, covil) ou o da arena"),
        ("os talentos que multiplicam", "inteiros, com teto (petpower.CAPS)", f"potência {petarena.SOFT} (o poder, {petarena.SOFT_POWER})",
         "a da arena; a guarda até 0,6"),
        ("o efeito do elemento no poder", "inteiro", f"o fogo {petarena.BURN_K}, o atordoado {petarena.STUN_K}", "não existe"),
        ("a sorte no dano", "nenhuma", "±15%", "nenhuma"),
        ("a condição na vida", "conta", "não conta", "não conta"),
    )
    print(f"{'regra':30} {'defesa':40} {'arena':42} chefões")
    for name, d, ar, ch in rows:
        print(f"{name:30} {d:40} {ar:42} {ch}")


TOL = 1e-12  # a diferença relativa que ainda é a mesma conta (a ordem das multiplicações muda o último algarismo)


def same(a, b) -> bool:
    """O mesmo valor: igual, ou o mesmo número até `TOL` (relativo)."""
    if isinstance(a, float) or isinstance(b, float):
        if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool) and not isinstance(b, bool):
            return a == b or abs(a - b) <= TOL * max(abs(a), abs(b))
        return False
    return a == b


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("parts", nargs="*", default=["regras", "fichas"])
    p.add_argument("--pet", type=int, help="só este bichinho (o número)")
    a = p.parse_args()
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    for part in a.parts:
        {"fichas": cmd_fichas, "regras": cmd_regras}[part](con, now, a)
        print()


if __name__ == "__main__":
    main()
