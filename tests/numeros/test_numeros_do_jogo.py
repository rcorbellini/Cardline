"""Os números do jogo contra a fotografia guardada em `tests/numeros/` (o pedido do dono, 19/12/2026: mexer no balanceamento
ou na economia de qualquer recurso pede a aprovação dele).

Quebrou? O PR mudou um número ou uma fórmula do bichinho. Se foi de propósito, grave a fotografia nova
(`uv run python scripts/ci/numeros.py --gravar`): o arquivo novo pede a aprovação do dono no PR (o CODEOWNERS). Se não foi,
o PR mexeu no equilíbrio sem querer. As regras de cada fotografia estão em `scripts/ci/numeros.py`."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "ci"))

import numeros  # noqa: E402

NOW = numeros.current()
WHAT = {
    "balanceamento": "as constantes da luta e da progressão",
    "economia": "as constantes do que entra e sai (moedas, pó, itens, baús, prêmios e preços)",
    "fichas": "a ficha do lutador das três builds da régua da arena, em cada faixa e em cada perfil",
    "premios": "o que cada prêmio paga em pontos fixos (o covil por grau e parte do dano, quem ajuda, a Rainha da Reunião, a Noite, a liga e o chefão de evento)",
    "recursos": "a lista dos recursos do jogo (os catálogos e as chaves que o código dá e tira): recurso novo pede a autorização do dono",
    "eventos": "a lista dos eventos do jogo (os tipos, os chefões, o que roda sozinho e a semana do calendário): evento novo pede a autorização do dono",
    "efeitos": "o que cada item faz no bichinho e quanto cada necessidade cai com o tempo",
}


@pytest.mark.parametrize("name", list(WHAT))
def test_the_numbers_of_the_game_match_the_picture_the_owner_approved(name):
    diff = numeros.differences(numeros.stored(name), NOW[name])
    assert not diff, (
        f"Mudou {WHAT[name]} (tests/numeros/{name}.json):\n  " + "\n  ".join(diff)
        + "\nFoi de propósito? Grave com `uv run python scripts/ci/numeros.py --gravar`: a fotografia nova pede a aprovação"
          " do dono no PR.")
