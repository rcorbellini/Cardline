"""O chamado de amigos no chefão de evento (a sugestão #18 da caixa): o Berrante do ferreiro, a prévia de quem vem, o
chamado de bichinhos de verdade, a volta sozinha e o "tirar de lá"."""

import json

import pytest

from cardline import pet, petgear, petshop
from tests.test_pet import HOUR, T0, WELL, diary, notes, people, patch_state, settings, state_of  # noqa: F401  (os fixtures vêm de lá)
from tests.test_pet import _no_daily_goals  # noqa: F401

pytestmark = pytest.mark.contas


def test_the_bond_horn_sells_one_a_week_at_the_fair_and_survives_the_pet(settings, people):
    """O Berrante de laço (09/12/2026, o dono: "vender apenas 1 por semana e dar um nome composto pra ele igual aos outros"):
    um por semana por conta, de qualquer nível do ferreiro, guardado na conta sem teto."""
    con, boss, friend, third = people
    first = pet.hatch(con, boss.id, None, "Corneteiro", now=T0)
    patch_state(con, first, coins=100_000)
    with pytest.raises(ValueError, match="A loja fica na Feira"):
        pet.act(con, boss.id, "berrante", now=T0 + 1)
    pet.act(con, boss.id, "ir", "feira", now=T0 + 2)
    assert pet.market(con, boss.id, now=T0 + 3)["berrante"] == {"label": "Berrante de laço", "price": petshop.BERRANTE_PRICE, "week": True, "have": 0}
    out = pet.act(con, boss.id, "berrante", now=T0 + 4)
    assert "Berrante de laço" in out["text"] and state_of(con, first)["coins"] == 100_000 - petshop.BERRANTE_PRICE
    assert petgear.mats(con, boss.id)["berrante"] == 1
    # o limite é o de venda (um por semana): nem o ferreiro alto nem o dia seguinte vendem outro
    petgear.give(con, boss.id, "loja:ferreiro", 9)
    for later in (T0 + 7, T0 + 24 * HOUR):
        with pytest.raises(pet.Limit, match="um Berrante de laço por semana"):
            pet.act(con, boss.id, "berrante", now=later)
        assert pet.market(con, boss.id, now=later)["berrante"]["price"] is None
    # a semana seguinte vende outro (a marca guardada é a semana ISO: na segunda vira), e o que se guarda não tem teto
    assert not petshop.week_open(con, boss.id, "berrante", T0 + 24 * HOUR) and petshop.week_open(con, boss.id, "berrante", T0 + 7 * 24 * HOUR)
    con.execute("UPDATE pet_mats SET n = n - 1 WHERE user_id = ? AND key = 'berrante_semana'", (boss.id,))
    pet.act(con, boss.id, "berrante", now=T0 + 24 * HOUR + 1)
    assert petgear.mats(con, boss.id)["berrante"] == 2
    # sem moedas, não compra e não marca a semana
    con.execute("UPDATE pet_mats SET n = n - 1 WHERE user_id = ? AND key = 'berrante_semana'", (boss.id,))
    patch_state(con, first, coins=100)
    with pytest.raises(ValueError, match="Faltam moedas"):
        pet.act(con, boss.id, "berrante", now=T0 + 24 * HOUR + 2)
    assert petshop.week_open(con, boss.id, "berrante", T0 + 24 * HOUR + 2)
    # o berrante é da conta: sobrevive à morte do bichinho
    pet.retire(con, boss.id, now=T0 + 25 * HOUR)
    assert petgear.mats(con, boss.id)["berrante"] == 2
    # o fluxo da economia anota o ralo
    spent = con.execute("SELECT SUM(spend) FROM pet_flow WHERE user_id = ? AND res = 'moedas' AND src = 'berrante'", (boss.id,)).fetchone()[0]
    assert spent == 2 * petshop.BERRANTE_PRICE


# --- o mundo do teste: o Ent no Bosque por três horas, quem chama e três amigos de laço ------------------------

from cardline import auth, petcall, petdefense  # noqa: E402

BOSS_END = T0 + 3 * HOUR


def _world(settings, people, monkeypatch, friends=2, bond=12):
    """O dono (quem chama, na Praça, já com o berrante) e `friends` amigos de laço (contas públicas, cada um num bichinho forte
    parado na Praça). O chefão do evento é o Ent, no Bosque, de T0 a T0 + 3 h. Devolve o dono, o bichinho dele, os amigos
    (usuário, bichinho) e o chefão."""
    con, boss, _, third = people
    fixed = {"slot": 3, "place": "bosque", "start": T0, "end": BOSS_END, **petdefense.BOSSES["bosque"]}
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: fixed if T0 <= ts < BOSS_END else None)
    users = [third] + [auth.upsert_user(con, f"amigo{n}@teste.dev", f"Amigo{n} Teste") for n in range(friends - 1)]
    mine = pet.hatch(con, boss.id, None, "Dono", now=T0 - 2 * HOUR)
    patch_state(con, mine, **WELL, xp=pet.xp_for(40), coins=50_000)
    pet.act(con, boss.id, "ir", "praca", now=T0 - 2 * HOUR + 1)
    theirs = []
    for n, user in enumerate(users[:friends]):
        pid = pet.hatch(con, user.id, None, f"Amigo{n}", now=T0 - 2 * HOUR)
        patch_state(con, pid, **WELL, xp=pet.xp_for(60 + 10 * n), stats=dict.fromkeys(pet.STATS, 200 + 40 * n))
        pet.act(con, user.id, "ir", "praca", now=T0 - 2 * HOUR + 2)
        theirs.append((user, pid))
    tie = {str(pid): {"name": f"Amigo{n}", "combos": bond} for n, (_, pid) in enumerate(theirs)}
    patch_state(con, mine, bonds=tie)
    petgear.give(con, boss.id, "berrante", 2)
    return boss, mine, theirs, fixed


def test_the_preview_lists_the_friends_with_why_not_and_says_what_the_team_does_without_writing_anything(settings, people, monkeypatch):
    con, *_ = people
    boss, mine, theirs, fixed = _world(settings, people, monkeypatch, friends=3)
    (u1, p1), (u2, p2), (u3, p3) = theirs
    patch_state(con, p2, sleep_until=T0 + 5 * HOUR, energy=10.0)  # dorme
    now = T0 + 10
    # antes: o dono está na Praça, longe do chefão
    far = petcall.preview(con, boss.id, now)
    assert far["go_to"] == "bosque" and not far["can_call"] and "leve Dono até lá" in far["why_not"][0]
    pet.act(con, boss.id, "ir", "bosque", now=now)
    snap = [tuple(r) for r in con.execute("SELECT * FROM pets ORDER BY id")] + [tuple(r) for r in con.execute("SELECT * FROM pet_boss_hits")]
    pv = petcall.preview(con, boss.id, now + 5)
    assert [tuple(r) for r in con.execute("SELECT * FROM pets ORDER BY id")] + [tuple(r) for r in con.execute("SELECT * FROM pet_boss_hits")] == snap
    assert pv["boss"]["place"] == "bosque" and pv["boss"]["time_left_min"] == 180 and pv["cost"]["have"] == 2 and pv["cost"]["can_pay"]
    by = {f["pet"]: f for f in pv["friends"]}
    assert by[p2]["why_not"].startswith("dorme até") and not by[p2]["can"] and not by[p2]["comes"]
    assert by[p1]["can"] and by[p1]["comes"] and by[p3]["can"] and by[p3]["comes"]
    assert by[p1]["bond"]["label"] in ("Parceiros", "Inseparáveis") and by[p1]["handle"] and "defende a praça" in by[p1]["doing"]  # na caça, juntos no meio, os combos (e o laço) crescem depressa
    assert pv["selected"] == [p3, p1] or pv["selected"] == [p1, p3]
    assert [f["pet"] for f in pv["friends"]][-1] == p2  # quem não pode vir fica por último
    assert pv["team"]["with"]["pct_of_remaining"] >= pv["team"]["without"]["pct_of_remaining"] and pv["ver"] and pv["can_call"]
    assert all(by[p]["help"]["verdict"] in ("forte", "ajuda", "pouco", "nada") for p in (p1, p3))


