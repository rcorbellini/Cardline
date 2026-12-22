"""O controle das contas sintéticas do bichinho: ver o jogo e jogar, só pelas rotas que a página usa.

O agente `bichinho-jogador` joga com as contas criadas por `scripts/bichinho_contas.py`. Tudo passa pelo servidor,
com o token de acesso da conta (escopo `bichinho`): o script não abre o banco e só chama as rotas do jogo (`/api/pet…`
e o sino), e o servidor recusa qualquer outra, então ele não faz nada que um jogador não faria.

    uv run python scripts/bichinho_jogar.py painel tanque            # o resumo para decidir (o bichinho, os outros, o evento…)
    uv run python scripts/bichinho_jogar.py painel tanque --json     # o mesmo, em JSON (--secao bau: só uma parte)
    uv run python scripts/bichinho_jogar.py ver tanque bau           # uma tela inteira, sem os desenhos (pet, bau, feira,
                                                                     #   defesa, covil, rancho, visual, sino, outro ID, luta ID,
                                                                     #   openapi, manual)
    uv run python scripts/bichinho_jogar.py ovo tanque Musgo         # o ovo do rancho (a conta sem nenhum monstrinho)
    uv run python scripts/bichinho_jogar.py agir tanque comer racao  # um /api/pet/act (o cuidado, ir, comprar, vestir…)
    uv run python scripts/bichinho_jogar.py treinar tanque vida      # treina com o mini jogo jogado por uma mão humana
    uv run python scripts/bichinho_jogar.py treinar tanque vida --solo   # o treino sem o mini jogo (a nota vem do foco)
    uv run python scripts/bichinho_jogar.py chamar tanque POST /api/pet/12/battle   # outra rota do jogo, com o JSON no fim

O mini jogo é jogado na página. Aqui a nota sai de uma mão humana boa, não perfeita: em média 0,45 + 0,45 × a
facilidade que o servidor mandou, com o tremor de quem joga (desvio de 0,12). A nota não se escolhe.

Cada ação fica em `data/bots/<conta>/acoes.jsonl` (ao lado do arquivo das contas) e cada painel acrescenta uma linha em `historico.jsonl` (o nível, as
moedas, as forças, o baú), para a análise da progressão. `data/` não vai para o git.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from datetime import datetime
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ACCOUNTS = ROOT / "data" / "bots" / "contas.json"
# as rotas que a página usa no jogo: o bichinho, os outros, as lutas, o covil, a feira, e o sino (para ver o que aconteceu)
ALLOWED = re.compile(r"^/api/(pet(/[\w/]+)?|notifications(/read)?|bots/estado)$")
SCREENS = {"pet": "/api/pet", "bau": "/api/pet/gear", "feira": "/api/pet/feira", "defesa": "/api/pet/defense",
           "covil": "/api/pet/lair", "rancho": "/api/pet/ranch", "visual": "/api/pet/looks", "sino": "/api/notifications",
           "openapi": "/api/pet/openapi",  # o contrato do jogo (inteiro: o texto dele é o que ensina)
           "manual": "/api/pet/manual"}  # o manual do jogador (as regras de cada sistema), impresso em Markdown
HEAVY = {"sprite", "sprites", "palette", "egg", "brain", "hsl", "colors", "shape", "art", "frames", "figure", "trace", "rhythm",
         "dex", "album", "learned_net"}  # os desenhos e a rede por dentro: a página desenha, o jogador não lê
HAND = (.45, .45, .12)  # a mão humana no mini jogo: a nota média é a + b × facilidade, com este desvio


# --- o servidor ------------------------------------------------------------------------------------


class GameError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(f"{status}: {detail}")
        self.status, self.detail = status, detail


def load(key: str, path: Path = ACCOUNTS) -> dict:
    if not path.exists():
        raise SystemExit(f"Não achei {path}. Crie as contas antes: uv run python scripts/bichinho_contas.py")
    accounts = json.loads(path.read_text())
    if key not in accounts:
        raise SystemExit(f"Não existe a conta {key!r}. As contas: {', '.join(accounts)}.")
    return accounts[key] | {"key": key, "dir": str(path.parent)}


def call(bot: dict, method: str, route: str, body: dict | None = None):
    """Uma chamada com o token da conta, nas rotas que a página usa. Erro do jogo vira `GameError` com o que ele disse."""
    if not ALLOWED.match(route.split("?")[0]):
        raise SystemExit(f"{route} não é uma rota do jogo: o jogador só usa {ALLOWED.pattern}.")
    data = json.dumps(body).encode() if body is not None else (b"{}" if method != "GET" else None)
    req = urllib.request.Request(bot["url"].rstrip("/") + route, data=data, method=method,
                                 headers={"Authorization": f"Bearer {bot['token']}", "Content-Type": "application/json",
                                          "User-Agent": "cardline-bot"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            detail = json.loads(raw).get("detail", raw.decode())
        except ValueError:
            detail = raw.decode()[:300]
        raise GameError(e.code, str(detail)) from None


def folder(bot: dict) -> Path:
    path = Path(bot["dir"]) / bot["key"]
    path.mkdir(parents=True, exist_ok=True)
    return path


def log(bot: dict, kind: str, entry: dict) -> None:
    with (folder(bot) / f"{kind}.jsonl").open("a") as f:
        f.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%S")} | entry, ensure_ascii=False) + "\n")


def act(bot: dict, method: str, route: str, body: dict | None = None):
    """Uma ação (o que muda o jogo): chama e anota em `acoes.jsonl`, com o que o jogo respondeu."""
    try:
        out = call(bot, method, route, body)
    except GameError as e:
        log(bot, "acoes", {"route": route, "body": body, "status": e.status, "text": e.detail})
        raise
    res = out.get("result") if isinstance(out, dict) else None
    text = res.get("text") if isinstance(res, dict) else None
    log(bot, "acoes", {"route": route, "body": body, "status": 200, "text": text})
    return out


# --- o que se lê -----------------------------------------------------------------------------------


def slim(o, depth: int = 0):
    """A tela sem os desenhos, sem a rede por dentro e sem os textos enormes: o que o jogador lê para decidir."""
    if isinstance(o, dict):
        return {k: slim(v, depth + 1) for k, v in o.items() if k not in HEAVY}
    if isinstance(o, list):
        return [slim(v, depth + 1) for v in o]
    if isinstance(o, str) and len(o) > 400:
        return o[:400] + "…"
    return o


def fmt_time(ts) -> str | None:
    if ts in (None, 0):
        return None
    if isinstance(ts, (int, float)):
        return time.strftime("%d/%m %H:%M", time.localtime(ts))
    return str(ts)[5:16].replace("T", " ")


def soft(fn, *args):
    """Uma tela que pode não abrir agora (sem bichinho, longe dela): o painel segue com o que deu."""
    try:
        return fn(*args)
    except GameError as e:
        return {"erro": e.detail}


def collect(bot: dict) -> dict:
    """Junta as telas do jogo num painel: o bichinho ativo, a sacola e o baú, a feira, o evento, o covil, a defesa, os
    outros bichinhos (do rancho e da liga), a reserva e o salão, e os avisos do sino que ainda não foram lidos."""
    view = call(bot, "GET", "/api/pet")
    pet = view.get("pet")
    out: dict = {"conta": {"key": bot["key"], "handle": bot.get("handle"), "build": bot.get("build"),
                           "elemento_alvo": bot.get("element")},
                 "agora": time.strftime("%Y-%m-%d %H:%M"),
                 "reserva": [slim(p) for p in view.get("reserve") or []],
                 "reserva_max": view.get("reserve_max"),
                 "salao": [{k: h.get(k) for k in ("id", "name", "element", "level", "stage_label", "rarity", "why", "leaves")}
                           for h in view.get("hall") or []],
                 "legado": view.get("legacy"),
                 "pipelines_para_derivar": len(view.get("pulls") or [])}
    if pet is None:
        out["bichinho"] = None
        out["dica"] = "A conta não tem bichinho ativo: choque o ovo do rancho (ovo CONTA NOME) ou traga um da reserva."
        return out
    gear = soft(call, bot, "GET", "/api/pet/gear")
    lair = soft(call, bot, "GET", "/api/pet/lair")
    ranch = soft(call, bot, "GET", "/api/pet/ranch")
    defense = soft(call, bot, "GET", "/api/pet/defense")
    market = soft(call, bot, "GET", "/api/pet/feira")
    bell = soft(call, bot, "GET", "/api/notifications")
    mats = gear.get("mats", {}) if isinstance(gear, dict) else {}
    lv = pet.get("level") or {}
    out["bichinho"] = {
        "id": pet["id"], "nome": pet["name"], "fase": pet.get("stage_label"), "nivel": lv.get("n"), "xp": pet.get("xp"),
        "xp_proximo_nivel": lv.get("to"), "xp_por_acao": lv.get("xp"), "proxima_fase": pet.get("next"),
        "raridade": pet.get("rarity_label"), "estrelas": pet.get("stars"), "brilhante": pet.get("shiny"),
        "elemento": pet.get("element_label"), "elemento_key": pet.get("element"), "segundo_elemento": pet.get("element2_label"),
        "afinidade": pet.get("affinity"), "forma": pet.get("form_label"), "estilo": pet.get("style_label"),
        "forma2": pet.get("form2_label"), "forma_rara": pet.get("rare_form"), "dias": pet.get("days"), "velho": pet.get("old"),
        "lugar": pet.get("place"), "lugar_nome": pet.get("place_label"), "dormindo": pet.get("asleep"),
        "acorda": fmt_time(pet.get("sleep_until")), "expedicao": slim(pet.get("trip")),
        "barras": pet.get("needs"), "saude": pet.get("health_band"), "limite_de_vida": (pet.get("health_band") or {}).get("life"), "vinculo": pet.get("bond"),
        "humor": (pet.get("mood") or {}).get("text"), "mente": pet.get("mind"), "vontade": pet.get("will"),
        "temperamento": {t["key"]: t["value"] for t in pet.get("temper") or []},
        "personalidade": slim(pet.get("persona")),
        "vitorias": pet.get("wins"), "derrotas": pet.get("losses"), "lutas_restantes_hoje": pet.get("battles_left"),
        "forcas": {s["key"]: {k: s.get(k) for k in ("value", "bonus", "pull", "damp", "talent", "skill")} for s in pet.get("stats") or []},
        "talentos": slim(pet.get("talents")), "lembranca": slim(pet.get("memory")),
        "ficha_de_luta": pet.get("build"), "poder": {k: (pet.get("power") or {}).get(k) for k in ("label", "text")},
        "caminho_dos_niveis": slim((pet.get("road") or [])[:3]),
        "ultimo_treino": slim(pet.get("last")), "campo": {k: (pet.get("train") or {}).get(k) for k in ("here", "bonus", "max")},
    }
    out["recursos"] = {r["key"]: r.get("n") for r in pet.get("resources") or []} | {
        "capsulas": (pet.get("ranch") or {}).get("capsules"), "cristais_de_memoria": (view.get("legacy") or {}).get("crystals")}
    out["sacola"] = [{k: i.get(k) for k in ("key", "label", "n", "price", "taste", "text")} for i in pet.get("items") or [] if i.get("n") or i.get("free")]
    out["loja_de_comida"] = [{k: i.get(k) for k in ("key", "label", "price", "taste")} for i in pet.get("items") or [] if not i.get("n") and i.get("price")]
    out["cuidados"] = {k: [c["key"] for c in v] for k, v in (pet.get("cares") or {}).items()}
    if isinstance(gear, dict) and "items" in gear:
        worn = set(gear.get("worn") or [])
        out["bau"] = {"itens": len(gear["items"]), "maximo": gear.get("cap"), "vestidos": sorted(worn),
                      "materiais": mats, "refino": gear.get("refine"),
                      "itens_lista": [{k: i.get(k) for k in ("id", "kind", "name", "rarity", "level", "refine", "effect", "unique", "element",
                                                            "bonus", "power", "set", "scrap", "scrap_po", "next")} | {"vestido": i["id"] in worn}
                                      for i in gear["items"]]}
    else:
        out["bau"] = gear
    out["equipamento"] = slim(pet.get("loadout")) | {"salvos": pet.get("loadouts")}
    out["objetivos"] = pet.get("goals")
    out["evento"] = slim(pet.get("event"))
    out["cena"] = slim(pet.get("scene"))
    # o chefão no ar (de evento ou chamado no covil): a página o mostra na cena do lugar e no mapa (live_boss)
    boss = (pet.get("scene") or {}).get("boss")
    out["chefao"] = ({k: boss.get(k) for k in ("label", "place", "place_label", "where", "starts_at", "ends_at", "weak", "resist",
                                               "moment", "hp", "hp_max", "down", "total", "top", "mine", "called", "queen")}
                     if boss else None) or next(({"label": pl.get("live_boss", {}).get("label"), "place": pl.get("key"),
                                                  "ends_at": pl["live_boss"].get("ends_at"), "called": pl["live_boss"].get("called")}
                                                 for pl in pet.get("places") or [] if pl.get("live_boss")), None)
    out["lugares"] = [{k: p.get(k) for k in ("key", "label", "here", "min", "locked", "region", "found", "element", "pets", "boss", "live_boss",
                                             "best", "defense", "monsters", "set_build", "set_bonus")} for p in pet.get("places") or []]
    out["expedicoes"] = {"destinos": slim(pet.get("trips")), "em_andamento": slim(pet.get("expeditions")),
                         "viajantes": slim(pet.get("travelers"))}
    out["rancho"] = {"itens": slim(pet.get("ranch")), "moradores": slim(pet.get("residents")), "laços": slim(pet.get("bonds"))}
    out["arena"] = slim(pet.get("arena_board")) | {"rodada": slim(pet.get("arena_round"))}
    out["feira"] = slim(market)
    out["covil"] = slim(lair)
    out["defesa"] = slim(defense)
    if isinstance(ranch, dict) and "pets" in ranch:
        out["outros_bichinhos"] = [slim(p) for p in ranch["pets"]]
        out["liga"] = slim(ranch.get("league"))
    else:
        out["outros_bichinhos"] = ranch
    out["sino"] = [{k: n.get(k) for k in ("at", "kind", "text", "title", "read")} for n in (bell if isinstance(bell, list) else (bell or {}).get("items", []))
                   if not n.get("read")][:20] if not (isinstance(bell, dict) and "erro" in bell) else bell
    out["diario"] = slim(view.get("diary"))
    out["alertas"] = alerts(out)
    return out


def alerts(p: dict) -> list[str]:
    """O que pede atenção agora: as barras baixas, as escolhas que esperam e os limites perto do fim."""
    b, out = p["bichinho"], []
    bars = b.get("barras") or {}
    life = b.get("limite_de_vida")
    if life and (bars.get("health") or 0) < life + 15:
        out.append(f"saúde {bars.get('health')} perto do limite {life}: abaixo dele o guaraná/açaí custa um dia de vida")
    for key, label, low in (("food", "comida", 35), ("joy", "alegria", 35), ("energy", "energia", 25), ("health", "saúde", 60)):
        if (bars.get(key) or 0) < low:
            out.append(f"{label} baixa ({bars.get(key)})")
    t = b.get("talentos") or {}
    if t.get("offer"):
        out.append("tem talento para escolher (talentos.offer)")
    if t.get("path_offer"):
        out.append("tem escolha única esperando (talentos.path_offer)")
    if b.get("lembranca"):
        out.append("tem lembrança para escolher (lembranca)")
    bau = p.get("bau") or {}
    if bau.get("maximo") and bau.get("itens", 0) >= .9 * bau["maximo"]:
        out.append(f"baú quase cheio ({bau['itens']}/{bau['maximo']})")
    # o que a luta sente é o bônus de forças do item (raridade e escolha), não o nível nem o "poder"
    def _score(it):
        # o épico traz um efeito (fio afiado, passo leve...) que pesa mais que o bônus de forças
        return sum(x.get("value") or 0 for x in it.get("bonus") or []) + (100 if it.get("effect") else 0)
    best: dict = {}
    for it in bau.get("itens_lista") or []:
        if it.get("vestido"):
            best[it.get("kind")] = max(best.get(it.get("kind"), 0), _score(it))
    better = [it for it in bau.get("itens_lista") or [] if not it.get("vestido") and _score(it) > best.get(it.get("kind"), 0)]
    worn_kinds = {it.get("kind") for it in bau.get("itens_lista") or [] if it.get("vestido")}
    have_kinds = {it.get("kind") for it in bau.get("itens_lista") or []}
    empty = [k for k in ("elmo", "oculos", "lenco", "amuleto", "luvas", "botas") if k not in worn_kinds]
    if empty and bau.get("itens_lista"):
        out.append("espaço(s) de item vazio(s): " + ", ".join(f"{k}{' (tem no baú)' if k in have_kinds else ' (não tem)'}" for k in empty))
    if better:
        out.append(f"{len(better)} item(ns) no baú com mais bônus de forças que o vestido (ex.: id {better[0]['id']} {better[0]['name']})")
    if p.get("reserva_max") and len(p.get("reserva") or []) >= p["reserva_max"]:
        out.append("reserva cheia")
    if (p["recursos"].get("capsulas") or 0) > 0:
        out.append(f"{p['recursos']['capsulas']} cápsula(s) grátis no rancho")
    for scope in ("day", "week"):
        for g in (p.get("objetivos") or {}).get(scope) or []:
            if not g.get("done") and (g.get("need") or 0) > 1 and g.get("n", 0) >= g["need"] - 1:
                out.append(f"objetivo perto: {g['label']} ({g['n']}/{g['need']})")
    if b.get("lutas_restantes_hoje"):
        out.append(f"{b['lutas_restantes_hoje']} luta(s) de hoje ainda livres")
    df = (p.get("defesa") or {}).get("defense") or {}
    log_ = df.get("log") or []
    if df.get("place") and log_ and log_[0].get("at"):
        try:
            idle_min = (time.time() - datetime.fromisoformat(log_[0]["at"]).timestamp()) / 60
            if idle_min > 12:
                tracks = ((df.get("replay") or {}).get("tracks")) or []
                hp = max(((t.get("hp") or 0) for t in tracks if isinstance(t, dict)), default=0)
                dps = ((p["bichinho"].get("ficha_de_luta") or {}).get("ataque") or {}).get("dps") or 0
                gap = f"; um monstro do nível tem {hp:,.0f} de vida e o dps é {dps}".replace(",", ".") if hp else ""
                out.append(f"defesa parada há {idle_min:.0f} min no nível {df.get('level')} (melhor {df.get('best')}): é o muro{gap}")
        except (ValueError, TypeError, AttributeError):
            pass
    if p.get("chefao"):
        out.append(f"chefão no ar: {p['chefao'].get('label')} ({p['chefao'].get('place')}); veja o painel antes de decidir ir")
    if p.get("sino") and isinstance(p["sino"], list):
        out.append(f"{len(p['sino'])} aviso(s) novo(s) no sino")
    return out


def history(bot: dict, p: dict) -> None:
    b = p.get("bichinho")
    if not b:
        log(bot, "historico", {"bichinho": None})
        return
    log(bot, "historico", {"pet": b["id"], "nivel": b["nivel"], "xp": b["xp"], "fase": b["fase"], "elemento": b["elemento_key"],
                           "moedas": p["recursos"].get("moedas"), "po": p["recursos"].get("po"),
                           "forcas": {k: v["value"] for k, v in b["forcas"].items()}, "barras": b["barras"],
                           "vitorias": b["vitorias"], "derrotas": b["derrotas"], "bau": (p.get("bau") or {}).get("itens"),
                           "poder_equipamento": (p.get("equipamento") or {}).get("power"),
                           "dps": ((b.get("ficha_de_luta") or {}).get("ataque") or {}).get("dps"),
                           "vida_luta": ((b.get("ficha_de_luta") or {}).get("defesa") or {}).get("hp")})


def text(p: dict) -> str:
    """O painel em poucas linhas, para ler no terminal (o JSON tem tudo)."""
    c, b = p["conta"], p.get("bichinho")
    lines = [f"== @{c['handle']} · build {c['build']} · elemento-alvo {c['elemento_alvo']} · {p['agora']}"]
    if not b:
        return "\n".join(lines + [p.get("dica", ""), f"Reserva: {len(p['reserva'])} · salão: {len(p['salao'])}"])
    bars = b["barras"] or {}
    lines += [
        f"{b['nome']} (#{b['id']}) · {b['fase']} · nível {b['nivel']} (xp {b['xp']}, próximo em {b['xp_proximo_nivel']}) · "
        f"{b['raridade']} {'★' * (b['estrelas'] or 0)} · {b['elemento']}" + (f" + {b['segundo_elemento']}" if b['segundo_elemento'] else ""),
        f"Em {b['lugar_nome']}" + (f" · dormindo até {b['acorda']}" if b['dormindo'] else "") +
        (f" · na expedição {b['expedicao']}" if b['expedicao'] else ""),
        f"Comida {bars.get('food')} · alegria {bars.get('joy')} · energia {bars.get('energy')} · saúde {bars.get('health')} "
        f"({(b['saude'] or {}).get('label')}) · vínculo {b['vinculo']} · vontade {b['vontade']}",
        f"Humor: {b['humor']}",
        f"Mente: {(b.get('mente') or {}).get('label')} ({'; '.join((b.get('mente') or {}).get('text') or [])})",
        "Recursos: " + " · ".join(f"{k} {v}" for k, v in p["recursos"].items() if v is not None),
        "Forças: " + " · ".join(f"{k} {v['value']}{'+' + str(v['bonus']) if v['bonus'] else ''}"
                                f"{' (puxa)' if v['pull'] else ''}{' (segura)' if v['damp'] else ''} [{v['talent']}, prática {v['skill']}]"
                                for k, v in b["forcas"].items()),
        f"Afinidade: {json.dumps(b['afinidade'], ensure_ascii=False)}",
        f"Talentos: {json.dumps({k: (b['talentos'] or {}).get(k) for k in ('builds', 'learned', 'paths', 'path_offer', 'path_milestones')}, ensure_ascii=False)}",
    ]
    atk, dfn = (b["ficha_de_luta"] or {}).get("ataque", {}), (b["ficha_de_luta"] or {}).get("defesa", {})
    lines.append(f"Luta: dps {atk.get('dps')} · dano {atk.get('dmg')} · poder {atk.get('power')} a cada {atk.get('every')} golpes · "
                 f"crítico {atk.get('crit')} · vida {dfn.get('hp')} · segura {dfn.get('hold')} · esquiva {dfn.get('dodge')} · "
                 f"espinhos {dfn.get('thorns')} · regen {dfn.get('regen')}")
    bau = p.get("bau") or {}
    lines.append(f"Baú: {bau.get('itens')}/{bau.get('maximo')} · vestidos {bau.get('vestidos')} · poder do equipamento "
                 f"{(p.get('equipamento') or {}).get('power')}")
    lines.append("Sacola: " + ", ".join(f"{i['key']} {i['n']}" for i in p["sacola"] if i.get("n")))
    for scope, label in (("day", "Objetivos do dia"), ("week", "Da semana")):
        goals = (p.get("objetivos") or {}).get(scope) or []
        lines.append(f"{label}: " + "; ".join(f"{g['label']} {g['n']}/{g['need']}{' ✓' if g['done'] else ''}" for g in goals))
    ch = p.get("chefao") or {}
    if ch:
        lines.append(f"CHEFÃO NO AR: {ch.get('label')} {ch.get('where') or ch.get('place')} (até {fmt_time(ch.get('ends_at'))}), "
                     f"{'chamado no covil' if ch.get('called') else 'de evento'}; vida {ch.get('hp')}/{ch.get('hp_max')}, "
                     f"dano do time {ch.get('total')}, o meu {ch.get('mine')}; fraco a {ch.get('weak')}, resiste a {ch.get('resist')}; "
                     f"momento: {(ch.get('moment') or {}).get('label')} → {(ch.get('moment') or {}).get('answer_label')}")
    ev = p.get("evento") or {}
    if ev:
        lines.append(f"Evento: {ev.get('label')} {ev.get('where')} ({fmt_time(ev.get('starts_at'))} a {fmt_time(ev.get('ends_at'))}), "
                     f"fraco a {ev.get('weak')}, resiste a {ev.get('resist')}; momento: {(ev.get('moment') or {}).get('label')} → "
                     f"{(ev.get('moment') or {}).get('answer_label')}")
    others = p.get("outros_bichinhos")
    if isinstance(others, list):
        lines.append(f"Outros bichinhos ({len(others)}): " + "; ".join(
            f"#{o.get('id')} {o.get('name')} de @{(o.get('owner') or {}).get('handle')} ({o.get('element')}, nível {o.get('level')}, "
            f"{o.get('place_label') or o.get('place')})" for o in others[:12]))
    lines.append("Lugares abertos: " + ", ".join(f"{pl['key']}{'*' if pl['here'] else ''}" + (f"({pl['pets']})" if pl.get("pets") else "")
                                                 for pl in p["lugares"] if not pl.get("locked")))
    lines.append(f"Reserva {len(p['reserva'])}/{p['reserva_max']} · salão {len(p['salao'])}")
    if p["alertas"]:
        lines.append("Alertas: " + " · ".join(p["alertas"]))
    return "\n".join(lines)


# --- o que se faz ----------------------------------------------------------------------------------


def hand_score(ease: float, rng: random.Random) -> float:
    """A nota de uma mão humana boa no mini jogo: cresce com a facilidade, com o tremor de quem joga."""
    a, b, sd = HAND
    return round(min(1.0, max(0.0, rng.gauss(a + b * ease, sd))), 3)


def train(bot: dict, stat: str, solo: bool, rng: random.Random) -> dict:
    """Manda treinar. Se ele obedece, o mini jogo é jogado pela mão humana (`hand_score`) e o fim vai para o servidor."""
    out = act(bot, "POST", "/api/pet/train", {"stat": stat, "solo": solo})
    res = out.get("result") or {}
    game = res.get("game")
    if solo or not game:
        return res
    time.sleep(rng.uniform(4, 9))  # o tempo de jogar
    score = hand_score(float(game.get("ease") or 0), rng)
    end = act(bot, "POST", "/api/pet/train/finish", {"token": game["token"], "score": score})
    return {"comeco": res.get("text"), "facilidade": game.get("ease"), "nota": score} | (end.get("result") or {})


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--contas", type=Path, default=ACCOUNTS, help="o arquivo dos tokens (padrão: data/bots/contas.json)")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("painel", help="o resumo para decidir")
    s.add_argument("conta")
    s.add_argument("--json", action="store_true")
    s.add_argument("--secao", help="só uma parte do JSON (ex.: bau, feira, covil, lugares, evento, outros_bichinhos)")
    s = sub.add_parser("ver", help="uma tela inteira, sem os desenhos")
    s.add_argument("conta")
    s.add_argument("tela", help=", ".join(SCREENS) + ", outro ID ou luta ID")
    s.add_argument("id", nargs="?")
    s = sub.add_parser("ovo", help="o ovo do rancho")
    s.add_argument("conta")
    s.add_argument("nome")
    s = sub.add_parser("agir", help="um /api/pet/act")
    s.add_argument("conta")
    s.add_argument("acao")
    s.add_argument("arg", nargs="?")
    s = sub.add_parser("treinar", help="treinar uma força")
    s.add_argument("conta")
    s.add_argument("forca")
    s.add_argument("--solo", action="store_true")
    s = sub.add_parser("chamar", help="outra rota do jogo")
    s.add_argument("conta")
    s.add_argument("metodo", choices=("GET", "POST", "PATCH"))
    s.add_argument("rota")
    s.add_argument("corpo", nargs="?", help="o JSON do corpo")
    a = p.parse_args()
    bot = load(a.conta, a.contas)
    try:
        if a.cmd == "painel":
            panel = collect(bot)
            history(bot, panel)
            (folder(bot) / "painel.json").write_text(json.dumps(panel, ensure_ascii=False, indent=1))
            if a.secao:
                print(json.dumps(panel.get(a.secao, panel.get("bichinho", {}).get(a.secao)), ensure_ascii=False, indent=1))
            else:
                print(json.dumps(panel, ensure_ascii=False, indent=1) if a.json else text(panel))
            return
        if a.cmd == "ver":
            route = {"outro": f"/api/pet/{a.id}", "luta": f"/api/pet/battles/{a.id}"}.get(a.tela) or SCREENS.get(a.tela)
            if route is None:
                raise SystemExit(f"Tela desconhecida: {a.tela}. As telas: {', '.join(SCREENS)}, outro ID, luta ID.")
            if a.tela == "manual":  # o mesmo texto da página (Mais → Manual), com o que o programa precisa saber
                m = call(bot, "GET", route)
                print(f"# O manual do Bichinho (versão {m['version']})\n")
                for s in m["sections"]:
                    print(f"## {s['title']}\n\n{s['md']}\n" + (f"\n**Pelo token:** {s['api']}\n" if s["api"] else ""))
                return
            out = call(bot, "GET", route) if a.tela == "openapi" else slim(call(bot, "GET", route))
        elif a.cmd == "ovo":
            out = slim(act(bot, "POST", "/api/pet", {"name": a.nome}).get("result"))
        elif a.cmd == "agir":
            res = act(bot, "POST", "/api/pet/act", {"action": a.acao, "arg": a.arg})
            out = slim(res.get("result")) | {"barras": (res.get("pet") or {}).get("needs"), "moedas": (res.get("pet") or {}).get("coins")}
        elif a.cmd == "treinar":
            out = slim(train(bot, a.forca, a.solo, random.Random()))
        else:
            body = json.loads(a.corpo) if a.corpo else None
            res = act(bot, a.metodo, a.rota, body) if a.metodo != "GET" else call(bot, "GET", a.rota)
            out = slim(res.get("result", res) if isinstance(res, dict) and a.metodo != "GET" else res)
    except GameError as e:
        print(f"O jogo respondeu {e.status}: {e.detail}", file=sys.stderr)
        sys.exit(1)
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
