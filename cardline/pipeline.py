"""Pipeline de uma abertura: passos persistidos, com progresso, re-executáveis a partir de qualquer ponto.

Cada run tem uma pasta (`runs/<id>/`) com os artefatos dos passos:

    sets     sets.json                       acha os sets (as coleções) do vídeo ou da foto, antes de identificar as cartas
    scan     scan.json, track.json, crops/   identifica as cartas e quando cada uma aparece
    verify   scan.json → check               (opcional) confere cada carta com um modelo de visão local
    foil     scan.json → foil_score          (opcional) sugere quais cartas parecem foil (a pessoa confirma)
    prices   scan.json → price_usd           atualiza os preços do set e precifica cada carta
    commit   tabela collection (run_id)      registra as cartas na coleção, substituindo as anteriores do run
    overlay  overlay.mp4                     vídeo com os preços sobrepostos
    narrate  narrado.mp4, narracao/          (opcional) roteiro sem spoiler lido por uma voz em português

Há dois tipos: "abertura" (booster: todos os passos, com o vídeo) e "cadastro" (cartas que você já tem:
termina ao registrar na coleção, sem valor pago nem vídeo, e sem deduzir a foil pela estrutura do booster). O
cadastro também aceita uma foto no lugar do vídeo (uma página de fichário, as cartas na mesa).

Corrigir o resultado de um passo (ex.: `cardline edit` no scan) marca os seguintes como
desatualizados; executar o run de novo a partir dali refaz só o resto, e as cartas registradas
na coleção mudam junto.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import re
import shutil
import sqlite3
import sys
import threading
import time
import traceback
import uuid
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from . import auth, db, games, lists as lists_mod, music as music_mod, photo as photos, plans, storages as storages_mod
from .collection import card_uid, carry_edits, load_scan, register, save_scan, unregister
from .config import Settings
from .money import money_for, to_usd

STEPS = [
    ("sets", "Detectar coleções"),
    ("scan", "Identificar cartas"),
    ("verify", "Conferir com IA local"),
    ("foil", "Detectar foil"),
    ("prices", "Atualizar preços"),
    ("commit", "Registrar na coleção"),
    ("clips", "Clipe de cada carta"),
    ("overlay", "Gerar vídeo com overlay"),
    ("narrate", "Roteiro: voz e textos"),
]
STEP_NAMES = [name for name, _ in STEPS]
LABELS = dict(STEPS)
KINDS = {
    "abertura": ("Abertura de booster", STEP_NAMES),
    # o cadastro faz o clipe sob demanda, no exemplar (um fichário inteiro daria centenas de MB, quase sem reflexo)
    "cadastro": ("Cadastro de coleção", [n for n in STEP_NAMES if n not in ("clips", "overlay", "narrate")]),
    "lacrados": ("Registro de selados", [n for n in STEP_NAMES if n not in ("sets", "verify", "foil", "clips")]),
    # a imagem e o vídeo de um deck da aba Listas: sem vídeo enviado, as cartas vêm da lista (deckart.py)
    "deck": ("Imagem e vídeo do deck", ["scan", "prices", "overlay"]),
}
KIND_LABELS = {"lacrados": {"scan": "Identificar boosters", "prices": "Preço dos boosters", "commit": "Registrar nos selados"},
               "deck": {"scan": "Ler a lista", "prices": "Preço das cartas", "overlay": "Gerar a imagem e o vídeo"}}
# o passo que gera, na pipeline deck, pelo que a pessoa escolheu (as de antes da escolha geram os dois)
DECK_OUTPUT_LABELS = {"image": "Gerar a imagem", "video": "Gerar o vídeo", "carousel": "Gerar o carrossel"}
VIDEO_KINDS = ("abertura", "lacrados")  # os tipos que geram vídeo com overlay sobre o vídeo enviado (o Estúdio mexe nele)
POST_KINDS = (*VIDEO_KINDS, "deck")  # os que podem ir para as redes (o deck gera o vídeo dele sem vídeo enviado)


def steps_for(kind: str) -> list[str]:
    return KINDS[kind][1]


def label(kind: str, step: str, options: dict | None = None) -> str:
    """O nome do passo neste tipo de pipeline (o scan dos selados identifica boosters, não cartas). Na pipeline deck, o
    passo que gera diz o que sai (a imagem ou o vídeo), pelas `options`."""
    if kind == "deck" and step == "overlay" and options and options.get("output") in DECK_OUTPUT_LABELS:
        return DECK_OUTPUT_LABELS[options["output"]]
    return KIND_LABELS.get(kind, {}).get(step, LABELS[step])


DEFAULT_VERIFY_MODEL = "qwen3.5:4b"


class Skip(Exception):
    """O passo não se aplica a este run (ex.: overlay desligado)."""


class DuplicateVideo(Exception):
    def __init__(self, run_id: int | None, photo: bool = False):  # None: o vídeo é de outra conta (não diz qual)
        what = "Esta foto já foi processada" if photo else "Este vídeo já foi processado"
        super().__init__(f"{what} na pipeline #{run_id}." if run_id else f"{what} por outra conta.")
        self.run_id = run_id


def sha1_file(path: Path) -> str:
    h = hashlib.sha1()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def _stored_path(settings: Settings, path: Path) -> str:
    """Caminho relativo à raiz do projeto quando possível (o banco continua válido se a pasta mudar)."""
    path = path.resolve()
    try:
        return path.relative_to(settings.root).as_posix()
    except ValueError:
        return str(path)


def owner_folder(settings: Settings, user_id: int | None) -> Path:
    """As pipelines de cada conta ficam na pasta dela (runs/u<id>/); sem dono (linha de comando antiga), em runs/."""
    return settings.runs_dir / f"u{user_id}" if user_id is not None else settings.runs_dir


def run_folder(settings: Settings, run_id: int) -> Path:
    """A pasta de uma pipeline, como está no banco."""
    row = db.connect(settings.db_path).execute("SELECT dir FROM runs WHERE id = ?", (run_id,)).fetchone()
    return settings.root / row["dir"]


def move_to_owner_folders(settings: Settings) -> int:
    """As pipelines de antes das pastas por conta (runs/<id>) vão para runs/u<dono>/<id>: a pasta, o vídeo enviado
    (quando mora nela) e o caminho do vídeo no scan.json. Roda na subida do servidor, antes da fila."""
    con = db.connect(settings.db_path)
    moved = 0
    for run in con.execute("SELECT id, dir, video, user_id FROM runs WHERE user_id IS NOT NULL").fetchall():
        old = settings.root / run["dir"]
        new = owner_folder(settings, run["user_id"]) / str(run["id"])
        if not run["dir"] or old.resolve() == new.resolve() or not old.is_dir() or new.exists():
            continue
        new.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(old), new)
        old_rel, new_rel = _stored_path(settings, old), _stored_path(settings, new)
        video = run["video"]
        if video.startswith(old_rel + "/"):
            video = new_rel + video[len(old_rel):]
        scan_path = new / "scan.json"
        if scan_path.exists():
            scan = json.loads(scan_path.read_text())
            if str(scan.get("video", "")).startswith(old_rel + "/"):
                scan["video"] = new_rel + scan["video"][len(old_rel):]
                scan_path.write_text(json.dumps(scan, indent=2, ensure_ascii=False))
        with con:
            con.execute("UPDATE runs SET dir = ?, video = ? WHERE id = ?", (new_rel, video, run["id"]))
        moved += 1
    return moved


def safe_filename(name: str) -> str:
    stem, ext = os.path.splitext(Path(name).name)
    return (re.sub(r"[^\w.-]+", "_", stem).strip("._") or "video") + (ext.lower() or ".mp4")


def create_run(
    settings: Settings,
    video: Path,
    *,
    video_name: str | None = None,
    sha1: str | None = None,
    paid: float | None = None,
    paid_currency: str = "BRL",
    set_hint: str | None = None,
    overlay: bool = True,
    verify: bool | None = None,
    currency: str | None = None,
    move: bool = False,
    kind: str = "abertura",
    narration: bool = False,
    narration_mode: str | None = None,
    music: str | None = None,
    music_volume: int | None = None,
    logo: str | None = None,
    sealed: tuple[int, int] | None = None,
    user_id: int | None = None,
    game: str = "lorcana",
    hold: bool = False,
    partners: bool = False,
    partner_video: bool = False,
    colors: dict | None = None,
    layout: dict | None = None,
    timeline: dict | None = None,
    top_cards: bool = False,
    mute: bool = False,
    lists: list[int] | None = None,
    list_progress: bool = False,
    brand: bool = True,
    detect_foil: bool = False,
    more_sets: list[str] | None = None,
    video_mode: str | None = None,
    collection: bool = True,
    camera2: Path | None = None,
    camera2_offset: float = 0.0,
    camera2_name: str | None = None,
) -> int:
    """Cadastra um run na fila. Com `move`, o vídeo (um upload) passa a morar na pasta do run. Com `hold`, ele fica
    aguardando (o limite do dia do plano grátis): só entra na fila pelo `release`. `partners`: o dono autorizou o uso
    do vídeo por perfis parceiros do cardline (fixo: não muda depois). `partner_video`: o vídeo é de outra conta (liberado
    para os parceiros): as cartas não entram na coleção de quem roda. `colors`: as cores do overlay (as de
    `overlay.parse_colors`; vazio = as padrão). `layout`: o lugar das peças do vídeo mexidas no Estúdio (as de
    `overlay.parse_layout`; vazio = o padrão). `top_cards`: a capa mostra as 3 cartas mais valiosas que podem sair no
    booster (só na abertura). `mute`: o vídeo com overlay (e o narrado) sai sem o som original, só com os efeitos. `list_progress`: o vídeo da
    abertura mostra a evolução das listas quando sai uma carta nova para elas. `brand`: o logo do cardline no canto do
    vídeo (ligado por padrão; só os planos pagos tiram). `detect_foil`: depois de identificar, o passo "Detectar foil" sugere
    quais cartas parecem foil (a pessoa confirma em "Para conferir"; nos selados não há cartas). `video_mode`: como o cadastro
    em vídeo foi gravado (`scan.VIDEO_MODES`); vazio, o scan decide sozinho. `collection`: as cartas do cadastro entram na coleção
    do dono (o padrão); desligado, ficam só na pipeline e nas listas escolhidas (o deck do vídeo de outra pessoa vira a lista do
    que falta). `narration_mode`: com a narração ligada, o que o roteiro automático escreve ("voz", o padrão; "texto", só os
    textos na tela; "ambos"). `music`: a música de fundo (o id de `music.py`, já conferido para a conta), que entra no
    último passo junto com o roteiro, no volume `music_volume` (em %; o padrão, 50, não fica guardado). `camera2`: a câmera
    frontal gravada junto pelo cardline (um upload, que passa a morar na pasta do run); ela entra no vídeo com overlay como uma
    camada (`options.camera2`: no canto, por padrão), começando `camera2_offset` segundos depois do vídeo principal."""
    if kind not in KINDS:
        raise ValueError(f"Tipo de pipeline desconhecido: {kind}")
    if game not in games.GAMES:
        raise ValueError(f"Jogo desconhecido: {game}")
    photo = photos.is_photo(video)
    if photo and kind not in photos.KINDS:
        raise ValueError("A abertura precisa do vídeo: a foto vale no cadastro de coleção e nos selados.")
    if kind == "cadastro":  # sem compra e sem vídeo de saída
        paid, overlay = None, False
    if photo:  # sem vídeo, não há vídeo com overlay (nem narração, logo e cores)
        overlay = False
    if kind == "lacrados":
        verify = detect_foil = False  # a conferência com IA e a detecção de foil leem cartas
    narration = narration and overlay  # narra o vídeo com overlay
    _check_narration_mode(narration_mode)
    con = db.connect(settings.db_path)
    sha1 = sha1 or sha1_file(video)
    if user_id is None:  # linha de comando: a pipeline é do administrador
        from .auth import admin

        boss = admin(con, settings)
        user_id = boss.id if boss else None
    dup = con.execute("SELECT id, user_id FROM runs WHERE video_sha1 = ?", (sha1,)).fetchone()
    if dup:
        raise DuplicateVideo(dup["id"] if dup["user_id"] in (user_id, None) else None, photo)
    options = {
        "overlay": overlay,
        "verify": bool(settings.verify_model) if verify is None else verify,
        "currency": (currency or settings.currency).upper(),
        "narration": narration,
        "logo": logo if overlay else None,  # nome em data/logos; None = vídeo sem logo
        "partners": bool(partners),  # uso do vídeo por perfis parceiros do cardline (autorizado na criação)
    }
    if overlay and music:
        options["music"] = music  # a música de fundo, misturada no último passo
        if music_volume is not None and music_mod.volume_of(music_volume) != music_mod.VOLUME:
            options["music_volume"] = music_mod.volume_of(music_volume)
    if narration and narration_mode and narration_mode != "voz":
        options["narration_mode"] = narration_mode  # o roteiro automático escreve os textos na tela
    if overlay and colors:
        options["colors"] = colors  # fundo dos painéis, destaque e texto do overlay
    if overlay and layout:
        options["layout"] = layout  # onde ficam os logos (e, com o tempo, as outras peças), mexidos no Estúdio
    if overlay and timeline:
        options["timeline"] = timeline  # quanto duram a capa e o resumo, mexidos na linha do tempo do Estúdio
    if overlay and top_cards and kind == "abertura":
        options["top_cards"] = True  # a capa mostra as cartas mais valiosas que podem sair no booster
    if overlay and mute:
        options["mute"] = True  # sem o som original: só os efeitos (e a narração, se ligada)
    if detect_foil:
        options["detect_foil"] = True
    if video_mode and kind == "cadastro" and not photo:  # a foto não tem como ser gravada: o arquivo já diz o que é
        options["video_mode"] = _check_video_mode(video_mode)
    if more_sets and kind == "cadastro" and not set_hint:  # sets a mais, além dos que o scan acha sozinho
        options["more_sets"] = list(dict.fromkeys(more_sets))
    if overlay and not brand:
        options["brand"] = False  # sem o logo do cardline no canto (só os planos pagos; o servidor confere)
    if camera2 and overlay and kind in VIDEO_KINDS:  # a câmera frontal: o arquivo entra na pasta logo depois do INSERT
        ext = Path(camera2_name or camera2.name).suffix.lower()
        options["camera2"] = {"file": "camera2" + (ext if ext in (".webm", ".mp4", ".mov", ".mkv") else ".mp4"),
                              "offset": round(max(-5.0, min(5.0, float(camera2_offset or 0))), 3)}
    if overlay and list_progress and kind == "abertura":
        options["list_progress"] = True  # o vídeo mostra a evolução das listas quando sai uma carta nova para elas
    if not collection:  # as cartas ficam fora da coleção: só na pipeline e nas listas
        if kind != "cadastro":
            raise ValueError("Só o cadastro de coleção pode deixar as cartas fora da coleção.")
        options["collection"] = False
    if lists:  # as listas em que o cadastro põe as cartas (além de pôr na coleção)
        if kind != "cadastro":
            raise ValueError("Só o cadastro de coleção põe as cartas em listas.")
        options["lists"] = lists_mod.check_run_lists(con, user_id, game, lists)
    if partners:
        from .plans import terms_version

        options["partners_terms"] = terms_version()  # a versão do termo aceito (web/termos.html)
    if partner_video:
        options["partner_video"] = True
    if kind == "abertura" and paid is None:  # sem valor pago: o preço de mercado do booster, depois de identificar o set
        options["paid_market"] = True
    if sealed and kind == "abertura":  # booster(s) que estavam nos selados: saem do estoque (voltam se excluir)
        from .sealed import take

        item = take(con, sealed[0], sealed[1])
        options["sealed"] = {"id": item["id"], "qty": sealed[1], "name": item["name"], "set": item["set_code"]}
    paid_currency = paid_currency.upper()
    with con:
        run_id = con.execute(
            "INSERT INTO runs(kind, video, video_name, video_sha1, dir, status, paid, paid_currency, paid_usd, set_hint,"
            " options, created_at, user_id, game, released_at, queue_pos)"
            f" VALUES (?, ?, ?, ?, '', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CASE WHEN ? THEN NULL ELSE {QUEUE_END} END)",
            (kind, _stored_path(settings, video), video_name or video.name, sha1, "held" if hold else "queued", paid,
             paid_currency if paid else None, to_usd(settings, paid, paid_currency), set_hint or None, json.dumps(options),
             db.now(), user_id, game, None if hold else db.now(), hold),
        ).lastrowid
        folder = owner_folder(settings, user_id) / str(run_id)
        folder.mkdir(parents=True, exist_ok=True)
        if move:
            dest = folder / safe_filename(video_name or video.name)
            shutil.move(video, dest)
            video = dest
        if "camera2" in options:
            shutil.move(camera2, folder / options["camera2"]["file"])
        con.execute(
            "UPDATE runs SET video = ?, dir = ? WHERE id = ?",
            (_stored_path(settings, video), _stored_path(settings, folder), run_id),
        )
        con.executemany(
            "INSERT INTO run_steps(run_id, name, status) VALUES (?, ?, 'pending')", [(run_id, n) for n in steps_for(kind)]
        )
    return run_id


def create_deck_run(settings: Settings, user_id: int, list_id: int, *, currency: str | None = None, colors: dict | None = None,
                    brand: bool = True, hold: bool = False, output: str = "image", background: str | None = None,
                    style: str | None = None, template: int | str | None = None, format: str | None = None,
                    sleeve: str | None = None, carousel: dict | None = None) -> int:
    """Cadastra na fila a pipeline "deck": a imagem (a grade das cartas com a quantidade e o valor total), o vídeo (a pilha
    tirada carta a carta) ou o carrossel (`carousel` são as opções dele) de um deck da aba Listas. Não há vídeo enviado: o `video` fica vazio e o `video_sha1` é uma marca
    única (a coluna não aceita repetido). As cartas são as da lista quando a pipeline lê o deck (o passo "Ler o deck")."""
    con = db.connect(settings.db_path)
    lst = lists_mod.get(con, user_id, list_id)
    from .deckart import BACKGROUNDS, OUTPUTS

    if output not in OUTPUTS:
        raise ValueError("Escolha a imagem, o vídeo ou o carrossel.")
    if background is not None and background not in BACKGROUNDS:
        raise ValueError(f"Fundo desconhecido: {background}.")
    style, format = _deck_style(style), _deck_format(format)
    template = _deck_template(settings, con, user_id, template) if style else None
    sleeve = _deck_sleeve(sleeve) if style else None
    if not lists_mod.members(con, lst):
        raise ValueError("A lista está vazia: ponha as cartas nela antes.")
    from . import carousel as carousel_mod

    carousel = carousel_mod.clean(carousel) if output == "carousel" else None
    if carousel:
        carousel.pop("cover", None)  # a carta da capa é de um deck: não vem de outra pipeline
    options = {"overlay": True, "currency": (currency or settings.currency).upper(), "list": lst["id"], "list_name": lst["name"],
               "list_kind": lst["kind"], "output": output}
    if background:
        options["background"] = background
    if format:  # a imagem em 9:16 (sem a chave, a do feed, 3:4)
        options["format"] = format
    if style:  # o estilo realista (só o vídeo usa), no modelo escolhido (sem ele, o padrão) e na cor de sleeve escolhida
        options["style"] = style
        if template:
            options["template"] = template
        if sleeve:
            options["sleeve"] = sleeve
    if carousel:
        options["carousel"] = carousel
    if colors:
        options["colors"] = colors
    if not brand:
        options["brand"] = False
    with con:
        run_id = con.execute(
            "INSERT INTO runs(kind, video, video_name, video_sha1, dir, status, options, created_at, user_id, game, released_at, queue_pos)"
            f" VALUES ('deck', '', ?, ?, '', ?, ?, ?, ?, ?, ?, CASE WHEN ? THEN NULL ELSE {QUEUE_END} END)",
            (lst["name"], f"deck:{uuid.uuid4().hex}", "held" if hold else "queued", json.dumps(options), db.now(), user_id,
             lst["game"], None if hold else db.now(), hold),
        ).lastrowid
        folder = owner_folder(settings, user_id) / str(run_id)
        folder.mkdir(parents=True, exist_ok=True)
        con.execute("UPDATE runs SET dir = ? WHERE id = ?", (_stored_path(settings, folder), run_id))
        con.executemany("INSERT INTO run_steps(run_id, name, status) VALUES (?, ?, 'pending')",
                        [(run_id, n) for n in steps_for("deck")])
    return run_id


# --- execução ---------------------------------------------------------------------------------


# o peso de cada etapa de dentro do passo na barra dele, enquanto a pipeline não tem histórico (o tempo das execuções de antes
# do mesmo jogo e tipo vale mais): medido na bancada, a leitura do vídeo leva metade do reconhecimento
PART_WEIGHTS = {"frames": 50.0, "pile_recover": 12.0, "pile_discover": 12.0, "pile_holes": 10.0, "pile_trace": 5.0, "hd_stage": 8.0,
                "view_stage": 8.0, "pockets": 5.0, "footer_stage": 5.0, "title_check": 3.0, "title_trace": 3.0, "recheck_stage": 3.0}
PART_HISTORY = 5  # quantas execuções de antes dão o tempo de cada etapa


def part_weights(con: sqlite3.Connection, run: sqlite3.Row, step: str, keys: list[str]) -> dict[str, float]:
    """O peso de cada etapa de dentro de um passo na barra dele: a mediana do tempo que ela levou nas últimas execuções do mesmo
    jogo e tipo (as de mesma receita primeiro); sem histórico, `PART_WEIGHTS`. A barra do passo anda no ritmo do tempo, sem zerar."""
    rows = con.execute("SELECT s.parts FROM run_steps s JOIN runs r ON r.id = s.run_id WHERE s.name = ? AND s.parts IS NOT NULL"
                       " AND r.game = ? AND r.kind = ? AND r.id != ? ORDER BY r.id DESC LIMIT 40",
                       (step, run["game"], run["kind"], run["id"])).fetchall()
    history = [json.loads(r["parts"]) for r in rows]
    same = [h for h in history if [x["key"] for x in h] == keys] or history
    times: dict[str, list[float]] = {}
    for parts in same[:PART_HISTORY]:
        for x in parts:
            if x.get("status") == "done" and x.get("started_at") and x.get("finished_at"):
                took = (datetime.fromisoformat(x["finished_at"]) - datetime.fromisoformat(x["started_at"])).total_seconds()
                times.setdefault(x["key"], []).append(took)
    if not times:
        return {k: PART_WEIGHTS.get(k, 1.0) for k in keys}
    return {k: max(1.0, sorted(times[k])[len(times[k]) // 2]) if k in times else 1.0 for k in keys}


class PricesAhead:
    """Os preços de hoje dos sets da detecção, buscados na fonte enquanto as cartas são identificadas (a rede levava de 0,7 a 2
    min no fim das pilhas). Só busca: quem grava é o passo dos preços, na hora dele (`take`), e o banco muda quando mudava antes."""

    def __init__(self, settings: Settings, codes: list[str]):
        self._rows: dict[str, tuple[str, list[dict]]] = {}  # set → (quando veio, as linhas da fonte)
        self._thread = threading.Thread(target=self._fetch, args=(settings, list(dict.fromkeys(codes))), daemon=True)
        self._thread.start()

    def _fetch(self, settings: Settings, codes: list[str]) -> None:
        from .catalog import fetch_cards, prices_fresh

        con = db.connect(settings.db_path)
        try:
            for code in codes:
                try:
                    if not prices_fresh(con, code):
                        at = db.now()
                        self._rows[code] = (at, fetch_cards(con, code, langs=()))
                except Exception:  # sem rede ou a fonte fora: o passo dos preços busca de novo, como antes
                    continue
        finally:
            con.close()

    def take(self, code: str, timeout: float = 180) -> tuple[str, list[dict]] | None:
        """O que veio do set hoje, esperando a busca acabar (até `timeout`); None: o passo busca, como antes."""
        self._thread.join(timeout)
        got = self._rows.get(code)
        return got if got is not None and got[0][:10] == db.now()[:10] else None


@dataclass
class RunContext:
    """O run em execução: o passo de agora, o progresso dele no banco (a página acompanha) e as etapas de dentro do passo,
    quando ele tem (o reconhecimento avisa cada uma: `scan.Stages`)."""

    settings: Settings
    con: sqlite3.Connection
    run_id: int
    step: str = ""
    _last: float = 0.0
    resume_part: str | None = None  # a etapa de dentro do passo de onde recomeçar (o "events" de "scan:events")
    parts: list[dict] | None = None
    _weights: dict = field(default_factory=dict)
    prices_ahead: PricesAhead | None = None  # os preços dos sets buscados durante a identificação (`_scan`, `_prices`)

    @property
    def run(self) -> sqlite3.Row:
        return self.con.execute("SELECT * FROM runs WHERE id = ?", (self.run_id,)).fetchone()

    @property
    def dir(self) -> Path:
        return self.settings.root / self.run["dir"]

    @property
    def options(self) -> dict:
        return json.loads(self.run["options"])

    def progress(self, fraction: float | None, message: str) -> None:
        """Atualiza o progresso do passo no banco (a página acompanha por ele), no máximo ~3x/s. Com etapas, a fração é da
        etapa de agora (a barra dela), e a do passo soma as etapas pelo peso de cada uma: ela anda e não zera."""
        now = time.monotonic()
        if now - self._last < 0.33 and (fraction is None or fraction < 1):
            return
        self._last = now
        current = next((x for x in self.parts or [] if x["status"] == "running"), None)
        if current is not None:
            current["progress"] = None if fraction is None else round(min(1.0, max(0.0, fraction)), 4)
            current["message"] = message
        overall = self._overall() if self.parts else fraction
        with self.con:
            self.con.execute("UPDATE runs SET progress = ?, message = ? WHERE id = ?", (overall, message, self.run_id))
            if self.parts:
                self._write_parts()
        if sys.stdout.isatty():
            print(f"\r  {message}".ljust(72), end="", flush=True)

    # --- as etapas de dentro do passo (`scan.Stages`) ---

    def _overall(self) -> float:
        """A fração do passo: as etapas feitas inteiras, a de agora pela fração dela, cada uma pelo peso; as puladas não contam."""
        counted = [x for x in self.parts if x["status"] != "skipped"]
        total = sum(self._weights.get(x["key"], 1.0) for x in counted) or 1.0
        done = sum(self._weights.get(x["key"], 1.0) * (1.0 if x["status"] == "done" else (x.get("progress") or 0.0)
                                                         if x["status"] == "running" else 0.0) for x in counted)
        return round(min(1.0, done / total), 4)

    def _write_parts(self) -> None:
        self.con.execute("UPDATE run_steps SET parts = ? WHERE run_id = ? AND name = ?",
                         (json.dumps(self.parts, ensure_ascii=False), self.run_id, self.step))

    def _save_parts(self) -> None:
        with self.con:
            self._write_parts()
            self.con.execute("UPDATE runs SET progress = ? WHERE id = ?", (self._overall(), self.run_id))

    def _part(self, key: str, label: str | None = None) -> dict:
        part = next((x for x in self.parts if x["key"] == key), None)
        if part is None:  # uma etapa fora do plano (não deveria acontecer): entra no fim
            part = {"key": key, "label": label or key, "status": "pending"}
            self.parts.append(part)
        return part

    def _close(self, status: str = "done") -> None:
        for x in self.parts or []:
            if x["status"] == "running":
                x.update(status=status, finished_at=db.now(), progress=1.0 if status == "done" else x.get("progress"))

    def plan(self, items: list[tuple[str, str]]) -> None:
        self.parts = [{"key": k, "label": label, "status": "pending"} for k, label in items]
        self._weights = part_weights(self.con, self.run, self.step, [k for k, _ in items])
        self._save_parts()

    def start(self, key: str, label: str) -> None:
        if self.parts is None:
            self.parts = []
        self._close()
        self._part(key, label).update(status="running", started_at=db.now(), finished_at=None, progress=0.0, message=None)
        self._last = 0.0
        self._save_parts()

    def skip(self, key: str) -> None:
        if self.parts is not None:
            self._part(key).update(status="skipped")
            self._save_parts()

    def reuse(self, key: str) -> None:
        if self.parts is not None:
            self._part(key).update(status="done", message="da execução anterior", started_at=None, finished_at=None, progress=1.0)
            self._save_parts()

    def end(self) -> None:
        if self.parts is not None:
            self._close()
            for x in self.parts:
                if x["status"] == "pending":
                    x["status"] = "skipped"
            self._save_parts()

    def fail(self) -> None:
        """O passo falhou: a etapa de agora fica marcada (a página mostra onde parou)."""
        if self.parts is not None:
            self._close("failed")
            self._save_parts()


def _sets(ctx: RunContext) -> str:
    """O passo "Detectar coleções": acha os sets do vídeo ou da foto (ou usa os que a pessoa escolheu) e guarda em `sets.json`;
    a página já mostra os sets antes da identificação das cartas terminar, e o scan não detecta de novo."""
    from .scan import find_sets

    run = ctx.run
    hint = [s.strip() for s in run["set_hint"].split(",")] if run["set_hint"] else None
    result = find_sets(ctx.settings, ctx.settings.root / run["video"], ctx.progress, run["kind"], run["game"], hint)
    (ctx.dir / "sets.json").write_text(json.dumps(result, ensure_ascii=False))
    n = len(result["sets"])
    if not n:
        return "nenhum set achado"
    names = ", ".join(games.short_code(c) for c in result["sets"][:6]) + ("…" if n > 6 else "")
    weak = len(result["weak_sets"])
    return f"{n} {'set' if n == 1 else 'sets'}: {names}" + (f" · {weak} de leve no vídeo" if weak else "")


def _detected_sets(folder: Path, run: sqlite3.Row) -> dict | None:
    """Os sets do passo anterior, se ainda valem: a detecção automática vale sem lista escolhida, e a lista escolhida vale se for a
    mesma de quando o passo rodou. Senão (a pessoa mudou de modo depois), o scan detecta de novo."""
    path = folder / "sets.json"
    try:
        found = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    hint = run["set_hint"] or ""
    ok = (found["auto"] and not hint) or (not found["auto"] and ",".join(found["sets"]) == hint)
    return found if ok else None


def scan_inputs(settings: Settings, run: sqlite3.Row) -> dict:
    """As entradas do reconhecimento de uma pipeline (as do `scan.scan_video` e as que o estado guardado confere)."""
    options = json.loads(run["options"] or "{}")
    folder = settings.root / run["dir"]
    return {"video": settings.root / run["video"], "run_dir": folder,
            "set_codes": [c.strip() for c in run["set_hint"].split(",")] if run["set_hint"] else None, "kind": run["kind"],
            "game": run["game"], "extra_sets": options.get("more_sets"), "skip_sets": options.get("skip_sets"),
            "detected": _detected_sets(folder, run), "mode": options.get("video_mode")}


def scan_resume_points(settings: Settings, run: sqlite3.Row) -> list[tuple[str, str]]:
    """As etapas do reconhecimento de onde a pipeline pode recomeçar sem ler o vídeo de novo (o estado guardado vale): a chave e o
    nome de cada uma, na ordem da receita. Leve: não abre o estado (`resume.py`)."""
    from . import resume

    if run["kind"] not in ("abertura", "cadastro") or not run["dir"] or photos.is_photo(settings.root / run["video"]):
        return []
    given = scan_inputs(settings, run)
    fp = resume.fingerprint(given["video"], given["kind"], given["game"], given["mode"], given["set_codes"], given["extra_sets"],
                            given["skip_sets"], given["detected"])
    return resume.points(given["run_dir"], fp)


def _scan(ctx: RunContext) -> str:
    from .scan import scan_video

    run = ctx.run
    if run["kind"] == "deck":
        from .deckart import read_deck

        return read_deck(ctx.settings, ctx.con, run, ctx.dir, ctx.progress)
    if run["kind"] == "lacrados":
        from .packs import scan_video as scan_packs

        result = scan_packs(ctx.settings, ctx.settings.root / run["video"], ctx.dir, ctx.progress, run["game"])
        with ctx.con:
            ctx.con.execute("UPDATE runs SET recorded_at = ? WHERE id = ?", (result["recorded_at"], ctx.run_id))
        n = len(result["packs"])
        msg = f"{n} {'booster' if n == 1 else 'boosters'} · {len(result['sets'])} {'set' if len(result['sets']) == 1 else 'sets'}"
        unsure = len(result.get("unsure", []))
        return msg + (f" · {unsure} para conferir" if unsure else "")
    try:
        before = load_scan(ctx.dir)  # a identificação de antes: as edições dela voltam na nova
    except (OSError, ValueError):
        before = None
    given = scan_inputs(ctx.settings, run)
    known = (given["detected"] or {}).get("sets") or given["set_codes"] or []
    if known and ctx.prices_ahead is None:  # os preços dos sets já conhecidos vêm da fonte enquanto as cartas são identificadas
        ctx.prices_ahead = PricesAhead(ctx.settings, [*known, *(given["extra_sets"] or [])])
    result = scan_video(ctx.settings, given.pop("video"), given.pop("run_dir"), given.pop("set_codes"), ctx.progress, **given,
                        stages=ctx, resume=ctx.resume_part)
    kept = carry_edits(ctx.settings, ctx.dir, before) if before else 0
    with ctx.con:
        ctx.con.execute("UPDATE runs SET recorded_at = ? WHERE id = ?", (result["recorded_at"], ctx.run_id))
    now = load_scan(ctx.dir) if kept else result  # com as edições de antes
    n, size = len(now["cards"]), games.pack_size(ctx.settings, run["game"])
    msg = f"{n} cartas · set {', '.join(games.short_code(c) for c in result['sets'])}"
    msg += f" · {kept} {'edição mantida' if kept == 1 else 'edições mantidas'}" if kept else ""
    unsure = len(now.get("unsure", []))
    if unsure:
        msg += f" · {unsure} para conferir"
    elif run["kind"] == "abertura" and n % size:
        msg += f" · atenção: {n} cartas não fecham boosters de {size}"
    return msg


def _verify(ctx: RunContext) -> str:
    from .verify import Unavailable, verify

    if not ctx.options.get("verify"):
        raise Skip("desligado")
    model = ctx.settings.verify_model or DEFAULT_VERIFY_MODEL
    scan = load_scan(ctx.dir)
    try:
        warnings = verify(ctx.settings, ctx.dir, scan, model, ctx.progress)
    except Unavailable as e:
        raise Skip(str(e)) from e
    save_scan(ctx.dir, scan)
    summary = f"{model}: {len(scan['cards']) - len(warnings)} ok, {len(warnings)} para conferir"
    return "\n".join([summary, *warnings])


def _foil(ctx: RunContext) -> str:
    """Sugere quais cartas parecem foil: grava a nota de cada uma (`foil_score`) e a página mostra as altas em "Para
    conferir". Só sugere: o acabamento (e o preço) muda quando a pessoa confirma."""
    from . import foilvision

    run = ctx.run
    if not ctx.options.get("detect_foil"):
        raise Skip("desligada")
    if run["kind"] == "abertura" and run["game"] == "lorcana":
        raise Skip("o booster de Lorcana já indica a foil pela estrutura")
    scan = load_scan(ctx.dir)
    try:
        scores = foilvision.score_cards(ctx.settings.root / run["video"], scan, ctx.progress)
    except foilvision.Unavailable as e:
        raise Skip(str(e)) from e
    for c in scan["cards"]:
        note = scores.get(card_uid(c))
        if note is None:
            c.pop("foil_score", None)
        else:
            c["foil_score"] = round(note, 4)
    scan["foil_scan"] = {"model": foilvision.MODEL, "threshold": foilvision.THRESHOLD}
    save_scan(ctx.dir, scan)
    n = sum(foilvision.hint(scan, c) for c in scan["cards"])
    return f"{n} {'parece foil' if n == 1 else 'parecem foil'} · para conferir" if n else "nenhuma carta com cara de foil"


