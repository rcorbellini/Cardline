"""Chamar os amigos do laço no chefão de evento (a sugestão #18 da caixa, docs/bichinho-sugestoes/18-chamar-amigos.md).

Modelo histórico, anterior à escala comum. O chefão de evento tem a vida de `BOSS_ROUNDS` rodadas do maior dano recente (o mais forte de 48 h) e o golpe e o poder
de quem bate chegam a `SOLO_K`. Quem está muito abaixo do mais forte e sem ninguém forte no lugar bate num chefão que não sente.
Aqui se mede isso, e o que mudaria se o bichinho chamasse os amigos do laço (`state["bonds"]`, `pet.BONDS`) como ecos: cópias
do bichinho do amigo, com o equipamento dele, nos postos que sobram (`petdefense.HELPERS`), sem tirá-lo do lugar dele.

    uv run python scripts/bichinho_chamar_amigos.py uso              # os laços, os chefões de evento e quem bateu
    uv run python scripts/bichinho_chamar_amigos.py luta             # cada bichinho sozinho e chamando os amigos, no chefão do lugar
    uv run python scripts/bichinho_chamar_amigos.py luta --lugar vulcao --laco-min 2 --max-amigos 2
    uv run python scripts/bichinho_chamar_amigos.py luta --moradores   # os moradores do rancho da conta no lugar dos amigos
    uv run python scripts/bichinho_chamar_amigos.py premio           # os prêmios de chefão por dia, hoje e com os chamados
    uv run python scripts/bichinho_chamar_amigos.py previa --conta 1 # a prévia do chamado (a do jogo: `petcall.preview`), com o chefão de agora
    uv run python scripts/bichinho_chamar_amigos.py preco            # o Berrante: o preço contra a renda de cada conta e o ralo no dia

A luta é a fase 1, sem as mecânicas da semana, de uma rodada de 100 s (`petdefense.LEVEL_TIME`). A vida do chefão é a de um
chefão novo hoje: `BOSS_ROUNDS` vezes o maior `peak` dos últimos 8 chefões. Abre o banco só para ler (`mode=ro`). Os bichinhos
aparecem pelo número, nunca pelo nome nem pela conta.
"""

from __future__ import annotations

import argparse
import copy
import json
import sqlite3
import sys
import time
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from cardline import pet, petdefense, petgear, petshop  # noqa: E402

