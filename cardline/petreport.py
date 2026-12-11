"""O boletim do diário: uma linha por hora de cada coisa que o tempo joga sozinho (a defesa, a caça, o chefão e a Arena),
com os números do que aconteceu nela (04/12/2026, o dono: "agora com automação jogando lá ela vai pegar feedback de como
foi as coisas [...] se perdeu rodada na defesa, quantas vezes morreu nos mapas que ataca ou nos boss, quantos bichos
passaram nos mapas de defesa, se ficou na arena por x tempo quantos pontos arrecadou e de que forma foi os pontos").

A linha da hora que está correndo se refaz a cada conta: sai e entra de novo, por cima do diário, com os números somados.
Os números vão também como dado (`pet_events.data`), para um programa ler sem interpretar o texto. O boletim nunca leva
a marca do token: é o tempo jogando, não uma ação de alguém."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime

KIND = "report"
LOW = ("from", "lost_from")  # os campos que guardam o menor (o primeiro nível da hora)
HIGH = ("to", "lost_to", "boss_last")  # os que guardam o maior
KEEP = ("what", "label", "place", "map", "hour", "fighter")  # os que ficam como vieram (o último)
LOST_KEEP = 12  # (`dusted`) os itens que viraram pó com o baú cheio guardados pelo nome em cada hora; o resto conta em `scrapped`


def hour_of(at: float) -> float:
    """O começo da hora (local) em que `at` cai: a chave do boletim."""
    return datetime.fromtimestamp(at).replace(minute=0, second=0, microsecond=0).timestamp()


def merge(old: dict, new: dict) -> dict:
    """Soma os números de `new` em `old`: os contadores somam, o primeiro nível fica o menor e o último o maior."""
    out = dict(old)
    for k, v in new.items():
        if v is None:
            continue
        if k in KEEP:
            out[k] = v
        elif isinstance(v, list):  # os itens que viraram pó (`dusted`): os primeiros da hora, pelo nome
            out[k] = (list(out.get(k) or []) + v)[:LOST_KEEP]
        elif k in LOW:
            out[k] = v if out.get(k) is None else min(out[k], v)
        elif k in HIGH:
            out[k] = v if out.get(k) is None else max(out[k], v)
        else:
            out[k] = out.get(k, 0) + v
    return out


class Tally:
    """Os números de uma conta da defesa, juntos na memória e gravados uma vez no fim (`flush`): a volta de 12 horas sem
    ninguém olhar faz centenas de rodadas, e cada uma não pode virar uma escrita."""

    def __init__(self) -> None:
        self.blocks: dict[tuple[str, str, float], list] = {}  # (o que, o lugar, a hora) -> [os números, a última rodada]

    def add(self, what: str, place: str, at: float, **counts) -> None:
        block = self.blocks.setdefault((what, place, hour_of(at)), [{}, at])
        block[0], block[1] = merge(block[0], counts), at

    def flush(self, con: sqlite3.Connection, row: sqlite3.Row) -> None:
        for (what, place, _), (data, at) in sorted(self.blocks.items(), key=lambda kv: kv[1][1]):
            add(con, row, what, place, at, data)
        self.blocks.clear()


def add(con: sqlite3.Connection, row: sqlite3.Row, what: str, place: str, at: float, counts: dict) -> dict:
    """Soma `counts` no boletim da hora de `at` (`what`: defesa, chefao ou arena) e refaz a linha no topo do diário.
    Devolve os números da hora."""
    from . import pet  # o pet importa este módulo
    hour = hour_of(at)
    ref = f"{what}:{place}:{datetime.fromtimestamp(hour).strftime('%Y-%m-%dT%H')}"
    old = con.execute("SELECT data FROM pet_events WHERE pet_id = ? AND kind = ? AND ref = ?", (row["id"], KIND, ref)).fetchone()
    data = merge(json.loads(old["data"]) if old and old["data"] else {}, counts | {"what": what, "place": place, "hour": hour})
    con.execute("DELETE FROM pet_events WHERE pet_id = ? AND kind = ? AND ref = ?", (row["id"], KIND, ref))
    con.execute("INSERT INTO pet_events(pet_id, user_id, at, kind, ref, text, data) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (row["id"], row["user_id"], pet._iso(at), KIND, ref, text(row["name"], data), json.dumps(data, sort_keys=True)))
    return data


# --- o texto --------------------------------------------------------------------------------------

def _n(n: int, one: str, many: str) -> str:
    return f"{_num(n)} {one if n == 1 else many}"


def _num(n: float) -> str:
    return f"{round(n):,}".replace(",", ".")


def _span(a: int | None, b: int | None) -> str:
    if a is None or b is None:
        return ""
    return f"no nível {_num(a)}" if a == b else f"do nível {_num(a)} ao {_num(b)}"


def _and(parts: list[str]) -> str:
    return parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])} e{'' if parts[-1].startswith(',') else ' '}{parts[-1]}"


def _when(hour: float) -> str:
    h = datetime.fromtimestamp(hour).hour
    return f"Das {h}h às {(h + 1) % 24}h"


def text(name: str, d: dict) -> str:
    what = d.get("what")
    if what == "arena":
        return _arena(name, d)
    if what == "chefao":
        return _boss(name, d)
    return _defense(name, d)


def _defense(name: str, d: dict) -> str:
    from .petdefense import OF
    hunt = d.get("map") == "sobrevivencia"
    where = f"na {'caça' if hunt else 'defesa'} {OF.get(d['place'], '')}"
    rounds, won, lost, held = d.get("rounds", 0), d.get("won", 0), d.get("lost", 0), d.get("held", 0)
    won_at, lost_at = _span(d.get("from"), d.get("to")), _span(d.get("lost_from"), d.get("lost_to"))
    # três jeitos de uma rodada passar pela conta (11/12/2026, a sugestão #57): ela passou do nível dela, a sala tentou o
    # nível dela e não passou (o muro, com o motivo), ou a sala lutou em outro nível e o dela ficou (segurou)
    parts = []
    if won:
        parts.append(f"passou {'a rodada' if won == 1 else f'{won} rodadas'} ({won_at})")
    if lost:
        parts.append(f"não passou {lost_at} em {_n(lost, 'rodada', 'rodadas')}" if won or held
                     else f"não passou {lost_at} {'na rodada' if lost == 1 else f'nas {lost} rodadas'}")
    if held:
        parts.append(f"{', em ' + _num(held) if parts else 'em ' + _n(held, 'rodada', 'rodadas')}, a sala lutou em outro nível, sem mexer no seu")
    head = (f"{_n(rounds, 'rodada', 'rodadas')}; " if len(parts) > 1 else "") + _and(parts) if parts else _n(rounds, "rodada", "rodadas")
    out = [f"{_when(d['hour'])} {where}: {head}."]
    tries = d.get("wall_tries", 0)
    if tries:  # o motivo do muro: o time todo caiu (na caça) ou as vidas do Ovo acabaram
        secs, wipes = d.get("wall_secs", 0) / tries, d.get("wall_wipes", 0)
        asleep = d.get("wall_asleep", 0)
        why = ("o time todo caiu" if wipes >= tries else f"o time todo caiu em {wipes}") if wipes else (
            ("no fim, ninguém do time estava acordado na sala (dormiu ou saiu)" if asleep >= tries else f"no fim de {asleep}, ninguém do time estava acordado na sala") if asleep else "as vidas do Primeiro Ovo acabaram")
        out.append(f"{('Na única tentativa' if lost > 1 else 'Na tentativa') if tries == 1 else f'Nas {tries} tentativas'}, {why}, {'aos' if tries == 1 else 'em média aos'} {_num(secs)} s"
                   + (", com o chefão do nível de pé" if d.get("wall_boss") else "") + ".")
    if lost > tries:
        rest = lost - tries
        out.append(f"{'Na outra' if tries and rest == 1 else f'Nas outras {rest}' if tries else 'A sala'}"
                   f"{'' if not tries else ', a sala'} segurou o seu muro sem tentar de novo.")
    monsters, kills, leaks = d.get("monsters", 0), d.get("kills", 0), d.get("leaks", 0)
    if monsters:
        if hunt:
            left = f"; {_n(leaks, 'ficou', 'ficaram')} de pé no fim" if leaks else ", nenhum ficou de pé"
            out.append(f"Abateu {_num(kills)} de {_n(monsters, 'monstrinho', 'monstrinhos')}{left}.")
        elif leaks:
            lives = d.get("lives_lost", 0)
            out.append(f"Dos {_n(monsters, 'monstrinho', 'monstrinhos')}, {_n(leaks, 'passou', 'passaram')} pela defesa"
                       + (f" e {'tirou' if leaks == 1 else 'tiraram'} {_n(lives, 'vida', 'vidas')}" if lives else "") + ".")
        else:
            out.append(f"Nenhum dos {_n(monsters, 'monstrinho', 'monstrinhos')} passou.")
    if hunt or d.get("falls") or d.get("team_falls"):
        falls, team = d.get("falls", 0), d.get("team_falls", 0)
        mine = (f"{name} não caiu nenhuma vez" if not falls else f"{name} caiu" if rounds == 1
                else f"{name} caiu em todas" if falls >= rounds else f"{name} caiu em {falls} das {_n(rounds, 'rodada', 'rodadas')}")
        others = team - falls
        out.append(mine + (f"; os ajudantes, {_n(others, 'vez', 'vezes')}" if others > 0 else "") + ".")
    extra = []
    if d.get("bosses"):
        extra.append(f"venceu {_n(d['bosses'], 'chefão', 'chefões')} da defesa (o último no nível {_num(d.get('boss_last'))})")
    if d.get("combos"):
        extra.append(_n(d["combos"], "combo", "combos"))
    gain = [f"+{_num(d['coins'])} moedas"] if d.get("coins") else []
    if d.get("items"):
        gain.append(_n(d["items"], "item", "itens"))
    if extra:
        out.append(f"{'; '.join(extra)[0].upper()}{'; '.join(extra)[1:]}.")
    if gain:
        out.append(f"Rendeu {' e '.join(gain)}.")
    if d.get("scrapped"):
        from .petgear import lost_text
        lost = d.get("dusted") or []
        out.append(lost_text(lost, more=d["scrapped"] - len(lost)))
    return " ".join(out)


def _boss(name: str, d: dict) -> str:
    from .petdefense import IN
    rounds = d.get("rounds", 0)
    out = [f"{_when(d['hour'])} contra {d.get('label') or 'o chefão'} {IN.get(d['place'], '')}:"
           f" {_n(rounds, 'rodada', 'rodadas')}."]
    falls, team = d.get("falls", 0), d.get("team_falls", 0)
    mine = f"{name} caiu {_n(falls, 'vez', 'vezes')}" if falls else f"{name} não caiu nenhuma vez"
    others = team - falls
    out.append(mine + (f"; o resto do time, {_n(others, 'vez', 'vezes')}" if others > 0 else "") + ".")
    dealt, total = d.get("dealt", 0.0), d.get("team_dealt", 0.0)
    if total > 0:
        out.append(f"Fez {round(100 * dealt / total)}% do dano do time" + (f", com {_n(d['combos'], 'combo', 'combos')}" if d.get("combos") else "") + ".")
    return " ".join(out)


def _arena(name: str, d: dict) -> str:
    who = d.get("fighter") or name
    cycles, pts = d.get("cycles", 0), d.get("points", 0)
    out = [f"{_when(d['hour'])} na Arena: {who} lutou {_n(cycles, 'ciclo', 'ciclos')} e fez {_n(pts, 'ponto', 'pontos')}."]
    from .petarena import POINTS
    parts = [(_n(d.get("abate", 0), "abate", "abates"), d.get("abate", 0) * POINTS["abate"]),
             (_n(d.get("ajuda", 0), "ajuda", "ajudas"), d.get("ajuda", 0) * POINTS["ajuda"]),
             (_n(d.get("time", 0), "abate do time", "abates do time"), d.get("time", 0) * POINTS["time"]),
             (f"último em pé {_n(d.get('ultimo', 0), 'vez', 'vezes')}", d.get("ultimo", 0) * POINTS["ultimo"])]
    shown = [f"{label} ({_n(p, 'ponto', 'pontos')})" for label, p in parts if p]
    if shown:
        out.append(f"De onde vieram: {', '.join(shown)}.")
    downs = d.get("downs", 0)
    out.append(f"Caiu {_n(downs, 'vez', 'vezes')}." if downs else "Não caiu nenhuma vez.")
    return " ".join(out)