def opening_day(run: sqlite3.Row) -> str:
    """Dia da abertura (data local da gravação do vídeo; senão, de quando a pipeline foi criada)."""
    stamp = run["recorded_at"] or run["created_at"]
    try:
        return datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone().date().isoformat()
    except ValueError:
        return stamp[:10]


def _prices(ctx: RunContext) -> str:
    """Atualiza os preços de hoje do set e precifica as cartas que ainda não têm preço da abertura.

    O preço da abertura é fixado na primeira vez e não muda ao reprocessar. Uma carta que entra
    depois (trocada, inserida, foil corrigida) recebe o preço do dia da abertura, se houver histórico.
    """
    scan = load_scan(ctx.dir)
    if ctx.run["kind"] == "lacrados":
        from .sealed import price_packs

        kept, missing = price_packs(ctx.settings, ctx.con, scan, ctx.progress)
        save_scan(ctx.dir, scan)
        total = sum(p.get("price_usd") or 0 for p in scan["packs"])
        what = "selados" if any(p.get("product") for p in scan["packs"]) else "boosters"  # com caixas e kits da foto
        msg = f"{what} valiam {money_for(ctx.settings, 'USD').fmt(total)} no registro"
        if kept:
            msg += f" ({kept} com o preço do registro mantido)"
        if missing:
            msg += f" · sem preço agora para o set {', '.join(missing)}"
        return msg
    from .catalog import fetch_cards, prices_fresh

    fetched_at, offline = db.now(), []
    for code in sorted({c["set"] for c in scan["cards"]}):
        if prices_fresh(ctx.con, code):  # já buscados hoje: a fonte só muda uma vez por dia
            continue
        got = ctx.prices_ahead.take(code) if ctx.prices_ahead is not None else None  # buscados durante a identificação
        if got is None:
            ctx.progress(None, f"Buscando preços atuais do set {games.short_code(code)}")
            try:
                got = fetched_at, fetch_cards(ctx.con, code, langs=())  # só os preços
            except OSError:
                offline.append(games.short_code(code))
                continue
        with ctx.con:
            db.upsert_card_rows(ctx.con, got[1], got[0])
    day, kept = opening_day(ctx.run), 0
    for c in scan["cards"]:
        key = f"{c['card_id']}:{int(c['foil'])}"
        if c.get("price_usd") is not None and c.get("price_key", key) == key:  # sem price_key: scan antigo
            c["price_key"] = key
            kept += 1
            continue
        c["price_usd"], c["price_key"] = db.price_on(ctx.con, c["card_id"], c["foil"], day), key
    save_scan(ctx.dir, scan)
    total = sum(c["price_usd"] or 0 for c in scan["cards"])
    if ctx.run["kind"] == "deck":
        who = "a coleção" if (scan.get("deck") or {}).get("kind") == "colecao" else "o deck"
        msg = f"{who} vale {money_for(ctx.settings, 'USD').fmt(total)}"
        return msg + (f" · sem conexão: preços em cache para o set {', '.join(offline)}" if offline else "")
    moment = "no cadastro" if ctx.run["kind"] == "cadastro" else "na abertura"
    msg = f"cartas valiam {money_for(ctx.settings, 'USD').fmt(total)} {moment}"
    if kept:
        msg += f" ({kept} com o preço {'do cadastro' if ctx.run['kind'] == 'cadastro' else 'da abertura'} mantido)"
    if offline:
        msg += f" · sem conexão: preços em cache para o set {', '.join(offline)}"
    if paid := _market_paid(ctx, scan):
        msg += f" · {paid}"
    return msg


