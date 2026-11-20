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

from . import auth, instagram, pet, pipeline, youtube
from .config import Settings

OWNED_ROWS = ("collection", "sealed", "jobs", "user_values", "lists", "storages")  # o que tem dono além das pipelines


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
        con.execute("DELETE FROM idea_votes WHERE user_id = ?", (user_id,))  # os votos dela na caixa do rancho
        con.execute("DELETE FROM ideas WHERE user_id = ?", (user_id,))  # as sugestões dela (os votos das outras contas saem junto)
        pet.forget(con, user_id)  # o bichinho, o diário dele e as lutas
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
