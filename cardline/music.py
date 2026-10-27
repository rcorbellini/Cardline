"""Música de fundo do vídeo editado: as faixas livres (CC0) que vêm com o cardline e as que cada conta envia.

A opção `music` da pipeline guarda o id da faixa: o da biblioteca (`LIBRARY`, em assets/music, com a licença em
LICENSE.md) ou o de uma música enviada (`u` + o começo do sha1 do arquivo), que fica em data/musicas/u<id>/ (fora do
git), convertida para AAC e com o nome do arquivo num índice. A música entra no último passo (o do roteiro), então
trocá-la refaz só a mistura, sem o overlay.

Na mistura, toda faixa vai para o mesmo nível (a fala do narrador é a referência) e fica `MUSIC_DB` abaixo dela;
enquanto alguém fala (o narrador ou a gravação), abaixa mais `MUSIC_DUCK_DB`. Faixa curta se repete, com uma emenda
suave, e o vídeo começa e termina com a música subindo e descendo.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from .config import Settings
from .video import ffmpeg_exe

ASSETS = Path(__file__).parent / "assets" / "music"
# o clima de cada grupo, na ordem do menu: no estilo das trilhas conhecidas (piratas, magia, épico), mas músicas originais
# em domínio público; um arranjo do tema de um filme continuaria protegido
GROUPS = {"animadas": "Animadas", "piratas": "Piratas e aventura", "magia": "Magia e mistério", "epicas": "Épicas"}
LIBRARY = {  # id: (nome, autor, arquivo, grupo)
    "upbeat-loop": ("Upbeat Loop", "BenjaTheMaker", "upbeat-loop.ogg", "animadas"),
    "shine-blitz": ("Shine Blitz", "Chris Murphy", "shine-blitz.ogg", "animadas"),
    "swinging-sweet": ("Swinging Sweet", "hernandack", "swinging-sweet.ogg", "animadas"),
    "just-saying-tho": ("Just Saying Tho", "hernandack", "just-saying-tho.ogg", "animadas"),
    "a-brand-new-wisdom": ("A Brand New Wisdom", "hernandack", "a-brand-new-wisdom.ogg", "animadas"),
    "winter-dust": ("Winter Dust", "hernandack", "winter-dust.ogg", "animadas"),
    "pirates-orchestra": ("Pirate's Orchestra", "Dizzy Crow", "pirates-orchestra.ogg", "piratas"),
    "pirate-indenture": ("Pirate Indenture", "Eldritch Grim", "pirate-indenture.ogg", "piratas"),
    "treasure-hunter": ("Treasure Hunter", "TAD", "treasure-hunter.ogg", "piratas"),
    "spooky-waltz": ("Spooky Waltz (caixinha de música)", "Aureolus_Omicron", "spooky-waltz.ogg", "magia"),
    "magic-town": ("Magic Town", "controllerhead", "magic-town.ogg", "magia"),
    "once-upon-a-time": ("Once Upon a Time", "TAD", "once-upon-a-time.ogg", "magia"),
    "fantasy-choir": ("Fantasy Choir", "cesisco", "fantasy-choir.ogg", "epicas"),
}
MAX_BYTES = 30 * 1024 * 1024
MAX_SECONDS = 600  # mais que isso não cabe num vídeo de abertura
MUSIC_DB = -15.0  # abaixo da fala (no volume padrão)
VOLUME = 50  # o volume da música, em %: 50 é o padrão (MUSIC_DB), 100 fica 6 dB acima e 25, 6 dB abaixo
VOLUMES = (5, 100)
MUSIC_DUCK_DB = -9.0  # e quanto abaixa a mais durante a fala
FADE_IN, FADE_OUT, SEAM = 1.0, 2.0, 0.3
SR = 48000
UPLOAD_ID = re.compile(r"u[0-9a-f]{12}")


def folder(settings: Settings, user_id: int) -> Path:
    from .auth import account_dir

    return account_dir(settings, "musicas", user_id)


def _index(settings: Settings, user_id: int) -> list[dict]:
    path = folder(settings, user_id) / "index.json"
    return json.loads(path.read_text()) if path.exists() else []


def _write_index(settings: Settings, user_id: int, items: list[dict]) -> None:
    path = folder(settings, user_id) / "index.json"
    tmp = path.with_suffix(".part")
    tmp.write_text(json.dumps(items, ensure_ascii=False, indent=1))
    tmp.replace(path)


def mine(settings: Settings, user_id: int) -> list[dict]:
    """As músicas enviadas pela conta, da mais recente para a mais antiga."""
    return [m for m in _index(settings, user_id) if (folder(settings, user_id) / f"{m['id']}.m4a").exists()]


def library() -> list[dict]:
    return [{"id": k, "name": name, "author": author, "file": file, "group": GROUPS[group]}
            for k, (name, author, file, group) in LIBRARY.items()]


def save(settings: Settings, user_id: int, data: bytes, filename: str) -> dict:
    """Guarda uma música enviada (convertida para AAC, sem capa nem dados do arquivo) e devolve {"id", "name"}."""
    if len(data) > MAX_BYTES:
        raise ValueError(f"Música grande demais (máximo {MAX_BYTES // 1024 // 1024} MB).")
    music_id = "u" + hashlib.sha1(data).hexdigest()[:12]
    name = re.sub(r"[_\s]+", " ", Path(filename or "música").stem).strip()[:60] or "Música"
    out = folder(settings, user_id) / f"{music_id}.m4a"
    out.parent.mkdir(parents=True, exist_ok=True)
    if not out.exists():
        with tempfile.NamedTemporaryFile(suffix=Path(filename or "").suffix[:8]) as src:
            src.write(data)
            src.flush()
            tmp = out.with_name(out.stem + ".part.m4a")
            r = subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-i", src.name, "-vn", "-map_metadata", "-1",
                                "-t", str(MAX_SECONDS), "-ac", "2", "-ar", str(SR), "-c:a", "aac", "-b:a", "160k",
                                str(tmp)], capture_output=True)
            if r.returncode or not tmp.exists() or tmp.stat().st_size < 1000:
                tmp.unlink(missing_ok=True)
                raise ValueError("Não deu para ler este arquivo como música. Envie um MP3, M4A, OGG ou WAV.")
            tmp.replace(out)
    items = [m for m in _index(settings, user_id) if m["id"] != music_id]
    _write_index(settings, user_id, [{"id": music_id, "name": name}] + items)
    return {"id": music_id, "name": name}


def delete(settings: Settings, user_id: int, music_id: str) -> None:
    if not UPLOAD_ID.fullmatch(music_id):
        raise ValueError("Essa música não é sua: as da biblioteca não saem.")
    (folder(settings, user_id) / f"{music_id}.m4a").unlink(missing_ok=True)
    _write_index(settings, user_id, [m for m in _index(settings, user_id) if m["id"] != music_id])


def path(settings: Settings, user_id: int | None, music_id: str | None) -> Path | None:
    """O arquivo da faixa (da biblioteca ou enviada pela conta), ou None se ela não existe."""
    if not music_id:
        return None
    if music_id in LIBRARY:
        return ASSETS / LIBRARY[music_id][2]
    if user_id is None or not UPLOAD_ID.fullmatch(music_id):
        return None
    p = folder(settings, user_id) / f"{music_id}.m4a"
    return p if p.exists() else None


def name(settings: Settings, user_id: int | None, music_id: str | None) -> str | None:
    if music_id in LIBRARY:
        return LIBRARY[music_id][0]
    return next((m["name"] for m in _index(settings, user_id) if m["id"] == music_id), None) if user_id is not None else None


def valid(settings: Settings, user_id: int | None, music_id: str | None) -> str | None:
    """O id conferido (None tira a música); ValueError quando a faixa não existe para esta conta."""
    if not music_id:
        return None
    if path(settings, user_id, music_id) is None:
        raise ValueError("Música não encontrada: escolha outra ou envie de novo.")
    return music_id


def volume_of(value) -> int:
    """O volume em %, de 5 em 5, entre `VOLUMES` (sem valor ou inválido: o padrão)."""
    try:
        v = int(round(float(value if value is not None else VOLUME) / 5) * 5)
    except (TypeError, ValueError):
        return VOLUME
    return max(VOLUMES[0], min(VOLUMES[1], v))


def bed(source: Path, n: int, duck: np.ndarray | None = None, sr: int = SR) -> np.ndarray:
    """A trilha da música (n, 2): no nível da fala menos `MUSIC_DB`, repetida até o fim com emenda suave, subindo no
    começo e descendo no fim; `duck` (o ganho do som original durante a fala) abaixa a música junto."""
    from . import audio
    from .narration import DUCK_DB

    clip = audio.decode(source, sr)
    if not len(clip) or n <= 0:
        return np.zeros((max(n, 0), 2), np.float32)
    clip = clip * (0.1 / max(1e-6, float(np.sqrt(np.mean(clip ** 2)))))  # ~ -20 dBFS, como a fala
    seam = min(int(SEAM * sr), len(clip) // 4)
    out = np.zeros((n + len(clip), 2), np.float32)
    ramp = np.linspace(0, 1, seam, dtype=np.float32)[:, None] if seam else None
    pos = 0
    while pos < n:  # cada repetição entra subindo enquanto a anterior sai descendo
        piece = clip.copy()
        if seam and pos:
            piece[:seam] *= ramp
            out[pos:pos + seam] *= 1 - ramp
        out[pos:pos + len(piece)] += piece
        pos += len(clip) - seam
    out = out[:n]
    fade_in, fade_out = min(n, int(FADE_IN * sr)), min(n, int(FADE_OUT * sr))
    out[:fade_in] *= np.linspace(0, 1, fade_in, dtype=np.float32)[:, None]
    out[n - fade_out:] *= np.linspace(1, 0, fade_out, dtype=np.float32)[:, None]
    gain = np.full(n, 10 ** (MUSIC_DB / 20), np.float32)
    if duck is not None:  # durante a fala: de 1 até o ganho da fala, aqui de 1 até MUSIC_DUCK_DB
        k = (1 - duck[:n]) / (1 - 10 ** (DUCK_DB / 20))
        gain[:len(k)] *= 1 - k * (1 - 10 ** (MUSIC_DUCK_DB / 20))
    return out * gain[:, None]
