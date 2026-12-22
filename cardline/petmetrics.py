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

- **`pet_flow`** (o fluxo, desde 23/11/2026; tudo desde 09/12/2026): o que cada conta ganha e gasta por dia, pela origem.
  As moedas, o pó, o cristal e os itens vêm de `petgear.flow`; os materiais guardados (a pedra, o néctar, os fragmentos, os
  berrantes) de `petgear.give`/`take`. As comidas, o guaraná, os remédios (`item:<chave>`), a experiência (`xp`) e as
  cápsulas (`capsulas`) vêm do gatilho da conexão (`install`): cada gravação do bichinho anota a diferença, com a origem
  de agora (`source`). A energia gasta entra pelo `energy`.
- **`pet_rounds`**: cada rodada da defesa ao vivo (`round`), com a sala, o nível, o resultado e o que cada bichinho fez.
- **`pet_forge`** (desde 22/12/2026): cada tentativa do refino, com a chance sorteada, o resultado e as pedras (`forge`).
- **`pet_snapshots`**: a foto de cada bichinho vivo uma vez por dia (`snapshot`): a força, os níveis da conta em cada
  lugar, o estoque.
- **O uso** (`pet_stats`, área `uso`): as rotas do bichinho que cada conta chamou no dia (`visit`).
- **O motor único** (`pet_stats`, área `motor`, de 10 a 14/12/2026): a troca dos três motores de antes pelo lutador único,
  com o paralelo que conferia os dois no jogo de verdade (os campos que diferiam, os erros) e o tempo de cada um. Cada
  rodada da defesa, luta de chefão e ciclo da arena leva o `motor` (`petfighter.stage`: "unico" desde 14/12), para separar
  o antes e o depois.

Toda linha nova leva a versão do equilíbrio (`BALANCE`): suba a cada mudança de número ou de regra, para comparar o antes
e o depois (o jeito dos jogos que publicam o equilíbrio por versão). A leitura de tudo é o `scripts/bichinho_painel.py`.

