"""Narração do vídeo com overlay: roteiro engraçado e trágico, sem spoiler, lido por uma voz em português.

O roteiro tem uma estrutura fixa, que garante o tempo e que o resultado só apareça no fim: a aposta (o valor
pago), a reação às cartas raras, a falsa esperança no meio e o desfecho depois do resumo ("Eu avisei.").
Um modelo local do Ollama escreve as piadas de algumas cartas, guiado por exemplos, e piada que foge das
regras é descartada. O roteiro fica em runs/<id>/narracao/roteiro.json e pode ser editado na página.

A voz é o XTTS-v2 (Coqui), na CPU. Como é um modelo generativo, uma fala às vezes sai errada: o Whisper
transcreve cada tomada e fica a que diz o texto certo. As tomadas ficam em cache pelo texto, então editar
uma fala refaz só ela. O som original do vídeo abaixa enquanto o narrador fala.

A mesma lista de falas serve aos textos na tela (captions.py): cada fala pode ser dita (`"voz"`, ligada se não vier),
aparecer escrita (`"tela": {"estilo", "cor", "pos"}`) ou as duas coisas. O modo da pipeline (`narration_mode`: "voz",
"texto" ou "ambos") decide o que o roteiro automático escreve; o texto na tela não precisa da voz instalada.
A fala dita pode ser a voz de quem abriu (`"gravacao"`: o arquivo em narracao/gravacoes/, gravado na página): ela
entra no lugar do narrador, no mesmo volume e abaixando o som do vídeo do mesmo jeito.

A voz depende do extra `narracao` (uv sync --extra narracao). Sem ele, o resto do cardline funciona igual;
este módulo só importa torch, XTTS e Whisper dentro das funções que narram.
"""

from __future__ import annotations

import difflib
import hashlib
import importlib.util
import json
import math
import os
import random
import re
import subprocess
import sys
import unicodedata
import urllib.request
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .collection import load_scan
from .config import Settings
from . import captions, games
from .music import volume_of as music_volume_of
from .video import ffmpeg_exe, probe

XTTS = "tts_models/multilingual/multi-dataset/xtts_v2"
REQUIRED = ("TTS", "faster_whisper", "num2words", "torch", "torchaudio")
SPEED = 1.08  # o XTTS fala devagar; um pouco mais rápido cabe melhor entre as cartas
TAKES = 3  # tomadas por fala, no máximo
GOOD = 0.85  # quanto do texto o Whisper precisa reconhecer para a tomada valer de primeira
GAP = 0.12  # respiro mínimo entre duas falas
SR = 48000
DUCK_DB = -14.0  # quanto o som original abaixa durante a fala
EFFECTS_DUCK_DB = -4.0  # e quanto os efeitos de fundo (ka-ching, aplausos) abaixam
ATTACK, RELEASE, RAMP = 0.15, 0.35, 0.12
TAIL = 1.2  # pausa depois da última fala; se o vídeo acabar antes, o último quadro fica mais tempo
MAX_LINES, MAX_CHARS = 30, 160
MODES = {"voz": "Narrador", "texto": "Texto na tela", "ambos": "Os dois"}
RECORDING = re.compile(r"[0-9a-f]{16}\.wav")  # o nome de uma gravação (o começo do sha1 do som)
MAX_RECORDING = 60.0  # segundos de uma gravação
LICENSE_MSG = (
    "A voz (XTTS-v2, 1,9 GB) ainda não foi baixada. Ela usa a licença CPML, só para uso não comercial "
    "(https://coqui.ai/cpml). Para aceitar e baixar, rode uma vez: COQUI_TOS_AGREED=1 uv run cardline voz"
)

# --- texto ------------------------------------------------------------------------------------

# como a voz deve ler (a página mostra o original); R inicial no Brasil soa como o H aspirado do "Hakuna"
PRONUNCIATION = {r"\bFacilier\b": "Facilliê", r"\bLeFou\b": "Lefú", r"\bHakuna\b": "Rakuna"}


def plain(text: str) -> str:
    text = unicodedata.normalize("NFD", text.lower())
    return re.sub(r"[^a-z0-9 ]+", " ", "".join(c for c in text if unicodedata.category(c) != "Mn"))


def words(text: str) -> list[str]:
    return plain(text).split()


def money_words(value: float, currency: str) -> str:
    """45 → "quarenta e cinco reais"; 9,04 USD → "nove dólares e quatro centavos"."""
    from num2words import num2words

    units, cents = int(value), round((value - int(value)) * 100)
    if cents == 100:
        units, cents = units + 1, 0
    one, many = ("real", "reais") if currency == "BRL" else ("dólar", "dólares")
    parts = [f"{num2words(units, lang='pt_BR')} {one if units == 1 else many}"] if units or not cents else []
    if cents:
        parts.append(f"{num2words(cents, lang='pt_BR')} centavo{'' if cents == 1 else 's'}")
    return " e ".join(parts)


def spell(text: str) -> str:
    """Números e valores por extenso (a voz lê "R$ 45" mal; o Whisper escreve "45" para "quarenta e cinco")."""
    try:
        from num2words import num2words
    except ImportError:
        return text

    def amount(m: re.Match) -> str:
        return money_words(float(m.group(2).replace(".", "").replace(",", ".")), "BRL" if m.group(1) == "R$" else "USD")

    text = re.sub(r"(R\$|US\$)\s?(\d[\d.]*(?:,\d{1,2})?)", amount, text)
    text = re.sub(r"\b[Dd]r\.", "Doutor", text)
    return re.sub(r"\d+", lambda m: num2words(int(m.group()), lang="pt_BR"), text)


def tts_text(text: str) -> str:
    """Texto para a voz. O XTTS lê ponto final como "ponto": no meio, pontos viram reticências (soam como pausa);
    no fim, saem (reticências no fim esticam a última palavra)."""
    text = spell(" ".join(text.replace("…", "...").split()))
    for pattern, spoken in PRONUNCIATION.items():
        text = re.sub(pattern, spoken, text)
    return re.sub(r"(?<!\.)\.(?!\.)", "...", re.sub(r"[.\s]+$", "", text))


def sound(word: str) -> str:
    """Chave de pronúncia de uma palavra, para o Whisper não ser cobrado pela grafia: "atiçar" = "atissar",
    "Hakuna" = "Acuna", "chamas" = "xamas", "mau" = "mal"."""
    w = plain(word.lower().replace("ç", "s")).strip()
    for a, b in (("ch", "x"), ("sh", "x"), ("lh", "li"), ("nh", "ni"), ("qu", "k"), ("ss", "s"), ("oo", "u"), ("y", "i"),
                 ("w", "u")):
        w = w.replace(a, b)
    w = re.sub(r"c(?=[ei])", "s", w).replace("c", "k")
    w = re.sub(r"^h|(?<=[^aeiou])h", "", w)
    w = re.sub(r"l$", "u", w)  # L final soa como U no Brasil: "mal" = "mau", "sinal" = "sinau"
    return re.sub(r"(.)\1+", r"\1", w)


def sounds(text: str) -> list[str]:
    return [sound(w) for w in words(spell(text).lower().replace("ç", "s"))]  # o ç antes de tirar os acentos


def similarity(expected: str, heard: str) -> float:
    return difflib.SequenceMatcher(None, sounds(expected), sounds(heard)).ratio()


def estimate(text: str) -> float:
    """Duração aproximada da fala (medida no XTTS a 1,08x: ~0,36 s por palavra, mais as pausas da pontuação)."""
    pauses = text.count("...") * 0.3 + len(re.findall(r"[,;:]|[.!?]+(?=\s)", text.replace("...", " "))) * 0.12
    return 0.35 + 0.36 * len(words(spell(text))) + pauses


# --- roteiro ----------------------------------------------------------------------------------

INTROS = ["{pago}. Um booster selado. E uma fé inabalável.", "{pago}. Um booster. E muita esperança.",
          "{pago} num booster. O que pode dar errado?"]
INTROS_PACKS = ["{pago}. {n} boosters selados. E uma fé inabalável.", "{pago}. {n} boosters. O que pode dar errado?"]
INTROS_FREE = ["Um booster selado. E uma fé inabalável.", "Um booster. E muita esperança.",
               "Mais um booster. O que pode dar errado?"]
