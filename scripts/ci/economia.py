"""A régua da economia: uma semana de uma conta de referência no jogo de verdade, o que entra e o que sai de cada recurso.

A conta de referência (o pedido do dono, 19/12/2026: "Merge e economia", com a rotina proposta) roda o laço do jogo num banco
de teste, com as funções do próprio jogo, e lê o fluxo que o jogo anota (`pet_flow`, `petgear.flow`): o mesmo ponteiro do
`scripts/bichinho_fluxo.py`, só que de uma conta que não existe. Nenhum dado de quem joga entra.

A rotina, por semana, de segunda 00h a domingo 24h (no fuso do jogo):

- o bichinho mora na defesa da Praça, parado no muro dele (o primeiro nível que não passa), as 24 h do dia, sempre acordado,
  alimentado e feliz (o cuidado não gasta nada aqui: a comida e o remédio do cuidado ficam de fora);
- às 10h, um chamado do covil do chefão da Praça no grau seguinte ao melhor que ele já venceu, pago com a comida que a defesa
  deu (sem comida, o chamado não sai e a régua conta);
- às 12h, os três objetivos do dia (e, na segunda, os três da semana) completos: o prêmio entra; o custo da ação que o
  objetivo pede (o giro da máquina, o treino) fica de fora;
- a Reunião de terça e o chefão de evento, quando caem na Praça, ele luta como qualquer um que está lá. A Noite da Arena
  pede outras contas na sala: com uma conta só ela não paga, e a régua não a conta.

Uma conta por faixa de nível da régua da arena (`arena_balance.TREE_LEVELS`): o golpe na brasa, pela árvore de talentos,
com os seis itens da faixa vestidos. A semana começa na segunda 07/12/2026, no fuso do jogo (as regras com data já valem).
"""

from __future__ import annotations

import json
import sqlite3
import tempfile
from collections import defaultdict
from pathlib import Path

T0 = 1_796_612_400.0  # segunda, 07/12/2026, 00h no fuso do jogo (UTC-3)
HOUR, DAY = 3600.0, 86400.0
DAYS = 7
PLACE = "praca"
BUILD, ELEMENT = "golpe", "brasa"
WELL = dict(food=90.0, energy=100.0, joy=90.0, spoil=80.0, respect=80.0, health=100.0, sleep_until=0.0)
TOP = 5000
# os recursos que a régua mostra numa linha cada; a comida e os itens de uso (item:...) somam numa linha só
MAIN = ("moedas", "po", "cristal", "pedra", "nectar", "itens", "capsulas", "xp")
LABEL = {"moedas": "moedas", "po": "pó de forja", "cristal": "cristal", "pedra": "pedra", "nectar": "néctar",
         "itens": "itens (equipamento)", "capsulas": "cápsulas", "xp": "experiência", "comida": "comida e consumíveis"}


def _wall(D, place: str, f: dict) -> int:
    passes = lambda lv: D.simulate(place, lv, [f])["passed"]  # noqa: E731
    lo, hi = 0, 1
    while hi <= TOP and passes(hi):
        lo, hi = hi, hi * 2
    if hi > TOP:
        return TOP + 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (mid, hi) if passes(mid) else (lo, mid)
    return hi


