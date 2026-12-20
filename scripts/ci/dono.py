"""O check "Aprovação do dono": vermelho em todo PR que mexe numa área do dono (o `.github/CODEOWNERS`) até o dono pôr a
etiqueta `dono-aprovou`.

O buraco que o PR #10 mostrou (20/12/2026): o GitHub não deixa ninguém aprovar o próprio PR, e os PRs das sessões saem
da conta do dono. A exigência do CODEOWNERS não segura esses PRs, e só a regra escrita no CLAUDE.md impedia o merge. A
etiqueta faz o papel da aprovação, e o check vira obrigatório na proteção da main.

As regras:

- o PR que não toca em nenhum caminho do CODEOWNERS passa;
- o que toca fica vermelho até a etiqueta `dono-aprovou`, posta por um dos donos do CODEOWNERS (o histórico do PR diz quem
  pôs a última);
- um push novo depois da etiqueta tira a etiqueta: o que o dono aprovou não é mais o que está no PR.

Roda pelo `pull_request_target` (`.github/workflows/dono.yml`), com o código e o CODEOWNERS da main: o PR não muda as
regras que o julgam. Não roda nada do PR; só lê a lista de arquivos e as etiquetas pela API.
"""

from __future__ import annotations

import fnmatch
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

LABEL = "dono-aprovou"
ROOT = Path(__file__).resolve().parents[2]


def owners_file(path: Path = ROOT / ".github" / "CODEOWNERS") -> list[tuple[str, list[str]]]:
    """As linhas do CODEOWNERS: (o padrão, os donos sem o @)."""
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        pattern, *who = line.split()
        out.append((pattern, [w.lstrip("@").lower() for w in who if w.startswith("@")]))
    return out


def matches(pattern: str, name: str) -> bool:
    """O caminho cai no padrão do CODEOWNERS? A pasta (`/tests/numeros/`) pega tudo dentro dela; o resto é o arquivo ou o
    glob, a partir da raiz quando começa com `/`, em qualquer lugar quando não."""
    anchored = pattern.startswith("/")
    p = pattern.lstrip("/")
    if p.endswith("/"):
        return name.startswith(p) if anchored else (name.startswith(p) or f"/{p}" in f"/{name}")
    if anchored:
        return name == p or fnmatch.fnmatchcase(name, p) or name.startswith(p + "/")
    return fnmatch.fnmatchcase(name, p) or fnmatch.fnmatchcase(name.rsplit("/", 1)[-1], p)


def touched(rules: list[tuple[str, list[str]]], files: list[str]) -> dict[str, list[str]]:
    """Os arquivos do PR que caem numa área do dono, com os donos de cada um (a última linha que casa vale, como no GitHub)."""
    out = {}
    for name in files:
        who = None
        for pattern, owners in rules:
            if matches(pattern, name):
                who = owners
        if who:
            out[name] = who
    return out


def decide(owned: dict[str, list[str]], labels: list[str], action: str, labeler: str | None) -> tuple[bool, str, bool]:
    """O veredito: (passa?, o porquê, tirar a etiqueta?)."""
    if not owned:
        return True, "O PR não mexe em nenhuma área do dono: não precisa da aprovação.", False
    owners = sorted({o for who in owned.values() for o in who})
    has = LABEL in labels
    if has and action == "synchronize":
        again = (f"Chegou um push novo depois da etiqueta `{LABEL}`: o que foi aprovado mudou. A etiqueta saiu; o dono "
                 f"revisa de novo e põe outra vez.")
        return False, again, True
    if not has:
        return False, f"O PR mexe em área do dono ({', '.join('@' + o for o in owners)}). Ele revisa e põe a etiqueta `{LABEL}`.", False
    if (labeler or "").lower() not in owners:
        return False, f"A etiqueta `{LABEL}` foi posta por @{labeler}, que não é dono dessas áreas. Só um dono aprova.", False
    return True, f"Aprovado por @{labeler} com a etiqueta `{LABEL}`.", False


def _api(method: str, path: str, token: str):
    req = urllib.request.Request(f"https://api.github.com{path}", method=method,
                                 headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                                          "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "cardline-esteira"})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read()
        return json.loads(body) if body else None


def _pages(path: str, token: str, limit: int = 30) -> list:
    out = []
    for page in range(1, limit + 1):
        got = _api("GET", f"{path}{'&' if '?' in path else '?'}per_page=100&page={page}", token)
        out += got
        if len(got) < 100:
            break
    return out


def main() -> int:
    with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as f:
        event = json.load(f)
    pr, repo, token = event["pull_request"], os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"]
    n = pr["number"]
    files = []
    for f in _pages(f"/repos/{repo}/pulls/{n}/files", token):
        files.append(f["filename"])
        if f.get("previous_filename"):  # mover um arquivo para fora da área também é mexer nela
            files.append(f["previous_filename"])
    owned = touched(owners_file(), files)
    labels = [lb["name"] for lb in pr.get("labels", [])]
    labeler = None
    if LABEL in labels:
        events = _pages(f"/repos/{repo}/issues/{n}/events", token)
        marks = [e for e in events if e.get("event") == "labeled" and (e.get("label") or {}).get("name") == LABEL]
        labeler = (marks[-1].get("actor") or {}).get("login") if marks else None
    ok, why, drop = decide(owned, labels, event.get("action", ""), labeler)
    if drop:
        try:
            _api("DELETE", f"/repos/{repo}/issues/{n}/labels/{urllib.parse.quote(LABEL)}", token)
        except urllib.error.HTTPError as e:
            why += f" (Não deu para tirar a etiqueta: {e.code}. Tire à mão.)"
    lines = [f"### {'✅' if ok else '⏳'} Aprovação do dono", "", why]
    if owned:
        lines += ["", "Os arquivos em área do dono:", ""] + [f"- `{name}`" for name in sorted(owned)[:40]]
        if len(owned) > 40:
            lines.append(f"- e mais {len(owned) - 40}")
    text = "\n".join(lines) + "\n"
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(text)
    print(text)
    if not ok:
        print(f"::error title=Aprovação do dono::{why}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