HOPE = ["Calma. As boas vêm no final... é o que dizem.", "Respira. Ainda tem carta.", "Calma... ainda dá tempo de virar."]
OMENS = ["Comum. O universo está avisando.", "Hmm. Isso não cheira bem.", "Mais uma comum. Mau sinal."]
REACTIONS = games.LORCANA.reactions  # por jogo: games.Game.reactions
ENDINGS = {
    "loss": ["Eu avisei.", "Eu avisei... desde o começo.", "A profecia se cumpriu."],
    "profit": ["Tá. Dessa vez eu errei.", "Quem diria... a profecia falhou."],
    "even": ["Empatou. Nem a profecia sabia essa."],
    "unknown": ["E assim termina mais uma abertura."],
}
# os textos na tela são curtos (de 2 a 4 palavras): a fala explica, o texto grita
SCREEN_HOPE = ["Será que vem?", "Ainda dá tempo!", "Confia!"]
SCREEN_ENDINGS = {
    "loss": [("Não vai!", "manga", "#FFD60A"), ("Não foi dessa vez", "manga", "#FF453A")],
    "profit": [("Lucrou!", "manga", "#30D158"), ("Pagou o booster!", "manga", "#30D158")],
    "even": [("Empatou!", "placa", "#FFD60A")],
    "unknown": [("Que abertura!", "destaque", "#FFD60A")],
}

def joke_system(game: games.Game) -> str:
    return (
        f"Você escreve UMA fala curta de narrador para um vídeo de abertura de booster de {game.name}. Estilo: "
        "narrador de trailer, dramático, engraçado e um pouco trágico, humor brasileiro, de quem pressente que o "
        "booster vai dar errado. Faça trocadilho com o personagem, a versão ou o nome da carta (traduza se a piada "
        f"pedir; {game.joke_hint}). Nada em "
        "inglês além do nome do personagem: traduza a versão e o nome de cartas que não são personagens. No máximo "
        "9 palavras. Sem números, sem valores, sem falar de lucro ou prejuízo, sem a palavra foil."
    )


JOKE_SYSTEM = joke_system(games.LORCANA)
# piadas já aprovadas (o roteiro do teste); o modelo escreve só para as outras cartas
CURATED = {
    ("Timon", None): "Hakuna matata... sei.",
    ("Dr. Facilier", "Charlatan"): "Doutor Facilier, o charlatão. Pelo menos esse é sincero.",
    ("Scar", "Fiery Usurper"): "Logo de cara, o usurpador. Mau sinal.",
    ("LeFou", "Bumbler"): "LeFou. Em francês, o tolo. Indireta?",
    ("Rapunzel", "Letting Down Her Hair"): "Rapunzel, joga essa trança e me tira daqui.",
    ("Fan the Flames", None): "E essa se chama... Atiçar as Chamas.",
}
JOKE_EXAMPLES = """Exemplos (carta → fala):
- Timon, Grub Rustler (comum) → "Hakuna matata... sei."
- Dr. Facilier, Charlatan (comum) → "Doutor Facilier, o charlatão. Pelo menos esse é sincero."
- Rapunzel, Letting Down Her Hair (incomum) → "Rapunzel, joga essa trança e me tira daqui."
- Fan the Flames (ação, brilhante, última carta) → "E a última se chama... Atiçar as Chamas."
- Scar, Fiery Usurper (comum) → "Logo de cara, o usurpador. Mau sinal."
- LeFou, Bumbler (incomum) → "LeFou. Em francês, o tolo. Indireta?"
"""
BANNED = re.compile(r"\b(lucro|prejuizo|reais|real|dolar|dolares|preco|valor|resumo|total|foil|centavos?)\b")


@dataclass
class Timeline:
    cards: list[dict]  # cartas do scan.json, na ordem em que aparecem
    summary: float  # instante em que o resumo aparece no vídeo com overlay
    end: float  # fim do vídeo com overlay
    packs: int
    paid: float | None  # valor pago, na moeda em que foi pago
    paid_currency: str | None
    result: float | None  # (valor das cartas - pago) / pago
    intro: float = 0.0  # segundos de capa antes do vídeo (os instantes das cartas já contam com ela)
    game: games.Game = games.LORCANA

    @property
    def outcome(self) -> str:
        if self.result is None:
            return "unknown"
        return "loss" if self.result < -0.05 else "profit" if self.result > 0.05 else "even"


def timeline(settings: Settings, run, folder: Path) -> Timeline:
    """As cartas e os tempos no vídeo com overlay: a capa vem antes, então cada carta aparece `intro` depois."""
    from .overlay import out_of, split_quad, timing, turn_quad

    scan = load_scan(folder)
    meta = timing(folder / "overlay.mp4")
    intro = meta.get("intro", 0.0)
    segments = meta.get("segments")  # os trechos tirados e acelerados: a carta aparece no instante dela no vídeo que sai
    end = meta.get("end") or probe(folder / "overlay.mp4").duration
    items = scan["cards"]
    if scan.get("kind") == "lacrados":  # cada booster da pilha faz o papel de uma carta
        items = [{**p, "card_id": f"booster:{p['set']}", "foil": False, "rarity": None, "pack": 1} for p in scan["packs"]]
    total = sum(c.get("price_usd") or 0 for c in items)
    try:
        game = games.get(run["game"])
    except (KeyError, IndexError):  # pipeline de antes dos jogos
        game = games.get(scan.get("game"))
    return Timeline(
        cards=[{**c, "t": intro + out_of(segments, c["t"]), "quad": split_quad(turn_quad(c.get("quad"), meta.get("turn")), meta.get("split"))} for c in items], summary=meta.get("summary") or max(0.0, end - settings.outro_seconds),
        end=end, packs=max((c["pack"] or 1 for c in items), default=1), paid=run["paid"],
        paid_currency=run["paid_currency"], result=(total - run["paid_usd"]) / run["paid_usd"] if run["paid_usd"] else None,
        intro=intro, game=game,
    )


def fingerprint(tl: Timeline) -> str:
    """Muda quando muda o que o roteiro automático usa: as cartas, os instantes, o valor pago e o resultado."""
    data = [[c["card_id"], round(c["t"], 1), c["foil"], c["rarity"]] for c in tl.cards]
    data += [tl.paid, tl.paid_currency, tl.outcome, round(tl.summary, 1), round(tl.intro, 2)]
    return hashlib.sha1(json.dumps(data).encode()).hexdigest()[:12]


def clean_joke(text: str, card: dict | None = None) -> str | None:
    """Piada do modelo dentro das regras, ou None (sobra de JSON, outra língua, número, spoiler, longa demais).

    Também cai a piada que repete o inglês da carta (a versão, ou o nome de quem não é personagem): a voz em
    português lê "Grub Rustler" mal, e o Whisper não reconhece.
    """
    text = re.split(r'["”]\s*[}\]]|[{}\[\]\n]', text)[0]
    text = "".join(ch for ch in text if ord(ch) < 0x250 or ch in "…’‘“”–—")
    text = " ".join(text.replace("…", "...").strip(" \"'“”‘’").split())
    n = len(words(text))
    if not 2 <= n <= 12 or re.search(r"\d|\$", text) or BANNED.search(plain(text)):
        return None
    if card is not None:
        english = {w for w in words(card.get("version") or card["name"]) if len(w) > 3}
        if english & set(words(text)):
            return None
    return text if text[-1] in ".!?" else text + "."


def joke_candidates(tl: Timeline, limit: int) -> list[int]:
    """Cartas que rendem piada: depois da abertura, sem reação de raridade; brilhante e personagem primeiro."""
    def score(i: int):
        c = tl.cards[i]
        nxt = tl.cards[i + 1]["t"] if i + 1 < len(tl.cards) else tl.summary
        return c["foil"], bool(c.get("version")), min(nxt - c["t"], 3.0)

    idx = [i for i, c in enumerate(tl.cards) if c["rarity"] not in tl.game.reactions and c["t"] > 4.0]
    return sorted(sorted(idx, key=score, reverse=True)[:limit])


