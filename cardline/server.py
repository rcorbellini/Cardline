"""Servidor local: página da coleção/pipelines, upload de vídeos e execução das pipelines em fila.

Cada pipeline roda num processo próprio (`cardline run <id>`), um por vez; o progresso vai para o
banco e a página acompanha por polling. Se o servidor cair, os runs em andamento ficam
'interrupted' e podem ser retomados de onde pararam.
"""

from __future__ import annotations

import asyncio
import base64
import io
import contextlib
import dataclasses
import functools
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import threading
import secrets
import signal
import sqlite3
import shutil
import time
import urllib.parse
import urllib.request
import uuid
from collections import Counter
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

from http.cookies import SimpleCookie

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response, StreamingResponse
from starlette.concurrency import run_in_threadpool
from fastapi.staticfiles import StaticFiles
from fastapi.exception_handlers import http_exception_handler
from starlette.exceptions import HTTPException as StarletteHTTPException
from pydantic import BaseModel, Field

from . import accounts, auth, captions, db, music as music_mod, feed, follows, games, instagram, jobs as job_log, logo, narration, notify, photo as photos, pipeline, plans, push, rankings, rarity, sealed, social, tcgdex, youtube
from . import ideas as ideas_mod
from . import botsflag, petchat, petmetrics
from . import pet as pet_mod
from . import petcall as petcall_mod
from . import petdefense as pet_defense_mod
from . import petintent as pet_intent_mod
from . import petlair as pet_lair_mod
from . import petnoite as pet_noite_mod
from . import petreunion as pet_reunion_mod
from . import petagenda as pet_agenda_mod
from . import petrupture, petrupture_live, petsessions
from . import petlive as pet_live_mod
from . import petchest as pet_chest_mod
from . import petleague as pet_league_mod
from . import petopenapi
from . import petmanual
from . import petlegacy
from . import clips as clips_mod, collection as col_mod, foilvision, lists as lists_mod, media as media_mod, packs as packs_mod, trades
from . import storages as storages_mod
from . import templates as templates_mod
from . import carousel as carousel_mod, deckart
from . import chroma
from . import video as video_mod
from .catalog import is_booster_set, refresh_prices, reset_icon, save_manual_icon
from .collection import (card_uid, foil_hints, load_scan, remove_card, remove_repeated, repeated, restore_card, set_card_foil,
                         swap_card, to_review)
from .config import Settings
from .index import image_path, indexed_sets
from .money import CURRENCIES, money_for, to_usd, usd_brl
from .overlay import LAYOUT_LOGOS, LAYOUT_SIZES, LOGO_MARGIN, LOGO_SIZE, parse_colors, parse_layout, parse_timeline, timing
from . import overlay as overlay_mod
from .video import ffmpeg_exe, probe

WEB = Path(__file__).parent / "web"
# cada parte do envio de um vídeo: o Cloudflare (plano grátis) recusa requisições com mais de 100 MB
UPLOAD_CHUNK = 32 * 1024 * 1024
# a luta ao vivo por SSE (`/api/pet/ao-vivo`): quanto uma conexão dura (o navegador volta sozinho), o comentário que a
# mantém viva no Cloudflare (que corta em 100 s parada), de quanto em quanto tempo ela olha a versão e o lugar
LIVE_STREAM, LIVE_BEAT, LIVE_TICK, LIVE_PLACE = 600.0, 25.0, .5, 15.0
ASSETS = ("app.css", "glass.css", "app.js", "petlayers.js", "petbundles.js", "petscenery.js", "petsquare.js", "petintent.js")  # os arquivos da página, que ganham a versão no endereço
ICONS = ("/favicon.ico", "/favicon-32.png", "/favicon-64.png", "/icon-180.png", "/icon-192.png", "/icon-512.png",
         "/icon-maskable-192.png", "/icon-maskable-512.png", "/badge-96.png")


@functools.lru_cache(maxsize=16)
def _asset_version(name: str, mtime_ns: int) -> str:
    return hashlib.md5((WEB / name).read_bytes()).hexdigest()[:10]


def asset_version(name: str) -> str:
    """A versão de um arquivo da página (o começo do md5), recalculada só quando o arquivo muda."""
    return _asset_version(name, (WEB / name).stat().st_mtime_ns)


def page_html(path: Path) -> str:
    """O HTML da página com a versão do app.css e do app.js no endereço (`/app.css?v=…`). O Cloudflare manda o
    navegador guardar CSS e JS por horas, mesmo com `no-cache`: sem a versão, o celular juntava a página nova com o
    CSS velho. Com ela, cada publicação é um endereço novo, e o endereço com a versão fica guardado (`CacheRules`)."""
    text = path.read_text()
    for name in ASSETS:
        text = re.sub(rf'(href|src)="/?{re.escape(name)}"', rf'\1="/{name}?v={asset_version(name)}"', text)
    return text


def exit_note(code: int, peak_kb: int, total_kb: int) -> str | None:
    """O aviso de dev para o administrador quando o processo da pipeline morre à força (SIGKILL): quase sempre foi o
    OOM killer do kernel."""
    if code != -signal.SIGKILL:
        return None
    gb = lambda kb: f"{kb / 2**20:.1f} GB".replace(".", ",")  # noqa: E731
    return (f"O processo foi morto à força, provavelmente por falta de memória: chegou a {gb(peak_kb)} de RAM"
            + (f" (o PC tem {gb(total_kb)})." if total_kb else "."))


def _ram_total_kb() -> int:
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                return int(line.split()[1])
    except OSError:
        pass
    return 0


class Runner:
    """Executa os runs da fila, um por vez, cada um num subprocesso com log em <run>/pipeline.log."""

    def __init__(self, settings: Settings, on_notice=lambda: None):
        self.settings = settings
        self.on_notice = on_notice  # um aviso novo foi gravado: manda para os celulares
        self._wake = threading.Event()
        self._thread = threading.Thread(target=self._loop, name="cardline-runner", daemon=True)
        self.lock = threading.Lock()  # escolher a próxima e tirar uma da fila não podem se cruzar
        self.current: int | None = None  # a pipeline do processo de agora (do momento em que sai da fila)
        self.proc: subprocess.Popen | None = None
        self.stopped: int | None = None  # a pipeline que o administrador mandou parar

    def start(self) -> None:
        self._thread.start()

    def wake(self) -> None:
        self._wake.set()

    def dequeue(self, run_id: int, reason: str) -> bool:
        """Tira da fila a pipeline que ainda não começou (a que já saiu da fila só para pelo `stop`)."""
        with self.lock:
            return run_id != self.current and pipeline.dequeue(self.settings, run_id, reason)

    def stop(self, run_id: int) -> bool:
        """Para a pipeline que está rodando: o processo e os que ele abriu (ffmpeg, a voz) recebem SIGTERM e, se não saírem
        em 10 s, SIGKILL. Ela fica interrompida, para continuar do ponto guardado."""
        with self.lock:
            proc = self.proc if run_id == self.current else None
            if proc is None or proc.poll() is not None:
                return False
            self.stopped = run_id
        for sig, wait in ((signal.SIGTERM, 10), (signal.SIGKILL, 5)):
            try:
                os.killpg(proc.pid, sig)
            except ProcessLookupError:
                break
            deadline = time.time() + wait
            while time.time() < deadline and self.current == run_id:
                time.sleep(0.1)
            if self.current != run_id:
                break
        return True

    def _claim(self, con):
        """A próxima da fila, já marcada como a de agora (sai da fila escolhida pelo administrador)."""
        with self.lock:
            row = con.execute(f"SELECT id, dir FROM runs WHERE status = 'queued' ORDER BY {pipeline.QUEUE_ORDER} LIMIT 1").fetchone()
            if row is not None:
                self.current = row["id"]
                with con:
                    con.execute("UPDATE runs SET queue_pos = NULL WHERE id = ?", (row["id"],))
            return row

    def _loop(self) -> None:
        con = db.connect(self.settings.db_path)
        while True:
            row = self._claim(con)
            if row is None:
                self._wake.wait(5)
                self._wake.clear()
                continue
            log_path = self.settings.root / row["dir"] / "pipeline.log"
            with open(log_path, "ab") as log:
                log.write(f"\n=== {db.now()} ===\n".encode())
                log.flush()
                proc = subprocess.Popen(
                    [sys.executable, "-m", "cardline", "run", str(row["id"])],
                    cwd=self.settings.root, stdout=log, stderr=subprocess.STDOUT,
                    env={**os.environ, "PYTHONUNBUFFERED": "1"},
                    start_new_session=True,  # um grupo de processos próprio: parar a pipeline leva junto o ffmpeg e a voz
                )
                with self.lock:
                    self.proc = proc
                _, wait_status, usage = os.wait4(proc.pid, 0)  # além do código, o pico de memória do processo
                code = proc.returncode = os.waitstatus_to_exitcode(wait_status)
            stopped = self.stopped == row["id"]
            dev_note = None if stopped else exit_note(code, usage.ru_maxrss, _ram_total_kb())
            status = con.execute("SELECT status, step FROM runs WHERE id = ?", (row["id"],)).fetchone()
            if status and status["status"] in ("queued", "running"):  # o processo morreu sem registrar o fim
                resume = pipeline.resume_after_crash(self.settings, con, row["id"], status["step"])
                with con:
                    con.execute("UPDATE runs SET status = ?, pid = NULL, finished_at = ?, error = ?, resume_from = ? WHERE id = ?",
                                ("interrupted" if stopped else "failed", db.now(),
                                 "Parada pelo administrador." if stopped else f"O processo da pipeline terminou com código {code}.",
                                 resume, row["id"]))
                    con.execute("UPDATE run_steps SET status = 'failed', message = 'interrompido' WHERE run_id = ? AND status = 'running'",
                                (row["id"],))
            with self.lock:
                self.current = self.proc = self.stopped = None
            try:  # o aviso para o dono: terminou ou falhou (o resto, como "aguardando", não avisa)
                scan = self.settings.root / row["dir"] / "scan.json"
                try:
                    unsure = to_review(json.loads(scan.read_text())) if scan.exists() else 0
                except (OSError, ValueError):
                    unsure = 0
                boss = auth.admin(con, self.settings, create=False)
                notify.run_finished(con, row["id"], unsure, boss.id if boss else None, dev_note)
                self.on_notice()
            except sqlite3.Error as e:
                print(f"aviso da pipeline #{row['id']} não foi gravado: {e}", flush=True)


class SyncJob:
    """`cardline sync` em segundo plano (sets novos, cartas, preços, imagens, índices e ícones), um por vez. O pedido
    feito com outro rodando entra na fila (a linha fica "Na fila" na aba Pipelines) e começa sozinho quando o anterior
    termina. A fila fica no banco: continua depois de reiniciar o servidor."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.log_path = settings.cache_dir / "sync.log"
        self.proc: subprocess.Popen | None = None
        self.started_at = self.finished_at = None
        self.code: int | None = None
        self.job: int | None = None  # a linha desta sincronização na aba Pipelines
        self.sets: list[str] = []  # os sets sendo baixados (vazio: a sincronização inteira)
        self.lock = threading.Lock()  # pedido novo e fim do anterior não podem começar dois ao mesmo tempo
        self.active = False  # do começo do processo até o resultado dele ficar registrado

    @property
    def running(self) -> bool:
        """Rodando até o fim ficar registrado (não só até o processo sair): quem pergunta nesse meio-tempo não vê
        "terminou" sem o resultado."""
        return self.active

    def queue(self, con=None) -> list[dict]:
        """Os pedidos esperando, na ordem em que vão rodar."""
        con = con or db.connect(self.settings.db_path)
        return [{"id": r["id"], "sets": json.loads(r["params"] or "{}").get("sets") or []}
                for r in con.execute("SELECT id, params FROM jobs WHERE kind = 'sync' AND status = 'queued' ORDER BY id")]

    def start(self, user_id: int | None = None, sets: list[str] | None = None) -> int:
        """Pede o `cardline sync` inteiro, ou só os sets pedidos (baixar um set de Magic ou Pokémon). Com outro rodando,
        o pedido entra na fila; o que já está rodando ou na fila não entra de novo. Devolve a linha do pedido."""
        sets = sorted(set(sets or []))
        with self.lock:
            con = db.connect(self.settings.db_path)
            if self.running and self.sets == sets:
                return self.job
            same = next((q["id"] for q in self.queue(con) if q["sets"] == sets), None)
            if same is not None:
                return same
            what = f"Baixar {', '.join(games.short_code(c) for c in sets)}" if sets else "Sincronização inteira"
            job = job_log.create(con, "sync", user_id, queued=True, params={"sets": sets}, message=what)
            self._next(con)
        return job

    def resume(self) -> None:
        """Depois de reiniciar o servidor, o que estava na fila começa."""
        with self.lock:
            self._next(db.connect(self.settings.db_path))

    def cancel(self, job_id: int) -> bool:
        with self.lock:
            return job_log.cancel(db.connect(self.settings.db_path), job_id)

    def _spawn(self, sets: list[str]) -> subprocess.Popen:
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.log_path, "wb") as log:
            return subprocess.Popen(
                [sys.executable, "-m", "cardline", "sync", *(["--sets", ",".join(sets)] if sets else [])],
                cwd=self.settings.root, stdout=log, stderr=subprocess.STDOUT, env={**os.environ, "PYTHONUNBUFFERED": "1"},
            )

    def _next(self, con) -> None:
        """Começa o primeiro da fila, se nada estiver rodando (sempre com o lock)."""
        if self.running:
            return
        row = con.execute("SELECT id, params FROM jobs WHERE kind = 'sync' AND status = 'queued' ORDER BY id LIMIT 1").fetchone()
        if row is None:
            return
        sets = json.loads(row["params"] or "{}").get("sets") or []
        self.proc = self._spawn(sets)
        self.active = True
        self.started_at, self.finished_at, self.code, self.job, self.sets = db.now(), None, None, row["id"], sets
        job_log.begin(con, row["id"])
        threading.Thread(target=self._watch, args=(self.proc, row["id"]), daemon=True).start()

    def _watch(self, proc: subprocess.Popen, job: int) -> None:
        """Quando o `cardline sync` termina, a linha dele na aba Pipelines ganha o resultado e o log, e o próximo da
        fila começa."""
        code = proc.wait()
        log = self.log_path.read_text(errors="replace") if self.log_path.exists() else ""
        lines = [line.rsplit("\r", 1)[-1] for line in log.splitlines() if line.strip()]
        new_sets = [line.strip() for line in lines if line.startswith("  ") and "cartas" in line]
        con = db.connect(self.settings.db_path)
        job_log.finish(con, job, "done" if code == 0 else "failed",
                       "Sincronizado." if code == 0 else (lines[-1] if lines else f"O sync terminou com código {code}."),
                       {"sets": len(new_sets)}, "\n".join(lines[-400:]))
        with self.lock:
            self.finished_at, self.code, self.active = db.now(), code, False
            self._next(con)

    def status(self) -> dict:
        lines = self.log_path.read_text(errors="replace").splitlines()[-40:] if self.log_path.exists() else []
        return {
            "running": self.running, "job": self.job, "started_at": self.started_at, "finished_at": self.finished_at,
            "ok": None if self.code is None else self.code == 0, "sets": self.sets, "queue": self.queue(),
            "log": "\n".join(line.rsplit("\r", 1)[-1] for line in lines),
        }


class Task:
    """Tarefa de fundo (preços, números das redes): roda numa thread, uma de cada vez por tipo. A aba Estatísticas acompanha
    pelo /api/tasks, e a execução disparada pelo botão vira uma linha na aba Pipelines (tabela jobs)."""

    def __init__(self, settings: Settings, kind: str, user_id: int | None = None):
        self.settings, self.kind, self.user_id = settings, kind, user_id
        self.lock = threading.Lock()
        self.state = {"running": False, "started_at": None, "finished_at": None, "ok": None, "message": None,
                      "progress": None, "job": None}

    def start(self, work, record: bool = True) -> dict:
        """`work(progress)` devolve a mensagem do fim, ou (mensagem, resultado) para guardar na linha."""
        with self.lock:
            if self.state["running"]:
                raise RuntimeError("Já está rodando; espere terminar.")
            job = job_log.create(db.connect(self.settings.db_path), self.kind, self.user_id) if record else None
            self.state = {"running": True, "started_at": db.now(), "finished_at": None, "ok": None,
                          "message": "Começando", "progress": 0.0, "job": job}
        threading.Thread(target=self._run, args=(work, job), daemon=True).start()
        return dict(self.state)

    def _run(self, work, job: int | None) -> None:
        def progress(fraction: float, message: str | None = None) -> None:
            self.state.update(progress=round(fraction, 3), **({"message": message} if message else {}))

        try:
            out = work(progress)
            message, result = out if isinstance(out, tuple) else (out, None)
            self.state.update(running=False, ok=True, progress=1.0, message=message, finished_at=db.now())
            status = "done"
        except Exception as e:  # noqa: BLE001 - qualquer falha vira mensagem na página
            message, result = e.detail if isinstance(e, HTTPException) else str(e), None
            self.state.update(running=False, ok=False, message=message, finished_at=db.now())
            status = "failed"
        if job:
            job_log.finish(db.connect(self.settings.db_path), job, status, message, result)


class IdeaBody(BaseModel):
    text: str = ""


class IdeaVote(BaseModel):
    up: bool  # gostei (true) ou não gostei (false); votar de novo no mesmo tira o voto


class IdeaDecision(BaseModel):
    status: str  # aberta | analise | fazer | feita | nao (ideas.STATUS)
    reply: str = ""


class SealedBody(BaseModel):
    set_code: str
    product_id: int  # produto no TCGplayer (da lista /api/sealed/products)
    qty: int = 1
    paid: float | None = None  # por unidade
    paid_currency: str = "BRL"


class CopyBody(BaseModel):
    card: str
    foil: bool = False
    lang: str | None = None  # pt; vazio = inglês
    qty: int = 1
    condition: str | None = None  # o estado de conservação (NM, LP, MP, HP, DMG); vazio = não informado


class CopyPatch(BaseModel):
    card: str | None = None
    foil: bool | None = None
    lang: str | None = None  # "en" volta para o inglês
    condition: str | None = None  # NM, LP, MP, HP ou DMG; "" tira o estado


class TradableBody(BaseModel):
    tradable: bool


class ListBody(BaseModel):
    game: str
    name: str
    kind: str = "colecao"
    foil_only: bool = False
    exclusive: bool | None = None  # exclusiva: a cópia que a completa não conta em outra lista (o deck nasce assim)
    tradable: bool = False  # as cartas da lista ficam livres para troca (não reservadas)
    text: str | None = None  # a lista colada em texto ("4 Jafar - Wicked Sorcerer")


class ListPatch(BaseModel):
    name: str | None = None
    foil_only: bool | None = None
    exclusive: bool | None = None
    tradable: bool | None = None
    format: str | None = None  # deck: "normal" ou um formato do jogo (coconut)
    featured: str | None = None  # deck: a carta especial do formato (a do Coconut); "" tira


class ListBulkBody(BaseModel):
    action: str  # add | remove: "Adicionar todas" ou "Remover todas"
    filter: dict | None = None  # {"rarities": [...], "sets": [...], "inks": [...], "q": "Mickey"}
    text: str | None = None  # ou a lista colada
    show: str = "all"  # all | in | out
    have: str = "all"  # all | have | missing
    qty: int = 1  # no deck: as cópias de cada carta que entra
    side: bool = False  # no deck de Magic: a lista do sideboard


class ListOrderBody(BaseModel):
    ids: list[int]


class ListCardBody(BaseModel):
    qty: int
    side: bool = False  # no deck de Magic: a carta do sideboard


class ListImportBody(BaseModel):
    text: str


class TradeItemBody(BaseModel):
    owner: int            # de quem é a carta: do outro (interesse) ou sua (oferta)
    card: str | None = None
    sealed: int | None = None   # um selado (no lugar da carta): uma unidade dele
    foil: bool = False
    lang: str | None = None
    partner: int | None = None  # na oferta: com quem negociar
    share: bool = False         # confirmou compartilhar a sua conta com o outro (perfil privado)
    copy_id: int | None = None  # um exemplar exato (o estado e as fotos dele); sem, a primeira cópia livre


class TradeOpenBody(BaseModel):
    handle: str  # o @ da pessoa, sem as cartas


class TradeItemPatch(BaseModel):
    refused: bool


class AgreeBody(BaseModel):
    version: str  # a versão dos itens que estava na tela


class SealedPatch(BaseModel):
    qty: int | None = None
    paid: float | None = None  # por unidade; null apaga
    paid_currency: str | None = None


class LoginBody(BaseModel):
    id: str  # o pedido de entrada (o código mostrado na página)


class ShareBody(BaseModel):
    email: str  # quem pode ver


class ProfileBody(BaseModel):
    handle: str | None = None  # o endereço: cardline.com.br/@handle
    name: str | None = None  # o nome que aparece no perfil
    public: bool | None = None
    ranked: bool | None = None  # aparecer nos rankings do Início


class ReactionBody(BaseModel):
    on: bool = True


class CommentBody(BaseModel):
    text: str


class PetChatBody(BaseModel):
    text: str = Field(max_length=petchat.MAX_TEXT)


class PetChatItem(BaseModel):
    id: int
    name: str
    kind: str
    part: str
    level: int
    refine: int
    stars: int | None = None
    rarity: str
    rarity_label: str
    shape: int
    colors: list[str]
    element: str | None = None
    relic: str | None = None
    unique: dict | None = None
    effect: dict | None = None
    set: dict | None = None
    bonus: list[dict]
    rating: int


class PetChatMention(BaseModel):
    tag: str
    label: str
    kind: Literal["Bichinho", "Lugar", "Chefão", "Item"]
    pet_id: int | None = None
    sprite: dict | None = None
    place: str | None = None
    text: str | None = None
    item_id: int | None = None
    item: PetChatItem | None = None


class PetChatSpeaker(BaseModel):
    id: int
    name: str
    sprite: dict | None = Field(default=None, description="O retrato. Pelo token, só com `sprite=1`.")


class PetChatMessage(BaseModel):
    id: int
    author: str | None = Field(default=None, description="Nome do bichinho no momento do envio.")
    speaker: PetChatSpeaker | None = Field(default=None, description="Identidade e retrato do bichinho no momento do envio.")
    mine: bool = Field(description="A conta autenticada escreveu a mensagem.")
    text: str
    at: float = Field(description="Horário do envio em segundos Unix.")
    can_delete: bool
    mentions: dict[str, PetChatMention]
    to_me: bool = Field(description="Outra conta mencionou um bichinho seu (`@bicho-ID`).")


class PetChatHistory(BaseModel):
    messages: list[PetChatMessage]
    last_id: int = Field(description="Guarde e mande em `after` na próxima leitura.")
    more: bool = Field(description="Havia mais mensagens novas que o `limit`: as mais antigas ficaram de fora.")
    removed: list[int] | None = Field(default=None, description="Com `after`: as mensagens já lidas que foram apagadas.")


class PetChatSuggestions(BaseModel):
    mentions: list[PetChatMention]


class PetChatSent(BaseModel):
    sent: bool
    id: int


class PetChangelogEntry(BaseModel):
    date: date
    changes: list[str]


class PetBody(BaseModel):
    name: str
    run_id: int | None = None  # a pipeline que vira o monstrinho (as cartas, quem escolhe é o cardline); vazio: o ovo do rancho


class PetPick(BaseModel):
    pet_id: int  # o monstrinho da reserva


class PetSwap(PetPick):
    cost: int | None = None  # o preço da troca que a pessoa viu (`swap_cost`); com preço, a troca só sai se bater


class PetEggOpen(BaseModel):
    egg_id: int  # o ovo guardado (`pet_eggs`)
    name: str | None = None  # o nome do bichinho que nasce (sem ele, o sugerido)


class PetEggName(BaseModel):
    pet_id: int  # o que nasceu na reserva
    name: str


class PetFuse(BaseModel):
    a: int  # os dois do salão (ou da reserva) que viram um ovo
    b: int
    name: str


class PetPatch(BaseModel):
    name: str


class PetMoment(BaseModel):
    choice: str  # a resposta ao Momento Formador aberto (as chaves vêm em `pet.moments.open.choices`)
    pet: int | None = None  # outro bichinho vivo da conta (sem ele, o ativo)


class PetTeach(BaseModel):
    fight: str  # a luta (`pet.mind_day.teach.fights[].id`)
    move: int  # a jogada (`moves[].i`)
    verdict: str  # elogio ou bronca
    pet: int | None = None  # outro bichinho vivo da conta (sem ele, o ativo)


class PetOath(BaseModel):
    oath: str  # o Juramento (as chaves vêm em `pet.moments.oath.choices`)
    pet: int | None = None  # outro bichinho vivo da conta (sem ele, o ativo)


class PetGift(BaseModel):
    item: str  # a comida da sacola que vai de presente


class AccessTokenBody(BaseModel):
    name: str
    scope: str = "bichinho"
    days: int = 90


class PetChest(BaseModel):
    place: str  # o lugar dos baús a abrir
    chest_id: int | None = None  # o atalho do relatório abre apenas o próprio baú


class PetRuptureHold(BaseModel):
    place: str  # a frente que pode segurar a última leva


class PetRuptureLineup(BaseModel):
    order: list[str] = Field(default_factory=list, max_length=7)  # as frentes, da primeira à última; vazia tira a escalação


class PetPost(BaseModel):
    pet: int | None = None  # sem ele, o bichinho de quem entrou
    slot: int


class PetIntentComplete(BaseModel):
    round: float


class PetMilestone(BaseModel):
    place: str
    level: int


class PetReunionLineup(BaseModel):
    on: bool = True  # true escala o ativo na Reunião dos Filhos; false tira a escalação


class PetFocus(BaseModel):
    focus: str  # auto, escudo, cura ou golpe


class PetLair(BaseModel):
    place: str  # o lugar do chefão (o seu precisa estar lá)
    tier: int  # o grau, até o limite de salto acima do melhor
    use_cake: bool = False  # permite usar um Bolo de festa para cobrir as raras que faltarem


class PetCall(BaseModel):
    pets: list[int]  # os bichinhos dos amigos marcados
    ver: str | None = None  # a marca da prévia que a pessoa viu
    understood: bool = False  # o "entendi": eles quase não ajudam
    defense: bool = False  # usa o Berrante de reforço no muro da defesa
    ranch: bool = False  # usa o Berrante do rancho: `pets` são os moradores da conta


class PetAct(BaseModel):
    action: str  # comer | carinho | bronca | brincar | descansar | acordar | ir | comprar | treinar (sem o mini jogo)
    #              | vestir | tirar | forjar | desmontar (o equipamento)
    arg: str | None = None  # o tipo: a comida, o carinho, a bronca, a brincadeira, o lugar, o que comprar, a força, o item


class PetTrain(BaseModel):
    stat: str  # a força a treinar
    solo: bool = False  # sem o mini jogo: a nota sai do foco dele


class PetSpar(BaseModel):
    mode: str  # o que validar com o treinador: "ataque" ou "defesa"


class PetTrainEnd(BaseModel):
    token: str  # o que o começo do treino devolveu
    score: float  # a nota do mini jogo, de 0 a 1


class AccountDeleteBody(BaseModel):
    confirm: str  # o endereço do perfil, digitado para confirmar


class StorageBody(BaseModel):
    game: str
    name: str
    container: str = "fichario"  # fichario | caixa | deckbox | outro
    color: str | None = None  # #rrggbb
    run: int | None = None  # já guarda os exemplares desta pipeline do fichário (página e bolso de cada um)


class StoragePatch(BaseModel):
    name: str | None = None
    container: str | None = None
    color: str | None = None  # "" tira a cor (volta a do tipo)


class StoragePut(BaseModel):
    copies: list[int] = []  # os exemplares
    run: int | None = None  # ...ou os da pipeline do fichário
    from_list: int | None = None  # ...ou os que completam a lista (o deck guardado na caixa)


class StoragePhoto(BaseModel):
    upload: str | None = None  # o envio em partes (/api/uploads) com a foto; vazio tira a foto


class CopyStorage(BaseModel):
    storage: int | None = None  # vazio: o exemplar sai do lugar


class MediaBody(BaseModel):
    upload: str  # o envio em partes (/api/uploads) com a foto ou o vídeo
    role: str | None = None  # frente | verso | detalhe | reflexo


class PlaceChange(BaseModel):
    list: int
    inside: bool  # o exemplar fica na lista (ou não fica)


class PlaceBody(BaseModel):
    changes: list[PlaceChange]  # as chaves que a pessoa mexeu, na ordem: a última de cada lista vale


class CoverBody(BaseModel):
    media: int | None = None  # vazio: a capa de sempre (o recorte do scan ou a primeira mídia)


class UploadBody(BaseModel):
    filename: str
    size: int  # bytes do vídeo inteiro


class PackBody(BaseModel):
    set: str | None = None  # o set do booster (registro de selados)
    t: float | None = None  # só para incluir um booster que faltou: o instante no vídeo
    value: float | None = None  # valor editado do booster; null volta ao preço de mercado
    currency: str = "BRL"  # moeda de `value`


class PlanBody(BaseModel):
    plan: str  # "free" ou "premium"


class BotsBody(BaseModel):
    pausado: bool


class BossSessionBody(BaseModel):
    kind: str  # evento | reuniao | rainha | arena | ruptura | hora
    place: str = "praca"
    starts_at: str | None = None  # ISO 8601 com o fuso; vazio: agora
    minutes: float | None = None  # a duração; vazio: a de sempre do tipo
    queen: bool = False  # na Reunião, chama a Rainha depois dos três
    power: float = 1.0  # a potência só desta sessão: a vida e o golpe do chefão


class QueueOrderBody(BaseModel):
    ids: list[int]  # a fila na ordem nova (Admin → Fila)


class PartnerRunBody(BaseModel):
    source: int  # a pipeline que liberou o vídeo original para os parceiros
    user_id: int | None = None  # a conta que roda a pipeline nova (vazio: o administrador)
    narration: bool = True


class PushBody(BaseModel):  # a inscrição do navegador (PushSubscription.toJSON())
    endpoint: str
    keys: dict[str, str] = {}


class RerunBody(BaseModel):
    from_step: str | None = None


class UnsureChoice(BaseModel):
    card: str | None = None  # numa pipeline de cartas: a carta (id do catálogo)
    foil: bool = False
    set: str | None = None  # nos selados: o set e o produto do TCGplayer
    product_id: int | None = None


class CardPatch(BaseModel):
    foil: bool | None = None
    card: str | None = None  # trocar pela carta certa (id do catálogo)
    lists: list[int] | None = None  # na abertura: as listas em que a carta é marcada como nova ([] tira a marcação)
    lists_auto: bool = False  # volta as listas que o cardline achou


class RunPatch(BaseModel):
    """Só os campos enviados mudam (mandar só a moeda do vídeo não apaga o valor pago)."""

    paid: float | None = None
    paid_currency: str | None = None
    currency: str | None = None  # moeda do vídeo com overlay
    narration: bool | None = None  # liga/desliga a narração do vídeo
    narration_mode: str | None = None  # o que o roteiro automático escreve: "voz", "texto" (na tela) ou "ambos"
    music: str | None = None  # a música de fundo (id da biblioteca ou de uma enviada); null tira
    music_volume: int | None = None  # o volume da música, em % (5 a 100); null volta ao padrão (50)
    logo: str | None = None  # logo do vídeo (nome em data/logos); null tira
    colors: dict | None = None  # cores do overlay {"panel", "accent", "text"}; null volta às padrão
    layout: dict | None = None  # o lugar das peças do vídeo mexidas no Estúdio ({"logo": {x, y, s, r, o}, "brand": …}); null volta ao padrão
    camera2: dict | None = None  # a camada da câmera frontal ({mode, x, y, s, hidden, offset}); null volta ao canto padrão
    timeline: dict | None = None  # os tempos mexidos na linha do tempo do Estúdio ({"intro": s, "outro": s}); null volta ao padrão
    turn: int | None = None  # o giro do vídeo enviado, em graus no sentido do relógio (90, 180, 270); 0 ou null tira
    top_cards: bool | None = None  # as 3 cartas mais valiosas que podem sair no booster, na capa
    mute: bool | None = None  # o vídeo com overlay sem o som original (só os efeitos)
    list_progress: bool | None = None  # na abertura: o vídeo mostra a evolução das listas
    brand: bool | None = None  # o logo do cardline no canto do vídeo (só os planos pagos tiram)
    detect_foil: bool | None = None  # o passo que sugere quais cartas parecem foil
    lists: list[int] | None = None  # no cadastro: as listas em que as cartas entram (além da coleção)
    collection: bool | None = None  # no cadastro: as cartas entram na coleção (desligado: só na pipeline e nas listas)
    sets: list[str] | None = None  # os sets em que o scan procura as cartas ([] = achar sozinho); identifica de novo
    more_sets: list[str] | None = None  # sets a mais, além dos que o scan acha sozinho ([] tira); identifica de novo
    video_mode: str | None = None  # no cadastro em vídeo: "pilha", "mesa" ou "fichario" ("" volta ao automático); identifica de novo
    scan_sets: dict | None = None  # o editor de sets: {"auto": bool, "sets": [...], "more": [...], "skip": [...]}; identifica de novo
    output: str | None = None  # na exportação de uma lista (deck): "image" ou "video"; gera de novo
    background: str | None = None  # na exportação de uma lista: o fundo ("padrao", "liso", "carta", "foto" ou "mesa"); gera de novo
    style: str | None = None  # no vídeo da exportação: "desenho" ou "realista"; gera de novo
    base: bool | None = None  # num cadastro em pilha do administrador: a filmagem base (um modelo) do vídeo realista
    base_name: str | None = None  # o nome do modelo, como a página mostra ("" volta ao número da filmagem)
    base_private: bool | None = None  # o modelo só para o administrador (a filmagem de outra pessoa, para testar)
    base_crop: list[float] | None = None  # a parte da filmagem que aparece ([x0, y0, x1, y1] em fração; [] tira); prepara de novo
    template: int | str | None = None  # no vídeo realista: o modelo ("m3", em chroma key, ou o número da filmagem base); gera de novo
    sleeve: str | None = None  # no vídeo realista com um modelo em chroma key: a cor da sleeve (#RRGGBB; "" volta à preta); gera de novo
    format: str | None = None  # na imagem da exportação: "feed" (3:4) ou "stories" (9:16); gera de novo
    carousel: dict | None = None  # no carrossel da exportação: o tema, as pílulas e a curva, a capa, o idioma, o QR e a escala


class VideoModelBody(BaseModel):
    name: str | None = None  # o nome do modelo do vídeo realista, como a página mostra
    private: bool | None = None  # só o administrador usa (um teste)
    style: str | None = None  # "realista" ou "desenho" (as mãos de desenho animado, no estilo desenho da exportação)


class TemplateBody(BaseModel):
    name: str  # o nome do modelo ("Lorcana com narração"); o mesmo nome substitui o de antes
    style: dict | None = None  # o estilo, no formato das preferências (cores, lugar, capa e resumo, som, roteiro)


class DownloadBody(BaseModel):
    codes: list[str]  # os sets de Magic ou Pokémon a baixar numa sincronização só


class ScriptBody(BaseModel):
    lines: list[dict]  # [{"t": segundos, "texto": "..."}]
    voz: str | None = None  # voz do XTTS-v2 desta narração


class ClientBody(BaseModel):
    client_id: str
    client_secret: str


class PostBody(BaseModel):
    title: str = ""  # título (YouTube)
    caption: str = ""  # legenda (Instagram) ou descrição (YouTube)
    privacy: str = "public"  # só o YouTube tem visibilidade
    variant: str = "narrado"  # narrado | overlay
    tags: list[str] | None = None  # tags do YouTube (vazio = as sugeridas)
    publish_at: str | None = None  # programar: data e hora (ISO 8601, com fuso); vazio = agora


class LinkBody(BaseModel):
    url: str  # link do post (YouTube, Instagram ou TikTok)


class StatsBody(BaseModel):
    views: int | None = None
    likes: int | None = None
    comments: int | None = None
    shares: int | None = None
    saves: int | None = None


class TokenBody(BaseModel):
    token: str


class YouTubeLogin:
    """Conexão do canal do YouTube de cada usuário: o fluxo de dispositivo espera ele digitar o código em
    google.com/device."""

    def __init__(self):
        self.logins: dict[int, dict] = {}  # usuário → código mostrado na página e situação da espera

    def of(self, user_id: int) -> dict | None:
        return self.logins.get(user_id)

    def forget(self, user_id: int) -> None:
        self.logins.pop(user_id, None)

    def start(self, account: Settings) -> dict:
        info = youtube.start_device_login(account)
        state = {"user_code": info["user_code"], "verification_url": info.get("verification_url") or info.get("verification_uri"),
                 "expires_at": time.time() + float(info.get("expires_in", 1800)), "status": "waiting", "error": None}
        self.logins[account.account] = state
        threading.Thread(target=self._poll, args=(account, info["device_code"], float(info.get("interval", 5)), state),
                         daemon=True).start()
        return state

    def _poll(self, account: Settings, device_code: str, interval: float, state: dict) -> None:
        while self.logins.get(account.account) is state and time.time() < state["expires_at"]:
            time.sleep(interval)
            try:
                result = youtube.poll_device_login(account, device_code)
            except (youtube.YouTubeError, youtube.NotConnected, OSError) as e:
                state.update(status="error", error=str(e))
                return
            if result == "done":
                state["status"] = "done"
                return
            if result == "slow_down":
                interval += 5
        if state["status"] == "waiting":
            state.update(status="error", error=f"O código expirou sem a autorização do Google. {youtube.ACCESS_HINT}")


def session_cookie(header: str | None) -> str | None:
    if not header:
        return None
    jar = SimpleCookie()
    try:
        jar.load(header)
    except Exception:  # noqa: BLE001 - cookie malformado de outro site: sem sessão
        return None
    return jar[auth.COOKIE].value if auth.COOKIE in jar else None


# o que um perfil público mostra para quem não entrou: a página, a coleção, os selados, as estatísticas e as pipelines
PUBLIC_READ = re.compile(r"/api/(meta|collection|runs|runs/\d+|sealed|history|activity|pet|sets|lists|lists/\d+/browse|cards/[\w.-]+/prices)")
# os arquivos de uma pipeline que quem não é o dono pode abrir (o resto, como o log e o vídeo enviado, é só do dono)
SHOWN_FILES = re.compile(r"(overlay\.mp4|narrado\.mp4|overlay\.jpg|deck\.jpg|crops/[\w-]+\.jpg|carrossel/\d{2}\.png|carrossel\.zip)")


class AuthGate:
    """Toda a API, menos /api/auth, exige uma sessão. O cabeçalho X-Cardline-Owner mostra os dados de quem
    compartilhou com o usuário, e aí só leitura: qualquer ação é recusada.

    Com `Authorization: Bearer`, quem entra é um token de acesso (`with_token`): vale mais que o cookie, e fora do
    escopo dele a resposta é 403, inclusive no /api/auth."""

    def __init__(self, app, settings: Settings):
        self.app, self.settings = app, settings

    async def __call__(self, scope, receive, send):
        path = scope.get("path", "")
        if scope["type"] != "http" or not path.startswith("/api/"):
            return await self.app(scope, receive, send)
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
        if headers.get("authorization", "")[:7].lower() == "bearer ":  # um token de acesso: antes de tudo, até do /api/auth
            return await self.with_token(scope, receive, send, path, headers)
        if path.startswith(("/api/auth/", "/api/profiles/")):
            return await self.app(scope, receive, send)
        con = db.connect(self.settings.db_path)
        user = auth.request_user(con, self.settings, session_cookie(headers.get("cookie")))
        view = headers.get("x-cardline-owner", "")
        if user is None:  # sem entrar: só ver um perfil público, e só o que a página dele usa
            if not (view.isdigit() and scope["method"] in ("GET", "HEAD") and PUBLIC_READ.fullmatch(path)
                    and auth.is_public(con, int(view))):
                return await JSONResponse({"detail": "Entre com a sua conta do Google."}, 401)(scope, receive, send)
            user = auth.ANONYMOUS
        owner = user.id
        if view.isdigit() and int(view) != user.id:
            if scope["method"] not in ("GET", "HEAD"):
                return await JSONResponse({"detail": "Você está vendo a coleção de outra pessoa: só visualização."},
                                          403)(scope, receive, send)
            if not auth.can_see(con, self.settings, user, int(view)):
                return await JSONResponse({"detail": "Essa coleção não foi compartilhada com você."}, 403)(scope, receive, send)
            owner = int(view)
        token = auth.CURRENT.set(auth.Viewer(user, owner))
        try:
            await self.app(scope, receive, send)
        finally:
            auth.CURRENT.reset(token)

    async def with_token(self, scope, receive, send, path: str, headers: dict):
        """Um programa agindo pela pessoa: só nas rotas do escopo do token, e só na conta dela."""
        found = auth.token_user(db.connect(self.settings.db_path), headers["authorization"][7:].strip())
        if found is None:
            return await JSONResponse({"detail": "Token inválido, vencido ou revogado. Crie outro no Perfil."},
                                      401)(scope, receive, send)
        user, scope_name = found
        if not auth.token_allows(scope_name, path):
            return await JSONResponse({"detail": f"Este token é do escopo {scope_name} e não alcança {path}."},
                                      403)(scope, receive, send)
        view = headers.get("x-cardline-owner", "")
        if view and view != str(user.id):
            return await JSONResponse({"detail": "Um token age só na conta de quem o criou."}, 403)(scope, receive, send)
        token = auth.CURRENT.set(auth.Viewer(user, user.id, scope_name))
        acting = auth.API_ACTION.set(scope["method"] not in ("GET", "HEAD"))
        try:
            await self.app(scope, receive, send)
        finally:
            auth.API_ACTION.reset(acting)
            auth.CURRENT.reset(token)


class CacheRules:
    """Cache-Control de cada resposta, para o navegador e para quem está na frente (o Cloudflare guarda vídeos e
    imagens por padrão): os arquivos com dono nunca ficam num cache compartilhado, a API não fica em cache nenhum e
    a página revalida a cada abertura, então uma atualização aparece na hora.

    O CSS e o JS pedidos com a versão atual (`/app.js?v=…`, de `page_html`) nunca mudam naquele endereço: ficam
    guardados por um ano, no Cloudflare e no celular. No plano grátis, o Cloudflare às vezes atende o Brasil pelos EUA
    ou pela Europa, e revalidar cada arquivo era uma ida e volta até o PC de casa a cada abertura."""

    def __init__(self, app):
        self.app = app

    @staticmethod
    def rule(path: str, query: str = "") -> str | None:
        name = path.lstrip("/")
        if name in ASSETS and urllib.parse.parse_qs(query).get("v") == [asset_version(name)]:
            return "public, max-age=31536000, immutable"  # uma versão velha ou inventada não fica guardada
        if path.startswith("/brand/") or path in ICONS:
            return "public, max-age=86400"  # os logos e ícones mudam muito raramente: um dia de atraso serve
        if path.startswith("/api/"):
            return "no-store"
        if path == "/":
            return "private, no-cache"  # a raiz leva quem entrou para o endereço dele: nunca num cache compartilhado
        if path.startswith(("/runs/", "/logos/")):
            return "private, no-cache"
        if path.startswith(("/media/", "/guardados/")):
            return "private, max-age=604800"  # a mídia de um exemplar não muda (outra foto é outro arquivo)"
        if path.startswith(("/img/", "/set-icons/", "/vozes/", "/fotos/", "/lacrados/", "/musicas/")):
            return None  # catálogo público e fotos de perfil (o nome muda a cada foto): o cache comum serve
        return "no-cache"  # a página: index.html, app.js, app.css

    async def __call__(self, scope, receive, send):
        rule = self.rule(scope.get("path", ""), scope.get("query_string", b"").decode("latin-1")) if scope["type"] == "http" else None
        if rule is None:
            return await self.app(scope, receive, send)

        async def send_with_rule(message):
            if message["type"] == "http.response.start":
                headers = [(k, v) for k, v in message.get("headers", []) if k.lower() != b"cache-control"]
                message = {**message, "headers": [*headers, (b"cache-control", rule.encode())]}
            await send(message)

        await self.app(scope, receive, send_with_rule)


class CanonicalHost:
    """Quem chega pelo Cloudflare vai sempre para https e para o endereço público (`public_url`; sem ele, o domínio
    sem "www."): a sessão fica num endereço só, e um domínio antigo ou digitado errado leva para o certo. O acesso
    direto, pela rede de casa, não muda."""

    def __init__(self, app, settings: Settings | None = None):
        self.app = app
        public = settings.public_url if settings else ""
        self.canonical = urllib.parse.urlparse(public).hostname if public else None
        # o aidlepets também atende as rotas do bichinho que chegam pelo endereço do cardline (a regra do túnel): elas ficam
        # onde chegaram, porque os bots não seguem o redirecionamento
        self.pets_any_host = bool(settings) and settings.site == "aidlepets"

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope["headers"]}
        visitor, host = headers.get("cf-visitor", ""), headers.get("host", "")
        insecure = '"http"' in visitor.replace(" ", "")
        target_host = self.canonical or host.removeprefix("www.")
        if self.pets_any_host and not insecure and PET_ROUTES.fullmatch(scope.get("path", "")):
            target_host = host
        if visitor and (insecure or host != target_host):
            query = scope.get("query_string", b"").decode("latin-1")
            target = f"https://{target_host}{scope.get('path', '/')}{'?' + query if query else ''}"
            return await RedirectResponse(target, 308)(scope, receive, send)
        await self.app(scope, receive, send)


# as rotas do bichinho: as que o túnel do Cloudflare manda para o aidlepets quando chegam pelo endereço do cardline (os bots
# jogam por lá). São as do escopo `bichinho` dos tokens (`auth.TOKEN_SCOPES`), menos os avisos do sino, que são das duas
# páginas. A regra do túnel (`deploy/cloudflared.yml`) usa a mesma expressão
PET_ROUTES = re.compile(r"/api/(pet(/.*)?|pet-chat(/.*)?|ideas(/.*)?|bots/estado)")


class PostJobs:
    """Publicações pela API em segundo plano (envio do YouTube, processamento do Instagram); uma por vez."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.jobs: dict[tuple[int, str], dict] = {}  # (run_id, rede) → situação
        self.lock = threading.Lock()

    def of(self, run_id: int) -> dict[str, dict]:
        return {net: job for (rid, net), job in self.jobs.items() if rid == run_id}

    def start(self, run_id: int, network: str, work) -> None:
        with self.lock:
            if any(job["status"] == "sending" for job in self.jobs.values()):
                raise RuntimeError("Já há um vídeo sendo publicado; espere terminar.")
            job = {"status": "sending", "progress": 0.0, "message": "Começando", "error": None, "started_at": db.now()}
            self.jobs[(run_id, network)] = job
        threading.Thread(target=self._run, args=(work, job), daemon=True).start()

    @staticmethod
    def _run(work, job: dict) -> None:
        try:
            work(lambda fraction, message=None: job.update(progress=round(fraction, 3),
                                                           **({"message": message} if message else {})))
            job.update(status="done", progress=1.0)
        except Exception as e:  # noqa: BLE001 - qualquer falha vira mensagem na página
            job.update(status="failed", error=str(e))


