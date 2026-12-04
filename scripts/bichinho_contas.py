"""As contas sintéticas do bichinho: três contas que jogam como gente, cada uma com uma build e um elemento.

Quem joga com elas é o agente `bichinho-jogador` (`.claude/agents/`), só pelas rotas que a página usa
(`scripts/bichinho_jogar.py`). Este script só cria as contas e o token de acesso de cada uma (escopo `bichinho`,
um ano: o servidor recusa qualquer rota fora do jogo); o resto é jogo.

    uv run python scripts/bichinho_contas.py                 # cria (ou mostra) as três no cardline de verdade
    uv run python scripts/bichinho_contas.py --banco PASTA/data/cardline.db --url http://127.0.0.1:8775  # num de teste
    uv run python scripts/bichinho_contas.py --novo-token    # troca o token (o antigo para de valer)

As contas são do plano grátis, com nome e endereço de gente (para quem joga, são jogadores como os outros), perfil
aberto (os outros as veem no rancho) e fora dos rankings. O e-mail é de um domínio que não existe (`.invalid`): ninguém entra nelas pelo Google. O token de cada uma
fica em `data/bots/contas.json`, fora do git (`data/` nunca entra). O script não migra o banco: se o esquema estiver
atrás do código, ele para (publique antes).
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path

from cardline import auth, db

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / "data" / "bots" / "contas.json"
# a build de cada conta e o elemento que ela persegue (os que menos existem no rancho em 24/11/2026: folha, sombra e
# maré, cada um casado com a força que ele puxa no treino)
BOTS = {
    "tanque": {"name": "Lucas Andrade", "handle": "lucasandrade", "build": "tanque", "element": "folha",
               "why": "Folha puxa a vida: aguenta mais, que é o que o tanque quer."},
    "arcano": {"name": "Bianca Fontes", "handle": "biafontes", "build": "arcano", "element": "mare",
               "why": "Maré puxa a inteligência, a força do poder."},
    "golpe": {"name": "Caio Menezes", "handle": "caiomenezes", "build": "golpe", "element": "sombra",
              "why": "Sombra puxa a destreza, a do crítico."},
}


def email_of(key: str) -> str:
    return f"bot-{key}@bots.cardline.invalid"


TOKEN_NAME = "bichinho-jogador"
TOKEN_DAYS = 365


def create(con: sqlite3.Connection, new_token: bool, url: str, saved: dict) -> dict:
    out = {}
    for key, bot in BOTS.items():
        user = auth.by_email(con, email_of(key))
        if user is None:
            user = auth.upsert_user(con, email_of(key), bot["name"])
            auth.set_profile(con, user.id, public=True, ranked=False)
        if (user.name, user.handle) != (bot["name"], bot["handle"]):  # o nome e o endereço de gente (rodar de novo renomeia)
            auth.set_profile(con, user.id, handle=bot["handle"], name=bot["name"])
        user = auth.get_user(con, user.id)
        token = (saved.get(key) or {}).get("token")
        if new_token or not token or (found := auth.token_user(con, token)) is None or found[0].id != user.id:
            auth.end_session(con, token)  # o arquivo de antes guardava a sessão do cookie: ela para de valer
            with con:  # um token só por conta: o antigo sai
                con.execute("DELETE FROM api_tokens WHERE user_id = ? AND name = ?", (user.id, TOKEN_NAME))
            token, _ = auth.new_token(con, user.id, TOKEN_NAME, "bichinho", TOKEN_DAYS)
        out[key] = {"user_id": user.id, "handle": user.handle, "token": token, "url": url} | bot
    return out


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--banco", type=Path, default=ROOT / "data" / "cardline.db", help="o banco onde as contas nascem")
    p.add_argument("--url", default="http://127.0.0.1:8000", help="o servidor desse banco (onde o agente joga)")
    p.add_argument("--arquivo", type=Path, default=FILE, help="onde ficam os tokens (fora do git)")
    p.add_argument("--novo-token", action="store_true", help="troca o token das três")
    a = p.parse_args()
    raw = sqlite3.connect(f"file:{a.banco}?mode=ro", uri=True)
    version = raw.execute("PRAGMA user_version").fetchone()[0]
    raw.close()
    if version != db.SCHEMA_VERSION:
        raise SystemExit(f"O banco está no esquema {version} e o código no {db.SCHEMA_VERSION}. Publique antes (docs/operacao.md).")
    con = db.connect(a.banco)
    saved = json.loads(a.arquivo.read_text()) if a.arquivo.exists() else {}
    out = create(con, a.novo_token, a.url, saved)
    a.arquivo.parent.mkdir(parents=True, exist_ok=True)
    a.arquivo.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    a.arquivo.chmod(0o600)
    for key, bot in out.items():
        print(f"{key}: @{bot['handle']} (conta {bot['user_id']}), build {bot['build']}, elemento {bot['element']}")
    print(f"Tokens em {a.arquivo}.")


if __name__ == "__main__":
    main()