def write_jokes(settings: Settings, tl: Timeline, indices: list[int], seed: int, progress) -> dict[int, str]:
    """Uma piada por carta: a aprovada, se houver; senão, a do modelo do Ollama (fora do ar = sem piada)."""
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
    schema = {"type": "object", "properties": {"fala": {"type": "string"}}, "required": ["fala"]}
    jokes: dict[int, str] = {}
    offline = not settings.narration_writer
    for n, i in enumerate(indices):
        progress(0.02 + 0.08 * n / len(indices), f"Escrevendo o roteiro ({n + 1}/{len(indices)})")
        c = tl.cards[i]
        if ready := curated(c, i == len(tl.cards) - 1):
            jokes[i] = ready
            continue
        if offline:
            continue
        tags = [tl.game.rarity_label(c["rarity"]).lower()] + (["brilhante"] if c["foil"] else [])
        if i == len(tl.cards) - 1 or tl.cards[i + 1]["pack"] != c["pack"]:
            tags.append("última carta")
        name = c.get("name_pt") if c.get("lang") == "pt" and c.get("name_pt") else c["name"]
        card = f"{name}{', ' + c['version'] if c.get('version') else ''} ({', '.join(tags)})"
        body = {
            "model": settings.narration_writer, "stream": False, "think": False, "format": schema,
            "options": {"temperature": 0.9, "seed": seed + i},
            "messages": [{"role": "system", "content": joke_system(tl.game)},
                         {"role": "user", "content": f"{JOKE_EXAMPLES}\nCarta: {card}\nResponda em JSON: {{\"fala\": \"...\"}}"}],
        }
        req = urllib.request.Request(f"{host}/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
        try:
            content = json.loads(urllib.request.urlopen(req, timeout=120).read())["message"]["content"]
            joke = clean_joke(str(json.loads(content).get("fala", "")), c)
        except OSError as e:
            print(f"  Ollama indisponível para o roteiro ({e}); só as piadas prontas", flush=True)
            offline = True
            continue
        except (ValueError, KeyError, AttributeError):
            joke = None
        print(f"  piada para {card}: {joke or '(descartada)'}", flush=True)
        if joke:
            jokes[i] = joke
    return jokes


def curated(card: dict, last: bool) -> str | None:
    text = CURATED.get((card["name"], card.get("version") or None)) or CURATED.get((card["name"], None))
    if text and last:
        text = text.replace("E essa se chama", "E a última se chama")
    return text


def plan(tl: Timeline, jokes: dict[int, str], rng: random.Random, max_jokes: int) -> list[dict]:
    """Distribui as falas no tempo: abertura e desfecho sempre; depois raras, esperança, piadas e presságios."""
    if tl.paid:
        pago = money_words(tl.paid, tl.paid_currency or "BRL").capitalize()
        intro = rng.choice(INTROS_PACKS if tl.packs > 1 else INTROS).format(pago=pago, n=spell(str(tl.packs)).capitalize())
    else:
        intro = rng.choice(INTROS_FREE)
    placed: list[tuple[float, float, str, str]] = []  # início, fim, texto, tipo

    def place(t: float, text: str, kind: str, max_delay: float) -> bool:
        dur, start = estimate(text), t
        while start <= t + max_delay:
            clash = next((p for p in placed if start < p[1] + GAP and p[0] < start + dur + GAP), None)
            if clash is None:
                if start >= tl.summary:
                    return False  # depois que o resumo aparece, só o desfecho
                placed.append((start, start + dur, text, kind))
                return True
            start = clash[1] + GAP
        return False

    place(0.2, intro, "abertura", 0.0)
    seen: set[str] = set()
    for c in tl.cards:  # a primeira carta de cada raridade alta ganha reação
        if c["rarity"] in tl.game.reactions and c["rarity"] not in seen and len(seen) < 3:
            seen.add(c["rarity"])
            place(c["t"] + 0.25, rng.choice(tl.game.reactions[c["rarity"]]), "reacao", 1.0)
    ranked = sorted(jokes, key=lambda i: (not tl.cards[i]["foil"], tl.cards[i]["t"]))  # a brilhante primeiro
    used = 0
    for i in ranked[:1] if ranked and tl.cards[ranked[0]]["foil"] else []:
        used += place(tl.cards[i]["t"] + 0.25, jokes[i], "piada", 1.0)
    if tl.cards:  # a falsa esperança perto do meio
        middle = sorted(range(len(tl.cards)), key=lambda i: abs(i - len(tl.cards) / 2))
        hope = rng.choice(HOPE)
        any(place(tl.cards[i]["t"] + 0.25, hope, "esperanca", 0.6) for i in middle if tl.cards[i]["t"] > 5)
    for i in ranked[used:]:
        if used < max_jokes and place(tl.cards[i]["t"] + 0.25, jokes[i], "piada", 1.0):
            used += 1
    if not jokes:  # sem piadas: dois presságios genéricos em cartas comuns livres, separados
        last = -math.inf
        for text in rng.sample(OMENS, 2):
            for c in tl.cards:
                if c["rarity"] == tl.game.common and c["t"] > max(5.0, last + 4.0) and place(c["t"] + 0.25, text, "presagio", 0.8):
                    last = c["t"]
                    break
    # o desfecho vem com o resumo na tela, depois que a última fala termina (como no "Eu avisei" do teste);
    # se isso passar muito do fim do vídeo, a última fala opcional sai
    ending = rng.choice(ENDINGS[tl.outcome])
    while True:
        start = max(tl.summary + 0.7, max((p[1] for p in placed), default=0.0) + GAP)
        last = max(placed, key=lambda p: p[1])
        if start + estimate(ending) <= tl.end + 1.0 or last[3] in ("abertura", "reacao"):
            break
        placed.remove(last)
    placed.append((start, start + estimate(ending), ending, "desfecho"))
    return [{"t": round(p[0], 2), "texto": p[2], "tipo": p[3]} for p in sorted(placed)]


# selados: não é abertura, é inventário (sem piadas de carta; os nomes dos sets em inglês a voz erra)
SEALED_INTROS = ["{pago} em boosters selados. Hoje ninguém abre nada.", "{pago}. {n} boosters. Hora de contar o estoque."]
SEALED_INTROS_FREE = ["{n} boosters selados. Hoje ninguém abre nada.", "Hoje não é abertura. É inventário."]
SEALED_LINES = ["E vai pra pilha.", "A pilha só cresce.", "Esse eu não abro... por enquanto.", "Resistindo à tentação.",
                "Calma, é só pra contar.", "Selado e bonito.", "Mais um pro estoque."]
SEALED_REPEAT = "Mais um do mesmo set? Tá virando coleção."
SEALED_ENDINGS = {
    "profit": ["Vale mais do que eu paguei. Agora ninguém abre!"],
    "loss": ["Vale menos do que eu paguei... melhor abrir logo."],
    "even": ["Empatou. A pilha não engana."],
    "unknown": ["E essa é a pilha. Agora é resistir à tentação."],
}


def speaks(line: dict) -> bool:
    return line.get("voz", True)


def short_money(value: float, currency: str | None) -> str:
    """45 → "R$ 45"; 9,5 USD → "US$ 9,50" (o texto na tela, não a voz)."""
    symbol = {"BRL": "R$", "USD": "US$", "EUR": "€"}.get(currency or "BRL", currency or "R$")
    number = f"{value:,.0f}" if abs(value - round(value)) < 0.005 else f"{value:,.2f}"
    return f"{symbol} " + number.replace(",", "_").replace(".", ",").replace("_", ".")


def screen_plan(tl: Timeline, rng: random.Random, sealed: bool = False) -> list[dict]:
    """Os textos na tela do roteiro automático: a aposta logo depois da capa, o grito das cartas de raridade alta (a mais
    alta em mangá), a falsa esperança no meio e o desfecho em cima do resumo. Dois textos nunca se encontram."""
    placed: list[dict] = []

    def put(t: float, text: str, style: str, color: str, pos: str | None = None, kind: str = "tela",
            max_delay: float = 1.0, force: bool = False) -> None:
        dur, start = captions.duration(text), t
        while start <= t + max_delay or force:
            clash = next((p for p in placed if start < p["_end"] + GAP and p["t"] < start + dur + GAP), None)
            if clash is None:
                placed.append({"t": round(start, 2), "texto": text, "tipo": kind, "voz": False, "_end": start + dur,
                               "tela": captions.clean({"estilo": style, "cor": color, "pos": pos})})
                return
            start = clash["_end"] + GAP

    first = max(0.3, tl.intro + 0.3)
    n = len(tl.cards) if sealed else tl.packs
    if tl.paid:
        put(first, f"{short_money(tl.paid, tl.paid_currency)} em jogo", "placa", "#FFD60A", kind="abertura", force=True)
    else:
        put(first, f"{n} boosters selados" if sealed else "Bora abrir!", "placa", "#FFD60A", kind="abertura", force=True)
    if not sealed:
        from .overlay import vivid

        seen: dict[str, dict] = {}
        for c in tl.cards:  # a primeira carta de cada raridade alta
            if c["rarity"] in tl.game.reactions and c["rarity"] not in seen and len(seen) < 3:
                seen[c["rarity"]] = c
        top = max(seen, key=tl.game.rarity_rank, default=None)
        for rarity, c in seen.items():
            label = tl.game.rarity_label(rarity) + (" foil" if c["foil"] else "")
            put(c["t"] + 0.4, f"{label}!", "manga" if rarity == top else "destaque", vivid(tl.game.rarity_color(rarity)),
                kind="reacao")
        middle = sorted(range(len(tl.cards)), key=lambda i: abs(i - len(tl.cards) / 2))
        hope = rng.choice(SCREEN_HOPE)
        for i in (i for i in middle if tl.cards[i]["t"] > 5):
            put(tl.cards[i]["t"] + 0.4, hope, "arco", "#FFFFFF", kind="esperanca", max_delay=0.6)
            if placed[-1]["tipo"] == "esperanca":
                break
    text, style, color = rng.choice(SCREEN_ENDINGS[tl.outcome])
    if sealed:
        text = {"profit": "Vale mais que o pago!", "loss": "Vale menos que o pago", "even": "Empatou!"}.get(tl.outcome, "Que pilha!")
    put(tl.summary + 0.5, text, style, color, "alto", kind="desfecho", force=True)
    return [{k: v for k, v in p.items() if k != "_end"} for p in sorted(placed, key=lambda p: p["t"])]


def merge(voice: list[dict], screen: list[dict], mode: str) -> list[dict]:
    """As falas do modo: só a voz, só o texto ou os dois, na ordem do vídeo."""
    lines = (voice if mode != "texto" else []) + (screen if mode != "voz" else [])
    return sorted(lines, key=lambda line: line["t"])


def write_sealed_script(tl: Timeline, seed: int, mode: str = "voz") -> dict:
    """Roteiro do registro de selados: a abertura na capa, um comentário a cada poucos boosters e o desfecho."""
    rng = random.Random(seed)
    n = spell(str(len(tl.cards))).capitalize()
    if tl.paid:
        intro = rng.choice(SEALED_INTROS).format(pago=money_words(tl.paid, tl.paid_currency or "BRL").capitalize(), n=n)
    else:
        intro = rng.choice(SEALED_INTROS_FREE).format(n=n)
    lines, busy = [{"t": 0.2, "texto": intro, "tipo": "abertura"}], 0.2 + estimate(intro)
    pool, seen, repeated = rng.sample(SEALED_LINES, len(SEALED_LINES)), {}, False
    for c in tl.cards:
        seen[c["set"]] = seen.get(c["set"], 0) + 1
        repeat = seen[c["set"]] == 3 and not repeated  # o terceiro do mesmo set, uma vez só no vídeo
        text = SEALED_REPEAT if repeat else pool[0] if pool else None
        start = c["t"] + 0.3
        if text and start >= busy + 2.5 and start + estimate(text) < tl.summary:  # espaçado: a pilha é o show
            lines.append({"t": round(start, 2), "texto": text, "tipo": "piada" if text == SEALED_REPEAT else "reacao"})
            busy = start + estimate(text)
            if text == SEALED_REPEAT:
                repeated = True
            else:
                pool.pop(0)
    ending = rng.choice(SEALED_ENDINGS[tl.outcome])
    lines.append({"t": round(max(tl.summary + 0.7, busy + GAP), 2), "texto": ending, "tipo": "desfecho"})
    lines = merge(lines, screen_plan(tl, random.Random(seed), sealed=True), mode)
    return {"source": "auto", "writer": None, "seed": seed, "fingerprint": fingerprint(tl), "intro": tl.intro, "lines": lines,
            "modo": mode}


def write_script(settings: Settings, tl: Timeline, seed: int, progress, mode: str = "voz") -> dict:
    rng = random.Random(seed)
    if mode == "texto":  # sem voz, sem piadas: só os textos curtos
        return {"source": "auto", "writer": None, "seed": seed, "fingerprint": fingerprint(tl), "intro": tl.intro,
                "lines": screen_plan(tl, rng), "modo": mode}
    max_jokes = max(2, len(tl.cards) // 3)
    ready = {i for i, c in enumerate(tl.cards) if curated(c, False) and c["rarity"] not in tl.game.reactions and c["t"] > 4.0}
    jokes = write_jokes(settings, tl, sorted(set(joke_candidates(tl, max_jokes + 2)) | ready), seed, progress)
    lines = plan(tl, jokes, rng, max_jokes)
    approved = {curated(tl.cards[i], i == len(tl.cards) - 1) for i in jokes}
    wrote = any(line["tipo"] == "piada" and line["texto"] not in approved for line in lines)  # o modelo entrou no roteiro?
    return {"source": "auto", "writer": settings.narration_writer if wrote else None, "seed": seed,
            "fingerprint": fingerprint(tl), "intro": tl.intro, "lines": merge(lines, screen_plan(tl, rng), mode), "modo": mode}


def script_path(folder: Path) -> Path:
    return folder / "narracao" / "roteiro.json"


def load_script(folder: Path) -> dict | None:
    path = script_path(folder)
    return json.loads(path.read_text()) if path.exists() else None


def save_script(folder: Path, script: dict) -> None:
    path = script_path(folder)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    tmp.write_text(json.dumps(script, ensure_ascii=False, indent=1))
    tmp.replace(path)


def clean_lines(lines: list[dict]) -> list[dict]:
    """Falas editadas na página: texto sem espaços sobrando, instante válido, na ordem do vídeo. Cada fala é dita, aparece
    na tela ou as duas coisas; a que aparece na tela tem no máximo `captions.MAX_CHARS` letras."""
    out = []
    for line in lines:
        text = " ".join(str(line.get("texto", "")).split())[:MAX_CHARS]
        try:
            t = float(line.get("t", 0))
        except (TypeError, ValueError):
            continue
        recording = line.get("gravacao") if RECORDING.fullmatch(str(line.get("gravacao") or "")) else None
        if not ((text or recording) and math.isfinite(t)):  # a gravação dispensa o texto
            continue
        voice, screen = bool(line.get("voz", True)), captions.clean(line.get("tela"))
        if screen and not text:
            raise ValueError("O texto na tela precisa de texto: escreva o que aparece.")
        if not (voice or screen):
            raise ValueError(f"A fala “{text[:30]}” precisa da voz ou do texto na tela.")
        if screen and len(text) > captions.MAX_CHARS:
            raise ValueError(f"O texto na tela tem no máximo {captions.MAX_CHARS} letras: encurte “{text[:30]}…”.")
        out.append({"t": round(max(0.0, t), 2), "texto": text, **({} if voice else {"voz": False}),
                    **({"tela": screen} if screen else {}), **({"gravacao": recording} if recording else {})})
    if not out:
        raise ValueError("O roteiro precisa de pelo menos uma fala.")
    if len(out) > MAX_LINES:
        raise ValueError(f"No máximo {MAX_LINES} falas.")
    return sorted(out, key=lambda line: line["t"])


def line_sig(line: dict) -> tuple:
    """O que a pessoa edita numa fala: o instante, o texto, a voz (e a gravação) e o estilo na tela."""
    return line["t"], line["texto"], speaks(line), captions.clean(line.get("tela")), line.get("gravacao")


def edit_script(folder: Path, lines: list[dict], voice: str | None = None) -> None:
    """Salva o roteiro editado na página. Só trocar a voz não faz dele um roteiro "editado": o automático
    continua sendo reescrito quando as cartas mudam."""
    old = load_script(folder) or {}
    new = clean_lines(lines)
    same = [line_sig(x) for x in new] == [line_sig(x) for x in old.get("lines", [])]
    if voice is not None and voice not in VOICE_NAMES:
        raise ValueError(f"A voz {voice!r} não existe no XTTS-v2.")
    script = {**old, "lines": new if not same else old.get("lines", new),
              "source": old.get("source", "auto") if same else "editado"}
    if voice:
        script["voz"] = voice
    save_script(folder, script)


def recordings_dir(folder: Path) -> Path:
    return folder / "narracao" / "gravacoes"


def save_recording(folder: Path, data: bytes) -> dict:
    """Guarda a voz gravada na página (webm, ogg, m4a...): mono, 48 kHz, sem o silêncio das pontas, até MAX_RECORDING
    segundos. Devolve {"gravacao": nome, "dur": segundos}."""
    import tempfile

    with tempfile.NamedTemporaryFile(suffix=".audio") as src:
        src.write(data)
        src.flush()
        r = subprocess.run([ffmpeg_exe(), "-v", "error", "-i", src.name, "-vn", "-ac", "1", "-ar", str(SR), "-t",
                            str(MAX_RECORDING), "-f", "f32le", "-"], capture_output=True)
    wav = np.frombuffer(r.stdout, np.float32)
    if r.returncode or len(wav) < SR // 10:
        raise ValueError("Não deu para ler a gravação. Grave de novo.")
    wav = trim(wav, SR)
    if float(np.abs(wav).max()) < 0.01:
        raise ValueError("A gravação ficou muda: confira se o microfone está liberado para o cardline.")
    pcm = (np.clip(wav, -1, 1) * 32767).astype("<i2").tobytes()
    name = hashlib.sha1(pcm).hexdigest()[:16] + ".wav"
    out = recordings_dir(folder) / name
    out.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes(pcm)
    return {"gravacao": name, "dur": round(len(wav) / SR, 2)}


def recorded(folder: Path, line: dict) -> tuple[Path, float] | None:
    """A gravação da fala e a duração, se ela tem uma e o arquivo existe."""
    name = line.get("gravacao")
    path = recordings_dir(folder) / name if name and RECORDING.fullmatch(name) else None
    if path is None or not path.exists():
        return None
    with wave.open(str(path), "rb") as f:
        return path, f.getnframes() / f.getframerate()


def discard_script(folder: Path) -> None:
    """Pede um roteiro novo: a próxima narração escreve outro, com outra semente (piadas e frases diferentes)."""
    old = load_script(folder) or {}
    save_script(folder, {"source": "auto", "seed": random.randrange(1, 1 << 30), "fingerprint": None,
                         "lines": [], "writer": old.get("writer"), **({"voz": old["voz"]} if old.get("voz") else {}),
                         **({"modo": old["modo"]} if old.get("modo") else {})})


# --- voz ----------------------------------------------------------------------------------------


def unavailable() -> str | None:
    """Por que não dá para narrar neste ambiente (None = dá)."""
    if any(importlib.util.find_spec(m) is None for m in REQUIRED):
        return "instale a voz com: uv sync --extra narracao"
    return None


def voice_dir() -> Path:
    """Onde o Coqui guarda os modelos (mesma regra do TTS.utils.generic_utils.get_user_data_dir)."""
    if home := os.environ.get("TTS_HOME") or os.environ.get("XDG_DATA_HOME"):
        base = Path(home).expanduser()
    elif sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home()))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path.home() / ".local" / "share"
    return base / "tts" / XTTS.replace("/", "--")


