"""Leitura e escrita de vídeo via ffmpeg (por padrão o binário estático do imageio-ffmpeg).

Vídeos HDR (HLG/PQ, como os do Pixel) são convertidos para SDR BT.709, tanto para a análise quanto para o vídeo final
(`tone_chain`).
"""

from __future__ import annotations

import os
import re
import subprocess
from collections.abc import Iterator
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

HDR_TRANSFERS = {"arib-std-b67", "smpte2084"}
# HLG (o Pixel, o iPhone): o sinal lido com o pico de 1000 nits e levado ao BT.709 sem comprimir. Com o pico em 100 e o tone
# mapping hable sem dessaturar, o brilho da foil virava um arco-íris rosa e verde por cima da arte e a carta saía lavada (as fotos
# dos exemplares da #162); dessaturando, estourava para branco. PQ continua com o hable: o pico dele é outro.
HLG_NPL = 1000


def tone_chain(info: "VideoInfo", size: tuple[int, int] | None = None) -> str:
    """Os filtros que levam o HDR ao SDR BT.709 (com o tamanho, se dado: o zscale redimensiona junto)."""
    scale = f"w={size[0]}:h={size[1]}:" if size else ""
    if info.transfer == "arib-std-b67":
        return f"zscale={scale}t=linear:npl={HLG_NPL},format=gbrpf32le,zscale=p=bt709,tonemap=clip,zscale=t=bt709:m=bt709:r=tv"
    return f"zscale={scale}t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv"
TURNS = (0, 90, 180, 270)
TURN_FILTERS = {90: "transpose=1", 180: "hflip,vflip", 270: "transpose=2"}  # no sentido do relógio


def turn_filter(turn: int | None) -> str:
    """O filtro do ffmpeg que gira o quadro `turn` graus no sentido do relógio ("" sem giro)."""
    return TURN_FILTERS.get((turn or 0) % 360, "")


def ffmpeg_exe() -> str:
    if exe := os.environ.get("CARDLINE_FFMPEG"):
        return exe
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


def _hwaccel(info: VideoInfo) -> str | None:
    """A decodificação na GPU (CARDLINE_HWACCEL=cuda, com um ffmpeg que tenha o NVDEC). Os quadros voltam para a memória e
    passam pelo mesmo filtro na CPU, então saem iguais byte a byte: a decodificação do H.264 e do HEVC é exata pela norma.
    Sem a placa, o próprio ffmpeg decodifica na CPU. Só com o formato da fonte conhecido (ver `_filter`)."""
    return os.environ.get("CARDLINE_HWACCEL") if info.pix_fmt else None


def _decode(info: VideoInfo) -> list[str]:
    return ["-hwaccel", hw] if (hw := _hwaccel(info)) else []


@dataclass
class VideoInfo:
    path: Path
    width: int  # já com a rotação aplicada (como o vídeo é exibido)
    height: int
    duration: float
    fps: float
    transfer: str | None
    creation_time: str | None
    has_audio: bool
    pix_fmt: str | None = None  # o formato dos quadros decodificados na CPU (yuv420p, yuv420p10le...)
    turn: int = 0  # o giro pedido por cima do vídeo, em graus no sentido do relógio (0, 90, 180, 270): `turned`

    @property
    def hdr(self) -> bool:
        return self.transfer in HDR_TRANSFERS

    def turned(self, turn: int | None) -> VideoInfo:
        """O vídeo girado `turn` graus no sentido do relógio (o celular deitado que gravou sem o sensor de giro): a largura
        e a altura já trocadas, e os quadros lidos saem girados."""
        turn = (turn or 0) % 360
        if turn not in TURNS or turn == self.turn:
            return self
        swap = (turn - self.turn) % 180 == 90
        return replace(self, turn=turn, width=self.height if swap else self.width, height=self.width if swap else self.height)

    def scaled(self, short_side: int) -> tuple[int, int]:
        k = short_side / min(self.width, self.height)
        return round(self.width * k / 2) * 2, round(self.height * k / 2) * 2


def probe(path: Path) -> VideoInfo:
    err = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", str(path)], capture_output=True, text=True).stderr
    stream = re.search(r"Stream #\d+:\d+.*?: Video: (.*)", err)
    if not stream:
        raise SystemExit(f"{path}: nenhuma trilha de vídeo encontrada.")
    line = stream.group(1)
    w, h = map(int, re.search(r", (\d{2,5})x(\d{2,5})", line).groups())
    rotation = re.search(r"rotation of (-?[\d.]+) degrees", err)
    if rotation and round(abs(float(rotation.group(1)))) % 180 == 90:
        w, h = h, w
    dur = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err)
    color = re.search(r"\((?:tv|pc)(?:, ([\w-]+)(?:/[\w-]+/([\w-]+))?)?", line)
    transfer = (color.group(2) or color.group(1)) if color else None
    fps = re.search(r"([\d.]+) fps", line)
    created = re.search(r"creation_time\s*:\s*(\S+)", err)
    pix_fmt = re.search(r"\), ([a-z]\w*)[(,]", line)
    return VideoInfo(
        path=Path(path),
        width=w,
        height=h,
        duration=int(dur[1]) * 3600 + int(dur[2]) * 60 + float(dur[3]) if dur else 0.0,
        fps=float(fps.group(1)) if fps else 30.0,
        transfer=transfer,
        creation_time=created.group(1) if created else None,
        has_audio=bool(re.search(r"Stream #\d+:\d+.*?: Audio:", err)),
        pix_fmt=pix_fmt.group(1) if pix_fmt else None,
    )


