"""A troca da árvore de talentos para a v2 (o checklist dos talentos v2, M3 a M5 e X3; `docs/bichinho-talentos-v2-rodada6-migracao.md`).

A chave (`petskills`) fica desligada no jogo. Estes testes a ligam e desligam no meio, como seria publicar e voltar atrás: a
árvore converte uma vez ao ligar (os pontos, as escolhas únicas, as variantes, a lembrança, a herança e os itens ficam; os
talentos fundidos vão para o que ficou e os que saem devolvem os pontos), o refazer grátis vem uma vez na vida, e desligar
devolve as pedras sem apagar nada."""

import copy
import json
import random
from collections import Counter

import pytest

from cardline import pet, petarena, petbrain, petdefense, petgear, petlegacy, petpower, petshop, petskills, pettalents
from test_pet import DAY, HOUR, T0, WELL, _no_daily_goals, people, row_of, settings, state_of  # noqa: F401  (os fixtures)

L100 = dict(xp=pet.xp_for(100), level=100)
L400 = dict(xp=pet.xp_for(400), level=400)


@pytest.fixture
def chave():
    """A chave da v2: `liga()` e `desliga()` no meio do teste, e no fim tudo volta como estava (desligada)."""
    talents = copy.deepcopy(petpower.TALENTS)
    brain = {k: copy.copy(getattr(petbrain, k)) for k in ("SENSES", "POPS", "SIZE", "START", "N", "WIRING", "PLASTIC", "LABELS")}
    v2 = dict(petpower.V2)

    def desliga():
        petpower.TALENTS.clear()
        petpower.TALENTS.update(copy.deepcopy(talents))
        for k, v in brain.items():
            setattr(petbrain, k, copy.copy(v))
        petbrain._weights.cache_clear()
        petpower.V2.clear()
        petpower.V2.update(v2)
        petskills.ON = False
        petskills.LIVE.clear()

    class Chave:
        liga = staticmethod(petskills.enable)

    Chave.desliga = staticmethod(desliga)
    yield Chave
    desliga()


def tree(version=5, gates=None, variants=None, heritage=None) -> dict:
    return {"version": version, "migrated": False, "gates": gates or {}, "variants": variants or {}, "heritage": heritage or []}


def arcane_state() -> dict:
    """Um arcano do 100 de antes da v2: o Brilho no V com os quatro nós (ele funde no Canalizar, que está no III com um nó), o
    Alento Arcano no V (sai), a Vastidão no V com a versão concentrada, as escolhas únicas, a lembrança e uma herança do Brilho."""
    st = pet._fresh(dict.fromkeys(pet.STATS, 200), T0, 1) | WELL | L100
    four = {"1": "inteligencia", "2": "inteligencia", "3": "inteligencia", "4": "inteligencia"}
    st["talents"] = ["brilho"] + ["canalizar"] * 3 + ["brilho"] * 4 + ["alento_arcano"] * 5 + ["vastidao"] * 5
    st["talent_tree"] = tree(gates={"brilho": dict(four), "canalizar": {"1": "velocidade"}, "alento_arcano": dict(four),
                                    "vastidao": dict(four)}, variants={"vastidao": "concentrado"}, heritage=["brilho"])
    st["paths"] = {"10": "arcano", "20": "estouro"}
    st["memory"] = {"from": "Avó", "options": ["brilho", "aparo", "firme"]}  # a lembrança é do antecessor, de qualquer galho
    return st


def check(state: dict, level: int) -> list[str]:
    """O que deixa uma árvore inválida para a regra que vale agora (vazio: válida)."""
    bad, tree_ = [], state["talent_tree"]
    ranks = Counter(state["talents"])
    for key, n in ranks.items():
        if not pettalents.offered(key):
            bad.append(f"{key} não existe nesta árvore")
        if n > (1 if key in petskills.STONES else 5):
            bad.append(f"{key} acima do grau máximo")
        gates = tree_["gates"].get(key, {})
        if n >= 3 and "1" not in gates or n >= 4 and "2" not in gates:
            bad.append(f"{key} no grau {n} sem o nó que ele pede")
    for key, gates in tree_["gates"].items():
        for stage in gates:
            if ranks[key] < pettalents.GATES[stage][0] or stage == "4" and "3" not in gates:
                bad.append(f"o nó {stage} de {key} sem o grau que ele pede")
    own = pettalents.lean(state)
    for key, n in ranks.items():
        build = petpower.TALENTS[key].get("build")
        if "trava" in petskills.LIVE and build and build != own and n >= 3 and pettalents.branch_spent(state, build) < petskills.LOCK_NEED:
            bad.append(f"{key} no grau {n} fora do galho sem os pontos da trava")
    if Counter(tree_["heritage"]) - ranks:
        bad.append("herança de um talento que ele não tem")
    if tree_["version"] != pettalents.version():
        bad.append("versão velha")
    return bad