def load_xtts():
    """O XTTS-v2 (baixa ~1,9 GB na primeira vez, se a licença foi aceita)."""
    if not (voice_dir() / "model.pth").exists() and os.environ.get("COQUI_TOS_AGREED") != "1":
        raise RuntimeError(LICENSE_MSG)
    import torch
    from TTS.api import TTS

    torch.set_num_threads(max(1, (os.cpu_count() or 2) - 1))
    return TTS(XTTS, progress_bar=False).to("cpu")


class Voice:
    """XTTS-v2 para falar e Whisper para conferir; carregar leva ~20 s, então é uma vez por narração."""

    def __init__(self, speaker: str):
        import torch
        from faster_whisper import WhisperModel

        self.torch = torch
        self.tts = load_xtts()
        self.sr = self.tts.synthesizer.output_sample_rate
        self.speaker = speaker
        if self.speaker not in self.tts.speakers:
            raise RuntimeError(f"A voz {self.speaker!r} não existe no XTTS-v2 (veja as opções com: cardline voz).")
        self.whisper = WhisperModel("small", device="cpu", compute_type="int8")

    def say(self, text: str, seed: int) -> np.ndarray:
        self.torch.manual_seed(seed)
        wav = np.asarray(self.tts.tts(text=text, speaker=self.speaker, language="pt", split_sentences=False, speed=SPEED),
                         np.float32)
        return trim(wav, self.sr)

    def hear(self, wav: np.ndarray) -> str:
        segments, _ = self.whisper.transcribe(resample(wav, self.sr, 16000), language="pt")
        return " ".join(s.text for s in segments).strip()