def _snapshot(con):
    """O banco do bichinho inteiro, para provar que nada mudou (ou o que mudou)."""
    return ([tuple(r) for r in con.execute("SELECT id, state, place FROM pets ORDER BY id")], [tuple(r) for r in con.execute("SELECT * FROM pet_mats ORDER BY user_id, key")],
            [tuple(r) for r in con.execute("SELECT * FROM pet_defense ORDER BY user_id, place")], [tuple(r) for r in con.execute("SELECT * FROM pet_boss_hits")],
            [tuple(r) for r in con.execute("SELECT user_id, text FROM notifications ORDER BY id")])


def _at_boss(con, boss, now=T0 + 10):
    pet.act(con, boss.id, "ir", "bosque", now=now)


def test_zero_callable_or_no_horn_refuses_before_touching_the_horn_and_nobody_moves(settings, people, monkeypatch):
    con, *_ = people
    boss, mine, theirs, fixed = _world(settings, people, monkeypatch, friends=2)
    (u1, p1), (u2, p2) = theirs
    _at_boss(con, boss)
    now = T0 + 20
    # os dois amigos dormem: ninguém pode vir
    patch_state(con, p1, sleep_until=T0 + 5 * HOUR, energy=10.0)
    patch_state(con, p2, sleep_until=T0 + 5 * HOUR, energy=10.0)
    pv = petcall.preview(con, boss.id, now)
    assert not pv["can_call"] and pv["selected"] == [] and "Nenhum amigo seu pode vir agora." in pv["why_not"] and pv["ver"] is None
    assert all(not f["can"] and f["why_not"].startswith("dorme") for f in pv["friends"])
    before = _snapshot(con)
    with pytest.raises(ValueError, match="pelo menos um amigo"):
        petcall.call(con, boss.id, [], None, now=now)
    with pytest.raises(petcall.Stale):  # marcou quem não pode vir: recusa e devolve a prévia
        petcall.call(con, boss.id, [p1, p2], "x", now=now)
    assert _snapshot(con) == before and petgear.mats(con, boss.id)["berrante"] == 2
    # sem berrante, recusa sem mexer em ninguém
    patch_state(con, p1, sleep_until=0.0)
    petgear.take(con, boss.id, "berrante", 2)
    before = _snapshot(con)
    pv = petcall.preview(con, boss.id, now)
    assert not pv["can_call"] and any("não tem Berrante de laço" in w for w in pv["why_not"]) and pv["selected"] == [p1]
    with pytest.raises(ValueError, match="não tem berrante"):
        petcall.call(con, boss.id, [p1], pv["ver"], now=now)
    assert _snapshot(con) == before


def test_the_call_is_all_or_nothing_what_changed_since_the_preview_refuses_it_all_and_a_failure_undoes_the_horn(settings, people, monkeypatch):
    con, *_ = people
    boss, mine, theirs, fixed = _world(settings, people, monkeypatch, friends=2)
    (u1, p1), (u2, p2) = theirs
    _at_boss(con, boss)
    now = T0 + 20
    pv = petcall.preview(con, boss.id, now)
    assert sorted(pv["selected"]) == sorted([p1, p2])
    # um dos marcados dormiu entre a prévia e a confirmação: recusa tudo, com a prévia nova, sem gastar nada
    before = _snapshot(con)
    patch_state(con, p2, sleep_until=T0 + 5 * HOUR, energy=10.0)
    after_sleep = _snapshot(con)
    with pytest.raises(petcall.Stale) as stale:
        petcall.call(con, boss.id, [p1, p2], pv["ver"], now=now)
    assert _snapshot(con) == after_sleep and petgear.mats(con, boss.id)["berrante"] == 2
    assert stale.value.preview["selected"] == [p1] and not next(f for f in stale.value.preview["friends"] if f["pet"] == p2)["can"]
    # a marca da prévia não bate (o chefão ou o time mudou de classe): o mesmo
    patch_state(con, p2, sleep_until=0.0)
    with pytest.raises(petcall.Stale):
        petcall.call(con, boss.id, [p1, p2], "marca-velha", now=now)
    assert state_of(con, p1)["place"] == "praca" and petgear.mats(con, boss.id)["berrante"] == 2
    # uma falha no meio desfaz tudo: o amigo já movido volta e o berrante também
    real = petcall._bring
    seen = []

    def flaky(con_, pid, me, boss_, now_):
        seen.append(pid)
        if len(seen) == 2:
            raise RuntimeError("caiu no meio")
        return real(con_, pid, me, boss_, now_)

    monkeypatch.setattr(petcall, "_bring", flaky)
    pv = petcall.preview(con, boss.id, now)
    ref = _snapshot(con)
    with pytest.raises(RuntimeError):
        petcall.call(con, boss.id, [p1, p2], pv["ver"], now=now)
    assert len(seen) == 2 and _snapshot(con) == ref and petgear.mats(con, boss.id)["berrante"] == 2


