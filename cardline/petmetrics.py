"""As métricas do bichinho para calibrar depois (25/11/2026, o dono: "métrica dos chefões, quanto dano estão recebendo,
quanto tempo ficando vivo, quanto dano estão dando, quais os alvos das skills; da feira, itens comprados e vendidos,
feirante evoluído; da rede neural, onde ela mais está sendo usada na prática"). Só mede, não muda regra. A leitura é o
`scripts/bichinho_metricas.py`; a arena tem a dela (`scripts/bichinho_arena_dia.py`).

- **`pet_fights`**: uma linha por luta de chefão. Na defesa, o chefão do lugar (de dez em dez níveis) cada vez que a
  rodada é simulada de verdade (a falha guardada não simula de novo). No chefão de evento, no chamado e na Rainha, a
  rodada do time contra a fase (`evento`, `chamado`, `rainha`), que também só simula quando o time ou a fase muda; e,
  quando ele cai ou vai embora, o resumo da vida dele (`*_fim`: quanto durou, quantos bateram, a parte de cada um).
  O `data` (JSON) tem o dano recebido por tipo de golpe e por elemento de quem bateu, o dano dado em cada posto, os
  usos de cada habilidade com os alvos (pelo posto: 0 é o do dono) e o time (o elemento, o tanque e a força de cada posto).
- **`pet_stats`**: contadores por dia, conta, área e chave, com uma soma (`v`). A feira (`feira`: comprado, vendido, o
  ferreiro, a encomenda e a aposta pela raridade, o nível de cada barraca) e a rede (`rede`: quantas vezes rodou em cada
  uso, o tempo de processador, o que decidiu, o humor que mandou na defesa e o que cada aprendizado mudou).

A rede roda fora de onde há banco (`pet._brain` não recebe a conexão): o que ela faz fica na memória (`note`) e entra no
banco no próximo `flush` (cada `pet._save` e a varredura). Os scripts que só leem o banco nunca chamam o `flush`.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from collections import Counter, defaultdict
from datetime import datetime

KEEP_DAYS = 90  # quantos dias as lutas ficam (os contadores do dia são pequenos e ficam)
SKILL_POSTS = 4  # os postos da defesa (petdefense.SLOTS)

_pending: dict[tuple[int, str, str], list[float]] = defaultdict(lambda: [0, 0.0])
_lock = threading.Lock()


def _day(at: float | None = None) -> str:
    return (datetime.fromtimestamp(at) if at is not None else datetime.now()).date().isoformat()


def count(con: sqlite3.Connection, user_id: int, area: str, key: str, n: int = 1, v: float = 0.0, at: float | None = None) -> None:
    """Soma `n` (e `v`) no contador `area`/`key` da conta, no dia de `at` (hoje, sem ele)."""
    con.execute("INSERT INTO pet_stats(day, user_id, area, key, n, v) VALUES (?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(day, user_id, area, key) DO UPDATE SET n = n + excluded.n, v = v + excluded.v",
                (_day(at), user_id, area, key, n, float(v)))


def note(user_id: int, area: str, key: str, n: int = 1, v: float = 0.0) -> None:
    """O mesmo que `count`, guardado na memória até o próximo `flush` (para quem não tem a conexão à mão: a rede)."""
    with _lock:
        cell = _pending[(user_id, area, key)]
        cell[0] += n
        cell[1] += v


def flush(con: sqlite3.Connection) -> None:
    """Grava o que ficou na memória (no dia de hoje). Quem chama cuida da transação."""
    with _lock:
        if not _pending:
            return
        rows = [(uid, area, key, int(n), v) for (uid, area, key), (n, v) in _pending.items()]
        _pending.clear()
    users = {r[0] for r in con.execute("SELECT id FROM users")}
    for uid, area, key, n, v in rows:
        if uid in users:
            count(con, uid, area, key, n, v)


def drop_pending() -> None:
    """Esquece o que está na memória (os testes)."""
    with _lock:
        _pending.clear()


# --- a rede ---------------------------------------------------------------------------------------

def brain(user_id: int, where: str, secs: float, winner: str | bool | None = None) -> None:
    """Uma rodada da rede: em que uso (`where`), quanto tempo de execução e, quando decide algo, o que venceu."""
    note(user_id, "rede", f"roda:{where}", 1, secs * 1000)
    if winner is not False:
        note(user_id, "rede", f"decide:{where}:{winner or 'nenhum'}")


def learned(user_id: int, where: str, before: dict[str, float], after: dict[str, float], reward: float) -> None:
    """Um aprendizado (o elogio, a bronca, a vitória, a derrota): quantos, de que lado, e o quanto as ligações mudaram."""
    keys = set(before) | set(after)
    moved = sum(abs(after.get(k, 0.0) - before.get(k, 0.0)) for k in keys)
    note(user_id, "rede", f"aprende:{where}:{'+' if reward > 0 else '-'}", 1, moved)


# --- as lutas de chefão ---------------------------------------------------------------------------

def fight(con: sqlite3.Connection, ctx: str, place: str, boss: str, level: int, user_id: int | None, pet_id: int | None,
          won: bool | None, secs: float | None, hp: float | None, data: dict, at: float, ref: str | None = None) -> None:
    """Uma luta de chefão. Com `ref`, entra uma vez só (o resumo do chefão de evento que acabou)."""
    con.execute("INSERT OR IGNORE INTO pet_fights(at, day, ctx, place, boss, level, user_id, pet_id, won, secs, hp, ref, data)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (at, _day(at), ctx, place, boss, level, user_id, pet_id, None if won is None else int(won),
                 None if secs is None else round(secs, 1), None if hp is None else round(hp, 1), ref, json.dumps(data, separators=(",", ":"))))


def team_of(fighters: list[dict]) -> list[dict]:
    """O time de cada posto, para ler os alvos: o elemento, se provoca (o tanque), a força por segundo e a vida."""
    return [{"el": f["element"], "taunt": bool(f.get("taunt")), "awake": bool(f["awake"]),
             "dps": round(f["dmg"] * f["rate"], 1), "hp": round(f.get("hp", 0.0), 1)} for f in fighters]


class BossTally:
    """O que um chefão viveu numa rodada de `petdefense.simulate`: o dano recebido (por tipo e por elemento de quem bateu),
    a cura, o dano dado em cada posto, as vidas da casa, as habilidades com os alvos e o tempo de cada efeito nos postos."""

    HIT = {0: "golpe", 1: "critico", 2: "poder", 5: "combo", 6: "salto", 9: "espinhos", 10: "bloqueado"}

    def __init__(self, kind: str, element: str | None, hp: float, t0: float) -> None:
        self.kind, self.element, self.hp, self.t0 = kind, element, hp, t0
        self.taken: Counter = Counter()  # por tipo
        self.by_el: Counter = Counter()  # pelo elemento de quem bateu
        self.by_post: Counter = Counter()  # pelo posto de quem bateu
        self.blocked = 0
        self.healed = 0.0
        self.dealt: Counter = Counter()  # no posto (a mordida, o espelho, o golpe da Rainha)
        self.lives = 0  # da casa (o caminho) ou do cristal (o Forte)
        self.skills: Counter = Counter()
        self.targets: dict[str, Counter] = defaultdict(Counter)  # habilidade → posto → vezes
        self.cc: dict[str, Counter] = defaultdict(Counter)  # atordoado, cego, lento → posto → segundos
        self.end: float | None = None
        self.fate: str | None = None

    def hurt(self, dmg: float, kind: int, post: int, element: str | None) -> None:
        if kind == 10:
            self.blocked += 1
            return
        self.taken[self.HIT.get(kind, str(kind))] += dmg
        if 0 <= post:
            self.by_post[post] += dmg
            self.by_el[element or "neutro"] += dmg

    def dot(self, dmg: float, what: str) -> None:
        self.taken[what] += dmg

    def skill(self, name: str, hit: list[int]) -> None:
        self.skills[name] += 1
        for i in hit:
            self.targets[name][i] += 1
        if not hit:
            self.targets[name][-1] += 1  # sem alvo no time (o salto, o sumiço, a cura dos monstrinhos)

    def held(self, kind: str, post: int, secs: float) -> None:
        self.cc[kind][post] += secs

    def summary(self, t: float) -> dict:
        r = lambda c: {str(k): round(v, 1) for k, v in sorted(c.items(), key=lambda kv: str(kv[0]))}  # noqa: E731
        return {"kind": self.kind, "element": self.element, "hp": round(min(self.hp, 1e18), 1), "alive": round((self.end if self.end is not None else t) - self.t0, 1),
                "fate": self.fate or "vivo", "taken": r(self.taken), "taken_total": round(sum(self.taken.values()), 1), "by_el": r(self.by_el),
                "by_post": r(self.by_post), "blocked": self.blocked, "healed": round(self.healed, 1), "dealt": r(self.dealt),
                "dealt_total": round(sum(self.dealt.values()), 1), "lives": self.lives, "skills": dict(self.skills),
                "targets": {s: r(c) for s, c in self.targets.items()}, "cc": {k: r(c) for k, c in self.cc.items()}}


def summarize_bosses(con: sqlite3.Connection, now: float) -> int:
    """O resumo de cada chefão de evento (e chamado, e Rainha) que acabou: caiu ou foi embora. Uma vez por chefão. E as
    lutas velhas saem (`KEEP_DAYS`). Devolve quantos resumos entraram."""
    from . import petdefense  # o petdefense importa este módulo
    done = 0
    for b in con.execute("SELECT * FROM pet_bosses WHERE NOT EXISTS (SELECT 1 FROM pet_fights f WHERE f.ref = 'fim:' || pet_bosses.slot)").fetchall():
        start = b["t0"] if b["t0"] is not None else datetime.fromisoformat(b["starts_at"]).timestamp()
        end = b["done"] if b["done"] is not None else (b["t1"] if b["t1"] is not None else datetime.fromisoformat(b["ends_at"]).timestamp())
        if end < now - KEEP_DAYS * 86400 or now < end + (petdefense.BOSS_SETTLE if b["done"] is not None else 0):  # de pé, ou caiu há pouco (o dano de todos ainda entra)
            continue
        hits = con.execute("SELECT user_id, pet_id, dmg, combos FROM pet_boss_hits WHERE slot = ? ORDER BY dmg DESC", (b["slot"],)).fetchall()
        total = sum(h["dmg"] for h in hits) or 0.0
        queen = b["owner"] is not None and b["tier"] == 0
        from . import petreunion
        bro = petreunion.of_slot(b["slot"])  # um irmão da Reunião: o lugar da linha é o da Reunião, o chefão é o irmão
        bro = bro if bro and bro[1] < len(petreunion.ORDER) else None
        ctx = "rainha_fim" if queen else "chamado_fim" if b["owner"] is not None else "reuniao_fim" if bro else "evento_fim"
        key = ("rainha" if queen else petdefense.BOSSES[bro[0]["trio"][bro[1]]]["key"] if bro
               else petdefense.BOSSES.get(b["place"], {}).get("key", b["place"]))
        fight(con, ctx, b["place"], key, b["tier"] or 0, b["owner"], None, b["done"] is not None, end - start, b["hp_max"], {
            "left": round(b["hp"], 1), "left_pct": round(b["hp"] / b["hp_max"], 3) if b["hp_max"] else None, "peak": b["peak"],
            "people": len(hits), "combos": sum(h["combos"] for h in hits), "dmg": round(total, 1),
            "shares": [round(h["dmg"] / total, 3) for h in hits[:12]] if total else [],
            "hp_lost": b["hp_max"] - b["hp"],
            "phase": b["phase_n"]}, end, ref=f"fim:{b['slot']}")
        done += 1
    con.execute("DELETE FROM pet_fights WHERE at < ?", (now - KEEP_DAYS * 86400,))
    return done