SAMPLE_TEXT = "Quarenta reais. Um booster selado. E uma fé inabalável."
VOICE_NAMES = [  # as vozes que vêm com o XTTS-v2 (a mesma lista do speakers_xtts.pth)
    "Claribel Dervla", "Daisy Studious", "Gracie Wise", "Tammie Ema", "Alison Dietlinde", "Ana Florence",
    "Annmarie Nele", "Asya Anara", "Brenda Stern", "Gitta Nikolina", "Henriette Usha", "Sofia Hellen", "Tammy Grit",
    "Tanja Adelina", "Vjollca Johnnie", "Andrew Chipper", "Badr Odhiambo", "Dionisio Schuyler", "Royston Min",
    "Viktor Eka", "Abrahan Mack", "Adde Michal", "Baldur Sanjin", "Craig Gutsy", "Damien Black", "Gilberto Mathias",
    "Ilkin Urbano", "Kazuhiko Atallah", "Ludvig Milivoj", "Suad Qasim", "Torcull Diarmuid", "Viktor Menelaos",
    "Zacharie Aimilios", "Nova Hogarth", "Maja Ruoho", "Uta Obando", "Lidiya Szekeres", "Chandra MacFarland",
    "Szofi Granger", "Camilla Holmström", "Lilya Stainthorpe", "Zofija Kendrick", "Narelle Moon", "Barbora MacLean",
    "Alexandra Hisakawa", "Alma María", "Rosemary Okafor", "Ige Behringer", "Filip Traverse", "Damjan Chapman",
    "Wulf Carlevaro", "Aaron Dreschner", "Kumar Dahl", "Eugenio Mataracı", "Ferran Simen", "Xavier Hayasaka",
    "Luis Moray", "Marcos Rudaski",
]


def samples_dir(settings: Settings) -> Path:
    return settings.cache_dir / "vozes"


def voices(settings: Settings) -> list[dict]:
    """As vozes do XTTS-v2, com a amostra e o tom médio de cada uma quando `cardline voz --amostras` já rodou."""
    path = samples_dir(settings) / "vozes.json"
    measured = {v["name"]: v for v in json.loads(path.read_text())} if path.exists() else {}
    return [measured.get(name, {"name": name}) for name in VOICE_NAMES]