# --- M3: a conversão ---------------------------------------------------------------------------------------------------------

def test_the_conversion_keeps_the_points_merges_the_fused_and_refunds_what_leaves(chave):
    st = arcane_state()
    before = pettalents.spent(st)
    pettalents.migrate(st)  # desligada: nada muda
    assert st == arcane_state()
    chave.liga()
    pettalents.migrate(st)
    ranks, gates = Counter(st["talents"]), st["talent_tree"]["gates"]
    # o Brilho foi para o Canalizar: do III ao V, com os nós do Brilho que o Canalizar não tinha (o 1 dele fica)
    assert ranks["canalizar"] == 5 and "brilho" not in ranks and gates["canalizar"] == {"1": "velocidade", "2": "inteligencia",
                                                                                        "3": "inteligencia", "4": "inteligencia"}
    # o Alento Arcano saiu: os cinco graus e os quatro nós voltam livres; a Vastidão não mudou, com a versão dela
    assert "alento_arcano" not in ranks and "alento_arcano" not in gates
    assert ranks["vastidao"] == 5 and st["talent_tree"]["variants"] == {"vastidao": "concentrado"} and len(gates["vastidao"]) == 4
    # os pontos: o que ficou gasto mais o que voltou é o que ele tinha; nenhum ponto some nem nasce
    refunded = st["talent_tree"]["v2"]["refunded"]
    assert pettalents.spent(st) + refunded == before and refunded == 9 + 3 + 1  # o Alento (9), os graus do Brilho que sobram (3) e o nó 1 dele
    assert pettalents.available(st, 100) == pettalents.earned(100) - pettalents.spent(st)
    # as escolhas únicas, a lembrança e a herança ficam, traduzidas
    assert st["paths"] == {"10": "arcano", "20": "estouro"} and pettalents.completions(st) == 2
    assert st["memory"] == {"from": "Avó", "options": ["canalizar", "firme"]}  # o Aparo saiu da v2
    assert st["talent_tree"]["heritage"] == ["canalizar"]
    assert check(st, 100) == [] and st["talent_tree"]["free_v2"]
    # rodar de novo não muda nada
    again = copy.deepcopy(st)
    pettalents.migrate(again)
    assert again == st


def test_the_merge_respects_the_rank_cap_the_nodes_and_never_lowers_the_one_that_stays(chave):
    chave.liga()
    # a Pele de pedra no II, sem nó, funde na Pele gelada no II sem nó: o III pede o nó 1, então para no II e os dois voltam
    st = pet._fresh(dict.fromkeys(pet.STATS, 50), T0, 2) | L100
    st["talents"], st["talent_tree"] = ["pedra", "pedra", "gelo", "gelo"], tree()
    pettalents.migrate(st)
    assert st["talents"] == ["gelo", "gelo"] and st["talent_tree"]["v2"]["refunded"] == 2
    # o Ritmo de Caça no V (com os quatro nós) num Duplo que já está no V com os quatro: só os pontos voltam
    st = pet._fresh(dict.fromkeys(pet.STATS, 50), T0, 3) | L100
    four = {s: "forca" for s in "1234"}
    st["talents"], st["talent_tree"] = ["duplo"] * 5 + ["ritmo_caca"] * 5, tree(gates={"duplo": dict(four), "ritmo_caca": dict(four)})
    pettalents.migrate(st)
    assert Counter(st["talents"]) == {"duplo": 5} and st["talent_tree"]["v2"]["refunded"] == 9 and check(st, 100) == []
    # sem nada investido, nenhum refazer grátis
    st = pet._fresh(dict.fromkeys(pet.STATS, 50), T0, 4)
    st["talents"], st["talent_tree"] = [], tree()
    pettalents.migrate(st)
    assert st["talent_tree"]["version"] == pettalents.TREE_V2 and not st["talent_tree"].get("free_v2")