def pack_sets(cards: list[dict]) -> dict[int, str]:
    """O set de cada booster do vídeo: o mais comum entre as cartas dele."""
    return {p: Counter(c["set"] for c in cards if c["pack"] == p).most_common(1)[0][0]
            for p in sorted({c["pack"] for c in cards if c.get("pack")})}


def _market_paid(ctx: RunContext, scan: dict) -> str | None:
    """A abertura criada sem valor pago fica com o preço de mercado do booster no TCGplayer (o último carregado), um
    por booster do vídeo, na moeda da pipeline. Uma vez só: depois, o valor é como qualquer outro (editar tira a marca
    de "preço de mercado", e reprocessar não mexe nele)."""
    run, options = ctx.run, ctx.options
    if run["kind"] != "abertura" or run["paid"] is not None or not options.get("paid_market"):
        return None
    from .sealed import market_booster

    packs = pack_sets(scan["cards"])
    prices = {code: market_booster(ctx.settings, ctx.con, code) for code in set(packs.values())}
    missing = sorted(games.short_code(code) for code, product in prices.items() if product is None)
    if not packs or missing:
        return (f"sem preço de mercado do booster do set {', '.join(missing)}: o valor pago fica em branco" if missing
                else None)
    usd = sum(prices[code]["usd"] for code in packs.values())
    try:
        money = money_for(ctx.settings, options.get("currency"))
    except SystemExit:  # nunca deu para carregar a cotação do dólar: o valor fica em dólar
        money = money_for(ctx.settings, "USD")
    paid = round(money.convert(usd), 2)
    with ctx.con:
        ctx.con.execute("UPDATE runs SET paid = ?, paid_currency = ?, paid_usd = ? WHERE id = ?",
                        (paid, money.currency, usd, ctx.run_id))
    n = len(packs)
    return f"valor pago: {money.fmt(usd)}, o preço de mercado de {n} {'booster' if n == 1 else 'boosters'}"


