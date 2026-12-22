"""Configuração do projeto: caminhos e preferências lidas de `cardline.toml`."""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field, fields, replace
from pathlib import Path


@dataclass
class Settings:
    root: Path
    currency: str = "USD"  # USD (preço TCGplayer) ou BRL (convertido pela cotação do dia)
    pack_size: int = 12  # cartas por booster de Lorcana (Magic: 14, Pokémon: 10); agrupa os totais e a detecção de foil
    analysis_fps: float = 10.0  # frames por segundo analisados no scan
    output_short_side: int = 1080  # lado menor do vídeo com overlay (1080 = 1080x1920 em retrato)
    outro_seconds: float = 4.0  # duração do resumo no fim do vídeo (frame congelado)
    intro_seconds: float = 3.0  # capa no começo do vídeo: booster e valor pago sobre o primeiro frame (0 = sem capa)
    logo_corner: str = "top-right"  # canto do logo no vídeo: top-right, top-left, bottom-right ou bottom-left
    logo_opacity: float = 0.6  # 0 a 1: o logo fica semitransparente
    card_sound_volume: float = 0.25  # "ka-ching" a cada carta, relativo à voz do narrador (0,25 ≈ 12 dB abaixo; 0 = sem)
    celebration_volume: float = 0.3  # aplausos quando a soma alcança o valor pago, relativo à voz (0 = sem)
    matcher_engine: str = "flann"  # busca das cartas na detecção dos sets: "flann" (lotes) ou "hnsw" (índice único, `cardline hnsw`)
    shared_index_budget: int = 4_000_000  # descritores do índice único do scan (~2,3 KB cada: 4 milhões ≈ 9 GB); o antigo era 1,2 milhão por processo
    shared_scan_index: bool = False  # o scan do vídeo tem UM índice (no processo principal) e os processos só fazem o SIFT
    track_cards: bool = False  # cadastro em vídeo: cada carta física é um rastro pela posição dela na mesa (duas cópias iguais lado a lado, a câmera passeando)
    pile_more_sets: bool = False  # no modo pilha, os quadros ainda sem carta também são conferidos nos outros sets indexados (acha carta de um set que a detecção não viu)
    pile_more_sets_hnsw: bool = False  # nos outros sets, cada quadro só nos sets que o índice HNSW aponta para ele (e nos do nome mais votado), não em todos
    pile_mode: bool = False  # cadastro em vídeo de uma pilha de cartas viradas no mesmo lugar: segmenta por troca de carta e reconfere os quadros sem carta com o índice completo
    footer_ocr: bool = False  # Magic: o rodapé de cada carta lido por OCR confere a impressão exata (set e número) e marca a foil pela estrela (`uv sync --extra ocr`)
    title_version: bool = False  # Lorcana: a versão de cada carta conferida pelo título lido no recorte (o nome e a versão), quando a imagem casou outra versão do mesmo nome
    hd_crops: bool = False  # o recorte de cada carta refeito no quadro do vídeo na resolução original (`scan._hd_crops`)
    scan_checkpoints: bool = True  # o estado do reconhecimento guardado nos pontos de recomeço (`scan.RECIPE`, `resume`): reprocessar dali não lê o vídeo de novo
    pile_holes: bool = False  # no modo pilha, o trecho sem carta firme entre duas cartas é olhado de perto: o título lido e a carta candidata conferida no índice completo; o que não firmar vira carta não identificada, com sugestões
    pile_motion: bool = False  # no modo pilha, a carta igual que fica à vista quando a de cima sai num puxão (borrada, sem leitura) é outra cópia: o movimento do lugar da pilha
    pile_trace: bool = False  # no modo pilha, a carta igual que fica à vista quando a de cima sai (duas Mountain em sequência) é outra cópia: o rastro da carta, na taxa cheia do vídeo
    hnsw_ef: int = 64  # precisão da busca HNSW: maior acha mais (e demora mais); 64 = ~0,4 s por frame em Magic
    parallel_photo_sets: bool = False  # a busca dos sets de uma foto roda em vários processos (o mesmo resultado, ~8x mais rápido)
    detect_keyframes: bool = False  # a detecção do set de um booster usa só os quadros-chave do vídeo (bem mais rápido de ler)
    workers: int = max(1, min(8, (os.cpu_count() or 2) - 1))
    verify_model: str = ""  # modelo de visão do Ollama para conferir cada carta (ex.: "qwen3.5:4b"); vazio = desligado
    narration_voice: str = "Damien Black"  # voz do XTTS-v2 na narração (lista: cardline voz)
    narration_writer: str = "gemma3:4b"  # modelo do Ollama que escreve as piadas do roteiro; vazio = roteiro padrão
    public_url: str = ""  # endereço público do cardline (o Instagram baixa o vídeo dele); vazio = o do túnel ngrok
    # o bichinho no domínio próprio (o aidlepets, no mesmo PC e no mesmo banco): o endereço público dele e, no processo do
    # cardline, se o bichinho já mudou para lá. Com `pets_on_aidlepets`, o cardline tira o bichinho da página e deixa os laços
    # dele para o aidlepets; o túnel do Cloudflare leva as rotas do bichinho que chegam pelo cardline.com.br para lá
    aidlepets_url: str = ""
    pets_on_aidlepets: bool = False
    youtube_tags: list[str] = field(default_factory=lambda: [  # tags dos vídeos no YouTube (o nome do set entra junto)
        "lorcana", "disney lorcana", "booster", "abertura de booster", "tcg", "br", "brasil"])
    admin_email: str = ""  # dono dos dados de antes das contas e quem cuida dos sets; vazio = o primeiro a entrar
    # quem pode criar conta: "*" = qualquer conta do Google (entra no plano grátis); uma lista fecha a entrada
    allowed_emails: list[str] = field(default_factory=lambda: ["*"])
    account: int | None = None  # interno: o usuário das credenciais de YouTube/Instagram (não vem do toml)
    site: str = "cardline"  # interno: qual dos dois sites este processo atende (`cardline serve --site`; não vem do toml)

    @property
    def data_dir(self) -> Path:
        return self.root / "data"

    @property
    def cache_dir(self) -> Path:
        return self.data_dir / "cache"

    @property
    def images_dir(self) -> Path:
        return self.cache_dir / "images"

    @property
    def index_dir(self) -> Path:
        return self.cache_dir / "index"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "cardline.db"

    @property
    def runs_dir(self) -> Path:
        return self.root / "runs"

    @property
    def site_dir(self) -> Path:
        return self.root / "site"