# endereços que só valem em casa: o próprio PC, IPs da rede local e nomes sem domínio (o Instagram não chega neles)
LOCAL_HOST = re.compile(r"^(localhost|127\.|0\.0\.0\.0|\[|10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.|169\.254\.|[^.:]+(:\d+)?$)")


def public_base(settings: Settings, request: Request | None = None, *, port: int | None = None,
                fallback: str | None = None) -> str | None:
    """Endereço público do cardline (para o Instagram baixar o vídeo): o configurado, o do túnel pelo qual a
    página foi aberta, o que o ngrok informa na API local dele ou, por último, `fallback`."""
    if settings.public_url:
        return settings.public_url.rstrip("/")
    if request is not None:
        host = request.headers.get("x-forwarded-host") or request.headers.get("host") or ""
        if host and not LOCAL_HOST.match(host):
            return f"{request.headers.get('x-forwarded-proto', 'https')}://{host}"
        port = request.url.port or port
    try:
        tunnels = json.loads(urllib.request.urlopen("http://127.0.0.1:4040/api/tunnels", timeout=3).read())["tunnels"]
    except (OSError, ValueError, KeyError):
        return fallback
    for t in tunnels:
        if t.get("public_url", "").startswith("https://") and t.get("config", {}).get("addr", "").endswith(f":{port or 8000}"):
            return t["public_url"]
    return fallback


def local_time(value: str | datetime) -> str:
    """Data e hora no fuso do servidor, para as mensagens ("08/10 às 18:00")."""
    when = datetime.fromisoformat(value) if isinstance(value, str) else value
    return when.astimezone().strftime("%d/%m às %H:%M")


def edited(options: dict) -> bool:
    """A pipeline tem o vídeo editado (narrado.mp4): o roteiro ou a música de fundo."""
    return bool(options.get("narration") or options.get("music"))


