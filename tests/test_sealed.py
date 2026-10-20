import json

import pytest
from fastapi.testclient import TestClient

from cardline import db, sealed
from cardline.config import Settings
from cardline.server import create_app

PRODUCTS = [
    {"productId": 1, "name": "Disney Lorcana: The First Chapter Booster Box", "imageUrl": "https://x/1_200w.jpg", "extendedData": []},
    {"productId": 2, "name": "Disney Lorcana: The First Chapter Booster Pack", "imageUrl": "https://x/2_200w.jpg", "extendedData": []},
    {"productId": 3, "name": "Mickey Mouse - Brave Little Tailor", "extendedData": [{"name": "Number", "value": "1/204"}]},
]


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-08"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-08"))
    s = Settings(root=tmp_path)
    con = db.connect(s.db_path)
    with con:
        con.execute("INSERT INTO sets(code, id, name, tcg_group_id) VALUES ('1', 'set_1', 'The First Chapter', 22937)")
    return s


@pytest.fixture
def tcg(monkeypatch):
    prices = {1: 479.18, 2: 17.23}

    def fetch(url, timeout=60):
        assert url.startswith("https://tcgcsv.com/tcgplayer/71/22937/")
        if url.endswith("/products"):
            return json.dumps({"results": PRODUCTS}).encode()
        return json.dumps({"results": [{"productId": k, "marketPrice": v, "subTypeName": "Normal"} for k, v in prices.items()]}).encode()

    monkeypatch.setattr(sealed.lorcast, "fetch", fetch)
    return prices


def test_sealed_products_come_from_the_set_group_without_the_cards(settings, tcg):
    with TestClient(create_app(settings)) as client:
        found = client.get("/api/sealed/products?set=1").json()
        assert [(p["product_id"], p["name"], p["usd"]) for p in found] == [(2, "Booster Pack", 17.23), (1, "Booster Box", 479.18)]
        assert client.get("/api/sealed/products?set=99").status_code == 404


def test_sealed_prices_loaded_today_are_not_fetched_again(settings, tcg, monkeypatch):
    calls = []
    real = sealed.lorcast.fetch
    monkeypatch.setattr(sealed.lorcast, "fetch", lambda url, timeout=60: (calls.append(url), real(url, timeout))[1])
    with TestClient(create_app(settings)) as client:
        client.get("/api/sealed/products?set=1")
        client.get("/api/sealed/products?set=1")
        assert sum(u.endswith("/prices") for u in calls) == 1  # no mesmo dia, o que já veio vale
        client.post("/api/sealed", json={"set_code": "1", "product_id": 2, "qty": 1})
        tcg[2] = 20.0
        con = db.connect(settings.db_path)
        sealed.refresh_prices(settings, con)
        assert sum(u.endswith("/prices") for u in calls) == 1
        sealed.refresh_prices(settings, con, force=True)
        assert sum(u.endswith("/prices") for u in calls) == 2


def test_sealed_items_have_value_paid_and_follow_the_prices(settings, tcg):
    with TestClient(create_app(settings)) as client:
        r = client.post("/api/sealed", json={"set_code": "1", "product_id": 2, "qty": 3, "paid": 40, "paid_currency": "BRL"})
        assert r.status_code == 201
        item_id = r.json()["id"]
        assert client.post("/api/sealed", json={"set_code": "1", "product_id": 3, "qty": 1}).status_code == 404  # é carta
        listed = client.get("/api/sealed").json()
        item = listed["items"][0]
        assert (item["name"], item["qty"], item["value_usd"], item["paid_usd"]) == ("Booster Pack", 3, pytest.approx(51.69), 8.0)
        assert listed["paid_usd"] == 24.0 and listed["value_usd"] == pytest.approx(51.69)
        assert client.patch(f"/api/sealed/{item_id}", json={"qty": 2}).status_code == 200
        assert client.patch(f"/api/sealed/{item_id}", json={"paid": None}).status_code == 200
        item = client.get("/api/sealed").json()["items"][0]
        assert item["qty"] == 2 and item["paid"] is None
        tcg[2] = 20.0  # o preço de mercado mudou
        con = db.connect(settings.db_path)
        assert sealed.refresh_prices(settings, con, force=True) == 1
        assert client.get("/api/sealed").json()["value_usd"] == 40.0
        day = client.get("/api/history").json()["value"][-1]
        assert day["sealed_usd"] == 40.0  # o gráfico de valor por data ganha a linha dos selados
        assert client.delete(f"/api/sealed/{item_id}").status_code == 200
        assert client.get("/api/sealed").json()["items"] == []
        assert client.delete(f"/api/sealed/{item_id}").status_code == 404


