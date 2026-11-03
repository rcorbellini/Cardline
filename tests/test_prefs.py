import json
import subprocess

import pytest
from fastapi.testclient import TestClient

from cardline import auth, db
from cardline.config import Settings
from cardline.server import create_app
from cardline.video import ffmpeg_exe, probe


def video(path, seconds):
    subprocess.run([ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", f"testsrc=size=64x64:rate=10:duration={seconds}",
                    "-pix_fmt", "yuv420p", str(path)], check=True)
    return path.read_bytes()


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.Runner.start", lambda self: None)  # as pipelines só entram na fila
    with TestClient(create_app(Settings(root=tmp_path))) as c:
        yield c


def test_the_next_pipeline_starts_with_the_options_of_the_last_one(client, tmp_path):
    first, second = video(tmp_path / "a.mp4", 1), video(tmp_path / "b.mp4", 2)
    assert client.get("/api/auth/me").json()["prefs"] == {}
    bad = client.post("/api/runs?filename=a.mp4&colors=vermelho,azul,verde", content=first)
    assert bad.status_code == 400 and "Cor inválida" in bad.json()["detail"]
    r = client.post("/api/runs?filename=a.mp4&kind=abertura&currency=BRL&paid_currency=BRL&narration=false&partners=true"
                    "&colors=%23112233,%23ff0000,%23FFFFFF", content=first).json()
    colors = {"panel": "#112233", "accent": "#FF0000", "text": "#FFFFFF"}
    assert r["prefs"] == {"verify": False, "detect_foil": False, "currency": "BRL", "overlay": True, "narration": False, "narration_mode": "voz", "music": None, "music_volume": 50, "logo": False,
                          "logo_name": None, "colors": colors, "layout": None, "timeline": None, "mute": False, "top_cards": False, "list_progress": False, "brand": True}  # os parceiros: vale por vídeo
    assert client.get("/api/auth/me").json()["prefs"] == r["prefs"]
    assert client.get(f"/api/runs/{r['id']}").json()["options"]["colors"] == colors
    # o cadastro só tem a conferência: o resto fica como a abertura deixou
    prefs = client.post("/api/runs?filename=b.mp4&kind=cadastro&verify=true", content=second).json()["prefs"]
    assert prefs["verify"] is True and prefs["currency"] == "BRL" and prefs["colors"] == colors


def test_the_overlay_colors_change_on_the_pipeline_and_the_video_waits_to_be_redone(client, tmp_path):
    run_id = client.post("/api/runs?filename=a.mp4&colors=%23112233,%23FF0000,%23FFFFFF",
                         content=video(tmp_path / "a.mp4", 1)).json()["id"]
    con = db.connect(tmp_path / "data" / "cardline.db")
    with con:
        con.execute("UPDATE run_steps SET status = 'done' WHERE run_id = ?", (run_id,))
        con.execute("UPDATE runs SET status = 'done' WHERE id = ?", (run_id,))
    assert client.patch(f"/api/runs/{run_id}", json={"colors": {"panel": "#000000"}}).status_code == 200
    run = client.get(f"/api/runs/{run_id}").json()
    assert run["options"]["colors"] == {"panel": "#000000", "accent": "#F2C14E", "text": "#FFFFFF"}
    assert run["status"] == "stale" and run["resume_from"] == "overlay"
    assert client.patch(f"/api/runs/{run_id}", json={"colors": {"panel": "preto"}}).status_code == 400
    assert client.patch(f"/api/runs/{run_id}", json={"colors": None}).status_code == 200  # de volta às padrão
    assert "colors" not in client.get(f"/api/runs/{run_id}").json()["options"]
    assert client.patch(f"/api/runs/{run_id}", json={"top_cards": True}).status_code == 200
    assert client.get(f"/api/runs/{run_id}").json()["options"]["top_cards"] is True
    assert client.patch(f"/api/runs/{run_id}", json={"list_progress": True}).status_code == 200
    assert client.get(f"/api/runs/{run_id}").json()["options"]["list_progress"] is True
    sealed = client.post("/api/runs?filename=b.mp4&kind=lacrados", content=video(tmp_path / "b.mp4", 2)).json()["id"]
    assert client.patch(f"/api/runs/{sealed}", json={"top_cards": True}).status_code == 400  # só na abertura
    assert client.patch(f"/api/runs/{sealed}", json={"list_progress": True}).status_code == 400