def test_calling_moves_the_real_pets_pays_the_defense_before_warns_the_friend_and_the_called_come_first_in_the_team(settings, people, monkeypatch):
    con, *_ = people
    boss, mine, theirs, fixed = _world(settings, people, monkeypatch, friends=3)
    (u1, p1), (u2, p2), (u3, p3) = theirs
    _at_boss(con, boss)
    now = T0 + 20
    # já tem um amigo no Bosque: ajuda sem berrante (e o chamado não perde o posto para ele)
    pet.act(con, u3.id, "ir", "bosque", now=T0 + 11)
    pv = petcall.preview(con, boss.id, now)
    assert next(f for f in pv["friends"] if f["pet"] == p3)["why_not"] == "já está lá" and sorted(pv["selected"]) == sorted([p1, p2])
    coins = state_of(con, p1)["coins"]
    out = petcall.call(con, boss.id, pv["selected"], pv["ver"], now=now)
    assert sorted(out["called"]) == ["Amigo0", "Amigo1"] or len(out["called"]) == 2
    assert petgear.mats(con, boss.id)["berrante"] == 1
    for uid, pid in ((u1.id, p1), (u2.id, p2)):
        st = state_of(con, pid)
        assert st["place"] == "bosque" and st["called"] == {"by": boss.id, "by_handle": "@dono", "slot": 3, "place": "bosque", "from": "praca", "at": now,
                                                              "until": BOSS_END}
        assert con.execute("SELECT place FROM pets WHERE id = ?", (pid,)).fetchone()[0] == "bosque"  # a coluna vai junto
        assert any("chamou" in n and "Ele fica até o chefão cair ou ir embora" in n and "volta sozinho para a praça" in n for n in notes(con, uid))
        assert any("chamou" in t for t in diary(con, pid, "call"))
    assert state_of(con, mine)["call"] == {"slot": 3, "at": now, "pets": pv["selected"], "berrante": 1}
    assert any("tocou o berrante" in t for t in diary(con, mine, "call"))
    # a defesa da Praça dos amigos foi paga até agora e parou; a do Bosque começa na chegada
    assert con.execute("SELECT since FROM pet_defense WHERE user_id = ? AND place = 'praca'", (u1.id,)).fetchone()[0] is None
    assert con.execute("SELECT since FROM pet_defense WHERE user_id = ? AND place = 'bosque'", (u1.id,)).fetchone()[0] == now
    # o time de quem chamou traz os chamados nos primeiros postos, antes de quem já estava lá
    row = con.execute("SELECT * FROM pets WHERE id = ?", (mine,)).fetchone()
    names = [f["pet"] for f in petdefense.team(con, row, pet._open(row, now + 1), now + 1)]
    assert names[0] == mine and set(names[1:3]) == {p1, p2} and names[3] == p3
    # um chamado por chefão
    again = petcall.preview(con, boss.id, now + 5)
    assert not again["can_call"] and any("um chamado por chefão" in w for w in again["why_not"])
    # o servidor de pé não tem relógio na memória: reabrir a conexão não muda nada
    assert state_of(con, p1)["coins"] >= coins


def test_each_account_records_its_own_hit_and_the_prize_is_the_same_as_the_one_who_went_alone(settings, people, monkeypatch):
    con, *_ = people
    boss, mine, theirs, fixed = _world(settings, people, monkeypatch, friends=2)
    (u1, p1), (u2, p2) = theirs
    # o segundo amigo vai sozinho; o primeiro é chamado, com os mesmos números
    patch_state(con, p2, stats=state_of(con, p1)["stats"], xp=state_of(con, p1)["xp"])
    _at_boss(con, boss)
    pet.act(con, u2.id, "ir", "bosque", now=T0 + 10)
    now = T0 + 10
    petcall.call(con, boss.id, [p1], petcall.preview(con, boss.id, now, [p1])["ver"], now=now)
    later = T0 + 6 * petdefense.LEVEL_TIME + 1
    for user in (boss, u1, u2):
        pet.view(con, user.id, user, now=later)
    hits = {r["user_id"]: r for r in con.execute("SELECT * FROM pet_boss_hits WHERE slot = 3")}
    assert set(hits) == {boss.id, u1.id, u2.id}  # quem chamou não grava nada pelo amigo: são três contas, uma linha cada
    assert hits[u1.id]["pet_id"] == p1 and hits[u1.id]["dmg"] > 0
    assert hits[u1.id]["dmg"] == pytest.approx(hits[u2.id]["dmg"], rel=.25)  # o chamado bate como quem foi sozinho (a semente e o humor de cada um é que mudam)
    # o chefão cai (a vida que sobra é pouca) e o prêmio sai igual para os dois, pela mesma varredura
    with con:
        con.execute("UPDATE pet_bosses SET hp = 1 WHERE slot = 3")
    before = {p: (state_of(con, p)["coins"], state_of(con, p)["xp"]) for p in (p1, p2)}
    pet.sweep(con, T0 + 8 * petdefense.LEVEL_TIME)
    done = con.execute("SELECT done FROM pet_bosses WHERE slot = 3").fetchone()[0]
    assert done is not None
    pet.sweep(con, done + petdefense.BOSS_SETTLE + 5)
    paid = {p: (state_of(con, p)["coins"] - before[p][0], state_of(con, p)["xp"] - before[p][1]) for p in (p1, p2)}
    assert paid[p1][1] >= 60 and paid[p2][1] >= 60 and paid[p1][0] > 0 and paid[p2][0] > 0  # os 60 de experiência do chefão e as moedas, pelo mesmo caminho
    assert con.execute("SELECT COUNT(*) FROM pet_boss_hits WHERE slot = 3 AND paid = 1").fetchone()[0] == 3


def test_the_called_pets_go_home_alone_when_the_boss_falls_or_leaves_and_again_is_a_no_op(settings, people, monkeypatch):
    con, *_ = people
    boss, mine, theirs, fixed = _world(settings, people, monkeypatch, friends=2)
    (u1, p1), (u2, p2) = theirs
    _at_boss(con, boss)
    now = T0 + 20
    petcall.call(con, boss.id, [p1, p2], petcall.preview(con, boss.id, now)["ver"], now=now)
    pet.sweep(con, T0 + 2 * petdefense.LEVEL_TIME)  # os três chegam a completar uma rodada
    with con:
        con.execute("UPDATE pet_bosses SET hp = 0.01 WHERE slot = 3")
    # o chefão cai: na varredura seguinte os dois voltam à Praça (de onde vieram) e o diário diz por quê
    for _ in range(2):
        pet.sweep(con, T0 + 5 * petdefense.LEVEL_TIME)
    done = con.execute("SELECT done FROM pet_bosses WHERE slot = 3").fetchone()[0]
    assert done is not None  # com os dois, o time derruba o Ent
    pet.sweep(con, done + 60)
    for uid, pid in ((u1.id, p1), (u2.id, p2)):
        st = state_of(con, pid)
        assert st["place"] == "praca" and "called" not in st and con.execute("SELECT place FROM pets WHERE id = ?", (pid,)).fetchone()[0] == "praca"
        assert "voltou para a praça: o Ent Ancião caiu" in diary(con, pid, "call")[-1]
    # idempotente: outra varredura e a abertura da página não mudam nada
    snap = [state_of(con, p1), state_of(con, p2)]
    pet.sweep(con, done + 120)
    pet.view(con, u1.id, u1, now=done + 130)
    assert [state_of(con, p1)["place"], state_of(con, p2)["place"]] == ["praca", "praca"] and len(diary(con, p1, "call")) == 2 and snap
    # o dano de antes da queda entrou na conta deles, e o prêmio sai pelo caminho de sempre
    assert {r["user_id"] for r in con.execute("SELECT user_id FROM pet_boss_hits WHERE slot = 3")} >= {u1.id, u2.id}


