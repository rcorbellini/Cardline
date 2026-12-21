"""O comentário das réguas no PR (`scripts/ci/comentar.py`): a marca de cada régua, o texto, o PR que não toca no
bichinho e o artefato de um fork."""

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("comentar", ROOT / "scripts" / "ci" / "comentar.py")
comentar = importlib.util.module_from_spec(spec)
spec.loader.exec_module(comentar)


def test_the_comment_carries_the_mark_the_title_and_the_table_without_repeating_the_heading(monkeypatch):
    monkeypatch.setenv("GITHUB_REPOSITORY", "dono/repo")
    monkeypatch.setenv("GITHUB_RUN_ID", "7")
    text = comentar.body("defesa", "## 🛡️ Builds contra cada defesa\n\n| a | b |\n|---|---|\n| 1 | **2 → 3** |\n")
    assert text.startswith("<!-- cardline-regua:defesa -->\n### 🛡️ Builds contra cada defesa\n\n| a | b |")
    assert text.count("Builds contra cada defesa") == 1
    assert "https://github.com/dono/repo/actions/runs/7" in text


def test_the_comment_says_it_is_measuring_and_cuts_a_huge_table():
    assert "Medindo" in comentar.body("economia", None)
    huge = comentar.body("economia", "x" * (comentar.LIMIT + 5000))
    assert len(huge) < comentar.LIMIT + 1000 and "o resto está na rodada" in huge


def test_only_the_pet_the_rulers_and_the_pipeline_make_the_rulers_comment():
    for name in ("cardline/petdefense.py", "cardline/pet.py", "scripts/ci/reguas.py", "tests/numeros/economia.json",
                 ".github/workflows/testes.yml", "scripts/arena_balance.py", "scripts/bichinho_checklist.py"):
        assert comentar.TOUCH.match(name), name
    for name in ("cardline/overlay.py", "cardline/web/app.js", "tests/test_overlay.py", "README.md"):
        assert not comentar.TOUCH.match(name), name


def test_a_fork_artifact_posts_only_its_own_rulers_comment_with_no_mentions(tmp_path, monkeypatch, capsys):
    sent = []
    monkeypatch.setattr(comentar, "upsert", lambda repo, pr, token, key, text: sent.append((pr, key, text)) or "criado")
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    monkeypatch.setenv("GITHUB_REPOSITORY", "dono/repo")
    good = tmp_path / "covil.md"
    good.write_text(comentar.marker("covil") + "\n### tabela @alguem\n")
    monkeypatch.setattr(sys, "argv", ["comentar.py", "covil", "--arquivo", str(good), "--pr", "12", "--pronto"])
    assert comentar.main() == 0
    assert sent and sent[0][:2] == (12, "covil") and "@\u200balguem" in sent[0][2]
    other = tmp_path / "defesa.md"
    other.write_text(comentar.marker("covil") + "\nnão é a da defesa\n")
    monkeypatch.setattr(sys, "argv", ["comentar.py", "defesa", "--arquivo", str(other), "--pr", "12", "--pronto"])
    assert comentar.main() == 0
    assert len(sent) == 1 and "não é o comentário dessa régua" in capsys.readouterr().out


def test_a_failed_ruler_says_so_and_the_comment_is_kept_for_the_fork(tmp_path, monkeypatch):
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": {"number": 9}}))
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.setattr(comentar, "touches", lambda base="HEAD^1": True)
    keep = tmp_path / "guardados"
    monkeypatch.setattr(sys, "argv", ["comentar.py", "ruptura", "--arquivo", str(tmp_path / "nada.md"), "--falhou", "--guardar", str(keep)])
    assert comentar.main() == 0
    assert "não terminou" in (keep / "ruptura.md").read_text() and (keep / "pr.txt").read_text() == "9"


def test_a_ruler_with_no_change_leaves_no_comment_and_drops_the_old_one(tmp_path, monkeypatch):
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": {"number": 9}}))
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    monkeypatch.setenv("GITHUB_TOKEN", "t")
    monkeypatch.setenv("GITHUB_REPOSITORY", "dono/repo")
    monkeypatch.setattr(comentar, "touches", lambda base="HEAD^1": True)
    dropped, posted = [], []
    monkeypatch.setattr(comentar, "remove", lambda repo, pr, token, key: dropped.append((pr, key)) or "o comentário antigo saiu")
    monkeypatch.setattr(comentar, "upsert", lambda *a: posted.append(a) or "criado")
    monkeypatch.setattr(sys, "argv", ["comentar.py", "triangulo", "--arquivo", str(tmp_path / "nada.md")])
    assert comentar.main() == 0
    assert dropped == [(9, "triangulo")] and not posted


def test_only_the_changed_rows_reach_the_comment(tmp_path, monkeypatch, capsys):
    sys.path.insert(0, str(ROOT / "scripts" / "ci"))
    import resumo
    summary, comment = tmp_path / "resumo.md", tmp_path / "comentario.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    monkeypatch.setenv("CI_COMENTARIO", str(comment))
    resumo.write("a tabela inteira")
    assert summary.exists() and not comment.exists()
    resumo.write("a tabela inteira", "só o que mudou")
    assert comment.read_text() == "só o que mudou\n"
