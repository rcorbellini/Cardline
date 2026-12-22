"""A identidade de cada chefão em todo contexto (08/12/2026, o pedido do dono: "a característica, e todos os golpes dele,
precisa ser levada pro seu contexto"). A ficha está em docs/bichinho-chefoes-identidade.md; a régua, em
scripts/bichinho_chefoes_habilidades.py, e o alvo de cada um, em scripts/bichinho_chefoes_alvos.py."""

from __future__ import annotations

import pytest

from cardline import db
from cardline import pet  # noqa: F401  (o pet primeiro: a ordem dos imports do jogo)
from cardline import petarena, petdefense, petlair, petpower, petreunion as R
from scripts import bichinho_chefoes_habilidades as H


def boss_fight(place: str, ctx: str, pets: list[dict], salt: str, **kw) -> dict:
    bros, me = H.brothers(place, ctx)
    event = R.solo_event(place, {"keys": []}, 1, False) if ctx == "evento" else None
    return R.fight(pets, [me] * len(pets), [False] * len(pets), bros, salt, 1.0, record=True, event=event, **kw) | {"me": me}


def kraken_fight(ctx: str, pets: list[dict], salt: str = "kraken", **kw) -> dict:
    return boss_fight("praia", ctx, pets, salt, **kw)


def test_a_miss_in_the_ink_still_charges_the_power_and_the_power_takes_the_place_of_the_hit(monkeypatch):
    """A tinta tira o golpe, e o poder e o combo não erram (08/12/2026): o golpe que erra na tinta conta para o poder. O
    erro de sempre (a mira) segue sem contar. E o poder toma o lugar do golpe (o pacote 1 do motor único, 15/12/2026, a regra
    da arena e da defesa): com o poder a cada ataque, nenhum golpe sai junto com ele."""
    golpe, arcano = H.pets_for("praia")[1:3]
    monkeypatch.setitem(petdefense.BOSS_TUNE, "kraken", {"ink": (1.0, 1e3)})  # a tinta que nunca acaba e erra tudo
    blind = kraken_fight("evento", [arcano], "tinta")
    shots = [s for s in blind["replay"]["shots"] if s[1] == 0]
    landed = [s for s in shots if s[4] > 0]
    assert landed and all(s[3] == 2 for s in landed)  # na tinta, só o poder entra
    clear = kraken_fight("evento", [golpe], "tinta")
    assert sum(clear["pets"][0]["dealt"]) > 0
    monkeypatch.setitem(petdefense.BOSS_TUNE, "kraken", {})
    caster = kraken_fight("evento", [dict(arcano, every=1, gain=1.0)], "poder")
    mine = [s for s in caster["replay"]["shots"] if s[1] == 0 and s[2] == caster["me"] and s[3] != 3]  # os ataques que acertaram
    assert mine and all(s[3] in (2, 5) for s in mine)  # um poder a cada ataque: o golpe não sai junto


def test_the_kraken_takes_his_ink_and_arms_to_every_context_and_his_fury_brings_the_ink_more_often():
    """O Kraken é o anti-golpe pelo poder em todo lugar: a tinta grossa e os braços que prendem valem no evento e na Reunião
    (antes, o ajuste dele só valia no evento); na fúria (dois irmãos caídos), a tinta vem mais vezes."""
    pets = H.pets_for("praia")[:3]
    for ctx in ("evento", "reuniao"):
        res = kraken_fight(ctx, [dict(p) for p in pets])
        fx = res["replay"]["fx"]
        ink, secs = petdefense.BOSS_TUNE["kraken"]["ink"][1], [f[3] - f[0] for f in fx if f[2] == "blind"]
        assert any(abs(x - ink) < .11 for x in secs), ctx  # a tinta grossa, com a duração dela na reprise
        assert any(f[2] == "grab" for f in fx), ctx  # os braços prendem quem a tinta pegou
        assert not any(f[2] == "push" for f in fx), ctx  # e ninguém é empurrado para fora dela
    calm = kraken_fight("reuniao", [dict(p) for p in pets], "furia")
    angry = kraken_fight("furia", [dict(p) for p in pets], "furia")
    casts = lambda r: len({round(h[0], 1) for h in r["replay"]["hits"] if h[1] == r["me"] and h[2] == "tinta"})  # noqa: E731
    assert casts(angry) > casts(calm)


def test_the_frog_king_swallows_who_threatens_most_unless_someone_taunts_and_his_mud_holds_the_feet(monkeypatch):
    """O Sapo-rei (08/12/2026): na luta solta, o golpe da lore dele é a língua, que engole por oito segundos o bichinho que
    mais ameaça (quem provoca se oferece no lugar); na boca ele não bate. A lama vai na onda dele (segura os passos), e ele
    não sai do lugar. Ele castiga com tempo: com o tanque junto, quem é engolido é o tanque."""
    monkeypatch.setattr(petdefense, "MOMENTS", {})  # só o golpe da lore: o momento A língua tem o teste dele
    tank, golpe, arcano = H.pets_for("pantano")[:3]
    alone = boss_fight("pantano", "evento", [dict(golpe), dict(arcano)], "sapo")
    gulps = [f for f in alone["replay"]["fx"] if f[2] == "gulp"]
    secs = R.SKILLS["lingua"]["secs"]
    assert gulps and all(abs(f[3] - f[0] - secs) < .11 for f in gulps)
    for t0, i, _, t1 in gulps:  # na boca, nada de golpe (a ferida da Sangria de antes ainda sangra: o 4)
        assert not [s_ for s_ in alone["replay"]["shots"] if s_[1] == i and s_[3] != 4 and t0 + .2 < s_[0] < t1 - .2]
    assert any(f[2] == "mud" for f in alone["replay"]["fx"])  # a lama na onda
    track = alone["replay"]["bros"][alone["me"]]["track"]
    assert len({(k[1], k[2]) for k in track}) == 1  # o rei preguiçoso não sai do lugar
    # com o tanque (que provoca), quem vai para a boca é ele
    room = boss_fight("pantano", "evento", [dict(tank), dict(golpe), dict(arcano)], "sapo")
    swallowed = {f[1] for f in room["replay"]["fx"] if f[2] == "gulp"}
    assert swallowed == {0}


