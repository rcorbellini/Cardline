"""Os motores da luta lado a lado (o motor único, 09/12/2026: docs/bichinho-motor-unico.md).

Hoje o mesmo bichinho vira três lutadores, um por motor: o da defesa (`petdefense.fighter`, as levas, o Forte, a caça e o
chefão de cada dez níveis), o da arena (`petarena.fighter`, a Arena, a Noite e o Professor Apito) e o dos chefões
(`petreunion.brawler`, que é o da arena com ajustes: nivelado no chefão de evento e no covil, de verdade na Reunião e na
Rainha). Esta régua mostra os números de cada um para os bichinhos vivos (o banco só lendo, `mode=ro`), e é o "antes" da
execução em paralelo: quando o lutador único existir, ela compara o novo com cada um destes, campo a campo.

- `fichas`: por bichinho, o golpe, o poder (e de quantos em quantos golpes), o ritmo, o crítico efetivo, o alcance e a vida
  em cada contexto. Os números da defesa crescem em exponencial com o item: saem em notação científica;
- `regras`: as regras que mudam de um motor para outro e o valor delas (a roda, o crítico, o acerto, a sorte no dano);
- `paralelo` (a etapa 1, 10/12/2026): o lutador único (`cardline/petfighter.py`) contra cada um dos três, campo a campo, em
  todos os bichinhos vivos (acordados e como estão), em cada lugar e contexto que os campos de luta usam. Diferença zero quer
  dizer o mesmo valor, ou a mesma conta numa ordem de multiplicação diferente (até 10⁻¹²). Mede também o tempo de cada um.
  Só pedindo (não entra no padrão);
- `refaz` (a etapa 2, 14/12/2026): as mesmas lutas (o ciclo da Arena, a rodada da defesa, a luta dos chefões) pelo motor de
  hoje e pelo lutador único, com as mesmas sortes, comparadas inteiras. Só pedindo.

    uv run python scripts/bichinho_motores.py
    uv run python scripts/bichinho_motores.py fichas --pet 163
    uv run python scripts/bichinho_motores.py paralelo
    uv run python scripts/bichinho_motores.py refaz --quantos 12 --sementes 4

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

from cardline import pet, petarena, petdefense, petfighter, petgear, petpower, petreunion, pettalents  # noqa: E402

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


def diff(old: dict, new: dict) -> list[str]:
    """Os campos que diferem entre a ficha de hoje e a do lutador único (os que faltam num dos dois também)."""
    out = [f"{key}: só no de hoje" for key in old.keys() - new.keys()] + [f"{key}: só no novo" for key in new.keys() - old.keys()]
    for key in old.keys() & new.keys():
        if not same(old[key], new[key]):
            out.append(f"{key}: {old[key]!r} → {new[key]!r}")
    return out


def cases():
    """Os contextos que os campos de luta pedem hoje: (o nome, o de hoje, o do lutador único), cada um uma função do bichinho."""
    surv, other = "praca", "campo"  # um lugar da caça e um sem ela (o passo da caça só vale na caça)
    out = []
    for place in (surv, other):
        for owner in (True, False):
            for ctx in (None, "evento", "pvm"):
                out.append((f"defesa {place} {'dono' if owner else 'outro'} {ctx or '-'}",
                            lambda r, st, it, now, p=place, o=owner, c=ctx: petdefense._fighter(r, st, it, now, o, p, c),
                            lambda r, st, it, now, p=place, o=owner, c=ctx: petfighter.defense(r, st, it, now, o, p, c)))
    for place, ctx in ((petarena.ARENA, None), ("campo", "pvp"), (surv, "pvm")):
        out.append((f"arena {place} {ctx or '-'}",
                    lambda r, st, it, now, p=place, c=ctx: petarena._fighter(r, st, it, now, p, c),
                    lambda r, st, it, now, p=place, c=ctx: petfighter.arena(r, st, it, now, p, c)))
    for level in (True, False):
        out.append((f"chefões {'nivelado' if level else 'de verdade'}",
                    lambda r, st, it, now, lv=level: petreunion._brawler(r, st, it, now, surv, lv),
                    lambda r, st, it, now, lv=level: petfighter.brawler(r, st, it, now, surv, lv)))
    return out


def cmd_paralelo(con, now, a) -> None:
    print("== o lutador único contra os três de hoje (a etapa 1: diferença zero, campo a campo)")
    rows = []
    for r in con.execute("SELECT * FROM pets WHERE retired_at IS NULL ORDER BY id").fetchall():  # os ativos e os da reserva (lutam na Arena)
        if a.pet and r["id"] != a.pet:
            continue
        st = pet._open(r, now)
        if st["dead"]:
            continue
        items = petgear.worn(con, r["id"])
        rows.append((r, st, items))  # como está (dormindo, longe ou acordado)
        rows.append((r, dict(st, sleep_until=0.0, trip=None), items))  # acordado e no lugar
    bad = 0
    print(f"{len(rows) // 2} bichinhos vivos (os ativos e os da reserva), cada um como está e acordado")
    print(f"{'contexto':34} {'fichas':>6} {'campos':>7} {'diferem':>8} {'hoje ms':>8} {'novo ms':>8}")
    for name, old_f, new_f in cases():
        n = fields = wrong = 0
        t_old = t_new = 0.0
        shown = []
        for r, st, items in rows:
            t0 = time.perf_counter()
            old = old_f(r, st, items, now)
            t1 = time.perf_counter()
            new = new_f(r, st, items, now)
            t_old += t1 - t0
            t_new += time.perf_counter() - t1
            d = diff(old, new)
            n += 1
            fields += len(old)
            wrong += len(d)
            if d and len(shown) < 3:
                shown.append(f"  #{r['id']}: " + "; ".join(d[:4]))
        bad += wrong
        print(f"{name:34} {n:6} {fields:7} {wrong:8} {1000 * t_old / max(1, n):8.2f} {1000 * t_new / max(1, n):8.2f}")
        for line in shown:
            print(line)
    print("\ndiferença zero em todos os campos" if not bad else f"\n{bad} campos diferem")


def _fights(group: list[tuple], now: float, salts: int) -> list[tuple[str, dict]]:
    """As lutas dos três campos com os bichinhos de `group`, pelo motor que está em `petfighter.ON` agora: o ciclo da Arena
    (todos juntos, com volta, como `pet._round`), a rodada da defesa (cada conta com os seus, no Forte da Praça, em três
    níveis) e a luta dos chefões (o grupo contra o chefão do evento, nivelado e de verdade)."""
    out = []
    for salt in range(salts):
        fighters = [petarena.fighter(r, pet._arena_fit(st, now), items, now) | {"state": st} for r, st, items in group]
        side = petarena.pacts(fighters, salt, None)
        _, replay = petarena.brawl(fighters, side, now, salt, limit=pet.ROUND_FIGHT, last=True, hunt=False, respawn=pet.RESPAWN)
        out.append((f"arena {salt}", replay))
    team = [petdefense.fighter(r, st, items, now, True, PLACE) for r, st, items in group[:5]]
    for level in (50, 400, 2000):
        out.append((f"defesa nv {level}", petdefense.simulate(PLACE, level, team, record=True, seed="refaz")))
    spec = petdefense.BOSSES[PLACE]
    bosses = [dict(k=0, place=PLACE, key=spec["key"], element=spec.get("element"), role="golpe", hp=petreunion.HP, alive=True)]
    event = petreunion.solo_event(PLACE, {}, 1, False)
    for level in (True, False):
        pets_ = [petreunion.brawler(r, st, items, now, PLACE, level) | {"awake": True} for r, st, items in group[:5]]
        n = len(pets_)
        out.append((f"chefões {'nivelado' if level else 'de verdade'}",
                    petreunion.fight(pets_, [0] * n, [False] * n, [dict(b) for b in bosses], "refaz", length=60, record=True, event=event)))
    return out


def cmd_refaz(con, now, a) -> None:
    """A etapa 2 (14/12/2026): as mesmas lutas pelo motor de hoje e pelo lutador único (`petfighter.ON` vazio e cheio), com as
    mesmas sortes, comparadas inteiras (a reprise, o placar, o dano de cada um). Antes, a mesma conta duas vezes pelo motor de
    hoje: o controle de que a luta é pura (a mesma sorte dá a mesma luta)."""
    print("== as lutas refeitas: o motor de hoje contra o lutador único (o ciclo da Arena, a defesa, os chefões)")
    group = [x for x in pets(con, now, a.pet)][: a.quantos]
    print(f"{len(group)} bichinhos acordados (nível {MIN_LEVEL} para cima): " + ", ".join(f"#{r['id']}" for r, _, _ in group))
    keep = petfighter.ON
    try:
        petfighter.ON = frozenset()
        old, twice = _fights(group, now, a.sementes), _fights(group, now, a.sementes)
        petfighter.ON = frozenset(petfighter.ENTRIES)
        new = _fights(group, now, a.sementes)
    finally:
        petfighter.ON = keep
    bad = 0
    print(f"{'luta':24} {'de novo (controle)':>18} {'lutador único':>14}")
    for (name, o), (_, t), (_, n) in zip(old, twice, new):
        ok_twice, ok_new = petfighter.same(o, t), petfighter.same(o, n)
        bad += not ok_new
        print(f"{name:24} {'igual' if ok_twice else 'DIFERE':>18} {'igual' if ok_new else 'DIFERE':>14}")
    print("\nas lutas saem iguais pelos dois motores" if not bad else f"\n{bad} lutas diferem")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("parts", nargs="*", default=["regras", "fichas"])
    p.add_argument("--pet", type=int, help="só este bichinho (o número)")
    p.add_argument("--quantos", type=int, default=12, help="refaz: quantos bichinhos lutam (os primeiros pelo número)")
    p.add_argument("--sementes", type=int, default=4, help="refaz: quantos ciclos da Arena, cada um com uma sorte")
    a = p.parse_args()
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    now = time.time()
    for part in a.parts:
        {"fichas": cmd_fichas, "regras": cmd_regras, "paralelo": cmd_paralelo, "refaz": cmd_refaz}[part](con, now, a)
        print()


if __name__ == "__main__":
    main()