def make_samples(settings: Settings, progress=lambda done, total, name: None) -> list[dict]:
    """Grava a mesma frase em cada voz (para ouvir antes de escolher) e mede o tom médio (grave ou aguda)."""
    tts = load_xtts()
    out_dir = samples_dir(settings)
    out_dir.mkdir(parents=True, exist_ok=True)
    found = []
    names = list(tts.speakers)
    for n, name in enumerate(names):
        progress(n, len(names), name)
        slug = re.sub(r"[^a-z0-9]+", "-", plain(name)).strip("-")
        dest = out_dir / f"{slug}.m4a"
        import torch

        torch.manual_seed(7)
        wav = trim(np.asarray(tts.tts(text=tts_text(SAMPLE_TEXT), speaker=name, language="pt", split_sentences=False,
                                      speed=SPEED), np.float32), tts.synthesizer.output_sample_rate)
        sr = tts.synthesizer.output_sample_rate
        tmp = dest.with_suffix(".wav")
        write_wav(tmp, wav, sr)
        subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-i", str(tmp), "-c:a", "aac", "-b:a", "64k", str(dest)], check=True)
        tmp.unlink()
        found.append({"name": name, "file": dest.name, "f0": round(median_pitch(wav, sr)), "seconds": round(len(wav) / sr, 2)})
    (out_dir / "vozes.json").write_text(json.dumps(found, ensure_ascii=False, indent=1))
    return found


def median_pitch(wav: np.ndarray, sr: int) -> float:
    """Tom médio (Hz) pela autocorrelação de trechos com voz: até ~160 Hz soa grave/masculina."""
    frame, hop = int(0.04 * sr), int(0.01 * sr)
    lo, hi = int(sr / 400), int(sr / 70)
    pitches = []
    for i in range(0, len(wav) - frame, hop):
        x = wav[i:i + frame] - wav[i:i + frame].mean()
        if np.sqrt(np.mean(x ** 2)) < 0.02:
            continue
        ac = np.correlate(x, x, "full")[frame - 1:]
        lag = lo + int(np.argmax(ac[lo:hi]))
        if ac[lag] > 0.3 * ac[0]:
            pitches.append(sr / lag)
    return float(np.median(pitches)) if pitches else 0.0


def trim(wav: np.ndarray, sr: int, thresh: float = 0.012, pad: float = 0.06) -> np.ndarray:
    loud = np.flatnonzero(np.abs(wav) > thresh)
    if not len(loud):
        return wav
    return wav[max(0, loud[0] - int(pad * sr)):loud[-1] + int(pad * sr)]


def resample(wav: np.ndarray, sr: int, target: int) -> np.ndarray:
    if sr == target:
        return wav
    import torch
    import torchaudio.functional as AF

    return AF.resample(torch.from_numpy(np.ascontiguousarray(wav)), sr, target).numpy()


def write_wav(path: Path, wav: np.ndarray, sr: int) -> None:
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(sr)
        f.writeframes((np.clip(wav, -1, 1) * 32767).astype("<i2").tobytes())


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as f:
        return np.frombuffer(f.readframes(f.getnframes()), "<i2").astype(np.float32) / 32767, f.getframerate()


def line_key(speaker: str, text: str) -> str:
    return hashlib.sha1(f"{XTTS}|{speaker}|{SPEED}|{tts_text(text)}".encode()).hexdigest()[:16]


def voice_lines(settings: Settings, folder: Path, lines: list[dict], progress,
                speaker: str | None = None) -> list[tuple[Path, float] | None]:
    """Grava cada fala (ou reaproveita a do cache); devolve o arquivo e a duração da tomada escolhida.

    Piada ou presságio que a voz não conseguiu dizer direito em nenhuma tomada volta como None (sai do roteiro);
    as outras falas ficam com a melhor tomada.
    """
    cache = folder / "narracao" / "falas"
    cache.mkdir(parents=True, exist_ok=True)
    speaker = speaker or settings.narration_voice
    voice, out = None, []
    for n, line in enumerate(lines):
        key = line_key(speaker, line["texto"])
        meta = cache / f"{key}.json"
        best = json.loads(meta.read_text())["best"] if meta.exists() else None
        if best and (cache / best["file"]).exists():  # mesma fala, mesma voz: reaproveita
            out.append(None if dropped(line, best) else (cache / best["file"], best["dur"]))
            continue
        if voice is None:
            progress(0.1, "Carregando a voz")
            voice = Voice(speaker)
        slot = lines[n + 1]["t"] - line["t"] - GAP if n + 1 < len(lines) else math.inf
        takes = []
        for k in range(TAKES):
            progress(0.1 + 0.8 * n / len(lines), f"Narrando a fala {n + 1} de {len(lines)}" + (f" (tomada {k + 1})" if k else ""))
            wav = voice.say(tts_text(line["texto"]), seed=int(key[:8], 16) + k)
            heard = voice.hear(wav)
            take = {"file": f"{key}_{k + 1}.wav", "dur": round(len(wav) / voice.sr, 3),
                    "sim": round(similarity(line["texto"], heard), 3), "heard": heard}
            write_wav(cache / take["file"], wav, voice.sr)
            takes.append(take)
            print(f"  fala {n + 1}, tomada {k + 1}: {take['dur']:.2f}s, {take['sim']:.0%} reconhecido «{heard}»", flush=True)
            if take["sim"] >= GOOD and take["dur"] <= slot + 0.4:  # um pouco além: a próxima fala espera
                break
        # a mais fiel ao texto; no empate (5 pontos), a que cabe até a próxima fala e, depois, a mais curta
        best = max(takes, key=lambda t: (round(t["sim"] * 20), t["dur"] <= slot + 0.4, -t["dur"]))
        meta.write_text(json.dumps({"texto": line["texto"], "takes": takes, "best": best}, ensure_ascii=False, indent=1))
        out.append(None if dropped(line, best) else (cache / best["file"], best["dur"]))
    return out


def dropped(line: dict, best: dict) -> bool:
    return line.get("tipo") in ("piada", "presagio") and best["sim"] < 0.7


# --- mixagem ------------------------------------------------------------------------------------


def schedule(lines: list[dict], durations: list[float]) -> list[tuple[float, float]]:
    """Cada fala no seu instante; se a anterior ainda não acabou, ela espera."""
    out, end = [], -math.inf
    for line, dur in zip(lines, durations):
        start = max(line["t"], end + GAP)
        end = start + dur
        out.append((start, end))
    return out