def test_the_slime_mother_is_shielded_by_her_brood_and_the_area_power_clears_it(monkeypatch):
    """A Gosmatriz (08/12/2026): o golpe afunda na gosma (a cria sente metade do golpe, e o poder inteiro); a guarda dela
    vale inteira só enquanto há cria de pé (a janela da ninhada); furiosa, solta a ninhada mais depressa."""
    monkeypatch.setattr(petdefense, "MOMENTS", {})
    golpe, arcano = H.pets_for("praca")[1:3]
    one = boss_fight("praca", "evento", [dict(golpe)], "gosma")
    assert one["replay"]["broods"], "a ninhada nasce"
    # o golpe na cria afunda: o mesmo golpe faz metade do dano nela que faria sem o `soak`
    monkeypatch.setitem(petdefense.BOSS_TUNE, "reigosma", dict(petdefense.BOSS_TUNE["reigosma"], soak=1.0))
    hard = boss_fight("praca", "evento", [dict(golpe)], "gosma")
    on_brood = lambda r: [s_[4] for s_ in r["replay"]["shots"] if s_[2] >= 10 and s_[3] in (0, 1) and s_[4] > 0]  # noqa: E731
    assert on_brood(one) and on_brood(hard)
    assert max(on_brood(one)) < .6 * max(on_brood(hard))
    monkeypatch.undo()
    # a janela: sem cria, a guarda é a de fora (o golpe entra mais nela)
    assert R.DEFENSE["reigosma"][2] < R.DEFENSE["reigosma"][1] and petdefense.BOSS_TUNE["reigosma"]["window"] == "ninhada"
    # furiosa (dois irmãos caídos), a ninhada sai mais vezes
    pets = [dict(p) for p in H.pets_for("praca")[:3]]
    calm, angry = boss_fight("praca", "reuniao", pets, "ninhada"), boss_fight("praca", "furia", [dict(p) for p in pets], "ninhada")
    assert len(angry["replay"]["broods"]) > len(calm["replay"]["broods"])


def test_the_devourer_bites_from_the_dark_through_the_shell_and_leaves_the_hunger_that_stops_healing(monkeypatch):
    """O Devorador (09/12/2026): o escuro dele continua (o dono: "aquele poder era legal e bem único dele"), e no escuro a boca
    morde quem mais ameaça e arranca um pedaço da vida dele, sem que a guarda e a defesa segurem; quem foi mordido não se cura
    enquanto dura a fome (a ideia do dono, o corta-cura). O mesmo em todo contexto."""
    monkeypatch.setattr(petdefense, "MOMENTS", {})
    golpe = dict(H.pets_for("abismo")[1], hp_max=50_000.0, guard=.6, armor=5000.0, regen=.05, lifesteal=.5)  # a conta forte
    res = boss_fight("abismo", "evento", [golpe], "boca")
    rp = res["replay"]
    sk = R.SKILLS["escuro"]
    assert rp["hides"] and R.LORE_SKILL["devoradorrei"] == "escuro"  # o escuro continua
    bites = [h for h in rp["hits"] if h[2] == "escuro"]
    # a casca não segura: a mordida é o pedaço inteiro (ou a metade, quando o Golpe firme quebra a concentração dele)
    assert bites and all(min(abs(d / 50_000.0 - sk["bite"] * k) for k in (1.0, R.FIRM_K)) < .01 for _, _, _, got in bites for _, d in got)
    hunger = [f for f in rp["fx"] if f[2] == "fome"]
    assert hunger and all(abs(f[3] - f[0] - sk["bite_secs"]) < .11 for f in hunger)
    assert res["pets"][0]["starved"] > 0  # a cura que não entrou
    # a fome dura mais que o intervalo da mordida (o dono: com pouco tempo, quem foi mordido enchia a vida antes da próxima)
    assert sk["bite_secs"] >= 2 * sk["every"]
    # ele segura derrubando, não sumindo (o dono): o sumir é curto, menos de um terço do intervalo
    assert sk["secs"] <= sk["every"] / 3
    # e se farta: o pedaço que a boca arranca vira vida dele (o roubo de vida, o jeito só dele entre os atacantes)
    assert sk["drain"] > 0 and any(h[1] == h[2] for h in rp["heals"])