def _filter(info: VideoInfo, size: tuple[int, int], fps: float | None) -> str:
    w, h = size
    if info.turn in (90, 270):  # escala no quadro como ele vem e gira depois
        w, h = h, w
    # O NVDEC devolve o quadro em outro arranjo (nv12, p010) com os mesmos valores. Sem voltar ao da CPU, o swscale troca de
    # caminho e arredonda diferente quando não redimensiona (a #107 no tamanho nativo); a volta não perde nada.
    chain = [f"fps={fps}"] if fps else []
    chain += [f"format={info.pix_fmt}"] if _hwaccel(info) else []
    if info.hdr:
        chain.append(tone_chain(info, (w, h)))
    else:
        chain.append(f"scale={w}:{h}:flags=area")
    if info.turn:
        chain.append(turn_filter(info.turn))
    chain.append("format=rgb24")
    return ",".join(chain)


def read_frames(
    info: VideoInfo, short_side: int, fps: float | None = None, start: float | None = None, duration: float | None = None
) -> Iterator[np.ndarray]:
    """Frames RGB (uint8, HxWx3) já em SDR; com `fps`, o frame i está em start + i/fps segundos. Sem `fps`, a taxa do
    próprio vídeo, no máximo um pouco acima da média medida: a gravação de tela do celular declara a taxa da base de tempo
    (a #108: 120 quadros por segundo, declarados 90 mil), e o ffmpeg repetia cada quadro para encher os 90 mil (36 mil
    quadros em 0,4 s, cada um casado com o índice). No vídeo comum o limite não muda nada (conferido byte a byte na bancada)."""
    size = info.scaled(short_side)
    cmd = [ffmpeg_exe(), "-v", "error"]
    if start:
        cmd += ["-ss", f"{start:.3f}"]
    cmd += [*_decode(info), "-i", str(info.path)]
    if duration:
        cmd += ["-t", f"{duration:.3f}"]
    cmd += ["-vf", _filter(info, size, fps)]
    if not fps:
        cmd += ["-fpsmax", f"{info.fps * 1.01 + 1:.3f}"]
    cmd += ["-f", "rawvideo", "pipe:1"]
    w, h = size
    nbytes = w * h * 3
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    try:
        while len(buf := proc.stdout.read(nbytes)) == nbytes:
            yield np.frombuffer(buf, np.uint8).reshape(h, w, 3)
    finally:
        proc.stdout.close()
        proc.kill()
        proc.wait()


def read_keyframes(info: VideoInfo, short_side: int, limit: int = 120) -> list[np.ndarray] | None:
    """Os quadros-chave do vídeo (em geral 1 por segundo), em RGB e já em SDR. Decodificar só eles é muito mais rápido
    que ler o vídeo inteiro (4K HDR: 2 s contra 13 s). Devolve None se passar de `limit` (um vídeo longo: use `read_frames`)."""
    size = info.scaled(short_side)
    cmd = [ffmpeg_exe(), "-v", "error", "-skip_frame", "nokey", *_decode(info), "-i", str(info.path), "-an", "-vf", _filter(info, size, None),
           "-fps_mode", "passthrough", "-f", "rawvideo", "pipe:1"]
    w, h = size
    nbytes = w * h * 3
    frames: list[np.ndarray] = []
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    try:
        while len(buf := proc.stdout.read(nbytes)) == nbytes:
            frames.append(np.frombuffer(buf, np.uint8).reshape(h, w, 3))
            if len(frames) > limit:
                return None
    finally:
        proc.stdout.close()
        proc.kill()
        proc.wait()
    return frames


def read_frame_at(info: VideoInfo, t: float, short_side: int) -> np.ndarray:
    return next(read_frames(info, short_side, start=max(0.0, t), duration=1.0))


