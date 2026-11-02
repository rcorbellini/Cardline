"""Os modelos de estilo do vídeo: o jeito do vídeo guardado com um nome, para usar de novo (ao criar uma pipeline ou no
Estúdio). Guardam o estilo, a capa e o resumo, o som e o modo do roteiro; não guardam o que é só de um vídeo (os cortes,
os textos escritos e as gravações). Ficam nas preferências da conta (`users.prefs["templates"]`)."""

from __future__ import annotations

import secrets
from datetime import datetime

from . import auth
from .overlay import parse_colors, parse_layout, parse_timeline

MAX_NAME = 40
BOOLS = ("narration", "top_cards", "mute", "brand", "list_progress", "logo")


def clean(style: dict) -> dict:
    """O estilo conferido (o formato das preferências: `logo` liga e desliga, `logo_name` é o arquivo)."""
    if not isinstance(style, dict):
        raise ValueError("Estilo inválido.")
    out: dict = {}
    for key in BOOLS:
        if key in style:
            out[key] = bool(style[key])
    if (cur := str(style.get("currency") or "").upper()) in ("USD", "BRL"):
        out["currency"] = cur
    if style.get("narration_mode") in ("voz", "texto", "ambos"):
        out["narration_mode"] = style["narration_mode"]
    if style.get("music"):
        out["music"] = str(style["music"])[:64]
    if isinstance(style.get("music_volume"), (int, float)):
        out["music_volume"] = max(5, min(100, int(style["music_volume"])))
    if style.get("logo_name"):
        out["logo_name"] = str(style["logo_name"])[:120]
    if style.get("colors"):
        out["colors"] = parse_colors(style["colors"])
    if style.get("layout"):
        out["layout"] = parse_layout(style["layout"])
    times = parse_timeline({k: v for k, v in (style.get("timeline") or {}).items() if k != "segments"}) if isinstance(
        style.get("timeline"), dict) else None
    if times:
        out["timeline"] = times  # os cortes são de um vídeo: não entram no modelo
    return out


def items(con, user_id: int) -> list[dict]:
    return list(auth.prefs(con, user_id).get("templates") or [])


def save(con, user_id: int, name: str, style: dict, limit: int | None) -> dict:
    name = " ".join(str(name or "").split())[:MAX_NAME]
    if not name:
        raise ValueError("Dê um nome ao modelo.")
    have = items(con, user_id)
    same = next((t for t in have if t["name"].casefold() == name.casefold()), None)
    if same is None and limit is not None and len(have) >= limit:
        raise PermissionError(f"O seu plano guarda {limit} modelos: apague um para guardar outro.")
    item = {"id": same["id"] if same else secrets.token_hex(4), "name": name, "style": clean(style),
            "saved_at": datetime.now().astimezone().isoformat(timespec="seconds")}
    rest = [t for t in have if t is not same]
    auth.save_prefs(con, user_id, {"templates": [item, *rest]})  # o mesmo nome substitui o de antes
    return item


def rename(con, user_id: int, template_id: str, name: str) -> dict:
    name = " ".join(str(name or "").split())[:MAX_NAME]
    if not name:
        raise ValueError("Dê um nome ao modelo.")
    have = items(con, user_id)
    item = next((t for t in have if t["id"] == template_id), None)
    if item is None:
        raise LookupError("Modelo não encontrado.")
    if any(t is not item and t["name"].casefold() == name.casefold() for t in have):
        raise ValueError("Já existe um modelo com esse nome.")
    item["name"] = name
    auth.save_prefs(con, user_id, {"templates": have})
    return item


def delete(con, user_id: int, template_id: str) -> None:
    have = items(con, user_id)
    if not any(t["id"] == template_id for t in have):
        raise LookupError("Modelo não encontrado.")
    auth.save_prefs(con, user_id, {"templates": [t for t in have if t["id"] != template_id]})