def test_the_shadow_leaves_the_dark_to_eat_who_falls_and_the_power_scares_her_off(monkeypatch):
    """A Sombra Faminta (09/12/2026, o dono: diferente do Devorador): come quem cai perto, mas comer a tira do escuro. A
    refeição dura `meal` segundos, à vista, e o poder ou o combo que a acerta nela a espanta: a cura se perde."""
    monkeypatch.setattr(petdefense, "MOMENTS", {})
    sk = R.SKILLS["some"]
    assert sk["meal"] > 0 and not sk.get("bite")  # ela come; quem morde é o Devorador
    golpe = H.pets_for("gruta")[1]
    weak = [dict(golpe, pet=900 + j, user=900 + j, hp_max=20.0, every=10**6) for j in range(4)]  # os fracos, sem poder, que caem perto dela
    fed = boss_fight("gruta", "evento", weak, "refeicao")
    meals = fed["replay"]["meals"]
    assert meals and all(m[3] == "comeu" and abs(m[2] - m[0] - sk["meal"]) < .11 for m in meals)  # sem poder, ninguém a espanta
    assert fed["replay"]["eats"] and fed["bros"][0]["healed"] > 0
    scared = boss_fight("gruta", "evento", [dict(w, every=2) for w in weak], "refeicao")  # os mesmos, com o poder
    outcomes = {m[3] for m in scared["replay"]["meals"]}
    assert "espantada" in outcomes and scared["replay"]["scares"] and scared["log"]["comida perdida"] > 0
    # espantada, a refeição acaba antes do tempo e não vira vida
    assert all(m[2] - m[0] < sk["meal"] + .01 for m in scared["replay"]["meals"] if m[3] == "espantada")


def test_the_scorpion_stings_from_afar_who_sticks_to_him_and_the_venom_adds_up(monkeypatch):
    """O Escorpião-rei (09/12/2026): o ferrão é dele (não mais o sopro do Dragão). Alcança de longe o mais colado, deixa o
    veneno, que pinga por `secs`, e soma em quem segue colado; quem bate de longe leva uma picada rasa. A carapaça é defesa
    alta e guarda baixa: segura o golpe miúdo, e o grande racha."""
    monkeypatch.setattr(petdefense, "MOMENTS", {})
    assert R.LORE_SKILL["escorpiao"] == "ferrao" and petdefense.BOSSES["vulcao"]["skill"] == "sopro"  # o Dragão segue com o fogo
    sk = R.SKILLS["ferrao"]
    assert sk["secs"] >= 2 * sk["every"]  # o castigo dura duas picadas: quem segue colado soma as doses
    armor, guard = R.DEFENSE["escorpiao"]
    assert armor > R.DEFENSE["mamute"][0] and guard < R.DEFENSE["mamute"][1]
    assert petarena.through(armor, False, 50) > petarena.through(armor, False, 5)  # o golpe grande passa mais pela carapaça
    golpe = H.pets_for("dunas")[1]
    near = dict(golpe, pet=901, user=901, pref=.1, every=10**6)  # cola nele
    far = dict(golpe, pet=902, user=902, pref=.95, every=10**6)  # fica na ponta do alcance
    out = boss_fight("dunas", "evento", [near, far], "ferrao")
    stings = [h for h in out["replay"]["hits"] if h[2] == "ferrao"]
    assert sum(h[3][0][0] == 0 for h in stings) > len(stings) / 2  # o ferrão vai no mais colado (quem está de pé)
    assert out["pets"][0]["taken"] > out["pets"][1]["taken"]
    assert any(f[2] == "veneno" and f[1] == 0 for f in out["replay"]["fx"])
    assert out["log"]["dano:veneno"] > 0 and out["log"]["picadas"] >= 2
    assert not any(h[2] == "sopro" for h in out["replay"]["hits"])  # não cospe mais fogo


def test_the_golem_shell_holds_who_hits_alone_and_the_combo_cracks_it(monkeypatch):
    """O Golem (10/12/2026): só a rachadura entra. O combo racha a casca e passa inteiro (a guarda não o segura); o golpe e o
    poder de quem bate sozinho, não."""
    monkeypatch.setattr(petdefense, "MOMENTS", {})
    assert petdefense.BOSS_TUNE["golem"].get("seam")
    arcano = H.pets_for("pedreira")[2]
    room = [dict(arcano, pet=910 + j, user=910 + j, every=2) for j in range(4)]  # quatro poderes juntos: sai combo
    out = boss_fight("pedreira", "evento", room, "rachadura")
    assert out["log"]["rachaduras"] == out["log"]["combos"] > 0 and out["replay"]["cracks"]
    monkeypatch.setitem(petdefense.BOSS_TUNE, "golem", {})
    shut = boss_fight("pedreira", "evento", room, "rachadura")
    assert not shut["replay"]["cracks"]
    assert sum(sum(p["dealt"]) for p in out["pets"]) > sum(sum(p["dealt"]) for p in shut["pets"])  # sem a rachadura, a guarda segura o combo
    golpe = [dict(H.pets_for("pedreira")[1], pet=920, user=920, every=10**6)]  # sozinho e sem poder: a casca é a mesma
    monkeypatch.setitem(petdefense.BOSS_TUNE, "golem", {"seam": True})
    a = boss_fight("pedreira", "evento", golpe, "sozinho")
    monkeypatch.setitem(petdefense.BOSS_TUNE, "golem", {})
    b = boss_fight("pedreira", "evento", golpe, "sozinho")
    assert sum(a["pets"][0]["dealt"]) == sum(b["pets"][0]["dealt"])