def _commit(ctx: RunContext) -> str:
    if ctx.options.get("partner_video"):
        raise Skip("vídeo de parceiro: as cartas não são suas")
    scan = load_scan(ctx.dir)
    if ctx.run["kind"] == "lacrados":
        from .sealed import register_packs

        n = register_packs(ctx.settings, ctx.con, ctx.run_id, scan, ctx.run["paid"], ctx.run["paid_currency"])
        if any(p.get("product") for p in scan["packs"]):
            return f"{n} {'item registrado' if n == 1 else 'itens registrados'} nos selados"
        return f"{n} {'booster registrado' if n == 1 else 'boosters registrados'} nos selados"
    outside = ctx.options.get("collection") is False  # o deck de outra pessoa: só a pipeline e as listas (o que falta)
    if outside:
        if unregister(ctx.con, ctx.run_id):  # o registro estava ligado antes: as cópias dela saem da coleção
            db.record_value(ctx.con, ctx.run["user_id"])
    else:
        register(ctx.con, ctx.run_id, scan)
        storages_mod.sync_run(ctx.settings, ctx.con, ctx.run_id)  # o fichário ligado à pipeline: as páginas e as cartas novas
        db.record_value(ctx.con, ctx.run["user_id"])
    out = {r[0] for r in ctx.con.execute("SELECT scan_uid FROM collection_out WHERE run_id = ?", (ctx.run_id,))}
    gone = lists_mod.apply_run(ctx.con, ctx.run_id, [c for c in scan["cards"] if card_uid(c) not in out])
    msg = f"fora da coleção: {len(scan['cards'])} cartas só na pipeline" if outside else f"{len(scan['cards'])} cartas registradas na coleção"
    if gone:
        names = {r["id"]: r["name"] for r in ctx.con.execute("SELECT id, name FROM lists")}
        msg += " · " + ", ".join(f"{n} em “{names.get(i, '?')}”" for i, n in gone.items())
    return msg