def test_the_conversion_applies_the_rank_iii_lock_to_the_trees_that_already_exist(chave):
    """A trava do grau III (o dono aprovou no pacote da árvore) vale para quem já tem a árvore: o golpe com o Vigor V e 9 pontos
    no tanque volta ao Vigor II (os graus III a V e os nós que eles pedem voltam livres); com 20 pontos no tanque, fica."""
    chave.liga()
    four = {s: "forca" for s in "1234"}
    st = pet._fresh(dict.fromkeys(pet.STATS, 50), T0, 5) | L400
    st["talents"] = ["firme"] * 5 + ["letal"] * 5 + ["vigor"] * 5
    st["talent_tree"] = tree(gates={"firme": dict(four), "letal": dict(four), "vigor": {s: "vida" for s in "1234"}})
    before = pettalents.spent(st)
    pettalents.migrate(st)
    assert Counter(st["talents"])["vigor"] == 2 and st["talent_tree"]["gates"]["vigor"] == {"1": "vida"}
    assert st["talent_tree"]["v2"]["locked"] == {"vigor": 3} and st["talent_tree"]["v2"]["refunded"] == 6
    assert pettalents.spent(st) + 6 == before and check(st, 400) == []
    rich = pet._fresh(dict.fromkeys(pet.STATS, 50), T0, 6) | L400
    rich["talents"] = ["firme"] * 5 + ["letal"] * 5 + ["ponta_lanca"] * 5 + ["vigor"] * 5 + ["casca"] * 5 + ["espinhos"] * 2
    rich["talent_tree"] = tree(gates={k: dict(four) for k in ("firme", "letal", "ponta_lanca", "vigor", "casca")} | {"espinhos": {"1": "vida"}})
    pettalents.migrate(rich)
    assert Counter(rich["talents"])["vigor"] == 5 and not rich["talent_tree"]["v2"]["locked"] and check(rich, 400) == []


def test_every_old_tree_converts_to_a_valid_one_and_keeps_its_points(chave):
    """Muitas árvores sorteadas pela regra de antes (os graus em ordem, cada nó quando o grau deixa): a conversão sempre dá
    uma árvore válida, o que ficou gasto mais o que voltou fecha, e rodar de novo não muda nada."""
    rng = random.Random(7)
    states = []
    for n in range(300):
        st = pet._fresh(dict.fromkeys(pet.STATS, 50), T0, n) | L100
        st["talent_tree"] = tree()
        st["talents"] = []
        keys = [k for k, s in petpower.TALENTS.items() if s.get("build") and not s.get("element")]
        for _ in range(rng.randrange(0, 25)):
            key = rng.choice(keys)
            rank = st["talents"].count(key) + 1
            if rank > 5:
                continue
            gates = st["talent_tree"]["gates"].setdefault(key, {})
            for stage in ("1", "2", "3", "4"):
                if stage not in gates and rank - 1 >= pettalents.GATES[stage][0] and rng.random() < .7 and (stage != "4" or "3" in gates):
                    gates[stage] = "forca"
            if pettalents.talent_reason(st, key, rank, 1) is None:
                st["talents"].append(key)
        st["talent_tree"]["gates"] = {k: v for k, v in st["talent_tree"]["gates"].items() if v}
        assert check(st, 100) == [], st["talents"]
        states.append(st)
    chave.liga()
    for st in states:
        before = pettalents.spent(st)
        pettalents.migrate(st)
        assert check(st, 100) == []
        assert pettalents.spent(st) + st["talent_tree"]["v2"]["refunded"] == before
        again = copy.deepcopy(st)
        pettalents.migrate(again)
        assert again == st