def test_the_thunderbird_bolt_falls_on_everyone_and_only_the_frail_feel_the_jolt(monkeypatch):
    """A Ave-trovão (10/12/2026): o raio é dela (não mais a arrancada do Grifo como golpe da lore). Cai em todo o time, a mesma
    conta para todos, e o raio grande deixa o mais frágil sem bater, se o machucou de verdade: o tanque segura o choque. A
    arrancada fica com ela em todo contexto, como o jeito de chegar no alvo, sem dano (o dono: nada exclusivo de um lugar)."""
    monkeypatch.setattr(petdefense, "MOMENTS", {})
    assert R.LORE_SKILL["avetrovao"] == "raio" and petdefense.BOSSES["cidadela"]["skill"] == "arrancada"  # o Grifo segue com ela
    pets = [dict(p, pet=930 + j, user=930 + j) for j, p in enumerate(H.pets_for("pico"))]
    out = boss_fight("pico", "evento", pets, "raio")
    bolts = [h for h in out["replay"]["hits"] if h[2] == "raio"]
    assert out["log"]["raios"] >= 2 and bolts
    first = bolts[0][0]
    assert {i for h in bolts if h[0] == first for i, _ in h[3]} == set(range(len(pets)))  # o primeiro raio pega todos
    tough = max(range(len(pets)), key=lambda i: (out["pets"][i]["hp_max"], -i))
    stuns = [f for f in out["replay"]["fx"] if f[2] == "stun"]
    assert stuns and all(f[1] != tough for f in stuns)  # o choque vai no frágil de pé; quem tem mais vida o segura
    assert out["replay"]["dashes"]  # e mergulha até o alvo
    assert not any(h[2] == "arrancada" for h in out["replay"]["hits"])  # sem dano: quem bate é o raio


def test_the_ent_sap_closes_every_wound_but_the_burnt_one(monkeypatch):
    """O Ent (10/12/2026): a seiva fecha qualquer ferida, menos a queimada (a lore). O que quem vence a Folha tira dele não
    entra na ferida que a cura fecha; o dos outros, sim."""
    monkeypatch.setattr(petdefense, "MOMENTS", {})
    assert petdefense.BOSS_TUNE["ent"].get("burn") and petdefense.BOSSES["bosque"]["element"] == "folha"
    golpe = H.pets_for("bosque")[1]
    fire = dict(golpe, pet=940, user=940, element="brasa")
    sea = dict(golpe, pet=941, user=941, element="mare")  # a Maré não vence a Folha
    burnt = boss_fight("bosque", "evento", [fire], "seiva")
    wet = boss_fight("bosque", "evento", [sea], "seiva")
    assert burnt["log"]["queimado"] > 0 and not wet["log"]["queimado"]
    healed = lambda out: sum(h[3] for h in out["replay"]["heals"])
    assert healed(burnt) < healed(wet)  # a queimada a seiva não fecha


def test_the_dragon_fire_is_triple_on_who_comes_near_without_taunting_in_every_context(monkeypatch):
    """O Dragão (11/12/2026): o sopro vai no mais perto, e quem chega perto sem provocar leva o fogo triplo; quem provoca
    o segura. Vale no evento e na Reunião (o mesmo jeito em todo contexto)."""
    monkeypatch.setattr(petdefense, "MOMENTS", {})
    assert petdefense.BOSS_TUNE["dragao"]["bare"] == 3.0
    tanque, golpe = H.pets_for("vulcao")[:2]
    assert tanque.get("taunt") and not golpe.get("taunt")
    for ctx in ("evento", "reuniao"):
        taken = {}
        for bare in (1.0, 3.0):
            monkeypatch.setitem(petdefense.BOSS_TUNE, "dragao", {"one": 20.0, "bare": bare})
            # três sementes: o que ele leva para na vida dele (cai e volta), e uma rodada só varia com o sorteio
            taken[bare] = [sum(boss_fight("vulcao", ctx, [dict(p)], f"fogo{s}")["pets"][0]["taken"] for s in range(3)) for p in (tanque, golpe)]
        assert taken[3.0][1] > taken[1.0][1] * 1.1, ctx  # sem provocar, o fogo pesa (e ele cai mais)
        assert taken[3.0][0] == taken[1.0][0], ctx  # quem provoca segura: o triplo não muda nada
        for p, mult in ((tanque, 1.0), (golpe, 3.0)):  # a reprise conta qual dos dois foi, para a cena (`replay.breaths`)
            out = boss_fight("vulcao", ctx, [dict(p)], "fogo")
            sopros = [h for h in out["replay"]["hits"] if h[2] == "sopro"]
            assert sopros and [[b[0], b[2]] for b in out["replay"]["breaths"]] == [[h[0], h[3][0][0]] for h in sopros], ctx
            assert {b[3] for b in out["replay"]["breaths"]} == {mult}, ctx


def test_the_mammoth_ice_stuns_the_front_one_and_freezes_the_feet_around_and_the_golem_keeps_the_stomp(monkeypatch):
    """O Mamute (11/12/2026): as pontas de gelo, separadas do pisão do Golem. O da frente fica atordoado, e todos em volta
    ficam com o pé no gelo (`frost`) por dois intervalos, à parte do enrosco da Nevasca. O Golem segue com o pisão."""
    monkeypatch.setattr(petdefense, "MOMENTS", {})
    assert R.LORE_SKILL["mamute"] == "gelo" and "golem" not in R.LORE_SKILL
    sk = R.SKILLS["gelo"]
    assert sk["secs"] >= 2 * sk["every"]  # o efeito que castiga cobre dois intervalos do golpe que o põe
    for ctx in ("evento", "reuniao"):
        out = boss_fight("geleira", ctx, [dict(p) for p in H.pets_for("geleira")[:3]], "gelo")
        hits = [h for h in out["replay"]["hits"] if h[2] == "gelo"]
        frosts = [f for f in out["replay"]["fx"] if f[2] == "frost"]
        assert hits and frosts and out["log"]["gelos"] > 0, ctx
        assert all(round(f[3] - f[0]) == sk["secs"] for f in frosts)
        assert any(f[2] == "stun" for f in out["replay"]["fx"])
    golem = boss_fight("pedreira", "evento", [dict(p) for p in H.pets_for("pedreira")[:3]], "pisao")
    assert not [f for f in golem["replay"]["fx"] if f[2] == "frost"]


