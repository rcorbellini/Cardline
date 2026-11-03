"""Planos das contas: o administrador não tem limite; o grátis tem um limite por dia de cada tipo de pipeline e de
atualizações (preços e números das redes) e até 3 listas de cartas. O premium, por enquanto, não tem limite de
pipelines, de atualizações nem de listas (as regras dele ainda vão ser definidas); como o grátis, ele não tem a
conferência com IA, e a abertura dele precisa liberar o vídeo para os parceiros.

O limite conta as pipelines que entraram na fila no dia (`runs.released_at`, data local do servidor). Passou do
limite, a pipeline é criada do mesmo jeito, mas fica aguardando (status `held`): a pessoa coloca para rodar quando o
limite liberar (no dia seguinte). Reprocessar uma pipeline que já rodou não conta de novo, nem a pipeline com vídeo
de parceiro que o administrador cria numa conta. A conferência das cartas com IA (o modelo de visão roda no
servidor) não faz parte do grátis.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta
from pathlib import Path

from . import auth
from .config import Settings

FREE = {"abertura": 2, "cadastro": 1, "lacrados": 1, "deck": 2, "atualizacao": 2}  # por dia
LIMITS = {"free": FREE, "premium": None}  # None: sem limite por dia (premium: por enquanto, até definir as regras)
NAMES = {"admin": "Administrador", "free": "Grátis", "premium": "Premium"}
WHAT = {  # (singular, plural) para as mensagens
    "abertura": ("abertura de booster", "aberturas de booster"),
    "cadastro": ("cadastro de coleção", "cadastros de coleção"),
    "lacrados": ("registro de selados", "registros de selados"),
    "deck": ("imagem e vídeo de deck", "imagens e vídeos de deck"),
    "atualizacao": ("atualização", "atualizações"),
}
UPDATE_JOBS = ("precos", "redes")  # as atualizações que contam (a sincronização de sets é do administrador)
LIST_LIMITS = {"free": 3, "premium": None}  # listas de cartas (coleções a completar e decks); None: sem limite
TEMPLATE_LIMITS = {"free": 2, "premium": None}  # modelos de estilo do vídeo; None: sem limite
VERIFY_PLANS = {"admin"}  # os planos que ligam a conferência das cartas com IA (premium: a definir)
TERMS = Path(__file__).parent / "web" / "termos.html"  # o termo de uso dos vídeos pelos perfis parceiros (/termos)


def today() -> str:
    return datetime.now().astimezone().date().isoformat()


def plan(con, settings: Settings, user: auth.User) -> str:
    if auth.is_admin(con, settings, user):
        return "admin"
    row = con.execute("SELECT plan FROM users WHERE id = ?", (user.id,)).fetchone()
    return row["plan"] if row and row["plan"] in LIMITS else "free"


def limits(con, settings: Settings, user: auth.User) -> dict | None:
    """O limite por dia de cada coisa; None = sem limite (administrador e, por enquanto, Premium)."""
    p = plan(con, settings, user)
    return None if p == "admin" else LIMITS[p]


def set_plan(con, settings: Settings, user_id: int, new: str) -> str:
    """Muda o plano de uma conta (o administrador faz no painel). O administrador não tem plano para mudar."""
    if new not in LIMITS:
        raise ValueError(f"Plano desconhecido: {new}. Use {' ou '.join(LIMITS)}.")
    user = auth.get_user(con, user_id)
    if user is None:
        raise LookupError("Conta não encontrada.")
    if auth.is_admin(con, settings, user):
        raise PermissionError("O administrador não tem plano: ele não tem limite.")
    with con:
        con.execute("UPDATE users SET plan = ? WHERE id = ?", (new, user_id))
    return new


def list_limit(con, settings: Settings, user: auth.User) -> int | None:
    """Quantas listas de cartas a conta pode ter; None = sem limite (administrador e Premium)."""
    p = plan(con, settings, user)
    return None if p == "admin" else LIST_LIMITS[p]


def template_limit(con, settings: Settings, user: auth.User) -> int | None:
    """Quantos modelos de estilo do vídeo a conta guarda; None = sem limite (administrador e Premium)."""
    p = plan(con, settings, user)
    return None if p == "admin" else TEMPLATE_LIMITS[p]


def used_today(con, user_id: int) -> dict[str, int]:
    day = today()
    used = {k: 0 for k in FREE}
    for kind, n in con.execute("SELECT kind, COUNT(*) FROM runs WHERE user_id = ? AND substr(released_at, 1, 10) = ?"
                               " AND id NOT IN (SELECT run_id FROM partner_runs) GROUP BY kind", (user_id, day)):
        used[kind] = n
    used["atualizacao"] = con.execute(
        f"SELECT COUNT(*) FROM jobs WHERE user_id = ? AND substr(started_at, 1, 10) = ? AND kind IN"
        f" ({','.join('?' * len(UPDATE_JOBS))})", (user_id, day, *UPDATE_JOBS)).fetchone()[0]
    return used


def allows(con, settings: Settings, user: auth.User, what: str) -> bool:
    lim = limits(con, settings, user)
    return lim is None or used_today(con, user.id)[what] < lim[what]


def blocked(what: str, limit: int) -> str:
    one, many = WHAT[what]
    return (f"O plano grátis tem {limit} {one if limit == 1 else many} por dia, e o de hoje já foi usado. "
            "Libera amanhã.")


def quota(con, settings: Settings, user: auth.User) -> dict:
    """O plano, os limites e o que já foi usado hoje (para a página mostrar e travar os botões)."""
    p = plan(con, settings, user)
    tomorrow = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)
    return {"plan": p, "name": NAMES[p], "limits": None if p == "admin" else LIMITS[p],
            "used": used_today(con, user.id), "resets_at": tomorrow.isoformat(timespec="seconds"),
            "verify": p in VERIFY_PLANS, "lists": None if p == "admin" else LIST_LIMITS[p],
            "lists_used": con.execute("SELECT COUNT(*) FROM lists WHERE user_id = ?", (user.id,)).fetchone()[0],
            "templates": None if p == "admin" else TEMPLATE_LIMITS[p],
            "partners": partners_required(con, settings, user), "brand_removable": brand_removable(con, settings, user)}


def brand_removable(con, settings: Settings, user: auth.User) -> bool:
    """O logo do cardline no canto do vídeo só sai nos planos pagos (e para o administrador): no grátis ele fica sempre."""
    return plan(con, settings, user) != "free"


def verify_allowed(con, settings: Settings, user: auth.User) -> bool:
    """A conferência de cada carta com IA (o modelo de visão roda no servidor) não faz parte do plano grátis."""
    return plan(con, settings, user) in VERIFY_PLANS


def partners_required(con, settings: Settings, user: auth.User) -> bool:
    """No grátis e no Premium (por enquanto), a abertura precisa autorizar o uso do vídeo pelos perfis parceiros."""
    return plan(con, settings, user) != "admin"


def terms_version() -> str:
    """A versão do termo dos perfis parceiros (o `<meta name="versao">` de web/termos.html). Ela fica registrada em
    cada pipeline liberada: o vídeo segue a versão que valia quando o dono ligou a chave."""
    m = re.search(r'<meta name="versao" content="([^"]+)"', TERMS.read_text())
    return m.group(1) if m else ""