def test_the_place_of_the_logos_goes_with_the_pipeline_the_prefs_and_the_patch(client, tmp_path):
    """O lugar dos logos mexidos no Estúdio vai na criação (JSON na query), fica nas opções e nas preferências, muda
    depois pelo PATCH (o vídeo espera ser refeito) e volta ao padrão com null."""
    import json as js

    spots = {"logo": {"x": 0.5, "y": 0.9, "s": 1.5, "r": 370, "o": 0.3}, "brand": {"s": 0.2, "o": 0.1}, "hud": "?"}
    r = client.post(f"/api/runs?filename=a.mp4&layout={js.dumps(spots)}", content=video(tmp_path / "a.mp4", 1)).json()
    clean = {"logo": {"x": 0.5, "y": 0.9, "s": 1.5, "r": 10, "o": 0.3}, "brand": {"s": 0.7, "o": 0.4}}  # o do cardline não some
    assert r["prefs"]["layout"] == clean
    assert client.get(f"/api/runs/{r['id']}").json()["options"]["layout"] == clean
    assert client.post("/api/runs?filename=b.mp4&layout=[1", content=video(tmp_path / "b.mp4", 2)).status_code == 400
    con = db.connect(tmp_path / "data" / "cardline.db")
    with con:
        con.execute("UPDATE run_steps SET status = 'done' WHERE run_id = ?", (r["id"],))
        con.execute("UPDATE runs SET status = 'done' WHERE id = ?", (r["id"],))
    assert client.patch(f"/api/runs/{r['id']}", json={"layout": {"logo": {"o": 1}}, "mute": True}).status_code == 200
    run = client.get(f"/api/runs/{r['id']}").json()
    assert run["options"]["layout"] == {"logo": {"o": 1.0}} and run["status"] == "stale" and run["resume_from"] == "overlay"
    # o vídeo se ajusta depois de enviar: o que mudou no Estúdio vira o estilo da próxima pipeline; o resto fica como estava
    prefs = auth.prefs(db.connect(tmp_path / "data" / "cardline.db"), 1)
    assert prefs["layout"] == {"logo": {"o": 1.0}} and prefs["mute"] is True and prefs["overlay"] is True
    assert client.patch(f"/api/runs/{r['id']}", json={"layout": None}).status_code == 200
    assert "layout" not in client.get(f"/api/runs/{r['id']}").json()["options"]


def test_existing_database_gets_the_place_for_the_options(tmp_path):
    import sqlite3

    path = tmp_path / "antigo.db"
    old = sqlite3.connect(path)
    old.execute("CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL UNIQUE, plan TEXT NOT NULL"
                " DEFAULT 'free', handle TEXT, public INTEGER NOT NULL DEFAULT 0, name TEXT, picture TEXT,"
                " created_at TEXT NOT NULL, last_login TEXT)")
    old.execute("INSERT INTO users(email, handle, created_at) VALUES ('a@b.c', 'ana', '2026-10-01')")
    old.execute("PRAGMA user_version = 15")
    old.commit()
    old.close()
    from cardline import auth

    con = db.connect(path)
    assert auth.prefs(con, 1) == {}
    assert auth.save_prefs(con, 1, {"currency": "BRL"}) == {"currency": "BRL"}
    assert auth.save_prefs(con, 1, {"verify": True}) == {"currency": "BRL", "verify": True}


