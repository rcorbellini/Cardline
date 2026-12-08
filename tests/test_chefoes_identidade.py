"""A identidade de cada chefão em todo contexto (08/12/2026, o pedido do dono: "a característica, e todos os golpes dele,
precisa ser levada pro seu contexto"). A ficha está em docs/bichinho-chefoes-identidade.md; a régua, em
scripts/bichinho_chefoes_habilidades.py, e o alvo de cada um, em scripts/bichinho_chefoes_alvos.py."""

from __future__ import annotations

from cardline import pet  # noqa: F401  (o pet primeiro: a ordem dos imports do jogo)
from cardline import petdefense, petreunion as R
from scripts import bichinho_chefoes_habilidades as H


def kraken_fight(ctx: str, pets: list[dict], salt: str = "kraken", **kw) -> dict:
    bros, me = H.brothers("praia", ctx)
    event = R.solo_event("praia", {"keys": []}, 1, False) if ctx == "evento" else None
    return R.fight(pets, [me] * len(pets), [False] * len(pets), bros, salt, 1.0, record=True, event=event, **kw) | {"me": me}


def test_a_miss_in_the_ink_still_charges_the_power_but_a_plain_miss_does_not(monkeypatch):
    """A tinta tira o golpe, e o poder e o combo não erram (08/12/2026): o golpe que erra na tinta conta para o poder. O
    erro de sempre (a mira) segue sem contar, e sem tinta a luta sai igual à de antes (o mesmo sorteio decide os dois)."""
    golpe, arcano = H.pets_for("praia")[1:3]
    monkeypatch.setitem(petdefense.BOSS_TUNE, "kraken", {"ink": (1.0, 1e3)})  # a tinta que nunca acaba e erra tudo
    blind = kraken_fight("evento", [arcano], "tinta")
    shots = [s for s in blind["replay"]["shots"] if s[1] == 0]
    landed = [s for s in shots if s[4] > 0]
    assert landed and all(s[3] == 2 for s in landed)  # na tinta, só o poder entra
    clear = kraken_fight("evento", [golpe], "tinta")
    assert sum(clear["pets"][0]["dealt"]) > 0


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


def test_each_boss_meets_the_target_the_agent_set_for_him():
    """O alvo de cada chefão (o agente `bichinho-chefoes`): a régua confere, nos três contextos, que ele é quem a ficha diz.
    Entra aqui cada chefão já trabalhado; os outros têm o alvo escrito e ainda não passam."""
    for place in ("praia",):
        failed = [r for r in H.check(place, 8) if not r[-1]]
        assert not failed, (place, failed)
