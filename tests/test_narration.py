import base64
import importlib.util
import io
import json
import random
import subprocess

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from cardline import db, narration, pipeline
from cardline.config import Settings
from cardline.server import create_app
from cardline.video import ffmpeg_exe, probe

needs_num2words = pytest.mark.skipif(importlib.util.find_spec("num2words") is None, reason="extra narracao")

CARDS = [  # o booster de exemplo: instante, nome, versão, raridade, foil
    (1.1, "Magic Golden Flower", None, "Common", False),
    (3.4, "Scar", "Fiery Usurper", "Common", False),
    (6.0, "Timon", "Grub Rustler", "Common", False),
    (8.0, "Dr. Facilier", "Charlatan", "Common", False),
    (10.6, "Megara", "Pulling the Strings", "Common", False),
    (12.6, "Kristoff", "Official Ice Master", "Common", False),
    (14.3, "LeFou", "Bumbler", "Uncommon", False),
    (16.2, "Ransack", None, "Uncommon", False),
    (18.1, "Rapunzel", "Letting Down Her Hair", "Uncommon", False),
    (20.4, "Moana", "Of Motunui", "Rare", False),
    (22.2, "Tinker Bell", "Giant Fairy", "Super_rare", False),
    (24.1, "Fan the Flames", None, "Uncommon", True),
]


def timeline(result=-0.7, paid=40.0, packs=1):
    cards = [{"card_id": f"crd_{i}", "t": t, "name": n, "version": v, "rarity": r, "foil": f, "pack": 1}
             for i, (t, n, v, r, f) in enumerate(CARDS)]
    return narration.Timeline(cards=cards, summary=26.1, end=30.1, packs=packs, paid=paid,
                              paid_currency="BRL" if paid else None, result=result if paid else None)


def no_progress(*_):
    pass


# --- roteiro ------------------------------------------------------------------------------------


@needs_num2words
def test_plan_keeps_the_structure_and_nobody_talks_over_anybody():
    tl = timeline()
    lines = narration.plan(tl, {}, random.Random(1), max_jokes=4)
    kinds = [line["tipo"] for line in lines]
    assert lines[0]["t"] == 0.2 and kinds[0] == "abertura" and lines[0]["texto"].startswith("Quarenta reais")
    assert kinds[-1] == "desfecho" and lines[-1]["texto"] in narration.ENDINGS["loss"]
    assert lines[-1]["t"] >= tl.summary + 0.7  # o desfecho vem com o resumo na tela
    assert all(line["t"] < tl.summary for line in lines[:-1])  # sem spoiler: antes do resumo, só pressentimento
    assert kinds.count("reacao") == 2 and kinds.count("presagio") == 2  # a rara, a super rara; sem piadas, presságios
    spans = [(line["t"], line["t"] + narration.estimate(line["texto"])) for line in lines]
    assert all(a[1] + narration.GAP <= b[0] + 0.01 for a, b in zip(spans, spans[1:]))


@needs_num2words
def test_plan_puts_the_foil_joke_first_and_admits_a_good_booster():
    jokes = {11: "E a última se chama... Atiçar as Chamas.", 2: "Hakuna matata... sei."}
    lines = narration.plan(timeline(result=0.5), jokes, random.Random(2), max_jokes=4)
    texts = [line["texto"] for line in lines]
    assert jokes[11] in texts and jokes[2] in texts
    assert texts[-1] in narration.ENDINGS["profit"] and "presagio" not in [line["tipo"] for line in lines]


@needs_num2words
def test_intro_counts_boosters_and_works_without_paid_value():
    two = narration.plan(timeline(packs=2), {}, random.Random(3), 4)[0]["texto"]
    assert two.split(". ")[1].startswith("Dois boosters")
    free = narration.plan(timeline(paid=None), {}, random.Random(3), 4)
    assert free[0]["texto"] in narration.INTROS_FREE and free[-1]["texto"] in narration.ENDINGS["unknown"]


def test_clean_joke_keeps_good_lines_and_drops_the_rest():
    timon = {"name": "Timon", "version": "Grub Rustler"}
    assert narration.clean_joke("Timão... hakuna matata, sei", timon) == "Timão... hakuna matata, sei."
    assert narration.clean_joke("Goofy, o mosqueteiro… que confusão!”} 替换为： {") == "Goofy, o mosqueteiro... que confusão!"
    for bad in ["Custou 45 reais, hein?", "Prejuízo à vista, meu caro.", "Ok.", "Timon, grub rustler... vai dar ruim.",
                "palavra " * 13]:
        assert narration.clean_joke(bad, timon) is None
    # carta que não é personagem: o nome em inglês tem que ser traduzido
    assert narration.clean_joke("Fan the Flames... que calor!", {"name": "Fan the Flames", "version": None}) is None


@needs_num2words
def test_without_ollama_the_script_still_has_the_approved_jokes(tmp_path, monkeypatch):
    def offline(*args, **kwargs):
        raise OSError("connection refused")

    monkeypatch.setattr(narration.urllib.request, "urlopen", offline)
    script = narration.write_script(Settings(root=tmp_path), timeline(), seed=1, progress=no_progress)
    texts = [line["texto"] for line in script["lines"]]
    assert "Hakuna matata... sei." in texts and "E a última se chama... Atiçar as Chamas." in texts
    assert script["source"] == "auto" and script["writer"] is None


def test_jokes_from_the_model_are_checked(tmp_path, monkeypatch):
    answers = iter(['{"fala": "Megara... puxa as cordas, e a gente cai."}', '{"fala": "Custa 3 reais"}'])

    class Reply:
        def __init__(self, content):
            self.content = content

        def read(self):
            return json.dumps({"message": {"content": self.content}}).encode()

    monkeypatch.setattr(narration.urllib.request, "urlopen", lambda req, timeout: Reply(next(answers)))
    jokes = narration.write_jokes(Settings(root=tmp_path), timeline(), [4, 5], seed=1, progress=no_progress)
    assert jokes == {4: "Megara... puxa as cordas, e a gente cai."}