def test_the_studio_draws_the_panel_and_the_tag_like_the_video(client, tmp_path):
    """O Estúdio pede o quadro do vídeo e as peças desenhadas pelo código do vídeo, com as cores e o lugar que a pessoa
    está mexendo (sem salvar). Antes de ler as cartas não abre: o Estúdio é a etapa de depois."""
    from cardline.collection import save_scan

    run_id = client.post("/api/runs?filename=a.mp4", content=video(tmp_path / "a.mp4", 3)).json()["id"]
    assert client.get(f"/api/runs/{run_id}/studio").status_code == 409  # as cartas ainda não foram lidas
    quad = [[0.2, 0.4], [0.8, 0.4], [0.8, 0.85], [0.2, 0.85]]  # a carta perto do pé
    con = db.connect(tmp_path / "data" / "cardline.db")
    folder = tmp_path / con.execute("SELECT dir FROM runs WHERE id = ?", (run_id,)).fetchone()["dir"]
    save_scan(folder, {"sets": ["1"], "cards": [
        {"card_id": "a", "name": "Barata", "set": "1", "rarity": "Common", "foil": False, "pack": 1, "t": 0.5, "price_usd": 0.2, "quad": quad},
        {"card_id": "b", "name": "Cara", "set": "1", "rarity": "Rare", "foil": False, "pack": 1, "t": 1.5, "price_usd": 9.0, "quad": quad}]})
    data = client.get(f"/api/runs/{run_id}/studio").json()
    assert [m["label"] for m in data["moments"]] == ["1 · Barata", "2 · Cara"]
    assert data["t"] == pytest.approx(1.5 + 0.65) and data["frame"].startswith("data:image/jpeg")  # a mais cara primeiro
    assert data["hud"]["src"].startswith("data:image/png") and data["hud"]["y"] < 0.2 and data["tag"]["y"] > 0.6
    low = client.get(f"/api/runs/{run_id}/studio", params={"t": 1.0, "layout": '{"hud": {"pos": "baixo"}, "tag": {"s": 1.2}}'}).json()
    assert low["hud"]["y"] > 0.8 and low["hud"]["pos"] == "baixo" and low["tag"]["s"] == 1.2
    assert low["tag"]["y"] < 0.4  # a etiqueta subiu para cima da carta: embaixo é do painel
    assert client.get(f"/api/runs/{run_id}/studio", params={"colors": "azul"}).status_code == 400


def test_the_studio_timeline_stretches_the_cover_and_the_summary_and_the_next_pipeline_keeps_it(client, tmp_path):
    """A linha do tempo do Estúdio estica a capa e o resumo: o plano dos tempos (o mesmo do gerador do vídeo) anda junto, o
    vídeo fica desatualizado e a próxima pipeline sai com os mesmos tempos. A cópia leve do vídeo toca a prévia."""
    from cardline.collection import save_scan

    run_id = client.post("/api/runs?filename=a.mp4&paid=5&paid_currency=USD", content=video(tmp_path / "a.mp4", 3)).json()["id"]
    con = db.connect(tmp_path / "data" / "cardline.db")
    folder = tmp_path / con.execute("SELECT dir FROM runs WHERE id = ?", (run_id,)).fetchone()["dir"]
    save_scan(folder, {"sets": ["1"], "cards": [
        {"card_id": "a", "name": "Barata", "set": "1", "rarity": "Common", "foil": False, "pack": 1, "t": 0.5, "price_usd": 2.0},
        {"card_id": "b", "name": "Cara", "set": "1", "rarity": "Rare", "foil": False, "pack": 1, "t": 2.8, "price_usd": 9.0}]})
    with con:
        con.execute("UPDATE run_steps SET status = 'done' WHERE run_id = ?", (run_id,))
        con.execute("UPDATE runs SET status = 'done' WHERE id = ?", (run_id,))
    plan = client.get(f"/api/runs/{run_id}/studio", params={"t": 1.0}).json()["plan"]
    assert plan["intro"] == 3.0 and plan["outro"] == 4.0 and plan["cards"] == [0.5, 2.8]
    assert plan["hold"] > 0  # a última carta chega perto do fim: o último quadro fica até a soma terminar
    assert plan["summary"] == pytest.approx(3.0 + 3.0 + plan["hold"]) and plan["end"] == pytest.approx(plan["summary"] + 4.0)
    assert plan["celebration"] > 3.0 + 2.8  # a soma passa dos US$ 5 pagos na carta cara
    assert client.patch(f"/api/runs/{run_id}", json={"timeline": {"intro": 5.25, "outro": 99}}).status_code == 200
    row = con.execute("SELECT options, resume_from FROM runs WHERE id = ?", (run_id,)).fetchone()  # as cartas de teste não estão no catálogo
    assert json.loads(row["options"])["timeline"] == {"intro": 5.2, "outro": 8.0} and row["resume_from"] == "overlay"
    later = client.get(f"/api/runs/{run_id}/studio", params={"t": 1.0}).json()["plan"]
    assert later["intro"] == 5.2 and later["end"] == pytest.approx(plan["end"] + 2.2 + 4.0)
    assert client.get("/api/auth/me").json()["prefs"]["timeline"] == {"intro": 5.2, "outro": 8.0}
    preview = client.get(f"/api/runs/{run_id}/studio/video")
    assert preview.status_code == 200 and preview.headers["content-type"] == "video/mp4" and (folder / "previa.mp4").exists()
    # a próxima pipeline já nasce com os tempos (vêm das preferências, no formulário)
    second = client.post("/api/runs?filename=b.mp4&timeline=%7B%22intro%22%3A%204%7D", content=video(tmp_path / "b.mp4", 2)).json()
    assert client.get(f"/api/runs/{second['id']}").json()["options"]["timeline"] == {"intro": 4.0}