def test_who_leaves_the_scene_takes_no_hit_and_fills_no_claw_and_who_only_shields_himself_still_does(monkeypatch):
    """Quem sai de cena de verdade (21/12/2026, o dono: "o bichinho não bate nele e a garra não sobe"): a Ave lá no alto e o
    Escorpião enterrado (`gone` no momento) e o Devorador no escuro (`gone` no golpe da lore). Ninguém bate nele, nem o poder,
    e o bichinho fica pronto sem bater ou bate em outro alvo (o irmão à vista na Reunião). Quem acha (`pass`: quem vence o
    elemento do Escorpião) segue batendo. Quem só se protege (a raiz funda do Ent, a mesma trava do Escorpião) está ali: o
    golpe sai e a garra sobe, e o bloqueio segura o dano."""
    monkeypatch.setattr(petdefense, "MOMENT_FIRST", 0.0)
    monkeypatch.setattr(R, "MOMENT_LAG", 0.0)
    for key in ("avetrovao", "escorpiao", "ent"):  # o momento a luta inteira, sem resposta nem ataque
        monkeypatch.setitem(petdefense.MOMENTS, key, dict(petdefense.MOMENTS[key], len=1e4, end={}, strike=None, sting=None))
    monkeypatch.setitem(R.SKILLS, "raio", dict(R.SKILLS["raio"], every=1e4))  # sem o raio que atordoa (o teste é de quem bate)

    def landed(res: dict, k: int) -> list:
        return [s for s in res["replay"]["shots"] if s[2] == k and s[0] > R.DT * 2]

    def claw(res: dict) -> float:  # o máximo que a garra do primeiro bichinho chegou (a reprise da garra)
        return max(c[1] for c in res["replay"]["charge"][0])

    golpe, arcano = H.pets_for("pico")[1:3]
    for pet_ in (golpe, arcano):
        high = boss_fight("pico", "evento", [dict(pet_)], "ave:alto")
        assert not landed(high, 0) and sum(high["pets"][0]["dealt"]) == 0 and claw(high) == 0  # nem o golpe nem o poder
    room = boss_fight("pico", "reuniao", [dict(golpe)], "ave:reuniao")
    assert not landed(room, room["me"]) and any(s[4] > 0 for s in room["replay"]["shots"])  # bate no irmão à vista
    scorpion = H.pets_for("dunas")
    buried = boss_fight("dunas", "evento", [dict(scorpion[1])], "escorpiao")
    assert not landed(buried, 0) and claw(buried) == 0
    finder = boss_fight("dunas", "evento", [dict(scorpion[3])], "escorpiao")  # vence a Brasa: acha na areia
    assert any(s[4] > 0 for s in landed(finder, 0))
    ent = boss_fight("bosque", "evento", [dict(H.pets_for("bosque")[1])], "ent")
    shots = landed(ent, 0)
    released = [c for c in ent["replay"]["charge"][0] if len(c) == 3]
    assert len(shots) > 10 and released  # bate, e a garra solta o poder (o bloqueio segura o dano)
    monkeypatch.setitem(R.SKILLS, "escuro", dict(R.SKILLS["escuro"], every=.1, secs=1e4, bite=0.0))  # o escuro a luta inteira
    dark = boss_fight("abismo", "evento", [dict(H.pets_for("abismo")[2])], "escuro")
    start = dark["replay"]["hides"][0][0]
    assert not [s for s in landed(dark, 0) if s[0] > start + R.DT]


def test_each_boss_meets_the_target_the_agent_set_for_him():
    """O alvo de cada chefão (o agente `bichinho-chefoes`): a régua confere, nos três contextos, que ele é quem a ficha diz,
    com o bichinho da árvore de verdade nos níveis 60, 120 e 400 (21/12/2026, o dono: "refazer a régua, mas precisa cobrir o
    nível 400 também"). A exceção de um nível (a Fúria do golpe, que o dono aceitou, ou um ponto aberto da ficha) passa, desde
    que não piore além da folga. Os alvos da terça (a Reunião de verdade, no banco de produção) se conferem pela régua, fora dos
    testes. Os doze nos três níveis rodam em paralelo (um processo por núcleo)."""
    places = ("praia", "pantano", "praca", "abismo", "gruta", "dunas", "pedreira", "pico", "bosque", "vulcao", "geleira", "cidadela")
    assert set(places) == set(petdefense.event_places()) and H.LEVELS == (60, 120, 400)
    # a terça, a manhã de 09/12 e as salas da semana leem o banco de produção: ficam de fora
    res = H.conferir(list(places), 8, H.LEVELS, skip=("terca", "manha", "semana"))
    failed = {k: [r for r in rows if not r[6]] for k, rows in res.items()}
    assert not any(failed.values()), {k: v for k, v in failed.items() if v}


