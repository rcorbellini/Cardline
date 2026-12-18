"""Confere o pacote local e reúne as peças em um atlas WebP sem perdas."""

import argparse
import hashlib
import json
import re
from pathlib import Path

from PIL import Image

WEB = Path(__file__).resolve().parents[1] / "cardline/web"
KEY = re.compile(r"[a-z][a-z0-9_-]{0,63}")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def pair(values, limit=4096):
    return (
        isinstance(values, list)
        and len(values) == 2
        and all(type(v) is int and 0 <= v <= limit for v in values)
    )


def validate(doc, images):
    check(
        doc["format"] == 1 and doc["size"] == [376, 600],
        "Use o formato 1 na grade 376 × 600.",
    )
    check(images[doc["collision"]].size == (376, 600), "Confira o piso.")
    check(doc["layers"] and doc["assets"], "Faltam camadas ou objetos.")
    for name, obj in doc["assets"].items():
        check(
            KEY.fullmatch(name)
            and KEY.fullmatch(obj["role"])
            and pair(obj["anchor"])
            and pair(obj["radius"])
            and obj["parts"],
            "Confira o objeto e seu apoio.",
        )
    for name, x, y in doc["instances"]:
        check(
            name in doc["assets"] and pair([x, y]) and x < 376 and y < 600,
            "Confira a posição das peças.",
        )
    for contact in doc["contacts"]:
        check(
            KEY.fullmatch(contact["role"]) and pair(contact["point"]),
            "Confira o ponto de contato.",
        )
    for p in doc["layers"] + [p for o in doc["assets"].values() for p in o["parts"]]:
        im = images[p["file"]]
        check(
            pair(p["at"])
            and pair(p["pivot"])
            and p["pivot"][0] < im.width
            and p["pivot"][1] < im.height,
            "Confira a posição e o pivô.",
        )
        check(
            p["role"] in ("fixed", "fruit", "leaf", "grass")
            and 0 <= p["amplitude"] <= 8
            and 1 <= p["period"] <= 1000
            and type(p["phase"]) is int,
            "Confira a animação.",
        )
    if s := doc.get("stream"):
        check(
            pair(s["at"]) and 0 < s["fps"] <= 24 and s["frames"],
            "Confira a sequência da água.",
        )
        check(
            len({images[f].size for f in s["frames"]}) == 1,
            "A água mudou de tamanho entre quadros.",
        )


def compile_scene(source, place, web=WEB):
    check(KEY.fullmatch(place), "Use uma chave simples para o lugar.")
    doc = json.loads((source / "bundle.json").read_text())
    images = {}
    pixels = 0
    for name, expected in doc.pop("files").items():
        check(KEY.fullmatch(name), "Nome de imagem inválido.")
        path = source / (name + ".png")
        check(
            not path.is_symlink()
            and hashlib.sha256(path.read_bytes()).hexdigest() == expected,
            f"Confira o hash de {name}.",
        )
        with Image.open(path, formats=["PNG"]) as im:
            pixels += im.width * im.height
            check(
                im.width <= 1024 and im.height <= 2048 and pixels <= 4_000_000,
                "O pacote excede o limite de textura.",
            )
            images[name] = im.convert("RGBA")
    validate(doc, images)
    rects = {}
    x = y = height = 0
    for name, im in sorted(images.items(), key=lambda item: (-item[1].height, item[0])):
        if x + im.width > 1024:
            x, y, height = 0, y + height + 1, 0
        rects[name] = [x, y, im.width, im.height]
        x += im.width + 1
        height = max(height, im.height)
    check(y + height <= 4096, "Reduza a altura do atlas.")
    atlas = Image.new("RGBA", (1024, y + height))
    for name, im in images.items():
        atlas.paste(im, tuple(rects[name][:2]))
    dest = web / "scenes" / place
    dest.mkdir(parents=True, exist_ok=True)
    import io

    buf = io.BytesIO()
    atlas.save(buf, "WEBP", lossless=True, method=4)
    raw = buf.getvalue()
    image = "atlas-" + hashlib.sha256(raw).hexdigest()[:16] + ".webp"
    doc.update(rects=rects, atlas=image)
    content = json.dumps(
        doc, ensure_ascii=False, separators=(",", ":"), sort_keys=True
    ).encode()
    manifest = "scene-" + hashlib.sha256(content).hexdigest()[:16] + ".json"
    (dest / image).write_bytes(raw)
    (dest / manifest).write_bytes(content)
    # Só substitui os arquivos gerados que o registro anterior apontava.
    registry = web / "petbundles.js"
    prefix = "const PET_BUNDLES = "
    catalog = (
        json.loads(registry.read_text().removeprefix(prefix).rstrip(";\n"))
        if registry.exists()
        else {}
    )
    old = catalog.get(place)
    catalog[place] = manifest
    registry.write_text(prefix + json.dumps(catalog, sort_keys=True) + ";\n")
    if (
        old
        and old != manifest
        and re.fullmatch(r"scene-[0-9a-f]{16}\.json", old)
        and (dest / old).exists()
    ):
        previous = json.loads((dest / old).read_text())["atlas"]
        (dest / old).unlink()
        if previous != image and re.fullmatch(r"atlas-[0-9a-f]{16}\.webp", previous):
            (dest / previous).unlink(missing_ok=True)
    return dest / manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--place", required=True)
    args = parser.parse_args()
    print(compile_scene(args.source, args.place))