A rede roda fora de onde há banco (`pet._brain` não recebe a conexão): o que ela faz fica na memória (`note`) e entra no
banco no próximo `flush` (cada `pet._save` e a varredura). Os scripts que só leem o banco nunca chamam o `flush`.
"""

from __future__ import annotations

import contextlib
import contextvars
import json
import sqlite3
import threading
from collections import Counter, defaultdict
from datetime import datetime

KEEP_DAYS = 90  # quantos dias as lutas ficam (os contadores do dia são pequenos e ficam)
ROUND_DAYS = 30  # quantos dias as rodadas da defesa ficam (uma por lugar a cada 100 s)
# a versão do equilíbrio: suba a cada mudança de número ou de regra do bichinho (a data e uma letra), para comparar o antes e
# o depois nas métricas. 2026-12-10: o ritmo e o alcance pelo foco e pelas faixas, o mesmo ritmo dos golpes nos três motores,
# a defesa fora da vida e a casca do Golem (no ar desde as 14h28; as rodadas entre 14h28 e esta versão saíram com a anterior).
# 2026-12-11: a Ponta da Lança atravessa (a fresta do crítico na árvore do golpe, no lugar da Mira de longe).
# 2026-12-11b: a Lança de 50% para 58% no grau V (medida nos seis elementos, e não só na maré).
# 2026-12-11c: a Fresta Arcana, o décimo talento do arcano (o poder atravessa a guarda, na arena).
# 2026-12-11d: a garra no ritmo do centro (cada golpe enche o centro ÷ o próprio ritmo; o piso inteiro vira força).
# 2026-12-11e: a vida dos chefões compensa a garra (o evento por chefão, a Rainha, o covil e a Reunião)
# 2026-12-11f: a Reunião às 16h e a Rainha das Doze como fase 2 (as cabeças na ordem da queda, sem fúria; o prêmio repartido)
# 2026-12-12a: a caça exige alguém de pé e limita quantos monstros podem sobrar pela maior Defesa equipada de pé.
# 2026-12-14a: a Rainha só com a oferenda das doze relíquias na Reunião (petreunion.offer); a chamada avulsa saiu
# 2026-12-14b: a cabeça nova da Rainha (presa no momento do filho até a resposta, no máximo 40 min), os doze momentos acabam
# pela resposta em todo contexto, e a vida da Rainha da Reunião pelas três cabeças da noite (não pela sala)
# 2026-12-14c: o boticário 8 vende o terceiro remédio do dia em cada cota, pelo triplo do segundo.
# 2026-12-14d: a defesa luta como a arena (o pacote 2a do motor único: os talentos sem teto e com a potência da arena, o
# ritmo, o crítico e o alcance); o item segue inteiro na defesa (a decisão A do dono)
# 2026-12-14e: o pacote 1 do motor único: o bichinho contra o chefão segue a regra da arena (o crítico pelas faixas e o que
# atravessa, a guarda sem teto, o segundo elemento na roda, o acerto, a sorte no dano e o poder no lugar do golpe), a carapaça do
# Escorpião (1.400 e 0,72) e a vida que compensa em todo lugar (`EVENT_HP_K`, `HP_UNIT`, `QUEEN_HEAD_MIN`, `LAIR_DPS`)
# 2026-12-14f: o covil pelo grau (o pacote 3 do motor único): o bichinho entra de verdade, na escala do muro (o perfil
# "covil"), e o chefão cresce com o grau (a carapaça, o golpe e a vida; `LAIR_SCALE`, `LAIR_MID`, `LAIR_DPS`)
# 2026-12-20a: o item sorteado da Noite da Arena sai de um conjunto sorteado entre os que existem, pela semente
# (`petgear.set_of`); antes saía sem conjunto. Vale para os que já caíram
# 2026-12-20b: a pedra contra a volta ("Não voltar") abre no +10, não mais no +16 (`petgear.REGRESS_FROM`), pelo mesmo
# preço: tantas pedras quanto o + de destino
# 2026-12-21a: o covil paga mais por subir que por repetir (`petlair.NEW_PART` 25% do prêmio inteiro, era 20%;
# `REPEAT_PART` 12,5% no grau já vencido, era o inteiro), o bônus da semana soma no grau novo com a base `WEEK_BASE`
# (0,25 da chance cheia no novo, 0,2 no já vencido), e quem chama leva metade fixa e metade pela parte do dano (`SHARE_FIXED`)
# 2026-12-21b: os objetivos sem a pipeline (o primeiro corte do bichinho para o aidlepets): de 28/12 em diante (a semana 53),
# o dia sorteia entre elevar um item, tentar a forja, lutar contra um chefão e comprar na quitanda, no boticário e no
# ferreiro, além dos de antes; a semana, entre elevar itens, os chefões e a Reunião (`petgoals.ITEMS_FROM`)
# 2026-12-21c: o prêmio do chefão de evento paga a defesa que ficou parada: as moedas cheias são as da defesa da conta no
# recorde do lugar pelo tempo em que o chefão segurou o lugar (`petdefense.event_prize`), metade garantida e metade pela
# parte justa do dano (a parte vezes quem bateu); a experiência vai de 60 a 120 pela mesma parte. Antes, 60 + 240 × a parte
# 2026-12-21d: o ganho por nível cai com o nível (`pet.LEVEL_STAGE_GAIN`, `pet.GAIN_LEVELS`): cheio até o 199, a metade do
# 200 ao 399 e um décimo do 400 em diante. Quem já tinha passado do 200 é convertido uma vez (`gain_v`): as forças perdem o
# que a regra nova não daria, para quem já jogou e quem chega depois ficarem iguais no mesmo nível
# 2026-12-21e: a escalação da Reunião dos Filhos (`petreunion.drive`, na varredura e na agenda do servidor): o ativo escalado vai
# sozinho para o lugar dela quando ela começa. Nenhum número muda; a presença na terça pode subir
# 2026-12-21f: a Hora dos Chefes (`pethora`): todo domingo das 21h à meia-noite, os chefões de evento todos juntos, um por
# lugar, e o baú da Hora (as moedas e o pó da Noite pela parte do dano da Hora, a pedra, o ovo da Reunião por queda e o item)
# 2026-12-21g: a v2 dos talentos publicada (`petskills.PUBLISHED`): a árvore nova (fusões, pedras-chave, a trava do grau III,
# as faixas pessoais), as habilidades da build com 10 pontos no galho, a garra que guarda dois poderes (a sobra só no Meteoro)
# e o prêmio dos chefões em grupo pela participação (dano 50%, o que segurou 30%, o que ajudou 20%)
# 2026-12-21h: todo erro quebra a sequência da Fúria, de onde vier (`petreunion.fight`): o golpe que erra na tinta do Kraken e o
# que passa pela Sombra ou pelo Devorador no escuro zeram a contagem como o erro de sempre; a Fúria aberta segue. Nenhum número muda
# 2026-12-19a: a Rede Neural v2 (o PR #1): os traços e as Marcas mudam a decisão em cada lugar, nunca o dano (`petlean`); a luta
# ensina pelo crédito de cada jogada e pelos Instintos (`petmind`); o Juramento Livre põe um pouco de teimosia (`pet.OATH_FREE`)
# 2026-12-19b: a herança da ficha v2: a Saudade de quem veio antes (`petlegacy.SAUDADE`); nenhuma força muda
# 2026-12-20e: sem herança de jeito (o Mestre virou Perto dos seus, que cobre o time na vida dele)
# 2026-12-20f: a rede escolhe e aprende nos chefões (`petreunion.BOSS_MOVES`, `pet.BOSS_LEARN`): a distância e o sair do combo
# 2026-12-21a: a memória de cada chefão (`petreunion.plan_for`, `PLAN_K`, `PLAN_RATE`): o plano da rodada pelo saldo da rodada
# 2026-12-21i: a comida molda o jeito (`petidentity.DIET`, `pet.SPOIL_ADORE`): a do elemento puxa um eixo, o gosto dá o lado,
# e o sono firma; e a Rede Neural v2 (o PR #1) sobre a main com os talentos v2
# 2026-12-22a: quem sai de cena de verdade não apanha (`petreunion.fight`, `gone`): a Ave-trovão na Tempestade, o Escorpião-rei
# enterrado (menos para quem vence a Brasa) e o Devorador no escuro. Ninguém bate nele e a garra não sobe nele; o bichinho bate
# em outro alvo ou espera pronto. Nenhum número muda
# 2026-12-22b: a garantia da forja (`petgear.REFINE_LUCK`): do +10 em diante a chance começa em 80% da de antes e sobe com as
# falhas do item naquele +, até ser certa; a média de pedras, pó e moedas é a de antes. E cada tentativa fica em `pet_forge`
# 2026-12-22c: o presente é só comida e chega a quem está dormindo
BALANCE = "2026-12-22c"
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
    """Uma luta de chefão. Com `ref`, entra uma vez só (o resumo do chefão de evento que acabou). O `data` leva o motor que
    calculou os lutadores (`petfighter.stage`)."""
    from . import petfighter  # o petfighter importa quem importa este módulo
    data = data | {"motor": petfighter.stage()}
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
        queen = b["tier"] == 0  # a chamada, a do painel e a da Reunião (sem dono)
        from . import petreunion
        bro = petreunion.of_slot(b["slot"])  # um irmão da Reunião: o lugar da linha é o da Reunião, o chefão é o irmão
        bro = bro if bro and bro[1] < len(petreunion.ORDER) else None
        from . import pethora
        ctx = ("reuniao_rainha_fim" if queen and b["owner"] is None else "rainha_fim" if queen else "chamado_fim" if b["owner"] is not None
               else "reuniao_fim" if bro else "hora_fim" if pethora.of_slot(b["slot"]) else "evento_fim")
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


# --- a origem de cada mudança e o gatilho do fluxo ----------------------------------------------------

_SOURCE: contextvars.ContextVar[str] = contextvars.ContextVar("pet_flow_source", default="outro")


def src() -> str:
    """A origem de agora (o que o gatilho grava no `pet_flow.src`)."""
    return _SOURCE.get()


@contextlib.contextmanager
def source(name: str):
    """Tudo o que o bichinho ganha ou gasta dentro do bloco conta como vindo de `name` ("defesa", "feira", "tempo")."""
    token = _SOURCE.set(name)
    try:
        yield
    finally:
        _SOURCE.reset(token)


def set_source(name: str) -> None:
    """A origem do resto da requisição (a rota que a página chamou): o servidor põe uma por pedido."""
    _SOURCE.set(name)


# o que o gatilho anota a cada gravação de `pets.state`: a diferença de cada comida e item da sacola, da experiência e das
# cápsulas. As moedas, o pó e o cristal não entram aqui: cada origem já anota o dela (`petgear.flow`), e contar de novo
# dobraria
_FLOW_SQL = """
CREATE TEMP TRIGGER IF NOT EXISTS pet_flow_state AFTER UPDATE OF state ON main.pets
WHEN json_valid(OLD.state) AND json_valid(NEW.state) BEGIN
    INSERT INTO pet_flow(day, user_id, res, src, gain, spend)
        SELECT date('now', 'localtime'), NEW.user_id, 'item:' || key, flow_src(), MAX(d, 0), MAX(-d, 0) FROM (
            SELECT key, COALESCE(json_extract(NEW.state, '$.items."' || key || '"'), 0)
                      - COALESCE(json_extract(OLD.state, '$.items."' || key || '"'), 0) AS d
            FROM (SELECT key FROM json_each(NEW.state, '$.items') UNION SELECT key FROM json_each(OLD.state, '$.items')))
        WHERE d != 0
        ON CONFLICT(day, user_id, res, src) DO UPDATE SET gain = gain + excluded.gain, spend = spend + excluded.spend;
    INSERT INTO pet_flow(day, user_id, res, src, gain, spend)
        SELECT date('now', 'localtime'), NEW.user_id, res, flow_src(), MAX(d, 0), MAX(-d, 0) FROM (
            SELECT 'xp' AS res, CAST(COALESCE(json_extract(NEW.state, '$.xp'), 0) - COALESCE(json_extract(OLD.state, '$.xp'), 0) AS INTEGER) AS d
            UNION ALL
            SELECT 'capsulas', COALESCE(json_extract(NEW.state, '$.capsules'), 0) - COALESCE(json_extract(OLD.state, '$.capsules'), 0))
        WHERE d != 0
        ON CONFLICT(day, user_id, res, src) DO UPDATE SET gain = gain + excluded.gain, spend = spend + excluded.spend;