def test_the_targets_run_on_the_real_tree_and_the_old_kit_stays_for_the_mechanisms():
    """A régua dos alvos mede o bichinho da árvore de verdade de cada nível (`petskills.tree_kit`), com os itens da faixa da
    arena, e o tanque dela provoca desde o 60 (o jeito de vários chefões é "a favor de quem provoca"). Sem nível, o kit de antes
    (`BUILD_KITS`), que os testes de cada mecanismo usam. Cada exceção diz o tipo e o porquê."""
    from scripts import bichinho_chefoes_alvos as A
    old = H.pets_for("vulcao")
    for level in H.LEVELS:
        tank, golpe, arcano = H.pets_for("vulcao", level)[:3]
        assert tank["taunt"] > 0 and golpe["dmg"] > arcano["dmg"] and arcano["splash"] > golpe["splash"]
    assert H.pets_for("vulcao", 400)[1]["dmg"] > H.pets_for("vulcao", 60)[1]["dmg"] and old[0]["taunt"] > 0
    for key in A.ALVOS:
        for level in H.LEVELS:
            rows = A.alvos(key, level)
            assert all(exc is None or exc.tipo in ("furia", "aceito", "aberto") and exc.porque for *_, exc in rows)
            assert any(r[2] == "dano" for r in rows) or not A.petskills.ON  # a faixa da dificuldade em cada nível
        assert all(r[5] is None for r in A.alvos(key, None))  # a régua de antes não tem exceção de nível


def test_the_boss_life_makes_up_for_the_claw_in_every_context_and_only_goes_up(tmp_path):
    """A garra no ritmo do centro (11/12/2026) soltou mais poderes contra os chefões, e o dono: "ok na subida da vida se for pra
    compensar a dificuldade e manter como tava, o mesmo vale pra todo lugar". Cada chefão de evento tem a vida dele
    (`EVENT_HP_K`: a Gosmatriz e a Sombra pedem mais), e ela nasce assim quando ninguém bateu ainda; a Rainha, o covil e a
    Reunião sobem a escala deles. Nenhuma vida desce: a compensação devolve a dificuldade, nunca a deixa mais fácil."""
    keys = {b["key"] for b in petdefense.BOSSES.values()}
    assert set(petdefense.EVENT_HP_K) == keys and all(1.0 < k < 1.2 for k in petdefense.EVENT_HP_K.values())
    # as que mais pedem: a área limpa a ninhada da Gosmatriz, e os poderes espantam a Sombra da refeição (desde o pacote 1, 15/12,
    # a Sombra um pouco mais: a Lança atravessa a guarda dela)
    assert set(sorted(petdefense.EVENT_HP_K, key=petdefense.EVENT_HP_K.get)[-2:]) == {"reigosma", "sombra"}
    for place, b in petdefense.BOSSES.items():
        assert petdefense.event_hp(place) == pytest.approx(petdefense.BOSS_HP * petdefense.EVENT_HP_K[b["key"]])
    assert petdefense.event_hp(None) == petdefense.BOSS_HP  # sem lugar, a vida de sempre
    con = db.connect(tmp_path / "chefoes.db")
    fresh = petdefense.boss_life(con, {"slot": 77, "place": "gruta", **petdefense.BOSSES["gruta"]})
    assert fresh["hp"] == fresh["hp_max"] == pytest.approx(petdefense.event_hp("gruta"))
    assert petlair.QUEEN_POINTS > 1_070 and R.LAIR_DPS > 22.8 and R.HP_UNIT > 6_700_000  # as escalas de antes da garra


def head_fight(place: str, pets: list[dict], cap: float = 600.0, salt: str = "cabeca", **kw) -> dict:
    """A cabeça nova da Rainha na forma de `place`: presa (`fresh`) até a resposta, no máximo `cap` segundos da rodada."""
    spec = petdefense.BOSSES[place]
    el = spec.get("element")
    ev = R.solo_event(place, {"keys": []}, 1, False, None, [el, cap] if el else None) | {"fresh": cap}  # o golpe do evento: a régua é do nível 60
    bros, me = H.brothers(place, "evento")
    return R.fight(pets, [me] * len(pets), [False] * len(pets), bros, salt, 1.0, record=True, event=ev, **kw)


def answerers(place: str, pets: list[dict]) -> list[dict]:
    """A sala sem quem dá a resposta do momento de `place` (o tanque, quem vence o elemento, o golpe firme, o arcano)."""
    mo = petdefense.MOMENTS[petdefense.BOSSES[place]["key"]]
    el = petdefense.BOSSES[place].get("element")
    drop = {"tanque": lambda p: p.get("taunt"), "elemento": lambda p: el and pet.edge(p["element"], el) > 0,
            "golpe": lambda p: p.get("disrupt"), "arcano": lambda p: p["every"] <= 2, "grupo": lambda p: False}[mo["answer"]]
    return [p for p in pets if not drop(p)]


def test_every_moment_ends_on_its_answer_in_the_free_fight():
    """Os doze momentos acabam pela resposta (12/12/2026, o dono: a cabeça nova da Rainha só cansa com ela, e "não gosto de
    algo exclusivo em algum lugar"): cada um tem o fim dele (`end`), que a luta solta conta (`END_COUNT`), e o texto diz qual."""
    for key, mo in petdefense.MOMENTS.items():
        assert set(mo["end"]) & set(R.END_COUNT), key
        assert petdefense.moment_end(key), key
    assert petdefense.moment_end("kraken") == "dois combos" and petdefense.moment_end("saporei") == "o ataque do momento em quem provoca"