def test_the_studio_turns_a_video_filmed_lying_down_and_suggests_the_turn(client, tmp_path):
    """O vídeo gravado com o celular deitado sai de lado. O Estúdio sugere o giro pelo contorno das cartas, e girar é uma
    opção do vídeo: o quadro do Estúdio vem em pé, o vídeo fica desatualizado e a próxima pipeline não herda o giro."""
    from cardline.collection import save_scan

    raw = tmp_path / "deitado.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "testsrc=size=128x64:rate=10:duration=3", "-pix_fmt", "yuv420p",
                    str(raw)], check=True)
    run_id = client.post("/api/runs?filename=deitado.mp4", content=raw.read_bytes()).json()["id"]
    con = db.connect(tmp_path / "data" / "cardline.db")
    folder = tmp_path / con.execute("SELECT dir FROM runs WHERE id = ?", (run_id,)).fetchone()["dir"]
    lying = [[0.2, 0.6], [0.2, 0.4], [0.8, 0.4], [0.8, 0.6]]  # o alto da carta à esquerda
    save_scan(folder, {"sets": ["1"], "cards": [
        {"card_id": "a", "name": "Barata", "set": "1", "rarity": "Common", "foil": False, "pack": 1, "t": 0.5, "price_usd": 2.0, "quad": lying}]})
    (folder / "track.json").write_text(json.dumps([{"t": i / 10, "matches": [{"card": "a", "inliers": 40, "quad": lying}]} for i in range(30)]))
    with con:
        con.execute("UPDATE run_steps SET status = 'done' WHERE run_id = ?", (run_id,))
        con.execute("UPDATE runs SET status = 'done' WHERE id = ?", (run_id,))
    data = client.get(f"/api/runs/{run_id}/studio", params={"t": 1.0}).json()
    assert data["turn"] == 0 and data["turn_hint"] == 90 and data["size"][0] > data["size"][1]
    assert client.patch(f"/api/runs/{run_id}", json={"turn": 45}).status_code == 400
    assert client.patch(f"/api/runs/{run_id}", json={"turn": 90}).status_code == 200
    row = con.execute("SELECT options, resume_from FROM runs WHERE id = ?", (run_id,)).fetchone()
    assert json.loads(row["options"])["turn"] == 90 and row["resume_from"] == "overlay"
    data = client.get(f"/api/runs/{run_id}/studio", params={"t": 1.0}).json()
    assert data["turn"] == 90 and data["size"][0] < data["size"][1]  # em pé
    assert "turn" not in (client.get("/api/auth/me").json()["prefs"] or {})  # o giro é de um vídeo
    assert client.patch(f"/api/runs/{run_id}", json={"turn": 0}).status_code == 200
    assert "turn" not in json.loads(con.execute("SELECT options FROM runs WHERE id = ?", (run_id,)).fetchone()["options"])

