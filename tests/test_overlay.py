import json
import subprocess

import numpy as np
import pytest
from PIL import Image

from cardline import db, narration
from cardline.collection import save_scan
from cardline.config import Settings
from cardline.money import Money
from cardline.overlay import Overlay, render, timing
from cardline.video import ffmpeg_exe, probe


def card(t, name, rarity="Common", price=0.1, pack=1):
    return {"card_id": f"crd_{name}", "t": t, "name": name, "version": None, "rarity": rarity, "foil": False,
            "pack": pack, "set": "1", "price_usd": price, "quad": None}


def booster():
    img = Image.new("RGBA", (300, 520), (0, 0, 0, 0))
    img.paste((200, 40, 60, 255), (20, 20, 280, 500))
    return img


@pytest.fixture
def overlay():
    scan = {"cards": [card(1.0, "Mickey"), card(1.6, "Stitch", "Rare", 0.9)]}
    return Overlay(scan, Money("BRL", 5.0), (360, 640), 12, paid_usd=8.0, icons={"1": booster()},
                   names={"1": "The First Chapter"}, paid=(40.0, "BRL"), intro=3.0)


def test_cover_starts_on_the_first_frame_and_lands_on_the_video_with_the_panel(overlay):
    first = np.random.default_rng(1).integers(0, 255, (640, 360, 3), dtype=np.uint8)
    dim = first.astype(np.float32) * 0.5
    assert np.array_equal(overlay.intro_frame(first.astype(np.float32), dim, 0.0), first)  # nada por cima ainda
    middle = overlay.intro_frame(first.astype(np.float32), dim, 1.5)
    assert np.abs(middle.astype(int) - first).mean() > 20  # booster, painel e fundo escurecido
    # no fim, o booster pousou no ícone do painel: igual ao primeiro quadro do vídeo com o painel desenhado
    video_start = first.copy()
    overlay.draw(video_start, 0.0)
    end = overlay.intro_frame(first.astype(np.float32), dim, 3.0)
    assert np.abs(end.astype(int) - video_start).mean() < 1.5


def test_applause_comes_when_the_running_total_reaches_the_paid_value():
    scan = {"cards": [card(1.0, "A", price=3.0), card(2.0, "B", price=3.0), card(3.0, "C", price=4.0)]}
    paid = lambda usd: Overlay(scan, Money("BRL", 5.0), (360, 640), 12, paid_usd=usd)  # noqa: E731
    from cardline.overlay import COUNT_UP, FLY, POP_IN
    arrive = lambda t: t + POP_IN + FLY  # noqa: E731
    # pagou 5: a primeira carta (3) não paga; a segunda leva a soma a 6, e os 5 são alcançados no meio da contagem
    assert paid(5.0).celebration_time() == pytest.approx(arrive(2.0) + COUNT_UP * 2 / 3)
    assert paid(3.0).celebration_time() == pytest.approx(arrive(1.0) + COUNT_UP)
    assert paid(11.0).celebration_time() is None  # o booster não se pagou: sem aplausos
    assert paid(None).celebration_time() is None


def test_cover_shows_the_value_as_informed(overlay):
    sprites = overlay._cover_sprites()
    assert sprites["images"][0].height > 0.35 * 640  # o booster é o destaque
    no_paid = Overlay({"cards": [card(1.0, "Mickey")]}, Money("BRL", 5.0), (360, 640), 12, icons={}, intro=3.0)
    assert no_paid._cover_sprites()["panel"].height < sprites["panel"].height  # sem valor, só o set


