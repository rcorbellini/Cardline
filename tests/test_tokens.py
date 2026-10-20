"""As fichas e os emblemas de Magic: entram no set de origem, são reconhecidos com ele e ficam fora da conta do set."""
import os

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from cardline import db, index, lists, scryfall
from cardline.config import Settings
from cardline.games import TOKEN
from cardline.server import create_app


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr("cardline.money.usd_brl", lambda s: (5.0, "2026-10-20"))
    monkeypatch.setattr("cardline.server.usd_brl", lambda s: (5.0, "2026-10-20"))
    return Settings(root=tmp_path)


def scry(set_code, number, name, rarity="common", usd="0.20"):
    return {"id": f"{set_code}-{number}", "set": set_code, "collector_number": number, "name": name, "lang": "en",
            "rarity": rarity, "colors": [], "type_line": "Token Creature", "cmc": 0.0, "image_status": "highres_scan",
            "image_uris": {"normal": f"{set_code}-{number}.jpg"}, "prices": {"usd": usd}}


@pytest.fixture
def bfz(monkeypatch):
    """O BFZ com duas cartas, o set de fichas dele (a 6, a Kor Ally, tem o mesmo número de uma carta) e um segundo set
    de fichas que repete o número da primeira."""
    sets = [{"code": "bfz", "set_type": "expansion"},
            {"code": "tbfz", "set_type": "token", "parent_set_code": "bfz"},
            {"code": "pbfz", "set_type": "token", "parent_set_code": "bfz"},
            {"code": "tc14", "set_type": "token", "parent_set_code": "c14"},  # de outro set: não entra
            {"code": "dbfz", "set_type": "token", "parent_set_code": "bfz", "digital": True}]
    found = {"e:bfz lang:en": [scry("bfz", "6", "Gideon, Ally of Zendikar", "mythic", "9.50"), scry("bfz", "7", "Bolt")],
             "e:tbfz lang:en": [scry("tbfz", "6", "Kor Ally"), scry("tbfz", "12", "Gideon, Ally of Zendikar Emblem")],
             "e:pbfz lang:en": [scry("pbfz", "6", "Eldrazi Scion")]}
    monkeypatch.setattr(scryfall, "_all_sets", lambda: sets)
    monkeypatch.setattr(scryfall, "_search", lambda q: found.get(q, []))
    return scryfall.fetch_set_cards("bfz", langs=("en",))


def test_the_tokens_of_a_set_come_with_it_after_its_cards(bfz):
    assert [(r["set_code"], r["number"], r["rarity"]) for r in bfz] == [
        ("mtg-bfz", "6", "mythic"), ("mtg-bfz", "7", "common"),
        ("mtg-bfz", "T6", TOKEN), ("mtg-bfz", "T12", TOKEN),
        ("mtg-bfz", "PBFZ-6", TOKEN)]  # o segundo set de fichas repete o número: vai o código dele
    kor = bfz[2]
    assert kor["id"] == "mtg-tbfz-6" and kor["usd"] == 0.2 and kor["sort_number"] > bfz[1]["sort_number"]
    assert '"token_set": "tbfz"' in kor["raw"]


