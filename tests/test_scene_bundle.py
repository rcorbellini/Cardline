"""O Bosque e a Praia mantêm peças fixas e móveis depois de empacotados."""

import hashlib
import importlib.util
import json
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "cardline/web"


@pytest.mark.parametrize("place", ["bosque", "praia"])
def test_scene_bundle(place):
    folder = WEB / "scenes" / place
    registry = json.loads(
        (WEB / "petbundles.js").read_text().split(" = ")[1].strip(";\n")
    )
    manifest = folder / registry[place]
    plan = json.loads(manifest.read_text())
    atlas = folder / plan["atlas"]
    for path in (atlas, manifest):
        assert hashlib.sha256(path.read_bytes()).hexdigest()[:16] in path.name
    assert plan["size"] == [376, 600]
    assert len(plan["stream"]["frames"]) == 16
    if place == "praia":
        assert set(plan["assets"]) == {"palm", "boat", "shell", "star", "rock"}
        assert len([p for p in plan["contacts"] if p["role"] == "pond"]) == 2
    else:
        assert len(plan["assets"]) == 7
    with Image.open(atlas) as im:
        for x, y, w, h in plan["rects"].values():
            assert 0 <= x < x + w <= im.width and 0 <= y < y + h <= im.height
        for name, _, _ in plan["instances"]:
            obj = plan["assets"][name]
            assert all(p["file"] in plan["rects"] for p in obj["parts"])
            roles = [p["role"] for p in obj["parts"]]
            if obj["role"] in ("tree", "pine", "palm"):
                assert roles.count("leaf") >= 3 and "fixed" in roles
            if obj["role"] == "berrybush":
                assert roles.count("fruit") == 4
        if place == "bosque":
            assert sum(p["role"] == "grass" for p in plan["layers"]) >= 4
        x, y, w, h = plan["rects"][plan["collision"]]
        assert im.getpixel((x + w // 2, y + h // 2))[0] == 255


@pytest.mark.parametrize("key", ["../fora", "terrain"])
def test_bad_bundle_does_not_touch_registry(tmp_path, key):
    spec = importlib.util.spec_from_file_location(
        "bundle", ROOT / "scripts/import_scene.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    (tmp_path / "bundle.json").write_text(json.dumps({"files": {key: "errado"}}))
    (tmp_path / "terrain.png").write_bytes(b"incompleto")
    with pytest.raises(ValueError):
        module.compile_scene(tmp_path, "bosque", tmp_path)
    assert not (tmp_path / "petbundles.js").exists()