@pytest.mark.contas
def test_video_templates_keep_the_style_by_name_without_the_cuts_and_the_free_plan_keeps_two(tmp_path, monkeypatch):
    """O modelo guarda o estilo do vídeo com um nome (o mesmo nome substitui o de antes), sem os cortes, que são de um vídeo.
    O plano grátis guarda 2; o administrador, sem limite."""
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-12"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-12"))
    settings = Settings(root=tmp_path, admin_email="dono@teste.dev")
    with TestClient(create_app(settings)) as c:
        con = db.connect(settings.db_path)
        auth.upsert_user(con, "dono@teste.dev", "Dono Silva")
        user = auth.upsert_user(con, "amiga@teste.dev", "Amiga")
        c.cookies.set(auth.COOKIE, auth.new_session(con, user.id))
        style = {"colors": {"panel": "#000000"}, "timeline": {"intro": 5, "segments": [{"de": 1, "ate": 3, "fora": True}]},
                 "music": "spooky-waltz", "music_volume": 300, "narration": True, "narration_mode": "texto", "logo": False, "x": 1}
        first = c.post("/api/templates", json={"name": "  Lorcana   escuro ", "style": style})
        assert first.status_code == 201
        t = first.json()
        assert t["name"] == "Lorcana escuro" and t["style"] == {"narration": True, "logo": False, "narration_mode": "texto",
            "music": "spooky-waltz", "music_volume": 100, "colors": {"panel": "#000000", "accent": "#F2C14E", "text": "#FFFFFF"},
            "timeline": {"intro": 5.0}}  # sem os cortes nem o que não é do estilo
        again = c.post("/api/templates", json={"name": "lorcana ESCURO", "style": {"mute": True}}).json()
        assert again["id"] == t["id"] and again["style"] == {"mute": True}  # o mesmo nome: substitui
        assert c.post("/api/templates", json={"name": "Magic", "style": {}}).status_code == 201
        full = c.post("/api/templates", json={"name": "Pokémon", "style": {}})
        assert full.status_code == 403 and "2 modelos" in full.json()["detail"]
        assert [x["name"] for x in c.get("/api/templates").json()["items"]] == ["Magic", "lorcana ESCURO"]
        assert c.get("/api/auth/me").json()["prefs"]["templates"][0]["name"] == "Magic"  # a página lê das preferências
        assert c.patch(f"/api/templates/{t['id']}", json={"name": "Magic"}).status_code == 400  # o nome já existe
        assert c.patch(f"/api/templates/{t['id']}", json={"name": "Escuro"}).json()["name"] == "Escuro"
        assert c.delete(f"/api/templates/{t['id']}").json() == {"ok": True}
        assert c.delete(f"/api/templates/{t['id']}").status_code == 404
        assert c.post("/api/templates", json={"name": " ", "style": {}}).status_code == 400


def _upload(client, data, name):
    up = client.post("/api/uploads", json={"filename": name, "size": len(data)}).json()["id"]
    assert client.put(f"/api/uploads/{up}?offset=0", content=data).status_code == 200
    return up