def _clips(ctx: RunContext) -> str:
    """O clipe de cada carta registrada (clips.py): os segundos em que ela aparece, recortados nela e endireitados. Uma
    carta sem clipe (apareceu pouco) não para a pipeline; a que já tem clipe não é refeita."""
    from .clips import for_run

    if ctx.options.get("partner_video"):
        raise Skip("vídeo de parceiro: as cartas não são suas")
    if photos.is_photo(ctx.settings.root / ctx.run["video"]):
        raise Skip("foi uma foto, sem vídeo")
    made, missed = for_run(ctx.settings, ctx.con, ctx.run_id, lambda f: ctx.progress(f, "Recortando o clipe de cada carta"))
    if not made and not missed:
        return "todas as cartas já tinham o clipe"
    parts = [f"{made} {'clipe' if made == 1 else 'clipes'}"] if made else []
    if missed:
        parts.append(f"{missed} {'carta aparece' if missed == 1 else 'cartas aparecem'} pouco no vídeo, sem clipe")
    return " · ".join(parts)


def _overlay(ctx: RunContext) -> str:
    from .overlay import render, timing

    if ctx.run["kind"] == "deck":
        from .deckart import render_deck

        owner_user = auth.get_user(ctx.con, ctx.run["user_id"]) if ctx.run["user_id"] else None
        brand = bool(ctx.options.get("brand", True)) or owner_user is None or not plans.brand_removable(ctx.con, ctx.settings, owner_user)
        return render_deck(ctx.settings, ctx.con, ctx.run, ctx.dir, money_for(ctx.settings, ctx.options.get("currency")),
                           ctx.progress, brand)
    if photos.is_photo(ctx.settings.root / ctx.run["video"]):
        raise Skip("foi uma foto, sem vídeo")
    if not ctx.options.get("overlay", True):
        raise Skip("desligado")
    money = money_for(ctx.settings, ctx.options.get("currency"))
    run = ctx.run
    from . import logo

    owner = dataclasses.replace(ctx.settings, account=run["user_id"])  # o logo é o do dono da pipeline
    scan = load_scan(ctx.dir)
    owner_user = auth.get_user(ctx.con, run["user_id"]) if run["user_id"] else None
    # o logo do cardline no canto: o plano grátis não tira (nem o administrador, quando a pipeline é dele, sem escolha)
    brand = bool(ctx.options.get("brand", True)) or owner_user is None or not plans.brand_removable(ctx.con, ctx.settings, owner_user)
    list_events = None
    if ctx.options.get("list_progress") and run["kind"] == "abertura" and not ctx.options.get("partner_video"):
        # a evolução das listas: a marca de cada carta (a da pessoa, quando ela editou) e a barra de cada lista
        cards = scan["cards"]
        auto = lists_mod.run_marks(ctx.con, run["user_id"], run["game"], ctx.run_id, cards)
        finals = [c["lists"] if c.get("lists_edited") else a for c, a in zip(cards, auto)]
        list_events = lists_mod.run_progress(ctx.con, run["user_id"], run["game"], ctx.run_id, cards, finals)
        if not any(list_events):
            list_events = None
    out = render(ctx.settings, scan, ctx.dir / "overlay.mp4", money, ctx.progress, run["paid_usd"],
                 run["paid"], run["paid_currency"], logo.load(owner, ctx.options.get("logo")), ctx.options.get("colors"),
                 bool(ctx.options.get("top_cards")), bool(ctx.options.get("mute")), list_events, brand,
                 ctx.options.get("layout"), ctx.options.get("timeline"), ctx.options.get("turn"), ctx.options.get("camera2"))
    meta = timing(out)
    msg = "overlay.mp4 pronto" + (f" · capa de {meta['intro']:g}s" if meta.get("intro") else "")
    if ctx.options.get("list_progress"):
        n = sum(1 for ev in list_events or [] if ev)
        msg += (f" · {n} {'carta nova' if n == 1 else 'cartas novas'} nas listas" if n else " · nenhuma carta nova para as listas")
    if ctx.options.get("top_cards"):
        n = len(meta.get("chase") or [])
        msg += (f" · {n} {'carta mais valiosa' if n == 1 else 'cartas mais valiosas'} na capa" if n
                else " · sem as cartas mais valiosas na capa (o set não tem preços ou imagens)")
    return msg


def _narrate(ctx: RunContext) -> str:
    if not (ctx.options.get("narration") or ctx.options.get("music")):  # o roteiro ou só a música de fundo
        raise Skip("desligada")
    if not (ctx.dir / "overlay.mp4").exists():
        raise Skip("sem vídeo com overlay")
    from .narration import narrate

    return narrate(ctx.settings, ctx.run, ctx.dir, ctx.progress)


STEP_FUNCS = {"sets": _sets, "scan": _scan, "verify": _verify, "foil": _foil, "prices": _prices, "commit": _commit, "clips": _clips, "overlay": _overlay,
              "narrate": _narrate}


def _ensure_steps(settings: Settings, con: sqlite3.Connection, run_id: int, kind: str) -> None:
    """Runs criados antes de um passo existir ganham a linha dele (ex.: narrar, nas aberturas antigas). A detecção dos sets de uma
    pipeline que já identificou as cartas conta como feita junto com a identificação (o scan detecta quando falta o `sets.json`)."""
    run = con.execute("SELECT dir FROM runs WHERE id = ?", (run_id,)).fetchone()
    identified = run is not None and bool(run["dir"]) and (settings.root / run["dir"] / "scan.json").exists()
    with con:
        for n in steps_for(kind):
            if n == "sets" and identified:
                con.execute("INSERT OR IGNORE INTO run_steps(run_id, name, status, message) VALUES (?, 'sets', 'skipped',"
                            " 'feito junto com a identificação')", (run_id,))
            else:
                con.execute("INSERT OR IGNORE INTO run_steps(run_id, name, status) VALUES (?, ?, 'pending')", (run_id, n))


def first_step_to_run(con: sqlite3.Connection, run: sqlite3.Row) -> str:
    if run["resume_from"]:
        return run["resume_from"]
    done = {r["name"] for r in con.execute(
        "SELECT name FROM run_steps WHERE run_id = ? AND status IN ('done', 'skipped')", (run["id"],))}
    names = steps_for(run["kind"])
    return next((n for n in names if n not in done), names[0])


def execute(settings: Settings, run_id: int, from_step: str | None = None) -> bool:
    """Executa o run do passo `from_step` (ou de onde parou) até o fim. Devolve se terminou bem."""
    con = db.connect(settings.db_path)
    run = con.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if run is None:
        raise SystemExit(f"Pipeline #{run_id} não existe.")
    _ensure_steps(settings, con, run_id, run["kind"])
    start, _, part = (from_step or first_step_to_run(con, run)).partition(":")  # "scan:events": a etapa de dentro do passo
    names = steps_for(run["kind"])
    todo = names[names.index(start):]
    with con:
        con.execute(
            "UPDATE runs SET status = 'running', pid = ?, started_at = ?, finished_at = NULL, error = NULL,"
            " resume_from = NULL WHERE id = ?", (os.getpid(), db.now(), run_id))
        con.executemany(
            "UPDATE run_steps SET status = 'pending', message = NULL, started_at = NULL, finished_at = NULL, parts = NULL"
            " WHERE run_id = ? AND name = ?", [(run_id, n) for n in todo])
    ctx = RunContext(settings, con, run_id, resume_part=part or None)
    for name in todo:
        ctx.step, ctx._last, ctx.parts = name, 0.0, None
        if name != start:
            ctx.resume_part = None
        with con:
            con.execute("UPDATE runs SET step = ?, progress = 0, message = ? WHERE id = ?",
                        (name, label(run["kind"], name, json.loads(run["options"])), run_id))
            con.execute("UPDATE run_steps SET status = 'running', started_at = ? WHERE run_id = ? AND name = ?",
                        (db.now(), run_id, name))
        print(f"→ {label(run['kind'], name, json.loads(run['options']))}", flush=True)
        try:
            message, status = STEP_FUNCS[name](ctx), "done"
        except Skip as e:
            message, status = str(e), "skipped"
        except Exception as e:  # qualquer falha vira estado do run, para a página mostrar e permitir retomar
            ctx.fail()
            resume = resume_after_crash(settings, con, run_id, name)  # a identificação continua do último ponto guardado
            with con:
                con.execute("UPDATE run_steps SET status = 'failed', message = ?, finished_at = ?"
                            " WHERE run_id = ? AND name = ?", (str(e), db.now(), run_id, name))
                con.execute("UPDATE runs SET status = 'failed', error = ?, message = ?, resume_from = ?,"
                            " finished_at = ?, pid = NULL WHERE id = ?",
                            (traceback.format_exc(), str(e), resume, db.now(), run_id))
            print(f"\n✗ {label(run['kind'], name)}: {e}", flush=True)
            traceback.print_exc()
            return False
        with con:
            con.execute("UPDATE run_steps SET status = ?, message = ?, finished_at = ? WHERE run_id = ? AND name = ?",
                        (status, message, db.now(), run_id, name))
        print(f"\r  {'ok' if status == 'done' else 'pulado'}: {message}".ljust(72), flush=True)
    with con:
        con.execute("UPDATE runs SET status = 'done', step = NULL, progress = NULL, message = NULL, finished_at = ?,"
                    " pid = NULL WHERE id = ?", (db.now(), run_id))
    return True


# --- operações sobre runs ---------------------------------------------------------------------


def release(settings: Settings, run_id: int) -> None:
    """A pipeline que aguardava o limite do dia entra na fila (e passa a contar no limite de hoje)."""
    con = db.connect(settings.db_path)
    with con:
        if not con.execute(f"UPDATE runs SET status = 'queued', released_at = ?, queue_pos = {QUEUE_END} WHERE id = ? AND status = 'held'",
                           (db.now(), run_id)).rowcount:
            raise RuntimeError(f"A pipeline #{run_id} não está aguardando.")