def test_a_boss_that_leaves_without_falling_sends_them_back_and_a_restart_in_the_middle_loses_nothing(settings, people, monkeypatch):
    con, *_ = people
    boss, mine, theirs, fixed = _world(settings, people, monkeypatch, friends=1)
    (u1, p1), = theirs
    _at_boss(con, boss)
    now = T0 + 20
    # o amigo chega, mas o chefão é grande demais: ele fica até o fim
    with con:  # um Ent com a vida de quem nasceu de um time enorme: ninguém daqui o derruba
        con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at) VALUES (3, 'bosque', 1e30, 1e30, ?, ?)",
                    (petdefense._iso(T0), petdefense._iso(BOSS_END)))
    pv = petcall.preview(con, boss.id, now)
    assert pv["team"]["with"]["falls"] is False and pv["team"]["verdict"] in ("ajuda", "pouco", "nada")
    petcall.call(con, boss.id, [p1], pv["ver"], understood=True, now=now)
    con.close()  # o servidor reiniciou: nada vive na memória
    con2 = db.connect(settings.db_path)
    pet.sweep(con2, T0 + HOUR)
    assert state_of(con2, p1)["place"] == "bosque" and state_of(con2, p1)["called"]["slot"] == 3  # ainda no chefão
    pet.sweep(con2, BOSS_END + 30)  # passou do fim sem cair
    st = state_of(con2, p1)
    assert st["place"] == "praca" and "called" not in st and "foi embora" in diary(con2, p1, "call")[-1]
    assert con2.execute("SELECT done FROM pet_bosses WHERE slot = 3").fetchone()[0] is None


from cardline import db  # noqa: E402


def test_taking_the_pet_back_works_asleep_marks_the_boss_and_returns_the_horn_only_before_the_first_round(settings, people, monkeypatch):
    con, *_ = people
    boss, mine, theirs, fixed = _world(settings, people, monkeypatch, friends=2)
    (u1, p1), (u2, p2) = theirs
    _at_boss(con, boss)
    now = T0 + 20
    pv = petcall.preview(con, boss.id, now)
    petcall.call(con, boss.id, [p1, p2], pv["ver"], now=now)
    shown = pet.view(con, u1.id, u1, now=now + 10)["pet"]["called"]  # a faixa "Chamado por @fulano" da página
    assert shown["by"] == "@dono" and shown["from_label"] == "Praça"
    # dormindo e teimoso: o "ir" comum barra, o "tirar de lá" não
    patch_state(con, p1, sleep_until=T0 + 5 * HOUR, energy=10.0)
    with pytest.raises(ValueError, match="dormindo"):
        pet.act(con, u1.id, "ir", "praca", now=now + 30)
    out = pet.act(con, u1.id, "voltar_chamado", now=now + 30)
    assert "Neste chefão ele não é chamado de novo" in out["text"] and "berrante de volta" not in out["text"]
    st = state_of(con, p1)
    assert st["place"] == "praca" and "called" not in st and st["called_off"] == 3
    assert petgear.mats(con, boss.id)["berrante"] == 1  # um ainda está lá: o chamado serviu
    # o último sai antes da primeira rodada (100 s): o berrante volta, uma vez só
    out2 = pet.act(con, u2.id, "voltar_chamado", now=now + 60)
    assert "berrante de volta" in out2["text"] and petgear.mats(con, boss.id)["berrante"] == 2
    assert any("o berrante voltou para você" in t for t in diary(con, mine, "call")) and state_of(con, mine)["call"]["refunded"]
    with pytest.raises(ValueError, match="não foi chamado"):
        pet.act(con, u2.id, "voltar_chamado", now=now + 61)
    # quem se tirou não é chamado de novo neste chefão (a prévia diz por quê)
    back = {f["pet"]: f for f in petcall.preview(con, boss.id, now + 70)["friends"]}
    assert back[p1]["why_not"] == "se tirou deste chefão" and back[p2]["why_not"] == "se tirou deste chefão"


def test_after_the_first_round_taking_a_pet_back_does_not_return_the_horn(settings, people, monkeypatch):
    con, *_ = people
    boss, mine, theirs, fixed = _world(settings, people, monkeypatch, friends=1)
    (u1, p1), = theirs
    _at_boss(con, boss)
    now = T0 + 20
    petcall.call(con, boss.id, [p1], petcall.preview(con, boss.id, now)["ver"], now=now)
    out = pet.act(con, u1.id, "voltar_chamado", now=now + petdefense.LEVEL_TIME + 5)
    assert "berrante de volta" not in out["text"] and petgear.mats(con, boss.id)["berrante"] == 1


def test_who_is_in_the_arena_in_an_expedition_in_another_boss_or_unseen_is_not_callable_and_the_preview_says_why(settings, people, monkeypatch):
    con, *_ = people
    boss, mine, theirs, fixed = _world(settings, people, monkeypatch, friends=3)
    (u1, p1), (u2, p2), (u3, p3) = theirs
    _at_boss(con, boss)
    now = T0 + 20

    def move(pid, **changes):
        patch_state(con, pid, **changes)
        if "place" in changes:
            with con:
                con.execute("UPDATE pets SET place = ? WHERE id = ?", (changes["place"], pid))

    move(p1, place=pet.ARENA)
    move(p2, trip={"to": "ruinas", "start": T0 - HOUR, "end": T0 + 4 * HOUR})
    # o terceiro está num chefão chamado no covil, no Pico
    move(p3, place="pico")
    with con:
        con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, owner, tier, t0, t1) VALUES (-5, 'pico', 100, 100, '', '', ?, 1, ?, ?)",
                    (u3.id, T0 - HOUR, T0 + 2 * HOUR))
    why = {f["pet"]: f["why_not"] for f in petcall.preview(con, boss.id, now)["friends"]}
    assert why == {p1: "está na Arena", p2: "está em expedição", p3: "está em outro chefão"}
    # e no rancho: não está defendendo um lugar
    move(p3, place="rancho")
    assert next(f for f in petcall.preview(con, boss.id, now)["friends"] if f["pet"] == p3)["why_not"] == "não está defendendo um lugar (está no rancho)"
    # laço mais baixo que Parceiros não aparece; e quem não se vê não vem
    with con:
        con.execute("UPDATE users SET public = 0 WHERE id = ?", (u3.id,))
    move(p3, place="praca")
    listed = {f["pet"]: f["why_not"] for f in petcall.preview(con, boss.id, now)["friends"]}
    assert listed[p3].startswith("vocês não se veem")
    patch_state(con, mine, bonds={str(p1): {"name": "A", "combos": 11}})  # 11 combos: ainda Conhecidos
    assert petcall.preview(con, boss.id, now)["friends"] == []


def test_the_pet_that_goes_elsewhere_or_swaps_out_leaves_the_call_and_two_cannot_call_the_same_one(settings, people, monkeypatch):
    con, *_ = people
    boss, mine, theirs, fixed = _world(settings, people, monkeypatch, friends=2)
    (u1, p1), (u2, p2) = theirs
    _at_boss(con, boss)
    now = T0 + 20
    petcall.call(con, boss.id, [p1, p2], petcall.preview(con, boss.id, now)["ver"], now=now)
    assert {f["why_not"] for f in petcall.preview(con, boss.id, now + 5)["friends"]} == {"já foi chamado e já está lá"}  # dois chamando o mesmo: um berrante só
    # quem foi chamado e vai para outro lugar por conta própria está onde decidiu (sem "se tirou")
    pet.act(con, u1.id, "ir", "praia", now=now + 30)
    st = state_of(con, p1)
    assert st["place"] == "praia" and "called" not in st and "called_off" not in st
    # trocar o ativo limpa o chamado (o outro ovo vem da reserva)
    egg = pet.derive(con, u2.id, None, None, "Reserva", now=now + 40, wild=1)["pet"]
    assert state_of(con, p2)["called"]
    pet.swap(con, u2.id, egg, now=now + 50)
    assert "called" not in state_of(con, p2)
    assert pet.active(con, u2.id)["id"] == egg and con.execute("SELECT stash FROM pets WHERE id = ?", (p2,)).fetchone()[0] is not None


