"""A mídia de um exemplar: as fotos e os clipes que mostram aquela cópia (o estado, o brilho da foil, os defeitos que a
identificam numa troca). O recorte do scan continua em `collection.crop`; aqui fica o resto.

- **Foto:** sai sem o EXIF (a posição GPS do celular, o modelo da câmera), girada como foi tirada e com no máximo
  `PHOTO_MAX` px no lado maior, em JPEG, com uma miniatura para as listas.
- **Clipe:** MP4 mudo em loop (não GIF: o GIF tem 256 cores, estraga o degradê da foil e pesa umas 10 vezes mais).
  Sai sem som e sem metadados, em SDR (o HDR do celular é convertido), com no máximo `CLIP_SHORT` px no lado menor e
  `CLIP_MAX_S` segundos; o pôster (a imagem parada) é o quadro do meio.

Os arquivos ficam em `data/media/`, pelo número da mídia (`12.jpg`, `12-poster.jpg`), sem a conta no caminho: a troca
passa o exemplar para quem recebe sem mexer no arquivo. Uma linha que sai (o exemplar foi removido, a pipeline ou a
conta excluída) deixa o arquivo sem dono, e `purge` o apaga (na partida do servidor e depois de cada remoção).
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from . import db
from .config import Settings

ROLES = {"frente": "Frente", "verso": "Verso", "detalhe": "Detalhe", "reflexo": "Reflexo"}  # o que a mídia mostra
SOURCES = ("envio", "scan", "qualidade")
PHOTO_MAX = 2000  # px no lado maior da foto
THUMB = 480  # px no lado maior da miniatura
CLIP_SHORT = 720  # px no lado menor do clipe
CLIP_FPS = 30
CLIP_MAX_S = 15.0
MAX_UPLOAD = 300 * 1024 * 1024  # o envio do celular (um vídeo curto em 4K passa de 100 MB)


def media_dir(settings: Settings) -> Path:
    return settings.data_dir / "media"


def _thumb(img: Image.Image, out: Path) -> None:
    small = img.copy()
    small.thumbnail((THUMB, THUMB), Image.Resampling.LANCZOS)
    small.save(out, "JPEG", quality=82, optimize=True)


def _photo(src: Path, out: Path, poster: Path) -> tuple[int, int]:
    try:
        with Image.open(src) as im:
            img = ImageOps.exif_transpose(im).convert("RGB")  # a foto em pé fica em pé; o EXIF não vai junto
    except (UnidentifiedImageError, OSError) as e:
        raise ValueError("Não deu para abrir a foto: envie um JPEG, PNG, WebP ou HEIC exportado como JPEG.") from e
    img.thumbnail((PHOTO_MAX, PHOTO_MAX), Image.Resampling.LANCZOS)
    img.save(out, "JPEG", quality=88, optimize=True)
    _thumb(img, poster)
    return img.size


def _clip(src: Path, out: Path, poster: Path) -> tuple[int, int, float]:
    from .video import VideoWriter, probe, read_frames

    try:
        info = probe(src)
    except SystemExit as e:
        raise ValueError("Não deu para abrir o vídeo: envie um MP4 ou MOV do celular.") from e
    short = min(CLIP_SHORT, min(info.width, info.height)) // 2 * 2
    fps = min(CLIP_FPS, round(info.fps) or CLIP_FPS)
    size = info.scaled(short)
    writer = VideoWriter(out, size, fps, crf=26)  # sem `audio_from`: o clipe sai mudo, e sem os metadados do celular
    frames, middle = 0, None
    try:
        for frame in read_frames(info, short, fps=fps, duration=min(CLIP_MAX_S, info.duration or CLIP_MAX_S)):
            writer.write(frame)
            frames += 1
            if frames == max(1, round(min(CLIP_MAX_S, info.duration or 1) * fps / 2)):
                middle = frame
            last = frame
    finally:
        writer.close()
    if not frames:
        out.unlink(missing_ok=True)
        raise ValueError("O vídeo não tem nenhum quadro.")
    _thumb(Image.fromarray(middle if middle is not None else last), poster)
    return size[0], size[1], frames / fps


def is_video(src: Path) -> bool:
    try:
        with Image.open(src):
            return False
    except (UnidentifiedImageError, OSError):
        return True


def add(settings: Settings, con: sqlite3.Connection, user_id: int, copy_id: int, src: Path, role: str | None = None,
        source: str = "envio", run_id: int | None = None, kind: str | None = None) -> int:
    """Guarda a foto ou o clipe `src` no exemplar (o arquivo de origem não é mexido). Devolve o número da mídia."""
    kind = kind or ("clip" if is_video(src) else "photo")
    make = (lambda out, poster: _clip(src, out, poster)) if kind == "clip" else (lambda out, poster: (*_photo(src, out, poster), None))
    return store(settings, con, user_id, copy_id, kind, make, role, source, run_id)


def store(settings: Settings, con: sqlite3.Connection, user_id: int, copy_id: int, kind: str, make, role: str | None = None,
          source: str = "envio", run_id: int | None = None) -> int:
    """Grava uma mídia do exemplar: `make(arquivo, pôster)` escreve os dois e devolve (largura, altura, duração ou None).
    Se `make` falha, nada fica (nem a linha, nem os arquivos)."""
    row = con.execute("SELECT id FROM collection WHERE id = ? AND user_id = ?", (copy_id, user_id)).fetchone()
    if row is None:
        raise LookupError("Esse exemplar não está na sua coleção.")
    if role and role not in ROLES:
        raise ValueError("A mídia mostra a frente, o verso, um detalhe ou o reflexo.")
    if source not in SOURCES:
        raise ValueError("Origem de mídia desconhecida.")
    folder = media_dir(settings)
    folder.mkdir(parents=True, exist_ok=True)
    with con:
        media_id = con.execute(
            "INSERT INTO copy_media(collection_id, user_id, kind, role, source, run_id, file, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, '', ?)", (copy_id, user_id, kind, role or None, source, run_id, db.now())).lastrowid
    out = folder / f"{media_id}.{'mp4' if kind == 'clip' else 'jpg'}"
    poster = folder / f"{media_id}-poster.jpg"
    try:
        w, h, duration = make(out, poster)
    except BaseException:
        with con:
            con.execute("DELETE FROM copy_media WHERE id = ?", (media_id,))
        out.unlink(missing_ok=True)
        poster.unlink(missing_ok=True)
        raise
    with con:
        con.execute("UPDATE copy_media SET file = ?, poster = ?, width = ?, height = ?, duration = ?, bytes = ? WHERE id = ?",
                    (out.name, poster.name, w, h, duration, out.stat().st_size, media_id))
    return media_id


def mine(con: sqlite3.Connection, user_id: int, media_id: int) -> sqlite3.Row:
    row = con.execute("SELECT * FROM copy_media WHERE id = ? AND user_id = ?", (media_id, user_id)).fetchone()
    if row is None:
        raise LookupError("Essa mídia não está na sua coleção.")
    return row


def remove(settings: Settings, con: sqlite3.Connection, user_id: int, media_id: int) -> None:
    mine(con, user_id, media_id)
    with con:
        con.execute("DELETE FROM copy_media WHERE id = ?", (media_id,))
    purge(settings, con)


def set_cover(con: sqlite3.Connection, user_id: int, copy_id: int, media_id: int | None) -> None:
    """A capa do exemplar (a que aparece no leque e nas listas). Sem `media_id`, volta a ser a de sempre: o recorte do
    scan ou, sem ele, a primeira mídia."""
    if con.execute("SELECT 1 FROM collection WHERE id = ? AND user_id = ?", (copy_id, user_id)).fetchone() is None:
        raise LookupError("Esse exemplar não está na sua coleção.")
    if media_id is not None and con.execute("SELECT 1 FROM copy_media WHERE id = ? AND collection_id = ?",
                                            (media_id, copy_id)).fetchone() is None:
        raise LookupError("Essa mídia não é deste exemplar.")
    with con:
        con.execute("UPDATE copy_media SET cover = (id = ?) WHERE collection_id = ?", (media_id or 0, copy_id))


def move(con: sqlite3.Connection, old_copy: int, new_copy: int, user_id: int) -> None:
    """A mídia vai junto com o exemplar (a troca cria o exemplar na coleção de quem recebe). Sem abrir transação:
    quem chama abre."""
    con.execute("UPDATE copy_media SET collection_id = ?, user_id = ? WHERE collection_id = ?", (new_copy, user_id, old_copy))


def as_json(r: sqlite3.Row) -> dict:
    return {"id": r["id"], "kind": r["kind"], "role": r["role"], "source": r["source"], "url": f"/media/{r['file']}",
            "poster": f"/media/{r['poster']}" if r["poster"] else None, "w": r["width"], "h": r["height"],
            "duration": r["duration"], "cover": bool(r["cover"]),
            **({"metrics": json.loads(r["metrics"])} if r["metrics"] else {})}


def of_user(con: sqlite3.Connection, user_id: int) -> dict[int, list[dict]]:
    """A mídia das cópias da conta, por exemplar, na ordem em que entrou."""
    out: dict[int, list[dict]] = {}
    for r in con.execute("SELECT * FROM copy_media WHERE user_id = ? AND file != '' ORDER BY id", (user_id,)):
        out.setdefault(r["collection_id"], []).append(as_json(r))
    return out


def file_owner(con: sqlite3.Connection, name: str) -> int | None:
    """De quem é o arquivo `name` (a mídia ou o pôster dela), ou None."""
    row = con.execute("SELECT user_id FROM copy_media WHERE file = ? OR poster = ?", (name, name)).fetchone()
    return row["user_id"] if row else None


def purge(settings: Settings, con: sqlite3.Connection) -> int:
    """Apaga os arquivos que não têm mais linha (o exemplar, a pipeline ou a conta saiu). Devolve quantos."""
    folder = media_dir(settings)
    if not folder.is_dir():
        return 0
    keep = {n for r in con.execute("SELECT file, poster FROM copy_media") for n in r if n}
    # a mídia sendo gravada já tem a linha, mas ainda não o nome do arquivo: os arquivos dela ficam
    pending = {str(r[0]) for r in con.execute("SELECT id FROM copy_media WHERE file = ''")}
    gone = 0
    for path in folder.iterdir():
        if path.is_file() and path.name not in keep and path.stem.split("-")[0] not in pending:
            path.unlink()
            gone += 1
    return gone