def test_the_free_respec_comes_once_and_never_doubles_a_reward(settings, people, chave):
    con, boss, *_ = people
    pid = pet.hatch(con, boss.id, None, "Arcano", now=T0)
    st = state_of(con, pid) | arcane_state()
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), pid))
        petgear.give(con, boss.id, petshop.ESQUECER, 1)
    chave.liga()
    talents = pet.view(con, boss.id, boss, now=T0 + 1)["pet"]["talents"]["tree"]
    assert talents["free_reset"] and talents["available"] == pettalents.earned(100) - pettalents.spent(state_of(con, pid))
    out = pet.act(con, boss.id, "refazer", None, now=T0 + 2)
    st = state_of(con, pid)
    assert "grátis" in out["text"] and petgear.mats(con, boss.id)[petshop.ESQUECER] == 1  # o elixir da conta ficou
    assert st["talents"] == [] and pettalents.available(st, 100) == pettalents.earned(100) and not st["talent_tree"].get("free_v2")
    assert st["memory"]["options"] == ["canalizar", "firme"]  # a lembrança não se gasta no refazer
    # o segundo refazer já é o elixir; desligar e ligar de novo não dá outro grátis
    pet.act(con, boss.id, "talento", "firme:1", now=T0 + 3)
    chave.desliga()
    pet.view(con, boss.id, boss, now=T0 + 4)
    chave.liga()
    assert "free_reset" not in pet.view(con, boss.id, boss, now=T0 + 5)["pet"]["talents"]["tree"]
    out = pet.act(con, boss.id, "refazer", None, now=T0 + 6)
    assert "Elixir do esquecimento" in out["text"] and petgear.mats(con, boss.id).get(petshop.ESQUECER, 0) == 0
    pet.act(con, boss.id, "talento", "firme:1", now=T0 + 7)
    with pytest.raises(ValueError, match="Elixir do esquecimento"):
        pet.act(con, boss.id, "refazer", None, now=T0 + 8)


def test_the_retired_talents_are_not_offered_in_the_new_tree(settings, people, chave):
    con, boss, *_ = people
    pid = pet.hatch(con, boss.id, None, "Novo", now=T0)
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(state_of(con, pid) | L100 | WELL), pid))
    pet.act(con, boss.id, "talento", "brilho:1", now=T0 + 1)  # desligada: o Brilho ainda existe
    chave.liga()
    shown = {t["key"] for b in pet.view(con, boss.id, boss, now=T0 + 2)["pet"]["talents"]["tree"]["branches"] for t in b["talents"]}
    assert shown.isdisjoint(petskills.RETIRED) and "canalizar" in shown
    assert state_of(con, pid)["talents"] == ["canalizar"]  # o grau do Brilho foi para o Canalizar
    with pytest.raises(ValueError, match="talento disponível"):
        pet.act(con, boss.id, "talento", "aparo:1", now=T0 + 3)


def test_the_sweep_converts_the_ranch_residents_nobody_opens(settings, people, chave):
    """O morador do rancho luta na Noite pela ficha guardada: a varredura converte a dele também."""
    con, boss, *_ = people
    pet.hatch(con, boss.id, None, "Ativo", now=T0)
    st = pet._fresh(dict.fromkeys(pet.STATS, 50), T0, 9) | L100
    st["talents"], st["talent_tree"] = ["brilho", "brilho"], tree()
    with con:
        con.execute("INSERT INTO pets(user_id, name, element, seed, born_at, state, updated_at, place, stash) VALUES (?, 'Morador', 'mare', 9, ?, ?, ?, 'rancho', ?)",
                    (boss.id, pet._iso(T0), json.dumps(st), pet._iso(T0), pet._iso(T0)))
        resident = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    chave.liga()
    pet.sweep(con, now=T0 + HOUR)
    assert state_of(con, resident)["talents"] == ["canalizar", "canalizar"]
    assert state_of(con, resident)["talent_tree"]["version"] == pettalents.TREE_V2
    pet.sweep(con, now=T0 + 2 * HOUR)  # de novo: nada muda
    assert state_of(con, resident)["talents"] == ["canalizar", "canalizar"]


# --- X3: desligar não apaga o patrimônio -------------------------------------------------------------------------------------