def test_changing_only_the_voice_keeps_the_automatic_script(tmp_path):
    narration.save_script(tmp_path, {"source": "auto", "seed": 1, "lines": [{"t": 0.2, "texto": "Abertura", "tipo": "abertura"}]})
    narration.edit_script(tmp_path, [{"t": 0.2, "texto": "Abertura"}], voice="Viktor Eka")
    script = narration.load_script(tmp_path)
    assert script["source"] == "auto" and script["voz"] == "Viktor Eka" and script["lines"][0]["tipo"] == "abertura"
    narration.edit_script(tmp_path, [{"t": 0.2, "texto": "Outra abertura"}], voice="Viktor Eka")
    assert narration.load_script(tmp_path)["source"] == "editado"
    with pytest.raises(ValueError):
        narration.edit_script(tmp_path, [{"t": 0.2, "texto": "x y"}], voice="Ninguém")
    narration.discard_script(tmp_path)
    assert narration.load_script(tmp_path)["voz"] == "Viktor Eka"  # outro roteiro, mesma voz


def test_edited_script_is_cleaned_and_a_new_one_can_be_asked_for(tmp_path):
    narration.edit_script(tmp_path, [{"t": 5, "texto": "  Segunda   fala "}, {"t": "1.5", "texto": "Primeira"},
                                     {"t": 2, "texto": "   "}])
    script = narration.load_script(tmp_path)
    assert script["source"] == "editado"
    assert script["lines"] == [{"t": 1.5, "texto": "Primeira"}, {"t": 5.0, "texto": "Segunda fala"}]
    with pytest.raises(ValueError):
        narration.edit_script(tmp_path, [{"t": 1, "texto": " "}])
    narration.discard_script(tmp_path)
    script = narration.load_script(tmp_path)
    assert script["source"] == "auto" and script["lines"] == [] and script["fingerprint"] is None


# --- voz ----------------------------------------------------------------------------------------


@needs_num2words
def test_voice_text_avoids_spoken_periods_and_spells_values():
    assert narration.tts_text("Calma. As boas vêm no final... é o que dizem.") == "Calma... As boas vêm no final... é o que dizem"
    assert narration.tts_text("Pagou R$ 40,00 e o Dr. Facilier riu.") == "Pagou quarenta reais e o Doutor Facilliê riu"
    assert narration.tts_text("Hakuna matata!") == "Rakuna matata!"
    assert narration.money_words(9.04, "USD") == "nove dólares e quatro centavos"
    assert narration.money_words(1, "BRL") == "um real"


@needs_num2words
def test_whisper_is_checked_by_sound_not_by_spelling():
    assert narration.similarity("Hakuna matata... sei.", "Acuna matata, sei.") == 1
    assert narration.similarity("E a última se chama... Atiçar as Chamas.", "E a última se chama Atissar as Chamas.") == 1
    assert narration.similarity("Quarenta reais. Um booster selado.", "40 reais, um búster selado") == 1
    assert narration.similarity("Logo de cara, o usurpador. Mau sinal.", "Logo de cara, o usurpador, mal sinal.") == 1
    assert narration.similarity("Uma rara!", "Um rádio.") < 0.5


