"""Contas: entrar com o Google, sessões por cookie e compartilhamento só para ver.

No endereço público (https, `public_url`) a entrada é a de sempre: o botão leva à escolha da conta no Google, que
volta para /api/auth/google/callback (cliente OAuth do tipo "Aplicativo da Web", em data/google/web.json). Pelo IP
da rede de casa (http), o Google não aceita esse retorno, então a entrada é pelo fluxo de dispositivo, o mesmo da
conexão do YouTube e com o mesmo cliente: a página mostra um código para digitar em google.com/device. O Google
devolve o e-mail da conta; a sessão é um cookie.

Cada pipeline, carta, selado, atualização e histórico de valor tem dono. O que existia antes das contas (ou foi
criado pela linha de comando) fica com o administrador (`admin_email`, em data/config.toml). Compartilhar dá a
outro e-mail o direito de ver os dados de quem compartilhou, sem nenhuma ação.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import io
import json
import re
import secrets
import shutil
import unicodedata
import urllib.parse
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from . import db, youtube
from .config import Settings

SCOPE = "openid email profile"
USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
CALLBACK = "/api/auth/google/callback"
COOKIE = "cardline_sessao"
SESSION_DAYS = 30


@dataclass(frozen=True)
class User:
    id: int
    email: str
    name: str | None = None
    picture: str | None = None
    handle: str | None = None  # cardline.com.br/@handle
    public: bool = True  # perfil público (o padrão): qualquer um com o link vê (só ver)
    photo: bool = False  # a foto (picture) foi enviada no cardline, e não é a do Google


ANONYMOUS = User(0, "")  # quem abriu um perfil público sem entrar


@dataclass(frozen=True)
class Viewer:
    """Quem está usando a página (`user`) e de quem são os dados mostrados (`owner`: ele mesmo, ou quem
    compartilhou com ele; aí é só leitura)."""

    user: User
    owner: int
    scope: str | None = None  # veio de um token de acesso: só alcança o que o escopo dele cobre (TOKEN_SCOPES)

    @property
    def readonly(self) -> bool:
        return self.owner != self.user.id


CURRENT: ContextVar[Viewer | None] = ContextVar("cardline_viewer", default=None)
API_ACTION: ContextVar[bool] = ContextVar("cardline_api_action", default=False)  # um token mudando algo (não um GET)


@contextmanager
def idle():
    """O tempo jogando sozinho (a defesa que anda, o ciclo da Arena) dentro de uma requisição: o que ele grava não é ação
    de ninguém, nem quando a conta anda numa ação por token."""
    token = API_ACTION.set(False)
    try:
        yield
    finally:
        API_ACTION.reset(token)


def api_action_by(user_id: int) -> bool:
    """A requisição é uma ação de `user_id` por um token de acesso (POST, PATCH…: olhar com GET não conta). O diário do
    bichinho marca as linhas que ela grava nos bichinhos dele; nos de outra conta não, para ninguém ver quem joga por
    programa."""
    v = CURRENT.get()
    return API_ACTION.get() and v is not None and v.scope is not None and v.user.id == user_id


def _user(row) -> User:
    keys = row.keys()
    photo = row["photo"] if "photo" in keys else None
    return User(row["id"], row["email"], row["name"], photo or row["picture"], row["handle"] if "handle" in keys else None,
                bool(row["public"]) if "public" in keys else False, bool(photo))


def picture_of(row) -> str | None:
    """A foto de uma linha de `users`: a enviada no cardline vale mais que a do Google."""
    return _user(row).picture


RESERVED = {"admin", "api", "app", "cardline", "suporte", "ajuda", "contato", "login", "entrar", "sair", "perfil",
            "colecao", "pipelines", "sets", "resumo", "nova", "www", "root", "sistema"}
HANDLE = re.compile(r"[a-z0-9][a-z0-9_-]{2,29}")


def slug(text: str | None) -> str:
    plain = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")


def make_handle(con, name: str | None) -> str:
    """Um endereço livre a partir do primeiro nome ("Rafael Corbellini" → "rafael", "rafael2"...): nome curto leva o
    segundo junto ("Jô Ângelo" → "jo-angelo"); sem nome, "colecionador"."""
    parts = [p for p in (slug(w) for w in (name or "").split()) if p]
    base = parts[0] if parts else ""
    if len(base) < 3 and len(parts) > 1:
        base = f"{parts[0]}-{parts[1]}"
    base = base[:24].strip("-")
    if len(base) < 3:
        base = "colecionador"
    candidate, n = base, 1
    while candidate in RESERVED or con.execute("SELECT 1 FROM users WHERE handle = ? COLLATE NOCASE",
                                               (candidate,)).fetchone():
        n += 1
        candidate = f"{base}{n}"
    return candidate


def set_profile(con, user_id: int, handle: str | None = None, public: bool | None = None, name: str | None = None,
                ranked: bool | None = None) -> None:
    """Muda o endereço (validado e livre), o nome que aparece, se o perfil é público e/ou se aparece nos rankings. O
    perfil que fica público aceita os pedidos para seguir que esperavam (agora qualquer um segue na hora)."""
    with con:
        if name is not None:
            name = " ".join(name.split())
            if not name:
                raise ValueError("Escreva o nome que vai aparecer no seu perfil.")
            if len(name) > 60:
                raise ValueError("Use até 60 caracteres no nome.")
            con.execute("UPDATE users SET name = ?, name_edited = 1 WHERE id = ?", (name, user_id))
        if handle is not None:
            handle = handle.strip().lower().lstrip("@")
            if not HANDLE.fullmatch(handle):
                raise ValueError("Use de 3 a 30 letras minúsculas, números, - ou _, começando por letra ou número.")
            if handle in RESERVED:
                raise ValueError("Esse endereço é reservado; escolha outro.")
            taken = con.execute("SELECT id FROM users WHERE handle = ? COLLATE NOCASE", (handle,)).fetchone()
            if taken and taken[0] != user_id:
                raise ValueError("Esse endereço já é de outra pessoa; escolha outro.")
            con.execute("UPDATE users SET handle = ? WHERE id = ?", (handle, user_id))
        if public is not None:
            con.execute("UPDATE users SET public = ? WHERE id = ?", (int(public), user_id))
            if public:
                con.execute("UPDATE follows SET status = 'ok' WHERE followee_id = ? AND status = 'pending'", (user_id,))
        if ranked is not None:
            con.execute("UPDATE users SET ranked = ? WHERE id = ?", (int(ranked), user_id))


def prefs(con, user_id: int) -> dict:
    """As opções da última pipeline criada pela página (moeda, chaves e cores): a próxima já começa com elas."""
    row = con.execute("SELECT prefs FROM users WHERE id = ?", (user_id,)).fetchone()
    return json.loads(row["prefs"]) if row and row["prefs"] else {}


def save_prefs(con, user_id: int, values: dict) -> dict:
    """Guarda as opções usadas agora (as que não vieram ficam como estavam) e devolve todas."""
    merged = {**prefs(con, user_id), **values}
    with con:
        con.execute("UPDATE users SET prefs = ? WHERE id = ?", (json.dumps(merged), user_id))
    return merged


def by_handle(con, handle: str) -> User | None:
    row = con.execute("SELECT * FROM users WHERE handle = ? COLLATE NOCASE", (handle.strip().lstrip("@"),)).fetchone()
    return _user(row) if row else None


def is_public(con, user_id: int) -> bool:
    row = con.execute("SELECT public FROM users WHERE id = ?", (user_id,)).fetchone()
    return bool(row and row["public"])


def get_user(con, user_id: int) -> User | None:
    row = con.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    return _user(row) if row else None


def by_email(con, email: str) -> User | None:
    row = con.execute("SELECT * FROM users WHERE email = ?", (email.strip().lower(),)).fetchone()
    return _user(row) if row else None


def clean_name(name: str | None) -> str | None:
    """O nome que o Google manda, sem a repetição: com apelido ligado, ele vem "Nome (Apelido)", e quando os dois são
    iguais vira "Rafael Corbellini (Rafael Corbellini)". Apelido diferente fica."""
    if not name:
        return name
    m = re.fullmatch(r"\s*(.+?)\s*\((.+)\)\s*", name)
    return m.group(1) if m and m.group(1).casefold() == m.group(2).strip().casefold() else name.strip()


def upsert_user(con, email: str, name: str | None = None, picture: str | None = None) -> User:
    email = email.strip().lower()
    name = clean_name(name)
    with con:  # `public` e `ranked` explícitos: num banco migrado a coluna tem DEFAULT 0 (o SQLite não troca o padrão de uma coluna)
        con.execute("INSERT INTO users(email, name, picture, created_at, last_login, last_seen, public, ranked) VALUES (?, ?, ?, ?, ?, ?, 1, 1)"
                    " ON CONFLICT(email) DO UPDATE SET name = CASE WHEN name_edited = 1 THEN name ELSE COALESCE(excluded.name, name) END,"
                    " picture = COALESCE(excluded.picture, picture), last_login = excluded.last_login, last_seen = excluded.last_login",
                    (email, name, picture, db.now(), db.now(), db.now()))
        if con.execute("SELECT handle FROM users WHERE email = ?", (email,)).fetchone()[0] is None:
            con.execute("UPDATE users SET handle = ? WHERE email = ?", (make_handle(con, name), email))
    return by_email(con, email)


def admin(con, settings: Settings, create: bool = True) -> User | None:
    """O administrador: dono dos dados de antes das contas e quem mexe no catálogo (sets). Sem `admin_email`,
    é o primeiro que entrou."""
    if settings.admin_email:
        return by_email(con, settings.admin_email) or (upsert_user(con, settings.admin_email) if create else None)
    row = con.execute("SELECT * FROM users ORDER BY id LIMIT 1").fetchone()
    return _user(row) if row else None


def is_admin(con, settings: Settings, user: User) -> bool:
    """O administrador, só quando entrou pela página: um token de acesso nunca tem os poderes dele."""
    if (v := CURRENT.get()) is not None and v.scope is not None:
        return False
    boss = admin(con, settings, create=False)
    return boss is not None and boss.id == user.id


def adopt(con, settings: Settings) -> None:
    """O que não tem dono (de antes das contas, ou criado pela linha de comando) fica com o administrador,
    inclusive as credenciais do YouTube e do Instagram e os logos."""
    boss = admin(con, settings)
    if boss is None:
        return
    with con:
        con.execute("UPDATE runs SET user_id = ? WHERE user_id IS NULL", (boss.id,))
        for table in ("collection", "sealed"):  # o da pipeline de origem; à mão, o administrador
            con.execute(f"UPDATE {table} SET user_id = COALESCE((SELECT user_id FROM runs WHERE runs.id = {table}.run_id), ?)"
                        " WHERE user_id IS NULL", (boss.id,))
        con.execute("UPDATE jobs SET user_id = ? WHERE user_id IS NULL", (boss.id,))
        con.execute("UPDATE OR IGNORE user_values SET user_id = ? WHERE user_id = 0", (boss.id,))
        con.execute("DELETE FROM user_values WHERE user_id = 0")  # o mesmo dia já gravado na conta dele
    for service in ("youtube", "instagram"):
        old = settings.data_dir / service / "token.json"
        new = account_dir(settings, service, boss.id) / "token.json"
        if old.exists() and not new.exists():
            new.parent.mkdir(parents=True, exist_ok=True)
            old.replace(new)
    logos = settings.data_dir / "logos"
    if logos.is_dir():
        mine = account_dir(settings, "logos", boss.id)
        for f in logos.glob("*.png"):  # os logos de antes das contas
            mine.mkdir(parents=True, exist_ok=True)
            if not (mine / f.name).exists():
                shutil.move(str(f), mine / f.name)


def account_dir(settings: Settings, service: str, user_id: int | None) -> Path:
    """Pasta de um usuário dentro de data/<serviço> (tokens do YouTube e do Instagram, logos, a foto do perfil)."""
    base = settings.data_dir / service
    return base / f"u{user_id}" if user_id is not None else base


PHOTO_SIDE = 400  # a foto aparece com até ~100 px: 400 cobre as telas de alta densidade
PHOTO_NAME = re.compile(r"[0-9a-f]{16}\.webp")


def set_photo(con, settings: Settings, user_id: int, data: bytes) -> str:
    """Guarda a foto do perfil enviada no cardline e devolve o endereço dela. Fica quadrada (a página já manda
    recortada; o que vier diferente perde as sobras do centro), com PHOTO_SIDE de lado, em WebP, em data/fotos/u<id>.
    O nome vem do conteúdo: cada foto nova tem outro endereço, e o navegador pode guardá-la para sempre."""
    from PIL import Image, ImageOps

    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except Exception as e:  # noqa: BLE001 - qualquer arquivo que o Pillow não abre
        raise ValueError("O arquivo não parece ser uma imagem.") from e
    img = ImageOps.exif_transpose(img)  # a foto do celular deitada fica de pé
    if img.mode in ("RGBA", "LA", "P"):  # o transparente vira branco, não preto
        img = img.convert("RGBA")
        img = Image.alpha_composite(Image.new("RGBA", img.size, "white"), img)
    img = ImageOps.fit(img.convert("RGB"), (PHOTO_SIDE, PHOTO_SIDE), Image.LANCZOS)
    out = io.BytesIO()
    img.save(out, "WEBP", quality=86)
    name = hashlib.sha1(out.getvalue()).hexdigest()[:16] + ".webp"
    folder = account_dir(settings, "fotos", user_id)
    shutil.rmtree(folder, ignore_errors=True)  # só a foto atual fica guardada
    folder.mkdir(parents=True)
    (folder / name).write_bytes(out.getvalue())
    url = f"/fotos/{user_id}/{name}"
    with con:
        con.execute("UPDATE users SET photo = ? WHERE id = ?", (url, user_id))
    return url


def clear_photo(con, settings: Settings, user_id: int) -> None:
    """Apaga a foto enviada no cardline: volta a valer a do Google (ou a inicial do nome)."""
    shutil.rmtree(account_dir(settings, "fotos", user_id), ignore_errors=True)
    with con:
        con.execute("UPDATE users SET photo = NULL WHERE id = ?", (user_id,))


def photo_file(settings: Settings, user_id: int, name: str) -> Path | None:
    """O arquivo da foto `name` de uma conta, ou None (nome fora do padrão ou foto que já foi trocada)."""
    path = account_dir(settings, "fotos", user_id) / name
    return path if PHOTO_NAME.fullmatch(name) and path.is_file() else None


def allowed(con, settings: Settings, email: str) -> bool:
    """Quem pode entrar: o administrador, os e-mails liberados no config e quem recebeu um compartilhamento.
    Sem administrador ainda, o primeiro a entrar."""
    email = email.strip().lower()
    boss = admin(con, settings, create=False)
    if boss is None and not settings.admin_email:
        return True  # ninguém entrou ainda e não há administrador definido: o primeiro vira o administrador
    if email == (boss.email if boss else settings.admin_email.strip().lower()):
        return True
    open_to = {e.strip().lower() for e in settings.allowed_emails}
    if "*" in open_to or email in open_to:
        return True
    return con.execute("SELECT 1 FROM shares WHERE email = ?", (email,)).fetchone() is not None


# --- entrar (fluxo de dispositivo do Google) ---------------------------------------------------


def start_login(settings: Settings) -> dict:
    """Pede um código ao Google; o usuário abre `verification_url` e digita `user_code`."""
    cfg = youtube.client(settings)
    if cfg is None:
        raise LookupError("O cliente OAuth do Google ainda não foi configurado (veja o README).")
    code, _, payload = youtube._request("POST", youtube.DEVICE_URL, form={"client_id": cfg["client_id"], "scope": SCOPE})
    if code != 200:
        raise RuntimeError(f"O Google recusou o pedido de código: {youtube._message(payload)}")
    return payload  # device_code, user_code, verification_url, expires_in, interval


def poll_login(settings: Settings, device_code: str) -> dict | None:
    """Uma consulta ao Google: None enquanto espera; a conta (e-mail, nome, foto) quando autorizou."""
    cfg = youtube.client(settings)
    code, _, payload = youtube._request("POST", youtube.TOKEN_URL, form={
        "client_id": cfg["client_id"], "client_secret": cfg["client_secret"], "device_code": device_code,
        "grant_type": "urn:ietf:params:oauth:grant-type:device_code"})
    if code == 200:
        claims = id_claims(payload.get("id_token", ""))
        if not claims.get("email") and payload.get("access_token"):  # sem ID token: pergunta ao Google de quem é a conta
            status, _, info = youtube._request("GET", USERINFO_URL, headers={"Authorization": f"Bearer {payload['access_token']}"})
            claims = info if status == 200 else {}
        return _account(claims)
    error = payload.get("error")
    if error in ("authorization_pending", "slow_down"):
        return None
    if error == "access_denied":
        raise PermissionError("O Google negou a autorização. Se o app do Google Cloud estiver em teste, a sua conta "
                              "precisa estar na lista de usuários de teste.")
    if error == "expired_token":
        raise TimeoutError("O código expirou. Peça outro.")
    raise RuntimeError(f"O Google recusou a entrada: {youtube._message(payload)}")


def _account(claims: dict) -> dict:
    if not claims.get("email") or not claims.get("email_verified", True):
        raise RuntimeError("O Google não informou um e-mail verificado para esta conta.")
    return {"email": claims["email"].lower(), "name": claims.get("name"), "picture": claims.get("picture")}


# --- entrar pelo botão do Google (no endereço público, com https) -------------------------------


def web_client(settings: Settings) -> dict | None:
    """O cliente OAuth do tipo "Aplicativo da Web" (o do YouTube é de TV e não aceita o retorno para a página)."""
    return youtube._read(settings.data_dir / "google" / "web.json")


def save_web_client(settings: Settings, client_id: str, client_secret: str) -> None:
    client_id, client_secret = client_id.strip(), client_secret.strip()
    if not client_id.endswith(".apps.googleusercontent.com") or not client_secret:
        raise ValueError("Use o ID e a chave secreta de um cliente OAuth do Google (o ID termina em "
                         ".apps.googleusercontent.com).")
    youtube._write(settings.data_dir / "google" / "web.json", {"client_id": client_id, "client_secret": client_secret})


def redirect_uri(settings: Settings) -> str:
    """O endereço de retorno, que precisa estar cadastrado no cliente web do Google Cloud."""
    return settings.public_url.rstrip("/") + CALLBACK


def web_login_url(settings: Settings, state: str, verifier: str) -> str:
    """A página do Google para escolher a conta; volta para `redirect_uri` com um código (PKCE)."""
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    return AUTH_URL + "?" + urllib.parse.urlencode({
        "client_id": web_client(settings)["client_id"], "redirect_uri": redirect_uri(settings), "response_type": "code",
        "scope": SCOPE, "state": state, "code_challenge": challenge, "code_challenge_method": "S256",
        "prompt": "select_account"})


def finish_web_login(settings: Settings, code: str, verifier: str) -> dict:
    """Troca o código pela conta (e-mail, nome, foto)."""
    cfg = web_client(settings)
    status, _, payload = youtube._request("POST", youtube.TOKEN_URL, form={
        "client_id": cfg["client_id"], "client_secret": cfg["client_secret"], "code": code, "code_verifier": verifier,
        "grant_type": "authorization_code", "redirect_uri": redirect_uri(settings)})
    if status != 200:
        raise RuntimeError(f"O Google recusou a entrada: {youtube._message(payload)}")
    claims = id_claims(payload.get("id_token", ""))
    if claims.get("aud") != cfg["client_id"] or claims.get("iss") not in ("https://accounts.google.com", "accounts.google.com"):
        raise RuntimeError("A resposta do Google não é para este cardline.")
    return _account(claims)


def id_claims(id_token: str) -> dict:
    """O conteúdo do ID token. Ele vem direto do endpoint de token do Google, por HTTPS, então não precisa conferir
    a assinatura (é o que a documentação do Google diz para esse caso)."""
    try:
        part = id_token.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
    except (IndexError, ValueError):
        return {}


# --- sessões -----------------------------------------------------------------------------------


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_session(con, user_id: int) -> str:
    token = secrets.token_urlsafe(32)
    now = datetime.now().astimezone()
    with con:
        con.execute("INSERT INTO sessions(token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                    (_hash(token), user_id, now.isoformat(timespec="seconds"),
                     (now + timedelta(days=SESSION_DAYS)).isoformat(timespec="seconds")))
    return token


def session_user(con, token: str | None) -> User | None:
    """O dono da sessão, se ela existe e não venceu. Quem usa a página continua entrando: a validade se renova."""
    if not token:
        return None
    row = con.execute("SELECT s.expires_at, u.* FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token_hash = ?",
                      (_hash(token),)).fetchone()
    if row is None:
        return None
    now = datetime.now().astimezone()
    expires = datetime.fromisoformat(row["expires_at"])
    if expires < now:
        end_session(con, token)
        return None
    if expires - now < timedelta(days=SESSION_DAYS - 1):
        with con:
            con.execute("UPDATE sessions SET expires_at = ? WHERE token_hash = ?",
                        ((now + timedelta(days=SESSION_DAYS)).isoformat(timespec="seconds"), _hash(token)))
    if not row["last_seen"] or row["last_seen"] < (now - timedelta(minutes=5)).isoformat(timespec="seconds"):
        with con:  # o último acesso, no máximo de 5 em 5 minutos, para não gravar a cada requisição
            con.execute("UPDATE users SET last_seen = ? WHERE id = ?", (now.isoformat(timespec="seconds"), row["id"]))
    return _user(row)


def request_user(con, settings: Settings, token: str | None) -> User | None:
    """O usuário de uma requisição, pelo cookie da sessão (um ponto só, para os testes trocarem)."""
    return session_user(con, token)


def end_session(con, token: str | None) -> None:
    if token:
        with con:
            con.execute("DELETE FROM sessions WHERE token_hash = ?", (_hash(token),))


# --- tokens de acesso -----------------------------------------------------------------------------
# Um programa (um agente, um script) age pela pessoa com `Authorization: Bearer <token>`, só nas rotas do escopo.
# Diferente da sessão, o token não se renova com o uso, nunca chega à conta, aos compartilhamentos, ao admin nem a
# outro token, e só age na conta dele (sem o X-Cardline-Owner).

TOKEN_PREFIX = "cl_"  # reconhecível num vazamento (e pelos varredores de segredo)
TOKEN_SCOPES = {  # o escopo e as rotas que ele alcança, por lista do que pode: rota nova fica de fora até entrar aqui
    "bichinho": re.compile(r"/api/(pet(/[\w/-]*)?|pet-chat(/(mentions|[0-9]+(/items/[0-9]+)?))?|notifications(/read)?|ideas|bots/estado)"),
}
TOKEN_DAYS = (30, 90, 365)
TOKEN_LIMIT = 10  # por conta, contando os vencidos que ainda não foram removidos
TOKEN_NAME = 40


def _token_json(row, now: datetime) -> dict:
    return {"id": row["id"], "name": row["name"], "scope": row["scope"], "created_at": row["created_at"],
            "expires_at": row["expires_at"], "last_used": row["last_used"],
            "expired": datetime.fromisoformat(row["expires_at"]) < now}


def tokens(con, user_id: int) -> list[dict]:
    """Os tokens da conta, só o que ajuda a reconhecer cada um: o valor nunca volta."""
    now = datetime.now().astimezone()
    rows = con.execute("SELECT * FROM api_tokens WHERE user_id = ? ORDER BY id DESC", (user_id,)).fetchall()
    return [_token_json(r, now) for r in rows]


def new_token(con, user_id: int, name: str, scope: str, days: int) -> tuple[str, dict]:
    """Cria o token e devolve o valor (a única vez que ele aparece) com os dados dele."""
    name = " ".join((name or "").split())[:TOKEN_NAME]
    if not name:
        raise ValueError("Dê um nome ao token, para saber onde ele está em uso.")
    if scope not in TOKEN_SCOPES:
        raise ValueError("Esse escopo não existe.")
    if days not in TOKEN_DAYS:
        raise ValueError("A validade é de 30 dias, 90 dias ou 1 ano.")
    if con.execute("SELECT COUNT(*) FROM api_tokens WHERE user_id = ?", (user_id,)).fetchone()[0] >= TOKEN_LIMIT:
        raise ValueError(f"Você já tem {TOKEN_LIMIT} tokens. Revogue um que não usa mais para criar outro.")
    token = TOKEN_PREFIX + secrets.token_urlsafe(32)
    now = datetime.now().astimezone()
    with con:
        cur = con.execute("INSERT INTO api_tokens(user_id, name, token_hash, scope, created_at, expires_at)"
                          " VALUES (?, ?, ?, ?, ?, ?)",
                          (user_id, name, _hash(token), scope, now.isoformat(timespec="seconds"),
                           (now + timedelta(days=days)).isoformat(timespec="seconds")))
    row = con.execute("SELECT * FROM api_tokens WHERE id = ?", (cur.lastrowid,)).fetchone()
    return token, _token_json(row, now)


def revoke_token(con, user_id: int, token_id: int) -> bool:
    """Apaga o token: ele para de valer na hora. Só o dono revoga (o de outra conta é como se não existisse)."""
    with con:
        return con.execute("DELETE FROM api_tokens WHERE id = ? AND user_id = ?", (token_id, user_id)).rowcount > 0


def token_user(con, token: str | None) -> tuple[User, str] | None:
    """O dono e o escopo de um token válido (existe e não venceu), ou nada."""
    if not token or not token.startswith(TOKEN_PREFIX):
        return None
    row = con.execute("SELECT t.id AS token_id, t.scope, t.expires_at, t.last_used, u.* FROM api_tokens t"
                      " JOIN users u ON u.id = t.user_id WHERE t.token_hash = ?", (_hash(token),)).fetchone()
    now = datetime.now().astimezone()
    if row is None or datetime.fromisoformat(row["expires_at"]) < now:
        return None
    if not row["last_used"] or row["last_used"] < (now - timedelta(minutes=5)).isoformat(timespec="seconds"):
        with con:  # o último uso, de 5 em 5 minutos no máximo, para não gravar a cada chamada
            con.execute("UPDATE api_tokens SET last_used = ? WHERE id = ?",
                        (now.isoformat(timespec="seconds"), row["token_id"]))
    return _user(row), row["scope"]


def token_allows(scope: str, path: str) -> bool:
    rule = TOKEN_SCOPES.get(scope)
    return bool(rule and rule.fullmatch(path))


# --- compartilhar ------------------------------------------------------------------------------


def share(con, owner_id: int, email: str) -> None:
    with con:
        con.execute("INSERT OR IGNORE INTO shares(owner_id, email, created_at) VALUES (?, ?, ?)",
                    (owner_id, email.strip().lower(), db.now()))


def unshare(con, owner_id: int, email: str) -> None:
    with con:
        con.execute("DELETE FROM shares WHERE owner_id = ? AND email = ?", (owner_id, email.strip().lower()))


def share_user(con, owner_id: int, user: User) -> None:
    """Compartilha com uma conta, ao abrir uma negociação com ela. Sem transação própria: roda dentro da de quem chama.
    Um compartilhamento que já existia pelo e-mail fica como está."""
    con.execute("INSERT OR IGNORE INTO shares(owner_id, email, created_at, user_id) VALUES (?, ?, ?, ?)",
                (owner_id, user.email, db.now(), user.id))


def unshare_user(con, owner_id: int, user_id: int) -> None:
    with con:
        con.execute("DELETE FROM shares WHERE owner_id = ? AND user_id = ?", (owner_id, user_id))


def shares(con, owner_id: int) -> list[dict]:
    """Com quem a conta compartilha: o e-mail que o dono digitou ou, se veio de uma negociação, a conta (aí o e-mail
    dela nunca aparece)."""
    return [{"email": r["email"]} if r["user_id"] is None else {"user": r["user_id"]} for r in con.execute(
        "SELECT email, user_id FROM shares WHERE owner_id = ? ORDER BY created_at", (owner_id,))]


def shared_with(con, user: User) -> list[User]:
    """Quem compartilhou os dados com este usuário."""
    return [_user(r) for r in con.execute("SELECT u.* FROM shares s JOIN users u ON u.id = s.owner_id WHERE s.email = ?"
                                          " ORDER BY u.email", (user.email,))]


def can_view(con, user: User, owner_id: int) -> bool:
    """Ver (sem nenhuma ação) os dados de alguém: os seus, os de quem compartilhou com você, os de perfil público e os
    de quem aceitou o seu pedido para seguir (`follows.py`)."""
    return owner_id == user.id or is_public(con, owner_id) or con.execute(
        "SELECT 1 FROM shares WHERE owner_id = ? AND email = ?", (owner_id, user.email)).fetchone() is not None or con.execute(
        "SELECT 1 FROM follows WHERE follower_id = ? AND followee_id = ? AND status = 'ok'", (user.id, owner_id)).fetchone() is not None


def search_people(con, user: User, q: str, limit: int = 6) -> list[dict]:
    """A busca de @ da nova negociação: quem tem o endereço começando por `q` e que você pode ver (perfil público ou
    compartilhado com você), sem você. Mínimo de duas letras e só o começo do endereço, para a busca não listar as
    contas abertas uma a uma. Devolve o endereço, o nome, a foto e quanto a pessoa tem; nunca o e-mail."""
    q = q.strip().lstrip("@").lower()
    if len(q) < 2:
        return []
    like = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
    rows = con.execute(
        "SELECT * FROM users WHERE id != ? AND handle IS NOT NULL AND handle LIKE ? ESCAPE '\\'"
        " AND (public = 1 OR EXISTS (SELECT 1 FROM shares s WHERE s.owner_id = users.id AND s.email = ?)"
        " OR EXISTS (SELECT 1 FROM follows f WHERE f.followee_id = users.id AND f.follower_id = ? AND f.status = 'ok'))"
        " ORDER BY handle LIMIT ?", (user.id, like, user.email, user.id, limit)).fetchall()
    return [{"id": r["id"], "handle": r["handle"], "name": r["name"], "picture": picture_of(r),
             "cards": con.execute("SELECT COUNT(*) FROM collection WHERE user_id = ?", (r["id"],)).fetchone()[0],
             "sealed": con.execute("SELECT COALESCE(SUM(qty - opened), 0) FROM sealed WHERE user_id = ?",
                                   (r["id"],)).fetchone()[0]} for r in rows]


def can_see(con, settings: Settings, user: User, owner_id: int) -> bool:
    """O `can_view` da página e dos arquivos: o administrador também vê qualquer conta (só ver), para cuidar do
    serviço. A negociação continua no `can_view`, porque lá ver a coleção pede o consentimento do dono."""
    return can_view(con, user, owner_id) or is_admin(con, settings, user)


# --- arquivos com link assinado (o Instagram baixa o vídeo sem sessão) ------------------------


def _secret(settings: Settings) -> bytes:
    path = settings.data_dir / "segredo.key"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(secrets.token_bytes(32))
        path.chmod(0o600)
    return path.read_bytes()


def sign(settings: Settings, path: str) -> str:
    return hmac.new(_secret(settings), path.encode(), hashlib.sha256).hexdigest()[:32]


def signed(settings: Settings, path: str, signature: str | None) -> bool:
    return bool(signature) and hmac.compare_digest(sign(settings, path), signature)