# a ordem da fila: a vez de cada uma (`queue_pos`, que o Admin → Fila muda); quem entra na fila vai para o fim. As sem
# vez (de antes da migração 42) vêm primeiro, como rodavam: pela data
QUEUE_ORDER = "queue_pos, created_at, id"
QUEUE_END = "(SELECT COALESCE(MAX(queue_pos), 0) + 1 FROM runs WHERE status = 'queued')"


def queue(con: sqlite3.Connection) -> list[sqlite3.Row]:
    """As pipelines na fila (de todas as contas), na ordem em que vão rodar."""
    return con.execute(f"SELECT * FROM runs WHERE status = 'queued' ORDER BY {QUEUE_ORDER}").fetchall()


def reorder(settings: Settings, ids: list[int]) -> None:
    """Muda a ordem da fila: as pipelines de `ids` vão na frente, nessa ordem, e as outras da fila (uma que entrou
    enquanto o administrador arrastava) continuam depois, na ordem de antes."""
    con = db.connect(settings.db_path)
    with con:
        waiting = [r["id"] for r in queue(con)]
        order = [i for i in dict.fromkeys(ids) if i in waiting] + [i for i in waiting if i not in ids]
        con.executemany("UPDATE runs SET queue_pos = ? WHERE id = ? AND status = 'queued'",
                        [(n, run_id) for n, run_id in enumerate(order, 1)])


def dequeue(settings: Settings, run_id: int, reason: str) -> bool:
    """Tira a pipeline da fila sem rodar: ela fica interrompida, para continuar depois de onde ia começar."""
    con = db.connect(settings.db_path)
    with con:
        return con.execute("UPDATE runs SET status = 'interrupted', error = ?, queue_pos = NULL WHERE id = ? AND status = 'queued'",
                           (reason, run_id)).rowcount > 0


def enqueue(settings: Settings, run_id: int, from_step: str | None = None) -> None:
    """Põe o run na fila do servidor para rodar a partir de `from_step` (ou de onde parou)."""
    con = db.connect(settings.db_path)
    run = con.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if run is None:
        raise LookupError(f"Pipeline #{run_id} não existe.")
    if run["status"] == "held":
        raise RuntimeError(f"A pipeline #{run_id} aguarda o limite do dia: use \"Rodar agora\" quando ele liberar.")
    base, _, part = (from_step or "").partition(":")
    if from_step is not None and base not in steps_for(run["kind"]):
        raise ValueError(f"Passo desconhecido para esta pipeline: {from_step}")
    if part and (base != "scan" or part not in {key for key, _ in scan_resume_points(settings, run)}):
        raise ValueError("Esse ponto do reconhecimento não está guardado (o vídeo, os sets ou o jeito de gravar mudaram): "
                         "rode a identificação inteira.")
    if run["status"] in ("queued", "running"):
        raise RuntimeError(f"A pipeline #{run_id} já está na fila ou rodando.")
    with con:
        con.execute(f"UPDATE runs SET status = 'queued', resume_from = ?, error = NULL, queue_pos = {QUEUE_END} WHERE id = ?",
                    (from_step or first_step_to_run(con, run), run_id))


def mark_stale(settings: Settings, run_id: int, from_step: str) -> None:
    """Depois de uma correção, os passos a partir de `from_step` precisam rodar de novo."""
    con = db.connect(settings.db_path)
    run = con.execute("SELECT kind, resume_from FROM runs WHERE id = ?", (run_id,)).fetchone()
    names = steps_for(run["kind"])
    if from_step not in names:
        return
    _ensure_steps(settings, con, run_id, run["kind"])
    before = (run["resume_from"] or "").partition(":")[0]
    if before in names and names.index(before) < names.index(from_step):
        from_step = run["resume_from"]  # já havia uma correção antes: continua de lá, senão ela se perde
    with con:
        con.executemany(
            "UPDATE run_steps SET status = 'stale' WHERE run_id = ? AND name = ? AND status != 'pending'",
            [(run_id, n) for n in names[names.index(from_step.partition(":")[0]):]],
        )
        con.execute("UPDATE runs SET status = 'stale', resume_from = ? WHERE id = ?"
                    " AND status NOT IN ('queued', 'running', 'held')",  # a que aguarda o limite continua aguardando
                    (from_step, run_id))


def update_sets(settings: Settings, run_id: int, codes: list[str]) -> None:
    """Os sets em que o scan procura as cartas (vazio: ele acha sozinho). Muda o `set_hint` e marca para identificar
    de novo: ao reprocessar, as cartas saem de novo do vídeo, e as correções feitas nelas se perdem."""
    from .index import indexed_sets

    con = db.connect(settings.db_path)
    run = con.execute("SELECT kind, game, status, set_hint FROM runs WHERE id = ?", (run_id,)).fetchone()
    if run is None:
        raise LookupError(f"Pipeline #{run_id} não existe.")
    if run["kind"] == "lacrados":
        raise ValueError("O registro de selados reconhece os boosters de todos os sets.")
    if run["status"] in ("queued", "running"):
        raise RuntimeError("A pipeline está rodando; espere terminar para mudar os sets.")
    codes = list(dict.fromkeys(c.strip() for c in codes if c.strip()))
    if run["kind"] == "abertura" and len(codes) > 1:
        raise ValueError("Uma abertura procura as cartas num set só, o do booster.")
    missing = [c for c in codes if c not in indexed_sets(settings, run["game"])]
    if missing:
        raise ValueError(f"Set {', '.join(missing)} não é reconhecido em vídeo: baixe o set antes.")
    hint = ",".join(codes) or None
    if hint == run["set_hint"]:
        return
    with con:
        con.execute("UPDATE runs SET set_hint = ? WHERE id = ?", (hint, run_id))
    mark_stale(settings, run_id, "scan")


def update_scan_sets(settings: Settings, run_id: int, auto: bool, sets: list[str], more: list[str], skip: list[str]) -> None:
    """Os sets do cadastro, de uma vez (o editor de sets da página). `auto`: o scan acha os sets pelo vídeo; os `more` entram
    a mais e os `skip` (achados sozinhos) saem. Sem `auto`, vale só a lista `sets` (o scan procura só neles)."""
    from .index import indexed_sets

    con = db.connect(settings.db_path)
    run = con.execute("SELECT kind, game, status, set_hint, options FROM runs WHERE id = ?", (run_id,)).fetchone()
    if run is None:
        raise LookupError(f"Pipeline #{run_id} não existe.")
    if run["kind"] != "cadastro":
        raise ValueError("Só o cadastro de coleção procura as cartas em vários sets.")
    if run["status"] in ("queued", "running"):
        raise RuntimeError("A pipeline está rodando; espere terminar para mudar os sets.")
    clean = lambda codes: list(dict.fromkeys(c.strip() for c in codes if c.strip()))  # noqa: E731
    sets, more, skip = clean(sets), clean(more), clean(skip)
    have = set(indexed_sets(settings, run["game"]))
    if missing := [c for c in [*sets, *more] if c not in have]:
        raise ValueError(f"Set {', '.join(missing)} não é reconhecido em vídeo: baixe o set antes.")
    if not auto and not sets:
        raise ValueError("Escolha pelo menos um set, ou deixe o automático ligado.")
    options = json.loads(run["options"])
    hint = None if auto else ",".join(sets)
    for key, codes in (("more_sets", more if auto else []), ("skip_sets", skip if auto else [])):
        if codes:
            options[key] = codes
        else:
            options.pop(key, None)
    if hint == run["set_hint"] and options == json.loads(run["options"]):
        return
    with con:
        con.execute("UPDATE runs SET set_hint = ?, options = ? WHERE id = ?", (hint, json.dumps(options), run_id))
    mark_stale(settings, run_id, "scan")


def update_more_sets(settings: Settings, run_id: int, codes: list[str]) -> None:
    """Sets a mais, além dos que o scan acha sozinho (vazio tira): quem inclui um set que apareceu de leve não fixa a lista
    de sets (o scan continua procurando os outros). Marca para identificar de novo, como `update_sets`."""
    from .index import indexed_sets

    con = db.connect(settings.db_path)
    run = con.execute("SELECT kind, game, status, options FROM runs WHERE id = ?", (run_id,)).fetchone()
    if run is None:
        raise LookupError(f"Pipeline #{run_id} não existe.")
    if run["kind"] != "cadastro":
        raise ValueError("Só o cadastro de coleção procura as cartas em vários sets.")
    if run["status"] in ("queued", "running"):
        raise RuntimeError("A pipeline está rodando; espere terminar para mudar os sets.")
    codes = list(dict.fromkeys(c.strip() for c in codes if c.strip()))
    missing = [c for c in codes if c not in indexed_sets(settings, run["game"])]
    if missing:
        raise ValueError(f"Set {', '.join(missing)} não é reconhecido em vídeo: baixe o set antes.")
    options = json.loads(run["options"])
    if options.get("more_sets", []) == codes:
        return
    if codes:
        options["more_sets"] = codes
    else:
        options.pop("more_sets", None)
    with con:
        con.execute("UPDATE runs SET options = ? WHERE id = ?", (json.dumps(options), run_id))
    mark_stale(settings, run_id, "scan")


def _check_video_mode(mode: str) -> str:
    from .scan import VIDEO_MODES

    if mode not in VIDEO_MODES:
        raise ValueError(f"Modo de gravação deve ser pilha, mesa ou fichário (recebi {mode}).")
    return mode


def update_video_mode(settings: Settings, run_id: int, mode: str | None) -> None:
    """Como o cadastro em vídeo foi gravado (pilha, mesa ou fichário; vazio: o scan decide). Deixa para identificar as cartas
    de novo, como a troca de sets."""
    con = db.connect(settings.db_path)
    run = con.execute("SELECT kind, status, video, options FROM runs WHERE id = ?", (run_id,)).fetchone()
    if run is None:
        raise LookupError(f"Pipeline #{run_id} não existe.")
    if run["kind"] != "cadastro":
        raise ValueError("Só o cadastro de coleção tem modo de gravação.")
    if photos.is_photo(settings.root / run["video"]):
        raise ValueError("A foto não tem modo de gravação.")
    if run["status"] in ("queued", "running"):
        raise RuntimeError("A pipeline está rodando; espere terminar para mudar o modo de gravação.")
    mode = _check_video_mode(mode) if mode else None
    options = json.loads(run["options"])
    if options.get("video_mode") == mode:
        return
    if mode:
        options["video_mode"] = mode
    else:
        options.pop("video_mode", None)
    with con:
        con.execute("UPDATE runs SET options = ? WHERE id = ?", (json.dumps(options), run_id))
    mark_stale(settings, run_id, "scan")


