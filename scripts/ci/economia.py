"""A régua da economia: uma semana de uma conta de referência no jogo de verdade, o que entra e o que sai de cada recurso.

A conta de referência (o pedido do dono, 19/12/2026: "Merge e economia" e "começa os restantes") roda o laço do jogo num
banco de teste, com as funções e as ações do próprio jogo (`pet.act`), e lê o fluxo que o jogo anota (`pet_flow`,
`petgear.flow`): o mesmo ponteiro do `scripts/bichinho_fluxo.py`, só que de uma conta que não existe. Nenhum dado de quem
joga entra.

A rotina, por semana, de segunda 00h a domingo 24h (no fuso do jogo), começando com a bolsa de uma conta nova:

- o bichinho mora na defesa da Praça, a partir do muro dele (o primeiro nível que não passa); ele dorme quando cansa (a
  defesa espera), e ninguém compra energia;
- de hora em hora, se ele andou sozinho para outro lugar, quem joga o traz de volta; acordado, o cuidado de quem joga pelo
  celular: a ração (de graça, nunca acaba) quando a fome passa da
  metade e o carinho quando a alegria cai;
- às 9h, se precisar, a feira: o remédio quando a saúde cai e a comida comum que falta para o chamado do covil;
- às 10h, um chamado do covil do chefão da Praça no grau seguinte ao melhor que ele já venceu; sem comida, a régua conta o
  chamado que não saiu e qual comida faltou (a rara não se compra: cai dos chefões);
- às 12h, os objetivos que a rotina cumpre fazendo: três treinos e um giro na máquina do rancho (o giro custa moedas e falha
  sem elas). O cuidado de cada hora também conta nos objetivos. Luta, pipeline e expedição ficam de fora;
- às 23h, quem joga abre o bichinho: o que espera a vista (o baú da Noite, a liga) chega;
- no sábado, a Noite da Arena: às 19h ele e mais cinco contas de referência do mesmo nível (as três builds) são escalados, e
  a Noite roda inteira, das 20h às 22h, com a varredura do jogo minuto a minuto;
- a Reunião de terça e o chefão de evento, quando caem na Praça, ele luta como qualquer um que está lá.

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
BUILD, ELEMENT, TRAIN = "golpe", "brasa", "forca"
WELL = dict(food=90.0, energy=100.0, joy=90.0, spoil=80.0, respect=80.0, health=100.0, sleep_until=0.0)
TOP = 5000
NIGHT_DAY = 5  # o sábado (a segunda é o dia 0), como `petnoite.DAY`
RIVALS = ("tanque", "arcano", "golpe", "tanque", "arcano")  # as cinco outras contas da sala da Noite
RIVAL_ELEMENT = {"tanque": "rocha", "golpe": "mare", "arcano": "raio"}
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

    happened: dict = defaultdict(int)
    def make_rivals(t: float) -> list:
        """As outras contas da sala da Noite: mesmo nível e itens, as três builds, nascidas na hora (sem a semana de cuidado)."""
        out = []
        for k, build in enumerate(RIVALS):
            other = auth.upsert_user(con, f"rival{k}@regua.local", f"Rival{k} Regua")
            oid = pet.hatch(con, other.id, None, f"Rival{k}", now=t)
            okit = AB.tree_kit(build, level, element=RIVAL_ELEMENT[build])
            _r, ost, oitems = AB.make(10 + k, level=level, gear=gear, **okit)
            cur = json.loads(con.execute("SELECT state FROM pets WHERE id = ?", (oid,)).fetchone()[0])
            with con:
                con.execute("UPDATE pets SET state = ?, element = ? WHERE id = ?",
                            (json.dumps(cur | {k2: ost[k2] for k2 in ("stats", "xp", "talents", "paths", "learned", "talent_tree") if k2 in ost} | WELL),
                             RIVAL_ELEMENT[build], oid))
                for it in oitems:
                    con.execute("INSERT INTO pet_gear(user_id, kind, shape, rarity, level, seed, pet_id, found_at, source, refine)"
                                " VALUES (?, ?, 0, ?, ?, ?, ?, ?, 'regua', ?)",
                                (other.id, it["kind"], it["rarity"], it["level"], it["seed"], oid, pet._iso(t), it.get("refine") or 0))
            out.append((other, oid))
        return out

    def noite(t: float, happened: dict) -> None:
        for who, wid in [(user, pid)] + make_rivals(t):
            cur = json.loads(con.execute("SELECT state FROM pets WHERE id = ?", (wid,)).fetchone()[0])
            with con:
                con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(cur | WELL), wid))
            try:
                pet.act(con, who.id, "escalar", str(wid), now=t)
            except (ValueError, LookupError, pet.Limit) as e:
                happened[f"noite: escalação não deu ({_why(str(e))})"] += 1
        start = t + HOUR
        for m in range(0, 135):  # das 20h às 22h15, minuto a minuto: a ida, os ciclos de 3 minutos e a volta
            pet.sweep(con, now=start + 60 * m)
        happened["noite: lutou"] += 1

    def covil_food(t: float, happened: dict, act) -> None:
        s = state()
        need_med = s.get("health", 100) < 60
        best = petlair._row(con, user.id, petlair.bosses()[PLACE]["key"])["best"]
        c = petlair.path_cost(PLACE, best, best + 1)
        short = max(0, c["n"] - s.get("items", {}).get(c["common"], 0))
        if not (need_med or short) or not act("ir", "feira", t, "ir à feira"):
            return
        if need_med and act("comprar", "remedio", t, "comprar remédio") and act("comer", "remedio", t, "tomar remédio"):
            happened["cuidado: remédio"] += 1
        for _ in range(short):
            if not act("comprar", c["common"], t, "comprar comida do covil"):
                break
            happened["covil: comida comprada"] += 1
        act("ir", PLACE, t, "voltar para a defesa")

    def act(action: str, arg: str | None, t: float, label: str | None = None) -> bool:
        try:
            pet.act(con, user.id, action, arg, now=t)
            return True
        except (ValueError, pet.Limit) as e:
            happened[f"{label or action}: não deu ({_why(str(e))})"] += 1
            return False

    for h in range(1, DAYS * 24 + 1):
        t = T0 + h * HOUR
        petdefense.view(con, user, t)
        s = state()
        local = h % 24
        awake = (s.get("sleep_until") or 0) <= t
        if s.get("place") != PLACE and not (h // 24 == NIGHT_DAY and 20 <= local <= 22):  # ele anda sozinho: quem joga traz de volta
            if act("ir", PLACE, t, "trazer de volta"):
                happened["trazido de volta para a defesa"] += 1
            s = state()
        if awake:  # o cuidado de cada hora: a ração (de graça, nunca acaba) e o carinho, como quem joga pelo celular
            if s.get("food", 100) < 60 and act("comer", "racao", t, "comer"):
                happened["cuidado: comer"] += 1
            if state().get("joy", 100) < 60 and act("carinho", None, t):
                happened["cuidado: carinho"] += 1
        if local == 9:  # a feira: o remédio (se a saúde caiu) e a comida comum que falta para o chamado do covil
            covil_food(t, happened, act)
        if local == 10:  # o chamado do covil, no grau seguinte ao melhor vencido
            tier = petlair._row(con, user.id, petlair.bosses()[PLACE]["key"])["best"] + 1
            try:
                petlair.summon(con, user, PLACE, tier, t)
                happened["covil: chamados"] += 1
            except pet.Limit as e:
                why = _why(str(e))
                if why == "comida":  # qual comida trava: a comum se compra; a rara só cai dos chefões
                    c = petlair.path_cost(PLACE, tier - 1, tier)
                    bag = state().get("items", {})
                    rare_ok = (bag.get(c["rare"], 0) if c["rare"] else max((bag.get(k, 0) for k in pet.RARE_OF.values()), default=0)) >= c["rare_n"]
                    why = "falta a comida comum" if rare_ok else "falta a comida rara"
                happened[f"covil: sem chamado ({why})"] += 1
        if h // 24 == NIGHT_DAY and local == 19:  # a Noite da Arena: todos acordados e escalados uma hora antes
            noite(t, happened)
        if local == 23:  # quem joga abre o bichinho à noite: o que espera a vista (o baú da Noite, a liga) chega
            pet.view(con, user.id, user, now=t)
        if local == 12 and awake:  # os objetivos que a rotina cumpre fazendo: três treinos e um giro na máquina
            for _ in range(3):
                if act("treinar", TRAIN, t):
                    happened["objetivo: treinos"] += 1
            if act("rancho", "girar", t, "girar"):
                happened["objetivo: giros"] += 1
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


def _why(text: str) -> str:
    """O motivo curto de um "não deu" (a frase do jogo, cortada), para a linha da semana."""
    low = text.lower()
    for key, short in (("pede", "comida"), ("moedas", "moedas"), ("energia", "energia"), ("dorm", "dormindo"),
                       ("reserva", "evento no lugar"), ("vem ", "evento no lugar"), ("já está no campo", "chefão no campo")):
        if key in low:
            return short
    return text[:40]
