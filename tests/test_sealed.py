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
        assert sealed.refresh_prices(settings, con) == 1
        assert client.get("/api/sealed").json()["value_usd"] == 40.0
        day = client.get("/api/history").json()["value"][-1]
        assert day["sealed_usd"] == 40.0  # o gráfico de valor por data ganha a linha dos lacrados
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