def test_an_opening_takes_the_booster_from_the_stock_and_gives_it_back_if_deleted(settings, tcg, tmp_path):
    from cardline import pipeline

    with TestClient(create_app(settings)) as client:
        booster = client.post("/api/sealed", json={"set_code": "1", "product_id": 2, "qty": 2, "paid": 35, "paid_currency": "BRL"}).json()["id"]
        client.post("/api/sealed", json={"set_code": "1", "product_id": 1, "qty": 1})  # a caixa não é booster avulso
        assert [(x["name"], x["qty"], x["registered_usd"]) for x in client.get("/api/sealed/boosters").json()] == [("Booster Pack", 2, 17.23)]
        video = tmp_path / "abertura.mp4"
        video.write_bytes(b"abertura")
        run_id = pipeline.create_run(settings, video, paid=35, sealed=(booster, 1))
        options = client.get(f"/api/runs/{run_id}").json()["options"]
        assert options["sealed"] == {"id": booster, "qty": 1, "name": "Booster Pack", "set": "1"}
        assert client.get("/api/sealed/boosters").json()[0]["qty"] == 1  # um saiu do estoque
        other = tmp_path / "outra.mp4"
        other.write_bytes(b"outra")
        with pytest.raises(LookupError):
            pipeline.create_run(settings, other, sealed=(booster, 2))  # só sobrou um
        assert client.patch(f"/api/sealed/{booster}", json={"qty": 3}).status_code == 200  # a quantidade da página é a fechada
        assert client.get("/api/sealed/boosters").json()[0]["qty"] == 3
        assert client.delete(f"/api/runs/{run_id}").status_code == 200
        assert client.get("/api/sealed/boosters").json()[0]["qty"] == 4  # o aberto voltou


def test_an_opening_without_paid_value_gets_the_market_price_of_its_boosters(settings, tcg, tmp_path, monkeypatch):
    from cardline import pipeline
    from cardline.collection import save_scan

    monkeypatch.setattr("cardline.catalog.fetch_cards", lambda con, code, langs=(): [])  # os preços das cartas: nada
    con = db.connect(settings.db_path)
    with con:
        con.execute("INSERT INTO sets(code, id, name) VALUES ('2', 'set_2', 'Rise of the Floodborn')")  # sem grupo
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/sealed/booster?set=1").json() == {"set": "1", "name": "Booster Pack", "usd": 17.23}
        assert client.get("/api/sealed/booster?set=2").status_code == 404

    def opening(name, sets, **kw):
        video = tmp_path / name
        video.write_bytes(name.encode())
        run_id = pipeline.create_run(settings, video, currency="BRL", **kw)
        save_scan(pipeline.run_folder(settings, run_id), {"sets": sorted(set(sets)), "cards": [
            {"uid": f"{i}", "card_id": f"crd_{i}", "set": code, "number": str(i), "foil": False, "t": float(i),
             "pack": i + 1, "slot": 1} for i, code in enumerate(sets)]})
        ctx = pipeline.RunContext(settings, db.connect(settings.db_path), run_id)
        return run_id, ctx, pipeline._prices(ctx)

    run_id, ctx, msg = opening("dois.mp4", ["1", "1"])
    assert ctx.options["paid_market"] is True
    assert (ctx.run["paid"], ctx.run["paid_currency"], ctx.run["paid_usd"]) == (172.3, "BRL", pytest.approx(34.46))
    assert "valor pago: R$ 172,30, o preço de mercado de 2 boosters" in msg
    pipeline.update_paid(settings, run_id, None, "BRL")  # apagou o valor: fica vazio, sem voltar ao preço de mercado
    assert "paid_market" not in ctx.options
    pipeline._prices(ctx)
    assert ctx.run["paid"] is None

    def offline(url, timeout=60):
        raise OSError("sem rede")

    monkeypatch.setattr(sealed.lorcast, "fetch", offline)  # sem conexão: o último preço carregado
    _, ctx, _ = opening("sem-rede.mp4", ["1"])
    assert ctx.run["paid_usd"] == 17.23
    _, ctx, msg = opening("outro-set.mp4", ["1", "2"])  # um dos sets não tem preço do booster: fica em branco
    assert ctx.run["paid"] is None and "sem preço de mercado do booster do set 2" in msg
    _, ctx, _ = opening("informado.mp4", ["1"], paid=30)
    assert "paid_market" not in ctx.options and ctx.run["paid"] == 30