def ducking(n: int, segments: list[tuple[float, float]], sr: int = SR) -> np.ndarray:
    """Ganho do som original: abaixa um pouco antes de cada fala e volta um pouco depois, com rampa."""
    gain = np.ones(n, np.float32)
    for start, end in segments:
        gain[max(0, int((start - ATTACK) * sr)):max(0, min(n, int((end + RELEASE) * sr)))] = 10 ** (DUCK_DB / 20)
    k = max(1, int(RAMP * sr))
    c = np.cumsum(np.pad(gain, (k // 2, k - k // 2), mode="edge"), dtype=np.float64)
    return ((c[k:] - c[:-k]) / k).astype(np.float32)


def mix(overlay: Path, out: Path, clips: list[tuple[Path, float]], segments: list[tuple[float, float]], end: float,
        source: Path | None = None, meta: dict | None = None, screen: list[tuple[float, float, str, dict]] | None = None,
        progress=lambda p, msg: None, music: Path | None = None, music_volume: int = 50) -> float:
    """Narração + som do vídeo (o original abaixa durante a fala) + os textos na tela (`screen`: início, duração, texto e
    estilo) + a música de fundo (`music`, que abaixa durante a fala, no volume `music_volume`, em %); devolve quantos
    segundos o último quadro ganhou.

    Vídeo com overlay que tem os "ka-chings" anotados (`meta["sounds"]`): o som é remontado a partir do vídeo
    original, para abaixar só ele e deixar o "ka-ching" inteiro. Vídeos antigos: abaixa o som deles todo.
    """
    base, music_bed, extra = tracks(overlay, clips, segments, end, source, meta, screen, music)
    total = base if music_bed is None else base + music_bed * (music_volume / 50)
    # fora do volume padrão, o volume final é o da mistura no padrão: senão, numa música sem voz nem som original, o
    # loudnorm desfaria a mudança
    level = loudness_filter(base + music_bed, out) if music_bed is not None and music_volume != 50 else LOUDNORM
    track = out.with_suffix(".wav")
    from . import audio

    audio.write_wav(track, total)
    sound = ["-af", level, "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), "-movflags", "+faststart"]
    tmp = out.with_name(out.stem + ".part.mp4")
    try:
        if screen:
            burn(overlay, track, tmp, extra, screen, sound, progress)
        else:
            video = (["-filter_complex", f"[0:v]tpad=stop_mode=clone:stop_duration={extra:.2f}[v]", "-map", "[v]",
                      "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p"] if extra
                     else ["-map", "0:v", "-c:v", "copy"])  # sem extensão, a imagem nem é recodificada
            subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-i", str(overlay), "-i", str(track), *video, "-map", "1:a",
                            *sound, str(tmp)], check=True, capture_output=True)
        tmp.replace(out)
    finally:
        track.unlink(missing_ok=True)
        tmp.unlink(missing_ok=True)
    return extra


LOUDNORM = "loudnorm=I=-16:TP=-1.5:LRA=11"


def loudness_filter(reference: np.ndarray, where: Path) -> str:
    """O filtro do volume final que dá à mistura o ganho que a `reference` (a mesma mistura, com a música no volume
    padrão) precisaria: mede a referência e aplica o loudnorm linear, com um limitador para os picos."""
    from . import audio

    ref = where.with_name(where.stem + ".ref.wav")
    try:
        audio.write_wav(ref, reference)
        err = subprocess.run([ffmpeg_exe(), "-hide_banner", "-nostats", "-i", str(ref), "-af", LOUDNORM + ":print_format=json",
                              "-f", "null", "-"], capture_output=True, text=True).stderr
    finally:
        ref.unlink(missing_ok=True)
    try:
        m = json.loads(err[err.rindex("{"):err.rindex("}") + 1])
        lra = max(11.0, min(50.0, float(m["input_lra"]) + 1))
        if not math.isfinite(float(m["input_i"])):
            return LOUDNORM
    except (ValueError, KeyError):  # silêncio ou saída inesperada: o volume normal
        return LOUDNORM
    return (f"loudnorm=I=-16:TP=-1.5:LRA={lra:g}:measured_I={m['input_i']}:measured_TP={m['input_tp']}"
            f":measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,"
            "alimiter=limit=0.89:level=false")


def tracks(overlay: Path, clips: list[tuple[Path, float]], segments: list[tuple[float, float]], end: float,
           source: Path | None = None, meta: dict | None = None, screen: list[tuple[float, float, str, dict]] | None = None,
           music: Path | None = None) -> tuple[np.ndarray, np.ndarray | None, float]:
    """O som do vídeo editado em duas partes: o do vídeo com a narração (n, 2) e a música no volume padrão (ou None), e
    quantos segundos o último quadro ganha."""
    from . import audio

    length = max(end, probe(overlay).duration)
    tails = [segments[-1][1] + TAIL] if segments else []
    tails += [t + dur + 0.3 for t, dur, _, _ in screen or []]  # o último texto termina de sair antes do fim
    extra = max(0.0, max(tails, default=0.0) - length)
    n = int(round((length + extra) * SR))
    gain = ducking(n, segments)
    if meta is not None and "sounds" in meta:  # efeitos abaixam só um pouco: ficam de fundo, nunca por cima da voz
        fx_gain = 1 - (1 - gain) * (1 - 10 ** (EFFECTS_DUCK_DB / 20)) / (1 - 10 ** (DUCK_DB / 20))
        orig = audio.soundtrack(source if source and source.exists() else None, meta.get("intro", 0.0), n / SR, meta,
                                original_gain=gain, effects_gain=fx_gain)
    else:
        raw = audio.decode(overlay)[:n]
        orig = np.zeros((n, 2), np.float32)
        orig[:len(raw)] = raw
        orig *= gain[:, None]
    voice = np.zeros(n, np.float32)
    for (path, _), (start, _) in zip(clips, segments):
        wav, sr = read_wav(path)
        wav = resample(wav, sr, SR)
        wav *= 0.1 / max(1e-6, float(np.sqrt(np.mean(wav ** 2))))  # ~ -20 dBFS: todas as falas no mesmo volume
        a = int(start * SR)
        voice[a:a + len(wav)] += wav[: max(0, len(voice) - a)]
    music_bed = None
    if music is not None:
        from .music import bed

        music_bed = bed(music, n, gain)
    return orig + voice[:, None], music_bed, extra


def preview_sound(settings: Settings, run, folder: Path, volume: int, t: float, seconds: float = 10.0) -> bytes:
    """`seconds` do som do vídeo editado a partir de `t`, com a música no volume `volume` (%), em AAC: ouvir antes de
    refazer o vídeo. As falas entram como estão gravadas (a gravação de quem abre, ou a tomada da voz que já existe);
    a fala que ainda não foi narrada fica de fora."""
    from . import audio
    from . import music as music_mod
    from .overlay import timing

    options = json.loads(run["options"] or "{}")
    user_id = run["user_id"] if "user_id" in run.keys() else None
    track = music_mod.path(settings, user_id, options.get("music"))
    if track is None:
        raise ValueError("Escolha uma música de fundo para ouvir.")
    overlay = folder / "overlay.mp4"
    if not overlay.exists():
        raise FileNotFoundError("O vídeo com overlay ainda não existe: espere a pipeline chegar até ele.")
    tl = timeline(settings, run, folder)
    script = load_script(folder) if options.get("narration") else None
    speaker = (script or {}).get("voz") or settings.narration_voice
    voiced, clips = [], []
    for line in (script or {}).get("lines", []):
        if not speaks(line):
            continue
        clip = recorded(folder, line)
        if clip is None and line["texto"]:  # a tomada que já existe; narrar de novo aqui seria lento demais
            meta = folder / "narracao" / "falas" / f"{line_key(speaker, line['texto'])}.json"
            best = json.loads(meta.read_text())["best"] if meta.exists() else None
            if best and (meta.parent / best["file"]).exists() and not dropped(line, best):
                clip = (meta.parent / best["file"], best["dur"])
        if clip:
            voiced.append(line)
            clips.append(clip)
    segments = schedule(voiced, [dur for _, dur in clips])
    scan_video = load_scan(folder).get("video")
    meta = timing(overlay)
    source = settings.root / scan_video if scan_video and not meta.get("mute") else None
    screen = [(line["t"], captions.on_screen(line["texto"], line["tela"]), line["texto"], None)
              for line in (script or {}).get("lines", []) if line.get("tela")]
    base, music_bed, _ = tracks(overlay, clips, segments, tl.end, source, meta, screen, track)
    out = folder / "narracao" / "previa-musica.m4a"
    out.parent.mkdir(parents=True, exist_ok=True)
    level = loudness_filter(base + music_bed, out)
    a = max(0, min(int(t * SR), len(base) - int(seconds * SR)))
    piece = (base + music_bed * (music_volume_of(volume) / 50))[a:a + int(seconds * SR)]
    fade = min(len(piece), int(0.3 * SR))
    piece[len(piece) - fade:] *= np.linspace(1, 0, fade, dtype=np.float32)[:, None]
    wav = out.with_suffix(".wav")
    try:
        audio.write_wav(wav, piece)
        subprocess.run([ffmpeg_exe(), "-v", "error", "-y", "-i", str(wav), "-af", level, "-c:a", "aac", "-b:a", "160k",
                        "-ar", str(SR), "-movflags", "+faststart", str(out)], check=True, capture_output=True)
        return out.read_bytes()
    finally:
        wav.unlink(missing_ok=True)
        out.unlink(missing_ok=True)



def burn(overlay: Path, track: Path, out: Path, extra: float, screen: list[tuple[float, float, str, dict]],
         sound: list[str], progress) -> None:
    """Refaz a imagem com os textos na tela: cada quadro do vídeo com overlay passa por aqui (só os que têm texto são
    redesenhados) e o último se repete por `extra` segundos, com o som já mixado."""
    info = probe(overlay)
    w, h, fps = info.width, info.height, info.fps
    size = w * h * 3
    total = max(1, round((info.duration + extra) * fps))
    dec = subprocess.Popen([ffmpeg_exe(), "-v", "error", "-i", str(overlay), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                           stdout=subprocess.PIPE)
    enc = subprocess.Popen([ffmpeg_exe(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
                            "-r", f"{fps:g}", "-i", "-", "-i", str(track), "-map", "0:v", "-map", "1:a", "-c:v", "libx264",
                            "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p", *sound, "-shortest", str(out)],
                           stdin=subprocess.PIPE, stderr=subprocess.PIPE)

    def dress(frame: np.ndarray, t: float) -> bytes:
        shown = [s for s in screen if s[0] <= t < s[0] + s[1]]
        if not shown:
            return frame.tobytes()
        frame = frame.copy()
        for start, dur, text, style in shown:
            captions.draw(frame, text, style, t - start, dur)
        return frame.tobytes()

    try:
        n, last = 0, None
        try:
            while len(buf := dec.stdout.read(size)) == size:
                last = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
                enc.stdin.write(dress(last, n / fps))
                n += 1
                if n % 30 == 0:
                    progress(0.93 + 0.06 * min(1.0, n / total), "Pondo os textos na tela")
            for k in range(round(extra * fps) if last is not None else 0):
                enc.stdin.write(dress(last, (n + k) / fps))
            enc.stdin.close()
        except BrokenPipeError:  # o codificador parou: o erro dele diz por quê
            pass
        err = enc.stderr.read().decode(errors="replace")
        if enc.wait() or dec.wait() or last is None:
            raise RuntimeError(f"O ffmpeg não conseguiu pôr os textos no vídeo: {err.strip()[-300:] or 'sem quadros'}")
    finally:
        for proc in (dec, enc):
            if proc.poll() is None:
                proc.kill()
                proc.wait()


def scene(tl: Timeline, folder: Path) -> captions.Layout | None:
    """O que ocupa cada trecho do vídeo com overlay (a carta, a etiqueta, o painel), para os textos "fora da carta"."""
    video = folder / "overlay.mp4"
    if not video.exists():
        return None
    path = folder / "track.json"
    track = json.loads(path.read_text()) if path.exists() else []
    info = probe(video)
    from .overlay import out_of, split_quad, timing, turn_quad

    if segments := timing(video).get("segments"):  # o rastro anda com os trechos tirados e acelerados
        track = [{**e, "t": out_of(segments, e["t"])} for e in track]
    if turn := timing(video).get("turn"):  # e gira com o vídeo
        track = [{**e, "matches": [{**m, "quad": turn_quad(m.get("quad"), turn)} for m in e.get("matches", [])]} for e in track]
    if split := timing(video).get("split"):  # e vai para a metade do vídeo principal, com a tela dividida
        track = [{**e, "matches": [{**m, "quad": split_quad(m.get("quad"), split)} for m in e.get("matches", [])]} for e in track]
    return captions.Layout(tl.cards, track, tl.intro, tl.summary, (info.width, info.height), timing(video).get("layout"))


def placed(screen: list[tuple[float, float, str, dict]], layout: captions.Layout | None,
           size: tuple[int, int]) -> list[tuple[float, float, str, dict]]:
    return [(t, dur, text, captions.resolve(style, text, t, dur, layout, size)) for t, dur, text, style in screen]


def follow_intro(folder: Path, script: dict, intro: float) -> dict:
    """A capa mudou depois que o roteiro foi editado: as falas andam junto, para cada uma continuar na mesma carta."""
    if script["source"] != "editado" or script.get("intro", 0.0) == intro:
        return script
    delta = intro - script.get("intro", 0.0)
    script = {**script, "intro": intro,
              "lines": [{**line, "t": round(max(0.0, line["t"] + delta), 2)} for line in script["lines"]]}
    save_script(folder, script)
    return script


def narrate(settings: Settings, run, folder: Path, progress) -> str:
    """Passo "narrar": roteiro (escreve se precisar), voz de cada fala, os textos na tela e o vídeo editado (narrado.mp4)."""
    from . import music as music_mod

    options = json.loads(run["options"] or "{}")
    mode, talking = options.get("narration_mode") or "voz", bool(options.get("narration"))
    user_id = run["user_id"] if "user_id" in run.keys() else None
    track = music_mod.path(settings, user_id, options.get("music"))
    tl = timeline(settings, run, folder)
    script = load_script(folder) if talking else {"source": None, "lines": []}  # sem roteiro: só a música
    if script and talking:
        script = follow_intro(folder, script, tl.intro)
    if talking and (script is None or script["source"] == "auto" and (script.get("fingerprint") != fingerprint(tl)
                                                                     or script.get("modo", "voz") != mode)):
        if mode != "texto" and (reason := unavailable()):  # antes de escrever as piadas para uma voz que não existe
            raise RuntimeError(f"Narração indisponível: {reason}")
        progress(0.01, "Escrevendo o roteiro")
        seed = script["seed"] if script else run["id"]
        script = (write_sealed_script(tl, seed, mode) if run["kind"] == "lacrados"
                  else write_script(settings, tl, seed, progress, mode))
        save_script(folder, script)
    voiced = [line for line in script["lines"] if speaks(line)]
    own = {id(line): recorded(folder, line) for line in voiced}  # a voz de quem abriu, no lugar do narrador
    narrated = [line for line in voiced if not own[id(line)] and line["texto"]]
    if narrated and (reason := unavailable()):
        raise RuntimeError(f"Narração indisponível: {reason}. Ou grave a sua voz nessas falas, ou deixe só o texto na tela.")
    spoken = iter(voice_lines(settings, folder, narrated, progress, script.get("voz")) if narrated else [])
    voiced = [line for line in voiced if own[id(line)] or line["texto"]]  # gravação que sumiu e sem texto: nada a dizer
    clips = [own[id(line)] or next(spoken) for line in voiced]
    if None in clips:  # a voz não acertou alguma piada: ela sai do roteiro (a página mostra o que ficou)
        failed = [id(line) for line, clip in zip(voiced, clips) if clip is None]
        script["lines"] = [line for line in script["lines"] if id(line) not in failed or line.get("tela")]
        for line in script["lines"]:
            if id(line) in failed:  # a que também aparece na tela fica, só sem a voz
                line["voz"] = False
        save_script(folder, script)
        voiced = [line for line, clip in zip(voiced, clips) if clip]
    clips = [clip for clip in clips if clip]
    lines = script["lines"]
    segments = schedule(voiced, [dur for _, dur in clips])
    screen = [(line["t"], captions.on_screen(line["texto"], line["tela"]), line["texto"], captions.clean(line["tela"]))
              for line in lines if line.get("tela")]
    if screen:  # "fora da carta" vira um lugar no quadro, pelo que está na tela em cada trecho
        info = probe(folder / "overlay.mp4")
        screen = placed(screen, scene(tl, folder), (info.width, info.height))
    progress(0.92, "Mixando a narração com o vídeo" if voiced else "Pondo os textos na tela")
    from .overlay import timing

    scan_video = load_scan(folder).get("video")
    meta = timing(folder / "overlay.mp4")
    source = settings.root / scan_video if scan_video and not meta.get("mute") else None  # sem o som original
    extra = mix(folder / "overlay.mp4", folder / "narrado.mp4", clips, segments, tl.end, source, meta, screen, progress, track,
                music_volume_of(options.get("music_volume")))
    who = ("sem roteiro" if not talking else "roteiro editado" if script["source"] == "editado"
           else f"roteiro com piadas do {script['writer']}" if script.get("writer") else "roteiro automático")
    if track is not None:
        who += f" · música: {music_mod.name(settings, user_id, options['music'])}"
        if music_volume_of(options.get("music_volume")) != music_mod.VOLUME:
            who += f" ({music_volume_of(options.get('music_volume'))}%)"
    elif options.get("music"):  # apagada das músicas da conta: o vídeo sai sem ela
        who += " · sem música (a escolhida foi apagada)"
    late = max((start - line["t"] for line, (start, _) in zip(voiced, segments)), default=0.0)
    parts = ([f"{len(voiced)} {'fala' if len(voiced) == 1 else 'falas'}"] if voiced else []) + (
        [f"{len(screen)} {'texto' if len(screen) == 1 else 'textos'} na tela"] if screen else [])
    msg = f"{' e '.join(parts) or 'sem falas'} · {who}"
    if late > 1.5:
        msg += f" · uma fala atrasou {late:.1f}s (a anterior é longa)"
    return msg + (f" · último quadro +{extra:.1f}s" if extra else "")