class VideoWriter:
    """Recebe frames RGB e codifica H.264 (SDR BT.709), copiando o áudio do vídeo original."""

    def __init__(self, out: Path, size: tuple[int, int], fps: float, audio_from: Path | None = None, crf: int = 18,
                 audio_delay: float = 0.0):
        w, h = size
        cmd = [ffmpeg_exe(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
               "-r", str(fps), "-i", "pipe:0"]
        if audio_from:
            # apad + shortest: o áudio original é estendido com silêncio durante o resumo final;
            # adelay: começa depois da capa (o vídeo original só entra quando ela sai)
            delay = f"adelay={round(audio_delay * 1000)}:all=1," if audio_delay > 0 else ""
            cmd += ["-i", str(audio_from), "-map", "0:v:0", "-map", "1:a:0?", "-af", f"{delay}apad", "-shortest",
                    "-c:a", "aac", "-b:a", "192k"]
        cmd += ["-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
                "-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
                "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                "-movflags", "+faststart", str(out)]
        out.parent.mkdir(parents=True, exist_ok=True)
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    def write(self, frame: np.ndarray) -> None:
        self.proc.stdin.write(np.ascontiguousarray(frame).tobytes())

    def close(self) -> None:
        self.proc.stdin.close()
        if self.proc.wait() != 0:
            raise SystemExit("ffmpeg falhou ao gerar o vídeo.")


SHARE_LIMIT = 45 * 1024 * 1024  # o Chrome do Android recusa ("Permission denied") arquivo acima de 50 MB no compartilhamento


def share_copy(src: Path, out: Path, limit: int = SHARE_LIMIT) -> Path:
    """O vídeo para o compartilhamento do celular: o próprio, se cabe no limite; senão uma cópia com a taxa que cabe
    (os apps das redes recomprimem de qualquer jeito). A cópia fica guardada até o vídeo de origem mudar."""
    if src.stat().st_size <= limit:
        return src
    if out.exists() and out.stat().st_mtime >= src.stat().st_mtime and out.stat().st_size <= limit:
        return out
    info = probe(src)
    audio = 128_000 if info.has_audio else 0
    video = int(limit * 8 * 0.92 / max(info.duration, 1.0)) - audio  # 8% de folga para o contêiner e a variação
    if video < 400_000:
        raise ValueError("O vídeo é longo demais para o compartilhamento do celular: baixe pelo computador.")
    part = out.with_name(out.stem + ".parcial.mp4")
    cmd = [ffmpeg_exe(), "-v", "error", "-y", "-i", str(src), "-map", "0:v:0", "-map", "0:a:0?",
           "-c:v", "libx264", "-preset", "veryfast", "-b:v", str(video), "-maxrate", str(video),
           "-bufsize", str(video * 2), "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709",
           "-color_trc", "bt709", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(part)]
    done = subprocess.run(cmd, capture_output=True, text=True)
    if done.returncode != 0:
        part.unlink(missing_ok=True)
        raise ValueError(f"O ffmpeg não conseguiu preparar o vídeo ({done.stderr.strip()[-200:]}).")
    part.replace(out)
    return out


def fix_recording(path: Path) -> bool:
    """O vídeo gravado no navegador (MediaRecorder em WebM) sai sem a duração no cabeçalho, e o ffmpeg vê 0 s. Copiar as
    trilhas para um arquivo novo, sem recodificar, escreve a duração e o índice. Devolve se mexeu."""
    if probe(path).duration > 0:
        return False
    part = path.with_name(path.name + ".fix")
    done = subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-i", str(path), "-map", "0", "-c", "copy", "-f", "matroska"
                           if path.suffix.lower() != ".webm" else "webm", str(part)], capture_output=True)
    if done.returncode != 0 or probe(part).duration <= 0:
        part.unlink(missing_ok=True)
        return False
    part.replace(path)
    return True


def preview_copy(src: Path, out: Path, short_side: int = 540) -> Path:
    """A cópia leve do vídeo enviado para a prévia do Estúdio tocar no celular (H.264, `short_side` no lado menor, 30
    quadros, o som em AAC). Fica guardada até o vídeo de origem mudar."""
    if out.exists() and out.stat().st_mtime >= src.stat().st_mtime:
        return out
    info = probe(src)
    w, h = info.scaled(short_side)
    part = out.with_name(out.stem + ".parcial.mp4")
    tone = tone_chain(info) + "," if info.hdr else ""
    cmd = [ffmpeg_exe(), "-v", "error", "-y", "-i", str(src), "-map", "0:v:0", "-map", "0:a:0?",
           "-vf", f"{tone}scale={w}:{h},fps=30,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "28",
           "-g", "15", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(part)]
    done = subprocess.run(cmd, capture_output=True, text=True)
    if done.returncode != 0 and tone:  # o ffmpeg sem o zscale: a cópia sai sem a conversão do HDR (só para olhar)
        cmd[cmd.index("-vf") + 1] = f"scale={w}:{h},fps=30,format=yuv420p"
        done = subprocess.run(cmd, capture_output=True, text=True)
    if done.returncode != 0:
        part.unlink(missing_ok=True)
        raise ValueError(f"O ffmpeg não conseguiu preparar a prévia ({done.stderr.strip()[-200:]}).")
    part.replace(out)
    return out
