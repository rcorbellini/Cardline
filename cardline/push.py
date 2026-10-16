"""Os avisos no celular, com o cardline fechado (Web Push).

Cada aparelho que ativa as notificações fica em `push_subscriptions`. Cada aviso novo (`notify.add`) vai cifrado
para os aparelhos da conta, pelo serviço de push do navegador (Google, Apple ou Mozilla, que não leem o conteúdo).
O envio roda numa thread curta, depois que a mudança foi gravada (`PushJob.wake`). O service worker da página
(`web/sw.js`) mostra a notificação e abre a tela do aviso ao tocar.

As chaves VAPID, que identificam o cardline para os serviços de push, ficam em `data/push/vapid.pem`, fora do git.
"""

from __future__ import annotations

import base64
import json
import sqlite3
import threading
import time
from datetime import datetime, timedelta

from cryptography.hazmat.primitives import serialization
from py_vapid import Vapid
from pywebpush import WebPushException, webpush

from . import db
from .config import Settings

CONTACT = "mailto:contato@cardline.com.br"  # quem os serviços de push procuram se algo der errado
FRESH = timedelta(minutes=15)  # aviso mais velho que isso (o servidor estava parado) não vira notificação atrasada
TTL = 24 * 3600  # quanto o serviço de push guarda o aviso com o celular desligado


def _key_path(settings: Settings):
    return settings.data_dir / "push" / "vapid.pem"


def vapid(settings: Settings) -> Vapid:
    """As chaves do cardline; criadas na primeira vez."""
    path = _key_path(settings)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        key = Vapid()
        key.generate_keys()
        key.save_key(str(path))
        path.chmod(0o600)
    return Vapid.from_file(str(path))


def public_key(settings: Settings) -> str:
    """A chave pública, no formato que o `pushManager.subscribe` do navegador pede."""
    raw = vapid(settings).public_key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def subscribe(con: sqlite3.Connection, user_id: int, endpoint: str, p256dh: str, auth: str, agent: str | None) -> None:
    """Este aparelho passa a receber os avisos da conta (um aparelho é de uma conta só: a última que ativou)."""
    if not endpoint.startswith("https://"):
        raise ValueError("Inscrição de push inválida.")
    with con:
        con.execute("INSERT INTO push_subscriptions(endpoint, user_id, p256dh, auth, agent, created_at) VALUES (?, ?, ?, ?, ?, ?)"
                    " ON CONFLICT(endpoint) DO UPDATE SET user_id = excluded.user_id, p256dh = excluded.p256dh,"
                    " auth = excluded.auth, agent = excluded.agent",
                    (endpoint, user_id, p256dh, auth, (agent or "")[:200], db.now()))


def unsubscribe(con: sqlite3.Connection, user_id: int, endpoint: str) -> None:
    with con:
        con.execute("DELETE FROM push_subscriptions WHERE endpoint = ? AND user_id = ?", (endpoint, user_id))


def devices(con: sqlite3.Connection, user_id: int) -> int:
    return con.execute("SELECT COUNT(*) FROM push_subscriptions WHERE user_id = ?", (user_id,)).fetchone()[0]


def _send(settings: Settings, con: sqlite3.Connection, sub: sqlite3.Row, payload: dict) -> bool:
    """Manda um aviso para um aparelho. O aparelho que saiu (inscrição vencida ou cancelada) sai da lista."""
    try:
        webpush({"endpoint": sub["endpoint"], "keys": {"p256dh": sub["p256dh"], "auth": sub["auth"]}},
                json.dumps(payload, ensure_ascii=False), vapid_private_key=vapid(settings),
                vapid_claims={"sub": CONTACT}, ttl=TTL, timeout=10)
    except WebPushException as e:
        if e.response is not None and e.response.status_code in (404, 410):
            with con:
                con.execute("DELETE FROM push_subscriptions WHERE endpoint = ?", (sub["endpoint"],))
        else:
            print(f"push: {e}", flush=True)
        return False
    except Exception as e:  # rede fora do ar: o aviso fica no sino de qualquer jeito
        print(f"push: {e}", flush=True)
        return False
    with con:
        con.execute("UPDATE push_subscriptions SET last_ok_at = ? WHERE endpoint = ?", (db.now(), sub["endpoint"]))
    return True


def payload(con: sqlite3.Connection, note: sqlite3.Row) -> dict:
    """O que o service worker recebe: o texto, a tela que o toque abre (no endereço da conta) e a etiqueta (o aviso
    novo da mesma negociação ou pipeline substitui o anterior no celular)."""
    handle = con.execute("SELECT handle FROM users WHERE id = ?", (note["user_id"],)).fetchone()
    tag = f"trade-{note['trade_id']}" if note["trade_id"] else f"run-{note['run_id']}" if note["run_id"] else f"note-{note['id']}"
    return {"title": "Cardline", "body": note["text"], "tag": tag,
            "url": (note["link"] if (note["link"] or "").startswith("/")  # o aviso do administrador já vem com o endereço
                    else f"/@{handle['handle']}{note['link'] or ''}") if handle and handle["handle"] else "/"}


def send_pending(settings: Settings, con: sqlite3.Connection) -> int:
    """Manda os avisos que ainda não foram para os celulares; devolve quantas notificações saíram."""
    sent = 0
    cutoff = (datetime.fromisoformat(db.now()) - FRESH).isoformat(timespec="seconds")
    for note in con.execute("SELECT * FROM notifications WHERE pushed_at IS NULL ORDER BY id").fetchall():
        with con:  # marca antes: um aviso nunca sai duas vezes, nem com duas threads
            if not con.execute("UPDATE notifications SET pushed_at = ? WHERE id = ? AND pushed_at IS NULL",
                               (db.now(), note["id"])).rowcount:
                continue
        if note["created_at"] < cutoff:
            continue
        subs = con.execute("SELECT * FROM push_subscriptions WHERE user_id = ?", (note["user_id"],)).fetchall()
        sent += sum(_send(settings, con, s, payload(con, note)) for s in subs)
    return sent


def send_test(settings: Settings, con: sqlite3.Connection, user_id: int, handle: str) -> int:
    """O aviso de teste, para a pessoa conferir no celular logo depois de ativar."""
    subs = con.execute("SELECT * FROM push_subscriptions WHERE user_id = ?", (user_id,)).fetchall()
    note = {"title": "Cardline", "body": "As notificações estão ativas: os avisos do cardline chegam neste aparelho.",
            "tag": "test", "url": f"/@{handle}#/colecao"}
    return sum(_send(settings, con, s, note) for s in subs)


class PushJob:
    """Manda os avisos pendentes numa thread curta: acorda a cada mudança gravada e termina quando a fila esvazia."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self._lock = threading.Lock()
        self._again = False
        self._running = False

    def wake(self) -> None:
        with self._lock:
            self._again = True
            if self._running:
                return
            self._running = True
        threading.Thread(target=self._run, name="cardline-push", daemon=True).start()

    def _run(self) -> None:
        con = db.connect(self.settings.db_path)
        try:
            while True:
                with self._lock:
                    if not self._again:
                        self._running = False
                        return
                    self._again = False
                time.sleep(0.3)  # a transação de quem acordou já terminou
                send_pending(self.settings, con)
        except Exception as e:
            print(f"push: {e}", flush=True)
            with self._lock:
                self._running = False
        finally:
            con.close()