def update_lists(settings: Settings, run_id: int, ids: list[int]) -> None:
    """As listas em que o cadastro põe as cartas. Se ele já registrou, fica para reprocessar: as cartas saem das listas
    antigas e entram nas novas."""
    con = db.connect(settings.db_path)
    run = con.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if run is None:
        raise LookupError(f"Pipeline #{run_id} não existe.")
    if run["kind"] != "cadastro":
        raise ValueError("Só o cadastro de coleção põe as cartas em listas.")
    if run["status"] in ("queued", "running"):
        raise RuntimeError("A pipeline está rodando; espere terminar para mudar as listas.")
    ids = lists_mod.check_run_lists(con, run["user_id"], run["game"], ids)
    options = json.loads(run["options"])
    if options.get("lists", []) == ids:
        return
    if ids:
        options["lists"] = ids
    else:
        options.pop("lists", None)
    with con:
        con.execute("UPDATE runs SET options = ? WHERE id = ?", (json.dumps(options), run_id))
    step = con.execute("SELECT status FROM run_steps WHERE run_id = ? AND name = 'commit'", (run_id,)).fetchone()
    if step and step["status"] in ("done", "stale"):
        mark_stale(settings, run_id, "commit")


def update_collection(settings: Settings, run_id: int, enabled: bool) -> None:
    """Liga ou desliga o registro das cartas do cadastro na coleção. Se ele já registrou, fica para reprocessar: desligado, as
    cartas saem da coleção e ficam só na pipeline e nas listas; ligado, voltam."""
    con = db.connect(settings.db_path)
    run = con.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if run is None:
        raise LookupError(f"Pipeline #{run_id} não existe.")
    if run["kind"] != "cadastro":
        raise ValueError("Só o cadastro de coleção pode deixar as cartas fora da coleção.")
    if run["status"] in ("queued", "running"):
        raise RuntimeError("A pipeline está rodando; espere terminar para mudar o registro na coleção.")
    options = json.loads(run["options"])
    if (options.get("collection") is not False) == enabled:
        return
    if enabled:
        options.pop("collection", None)
    else:
        options["collection"] = False
    with con:
        con.execute("UPDATE runs SET options = ? WHERE id = ?", (json.dumps(options), run_id))
    step = con.execute("SELECT status FROM run_steps WHERE run_id = ? AND name = 'commit'", (run_id,)).fetchone()
    if step and step["status"] in ("done", "stale"):
        mark_stale(settings, run_id, "commit")


def update_paid(settings: Settings, run_id: int, paid: float | None, currency: str) -> None:
    con = db.connect(settings.db_path)
    run = con.execute("SELECT kind, options FROM runs WHERE id = ?", (run_id,)).fetchone()
    kind = run["kind"]
    if kind not in VIDEO_KINDS:
        raise ValueError("Cadastro de coleção não tem valor pago.")
    options = json.loads(run["options"])
    options.pop("paid_market", None)  # o valor agora é o informado (vazio fica vazio, sem voltar ao preço de mercado)
    with con:
        con.execute("UPDATE runs SET paid = ?, paid_currency = ?, paid_usd = ?, options = ? WHERE id = ?",
                    (paid, currency.upper() if paid else None, to_usd(settings, paid, currency), json.dumps(options),
                     run_id))
    if kind == "lacrados":  # o pago de cada booster registrado (dividido igualmente) muda ao reprocessar
        if con.execute("SELECT status FROM run_steps WHERE run_id = ? AND name = 'commit'", (run_id,)).fetchone()[0] == "done":
            mark_stale(settings, run_id, "commit")
        return
    # o resumo do vídeo mostra o valor pago
    if con.execute("SELECT status FROM run_steps WHERE run_id = ? AND name = 'overlay'", (run_id,)).fetchone()[0] == "done":
        mark_stale(settings, run_id, "overlay")


def update_logo(settings: Settings, run_id: int, name: str | None) -> None:
    """Põe, troca ou tira o logo do vídeo com overlay; o vídeo fica desatualizado até reprocessar."""
    con = db.connect(settings.db_path)
    run = con.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if run is None:
        raise LookupError(f"Pipeline #{run_id} não existe.")
    if run["status"] in ("queued", "running"):
        raise RuntimeError("A pipeline está rodando; espere terminar para mudar o logo.")
    if run["kind"] not in VIDEO_KINDS:
        raise ValueError("Cadastro de coleção não gera vídeo.")
    options = json.loads(run["options"])
    if options.get("logo") == name:
        return
    options["logo"] = name
    with con:
        con.execute("UPDATE runs SET options = ? WHERE id = ?", (json.dumps(options), run_id))
    mark_stale(settings, run_id, "overlay")


def update_overlay_currency(settings: Settings, run_id: int, currency: str) -> None:
    """Muda a moeda do vídeo com overlay; o vídeo fica desatualizado até reprocessar."""
    con = db.connect(settings.db_path)
    run = con.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if run is None:
        raise LookupError(f"Pipeline #{run_id} não existe.")
    if run["status"] in ("queued", "running"):
        raise RuntimeError("A pipeline está rodando; espere terminar para mudar a moeda do vídeo.")
    if run["kind"] not in VIDEO_KINDS:
        raise ValueError("Cadastro de coleção não gera vídeo.")
    options = json.loads(run["options"])
    if options.get("currency") == currency:
        return
    options["currency"] = currency
    with con:
        con.execute("UPDATE runs SET options = ? WHERE id = ?", (json.dumps(options), run_id))
    step = con.execute("SELECT status FROM run_steps WHERE run_id = ? AND name = 'overlay'", (run_id,)).fetchone()
    if step and step["status"] in ("done", "stale"):
        mark_stale(settings, run_id, "overlay")


def update_video_option(settings: Settings, run_id: int, key: str, value) -> None:
    """Muda uma opção do vídeo com overlay (as cores, por exemplo; None tira): o vídeo fica desatualizado até
    reprocessar."""
    con = db.connect(settings.db_path)
    run = con.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if run is None:
        raise LookupError(f"Pipeline #{run_id} não existe.")
    if run["status"] in ("queued", "running"):
        raise RuntimeError("A pipeline está rodando; espere terminar para mudar o vídeo.")
    if run["kind"] not in VIDEO_KINDS:
        raise ValueError("Cadastro de coleção não gera vídeo.")
    options = json.loads(run["options"])
    if options.get(key) == value:
        return
    if value is None:
        options.pop(key, None)
    else:
        options[key] = value
    with con:
        con.execute("UPDATE runs SET options = ? WHERE id = ?", (json.dumps(options), run_id))
    step = con.execute("SELECT status FROM run_steps WHERE run_id = ? AND name = 'overlay'", (run_id,)).fetchone()
    if step and step["status"] in ("done", "stale"):
        mark_stale(settings, run_id, "overlay")


def _deck_style(style: str | None) -> str | None:
    from .deckart import STYLES

    if style in (None, "", "desenho"):
        return None
    if style not in STYLES:
        raise ValueError(f"Estilo desconhecido: {style} (use desenho ou realista).")
    return style


def _deck_template(settings: Settings, con, user_id: int, template: int | str | None) -> int | str | None:
    """O modelo do vídeo realista ("m3", um modelo em chroma key, ou o número da pipeline de uma filmagem base): um dos que
    a conta pode usar; None é o padrão."""
    from .deckart import template_id, video_models

    template = template_id(template)
    if template is None:
        return None
    if template not in {m["id"] for m in video_models(settings, con, user_id)}:
        raise ValueError("Esse modelo do vídeo realista não existe mais: escolha outro.")
    return template


def _deck_sleeve(sleeve: str | None) -> str | None:
    """A cor da sleeve do vídeo realista (#RRGGBB); vazia é a padrão (a preta)."""
    if not sleeve:
        return None
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", sleeve):
        raise ValueError("A cor da sleeve vai como #RRGGBB.")
    return sleeve.upper()


def _deck_format(fmt: str | None) -> str | None:
    """A proporção da imagem: None é a do feed (3:4, o padrão, sem a chave nas opções)."""
    from .deckart import FORMATS

    if fmt in (None, "", "feed"):
        return None
    if fmt not in FORMATS:
        raise ValueError(f"Proporção desconhecida: {fmt} (use feed ou stories).")
    return fmt


def update_base(settings: Settings, run_id: int, on: bool | None = None, name: str | None = None, private: bool | None = None,
                crop: list | None = None) -> None:
    """A filmagem base do vídeo realista (um modelo): marca ou desmarca o cadastro em pilha em vídeo (`on`), dá o nome que
    a página mostra (`name`), deixa só para o administrador (`private`: a filmagem de outra pessoa, para testar) e
    recorta a parte que aparece (`crop`, [x0, y0, x1, y1] em fração do vídeo: sem os botões de uma gravação de tela).
    Desmarcar ou mudar o recorte apaga a base preparada; marcar não prepara nada (a primeira exportação prepara)."""
    from . import plate

    con = db.connect(settings.db_path)
    run = con.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if run is None:
        raise LookupError(f"Pipeline #{run_id} não existe.")
    folder = settings.root / run["dir"]
    if run["kind"] != "cadastro" or not run["video"] or not (folder / "track.json").exists():
        raise ValueError("A filmagem base é um cadastro em pilha em vídeo, já lido (com o rastro das cartas).")
    options = json.loads(run["options"])
    before = dict(options)
    if on is not None:
        if on:
            options["base"] = True
        else:
            for k in ("base", "base_name", "base_private", "base_crop"):
                options.pop(k, None)
    if name is not None:
        name = " ".join(name.split())[:40]
        if name:
            options["base_name"] = name
        else:
            options.pop("base_name", None)
    if private is not None:
        if private:
            options["base_private"] = True
        else:
            options.pop("base_private", None)
    if crop is not None:
        if crop:
            box = [float(x) for x in crop]
            if len(box) != 4 or not (0 <= box[0] < box[2] <= 1 and 0 <= box[1] < box[3] <= 1) or box[2] - box[0] < 0.3 or box[3] - box[1] < 0.3:
                raise ValueError("O recorte vai como [x0, y0, x1, y1], em fração do vídeo, com pelo menos 30% de cada lado.")
            options["base_crop"] = [round(x, 4) for x in box]
        else:
            options.pop("base_crop", None)
    if options == before:
        return
    with con:
        con.execute("UPDATE runs SET options = ? WHERE id = ?", (json.dumps(options), run_id))
    if not options.get("base") or options.get("base_crop") != before.get("base_crop"):
        plate.clear(settings, run)