STAY_ROUNDS = int(petdefense.BOSS_STAY // petdefense.LEVEL_TIME)  # as rodadas de uma estada inteira (108)
CALL_ROUNDS = 54  # as de uma hora e meia de chamado (a proposta: metade da estada; com 36, a de uma hora, só um time cai)


def connect(path: str) -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def lvl(state: dict) -> int:
    return pet.level_of(state.get("xp", 0))


def fresh_hp(con: sqlite3.Connection, now: float) -> float:
    """Reconstitui a regra anterior à escala comum para comparar a proposta original do Berrante."""
    slot = int(now // petdefense.BOSS_EVERY)
    peak = con.execute("SELECT MAX(peak) FROM pet_bosses WHERE slot >= ?", (slot - 8,)).fetchone()[0] or 0.0
    return max(25_000., 40 * peak)


def fighter_of(con: sqlite3.Connection, row: sqlite3.Row, now: float, place: str, owner: bool) -> tuple[dict, dict]:
    state = copy.deepcopy(pet._open(row, now))
    state["sleep_until"] = 0.0  # o eco vem acordado; o dono, medido em pé
    state.pop("trip", None)
    return petdefense.fighter(row, state, petgear.worn(con, row["id"]), now, owner, place, "pvm"), state


def round_dmg(place: str, team: list[dict]) -> tuple[float, int]:
    """O dano no chefão numa rodada (o combo com a fraqueza dele, mais o golpe e o poder a `SOLO_K`) e os combos."""
    spec = petdefense.BOSSES[place]
    ev = {"skill": spec["skill"], "key": spec["key"], "phase": 1, "element": spec.get("element")}
    res = petdefense.simulate(place, 1, team, event=ev, siege=True)
    combo = sum(v * petdefense.weakness(spec.get("element"), k) for k, v in res["combo_by"].items())
    return combo + res["solo_dmg"] * petdefense.SOLO_K, sum(res["combos"].values())


def pct(x: float) -> str:
    if x <= 0:
        return "0"
    if x >= 1:
        return ">100%"
    p = x * 100
    return f"{p:.0e}%" if p < 1e-3 else f"{p:.3g}%"


def rounds_txt(hp: float, per: float) -> str:
    if per <= 0:
        return "nunca"
    n = hp / per
    return f"{n:.1f}" if n < 1000 else f"{n:.0e}"


def uso(a: argparse.Namespace) -> None:
    con = connect(a.banco)
    now = time.time()
    rows = {r["id"]: r for r in con.execute("SELECT * FROM pets")}
    live = [r for r in rows.values() if r["retired_at"] is None and r["stash"] is None]
    nivel, quem = Counter(), Counter()
    pairs = []
    for r in live:
        st = json.loads(r["state"])
        for k, v in (st.get("bonds") or {}).items():
            m = rows.get(int(k))
            n = pet.bond_level(v.get("combos", 0))
            alive = m is not None and m["retired_at"] is None and m["stash"] is None
            nivel[(n, "vivo" if alive else "ido")] += 1
            if alive and n >= 1:
                pairs.append((r["id"], int(k), n, r["user_id"], m["user_id"]))
    print(f"{len(live)} bichinhos ativos em {len({r['user_id'] for r in live})} contas")
    print("laços (do ponto de vista de cada ativo) por nível e se o amigo ainda está ativo:")
    for (n, s), c in sorted(nivel.items()):
        print(f"  nível {n} ({pet.bond_label(n) or 'nenhum'}), amigo {s}: {c}")
    donos = {p[0]: p[3] for p in pairs}
    print(f"ativos com ao menos um amigo ativo no laço (nível 1+): {len(donos)} em {len(set(donos.values()))} contas;"
          f" nível 2+: {len({p[0] for p in pairs if p[2] >= 2})}; nível 3: {len({p[0] for p in pairs if p[2] >= 3})}")
    print(f"laços com amigo de outra conta: {sum(1 for p in pairs if p[3] != p[4])} de {len(pairs)} (o laço só nasce de combo com quem está no lugar)")
    slot = int(now // petdefense.BOSS_EVERY)
    ev = con.execute("SELECT slot, hp_max, done FROM pet_bosses WHERE owner IS NULL AND slot > 80000 ORDER BY slot").fetchall()
    quedas = Counter()
    for r in ev:
        n = con.execute("SELECT COUNT(*) FROM pet_boss_hits WHERE slot = ?", (r["slot"],)).fetchone()[0]
        quedas[(n, r["done"] is not None)] += 1
    first = ev[0]["slot"] if ev else slot
    print(f"\nchefões de evento: {slot - first + 1} vezes no ar desde o primeiro; {len(ev)} tiveram alguém batendo; "
          f"{sum(1 for r in ev if r['done'] is not None)} caíram")
    print("(contas que bateram, caiu): chefões")
    for (n, d), c in sorted(quedas.items()):
        print(f"  {n} conta(s), {'caiu' if d else 'foi embora'}: {c}")
    tiny = 0
    total = 0
    for r in ev:
        for h in con.execute("SELECT dmg FROM pet_boss_hits WHERE slot = ?", (r["slot"],)).fetchall():
            total += 1
            if h["dmg"] / r["hp_max"] < 1e-6:
                tiny += 1
    print(f"quem bateu e chegou a menos de 0,0001% da vida do chefão: {tiny} de {total} registros")


def luta(a: argparse.Namespace) -> None:
    con = connect(a.banco)
    now = time.time()
    hp = fresh_hp(con, now)
    rows = {r["id"]: r for r in con.execute("SELECT * FROM pets")}
    live = [r for r in rows.values() if r["retired_at"] is None and r["stash"] is None]
    print(f"o chefão {petdefense.BOSSES[a.lugar]['label']} {petdefense.IN[a.lugar]}, vida pelo modelo histórico: {hp:.1e}"
          f" (BOSS_ROUNDS x o maior peak dos últimos 8)")
    print(f"a estada tem {STAY_ROUNDS} rodadas de {petdefense.LEVEL_TIME:.0f} s; o chamado de 90 min, {CALL_ROUNDS}; "
          f"laço mínimo {a.laco_min}, até {a.max_amigos} amigos\n")
    head = f"{'bichinho':<9} {'nível':>5} {'sozinho: dano/rodada':>21} {'% vida/estada':>14} {'rodadas p/ cair':>16}" \
           f" | {'amigos que vêm':<28} {'% vida/90 min':>13} {'rodadas p/ cair':>16}"
    print(head)
    print("-" * len(head))
    cai_so = cai_amigos = n_total = 0
    for r in sorted(live, key=lambda r: -lvl(json.loads(r["state"]))):
        st = json.loads(r["state"])
        if lvl(st) < a.nivel_min:
            continue
        me, mst = fighter_of(con, r, now, a.lugar, True)
        solo, _ = round_dmg(a.lugar, [me])
        ties = sorted(((pet.bond_level(v.get("combos", 0)), int(k)) for k, v in (mst.get("bonds") or {}).items()), reverse=True)
        ghosts = []
        if a.moradores:  # a outra leitura da sugestão: os moradores do rancho da própria conta (não têm laço com o ativo)
            for m in rows.values():
                if m["user_id"] == r["user_id"] and m["stash"] is not None and m["retired_at"] is None:
                    g, _ = fighter_of(con, m, now, a.lugar, False)
                    ghosts.append((0, g["dmg"] * g["rate"], m["id"], g))
            ties = []
        for n, k in ties:
            m = rows.get(k)
            if n < a.laco_min or m is None or m["retired_at"] is not None or m["stash"] is not None or m["user_id"] == r["user_id"]:
                continue
            g, _ = fighter_of(con, m, now, a.lugar, False)
            ghosts.append((n, g["dmg"] * g["rate"], k, g))
        ghosts.sort(key=lambda x: (-x[0], -x[1]))
        ghosts = ghosts[:a.max_amigos]
        team = [me] + [dict(g, owner=False) for *_, g in ghosts]
        with_, combos = round_dmg(a.lugar, team) if ghosts else (solo, 0)
        n_total += 1
        cai_so += solo * STAY_ROUNDS >= hp
        cai_amigos += with_ * CALL_ROUNDS >= hp
        names = ",".join(f"#{k}(L{n})" for n, _, k, _ in ghosts) or "-"
        print(f"#{r['id']:<8} {lvl(st):>5} {solo:>21.2e} {pct(solo * STAY_ROUNDS / hp):>14} {rounds_txt(hp, solo):>16}"
              f" | {names:<28} {pct(with_ * CALL_ROUNDS / hp):>13} {rounds_txt(hp, with_):>16}   ({combos} combos)")
    print(f"\n{n_total} bichinhos de nível {a.nivel_min}+: derrubam sozinhos na estada de 3 h: {cai_so}; "
          f"derrubam nos 90 min do chamado com os amigos: {cai_amigos}")


def premio(a: argparse.Namespace) -> None:
    con = connect(a.banco)
    now = time.time()
    ev = con.execute("SELECT slot, done FROM pet_bosses WHERE owner IS NULL AND slot > 80000").fetchall()
    paid = 0
    for r in ev:
        if r["done"] is not None:
            paid += con.execute("SELECT COUNT(*) FROM pet_boss_hits WHERE slot = ? AND dmg > 0", (r["slot"],)).fetchone()[0]
    first = min((r["slot"] for r in ev), default=int(now // petdefense.BOSS_EVERY))
    days = max(1.0, (int(now // petdefense.BOSS_EVERY) - first + 1) * petdefense.BOSS_EVERY / 86400)
    rows = {r["id"]: r for r in con.execute("SELECT * FROM pets")}
    live = [r for r in rows.values() if r["retired_at"] is None and r["stash"] is None]
    elig = set()
    for r in live:
        st = json.loads(r["state"])
        if lvl(st) < a.nivel_min:
            continue
        for k, v in (st.get("bonds") or {}).items():
            m = rows.get(int(k))
            if pet.bond_level(v.get("combos", 0)) >= a.laco_min and m is not None and m["retired_at"] is None and m["stash"] is None \
                    and m["user_id"] != r["user_id"]:
                elig.add(r["user_id"])
    print(f"hoje: {paid} prêmios de chefão de evento pagos em {days:.1f} dias = {paid / days:.1f} por dia (o prêmio: moedas, bolo, cápsula, pedra, fragmentos, visual)")
    for calls in (1, 2):
        extra = len(elig) * calls
        print(f"com o chamado, {calls} por dia por conta, {len(elig)} contas com laço {a.laco_min}+ e nível {a.nivel_min}+: até +{extra} prêmios por dia "
              f"({(paid / days + extra) / max(paid / days, 1e-9):.1f}x o de hoje, se todos chamarem todo dia)")


def previa(a: argparse.Namespace) -> None:
    """A prévia que o jogo mostra (`petcall.preview`, a mesma conta do time e da rodada), de uma conta, com o chefão do evento de
    agora. Só lê: o banco abre com `mode=ro`. Os bichinhos e as contas aparecem pelo número."""
    from cardline import petcall
    con = connect(a.banco)
    try:
        pv = petcall.preview(con, a.conta, time.time())
    except LookupError as e:
        sys.exit(str(e))
    boss = pv["boss"]
    print(f"o chefão: {boss['label'] + ' ' + boss['where'] + ', ' + str(boss['hp_pct']) + '% da vida, ' + str(boss['time_left_min']) + ' min' if boss else 'nenhum no ar'}")
    print(f"o berrante: tem {pv['cost']['have']}; hoje custa {pv['cost']['price_today']}; pode chamar: {pv['can_call']} {pv['why_not']}")
    for f in pv["friends"]:
        help_ = f"{f['help']['verdict']} ({f['help']['pct_of_remaining']}%)" if f.get("help") else "-"
        print(f"  bichinho {f['pet']:>4} conta {f['user']:>3} nível {f['level']:>4} laço {f['bond']['level']} {'VEM  ' if f['comes'] else 'pode ' if f['can'] else 'não  '}"
              f" ajuda: {help_:<22} {f['why_not'] or f['doing']}")
    t = pv["team"]
    if t:
        print(f"o time: sem eles {t['without']['pct_of_remaining']}% da vida que sobra{' (cai)' if t['without']['falls'] else ''}; com os marcados "
              f"{t['with']['pct_of_remaining']}%{' (cai em ' + str(t['with']['minutes_to_fall']) + ' min)' if t['with']['falls'] else ''}; veredito: {t['verdict']}")


def preco(a: argparse.Namespace) -> None:
    """O Berrante (`petshop.BERRANTE_PRICES`): as moedas de cada conta, o que entra por dia (a tabela `pet_flow`), quantos dias
    de renda custa o primeiro e o segundo do dia, e o ralo no pior dia (todas as contas com laço comprando os dois) contra
    o que já sai de moedas por dia. As contas aparecem pelo número."""
    con = connect(a.banco)
    first, second = petshop.BERRANTE_PRICES
    since = (date.today() - timedelta(days=a.dias)).isoformat()
    coins: dict[int, int] = defaultdict(int)
    for r in con.execute(f"SELECT user_id, state FROM pets WHERE {pet.LIVE}"):
        coins[r["user_id"]] += int(json.loads(r["state"]).get("coins") or 0)
    for r in con.execute("SELECT user_id, coins FROM pet_purse"):
        coins[r["user_id"]] += r["coins"]
    gain = {r[0]: r[1] / a.dias for r in con.execute("SELECT user_id, SUM(gain) FROM pet_flow WHERE res = 'moedas' AND day >= ? GROUP BY user_id", (since,))}
    spend = (con.execute("SELECT SUM(spend) FROM pet_flow WHERE res = 'moedas' AND src != 'berrante' AND day >= ?", (since,)).fetchone()[0] or 0) / a.dias
    print(f"o berrante: {first} moedas o primeiro do dia e {second} o segundo (dois por dia por conta); renda dos últimos {a.dias} dias\n")
    print(f"{'conta':>6} {'moedas hoje':>12} {'entra por dia':>14} {'1o: dias de renda':>18} {'2o: dias de renda':>18}")
    for uid in sorted(coins, key=lambda u: -coins[u]):
        per = gain.get(uid, 0.0)
        d = lambda price: ("não compra" if coins[uid] < price else f"{price / per:.1f}") if per else "sem renda"  # noqa: E731
        print(f"{uid:>6} {coins[uid]:>12,} {per:>14,.0f} {d(first):>18} {d(second):>18}".replace(",", "."))
    live = sum(1 for u in coins if gain.get(u))  # só as contas que jogam (com renda no período)
    worst = live * (first + second)
    print(f"\nno pior dia ({live} contas que jogam comprando os dois) saem {worst:,} moedas contra {spend:,.0f} que saem por dia hoje: "
          f"{worst / max(spend, 1):.0%} a mais".replace(",", "."))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=("uso", "luta", "premio", "preco", "previa"))
    ap.add_argument("--banco", default="data/cardline.db")
    ap.add_argument("--dias", type=int, default=2, help="os dias de registro do fluxo que contam na renda e no ralo")
    ap.add_argument("--lugar", default="bosque")
    ap.add_argument("--conta", type=int, default=1, help="a conta da prévia do chamado")
    ap.add_argument("--nivel-min", type=int, default=10)
    ap.add_argument("--laco-min", type=int, default=1, help="o laço mínimo do amigo que vem (1 Conhecidos, 2 Parceiros, 3 Inseparáveis)")
    ap.add_argument("--moradores", action="store_true", help="no lugar dos amigos do laço, os moradores do rancho da própria conta")
    ap.add_argument("--max-amigos", type=int, default=petdefense.HELPERS)
    a = ap.parse_args()
    {"uso": uso, "luta": luta, "premio": premio, "preco": preco, "previa": previa}[a.cmd](a)


if __name__ == "__main__":
    main()