def test_the_sealed_price_history_grows_with_each_update(settings, tcg):
    with TestClient(create_app(settings)) as client:
        client.post("/api/sealed", json={"set_code": "1", "product_id": 2, "qty": 1})
        con = db.connect(settings.db_path)
        with con:  # um dia antes, de uma atualização antiga
            con.execute("INSERT INTO sealed_prices(product_id, day, usd) VALUES (2, '2026-01-01', 15.0)")
        assert [p["usd"] for p in client.get("/api/sealed/prices?product=2").json()] == [15.0, 17.23]
        tcg[2] = 21.5
        sealed.refresh_prices(settings, con, force=True)
        series = client.get("/api/sealed/prices?product=2").json()
        assert [p["usd"] for p in series] == [15.0, 21.5]  # o dia de hoje fica com o último preço
        assert series[-1]["day"] == db.now()[:10]


def test_the_migration_starts_the_sealed_history_with_what_was_known(tmp_path):
    path = tmp_path / "old.db"
    con = db.connect(path)
    with con:
        con.execute("DROP TABLE sealed_prices")
        con.execute("INSERT INTO sealed(product_id, set_code, name, qty, usd, price_updated_at, added_at, registered_usd,"
                    " user_id) VALUES (2, '1', 'Booster Pack', 1, 18.0, '2026-10-10T08:00:00', '2026-10-01T09:00:00', 16.0, 1)")
        con.execute("PRAGMA user_version = 23")
    con.close()
    con = db.connect(path)
    rows = [tuple(r) for r in con.execute("SELECT product_id, day, usd FROM sealed_prices ORDER BY day")]
    assert rows == [(2, "2026-10-01", 16.0), (2, "2026-10-10", 18.0)]


def _photo() -> bytes:
    """Uma foto como as do TCGplayer: o produto escuro, com um detalhe branco no meio, sobre o fundo branco."""
    import io

    from PIL import Image, ImageDraw
    img = Image.new("RGB", (60, 80), "white")
    draw = ImageDraw.Draw(img)
    draw.rectangle((20, 20, 39, 59), fill=(30, 40, 90))
    draw.rectangle((27, 36, 32, 43), fill="white")
    out = io.BytesIO()
    img.save(out, "JPEG", quality=95)
    return out.getvalue()


def test_the_photo_loses_the_white_background_but_keeps_the_white_inside(settings):
    import io

    from PIL import Image
    img = Image.open(io.BytesIO(sealed.cutout(_photo())))
    assert img.mode == "RGBA" and img.size[0] < 30 and img.size[1] < 50  # recortada no produto
    assert img.getpixel((0, 0))[3] < 40  # a sobra do fundo é transparente
    w, h = img.size
    assert img.getpixel((w // 2, h // 2))[3] == 255  # o branco de dentro do produto continua


def test_the_sealed_photo_is_public_and_cached(settings, monkeypatch):
    calls = []

    def fetch(url, timeout=60):
        calls.append(url)
        return _photo()

    monkeypatch.setattr(sealed.lorcast, "fetch", fetch)
    with TestClient(create_app(settings)) as client:  # sem entrar: aparece também no perfil público
        r = client.get("/lacrados/2_400.webp")
        assert r.status_code == 200 and r.headers["content-type"] == "image/webp"
        assert r.headers["cache-control"].startswith("public")
        assert client.get("/lacrados/2_400.webp").status_code == 200
    assert calls == ["https://tcgplayer-cdn.tcgplayer.com/product/2_400w.jpg"]  # a segunda vem do cache