def test_a_recording_with_both_cameras_keeps_the_front_one_as_a_layer_of_the_video(client, tmp_path):
    """Gravando pelo cardline com as duas câmeras, a traseira é o vídeo da pipeline e a frontal vira uma camada dele: no canto
    por padrão, e no Estúdio dá para mudar o lugar, o tamanho, dividir a tela ou tirar do vídeo. A camada é deste vídeo: não vai
    para a próxima pipeline. O cadastro não gera vídeo, então não aceita a câmera frontal."""
    from cardline.collection import save_scan

    main = _upload(client, video(tmp_path / "traseira.mp4", 3), "traseira.mp4")
    front = tmp_path / "frontal.webm"
    # como o navegador grava: o WebM sai aos pedaços, sem a duração no cabeçalho (o servidor escreve)
    front.write_bytes(subprocess.run([ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "testsrc=size=48x64:rate=10:duration=3",
                                      "-c:v", "libvpx", "-f", "webm", "pipe:1"], capture_output=True, check=True).stdout)
    assert probe(front).duration == 0
    cam = _upload(client, front.read_bytes(), "frontal.webm")
    no = client.post(f"/api/runs?filename=t.mp4&kind=cadastro&upload={main}&camera2={cam}")
    assert no.status_code == 400 and "cadastro" in no.json()["detail"]
    body = client.post(f"/api/runs?filename=traseira.mp4&upload={main}&camera2={cam}&camera2_offset=0.4").json()
    run_id = body["id"]
    con = db.connect(tmp_path / "data" / "cardline.db")
    row = con.execute("SELECT dir, options FROM runs WHERE id = ?", (run_id,)).fetchone()
    folder = tmp_path / row["dir"]
    assert json.loads(row["options"])["camera2"] == {"file": "camera2.webm", "offset": 0.4} and (folder / "camera2.webm").is_file()
    assert probe(folder / "camera2.webm").duration == pytest.approx(3, abs=0.2)
    assert not list((tmp_path / "runs" / "_incoming").glob("*"))  # nada ficou parado no servidor
    save_scan(folder, {"sets": ["1"], "cards": [
        {"card_id": "a", "name": "Barata", "set": "1", "rarity": "Common", "foil": False, "pack": 1, "t": 0.5, "price_usd": 2.0,
         "quad": [[0.4, 0.4], [0.6, 0.4], [0.6, 0.6], [0.4, 0.6]]}]})
    with con:
        con.execute("UPDATE run_steps SET status = 'done' WHERE run_id = ?", (run_id,))
        con.execute("UPDATE runs SET status = 'done' WHERE id = ?", (run_id,))
    cam_data = client.get(f"/api/runs/{run_id}/studio", params={"t": 1.0}).json()["camera"]
    assert cam_data["aspect"] == pytest.approx(48 / 64) and cam_data["box"]["x"] > 0.5 and cam_data["box"]["y"] > 0.5  # embaixo, à direita
    preview = client.get(f"/api/runs/{run_id}/studio/camera")
    assert preview.status_code == 200 and (folder / "previa-camera2.mp4").exists()
    # o Estúdio muda o lugar e divide a tela; o arquivo e o atraso continuam os da gravação
    assert client.patch(f"/api/runs/{run_id}", json={"camera2": {"mode": "girar"}}).status_code == 400
    assert client.patch(f"/api/runs/{run_id}", json={"camera2": {"mode": "dividir", "x": 0.2, "y": 0.3, "s": 9,
                                                                    "file": "../../segredo"}}).status_code == 200
    row = con.execute("SELECT options, resume_from FROM runs WHERE id = ?", (run_id,)).fetchone()
    assert json.loads(row["options"])["camera2"] == {"file": "camera2.webm", "offset": 0.4, "mode": "dividir", "x": 0.2, "y": 0.3, "s": 2.0}
    assert row["resume_from"] == "overlay"
    assert "camera2" not in (client.get("/api/auth/me").json()["prefs"] or {})
    assert client.patch(f"/api/runs/{run_id}", json={"camera2": None}).status_code == 200  # volta ao canto, com a gravação
    assert json.loads(con.execute("SELECT options FROM runs WHERE id = ?", (run_id,)).fetchone()["options"])["camera2"] == {
        "file": "camera2.webm", "offset": 0.4}
    plain = client.post("/api/runs?filename=c.mp4", content=video(tmp_path / "c.mp4", 4)).json()["id"]
    assert client.patch(f"/api/runs/{plain}", json={"camera2": {"mode": "canto"}}).status_code == 400  # sem a gravação, sem camada


def test_many_media_share_the_new_list_created_by_the_first_one(client, tmp_path):
    """Várias mídias viram uma pipeline cada. A lista nova do cadastro nasce no primeiro envio, e a resposta diz o id dela,
    para os outros envios entrarem na mesma lista em vez de criar outra."""
    first = client.post("/api/runs?filename=a.mp4&kind=cadastro&new_list=Fichário", content=video(tmp_path / "a.mp4", 1)).json()
    assert len(first["lists"]) == 1
    second = client.post(f"/api/runs?filename=b.mp4&kind=cadastro&lists={first['lists'][0]}", content=video(tmp_path / "b.mp4", 2)).json()
    assert second["lists"] == first["lists"]
    con = db.connect(tmp_path / "data" / "cardline.db")
    assert con.execute("SELECT COUNT(*) FROM lists").fetchone()[0] == 1
