"""A leitura do vídeo pelo ffmpeg."""
import dataclasses
import subprocess

from cardline.video import _decode, _filter, ffmpeg_exe, probe, read_frames


def test_without_a_rate_the_reading_stays_at_the_measured_average(tmp_path):
    """O vídeo que declara uma taxa muito acima da real (a gravação de tela da #108: 120 quadros por segundo, declarados 90
    mil) não vira milhares de quadros repetidos: sem `fps`, a leitura não passa da média medida."""
    video = tmp_path / "v.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=64x64:rate=120", "-t", "2",
                    "-pix_fmt", "yuv420p", str(video)], check=True)
    info = probe(video)
    assert len(list(read_frames(info, 32, start=0.5, duration=0.5))) == 60  # o vídeo comum: todos os quadros dele
    declared = dataclasses.replace(info, fps=30.0)  # a média bem abaixo da taxa declarada (a #16: 30 medidos, 120 declarados)
    assert 14 <= len(list(read_frames(declared, 32, start=0.5, duration=0.5))) <= 17


def test_on_the_gpu_the_frame_goes_back_to_the_source_format_before_the_filter(tmp_path, monkeypatch):
    """O NVDEC devolve o quadro em nv12; sem voltar ao yuv420p da CPU, a conversão no tamanho nativo arredonda diferente (a
    #107). A volta só entra com a GPU ligada, e sem o formato da fonte conhecido a leitura nem usa a GPU."""
    video = tmp_path / "v.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=size=64x48:rate=10", "-t", "1",
                    "-pix_fmt", "yuv420p", str(video)], check=True)
    info = probe(video)
    assert info.pix_fmt == "yuv420p"
    assert _decode(info) == [] and _filter(info, (64, 48), None) == "scale=64:48:flags=area,format=rgb24"
    monkeypatch.setenv("CARDLINE_HWACCEL", "cuda")
    assert _decode(info) == ["-hwaccel", "cuda"]
    assert _filter(info, (64, 48), 4.0) == "fps=4.0,format=yuv420p,scale=64:48:flags=area,format=rgb24"
    unknown = dataclasses.replace(info, pix_fmt=None)
    assert _decode(unknown) == [] and _filter(unknown, (64, 48), None) == "scale=64:48:flags=area,format=rgb24"


def test_an_hlg_video_is_read_with_its_own_peak_and_no_compression(tmp_path):
    """O HDR do Pixel (HLG) era lido com o pico em 100 nits e comprimido (hable): o brilho da foil virava arco-íris e a carta saía
    lavada (as fotos dos exemplares da #162). Lido com o pico de 1000 nits, sem comprimir, a cor fica a da carta. O PQ continua
    com a compressão (o pico dele é outro)."""
    video = tmp_path / "hlg.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0xC04080:size=64x48:rate=10", "-t", "1",
                    "-pix_fmt", "yuv420p10le", "-c:v", "libx265", "-color_trc", "arib-std-b67", "-color_primaries", "bt2020",
                    "-colorspace", "bt2020nc", str(video)], check=True, capture_output=True)
    info = probe(video)
    assert info.hdr and "npl=1000" in _filter(info, (64, 48), None) and "tonemap=clip" in _filter(info, (64, 48), None)
    pixel = next(read_frames(info, 48)).reshape(-1, 3).mean(axis=0)
    assert abs(pixel[0] - 170) <= 12 and pixel[1] <= 12 and abs(pixel[2] - 75) <= 12  # com o pico em 100: (222, 0, 98)
    pq = dataclasses.replace(info, transfer="smpte2084")
    assert "tonemap=hable" in _filter(pq, (64, 48), None)
