"""O comentário de cada régua no PR: os números da main contra o PR, no próprio PR, conforme cada régua termina.

O pedido do dono (19/12/2026): "os números do balanceamento, conforme ele vai fazendo os testes, dá pra pôr os comparativos
nos comentários? Lá nas actions fica ruim de acompanhar". Cada régua tem um comentário só no PR, marcado com a chave dela
(`<!-- cardline-regua:CHAVE -->`): o primeiro push cria, os seguintes trocam o texto no mesmo lugar. Desde 20/12/2026 (o
dono: "trazer pros comentários só o que alterou nos números"), o comentário só existe quando algum número mudou e traz só
as linhas que mudaram; o push que não muda mais nada tira o comentário antigo. A régua que falha avisa.

PR que não toca no bichinho nem na esteira não ganha comentário (as réguas só repetem a main). PR de um fork não tem o
token para comentar: o texto fica no artefato da rodada, e a esteira `comentarios.yml` comenta depois, sem rodar o código
do PR.

    python scripts/ci/comentar.py CHAVE --medindo            # o aviso de que a régua começou
    python scripts/ci/comentar.py CHAVE --arquivo texto.md    # a tabela, quando a régua termina (--falhou: o aviso do erro)
    python scripts/ci/comentar.py CHAVE --arquivo texto.md --pr 12   # da esteira dos forks
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request

KEYS = {"areas": "📸 A fotografia dos números", "triangulo": "🔺 O triângulo das builds na arena",
        "defesa": "🛡️ Builds contra cada defesa", "covil": "🕳️ Builds contra cada chefão do covil",
        "chefoes": "👑 A força de cada chefão", "alvos": "🎯 O jeito de cada chefão nos níveis 60, 120 e 400",
        "ruptura": "🌀 Builds na Grande Ruptura",
        "economia": "💰 A economia de cada recurso", "jeito": "🧠 O jeito da Rede Neural v2"}
# o que faz a régua valer: o código do bichinho, as réguas e a esteira, a fotografia dos números
TOUCH = re.compile(r"^(cardline/pet\w*\.py|scripts/ci/|scripts/arena_balance\.py|scripts/bichinho_\w+\.py|tests/numeros/|\.github/)")
LIMIT = 60_000  # o GitHub aceita até 65.536 caracteres num comentário


def marker(key: str) -> str:
    return f"<!-- cardline-regua:{key} -->"


def touches(base: str = "HEAD^1") -> bool:
    """Se o PR mexe no bichinho, nas réguas ou na esteira (no checkout do PR, o primeiro pai é a main)."""
    try:
        names = subprocess.run(["git", "diff", "--name-only", base, "HEAD"], capture_output=True, text=True, check=True).stdout.split()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return True  # sem saber, comenta
    return any(TOUCH.match(n) for n in names)


def body(key: str, text: str | None) -> str:
    run = os.environ.get("GITHUB_SERVER_URL", "https://github.com"), os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GITHUB_RUN_ID", "")
    link = f"{run[0]}/{run[1]}/actions/runs/{run[2]}" if run[1] and run[2] else ""
    head = f"### {KEYS[key]}"
    if text is None:
        main = "⏳ Medindo a main de antes e o PR. A tabela aparece aqui quando a régua terminar."
    else:
        main = text.strip()
        if len(main) > LIMIT:
            main = main[:LIMIT] + "\n\n…(o resto está na rodada da esteira)"
        # o título que o script escreve no resumo já é o da régua: tira para não repetir
        main = re.sub(r"^#{1,3} .*\n+", "", main, count=1)
    foot = f"\n\n<sub>A rodada da esteira: {link}</sub>" if link else ""
    return f"{marker(key)}\n{head}\n\n{main}{foot}\n"


def _api(method: str, url: str, token: str, data: dict | None = None):
    req = urllib.request.Request(url, method=method, data=json.dumps(data).encode() if data is not None else None,
                                 headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                                          "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "cardline-esteira"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read() or b"null")


def upsert(repo: str, pr: int, token: str, key: str, text: str) -> str:
    """Cria o comentário da régua ou troca o texto do que já existe (achado pela marca). Devolve o que fez."""
    api = f"https://api.github.com/repos/{repo}"
    page = 1
    while True:
        comments = _api("GET", f"{api}/issues/{pr}/comments?per_page=100&page={page}", token)
        for c in comments:
            if c.get("body", "").startswith(marker(key)):
                if c["body"] == text:
                    return "igual"
                _api("PATCH", f"{api}/issues/comments/{c['id']}", token, {"body": text})
                return "trocado"
        if len(comments) < 100:
            break
        page += 1
    _api("POST", f"{api}/issues/{pr}/comments", token, {"body": text})
    return "criado"


def remove(repo: str, pr: int, token: str, key: str) -> str:
    """Tira o comentário da régua (achado pela marca), quando o push novo não muda mais nenhum número."""
    api = f"https://api.github.com/repos/{repo}"
    page = 1
    while True:
        comments = _api("GET", f"{api}/issues/{pr}/comments?per_page=100&page={page}", token)
        for c in comments:
            if c.get("body", "").startswith(marker(key)):
                _api("DELETE", f"{api}/issues/comments/{c['id']}", token)
                return "o comentário antigo saiu"
        if len(comments) < 100:
            return "não havia comentário"
        page += 1


def pr_number() -> int | None:
    path = os.environ.get("GITHUB_EVENT_PATH")
    if not path or not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        event = json.load(f)
    return (event.get("pull_request") or {}).get("number")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("chave", choices=sorted(KEYS))
    p.add_argument("--arquivo", help="o texto da régua (o mesmo do resumo da rodada)")
    p.add_argument("--medindo", action="store_true", help="só o aviso de que a régua começou")
    p.add_argument("--falhou", action="store_true", help="a régua não terminou (o passo dela falhou)")
    p.add_argument("--pr", type=int, help="o número do PR (a esteira dos forks); sem ele, o do evento")
    p.add_argument("--pronto", action="store_true", help="o arquivo já é o comentário inteiro (o artefato de um fork)")
    p.add_argument("--guardar", help="grava o comentário e o número do PR nesta pasta (o artefato para os forks)")
    a = p.parse_args()
    pr = a.pr or pr_number()
    if not pr:
        print("Não é um PR: sem comentário.")
        return 0
    if a.pr is None and not touches():
        print("O PR não mexe no bichinho, nas réguas nem na esteira: sem comentário.")
        return 0
    text = None
    if not a.medindo:
        if a.arquivo and os.path.exists(a.arquivo):
            with open(a.arquivo, encoding="utf-8") as f:
                text = f.read()
        elif a.falhou:
            text = "❌ A régua não terminou. O erro está na rodada da esteira."
        else:  # nenhum número mudou: sem comentário, e o de um push anterior (que tinha mudança) sai
            token, repo = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
            if token and repo and not a.pronto:
                try:
                    print(f"Nenhum número mudou: {remove(repo, pr, token, a.chave)}.")
                except urllib.error.HTTPError as e:
                    print(f"Nenhum número mudou; não deu para tirar o comentário antigo ({e.code}).")
            else:
                print("Nenhum número mudou: sem comentário.")
            return 0
    if a.pronto:  # o texto veio do artefato de um fork: só a marca dele, e nenhuma menção vira aviso a alguém
        if text is None or not text.startswith(marker(a.chave)):
            print("O artefato não é o comentário dessa régua.")
            return 0
        full = text[:LIMIT + 2000].replace("@", "@\u200b")
    else:
        full = body(a.chave, text)
    if a.guardar and text is not None:
        os.makedirs(a.guardar, exist_ok=True)
        with open(os.path.join(a.guardar, f"{a.chave}.md"), "w", encoding="utf-8") as f:
            f.write(full)
        with open(os.path.join(a.guardar, "pr.txt"), "w", encoding="utf-8") as f:
            f.write(str(pr))
    token, repo = os.environ.get("GITHUB_TOKEN"), os.environ.get("GITHUB_REPOSITORY")
    if not token or not repo:
        print("Sem o token da esteira: o comentário fica no artefato.")
        return 0
    try:
        print(f"Comentário {a.chave}: {upsert(repo, pr, token, a.chave, full)}.")
    except urllib.error.HTTPError as e:  # o PR de um fork não pode comentar: a esteira comentarios.yml comenta depois
        print(f"Não deu para comentar agora ({e.code}): o comentário fica no artefato.")
    return 0  # o comentário nunca derruba a régua


if __name__ == "__main__":
    sys.exit(main())
