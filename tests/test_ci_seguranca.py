"""As travas do que roda no PC da produção (pedido do dono, 21/12/2026: "esses scripts são perigosos por questão de
segurança"): só a esteira Publicar usa o runner da casa, a trava do runner aceita só ela, as esteiras que rodam com o
código da main nunca baixam o código do PR, e a publicação é área do dono."""

import importlib.util
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = sorted((ROOT / ".github" / "workflows").glob("*.yml"))
GUARD = ROOT / "deploy" / "runner-guard.sh"
spec = importlib.util.spec_from_file_location("dono", ROOT / "scripts" / "ci" / "dono.py")
dono = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dono)


def test_only_the_publish_pipeline_asks_for_the_production_runner():
    users = [w.name for w in WORKFLOWS if re.search(r"self-hosted|cardline-deploy", w.read_text(encoding="utf-8"))]
    assert users == ["publicar.yml"], f"Só a esteira Publicar roda no PC da produção; pedem o runner: {users}"


def test_the_publish_pipeline_starts_only_from_an_issue_and_checks_out_main():
    text = (ROOT / ".github" / "workflows" / "publicar.yml").read_text(encoding="utf-8")
    on = re.search(r"^on:\n((?:  .*\n)+)", text, re.MULTILINE).group(1)
    assert re.findall(r"^  (\w+):", on, re.MULTILINE) == ["issues"]
    assert "ref: main" in text and "persist-credentials: false" in text
    assert "github.event.issue.user.login == 'rcorbellini'" in text


def test_the_runner_guard_lets_only_the_publish_pipeline_of_main_run():
    def run(repo, event, workflow, ref):
        env = {"PATH": "/usr/bin:/bin", "GITHUB_REPOSITORY": repo, "GITHUB_EVENT_NAME": event,
               "GITHUB_WORKFLOW_REF": workflow, "GITHUB_REF": ref}
        return subprocess.run(["bash", str(GUARD)], env=env, capture_output=True, text=True, check=False).returncode

    ok = "rcorbellini/Cardline/.github/workflows/publicar.yml@refs/heads/main"
    assert run("rcorbellini/Cardline", "issues", ok, "refs/heads/main") == 0
    assert run("rcorbellini/Cardline", "pull_request", ok, "refs/heads/main") == 1
    assert run("rcorbellini/Cardline", "issues", ok.replace("publicar.yml", "outra.yml"), "refs/heads/main") == 1
    assert run("rcorbellini/Cardline", "issues", ok.replace("refs/heads/main", "refs/heads/x"), "refs/heads/main") == 1
    assert run("outra/Cardline", "issues", ok, "refs/heads/main") == 1
    assert run("", "", "", "") == 1


def test_the_runner_service_points_the_hook_where_the_guard_is_installed():
    service = (ROOT / "deploy" / "github-runner.service").read_text(encoding="utf-8")
    assert "Environment=ACTIONS_RUNNER_HOOK_JOB_STARTED=%h/.config/cardline/runner-guard.sh" in service
    assert "~/.config/cardline/runner-guard.sh" in GUARD.read_text(encoding="utf-8")


def test_the_pipelines_that_run_with_main_code_never_check_out_the_pr():
    for w in WORKFLOWS:
        text = w.read_text(encoding="utf-8")
        if re.search(r"pull_request_target|workflow_run", text):
            assert not re.search(r"ref:\s*\$\{\{\s*github\.event\.(pull_request|workflow_run)\.head", text), w.name
            assert "github.head_ref" not in text, w.name


def test_the_publish_files_are_owner_areas():
    owned = dono.touched(dono.owners_file(), ["deploy/publicar.sh", "deploy/runner-guard.sh", "deploy/github-runner.service",
                                              ".github/workflows/publicar.yml", "cardline/server.py"])
    assert set(owned) == {"deploy/publicar.sh", "deploy/runner-guard.sh", "deploy/github-runner.service",
                          ".github/workflows/publicar.yml"}