def update_deck_option(settings: Settings, run_id: int, key: str, value) -> None:
    """Na pipeline deck, muda o que ela gera (`output`: a imagem, o vídeo ou o carrossel), a proporção da imagem
    (`format`), o fundo (`background`), o estilo do vídeo (`style`), o modelo do realista (`template`), a cor da sleeve
    (`sleeve`) ou as opções do carrossel (`carousel`, `carousel.clean`); a imagem (ou o vídeo) fica desatualizada até
    gerar de novo."""
    from .deckart import BACKGROUNDS, OUTPUTS

    con = db.connect(settings.db_path)
    run = con.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if run is None:
        raise LookupError(f"Pipeline #{run_id} não existe.")
    if run["kind"] != "deck":
        raise ValueError("Só a exportação de uma lista escolhe a imagem ou o vídeo e o fundo.")
    if run["status"] in ("queued", "running"):
        raise RuntimeError("A pipeline está rodando; espere terminar para mudar.")
    if key == "output" and value not in OUTPUTS:
        raise ValueError("Escolha a imagem, o vídeo ou o carrossel.")
    if key == "background":
        if value not in BACKGROUNDS:
            raise ValueError(f"Fundo desconhecido: {value}.")
    if key == "style":
        value = _deck_style(value)
    if key == "template":
        value = _deck_template(settings, con, run["user_id"], value)
    if key == "sleeve":
        value = _deck_sleeve(value)
    if key == "format":
        value = _deck_format(value)
    if key == "carousel":
        from .carousel import clean

        value = clean(value)
    options = json.loads(run["options"])
    if options.get(key) == value:
        return
    if value is None:
        options.pop(key, None)
    else:
        options[key] = value
    with con:
        con.execute("UPDATE runs SET options = ? WHERE id = ?", (json.dumps(options), run_id))
    step = con.execute("SELECT status FROM run_steps WHERE run_id = ? AND name = 'overlay'", (run_id,)).fetchone()
    if step and step["status"] in ("done", "stale"):
        mark_stale(settings, run_id, "overlay")


def _check_narration_mode(mode: str | None) -> None:
    from .narration import MODES

    if mode is not None and mode not in MODES:
        raise ValueError(f"Modo de narração desconhecido: {mode} (use {', '.join(MODES)}).")


def update_narration(settings: Settings, run_id: int, enabled: bool, mode: str | None = None) -> None:
    """Liga ou desliga a narração (a edição do vídeo: voz, textos na tela) e, com `mode`, troca o que o roteiro automático
    escreve. Ligar ou trocar o modo deixa o passo pendente; desligar apaga o vídeo narrado."""
    _check_narration_mode(mode)
    con = db.connect(settings.db_path)
    run = con.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if run is None:
        raise LookupError(f"Pipeline #{run_id} não existe.")
    if run["status"] in ("queued", "running"):
        raise RuntimeError("A pipeline está rodando; espere terminar para mudar a narração.")
    if run["kind"] not in VIDEO_KINDS:
        raise ValueError("Cadastro de coleção não gera vídeo.")
    options = json.loads(run["options"])
    same_mode = mode is None or (options.get("narration_mode") or "voz") == mode
    if bool(options.get("narration")) == enabled and same_mode:
        return
    if enabled and not options.get("overlay", True):
        raise ValueError("Sem o vídeo com overlay não há o que narrar.")
    options["narration"] = enabled
    if mode is not None:
        options.pop("narration_mode", None)
        if mode != "voz":
            options["narration_mode"] = mode
    with con:
        con.execute("UPDATE runs SET options = ? WHERE id = ?", (json.dumps(options), run_id))
    _ensure_steps(settings, con, run_id, run["kind"])
    if enabled or options.get("music"):  # sem o roteiro, a música de fundo continua no último passo
        mark_stale(settings, run_id, "narrate")
        return
    _drop_narrated(settings, con, run)


def update_music(settings: Settings, run_id: int, music_id: str | None) -> None:
    """Troca a música de fundo (None tira; o id já vem conferido para a conta): refaz só o último passo. Sem música e sem
    roteiro, o vídeo editado sai."""
    con = db.connect(settings.db_path)
    run = con.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if run is None:
        raise LookupError(f"Pipeline #{run_id} não existe.")
    if run["status"] in ("queued", "running"):
        raise RuntimeError("A pipeline está rodando; espere terminar para mudar a música.")
    if run["kind"] not in VIDEO_KINDS:
        raise ValueError("Cadastro de coleção não gera vídeo.")
    options = json.loads(run["options"])
    if options.get("music") == music_id:
        return
    if music_id and not options.get("overlay", True):
        raise ValueError("Sem o vídeo com overlay não há onde pôr a música.")
    options.pop("music", None)
    if music_id:
        options["music"] = music_id
    with con:
        con.execute("UPDATE runs SET options = ? WHERE id = ?", (json.dumps(options), run_id))
    _ensure_steps(settings, con, run_id, run["kind"])
    if music_id or options.get("narration"):
        mark_stale(settings, run_id, "narrate")
        return
    _drop_narrated(settings, con, run)


def update_music_volume(settings: Settings, run_id: int, volume: int | None) -> None:
    """Muda o volume da música de fundo (em %; None volta ao padrão): refaz só o último passo, se há música."""
    con = db.connect(settings.db_path)
    run = con.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if run is None:
        raise LookupError(f"Pipeline #{run_id} não existe.")
    if run["status"] in ("queued", "running"):
        raise RuntimeError("A pipeline está rodando; espere terminar para mudar o volume da música.")
    options = json.loads(run["options"])
    volume = music_mod.volume_of(volume)
    if music_mod.volume_of(options.get("music_volume")) == volume:
        return
    options.pop("music_volume", None)
    if volume != music_mod.VOLUME:
        options["music_volume"] = volume
    with con:
        con.execute("UPDATE runs SET options = ? WHERE id = ?", (json.dumps(options), run_id))
    if options.get("music"):
        _ensure_steps(settings, con, run_id, run["kind"])
        mark_stale(settings, run_id, "narrate")


def _drop_narrated(settings: Settings, con, run) -> None:
    """Sem roteiro nem música: o vídeo editado sai e o último passo fica pulado."""
    run_id = run["id"]
    (settings.root / run["dir"] / "narrado.mp4").unlink(missing_ok=True)
    with con:
        con.execute("UPDATE run_steps SET status = 'skipped', message = 'desligada', started_at = NULL, finished_at = NULL"
                    " WHERE run_id = ? AND name = 'narrate'", (run_id,))
        if run["status"] == "stale" and run["resume_from"] == "narrate":  # só faltava narrar
            con.execute("UPDATE runs SET status = 'done', resume_from = NULL WHERE id = ?", (run_id,))


def update_detect_foil(settings: Settings, run_id: int, enabled: bool) -> None:
    """Liga ou desliga a detecção de foil. Ligar deixa o passo pendente (e os seguintes desatualizados); desligar tira as
    sugestões, sem mexer no acabamento que a pessoa já escolheu."""
    con = db.connect(settings.db_path)
    run = con.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if run is None:
        raise LookupError(f"Pipeline #{run_id} não existe.")
    if run["kind"] == "lacrados":
        raise ValueError("Os selados não têm cartas para detectar foil.")
    if run["kind"] == "abertura" and run["game"] == "lorcana":
        raise ValueError("O booster de Lorcana já indica a foil pela estrutura.")
    if run["status"] in ("queued", "running"):
        raise RuntimeError("A pipeline está rodando; espere terminar para mudar a detecção de foil.")
    options = json.loads(run["options"])
    if bool(options.get("detect_foil")) == enabled:
        return
    options["detect_foil"] = enabled
    with con:
        con.execute("UPDATE runs SET options = ? WHERE id = ?", (json.dumps(options), run_id))
    _ensure_steps(settings, con, run_id, run["kind"])
    if enabled:
        mark_stale(settings, run_id, "foil")
        return
    folder = settings.root / run["dir"]
    if (folder / "scan.json").exists():
        scan = load_scan(folder)
        for c in scan["cards"]:
            c.pop("foil_score", None)
        scan.pop("foil_scan", None)
        save_scan(folder, scan)
    with con:
        con.execute("UPDATE run_steps SET status = 'skipped', message = 'desligada', started_at = NULL, finished_at = NULL"
                    " WHERE run_id = ? AND name = 'foil'", (run_id,))
        if run["status"] == "stale" and run["resume_from"] == "foil":  # só faltava detectar
            con.execute("UPDATE runs SET status = 'done', resume_from = NULL WHERE id = ?", (run_id,))


def delete_run(settings: Settings, run_id: int) -> None:
    """Apaga o run, as cartas que ele registrou e a pasta dele (o vídeo original fora de runs/ fica)."""
    con = db.connect(settings.db_path)
    run = con.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()
    if run is None:
        raise LookupError(f"Pipeline #{run_id} não existe.")
    if run["status"] == "running":
        raise RuntimeError("A pipeline está rodando; espere terminar para apagar.")
    lists_mod.revert_run(con, run_id)  # as listas voltam a ser como eram antes das cartas da pipeline
    with con:
        con.execute("DELETE FROM runs WHERE id = ?", (run_id,))
    taken = json.loads(run["options"] or "{}").get("sealed")
    if taken:  # o booster aberto volta para os selados
        from .sealed import give_back

        give_back(con, taken["id"], taken["qty"])
    if run["user_id"] is not None:
        db.record_value(con, run["user_id"])  # as cartas dela saíram da coleção do dono
    folder = (settings.root / run["dir"]).resolve()
    if run["dir"] and folder.is_relative_to(settings.runs_dir.resolve()) and folder != settings.runs_dir.resolve():
        shutil.rmtree(folder, ignore_errors=True)


def _safe_resume_points(settings: Settings, con: sqlite3.Connection, run_id: int) -> list[str]:
    """Os pontos de recomeço da identificação, sem deixar a falha de agora virar outra (a pasta pode nem existir)."""
    try:
        return scan_resume_points(settings, con.execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone())
    except Exception:  # noqa: BLE001  (só uma conveniência: sem ela, a identificação recomeça inteira)
        return []


def resume_after_crash(settings: Settings, con: sqlite3.Connection, run_id: int, step: str | None) -> str | None:
    """De onde continua a pipeline cujo processo morreu no meio do passo `step` (sem memória, o servidor reiniciado): do passo, ou,
    na identificação, do último ponto guardado, sem ler o vídeo de novo."""
    if step == "scan" and (points := _safe_resume_points(settings, con, run_id)):
        return f"scan:{points[-1][0]}"
    return step


def recover_interrupted(settings: Settings) -> None:
    """Runs marcados como rodando cujo processo não existe mais viram 'interrupted' (retomáveis)."""
    con = db.connect(settings.db_path)
    for run in con.execute("SELECT id, pid, step FROM runs WHERE status = 'running'").fetchall():
        if run["pid"] and _alive(run["pid"]):
            continue
        resume = resume_after_crash(settings, con, run["id"], run["step"])
        with con:
            con.execute("UPDATE runs SET status = 'interrupted', resume_from = ?, pid = NULL WHERE id = ?",
                        (resume, run["id"]))
            con.execute("UPDATE run_steps SET status = 'failed', message = 'interrompido'"
                        " WHERE run_id = ? AND status = 'running'", (run["id"],))


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True