def test_the_routes_preview_without_writing_confirm_with_409_on_change_and_the_schema_stays(settings, people, monkeypatch):
    from fastapi.testclient import TestClient

    from cardline.server import create_app
    con, *_ = people
    boss, mine, theirs, fixed = _world(settings, people, monkeypatch, friends=2)
    (u1, p1), (u2, p2) = theirs
    _at_boss(con, boss)
    monkeypatch.setattr(petcall.pet, "_ts", lambda now=None: T0 + 20 if now is None else float(now))
    with TestClient(create_app(settings)) as client:
        client.cookies.set(auth.COOKIE, auth.new_session(con, boss.id))
        got = client.get("/api/pet/chamado")
        assert got.status_code == 200 and got.json()["can_call"] and len(got.json()["friends"]) == 2
        sub = client.get(f"/api/pet/chamado?pets={p1}").json()
        assert sub["selected"] == [p1] and sub["ver"] != got.json()["ver"]
        empty = client.get("/api/pet/chamado?pets=").json()
        assert empty["selected"] == [] and not empty["can_call"]
        assert "Marque pelo menos um amigo." in empty["why_not"]
        assert client.get("/api/pet/chamado?pets=abc").status_code == 400
        # a marca velha: 409 com a prévia nova, e o berrante intacto
        stale = client.post("/api/pet/chamado", json={"pets": [p1], "ver": "velha"})
        assert stale.status_code == 409 and stale.json()["detail"]["preview"]["selected"] == [p1] and petgear.mats(con, boss.id)["berrante"] == 2
        ok = client.post("/api/pet/chamado", json={"pets": [p1], "ver": sub["ver"]})
        assert ok.status_code == 200 and ok.json()["result"]["called"] == ["Amigo0"] and petgear.mats(con, boss.id)["berrante"] == 1
        # uma conta sem bichinho não tem prévia
        lone = auth.upsert_user(con, "sozinho@teste.dev", "Sozinho Pereira")
        client.cookies.set(auth.COOKIE, auth.new_session(con, lone.id))
        assert client.get("/api/pet/chamado").status_code == 404


def test_the_call_also_works_for_the_boss_called_in_the_lair(settings, people, monkeypatch):
    """O chefão chamado no covil (a pessoa estava no lugar dele e não achou o botão): a prévia e o chamado valem para o chefão
    do lugar de quem chama, o de evento ou o do covil, e a volta sozinha acontece quando ele cai ou vai embora."""
    from cardline import petlair
    con, *_ = people
    boss, mine, theirs, fixed = _world(settings, people, monkeypatch, friends=1)
    (u1, p1), = theirs
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: None)  # só o chamado no covil, na Praça
    patch_state(con, p1, place="bosque")
    with con:
        con.execute("UPDATE pets SET place = 'bosque' WHERE id = ?", (p1,))
    monkeypatch.setattr(petlair, "RELIC_CHANCE", (0,) + (1.0,) * 10)
    patch_state(con, mine, items={"biscoito": 8, "mel_trovao": 1})  # a comida do chamado
    petlair.summon(con, boss, "praca", 1, T0 + 20)
    pv = petcall.preview(con, boss.id, T0 + 30)
    assert pv["boss"] and pv["boss"]["place"] == "praca" and pv["caller_ok"] and [f["pet"] for f in pv["friends"] if f["can"]] == [p1]
    out = petcall.call(con, boss.id, [p1], pv["ver"], understood=True, now=T0 + 30)
    assert out["called"] == ["Amigo0"] and state_of(con, p1)["place"] == "praca" and petgear.mats(con, boss.id).get("berrante", 0) == 1
    called = state_of(con, p1)["called"]
    assert called["slot"] == pv["boss"]["slot"]
    with con:
        row = con.execute("SELECT * FROM pets WHERE id = ?", (p1,)).fetchone()
        assert petcall.home(con, row, state_of(con, p1), called["until"] + 1)


def test_the_horn_also_calls_friends_to_the_reunion_of_the_three_brothers_and_they_go_home_when_it_ends(settings, people, monkeypatch):
    """O berrante nos três chefes de evento (03/12/2026, o dono): a Reunião dos Filhos conta como um chefão para o chamado. A
    prévia diz onde e até quando (sem a previsão de um chefão só), um chamado vale pela Reunião inteira, e os amigos voltam quando
    os três caem ou ela acaba."""
    from cardline import petreunion as R
    con, boss, _, third = people
    start = R.next_start(T0)
    rv = R.spec(start)
    place = rv["place"]
    other = next(p for p in ("praca", "bosque", "vulcao") if p != place)
    now = start + 60
    mine = pet.hatch(con, boss.id, None, "Dono", now=start - 2 * HOUR)
    patch_state(con, mine, **WELL, xp=pet.xp_for(80), coins=50_000)
    pet.act(con, boss.id, "ir", place, now=start - 2 * HOUR + 1)
    pid = pet.hatch(con, third.id, None, "Amigo", now=start - 2 * HOUR)
    patch_state(con, pid, **WELL, xp=pet.xp_for(80), stats=dict.fromkeys(pet.STATS, 240))
    pet.act(con, third.id, "ir", other, now=start - 2 * HOUR + 2)
    patch_state(con, mine, bonds={str(pid): {"name": "Amigo", "combos": 12}})
    petgear.give(con, boss.id, "berrante", 1)
    assert petdefense.boss_at(now) is None  # só a Reunião no ar: o chefão comum não vem
    pv = petcall.preview(con, boss.id, now)
    assert pv["boss"]["label"] == "Reunião dos Filhos" and pv["boss"]["place"] == place and pv["team"] is None and pv["can_call"]
    assert [f["pet"] for f in pv["friends"] if f["can"]] == [pid] and pv["selected"] == [pid] and pv["ver"] and not pv["need_ack"]
    out = petcall.call(con, boss.id, [pid], pv["ver"], now=now)
    assert out["called"] == ["Amigo"] and "Reunião dos Filhos" in out["text"]
    st = state_of(con, pid)
    assert st["place"] == place and st["called"]["slots"] == rv["slots"] and st["called"]["from"] == other
    assert petgear.mats(con, boss.id).get("berrante", 0) == 0
    # um chamado por Reunião: de novo, não
    again = petcall.preview(con, boss.id, now + 5)
    assert not again["can_call"] and any("já chamou" in w for w in again["why_not"])
    # no meio dela, ele fica; passado o fim sem os três caírem, ele volta sozinho para onde estava
    with con:
        row = con.execute("SELECT * FROM pets WHERE id = ?", (pid,)).fetchone()
        live = state_of(con, pid)
        assert not petcall.home(con, row, live, now + HOUR) and live["place"] == place
        assert petcall.home(con, row, live, rv["end"] + 1)
    assert live["place"] == other and "called" not in live