class FakeVoice:
    sr = 24000
    calls: list[str] = []
    heard = ""

    def __init__(self, settings):
        pass

    def say(self, text, seed):
        FakeVoice.calls.append(text)
        return (np.sin(np.linspace(0, 400, self.sr // 2)) * 0.5).astype(np.float32)

    def hear(self, wav):
        return FakeVoice.heard


def test_lines_are_cached_and_a_joke_the_voice_gets_wrong_is_dropped(tmp_path, monkeypatch):
    monkeypatch.setattr(narration, "Voice", FakeVoice)
    settings = Settings(root=tmp_path)
    lines = [{"t": 0.2, "texto": "Uma rara!", "tipo": "reacao"}, {"t": 3.0, "texto": "Super rara! Agora vai!", "tipo": "piada"}]
    FakeVoice.calls, FakeVoice.heard = [], "Uma rara."
    clips = narration.voice_lines(settings, tmp_path, lines, no_progress)
    assert clips[0][0].exists() and clips[0][1] == pytest.approx(0.5, abs=0.01)
    assert clips[1] is None  # 3 tomadas e a voz não disse a piada: ela sai
    assert FakeVoice.calls == ["Uma rara!"] + ["Super rara! Agora vai!"] * 3
    assert narration.voice_lines(settings, tmp_path, lines, no_progress) == clips
    assert len(FakeVoice.calls) == 4  # tudo do cache


def test_schedule_waits_for_the_previous_line_and_ducking_only_lowers_during_speech():
    timing = narration.schedule([{"t": 0.0}, {"t": 1.0}, {"t": 5.0}], [2.0, 1.0, 1.0])
    assert [x for pair in timing for x in pair] == pytest.approx([0, 2, 2.12, 3.12, 5, 6])
    gain = narration.ducking(10_000, [(2.0, 4.0)], sr=1000)
    assert gain[500] == pytest.approx(1) and gain[9000] == pytest.approx(1)
    assert gain[3000] == pytest.approx(10 ** (narration.DUCK_DB / 20), rel=1e-3)


def test_mix_puts_the_voice_over_the_video_and_holds_the_last_frame(tmp_path):
    pytest.importorskip("torchaudio")
    video = tmp_path / "overlay.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "testsrc=size=64x64:rate=10:duration=2",
                    "-f", "lavfi", "-i", "sine=frequency=300:duration=2", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-shortest", str(video)], check=True)
    clip = tmp_path / "fala.wav"
    narration.write_wav(clip, (np.sin(np.linspace(0, 2000, 24000)) * 0.3).astype(np.float32), 24000)
    out = tmp_path / "narrado.mp4"
    extra = narration.mix(video, out, [(clip, 1.0)], [(1.5, 2.5)], 2.0)
    assert extra == pytest.approx(2.5 + narration.TAIL - 2.0, abs=0.05)  # a fala acaba depois do vídeo: ele espera
    info = probe(out)
    assert info.has_audio and info.duration == pytest.approx(2.0 + extra, abs=0.25)


# --- pipeline e página --------------------------------------------------------------------------


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-06"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-06"))
    return Settings(root=tmp_path)


def finished_run(settings, name="abertura.mp4", **kwargs):
    video = settings.root / name
    video.write_bytes(name.encode())
    run_id = pipeline.create_run(settings, video, **kwargs)
    con = db.connect(settings.db_path)
    with con:
        con.execute("UPDATE runs SET status = 'done' WHERE id = ?", (run_id,))
        con.execute("UPDATE run_steps SET status = 'done' WHERE run_id = ?", (run_id,))
    return run_id


def run_row(settings, run_id):
    return db.connect(settings.db_path).execute("SELECT * FROM runs WHERE id = ?", (run_id,)).fetchone()


def test_narration_needs_the_overlay_and_the_toggle_marks_the_step(settings):
    no_video = finished_run(settings, "a.mp4", narration=True, overlay=False)
    assert json.loads(run_row(settings, no_video)["options"])["narration"] is False
    with pytest.raises(ValueError):
        pipeline.update_narration(settings, no_video, True)

    run_id = finished_run(settings, "b.mp4")
    pipeline.update_narration(settings, run_id, True)
    run = run_row(settings, run_id)
    assert run["status"] == "stale" and run["resume_from"] == "narrate"
    narrated = settings.root / run["dir"] / "narrado.mp4"
    narrated.write_bytes(b"video")
    pipeline.update_narration(settings, run_id, False)
    run = run_row(settings, run_id)
    assert run["status"] == "done" and run["resume_from"] is None and not narrated.exists()
    step = db.connect(settings.db_path).execute(
        "SELECT status, message FROM run_steps WHERE run_id = ? AND name = 'narrate'", (run_id,)).fetchone()
    assert tuple(step) == ("skipped", "desligada")


def test_a_later_change_does_not_hide_an_earlier_edit(settings):
    run_id = finished_run(settings)
    pipeline.mark_stale(settings, run_id, "prices")  # carta removida
    pipeline.mark_stale(settings, run_id, "overlay")  # depois, a moeda do vídeo
    assert run_row(settings, run_id)["resume_from"] == "prices"


def test_old_openings_get_the_narration_step(tmp_path):
    path = tmp_path / "v4.db"
    con = db.connect(path)
    with con:
        con.execute("INSERT INTO runs(id, kind, video, video_name, video_sha1, dir, status, created_at)"
                    " VALUES (1, 'abertura', 'v.mp4', 'v.mp4', 'x', 'runs/1', 'done', 'now')")
        con.execute("INSERT INTO run_steps(run_id, name, status) VALUES (1, 'overlay', 'done')")
        con.execute("PRAGMA user_version = 4")
    con.close()
    step = db.connect(path).execute("SELECT status, message FROM run_steps WHERE run_id = 1 AND name = 'narrate'").fetchone()
    assert tuple(step) == ("skipped", "desligada")


def test_script_routes(settings):
    run_id = finished_run(settings)
    with TestClient(create_app(settings)) as client:
        assert "unavailable" in client.get("/api/meta").json()["narration"]
        assert client.get(f"/api/runs/{run_id}").json()["narration"] == {"enabled": False, "mode": "voz", "lines": [],
                                                                          "source": None, "writer": None, "voz": "Damien Black",
                                                                          "rec_durs": {}, "script_intro": 0.0}  # sem roteiro: as falas contam de 0
        voices = client.get("/api/meta").json()["narration"]["voices"]
        assert len(voices) == 58 and {"name": "Damien Black", "sample": None} in voices  # sem amostras gravadas ainda
        lines = {"lines": [{"t": 1, "texto": "Uma rara!"}]}
        assert client.put(f"/api/runs/{run_id}/narration", json=lines).status_code == 409  # narração desligada

        assert client.patch(f"/api/runs/{run_id}", json={"narration": True}).status_code == 200
        assert client.put(f"/api/runs/{run_id}/narration", json=lines).status_code == 200
        detail = client.get(f"/api/runs/{run_id}").json()
        assert detail["status"] == "stale" and detail["resume_from"] == "narrate"
        assert detail["narration"]["source"] == "editado" and detail["narration"]["lines"] == [{"t": 1.0, "texto": "Uma rara!"}]
        assert client.put(f"/api/runs/{run_id}/narration", json={"lines": [{"t": 1, "texto": " "}]}).status_code == 400

        assert client.post(f"/api/runs/{run_id}/narration/new").status_code == 200
        assert client.get(f"/api/runs/{run_id}").json()["narration"]["lines"] == []


# --- textos na tela -----------------------------------------------------------------------------


def test_text_mode_writes_short_screen_texts_that_never_meet(tmp_path):
    from cardline import captions

    tl = timeline()
    script = narration.write_script(Settings(root=tmp_path), tl, seed=1, progress=no_progress, mode="texto")
    lines = script["lines"]
    assert script["modo"] == "texto" and all(line["voz"] is False and line["tela"] for line in lines)  # nada para a voz
    assert lines[0]["texto"] == "R$ 40 em jogo" and lines[0]["tela"]["estilo"] == "placa"
    shouts = {line["texto"]: line["tela"]["estilo"] for line in lines if line["tipo"] == "reacao"}
    assert shouts == {"Rara!": "destaque", "Super Rara!": "manga"}  # a raridade mais alta grita em mangá
    assert lines[-1]["tipo"] == "desfecho" and lines[-1]["t"] >= tl.summary and lines[-1]["tela"]["pos"] == "alto"
    spans = [(line["t"], line["t"] + captions.duration(line["texto"])) for line in lines]
    assert all(a[1] + narration.GAP <= b[0] + 0.01 for a, b in zip(spans, spans[1:]))
    assert all(len(line["texto"]) <= captions.MAX_CHARS for line in lines)


@needs_num2words
def test_both_mode_keeps_the_spoken_script_and_adds_the_screen_texts(tmp_path, monkeypatch):
    monkeypatch.setattr(narration.urllib.request, "urlopen", lambda *a, **k: (_ for _ in ()).throw(OSError("offline")))
    settings, tl = Settings(root=tmp_path), timeline()
    spoken = narration.write_script(settings, tl, seed=1, progress=no_progress)["lines"]
    both = narration.write_script(settings, tl, seed=1, progress=no_progress, mode="ambos")["lines"]
    assert [line for line in both if narration.speaks(line)] == spoken  # a voz diz o mesmo de sempre
    assert sum(1 for line in both if line.get("tela")) >= 3


def test_screen_style_is_part_of_the_edit_and_is_checked(tmp_path):
    narration.edit_script(tmp_path, [{"t": 2, "texto": "Não vai!", "voz": False, "tela": {"estilo": "manga", "cor": "ff453a"}},
                                     {"t": 1, "texto": "Abertura"}])
    lines = narration.load_script(tmp_path)["lines"]
    assert lines == [{"t": 1.0, "texto": "Abertura"},  # a fala só dita fica como sempre foi
                     {"t": 2.0, "texto": "Não vai!", "voz": False, "tela": {"estilo": "manga", "cor": "#FF453A", "pos": "auto"}}]
    with pytest.raises(ValueError, match="voz ou do texto"):
        narration.edit_script(tmp_path, [{"t": 1, "texto": "Calada", "voz": False}])
    with pytest.raises(ValueError, match="no máximo"):
        narration.edit_script(tmp_path, [{"t": 1, "texto": "palavra " * 10, "tela": {"estilo": "placa"}}])
    narration.save_script(tmp_path, {"source": "auto", "lines": lines})
    narration.edit_script(tmp_path, [lines[0], {**lines[1], "tela": {**lines[1]["tela"], "pos": "topo"}}])
    assert narration.load_script(tmp_path)["source"] == "editado"  # mudar só a posição também é editar


def test_screen_texts_are_burned_only_while_they_are_on(tmp_path):
    from cardline import captions

    video = tmp_path / "overlay.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "color=c=gray:size=180x320:rate=10:duration=2",
                    "-f", "lavfi", "-i", "sine=frequency=300:duration=2", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-shortest", str(video)], check=True)
    out = tmp_path / "narrado.mp4"
    style = captions.clean({"estilo": "placa"})
    extra = narration.mix(video, out, [], [], 2.0, screen=[(1.0, captions.duration("Será?"), "Será?", style)])
    assert extra == pytest.approx(1.0 + captions.duration("Será?") + 0.3 - 2.0, abs=0.05)  # o texto sai antes do fim

    def frame(t):
        raw = subprocess.run([ffmpeg_exe(), "-v", "error", "-ss", str(t), "-i", str(out), "-frames:v", "1", "-f", "rawvideo",
                              "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
        return np.frombuffer(raw, np.uint8).reshape(320, 180, 3)

    yellow = lambda f: int(((f[..., 0] > 200) & (f[..., 1] > 170) & (f[..., 2] < 80)).sum())  # noqa: E731 (a placa)
    assert yellow(frame(0.5)) == 0 and yellow(frame(2.2)) > 500
    info = probe(out)
    assert info.has_audio and info.duration == pytest.approx(2.0 + extra, abs=0.25)


def test_texts_out_of_the_card_find_the_free_band_of_the_frame():
    """"Fora da carta" (o padrão) não tapa a carta, a etiqueta nem o painel do topo; sem carta na tela, ou no resumo, fica
    onde o estilo ficaria; a posição escolhida à mão continua onde a pessoa pôs."""
    from cardline import captions

    quad = [[0.15, 0.3], [0.85, 0.3], [0.85, 0.75], [0.15, 0.75]]
    cards = [{"card_id": "a", "t": 5.0, "quad": quad}, {"card_id": "b", "t": 9.0, "quad": quad}]
    track = [{"t": t, "matches": [{"card": "a", "inliers": 80, "quad": quad},
                                  {"card": "x", "inliers": 5, "quad": [[0, 0], [1, 0], [1, 1], [0, 1]]}]}  # outra, fraca
             for t in (2.0, 2.5, 3.0)]  # instantes do vídeo original: a capa de 3 s vem antes
    layout = captions.Layout(cards, track, intro=3.0, summary=12.0, size=(1080, 1920))
    card = (0.3, 0.75)
    tag = layout._tag_span(cards[0])
    assert tag[0] > card[1]  # a etiqueta vai logo abaixo da carta, como no overlay
    for text, style in (("Lendária!", "manga"), ("Será que vem?", "arco"), ("R$ 45 em jogo", "placa")):
        screen = captions.resolve(captions.clean({"estilo": style}), text, 5.4, 2.0, layout, (1080, 1920))
        h = captions.sprite(text, style, screen["cor"], 1080).height / 1920 * screen["escala"]
        lo, hi = screen["y"] - h / 2, screen["y"] + h / 2
        overlap = max(0.0, min(hi, card[1]) - max(lo, card[0])) + max(0.0, min(hi, tag[1]) - max(lo, tag[0]))
        assert overlap < 0.25 * h, (style, screen)
        assert lo >= layout.HUD / 1920 - 0.01, (style, screen)  # nem por cima do total do painel
    before = captions.resolve(captions.clean({"estilo": "placa"}), "Bora abrir!", 3.3, 1.5, layout, (1080, 1920))
    assert (before["y"], before["escala"]) == (captions.POSITIONS["topo"], 1.0)  # a carta ainda não chegou
    end = captions.resolve(captions.clean({"estilo": "manga"}), "Lucrou!", 12.5, 2.0, layout, (1080, 1920))
    assert end["y"] == captions.POSITIONS["meio"]
    fixed = captions.resolve(captions.clean({"estilo": "manga", "pos": "meio"}), "Lendária!", 5.4, 2.0, layout, (1080, 1920))
    assert (fixed["y"], fixed["escala"]) == (0.5, 1.0)
    assert captions.resolve(captions.clean({"estilo": "arco"}), "Oi", 5.4, 2.0, None, (1080, 1920))["y"] == 0.25


def test_the_size_of_a_screen_text_is_kept_and_drawn():
    """O tamanho (40% a 150%, de 5 em 5) fica na fala só quando não é o do estilo; o texto sai daquele tamanho e nunca
    passa da largura do quadro."""
    from cardline import captions

    assert "tamanho" not in captions.clean({"estilo": "manga", "tamanho": 100})
    assert captions.clean({"estilo": "manga", "tamanho": 62})["tamanho"] == 60
    assert captions.clean({"estilo": "manga", "tamanho": 10})["tamanho"] == 40
    assert captions.clean({"estilo": "manga", "tamanho": "x"}) == captions.clean({"estilo": "manga"})

    def ink(size):
        frame = np.zeros((640, 360, 3), np.uint8)
        captions.draw(frame, "Lendária!", captions.clean({"estilo": "destaque", "tamanho": size}), 1.0, 2.0)
        cols = np.where(frame.any(axis=(0, 2)))[0]
        return cols.max() - cols.min()

    assert ink(50) < ink(100) * 0.65 and ink(150) <= 360


def test_a_dragged_text_stays_where_it_was_dropped_and_inside_the_frame():
    """Arrastado na prévia, o texto guarda o centro ("livre", com `x` e `y`); solto na borda, fica inteiro no quadro;
    sem o lugar, volta ao do estilo. As posições prontas continuam centradas na largura."""
    from cardline import captions

    assert captions.clean({"estilo": "manga", "pos": "livre", "x": 0.25, "y": "0.8"}) == {
        "estilo": "manga", "cor": "#FFD60A", "pos": "livre", "x": 0.25, "y": 0.8}
    assert {k: v for k, v in captions.clean({"estilo": "manga", "pos": "livre", "x": 3, "y": -1}).items()
            if k in "xy"} == {"x": 1.0, "y": 0.0}
    assert captions.clean({"estilo": "manga", "pos": "livre"})["pos"] == "auto"  # sem o lugar
    assert "x" not in captions.clean({"estilo": "manga", "pos": "meio", "x": 0.2, "y": 0.3})
    screen = captions.resolve(captions.clean({"estilo": "placa", "pos": "livre", "x": 0.3, "y": 0.4}), "Oi", 5.4, 2.0,
                              None, (360, 640))
    assert (screen["x"], screen["y"], screen["escala"]) == (0.3, 0.4, 1.0)

    def ink(screen):
        frame = np.zeros((640, 360, 3), np.uint8)
        captions.draw(frame, "Lendária!", captions.clean(screen), 1.0, 2.0)
        rows, cols = np.nonzero(frame.any(axis=2))
        return (cols.min() + cols.max()) / 2 / 360, (rows.min() + rows.max()) / 2 / 640, cols.max() - cols.min(), rows.max() - rows.min()

    x, y, w, h = ink({"estilo": "destaque", "pos": "livre", "x": 0.6, "y": 0.3, "tamanho": 50})
    assert x == pytest.approx(0.6, abs=0.03) and y == pytest.approx(0.3, abs=0.03)
    x, y, *size = ink({"estilo": "destaque", "pos": "livre", "x": 0.0, "y": 1.0, "tamanho": 50})  # solto no canto
    assert x > 0.1 and y < 0.95 and size == [w, h]  # inteiro, sem cortar
    x, *_ = ink({"estilo": "destaque", "pos": "baixo"})
    assert x == pytest.approx(0.5, abs=0.02)


def test_texts_out_of_the_card_dodge_the_panel_where_the_studio_put_it():
    """Com o painel do topo embaixo, o texto "fora da carta" desvia dele lá embaixo, e o alto do quadro fica livre."""
    from cardline import captions

    cards = [{"card_id": "a", "t": 4.0, "quad": [[0.2, 0.3], [0.8, 0.3], [0.8, 0.6], [0.2, 0.6]]}]
    top = captions.Layout(cards, [], 3.0, 20.0, (1080, 1920))
    low = captions.Layout(cards, [], 3.0, 20.0, (1080, 1920), {"hud": {"pos": "baixo", "s": 1.2}})
    assert top.obstacles(4.0, 5.0)[0][:2] == (0.0, pytest.approx(246 / 1920))
    band = low.obstacles(4.0, 5.0)[0]
    assert band[1] == 1.0 and band[0] == pytest.approx(1 - (38 + 208 * 1.2) / 1920)
    assert low._tag_span(cards[0])[1] <= band[0]  # a etiqueta não desce até o painel


def test_a_turned_text_keeps_the_turn_and_is_drawn_turned_inside_the_frame():
    """Girado com os dedos na prévia, o texto guarda o giro (graus no sentido do relógio, de -180 a 180; 0 não fica) e sai
    girado: deitado de lado, fica mais alto que largo. Solto na borda, girado, continua inteiro no quadro."""
    from cardline import captions

    assert "giro" not in captions.clean({"estilo": "placa", "giro": 0})
    assert captions.clean({"estilo": "placa", "giro": 12.6})["giro"] == 13
    assert captions.clean({"estilo": "placa", "giro": 270})["giro"] == -90
    assert captions.clean({"estilo": "placa", "giro": "x"}) == captions.clean({"estilo": "placa"})

    def ink(screen):
        frame = np.zeros((640, 360, 3), np.uint8)
        captions.draw(frame, "Lendária!", captions.clean(screen), 1.0, 2.0)
        rows, cols = np.nonzero(frame.any(axis=2))
        return cols.min(), cols.max(), rows.min(), rows.max()

    x0, x1, y0, y1 = ink({"estilo": "destaque", "pos": "meio"})
    assert x1 - x0 > y1 - y0  # deitado: mais largo que alto
    x0, x1, y0, y1 = ink({"estilo": "destaque", "pos": "meio", "giro": 90})
    assert y1 - y0 > x1 - x0  # em pé
    # no sentido do relógio: girado 20°, o começo do texto (a esquerda) fica mais alto que o fim
    frame = np.zeros((640, 360, 3), np.uint8)
    captions.draw(frame, "Lendária!", captions.clean({"estilo": "placa", "pos": "meio", "giro": 20}), 1.0, 2.0)
    rows, cols = np.nonzero(frame.any(axis=2))
    left, right = rows[cols < cols.min() + 20].mean(), rows[cols > cols.max() - 20].mean()
    assert left < right
    x0, x1, y0, y1 = ink({"estilo": "destaque", "pos": "livre", "x": 1.0, "y": 0.0, "giro": 45, "tamanho": 60})
    assert x0 > 0 and y0 > 0 and x1 < 359  # no canto, girado: inteiro


def test_text_mode_narrates_without_the_voice(tmp_path, monkeypatch):
    from cardline.collection import save_scan

    monkeypatch.setattr(narration, "unavailable", lambda: "instale a voz")
    subprocess.run([ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "color=c=gray:size=180x320:rate=10:duration=6",
                    "-f", "lavfi", "-i", "sine=frequency=300:duration=6", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-shortest", str(tmp_path / "overlay.mp4")], check=True)
    (tmp_path / "overlay.json").write_text(json.dumps({"intro": 0.0, "summary": 4.5, "end": 6.0}))
    save_scan(tmp_path, {"video": "v.mp4", "cards": [
        {"card_id": "a", "t": 1.0, "name": "Mickey", "rarity": "Common", "foil": False, "pack": 1, "price_usd": 0.1},
        {"card_id": "b", "t": 2.5, "name": "Stitch", "rarity": "Legendary", "foil": False, "pack": 1, "price_usd": 9.0}]})
    run = {"id": 1, "kind": "abertura", "paid": None, "paid_currency": None, "paid_usd": None,
           "options": json.dumps({"narration": True, "narration_mode": "texto"})}
    msg = narration.narrate(Settings(root=tmp_path), run, tmp_path, no_progress)
    assert "textos na tela" in msg and "fala" not in msg and (tmp_path / "narrado.mp4").exists()
    run["options"] = json.dumps({"narration": True})  # de volta à voz: sem ela instalada, o passo explica
    with pytest.raises(RuntimeError, match="instale a voz"):
        narration.narrate(Settings(root=tmp_path), run, tmp_path, no_progress)


def test_the_mode_is_an_option_of_the_pipeline_and_the_studio_draws_the_text(settings):
    with pytest.raises(ValueError):
        finished_run(settings, "x.mp4", narration=True, narration_mode="mímica")
    run_id = finished_run(settings, narration=True, narration_mode="texto")
    assert json.loads(run_row(settings, run_id)["options"])["narration_mode"] == "texto"
    with TestClient(create_app(settings)) as client:
        assert client.get(f"/api/runs/{run_id}").json()["narration"]["mode"] == "texto"
        assert client.get("/api/meta").json()["captions"]["styles"]["manga"] == "Mangá"
        assert client.patch(f"/api/runs/{run_id}", json={"narration_mode": "ambos"}).status_code == 200
        run = run_row(settings, run_id)
        assert json.loads(run["options"])["narration_mode"] == "ambos" and run["resume_from"] == "narrate"
        assert client.patch(f"/api/runs/{run_id}", json={"narration_mode": "voz"}).status_code == 200
        assert "narration_mode" not in json.loads(run_row(settings, run_id)["options"])  # o padrão não fica guardado

        # o texto como peça do Estúdio: o desenho (sem o giro, que a página aplica) e onde ele fica, em frações do quadro
        url = f"/api/runs/{run_id}/studio/text"
        subprocess.run([ffmpeg_exe(), "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=gray:size=180x320:rate=10:duration=2",
                        "-c:v", "libx264", "-pix_fmt", "yuv420p", str(settings.root / run["video"])], check=True)
        piece = client.get(url, params={"t": 9, "texto": "Lucrou!", "estilo": "manga", "cor": "#30D158", "tamanho": 60}).json()
        assert all(0 < piece[k] < 1 for k in ("x", "y", "w", "h"))
        sprite = Image.open(io.BytesIO(base64.b64decode(piece["src"].split(",", 1)[1])))
        assert sprite.mode == "RGBA" and sprite.getpixel((0, 0))[3] < 40 and sprite.getchannel("A").getextrema()[1] == 255
        dropped = {"t": 9, "texto": "Lucrou!", "estilo": "manga", "pos": "livre", "x": 0.5, "y": 0.8}
        moved = client.get(url, params=dropped).json()
        assert moved["y"] == pytest.approx(0.8, abs=0.01) and moved["x"] == pytest.approx(0.5, abs=0.01)
        big = client.get(url, params={**dropped, "tamanho": 120}).json()  # o tamanho vem desenhado; o giro, não
        assert big["w"] == pytest.approx(2 * client.get(url, params={**dropped, "tamanho": 60}).json()["w"], rel=0.1)
        assert client.get(url, params={"t": 1, "texto": "  "}).status_code == 400


# --- música de fundo ----------------------------------------------------------------------------


def test_music_is_kept_per_account_and_mixed_under_the_voice(tmp_path):
    from cardline import music

    settings = Settings(root=tmp_path)
    song = tmp_path / "Minha Música_favorita.mp3"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "sine=frequency=500:duration=3", str(song)], check=True)
    item = music.save(settings, 7, song.read_bytes(), song.name)
    assert item["name"] == "Minha Música favorita" and music.mine(settings, 7) == [item]
    assert music.save(settings, 7, song.read_bytes(), song.name) == item and len(music.mine(settings, 7)) == 1  # não duplica
    assert music.path(settings, 8, item["id"]) is None  # a música de uma conta não serve a outra
    assert music.path(settings, None, "upbeat-loop").exists() and music.name(settings, 7, "upbeat-loop") == "Upbeat Loop"
    with pytest.raises(ValueError):
        music.valid(settings, 8, item["id"])
    with pytest.raises(ValueError):
        music.save(settings, 7, b"nada de som aqui", "x.mp3")

    n = 10 * music.SR  # a faixa de 3 s se repete até o fim, abaixa durante a fala e some no começo e no fim
    duck = narration.ducking(n, [(4.0, 6.0)], sr=music.SR)
    bed = music.bed(music.path(settings, 7, item["id"]), n, duck)
    rms = lambda a, b: float(np.sqrt(np.mean(bed[int(a * music.SR):int(b * music.SR)] ** 2)))  # noqa: E731
    assert bed.shape == (n, 2) and rms(0, 0.05) < rms(1.5, 2.5) / 5 and rms(9.95, 10) < rms(1.5, 2.5) / 5
    assert rms(7.5, 8.5) == pytest.approx(0.1 * 10 ** (music.MUSIC_DB / 20), rel=0.1)  # ~15 dB abaixo da fala
    assert rms(4.6, 5.4) < rms(7.5, 8.5) / 2  # durante a fala, mais baixo
    music.delete(settings, 7, item["id"])
    assert music.mine(settings, 7) == [] and music.path(settings, 7, item["id"]) is None


def test_music_alone_runs_the_last_step_and_the_routes_check_the_owner(settings):
    run_id = finished_run(settings)
    with TestClient(create_app(settings)) as client:
        library = client.get("/api/meta").json()["music"]["library"]
        assert {"id": "upbeat-loop", "name": "Upbeat Loop", "author": "BenjaTheMaker", "group": "Animadas",
                "url": "/musicas/upbeat-loop.ogg"} in library
        assert {m["group"] for m in library} == {"Animadas", "Piratas e aventura", "Magia e mistério", "Épicas"}
        assert client.get("/musicas/upbeat-loop.ogg").status_code == 200
        assert client.patch(f"/api/runs/{run_id}", json={"music": "nao-existe"}).status_code == 400
        assert client.patch(f"/api/runs/{run_id}", json={"music": "upbeat-loop"}).status_code == 200
        run = run_row(settings, run_id)
        assert json.loads(run["options"])["music"] == "upbeat-loop" and run["resume_from"] == "narrate"  # só a mistura

        song = settings.root / "s.mp3"
        subprocess.run([ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "sine=frequency=500:duration=2", str(song)], check=True)
        up = client.post("/api/music", params={"filename": "s.mp3"}, content=song.read_bytes())
        assert up.status_code == 201 and client.get(up.json()["url"]).headers["content-type"] == "audio/mp4"
        assert client.get("/api/meta").json()["music"]["mine"][0]["id"] == up.json()["id"]
        assert client.patch(f"/api/runs/{run_id}", json={"music": up.json()["id"]}).status_code == 200
        assert client.delete("/api/music/upbeat-loop").status_code == 400  # a biblioteca não sai

        with db.connect(settings.db_path) as con:
            con.execute("UPDATE runs SET status = 'done', resume_from = NULL WHERE id = ?", (run_id,))
        narrated = settings.root / run["dir"] / "narrado.mp4"
        narrated.write_bytes(b"video")
        assert client.get(f"/api/runs/{run_id}").json()["narrated"]  # só com a música, o vídeo editado existe
        assert client.patch(f"/api/runs/{run_id}", json={"music": None}).status_code == 200
        assert not narrated.exists() and "music" not in json.loads(run_row(settings, run_id)["options"])  # sem nada, sai


def test_the_music_volume_really_changes_even_when_the_music_is_all_there_is(tmp_path):
    """Sem voz e sem som original, o loudnorm desfaria o volume: o volume final é o da mistura no padrão, e a música
    sobe ou desce de verdade. A prévia toca 10 s nesse volume."""
    from cardline import audio
    from cardline.collection import save_scan

    subprocess.run([ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "color=c=gray:size=180x320:rate=10:duration=12",
                    "-f", "lavfi", "-i", "sine=frequency=900:duration=12", "-filter_complex", "[1:a]volume=0.02[a]",
                    "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
                    str(tmp_path / "overlay.mp4")], check=True)
    (tmp_path / "overlay.json").write_text(json.dumps({"intro": 0.0, "summary": 10.0, "end": 12.0}))
    save_scan(tmp_path, {"video": "v.mp4", "cards": [
        {"card_id": "a", "t": 1.0, "name": "Mickey", "rarity": "Common", "foil": False, "pack": 1, "price_usd": 0.1}]})
    settings = Settings(root=tmp_path)

    def level(volume):
        run = {"id": 1, "kind": "abertura", "paid": None, "paid_currency": None, "paid_usd": None, "user_id": 1,
               "options": json.dumps({"narration": False, "music": "shine-blitz", "music_volume": volume})}
        msg = narration.narrate(settings, run, tmp_path, no_progress)
        a = audio.decode(tmp_path / "narrado.mp4", 48000)[48000 * 2:48000 * 10]
        return 20 * np.log10(np.sqrt((a ** 2).mean())), msg

    low, msg = level(25)
    normal, plain = level(None)
    assert "(25%)" in msg and "%" not in plain
    assert normal - low > 3  # 25% fica bem mais baixo, mesmo sendo quase só música
    run = {"id": 1, "kind": "abertura", "paid": None, "paid_currency": None, "paid_usd": None, "user_id": 1,
           "options": json.dumps({"narration": False, "music": "shine-blitz"})}
    data = narration.preview_sound(settings, run, tmp_path, 80, 3.0)
    clip = tmp_path / "p.m4a"
    clip.write_bytes(data)
    assert 9.0 < len(audio.decode(clip, 48000)) / 48000 < 11.0
    with pytest.raises(ValueError, match="música"):
        narration.preview_sound(settings, {**run, "options": "{}"}, tmp_path, 50, 0.0)


def test_the_music_volume_is_an_option_of_the_pipeline(settings):
    run_id = finished_run(settings)
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/meta").json()["music"]["volumes"] == [5, 100]
        assert client.patch(f"/api/runs/{run_id}", json={"music_volume": 30}).status_code == 200
        run = run_row(settings, run_id)
        assert json.loads(run["options"])["music_volume"] == 30 and run["resume_from"] is None  # sem música, nada a refazer
        assert client.patch(f"/api/runs/{run_id}", json={"music": "upbeat-loop"}).status_code == 200
        with db.connect(settings.db_path) as con:
            con.execute("UPDATE runs SET status = 'done', resume_from = NULL WHERE id = ?", (run_id,))
        assert client.patch(f"/api/runs/{run_id}", json={"music_volume": 52}).status_code == 200
        run = run_row(settings, run_id)
        assert "music_volume" not in json.loads(run["options"]) and run["resume_from"] == "narrate"  # 52 vira 50, o padrão
        assert client.get(f"/api/runs/{run_id}/music/preview", params={"volume": 40}).status_code == 409  # sem o overlay


def test_the_last_step_mixes_only_the_music_when_the_script_is_off(tmp_path):
    from cardline.collection import save_scan

    subprocess.run([ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "color=c=gray:size=180x320:rate=10:duration=4",
                    "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-shortest", str(tmp_path / "overlay.mp4")], check=True)
    (tmp_path / "overlay.json").write_text(json.dumps({"intro": 0.0, "summary": 3.0, "end": 4.0}))
    save_scan(tmp_path, {"video": "v.mp4", "cards": [
        {"card_id": "a", "t": 1.0, "name": "Mickey", "rarity": "Common", "foil": False, "pack": 1, "price_usd": 0.1}]})
    run = {"id": 1, "kind": "abertura", "paid": None, "paid_currency": None, "paid_usd": None, "user_id": 1,
           "options": json.dumps({"narration": False, "music": "shine-blitz"})}
    msg = narration.narrate(Settings(root=tmp_path), run, tmp_path, no_progress)
    assert msg == "sem falas · sem roteiro · música: Shine Blitz" and narration.load_script(tmp_path) is None
    pcm = subprocess.run([ffmpeg_exe(), "-v", "error", "-i", str(tmp_path / "narrado.mp4"), "-vn", "-ac", "1", "-ar", "16000",
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    level = np.frombuffer(pcm, np.float32)[16000:32000]
    assert float(np.sqrt(np.mean(level ** 2))) > 0.01  # o vídeo mudo ganhou a música


# --- a voz de quem abre ---------------------------------------------------------------------------


def test_a_recorded_line_replaces_the_narrator_and_needs_no_text(settings, monkeypatch):
    run_id = finished_run(settings, narration=True)
    take = settings.root / "fala.webm"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono:d=0.5", "-f", "lavfi",
                    "-i", "sine=frequency=300:duration=1.5", "-filter_complex", "[0][1]concat=n=2:v=0:a=1",
                    "-c:a", "libopus", str(take)], check=True)
    with TestClient(create_app(settings)) as client:
        r = client.post(f"/api/runs/{run_id}/narration/recording", content=take.read_bytes())
        assert r.status_code == 201 and r.json()["dur"] == pytest.approx(1.6, abs=0.15)  # o silêncio do começo sai
        name = r.json()["gravacao"]
        assert client.get(f"/api/runs/{run_id}/narration/recording/{name}").headers["content-type"] == "audio/wav"
        assert client.get(f"/api/runs/{run_id}/narration/recording/../roteiro.json").status_code == 404
        assert client.post(f"/api/runs/{run_id}/narration/recording", content=b"isso nao e som").status_code == 400
        lines = [{"t": 1, "texto": "", "gravacao": name}, {"t": 4, "texto": "", "voz": False}]  # a 2ª não tem nada: sai
        assert client.put(f"/api/runs/{run_id}/narration", json={"lines": lines}).status_code == 200
        assert client.get(f"/api/runs/{run_id}").json()["narration"]["lines"] == [{"t": 1.0, "texto": "", "gravacao": name}]

    folder = settings.root / run_row(settings, run_id)["dir"]
    script = narration.load_script(folder)
    path, dur = narration.recorded(folder, script["lines"][0])
    assert path.exists() and dur == pytest.approx(1.6, abs=0.15)
    monkeypatch.setattr(narration, "unavailable", lambda: "instale a voz")  # só gravações: o narrador não é chamado
    monkeypatch.setattr(narration, "Voice", None)
    subprocess.run([ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "color=c=gray:size=180x320:rate=10:duration=4",
                    "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-shortest", str(folder / "overlay.mp4")], check=True)
    (folder / "overlay.json").write_text(json.dumps({"intro": 0.0, "summary": 3.0, "end": 4.0}))
    from cardline.collection import save_scan

    save_scan(folder, {"video": "v.mp4", "cards": [
        {"card_id": "a", "t": 1.0, "name": "Mickey", "rarity": "Common", "foil": False, "pack": 1, "price_usd": 0.1}]})
    msg = narration.narrate(settings, run_row(settings, run_id), folder, no_progress)
    assert msg.startswith("1 fala · roteiro editado")


def test_a_text_stays_on_screen_for_the_time_chosen_on_the_timeline():
    """Esticar o texto na linha do tempo guarda quanto ele fica na tela (`dura`); sem isso, vale o tempo de ler."""
    from cardline import captions

    auto = captions.on_screen("Que carta!", {"estilo": "destaque"})
    assert auto == captions.duration("Que carta!")
    screen = captions.clean({"estilo": "manga", "dura": 6.27})
    assert screen["dura"] == 6.3 and captions.on_screen("Que carta!", screen) == 6.3
    assert captions.clean({"dura": 30})["dura"] == 8.0 and "dura" not in captions.clean({"dura": "muito"})
