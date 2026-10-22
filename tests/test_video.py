"""A leitura do vídeo pelo ffmpeg."""
import dataclasses
import subprocess

from cardline.video import ffmpeg_exe, probe, read_frames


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