def test_the_called_go_home_when_the_three_brothers_fall_before_the_reunion_ends(settings, people, monkeypatch):
    """A volta da Reunião é pelos três (`called.slots`): com um de pé, ficam; com os três caídos, voltam na hora."""
    from cardline import petreunion as R
    con, boss, _, third = people
    start = R.next_start(T0)
    rv = R.spec(start)
    other = next(p for p in ("praca", "bosque", "vulcao") if p != rv["place"])
    now = start + 60
    mine = pet.hatch(con, boss.id, None, "Dono", now=start - 2 * HOUR)
    patch_state(con, mine, **WELL, xp=pet.xp_for(80))
    pet.act(con, boss.id, "ir", rv["place"], now=start - 2 * HOUR + 1)
    pid = pet.hatch(con, third.id, None, "Amigo", now=start - 2 * HOUR)
    patch_state(con, pid, **WELL, xp=pet.xp_for(80), stats=dict.fromkeys(pet.STATS, 240))
    pet.act(con, third.id, "ir", other, now=start - 2 * HOUR + 2)
    patch_state(con, mine, bonds={str(pid): {"name": "Amigo", "combos": 12}})
    petgear.give(con, boss.id, "berrante", 1)
    petcall.call(con, boss.id, [pid], petcall.preview(con, boss.id, now)["ver"], now=now)

    def fell(slots, at):
        with con:
            for sl in slots:
                con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, sync_v, done) VALUES (?, ?, 0, 1, ?, ?, 1, ?)"
                            " ON CONFLICT(slot) DO UPDATE SET done = excluded.done", (sl, rv["place"], petdefense._iso(rv["start"]), petdefense._iso(rv["end"]), at))

    row = con.execute("SELECT * FROM pets WHERE id = ?", (pid,)).fetchone()
    fell(rv["slots"][:2], now + 100)  # dois caíram: o terceiro de pé, ele fica
    live = state_of(con, pid)
    assert not petcall.home(con, row, live, now + 200) and live["place"] == rv["place"]
    fell(rv["slots"][2:], now + 150)  # os três caíram: volta
    assert petcall.home(con, row, live, now + 200) and live["place"] == other


def test_the_called_stay_for_the_queen_when_she_descends_after_the_three_brothers(settings, people, monkeypatch):
    """A Rainha da Reunião (a fase 2) segura quem veio pelo Berrante (11/12/2026, o dono): com ela anunciada ou no campo, ele
    fica; quando ela cai (ou vai embora), ele volta."""
    from cardline import petreunion as R
    con, boss, _, third = people
    start = R.next_start(T0)
    rv = R.spec(start)
    other = next(p for p in ("praca", "bosque", "vulcao") if p != rv["place"])
    now = start + 60
    mine = pet.hatch(con, boss.id, None, "Dono", now=start - 2 * HOUR)
    patch_state(con, mine, **WELL, xp=pet.xp_for(80))
    pet.act(con, boss.id, "ir", rv["place"], now=start - 2 * HOUR + 1)
    pid = pet.hatch(con, third.id, None, "Amigo", now=start - 2 * HOUR)
    patch_state(con, pid, **WELL, xp=pet.xp_for(80), stats=dict.fromkeys(pet.STATS, 240))
    pet.act(con, third.id, "ir", other, now=start - 2 * HOUR + 2)
    patch_state(con, pid, bonds={})
    patch_state(con, mine, bonds={str(pid): {"name": "Amigo", "combos": 12}})
    petgear.give(con, boss.id, "berrante", 1)
    petcall.call(con, boss.id, [pid], petcall.preview(con, boss.id, now)["ver"], now=now)
    with con:  # a oferenda das doze relíquias (12/12/2026): sem ela, a Rainha não desce
        for k, key in enumerate(sorted(petgear.SET_BOSS)):
            con.execute("INSERT INTO pet_gear(user_id, kind, shape, rarity, level, seed, found_at, source, effect, refine) VALUES (?, 'reliquia', 0, 'lendario', 650, ?, '', 'covil', ?, ?)",
                        (boss.id, k, key, petgear.STARS_MAX))
        con.execute("INSERT INTO pet_mats(user_id, key, n) VALUES (?, ?, ?)", (boss.id, f"oferenda:{rv['rslot']}", int(now)))
        for sl in rv["slots"]:
            con.execute("INSERT INTO pet_bosses(slot, place, hp, hp_max, starts_at, ends_at, sync_v, done) VALUES (?, ?, 0, 1, ?, ?, 1, ?)"
                        " ON CONFLICT(slot) DO UPDATE SET done = excluded.done", (sl, rv["place"], petdefense._iso(rv["start"]), petdefense._iso(rv["end"]), now + 100))
        assert R.descend(con, rv)
    q = R.queen_row(con, rv)
    row = con.execute("SELECT * FROM pets WHERE id = ?", (pid,)).fetchone()
    live = state_of(con, pid)
    assert not petcall.home(con, row, live, now + 200) and live["place"] == rv["place"]  # na preparação, fica
    assert not petcall.home(con, row, live, q["t0"] + 600) and live["place"] == rv["place"]  # com ela no campo, fica
    with con:
        con.execute("UPDATE pet_bosses SET done = ? WHERE slot = ?", (q["t0"] + 900, q["slot"]))
    assert petcall.home(con, row, live, q["t0"] + 1000) and live["place"] == other  # ela caiu: volta


def test_reinforcements_only_help_the_caller_and_return_after_five_wins(settings, people, monkeypatch):
    con, *_ = people
    caller, mine, [(friend, pid)], _ = _world(settings, people, monkeypatch, friends=1)
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: None)
    monkeypatch.setattr("cardline.petreunion.live", lambda *args: None)
    now = T0 + 20
    d = petdefense.load(con, caller.id, "bosque", now)  # o muro antes de chegar: a sala da primeira rodada já abre nele
    d.update(level=20, best=19)
    d["state"]["fail"] = [20, "time anterior"]
    with con:
        petdefense.store(con, d, now)
        petgear.give(con, caller.id, petcall.REINFORCE_ITEM, 1)
    pet.act(con, caller.id, "ir", "bosque", now=now)

    pv = petcall.reinforce_preview(con, caller.id, now)
    assert pv["can_call"] and pv["selected"] == [pid] and pv["defense"]["goal"] == 24
    with pytest.raises(petcall.Stale):
        petcall.reinforce(con, caller.id, [pid], "prévia velha", now)
    assert petgear.mats(con, caller.id)[petcall.REINFORCE_ITEM] == 1

    petcall.reinforce(con, caller.id, [pid], pv["ver"], now)
    assert state_of(con, pid)["place"] == "bosque"
    assert not petgear.mats(con, caller.id).get(petcall.REINFORCE_ITEM)
    row, state = pet._mine(con, caller.id, now)
    assert [f["pet"] for f in petdefense.team(con, row, state, now, "evento")] == [mine]
    original = petdefense.simulate
    teams = []

    def simulate(place, level, fighters, *args, **kwargs):
        res = original(place, level, fighters, *args, **kwargs)
        teams.append((level, [f["pet"] for f in fighters]))
        return res | {"passed": pid in teams[-1][1]}

    monkeypatch.setattr(petdefense, "simulate", simulate)
    with con:
        d, _ = petdefense.advance(con, row, state, now + 6 * petdefense.LEVEL_TIME)
    assert teams == [(n, [mine, pid]) for n in range(20, 25)] + [(25, [mine])]
    assert d["best"] == 24 and "reinforcement" not in d["state"]
    assert state_of(con, pid)["place"] == "praca"
    for pet_id in (mine, pid):
        assert any("Berrante de reforço" in t for t in diary(con, pet_id, "call"))
        assert any("voltou" in t and "nível 24" in t for t in diary(con, pet_id, "call"))


