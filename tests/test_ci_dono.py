"""O check "Aprovação do dono" (`scripts/ci/dono.py`): as áreas do CODEOWNERS, a etiqueta, quem a pôs e o push novo."""

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("dono", ROOT / "scripts" / "ci" / "dono.py")
dono = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dono)

RULES = dono.owners_file()


def test_the_owner_areas_come_from_the_codeowners_and_catch_the_picture_and_the_pipeline():
    owned = dono.touched(RULES, ["tests/numeros/premios.json", "scripts/ci/premios.py", ".github/workflows/testes.yml",
                                 "scripts/bichinho_checklist.py", "tests/conftest.py", "cardline/petlair.py",
                                 "tests/test_pet.py", "README.md"])
    assert set(owned) == {"tests/numeros/premios.json", "scripts/ci/premios.py", ".github/workflows/testes.yml",
                          "scripts/bichinho_checklist.py", "tests/conftest.py"}
    assert all(who == ["rcorbellini"] for who in owned.values())


def test_a_pr_out_of_the_owner_areas_passes_without_the_label():
    ok, why, drop = dono.decide({}, [], "opened", None)
    assert ok and not drop and "não precisa" in why


def test_a_pr_in_the_owner_areas_waits_for_the_label_from_an_owner():
    owned = {"tests/numeros/premios.json": ["rcorbellini"]}
    assert dono.decide(owned, [], "opened", None)[0] is False
    ok, why, _ = dono.decide(owned, [dono.LABEL], "labeled", "alguem")
    assert not ok and "não é dono" in why
    assert dono.decide(owned, [dono.LABEL], "labeled", "rcorbellini")[0] is True


def test_a_new_push_after_the_label_drops_the_approval():
    owned = {"scripts/ci/numeros.py": ["rcorbellini"]}
    ok, why, drop = dono.decide(owned, [dono.LABEL], "synchronize", "rcorbellini")
    assert not ok and drop and "push novo" in why


def test_the_patterns_follow_the_codeowners_rules():
    assert dono.matches("/tests/numeros/", "tests/numeros/x.json")
    assert not dono.matches("/tests/numeros/", "old/tests/numeros/x.json")
    assert dono.matches("/scripts/bichinho_checklist.py", "scripts/bichinho_checklist.py")
    assert not dono.matches("/scripts/bichinho_checklist.py", "scripts/bichinho_checklist.py.bak")
    assert dono.matches("*.lock", "deep/uv.lock")