def week(AB, level: int, gear: tuple) -> dict:
    """A semana da conta de referência de uma faixa: o fluxo de cada recurso (entrada e saída por origem) e o que aconteceu."""
    from cardline import auth, db, pet, petdefense, petgoals, petlair
    from cardline.config import Settings

    tmp = Path(tempfile.mkdtemp(prefix="regua-economia-"))
    settings = Settings(root=tmp, admin_email="dono@regua.local")
    con = db.connect(settings.db_path)
    user = auth.upsert_user(con, "conta@regua.local", "Conta Regua")
    pid = pet.hatch(con, user.id, None, "Regua", now=T0)
    kit = AB.tree_kit(BUILD, level, element=ELEMENT)
    _row, st, items = AB.make(1, level=level, gear=gear, **kit)

    def state() -> dict:
        return json.loads(con.execute("SELECT state FROM pets WHERE id = ?", (pid,)).fetchone()[0])

    def patch(**changes) -> None:
        with con:
            con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(state() | changes), pid))

    patch(**{k: st[k] for k in ("stats", "xp", "talents", "paths", "learned", "talent_tree") if k in st}, **WELL)
    with con:
        con.execute("UPDATE pets SET element = ? WHERE id = ?", (ELEMENT, pid))
        for it in items:
            con.execute("INSERT INTO pet_gear(user_id, kind, shape, rarity, level, seed, pet_id, found_at, source, refine)"
                        " VALUES (?, ?, 0, ?, ?, ?, ?, ?, 'regua', ?)",
                        (user.id, it["kind"], it["rarity"], it["level"], it["seed"], pid, pet._iso(T0), it.get("refine") or 0))
    pet.act(con, user.id, "ir", PLACE, now=T0)
    row = con.execute("SELECT * FROM pets WHERE id = ?", (pid,)).fetchone()
    wall = _wall(petdefense, PLACE, petdefense.fighter(row, state(), petgear_worn(con, pid), T0, True, PLACE))
    d = petdefense.load(con, user.id, PLACE, T0)
    d.update(level=max(1, wall - 1), best=max(0, wall - 2), since=T0)
    with con:
        petdefense.store(con, d, T0)
    with con:  # o fluxo do começo (o kit do primeiro bichinho, a experiência que a régua deu) não é da semana
        con.execute("DELETE FROM pet_flow WHERE user_id = ?", (user.id,))

    happened = defaultdict(int)
    for h in range(1, DAYS * 24 + 1):
        t = T0 + h * HOUR
        patch(**WELL)
        petdefense.view(con, user, t)
        local = h % 24
        if local == 10:  # o chamado do covil
            tier = petlair._row(con, user.id, petlair.bosses()[PLACE]["key"])["best"] + 1
            try:
                petlair.summon(con, user, PLACE, tier, t)
                happened["covil: chamados"] += 1
            except pet.Limit as e:
                happened["covil: sem chamado (" + ("comida" if "pede" in str(e) else "outro") + ")"] += 1
        if local == 12:  # os objetivos
            row = con.execute("SELECT * FROM pets WHERE id = ?", (pid,)).fetchone()
            s = state()
            day_keys, week_keys = petgoals.picks(user.id, t, petgoals.can_travel(con, user.id))
            for k in day_keys:
                petgoals.tick(con, row, s, k, t, petgoals.DAILY[k][1])
            if h // 24 == 0:
                for k in week_keys:
                    petgoals.tick(con, row, s, k, t, petgoals.WEEKLY[k][1])
            with con:
                con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(s), pid))
    end = petdefense.load(con, user.id, PLACE, T0 + DAYS * DAY)
    flow: dict = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for r in con.execute("SELECT res, src, SUM(gain) AS g, SUM(spend) AS s FROM pet_flow WHERE user_id = ? GROUP BY res, src",
                         (user.id,)):
        res = r["res"] if r["res"] in MAIN else "comida" if r["res"].startswith("item:") else r["res"]
        flow[res][r["src"]][0] += r["g"]
        flow[res][r["src"]][1] += r["s"]
    con.close()
    return {"wall": wall, "best": end["best"], "happened": dict(happened),
            "flow": {res: {src: v for src, v in srcs.items()} for res, srcs in flow.items()}}


def petgear_worn(con: sqlite3.Connection, pid: int) -> list:
    from cardline import petgear
    return petgear.worn(con, pid)


def _has(con: sqlite3.Connection, table: str) -> bool:
    return con.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)).fetchone() is not None


def _fmt(n: float) -> str:
    return f"{n:,.0f}".replace(",", ".") if abs(n) >= 10 else f"{n:.1f}".replace(".", ",")


def rows(level: int, w: dict) -> dict:
    """As linhas da tabela de uma faixa: por recurso, o que entra, sai e sobra por dia (a média) e na semana, e de onde vem."""
    out = {}
    order = [r for r in (*MAIN, "comida") if r in w["flow"]] + sorted(r for r in w["flow"] if r not in (*MAIN, "comida"))
    for res in order:
        srcs = w["flow"][res]
        gain, spend = sum(v[0] for v in srcs.values()), sum(v[1] for v in srcs.values())
        top_in = sorted(((v[0], s) for s, v in srcs.items() if v[0]), reverse=True)[:3]
        top_out = sorted(((v[1], s) for s, v in srcs.items() if v[1]), reverse=True)[:2]
        out[f"nível {level} · {LABEL.get(res, res)}"] = {
            "entra/dia": _fmt(gain / DAYS), "sai/dia": _fmt(spend / DAYS), "sobra/dia": _fmt((gain - spend) / DAYS),
            "entra/semana": _fmt(gain), "sai/semana": _fmt(spend), "sobra/semana": _fmt(gain - spend),
            "de onde vem": ", ".join(f"{s} {round(100 * g / gain)}%" for g, s in top_in) if gain else "—",
            "para onde vai": ", ".join(f"{s} {round(100 * g / spend)}%" for g, s in top_out) if spend else "—",
        }
    seen = "; ".join(f"{k}: {v}" for k, v in sorted(w["happened"].items())) or "—"
    out[f"nível {level} · a semana"] = {"entra/dia": f"muro {w['wall']}", "sai/dia": f"recorde {w['best']}", "sobra/dia": "",
                                        "entra/semana": "", "sai/semana": "", "sobra/semana": "", "de onde vem": seen,
                                        "para onde vai": ""}
    return out
