"""A régua da economia: uma semana de uma conta de referência no jogo de verdade, o que entra e o que sai de cada recurso.

A conta de referência (o pedido do dono, 19/12/2026: "Merge e economia" e "começa os restantes") roda o laço do jogo num
banco de teste, com as funções e as ações do próprio jogo (`pet.act`), e lê o fluxo que o jogo anota (`pet_flow`,
`petgear.flow`): o mesmo ponteiro do `scripts/bichinho_fluxo.py`, só que de uma conta que não existe. Nenhum dado de quem
joga entra.

A conta joga como quem joga de verdade (19/12/2026, o dono: "você entendeu o motivo pelo qual estamos subindo regras e
adicionando na esteira?"): a régua só enxerga a mudança numa fonte que a conta usa. Por isso ela usa as fontes de comida
rara, de remédio e de energia que um jogador desse nível tem: os três moradores do rancho com o ofício e as expedições, e as
barracas da feira no nível mais alto que o bichinho deixa (`petshop.cap`). Fica de fora o que depende da sorte de
longo prazo ou da pessoa: a pipeline (as cartas abertas), os itens do rancho (saem da máquina, e funcionam com ele em casa)
e o lugar de um elemento (ele mora na defesa da Praça).

A rotina, por semana, de segunda 00h a domingo 24h (no fuso do jogo), começando com a bolsa de uma conta nova:

- o bichinho mora na defesa da Praça, a partir do muro dele (o primeiro nível que não passa); ele dorme quando cansa (a
  defesa espera), e ninguém compra energia;
- de hora em hora, se ele andou sozinho para outro lugar, quem joga o traz de volta; acordado, o cuidado de quem joga pelo
  celular: a ração (de graça, nunca acaba) quando a fome passa da
  metade e o carinho quando a alegria cai;
- às 8h, 12h e 18h, as expedições de dia: um morador na Trilha e outro nas Ruínas, quando estão em casa; às 22h, o
  terceiro vai para a Ilha e volta de manhã. O resto do tempo, os três trabalham no ofício (a Pesca, a Horta e a Usina);
- às 9h, se precisar, a feira: o remédio quando a saúde cai (o da sacola primeiro), a comida comum que falta para o
  chamado do covil e, na quitanda, a comida rara que falta (só a primeira do dia de cada elemento, a de preço cheio);
- às 10h, um chamado do covil do chefão da Praça no grau seguinte ao melhor que ele já venceu; sem comida, a régua conta o
  chamado que não saiu e qual comida faltou;
- às 12h, os objetivos que a rotina cumpre fazendo: três treinos e um giro na máquina do rancho (o giro custa moedas e falha
  sem elas). Sem energia para treinar, ele come o açaí ou o guaraná da sacola (que caíram de graça); comprar, não compra. O cuidado de cada hora também conta nos objetivos. Luta, pipeline e expedição ficam de fora;
- de hora em hora, quem joga abre o bichinho: o ofício dos moradores fica pago, quem voltou da expedição entrega e o que
  espera a vista (o baú da liga) chega;
- no sábado, a Noite da Arena: às 19h ele e mais cinco contas de referência do mesmo nível (as três builds) são escalados, e
  a Noite roda inteira, das 20h às 22h, com a varredura do jogo minuto a minuto;
- a Reunião de terça e o chefão de evento, quando caem na Praça, ele luta como qualquer um que está lá.

Uma conta por faixa de nível da régua da arena (`arena_balance.TREE_LEVELS`): o golpe na brasa, pela árvore de talentos,
com os seis itens da faixa vestidos. Os moradores são cópias dele (comuns, uma estrela), na Maré, na Folha e no Raio, no
nível que o rancho deixa (`petranch.RES_GAP` abaixo).

A comida, os remédios e os energéticos o jogo anota no fluxo sem a origem. A régua conta pela sacola: o que ela tinha
antes e depois de cada passo vai para a origem. O que um baú anotou no passo (a defesa, o chefão de evento, o covil, a
Reunião, a trouxa de cada expedição, a liga) vai para a origem do baú; o resto, para o passo (o cuidado, a feira, o treino,
o ofício dos moradores, a Noite). A semana começa na segunda 07/12/2026, no fuso do jogo (as regras com data já valem).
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
RESIDENTS = ("mare", "folha", "raio")  # os três moradores: a Pesca e a Horta (a comida e, às vezes, a rara) e a Usina (moedas)
DAY_TRIPS = (("trilha", 0), ("ruinas", 1))  # as expedições de dia, cada uma com o seu morador; a Ilha vai à noite com o terceiro
TRIP_HOURS, NIGHT_TRIP = (8, 12, 18), 22
SHOPS = ("quitanda", "boticario", "ferreiro", "atelie")
SRC = {"comer": "cuidado", "carinho": "cuidado", "comprar": "feira", "treinar": "treino", "rancho": "máquina do rancho",
       "ir": "andar"}
TRIP_LABEL = {"trilha": "Trilha", "ruinas": "Ruínas", "ilha": "Ilha"}
CHEST = {"defesa": "defesa", "chefao": "chefão de evento", "covil": "covil", "reuniao": "Reunião dos Filhos", "liga": "liga da Arena",
         "ruptura": "Grande Ruptura"}  # a origem de cada ação na régua da sacola
# os recursos que a régua mostra numa linha cada; a comida e os itens de uso (item:...) somam numa linha só
MAIN = ("moedas", "po", "cristal", "pedra", "nectar", "itens", "capsulas", "xp")
BAG = ("rara", "remedio", "energia", "festa", "comum")  # o que a régua conta pela sacola, uma linha cada
LABEL = {"moedas": "moedas", "po": "pó de forja", "cristal": "cristal", "pedra": "pedra", "nectar": "néctar",
         "itens": "itens (equipamento)", "capsulas": "cápsulas", "xp": "experiência", "rara": "comida rara",
         "remedio": "remédios", "energia": "energéticos (guaraná, açaí)", "festa": "bolo e iguaria",
         "comum": "comida comum"}


def bag_kind(key: str) -> str | None:
    """A linha de um item da sacola: a rara, o remédio, o energético, o de festa ou a comum (a ração não conta: nunca acaba)."""
    from cardline import pet
    if key == "racao" or key not in pet.ITEMS:
        return None
    if key in pet.RARE_OF.values():
        return "rara"
    if key in pet.MEDS:
        return "remedio"
    if key in pet.ENERGY_ITEMS:
        return "energia"
    if key in ("bolo", "iguaria"):
        return "festa"
    return "comum"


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
    """A semana da conta de referência de uma faixa: o fluxo de cada recurso (entrada e saída por origem) e o que aconteceu.
    A sorte é fixa (a expedição, o gacha e a Ruptura sorteiam pelo `secrets`): a main e o PR rodam a mesma semana, e o que
    muda na tabela é a regra, não o dado."""
    import random
    import secrets
    saved = {k: getattr(secrets, k) for k in ("randbits", "token_hex", "SystemRandom")}
    rng = random.Random(f"regua-economia:{level}")
    random.seed(f"regua-economia-global:{level}")
    secrets.randbits = rng.getrandbits
    secrets.token_hex = lambda n=16: f"{rng.getrandbits(8 * n):0{2 * n}x}"
    secrets.SystemRandom = lambda: random.Random(rng.getrandbits(64))
    try:
        return _week(AB, level, gear)
    finally:
        for k, v in saved.items():
            setattr(secrets, k, v)


def _week(AB, level: int, gear: tuple) -> dict:
    from cardline import auth, db, pet, petdefense, petlair, petranch, petshop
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
    with con:  # as barracas no nível mais alto que o bichinho deixa subir (o que ele já pagou fica fora da semana)
        for shop in SHOPS:
            con.execute("INSERT INTO pet_mats(user_id, key, n) VALUES (?, ?, ?) ON CONFLICT(user_id, key) DO UPDATE SET n = excluded.n",
                        (user.id, f"loja:{shop}", petshop.cap(level)))
    movers = [_resident(con, pet, user.id, pid, f"Morador{k}", element, T0, k + 1,
                        pet.xp_for(max(1, level - petranch.RES_GAP))) for k, element in enumerate(RESIDENTS)]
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
    ledger: dict = defaultdict(lambda: defaultdict(lambda: [0, 0]))  # a sacola: linha, origem, [entrou, saiu]

    def bag() -> dict:
        return dict(state().get("items", {}))

    def chests() -> dict:
        """O que cada baú anotou de comida até agora, pela origem (o jogo guarda o que cada fonte rendeu no baú dela)."""
        out: dict = defaultdict(lambda: defaultdict(int))
        for r in con.execute("SELECT kind, place, data FROM pet_chests WHERE user_id = ?", (user.id,)):
            label = f"expedição: {TRIP_LABEL.get(r['place'], r['place'])}" if r["kind"] == "trouxa" else CHEST.get(r["kind"], r["kind"])
            for key, n in (json.loads(r["data"]).get("items") or {}).items():
                out[label][key] += n
        return out

    def counted(src: str, step):
        """Roda um passo e anota na régua da sacola o que entrou e saiu nele: o que um baú anotou vai para a origem do baú
        (a defesa, o chefão, o covil, a Reunião, cada expedição, a liga), e o resto vai para `src` (o cuidado, a feira,
        o treino, o ofício dos moradores, a Noite)."""
        before, boxes = bag(), chests()
        try:
            return step()
        finally:
            after = bag()
            diff = {k: after.get(k, 0) - before.get(k, 0) for k in {*before, *after}}
            for label, got in chests().items():
                for key, n in got.items():
                    d = n - boxes.get(label, {}).get(key, 0)
                    if d > 0 and bag_kind(key):
                        ledger[bag_kind(key)][label][0] += d
                        diff[key] = diff.get(key, 0) - d
            for key, d in diff.items():
                if bag_kind(key) and d:
                    ledger[bag_kind(key)][src][0 if d > 0 else 1] += abs(d)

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
        if s.get("health", 100) < 60 and s.get("items", {}).get("remedio") and act("comer", "remedio", t, "tomar remédio"):
            happened["cuidado: remédio da sacola"] += 1
            s = state()
        need_med = s.get("health", 100) < 60
        best = petlair._row(con, user.id, petlair.bosses()[PLACE]["key"])["best"]
        c = petlair.path_cost(PLACE, best, best + 1)
        bag_now = s.get("items", {})
        short = max(0, c["n"] - bag_now.get(c["common"], 0))
        have_rare = bag_now.get(c["rare"], 0) if c["rare"] else sum(bag_now.get(k, 0) for k in pet.RARE_OF.values())
        rare_short = max(0, c["rare_n"] - have_rare)  # a Gosmatriz come qualquer rara (`petlair._pay`)
        bought: set = set()
        if not (need_med or short or rare_short) or not act("ir", "feira", t, "ir à feira"):
            return
        if need_med and act("comprar", "remedio", t, "comprar remédio") and act("comer", "remedio", t, "tomar remédio"):
            happened["cuidado: remédio comprado"] += 1
        for _ in range(short):
            if not act("comprar", c["common"], t, "comprar comida do covil"):
                break
            happened["covil: comida comum comprada"] += 1
        for _ in range(rare_short):  # na quitanda, a primeira de cada elemento (a de preço cheio), a que ele tem menos antes
            have = bag()
            key = next((k for k in sorted(pet.RARE_OF.values(), key=lambda k: (have.get(k, 0), k)) if k not in bought), None)
            if key is None or not act("comprar", key, t, "comprar comida rara"):
                break
            bought.add(key)
            happened["covil: comida rara comprada"] += 1
        act("ir", PLACE, t, "voltar para a defesa")

    def act(action: str, arg: str | None, t: float, label: str | None = None, src: str | None = None) -> bool:
        try:
            counted(src or SRC.get(action, action), lambda: pet.act(con, user.id, action, arg, now=t))
            return True
        except (ValueError, LookupError, pet.Limit) as e:
            happened[f"{label or action}: não deu ({_why(str(e))})"] += 1
            return False

    def look(t: float) -> None:
        """Quem joga abre o bichinho (de hora em hora, pelo celular): o ofício dos moradores fica pago (a comida que eles
        fazem e a que comem da sacola), quem voltou da expedição entrega e os prêmios que esperam a vista chegam."""
        counted("ofício do rancho", lambda: pet.view(con, user.id, user, now=t))

    def trips(night: bool, t: float) -> None:
        """As expedições: quem está em casa sai (a Trilha e as Ruínas de dia, a Ilha à noite)."""
        for dest, k in ((("ilha", 2),) if night else DAY_TRIPS):
            if act("expedicao", f"{dest}:{movers[k]}", t, f"expedição {dest}", "expedição: saída"):
                happened[f"expedição: {dest}"] += 1

    for h in range(1, DAYS * 24 + 1):
        t = T0 + h * HOUR
        look(t)
        counted("defesa", lambda t=t: petdefense.view(con, user, t))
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
                counted("covil", lambda t=t, tier=tier: petlair.summon(con, user, PLACE, tier, t))
                happened["covil: chamados"] += 1
            except pet.Limit as e:
                why = _why(str(e))
                if why == "comida":  # qual comida trava: a comum se compra; a rara só cai dos chefões
                    c = petlair.path_cost(PLACE, tier - 1, tier)
                    bag = state().get("items", {})
                    rare_ok = (bag.get(c["rare"], 0) if c["rare"] else sum(bag.get(k, 0) for k in pet.RARE_OF.values())) >= c["rare_n"]
                    why = "falta a comida comum" if rare_ok else "falta a comida rara"
                happened[f"covil: sem chamado ({why})"] += 1
        if h // 24 == NIGHT_DAY and local == 19:  # a Noite da Arena: todos acordados e escalados uma hora antes
            counted("Noite da Arena", lambda t=t: noite(t, happened))
        if local in TRIP_HOURS or local == NIGHT_TRIP:  # as expedições dos moradores
            trips(local == NIGHT_TRIP, t)
        if local == 12 and awake:  # os objetivos que a rotina cumpre fazendo: três treinos e um giro na máquina
            if state().get("energy", 100) < 30:  # sem pique para treinar: o energético que caiu de graça (o açaí antes)
                key = next((k for k in ("acai", "guarana") if bag().get(k)), None)
                if key and act("comer", key, t, "energético", "treino"):
                    happened[f"treino: {key} da sacola"] += 1
            for _ in range(3):
                if act("treinar", TRAIN, t):
                    happened["objetivo: treinos"] += 1
            if act("rancho", "girar", t, "girar"):
                happened["objetivo: giros"] += 1
    end = petdefense.load(con, user.id, PLACE, T0 + DAYS * DAY)
    flow: dict = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for r in con.execute("SELECT res, src, SUM(gain) AS g, SUM(spend) AS s FROM pet_flow WHERE user_id = ? GROUP BY res, src",
                         (user.id,)):
        if r["res"].startswith("item:"):  # a comida o jogo anota sem a origem: a régua conta pela sacola (as linhas de BAG)
            continue
        flow[r["res"]][r["src"]][0] += r["g"]
        flow[r["res"]][r["src"]][1] += r["s"]
    for kind, srcs in ledger.items():  # a sacola: a comida rara, os remédios, os energéticos, o bolo e a comida comum
        for src, (g, sp) in srcs.items():
            flow[kind][src][0] += g
            flow[kind][src][1] += sp
    left = bag()
    stock = {kind: sum(n for k, n in left.items() if bag_kind(k) == kind) for kind in BAG}
    con.close()
    return {"wall": wall, "best": end["best"], "happened": dict(happened), "stock": stock,
            "flow": {res: {src: v for src, v in srcs.items()} for res, srcs in flow.items()}}


def _resident(con: sqlite3.Connection, pet, user_id: int, main: int, name: str, element: str, now: float, seed: int, xp: int) -> int:
    """Um morador do rancho: a cópia do bichinho (como o teste faz, sem depender do gacha), no elemento dado, comum e no
    nível que o rancho deixa, posto para morar com a ação do jogo."""
    with con:
        cur = con.execute("INSERT INTO pets(user_id, name, game, run_id, element, seed, born_at, state, updated_at, place, stash)"
                          " SELECT user_id, ?, game, run_id, ?, seed + ?, born_at, state, updated_at, 'rancho', ? FROM pets WHERE id = ?",
                          (name, element, seed, pet._iso(now), main))
        rid = cur.lastrowid
        st = json.loads(con.execute("SELECT state FROM pets WHERE id = ?", (rid,)).fetchone()[0])
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st | {"xp": xp, "items": {}, "rarity": "comum"}), rid))
    pet.act(con, user_id, "morador", f"por:{rid}", now=now)
    return rid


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
    order = [r for r in (*MAIN, *BAG) if r in w["flow"]] + sorted(r for r in w["flow"] if r not in (*MAIN, *BAG))
    for res in order:
        srcs = w["flow"][res]
        gain, spend = sum(v[0] for v in srcs.values()), sum(v[1] for v in srcs.values())
        many = None if res in BAG else 3  # na sacola, todas as origens: é onde a régua mostra cada fonte
        top_in = sorted(((v[0], s) for s, v in srcs.items() if v[0]), reverse=True)[:many]
        top_out = sorted(((v[1], s) for s, v in srcs.items() if v[1]), reverse=True)[:many if many is None else 2]
        out[f"nível {level} · {LABEL.get(res, res)}"] = {
            "entra/dia": _fmt(gain / DAYS), "sai/dia": _fmt(spend / DAYS), "sobra/dia": _fmt((gain - spend) / DAYS),
            "entra/semana": _fmt(gain), "sai/semana": _fmt(spend), "sobra/semana": _fmt(gain - spend),
            "de onde vem": ", ".join(f"{s} {round(100 * g / gain)}%" for g, s in top_in) if gain else "—",
            "para onde vai": ", ".join(f"{s} {round(100 * g / spend)}%" for g, s in top_out) if spend else "—",
        }
    seen = "; ".join(f"{k}: {v}" for k, v in sorted(w["happened"].items())) or "—"
    kept = ", ".join(f"{LABEL[k]} {n}" for k, n in w.get("stock", {}).items() if n)
    seen += f"; na sacola no fim: {kept}" if kept else ""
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