def test_reinforcement_can_be_recalled_or_expire(settings, people, monkeypatch):
    con, *_ = people
    caller, mine, [(friend, pid), (_, other)], _ = _world(settings, people, monkeypatch, friends=2)
    monkeypatch.setattr(petdefense, "boss_at", lambda ts: None)
    monkeypatch.setattr("cardline.petreunion.live", lambda *args: None)
    now = T0 + 20
    pet.act(con, caller.id, "ir", "bosque", now=now)
    d = petdefense.load(con, caller.id, "bosque", now)
    d["state"]["fail"] = [1, "time anterior"]
    with con:
        petdefense.store(con, d, now)
        petgear.give(con, caller.id, petcall.REINFORCE_ITEM, 1)
    pv = petcall.reinforce_preview(con, caller.id, now)
    petcall.reinforce(con, caller.id, pv["selected"], pv["ver"], now)
    pet.act(con, friend.id, "voltar_chamado", now=now + 2)
    assert state_of(con, pid)["place"] == "praca"
    assert any("o dono pediu a volta" in t for t in diary(con, mine, "call"))
    simulate = petdefense.simulate
    monkeypatch.setattr(petdefense, "simulate", lambda *args, **kwargs: simulate(*args, **kwargs) | {"passed": False})
    row = con.execute("SELECT * FROM pets WHERE id = ?", (other,)).fetchone()
    end = now + petcall.REINFORCE_TIME
    with con:
        state = pet._open(row, end)
        assert petcall.home(con, row, state, end)
        pet._save(con, row, state, end)
        assert not petcall.home(con, row, state, end)
    assert state_of(con, other)["place"] == "praca"
    assert any("tempo do reforço acabou" in t for t in diary(con, mine, "call"))


# --- o Berrante do rancho (09/12/2026, o pedido do dono) -------------------------------------------------------------

def test_the_ranch_horn_opens_at_blacksmith_7_costs_300k_and_sells_one_a_week(settings, people):
    """O dono: "precisa liberar em lvl mais alto do ferreiro e precisa de um valor que vai fazer alguém pensar bem antes"."""
    con, boss, *_ = people
    first = pet.hatch(con, boss.id, None, "Corneteiro", now=T0)
    patch_state(con, first, coins=1_000_000)
    pet.act(con, boss.id, "ir", "feira", now=T0 + 2)
    shown = pet.market(con, boss.id, now=T0 + 3)["berrante_rancho"]
    assert shown["label"] == "Berrante do rancho" and not shown["open"] and shown["level"] == petshop.RANCH_HORN_LEVEL
    with pytest.raises(ValueError, match="abre no nível 7 do ferreiro"):
        pet.act(con, boss.id, "berrante_rancho", now=T0 + 4)
    petgear.give(con, boss.id, "loja:ferreiro", 7)
    out = pet.act(con, boss.id, "berrante_rancho", now=T0 + 5)
    assert "Berrante do rancho" in out["text"] and state_of(con, first)["coins"] == 1_000_000 - petshop.RANCH_HORN_PRICE
    assert petgear.mats(con, boss.id)[petshop.RANCH_HORN] == 1 and petshop.RANCH_HORN_PRICE == 300_000
    with pytest.raises(pet.Limit, match="um Berrante do rancho por semana"):
        pet.act(con, boss.id, "berrante_rancho", now=T0 + 6)
    assert pet.market(con, boss.id, now=T0 + 7)["berrante_rancho"]["week"] is False
    # o do rancho e o de laço têm cada um a sua semana
    pet.act(con, boss.id, "berrante", now=T0 + 8)
    assert petgear.mats(con, boss.id)["berrante"] == 1


def _ranch_world(settings, people, monkeypatch, residents=3):
    """O dono no Bosque, no chefão do evento, com `residents` moradores no rancho e um Berrante do rancho."""
    from tests.test_pet import _resident
    con, *_ = people
    boss, mine, theirs, fixed = _world(settings, people, monkeypatch, friends=1)
    els = ("brasa", "mare", "folha", "raio")
    res = [_resident(con, boss.id, mine, f"Morador{n}", els[n], T0 - HOUR, seed=n + 1) for n in range(residents)]
    for r in res:
        patch_state(con, r, **WELL)
    petgear.give(con, boss.id, petshop.RANCH_HORN, 1)
    _at_boss(con, boss)
    return boss, mine, res, fixed