END;
"""


def install(con: sqlite3.Connection) -> None:
    """Liga o fluxo nesta conexão: a função da origem (`flow_src`, que lê `source`) e o gatilho temporário (cada conexão tem
    o seu, então um banco antigo aberto por uma versão de antes não ganha gatilho nenhum)."""
    con.create_function("flow_src", 0, src)
    con.executescript(_FLOW_SQL)


def energy(user_id: int, where: str, amount: float) -> None:
    """A energia que um cuidado, um treino ou uma luta gastou (a que volta sozinha com o tempo não entra)."""
    if amount > 0:
        note(user_id, "energia", f"gasto:{where}", 1, amount)


def visit(user_id: int, route: str) -> None:
    """Uma rota do bichinho chamada pela conta (a página ou o token): o uso do dia, sem gravar a cada pedido."""
    note(user_id, "uso", route)


# --- as rodadas da defesa ----------------------------------------------------------------------------

def round_row(con: sqlite3.Connection, at: float, place: str, map_: str, level: int | None, passed: bool | None, held: bool,
              secs: float | None, pets: int, users: int, kills: int | None, leaks: int | None, falls: int | None, boss: bool,
              special: str | None, grade: int | None, data: dict) -> None:
    """Uma rodada da defesa de um lugar (a sala de todos). `data` leva cada bichinho e cada conta, e o motor que calculou os
    lutadores (`petfighter.stage`)."""
    from . import petfighter  # o petfighter importa quem importa este módulo
    data = data | {"motor": petfighter.stage()}
    con.execute("INSERT INTO pet_rounds(at, day, place, map, level, passed, held, secs, pets, users, kills, leaks, falls, boss, special, grade, ver, data)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (at, _day(at), place, map_, level, None if passed is None else int(passed), int(held), None if secs is None else round(secs, 1),
                 pets, users, kills, leaks, falls, int(boss), special, grade, BALANCE, json.dumps(data, separators=(",", ":"))))


def prune(con: sqlite3.Connection, now: float) -> None:
    """As rodadas velhas saem (`ROUND_DAYS`); as fotos e os contadores do dia ficam."""
    con.execute("DELETE FROM pet_rounds WHERE at < ?", (now - ROUND_DAYS * 86400,))


def forge(con: sqlite3.Connection, user_id: int, item, info: dict, result: str, stones: int, at: float) -> None:
    """Uma tentativa do refino: o + que se tentou, a chance sorteada, o que deu e o que custou. Fica para sempre: são poucas
    por dia, e a taxa do +14 em diante só se mede juntando meses (`scripts/bichinho_refino.py --real`)."""
    con.execute("INSERT INTO pet_forge(at, user_id, item_id, kind, rarity, goal, fails, chance, result, stones, po, coins, ver)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (at, user_id, item["id"], item["kind"], item["rarity"], info["to"], info["fails"], info["chance"], result, stones,
                 info["po"], info["coins"], BALANCE))


# --- a foto do dia -------------------------------------------------------------------------------------

def snapshot(con: sqlite3.Connection, now: float) -> int:
    """A foto de cada bichinho vivo uma vez por dia: o nível, a fase, o elemento, o jeito de lutar, as forças, o poder do
    equipamento, o nível e o recorde da conta em cada lugar (e se ela está no muro), e o estoque da conta (as moedas, a
    sacola, os materiais). Devolve quantas fotos entraram (zero se o dia já tem)."""
    from . import pet, petdefense, petgear, pettalents  # o pet importa este módulo
    day = _day(now)
    done = 0
    for row in con.execute(f"SELECT * FROM pets WHERE {pet.LIVE}").fetchall():
        if con.execute("SELECT 1 FROM pet_snapshots WHERE day = ? AND pet_id = ?", (day, row["id"])).fetchone():
            continue
        st = pet._open(row, now)
        if st["dead"]:
            continue
        items = petgear.worn(con, row["id"])
        k = petdefense.kit(row, st, items, now, st["place"] if st["place"] in petdefense.OF else "praca")
        defense = {r["place"]: {"level": r["level"], "best": r["best"], "wall": json.loads(r["state"]).get("fail", [None])[0] == r["level"]}
                   for r in con.execute("SELECT * FROM pet_defense WHERE user_id = ?", (row["user_id"],))}
        data = {"level": pet.level_of(st["xp"]), "xp": st["xp"], "stage": pet.stage_of(st["xp"])[0], "element": row["element"],
                "element2": st.get("element2"), "lean": pettalents.lean(st), "place": st["place"], "rarity": st.get("rarity"),
                "stats": k["stats"], "power": round(k["power"], 3), "talents": len(st.get("talents") or []),
                "gear": [{"kind": i["kind"], "rarity": i["rarity"], "level": i["level"], "refine": petgear.refine_of(i)} for i in items or ()],
                "defense": defense, "coins": st.get("coins", 0), "items": st.get("items") or {}, "capsules": st.get("capsules", 0),
                "mats": petgear.mats(con, row["user_id"]), "food": round(st["food"]), "health": round(st["health"]),
                "energy": round(st["energy"]), "joy": round(st["joy"]), "age_days": round((now - st["born"]) / 86400, 1)}
        con.execute("INSERT OR IGNORE INTO pet_snapshots(day, pet_id, user_id, ver, data) VALUES (?, ?, ?, ?, ?)",
                    (day, row["id"], row["user_id"], BALANCE, json.dumps(data, separators=(",", ":"))))
        done += 1
    return done