def test_on_convert_off_and_on_again_nothing_breaks_and_nothing_is_lost(settings, people, chave):
    con, boss, *_ = people
    pid = pet.hatch(con, boss.id, None, "Golpe", now=T0)
    st = state_of(con, pid) | WELL | L400
    st["talents"] = ["firme"] * 5 + ["letal"] * 5 + ["ponta_lanca"] * 5 + ["impeto"] * 5 + ["ritmo_caca"] * 2
    st["talent_tree"] = tree(gates={k: {s: "forca" for s in "1234"} for k in ("firme", "letal", "ponta_lanca", "impeto")},
                             variants={"firme": "impacto"})
    st["paths"] = {"10": "golpe"}
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), pid))
        item = petgear.add(con, boss.id, petgear.make(random.Random(1), 100), "teste", T0)
    pet.act(con, boss.id, "vestir", str(item), now=T0)
    spent0 = pettalents.spent(state_of(con, pid))
    chave.liga()
    pet.view(con, boss.id, boss, now=T0 + 1)
    on = state_of(con, pid)
    assert Counter(on["talents"])["duplo"] == 2 and check(on, 100) == []
    # compra uma pedra (a v2 tem; a página dela é o X1): os 36 pontos no golpe deixam o Atirador
    on["talents"].append("atirador")
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(on), pid))
    spent_on = pettalents.spent(on)
    assert spent_on == spent0 + petskills.STONE_COST
    # desliga: a pedra devolve os 4 pontos, o resto fica (os graus, os nós, a versão do Firme, a escolha única, o item)
    chave.desliga()
    shown = pet.view(con, boss.id, boss, now=T0 + 2)["pet"]
    off = state_of(con, pid)
    assert check(off, 400) == [] and "atirador" not in off["talents"] and pettalents.spent(off) == spent0
    assert Counter(off["talents"]) == Counter(on["talents"]) - Counter(["atirador"])
    assert off["talent_tree"]["variants"] == {"firme": "impacto"} and off["paths"] == {"10": "golpe"}
    assert [i["id"] for i in petgear.worn(con, pid)] == [item] and shown["talents"]["tree"]["available"] == pettalents.earned(400) - spent0
    # luta, compra e refaz como hoje
    row = row_of(con, pid)
    assert petarena.fighter(row, off, petgear.worn(con, pid), T0)["skill"] is None
    assert petdefense.fighter(row, off | {"place": "praca"}, None, T0, True, "praca")["dmg"] > 0
    pet.act(con, boss.id, "talento", "certeiro:1", now=T0 + 3)
    # liga de novo: converte outra vez e nada se perdeu; o refazer grátis que ele não usou continua um só
    chave.liga()
    pet.view(con, boss.id, boss, now=T0 + 4)
    again = state_of(con, pid)
    assert check(again, 400) == [] and again["talent_tree"]["free_v2"] is True and pettalents.spent(again) == spent0 + 1
    assert [i["id"] for i in petgear.worn(con, pid)] == [item]


# --- M4: a lembrança e a fusão com os talentos que saem ----------------------------------------------------------------------

def test_the_memory_and_the_fusion_translate_the_talents_that_left(settings, people, chave):
    con, boss, *_ = people
    old = pet.hatch(con, boss.id, None, "Avó", now=T0)
    st = state_of(con, old) | L100
    st["talents"] = ["firme"] * 2 + ["brilho"] * 5 + ["aparo"] * 3  # o salão fica como está: a leitura traduz
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), old))
    pet.retire(con, boss.id, now=T0 + 1)
    assert petlegacy.memory_of(con, boss.id)["options"] == ["aparo", "brilho", "firme"]  # desligada: como hoje
    chave.liga()
    assert petlegacy.memory_of(con, boss.id)["options"] == ["canalizar", "firme"]  # o Brilho virou o Canalizar; o Aparo saiu
    assert state_of(con, old)["talents"] == st["talents"]  # o salão não muda
    heir = pet.hatch(con, boss.id, None, "Neta", now=T0 + 2)
    assert state_of(con, heir)["memory"]["options"] == ["canalizar", "firme"]
    pet.act(con, boss.id, "lembranca", "canalizar", now=T0 + 3)
    assert state_of(con, heir)["talents"] == ["canalizar"]
    # a fusão: o talento mais forte do pai que saiu vira o que o absorveu
    assert petlegacy._top_talent(state_of(con, old)) == ("canalizar", 5)
    pet.retire(con, boss.id, now=T0 + 4)
    with con:
        petgear.give(con, boss.id, "frag:reigosma", 100)
    child = state_of(con, petlegacy.fuse(con, boss.id, old, heir, "Filho", now=T0 + 5)["pet"])
    assert child["talents"] == ["canalizar", "canalizar"] and child["talent_tree"]["version"] == pettalents.TREE_V2  # um grau de cada pai
    # a pedra não se herda
    gone = state_of(con, heir) | {"talents": ["atirador", "firme"]}
    assert petlegacy._top_talent(gone) == ("firme", 1)


# --- M5: a vida inteira com a v2 ligada --------------------------------------------------------------------------------------