def test_tokens_stay_out_of_the_count_of_the_set_and_of_the_lists_to_complete(settings, bfz):
    con = db.connect(settings.db_path)
    with con:
        con.execute("INSERT INTO sets(code, id, name, released_at, game, booster, card_count)"
                    " VALUES ('mtg-bfz', 'bfz', 'Battle for Zendikar', '2015-10-02', 'magic', 1, 2)")
        db.upsert_card_rows(con, bfz, db.now())
        con.executemany("INSERT INTO collection(card_id, added_at) VALUES (?, '2026-10-20')",
                        [("mtg-bfz-7",), ("mtg-tbfz-6",), ("mtg-tbfz-6",)])
    with TestClient(create_app(settings)) as client:
        got = next(s for s in client.get("/api/sets", params={"game": "magic"}).json() if s["code"] == "mtg-bfz")
        # o set tem 2 cartas, como o total oficial, e as 3 fichas à parte; na coleção, só a carta conta
        assert (got["cards"], got["official"], got["tokens"], got["owned"], got["owned_unique"]) == (2, 2, 3, 1, 1)
    # completar o BFZ é ter as duas cartas; as fichas só aparecem quando o filtro pede a raridade delas
    assert [r["id"] for r in lists.catalog(con, "magic", {"sets": ["mtg-bfz"]})] == ["mtg-bfz-6", "mtg-bfz-7"]
    assert {r["id"] for r in lists.catalog(con, "magic", {"rarities": [TOKEN]})} == {"mtg-tbfz-6", "mtg-tbfz-12", "mtg-pbfz-6"}
    # um deck com o Gideon pega a carta, nunca a ficha (nem com o nome da ficha)
    assert lists._find(con, "magic", "Gideon, Ally of Zendikar")["id"] == "mtg-bfz-6"
    assert lists._find(con, "magic", "Kor Ally") is None


def test_a_set_that_gains_cards_only_computes_the_points_of_the_new_images(settings, monkeypatch):
    """As fichas entram em 119 sets já indexados: refazer o SIFT das ~60 mil cartas deles levaria horas."""
    rng = np.random.default_rng(3)
    for cid in ("a", "b", "t"):
        path = index.image_path(settings, "mtg-bfz", cid)
        path.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(rng.integers(0, 256, (400, 290, 3), dtype=np.uint8)).save(path, "JPEG")
    index.build_set_index(settings, "mtg-bfz", ["a", "b"])
    fresh = index.load_index(settings, ["mtg-bfz"])
    computed = []
    real = index._features
    monkeypatch.setattr(index, "ProcessPoolExecutor", _Inline)
    monkeypatch.setattr(index, "_features", lambda p: computed.append(p.stem) or real(p))
    index.build_set_index(settings, "mtg-bfz", ["a", "b", "t"])
    assert computed == ["t"]
    grown = index.load_index(settings, ["mtg-bfz"])
    assert grown.card_ids == ["a", "b", "t"]
    n = fresh.offsets[-1]  # os pontos de "a" e "b" são os mesmos de antes
    assert np.array_equal(grown.desc[:n], fresh.desc) and np.array_equal(grown.kp[:n], fresh.kp)
    # a imagem baixada de novo depois do índice tem os pontos refeitos
    computed.clear()
    path = index.image_path(settings, "mtg-bfz", "a")
    Image.fromarray(rng.integers(0, 256, (400, 290, 3), dtype=np.uint8)).save(path, "JPEG")
    later = index.index_path(settings, "mtg-bfz").stat().st_mtime + 5
    os.utime(path, (later, later))
    index.build_set_index(settings, "mtg-bfz", ["a", "b", "t"])
    assert computed == ["a"]


class _Inline:
    """O pool de processos no próprio processo (para o teste ver quais imagens passaram pelo SIFT)."""

    def __init__(self, *args, **kwargs):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def map(self, fn, items, chunksize=1):
        return map(fn, items)


def test_too_many_requests_waits_what_the_source_asks_and_tries_again(monkeypatch):
    """Com as fichas, cada set faz 3 buscas seguidas no Scryfall, e a sincronização dos sets já baixados levou um 429
    no 9º set. A espera curta de antes não bastava: agora vale o Retry-After que a fonte manda."""
    import email.message
    import io
    import urllib.error

    from cardline import lorcast

    calls, waits = [], []

    def urlopen(req, timeout):
        calls.append(req.full_url)
        if len(calls) == 1:
            headers = email.message.Message()
            headers["Retry-After"] = "7"
            raise urllib.error.HTTPError(req.full_url, 429, "Too Many Requests", headers, None)
        return io.BytesIO(b'{"ok": true}')

    monkeypatch.setattr(lorcast.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(lorcast.time, "sleep", waits.append)
    assert lorcast.fetch("https://api.scryfall.com/cards/search?q=e%3Abfz") == b'{"ok": true}'
    assert len(calls) == 2 and waits == [7.0]