def test_the_new_queen_head_stays_caught_in_the_moment_until_the_answer_and_then_is_exposed(monkeypatch):
    """A cabeça nova (12/12/2026): presa no momento do filho dela, um atrás do outro e imune ao elemento dela, e só cansa
    quando o time dá a resposta daquele momento; bater muito não a abre. Com a resposta na sala, cada uma das doze abre na
    rodada; sem ela, fica presa a rodada inteira. Aberta, o momento volta ao ritmo de sempre (o da lore, nos três em que ele é
    o golpe da lore) e a imunidade sai."""
    monkeypatch.setattr(petpower, "COMBO_CHANCE", 1.0)  # o combo do grupo sai sempre: o teste não depende da sorte dele
    for place, spec in petdefense.BOSSES.items():
        pets = H.pets_for(place)
        res = head_fight(place, pets, salt=f"cabeca:{place}")
        moments = res["replay"]["moments"]
        assert res["opened"] is not None and res["opened"] < 60, place
        assert res["replay"]["opened"] == round(res["opened"], 1)
        first = [m for m in moments if m[0] <= res["opened"]]
        assert first[0][0] <= R.DT * 2 and first[-1][2] == "resposta", place  # começa presa, e a resposta a abre
        assert all(b[0] - a[1] <= R.DT * 1.5 for a, b in zip(first, first[1:])), place  # sem descanso entre um e outro
        after = [m for m in moments if m[0] > res["opened"]]
        if spec["key"] in R.LORE_MOMENT:
            assert not after, place  # aberta, o momento dela é o golpe da lore
        else:
            assert all(b[0] - a[0] >= petdefense.MOMENT_EVERY - 1e-6 for a, b in zip(moments[len(first) - 1:], after)), place
    for place in ("bosque", "dunas", "geleira", "pico", "vulcao", "cidadela", "abismo"):  # sem quem responde, presa a rodada toda
        res = head_fight(place, answerers(place, H.pets_for(place)), salt=f"sem:{place}")
        assert res["opened"] is None and all(m[2] == "tempo" for m in res["replay"]["moments"]), place
        assert res["replay"]["moments"][-1][1] >= petdefense.LEVEL_TIME - 15, place
    monkeypatch.setattr(petpower, "COMBO_CHANCE", 0.0)
    for place in ("praia", "pedreira"):  # o grupo: sem combo, a casca e a tinta seguram
        assert head_fight(place, H.pets_for(place), salt=f"sem:{place}")["opened"] is None, place


def test_the_queen_head_immunity_lasts_until_the_answer_and_the_cap_frees_her_anyway():
    """A imunidade da cabeça nova vale enquanto ela está presa: depois da resposta, o elemento dela fere; e o teto (os 20
    minutos da fase, aqui o segundo `cap` da rodada) a solta mesmo sem resposta."""
    place = "dunas"  # o Escorpião (Brasa): a resposta é quem vence a Brasa
    el = petdefense.BOSSES[place]["element"]
    same = [dict(p, element=el, element2=None) for p in H.pets_for(place)[:3]]  # todos da Brasa: imunes a ela
    caught = head_fight(place, same, salt="teto")
    capped = head_fight(place, same, cap=40.0, salt="teto")  # o teto no segundo 40: dali em diante, exposta
    dealt = lambda r: sum(sum(p["dealt"]) for p in r["pets"])  # noqa: E731
    assert caught["opened"] is None and capped["opened"] is None
    assert dealt(caught) < .02 * dealt(capped)  # presa e imune, só os espinhos do tanque entram
    assert all(m[0] >= 40 - 10 for m in capped["replay"]["moments"][1:] if m[0] > 40) and capped["replay"]["moments"][-1][2] == "tempo"
    mixed = same + [H.pets_for(place)[3]]  # com quem vence a Brasa, ela abre, e a Brasa passa a ferir
    res = head_fight(place, mixed, salt="aberta")
    assert res["opened"] is not None
    brasa = [s for s in res["replay"]["shots"] if s[1] < 3 and s[4] > 0]
    assert brasa and min(s[0] for s in brasa) >= res["opened"] - 1e-6


# --- o pacote 1 do motor único (15/12/2026): o bichinho contra o chefão segue a regra da arena ------------------------------

def test_the_crit_against_the_boss_follows_the_arena_bands_and_the_piercing_crit_goes_through_the_shell(monkeypatch):
    """O crítico contra o chefão é o da arena (o pacote 1 do motor único, o dono: "Ok", 14/12/2026): as faixas de
    `petpower.crit` (era o bruto até 75%) e o crítico que atravessa (o lendário, a Ponta da Lança), que passa pela defesa e pela
    guarda do chefão como passa pelas do bichinho na arena. A carapaça do Escorpião segura o golpe; o crítico que atravessa a
    racha."""
    monkeypatch.setattr(petdefense, "MOMENTS", {})
    golpe = dict(H.pets_for("dunas")[1], crit=1.0)
    plain = boss_fight("dunas", "evento", [dict(golpe, pierce=0.0)], "fresta")
    pierced = boss_fight("dunas", "evento", [dict(golpe, pierce=.5)], "fresta")
    assert sum(pierced["pets"][0]["dealt"]) > 1.3 * sum(plain["pets"][0]["dealt"])


