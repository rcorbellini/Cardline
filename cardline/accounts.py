"""Excluir uma conta pela página (menu da foto): tudo o que é dela sai do cardline (LGPD, art. 18, VI).

Saem a conta, as sessões, as pipelines (com as pastas e os vídeos), a coleção (as fotos e os clipes dos exemplares saem
no `media.purge` que a rota chama depois), os selados, o histórico de valor, as
atualizações, as negociações, os avisos (e os aparelhos que os recebiam), os compartilhamentos que ela fez, os logos, as músicas de fundo enviadas, a foto do perfil e o acesso ao YouTube (revogado no Google) e
ao Instagram. As cartas que já mudaram de coleção numa troca ficam com quem as recebeu.
O que foi publicado nas redes fica lá (a pessoa apaga direto na rede), e as cópias dos vídeos já liberados para os
perfis parceiros seguem o termo de uso deles. A conta do administrador não sai por aqui.
"""

from __future__ import annotations

import dataclasses
import shutil
import sqlite3

from . import auth, instagram, pipeline, youtube
from .config import Settings

OWNED_ROWS = ("collection", "sealed", "jobs", "user_values", "lists", "storages")  # o que tem dono além das pipelines


OLD_PET_TABLES = "name LIKE 'pet%' OR name IN ('ideas', 'idea_votes', 'api_tokens')"


def _old_pet_rows(con, user_id: int) -> None:
    """O bichinho mudou para o aidlepets (22/12/2026), mas as tabelas dele ficam paradas no banco do cardline até o dono
    aprovar tirá-las: o que é da conta nelas sai junto. Uma tabela que outra aponta sem cascata fica para a passada
    seguinte, depois das que apontam para ela."""
    tables = [r[0] for r in con.execute(f"SELECT name FROM sqlite_master WHERE type = 'table' AND ({OLD_PET_TABLES})")]
    left = [(t, c) for t in tables for c in ("user_id", "a_user", "b_user")
            if c in {r[1] for r in con.execute(f'PRAGMA table_info("{t}")')}]
    for _ in range(len(left) + 1):
        stuck = []
        for table, col in left:
            try:
                con.execute(f'DELETE FROM "{table}" WHERE {col} = ?', (user_id,))
            except sqlite3.IntegrityError:
                stuck.append((table, col))
        if not stuck:
            return
        left = stuck
    raise RuntimeError("Não deu para apagar o bichinho antigo desta conta no banco do cardline.")


def delete(settings: Settings, con, user_id: int) -> None:
    """Apaga a conta e tudo o que é dela. Recusa (RuntimeError) com uma pipeline dela rodando: o processo dela ainda
    escreve na pasta e no banco."""
    user = auth.get_user(con, user_id)
    if user is None:
        raise LookupError("Essa conta não existe.")
    if auth.is_admin(con, settings, user):
        raise PermissionError("A conta do administrador não pode ser excluída pela página.")
    running = con.execute("SELECT id FROM runs WHERE user_id = ? AND status = 'running'", (user_id,)).fetchone()
    if running:
        raise RuntimeError(f"A pipeline #{running['id']} está rodando: espere ela terminar para excluir a conta.")
    owner = dataclasses.replace(settings, account=user_id)
    try:
        youtube.disconnect(owner)  # revoga o acesso ao canal no Google
    except OSError:
        pass  # sem rede: o token sai do mesmo jeito (a pasta vai embora logo abaixo)
    instagram.disconnect(owner)
    folders = [settings.root / r["dir"] for r in con.execute("SELECT dir FROM runs WHERE user_id = ? AND dir != ''",
                                                             (user_id,))]
    with con:  # as linhas das pipelines levam junto passos, cartas, posts, números e agendamentos (ON DELETE CASCADE)
        con.execute("DELETE FROM runs WHERE user_id = ?", (user_id,))
        for table in OWNED_ROWS:
            con.execute(f"DELETE FROM {table} WHERE user_id = ?", (user_id,))
        con.execute("DELETE FROM notifications WHERE trade_id IN (SELECT id FROM trades WHERE ? IN (user_a, user_b))",
                    (user_id,))  # o aviso de uma negociação que some, para a outra pessoa
        con.execute("DELETE FROM trades WHERE ? IN (user_a, user_b)", (user_id,))  # os itens vão junto
        con.execute("DELETE FROM shares WHERE ? IN (owner_id, user_id)", (user_id,))  # os que ela fez e os que recebeu numa negociação
        con.execute("DELETE FROM follows WHERE ? IN (follower_id, followee_id)", (user_id,))  # quem ela seguia e quem a seguia
        con.execute("DELETE FROM reactions WHERE user_id = ?", (user_id,))  # as reações dela nos cards dos outros
        con.execute("DELETE FROM comments WHERE user_id = ?", (user_id,))  # e os comentários
        con.execute("DELETE FROM events WHERE user_id = ?", (user_id,))  # os cards dela no feed (com as reações)
        _old_pet_rows(con, user_id)
        con.execute("DELETE FROM notifications WHERE user_id = ?", (user_id,))
        con.execute("DELETE FROM push_subscriptions WHERE user_id = ?", (user_id,))
        con.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
        con.execute("DELETE FROM users WHERE id = ?", (user_id,))
    runs = settings.runs_dir.resolve()
    folders.append(pipeline.owner_folder(settings, user_id))
    for folder in folders:  # só o que está dentro de runs/ (um vídeo da linha de comando fora dela fica)
        folder = folder.resolve()
        if folder.is_relative_to(runs) and folder != runs:
            shutil.rmtree(folder, ignore_errors=True)
    for service in ("logos", "fotos", "musicas", "youtube", "instagram"):
        shutil.rmtree(auth.account_dir(settings, service, user_id), ignore_errors=True)