def test_render_puts_the_cover_before_the_video_and_delays_the_sound(tmp_path):
    settings = Settings(root=tmp_path, output_short_side=360, intro_seconds=1.0, outro_seconds=1.0)
    source = tmp_path / "abertura.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "testsrc=size=360x640:rate=30:duration=2",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=2", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-shortest", str(source)], check=True)
    con = db.connect(settings.db_path)
    db.upsert_set(con, {"code": "1", "id": "set_1", "name": "The First Chapter", "released_at": "2023-08-18"})
    con.commit()
    scan = {"video": "abertura.mp4", "cards": [card(0.5, "Mickey"), card(1.2, "Stitch", "Rare", 0.9)]}
    out = tmp_path / "overlay.mp4"
    render(settings, scan, out, Money("BRL", 5.0), lambda *a: None, paid_usd=8.0, paid=40.0, paid_currency="BRL")

    meta = timing(out)
    assert meta["intro"] == 1.0 and meta["end"] == pytest.approx(meta["summary"] + 1.0)
    assert meta["sounds"] == [1.5, 2.2]  # o "ka-ching" de cada carta, contando a capa
    assert meta["celebration"] is None  # as cartas valem US$ 1,00 e o booster custou US$ 8: sem aplausos
    assert probe(out).duration == pytest.approx(meta["end"], abs=0.15)
    assert out.with_suffix(".jpg").exists()  # a capa vira a imagem do vídeo na página
    pcm = subprocess.run([ffmpeg_exe(), "-v", "error", "-i", str(out), "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    audio = np.frombuffer(pcm, np.float32)
    rms = lambda a, b: float(np.sqrt(np.mean(audio[int(a * 16000):int(b * 16000)] ** 2)))  # noqa: E731
    assert rms(0.0, 0.9) < 0.01  # silêncio durante a capa
    assert rms(1.3, 2.7) > 0.05  # o som original começa junto com o vídeo


def test_without_the_original_sound_only_the_effects_play(tmp_path):
    # sem o "ka-ching" (volume 0) e sem aplausos, o vídeo sem o som original fica mudo; a narração lê o "mute"
    settings = Settings(root=tmp_path, output_short_side=360, intro_seconds=1.0, outro_seconds=1.0, card_sound_volume=0)
    source = tmp_path / "abertura.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "testsrc=size=360x640:rate=30:duration=2",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=2", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-shortest", str(source)], check=True)
    con = db.connect(settings.db_path)
    db.upsert_set(con, {"code": "1", "id": "set_1", "name": "The First Chapter", "released_at": "2023-08-18"})
    con.commit()
    scan = {"video": "abertura.mp4", "cards": [card(0.5, "Mickey")]}
    level = {}
    for mute in (False, True):
        out = tmp_path / f"overlay-{mute}.mp4"
        render(settings, scan, out, Money("BRL", 5.0), lambda *a: None, mute=mute)
        pcm = subprocess.run([ffmpeg_exe(), "-v", "error", "-i", str(out), "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le",
                              "-"], capture_output=True, check=True).stdout
        audio = np.frombuffer(pcm, np.float32)[int(1.3 * 16000):int(2.7 * 16000)]
        level[mute] = float(np.sqrt(np.mean(audio ** 2)))
        assert timing(out).get("mute", False) is mute  # sem a chave, o .json fica como era
    assert level[False] > 0.05 and level[True] < 0.005


def test_narration_counts_the_cover_and_edited_scripts_follow_it(tmp_path):
    save_scan(tmp_path, {"video": "v.mp4", "cards": [card(1.1, "Mickey"), card(3.4, "Stitch", "Rare")]})
    (tmp_path / "overlay.json").write_text(json.dumps({"intro": 3.0, "summary": 29.1, "end": 33.1}))
    run = {"paid": 40.0, "paid_currency": "BRL", "paid_usd": 8.0}
    tl = narration.timeline(Settings(root=tmp_path), run, tmp_path)
    assert [c["t"] for c in tl.cards] == pytest.approx([4.1, 6.4]) and tl.intro == 3.0 and tl.summary == 29.1

    narration.edit_script(tmp_path, [{"t": 0.2, "texto": "Abertura"}, {"t": 3.6, "texto": "Uma rara!"}])
    script = narration.follow_intro(tmp_path, narration.load_script(tmp_path), 3.0)  # editado antes da capa existir
    assert [line["t"] for line in script["lines"]] == [3.2, 6.6]
    assert narration.load_script(tmp_path)["intro"] == 3.0
    assert narration.follow_intro(tmp_path, script, 3.0) == script  # já está em dia


def test_logo_is_stamped_semi_transparent_in_the_corner():
    scan = {"cards": [card(1.0, "Mickey")]}
    red = Image.new("RGBA", (400, 400), (255, 0, 0, 255))
    ov = Overlay(scan, Money("USD", 1.0), (1080, 1920), 12, logo=red, logo_corner="top-right", logo_opacity=0.5)
    frame = np.zeros((1920, 1080, 3), np.uint8)
    ov.stamp(frame)
    x, y = ov.logo_xy
    assert ov.logo.shape[:2] == (110, 110) and (x, y) == (1080 - 20 - 110, 20)  # 110 px num vídeo de 1080, no canto
    assert tuple(frame[y + 55, x + 55]) == (127, 0, 0)  # metade da opacidade sobre o preto
    assert not frame[:, :x].any() and not frame[y + 110:].any()  # o resto do quadro fica igual
    hud, cx, cy, _, _ = ov._hud_at(2.0)
    panel = hud.getchannel("A").point(lambda a: 255 if a > 128 else 0).getbbox()  # o painel, sem a sombra
    assert cx - hud.width / 2 + panel[2] <= x  # não cobre o painel do topo


def test_the_logos_go_where_the_studio_put_them_and_stay_the_same_without_it():
    """No Estúdio a pessoa muda o lugar, o tamanho, o giro e a transparência dos logos. Sem nada mexido, o canto fica
    igual pixel a pixel; mexido, o logo sai com o centro onde ela pôs, inteiro no quadro, e o do cardline não some."""
    from cardline.overlay import parse_layout

    scan = {"cards": [card(1.0, "Mickey")]}
    red = Image.new("RGBA", (400, 200), (255, 0, 0, 255))
    green = Image.new("RGBA", (200, 200), (0, 255, 0, 255))

    def stamped(layout):
        ov = Overlay(scan, Money("USD", 1.0), (1080, 1920), 12, logo=red, logo_opacity=0.6, brand=green, layout=layout)
        frame = np.zeros((1920, 1080, 3), np.uint8)
        ov.stamp(frame)
        return frame

    assert parse_layout(None) is None and parse_layout({"logo": {"s": 1}}) is None  # tudo no padrão
    assert parse_layout({"brand": {"s": 0.1, "o": 0}}) == {"brand": {"s": 0.7, "o": 0.4}}
    assert parse_layout({"logo": {"x": 2, "y": -1, "r": -190}}) == {"logo": {"x": 1.0, "y": 0.0, "r": 170}}
    with pytest.raises(ValueError):
        parse_layout("[1, 2]")
    assert (stamped(None) == stamped({})).all()
    frame = stamped(parse_layout({"logo": {"x": 0.5, "y": 0.5, "s": 2, "o": 1}}))
    rows, cols = np.nonzero(frame[..., 0] > 200)
    assert (cols.min() + cols.max()) / 2 == pytest.approx(540, abs=2) and (rows.min() + rows.max()) / 2 == pytest.approx(960, abs=2)
    assert cols.max() - cols.min() + 1 == 220  # o dobro dos 110 px do canto
    frame = stamped(parse_layout({"logo": {"x": 1, "y": 1, "r": 90, "o": 1}}))  # no canto de baixo, em pé
    rows, cols = np.nonzero(frame[..., 0] > 200)
    assert cols.max() == 1079 and rows.max() == 1919 and rows.max() - rows.min() > cols.max() - cols.min()
    frame = stamped(parse_layout({"brand": {"x": 0.5, "y": 0.8, "o": 0.4}}))
    assert frame[1536, 540, 1] == round(255 * 0.4) and not frame[20 + 50, 20 + 50].any()  # o do cardline saiu do canto


def test_the_top_panel_goes_down_and_grows_and_the_tag_follows():
    """No Estúdio o painel do topo vai para baixo e muda de tamanho, e a etiqueta muda de tamanho. Embaixo, o painel sai
    do topo, a etiqueta da carta que não cabe abaixo dela vai para cima (não para o pé, que é do painel) e o preço voa
    para o total lá embaixo."""
    from cardline.overlay import parse_layout

    assert parse_layout({"hud": {"pos": "baixo", "s": 3}, "tag": {"s": 0.1}}) == {"hud": {"pos": "baixo", "s": 1.25},
                                                                                  "tag": {"s": 0.8}}
    assert parse_layout({"hud": {"pos": "alto", "s": 1}}) is None  # o padrão não fica
    low = [[0.2, 0.55], [0.8, 0.55], [0.8, 0.9], [0.2, 0.9]]  # a carta perto do pé: a etiqueta não cabe embaixo
    scan = {"cards": [{**card(1.0, "Mickey"), "quad": low}]}

    def drawn(layout, t=0.5):
        ov = Overlay(scan, Money("USD", 1.0), (1080, 1920), 12, layout=parse_layout(layout))
        frame = np.zeros((1920, 1080, 3), np.uint8)
        ov.draw(frame, t)
        return ov, frame

    ov, frame = drawn(None)
    assert frame[:300].any() and not frame[1700:].any()  # o painel no alto, o pé livre
    ov, frame = drawn({"hud": {"pos": "baixo"}})
    assert not frame[:300].any() and frame[1650:].any()  # embaixo
    assert ov.tag_pos[0][1] < 0.55 * 1920  # a etiqueta subiu para cima da carta
    assert ov.hud_top > 1600 and ov.hud_bottom == 0
    _, small = drawn(None)
    _, big = drawn({"hud": {"s": 1.25}})
    width = lambda f: np.ptp(np.nonzero(f[:400].any(axis=(0, 2)))[0])
    assert width(big) == pytest.approx(width(small) * 1.25, rel=0.03)
    plain = Overlay(scan, Money("USD", 1.0), (1080, 1920), 12)
    small_tag = Overlay(scan, Money("USD", 1.0), (1080, 1920), 12, layout=parse_layout({"tag": {"s": 0.8}}))
    assert small_tag.tags[0].width == round(plain.tags[0].width * 0.8)


def test_logos_are_kept_as_png_by_content(tmp_path):
    from cardline import logo

    s = Settings(root=tmp_path)
    buf = __import__("io").BytesIO()
    Image.new("RGB", (1600, 800), (10, 20, 30)).save(buf, "JPEG")
    name = logo.save(s, buf.getvalue())
    assert name.endswith(".png") and logo.load(s, name).size == (600, 300)  # no máximo 600 de lado, com transparência
    assert logo.save(s, buf.getvalue()) == name  # o mesmo arquivo não duplica
    assert logo.path(s, "../cardline.db") is None and logo.default(s) is None
    with pytest.raises(ValueError):
        logo.save(s, b"isto nao e imagem")


def test_overlay_colors_paint_the_panels_and_keep_the_text_readable():
    from cardline.overlay import INK, Theme, parse_colors

    assert parse_colors({"panel": "#0c1126"}) is None and Theme.of(None) == Theme()  # as padrão
    light = Theme.of("#FFFFFF,#1A237E,#222222")  # painel branco, destaque azul-escuro, texto quase preto
    assert light.light and light.ink != INK  # no destaque escuro, o texto do ícone fica claro
    assert light.price(30.0)[:3] != Theme().price(30.0)[:3]  # num painel claro, o preço escurece para dar para ler
    scan = {"cards": [card(1.0, "Mickey", price=30.0)]}
    ov = Overlay(scan, Money("USD"), (360, 640), 12, theme=light)
    hud = np.asarray(ov._hud(1, 1, "US$ 30,00", ("#AEB7C2",), None))
    assert min(hud[hud.shape[0] // 2, hud.shape[1] // 2][:3]) > 220  # o fundo do painel é o branco escolhido


def test_the_cover_can_show_the_most_valuable_cards_that_come_in_the_booster(tmp_path):
    from cardline.index import image_path
    from cardline.overlay import CHASE_EXTRA, chase_cards

    settings = Settings(root=tmp_path, output_short_side=360, intro_seconds=1.0, outro_seconds=0.5)
    con = db.connect(settings.db_path)
    db.upsert_set(con, {"code": "1", "id": "set_1", "name": "The First Chapter", "released_at": "2023-08-18"})
    rows = [  # (id, raridade, normal, foil)
        ("crd_enc", "Enchanted", None, 300.0), ("crd_leg", "Legendary", 20.0, 90.0), ("crd_rare", "Rare", 5.0, 6.0),
        ("crd_promo", "Promo", 999.0, None), ("crd_semimg", "Super_rare", 150.0, None), ("crd_com", "Common", 0.1, 0.5),
    ]
    with con:
        for cid, rar, usd, foil in rows:
            con.execute("INSERT INTO cards(id, set_code, number, name, rarity, usd, usd_foil) VALUES (?, '1', ?, ?, ?, ?, ?)",
                        (cid, cid, cid, rar, usd, foil))
    for cid, *_ in rows:
        if cid != "crd_semimg":  # essa não baixou a imagem: fica de fora
            path = image_path(settings, "1", cid)
            path.parent.mkdir(parents=True, exist_ok=True)
            Image.new("RGBA", (244, 340), (30, 90, 160, 255)).save(path, format="PNG")
    top = chase_cards(settings, con, ["1"])
    # a promo não sai no booster; a lendária vale mais como foil; a encantada só existe em foil (sem o selo)
    assert [(c["card_id"], c["price_usd"], c["foil"]) for c in top] == [
        ("crd_enc", 300.0, False), ("crd_leg", 90.0, True), ("crd_rare", 6.0, True)]

    scan = {"cards": [card(0.5, "Mickey")]}
    ov = Overlay(scan, Money("USD"), (360, 640), 12, icons={"1": booster()}, names={"1": "The First Chapter"},
                 paid=(5.0, "USD"), intro=3.0, chase=top)
    cover = ov._cover_sprites()
    assert [c["rank"] for c in cover["cards"]] == [1, 0, 2]  # a mais valiosa no meio
    panel_top = cover["panel_cy"] - cover["panel"].height / 2
    for c in cover["cards"]:  # tudo dentro do quadro, e os preços acima do painel do valor
        assert 0 < c["x"] - c["card"].width / 2 and c["x"] + c["card"].width / 2 < 360
        assert c["chip_y"] + c["chip"].height / 2 < panel_top + 24 * ov.u  # (a sombra do painel pode encostar)
    first = np.zeros((640, 360, 3), np.uint8)
    without = Overlay(scan, Money("USD"), (360, 640), 12, icons={"1": booster()}, names={"1": "The First Chapter"},
                      paid=(5.0, "USD"), intro=3.0)
    with_cards = ov.intro_frame(first.astype(np.float32), first.astype(np.float32), 1.8)
    plain = without.intro_frame(first.astype(np.float32), first.astype(np.float32), 1.8)
    row = slice(round(cover["cards"][0]["y"]) - 20, round(cover["cards"][0]["y"]) + 20)
    assert with_cards[row].mean() > plain[row].mean() + 10  # as cartas aparecem onde antes era só o fundo

    source = tmp_path / "abertura.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "testsrc=size=360x640:rate=30:duration=1",
                    "-pix_fmt", "yuv420p", str(source)], check=True)
    out = tmp_path / "overlay.mp4"
    render(settings, {"video": "abertura.mp4", "cards": [card(0.3, "Mickey")]}, out, Money("USD"), lambda *a: None,
           top_cards=True)
    meta = timing(out)
    assert meta["intro"] == 1.0 + CHASE_EXTRA and [c["card_id"] for c in meta["chase"]] == ["crd_enc", "crd_leg", "crd_rare"]


def test_the_list_progress_card_shows_after_a_marked_card_and_the_bar_climbs():
    scan = {"cards": [card(1.0, "Mickey"), card(5.0, "Stitch")]}
    events = [[{"list": 1, "name": "Todas as épicas", "before": 3, "after": 4, "total": 10}], []]
    base = Overlay(scan, Money("USD", 1.0), (360, 640), 12)
    ov = Overlay(scan, Money("USD", 1.0), (360, 640), 12, list_events=events)
    quiet, shown = np.zeros((640, 360, 3), np.uint8), np.zeros((640, 360, 3), np.uint8)
    # sem os eventos, o vídeo sai igual ao de antes: nada é desenhado a mais
    a, b = np.zeros((640, 360, 3), np.uint8), np.zeros((640, 360, 3), np.uint8)
    base.draw(a, 2.0)
    Overlay(scan, Money("USD", 1.0), (360, 640), 12, list_events=[[], []]).draw(b, 2.0)
    assert (a == b).all()
    # com o evento, o cartão aparece depois da etiqueta, abaixo do painel do topo, e desaparece antes da carta seguinte
    ov.draw(shown, 2.0)
    base.draw(quiet, 2.0)
    diff = (shown != quiet).any(axis=2)
    ys = np.where(diff.any(axis=1))[0]
    assert len(ys) and ys.min() >= base.hud_bottom * 0.9
    late, none = np.zeros((640, 360, 3), np.uint8), np.zeros((640, 360, 3), np.uint8)
    ov.draw(late, 5.2)  # já passou o tempo do cartão
    base.draw(none, 5.2)
    assert (late == none).all()
    # a barra sobe: no começo da animação o cartão tem menos preenchimento que no fim
    start, end = ov._list_card(events[0], 0.0), ov._list_card(events[0], 1.0)
    fill = lambda im: (np.asarray(im)[..., 0] > 200).sum()  # noqa: E731  (o dourado do destaque)
    assert fill(end) > fill(start)


def test_render_with_the_list_progress_holds_the_end_until_the_card_fades(tmp_path):
    settings = Settings(root=tmp_path, output_short_side=360, intro_seconds=0.0, outro_seconds=1.0)
    source = tmp_path / "abertura.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "testsrc=size=360x640:rate=30:duration=2",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(source)], check=True)
    con = db.connect(settings.db_path)
    db.upsert_set(con, {"code": "1", "id": "set_1", "name": "The First Chapter", "released_at": "2023-08-18"})
    con.commit()
    scan = {"video": "abertura.mp4", "cards": [card(0.5, "Mickey"), card(1.2, "Stitch", "Rare", 0.9)]}
    events = [[], [{"list": 1, "name": "Épicas", "before": 1, "after": 2, "total": 4}]]
    plain, listed = tmp_path / "plain.mp4", tmp_path / "listed.mp4"
    render(settings, scan, plain, Money("BRL", 5.0), lambda *a: None)
    render(settings, scan, listed, Money("BRL", 5.0), lambda *a: None, list_events=events)
    # o cartão da última carta marcada (1,2 s + 3,4 s de tela) ainda cabe: o vídeo é mais longo que o normal
    assert timing(listed)["summary"] > timing(plain)["summary"] + 2.0


def test_the_style_adds_the_glass_and_the_site_backdrop_to_the_colors():
    from cardline.overlay import Theme, parse_colors
    assert parse_colors("0C1126,F2C14E,FFFFFF") is None  # tudo o padrão
    both = parse_colors("060914,E14BD8,FFFFFF,vidro,fundo")
    assert both == {"panel": "#060914", "accent": "#E14BD8", "text": "#FFFFFF", "glass": True, "backdrop": "site"}
    only_glass = parse_colors({"panel": "#0C1126", "accent": "#F2C14E", "text": "#FFFFFF", "glass": True})
    assert only_glass is not None and Theme.of(only_glass).glass and not Theme.of(only_glass).site_bg
    assert Theme.of(both).site_bg and parse_colors({"panel": "#0C1126", "glass": False}) is None
    with pytest.raises(ValueError):
        parse_colors("060914,E14BD8,FFFFFF,neon")


def test_without_boxes_only_the_values_show_and_the_price_flies_into_the_total():
    """Sem caixa: o painel do topo é só o total (sem fundo), a etiqueta é só o preço, e é ele que voa até o total."""
    from cardline.overlay import FLY, POP_IN, Theme, parse_colors

    assert parse_colors("0C1126,F2C14E,FFFFFF,simples") == {"panel": "#0C1126", "accent": "#F2C14E", "text": "#FFFFFF",
                                                           "minimal": True}
    both = parse_colors({"panel": "#0C1126", "glass": True, "minimal": True})  # vidro e sem caixa: fica o sem caixa
    assert both["minimal"] and "glass" not in both and not Theme.of(both).glass
    scan = {"cards": [card(1.0, "Mickey", price=2.5), card(4.0, "Stitch", price=1.0)]}
    plain = Overlay(scan, Money("USD", 1.0), (360, 640), 12, theme=Theme.of(both))
    solid = Overlay(scan, Money("USD", 1.0), (360, 640), 12)
    assert plain.tags[0].height < solid.tags[0].height * 0.7 and plain.tags[0].width < solid.tags[0].width  # só o preço
    gray = np.full((640, 360, 3), 128, np.uint8)
    a, b = gray.copy(), gray.copy()
    plain.draw(a, 3.0)
    solid.draw(b, 3.0)
    corner = (slice(20, 40), slice(30, 60))  # onde o painel sólido tem fundo, à esquerda do total
    assert (a[corner] == 128).all() and not (b[corner] == 128).all()
    hud, cx, cy, _ = plain._panel_at(3.0)
    assert hud.width < solid._panel_at(3.0)[0].width and cy < 640 * 0.1
    # o preço sai do lugar da etiqueta e chega no centro do total: no meio do voo, está entre os dois
    sx, sy = plain.tag_pos[0]
    mid = gray.copy()
    plain.draw(mid, 1.0 + POP_IN + FLY / 2)
    rows = np.where((np.abs(mid.astype(int) - 128).sum(axis=2) > 60).any(axis=1))[0]
    assert any(cy + 30 < r < sy - 30 for r in rows)
    assert plain._total_at(10.0, [0, 1]) == pytest.approx(3.5)  # o total soma tudo, um número só


def test_the_glass_blurs_what_is_behind_the_panels_and_solid_keeps_it_untouched():
    from cardline.overlay import Theme, parse_colors, site_backdrop
    scan = {"cards": [card(1.0, "Mickey")]}
    stripes = np.zeros((640, 360, 3), np.uint8)
    stripes[:, ::2] = 255  # listras finas: o vidro as borra, o painel sólido as cobre
    glass = Overlay(scan, Money("USD", 1.0), (360, 640), 12, theme=Theme.of(parse_colors({"panel": "#0C1126", "accent": "#F2C14E", "text": "#FFFFFF", "glass": True})))
    solid = Overlay(scan, Money("USD", 1.0), (360, 640), 12)
    a, b = stripes.copy(), stripes.copy()
    glass.draw(a, 2.0)
    solid.draw(b, 2.0)
    hud = (slice(26, 31), slice(140, 200))  # dentro do painel do topo, entre o texto da esquerda e o total
    assert a[hud].std() < stripes[hud].std() * 0.5  # borrado: as listras quase somem
    assert not (a == b).all()
    # o fundo do site é um quadro inteiro, nas cores do jogo
    bd = site_backdrop((360, 640), "magic", Theme.of(parse_colors("060914,F59E0B,FFFFFF,fundo")))
    assert bd.shape == (640, 360, 3) and bd.max() > 150 and bd.min() >= 0


def test_with_the_site_backdrop_the_glass_shows_it_behind_the_panels_instead_of_the_video():
    from cardline.overlay import Theme, parse_colors, set_backdrop
    scan = {"cards": [card(1.0, "Mickey")]}
    theme = Theme.of(parse_colors({"panel": "#0F1938", "accent": "#E14BD8", "text": "#FFFFFF", "glass": True, "backdrop": "site"}))
    ov = Overlay(scan, Money("USD", 1.0), (360, 640), 12, theme=theme)
    magenta = np.zeros((640, 360, 3), np.float32)
    magenta[:] = (230, 40, 200)
    video = np.full((640, 360, 3), (20, 200, 20), np.uint8)  # o vídeo é verde
    try:
        set_backdrop(magenta)
        frame = video.copy()
        ov.draw(frame, 2.0)
    finally:
        set_backdrop(None)
    inside = frame[26:31, 140:200].reshape(-1, 3).mean(axis=0)
    assert inside[0] > inside[1] + 40  # o painel mostra o magenta do fundo, não o verde do vídeo
    assert (frame[400:420, 100:200] == video[400:420, 100:200]).all()  # fora dos painéis, o vídeo


def test_the_glass_drops_the_rarity_bar_and_uses_the_vivid_chart_colors():
    from cardline.overlay import Theme, parse_colors, vivid
    assert vivid("#4CC38A") == "#30D158" and vivid("#E39350") == "#FF9230"  # incomum: verde; rara: laranja do gráfico
    assert vivid("#AEB7C2") == "#C9CFDB"  # a comum, cinza, só clareia
    scan = {"cards": [card(1.0, "Stitch", "Rare")]}
    glass = Overlay(scan, Money("USD", 1.0), (360, 640), 12, theme=Theme.of(parse_colors("0C1126,F2C14E,FFFFFF,vidro")))
    solid = Overlay(scan, Money("USD", 1.0), (360, 640), 12)
    assert glass._badge(scan["cards"][0])[1][:3] == (255, 146, 48) and solid._badge(scan["cards"][0])[1][:3] == (227, 147, 80)
    # a borda de raridade na esquerda da etiqueta só existe no painel sólido
    def left_edge(ov):
        tag = ov.tags[0]
        col = np.asarray(tag)[tag.height // 2, round(18 * ov.u + 6 * ov.u)]  # no meio da barra de 12 px, depois da margem
        return col
    near = lambda c, ref: sum(abs(int(a) - b) for a, b in zip(c[:3], ref)) < 60  # noqa: E731
    assert near(left_edge(solid), (227, 147, 80))
    assert not near(left_edge(glass), (255, 146, 48))


def test_the_cardline_logo_stamps_the_top_left_corner_and_pushes_a_left_logo_to_the_right():
    scan = {"cards": [card(1.0, "Mickey")]}
    brand = Image.new("RGBA", (200, 200), (0, 255, 0, 255))
    mine = Image.new("RGBA", (200, 200), (255, 0, 0, 255))
    ov = Overlay(scan, Money("USD", 1.0), (1080, 1920), 12, logo=mine, logo_corner="top-left", logo_opacity=1.0, brand=brand)
    frame = np.zeros((1920, 1080, 3), np.uint8)
    ov.stamp(frame)
    assert frame[20 + 50, 20 + 50].tolist()[1] > 100 and frame[20 + 50, 20 + 50].tolist()[0] < 100  # verde: o do cardline, à esquerda
    x, y = ov.logo_xy
    assert x > 540 and frame[y + 50, x + 50].tolist()[0] > 200  # o da pessoa foi para a direita
    # sem o logo do cardline, o canto fica como estava
    plain = Overlay(scan, Money("USD", 1.0), (1080, 1920), 12)
    f2 = np.zeros((1920, 1080, 3), np.uint8)
    plain.stamp(f2)
    assert not f2.any()


def test_the_timeline_times_change_the_cover_and_the_summary_and_the_default_stays(tmp_path):
    """Sem tempos da linha do tempo, a capa e o resumo são os de sempre (o vídeo sai igual); com eles, valem os escolhidos,
    nos limites. Sem capa na configuração, esticar não cria uma."""
    from cardline.config import Settings
    from cardline.overlay import intro_seconds, outro_seconds, parse_timeline, plan

    s = Settings(root=tmp_path)
    assert parse_timeline(None) is None and parse_timeline({}) is None and parse_timeline({"intro": "x"}) is None
    assert parse_timeline('{"intro": 0.2, "outro": 4.44}') == {"intro": 1.5, "outro": 4.4}
    assert intro_seconds(s, None, False) == s.intro_seconds and intro_seconds(s, None, True) == s.intro_seconds + 1.0
    assert intro_seconds(s, {"intro": 6.0}, True) == 6.0 and outro_seconds(s, {"outro": 2.5}) == 2.5
    assert intro_seconds(Settings(root=tmp_path, intro_seconds=0), {"intro": 6.0}, False) == 0.0
    p = plan([{"t": 1.0, "price_usd": 1.0}, {"t": 9.0, "price_usd": 4.0}], 10.0, 3.0, 4.0, paid_usd=3.0)
    assert p["hold"] == pytest.approx(9.0 + 0.35 + 0.75 + 0.5 + 0.4 - 10.0) and p["end"] == pytest.approx(p["summary"] + 4.0)
    assert 3.0 + 9.0 + 1.1 < p["celebration"] < 3.0 + 9.0 + 1.1 + 0.5  # no meio da contagem da carta que passa do pago


def test_the_studio_takes_layers_out_of_the_video_and_the_default_keeps_them():
    """O Adicionar do Estúdio põe e tira camadas: a capa e o resumo saem com o tempo 0, e o painel do total e as etiquetas
    com `off`. Sem nada disso, o painel e a etiqueta estão no quadro como sempre."""
    from cardline.overlay import parse_layout, parse_timeline

    assert parse_timeline({"intro": 0, "outro": 0}) == {"intro": 0.0, "outro": 0.0}  # 0 tira; 0,2 ainda vira o mínimo
    assert parse_layout({"hud": {"off": True, "s": 1.1}, "tag": {"off": "sim"}}) == {"hud": {"off": True, "s": 1.1}}
    scan = {"cards": [card(1.0, "Mickey", "Rare", 2.0)]}
    with_all = Overlay(scan, Money("USD", 1.0), (540, 960), 12)
    f = np.zeros((960, 540, 3), np.uint8)
    with_all.draw(f, 1.5)
    assert f.any()  # o painel e a etiqueta
    bare = Overlay(scan, Money("USD", 1.0), (540, 960), 12, layout={"hud": {"off": True}, "tag": {"off": True}})
    for t in (0.2, 1.2, 1.6, 3.0):  # nem o painel, nem a etiqueta, nem o valor voando
        f = np.zeros((960, 540, 3), np.uint8)
        bare.draw(f, t)
        assert not f.any()
    no_tags = Overlay(scan, Money("USD", 1.0), (540, 960), 12, layout={"tag": {"off": True}})
    f = np.zeros((960, 540, 3), np.uint8)
    no_tags.draw(f, 1.5)
    assert f[: 960 // 3].any() and not f[960 // 2:].any()  # só o painel, no alto


def test_cut_and_sped_pieces_shrink_the_video_and_the_cards_go_along(tmp_path):
    """Tirar um trecho e acelerar outro na linha do tempo: o vídeo que sai fica mais curto, cada carta (o "ka-ching") aparece
    no instante dela no vídeo novo e a do trecho tirado vai para a emenda. O som acelera em 2× e some no tirado. A leitura
    das cartas não muda: os instantes do scan são os do vídeo enviado."""
    from cardline.overlay import kept_frame, out_of, parse_timeline, plan

    segs = parse_timeline({"segments": [{"de": 2.0, "ate": 1.0, "fora": True}, {"de": 0.5, "ate": 1.5, "vel": 2},
                                        {"de": 1.4, "ate": 2.5, "fora": True}, {"de": 3, "ate": 3.1, "vel": 4}, {"de": 3.2, "ate": 4, "vel": 3}]})["segments"]
    assert segs == [{"de": 0.5, "ate": 1.5, "vel": 2}, {"de": 1.5, "ate": 2.5, "fora": True}]  # sem sobrepor, nem curto, nem 3×
    assert out_of(segs, 0.4) == 0.4 and out_of(segs, 1.0) == pytest.approx(0.75) and out_of(segs, 2.0) == pytest.approx(1.0)
    assert out_of(segs, 3.0) == pytest.approx(1.5)  # 0,5 + 1 s em 2× (0,5) + 0 (tirado) + 0,5
    assert [kept_frame(segs, k) for k in (15, 16, 17, 45, 75)] == [True, False, True, False, True]
    p = plan([{"t": 1.0, "price_usd": 1.0}], 3.0, 1.0, 1.0, segments=segs)
    assert p["shown"] == pytest.approx(1.5) and p["summary"] == pytest.approx(1.0 + 1.5 + p["hold"])

    settings = Settings(root=tmp_path, output_short_side=360, intro_seconds=1.0, outro_seconds=1.0)
    source = tmp_path / "abertura.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "testsrc=size=360x640:rate=30:duration=3",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=3", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-shortest", str(source)], check=True)
    con = db.connect(settings.db_path)
    db.upsert_set(con, {"code": "1", "id": "set_1", "name": "The First Chapter", "released_at": "2023-08-18"})
    con.commit()
    scan = {"video": "abertura.mp4", "cards": [card(1.0, "Mickey"), card(2.0, "Stitch", "Rare", 0.9)]}
    out = tmp_path / "overlay.mp4"
    render(settings, scan, out, Money("BRL", 5.0), lambda *a: None, times={"segments": segs})
    meta = timing(out)
    assert meta["segments"] == segs and meta["sounds"] == [pytest.approx(1.75), pytest.approx(2.0)]  # a Stitch, na emenda
    assert meta["summary"] == pytest.approx(1.0 + 1.5 + max(0.0, 2.0 + 0.35 + 0.75 + 0.5 + 0.4 - 3.0), abs=0.05)
    assert probe(out).duration == pytest.approx(meta["end"], abs=0.15)
    from cardline.audio import decode_edited
    edited = decode_edited(source, segs)
    assert len(edited) / 48000 == pytest.approx(1.5, abs=0.06)  # 0,5 + 0,5 (2×) + 0,5; o tirado some


def test_a_video_filmed_with_the_phone_flat_turns_and_the_cards_stand_up(tmp_path):
    """O celular deitado em cima da mesa grava sem o giro, e as cartas saem de lado (a #146). O contorno das cartas diz para
    que lado girar; girado, o vídeo sai em pé, com a etiqueta embaixo da carta girada junto. Sem giro, nada muda."""
    from cardline.overlay import parse_turn, turn_point, turn_quad, turned_scan, upright_turn

    assert parse_turn(None) is None and parse_turn(0) is None and parse_turn(450) == 90 and parse_turn("270") == 270
    with pytest.raises(ValueError):
        parse_turn(45)
    assert turn_point(0.1, 0.2, 90) == (0.8, 0.1) and turn_point(0.1, 0.2, 270) == (0.2, 0.9)
    assert turn_point(0.1, 0.2, 180) == pytest.approx((0.9, 0.8)) and turn_point(0.1, 0.2, None) == (0.1, 0.2)
    # a carta de pé tem o alto (os dois primeiros cantos) em cima; deitada com o alto à esquerda, gira 90° para a direita
    upright = [[0.4, 0.2], [0.6, 0.2], [0.6, 0.8], [0.4, 0.8]]
    lying = [[0.2, 0.6], [0.2, 0.4], [0.8, 0.4], [0.8, 0.6]]  # o alto (x = 0,2) à esquerda
    frames = lambda q, n: [{"t": i / 5, "matches": [{"card": "a", "quad": q}]} for i in range(n)]  # noqa: E731
    assert upright_turn(frames(upright, 40), (1080, 1920)) == 0
    assert upright_turn(frames(lying, 40), (1920, 1080)) == 90
    assert [list(map(round, p)) for p in np.array(turn_quad(lying, 90)) * 10] == [[4, 2], [6, 2], [6, 8], [4, 8]]  # de pé
    assert upright_turn(frames(lying, 10), (1920, 1080)) == 0  # poucos contornos: sem certeza, sem sugestão
    assert upright_turn(frames(lying, 20) + frames(upright, 20), (1920, 1080)) == 0
    assert turned_scan({"cards": [{"quad": None}]}, 90)["cards"][0]["quad"] is None

    settings = Settings(root=tmp_path, output_short_side=360, intro_seconds=0)
    source = tmp_path / "abertura.mp4"
    subprocess.run([ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", "testsrc=size=640x360:rate=30:duration=1",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(source)], check=True)
    con = db.connect(settings.db_path)
    db.upsert_set(con, {"code": "1", "id": "set_1", "name": "The First Chapter", "released_at": "2023-08-18"})
    con.commit()
    scan = {"video": "abertura.mp4", "cards": [{**card(0.3, "Mickey"), "quad": lying}]}
    out = tmp_path / "overlay.mp4"
    render(settings, scan, out, Money("BRL", 5.0), lambda *a: None, turn=90)
    assert (probe(out).width, probe(out).height) == (360, 640) and timing(out)["turn"] == 90
    first = subprocess.run([ffmpeg_exe(), "-v", "error", "-i", str(out), "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           capture_output=True, check=True).stdout
    turned = np.frombuffer(first, np.uint8).reshape(640, 360, 3)
    orig = np.frombuffer(subprocess.run([ffmpeg_exe(), "-v", "error", "-i", str(source), "-frames:v", "1", "-vf", "transpose=1",
                                         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout,
                         np.uint8).reshape(640, 360, 3)
    mid = slice(300, 420)  # o meio do quadro, longe do painel e dos logos: é o vídeo girado
    assert np.abs(turned[mid].astype(int) - orig[mid]).mean() < 12
    render(settings, scan, out, Money("BRL", 5.0), lambda *a: None)
    assert (probe(out).width, probe(out).height) == (640, 360) and "turn" not in timing(out)


def test_the_front_camera_goes_in_the_corner_or_splits_the_screen_with_the_cards_in_their_half(tmp_path):
    """A câmera frontal gravada junto entra no vídeo como uma camada: no canto de baixo, à direita, por padrão, ou com a tela
    dividida (em pé, o meio do vídeo em cima e a câmera embaixo). Dividida, as cartas vão para a metade de cima, e a etiqueta
    e o rastro da narração andam junto. Escondida, o vídeo sai como sem ela."""
    from cardline.overlay import camera_box, parse_camera, split_quad

    with pytest.raises(ValueError):
        parse_camera({"mode": "canto"}, None)  # sem a gravação, não há camada
    cur = {"file": "camera2.mp4", "offset": 0.0}
    assert parse_camera({"s": 1.0, "file": "outro"}, cur) == cur
    assert parse_camera({"mode": "dividir", "s": 0.1, "hidden": True}, cur) == {**cur, "mode": "dividir", "s": 0.5, "hidden": True}
    with pytest.raises(ValueError):
        parse_camera({"x": 2, "y": 0.5}, cur)
    x0, y0, w, h = camera_box(cur, (360, 640), (480, 640))
    assert x0 + w < 360 and y0 + h < 640 and x0 > 180 and y0 > 320 and w == round(0.32 * 360 / 2) * 2
    assert split_quad([[0.5, 0.5]], "v") == [[0.5, 0.25]] and split_quad([[0.5, 0.5]], "h") == [[0.25, 0.5]]

    settings = Settings(root=tmp_path, output_short_side=360, intro_seconds=0, outro_seconds=0.5)
    source, front = tmp_path / "abertura.mp4", tmp_path / "camera2.mp4"
    for path, src in ((source, "color=c=blue:size=360x640:rate=30:duration=1"), (front, "color=c=red:size=240x320:rate=30:duration=1")):
        subprocess.run([ffmpeg_exe(), "-v", "error", "-f", "lavfi", "-i", src, "-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)],
                       check=True)
    con = db.connect(settings.db_path)
    db.upsert_set(con, {"code": "1", "id": "set_1", "name": "The First Chapter", "released_at": "2023-08-18"})
    con.commit()
    quad = [[0.4, 0.45], [0.6, 0.45], [0.6, 0.55], [0.4, 0.55]]
    scan = {"video": "abertura.mp4", "cards": [{**card(0.6, "Mickey"), "quad": quad}]}
    out = tmp_path / "overlay.mp4"

    def frame(t=0.3):
        raw = subprocess.run([ffmpeg_exe(), "-v", "error", "-ss", str(t), "-i", str(out), "-frames:v", "1", "-f", "rawvideo",
                              "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
        return np.frombuffer(raw, np.uint8).reshape(640, 360, 3).astype(int)

    red = lambda px: px[0] > 180 and px[2] < 80  # noqa: E731
    render(settings, scan, out, Money("BRL", 5.0), lambda *a: None, camera=cur)
    f = frame()
    cx, cy = x0 + w // 2, y0 + h // 2
    assert red(f[cy, cx]) and not red(f[cy, 60]) and "split" not in timing(out)  # no canto, com o vídeo em volta
    render(settings, scan, out, Money("BRL", 5.0), lambda *a: None, camera={**cur, "mode": "dividir"})
    f = frame()
    assert red(f[480, 180]) and not red(f[200, 180]) and timing(out)["split"] == "v"  # a câmera embaixo, o vídeo em cima
    render(settings, scan, out, Money("BRL", 5.0), lambda *a: None, camera={**cur, "hidden": True})
    assert not red(frame()[cy, cx])