def test_death_retirement_promotion_items_farm_and_legacy_with_the_new_tree(settings, people, chave):
    con, boss, friend, third = people
    chave.liga()
    # a morte: o bichinho da v2 morre, deixa os cristais e o próximo nasce na árvore nova, com a herança e a lembrança
    first = pet.hatch(con, boss.id, None, "Primeiro", now=T0)
    st = state_of(con, first) | L100 | {"talents": ["firme", "firme", "letal"], "rarity": "epico"}
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), first))
        item = petgear.add(con, boss.id, petgear.make(random.Random(2), 100), "teste", T0)
    pet.act(con, boss.id, "vestir", str(item), now=T0)
    pet.view(con, boss.id, boss, now=T0 + 1)
    assert state_of(con, first)["talent_tree"]["version"] == pettalents.TREE_V2
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(state_of(con, first) | {"food": 0.0, "joy": 0.0, "health": 1.0}), first))
    assert pet.view(con, boss.id, boss, now=T0 + 3 * DAY)["pet"] is None
    left = state_of(con, first)["legacy"]
    assert left["crystals"] == petlegacy.leaves(state_of(con, first))["crystals"] > 0 and left["lineage"] == 3
    # os itens voltam ao baú e o próximo veste
    assert item in {i["id"] for i in petgear.items(con, boss.id) if not i["pet_id"]}
    heir = pet.hatch(con, boss.id, None, "Herdeiro", now=T0 + 3 * DAY + 1)
    hs = state_of(con, heir)
    assert hs["talent_tree"]["version"] == pettalents.TREE_V2 and hs["lineage"] == 3 and hs["catchup"] == 70
    assert hs["memory"]["options"] == ["letal", "firme"] and all(v > 6 for v in hs["stats"].values())
    pet.act(con, boss.id, "vestir", str(item), now=T0 + 3 * DAY + 2)
    # o farm: no nível 1, com o item herdado, ele sobe a defesa da praça sozinho desde a primeira hora
    with con:
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(state_of(con, heir) | WELL), heir))
    t = T0 + 3 * DAY + 3
    pet.act(con, boss.id, "ir", "praca", now=t)
    xp, coins = state_of(con, heir)["xp"], state_of(con, heir)["coins"]
    out = petdefense.view(con, boss, t + HOUR)["defense"]
    assert out["best"] >= 3 and state_of(con, heir)["coins"] > coins and state_of(con, heir)["xp"] > xp
    # a promoção: o morador de antes da v2 vira o ativo já convertido, e o ativo vai para a reserva com a árvore dele
    resident = pet._fresh(dict.fromkeys(pet.STATS, 60), T0, 11) | WELL | dict(xp=pet.xp_for(50), level=50)
    resident["talents"], resident["talent_tree"] = ["pedra"] * 2, tree()
    with con:
        con.execute("INSERT INTO pets(user_id, name, element, seed, born_at, state, updated_at, place, stash) VALUES (?, 'Morador', 'rocha', 11, ?, ?, ?, 'rancho', ?)",
                    (boss.id, pet._iso(T0), json.dumps(resident), pet._iso(T0), pet._iso(T0)))
        rid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    pet.act(con, boss.id, "ir", "rancho", now=t + HOUR)
    pet.swap(con, boss.id, rid, now=t + HOUR + 1)
    promoted = state_of(con, rid)
    assert promoted["talents"] == ["gelo", "gelo"] and promoted["talent_tree"]["version"] == pettalents.TREE_V2
    assert pettalents.available(promoted, 50) == pettalents.earned(50) - 2
    # a aposentadoria: deixa o mesmo que deixaria com a chave desligada (os cristais e a linhagem não olham a árvore)
    pet.retire(con, boss.id, now=t + 2 * HOUR)
    gone = state_of(con, rid)
    on = petlegacy.leaves(gone)
    assert gone["legacy"]["crystals"] == on["crystals"] > 0
    chave.desliga()
    assert petlegacy.leaves(gone) == on


def test_the_fusion_map_follows_the_new_tree():
    """Cada talento que sai e funde vai para um que ficou com a fusão dele (`petskills.FUSED`), no mesmo galho (os pontos do
    galho, que destravam a habilidade e as pedras, não mudam), e nenhum que fica tem versão do V a escolher."""
    assert set(pettalents.INTO) <= set(petskills.RETIRED) and set(pettalents.INTO.values()) <= set(petskills.FUSED)
    for old, new in pettalents.INTO.items():
        assert petpower.TALENTS[old]["build"] == petpower.TALENTS[new]["build"] and new not in pettalents.VARIANTS
    assert not set(petskills.RETIRED) & set(petskills.STONES)