def test_the_second_element_counts_on_the_wheel_against_the_boss_like_in_the_arena(monkeypatch):
    """A roda contra o chefão é a da arena (o pacote 1): o segundo elemento que vence o do chefão soma o dele (`petarena.edge`,
    5%). Antes, só o primeiro contava. A roda é a dos bichinhos (1,08 e 0,93), não a dos monstrinhos da defesa."""
    monkeypatch.setattr(petdefense, "MOMENTS", {})
    golpe = H.pets_for("vulcao")[1]
    assert pet.edge(golpe["element"], "brasa") == 0 and pet.edge("mare", "brasa") > 0
    alone = boss_fight("vulcao", "evento", [dict(golpe, element2=None)], "segundo")
    paired = boss_fight("vulcao", "evento", [dict(golpe, element2="mare")], "segundo")
    assert sum(paired["pets"][0]["dealt"]) / sum(alone["pets"][0]["dealt"]) == pytest.approx(1.05, rel=.01)


def test_the_hit_against_the_boss_is_the_arena_hit(monkeypatch):
    """Três regras de acerto viram uma (o pacote 1): contra o chefão, a da arena (`petarena.aim`), a destreza contra a
    velocidade de quem leva e o erro de longe da metade do alcance até a ponta (até 15 pontos). Antes, contra o chefão, o erro
    de longe ia a 30% e multiplicava. A tinta do Kraken segue por cima (o jeito dele)."""
    base = petarena.hit_chance(60.0, R.BOSS_VEL)
    assert petarena.aim(60.0, R.BOSS_VEL, 10.0, 20.0) == pytest.approx(base)  # até a metade do alcance, nada
    assert petarena.aim(60.0, R.BOSS_VEL, 20.0, 20.0) == pytest.approx(base - petarena.FAR_MISS / 2)  # na ponta
    assert petarena.aim(60.0, R.BOSS_VEL, 20.0, 20.0, held=True) == pytest.approx(.95)  # preso ou tonto não se esquiva
    seen = []
    real = petarena.aim
    monkeypatch.setattr(petarena, "aim", lambda *a, **k: seen.append(a) or real(*a, **k))
    boss_fight("vulcao", "evento", [H.pets_for("vulcao")[1]], "mira")
    assert seen and all(a[1] == R.BOSS_VEL for a in seen)


def test_the_hit_against_the_boss_has_the_arena_luck(monkeypatch):
    """A sorte no dano do golpe contra o chefão é a da arena (o pacote 1): de 0,85 a 1,15 vez, sorteada a cada golpe que acerta
    (o poder não tem sorte, como na arena). Sem ela, todo golpe sem crítico tirava o mesmo."""
    monkeypatch.setattr(petdefense, "MOMENTS", {})
    golpe = dict(H.pets_for("vulcao")[1], crit=0.0, every=99, gain=0.0, double=0.0, bleed=0.0)
    res = boss_fight("vulcao", "evento", [golpe], "sorte")
    hits = [s[4] for s in res["replay"]["shots"] if s[1] == 0 and s[3] == 0 and s[4] > 0]
    assert len(hits) > 20 and min(hits) >= golpe["dmg"] * .85 - 1 and max(hits) <= golpe["dmg"] * 1.15 + 1
    assert max(hits) - min(hits) > golpe["dmg"] * .15


def test_turning_the_v2_on_keeps_the_same_pet_in_the_ruler(sem_v2):
    """Ligar a v2 não troca o bichinho da régua (21/12/2026): a ocasião entra na rede, e as ligações dela sorteiam à parte; antes,
    a mesma sorte das ligações sorteava as sementes dos itens, e o antes e depois media outro bichinho (o arcano +24% na régua dos
    chefões só disso). E o talento que saiu vira o que o absorveu, como na conversão de cada árvore viva."""
    from scripts.arena_balance import BUILD_KITS, make
    _, before, items_before = make(13, element="fogo", level=60, build="sabio", gear=(30, "epico"), **BUILD_KITS["arcano"])
    sem_v2.enable()
    _, after, items_after = make(13, element="fogo", level=60, build="sabio", gear=(30, "epico"), **BUILD_KITS["arcano"])
    assert [i["seed"] for i in items_after] == [i["seed"] for i in items_before]
    old = {k: v for k, v in after["learned"].items() if not k.startswith("ocasiao>")}
    assert old == before["learned"]
    assert "brilho" in before["talents"] and "brilho" not in after["talents"]
    assert after["talents"].count("canalizar") == before["talents"].count("canalizar") + before["talents"].count("brilho")


def test_the_reunion_life_grows_only_with_the_v2_claw(sem_v2):
    """A garra da v2 (o poder sai pela garra) encurtava a terça de 08/12 refeita de 92% para 85% da noite; a vida dos irmãos sobe
    com ela (`HP_GARRA_V2`, a tensão do dono), e com a chave desligada a Reunião é a de antes."""
    pets = [dict(p) for p in H.pets_for("praca")[:3]]
    bros, me = H.brothers("praca", "reuniao")

    def pts() -> list[float]:
        res = R.fight(pets, [me] * 3, [False] * 3, [dict(b) for b in bros], "vida-v2", 1.0, length=1.0)
        return [b["pts"] for b in res["bros"]]

    before = pts()
    sem_v2.enable()
    assert R.HP_GARRA_V2 > 1.0
    assert pts() == pytest.approx([p / R.HP_GARRA_V2 for p in before])