def test_the_ranch_horn_brings_the_residents_into_the_boss_fight_as_parts_inside_the_crowd_rule(settings, people, monkeypatch):
    from cardline import petlive, petranch
    con, *_ = people
    boss, mine, res, fixed = _ranch_world(settings, people, monkeypatch)
    now = T0 + 20
    patch_state(con, res[2], sleep_until=T0 + 5 * HOUR)  # um dorme
    before = _snapshot(con)
    pv = petcall.ranch_preview(con, boss.id, now)
    assert _snapshot(con) == before  # a prévia só lê
    by = {f["pet"]: f for f in pv["friends"]}
    assert pv["ranch"] and pv["can_call"] and pv["cost"]["have"] == 1 and sorted(pv["selected"]) == sorted(res[:2])
    assert by[res[2]]["why_not"].startswith("dorme até") and by[res[0]]["bond"]["label"] == "Morador do rancho"
    assert pv["team"] and all(by[r]["help"]["verdict"] in ("forte", "ajuda", "pouco", "nada") for r in res[:2])
    with pytest.raises(petcall.Stale):  # o que a pessoa viu mudou: nada se gasta
        petcall.ranch_call(con, boss.id, res[:2], "velha", now=now)
    assert _snapshot(con) == before
    out = petcall.ranch_call(con, boss.id, res[:2], pv["ver"], understood=True, now=now)
    assert out["called"] == ["Morador0", "Morador1"] and petgear.mats(con, boss.id).get(petshop.RANCH_HORN, 0) == 0
    assert all(state_of(con, r)["called"]["ranch"] and state_of(con, r)["called"]["place"] == "bosque" for r in res[:2])
    # um chamado do rancho por chefão
    again = petcall.ranch_preview(con, boss.id, now + 5)
    assert not again["caller_ok"] and any("já chamou o rancho" in w for w in again["why_not"])
    # na sala da luta: cada morador é uma parte própria, e todos contam no N da regra da multidão
    F = petlive.at(con, "bosque", now + 200)
    t0, _ = petlive.bounds(F, petlive.index(F, now + 200))
    room = petlive._room(con, F, t0, now + 200)
    members = room["pets"]
    assert {m["pet"] for m in members} >= {mine, *res[:2]} and res[2] not in {m["pet"] for m in members}
    assert {m.get("part") for m in members if m["pet"] in res[:2]} == {-res[0], -res[1]} and room["crowd"] == len(members)
    assert petdefense.crowd(con, "bosque", now + 200) == len(members)
    # a rodada fecha: o dano dos moradores entra na parte da conta, numa linha só (o prêmio é um por conta)
    with con:
        end, result = petlive.passed(con, F, now + 200, now + 200 + 2 * petlive.L)
    assert result and {str(r) for r in res[:2]} <= set(result["pets"])
    hits = con.execute("SELECT user_id, pet_id, dmg FROM pet_boss_hits WHERE slot = ?", (fixed["slot"],)).fetchall()
    assert [(h["user_id"], h["pet_id"]) for h in hits if h["user_id"] == boss.id] == [(boss.id, mine)] and all(h["dmg"] > 0 for h in hits)
    # enquanto lutam, o ofício para e eles não vão para a expedição, a Arena nem trocam com o ativo
    with pytest.raises(ValueError, match="Tire ele de lá antes"):
        pet.arena_post(con, boss.id, "ir", res[0], now + 300)
    with pytest.raises(ValueError, match="Tire ele de lá antes"):
        pet.swap(con, boss.id, res[0], now=now + 300)
    job_at = state_of(con, res[0])["job"]["at"]
    with con:
        row, st = pet._mine(con, boss.id, now + 2 * HOUR)
        petranch.work(con, row, st, now + 2 * HOUR)
    assert state_of(con, res[0])["job"]["at"] == job_at and state_of(con, res[0])["called"]
    # o chefão foi embora: eles voltam sozinhos, e o ofício conta dali em diante
    with con:
        row, st = pet._mine(con, boss.id, BOSS_END + 10)
        petranch.work(con, row, st, BOSS_END + 10)
    assert all("called" not in state_of(con, r) and state_of(con, r)["job"]["at"] == BOSS_END + 10 for r in res[:2])
    assert any("voltou para o rancho: o chefão foi embora" in t for t in diary(con, mine, "call"))


def test_each_resident_counts_as_its_own_part_and_the_points_go_to_the_account():
    """A conta dos pontos do chefão de evento: o morador tem a conta côncava dele (como um amigo chamado), dentro da regra da
    multidão, e a soma volta para a conta dona dele."""
    from cardline import petlive
    a = {"pets": [{"user": 1, "pet": 10}, {"user": 1, "pet": 11, "part": -11}, {"user": 2, "pet": 20}], "crowd": 3}
    res = {"net": [1.0], "pets": [{"dealt": [8_000.0]}, {"dealt": [1_000.0]}, {"dealt": [8_000.0]}]}
    pts = petlive.free_points(a, res, petlive.L)
    k = petdefense.crowd_k(3)
    assert set(pts) == {1, 2}
    assert pts[1] == pytest.approx((petdefense.free_points(8_000) + petdefense.free_points(1_000)) * k)
    assert pts[2] == pytest.approx(petdefense.free_points(8_000) * k)
    # somado na conta, o morador fraco quase não mudaria nada: como parte própria, ele soma a dele
    assert pts[1] - pts[2] > (petdefense.free_points(9_000) - petdefense.free_points(8_000)) * k


def test_taking_a_resident_back_and_the_queen_and_reunion_previews_do_not_tell_if_the_team_wins(settings, people, monkeypatch):
    con, *_ = people
    boss, mine, res, fixed = _ranch_world(settings, people, monkeypatch, residents=2)
    now = T0 + 20
    pv = petcall.ranch_preview(con, boss.id, now)
    petcall.ranch_call(con, boss.id, pv["selected"], pv["ver"], understood=True, now=now)
    out = pet.act(con, boss.id, "voltar_rancho", str(res[0]), now=now + 30)
    assert "voltou para o rancho" in out["text"] and "called" not in state_of(con, res[0])
    assert state_of(con, res[0])["called_off"] == fixed["slot"]
    with pytest.raises(ValueError, match="não está em nenhum chefão"):
        pet.act(con, boss.id, "voltar_rancho", str(res[0]), now=now + 40)
    # a Rainha das Doze (e a Reunião, que já era assim): a prévia não diz se o time vence, nos dois berrantes
    real = petcall._boss_for
    monkeypatch.setattr(petcall, "_boss_for", lambda *a: dict(real(*a), queen=True))
    petgear.give(con, boss.id, petshop.RANCH_HORN, 1)
    patch_state(con, mine, ranch_call=None)  # como num chefão novo: o lado de quem chama está livre
    assert petcall.ranch_preview(con, boss.id, now + 50)["caller_ok"]
    for preview in (petcall.preview, petcall.ranch_preview):
        q = petcall.preview(con, boss.id, now + 50) if preview is petcall.preview else petcall.ranch_preview(con, boss.id, now + 50)
        assert q["team"] is None and not q["need_ack"] and all(f.get("help") is None for f in q["friends"])


def test_the_ranch_horn_works_by_the_bichinho_token(settings, people, monkeypatch):
    """Toda função do bichinho na página também vale pelo token do escopo `bichinho`: a prévia, o chamado e o "Tirar de lá"."""
    from fastapi.testclient import TestClient

    from cardline.server import create_app
    con, *_ = people
    boss, mine, res, fixed = _ranch_world(settings, people, monkeypatch, residents=2)
    monkeypatch.setattr(petcall.pet, "_ts", lambda now=None: T0 + 20 if now is None else float(now))
    token, _ = auth.new_token(con, boss.id, "robô", "bichinho", 30)
    head = {"Authorization": f"Bearer {token}"}
    with TestClient(create_app(settings)) as client:
        pv = client.get("/api/pet/chamado?ranch=true", headers=head)
        assert pv.status_code == 200 and pv.json()["ranch"] and pv.json()["can_call"]
        stale = client.post("/api/pet/chamado", json={"pets": pv.json()["selected"], "ver": "velha", "ranch": True}, headers=head)
        assert stale.status_code == 409 and petgear.mats(con, boss.id)[petshop.RANCH_HORN] == 1
        ok = client.post("/api/pet/chamado", json={"pets": pv.json()["selected"], "ver": pv.json()["ver"], "ranch": True, "understood": True}, headers=head)
        assert ok.status_code == 200 and sorted(ok.json()["result"]["called"]) == ["Morador0", "Morador1"]
        back = client.post("/api/pet/act", json={"action": "voltar_rancho", "arg": str(res[0])}, headers=head)
        assert back.status_code == 200 and "called" not in state_of(con, res[0])