def create_app(settings: Settings) -> FastAPI:
    pet_mod.ART_DIR = settings.images_dir  # a cor da arte das cartas de origem dos bichinhos
    push_job = push.PushJob(settings)
    runner = Runner(settings, on_notice=push_job.wake)
    sync_job = SyncJob(settings)
    yt = YouTubeLogin()
    jobs = PostJobs(settings)
    task_list: dict[tuple[str, int], Task] = {}  # (preços | redes, usuário): as Estatísticas de cada um mostram quando rodam

    def task(name: str, user_id: int) -> Task:
        if (name, user_id) not in task_list:
            task_list[(name, user_id)] = Task(settings, {"prices": "precos", "social": "redes"}[name], user_id)
        return task_list[(name, user_id)]

    edit_lock = threading.Lock()  # edições do scan.json não podem se intercalar
    settings.runs_dir.mkdir(parents=True, exist_ok=True)
    ollama = {"checked": 0.0, "available": False}

    # os dois sites no mesmo PC e no mesmo banco (`config.for_site`): o processo do aidlepets só cuida do bichinho, e o do
    # cardline, com o `pets_on_aidlepets`, deixa o bichinho para ele (o túnel leva as rotas do bichinho para lá). Cada
    # trabalho de fundo roda num processo só: a memória da luta ao vivo e das sessões de chefão é do processo, e a pipeline
    # interrompida só se recupera no cardline
    cards_here = settings.site != "aidlepets"
    pets_here = not cards_here or not settings.pets_on_aidlepets

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        if pets_here:
            petsessions.refresh(con())  # as sessões de chefão do painel (a agenda dos chefões as lê da memória)
        if not cards_here:  # o aidlepets: só a agenda do bichinho
            stop = threading.Event()
            threading.Thread(target=agenda, args=(stop,), name="aidlepets-agenda", daemon=True).start()
            yield
            stop.set()
            return
        auth.adopt(con(), settings)  # o que não tem dono (de antes das contas) fica com o administrador
        col_mod.link_uids(settings, con())  # as cópias de antes da coleção editável ganham a carta do scan
        col_mod.backfill_crops(con(), settings.root)  # e o recorte dela, para a foto da cópia
        media_mod.purge(settings, con())  # a mídia dos exemplares que saíram enquanto o servidor estava fora
        storages_mod.purge(settings, con())  # e as fotos dos lugares das contas que saíram
        pipeline.move_to_owner_folders(settings)  # as pipelines de antes das pastas por conta: runs/u<dono>/<id>
        for part in (settings.runs_dir / "_incoming").glob("*.part"):  # envios de antes de reiniciar: não continuam
            part.unlink(missing_ok=True)
        pipeline.recover_interrupted(settings)
        social.interrupted(con())
        job_log.interrupted(con())
        sync_job.resume()  # a fila das sincronizações de sets continua
        runner.start()
        stop = threading.Event()
        threading.Thread(target=agenda, args=(stop,), name="cardline-agenda", daemon=True).start()
        yield
        stop.set()

    # sem o /openapi.json e o /docs automáticos: eles mostravam a todos as rotas do administrador; o contrato das
    # automações é o recortado, em /api/pet/openapi (petopenapi)
    app = FastAPI(title="cardline", lifespan=lifespan, openapi_url=None, docs_url=None, redoc_url=None)
    app.add_middleware(AuthGate, settings=settings)
    app.add_middleware(CacheRules)  # por fora: vale também para as recusas do porteiro
    app.add_middleware(CanonicalHost, settings=settings)

    def con():
        return db.connect(settings.db_path)

    # --- quem está usando: o porteiro (AuthGate) diz quem é e de quem são os dados mostrados ---

    def viewer() -> auth.Viewer:
        v = auth.CURRENT.get()
        if v is None:
            raise HTTPException(401, "Entre com a sua conta do Google.")
        return v

    def me() -> int:
        """Quem usa a página: é em nome dele que tudo é criado e alterado."""
        return viewer().user.id

    def owner() -> int:
        """De quem são os dados mostrados: os dele, ou os de quem compartilhou (só leitura)."""
        return viewer().owner

    def acct(user_id: int | None = None) -> Settings:
        """As configurações com as credenciais (YouTube, Instagram, logos) de um usuário (por padrão, de quem usa)."""
        return dataclasses.replace(settings, account=me() if user_id is None else user_id)

    def run_row(run_id: int, write: bool = False, admin: bool = True):
        """A pipeline, se ela é do usuário (ou, só para ver, de quem compartilhou com ele). Para mudar (`write`), o administrador
        também alcança a de qualquer conta, com todas as funções (corrigir, reprocessar, mudar as opções, excluir); só ficam de
        fora (`admin=False`) as rotas que usam as redes sociais da pessoa (postar, vincular, atualizar os números)."""
        run = con().execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if run is None:
            raise HTTPException(404, "Pipeline não encontrada.")
        if run["user_id"] != (me() if write else owner()):
            if not (admin and write and auth.is_admin(con(), settings, viewer().user)):
                raise HTTPException(404, "Pipeline não encontrada.")
        return run

    def require_admin(what: str = "mexe no catálogo de sets") -> None:
        if not auth.is_admin(con(), settings, viewer().user):
            raise HTTPException(403, f"Só o administrador {what}.")

    def icon_url(r) -> str | None:
        """A miniatura (leve) do ícone, ou o próprio ícone se ela ainda não existir."""
        path = settings.root / r["icon"] if r["icon"] else None
        if not path or not path.exists():
            return None
        thumb = path.with_suffix(".thumb.webp")
        shown = thumb if thumb.exists() else path
        return f"/set-icons/{shown.name}?v={int(path.stat().st_mtime)}"

    def card_json(r) -> dict:
        local = image_path(settings, r["set_code"], r["id"])
        local_pt = image_path(settings, r["set_code"], r["id"], "pt")
        img = lambda p: f"/img/{p.relative_to(settings.images_dir).as_posix()}" if p.exists() else None  # noqa: E731
        # a imagem da fonte reserva aparece da nossa cópia (baixada no sync), não do site de lá
        shown = lambda url, p: (img(p) or url) if tcgdex.is_backup(url) else url  # noqa: E731
        return {
            "game": r["game"], "name": r["name"], "name_pt": r["name_pt"], "version": r["version"], "set": r["set_code"],
            "number": r["number"], "sort": r["sort_number"], "rarity": r["rarity"], "ink": r["ink"], "type": r["type"],
            "cost": r["cost"], "img": shown(r["image_normal"], local), "img_large": shown(r["image_large"], local),
            "img_pt": shown(r["image_pt"], local_pt),
            "local": img(local), "local_pt": img(local_pt),
            "tcg": r["tcgplayer_url"], "usd": r["usd"], "usd_foil": r["usd_foil"], "finish": db.finish(r),
        }

    def game_json(g: games.Game, c=None) -> dict:
        updated = c.execute("SELECT MAX(prices_updated_at) FROM cards WHERE game = ?", (g.key,)).fetchone()[0] if c else None
        return {"key": g.key, "name": g.name, "short": g.short, "color_label": g.color_label, "foil_label": g.foil_label,
                "prices_updated_at": updated,
                "pack_size": games.pack_size(settings, g), "langs": list(g.langs),
                "rarities": [[k, label, color] for k, (label, color) in g.rarities.items()],
                "colors": [[k, label, color] for k, (label, color) in g.colors.items()],
                "foil_only": sorted(g.foil_only), "deck_copies": g.deck.get("copies") or 4,
                "deck_formats": [{"key": k, "name": f["name"], "featured": bool(f.get("featured_copies"))} for k, f in g.deck_formats.items()],
                "list_examples": list(g.list_examples)}

    def set_booster(r) -> bool:
        return bool(r["booster"]) if r["booster"] is not None else is_booster_set(r["code"])

    def ollama_available() -> bool:
        if time.monotonic() - ollama["checked"] > 30:
            try:
                urllib.request.urlopen(os.environ.get("OLLAMA_HOST", "http://localhost:11434") + "/api/tags", timeout=1).close()
                ollama["available"] = True
            except OSError:
                ollama["available"] = False
            ollama["checked"] = time.monotonic()
        return ollama["available"]

    def pack_values(cards: list[dict], rows: dict) -> list[dict]:
        """Valor de cada booster do vídeo pelas cartas (na abertura e hoje); a coleção é a da maioria das cartas."""
        packs: dict[int, list[dict]] = {}
        for x in cards:
            packs.setdefault(x.get("pack") or 1, []).append(x)
        return [{"pack": p, "set": Counter(x.get("set") or rows[x["card_id"]]["set_code"] for x in xs).most_common(1)[0][0],
                 "cards": len(xs), "value_open": sum(x.get("price_usd") or 0 for x in xs),
                 "value_now": sum(db.price_usd(rows[x["card_id"]], x["foil"]) or 0 for x in xs)}
                for p, xs in sorted(packs.items())]

    card_sets: dict[int, tuple[tuple, frozenset]] = {}  # pipeline → (versão do scan.json, cartas distintas)

    def distinct_cards(run) -> frozenset:
        """As cartas distintas identificadas na pipeline, já com as edições (lidas de novo quando o scan muda)."""
        path = settings.root / run["dir"] / "scan.json"
        try:
            st = path.stat()
        except OSError:
            return frozenset()
        version = (st.st_mtime_ns, st.st_size)  # o tamanho também: duas gravações podem cair no mesmo tique do relógio
        cached = card_sets.get(run["id"])
        if not cached or cached[0] != version:
            cached = card_sets[run["id"]] = (version, frozenset(x["card_id"] for x in load_scan(path.parent)["cards"]))
        return cached[1]

    def duplicates(c) -> dict[int, list[int]]:
        """Pipelines repetidas: as que têm as mesmas cartas (sem contar ordem, foil nem cartas repetidas dentro
        delas), cada uma → as outras do grupo."""
        groups: dict[frozenset, list[int]] = {}
        for r in c.execute("SELECT id, dir FROM runs WHERE user_id = ? AND kind != 'deck' ORDER BY id", (owner(),)):  # só as do mesmo dono; o deck não é registro
            if ids := distinct_cards(r):
                groups.setdefault(ids, []).append(r["id"])
        return {rid: [o for o in g if o != rid] for g in groups.values() if len(g) > 1 for rid in g}

    def queue_ahead(c, run_id: int) -> int:
        ids = [r["id"] for r in pipeline.queue(c)]
        running = c.execute("SELECT COUNT(*) FROM runs WHERE status = 'running'").fetchone()[0]
        return running + (ids.index(run_id) if run_id in ids else 0)

    def run_json(c, run, detail: bool = False, dups: dict[int, list[int]] | None = None) -> dict:
        folder = settings.root / run["dir"]
        url = f"/runs/{folder.name}"
        scan = load_scan(folder) if (folder / "scan.json").exists() else None
        # os sets: os do passo "Detectar coleções" (já na página antes de as cartas terminarem), se ele é mais novo que o scan
        sets_info = scan
        if (folder / "sets.json").exists() and (scan is None or (folder / "sets.json").stat().st_mtime >= (folder / "scan.json").stat().st_mtime):
            try:
                sets_info = json.loads((folder / "sets.json").read_text())
            except ValueError:
                pass
        cards = scan["cards"] if scan else []
        boosters = scan.get("packs", []) if scan else []  # registro de selados: os boosters da pilha
        repeats = repeated(cards) if run["kind"] != "deck" else {}  # o deck tem as cópias de propósito (e não tem o instante)
        removed = scan.get("removed", []) if scan and run["kind"] != "lacrados" else []  # selados: boosters removidos
        unsure = scan.get("unsure", []) if scan else []  # o que o reconhecimento viu sem certeza: para conferir
        dismissed = scan.get("dismissed", []) if scan else []
        ids = sorted({x["card_id"] for x in cards + removed} | {
            o["card_id"] for x in unsure + dismissed for o in x.get("candidates", []) if "card_id" in o})
        rows = {r["id"]: r for r in c.execute(
            f"SELECT * FROM cards WHERE id IN ({','.join('?' * len(ids))})", ids)} if ids else {}
        priced = scan is not None and any("price_usd" in x for x in cards)
        steps = {r["name"]: dict(r) for r in c.execute("SELECT * FROM run_steps WHERE run_id = ?", (run["id"],))}
        out = {
            "id": run["id"], "kind": run["kind"], "game": run["game"], "status": run["status"], "step": run["step"],
            "progress": run["progress"],
            "message": run["message"], "error": (run["error"] or "").strip().splitlines()[-1:] or None,
            "video_name": run["video_name"], "created_at": run["created_at"], "recorded_at": run["recorded_at"],
            "photo": Path(run["video"] or "").suffix.lower() in photos.SUFFIXES,
            "started_at": run["started_at"], "finished_at": run["finished_at"], "resume_from": run["resume_from"],
            "paid": run["paid"], "paid_currency": run["paid_currency"], "paid_usd": run["paid_usd"],
            "options": json.loads(run["options"]), "sets": sets_info["sets"] if sets_info else None,
            "n_cards": len(cards), "packs": max((x["pack"] or 0 for x in cards), default=0),  # cadastro: sem booster
            "value_open": sum(x.get("price_usd") or 0 for x in cards) if priced else None,
            "value_now": sum(db.price_usd(rows[x["card_id"]], x["foil"]) or 0 for x in cards) if cards else None,
            "pack_values": pack_values(cards, rows) if run["kind"] == "abertura" and priced else [],
            "thumbs": [f"{url}/{x['crop']}" for x in cards if x.get("crop")][:24],
            # a capa da linha na lista: as três cartas que mais valem hoje (empate: a ordem do vídeo)
            "cover": [f"{url}/{x['crop']}" for x in sorted((x for x in cards if x.get("crop")),
                      key=lambda x: -(db.price_usd(rows[x["card_id"]], x["foil"]) or 0))[:3]],
            "overlay": f"{url}/overlay.mp4" if (folder / "overlay.mp4").exists() else None,
            "narrated": f"{url}/narrado.mp4" if edited(json.loads(run["options"]))
                        and (folder / "narrado.mp4").exists() else None,
            "poster": f"{url}/overlay.jpg" if (folder / "overlay.jpg").exists() else None,
            # a imagem da lista (o vídeo termina nela, mas na pipeline do vídeo ela não aparece)
            "image": f"{url}/deck.jpg" if run["kind"] == "deck" and (folder / "deck.jpg").exists()
                     and json.loads(run["options"]).get("output") != "video" else None,
            # o carrossel: as páginas, em ordem, e o ZIP com todas
            "carousel": {"pages": [f"{url}/{f}" for f in carousel_mod.files(folder)], "zip": f"{url}/{carousel_mod.ZIP_NAME}"}
                        if run["kind"] == "deck" and json.loads(run["options"]).get("output") == "carousel"
                        and (folder / carousel_mod.ZIP_NAME).exists() else None,
            "posts": social.posts(c, run["id"]), "post_jobs": jobs.of(run["id"]), "scheduled": social.scheduled(c, run["id"]),
            "duplicates": (duplicates(c) if dups is None else dups).get(run["id"], []), "repeated": len(repeats),
            "unsure": to_review(scan) if scan else 0,
            # quantas rodam antes dela (de todas as contas, na ordem da fila, que o administrador pode mudar)
            "queue_ahead": queue_ahead(c, run["id"]) if run["status"] == "queued" else None,
            "steps": [{"name": n, "label": pipeline.label(run["kind"], n, json.loads(run["options"])), **{k: steps.get(n, {}).get(k) for k in
                       ("status", "message", "started_at", "finished_at")},
                       "parts": json.loads(steps[n]["parts"]) if steps.get(n, {}).get("parts") else None}  # as etapas de dentro do passo
                      for n in pipeline.steps_for(run["kind"])],
        }
        if run["kind"] == "lacrados":
            market = {r["product_id"]: r["usd"] for r in c.execute(  # o booster e os outros selados de um set: por produto
                "SELECT product_id, usd FROM sealed WHERE run_id = ? AND product_id IS NOT NULL", (run["id"],))}
            now_of = lambda p: p["manual_usd"] if p.get("manual_usd") is not None else market.get(p.get("product_id")) or p.get("price_usd")  # noqa: E731
            out.update(packs=len(boosters), thumbs=[f"{url}/{p['crop']}" for p in boosters if p.get("crop")][:24],
                       cover=[f"{url}/{p['crop']}" for p in boosters if p.get("crop")][:3],
                       value_open=sum(p.get("price_usd") or 0 for p in boosters) if any("price_usd" in p for p in boosters) else None,
                       value_now=sum(now_of(p) or 0 for p in boosters) if boosters else None)
        if run["kind"] == "deck" and cards:  # sem recortes: a capa da linha são as cartas que mais valem, pela imagem oficial
            best = sorted({x["card_id"] for x in cards if x["card_id"] in rows},
                          key=lambda cid: -(db.price_usd(rows[cid], False) or 0))
            out.update(cover=[u for cid in best[:3] if (u := card_json(rows[cid])["img"])], thumbs=[])
        if detail:
            # de onde a identificação pode recomeçar sem ler o vídeo de novo (o estado guardado vale): "Rodar de novo daqui"
            out["resume_points"] = [{"value": f"scan:{key}", "label": label} for key, label in pipeline.scan_resume_points(settings, run)
                                    ] if run["status"] not in ("queued", "running") else []
            gone = {r["scan_uid"]: r["reason"] for r in c.execute(  # as que saíram da coleção (removidas ou trocadas)
                "SELECT scan_uid, reason FROM collection_out WHERE run_id = ?", (run["id"],))}
            marks = (lists_mod.run_marks(c, run["user_id"], run["game"], run["id"], cards)  # só o dono vê as suas listas
                     if run["kind"] == "abertura" and run["user_id"] == viewer().user.id
                     and not json.loads(run["options"]).get("partner_video") else [[] for _ in cards])
            number_of = {card_uid(x): n for n, x in enumerate(cards, 1)}
            out["cards"] = [
                {
                    "lists": x["lists"] if x.get("lists_edited") else marks[n - 1], "lists_auto": marks[n - 1],
                    "lists_edited": bool(x.get("lists_edited")),
                    "n": n, "uid": card_uid(x), "card": x["card_id"], "foil": x["foil"], "foil_reason": x.get("foil_reason"),
                    "lang": x.get("lang"), "page": x.get("page"), "pocket": x.get("pocket"),  # o fichário virtual
                    "pack": x["pack"], "slot": x["slot"], "t": x["t"], "t_end": x.get("t_end"), "price_open": x.get("price_usd"),
                    "price_now": db.price_usd(rows[x["card_id"]], x["foil"]),
                    "crop": f"{url}/{x['crop']}" if x.get("crop") else None, "inliers": x.get("inliers"),
                    "manual": x.get("manual", False), "check": x.get("check"),
                    "repeat_of": repeats[n - 1] + 1 if n - 1 in repeats else None,  # nº da 1ª aparição da carta
                    # a carta que saiu de vista e voltou ao mesmo lugar logo depois de outra: pode ser a mesma (`pile.merge_phantoms`)
                    "maybe_same": number_of.get(x.get("maybe_same_as")),
                    "out": gone.get(card_uid(x)),
                }
                for n, x in enumerate(cards, 1)
            ]
            out["removed"] = [
                {"uid": card_uid(x), "card": x["card_id"], "foil": x["foil"], "t": x["t"],
                 "crop": f"{url}/{x['crop']}" if x.get("crop") else None, "removed_at": x.get("removed_at")}
                for x in removed
            ]
            item_json = lambda x: {**{k: x.get(k) for k in ("uid", "reason", "t", "rarity", "shown", "pack_size",
                                                                                "page", "pocket")},  # noqa: E731
                                   "crop": f"{url}/{x['crop']}" if x.get("crop") else None,
                                   "candidates": [o for o in x.get("candidates", []) if o.get("card_id") in rows
                                                  or "product_id" in o]}
            out["unsure_items"] = [item_json(x) for x in unsure]
            video = Path(run["video"] or "")
            if (folder / video.name).is_file() and (run["user_id"] == viewer().user.id
                                                    or auth.is_admin(c, settings, viewer().user)):
                out["original"] = f"{url}/{video.name}"  # o que foi enviado (só o dono e o administrador abrem)
            out["foil_hints"] = [{"uid": card_uid(x), "card": x["card_id"], "crop": f"{url}/{x['crop']}" if x.get("crop") else None,
                                  "t": x.get("t")} for x in foil_hints(scan)] if scan and run["kind"] != "lacrados" else []
            out["set_hint"] = run["set_hint"].split(",") if run["set_hint"] else []  # escolhidos pela pessoa
            out["video_mode_scan"] = (scan or {}).get("video_mode")  # o jeito de ler que o último scan usou (o automático decide)
            out["album"] = (scan or {}).get("album")  # o fichário: as páginas, os bolsos de cada uma e os sem carta identificada
            st = c.execute("SELECT id, name FROM storages WHERE run_id = ? AND user_id = ?", (run["id"], run["user_id"])).fetchone()
            out["storage"] = {"id": st["id"], "name": st["name"]} if st else None  # o fichário guardado (o lugar ligado à pipeline)
            out["weak_sets"] = [w for w in (sets_info or {}).get("weak_sets", []) if w["code"] not in (sets_info or {}).get("sets", [])]
            out["dismissed"] = [item_json(x) for x in dismissed]
            out["card_info"] = {cid: card_json(r) for cid, r in rows.items()}
            if run["kind"] == "lacrados":
                pack_json = lambda p: {"uid": p["uid"], "set": p["set"], "set_name": p.get("set_name"), "t": p["t"],  # noqa: E731
                                       "price_open": p.get("price_usd"), "price_now": now_of(p), "value_usd": p.get("manual_usd"),
                                       "crop": f"{url}/{p['crop']}" if p.get("crop") else None, "inliers": p.get("inliers"),
                                       "manual": p.get("manual", False), "name": p.get("name") or "Booster Pack",
                                       "product": bool(p.get("product")), "product_id": p.get("product_id")}
                out["pack_items"] = [{"n": n, **pack_json(p)} for n, p in enumerate(boosters, 1)]
                out["removed"] = [pack_json(p) for p in (scan or {}).get("removed", [])]
            script = narration.load_script(folder) or {}
            run_options = json.loads(run["options"])
            out["narration"] = {"enabled": bool(run_options.get("narration")), "mode": run_options.get("narration_mode") or "voz",
                                "lines": script.get("lines", []), "source": script.get("source"),
                                "writer": script.get("writer"), "voz": script.get("voz") or settings.narration_voice}
            out["narration"]["rec_durs"] = {line["gravacao"]: round(rec[1], 2) for line in out["narration"]["lines"]  # a barra da voz no Estúdio
                                            if line.get("gravacao") and (rec := narration.recorded(folder, line))}
            if out["narration"]["enabled"]:  # para a página prender as falas na capa, nas cartas e no resumo
                meta = timing(folder / "overlay.mp4")
                out["narration"].update(intro=meta.get("intro", 0.0), summary=meta.get("summary"))
            # a capa que os instantes das falas contam (`follow_intro` soma a diferença ao narrar; sem roteiro, 0)
            out["narration"]["script_intro"] = script.get("intro", 0.0)
            if scan and run["kind"] == "deck":
                out["post_suggestion"] = social.deck_suggestion(scan, settings.youtube_tags, social.site_name(settings.public_url))
            elif scan and run["kind"] in pipeline.VIDEO_KINDS:
                names = {r["code"]: r["name"] for r in c.execute("SELECT code, name FROM sets")}
                site = social.site_name(settings.public_url)  # o convite da legenda: "feito pelo www.cardline.com.br"
                out["post_suggestion"] = (social.sealed_suggestion(scan, names, settings.youtube_tags, site)
                                          if run["kind"] == "lacrados" else social.suggestion(scan, names, settings.youtube_tags, site))
            if run["user_id"] == viewer().user.id:  # o log e o erro completo (caminhos do servidor) são só do dono
                log = folder / "pipeline.log"
                lines = log.read_text(errors="replace").splitlines()[-120:] if log.exists() else []
                out["log"] = "\n".join(line.rsplit("\r", 1)[-1] for line in lines)
                out["error_full"] = run["error"]
        if run["user_id"] != viewer().user.id:
            out["error"] = None
        return out

    # --- API -----------------------------------------------------------------------------------

    @app.get("/api/meta")
    def meta():
        c = con()
        fx = usd_brl(settings)
        rates = {"USD": 1.0, **({"BRL": fx[0]} if fx else {})}
        indexed = set(indexed_sets(settings))
        return {
            "currency": settings.currency if settings.currency in rates else "USD",
            "rates": rates, "rate_day": fx[1] if fx else None, "pack_size": settings.pack_size,
            # qual site é este e, no cardline sem o bichinho, para onde ele foi (a página tira a aba e leva os links para lá)
            "site": settings.site, "pets_url": "" if pets_here else (settings.aidlepets_url or "").rstrip("/"),
            "steps": [{"name": n, "label": label} for n, label in pipeline.STEPS],
            "kinds": [{"name": k, "label": label, "steps": names} for k, (label, names) in pipeline.KINDS.items()],
            "games": [game_json(g, c) for g in games.GAMES.values()],
            # o estado de conservação de um exemplar e quanto do preço de mercado ele vale nele
            "conditions": [{"code": k, "label": db.CONDITION_LABELS[k], "factor": f} for k, f in db.CONDITIONS.items()],
            # Lorcana inteiro; de Magic e Pokémon, os sets já baixados (são centenas)
            "sets": [{"code": r["code"], "game": r["game"], "short": games.short_code(r["code"]), "name": r["name"],
                      "name_pt": r["name_pt"], "booster": set_booster(r), "icon": icon_url(r),
                      "released_at": r["released_at"],
                      "indexed": r["code"] in indexed}  # reconhecido em vídeo (tem o índice)
                     for r in c.execute("SELECT * FROM sets WHERE game = 'lorcana' OR code IN"
                                        " (SELECT DISTINCT set_code FROM cards WHERE game != 'lorcana')"
                                        " ORDER BY released_at, code")],
            "rarities": [[k, label, color] for k, (label, color) in rarity.RARITIES.items()],
            "inks": [[k, label, color] for k, (label, color) in rarity.INKS.items()],
            "prices_updated_at": c.execute("SELECT MAX(prices_updated_at) FROM cards").fetchone()[0],
            "youtube": youtube.status(acct()), "instagram": instagram.status(acct()),
            "logo": {"default": logo.default(acct()), "corner": settings.logo_corner, "opacity": settings.logo_opacity,
                     "size": LOGO_SIZE, "margin": LOGO_MARGIN, "limits": LAYOUT_LOGOS},
            "layout_sizes": LAYOUT_SIZES,
            "narration": {"unavailable": narration.unavailable(), "voice": settings.narration_voice,
                          "voices": [{**v, "sample": f"/vozes/{v['file']}" if v.get("file") else None}
                                     for v in narration.voices(settings)],
                          "writer": settings.narration_writer or None, "modes": narration.MODES},
            "music": {"volume": music_mod.VOLUME, "volumes": music_mod.VOLUMES, "library": [{"id": m["id"], "name": m["name"], "author": m["author"], "group": m["group"],
                                   "url": f"/musicas/{m['file']}"}
                                  for m in music_mod.library()],
                      "mine": [{**m, "url": f"/api/music/{m['id']}"} for m in music_mod.mine(settings, owner())]},
            "captions": {"styles": captions.STYLES, "positions": list(captions.PLACES), "palette": captions.PALETTE,
                         "default_color": captions.DEFAULT_COLOR, "default_pos": captions.DEFAULT_POS,
                         "max_chars": captions.MAX_CHARS, "sizes": captions.SIZES, "turn": captions.TURN,
                         "durs": captions.DURS},
            "foil": {"unavailable": foilvision.unavailable()},
            # os modelos do vídeo realista da exportação que quem vê pode usar, o padrão primeiro (sem nenhum, a página não
            # oferece o realista): os em chroma key ("kind": "chroma", com o fundo e a sleeve escolhidos) e as filmagens base
            "video_bases": deckart.video_models(settings, c, viewer().user.id if viewer().user else None),
            "verify": {"default": bool(settings.verify_model),
                       "model": settings.verify_model or pipeline.DEFAULT_VERIFY_MODEL,
                       "available": ollama_available()},
        }

    @app.get("/api/collection")
    def collection():
        c = con()
        rows = c.execute("SELECT * FROM collection WHERE user_id = ? ORDER BY added_at, pack, slot", (owner(),)).fetchall()
        card_rows = {r["id"]: r for r in c.execute(
            "SELECT * FROM cards WHERE id IN (SELECT card_id FROM collection WHERE user_id = ?)", (owner(),))}
        me_id = viewer().user.id
        in_trade = {r[0]: r[1] for r in c.execute(  # só as negociações de quem olha (nunca as do dono com outra pessoa)
            "SELECT i.collection_id, t.id FROM trade_items i JOIN trades t ON t.id = i.trade_id WHERE t.status = 'open'"
            " AND ? IN (t.user_a, t.user_b) AND i.collection_id IS NOT NULL", (me_id,))} if me_id else {}
        mine = {r[0] for r in c.execute("SELECT id FROM trades WHERE ? IN (user_a, user_b)", (me_id,))} if me_id else set()
        lplan = lists_mod.plan(c, owner())  # as cópias que completam uma lista ficam fora das negociações
        shots = media_mod.of_user(c, owner())
        kept = storages_mod.where(c, owner())  # onde cada exemplar está guardado (o fichário preto, a caixa azul)
        clip_runs: dict[int, bool] = {}  # o dono pode tirar o clipe do vídeo da pipeline (o vídeo e o rastro ainda estão aqui)

        def clip_ok(r) -> bool:
            if not r["run_id"] or not r["scan_uid"] or any(m["source"] == "scan" and m["kind"] == "clip" for m in shots.get(r["id"], [])):
                return False
            if r["run_id"] not in clip_runs:
                clip_runs[r["run_id"]] = clips_mod.available(settings, c, r)
            return clip_runs[r["run_id"]]
        own_view = owner() == me_id
        owned: dict = {}
        for r in rows:
            key = (r["card_id"], bool(r["foil"]), r["lang"])
            entry = owned.setdefault(key, {"card": r["card_id"], "foil": key[1], "lang": r["lang"], "qty": 0, "copies": [],
                                           "price": db.price_usd(card_rows[r["card_id"]], key[1])})
            entry["qty"] += 1
            entry["copies"].append({"id": r["id"], "run": r["run_id"], "pack": r["pack"], "slot": r["slot"],
                                    "crop": f"/runs/{r['run_id']}/{r['crop']}" if r["crop"] and r["run_id"] else None,  # a foto da cópia
                                    "t": r["video_time"], "t_end": r["video_end"], "uid": r["scan_uid"],  # a carta no scan da pipeline (o link para o vídeo)
                                    "paid": r["price_usd"], "added": r["added_at"],
                                    "condition": r["condition"], "condition_by": r["condition_by"],
                                    "media": shots.get(r["id"], []),  # as fotos e os clipes do exemplar
                                    "storage": kept.get(r["id"]),
                                    **({"clip_ok": clip_ok(r), "placed": lplan.placed.get(r["id"], []),
                                        "side": [lid for lid in lplan.placed.get(r["id"], []) if (r["id"], lid) in lplan.placed_side]}
                                       if own_view else {}),
                                    "edited": r["edited_at"], "trade": in_trade.get(r["id"]),
                                    "received": (r["trade_id"] if r["trade_id"] in mine else True) if r["trade_id"] else None,
                                    # o dono vê as listas que a cópia completa e se ele a liberou; os outros, só se ela é reservada
                                    **({"lists": lplan.reserved.get(r["id"]),
                                        "freed": bool(r["tradable"]) and r["id"] in lplan.used} if own_view
                                       else {"locked": r["id"] in lplan.reserved})})
        return {"cards": {cid: card_json(r) for cid, r in card_rows.items()}, "owned": list(owned.values())}

    # --- negociação de cartas entre duas contas (trades.py); sempre em nome de quem entrou ---

    def trade_error(e: Exception) -> HTTPException:
        if isinstance(e, trades.ShareNeeded):  # a página pergunta se pode compartilhar e manda de novo
            return HTTPException(428, {"message": str(e), "share": True})
        code = {LookupError: 404, PermissionError: 403, trades.Conflict: 409}.get(type(e), 400)
        return HTTPException(code, str(e))

    def person(c, user_id: int) -> dict:
        u = auth.get_user(c, user_id)  # o nome e o endereço, nunca o e-mail
        return {"id": user_id, "handle": u.handle, "name": u.name, "picture": u.picture} if u else {"id": user_id}

    def share_list(c, owner_id: int) -> list[dict]:
        """Com quem você compartilha: o e-mail digitado, ou a conta da negociação (o nome e o endereço)."""
        return [{"user": person(c, x["user"])} if "user" in x else x for x in auth.shares(c, owner_id)]

    def trade_json(c, t, detail: bool = False) -> dict:
        uid = viewer().user.id
        them = trades.other(t, uid)
        its = trades.items(c, t["id"])
        ids = [i["card"] for i in its if i["card"]]
        cards = {r["id"]: r for r in c.execute(
            f"SELECT * FROM cards WHERE id IN ({','.join('?' * len(ids))})", ids)} if ids else {}
        for i in its:
            if i["card"]:  # o selado já vem com o preço de mercado dele; a carta, no estado do exemplar
                price = db.price_usd(cards[i["card"]], i["foil"]) if i["card"] in cards else None
                i["price"] = None if price is None else price * db.condition_factor(i["condition"])
        live = [i for i in its if trades.active(i) or t["status"] == "done" and not i["refused"]]
        version = trades.version(c, t["id"])
        mine, theirs = (t["agreed_a"], t["agreed_b"]) if t["user_a"] == uid else (t["agreed_b"], t["agreed_a"])
        other = person(c, them)
        if detail:  # se você vê a coleção da outra pessoa (o link na negociação) e se ela vê a sua
            them_user, me_user = auth.get_user(c, them), viewer().user
            other["visible"] = auth.can_view(c, me_user, them)
            other["sees_me"] = them_user is not None and auth.can_view(c, them_user, uid)
        out = {
            "id": t["id"], "status": t["status"], "other": other, "created_at": t["created_at"],
            "updated_at": t["updated_at"], "closed_at": t["closed_at"], "closed_by_me": t["closed_by"] == uid,
            "version": version, "agreed": {"me": mine == version, "other": theirs == version},
            "receive": {"n": sum(i["owner"] == them for i in live), "usd": sum(i["price"] or 0 for i in live if i["owner"] == them)},
            "give": {"n": sum(i["owner"] == uid for i in live), "usd": sum(i["price"] or 0 for i in live if i["owner"] == uid)},
            "cards": [i["card"] for i in its if i["owner"] == them and i["card"]][:6],
            # a capa da linha na lista: os três itens que mais valem, dos dois lados (carta ou foto do selado)
            "cover": [{"card": i["card"], "lang": i["lang"]} if i["card"] else {"image": i["image"]}
                      for i in sorted(live or its, key=lambda i: -(i["price"] or 0))[:3]],
        }
        out["waiting"] = (None if t["status"] != "open" else "me" if not out["agreed"]["me"]
                          else "other" if not out["agreed"]["other"] else None)
        if detail or out["cards"] or any("card" in x for x in out["cover"]):
            out["card_info"] = {cid: card_json(r) for cid, r in cards.items()}
        if detail:
            out["items"] = its
            trade_origins(c, its, uid)
        return out

    def trade_origins(c, its, uid: int) -> None:
        """De onde veio cada exemplar da negociação, para o detalhe dele: o tipo e a data da pipeline (ou de quando entrou
        na coleção). Os do próprio, também a pipeline, o lugar e o instante no vídeo (o link para ela) e o valor de quando
        pegou; os da outra pessoa, não: a pipeline e o valor pago são dela."""
        ids = [i["copy"] for i in its if i.get("copy")]
        if not ids:
            return
        rows = {r["id"]: r for r in c.execute(
            "SELECT c.id, c.run_id, c.pack, c.slot, c.video_time, c.scan_uid, c.added_at, c.price_usd, c.trade_id,"
            " r.kind, r.video, r.recorded_at, r.created_at AS run_at FROM collection c LEFT JOIN runs r ON r.id = c.run_id"
            f" WHERE c.id IN ({','.join('?' * len(ids))})", ids)}
        for i in its:
            r = rows.get(i.get("copy"))
            if r is None:
                continue
            ran = r["run_id"] is not None and r["kind"] is not None
            i["origin"] = {"kind": r["kind"] if ran else None, "at": (r["recorded_at"] or r["run_at"]) if ran else r["added_at"],
                           "photo": ran and Path(r["video"] or "").suffix.lower() in photos.SUFFIXES,
                           "received": r["trade_id"] is not None}
            if i["owner"] == uid:
                i["origin"].update({"run": r["run_id"], "pack": r["pack"], "slot": r["slot"], "t": r["video_time"],
                                    "uid": r["scan_uid"], "paid": r["price_usd"]})

    @app.get("/api/push")
    def push_info():
        """A chave pública do cardline (para o navegador se inscrever) e quantos aparelhos recebem os avisos."""
        return {"key": push.public_key(settings), "devices": push.devices(con(), me())}

    @app.post("/api/push")
    def push_subscribe(body: PushBody, request: Request):
        """Este aparelho passa a receber os avisos com o cardline fechado (Web Push)."""
        if not body.keys.get("p256dh") or not body.keys.get("auth"):
            raise HTTPException(400, "Inscrição de push sem as chaves do aparelho.")
        try:
            push.subscribe(con(), me(), body.endpoint, body.keys["p256dh"], body.keys["auth"], request.headers.get("user-agent"))
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        return {"devices": push.devices(con(), me())}

    @app.post("/api/push/remove")
    def push_unsubscribe(body: PushBody):
        push.unsubscribe(con(), me(), body.endpoint)
        return {"devices": push.devices(con(), me())}

    @app.post("/api/push/test")
    def push_test():
        """Um aviso de teste para os aparelhos da conta."""
        user = viewer().user
        sent = push.send_test(settings, con(), user.id, user.handle)
        if not sent:
            raise HTTPException(502, "O aviso de teste não saiu: desative e ative de novo as notificações neste aparelho.")
        return {"sent": sent}

    @app.get("/api/notifications")
    def notifications_list():
        """Os avisos de quem entrou (pipeline que terminou, mudança numa negociação) e quantos não foram lidos."""
        c = con()
        return {"unread": notify.unread(c, me()), "items": notify.of(c, me())}

    @app.post("/api/notifications/read")
    def notifications_read():
        notify.mark_read(con(), me())
        return {"unread": 0}

    @app.get("/api/trades")
    def trade_list():
        c = con()
        return [trade_json(c, t) for t in trades.of(c, me())]

    @app.get("/api/people")
    def people(q: str = ""):
        """A busca de @ da nova negociação (só perfis abertos ou compartilhados com você)."""
        return auth.search_people(con(), viewer().user, q)

    # --- o Início: seguir, o feed e os rankings ---

    def handle_user(handle: str) -> auth.User:
        target = auth.by_handle(con(), handle)
        if target is None:
            raise HTTPException(404, "Esse perfil não existe.")
        return target

    # --- o bichinho (pet.py) ---

    def pet_call(fn, *args):
        """As regras do bichinho falam por exceção: o que falta fazer (400), o que não existe para quem pede (404) e o
        limite do dia (429). A rota vira a origem do que o bichinho ganha e gasta (`petmetrics.source`) e o uso do dia."""
        mod = fn.__module__.rsplit(".", 1)[-1]
        name = fn.__name__.lstrip("_") if mod == "pet" else f"{mod.removeprefix('pet')}.{fn.__name__.lstrip('_')}"  # "act", "defense.view"
        if name == "act" and len(args) > 2 and isinstance(args[2], str):
            name = f"act:{args[2]}"  # o cuidado, a compra, a ida: a ação que a página mandou
        petmetrics.set_source(name)
        who = args[1] if len(args) > 1 else None
        uid = who if isinstance(who, int) else getattr(who, "id", None)
        if uid:
            petmetrics.visit(uid, name)
        try:
            return fn(*args)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        except LookupError as e:
            raise HTTPException(404, str(e)) from e
        except pet_mod.Limit as e:
            raise HTTPException(429, str(e)) from e

    @app.get("/api/pet")
    def pet_view():
        """O bichinho da conta mostrada. Na do próprio dono, a leitura passa para ele as pipelines que terminaram."""
        who = viewer().user
        petmetrics.set_source("ver")
        if who.id:
            petmetrics.visit(who.id, "ver")
        return pet_mod.view(con(), owner(), who)

    @app.get(petopenapi.PATH)
    def pet_openapi():
        """O contrato das automações do bichinho (OpenAPI 3.1): as rotas que o token do escopo alcança, o que cada uma
        faz e quando usar, o catálogo das ações e os números do boletim."""
        return petopenapi.spec(app)

    @app.get(petmanual.PATH)
    def pet_manual(formato: str = "json"):
        """O manual do jogador do bichinho, por seção (o texto em Markdown e em HTML, e o que um programa precisa saber).
        Com `formato=md`, o manual inteiro em Markdown. A página mostra em Mais → Manual."""
        if formato == "md":
            return Response(petmanual.markdown(), media_type="text/markdown; charset=utf-8")
        if formato != "json":
            raise HTTPException(400, "Use formato=json ou formato=md.")
        return petmanual.data()

    @app.post("/api/pet", status_code=201)
    def pet_hatch(body: PetBody):
        """O gacha: o cardline escolhe as cartas da pipeline e elas viram um monstrinho (com um ativo, ele vai para a
        reserva). Devolve a tela e, em `result`, o que saiu (as cartas, a raridade, as estrelas, o brilho e o desenho da
        revelação)."""
        c = con()
        result = pet_call(pet_mod.derive, c, me(), body.run_id, None, body.name)
        return pet_mod.view(c, me(), viewer().user) | {"result": result}

    @app.post("/api/pet/eggs/open", status_code=201)
    def pet_egg_open(body: PetEggOpen):
        """A chocadeira do rancho: abre um ovo guardado. Devolve a tela e, em `result`, o que nasceu (como o gacha da
        pipeline: a raridade, as estrelas, o brilho e o desenho da revelação) e de onde o ovo veio."""
        c = con()
        result = pet_call(pet_mod.open_egg, c, me(), body.egg_id, body.name)
        return pet_mod.view(c, me(), viewer().user) | {"result": result}

    @app.post("/api/pet/eggs/name")
    def pet_egg_name(body: PetEggName):
        """O nome do bichinho que acabou de nascer na reserva (a chocadeira e a fusão: o nome vem depois da revelação)."""
        c = con()
        pet_call(pet_mod.rename_reserve, c, me(), body.pet_id, body.name)
        return pet_mod.view(c, me(), viewer().user)

    @app.post("/api/pet/swap")
    def pet_swap(body: PetSwap):
        """Troca de lugar: o monstrinho vira o ativo, e o ativo fica no lugar dele (a reserva, a vaga do rancho ou a Arena).
        A primeira troca de cada um no dia é grátis; depois, `cost` precisa ser o `swap_cost` da hora (409 se mudou)."""
        c = con()
        try:
            done = pet_call(pet_mod.swap, c, me(), body.pet_id, None, body.cost)
        except pet_mod.PriceChanged as e:
            raise HTTPException(409, str(e)) from e
        return pet_mod.view(c, me(), viewer().user) | {"swap": done}

    @app.post("/api/pet/release")
    def pet_release(body: PetPick):
        """A despedida de um monstrinho da reserva (ou do rancho): ele vai para o salão e deixa cristais pelo que viveu."""
        c = con()
        crystals = pet_call(pet_mod.release, c, me(), body.pet_id)
        return pet_mod.view(c, me(), viewer().user) | {"result": {"crystals": crystals}}

    @app.post("/api/pet/fuse", status_code=201)
    def pet_fuse(body: PetFuse):
        """A fusão: dois do salão (ou da reserva) viram um ovo, por fragmentos de chefões."""
        c = con()
        res = pet_call(petlegacy.fuse, c, me(), body.a, body.b, body.name)
        return pet_mod.view(c, me(), viewer().user) | {"result": res}

    @app.patch("/api/pet")
    def pet_rename(body: PetPatch):
        c = con()
        pet_call(pet_mod.rename, c, me(), body.name)
        return pet_mod.view(c, me(), viewer().user)

    @app.post("/api/pet/act")
    def pet_act(body: PetAct):
        """Um cuidado (comer, carinho, bronca, brincar, descansar, acordar), uma ida a um lugar ou uma compra na loja.
        Devolve a tela de novo, com o que aconteceu em `result`."""
        c = con()
        result = pet_call(pet_mod.act, c, me(), body.action, body.arg)
        return pet_mod.view(c, me(), viewer().user) | {"result": result}

    @app.post("/api/pet/train")
    def pet_train(body: PetTrain):
        """Manda treinar. Se ele obedece, `result.game` traz o mini jogo, que a página joga e termina em
        `/api/pet/train/finish`; se teima, acabou."""
        c = con()
        result = pet_call(pet_mod.train, c, me(), body.stat, body.solo)
        return pet_mod.view(c, me(), viewer().user) | {"result": result}

    @app.post("/api/pet/spar")
    def pet_spar(body: PetSpar):
        """Validar o ataque ou a defesa com o treinador do campo: a rodada é simulada na hora (não gasta nem rende nada)
        e volta em `result`, com a reprise e a medida de segundo em segundo."""
        c = con()
        result = pet_call(pet_mod.spar, c, me(), body.mode)
        return pet_mod.view(c, me(), viewer().user) | {"result": result}

    @app.post("/api/pet/train/finish")
    def pet_train_finish(body: PetTrainEnd):
        """O fim do mini jogo: a nota decide o quanto a força sobe e o que a rede dele aprende."""
        c = con()
        result = pet_call(pet_mod.train_finish, c, me(), body.token, body.score)
        return pet_mod.view(c, me(), viewer().user) | {"result": result}

    @app.post("/api/pet/retire")
    def pet_retire():
        """A despedida do ativo: ele vai para o salão e deixa os cristais, a linhagem e a herança para o próximo."""
        c = con()
        pet_call(pet_mod.retire, c, me())
        return pet_mod.view(c, me(), viewer().user)

    @app.get("/api/pet/defense")
    def pet_defense(reprise: str | None = Query(None, max_length=40, pattern=r"^chefao:-?\d+$")):
        """A defesa de onde o bichinho de quem entrou está: o nível, o time, o que rendeu e a rodada de agora. Com `reprise`
        (a luta do chamado, `chefao:<slot>`), a luta dele do começo se ele caiu antes de a página pedir."""
        return pet_call(pet_defense_mod.view, con(), viewer().user, time.time(), reprise)

    @app.get("/api/pet/changelog", response_model=list[PetChangelogEntry])
    def pet_changelog():
        """As notas de publicação de Mais → Changelog, da mais recente à mais antiga."""
        return json.loads((WEB / "bichinho-changelog.json").read_text(encoding="utf-8"))

    @app.get("/api/pet-chat", response_model=PetChatHistory, response_model_exclude_none=True)
    def pet_chat(after: int | None = Query(None, ge=0, lt=2**63), limit: int | None = Query(None, ge=1, le=petchat.HISTORY),
                 sprite: bool | None = None):
        """O histórico recente do chat geral, lido com a sessão ou o token. O token lê pouco e sem os retratos."""
        v = viewer()
        token = v.scope is not None
        with contextlib.closing(con()) as c:
            admin = not token and auth.is_admin(c, settings, v.user)
            return petchat.recent(c, v.user.id, admin, after=after,
                                  limit=limit or (petchat.TOKEN_HISTORY if token else petchat.HISTORY),
                                  sprites=not token if sprite is None else sprite)

    @app.get("/api/pet-chat/mentions", response_model=PetChatSuggestions, response_model_exclude_none=True)
    def pet_chat_mentions(q: str = ""):
        """Sugere bichinhos, lugares, chefões ou peças da conta pelo prefixo da menção."""
        if not q or q[0] not in "@#!%" or len(q) > 60:
            return {"mentions": []}
        with contextlib.closing(con()) as c:
            return {"mentions": petchat.suggest(c, q, me())}

    @app.get("/api/pet-chat/{message_id}/items/{item_id}", response_model=PetChatItem, response_model_exclude_none=True)
    def pet_chat_item(message_id: int, item_id: int):
        """A ficha atual de uma peça que ainda está disponível na mensagem que a compartilhou."""
        try:
            with contextlib.closing(con()) as c:
                return petchat.shared_item(c, message_id, item_id)
        except LookupError as e:
            raise HTTPException(404, str(e)) from e

    @app.post("/api/pet-chat", status_code=201, response_model=PetChatSent)
    def pet_chat_send(body: PetChatBody):
        """Publica uma mensagem no chat geral em nome de quem entrou."""
        try:
            with contextlib.closing(con()) as c:
                message_id = petchat.send(c, me(), body.text)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        except PermissionError as e:
            raise HTTPException(429, str(e)) from e
        return {"sent": True, "id": message_id}

    @app.delete("/api/pet-chat/{message_id}")
    def pet_chat_remove(message_id: int) -> dict[str, bool]:
        """Apaga a mensagem de quem escreveu ou pela moderação."""
        v = viewer()
        try:
            with contextlib.closing(con()) as c:
                admin = v.scope is None and auth.is_admin(c, settings, v.user)
                petchat.remove(c, message_id, v.user.id, admin)
        except LookupError as e:
            raise HTTPException(404, str(e)) from e
        except PermissionError as e:
            raise HTTPException(403, str(e)) from e
        return {"deleted": True}

    @app.get("/api/pet/ao-vivo")
    async def pet_live_stream(request: Request, lugar: str | None = None):
        """A luta ao vivo do lugar onde o bichinho de quem entrou está, por SSE (`text/event-stream`): um evento `luta` a cada
        mudança (uma ação ao vivo, uma rodada que fechou, a mudança de lugar), com a versão, e a página busca a defesa de
        novo (`GET /api/pet/defense`). Um evento `cena` quando outro bichinho do lugar cuidou, treinou, vestiu ou aprendeu
        um talento: a página busca o bichinho de novo (`GET /api/pet`) e toca a animação dele (`scene.others[].shown`). Com `lugar=arena`, a Arena (o ciclo de agora, onde pode lutar um morador): a página
        busca o ciclo de novo (`GET /api/pet/battles/{id}`). Fecha sozinho depois de `LIVE_STREAM` segundos (o navegador volta
        sozinho) e manda um comentário a cada `LIVE_BEAT`: o Cloudflare corta a conexão parada em 100 s."""
        uid = me()

        def where() -> str | None:
            if lugar == pet_mod.ARENA:
                return lugar
            with contextlib.closing(con()) as c:
                with c:
                    petrupture_live.advance(c, time.time())
                petrupture.drive(c, time.time())
                r = pet_mod.active(c, uid)
                return r["place"] if r else None

        def settle(place: str) -> None:
            c = con()
            try:
                pet_live_mod.settle(c, place, time.time())
            finally:
                c.close()

        async def events():
            start = beat = looked = time.monotonic()
            place, last, seen, rupture = await run_in_threadpool(where), None, None, None
            yield "retry: 3000\n\n"
            while time.monotonic() - start < LIVE_STREAM:
                if await request.is_disconnected():
                    return
                now_m = time.monotonic()
                if now_m - looked > LIVE_PLACE:  # ele pode ter mudado de lugar
                    place, looked = await run_in_threadpool(where), now_m
                if pet_live_mod.due(place, time.time()):  # o chefão caiu agora: a rodada fecha na queda, e a versão sobe
                    await run_in_threadpool(settle, place)
                ver = (place, pet_live_mod.version(place) if place else 0)
                scene = (place, pet_mod.scene_version(place))  # alguém do lugar cuidou, treinou ou vestiu: a cena mostra a animação
                if ver != last:
                    last, beat = ver, now_m
                    yield f"event: luta\ndata: {json.dumps({'place': place, 'ver': ver[1]})}\n\n"
                rupture_ver = pet_live_mod.version(petrupture.KIND)
                if rupture != rupture_ver and lugar != pet_mod.ARENA:
                    rupture, beat = rupture_ver, now_m
                    yield f"event: ruptura\ndata: {rupture}\n\n"
                if scene != seen and lugar != pet_mod.ARENA:
                    seen, beat = scene, now_m
                    yield f"event: cena\ndata: {json.dumps({'place': place, 'ver': scene[1]})}\n\n"
                elif now_m - beat > LIVE_BEAT:
                    beat = now_m
                    yield ": ping\n\n"
                await asyncio.sleep(LIVE_TICK)

        return StreamingResponse(events(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})

    @app.post("/api/pet/defense/post")
    def pet_defense_post(body: PetPost):
        """Arruma o time na defesa de onde o bichinho de quem entrou está: leva `pet` (sem ele, o próprio) para o posto
        `slot`, e quem estava lá troca de lugar com ele. Só nos lugares com posto (o caminho e o Forte). Devolve a defesa
        de novo, com o time arrumado, e o que mudou em `result`."""
        c, now = con(), time.time()
        result = pet_call(pet_defense_mod.set_post, c, me(), body.pet, body.slot, now)
        return pet_call(pet_defense_mod.view, c, viewer().user, now) | {"result": result}

    @app.post("/api/pet/defense/intent")
    def pet_defense_intent(body: PetIntentComplete):
        """Conclui a interação que a defesa sorteou para este intervalo da Praça."""
        return {"result": pet_call(pet_intent_mod.complete, con(), viewer().user, body.round, time.time())}

    @app.post("/api/pet/defense/claim")
    def pet_defense_claim(body: PetMilestone):
        """Resgata a peça lendária de um nível vencido na defesa da conta."""
        return pet_call(pet_defense_mod.claim_milestone, con(), me(), body.place, body.level, time.time())

    @app.post("/api/pet/chests/open")
    def pet_chest_open(body: PetChest):
        """Abre os baús do lugar (o caixote da defesa e as arcas dos chefões): devolve o que cada um tinha. O prêmio já
        estava no bolso; abrir só mostra e tira o baú do chão."""
        return {"chests": pet_chest_mod.open_place(con(), me(), body.place, time.time(), body.chest_id)}

    @app.get("/api/pet/lair")
    def pet_lair():
        """O covil dos chefões: a mecânica da semana e, de cada chefão, o grau aberto, os vencidos, os chamados, o chefão no campo e a relíquia."""
        c = con()
        found = pet_mod._living(c, me(), time.time())
        return pet_call(pet_lair_mod.view, c, me(), found[1]["place"] if found else "", time.time())

    @app.get("/api/pet/eventos")
    def pet_events_agenda():
        """A agenda dos eventos, a mesma para todo mundo (com a sessão ou o token): o que está acontecendo agora (o chefão de
        evento, a Trombeta, a Reunião dos Filhos, a Noite da Arena e os chefões chamados no covil, com a vida e quem chamou) e o
        que vem nos próximos sete dias, com o lugar de cada um. As sessões do painel do administrador vêm com `experimental` e a
        potência."""
        c, now, who = con(), time.time(), viewer().user
        with c:
            petrupture_live.advance(c, now)
        petrupture.drive(c, now)
        petrupture.settle_ready(c, now, who.id)
        return pet_agenda_mod.view(c, now, who)

    @app.post("/api/pet/ruptura/segurar")
    def pet_rupture_hold(body: PetRuptureHold):
        """Vota para adiar em 100 s a última leva da frente."""
        c, now, uid = con(), time.time(), me()
        with c:
            message = pet_call(petrupture_live.hold, c, uid, body.place, now)
        return {"message": message, "rupture": petrupture.view(c, uid, now)}

    @app.post("/api/pet/ruptura/escalar")
    def pet_rupture_lineup(body: PetRuptureLineup):
        """Salva a ordem das frentes para o ativo da conta (a lista vazia tira a escalação)."""
        c, now, uid = con(), time.time(), me()
        with c:
            petrupture_live.advance(c, now)
            message = pet_call(petrupture.lineup, c, uid, body.order, now)
        return {"message": message, "rupture": petrupture.view(c, uid, now)}

    @app.post("/api/pet/lair")
    def pet_lair_fight(body: PetLair):
        """Chama o chefão do lugar onde o seu está, no grau escolhido: ele chega no campo e fica uma hora; devolve a tela de novo."""
        c = con()
        result = pet_call(pet_lair_mod.summon, c, viewer().user, body.place, body.tier, time.time(), body.use_cake)
        return pet_mod.view(c, me(), viewer().user) | {"result": result}

    @app.post("/api/pet/reuniao/foco")
    def pet_reunion_focus(body: PetFocus):
        """Escolhe em quem os bichinhos da conta batem na Reunião dos Filhos (a de agora ou a próxima); devolve a tela de novo."""
        c = con()
        pet_mod.view(c, me(), viewer().user)  # a luta anda até agora antes da troca: o alvo novo vale só daqui em diante
        pet_call(pet_reunion_mod.set_focus, c, me(), body.focus, time.time())
        return pet_mod.view(c, me(), viewer().user)

    @app.post("/api/pet/reuniao/escalar")
    def pet_reunion_lineup(body: PetReunionLineup):
        """Escala o ativo na Reunião dos Filhos anunciada ou na de agora (`on: true`), ou tira a escalação (`on: false`): na hora
        do começo, ele vai sozinho para o lugar dela. Devolve a tela de novo, com o `result`."""
        c = con()
        text = pet_call(pet_reunion_mod.lineup, c, me(), body.on, time.time())
        return pet_mod.view(c, me(), viewer().user) | {"result": {"text": text, "pose": "happy"}}

    @app.post("/api/pet/reuniao/comando")
    def pet_reunion_command(body: PetFocus):
        c = con()
        result = pet_call(pet_live_mod.set_command, c, me(), body.focus, time.time())
        return pet_mod.view(c, me(), viewer().user) | {"result": result}

    @app.post("/api/pet/reuniao/oferenda")
    def pet_reunion_offering():
        """Oferece as doze relíquias de chefão com todas as estrelas à Reunião dos Filhos de agora (ou à próxima, com o selo
        no mapa): só com a oferenda a Rainha das Doze desce depois dos três. Uma por Reunião (a primeira vale); as relíquias
        só vão se ela cair. Devolve a tela de novo, com o `result`."""
        c = con()
        result = pet_call(pet_reunion_mod.offer, c, viewer().user, time.time())
        return pet_mod.view(c, me(), viewer().user) | {"result": result}

    @app.get("/api/pet/gear")
    def pet_gear():
        """O baú de equipamentos de quem entrou (vestir, forjar e desmontar vão pelo `/api/pet/act`)."""
        return pet_call(pet_mod.chest, con(), me())

    @app.get("/api/pet/talentos/valor")
    def pet_talent_values():
        """O valor de verdade de cada talento do bichinho ativo de quem entrou: os números da Ficha sem os graus dele e com eles
        (`now`) e com o próximo grau (`next`), depois das faixas e da potência da arena. O texto do talento diz o que ele promete;
        isto diz o que muda na luta. Só leitura."""
        return pet_call(pet_mod.talent_values, con(), me())

    @app.get("/api/pet/comportamento")
    def pet_behavior(pet: int | None = None):
        """O comportamento do bichinho ativo de quem entrou (ou, com `pet`, de outro da conta): o que pesa nas decisões em cada
        lugar, a sonda da rede (o gêmeo neutro, a natureza e o agora), as decisões de luta e o ensino dos últimos dias. Só
        leitura."""
        return pet_call(pet_mod.behavior, con(), me(), pet)

    @app.post("/api/pet/momento")
    def pet_moment(body: PetMoment):
        """Responde ao Momento Formador aberto: vale uma vez e não tem volta. A resposta move os eixos de Quem ele é e deixa
        uma Marca. Sem resposta em três dias, ele decide sozinho. Devolve a tela de novo, com o que ficou em `result`."""
        c = con()
        result = pet_call(pet_mod.moment, c, me(), body.choice, body.pet)
        return pet_mod.view(c, me(), viewer().user) | {"result": result}

    @app.post("/api/pet/ensinar")
    def pet_teach(body: PetTeach):
        """O ensino pela reprise: o elogio ou a bronca numa jogada de uma luta das últimas 48 horas (até 3 por dia, uma vez
        por jogada, e cada vez menos na mesma situação). Entra no rascunho do dia e firma quando ele dorme. Devolve a tela
        de novo, com o que ficou em `result`."""
        c = con()
        result = pet_call(pet_mod.teach, c, me(), body.fight, body.move, body.verdict, body.pet)
        return pet_mod.view(c, me(), viewer().user) | {"result": result}

    @app.post("/api/pet/juramento")
    def pet_oath(body: PetOath):
        """O Juramento do adulto: uma vez e sem volta. Muda o que ele valoriza e, com isso, o jeito dele na luta e fora dela.
        Devolve a tela de novo, com o que ficou em `result`."""
        c = con()
        result = pet_call(pet_mod.oath, c, me(), body.oath, body.pet)
        return pet_mod.view(c, me(), viewer().user) | {"result": result}

    @app.get("/api/pet/looks")
    def pet_looks():
        """A vitrine do visual do bichinho de quem entrou (comprar, usar e tirar vão pelo `/api/pet/act`, com `estilo`)."""
        return pet_call(pet_mod.wardrobe, con(), me())

    @app.get("/api/pet/chamado")
    def pet_call_preview(pets: str | None = None, defense: bool = False, ranch: bool = False):
        """A prévia do chamado de amigos no chefão do evento (só leitura, de quem entrou): quem viria, o que cada um larga, quanto
        ajuda e se o time derruba o chefão. `pets` são os amigos marcados, separados por vírgula (sem ele, os melhores). Com
        `ranch`, a do Berrante do rancho: os moradores da conta no lugar dos amigos."""
        try:
            picks = [int(x) for x in pets.split(",") if x.strip()] if pets is not None else None
        except ValueError:
            raise HTTPException(400, "Os amigos marcados vêm pelo número do bichinho.") from None
        fn = petcall_mod.reinforce_preview if defense else petcall_mod.ranch_preview if ranch else petcall_mod.preview
        return pet_call(fn, con(), me(), None, picks)

    @app.post("/api/pet/chamado")
    def pet_call_go(body: PetCall):
        """Toca o Berrante: chama os amigos marcados, tudo ou nada. Se o que a pessoa viu mudou, responde 409 com a prévia nova e
        não gasta nada."""
        c = con()
        try:
            if body.defense:
                result = pet_call(petcall_mod.reinforce, c, me(), body.pets, body.ver)
            elif body.ranch:
                result = pet_call(petcall_mod.ranch_call, c, me(), body.pets, body.ver, body.understood)
            else:
                result = pet_call(petcall_mod.call, c, me(), body.pets, body.ver, body.understood)
        except petcall_mod.Stale as e:
            raise HTTPException(409, {"message": str(e), "preview": e.preview}) from e
        push_job.wake()  # o aviso dos amigos chamados vai para o celular deles
        return pet_mod.view(c, me(), viewer().user) | {"result": result}

    @app.get("/api/pet/feira")
    def pet_market():
        """A feira de quem entrou: as barracas, o que cada uma vende e o estoque do dia do ferreiro (comprar vai pelo
        `/api/pet/act`, com `comprar`, `estilo` ou `ferreiro`, e só com o bichinho lá)."""
        return pet_call(pet_mod.market, con(), me())

    def who_writes() -> auth.User:
        """A caixa de sugestões é para quem tem conta: quem só olha não manda nem vota."""
        who = viewer().user
        if not who.id:
            raise HTTPException(401, "Entre com a sua conta do Google para mandar sugestões.")
        return who

    @app.get("/api/ideas")
    def ideas_list(order: str = "votos"):
        """A caixa de sugestões do rancho: as ideias de todas as contas, com o voto de quem entrou. O token do escopo
        `bichinho` lê a caixa para não repetir uma ideia que já está lá."""
        c, who = con(), who_writes()
        return ideas_mod.view(c, who, auth.is_admin(c, settings, who), order)

    @app.post("/api/ideas", status_code=201)
    def ideas_send(body: IdeaBody):
        """Manda uma sugestão para a caixa (10 a 400 caracteres, até 5 por dia por conta); devolve a caixa de novo.
        Também é a porta dos agentes de IA, pelo token do escopo `bichinho`."""
        c, who = con(), who_writes()
        pet_call(ideas_mod.create, c, who, body.text)
        return ideas_mod.view(c, who, auth.is_admin(c, settings, who))

    @app.post("/api/ideas/{idea_id}/vote")
    def ideas_vote(idea_id: int, body: IdeaVote):
        c, who = con(), who_writes()
        pet_call(ideas_mod.vote, c, who, idea_id, body.up)
        return ideas_mod.view(c, who, auth.is_admin(c, settings, who))

    @app.patch("/api/ideas/{idea_id}")
    def ideas_decide(idea_id: int, body: IdeaDecision):
        """A decisão da equipe (status e resposta): só o administrador. Quem mandou recebe um aviso."""
        c, who = con(), who_writes()
        require_admin("decide as sugestões")
        pet_call(ideas_mod.decide, c, who, idea_id, body.status, body.reply)
        return ideas_mod.view(c, who, True)

    @app.delete("/api/ideas/{idea_id}")
    def ideas_delete(idea_id: int):
        c, who = con(), who_writes()
        pet_call(ideas_mod.delete, c, who, idea_id, auth.is_admin(c, settings, who))
        return ideas_mod.view(c, who, auth.is_admin(c, settings, who))

    @app.get("/api/pet/ranch")
    def pet_ranch():
        """Os bichinhos das contas que quem entrou pode ver."""
        c, who = con(), viewer().user
        return {"pets": pet_mod.ranch(c, who), "league": pet_league_mod.view(c, who, time.time()) if who.id else None}

    @app.post("/api/pet/{pet_id}/cheer")
    def pet_cheer(pet_id: int):
        pet_call(pet_mod.cheer, con(), viewer().user, pet_id)
        push_job.wake()
        return {"ok": True}

    @app.post("/api/pet/{pet_id}/battle", status_code=201)
    def pet_battle(pet_id: int):
        """Desafia o bichinho de outra conta: a luta é simulada na hora e fica guardada para a reprise."""
        c = con()
        battle_id = pet_call(pet_mod.battle, c, viewer().user, pet_id)
        push_job.wake()
        return pet_mod.battle_json(c, battle_id, viewer().user)

    @app.get("/api/pet/arena/noite")
    def pet_arena_night():
        """O resultado da última Noite da Arena que acabou: o painel de cada conta (o dano dado, o levado, o curado, os
        poderes, os combos, as quedas) e os rankings de quem causou mais dano, quem levou mais e quem curou mais."""
        return pet_call(pet_noite_mod.report, con(), me(), time.time())

    @app.get("/api/pet/battles/{battle_id}")
    def pet_battle_view(battle_id: int):
        return pet_call(pet_mod.battle_json, con(), battle_id, viewer().user)

    @app.post("/api/pet/{pet_id}/play")
    def pet_play(pet_id: int):
        """Brincar junto com o bichinho de outra conta (no mesmo lugar, uma vez por dia em cada par)."""
        c = con()
        result = pet_call(pet_mod.play_with, c, viewer().user, pet_id)
        push_job.wake()
        return pet_call(pet_mod.glance, c, viewer().user, pet_id) | {"result": result}

    @app.post("/api/pet/{pet_id}/gift")
    def pet_gift(pet_id: int, body: PetGift):
        """Dar uma comida da sua sacola para o bichinho de outra conta (um presente por dia em cada um)."""
        c = con()
        result = pet_call(pet_mod.gift, c, viewer().user, pet_id, body.item)
        push_job.wake()
        return pet_call(pet_mod.glance, c, viewer().user, pet_id) | {"result": result}

    @app.get("/api/pet/{pet_id}")
    def pet_glance(pet_id: int):
        """O bichinho de outra conta, tocado na cena: o que dá para ver dele e o que o seu pode fazer com ele."""
        return pet_call(pet_mod.glance, con(), viewer().user, pet_id)

    @app.get("/api/feed")
    def feed_list(scope: str = "seguindo", offset: int = 0):
        """O feed de quem entrou: você e quem você segue (`seguindo`) ou todas as contas que você pode ver (`todos`)."""
        return feed.feed(settings, con(), viewer().user, scope, max(0, offset))

    @app.get("/api/activity")
    def activity(offset: int = 0):
        """Os cards de uma conta só (o perfil dela, no Início de quem visita): o porteiro já conferiu que dá para ver."""
        return feed.feed(settings, con(), viewer().user, offset=max(0, offset), author=owner())

    @app.post("/api/events/{event_id}/reaction")
    def event_react(event_id: int, body: ReactionBody):
        """A reação de um toque (🔥). Só em card de quem você pode ver; a primeira avisa o dono no sino."""
        c, user = con(), viewer().user
        out = feed.react(c, visible_event(c, event_id), user, body.on)
        push_job.wake()
        return out

    def visible_event(c, event_id: int):
        """O card, se quem usa pode ver as contas dele (na troca, as duas); senão 404."""
        ev = feed.event_owner(c, event_id)
        if ev is None or not all(auth.can_view(c, viewer().user, uid) for uid in feed.owners(ev)):
            raise HTTPException(404, "Esse card não existe mais.")
        return ev

    @app.get("/api/events/{event_id}/comments")
    def event_comments(event_id: int):
        c = con()
        return feed.comments(c, visible_event(c, event_id), viewer().user, auth.is_admin(c, settings, viewer().user))

    @app.post("/api/events/{event_id}/comments", status_code=201)
    def event_comment_add(event_id: int, body: CommentBody):
        """Um comentário no card: aparece para quem vê o card e avisa o dono (na troca, as duas pessoas)."""
        c = con()
        ev = visible_event(c, event_id)
        try:
            feed.add_comment(c, ev, viewer().user, body.text)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        except PermissionError as e:
            raise HTTPException(429, str(e)) from e
        push_job.wake()
        return feed.comments(c, ev, viewer().user, auth.is_admin(c, settings, viewer().user))

    @app.delete("/api/comments/{comment_id}")
    def comment_remove(comment_id: int):
        """Apaga o comentário: quem escreveu, o dono do card ou o administrador."""
        c, user = con(), viewer().user
        admin = auth.is_admin(c, settings, user)
        try:
            event_id = feed.delete_comment(c, comment_id, user, admin)
        except LookupError as e:
            raise HTTPException(404, str(e)) from e
        except PermissionError as e:
            raise HTTPException(403, str(e)) from e
        return feed.comments(c, feed.event_owner(c, event_id), user, admin)

    @app.get("/api/people/recent")
    def people_recent():
        """Quem acessou nos últimos 30 dias (o "Encontrar pessoas"): só perfis que você pode ver, sem a hora do acesso."""
        return follows.recent(con(), viewer().user)

    @app.get("/api/follows")
    def follows_list():
        """Quem segue você, quem você segue, os pedidos esperando o seu aceite e os seus pedidos."""
        return follows.of(con(), me())

    @app.post("/api/follow/{handle}")
    def follow_add(handle: str):
        """Segue (perfil público) ou pede para seguir (privado): a pessoa recebe um aviso."""
        try:
            state = follows.follow(con(), viewer().user, handle_user(handle))
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        push_job.wake()
        return {"follow": state}

    @app.delete("/api/follow/{handle}")
    def follow_remove(handle: str):
        follows.unfollow(con(), me(), handle_user(handle).id)
        return {"follow": None}

    @app.post("/api/followers/{user_id}/accept")
    def follower_accept(user_id: int):
        try:
            follows.accept(con(), viewer().user, user_id)
        except LookupError as e:
            raise HTTPException(404, str(e)) from e
        push_job.wake()
        return follows.of(con(), me())

    @app.delete("/api/followers/{user_id}")
    def follower_remove(user_id: int):
        """Recusa o pedido ou tira o seguidor (num perfil privado, ele deixa de ver)."""
        follows.remove(con(), me(), user_id)
        return follows.of(con(), me())

    @app.get("/api/people/suggested")
    def people_suggested():
        """Quem seguir: perfis públicos que você ainda não segue."""
        return follows.suggestions(con(), viewer().user)

    @app.get("/api/rankings")
    def rankings_list(game: str = "lorcana", scope: str = "seguindo", board: str | None = None):
        if game not in games.GAMES:
            raise HTTPException(400, "Jogo desconhecido.")
        return rankings.boards(settings, con(), viewer().user, game, scope, board)

    @app.post("/api/trades", status_code=201)
    def trade_open(body: TradeOpenBody):
        """Abre uma negociação sem cartas com o @ (ou devolve a que já está aberta entre os dois)."""
        try:
            trade_id, created = trades.open_with(con(), me(), body.handle)
        except LookupError as e:
            raise trade_error(e) from e
        push_job.wake()  # o aviso da outra pessoa vai para o celular dela
        return {"trade": trade_id, "created": created}

    @app.get("/api/trades/{trade_id}")
    def trade_detail(trade_id: int):
        c = con()
        try:
            return trade_json(c, trades.get(c, me(), trade_id), detail=True)
        except LookupError as e:
            raise trade_error(e) from e

    @app.post("/api/trades/items", status_code=201)
    def trade_add(body: TradeItemBody):
        c = con()
        try:
            trade_id, item_id = trades.add_item(c, me(), body.owner, body.card, body.foil, body.lang, body.partner,
                                                body.share, body.sealed, body.copy_id)
        except (LookupError, PermissionError, ValueError, trades.Conflict, trades.ShareNeeded) as e:
            raise trade_error(e) from e
        push_job.wake()  # o aviso da outra pessoa vai para o celular dela
        return {"trade": trade_id, "item": item_id}

    @app.delete("/api/trades/{trade_id}/items/{item_id}")
    def trade_remove(trade_id: int, item_id: int):
        try:
            trades.remove_item(con(), me(), trade_id, item_id)
        except (LookupError, PermissionError, trades.Conflict) as e:
            raise trade_error(e) from e
        push_job.wake()  # o aviso da outra pessoa vai para o celular dela
        return {"ok": True}

    @app.patch("/api/trades/{trade_id}/items/{item_id}")
    def trade_refuse_item(trade_id: int, item_id: int, body: TradeItemPatch):
        try:
            trades.set_refused(con(), me(), trade_id, item_id, body.refused)
        except (LookupError, PermissionError, trades.Conflict) as e:
            raise trade_error(e) from e
        push_job.wake()  # o aviso da outra pessoa vai para o celular dela
        return {"ok": True}

    @app.post("/api/trades/{trade_id}/agree")
    def trade_agree(trade_id: int, body: AgreeBody):
        try:
            done = trades.agree(con(), me(), trade_id, body.version, settings)
        except (LookupError, ValueError, trades.Conflict) as e:
            raise trade_error(e) from e
        push_job.wake()  # o aviso da outra pessoa vai para o celular dela
        return {"done": done}

    @app.post("/api/trades/{trade_id}/refuse")
    def trade_refuse(trade_id: int):
        try:
            trades.refuse(con(), me(), trade_id)
        except (LookupError, trades.Conflict) as e:
            raise trade_error(e) from e
        push_job.wake()  # o aviso da outra pessoa vai para o celular dela
        return {"ok": True}

    # --- listas de cartas: coleções a completar e decks (lists.py) ---

    def lists_error(e: Exception) -> HTTPException:
        return HTTPException({LookupError: 404, PermissionError: 403}.get(type(e), 400), str(e))

    def lists_json(c, rows: list, owner_id: int) -> dict:
        lplan = lists_mod.plan(c, owner_id, lists_mod.of(c, owner_id))  # a reserva vale com todas as listas do dono
        out = []
        for lst in rows:
            ids = list(dict.fromkeys([*lists_mod.members(c, lst), *lists_mod.members(c, lst, True)]))
            prices = {r["id"]: r for r in c.execute(f"SELECT * FROM cards WHERE id IN ({','.join('?' * len(ids))})", ids)} if ids else {}
            out.append((lists_mod.summary(c, lst, lplan.have.get(lst["id"], {}), prices, lplan.have_side.get(lst["id"], {}),
                                          lplan.busy.get(lst["id"], {}), lplan.busy_side.get(lst["id"], {})), prices))
        cards = {cid: card_json(r) for _, prices in out for cid, r in prices.items()}
        return {"lists": [x for x, _ in out], "cards": cards}

    @app.get("/api/my-lists")
    def my_lists(game: str | None = None):
        """As suas listas, mesmo vendo a coleção de outra pessoa: o filtro "Lista" da coleção usa as suas."""
        c = con()
        return lists_json(c, lists_mod.of(c, me(), game), me())

    @app.get("/api/lists")
    def lists_list(game: str | None = None):
        """As listas do dono da página (têm a visibilidade da conta), com o que tem e o que falta."""
        c, v = con(), viewer()
        rows = lists_mod.of(c, owner(), game)
        out = lists_json(c, rows, owner())
        if not v.readonly:
            out["limit"] = plans.list_limit(c, settings, v.user)
            out["count"] = len(lists_mod.of(c, me()))
        return out

    @app.post("/api/lists", status_code=201)
    def lists_create(body: ListBody):
        c = con()
        try:
            list_id = lists_mod.create(c, me(), body.game, body.name, body.kind, body.foil_only,
                                       plans.list_limit(c, settings, viewer().user), body.exclusive, body.tradable)
            added, unknown, ignored = lists_mod.import_text(c, me(), list_id, body.text) if body.text else (0, [], [])
        except (LookupError, PermissionError, ValueError) as e:
            raise lists_error(e) from e
        return {"id": list_id, "added": added, "unknown": unknown, "ignored": ignored}

    @app.patch("/api/lists/{list_id}")
    def lists_edit(list_id: int, body: ListPatch):
        try:
            lists_mod.update(con(), me(), list_id, body.name, body.foil_only, body.exclusive, body.tradable, body.format, body.featured)
        except (LookupError, ValueError) as e:
            raise lists_error(e) from e
        return {"ok": True}

    @app.post("/api/lists/{list_id}/copy", status_code=201)
    def lists_copy(list_id: int):
        """Copia para as suas listas uma lista que você vê (a de outra pessoa, no perfil dela)."""
        c, user = con(), viewer().user
        src = c.execute("SELECT * FROM lists WHERE id = ?", (list_id,)).fetchone()
        if src is None or not auth.can_see(c, settings, user, src["user_id"]):
            raise HTTPException(404, "Lista não encontrada.")
        try:
            return {"id": lists_mod.copy(c, me(), src, plans.list_limit(c, settings, user))}
        except (PermissionError, ValueError) as e:
            raise lists_error(e) from e

    @app.post("/api/lists/{list_id}/deck-run", status_code=201)
    async def lists_deck_run(list_id: int, request: Request, currency: str | None = None, output: str = "image",
                             background: str | None = None, style: str | None = None, template: str | None = None,
                             format: str | None = None, sleeve: str | None = None):
        """Cria a pipeline "deck" (o Exportar da lista): a imagem (`output=image`: a grade com as quantidades e o valor
        total) ou o vídeo (`output=video`: a pilha tirada carta a carta) de um deck ou de uma coleção, com o fundo
        `background`. Com `background=foto`, o corpo é a imagem de fundo. O estilo (as cores) e a moeda são os da última
        pipeline; o limite do dia vale como nas outras."""
        photo = None
        if background == "foto":  # a imagem confere antes de a pipeline nascer
            data = await request.body()
            try:
                photo = deckart.read_photo(data)
            except ValueError as e:
                raise HTTPException(413 if len(data) > deckart.PHOTO_MAX_BYTES else 400, str(e)) from e
        c, user = con(), viewer().user
        prefs = auth.prefs(c, me())
        currency = (currency or prefs.get("currency") or settings.currency).upper()
        if currency not in ("BRL", "USD"):
            raise HTTPException(400, "Moeda deve ser BRL ou USD.")
        hold = not plans.allows(c, settings, user, "deck")
        brand = bool(prefs.get("brand", True)) or not plans.brand_removable(c, settings, user)
        if format is None:  # sem escolher (o menu Exportar da lista): a proporção da última imagem
            format = prefs.get("deck_format")
        try:
            run_id = pipeline.create_deck_run(settings, me(), list_id, currency=currency, colors=prefs.get("colors") or None,
                                              brand=brand, hold=hold, output=output, background=background,
                                              style=style, template=template, format=format, sleeve=sleeve,
                                              carousel=prefs.get("carousel") if output == "carousel" else None)
        except LookupError as e:
            raise HTTPException(404, "Lista não encontrada.") from e
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        if output == "image" and (format or "feed") != prefs.get("deck_format", "feed"):  # a próxima imagem já vem nesta proporção
            auth.save_prefs(c, me(), {"deck_format": format or "feed"})
        if photo is not None:
            deckart.write_photo(settings.root / c.execute("SELECT dir FROM runs WHERE id = ?", (run_id,)).fetchone()[0], photo)
        if hold:
            return {"id": run_id, "held": True, "message": plans.blocked("deck", plans.limits(c, settings, user)["deck"])
                    + " A pipeline ficou aguardando: coloque para rodar quando o limite liberar."}
        runner.wake()
        return {"id": run_id, "held": False}

    @app.delete("/api/lists/{list_id}")
    def lists_delete(list_id: int):
        try:
            lists_mod.delete(con(), me(), list_id)
        except LookupError as e:
            raise lists_error(e) from e
        return {"ok": True}

    @app.put("/api/lists/{list_id}/cards/{card_id}")
    def lists_card(list_id: int, card_id: str, body: ListCardBody):
        try:
            qty = lists_mod.set_card(con(), me(), list_id, card_id, body.qty, body.side)
        except (LookupError, ValueError) as e:
            raise lists_error(e) from e
        return {"qty": qty}

    @app.get("/api/lists/{list_id}/browse")
    def lists_browse(list_id: int, q: str = "", sets: str = "", rarities: str = "", inks: str = "", text: str = "",
                     show: str = "all", have: str = "all", sort: str = "value", qty: int = Query(1, ge=1, le=99),
                     side: bool = False, both: bool = False, offset: int = Query(0, ge=0), limit: int = Query(240, ge=1, le=480)):
        """A página da lista: o catálogo com os filtros da coleção, e em cada carta se ela está na lista e se o dono
        tem."""
        c, v = con(), viewer()
        lst = c.execute("SELECT * FROM lists WHERE id = ? AND user_id = ?", (list_id, owner())).fetchone()
        if lst is None:
            raise HTTPException(404, "Lista não encontrada.")
        split = lambda x: [p for p in x.split(",") if p]  # noqa: E731
        flt = {"q": q, "sets": split(sets), "rarities": split(rarities), "inks": split(inks)}
        try:
            got = lists_mod.browse(c, lst, flt, text or None, show, have, sort if sort in lists_mod.SORTS else "value",
                                   qty, offset, limit, side, both)
        except ValueError as e:
            raise lists_error(e) from e
        rows = got.pop("rows")
        return {**got, "cards": {cid: card_json(r) for cid, r in rows.items()}}

    @app.post("/api/lists/{list_id}/bulk")
    def lists_bulk(list_id: int, body: ListBulkBody):
        """"Adicionar todas" ou "Remover todas": as cartas que a página mostra com o filtro."""
        try:
            n = lists_mod.bulk(con(), me(), list_id, body.action, body.filter, body.text, body.show, body.have,
                               max(1, min(99, body.qty)), body.side)
        except (LookupError, ValueError) as e:
            raise lists_error(e) from e
        return {"n": n}

    @app.put("/api/lists/order")
    def lists_order(body: ListOrderBody):
        """A ordem das listas: nas exclusivas, a de cima pega as cópias primeiro."""
        try:
            lists_mod.reorder(con(), me(), body.ids)
        except LookupError as e:
            raise lists_error(e) from e
        return {"ok": True}

    @app.post("/api/lists/{list_id}/import")
    def lists_import(list_id: int, body: ListImportBody):
        try:
            added, unknown, ignored = lists_mod.import_text(con(), me(), list_id, body.text)
        except (LookupError, ValueError) as e:
            raise lists_error(e) from e
        return {"added": added, "unknown": unknown, "ignored": ignored}

    @app.get("/api/lists/{list_id}/offers")
    def lists_offers(list_id: int):
        """Quem tem as cartas que faltam: na sua lista, as contas que você vê; na lista de outra pessoa, você."""
        c, v = con(), viewer()
        lst = c.execute("SELECT * FROM lists WHERE id = ? AND user_id = ?", (list_id, owner())).fetchone()
        if lst is None:
            raise HTTPException(404, "Lista não encontrada.")
        people = [v.user.id] if v.readonly else lists_mod.visible_people(c, v.user)
        found = lists_mod.offers(c, lst, [p for p in people if p]) if v.user.id else []
        ids = sorted({x["card"] for o in found for x in o["items"]})
        rows = c.execute(f"SELECT * FROM cards WHERE id IN ({','.join('?' * len(ids))})", ids).fetchall() if ids else []
        return {"people": [{**o, "user": person(c, o["user"])} for o in found],
                "cards": {r["id"]: card_json(r) for r in rows}}

    @app.put("/api/collection/{copy_id}/tradable")
    def collection_tradable(copy_id: int, body: TradableBody):
        """Libera para troca uma cópia que completa uma lista (ou volta a reservar)."""
        try:
            lists_mod.set_tradable(con(), me(), copy_id, body.tradable)
        except LookupError as e:
            raise copy_error(e) from e
        return {"ok": True}

    @app.get("/api/cards")
    def cards_search(q: str = "", game: str = "lorcana", limit: int = Query(40, ge=1, le=100)):
        """O catálogo, para adicionar ou corrigir uma carta da coleção."""
        if game not in games.GAMES:
            raise HTTPException(400, "Jogo desconhecido.")
        return [{"id": r["id"], **card_json(r)} for r in db.search_cards(con(), q, game, limit)]

    @app.get("/api/cards/{card_id}/prices")
    def card_prices(card_id: str, foil: bool = False):
        """O preço de mercado da carta em cada coleta de preços, para o gráfico do detalhe da carta."""
        if db.card(con(), card_id) is None:
            raise HTTPException(404, "Carta não encontrada.")
        return db.price_series(con(), card_id, foil)

    def copy_error(e: Exception) -> HTTPException:
        return HTTPException(404 if isinstance(e, LookupError) else 400, str(e))

    @app.post("/api/collection", status_code=201)
    def collection_add(body: CopyBody):
        c = con()
        try:
            ids = col_mod.add_copies(c, me(), body.card, body.foil, body.lang, body.qty, body.condition)
        except (LookupError, ValueError) as e:
            raise copy_error(e) from e
        db.record_value(c, me())
        return {"ids": ids}

    @app.patch("/api/collection/{copy_id}")
    def collection_edit(copy_id: int, body: CopyPatch):
        c = con()
        lang = None if body.lang is None else "" if body.lang == "en" else body.lang
        try:
            row = col_mod.edit_copy(c, me(), copy_id, body.card, body.foil, lang, body.condition)
        except (LookupError, ValueError) as e:
            raise copy_error(e) from e
        db.record_value(c, me())
        return {"id": row["id"], "card": row["card_id"], "foil": bool(row["foil"]), "lang": row["lang"],
                "condition": row["condition"]}

    @app.post("/api/collection/{copy_id}/media", status_code=201)
    def collection_media_add(copy_id: int, body: MediaBody):
        """Uma foto ou um clipe do exemplar, que chegou em partes (/api/uploads). A foto sai sem o EXIF e o clipe sem
        som nem metadados (media.py)."""
        up = my_upload(body.upload)
        if up["size"] != up["total"]:
            raise HTTPException(400, "O envio ainda não terminou.")
        if up["total"] > media_mod.MAX_UPLOAD:
            raise HTTPException(400, "O arquivo passa de 300 MB: grave um clipe mais curto (até 15 segundos).")
        uploads.pop(body.upload)
        try:
            media_id = media_mod.add(settings, con(), me(), copy_id, up["path"], body.role)
        except LookupError as e:
            raise HTTPException(404, str(e)) from e
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        finally:
            up["path"].unlink(missing_ok=True)
        return media_mod.as_json(con().execute("SELECT * FROM copy_media WHERE id = ?", (media_id,)).fetchone())

    @app.post("/api/collection/{copy_id}/clip", status_code=201)
    def collection_clip(copy_id: int):
        """Tira o clipe do exemplar do vídeo da pipeline dele (o cadastro faz sob demanda; a abertura, no passo clips)."""
        try:
            media_id = clips_mod.for_copy(settings, con(), copy_id, me())
        except LookupError as e:
            raise HTTPException(404, str(e)) from e
        except clips_mod.NoClip as e:
            raise HTTPException(409, f"Não deu para tirar o clipe: {e}.") from e
        return media_mod.as_json(con().execute("SELECT * FROM copy_media WHERE id = ?", (media_id,)).fetchone())

    # --- onde as cartas ficam guardadas (o terceiro tipo da aba Listas, storages.py) ----------------------------------

    def storage_error(e: Exception) -> HTTPException:
        return HTTPException({LookupError: 404, PermissionError: 403}.get(type(e), 400), str(e))

    @app.get("/api/storages")
    def storages_list(game: str | None = None):
        """Os lugares do dono da página (fichários, caixas), com quantos exemplares e o valor de hoje."""
        c = con()
        return {"storages": [storages_mod.as_json(settings, c, st) for st in storages_mod.of(c, owner(), game)]}

    @app.get("/api/my-storages")
    def my_storages(game: str | None = None):
        """Os seus lugares, mesmo vendo a coleção de outra pessoa (o "Guardado em" do seu exemplar)."""
        c = con()
        return {"storages": [storages_mod.as_json(settings, c, st) for st in storages_mod.of(c, me(), game)]}

    @app.get("/api/storages/{storage_id}")
    def storages_one(storage_id: int):
        c = con()
        try:
            return storages_mod.as_json(settings, c, storages_mod.get(c, owner(), storage_id), full=True)
        except LookupError as e:
            raise storage_error(e) from e

    @app.post("/api/storages", status_code=201)
    def storages_create(body: StorageBody):
        c = con()
        try:
            sid = storages_mod.create(c, me(), body.game, body.name, body.container, body.color)
            added = storages_mod.from_run(settings, c, me(), sid, body.run) if body.run else 0
        except (LookupError, ValueError) as e:
            raise storage_error(e) from e
        return {"id": sid, "added": added}

    @app.patch("/api/storages/{storage_id}")
    def storages_edit(storage_id: int, body: StoragePatch):
        try:
            storages_mod.update(con(), me(), storage_id, body.name, body.container, body.color or None, body.color == "")
        except (LookupError, ValueError) as e:
            raise storage_error(e) from e
        return {"ok": True}

    @app.delete("/api/storages/{storage_id}")
    def storages_delete(storage_id: int):
        try:
            storages_mod.delete(settings, con(), me(), storage_id)
        except LookupError as e:
            raise storage_error(e) from e
        return {"ok": True}

    @app.put("/api/storages/{storage_id}/photo")
    def storages_photo(storage_id: int, body: StoragePhoto):
        """A foto do lugar (a capa do fichário, a frente da caixa), que chegou em partes; sem envio, tira a foto."""
        up = my_upload(body.upload) if body.upload else None
        if up is not None:
            if up["size"] != up["total"]:
                raise HTTPException(400, "O envio ainda não terminou.")
            uploads.pop(body.upload)
        try:
            name = storages_mod.set_photo(settings, con(), me(), storage_id, up["path"] if up else None)
        except (LookupError, ValueError) as e:
            raise storage_error(e) from e
        finally:
            if up is not None:
                up["path"].unlink(missing_ok=True)
        return {"photo": f"/guardados/{name}" if name else None}

    @app.post("/api/storages/{storage_id}/copies")
    def storages_put(storage_id: int, body: StoragePut):
        """Guarda no lugar os exemplares, os de uma pipeline do fichário (com a página e o bolso) ou os que completam uma lista."""
        c = con()
        try:
            if body.run:
                n = storages_mod.from_run(settings, c, me(), storage_id, body.run)
            elif body.from_list:
                n = storages_mod.from_list(c, me(), storage_id, body.from_list)
            else:
                n = storages_mod.put(c, me(), storage_id, body.copies)
        except (LookupError, ValueError) as e:
            raise storage_error(e) from e
        return {"added": n}

    @app.put("/api/collection/{copy_id}/storage")
    def collection_storage(copy_id: int, body: CopyStorage):
        """O lugar do exemplar (um só); vazio tira de onde ele estava."""
        try:
            storages_mod.put(con(), me(), body.storage, [copy_id])
        except (LookupError, ValueError) as e:
            raise storage_error(e) from e
        return {"ok": True}

    @app.put("/api/collection/{copy_id}/lists")
    def collection_place(copy_id: int, body: PlaceBody):
        """Põe o exemplar nas listas suas (a carta entra nelas, se faltar) ou o tira delas (lists.place), uma troca por vez:
        a página junta os toques rápidos num envio só."""
        last: dict[int, bool] = {}
        for ch in body.changes:  # a última troca de cada lista vale, na ordem em que ela aconteceu
            last.pop(ch.list, None)
            last[ch.list] = ch.inside
        if len(last) > 200:
            raise HTTPException(400, "Mude no máximo 200 listas por vez.")
        try:
            for list_id, inside in last.items():
                lists_mod.place(con(), me(), copy_id, list_id, inside)
        except LookupError as e:
            raise HTTPException(404, str(e)) from e
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        return {"ok": True}

    @app.put("/api/collection/{copy_id}/cover")
    def collection_cover(copy_id: int, body: CoverBody):
        try:
            media_mod.set_cover(con(), me(), copy_id, body.media)
        except LookupError as e:
            raise HTTPException(404, str(e)) from e
        return {"ok": True}

    @app.delete("/api/media/{media_id}")
    def media_remove(media_id: int):
        try:
            media_mod.remove(settings, con(), me(), media_id)
        except LookupError as e:
            raise HTTPException(404, str(e)) from e
        return {"ok": True}

    @app.delete("/api/collection/{copy_id}")
    def collection_remove(copy_id: int):
        c = con()
        try:
            col_mod.remove_copy(c, me(), copy_id)
        except LookupError as e:
            raise copy_error(e) from e
        media_mod.purge(settings, c)  # as fotos e os clipes saem com o exemplar
        db.record_value(c, me())
        return {"ok": True}

    @app.get("/api/runs")
    def runs():
        c = con()
        dups = duplicates(c)
        return [run_json(c, r, dups=dups) for r in c.execute(
            "SELECT * FROM runs WHERE user_id = ? ORDER BY created_at DESC, id DESC", (owner(),))]

    @app.get("/api/runs/{run_id}")
    def run_detail(run_id: int):
        return run_json(con(), run_row(run_id), detail=True)

    @app.get("/api/runs/{run_id}/track")
    def run_track(run_id: int):
        """O que o scan viu em cada quadro analisado (`track.json`): a carta, os pontos e o contorno (em fração do quadro),
        para o player do original desenhar a carta reconhecida por cima do vídeo, na conferência. Só o dono e o
        administrador, como o original. `frames` traz só os quadros com carta: [t, [[carta, pontos, [x1, y1, … x4, y4]], …]]."""
        run = run_row(run_id)
        if run["user_id"] != viewer().user.id and not auth.is_admin(con(), settings, viewer().user):
            raise HTTPException(404, "Pipeline não encontrada.")
        path = settings.root / run["dir"] / "track.json" if run["dir"] else None
        if path is None or not path.is_file():
            raise HTTPException(404, "Esta pipeline não tem o rastro das cartas (foto, ou identificada antes dele existir).")
        track = json.loads(path.read_text())
        frames = [[f["t"], [[m["card"], m.get("inliers"), [round(v, 4) for p in m["quad"] for v in p]]
                            for m in f.get("matches", []) if m.get("quad")]] for f in track if f.get("matches")]
        ids = sorted({m[0] for _, ms in frames for m in ms})
        names = {r["id"]: r["name"] for r in con().execute(
            f"SELECT id, name FROM cards WHERE id IN ({','.join('?' * len(ids))})", ids)} if ids else {}
        return {"frames": frames, "names": names}

    uploads: dict[str, dict] = {}  # vídeos chegando em partes: id → dono, arquivo, bytes recebidos, sha1

    def my_upload(upload_id: str) -> dict:
        up = uploads.get(upload_id)
        if up is None or up["user"] != me():
            raise HTTPException(404, "Esse envio não existe mais (o servidor reiniciou?). Envie o vídeo de novo.")
        return up

    @app.post("/api/uploads", status_code=201)
    def upload_start(body: UploadBody):
        """Começa o envio de um vídeo em partes (PUT /api/uploads/{id}?offset=…); a pipeline nasce com
        `upload={id}`. Pelo túnel do Cloudflare, cada requisição pode ter no máximo 100 MB."""
        if body.size <= 0:
            raise HTTPException(400, "O vídeo está vazio.")
        now = time.time()
        for key in [k for k, v in uploads.items() if now - v["touched"] > 6 * 3600]:  # abandonados
            uploads.pop(key)["path"].unlink(missing_ok=True)
        incoming = settings.runs_dir / "_incoming"
        incoming.mkdir(parents=True, exist_ok=True)
        upload_id = uuid.uuid4().hex
        path = incoming / f"{upload_id}.part"
        path.touch()
        uploads[upload_id] = {"user": me(), "path": path, "name": Path(body.filename).name, "size": 0,
                              "total": body.size, "sha1": hashlib.sha1(), "touched": now}
        return {"id": upload_id, "chunk": UPLOAD_CHUNK}

    @app.put("/api/uploads/{upload_id}")
    async def upload_part(upload_id: str, offset: int, request: Request):
        """Uma parte, no ponto em que o envio está. Uma parte repetida (a resposta se perdeu) ou fora de ordem
        recebe 409 com o tamanho que já chegou, e o envio continua dali."""
        up = my_upload(upload_id)
        if offset != up["size"]:
            raise HTTPException(409, {"message": "Parte fora de ordem.", "size": up["size"]})
        data = await request.body()
        if offset != up["size"]:  # outra parte entrou enquanto esta chegava
            raise HTTPException(409, {"message": "Parte fora de ordem.", "size": up["size"]})
        if not data or len(data) > UPLOAD_CHUNK or up["size"] + len(data) > up["total"]:
            raise HTTPException(400, "Parte vazia ou maior que o esperado.")
        with open(up["path"], "ab") as f:
            f.write(data)
        up["sha1"].update(data)
        up["size"] += len(data)
        up["touched"] = time.time()
        return {"size": up["size"]}

    @app.delete("/api/uploads/{upload_id}")
    def upload_cancel(upload_id: str):
        my_upload(upload_id)
        uploads.pop(upload_id)["path"].unlink(missing_ok=True)
        return {"ok": True}

    @app.post("/api/runs", status_code=201)
    async def upload(
        request: Request, filename: str, paid: float | None = None, paid_currency: str = "BRL",
        set_hint: str | None = None, overlay: bool = True, verify: bool | None = None, currency: str | None = None,
        kind: str = "abertura", narration: bool = False, narration_mode: str | None = None, music: str | None = None, music_volume: int | None = None,
        logo_name: str | None = Query(None, alias="logo"),
        sealed_id: int | None = None, sealed_qty: int = 1, upload_id: str | None = Query(None, alias="upload"),
        game: str = "lorcana", partners: bool = False, colors: str | None = None, layout: str | None = None, timeline: str | None = None, top_cards: bool = False, mute: bool = False,
        list_progress: bool = False, brand: bool = True, detect_foil: bool = False, more_sets: str | None = None, video_mode: str | None = None,
        lists: str | None = None, new_list: str | None = None, new_list_kind: str = "colecao", collection: bool = True,
        camera2: str | None = None, camera2_offset: float = 0.0,
    ):
        """Cria uma pipeline com o vídeo (ou a foto) enviado. `camera2`: o envio da câmera frontal gravada junto pelo
        cardline (as duas câmeras do celular), que vira a camada dela no vídeo; `camera2_offset`, quantos segundos ela
        começou depois do vídeo principal."""
        if kind not in pipeline.KINDS:
            raise HTTPException(400, "Tipo de pipeline deve ser abertura, cadastro ou selados.")
        if game not in games.GAMES:
            raise HTTPException(400, "Jogo deve ser lorcana, magic ou pokemon.")
        if set_hint:  # um ou mais sets (no cadastro, vírgula entre eles): todos reconhecíveis em vídeo, do jogo escolhido
            codes = [c.strip() for c in set_hint.split(",") if c.strip()]
            missing = [c for c in codes if c not in indexed_sets(settings, game)]
            if missing:
                raise HTTPException(400, f"Set {', '.join(missing)} não é reconhecido em vídeo: baixe o set antes.")
            set_hint = ",".join(dict.fromkeys(codes))
        if more_sets:  # sets a mais, além dos que o scan acha sozinho
            extra = [c.strip() for c in more_sets.split(",") if c.strip()]
            if missing := [c for c in extra if c not in indexed_sets(settings, game)]:
                raise HTTPException(400, f"Set {', '.join(missing)} não é reconhecido em vídeo: baixe o set antes.")
        user = viewer().user
        if kind == "abertura" and not partners and plans.partners_required(con(), settings, user):
            raise HTTPException(400, f"No plano {plans.NAMES[plans.plan(con(), settings, user)].lower()}, a abertura de "
                                     "booster precisa autorizar o uso do vídeo por perfis parceiros do cardline.")
        brand = brand or not plans.brand_removable(con(), settings, user)  # no grátis o logo do cardline fica
        hold = not plans.allows(con(), settings, user, kind)  # passou do limite do dia: fica aguardando
        if not plans.verify_allowed(con(), settings, user):
            verify = False  # a conferência com IA não faz parte do grátis (nem pelo padrão do servidor)
        if logo_name and not logo.path(acct(), logo_name):
            raise HTTPException(400, "Logo não encontrado; envie a imagem de novo.")
        if sealed_id and sealed.owner(con(), sealed_id) != me():
            raise HTTPException(404, "Esse booster não está nos seus selados.")
        if paid_currency.upper() not in CURRENCIES or (currency and currency.upper() not in CURRENCIES):
            raise HTTPException(400, "Moeda deve ser USD ou BRL.")
        try:
            theme = parse_colors(colors)  # as cores do overlay; as padrão viram None
            spots = parse_layout(layout)  # o lugar dos logos (JSON); o padrão vira None
            times = parse_timeline(timeline)  # quanto duram a capa e o resumo (JSON); o padrão vira None
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        list_ids: list[int] = []
        if lists or new_list:  # no cadastro: as listas em que as cartas entram (as que já existem e uma nova)
            if kind != "cadastro":
                raise HTTPException(400, "Só o cadastro de coleção põe as cartas em listas.")
            try:
                list_ids = lists_mod.check_run_lists(con(), me(), game, [x for x in (lists or "").split(",") if x])
            except LookupError as e:
                raise HTTPException(404, str(e)) from e
            except ValueError as e:
                raise HTTPException(400, str(e)) from e
            if new_list and new_list_kind not in lists_mod.KINDS:
                raise HTTPException(400, "A lista é uma coleção ou um deck.")
            if new_list and list_ids and (new_list_kind == "deck" or any(
                    con().execute("SELECT exclusive FROM lists WHERE id = ?", (i,)).fetchone()[0] for i in list_ids)):
                raise HTTPException(400, "Uma lista exclusiva fica sozinha na pipeline: escolha só ela, ou só listas compartilhadas.")
        cam = None
        if camera2:  # a câmera frontal: só a abertura e os selados geram vídeo
            if kind not in pipeline.VIDEO_KINDS:
                raise HTTPException(400, "A câmera frontal entra no vídeo com os preços, que o cadastro de coleção não gera.")
            if my_upload(camera2)["size"] != my_upload(camera2)["total"]:
                raise HTTPException(400, "O envio da câmera frontal ainda não terminou.")
        if upload_id:  # o vídeo já chegou em partes (/api/uploads)
            up = my_upload(upload_id)
            if up["size"] != up["total"]:
                raise HTTPException(400, "O envio do vídeo ainda não terminou.")
            uploads.pop(upload_id)
            tmp, sha1 = up["path"], up["sha1"]
        else:  # o vídeo é o corpo desta requisição
            incoming = settings.runs_dir / "_incoming"
            incoming.mkdir(parents=True, exist_ok=True)
            tmp, sha1 = incoming / f"{uuid.uuid4().hex}.part", hashlib.sha1()
        try:
            if not upload_id:
                size = 0
                with open(tmp, "wb") as f:  # direto para o disco: vídeos 4K passam de 1 GB
                    async for chunk in request.stream():
                        f.write(chunk)
                        sha1.update(chunk)
                        size += len(chunk)
                expected = request.headers.get("content-length")
                if size == 0 or (expected and int(expected) != size):
                    raise HTTPException(400, "Upload vazio ou incompleto.")
            photo = photos.is_photo(tmp)
            if photo:  # a foto vale no cadastro e nos selados (create_run confere)
                if kind not in photos.KINDS:
                    raise HTTPException(400, "A abertura precisa do vídeo: a foto vale no cadastro de coleção e nos selados.")
            elif Path(filename).suffix.lower() in photos.HEIC:
                raise HTTPException(400, "Foto HEIC não é aceita: envie em JPEG (no iPhone, escolha a foto pelo cardline, "
                                         "que ele converte).")
            else:
                try:
                    probe(tmp)
                    if Path(filename).suffix.lower() == ".webm":  # a gravação feita pelo cardline, no navegador
                        video_mod.fix_recording(tmp)
                except SystemExit as e:
                    raise HTTPException(400, "O arquivo não parece ser um vídeo nem uma foto." if kind in photos.KINDS
                                        else "O arquivo não parece ser um vídeo.") from e
            if camera2:
                cam = uploads.pop(camera2)  # daqui em diante, o finally apaga o que sobrar
                try:
                    probe(cam["path"])
                    video_mod.fix_recording(cam["path"])
                except SystemExit as e:
                    raise HTTPException(400, "O vídeo da câmera frontal não abriu: grave de novo.") from e
            created = None
            try:
                if new_list:  # a lista nova só nasce agora, com o envio pronto (se falhar, ela não fica sobrando)
                    try:
                        created = lists_mod.create(con(), me(), game, new_list, new_list_kind, False,
                                                   plans.list_limit(con(), settings, user))
                    except PermissionError as e:
                        raise HTTPException(403, str(e)) from e
                    except ValueError as e:
                        raise HTTPException(400, str(e)) from e
                    list_ids = [*list_ids, created]
                run_id = pipeline.create_run(
                    settings, tmp, video_name=Path(filename).name, sha1=sha1.hexdigest(), paid=paid,
                    paid_currency=paid_currency, set_hint=set_hint, overlay=overlay, verify=verify,
                    currency=currency, move=True, kind=kind, narration=narration, narration_mode=narration_mode or None,
                    music=music_mod.valid(settings, me(), music) if music else None, music_volume=music_volume,
                    logo=logo_name or None,
                    sealed=(sealed_id, max(1, sealed_qty)) if sealed_id else None, user_id=me(), game=game,
                    hold=hold, partners=partners and kind == "abertura", colors=theme, layout=spots, timeline=times, top_cards=top_cards, mute=mute,
                    lists=list_ids or None, list_progress=list_progress, brand=brand, detect_foil=detect_foil,
                    more_sets=[c.strip() for c in more_sets.split(",") if c.strip()] if more_sets else None,
                    video_mode=video_mode or None, collection=collection,
                    camera2=cam["path"] if cam else None, camera2_offset=camera2_offset,
                    camera2_name=cam["name"] if cam else None,
                )
            except pipeline.DuplicateVideo as e:
                if created:
                    lists_mod.delete(con(), me(), created)
                raise HTTPException(409, {"message": str(e), "run_id": e.run_id}) from e
            except LookupError as e:  # o booster escolhido não está mais nos selados
                if created:
                    lists_mod.delete(con(), me(), created)
                raise HTTPException(409, str(e)) from e
            except ValueError as e:
                if created:
                    lists_mod.delete(con(), me(), created)
                raise HTTPException(400, str(e)) from e
        finally:
            tmp.unlink(missing_ok=True)
            if cam:
                cam["path"].unlink(missing_ok=True)
        # a próxima pipeline começa com as opções desta (a liberação para os parceiros não: ela vale por vídeo e
        # precisa ser ligada de novo a cada envio)
        used = {"verify": bool(verify), "detect_foil": detect_foil} if kind != "lacrados" else {}
        if kind in pipeline.VIDEO_KINDS and not photo:  # a foto não gera vídeo: as opções dele ficam como estavam
            used.update(currency=(currency or paid_currency).upper(), overlay=overlay, narration=narration,
                        narration_mode=narration_mode or "voz", music=music or None,
                        music_volume=music_mod.volume_of(music_volume),
                        logo=bool(logo_name), logo_name=logo_name or None, colors=theme, layout=spots, timeline=times, mute=mute, brand=brand)
        if kind == "abertura":
            used["top_cards"] = top_cards
            used["list_progress"] = list_progress
        prefs = auth.save_prefs(con(), me(), used)
        if hold:
            return {"id": run_id, "held": True, "prefs": prefs, "lists": list_ids,
                    "message": plans.blocked(kind, plans.limits(con(), settings, user)[kind])
                    + " A pipeline ficou aguardando: coloque para rodar quando o limite liberar."}
        runner.wake()
        return {"id": run_id, "held": False, "prefs": prefs, "lists": list_ids}

    @app.post("/api/runs/{run_id}/release")
    def run_release(run_id: int):
        """A pipeline que aguardava o limite do dia entra na fila, se o limite de hoje permitir."""
        run = run_row(run_id, write=True)
        if run["status"] != "held":
            raise HTTPException(409, "Esta pipeline não está aguardando.")
        user = viewer().user
        if not plans.allows(con(), settings, user, run["kind"]):
            raise HTTPException(429, plans.blocked(run["kind"], plans.limits(con(), settings, user)[run["kind"]]))
        pipeline.release(settings, run_id)
        runner.wake()
        return {"ok": True}

    @app.get("/api/admin/stats")
    def admin_stats():
        """Os números da plataforma (todas as contas): vídeos publicados, cartas registradas, pipelines executadas,
        as contas com o uso de hoje e os vídeos liberados para os perfis parceiros."""
        require_admin("vê os números da plataforma")
        c = con()
        count = lambda sql, *args: c.execute(sql, args).fetchone()[0]  # noqa: E731
        by = lambda sql, *args: {k or "": n for k, n in c.execute(sql, args)}  # noqa: E731
        boss = auth.admin(c, settings, create=False)
        users = []
        for u in c.execute("SELECT * FROM users ORDER BY COALESCE(last_seen, last_login) DESC").fetchall():
            users.append({
                "id": u["id"], "email": u["email"], "name": u["name"], "handle": u["handle"], "picture": u["photo"] or u["picture"],
                "plan": "admin" if boss and u["id"] == boss.id else u["plan"], "created_at": u["created_at"],
                "last_login": u["last_login"], "last_seen": u["last_seen"] or u["last_login"], "runs": count("SELECT COUNT(*) FROM runs WHERE user_id = ?", u["id"]),
                "cards": count("SELECT COUNT(*) FROM collection WHERE user_id = ?", u["id"]),
                "used_today": plans.used_today(c, u["id"]),
            })
        partner = []
        for r in c.execute("SELECT r.*, u.email FROM runs r LEFT JOIN users u ON u.id = r.user_id"
                           " WHERE json_extract(r.options, '$.partners') = 1 ORDER BY r.created_at DESC").fetchall():
            folder, url, original = settings.root / r["dir"], f"/runs/{r['id']}", Path(r["video"]).name
            copies = [{"id": x["run_id"], "status": x["status"], "user": x["name"] or x["email"], "mine": x["user_id"] == me()}
                      for x in c.execute("SELECT p.run_id, r.status, r.user_id, u.name, u.email FROM partner_runs p"
                                         " JOIN runs r ON r.id = p.run_id LEFT JOIN users u ON u.id = r.user_id"
                                         " WHERE p.source_id = ? ORDER BY p.run_id", (r["id"],))]
            partner.append({"id": r["id"], "kind": r["kind"], "game": r["game"], "email": r["email"], "status": r["status"],
                            "created_at": r["created_at"], "recorded_at": r["recorded_at"], "video_name": r["video_name"],
                            # o vídeo original, sem overlay nem narração: é o que o termo dos parceiros libera
                            "video": f"{url}/{original}" if (folder / original).is_file() else None,
                            "terms": json.loads(r["options"]).get("partners_terms"), "copies": copies,
                            "poster": f"{url}/overlay.jpg" if (folder / "overlay.jpg").exists() else None})
        day = plans.today()
        return {
            "videos": {"api": by("SELECT network, COUNT(*) FROM posts WHERE via = 'api' GROUP BY network"),
                       "link": by("SELECT network, COUNT(*) FROM posts WHERE via = 'link' GROUP BY network"),
                       "rendered": count("SELECT COUNT(*) FROM run_steps WHERE name = 'overlay' AND status = 'done'"),
                       "narrated": count("SELECT COUNT(*) FROM run_steps WHERE name = 'narrate' AND status = 'done'")},
            "cards": {"total": count("SELECT COUNT(*) FROM collection"),
                      "by_game": by("SELECT k.game, COUNT(*) FROM collection c JOIN cards k ON k.id = c.card_id GROUP BY k.game"),
                      "sealed": count("SELECT COALESCE(SUM(qty), 0) FROM sealed")},
            "runs": {"executed": by("SELECT kind, COUNT(*) FROM runs WHERE started_at IS NOT NULL GROUP BY kind"),
                     "by_status": by("SELECT status, COUNT(*) FROM runs GROUP BY status"),
                     "by_game": by("SELECT game, COUNT(*) FROM runs GROUP BY game"),
                     "today": count("SELECT COUNT(*) FROM runs WHERE substr(released_at, 1, 10) = ?", day),
                     "updates": by("SELECT kind, COUNT(*) FROM jobs GROUP BY kind")},
            "users": users, "partner_videos": partner,
        }

    @app.get("/api/bots/estado")
    def bots_state():
        """O sinal das contas de teste: o script delas lê aqui se deve jogar. Qualquer conta logada ou token do escopo
        bichinho lê; só o `pausado`, nada mais."""
        return {"pausado": botsflag.paused(settings.data_dir)}

    @app.put("/api/admin/bots")
    def admin_bots_set(body: BotsBody):
        """O administrador pausa (`true`) ou retoma (`false`) as contas de teste."""
        require_admin("pausa os bots de teste")
        return {"pausado": botsflag.set_paused(settings.data_dir, body.pausado)}

    @app.patch("/api/admin/users/{user_id}")
    def admin_set_plan(user_id: int, body: PlanBody):
        """O administrador muda o plano de uma conta (grátis ou premium)."""
        require_admin("muda o plano das contas")
        try:
            return {"id": user_id, "plan": plans.set_plan(con(), settings, user_id, body.plan)}
        except LookupError as e:
            raise HTTPException(404, str(e))
        except (ValueError, PermissionError) as e:
            raise HTTPException(400, str(e))

    # as sessões manuais de chefão (petsessions): o chefão de evento, a Reunião dos Filhos e a Rainha das Doze, na hora ou
    # numa hora marcada, com a potência só daquela sessão. Para os testes e a calibragem; não entram no contrato do bichinho
    @app.get("/api/admin/chefoes")
    def admin_boss_sessions():
        require_admin("chama os chefões")
        return petsessions.view(con(), time.time())

    @app.post("/api/admin/chefoes", status_code=201)
    def admin_boss_session_new(body: BossSessionBody):
        require_admin("chama os chefões")
        start = None
        if body.starts_at:
            try:
                when = datetime.fromisoformat(body.starts_at)
            except ValueError:
                raise HTTPException(400, "O horário veio num formato que não dá para ler: escolha de novo no campo.") from None
            if when.tzinfo is None:
                when = when.replace(tzinfo=timezone(timedelta(hours=pet_reunion_mod.TZ)))  # sem o fuso: o horário de Brasília
            start = when.timestamp()
        c, now = con(), time.time()
        try:
            made = petsessions.create(c, me(), body.kind, body.place, start, body.minutes, body.power, now, body.queen)
        except petsessions.Invalid as e:
            raise HTTPException(400, str(e)) from e
        pet_live_mod.bump(made["place"])
        return petsessions.view(c, now)

    @app.delete("/api/admin/chefoes/{session_id}")
    def admin_boss_session_stop(session_id: int):
        require_admin("chama os chefões")
        c, now = con(), time.time()
        try:
            petsessions.stop(c, session_id, now)
        except petsessions.Invalid as e:
            raise HTTPException(400, str(e)) from e
        except LookupError as e:
            raise HTTPException(404, str(e)) from e
        r = c.execute("SELECT place FROM pet_sessions WHERE id = ?", (session_id,)).fetchone()
        pet_live_mod.bump(r["place"])
        return petsessions.view(c, now)

    # os modelos do vídeo em chroma key (as mãos de um vídeo feito com IA, com as cartas verdes num fundo liso): os do
    # realista e os de desenho (o estilo desenho); o administrador envia, dá nome, deixa só para ele e apaga
    @app.get("/api/admin/video-models")
    def admin_video_models():
        require_admin("vê os modelos do vídeo realista")
        return {"items": [{**m, "poster": f"/api/admin/video-models/{m['id']}/poster.jpg" if m["poster"] else None}
                          for m in chroma.list_models(settings, admin=True)],
                "max_mb": chroma.MAX_BYTES // (1024 * 1024), "max_seconds": chroma.MAX_SECONDS}

    @app.post("/api/admin/video-models", status_code=201)
    async def admin_add_video_model(request: Request, name: str | None = None, ext: str | None = None, style: str | None = None):
        """O corpo é o vídeo do modelo (MP4, MOV ou WebM); `name` é o nome que a página mostra; `style`: "desenho" para
        as mãos de desenho animado (o estilo desenho da exportação)."""
        require_admin("envia os modelos do vídeo realista")
        data = await request.body()
        try:
            return chroma.add_model(settings, data, name, f".{(ext or 'mp4').lstrip('.')}", style)
        except ValueError as e:
            raise HTTPException(413 if len(data) > chroma.MAX_BYTES else 400, str(e)) from e

    @app.patch("/api/admin/video-models/{model_id}")
    def admin_update_video_model(model_id: str, body: VideoModelBody):
        require_admin("muda os modelos do vídeo realista")
        try:
            return chroma.update_model(settings, model_id, body.name, body.private, body.style)
        except LookupError as e:
            raise HTTPException(404, str(e)) from e

    @app.delete("/api/admin/video-models/{model_id}")
    def admin_delete_video_model(model_id: str):
        require_admin("apaga os modelos do vídeo realista")
        busy = con().execute("SELECT id FROM runs WHERE kind = 'deck' AND status IN ('queued', 'running')"
                             " AND json_extract(options, '$.template') = ?", (model_id,)).fetchone()
        if busy:
            raise HTTPException(409, f"Espere a pipeline #{busy['id']} terminar para apagar o modelo.")
        try:
            chroma.delete_model(settings, model_id)
        except LookupError as e:
            raise HTTPException(404, str(e)) from e
        return {"ok": True}

    @app.get("/api/admin/video-models/{model_id}/poster.jpg")
    def admin_video_model_poster(model_id: str):
        require_admin("vê os modelos do vídeo realista")
        try:
            path = chroma.model_dir(settings, model_id) / "poster.jpg"
        except LookupError as e:
            raise HTTPException(404, str(e)) from e
        if not path.exists():
            raise HTTPException(404, "Sem capa.")
        return FileResponse(path, headers={"Cache-Control": "private, no-store"})

    def queue_row(c, r, users) -> dict:
        u = users.get(r["user_id"])
        return {"id": r["id"], "kind": r["kind"], "game": r["game"], "status": r["status"], "video_name": r["video_name"],
                "step": r["step"], "step_label": pipeline.label(r["kind"], r["step"]) if r["step"] else None,
                "progress": r["progress"], "message": r["message"], "created_at": r["created_at"],
                "released_at": r["released_at"], "started_at": r["started_at"],
                # de onde ela começa, quando não é do começo (um reprocessamento)
                "resume_label": pipeline.label(r["kind"], r["resume_from"].partition(":")[0])
                if r["resume_from"] and r["resume_from"].partition(":")[0] in pipeline.steps_for(r["kind"])[1:] else None,
                "mine": r["user_id"] == me(),
                "user": {"id": u["id"], "name": u["name"], "handle": u["handle"], "picture": u["photo"] or u["picture"]} if u else None}

    @app.get("/api/admin/queue")
    def admin_queue():
        """A fila do servidor (todas as contas): a pipeline rodando e as que esperam, na ordem em que vão rodar."""
        require_admin("vê a fila do servidor")
        c = con()
        users = {u["id"]: u for u in c.execute("SELECT id, name, handle, photo, picture FROM users")}
        running = c.execute("SELECT * FROM runs WHERE status = 'running' ORDER BY started_at").fetchall()
        return {"running": [queue_row(c, r, users) for r in running],
                "queued": [queue_row(c, r, users) for r in pipeline.queue(c)]}

    @app.put("/api/admin/queue")
    def admin_queue_order(body: QueueOrderBody):
        """Muda a ordem da fila (arrastar no Admin → Fila)."""
        require_admin("muda a ordem da fila")
        pipeline.reorder(settings, body.ids)
        return admin_queue()

    def tell_owner(run_id: int, text: str) -> None:
        """O dono fica sabendo quando o administrador mexe na fila de uma pipeline dele."""
        owner_id = con().execute("SELECT user_id FROM runs WHERE id = ?", (run_id,)).fetchone()[0]
        if owner_id not in (None, me()):
            notify.add(con(), owner_id, "pipeline", text, f"#/pipelines/{run_id}", run_id=run_id)
            push_job.wake()

    @app.delete("/api/admin/queue/{run_id}")
    def admin_dequeue(run_id: int):
        """Tira da fila uma pipeline que ainda não começou. Ela fica interrompida: "Continuar" põe de volta."""
        require_admin("mexe na fila do servidor")
        if not runner.dequeue(run_id, "Tirada da fila pelo administrador."):
            raise HTTPException(409, f"A pipeline #{run_id} não está mais na fila: atualize a página.")
        tell_owner(run_id, f"O administrador tirou a pipeline #{run_id} da fila. Use “Continuar” para pôr de volta.")
        return admin_queue()

    @app.post("/api/admin/queue/{run_id}/stop")
    def admin_stop(run_id: int):
        """Para a pipeline que está rodando. Ela fica interrompida e continua do último ponto guardado."""
        require_admin("mexe na fila do servidor")
        if not runner.stop(run_id):
            raise HTTPException(409, f"A pipeline #{run_id} não está rodando: atualize a página.")
        tell_owner(run_id, f"O administrador parou a pipeline #{run_id}. Use “Continuar” para rodar de novo de onde parou.")
        runner.wake()
        return admin_queue()

    @app.post("/api/admin/partner-runs", status_code=201)
    def partner_run(body: PartnerRunBody):
        """Uma pipeline nova com o vídeo original que outra conta liberou para os parceiros, numa conta escolhida (a do
        administrador ou a de um parceiro): o vídeo ganha o logo, a narração e as redes dessa conta, e as cartas não
        entram na coleção dela. Não conta no limite do dia."""
        require_admin("cria pipelines com os vídeos dos parceiros")
        c = con()
        src = c.execute("SELECT * FROM runs WHERE id = ?", (body.source,)).fetchone()
        if src is None or src["kind"] != "abertura" or not json.loads(src["options"] or "{}").get("partners"):
            raise HTTPException(404, "Essa pipeline não liberou o vídeo para os parceiros.")
        original = settings.root / src["dir"] / Path(src["video"]).name
        if not original.is_file():
            raise HTTPException(404, "O vídeo original não está mais no servidor.")
        target = c.execute("SELECT * FROM users WHERE id = ?", (body.user_id or me(),)).fetchone()
        if target is None:
            raise HTTPException(404, "Conta não encontrada.")
        done = c.execute("SELECT p.run_id FROM partner_runs p JOIN runs r ON r.id = p.run_id"
                         " WHERE p.source_id = ? AND r.user_id = ?", (src["id"], target["id"])).fetchone()
        if done:
            raise HTTPException(409, {"message": "Essa conta já tem uma pipeline com este vídeo.", "run_id": done[0]})
        incoming = settings.runs_dir / "_incoming"
        incoming.mkdir(parents=True, exist_ok=True)
        copy = incoming / f"{uuid.uuid4().hex}{original.suffix.lower()}"
        try:
            os.link(original, copy)  # o mesmo arquivo no disco, sem ocupar o espaço de novo (as etapas só leem o vídeo)
        except OSError:
            shutil.copyfile(original, copy)
        user = auth.User(target["id"], target["email"])
        try:
            run_id = pipeline.create_run(
                settings, copy, video_name=f"abertura-parceiro{original.suffix.lower()}",  # nada de quem enviou
                sha1=f"{src['video_sha1']}:u{target['id']}",  # o mesmo vídeo entra uma vez em cada conta
                set_hint=src["set_hint"], verify=None if plans.verify_allowed(c, settings, user) else False, move=True,
                narration=body.narration and not narration.unavailable(),
                logo=logo.default(dataclasses.replace(settings, account=target["id"])), user_id=target["id"],
                game=src["game"], partner_video=True)
        except pipeline.DuplicateVideo as e:
            raise HTTPException(409, {"message": str(e), "run_id": e.run_id}) from e
        finally:
            copy.unlink(missing_ok=True)
        with c:
            c.execute("INSERT INTO partner_runs(run_id, source_id, created_at) VALUES (?, ?, ?)",
                      (run_id, src["id"], db.now()))
        runner.wake()
        return {"id": run_id, "user_id": target["id"]}

    @app.get("/api/quota")
    def quota():
        """O plano de quem entrou, os limites por dia e o que já foi usado hoje."""
        return plans.quota(con(), settings, viewer().user)


    @app.post("/api/music", status_code=201)
    async def upload_music(request: Request, filename: str = "música"):
        """Uma música de fundo da conta (MP3, M4A, OGG, WAV...): fica guardada para as próximas pipelines."""
        data = await request.body()
        try:
            item = music_mod.save(settings, me(), data, filename)
        except ValueError as e:
            raise HTTPException(413 if len(data) > music_mod.MAX_BYTES else 400, str(e)) from e
        return {**item, "url": f"/api/music/{item['id']}"}

    @app.get("/api/music/{music_id}")
    def music_file(music_id: str):
        """O arquivo de uma música enviada, só para quem enviou (para ouvir antes de escolher)."""
        path = music_mod.path(settings, me(), music_id) if music_mod.UPLOAD_ID.fullmatch(music_id) else None
        if path is None:
            raise HTTPException(404, "Música não encontrada.")
        return FileResponse(path, media_type="audio/mp4", headers={"Cache-Control": "private, no-store"})

    @app.delete("/api/music/{music_id}")
    def music_delete(music_id: str):
        """Apaga uma música enviada (as pipelines que a usam ficam sem música ao refazer o vídeo)."""
        try:
            music_mod.delete(settings, me(), music_id)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        return {"ok": True}

    @app.post("/api/logos")
    async def upload_logo(request: Request):
        """Logo para o vídeo de uma pipeline (PNG com transparência fica melhor); devolve o nome para a criação."""
        data = await request.body()
        if len(data) > 8 * 1024 * 1024:
            raise HTTPException(413, "Imagem grande demais (máximo 8 MB).")
        try:
            name = logo.save(acct(), data)  # na pasta de logos de quem enviou
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        return {"logo": name, "url": f"/logos/{name}"}

    @app.put("/api/profile/photo")
    async def photo_upload(request: Request):
        """A foto do perfil, enviada no cardline (a página manda já recortada); vale mais que a do Google."""
        data = await request.body()
        if len(data) > 8 * 1024 * 1024:
            raise HTTPException(413, "Imagem grande demais (máximo 8 MB).")
        try:
            url = auth.set_photo(con(), settings, me(), data)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        return {"picture": url, "photo": True}

    @app.delete("/api/profile/photo")
    def photo_remove():
        """Tira a foto enviada: volta a da conta do Google (ou a inicial do nome)."""
        auth.clear_photo(con(), settings, me())
        return {"picture": auth.get_user(con(), me()).picture, "photo": False}

    @app.post("/api/runs/{run_id}/rerun")
    def rerun(run_id: int, body: RerunBody):
        """Reprocessa. O administrador também reprocessa a pipeline de outra conta (o dono recebe um aviso)."""
        run = run_row(run_id, write=True)
        try:
            pipeline.enqueue(settings, run_id, body.from_step)
        except LookupError as e:
            raise HTTPException(404, str(e)) from e
        except (RuntimeError, ValueError) as e:
            raise HTTPException(409, str(e)) from e
        notify_admin_reprocess(run)
        runner.wake()
        return {"ok": True}

    def admin_touched(run_id: int) -> None:
        """O administrador mexeu na pipeline de outra pessoa: anota (o dono vê na página e recebe o aviso quando ela for reprocessada)."""
        if con().execute("SELECT user_id FROM runs WHERE id = ?", (run_id,)).fetchone()[0] not in (None, me()):
            note_admin_edit(run_id)

    def notify_admin_reprocess(run) -> None:
        """Quando o administrador reprocessa a pipeline de outra pessoa: anota na pipeline (`options.admin_reprocessed`) e avisa o
        dono, junto com as correções feitas antes."""
        if run["user_id"] in (None, me()):  # a anotação e o aviso só valem quando a pipeline é de outra pessoa
            return
        c = con()
        run_id = run["id"]
        options = json.loads(c.execute("SELECT options FROM runs WHERE id = ?", (run_id,)).fetchone()[0] or "{}")
        note = options.get("admin_reprocessed") or {"count": 0}
        options["admin_reprocessed"] = {"at": db.now(), "count": note["count"] + 1}
        edited = options.get("admin_edited") or {}
        n = edited.get("pending", 0)
        if n:  # as correções feitas antes saem no mesmo aviso
            options["admin_edited"] = {**edited, "pending": 0}
        with c:
            c.execute("UPDATE runs SET options = ? WHERE id = ?", (json.dumps(options), run_id))
        text = (f"O administrador fez {n} {'alteração' if n == 1 else 'alterações'} na pipeline #{run_id} e a reprocessou."
                if n else f"A pipeline #{run_id} foi reprocessada pelo administrador.")
        notify.add(c, run["user_id"], "pipeline", text, f"#/pipelines/{run_id}", run_id=run_id)
        push_job.wake()

    def note_admin_edit(run_id: int) -> None:
        """Anota na pipeline que o administrador corrigiu uma carta (a página do dono mostra), e quantas correções ainda
        não foram avisadas ao dono (`pending`: o aviso sai quando o administrador reprocessa)."""
        c = con()
        options = json.loads(c.execute("SELECT options FROM runs WHERE id = ?", (run_id,)).fetchone()[0] or "{}")
        note = options.get("admin_edited") or {"count": 0, "pending": 0}
        options["admin_edited"] = {"at": db.now(), "count": note["count"] + 1, "pending": note.get("pending", 0) + 1}
        with c:
            c.execute("UPDATE runs SET options = ? WHERE id = ?", (json.dumps(options), run_id))

    @app.post("/api/runs/{run_id}/admin-rerun")
    def admin_rerun(run_id: int, body: RerunBody):
        """O administrador reprocessa a pipeline de qualquer conta (do passo pedido, ou de onde parou). Fica anotado na
        pipeline (`options.admin_reprocessed`) e o dono recebe um aviso."""
        require_admin("reprocessa a pipeline de outra conta")
        c = con()
        run = c.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
        if run is None:
            raise HTTPException(404, "Pipeline não encontrada.")
        try:
            pipeline.enqueue(settings, run_id, body.from_step)
        except LookupError as e:
            raise HTTPException(404, str(e)) from e
        except (RuntimeError, ValueError) as e:
            raise HTTPException(409, str(e)) from e
        notify_admin_reprocess(run)
        runner.wake()
        return {"ok": True}

    def editable_run(run_id: int, admin: bool = True):
        run = run_row(run_id, write=True, admin=admin)
        if run["status"] in ("queued", "running"):
            raise HTTPException(409, "A pipeline está rodando; espere terminar para editar.")
        return settings.root / run["dir"]

    def narrated_run(run_id: int) -> Path:
        folder = editable_run(run_id)
        options = json.loads(con().execute("SELECT options FROM runs WHERE id = ?", (run_id,)).fetchone()[0])
        if not options.get("narration"):
            raise HTTPException(409, "A narração desta pipeline está desligada.")
        return folder

    @app.delete("/api/runs/{run_id}/cards/{uid}")
    def delete_card(run_id: int, uid: str):
        """Tira uma carta identificada errada ou duplicada; vale para a coleção e o vídeo ao reprocessar."""
        with edit_lock:
            try:
                remove_card(settings, editable_run(run_id), uid)
            except LookupError as e:
                raise HTTPException(404, str(e)) from e
            pipeline.mark_stale(settings, run_id, "prices")
        admin_touched(run_id)
        return {"ok": True}

    @app.patch("/api/runs/{run_id}/cards/{uid}")
    def edit_card(run_id: int, uid: str, body: CardPatch):
        """Edita uma carta identificada: troca por outra e/ou muda o acabamento; vale ao reprocessar. O administrador
        também corrige a carta e o acabamento de outra conta (as listas são só do dono); fica anotado na pipeline."""
        if body.foil is None and not body.card and body.lists is None and not body.lists_auto:
            raise HTTPException(400, "Nada para editar.")
        with edit_lock:
            try:
                folder = editable_run(run_id, admin=True)
                theirs = run_row(run_id, write=True, admin=True)["user_id"] != me()
                if theirs and (body.lists is not None or body.lists_auto):
                    raise HTTPException(403, "As listas são de quem é dono da pipeline: o administrador corrige só a carta e o acabamento.")
                changed = swap_card(settings, folder, uid, body.card) if body.card else False
                if body.foil is not None:
                    changed = set_card_foil(settings, folder, uid, body.foil) or changed
                sent = body.model_fields_set
                if ("lists" in sent and body.lists is not None) or body.lists_auto:
                    run = run_row(run_id, write=True)
                    if body.lists:
                        for list_id in body.lists:  # só as listas do dono, do jogo da pipeline
                            if lists_mod.get(con(), me(), list_id)["game"] != run["game"]:
                                raise ValueError("A lista tem de ser do mesmo jogo da pipeline.")
                    if col_mod.set_card_lists(folder, uid, None if body.lists_auto else body.lists):
                        pipeline.mark_stale(settings, run_id, "overlay")
            except LookupError as e:
                raise HTTPException(404, str(e)) from e
            except ValueError as e:
                raise HTTPException(400, str(e)) from e
            if changed:
                pipeline.mark_stale(settings, run_id, "prices")
                if theirs:
                    note_admin_edit(run_id)
        return {"ok": True, "changed": changed}

    @app.get("/api/runs/{run_id}/cards/{uid}/options")
    def card_options(run_id: int, uid: str):
        """As sugestões para trocar uma carta da pipeline, a mais provável primeiro, cada uma com o porquê."""
        scan = load_scan(editable_run(run_id, admin=True))
        c = next((x for x in scan["cards"] if card_uid(x) == uid), None)
        if c is None:
            raise HTTPException(404, "Carta não encontrada nesta pipeline.")
        return [{"id": row["id"], "why": why, **card_json(row)} for row, why in col_mod.card_options(con(), scan, c)]

    @app.post("/api/runs/{run_id}/unsure/{uid}")
    def unsure_resolve(run_id: int, uid: str, body: UnsureChoice):
        """O que é um item para conferir (a carta, ou o selado nos selados): ele entra na pipeline como corrigido;
        vale ao reprocessar."""
        folder = editable_run(run_id)
        sealed_run = con().execute("SELECT kind FROM runs WHERE id = ?", (run_id,)).fetchone()["kind"] == "lacrados"
        if sealed_run and not (body.set and body.product_id):
            raise HTTPException(400, "Escolha o set e o produto.")
        if not sealed_run and not body.card:
            raise HTTPException(400, "Escolha a carta.")
        product = None
        if sealed_run:
            name = set_name(body.set)
            try:
                product = next((p for p in sealed.products(settings, con(), body.set, stale_ok=True)
                                if p["product_id"] == body.product_id), None)
            except (OSError, ValueError, KeyError, LookupError) as e:
                raise HTTPException(502, f"Não deu para buscar os selados do set agora: {e}") from e
            if product is None:
                raise HTTPException(404, "Produto não encontrado neste set.")
        with edit_lock:
            try:
                if sealed_run:
                    packs_mod.resolve_product(folder, uid, body.set, name, product)
                else:
                    col_mod.resolve_unsure(settings, folder, uid, body.card, body.foil)
            except LookupError as e:
                raise HTTPException(404, str(e)) from e
            pipeline.mark_stale(settings, run_id, "prices")
        admin_touched(run_id)
        return {"ok": True}

    @app.delete("/api/runs/{run_id}/unsure/{uid}")
    def unsure_dismiss(run_id: int, uid: str):
        """Descarta um item para conferir (não era carta, ou não faltou nada); dá para trazer de volta."""
        with edit_lock:
            try:
                col_mod.dismiss_unsure(editable_run(run_id), uid)
            except LookupError as e:
                raise HTTPException(404, str(e)) from e
        admin_touched(run_id)
        return {"ok": True}

    @app.post("/api/runs/{run_id}/unsure/{uid}/restore")
    def unsure_restore(run_id: int, uid: str):
        with edit_lock:
            try:
                col_mod.dismiss_unsure(editable_run(run_id), uid, restore=True)
            except LookupError as e:
                raise HTTPException(404, str(e)) from e
        admin_touched(run_id)
        return {"ok": True}

    @app.post("/api/runs/{run_id}/cards/{uid}/restore")
    def restore(run_id: int, uid: str):
        with edit_lock:
            try:
                restore_card(settings, editable_run(run_id), uid)
            except LookupError as e:
                raise HTTPException(404, str(e)) from e
            pipeline.mark_stale(settings, run_id, "prices")
        admin_touched(run_id)
        return {"ok": True}

    def set_name(code: str) -> str:
        row = con().execute("SELECT name FROM sets WHERE code = ?", (code,)).fetchone()
        if row is None:
            raise HTTPException(400, "Set desconhecido.")
        return row["name"]

    def pack_run(run_id: int) -> Path:
        folder = editable_run(run_id)
        if con().execute("SELECT kind FROM runs WHERE id = ?", (run_id,)).fetchone()["kind"] != "lacrados":
            raise HTTPException(400, "Só o registro de selados tem boosters para editar.")
        return folder

    @app.delete("/api/runs/{run_id}/packs/{uid}")
    def delete_pack(run_id: int, uid: str):
        """Tira um booster identificado errado; vale para os selados e o vídeo ao reprocessar."""
        with edit_lock:
            try:
                packs_mod.remove_pack(pack_run(run_id), uid)
            except LookupError as e:
                raise HTTPException(404, str(e)) from e
            pipeline.mark_stale(settings, run_id, "prices")
        admin_touched(run_id)
        return {"ok": True}

    @app.post("/api/runs/{run_id}/packs/{uid}/restore")
    def restore_pack(run_id: int, uid: str):
        with edit_lock:
            try:
                packs_mod.restore_pack(pack_run(run_id), uid)
            except LookupError as e:
                raise HTTPException(404, str(e)) from e
            pipeline.mark_stale(settings, run_id, "prices")
        admin_touched(run_id)
        return {"ok": True}

    @app.patch("/api/runs/{run_id}/packs/{uid}")
    def edit_pack(run_id: int, uid: str, body: PackBody):
        """Corrige um booster: o set e/ou o valor (fixo para ele; null volta ao preço de mercado). Vale ao reprocessar."""
        if body.value is not None and (body.value < 0 or body.currency.upper() not in CURRENCIES):
            raise HTTPException(400, "Valor (não negativo) em USD ou BRL.")
        value = {"value_usd": to_usd(settings, body.value, body.currency) if body.value is not None else None} \
            if "value" in body.model_fields_set else {}
        with edit_lock:
            try:
                changed = packs_mod.edit_pack(pack_run(run_id), uid, body.set, set_name(body.set) if body.set else None, **value)
            except LookupError as e:
                raise HTTPException(404, str(e)) from e
            except ValueError as e:
                raise HTTPException(400, str(e)) from e
            if changed:
                pipeline.mark_stale(settings, run_id, "prices")
        admin_touched(run_id)
        return {"ok": True, "changed": changed}

    @app.post("/api/runs/{run_id}/packs")
    def add_pack(run_id: int, body: PackBody):
        """Inclui um booster que a identificação não pegou, no instante t do vídeo."""
        if body.t is None or body.t < 0 or not body.set:
            raise HTTPException(400, "Informe o set e o instante do vídeo em que o booster aparece.")
        with edit_lock:
            uid = packs_mod.add_pack(pack_run(run_id), body.set, set_name(body.set), body.t)
            pipeline.mark_stale(settings, run_id, "prices")
        admin_touched(run_id)
        return {"ok": True, "uid": uid}

    @app.post("/api/runs/{run_id}/sanitize")
    def sanitize(run_id: int):
        """Tira as cartas repetidas, deixando a primeira aparição de cada uma; vale ao reprocessar."""
        with edit_lock:
            gone = remove_repeated(settings, editable_run(run_id))
            if gone:
                pipeline.mark_stale(settings, run_id, "prices")
        admin_touched(run_id)
        return {"removed": len(gone)}

    @app.patch("/api/runs/{run_id}")
    def update_run(run_id: int, body: RunPatch):
        if any(c is not None and c.upper() not in CURRENCIES for c in (body.paid_currency, body.currency)):
            raise HTTPException(400, "Moeda deve ser USD ou BRL.")
        run_row(run_id, write=True)
        sent = body.model_fields_set
        try:
            if "paid" in sent:
                pipeline.update_paid(settings, run_id, body.paid, body.paid_currency or "BRL")
            if "sets" in sent and body.sets is not None:
                pipeline.update_sets(settings, run_id, body.sets)
            if "more_sets" in sent and body.more_sets is not None:
                pipeline.update_more_sets(settings, run_id, body.more_sets)
            if "scan_sets" in sent and body.scan_sets is not None:
                ed = body.scan_sets
                pipeline.update_scan_sets(settings, run_id, bool(ed.get("auto", True)), ed.get("sets") or [], ed.get("more") or [],
                                          ed.get("skip") or [])
            if "video_mode" in sent:
                pipeline.update_video_mode(settings, run_id, body.video_mode or None)
            if "currency" in sent and body.currency:
                pipeline.update_overlay_currency(settings, run_id, body.currency.upper())
            if ("narration" in sent and body.narration is not None) or ("narration_mode" in sent and body.narration_mode):
                enabled = body.narration if body.narration is not None else bool(
                    json.loads(run_row(run_id, write=True)["options"]).get("narration"))
                pipeline.update_narration(settings, run_id, enabled, body.narration_mode or None)
            if "music" in sent:
                run = run_row(run_id, write=True)
                pipeline.update_music(settings, run_id, music_mod.valid(settings, run["user_id"], body.music))
            if "music_volume" in sent:
                pipeline.update_music_volume(settings, run_id, body.music_volume)
            if "logo" in sent:
                if body.logo and not logo.path(acct(), body.logo):
                    raise HTTPException(400, "Logo não encontrado; envie a imagem de novo.")
                pipeline.update_logo(settings, run_id, body.logo or None)
            if "colors" in sent:
                pipeline.update_video_option(settings, run_id, "colors", parse_colors(body.colors))
            if "layout" in sent:
                pipeline.update_video_option(settings, run_id, "layout", parse_layout(body.layout))
            if "timeline" in sent:
                pipeline.update_video_option(settings, run_id, "timeline", parse_timeline(body.timeline))
            if "output" in sent and body.output:
                pipeline.update_deck_option(settings, run_id, "output", body.output)
            if sent & {"base", "base_name", "base_private", "base_crop"}:
                if not auth.is_admin(con(), settings, viewer().user):
                    raise PermissionError("Só quem administra o cardline escolhe a filmagem base.")
                pipeline.update_base(settings, run_id, body.base, body.base_name, body.base_private,
                                     body.base_crop if "base_crop" in sent else None)
            if "style" in sent and body.style:
                pipeline.update_deck_option(settings, run_id, "style", body.style)
            if "format" in sent and body.format:
                pipeline.update_deck_option(settings, run_id, "format", body.format)
                auth.save_prefs(con(), me(), {"deck_format": body.format})  # a próxima imagem já vem nesta proporção
            if "carousel" in sent:
                pipeline.update_deck_option(settings, run_id, "carousel", body.carousel)
                kept = {k: v for k, v in (body.carousel or {}).items() if k != "cover"}  # a próxima começa assim (a capa é do deck)
                auth.save_prefs(con(), me(), {"carousel": kept or None})
            if "template" in sent:
                pipeline.update_deck_option(settings, run_id, "template", body.template)
            if "sleeve" in sent:
                pipeline.update_deck_option(settings, run_id, "sleeve", body.sleeve)
            if "background" in sent and body.background:
                if body.background == "foto" and not (settings.root / run_row(run_id)["dir"] / deckart.PHOTO_NAME).exists():
                    raise ValueError("Envie a imagem de fundo primeiro.")
                pipeline.update_deck_option(settings, run_id, "background", body.background)
            if "turn" in sent:
                pipeline.update_video_option(settings, run_id, "turn", overlay_mod.parse_turn(body.turn))
            if "camera2" in sent:
                current = json.loads(run_row(run_id, write=True)["options"]).get("camera2")
                pipeline.update_video_option(settings, run_id, "camera2", overlay_mod.parse_camera(body.camera2, current))
            if "top_cards" in sent and body.top_cards is not None:
                if run_row(run_id)["kind"] != "abertura":
                    raise ValueError("As cartas mais valiosas na capa são da abertura de booster.")
                pipeline.update_video_option(settings, run_id, "top_cards", True if body.top_cards else None)
            if "mute" in sent and body.mute is not None:
                pipeline.update_video_option(settings, run_id, "mute", True if body.mute else None)
            if "detect_foil" in sent and body.detect_foil is not None:
                pipeline.update_detect_foil(settings, run_id, body.detect_foil)
            if "lists" in sent and body.lists is not None:
                pipeline.update_lists(settings, run_id, body.lists)
            if "collection" in sent and body.collection is not None:
                pipeline.update_collection(settings, run_id, body.collection)
            if "brand" in sent and body.brand is not None:
                if not body.brand and not plans.brand_removable(con(), settings, viewer().user):
                    raise ValueError("No plano grátis o logo do cardline fica sempre no vídeo.")
                pipeline.update_video_option(settings, run_id, "brand", None if body.brand else False)
            if "list_progress" in sent and body.list_progress is not None:
                if run_row(run_id)["kind"] != "abertura":
                    raise ValueError("A evolução das listas no vídeo é da abertura de booster.")
                pipeline.update_video_option(settings, run_id, "list_progress", True if body.list_progress else None)
        except PermissionError as e:  # a filmagem base é de quem administra
            raise HTTPException(403, str(e)) from e
        except ValueError as e:  # cadastro não tem valor pago nem vídeo; cor inválida
            raise HTTPException(400, str(e)) from e
        except RuntimeError as e:
            raise HTTPException(409, str(e)) from e
        admin_touched(run_id)
        remember_style(run_row(run_id, write=True), sent)
        return {"ok": True}

    STYLE_PREFS = {"currency", "narration", "narration_mode", "music", "music_volume", "logo", "colors", "layout", "timeline",
                   "top_cards", "mute", "brand", "list_progress"}

    def remember_style(run, sent: set[str]) -> None:
        """O vídeo se ajusta depois de enviar (o Estúdio): o que a pessoa mexeu vira o estilo da próxima pipeline, como as
        opções da criação. O administrador mexendo na pipeline de outra conta não muda as preferências de ninguém."""
        if not sent & STYLE_PREFS or run["user_id"] != me():
            return
        o = json.loads(run["options"])
        values = {"currency": o.get("currency"), "narration": bool(o.get("narration")), "narration_mode": o.get("narration_mode") or "voz",
                  "music": o.get("music"), "music_volume": music_mod.volume_of(o.get("music_volume")), "colors": o.get("colors"),
                  "layout": o.get("layout"),
                  "timeline": {k: v for k, v in (o.get("timeline") or {}).items() if k != "segments"} or None,  # os cortes são deste vídeo
                  "top_cards": bool(o.get("top_cards")), "mute": bool(o.get("mute")),
                  "brand": o.get("brand") is not False, "list_progress": bool(o.get("list_progress"))}
        used = {k: values[k] for k in sent & STYLE_PREFS if k in values}
        if "narration" in sent or "narration_mode" in sent:
            used.update(narration=values["narration"], narration_mode=values["narration_mode"])
        if "logo" in sent:
            used.update(logo=bool(o.get("logo")), **({"logo_name": o["logo"]} if o.get("logo") else {}))
        auth.save_prefs(con(), me(), used)

    @app.get("/api/templates")
    def list_templates():
        """Os modelos de estilo do vídeo da conta e quantos o plano guarda."""
        return {"items": templates_mod.items(con(), me()), "limit": plans.template_limit(con(), settings, viewer().user)}

    @app.post("/api/templates", status_code=201)
    def save_template(body: TemplateBody):
        """Guarda o estilo com um nome (o mesmo nome substitui o de antes)."""
        try:
            return templates_mod.save(con(), me(), body.name, body.style or {}, plans.template_limit(con(), settings, viewer().user))
        except PermissionError as e:
            raise HTTPException(403, str(e)) from e
        except ValueError as e:
            raise HTTPException(400, str(e)) from e

    @app.patch("/api/templates/{template_id}")
    def rename_template(template_id: str, body: TemplateBody):
        try:
            return templates_mod.rename(con(), me(), template_id, body.name)
        except LookupError as e:
            raise HTTPException(404, str(e)) from e
        except ValueError as e:
            raise HTTPException(400, str(e)) from e

    @app.delete("/api/templates/{template_id}")
    def delete_template(template_id: str):
        try:
            templates_mod.delete(con(), me(), template_id)
        except LookupError as e:
            raise HTTPException(404, str(e)) from e
        return {"ok": True}

    @app.put("/api/runs/{run_id}/narration")
    def save_script(run_id: int, body: ScriptBody):
        """Roteiro editado na página: vale na próxima narração (só as falas que mudaram são gravadas de novo)."""
        folder = narrated_run(run_id)
        try:
            narration.edit_script(folder, body.lines, body.voz)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        pipeline.mark_stale(settings, run_id, "narrate")
        return {"ok": True}

    @app.put("/api/runs/{run_id}/background")
    async def deck_background(run_id: int, request: Request):
        """A imagem de fundo da exportação de uma lista (a pipeline deck), enviada pela pessoa: fica na pasta da pipeline
        (só o dono vê o arquivo) e o fundo passa a ser ela; a imagem (ou o vídeo) fica para gerar de novo."""
        run = run_row(run_id, write=True)
        if run["kind"] != "deck":
            raise HTTPException(400, "Só a exportação de uma lista tem a imagem de fundo.")
        if run["status"] in ("queued", "running"):
            raise HTTPException(409, "A pipeline está rodando; espere terminar para trocar o fundo.")
        data = await request.body()
        try:
            deckart.write_photo(settings.root / run["dir"], deckart.read_photo(data))
        except ValueError as e:
            raise HTTPException(413 if len(data) > deckart.PHOTO_MAX_BYTES else 400, str(e)) from e
        if json.loads(run["options"]).get("background") == "foto":  # já era a foto: só a imagem nova para gerar de novo
            if con().execute("SELECT 1 FROM run_steps WHERE run_id = ? AND name = 'overlay' AND status IN ('done', 'stale')",
                             (run_id,)).fetchone():
                pipeline.mark_stale(settings, run_id, "overlay")
        else:
            pipeline.update_deck_option(settings, run_id, "background", "foto")
        return {"ok": True}

    @app.post("/api/runs/{run_id}/narration/recording", status_code=201)
    async def save_recording(run_id: int, request: Request):
        """A voz de quem abre, gravada na página para uma fala (até 1 minuto): devolve o nome para o roteiro."""
        folder = narrated_run(run_id)
        data = await request.body()
        if len(data) > 10 * 1024 * 1024:
            raise HTTPException(413, "Gravação grande demais: grave trechos de até 1 minuto.")
        try:
            return narration.save_recording(folder, data)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e

    @app.get("/api/runs/{run_id}/narration/recording/{name}")
    def recording_file(run_id: int, name: str):
        """Ouvir uma gravação do roteiro (só o dono da pipeline)."""
        run = run_row(run_id, write=True)
        path = narration.recordings_dir(settings.root / run["dir"]) / name
        if not narration.RECORDING.fullmatch(name) or not path.exists():
            raise HTTPException(404, "Gravação não encontrada.")
        return FileResponse(path, media_type="audio/wav", headers={"Cache-Control": "private, no-store"})

    def studio_money(currency: str | None):  # sem a cotação do dia, o Estúdio mostra em dólar em vez de falhar
        try:
            return money_for(settings, currency)
        except SystemExit:
            return money_for(settings, "USD")

    def studio_style(colors: str | None, layout: str | None, options: dict) -> tuple[dict | None, dict | None]:
        """As cores e o lugar das peças que o Estúdio está mostrando (sem vir, as da pipeline)."""
        try:
            return (parse_colors(colors) if colors is not None else options.get("colors"),
                    parse_layout(layout) if layout is not None else options.get("layout"))
        except ValueError as e:
            raise HTTPException(400, str(e)) from e

    @app.get("/api/runs/{run_id}/studio")
    def run_studio(run_id: int, t: float | None = None, colors: str | None = None, layout: str | None = None,
                   currency: str | None = None, frame: bool = True):
        """O quadro do Estúdio: o quadro do vídeo enviado no instante `t` (sem `t`, o da carta mais valiosa), o painel do
        total e a etiqueta desenhados pelo código do vídeo, com as cores, o lugar e a moeda pedidos (sem vir, os da
        pipeline), e os momentos (cada carta ou booster) para escolher outro. Com `frame=false`, sem o quadro: a prévia já toca
        a cópia leve do vídeo e só precisa das peças."""
        run = run_row(run_id, write=True)
        if run["kind"] not in pipeline.VIDEO_KINDS:
            raise HTTPException(400, "O cadastro de coleção não gera vídeo.")
        folder = settings.root / run["dir"]
        scan = load_scan(folder) if (folder / "scan.json").exists() else None
        video = settings.root / run["video"]
        sealed = run["kind"] == "lacrados"
        items = (scan or {}).get("packs" if sealed else "cards") or []
        if not items or not video.is_file() or photos.is_photo(video):
            raise HTTPException(409, "O Estúdio abre depois que as cartas forem identificadas no vídeo.")
        if currency is not None and currency.upper() not in CURRENCIES:
            raise HTTPException(400, "Moeda deve ser USD ou BRL.")
        options = json.loads(run["options"])
        theme, spots = studio_style(colors, layout, options)
        if t is None:  # a mais valiosa: é o quadro que mais aparece nos vídeos
            t = max(items, key=lambda c: c.get("price_usd") or 0)["t"] + overlay_mod.POP_IN + 0.3
        raw = probe(video)
        turn = options.get("turn") or 0
        info = raw.turned(turn)
        size = info.scaled(settings.output_short_side)
        at = min(max(0.0, t), max(0.0, info.duration - 0.1))
        vf = ",".join(x for x in (video_mod.turn_filter(turn), "scale=540:-2") if x)
        hint = None
        if frame:
            frame = subprocess.run([ffmpeg_exe(), "-v", "error", "-ss", f"{at:.3f}", "-i", str(video), "-frames:v", "1",
                                    "-vf", vf, "-f", "image2pipe", "-vcodec", "mjpeg", "-q:v", "4", "-"],
                                   capture_output=True).stdout
            track = folder / "track.json"  # o giro que deixa as cartas de pé (o celular deitado grava sem o sensor de giro)
            try:
                hint = overlay_mod.upright_turn(json.loads(track.read_text()), (raw.width, raw.height)) if track.is_file() else None
            except (OSError, ValueError):
                hint = None
        else:
            frame = b""
        money = studio_money((currency or "").upper() or options.get("currency"))
        cam = studio_camera(folder, options.get("camera2"), size)
        split = overlay_mod.split_side(size) if cam and cam.get("mode") == "dividir" and not cam.get("hidden") else None
        parts = overlay_mod.studio_parts(settings, overlay_mod.split_scan(overlay_mod.turned_scan({**scan, "kind": run["kind"]}, turn), split),
                                         money, size, t, theme, spots)
        names = {}
        if sealed:
            names = {r["code"]: r["name"] for r in con().execute("SELECT code, name FROM sets")}
        moments = [{"t": round(c["t"] + overlay_mod.POP_IN + 0.3, 2),
                    "label": f"{n} · {c.get('set_name') or names.get(c['set'], 'Booster') if sealed else overlay_mod.card_name(c)}"}
                   for n, c in enumerate(items, 1)]
        return {"size": list(size), "t": t, "frame": "data:image/jpeg;base64," + base64.b64encode(frame).decode() if frame else None,
                "turn": turn, "turn_hint": hint, "moments": moments, "plan": studio_plan(run, options, items, info.duration),
                "camera": cam, **parts}

    def studio_camera(folder: Path, cam: dict | None, size: tuple[int, int]) -> dict | None:
        """A camada da câmera frontal para o Estúdio: o que está guardado, a proporção da gravação e a caixa dela no canto (o
        centro e o tamanho em frações do quadro, pelo mesmo `camera_box` do vídeo), e como a tela se divide."""
        if not cam or not (folder / cam["file"]).is_file():
            return None
        try:
            info = probe(folder / cam["file"])
        except SystemExit:
            return None
        W, H = size
        x0, y0, w, h = overlay_mod.camera_box({**cam, "s": 1}, size, (info.width, info.height))
        x1, y1, w1, h1 = overlay_mod.camera_box(cam, size, (info.width, info.height))
        return {**cam, "aspect": info.width / max(1, info.height), "duration": info.duration, "side": overlay_mod.split_side(size),
                "box": {"x": (x1 + w1 / 2) / W, "y": (y1 + h1 / 2) / H, "w": w / W, "h": h / H, "s": cam.get("s") or 1},
                "sizes": list(overlay_mod.CAM_SIZES)}

    def studio_plan(run, options: dict, items: list[dict], duration: float) -> dict:
        """Os tempos do vídeo como ele vai sair, com os tempos mexidos na linha do tempo: a capa, cada carta, o resumo e os
        aplausos. As cartas mais valiosas na capa contam como achadas (a busca delas é do gerador do vídeo)."""
        times = options.get("timeline")
        chase = bool(options.get("top_cards")) and run["kind"] == "abertura"
        intro = overlay_mod.intro_seconds(settings, times, chase)
        out = overlay_mod.plan(items, duration, intro, overlay_mod.outro_seconds(settings, times), run["paid_usd"],
                               (times or {}).get("segments"))
        out["cards"] = [round(c["t"], 3) for c in items]
        out["default_intro"] = overlay_mod.intro_seconds(settings, None, chase)
        out["default_outro"] = settings.outro_seconds
        out["sounds"] = settings.card_sound_volume > 0
        if settings.celebration_volume <= 0:
            out["celebration"] = out["celebration_at"] = None
        return out

    preview_lock = threading.Lock()

    @app.get("/api/runs/{run_id}/studio/video")
    def studio_video(run_id: int):
        """A cópia leve do vídeo enviado (540p) para a prévia do Estúdio tocar a linha do tempo. A primeira vez demora o
        tempo de converter; depois fica guardada na pasta da pipeline."""
        run = run_row(run_id, write=True)
        video = settings.root / run["video"]
        if run["kind"] not in pipeline.VIDEO_KINDS or not video.is_file() or photos.is_photo(video):
            raise HTTPException(409, "Esta pipeline não tem vídeo para a prévia.")
        try:
            with preview_lock:
                path = video_mod.preview_copy(video, settings.root / run["dir"] / "previa.mp4")
        except (ValueError, SystemExit) as e:
            raise HTTPException(502, str(e)) from e
        return FileResponse(path, media_type="video/mp4", headers={"Cache-Control": "private, max-age=3600"})

    @app.get("/api/runs/{run_id}/studio/camera")
    def studio_camera_video(run_id: int):
        """A cópia leve da câmera frontal, para a prévia do Estúdio tocar junto com a do vídeo. Só o dono vê a gravação."""
        run = run_row(run_id, write=True)
        cam = json.loads(run["options"]).get("camera2")
        folder = settings.root / run["dir"]
        if not cam or not (folder / cam["file"]).is_file():
            raise HTTPException(404, "Esta pipeline não tem a câmera frontal.")
        try:
            with preview_lock:
                path = video_mod.preview_copy(folder / cam["file"], folder / "previa-camera2.mp4")
        except (ValueError, SystemExit) as e:
            raise HTTPException(502, str(e)) from e
        return FileResponse(path, media_type="video/mp4", headers={"Cache-Control": "private, max-age=3600"})

    @app.get("/api/runs/{run_id}/studio/text")
    def studio_text(run_id: int, t: float, texto: str, estilo: str = "destaque", cor: str | None = None, pos: str | None = None,
                    tamanho: int | None = None, x: float | None = None, y: float | None = None, dura: float | None = None):
        """Um texto do roteiro como peça do Estúdio: o desenho dele (sem o giro, que a página aplica) e onde ele fica no
        instante `t` do vídeo editado, em frações do quadro. O lugar "fora da carta" desvia da carta, da etiqueta e do
        painel daquele trecho, como no vídeo."""
        run = run_row(run_id, write=True)
        text = " ".join(texto.split())[:captions.MAX_CHARS]
        if not text:
            raise HTTPException(400, "Escreva o texto para ver como fica.")
        folder, video = settings.root / run["dir"], settings.root / run["video"]
        if not video.is_file() or photos.is_photo(video):
            raise HTTPException(409, "O texto aparece no Estúdio depois que as cartas forem identificadas no vídeo.")
        layout = None  # "fora da carta" precisa saber onde a carta está; sem o vídeo com overlay ainda, fica no lugar do estilo
        if (folder / "overlay.mp4").is_file():
            try:
                layout = narration.scene(narration.timeline(settings, run, folder), folder)
            except (OSError, ValueError, KeyError, RuntimeError, SystemExit, subprocess.CalledProcessError):
                pass
        screen = captions.clean({"estilo": estilo, "cor": cor, "pos": pos, "tamanho": tamanho, "x": x, "y": y, "dura": dura})
        size = probe(video).turned(json.loads(run["options"]).get("turn")).scaled(settings.output_short_side)
        img, place = captions.piece(text, screen, t, size, layout)
        buf = io.BytesIO()
        img.save(buf, "PNG")
        return {"src": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode(), **place}

    @app.get("/api/runs/{run_id}/music/preview")
    def preview_music(run_id: int, volume: int = 50, t: float = 0.0):
        """10 s do som do vídeo editado a partir de `t`, com a música no volume `volume`: ouvir antes de refazer."""
        run = run_row(run_id, write=True)
        try:
            data = narration.preview_sound(settings, run, settings.root / run["dir"], volume, t)
        except FileNotFoundError as e:
            raise HTTPException(409, str(e)) from e
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        return Response(data, media_type="audio/mp4", headers={"Cache-Control": "private, no-store"})

    @app.post("/api/runs/{run_id}/narration/new")
    def new_script(run_id: int):
        """Descarta o roteiro: a próxima narração escreve outro."""
        narration.discard_script(narrated_run(run_id))
        pipeline.mark_stale(settings, run_id, "narrate")
        return {"ok": True}

    # --- redes: YouTube, Instagram, TikTok ------------------------------------------------------

    def net_call(fn, *args, **kwargs):
        """Chama a API de uma rede traduzindo os erros para a página."""
        try:
            return fn(*args, **kwargs)
        except (youtube.NotConnected, instagram.NotConnected) as e:
            raise HTTPException(409, str(e)) from e
        except (youtube.YouTubeError, instagram.InstagramError) as e:
            raise HTTPException(502, str(e)) from e
        except OSError as e:
            raise HTTPException(502, f"Sem conexão com a rede ({e}).") from e

    @app.get("/api/youtube")
    def youtube_status():
        login = yt.of(me())
        return {**youtube.status(acct()),
                "login": {k: login[k] for k in ("user_code", "verification_url", "expires_at", "status", "error")}
                if login else None}

    @app.post("/api/youtube/client")
    def youtube_client(body: ClientBody):
        """O cliente OAuth é do app (serve para entrar e para o YouTube de todos): só o administrador troca."""
        require_admin()
        try:
            youtube.save_client(settings, body.client_id, body.client_secret)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        return youtube.status(acct())

    @app.post("/api/youtube/connect")
    def youtube_connect():
        """Pede um código ao Google; a página mostra o código e espera o usuário autorizar."""
        state = net_call(yt.start, acct())
        return {k: state[k] for k in ("user_code", "verification_url", "expires_at", "status")}

    @app.post("/api/youtube/disconnect")
    def youtube_disconnect():
        yt.forget(me())
        youtube.disconnect(acct())
        return youtube.status(acct())

    @app.get("/api/youtube/recent")
    def youtube_recent():
        """Os últimos vídeos do canal, para vincular o que foi postado pelo app."""
        return net_call(youtube.recent_uploads, acct())

    @app.get("/api/instagram")
    def instagram_status():
        return instagram.status(acct())

    @app.post("/api/instagram/token")
    def instagram_token(body: TokenBody):
        """Token gerado no painel da Meta (conta profissional testadora do app)."""
        try:
            return net_call(instagram.save_token, acct(), body.token)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e

    @app.post("/api/instagram/disconnect")
    def instagram_disconnect():
        instagram.disconnect(acct())
        return instagram.status(acct())

    def refresh_numbers(c, user_id: int, only_run: int | None = None, progress=lambda fraction, message=None: None) -> int:
        """Lê os números dos posts do usuário pela API da rede (o YouTube e o Instagram que ele conectou); devolve
        quantos leu. Recebe o usuário porque também roda em segundo plano (depois de postar, na agenda)."""
        n, us = 0, acct(user_id)
        if youtube.status(us)["connected"]:
            progress(0.1, "Lendo o YouTube")
            posts = [(r, v) for r, v in social.linked(c, "youtube", user_id) if only_run in (None, r)]
            if posts:
                found = net_call(youtube.stats, us, [v for _, v in posts])
                for run_id, vid in posts:
                    if info := found.get(vid):
                        social.save_stats(c, run_id, "youtube", info)
                        social.update_post(c, run_id, "youtube", title=info["title"], privacy=info["privacy"],
                                           published_at=info["published_at"], scheduled_at=info["scheduled_at"])
                        n += 1
        if instagram.status(us)["connected"]:
            posts = [(r, m) for r, m in social.linked(c, "instagram", user_id) if only_run in (None, r)]
            if posts:
                progress(0.5, "Lendo o Instagram")
                try:
                    instagram.refresh(us)  # renova o token de 60 dias com folga
                except (instagram.InstagramError, OSError):
                    pass
                found = net_call(instagram.stats, us, [m for _, m in posts])
                for run_id, media in posts:
                    if info := found.get(media):
                        social.save_stats(c, run_id, "instagram", info)
                        social.update_post(c, run_id, "instagram", published_at=info["published_at"])
                        n += 1
        return n

    def last_reads(c, user_id: int, only_run: int | None = None) -> list[str | None]:
        """A última leitura pela API de cada post do usuário que dá para ler (rede conectada e ID na rede);
        None = nunca lido."""
        us = acct(user_id)
        nets = [n for n, mod in (("youtube", youtube), ("instagram", instagram)) if mod.status(us)["connected"]]
        if not nets:
            return []
        return [r[0] for r in c.execute(
            "SELECT (SELECT MAX(fetched_at) FROM post_stats s WHERE s.run_id = p.run_id AND s.network = p.network"
            " AND s.manual = 0) FROM posts p JOIN runs r ON r.id = p.run_id WHERE p.post_id IS NOT NULL"
            f" AND p.network IN ({','.join('?' * len(nets))}) AND r.user_id = ? AND (? IS NULL OR p.run_id = ?)",
            (*nets, user_id, only_run, only_run))]

    @app.post("/api/social/stats")
    def social_stats(max_age: float = 0, run: int | None = None):
        """Atualiza os números dos posts pela API. Com `max_age`, só se algum post estiver com a leitura mais velha
        que isso (ou sem leitura): ler um post não deixa os outros parecendo atualizados."""
        c = con()
        if run is not None:
            run_row(run, write=True, admin=False)
        reads = last_reads(c, me(), run)
        if max_age and reads and all(r and time.time() - datetime.fromisoformat(r).timestamp() < max_age for r in reads):
            return {"updated": 0, "fresh": True}
        return {"updated": refresh_numbers(c, me(), run)}

    def opening(run_id: int):
        run = run_row(run_id, write=True, admin=False)  # postar usa as redes de quem é dono
        if run["kind"] not in pipeline.POST_KINDS:
            raise HTTPException(400, "Só aberturas de booster, registros de selados e decks têm vídeo para postar.")
        return run

    def video_of(run, variant: str) -> tuple[Path, str]:
        folder = settings.root / run["dir"]
        narrated = folder / "narrado.mp4"
        if variant == "narrado" and narrated.exists() and edited(json.loads(run["options"])):
            return narrated, "narrado"
        if not (folder / "overlay.mp4").exists():
            raise HTTPException(409, "Gere o vídeo com overlay antes de postar.")
        return folder / "overlay.mp4", "overlay"

    def publish_time(value: str | None) -> datetime | None:
        """A data de programar a publicação (ISO 8601); sem fuso, vale o do servidor."""
        if not value:
            return None
        try:
            when = datetime.fromisoformat(value).astimezone()
        except ValueError as e:
            raise HTTPException(400, "Data de publicação inválida.") from e
        if when < datetime.now().astimezone() + timedelta(minutes=5):
            raise HTTPException(400, "Escolha uma data pelo menos 5 minutos no futuro.")
        return when

    def start_instagram(run, variant: str, caption: str, base: str, scheduled: bool = False) -> None:
        """Publica o Reel em segundo plano; o Instagram baixa o vídeo pelo endereço público `base`."""
        run_id, us = run["id"], acct(run["user_id"])  # a conta do Instagram do dono da pipeline
        video, variant = video_of(run, variant)
        rel = f"{video.parent.name}/{video.name}"  # o Instagram baixa sem sessão: o link vai assinado
        video_url = f"{base}/runs/{rel}?v={int(video.stat().st_mtime)}&k={auth.sign(settings, rel)}"
        caption = f"{caption}\n\n{social.HASHTAGS['instagram']}".strip()

        def work(progress):
            c = db.connect(settings.db_path)
            try:
                media = instagram.publish_reel(us, video_url, caption, progress)
            except Exception as e:
                if scheduled:
                    social.set_schedule(c, run_id, "instagram", "failed", str(e))
                raise
            social.save_post(c, run_id, "instagram", media["id"], media.get("permalink") or "https://www.instagram.com/",
                             via="api", variant=variant, title=(media.get("caption") or "")[:120] or None,
                             privacy="public", published_at=media.get("timestamp"))
            social.unschedule(c, run_id, "instagram")
            try:
                refresh_numbers(c, run["user_id"], run_id)
            except HTTPException:
                pass

        jobs.start(run_id, "instagram", work)

    share_lock = threading.Lock()  # dois toques seguidos não preparam a mesma cópia duas vezes

    @app.get("/api/runs/{run_id}/share")
    def share_video(run_id: int, variant: str = "narrado"):
        """O vídeo para o compartilhamento do celular, abaixo do limite do Chrome do Android (acima dele, o navegador
        recusa com "Permission denied"). Só o dono: é para postar pelos apps das redes."""
        src, name = video_of(opening(run_id), variant)
        try:
            with share_lock:
                path = video_mod.share_copy(src, src.with_name(f"compartilhar-{name}.mp4"))
        except ValueError as e:
            raise HTTPException(422, str(e)) from e
        return FileResponse(path, media_type="video/mp4", headers={"Cache-Control": "private, no-store"})

    @app.post("/api/runs/{run_id}/posts/{network}")
    def post_video(run_id: int, network: str, body: PostBody, request: Request):
        """Publica pela API da rede, em segundo plano (YouTube: envio do arquivo; Instagram: o Reel pelo túnel).

        Com `publish_at`, programa: o YouTube recebe o vídeo agora e publica sozinho na data; o Instagram não
        programa pela API, então o cardline guarda o pedido e publica na hora (agenda)."""
        run = opening(run_id)
        if network not in ("youtube", "instagram"):
            raise HTTPException(400, "Pela API, só YouTube e Instagram; o TikTok é pelo app (e depois vincule o link).")
        c = con()
        if network in social.posts(c, run_id):
            raise HTTPException(409, f"Esta pipeline já tem um post no {social.NETWORKS[network]}; desvincule para postar de novo.")
        pending = social.scheduled(c, run_id).get(network)
        if pending and pending["status"] != "failed":
            raise HTTPException(409, f"Esta pipeline já tem publicação programada no {social.NETWORKS[network]} "
                                     f"({local_time(pending['publish_at'])}); cancele para mudar.")
        when = publish_time(body.publish_at)
        video, variant = video_of(run, body.variant)
        if network == "youtube":
            if body.privacy not in youtube.PRIVACY:
                raise HTTPException(400, "Visibilidade deve ser public, unlisted ou private.")
            if not body.title.strip():
                raise HTTPException(400, "O vídeo precisa de um título.")
            us = acct()
            if not youtube.status(us)["connected"]:
                raise HTTPException(409, "Conecte o canal do YouTube.")
            caption = f"{body.caption}\n\n{social.HASHTAGS['youtube']}".strip()
            tags = body.tags
            if not tags:
                folder = settings.root / run["dir"]
                scan = load_scan(folder) if (folder / "scan.json").exists() else {"cards": []}
                names = {r["code"]: r["name"] for r in c.execute("SELECT code, name FROM sets")}
                tags = social.suggestion(scan, names, settings.youtube_tags)["tags"]

            def work(progress):
                created = youtube.upload(us, video, body.title, caption, tags, body.privacy,
                                         progress=lambda f: progress(f, "Enviando o vídeo"), publish_at=when)
                c = db.connect(settings.db_path)
                status = created.get("status", {})
                social.save_post(c, run_id, "youtube", created["id"], youtube.url(created["id"]), via="api", variant=variant,
                                 title=created.get("snippet", {}).get("title"), privacy=status.get("privacyStatus"),
                                 published_at=created.get("snippet", {}).get("publishedAt"),
                                 scheduled_at=status.get("publishAt"))
                try:  # a visibilidade de verdade (projeto sem auditoria: travado como privado)
                    refresh_numbers(c, run["user_id"], run_id)
                except HTTPException:
                    pass

            try:
                jobs.start(run_id, network, work)
            except RuntimeError as e:
                raise HTTPException(409, str(e)) from e
            return {"ok": True}
        if not instagram.status(acct())["connected"]:
            raise HTTPException(409, "Conecte o Instagram (cole o token gerado no painel da Meta).")
        base = public_base(settings, request)
        if when:  # na hora, o endereço vem do public_url ou do ngrok; o de agora fica de reserva
            at = when.isoformat(timespec="seconds")
            social.schedule(c, run_id, network, at, {"caption": body.caption, "variant": variant, "base": base,
                                                     "port": request.url.port})
            return {"ok": True, "scheduled": at}
        if not base:
            raise HTTPException(409, "O Instagram baixa o vídeo de um endereço público: abra a página pelo túnel "
                                     "(ngrok) ou configure public_url no cardline.toml.")
        try:
            start_instagram(run, variant, body.caption, base)
        except RuntimeError as e:
            raise HTTPException(409, str(e)) from e
        social.unschedule(c, run_id, network)  # a programação que tinha falhado (se houver) dá lugar a este post
        return {"ok": True}

    def publish_due(now: datetime | None = None) -> None:
        """Publica o que foi programado para agora (Instagram). O que não der para publicar ainda (túnel fechado,
        Instagram desconectado) espera com o motivo e tenta de novo a cada ciclo; 1 h depois da hora, desiste."""
        now = now or datetime.now().astimezone()
        c = con()
        for s in social.due(c, now):
            run_id, network = s["run_id"], s["network"]
            if network in social.posts(c, run_id):  # postou pelo app e vinculou: não publica de novo
                social.unschedule(c, run_id, network)
                continue
            at = datetime.fromisoformat(s["publish_at"])
            if (now - at).total_seconds() > social.LATE_LIMIT:
                social.set_schedule(c, run_id, network, "failed",
                                    f"Não publicou até 1 h depois da hora marcada: {s['error']}" if s["error"] else
                                    f"O cardline estava desligado na hora marcada ({local_time(at)}).")
                continue
            req = json.loads(s["request"])
            run = c.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()  # a agenda roda sem usuário logado
            base = public_base(settings, port=req.get("port"), fallback=req.get("base"))
            problem = ("O Instagram está desconectado: conecte de novo para publicar."
                       if not instagram.status(acct(run["user_id"]))["connected"] else
                       None if base else "Sem endereço público: o túnel (ngrok) está fechado.")
            if problem:
                social.set_schedule(c, run_id, network, "waiting", problem)
                continue
            social.set_schedule(c, run_id, network, "sending")
            try:
                start_instagram(run, req["variant"], req["caption"], base, scheduled=True)
            except RuntimeError:  # outro vídeo sendo publicado: tenta no próximo ciclo
                social.set_schedule(c, run_id, network, "waiting", s["error"])
                return
            except HTTPException as e:
                social.set_schedule(c, run_id, network, "failed", e.detail)

    def agenda(stop: threading.Event) -> None:
        """A cada 30 s, publica as programações que chegaram na hora. A cada 10 min, passa pelos bichinhos: enterra
        quem morreu e avisa o dono da fome, da doença e da velhice. A cada 30 s também sai a rodada da arena, se estiver na hora
        (`pet.ROUND_EVERY`)."""
        turn = 0
        while True:
            try:
                if cards_here:
                    publish_due()
                if pets_here:  # a parte do bichinho roda só no processo onde ele mora (o aidlepets, ou o cardline de antes)
                    c, when = con(), time.time()
                    petrupture.reserve(c, when)
                    with c:
                        petrupture_live.advance(c, when)
                    petrupture.drive(c, when)  # a escalação: quem vai sozinho para a próxima frente
                    pet_reunion_mod.drive(c, when)  # e o escalado da Reunião dos Filhos, quando ela começa
                    if petrupture.settle_ready(c, when):
                        push_job.wake()
                    if turn % 20 == 0 and pet_mod.sweep(c):
                        push_job.wake()
                    elif turn % 20:
                        pet_mod.arena_round(con())
            except Exception as e:  # noqa: BLE001 - o laço não pode parar
                print(f"agenda: {e}", file=sys.stderr, flush=True)
            turn += 1
            if stop.wait(30):
                return

    app.state.publish_due = publish_due

    @app.delete("/api/runs/{run_id}/scheduled/{network}")
    def cancel_scheduled(run_id: int, network: str):
        """Cancela a publicação que o cardline faria na hora marcada (ou descarta a que falhou)."""
        run_row(run_id, write=True, admin=False)
        c = con()
        if (social.scheduled(c, run_id).get(network) or {}).get("status") == "sending":
            raise HTTPException(409, "A publicação já começou; espere terminar.")
        social.unschedule(c, run_id, network)
        return {"ok": True}

    @app.put("/api/runs/{run_id}/posts")
    def link_post(run_id: int, body: LinkBody):
        """Vincula um post já feito (YouTube, Instagram ou TikTok) a esta abertura, pelo link."""
        opening(run_id)
        found = social.detect(body.url)
        if not found:
            raise HTTPException(400, "Não reconheci o link: use o link do vídeo no YouTube, do Reel ou do TikTok.")
        network, post_id, url = found
        c, us = con(), acct()
        if network == "youtube" and youtube.status(us)["connected"]:
            info = net_call(youtube.stats, us, [post_id]).get(post_id)
            if info is None:
                raise HTTPException(404, "O YouTube não encontrou esse vídeo (ou ele é privado de outra conta).")
            social.save_post(c, run_id, network, post_id, url, via="link", title=info["title"], privacy=info["privacy"],
                             published_at=info["published_at"], scheduled_at=info["scheduled_at"])
            social.save_stats(c, run_id, network, info)
        elif network == "instagram" and instagram.status(us)["connected"]:
            media = net_call(instagram.find_media, us, post_id)  # o link traz o código; a API usa o ID da mídia
            social.save_post(c, run_id, network, media["id"] if media else None, url, via="link",
                             title=((media or {}).get("caption") or "")[:120] or None,
                             published_at=(media or {}).get("timestamp"))
            if media:
                refresh_numbers(c, me(), run_id)
        else:
            social.save_post(c, run_id, network, None if network == "instagram" else post_id, url, via="link")
        if (social.scheduled(c, run_id).get(network) or {}).get("status") != "sending":
            social.unschedule(c, run_id, network)  # já postou: a publicação programada não acontece mais
        return {"ok": True, "network": network}

    @app.patch("/api/runs/{run_id}/posts/{network}")
    def post_numbers(run_id: int, network: str, body: StatsBody):
        """Números informados à mão (o TikTok não dá os números sem a aprovação do app)."""
        run_row(run_id, write=True, admin=False)
        c = con()
        if network not in social.posts(c, run_id):
            raise HTTPException(404, "Vincule o post antes de informar os números.")
        numbers = body.model_dump()
        if all(v is None for v in numbers.values()) or any(v is not None and v < 0 for v in numbers.values()):
            raise HTTPException(400, "Informe os números (não negativos).")
        social.save_stats(c, run_id, network, numbers, manual=True)
        return {"ok": True}

    @app.delete("/api/runs/{run_id}/posts/{network}")
    def unlink_post(run_id: int, network: str):
        """Desvincula o post desta abertura (ele continua na rede)."""
        run_row(run_id, write=True, admin=False)
        c = con()
        with c:
            c.execute("DELETE FROM posts WHERE run_id = ? AND network = ?", (run_id, network))
        jobs.jobs.pop((run_id, network), None)
        return {"ok": True}

    def everything(c, uid: int) -> tuple[float, float | None]:
        """Cartas e selados da coleção somando os jogos (o antes e o depois de atualizar os preços)."""
        values = [db.collection_value(c, uid, g) for g in games.GAMES]
        sealed_values = [v[1] for v in values if v[1] is not None]
        return sum(v[0] for v in values), sum(sealed_values) if sealed_values else None

    def collection_sets(user_id: int) -> list[str]:
        return [r[0] for r in con().execute(
            "SELECT DISTINCT cards.set_code FROM collection JOIN cards ON cards.id = collection.card_id"
            " WHERE collection.user_id = ? ORDER BY 1", (user_id,))]

    @app.post("/api/prices/refresh")
    def refresh_current_prices():
        """Busca os preços de hoje dos sets da coleção; o preço na abertura de cada carta não muda."""
        try:
            return refresh_prices(settings, collection_sets(me()))
        except OSError as e:
            raise HTTPException(502, f"Não consegui buscar os preços no Lorcast ({e}).") from e

    def sealed_json(r: dict, in_trade: dict | None = None) -> dict:
        out = {**r, "value_usd": r["usd"] * r["qty"] if r["usd"] is not None else None,
               "paid_total_usd": r["paid_usd"] * r["qty"] if r["paid_usd"] is not None else None}
        if in_trade and r["id"] in in_trade:  # quantas unidades estão na negociação aberta de quem olha
            out["trade"], out["in_trade"] = in_trade[r["id"]]
        return out

    @app.get("/api/sealed")
    def sealed_list(game: str | None = None):
        """Os selados da coleção (de um jogo, ou todos), com o valor de hoje (preço de mercado × quantidade) e o pago."""
        c, me_id = con(), viewer().user.id
        in_trade = {r[0]: (r[1], r[2]) for r in c.execute(  # só as negociações de quem olha
            "SELECT i.sealed_id, t.id, COUNT(*) FROM trade_items i JOIN trades t ON t.id = i.trade_id WHERE t.status = 'open'"
            " AND ? IN (t.user_a, t.user_b) AND i.sealed_id IS NOT NULL GROUP BY i.sealed_id, t.id", (me_id,))} if me_id else {}
        out = [sealed_json(r, in_trade) for r in sealed.items(c, owner())
               if game is None or games.of_code(r["set_code"]).key == game]
        paid = [x for x in out if x["paid_total_usd"] is not None]
        return {"items": out, "qty": sum(x["qty"] for x in out),
                "value_usd": sum(x["value_usd"] or 0 for x in out),
                "paid_usd": sum(x["paid_total_usd"] for x in paid) if paid else None,
                "value_of_paid_usd": sum(x["value_usd"] or 0 for x in paid) if paid else None}

    @app.get("/api/sealed/boosters")
    def sealed_boosters(game: str | None = None):
        """Os boosters fechados da coleção (de um jogo), para escolher numa abertura."""
        return [sealed_json(r) for r in sealed.boosters(con(), me()) if game is None or games.of_code(r["set_code"]).key == game]

    @app.get("/api/sealed/booster")
    def sealed_booster(set_code: str = Query(..., alias="set")):
        """O booster avulso do set com o preço de mercado (o de agora ou o último carregado): é o valor pago de uma
        abertura criada sem ele."""
        product = sealed.market_booster(settings, con(), set_code)
        if product is None:
            raise HTTPException(404, "Esse set não tem preço de mercado do booster no TCGplayer.")
        return {"set": set_code, "name": product["name"], "usd": product["usd"]}

    @app.get("/api/sealed/products")
    def sealed_products(set_code: str = Query(..., alias="set")):
        """Os selados do set à venda no TCGplayer, com o preço de hoje."""
        try:
            return sealed.products(settings, con(), set_code)
        except LookupError as e:
            raise HTTPException(404, str(e)) from e
        except (OSError, ValueError, KeyError) as e:
            raise HTTPException(502, f"Não consegui buscar os produtos no TCGplayer ({e}).") from e

    @app.get("/api/sealed/prices")
    def sealed_prices(product: int):
        """O preço de mercado do selado em cada dia guardado (o gráfico do detalhe)."""
        return sealed.price_series(con(), product)

    @app.post("/api/sealed", status_code=201)
    def sealed_add(body: SealedBody):
        if body.qty < 1 or (body.paid is not None and body.paid < 0):
            raise HTTPException(400, "Quantidade (1 ou mais) e valor pago (não negativo) inválidos.")
        if body.paid_currency.upper() not in CURRENCIES:
            raise HTTPException(400, "Moeda deve ser USD ou BRL.")
        try:
            return {"id": sealed.add(settings, con(), body.set_code, body.product_id, body.qty, body.paid, body.paid_currency,
                                     me())}
        except LookupError as e:
            raise HTTPException(404, str(e)) from e
        except (OSError, ValueError, KeyError) as e:
            raise HTTPException(502, f"Não consegui buscar o produto no TCGplayer ({e}).") from e

    @app.patch("/api/sealed/{item_id}")
    def sealed_edit(item_id: int, body: SealedPatch):
        if (body.qty is not None and body.qty < 1) or (body.paid is not None and body.paid < 0):
            raise HTTPException(400, "Quantidade (1 ou mais) e valor pago (não negativo) inválidos.")
        if body.paid_currency and body.paid_currency.upper() not in CURRENCIES:
            raise HTTPException(400, "Moeda deve ser USD ou BRL.")
        if sealed.owner(con(), item_id) != me():
            raise HTTPException(404, "Selado não encontrado.")
        try:
            sealed.update(settings, con(), item_id, body.qty, body.paid, body.paid_currency, "paid" in body.model_fields_set)
        except LookupError as e:
            raise HTTPException(404, str(e)) from e
        return {"ok": True}

    @app.delete("/api/sealed/{item_id}")
    def sealed_remove(item_id: int):
        if sealed.owner(con(), item_id) != me():
            raise HTTPException(404, "Selado não encontrado.")
        try:
            sealed.remove(con(), item_id)
        except LookupError as e:
            raise HTTPException(404, str(e)) from e
        return {"ok": True}

    @app.get("/api/history")
    def history(game: str = "lorcana"):
        """As séries por dia das Estatísticas de um jogo: o valor da coleção e as visualizações nas redes (por dia de leitura)."""
        c = con()
        return {"value": [dict(r) for r in c.execute("SELECT day, cards_usd, sealed_usd, cards FROM user_values"
                                                     " WHERE user_id = ? AND game = ? ORDER BY day", (owner(), game))],
                "views": social.views_by_day(c, owner(), game)}

    def live_job(j: dict) -> dict:
        """A linha da atualização com o andamento de agora, se ela ainda estiver rodando."""
        if j["status"] != "running":
            return j
        for t in task_list.values():
            if t.state.get("job") == j["id"] and t.state["running"]:
                return {**j, "progress": t.state["progress"], "message": t.state["message"]}
        if j["kind"] == "sync" and sync_job.job == j["id"]:
            st = sync_job.status()
            last = [line for line in st["log"].splitlines() if line.strip()][-1:] or ["Começando"]
            return {**j, "message": last[0].strip(), "log": st["log"]}
        return j

    @app.get("/api/jobs")
    def jobs_list():
        """As atualizações disparadas na página (preços, números das redes, sincronização), da mais nova."""
        return [live_job(j) for j in job_log.recent(con(), owner())]

    @app.get("/api/jobs/{job_id}")
    def job_detail(job_id: int):
        j = job_log.get(con(), job_id, owner())
        if j is None:
            raise HTTPException(404, "Atualização não encontrada.")
        return live_job(j)

    @app.get("/api/tasks")
    def task_status():
        """As tarefas de fundo das Estatísticas: preços e números das redes."""
        return {name: dict(task(name, me()).state) for name in ("prices", "social")}

    @app.post("/api/tasks/prices")
    def start_prices():
        """Atualiza os preços de hoje em segundo plano (uma consulta à fonte do jogo por set da coleção)."""
        uid = me()  # a tarefa roda numa thread, sem o usuário da requisição
        if not plans.allows(con(), settings, viewer().user, "atualizacao"):
            raise HTTPException(429, plans.blocked("atualizacao", plans.limits(con(), settings, viewer().user)["atualizacao"]))

        def work(progress):
            c = db.connect(settings.db_path)
            before = everything(c, uid)
            names = {r["code"]: r["name"] for r in c.execute("SELECT code, name FROM sets")}
            try:
                got = refresh_prices(settings, collection_sets(uid), lambda f, m=None: progress(0.8 * f, m))
                done, skipped = got["sets"], got["skipped"]  # o set já atualizado hoje não vai de novo à fonte
            except OSError as e:
                raise RuntimeError(f"Não consegui buscar os preços agora ({e}).") from e
            note, n = "", 0
            try:  # os selados: preço do TCGplayer via tcgcsv
                n = sealed.refresh_prices(settings, c, lambda f, m=None: progress(0.8 + 0.2 * f, m), uid)
            except (OSError, ValueError, KeyError, LookupError) as e:
                note = f"; os dos selados não vieram ({e})"
            after = everything(c, uid)
            every = done + skipped
            result = {"sets": [names.get(x, x) for x in every], "sealed": n, "cards_before": before[0],
                      "cards_after": after[0], "sealed_before": before[1], "sealed_after": after[1]}
            count = f"{len(every)} {'set' if len(every) == 1 else 'sets'}"
            extra = f" e {n} {'selado' if n == 1 else 'selados'}" if n else ""
            if not done and skipped:
                return f"Os preços de hoje já estavam atualizados ({count}{extra}){note}.", result
            return (f"Preços de hoje atualizados ({count}{extra}"
                    + (f"; {len(skipped)} já estavam em dia" if skipped else "") + f"){note}.", result)

        try:
            return task("prices", uid).start(work)
        except RuntimeError as e:
            raise HTTPException(409, str(e)) from e

    @app.post("/api/tasks/social")
    def start_social(max_age: float = 0):
        """Lê os números de todos os vídeos vinculados em segundo plano. Com `max_age`, só se algum vídeo estiver
        com a leitura mais velha que isso (ou sem leitura)."""
        uid = me()
        reads = last_reads(con(), uid)
        if not reads:
            return {**task("social", uid).state, "skipped": True}
        if max_age and plans.plan(con(), settings, viewer().user) != "admin":
            return {**task("social", uid).state, "skipped": True}  # no grátis, os números só pelo botão (conta no limite)
        if not max_age and not plans.allows(con(), settings, viewer().user, "atualizacao"):
            raise HTTPException(429, plans.blocked("atualizacao", plans.limits(con(), settings, viewer().user)["atualizacao"]))
        if max_age and all(r and time.time() - datetime.fromisoformat(r).timestamp() < max_age for r in reads):
            return {**task("social", uid).state, "fresh": True}

        def work(progress):
            c = con()
            before = social.total_views(c, uid)
            n = refresh_numbers(c, uid, None, progress)
            return (f"{n} {'vídeo atualizado' if n == 1 else 'vídeos atualizados'}.",
                    {"videos": n, "views_before": before, "views_after": social.total_views(c, uid)})

        try:  # a leitura automática (ao abrir as Estatísticas) não vira linha na aba Pipelines; a do botão vira
            return task("social", uid).start(work, record=not max_age)
        except RuntimeError as e:
            raise HTTPException(409, str(e)) from e

    @app.delete("/api/runs/{run_id}")
    def delete(run_id: int):
        """Exclui a pipeline. O administrador também exclui a de outra conta, e o dono recebe um aviso."""
        run = run_row(run_id, write=True)
        try:
            pipeline.delete_run(settings, run_id)
        except LookupError as e:
            raise HTTPException(404, str(e)) from e
        except RuntimeError as e:
            raise HTTPException(409, str(e)) from e
        media_mod.purge(settings, con())  # os exemplares da pipeline saíram com a mídia deles
        if run["user_id"] not in (None, me()):
            notify.add(con(), run["user_id"], "pipeline", f"O administrador excluiu a pipeline #{run_id}.", "#/pipelines")
            push_job.wake()
        return {"ok": True}

    @app.get("/api/sets")
    def sets_list(game: str = "lorcana", q: str = ""):
        """Sets do jogo com ícone, cartas no catálogo, na coleção e se já são reconhecidos em vídeo. De Magic e Pokémon,
        os de booster e os já baixados (os outros são centenas: promos, tokens, kits...); com `q`, também os que casam com o
        texto (nome, nome em português ou código), para achar um Signature Spellbook ou um Commander e baixar."""
        find = q.strip().casefold()
        c = con()
        # as fichas ficam fora da conta do set (o total oficial dele não as tem) e aparecem à parte
        catalog, tokens = {}, {}
        for r in c.execute("SELECT set_code, rarity IS ? AS token, COUNT(*) AS n FROM cards GROUP BY set_code, token",
                           (games.TOKEN,)):
            (tokens if r["token"] else catalog)[r["set_code"]] = r["n"]
        owned = {r["set_code"]: (r["copies"], r["unique_cards"]) for r in c.execute(
            "SELECT cards.set_code, COUNT(*) AS copies, COUNT(DISTINCT collection.card_id) AS unique_cards"
            " FROM collection JOIN cards ON cards.id = collection.card_id WHERE collection.user_id = ? AND cards.rarity IS NOT ?"
            " GROUP BY cards.set_code", (owner(), games.TOKEN))}
        indexed = set(indexed_sets(settings, game))
        out = []
        for r in c.execute("SELECT * FROM sets WHERE game = ? ORDER BY released_at DESC, code", (game,)):
            if game != "lorcana" and not r["booster"] and not catalog.get(r["code"]) and not (
                    find and find in f"{r['name']} {r['name_pt'] or ''} {r['code']}".casefold()):
                continue
            icon = icon_url(r)
            copies, unique = owned.get(r["code"], (0, 0))
            out.append({"code": r["code"], "short": games.short_code(r["code"]), "name": r["name"], "name_pt": r["name_pt"],
                        "released_at": r["released_at"], "booster": set_booster(r), "icon": icon,
                        "icon_source": r["icon_source"] if icon else None, "cards": catalog.get(r["code"], 0),
                        "tokens": tokens.get(r["code"], 0),
                        "official": r["card_count"], "symbol": r["symbol"], "owned": copies, "owned_unique": unique,
                        "recognized": r["code"] in indexed})
        return out

    @app.post("/api/sets/{code}/download")
    def set_download(code: str):
        """Baixa um set de Magic ou Pokémon: cartas, preços, imagens (inglês e português) e o reconhecimento. Com outra
        sincronização rodando, entra na fila."""
        require_admin()
        if con().execute("SELECT 1 FROM sets WHERE code = ?", (code,)).fetchone() is None:
            raise HTTPException(404, "Set não encontrado; sincronize a lista de sets antes.")
        sync_job.start(me(), [code])
        return sync_job.status()

    @app.post("/api/sets/download")
    def sets_download(body: DownloadBody):
        """Baixa vários sets de Magic ou Pokémon de uma vez: um pedido só, com uma única reconstrução do índice HNSW no fim
        (um pedido por set refaz o índice a cada um: ~5 min de cada vez). Com outra sincronização rodando, entra na fila."""
        require_admin()
        codes = list(dict.fromkeys(c.strip() for c in body.codes if c.strip()))
        if not codes:
            raise HTTPException(400, "Escolha pelo menos um set.")
        known = {r["code"] for r in con().execute(f"SELECT code FROM sets WHERE code IN ({','.join('?' * len(codes))})", codes)}
        if missing := [c for c in codes if c not in known]:
            raise HTTPException(404, f"Set não encontrado: {', '.join(missing[:5])}; sincronize a lista de sets antes.")
        sync_job.start(me(), codes)
        return sync_job.status()

    @app.get("/api/sets/sync")
    def sync_status():
        return sync_job.status()

    @app.post("/api/sets/sync")
    def sync_start():
        require_admin()  # o catálogo (sets, cartas, preços) é de todos
        sync_job.start(me())
        return sync_job.status()

    @app.delete("/api/sets/sync/{job_id}")
    def sync_cancel(job_id: int):
        """Tira da fila uma sincronização que ainda não começou."""
        require_admin()
        if not sync_job.cancel(job_id):
            raise HTTPException(409, "Essa sincronização não está mais na fila.")
        return sync_job.status()

    @app.post("/api/sets/{code}/icon")
    async def set_icon(code: str, request: Request):
        require_admin()
        data = await request.body()
        if len(data) > 8 * 1024 * 1024:
            raise HTTPException(413, "Imagem grande demais (máximo 8 MB).")
        try:
            save_manual_icon(settings, code, data)
        except LookupError as e:
            raise HTTPException(404, str(e)) from e
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        return {"ok": True}

    @app.delete("/api/sets/{code}/icon")
    def unset_icon(code: str):
        require_admin()
        try:
            reset_icon(settings, code)
        except (OSError, ValueError, KeyError) as e:
            raise HTTPException(502, f"Ícone removido, mas não consegui buscar o automático ({e}).") from e
        return {"ok": True}

    # --- contas: entrar com o Google, sair, compartilhar -----------------------------------------

    logins: dict[str, dict] = {}  # entradas esperando o código ser digitado em google.com/device
    web_logins: dict[str, dict] = {}  # entradas pelo botão, esperando a volta do Google (state → verificador PKCE)
    STATE_COOKIE = "cardline_entrada"

    def user_json(u: auth.User) -> dict:
        return {"id": u.id, "email": u.email, "name": u.name, "picture": u.picture, "photo": u.photo, "handle": u.handle}

    def https(request: Request) -> bool:
        return request.headers.get("x-forwarded-proto", request.url.scheme) == "https"

    def web_ready(request: Request) -> bool:
        """O botão comum do Google: precisa do cliente web e da página aberta no endereço público, por https (o
        Google só volta para endereços cadastrados, e o IP da rede de casa não pode ser um deles)."""
        host = (request.headers.get("host") or "").split(":")[0]
        public = urllib.parse.urlparse(settings.public_url).hostname if settings.public_url else None
        return auth.web_client(settings) is not None and host == public and https(request)

    def welcome(info: dict) -> tuple[auth.User, str]:
        """Confere se a conta pode entrar e abre a sessão: o usuário e o token do cookie."""
        c = con()
        if not auth.allowed(c, settings, info["email"]):
            raise PermissionError(f"A conta {info['email']} não tem acesso a este cardline. Peça para quem cuida dele "
                                  "compartilhar a coleção com você.")
        is_new = auth.by_email(c, info["email"]) is None
        user = auth.upsert_user(c, info["email"], info["name"], info["picture"])
        if is_new:  # conta nova: o administrador fica sabendo
            boss = auth.admin(c, settings, create=False)
            if boss is not None:
                notify.new_account(c, boss.id, user.id)
                push_job.wake()
            follows.follow_official(c, settings, user)
        auth.adopt(c, settings)  # sem administrador definido, o primeiro a entrar fica com os dados de antes
        return user, auth.new_session(c, user.id)

    def with_session(resp, token: str, request: Request):
        resp.set_cookie(auth.COOKIE, token, max_age=auth.SESSION_DAYS * 86400, path="/", httponly=True,
                        samesite="lax", secure=https(request))
        return resp

    @app.get("/api/auth/me")
    def auth_me(request: Request):
        """Quem está logado (ou ninguém: a página mostra a entrada), com quem ele compartilhou e quem compartilhou
        com ele."""
        c = con()
        user = auth.request_user(c, settings, session_cookie(request.headers.get("cookie")))
        if user is None:
            public = settings.public_url if settings.public_url and auth.web_client(settings) else None
            return {"user": None, "google": youtube.client(settings) is not None, "web": web_ready(request),
                    **({"public": public} if public and not web_ready(request) else {})}
        return {"user": {**user_json(user), "public": user.public, "ranked": rankings.opt(c, user.id), **follows.counts(c, user.id)},
                "admin": auth.is_admin(c, settings, user),
                "plan": plans.plan(c, settings, user), "prefs": auth.prefs(c, user.id),
                "my_shares": share_list(c, user.id),
                "shared_with_me": [person(c, u.id) for u in auth.shared_with(c, user)]}

    @app.post("/api/auth/start")
    def auth_start():
        """Pede o código ao Google: a página mostra o código para digitar em google.com/device."""
        try:
            info = auth.start_login(settings)
        except LookupError as e:
            raise HTTPException(409, str(e)) from e
        except (RuntimeError, OSError) as e:
            raise HTTPException(502, str(e)) from e
        now = time.time()
        for key in [k for k, v in logins.items() if v["expires_at"] < now]:
            logins.pop(key)
        if len(logins) >= 50:  # a entrada é aberta: um teto para ninguém encher a memória (e o Google) de pedidos
            raise HTTPException(429, "Muitas entradas esperando o código. Tente de novo em alguns minutos.")
        login_id = uuid.uuid4().hex
        logins[login_id] = {"device_code": info["device_code"], "interval": float(info.get("interval", 5)), "next": 0.0,
                            "expires_at": now + float(info.get("expires_in", 1800))}
        return {"id": login_id, "user_code": info["user_code"],
                "verification_url": info.get("verification_url") or info.get("verification_uri"),
                "expires_at": logins[login_id]["expires_at"], "interval": logins[login_id]["interval"]}

    @app.post("/api/auth/poll")
    def auth_poll(body: LoginBody, request: Request):
        """A página pergunta se o código já foi digitado; quando foi, abre a sessão (cookie de 30 dias)."""
        pending = logins.get(body.id)
        if pending is None or pending["expires_at"] < time.time():
            logins.pop(body.id, None)
            raise HTTPException(410, "O código expirou. Peça outro.")
        if time.time() < pending["next"]:  # o Google pede um intervalo entre as consultas
            return {"status": "pending"}
        pending["next"] = time.time() + pending["interval"]
        try:
            info = auth.poll_login(settings, pending["device_code"])
        except PermissionError as e:
            logins.pop(body.id, None)
            raise HTTPException(403, str(e)) from e
        except TimeoutError as e:
            logins.pop(body.id, None)
            raise HTTPException(410, str(e)) from e
        except (RuntimeError, OSError) as e:
            raise HTTPException(502, str(e)) from e
        if info is None:
            return {"status": "pending"}
        logins.pop(body.id, None)
        try:
            user, token = welcome(info)
        except PermissionError as e:
            raise HTTPException(403, str(e)) from e
        return with_session(JSONResponse({"status": "done", "user": user_json(user)}), token, request)

    @app.get("/api/auth/google")
    def auth_google(request: Request):
        """O botão "Fazer login com o Google": vai para a escolha da conta no Google, que volta para o callback."""
        if not web_ready(request):
            raise HTTPException(404, "O botão do Google só funciona no endereço público (https); aqui, entre pelo código.")
        now = time.time()
        for key in [k for k, v in web_logins.items() if v["at"] < now - 600]:
            web_logins.pop(key)
        if len(web_logins) >= 200:
            raise HTTPException(429, "Muitas entradas em andamento. Tente de novo em alguns minutos.")
        state, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(48)
        web_logins[state] = {"verifier": verifier, "at": now}
        resp = RedirectResponse(auth.web_login_url(settings, state, verifier), 303)
        # o mesmo navegador que saiu tem de voltar: o state também fica num cookie (contra entrada forjada)
        resp.set_cookie(STATE_COOKIE, state, max_age=600, path="/api/auth/google", httponly=True, samesite="lax",
                        secure=True)
        return resp

    @app.get("/api/auth/google/callback")
    def auth_google_back(request: Request, state: str = "", code: str = "", error: str = ""):
        """A volta do Google: troca o código pela conta, abre a sessão e leva para a página."""
        def back(problem: str | None = None, done: bool = True):
            resp = RedirectResponse("/" + ("?" + urllib.parse.urlencode({"login_erro": problem}) if problem else ""), 303)
            if done:  # um retorno que não é deste navegador não atrapalha a entrada que está em andamento nele
                resp.delete_cookie(STATE_COOKIE, path="/api/auth/google")
            return resp

        if not state or request.cookies.get(STATE_COOKIE) != state:
            return back("A entrada começou em outra aba ou outro navegador. Tente de novo.", done=False)
        pending = web_logins.pop(state, None)
        if pending is None or pending["at"] < time.time() - 600:
            return back("A entrada expirou. Tente de novo.")
        if error:
            return back("O Google não autorizou a entrada." + (
                " Se o app do Google Cloud estiver em teste, a sua conta precisa estar na lista de usuários de teste."
                if error == "access_denied" else f" ({error})"))
        try:
            info = auth.finish_web_login(settings, code, pending["verifier"])
        except (RuntimeError, OSError) as e:
            return back(str(e))
        try:
            _, token = welcome(info)
        except PermissionError as e:
            return back(str(e))
        return with_session(back(), token, request)

    @app.post("/api/auth/logout")
    def auth_logout(request: Request):
        auth.end_session(con(), session_cookie(request.headers.get("cookie")))
        resp = JSONResponse({"ok": True})
        resp.delete_cookie(auth.COOKIE, path="/")
        return resp

    @app.get("/api/profiles/{handle}")
    def profile(handle: str, request: Request):
        """O perfil de um endereço (cardline.com.br/@handle): se quem abriu pode ver (é o dono, o perfil é público ou foi
        compartilhado com ele). O e-mail nunca aparece; de perfil privado, nem o nome."""
        c = con()
        owner = auth.by_handle(c, handle)
        if owner is None:
            raise HTTPException(404, "Esse perfil não existe.")
        user = auth.request_user(c, settings, session_cookie(request.headers.get("cookie")))
        can = auth.can_see(c, settings, user or auth.ANONYMOUS, owner.id)
        out = {"handle": owner.handle, "public": owner.public, "can_view": can, "own": bool(user and user.id == owner.id),
               "logged_in": user is not None,
               # seguir: o seu pedido (ok, pending ou nada) e se a pessoa segue você; os números só de quem você vê
               "follow": follows.status(c, user.id, owner.id) if user else None,
               "follows_me": bool(user and follows.status(c, owner.id, user.id) == "ok")}
        if can:
            out.update(id=owner.id, name=owner.name, picture=owner.picture, **follows.counts(c, owner.id),
                       champions=rankings.champions(settings, c, owner.id))
        return out

    @app.patch("/api/profile")
    def profile_edit(body: ProfileBody):
        """O endereço do perfil e se ele é público (qualquer um com o link vê a coleção e as pipelines, sem ações)."""
        try:
            auth.set_profile(con(), me(), body.handle, body.public, body.name, body.ranked)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        u = auth.get_user(con(), me())
        return {"handle": u.handle, "public": u.public, "name": u.name, "ranked": rankings.opt(con(), me())}

    @app.delete("/api/account")
    def account_delete(body: AccountDeleteBody):
        """Exclui a conta de quem está usando e tudo o que é dela (o menu da foto). Confirma com o endereço do perfil."""
        user = viewer().user
        if body.confirm.strip().lower().lstrip("@") != (user.handle or "").lower():
            raise HTTPException(400, "Digite o endereço do seu perfil para confirmar.")
        mine = {r[0] for r in con().execute("SELECT id FROM runs WHERE user_id = ?", (user.id,))}
        if any(rid in mine and job["status"] == "sending" for (rid, _), job in jobs.jobs.items()):
            raise HTTPException(409, "Um vídeo seu está sendo publicado: espere terminar para excluir a conta.")
        try:
            accounts.delete(settings, con(), user.id)
        except PermissionError as e:
            raise HTTPException(403, str(e)) from e
        except RuntimeError as e:
            raise HTTPException(409, str(e)) from e
        for key in [k for k, v in uploads.items() if v["user"] == user.id]:  # envios pela metade
            uploads.pop(key)["path"].unlink(missing_ok=True)
        media_mod.purge(settings, con())  # as fotos e os clipes dos exemplares dela
        storages_mod.purge(settings, con())  # e as fotos dos lugares dela
        yt.forget(user.id)
        for key in [k for k, t in task_list.items() if k[1] == user.id and not t.state["running"]]:
            task_list.pop(key)
        resp = JSONResponse({"ok": True})
        resp.delete_cookie(auth.COOKIE, path="/")
        return resp

    def page_only() -> int:
        """As rotas que só a página usa (os tokens): um token nunca cria, vê nem revoga outro."""
        v = viewer()
        if v.scope is not None:
            raise HTTPException(403, "Os tokens se gerenciam só pela página, no Perfil.")
        return v.user.id

    @app.get("/api/tokens")
    def tokens_list():
        """Os tokens de acesso de quem entrou (o nome, o escopo, a validade e o último uso; o valor nunca)."""
        return {"tokens": auth.tokens(con(), page_only()), "scopes": list(auth.TOKEN_SCOPES), "days": list(auth.TOKEN_DAYS)}

    @app.post("/api/tokens", status_code=201)
    def token_create(body: AccessTokenBody):
        """Cria um token. O valor vem só nesta resposta: o banco guarda a impressão digital dele (sha256)."""
        try:
            token, meta = auth.new_token(con(), page_only(), body.name, body.scope, body.days)
        except ValueError as e:
            raise HTTPException(400, str(e)) from e
        return {"token": token, **meta}

    @app.delete("/api/tokens/{token_id}")
    def token_revoke(token_id: int):
        """Revoga: o token para de valer na hora."""
        if not auth.revoke_token(con(), page_only(), token_id):
            raise HTTPException(404, "Token não encontrado.")
        return {"tokens": auth.tokens(con(), viewer().user.id)}

    @app.get("/api/shares")
    def shares_list():
        c, user = con(), viewer().user
        return {"mine": share_list(c, user.id), "with_me": [person(c, u.id) for u in auth.shared_with(c, user)]}

    @app.post("/api/shares")
    def share_add(body: ShareBody):
        """Deixa outro e-mail ver os seus dados (só ver: pipelines, coleção, selados e estatísticas)."""
        email = body.email.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            raise HTTPException(400, "Informe um e-mail válido.")
        if email == viewer().user.email:
            raise HTTPException(400, "Esse é o seu próprio e-mail.")
        auth.share(con(), me(), email)
        return {"mine": share_list(con(), me())}

    @app.delete("/api/shares/{email}")
    def share_remove(email: str):
        auth.unshare(con(), me(), email)
        return {"mine": share_list(con(), me())}

    @app.delete("/api/shares/user/{user_id}")
    def share_remove_user(user_id: int):
        """Para de compartilhar com uma conta que veio de uma negociação (a página não sabe o e-mail dela)."""
        auth.unshare_user(con(), me(), user_id)
        return {"mine": share_list(con(), me())}

    # --- arquivos ------------------------------------------------------------------------------

    def file_user(request: Request) -> auth.User | None:
        """Arquivos (vídeos, recortes, logos) ficam fora da API: a sessão é conferida aqui."""
        return auth.request_user(con(), settings, session_cookie(request.headers.get("cookie")))

    @app.get("/media/{name}")
    def media_file(name: str, request: Request):
        """Uma foto, um clipe ou uma miniatura de um exemplar: para quem vê a coleção do dono."""
        owner_id = media_mod.file_owner(con(), name)
        user = file_user(request) or auth.ANONYMOUS
        if owner_id is None or not auth.can_see(con(), settings, user, owner_id):
            raise HTTPException(404, "Arquivo não encontrado.")
        path = media_mod.media_dir(settings) / name
        if not path.is_file():
            raise HTTPException(404, "Arquivo não encontrado.")
        return FileResponse(path)

    @app.get("/guardados/{name}")
    def storage_photo(name: str, request: Request):
        """A foto de um lugar (fichário, caixa): para quem vê a coleção do dono."""
        owner_id = storages_mod.photo_owner(con(), name)
        user = file_user(request) or auth.ANONYMOUS
        if owner_id is None or not auth.can_see(con(), settings, user, owner_id):
            raise HTTPException(404, "Arquivo não encontrado.")
        path = storages_mod.photo_dir(settings) / name
        if not path.is_file():
            raise HTTPException(404, "Arquivo não encontrado.")
        return FileResponse(path)

    @app.get("/runs/{run_id}/{path:path}")
    def run_file(run_id: int, path: str, request: Request, k: str | None = None):
        """Arquivo de uma pipeline: para o dono e para quem ele compartilhou; o Instagram usa o link assinado."""
        row = con().execute("SELECT dir, user_id, options, video FROM runs WHERE id = ?", (run_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "Arquivo não encontrado.")
        if not auth.signed(settings, f"{run_id}/{path}", k):
            user = file_user(request) or auth.ANONYMOUS  # sem entrar: só de perfil público
            if user.id != row["user_id"] and not auth.is_admin(con(), settings, user):  # o administrador vê tudo da pipeline
                # os outros veem só o que a página mostra (o vídeo com overlay, o narrado, a capa e os recortes)
                if not (SHOWN_FILES.fullmatch(path) and auth.can_see(con(), settings, user, row["user_id"])):
                    raise HTTPException(404, "Arquivo não encontrado.")
        folder = (settings.root / row["dir"]).resolve()
        target = (folder / path).resolve()
        if not target.is_relative_to(folder) or not target.is_file():
            raise HTTPException(404, "Arquivo não encontrado.")
        return FileResponse(target)

    @app.get("/fotos/{user_id}/{name}")
    def photo_file(user_id: int, name: str):
        """A foto do perfil: aberta como a do Google, porque aparece no perfil público e nas negociações. O nome vem do
        conteúdo (não dá para adivinhar), então o arquivo não muda e fica em cache."""
        path = auth.photo_file(settings, user_id, name)
        if path is None:
            raise HTTPException(404, "Foto não encontrada.")
        return FileResponse(path, media_type="image/webp", headers={"Cache-Control": "public, max-age=31536000, immutable"})

    @app.get("/lacrados/{product_id}_{width}.webp")
    def sealed_image(product_id: int, width: int):
        """A foto de um selado sem o fundo branco do TCGplayer: catálogo público (aparece também no perfil público e
        nas negociações), guardada em cache depois da primeira vez."""
        try:
            path = sealed.image_file(settings, product_id, width)
        except (OSError, ValueError) as e:
            raise HTTPException(502, f"Não consegui buscar a foto no TCGplayer ({e}).") from e
        return FileResponse(path, media_type="image/webp", headers={"Cache-Control": "public, max-age=2592000"})

    @app.get("/logos/{name}")
    def logo_file(name: str, request: Request):
        user = file_user(request)
        path = logo.path(dataclasses.replace(settings, account=user.id), name) if user else None
        if path is None:
            raise HTTPException(404, "Logo não encontrado.")
        return FileResponse(path)
    @app.api_route("/", methods=["GET", "HEAD"])
    def home(request: Request):
        """A página de quem entrou é o endereço dele (cardline.com.br/@nome): a raiz leva para lá, e o navegador leva
        junto o resto do endereço (#/pipelines). Sem entrar, a raiz é a página de entrada."""
        user = file_user(request)
        if user is not None and user.handle:
            query = request.url.query
            return RedirectResponse(f"/@{user.handle}" + (f"?{query}" if query else ""), 302)
        return HTMLResponse(index_html(), headers={"Cache-Control": "private, no-cache"})

    @app.post("/compartilhar")
    def share_fallback():
        """O "Compartilhar" do celular entrega o vídeo ao service worker (web/sw.js), que o guarda no aparelho. Se o
        POST chegou aqui, o service worker ainda não estava ativo: o vídeo não veio, e a página avisa."""
        return RedirectResponse("/?compartilhado=erro", 303)

    @app.exception_handler(StarletteHTTPException)
    async def not_found(request: Request, exc: StarletteHTTPException):
        """O endereço que não existe: quem pede uma página (o navegador) recebe a página "não encontrada" com o 404; a API,
        os arquivos e o resto continuam com a resposta de antes (JSON)."""
        if (exc.status_code == 404 and request.method == "GET" and not request.url.path.startswith("/api/")
                and "text/html" in request.headers.get("accept", "")):
            return HTMLResponse(page_html(WEB / "naoencontrada.html"), status_code=404, headers={"Cache-Control": "no-cache"})
        return await http_exception_handler(request, exc)

    @app.get("/termos")
    def terms_page():
        """O termo de uso dos vídeos pelos perfis parceiros: a página aberta a todos e o popup da chave usam o mesmo
        arquivo."""
        return HTMLResponse(page_html(plans.TERMS), headers={"Cache-Control": "no-cache"})

    @app.get("/privacidade")
    def privacy_page():
        """A política de privacidade, aberta a todos (o Google e a Meta pedem o endereço dela)."""
        return HTMLResponse(page_html(WEB / "privacidade.html"), headers={"Cache-Control": "no-cache"})

    @app.get("/@{handle}")
    def profile_page(handle: str):
        """O endereço do perfil abre a mesma página, já dizendo de quem é (o "@" pode chegar como %40, e a página não
        pode confundir o perfil de alguém com a coleção de quem abriu)."""
        return HTMLResponse(index_html(handle.strip().lstrip("@")), headers={"Cache-Control": "no-cache"})

    def index_html(profile: str = "") -> str:
        """A página, com o perfil do endereço (`data-profile`) e, no aidlepets, o site (`data-site`): a mesma página abre
        só o bichinho, com a entrada e o título dele."""
        page, attrs = page_html(WEB / "index.html"), ""
        if profile:
            attrs += f' data-profile="{html.escape(profile, quote=True)}"'
        if not cards_here:
            attrs += ' data-site="aidlepets"'
            page = page.replace("<title>Cardline</title>", "<title>aidlepets</title>", 1)
        return page.replace("<body>", f"<body{attrs}>", 1)

    app.mount("/img", StaticFiles(directory=settings.images_dir, check_dir=False), name="img")
    (settings.cache_dir / "sets").mkdir(parents=True, exist_ok=True)
    narration.samples_dir(settings).mkdir(parents=True, exist_ok=True)
    app.mount("/vozes", StaticFiles(directory=narration.samples_dir(settings)), name="vozes")
    app.mount("/musicas", StaticFiles(directory=music_mod.ASSETS), name="musicas")  # as faixas livres (CC0) da biblioteca
    app.mount("/set-icons", StaticFiles(directory=settings.cache_dir / "sets"), name="set-icons")
    app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
    return app


def serve(settings: Settings, host: str, port: int) -> None:
    import uvicorn

    print(f"cardline em http://{'localhost' if host in ('127.0.0.1', '0.0.0.0') else host}:{port}")
    uvicorn.run(create_app(settings), host=host, port=port, log_level="warning")