def load_settings(root: Path | None = None) -> Settings:
    """`cardline.toml` (no git) e, por cima, `data/config.toml`: o que é só desta instalação (e-mails das contas)."""
    root = Path(root or os.environ.get("CARDLINE_HOME") or Path.cwd()).resolve()
    cfg: dict = {}
    known = {f.name for f in fields(Settings)} - {"root", "account", "site"}
    for path in (root / "cardline.toml", root / "data" / "config.toml"):
        if path.exists():
            part = tomllib.loads(path.read_text())
            unknown = set(part) - known
            if unknown:
                raise SystemExit(f"{path.name}: chaves desconhecidas: {', '.join(sorted(unknown))}")
            cfg.update(part)
    settings = Settings(root=root, **cfg)
    settings.currency = settings.currency.upper()
    if settings.currency not in ("USD", "BRL"):
        raise SystemExit("cardline.toml: currency deve ser USD ou BRL")
    return settings


SITES = ("cardline", "aidlepets")


def for_site(settings: Settings, site: str) -> Settings:
    """O processo do aidlepets (`cardline serve --site aidlepets`): o mesmo banco e as mesmas pastas do cardline, então a
    conta é uma só nos dois, com o endereço público dele (o login do Google volta para lá) e sem repassar o bichinho para
    si mesmo."""
    if site not in SITES:
        raise SystemExit(f"site desconhecido: {site} (use {' ou '.join(SITES)})")
    if site == "cardline":
        return settings
    return replace(settings, site=site, public_url=settings.aidlepets_url, pets_on_aidlepets=False)
