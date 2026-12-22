"""Banco SQLite: catálogo de cartas, histórico de preços, pipelines (runs) e coleção."""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime
from pathlib import Path

SCHEMA_VERSION = 97

SCHEMA = """
CREATE TABLE IF NOT EXISTS sets (
    code         TEXT PRIMARY KEY,  -- Lorcana: o do Lorcast ("1"); os outros com prefixo ("mtg-fra", "pkm-sv01")
    id           TEXT NOT NULL,     -- id na fonte (Lorcast, Scryfall, TCGdex)
    name         TEXT NOT NULL,
    released_at  TEXT,
    icon         TEXT,     -- imagem do set (relativa à raiz do projeto)
    icon_source  TEXT,     -- tcgplayer (foto do booster) | manual (enviada na página)
    tcg_group_id INTEGER,  -- grupo do set no TCGplayer
    game         TEXT NOT NULL DEFAULT 'lorcana',  -- lorcana | magic | pokemon
    booster      INTEGER,  -- sai em booster (os outros: promos, kits, decks...)
    name_pt      TEXT,     -- o nome do set em português, quando ele saiu em português
    abbr         TEXT,     -- a sigla do set no TCGplayer
    symbol       TEXT,     -- endereço do símbolo do set na fonte
    card_count   INTEGER,
    printed_size INTEGER   -- o tamanho impresso no rodapé ("235/261"), quando o set imprime (Magic, pelo Scryfall)
);

CREATE TABLE IF NOT EXISTS cards (
    id                TEXT PRIMARY KEY,
    game              TEXT NOT NULL DEFAULT 'lorcana',
    set_code          TEXT NOT NULL,
    number            TEXT NOT NULL,
    sort_number       INTEGER,
    name              TEXT NOT NULL,
    name_pt           TEXT,  -- o nome impresso na carta em português
    version           TEXT,
    rarity            TEXT,
    ink               TEXT,  -- a "cor" do jogo: tinta (Lorcana), cores (Magic, "W/U"), tipos (Pokémon)
    type              TEXT,
    cost              INTEGER,
    image_small       TEXT,
    image_normal      TEXT,
    image_large       TEXT,
    image_pt          TEXT,  -- a imagem da impressão em português (o reconhecimento compara com as duas)
    tcgplayer_url     TEXT,
    usd               REAL,
    usd_foil          REAL,
    prices_updated_at TEXT,
    raw               TEXT,
    finish            TEXT   -- os acabamentos que a impressão tem (`finish_of`): both, foil, normal ou holo
);
CREATE INDEX IF NOT EXISTS cards_set_number ON cards(set_code, number);

CREATE TABLE IF NOT EXISTS price_history (
    card_id  TEXT NOT NULL,
    day      TEXT NOT NULL,
    usd      REAL,
    usd_foil REAL,
    PRIMARY KEY (card_id, day)
);

-- uma execução de pipeline para um vídeo
CREATE TABLE IF NOT EXISTS runs (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    kind          TEXT NOT NULL DEFAULT 'abertura',  -- abertura (booster, com vídeo e overlay) | cadastro (só coleção)
    video         TEXT NOT NULL,              -- relativo à raiz do projeto
    video_name    TEXT NOT NULL,              -- nome original do arquivo
    video_sha1    TEXT NOT NULL UNIQUE,       -- impede registrar o mesmo vídeo duas vezes
    dir           TEXT NOT NULL,              -- runs/<id>: scan.json, crops/, overlay.mp4, pipeline.log
    status        TEXT NOT NULL,              -- queued | running | done | failed | interrupted | stale
    step          TEXT,                       -- passo em execução (ou o que falhou)
    progress      REAL,                       -- 0..1 do passo em execução
    message       TEXT,
    error         TEXT,
    resume_from   TEXT,                       -- passo de onde a próxima execução começa
    pid           INTEGER,
    paid          REAL,                       -- valor de compra informado
    paid_currency TEXT,
    paid_usd      REAL,                       -- convertido pela cotação do dia da abertura
    set_hint      TEXT,
    options       TEXT NOT NULL DEFAULT '{}', -- {"overlay": bool, "verify": bool, "currency": "USD"|"BRL", "narration": bool}
    recorded_at   TEXT,
    created_at    TEXT NOT NULL,
    started_at    TEXT,
    finished_at   TEXT,
    user_id       INTEGER,                    -- dono (contas)
    game          TEXT NOT NULL DEFAULT 'lorcana',
    released_at   TEXT,                       -- quando entrou na fila (conta no limite do dia); vazio = aguardando o limite
    queue_pos     REAL                        -- a vez na fila: entra no fim, e o administrador muda no Admin → Fila
);

CREATE TABLE IF NOT EXISTS run_steps (
    run_id      INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    name        TEXT NOT NULL,
    status      TEXT NOT NULL,                -- pending | running | done | skipped | failed | stale
    message     TEXT,
    started_at  TEXT,
    finished_at TEXT,
    parts       TEXT,                         -- as etapas de dentro do passo (JSON: chave, nome, estado, fração, tempos)
    PRIMARY KEY (run_id, name)
);

CREATE TABLE IF NOT EXISTS collection (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    card_id    TEXT NOT NULL REFERENCES cards(id),
    foil       INTEGER NOT NULL DEFAULT 0,
    run_id     INTEGER REFERENCES runs(id) ON DELETE CASCADE,  -- NULL = adicionada à mão
    pack       INTEGER,
    slot       INTEGER,
    video_time REAL,
    video_end REAL,      -- o fim do trecho em que a carta aparece no vídeo (o último quadro em que foi vista)
    price_usd  REAL,                          -- preço no momento da abertura
    added_at   TEXT NOT NULL,
    user_id    INTEGER,                       -- dono (o da pipeline; à mão, quem adicionou)
    lang       TEXT,                          -- idioma da cópia (pt); vazio = inglês
    scan_uid   TEXT,                          -- a carta no scan.json da pipeline (reprocessar atualiza a cópia no lugar)
    edited_at  TEXT,                          -- acabamento ou idioma corrigido na coleção: reprocessar não desfaz
    trade_id   INTEGER,                       -- recebida nesta negociação
    tradable   INTEGER,                       -- 1: o dono liberou para troca, mesmo completando uma lista
    crop       TEXT,                          -- o recorte da cópia no scan da pipeline (crops/NN.jpg), para ver o estado dela
    condition  TEXT,                          -- o estado de conservação (NM, LP, MP, HP, DMG); vazio = não informado, vale como NM
    condition_by TEXT,                        -- quem deu o estado: pessoa | ia (a IA só sugere)
    list_pin   INTEGER REFERENCES lists(id) ON DELETE SET NULL  -- sem uso desde a 37: a escolha da lista está em copy_lists
);
CREATE INDEX IF NOT EXISTS collection_run ON collection(run_id);

CREATE TABLE IF NOT EXISTS copy_media (  -- as fotos e os clipes de um exemplar (media.py); o recorte do scan fica em collection.crop
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    collection_id INTEGER NOT NULL REFERENCES collection(id) ON DELETE CASCADE,
    user_id       INTEGER NOT NULL,  -- o dono do exemplar (muda junto com ele numa troca)
    kind          TEXT NOT NULL,     -- photo | clip
    role          TEXT,              -- frente | verso | detalhe | reflexo; vazio = livre
    source        TEXT NOT NULL,     -- envio | scan | qualidade
    run_id        INTEGER REFERENCES runs(id) ON DELETE SET NULL,  -- a pipeline que gerou (scan, qualidade)
    file          TEXT NOT NULL,     -- em data/media/ ('' enquanto é gravada)
    poster        TEXT,              -- a miniatura (o quadro do meio, no clipe)
    width         INTEGER,
    height        INTEGER,
    duration      REAL,              -- segundos, no clipe
    bytes         INTEGER,
    cover         INTEGER NOT NULL DEFAULT 0,  -- a capa do exemplar; sem nenhuma, o recorte do scan ou a primeira
    metrics       TEXT,              -- JSON da pipeline de qualidade (nitidez, centralização...)
    created_at    TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS copy_media_copy ON copy_media(collection_id);

CREATE TABLE IF NOT EXISTS copy_lists (  -- o dono escolheu, no exemplar, se ele fica numa lista (lists.place)
    collection_id INTEGER NOT NULL REFERENCES collection(id) ON DELETE CASCADE,
    list_id       INTEGER NOT NULL REFERENCES lists(id) ON DELETE CASCADE,
    pin           INTEGER NOT NULL,  -- 1: fica (a lista pega este antes dos outros); 0: não fica (a lista nunca pega este)
    PRIMARY KEY (collection_id, list_id)
);

CREATE TABLE IF NOT EXISTS collection_out (  -- cartas de uma pipeline que saíram da coleção: reprocessar não traz de volta
    run_id   INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    scan_uid TEXT NOT NULL,
    user_id  INTEGER,
    reason   TEXT NOT NULL,  -- removida | troca
    at       TEXT NOT NULL,
    PRIMARY KEY (run_id, scan_uid)
);

CREATE TABLE IF NOT EXISTS lists (  -- as listas de cartas que a conta quer ter: uma coleção a completar ou um deck
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    game       TEXT NOT NULL,
    kind       TEXT NOT NULL DEFAULT 'colecao',  -- colecao (pela carta, 1 de cada) | deck (pelo nome, até 4)
    name       TEXT NOT NULL,
    rule       TEXT,                             -- a coleção viva de antes (JSON); a migração 27 tirou todas
    foil_only  INTEGER NOT NULL DEFAULT 0,       -- coleção: só as cópias foil completam
    public     INTEGER NOT NULL DEFAULT 1,       -- sem uso desde a 27: a lista tem a visibilidade da conta
    live       INTEGER NOT NULL DEFAULT 0,       -- sem uso desde a 27: a lista viva saiu, por enquanto
    tradable   INTEGER NOT NULL DEFAULT 0,       -- as cartas da lista ficam livres para troca (não reservadas)
    exclusive  INTEGER NOT NULL DEFAULT 0,       -- exclusiva: a cópia que a completa não conta em outra lista
    position   INTEGER,                          -- a ordem das listas: a de cima pega as cópias primeiro
    format     TEXT,                             -- deck: o formato de jogo (NULL é o normal; games.Game.deck_formats, ex.: coconut)
    featured   TEXT,                             -- deck: a carta especial do formato (a do Coconut), que as regras e o carrossel usam
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS list_cards (
    list_id INTEGER NOT NULL REFERENCES lists(id) ON DELETE CASCADE,
    card_id TEXT NOT NULL,
    qty     INTEGER NOT NULL DEFAULT 1,  -- 0: tirada à mão de uma lista por filtro
    PRIMARY KEY (list_id, card_id)
);

CREATE TABLE IF NOT EXISTS list_side (  -- o sideboard do deck de Magic: a mesma forma das cartas da lista
    list_id INTEGER NOT NULL REFERENCES lists(id) ON DELETE CASCADE,
    card_id TEXT NOT NULL,
    qty     INTEGER NOT NULL DEFAULT 1,
    PRIMARY KEY (list_id, card_id)
);

CREATE TABLE IF NOT EXISTS run_lists (  -- o que uma pipeline de cadastro pôs em cada lista (para devolver a lista como estava)
    run_id  INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    list_id INTEGER NOT NULL REFERENCES lists(id) ON DELETE CASCADE,
    card_id TEXT NOT NULL,
    qty     INTEGER NOT NULL,           -- as cópias que entraram de fato (a que já estava na lista não conta)
    PRIMARY KEY (run_id, list_id, card_id)
);

CREATE TABLE IF NOT EXISTS storages (  -- onde as cartas ficam guardadas: um fichário, uma caixa, um deck box (storages.py)
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    game       TEXT NOT NULL,
    name       TEXT NOT NULL,
    container  TEXT NOT NULL DEFAULT 'fichario',  -- fichario | caixa | deckbox | outro
    color      TEXT,                              -- a cor do objeto (#rrggbb), para o desenho em 3D
    photo      TEXT,                              -- a foto do objeto, em data/media/storages/
    layout     TEXT,                              -- fichário: {"cols", "rows", "sides": {página: "L" | "R"}} (JSON)
    run_id     INTEGER REFERENCES runs(id) ON DELETE SET NULL,  -- a pipeline do fichário que montou as páginas
    position   INTEGER,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS storage_copies (  -- o exemplar guardado ali (um lugar só por exemplar), com a página e o bolso
    collection_id INTEGER PRIMARY KEY REFERENCES collection(id) ON DELETE CASCADE,
    storage_id    INTEGER NOT NULL REFERENCES storages(id) ON DELETE CASCADE,
    page          INTEGER,  -- fichário: a página (1, 2, ...)
    slot          INTEGER,  -- ...e o bolso na página (1 a cols × rows, da esquerda para a direita, de cima para baixo)
    added_at      TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS storage_copies_storage ON storage_copies(storage_id);

CREATE TABLE IF NOT EXISTS trades (  -- negociação de cartas entre duas contas: uma aberta por par
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_a     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,  -- quem abriu (o primeiro interesse ou oferta)
    user_b     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status     TEXT NOT NULL DEFAULT 'open',  -- open | done | refused
    agreed_a   TEXT,      -- a versão dos itens que A aceitou: qualquer mudança pede o aceite de novo
    agreed_b   TEXT,
    closed_by  INTEGER,   -- quem encerrou (recusada) ou deu o último aceite (concluída)
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    closed_at  TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS trades_open ON trades(MIN(user_a, user_b), MAX(user_a, user_b)) WHERE status = 'open';

CREATE TABLE IF NOT EXISTS trade_items (  -- o que entra numa negociação: uma cópia de carta ou uma unidade de um selado
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    trade_id      INTEGER NOT NULL REFERENCES trades(id) ON DELETE CASCADE,
    collection_id INTEGER REFERENCES collection(id) ON DELETE SET NULL,  -- vazio: a cópia saiu da coleção do dono
    owner_id      INTEGER NOT NULL,  -- quem entrega a carta
    added_by      INTEGER NOT NULL,  -- o outro (interesse) ou o próprio dono (oferta)
    card_id       TEXT NOT NULL,     -- a carta, o acabamento e o idioma: o histórico quando a cópia não existe mais ('' no selado)
    foil          INTEGER NOT NULL DEFAULT 0,
    lang          TEXT,
    refused       INTEGER NOT NULL DEFAULT 0,  -- o dono não negocia esta
    added_at      TEXT NOT NULL,
    sealed_id     INTEGER REFERENCES sealed(id) ON DELETE SET NULL,  -- um selado (uma unidade); vazio: saiu da coleção
    sealed_name   TEXT,              -- o produto, o set e a foto: o histórico quando o selado não existe mais
    sealed_set    TEXT,
    sealed_image  TEXT,
    condition     TEXT,              -- o estado da cópia quando a troca fechou (o histórico, como a carta e o acabamento)
    received_copy INTEGER REFERENCES collection(id) ON DELETE SET NULL  -- a troca fechou: o exemplar na coleção de quem recebeu (as fotos dele)
);
CREATE INDEX IF NOT EXISTS trade_items_trade ON trade_items(trade_id);

CREATE TABLE IF NOT EXISTS notifications (  -- avisos de cada conta: pipeline que terminou, mudança numa negociação
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,  -- quem recebe
    kind       TEXT NOT NULL,     -- pipeline | trade
    text       TEXT NOT NULL,
    link       TEXT,              -- a tela que o aviso abre (o hash da página: #/pipelines/12, #/negociacoes/3)
    run_id     INTEGER,
    trade_id   INTEGER,
    count      INTEGER NOT NULL DEFAULT 1,  -- mudanças juntas no mesmo aviso (várias cartas pedidas em seguida)
    created_at TEXT NOT NULL,
    read_at    TEXT,
    pushed_at  TEXT               -- quando foi para os celulares (Web Push); vazio: ainda na fila
);
CREATE INDEX IF NOT EXISTS notifications_user ON notifications(user_id, id);

CREATE TABLE IF NOT EXISTS push_subscriptions (  -- os aparelhos que recebem os avisos (Web Push), por conta
    endpoint   TEXT PRIMARY KEY,  -- o endereço do serviço de push do navegador para este aparelho
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    p256dh     TEXT NOT NULL,     -- as chaves do aparelho: o aviso vai cifrado, só ele lê
    auth       TEXT NOT NULL,
    agent      TEXT,              -- o navegador, para a pessoa reconhecer o aparelho
    created_at TEXT NOT NULL,
    last_ok_at TEXT
);

CREATE TABLE IF NOT EXISTS posts (  -- o vídeo de uma abertura numa rede
    run_id       INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    network      TEXT NOT NULL,   -- youtube | instagram | tiktok
    post_id      TEXT,            -- ID na rede (vídeo do YouTube, mídia do Instagram, vídeo do TikTok)
    url          TEXT NOT NULL,
    title        TEXT,
    via          TEXT NOT NULL,   -- api (postado pelo cardline) | link (postado pelo app e vinculado)
    variant      TEXT,            -- narrado | overlay: a versão que foi postada
    privacy      TEXT,            -- public | unlisted | private, quando a rede informa
    posted_at    TEXT NOT NULL,
    published_at TEXT,
    scheduled_at TEXT,            -- publicação programada na própria rede (YouTube: publishAt); vazio = já saiu
    PRIMARY KEY (run_id, network)
);

CREATE TABLE IF NOT EXISTS user_values (  -- valor da coleção de cada usuário, por jogo e dia: a última gravação do dia vale
    user_id     INTEGER NOT NULL,  -- 0 = de antes das contas (fica com o administrador)
    game        TEXT NOT NULL DEFAULT 'lorcana',
    day         TEXT NOT NULL,
    cards_usd   REAL NOT NULL,     -- as cartas da coleção pelo preço de mercado de então
    sealed_usd  REAL,              -- os selados
    cards       INTEGER NOT NULL,
    recorded_at TEXT NOT NULL,
    PRIMARY KEY (user_id, game, day)
);

CREATE TABLE IF NOT EXISTS users (  -- contas (entrar com o Google)
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    email      TEXT NOT NULL UNIQUE,
    plan       TEXT NOT NULL DEFAULT 'free',  -- free | premium (o administrador é o admin_email)
    handle     TEXT,                          -- o endereço do perfil: cardline.com.br/@handle (nunca o e-mail)
    public     INTEGER NOT NULL DEFAULT 1,    -- perfil público (o padrão; dá para desligar): qualquer um com o link vê a coleção e as pipelines
    name       TEXT,
    picture    TEXT,                          -- a foto que o Google informa ao entrar
    photo      TEXT,                          -- a foto enviada no cardline (/fotos/<id>/<nome>.webp): vale mais que a do Google
    created_at TEXT NOT NULL,
    last_login TEXT,
    last_seen  TEXT,                          -- o último acesso ao site (a sessão renova, então não é só o login)
    name_edited INTEGER NOT NULL DEFAULT 0,   -- o nome foi escolhido no cardline: o do Google não o troca mais
    prefs      TEXT,                          -- JSON: as opções da última pipeline criada (moeda, chaves, cores)
    ranked     INTEGER NOT NULL DEFAULT 1     -- aparece nos rankings (vem ligado; desliga no menu da foto)
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,   -- sha256 do cookie: o banco não guarda a sessão em si
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS api_tokens (  -- os tokens de acesso que a pessoa cria no Perfil (um programa age por ela)
    id         INTEGER PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name       TEXT NOT NULL,          -- o nome que a pessoa deu, para saber onde ele está em uso
    token_hash TEXT NOT NULL UNIQUE,   -- sha256 do token: o valor só aparece uma vez, na criação
    scope      TEXT NOT NULL,          -- o que ele alcança (auth.TOKEN_SCOPES): hoje só "bichinho"
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,          -- não se renova com o uso: venceu, acabou
    last_used  TEXT                    -- o último uso, gravado de 5 em 5 minutos no máximo
);
CREATE INDEX IF NOT EXISTS api_tokens_user ON api_tokens(user_id);

CREATE TABLE IF NOT EXISTS shares (  -- quem pode ver os dados de quem (só ver)
    owner_id   INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    email      TEXT NOT NULL,      -- o convidado (pode ainda não ter entrado)
    created_at TEXT NOT NULL,
    user_id    INTEGER REFERENCES users(id) ON DELETE CASCADE,  -- veio de uma negociação: a conta (o e-mail não aparece)
    PRIMARY KEY (owner_id, email)
);

CREATE TABLE IF NOT EXISTS sealed (  -- produtos selados da coleção (booster, caixa, deck...), cotados pelo TCGplayer
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id       INTEGER,         -- produto no TCGplayer
    set_code         TEXT,
    name             TEXT NOT NULL,   -- "Booster Box", "Starter Deck (Amber & Amethyst)"...
    image            TEXT,            -- foto no TCGplayer
    qty              INTEGER NOT NULL DEFAULT 1,
    paid             REAL,            -- quanto pagou por unidade (opcional)
    paid_currency    TEXT,
    paid_usd         REAL,
    usd              REAL,            -- preço de mercado por unidade
    price_updated_at TEXT,
    added_at         TEXT NOT NULL,
    registered_usd   REAL,            -- preço de mercado quando entrou na coleção (não muda)
    run_id           INTEGER REFERENCES runs(id) ON DELETE CASCADE,  -- registrado por uma pipeline de selados
    opened           INTEGER NOT NULL DEFAULT 0,  -- quantos já foram abertos (pipelines de abertura); em estoque = qty - opened
    user_id          INTEGER                      -- dono
);

CREATE TABLE IF NOT EXISTS sealed_prices (  -- o preço de mercado de cada selado por dia: o gráfico do detalhe
    product_id INTEGER NOT NULL,   -- produto no TCGplayer
    day        TEXT NOT NULL,
    usd        REAL NOT NULL,
    PRIMARY KEY (product_id, day)
);

CREATE TABLE IF NOT EXISTS jobs (  -- atualizações disparadas na página: preços, números das redes, sincronização de sets
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    kind        TEXT NOT NULL,   -- precos | redes | sync
    status      TEXT NOT NULL,   -- queued | running | done | failed | interrupted
    message     TEXT,
    result      TEXT,            -- JSON: o que a atualização mudou
    log         TEXT,
    started_at  TEXT NOT NULL,   -- na fila: quando entrou nela
    finished_at TEXT,
    user_id     INTEGER,         -- quem disparou
    params      TEXT             -- JSON: o que foi pedido (os sets da sincronização)
);

CREATE TABLE IF NOT EXISTS partner_runs (  -- pipelines feitas pelo administrador com um vídeo liberado para os parceiros
    run_id     INTEGER PRIMARY KEY REFERENCES runs(id) ON DELETE CASCADE,  -- a pipeline nova (na conta escolhida)
    source_id  INTEGER NOT NULL,  -- a pipeline de onde veio o vídeo original (pode ter sido excluída depois)
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS scheduled_posts (  -- o que o cardline publica na hora marcada (a rede não programa sozinha)
    run_id     INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    network    TEXT NOT NULL,
    publish_at TEXT NOT NULL,
    request    TEXT NOT NULL,                    -- JSON: legenda, versão do vídeo, endereço público de quando programou
    status     TEXT NOT NULL DEFAULT 'waiting',  -- waiting | sending | failed
    error      TEXT,                             -- o último problema (esperando: o que impediu de publicar até agora)
    created_at TEXT NOT NULL,
    PRIMARY KEY (run_id, network)
);

CREATE TABLE IF NOT EXISTS post_stats (  -- uma linha por leitura: dá para ver a evolução depois
    run_id     INTEGER NOT NULL,
    network    TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    views      INTEGER,
    likes      INTEGER,
    comments   INTEGER,
    shares     INTEGER,
    saves      INTEGER,
    manual     INTEGER NOT NULL DEFAULT 0,  -- números informados à mão (rede sem API, como o TikTok)
    PRIMARY KEY (run_id, network, fetched_at),
    FOREIGN KEY (run_id, network) REFERENCES posts(run_id, network) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS follows (  -- quem segue quem (de mão única). Perfil privado: o pedido espera o aceite
    follower_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    followee_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status      TEXT NOT NULL DEFAULT 'ok',  -- ok | pending (o pedido para seguir um perfil privado)
    created_at  TEXT NOT NULL,
    PRIMARY KEY (follower_id, followee_id)
);

CREATE TABLE IF NOT EXISTS events (  -- o que aparece no feed do Início: uma pipeline concluída, uma lista que avançou, um marco
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    game       TEXT NOT NULL,
    kind       TEXT NOT NULL,     -- run | list | cards | value
    ref        TEXT NOT NULL,     -- o que não se repete: a pipeline, "lista:25", o marco
    run_id     INTEGER REFERENCES runs(id) ON DELETE CASCADE,
    list_id    INTEGER REFERENCES lists(id) ON DELETE CASCADE,
    data       TEXT,              -- JSON: o marco, a porcentagem da lista
    silent     INTEGER NOT NULL DEFAULT 0,  -- só marca o que já tinha acontecido (não aparece no feed)
    created_at TEXT NOT NULL,
    UNIQUE (user_id, kind, ref)
);
CREATE INDEX IF NOT EXISTS events_time ON events(created_at);

CREATE TABLE IF NOT EXISTS comments (  -- os comentários de um card do feed (os balões que passam por cima do story)
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    event_id   INTEGER NOT NULL REFERENCES events(id) ON DELETE CASCADE,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    text       TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS comments_event ON comments(event_id);

CREATE TABLE IF NOT EXISTS reactions (  -- a reação de um toque (🔥) num card do feed
    event_id   INTEGER NOT NULL REFERENCES events(id) ON DELETE CASCADE,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    PRIMARY KEY (event_id, user_id)
);

CREATE TABLE IF NOT EXISTS pets (  -- o bichinho de cada conta (pet.py): um ativo por vez; os aposentados ficam no salão
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name       TEXT NOT NULL,
    game       TEXT,              -- o jogo da pipeline de que nasceu; vazio: ovo do rancho
    run_id     INTEGER,           -- a pipeline de que nasceu (o "disco"); ela pode ser apagada depois
    element    TEXT NOT NULL,     -- brasa | mare | folha | raio | sombra | rocha | neutro: o de agora (muda com a afinidade)
    seed       INTEGER NOT NULL,  -- decide a aparência (petart.py) e o temperamento e as sinapses da rede (petbrain.py)
    born_at    TEXT NOT NULL,
    retired_at TEXT,              -- aposentado ou morto (a causa fica em `state.dead`): foi para o salão
    state      TEXT NOT NULL,     -- JSON: as barras, o treino, a árvore de talentos e a rede (pet.py, `_fresh`)
    updated_at TEXT NOT NULL,
    place      TEXT NOT NULL DEFAULT 'rancho', -- onde ele está (pet.PLACES): fora do rancho, os outros o veem lá
    stash      TEXT               -- na reserva desde (o tempo dele não passa); vazio: o ativo ou um do salão
);
CREATE INDEX IF NOT EXISTS pets_user ON pets(user_id, retired_at);

CREATE TABLE IF NOT EXISTS pet_events (  -- o diário do bichinho; com `ref`, o que só vale uma vez (a pipeline, a visita do dia)
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    pet_id  INTEGER NOT NULL REFERENCES pets(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL,  -- o dono do bichinho
    at      TEXT NOT NULL,
    kind    TEXT NOT NULL,     -- born | run | grow | element | visit | battle | retire | death
    ref     TEXT,              -- run: "<pipeline>:<status>"; visit: "<quem visitou>:<dia>"
    text    TEXT,
    link    TEXT,              -- a tela que a linha abre (#/pipelines/12, #/inicio/bichinho?luta=3)
    via     TEXT,              -- "api": gravada numa ação do dono por um token de acesso (o diário mostra o ícone)
    data    TEXT,              -- report: os números do boletim da hora, em JSON (petreport)
    UNIQUE (pet_id, kind, ref)
);

CREATE TABLE IF NOT EXISTS pet_moments (  -- os Momentos Formadores resolvidos (petmoments): a resposta vale uma vez, mesmo com duas chamadas ao mesmo tempo
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    pet_id      INTEGER NOT NULL REFERENCES pets(id) ON DELETE CASCADE,
    user_id     INTEGER NOT NULL,
    moment      TEXT NOT NULL,     -- o id do momento no estado (`<tipo>:<n>`)
    kind        TEXT NOT NULL,     -- derrotas | grande_vitoria | salvou | ... | fim
    opened_at   TEXT NOT NULL,
    choice      TEXT,              -- a resposta; NULL quando passou sem resposta (foi para o salão)
    by          TEXT NOT NULL,     -- dono | ele | ninguem
    resolved_at TEXT NOT NULL,
    UNIQUE (pet_id, moment)
);

CREATE TABLE IF NOT EXISTS pet_battles (  -- as lutas entre bichinhos: quem desafiou (a), quem foi desafiado (b) e as jogadas
    id     INTEGER PRIMARY KEY AUTOINCREMENT,
    at     TEXT NOT NULL,
    a_pet  INTEGER NOT NULL,
    b_pet  INTEGER NOT NULL,
    a_user INTEGER NOT NULL,
    b_user INTEGER NOT NULL,
    winner TEXT NOT NULL,      -- a | b
    log    TEXT NOT NULL       -- JSON: como cada um estava e as jogadas, para a reprise
);
CREATE INDEX IF NOT EXISTS pet_battles_a ON pet_battles(a_user, at);

CREATE TABLE IF NOT EXISTS pet_gear (  -- o baú de equipamentos da conta (petgear.py): fica quando o bichinho morre
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id  INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kind     TEXT NOT NULL,     -- elmo | oculos | lenco | amuleto | luvas | botas
    shape    INTEGER NOT NULL,  -- o desenho (0 a 2)
    rarity   TEXT NOT NULL,     -- comum | incomum | raro | epico | lendario
    level    INTEGER NOT NULL,  -- o nível (o de onde foi achado; sobe na forja)
    element  TEXT,              -- a pedra: no bichinho do mesmo elemento, o poder sobe
    seed     INTEGER NOT NULL,  -- decide o material e os bônus a mais
    pet_id   INTEGER,           -- o bichinho que está usando (um item por vez)
    found_at TEXT NOT NULL,
    source   TEXT,              -- de onde veio: "pipeline:12", "defesa:vulcao:37", "presente"
    effect   TEXT,              -- o efeito único (épico e lendário), gravado desde 16/11/2026; NULL nos de antes (sai da semente)
    refine   INTEGER NOT NULL DEFAULT 0,  -- o refino da forja (+0 a +15), separado do nível
    quality  TEXT,              -- a qualidade de cada atributo do lendário, em JSON (vazio: 50 em todos)
    fails    TEXT               -- as falhas seguidas do refino em cada +, em JSON ({"14": 3}): a garantia da forja (petgear.chance)
);
CREATE INDEX IF NOT EXISTS pet_gear_user ON pet_gear(user_id, pet_id);
CREATE TABLE IF NOT EXISTS pet_forge (  -- cada tentativa do refino (petmetrics.forge), para conferir a taxa real contra a chance
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    at       REAL NOT NULL,
    user_id  INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    item_id  INTEGER NOT NULL,  -- o item (pode já ter partido ou virado pó)
    kind     TEXT NOT NULL,
    rarity   TEXT NOT NULL,
    goal     INTEGER NOT NULL,  -- o + que se tentou
    fails    INTEGER NOT NULL,  -- as falhas seguidas nesse +, antes desta
    chance   REAL NOT NULL,     -- a chance sorteada (a mesma que a página mostrou)
    result   TEXT NOT NULL,     -- certo | segurou (ficou no + de agora) | voltou | partiu
    stones   INTEGER NOT NULL,  -- as pedras de proteção gastas
    po       INTEGER NOT NULL,
    coins    INTEGER NOT NULL,
    ver      TEXT NOT NULL      -- a versão do equilíbrio (petmetrics.BALANCE)
);
CREATE INDEX IF NOT EXISTS pet_forge_goal ON pet_forge(goal, at);
CREATE TABLE IF NOT EXISTS pet_lairs (  -- o covil dos chefões de cada conta (petlair.py): o melhor grau, os vencidos na semana e as tentativas do dia
    user_id  INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    boss     TEXT NOT NULL,
    best     INTEGER NOT NULL DEFAULT 0,
    week     TEXT,
    won      TEXT,
    day      TEXT,
    tries    INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, boss)
);
CREATE TABLE IF NOT EXISTS pet_mats (  -- o que a conta guarda para a forja (petgear.py): o pó do desmanche, a pedra de proteção
    user_id  INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    key      TEXT NOT NULL,
    n        INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, key)
);

CREATE TABLE IF NOT EXISTS pet_purse (  -- o bolso da conta enquanto não há bichinho ativo (pet.purse_stow): as moedas e as comidas que ficam
    user_id  INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    coins    INTEGER NOT NULL DEFAULT 0,
    items    TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS pet_flow (  -- o fluxo dos três ponteiros da economia (petgear.flow): moedas, pó e cristal, por dia e por origem
    day      TEXT NOT NULL,
    user_id  INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    res      TEXT NOT NULL,
    src      TEXT NOT NULL,
    gain     INTEGER NOT NULL DEFAULT 0,
    spend    INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (day, user_id, res, src)
);

CREATE TABLE IF NOT EXISTS pet_stats (  -- os contadores do bichinho para calibrar (petmetrics.count): a feira e a rede, por dia, conta, área e chave
    day      TEXT NOT NULL,
    user_id  INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    area     TEXT NOT NULL,              -- feira | rede
    key      TEXT NOT NULL,              -- "compra:maca", "barraca:ferreiro:5", "roda:arena", "decide:treino:teima"...
    n        INTEGER NOT NULL DEFAULT 0, -- quantas vezes
    v        REAL NOT NULL DEFAULT 0,    -- a soma que vai junto: as moedas na feira, os milissegundos e o quanto aprendeu na rede
    PRIMARY KEY (day, user_id, area, key)
);

CREATE TABLE IF NOT EXISTS pet_fights (  -- as lutas de chefão, para calibrar (petmetrics.fight): o dano dado e recebido, o tempo vivo, os alvos
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    at       REAL NOT NULL,
    day      TEXT NOT NULL,
    ctx      TEXT NOT NULL,     -- defesa | evento | chamado | rainha (a rodada) | evento_fim | chamado_fim | rainha_fim | reuniao_fim | reuniao_rainha_fim (a vida inteira)
    place    TEXT NOT NULL,
    boss     TEXT NOT NULL,     -- a chave do chefão (petdefense.BOSSES) ou "rainha"
    level    INTEGER,           -- o nível da defesa ou o grau do chamado
    user_id  INTEGER REFERENCES users(id) ON DELETE CASCADE,  -- de quem é a defesa (no resumo do chamado, quem chamou)
    pet_id   INTEGER,
    won      INTEGER,           -- o time passou (a defesa) ou o chefão caiu (o resumo); vazio na rodada do evento
    secs     REAL,              -- quanto ele ficou vivo
    hp       REAL,              -- a vida cheia
    ref      TEXT UNIQUE,       -- "fim:<slot>": o resumo entra uma vez só
    data     TEXT NOT NULL      -- JSON (petmetrics.BossTally.summary e o time)
);
CREATE INDEX IF NOT EXISTS pet_fights_day ON pet_fights(day, ctx);

CREATE TABLE IF NOT EXISTS pet_rounds (  -- cada rodada da defesa ao vivo (petmetrics.round): a sala, o nível, o resultado e o que cada bichinho fez
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    at       REAL NOT NULL,             -- o fim da rodada
    day      TEXT NOT NULL,
    place    TEXT NOT NULL,
    map      TEXT NOT NULL,             -- passagem | centro | sobrevivencia
    level    INTEGER,                   -- o nível da sala (vazio quando ninguém tinha nível para tentar: todos no muro)
    passed   INTEGER,                   -- a sala passou (vazio quando segurou sem lutar)
    held     INTEGER NOT NULL DEFAULT 0,-- 1: a sala inteira segurou o muro sem simular de novo
    secs     REAL,                      -- quanto durou a leva
    pets     INTEGER NOT NULL,          -- quantos bichinhos lutaram
    users    INTEGER NOT NULL,          -- de quantas contas
    kills    INTEGER,
    leaks    INTEGER,                   -- os que passaram (o caminho) ou ficaram de pé
    falls    INTEGER,                   -- as quedas do time
    boss     INTEGER NOT NULL DEFAULT 0,-- a rodada do chefão do lugar (de dez em dez níveis)
    special  TEXT,                      -- o desafio da rodada (petdefense.special)
    grade    INTEGER,                   -- o grau do nível (petdefense.grade)
    ver      TEXT NOT NULL,             -- a versão do equilíbrio (petmetrics.BALANCE)
    data     TEXT NOT NULL DEFAULT '{}' -- JSON: cada bichinho (o dano por canal, o recebido, as quedas, as abatidas) e cada conta (o nível dela e o que a rodada fez com ele)
);
CREATE INDEX IF NOT EXISTS pet_rounds_day ON pet_rounds(day, place);

CREATE TABLE IF NOT EXISTS pet_snapshots (  -- a foto diária de cada bichinho vivo (petmetrics.snapshot): a força, os níveis da conta, o estoque
    day      TEXT NOT NULL,
    pet_id   INTEGER NOT NULL,
    user_id  INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    ver      TEXT NOT NULL,
    data     TEXT NOT NULL,
    PRIMARY KEY (day, pet_id)
);

CREATE TABLE IF NOT EXISTS pet_defense (  -- a defesa de cada lugar, por conta (petdefense.py): o nível de agora e o recorde
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    place      TEXT NOT NULL,
    level      INTEGER NOT NULL DEFAULT 1,  -- o próximo nível a passar
    best       INTEGER NOT NULL DEFAULT 0,  -- o maior nível que já passou
    since      REAL,                        -- o começo da rodada de agora (segundos); vazio: o bichinho não está lá
    state      TEXT NOT NULL DEFAULT '{}',  -- JSON: a última falha (nível e time), as rodadas segurando, as últimas rodadas e o que rendeu
    updated_at TEXT NOT NULL,
    season     INTEGER NOT NULL DEFAULT 0,  -- a temporada do nível e do recorde (petdefense.season; 0: a pré-temporada)
    milestones TEXT NOT NULL DEFAULT '[]',  -- JSON: os níveis cujos prêmios já foram resgatados
    PRIMARY KEY (user_id, place)
);

CREATE TABLE IF NOT EXISTS pet_seasons (  -- o recorde de cada lugar em cada temporada que acabou (vira a essência)
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    place   TEXT NOT NULL,
    season  INTEGER NOT NULL,
    best    INTEGER NOT NULL,
    PRIMARY KEY (user_id, place, season)
);

CREATE TABLE IF NOT EXISTS pet_pulls (  -- o gacha (pet.derive): cada pipeline vira um monstrinho uma vez só
    run_id  INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    pet_id  INTEGER,
    at      TEXT NOT NULL,
    cards   TEXT NOT NULL DEFAULT '[]',  -- as cartas escolhidas (os ids do catálogo)
    pool    INTEGER NOT NULL DEFAULT 0,  -- as cartas que ficaram de fora: a sorte da raridade
    rarity  TEXT NOT NULL DEFAULT 'comum',
    shiny   INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS pet_pulls_user ON pet_pulls(user_id);

CREATE TABLE IF NOT EXISTS pet_cards (  -- as cartas que já viraram monstrinho numa conta: não se escolhem de novo
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    card_id TEXT NOT NULL,
    pet_id  INTEGER,
    at      TEXT NOT NULL,
    PRIMARY KEY (user_id, card_id)
);

CREATE TABLE IF NOT EXISTS pet_looks (  -- o visual do bichinho que a conta comprou (ou ganhou): a tinta, o chapéu, o rastro
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    key     TEXT NOT NULL,
    at      TEXT NOT NULL,
    PRIMARY KEY (user_id, key)
);

CREATE TABLE IF NOT EXISTS pet_bosses (  -- o chefão de evento de cada trecho de seis horas (e o chamado no covil): a vida que sobra e quando caiu
    slot      INTEGER PRIMARY KEY,  -- o trecho de seis horas; o chamado no covil tem o número negativo
    place     TEXT NOT NULL,
    hp        REAL NOT NULL,
    hp_max    REAL NOT NULL,
    starts_at TEXT NOT NULL,
    ends_at   TEXT NOT NULL,
    done      REAL,  -- o instante em que caiu (segundos desde 1970); vazio enquanto está de pé
    peak      REAL,  -- o maior dano de uma rodada nele
    sync_v    INTEGER NOT NULL DEFAULT 0,  -- 0 nos chamados e nos eventos iniciados antes da escala comum
    owner     INTEGER,  -- o chamado no covil (petlair.summon): a conta que chamou; vazio no de evento
    tier      INTEGER,  -- o grau do chamado
    t0        REAL,  -- quando o chamado chegou e quando vai embora (segundos desde 1970)
    t1        REAL,
    phase_n   INTEGER,  -- a Carta Primeira: a fase de agora (1 a 3, pela vida) e quando ela começou (a cabeça nova fica presa até a resposta, no máximo 40 minutos)
    phase_at  REAL,
    heads     TEXT,  -- JSON: a Rainha da Reunião (petreunion.descend): os três filhos da noite na ordem em que caíram (as cabeças dela)
    open_at   REAL   -- a Rainha: quando a cabeça da frente cansou (o time deu a resposta do momento dela); vazio ou antes de phase_at, presa
);

CREATE TABLE IF NOT EXISTS pet_chests (  -- os baús do lugar (petchest.py): o que a defesa e cada chefão renderam, até a pessoa abrir
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    place   TEXT NOT NULL,
    kind    TEXT NOT NULL,     -- defesa (o caixote, um por lugar) | chefao (o de evento) | covil (o chamado e a Rainha das Doze) | trouxa (a volta de uma expedição, no destino) | liga (o prêmio da liga, na Arena)
    at      REAL NOT NULL,     -- quando começou a encher (a defesa) ou quando o chefão caiu
    updated REAL NOT NULL,     -- a última coisa que entrou
    opened  REAL,              -- quando a pessoa abriu (vazio: fechado, no chão do lugar)
    data    TEXT NOT NULL DEFAULT '{}'  -- JSON: as moedas, as comidas, os materiais, os ids do equipamento e a história
);
CREATE INDEX IF NOT EXISTS pet_chests_open ON pet_chests(user_id, opened);

CREATE TABLE IF NOT EXISTS pet_boss_hits (  -- o que cada conta bateu no chefão, com os combos, e se já recebeu o prêmio
    slot    INTEGER NOT NULL,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    pet_id  INTEGER,
    dmg     REAL NOT NULL DEFAULT 0,
    combos  INTEGER NOT NULL DEFAULT 0,
    paid    INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (slot, user_id)
);

CREATE TABLE IF NOT EXISTS pet_live (  -- a luta ao vivo (petlive.py): cada rodada da luta de um lugar, a mesma para todo mundo
    fight   TEXT NOT NULL,     -- a luta: "reuniao:<rslot>" (a Reunião dos Filhos) ou "chefao:<slot>" (o de evento, o chamado e a Rainha)
    idx     INTEGER NOT NULL,  -- a rodada, contada do começo da luta
    place   TEXT NOT NULL,
    t0      REAL NOT NULL,     -- quando a rodada começa (segundos desde 1970)
    length  REAL NOT NULL,     -- quanto ela dura
    room    TEXT NOT NULL,     -- JSON: quem estava no lugar quando ela abriu, com as forças daquela hora, e o estado da luta
    inputs  TEXT NOT NULL DEFAULT '[]',  -- JSON: as ações ao vivo, cada uma no segundo dela (quem entra, quem sai, o foco)
    closed  REAL,              -- quando ela fechou (a vida dos chefões e o dano de cada conta já foram gravados)
    result  TEXT,              -- JSON: a parte de cada bichinho, para o diário de cada conta
    PRIMARY KEY (fight, idx)
);

CREATE TABLE IF NOT EXISTS pet_reunion (  -- a Reunião dos Filhos (petreunion.py) de cada conta: o foco, o aviso de uma hora antes e o prêmio dos três
    rslot   INTEGER NOT NULL,  -- a hora em que a Reunião começa (segundos desde 1970 / 3600)
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    focus   TEXT,              -- em quem os bichinhos da conta batem: auto, escudo, cura ou golpe (vazio: o da última)
    warned  INTEGER NOT NULL DEFAULT 0,
    paid    INTEGER NOT NULL DEFAULT 0,  -- o baú da Reunião (o ovo, o cristal e o lendário) já saiu
    seen    TEXT,                        -- JSON: os trechos [de, até] em que a conta lutou (quem estava em cada queda)
    legend  INTEGER NOT NULL DEFAULT 0,  -- esta conta levou o lendário garantido da Reunião (um por Reunião)
    combat  TEXT,                        -- JSON: dano recebido, autocura, combos e quedas nas rodadas fechadas
    queen_egg INTEGER NOT NULL DEFAULT 0, -- esta conta levou o ovo lendário sorteado da Rainha da Reunião (um por Reunião)
    PRIMARY KEY (rslot, user_id)
);
CREATE INDEX IF NOT EXISTS pet_reunion_user ON pet_reunion(user_id);

CREATE TABLE IF NOT EXISTS pet_sessions (  -- as sessões manuais de chefão do painel do administrador (petsessions.py): testes e calibragem
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    kind       TEXT NOT NULL,     -- evento (o chefão de tempo em tempo) | reuniao (os três filhos) | rainha (a Rainha das Doze)
    place      TEXT NOT NULL,
    t0         REAL NOT NULL,     -- quando começa e quando acaba (segundos desde 1970); encerrar antes muda o t1
    t1         REAL NOT NULL,
    power      REAL NOT NULL DEFAULT 1,  -- a potência só desta sessão: a vida e o golpe do chefão (2 = o dobro; 0,5 = a metade)
    queen      INTEGER NOT NULL DEFAULT 1,  -- sessões antigas mantêm a Rainha
    slot       INTEGER,           -- a linha da Rainha em pet_bosses
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL,
    cancelled  INTEGER NOT NULL DEFAULT 0  -- cancelada antes de começar: some do jogo
);

CREATE TABLE IF NOT EXISTS pet_ruptures (  -- a agenda e o placar das cinco frentes da Ruptura
    id INTEGER PRIMARY KEY,
    starts_at REAL NOT NULL UNIQUE,
    ends_at REAL NOT NULL,
    session_id INTEGER UNIQUE REFERENCES pet_sessions(id) ON DELETE SET NULL,
    seed INTEGER NOT NULL,
    finished_at REAL,
    won INTEGER,
    state TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS pet_ruptures_pending ON pet_ruptures(finished_at, starts_at);
CREATE TABLE IF NOT EXISTS pet_rupture_paid (  -- o baú de cada conta, uma vez por edição
    rupture_id INTEGER NOT NULL REFERENCES pet_ruptures(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    chest_id INTEGER REFERENCES pet_chests(id) ON DELETE SET NULL,
    PRIMARY KEY (rupture_id, user_id)
);
CREATE INDEX IF NOT EXISTS pet_rupture_paid_user ON pet_rupture_paid(user_id, rupture_id);

CREATE TABLE IF NOT EXISTS pet_rupture_farm (  -- o centésimo que ficou para o próximo pagamento local
    rupture_id INTEGER NOT NULL REFERENCES pet_ruptures(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    place TEXT NOT NULL,
    source TEXT NOT NULL,
    resource TEXT NOT NULL,
    carry INTEGER NOT NULL,
    PRIMARY KEY (rupture_id, user_id, place, source, resource)
);

CREATE TABLE IF NOT EXISTS pet_eggs (  -- os ovos guardados (pet.lay_egg): o bichinho só nasce quando a pessoa abre na chocadeira do rancho
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    at      REAL NOT NULL,     -- quando chegou
    origin  TEXT NOT NULL,     -- reuniao | covil | rainha | expedicao
    label   TEXT NOT NULL,     -- de onde veio, para a página e o diário ("da Reunião dos Filhos")
    seed    INTEGER NOT NULL,  -- a semente do bichinho (o mesmo ovo, o mesmo bichinho)
    rarity  TEXT,              -- a raridade fixa (o da Rainha é lendário) ou vazio: sorteada ao abrir pela tabela `odds`
    odds    TEXT,              -- JSON: a tabela da raridade, sorteada ao abrir
    element TEXT,              -- o elemento do ovo (o do chefão), ou vazio: neutro
    hatched REAL,              -- quando foi aberto (vazio: guardado)
    pet_id  INTEGER,           -- o bichinho que nasceu
    warm    INTEGER            -- o ovo da Reunião esquentando: a hora dela (rslot); não abre até a Rainha cair ou ir embora
);

CREATE TABLE IF NOT EXISTS pet_decor (  -- os itens do rancho da conta (petranch.py): a máquina de cápsulas dá, o dono põe no rancho
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    key     TEXT NOT NULL,              -- o item (petranch.ITEMS)
    copies  INTEGER NOT NULL DEFAULT 1, -- quantas vezes ele saiu: o repetido sobe o nível
    slot    INTEGER,                    -- o lugar do rancho onde está posto (1 a 6); NULL, guardado
    at      TEXT NOT NULL,              -- quando saiu a primeira vez
    PRIMARY KEY (user_id, key)
);

CREATE TABLE IF NOT EXISTS pet_assists (  -- a ajuda de um bichinho na defesa de outra conta, por dia: vira moedas para ele
    helper_pet  INTEGER NOT NULL,
    helper_user INTEGER NOT NULL,
    owner_user  INTEGER NOT NULL,
    place       TEXT NOT NULL,
    day         TEXT NOT NULL,
    levels      INTEGER NOT NULL DEFAULT 0,  -- os níveis que ele ajudou a passar
    paid        INTEGER NOT NULL DEFAULT 0,  -- quantos já viraram moedas
    PRIMARY KEY (helper_pet, owner_user, place, day)
);

CREATE TABLE IF NOT EXISTS pet_chat (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    text       TEXT,
    created_at REAL NOT NULL,
    speaker    TEXT  -- nome e retrato do bichinho no momento do envio
);
CREATE INDEX IF NOT EXISTS pet_chat_user_at ON pet_chat(user_id, created_at);

CREATE TABLE IF NOT EXISTS ideas (  -- a caixa de sugestões do rancho (ideas.py): a ideia de quem joga e a decisão da equipe
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    text       TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'aberta',  -- aberta | analise | fazer | feita | nao (ideas.STATUS)
    reply      TEXT,                            -- o que a equipe decidiu e por quê
    replied_at TEXT,                            -- quando a decisão mudou pela última vez
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ideas_created ON ideas(created_at);

CREATE TABLE IF NOT EXISTS idea_votes (  -- gostei (up = 1) ou não gostei (up = 0): um voto por pessoa e ideia
    idea_id INTEGER NOT NULL REFERENCES ideas(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    up      INTEGER NOT NULL,
    PRIMARY KEY (idea_id, user_id)
);
"""


def connect(path: Path) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=15)  # o servidor e o processo do pipeline usam o banco juntos
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA journal_mode = WAL")
    version = con.execute("PRAGMA user_version").fetchone()[0]
    if version > SCHEMA_VERSION:
        raise SystemExit(f"{path} é de uma versão mais nova do cardline (esquema {version}).")
    con.executescript(SCHEMA)  # banco novo já nasce no esquema atual
    if 0 < version < SCHEMA_VERSION:
        for v in range(version + 1, SCHEMA_VERSION + 1):
            MIGRATIONS[v](con)
    for table in OWNED:  # depois das migrações: a coluna pode ter acabado de nascer
        con.execute(f"CREATE INDEX IF NOT EXISTS {table}_user ON {table}(user_id)")
    con.execute("CREATE UNIQUE INDEX IF NOT EXISTS users_handle ON users(handle COLLATE NOCASE)")
    con.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
    from . import petmetrics
    petmetrics.install(con)  # o fluxo de tudo o que o bichinho ganha e gasta (o gatilho da conexão)
    con.commit()  # migração com INSERT abre transação; sem isso o banco fica travado para os outros processos
    return con


def _add_column(con: sqlite3.Connection, table: str, column: str, ddl: str) -> None:
    if column not in {r[1] for r in con.execute(f"PRAGMA table_info({table})")}:  # outro processo pode ter migrado
        con.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


def _set_icon_columns(con: sqlite3.Connection) -> None:
    for column, ddl in (("icon", "TEXT"), ("icon_source", "TEXT"), ("tcg_group_id", "INTEGER")):
        _add_column(con, "sets", column, ddl)


def _narrate_steps(con: sqlite3.Connection) -> None:
    """Aberturas de antes da narração: o passo novo aparece como pulado (dá para ligar na página)."""
    con.execute("INSERT OR IGNORE INTO run_steps(run_id, name, status, message)"
                " SELECT id, 'narrate', 'skipped', 'desligada' FROM runs WHERE kind = 'abertura'")


def _posts_per_network(con: sqlite3.Connection) -> None:
    """Os vídeos do YouTube passam para a tabela de posts por rede (YouTube, Instagram, TikTok)."""
    tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    if "youtube_posts" in tables:
        con.execute("INSERT OR IGNORE INTO posts(run_id, network, post_id, url, title, via, variant, privacy, posted_at,"
                    " published_at) SELECT run_id, 'youtube', video_id, 'https://youtu.be/' || video_id, title, via,"
                    " variant, privacy, posted_at, published_at FROM youtube_posts")
    if "youtube_stats" in tables:
        con.execute("INSERT OR IGNORE INTO post_stats(run_id, network, fetched_at, views, likes, comments)"
                    " SELECT run_id, 'youtube', fetched_at, views, likes, comments FROM youtube_stats"
                    " WHERE run_id IN (SELECT run_id FROM posts WHERE network = 'youtube')")
    con.execute("DROP TABLE IF EXISTS youtube_stats")
    con.execute("DROP TABLE IF EXISTS youtube_posts")


def _sealed_trades(con: sqlite3.Connection) -> None:
    """Os selados entram na negociação: o item aponta para o selado e guarda o nome, o set e a foto dele."""
    _add_column(con, "trade_items", "sealed_id", "INTEGER REFERENCES sealed(id) ON DELETE SET NULL")
    for column in ("sealed_name", "sealed_set", "sealed_image"):
        _add_column(con, "trade_items", column, "TEXT")


def _sealed_prices(con: sqlite3.Connection) -> None:
    """O histórico dos selados começa com o que já estava guardado: o preço do dia em que cada um entrou e o da
    última atualização."""
    con.execute("INSERT OR IGNORE INTO sealed_prices(product_id, day, usd) SELECT product_id, substr(added_at, 1, 10),"
                " registered_usd FROM sealed WHERE product_id IS NOT NULL AND registered_usd IS NOT NULL")
    con.execute("INSERT OR REPLACE INTO sealed_prices(product_id, day, usd) SELECT product_id, substr(price_updated_at, 1, 10),"
                " usd FROM sealed WHERE product_id IS NOT NULL AND usd IS NOT NULL AND price_updated_at IS NOT NULL")


def _push(con: sqlite3.Connection) -> None:
    """Os avisos vão para o celular (Web Push): os que já existiam contam como enviados (não chegam atrasados)."""
    _add_column(con, "notifications", "pushed_at", "TEXT")
    con.execute("UPDATE notifications SET pushed_at = created_at WHERE pushed_at IS NULL")


def _pet_talent_tree(con: sqlite3.Connection) -> None:
    """Ajusta a árvore dos ativos e da reserva sem alterar as fichas do salão."""
    from . import pettalents

    rows = con.execute("SELECT id, state FROM pets WHERE retired_at IS NULL"
                       " AND COALESCE(json_extract(state, '$.talent_tree.version'), 0) < ?", (pettalents.TREE_VERSION,)).fetchall()
    for row in rows:
        state = json.loads(row["state"])
        pettalents.migrate(state)
        con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(state), row["id"]))



def _respec_potions(con: sqlite3.Connection) -> None:
    """O refazer da árvore virou o Elixir do esquecimento (14/12/2026, o dono: "mantém 1x pra quem ainda tem eles
    disponível"). A conta com algum bichinho fora do salão que ainda guardava um refazer grátis (o simples de cada um ou o
    completo do reset dos talentos, que a árvore de antes da 4 ainda ia dar) ganha um elixir. Depois, as árvores perdem os
    grátis (`pettalents.migrate`)."""
    if not con.execute("SELECT 1 FROM sqlite_master WHERE name = 'pet_mats'").fetchone():
        return
    owed = set()
    for user_id, raw in con.execute("SELECT user_id, state FROM pets WHERE retired_at IS NULL").fetchall():
        tree = json.loads(raw or "{}").get("talent_tree")
        if not tree or tree.get("version", 0) < 4 or tree.get("free_reset") or tree.get("full_reset"):
            owed.add(user_id)
    for user_id in sorted(owed):
        con.execute("INSERT INTO pet_mats(user_id, key, n) VALUES (?, 'esquecimento', 1)"
                    " ON CONFLICT(user_id, key) DO UPDATE SET n = n + 1", (user_id,))
    _pet_talent_tree(con)


def _unique_gems(con: sqlite3.Connection) -> None:
    """A pedra do lendário (05/12/2026): a de cada único vira o elemento da lore dele (`petgear.unique_gems`)."""
    from . import petgear

    petgear.unique_gems(con)


def _equal_gear(con: sqlite3.Connection) -> None:
    """A troca dos pesos dos itens (04/12/2026): o nível de equilíbrio nos vestidos e o covil aberto até perto do muro."""
    import time

    from . import petgear, petlair

    now = time.time()
    petgear.equalize(con, now)
    petlair.open_to_wall(con, now, petlair.BASE_STEP)  # nos graus de então: a conversão de 08/12 (o esquema 89) vem depois

def _lair_step(con: sqlite3.Connection) -> None:
    """O degrau do covil de 50 para 10 níveis (08/12/2026, `petlair.STEP`): o melhor grau de cada conta, os vencidos na semana
    e os chamados guardados viram o grau do mesmo nível (5 × grau − 4). Ninguém perde nem ganha lugar na escada, e o chefão
    chamado que está no campo segue com a vida dele."""
    import json

    k = 5
    if con.execute("SELECT 1 FROM sqlite_master WHERE name = 'pet_lairs'").fetchone():
        for user_id, boss, best, won in con.execute("SELECT user_id, boss, best, won FROM pet_lairs").fetchall():
            con.execute("UPDATE pet_lairs SET best = ?, won = ? WHERE user_id = ? AND boss = ?",
                        (k * best - (k - 1) if best and best > 0 else best,
                         json.dumps([k * t - (k - 1) for t in json.loads(won or "[]") if t > 0]), user_id, boss))
    cols = {r[1] for r in con.execute("PRAGMA table_info(pet_bosses)")}
    if "tier" in cols:
        con.execute("UPDATE pet_bosses SET tier = ? * tier - ? WHERE tier > 0", (k, k - 1))


def _pet_restage(con: sqlite3.Connection) -> None:
    """As fases mais longas (07/12/2026, jovem 25, adulto 100, veterano 200): os bichinhos vivos são recalculados uma vez."""
    import time

    from . import pet

    pet.restage_all(con, time.time())


MIGRATIONS = {
    3: lambda con: _add_column(con, "runs", "kind", "TEXT NOT NULL DEFAULT 'abertura'"),
    4: _set_icon_columns,
    5: _narrate_steps,
    6: _posts_per_network,
    7: lambda con: _add_column(con, "posts", "scheduled_at", "TEXT"),
    8: lambda con: _value_history(con),
    9: lambda con: _sealed_origin(con),
    10: lambda con: _add_column(con, "sealed", "opened", "INTEGER NOT NULL DEFAULT 0"),
    11: lambda con: _accounts(con),
    12: lambda con: _games(con),
    13: lambda con: _plans(con),
    14: lambda con: _profiles(con),
    15: lambda con: _add_column(con, "jobs", "params", "TEXT"),  # a fila das sincronizações de sets
    16: lambda con: _add_column(con, "users", "prefs", "TEXT"),  # a nova pipeline começa com as opções da última
    17: lambda con: _collection_edits(con),
    18: lambda con: _add_column(con, "collection", "trade_id", "INTEGER"),  # as tabelas da negociação nascem pelo SCHEMA
    19: lambda con: _add_column(con, "shares", "user_id", "INTEGER REFERENCES users(id) ON DELETE CASCADE"),
    20: _sealed_trades,
    21: lambda con: None,  # os avisos (notifications) nascem pelo SCHEMA
    22: _push,
    23: lambda con: _add_column(con, "users", "photo", "TEXT"),
    24: lambda con: _sealed_prices(con),  # a tabela nasce pelo SCHEMA; aqui entram os preços que já se sabia
    25: lambda con: _add_column(con, "collection", "tradable", "INTEGER"),  # as listas nascem pelo SCHEMA
    26: lambda con: _list_modes(con),
    27: lambda con: _close_live_lists(con),
    42: lambda con: _add_column(con, "runs", "queue_pos", "REAL"),  # a ordem da fila escolhida no Admin → Fila
    41: lambda con: _add_column(con, "run_steps", "parts", "TEXT"),  # as etapas de dentro do passo, cada uma com a barra dela
    40: lambda con: _add_column(con, "collection", "video_end", "REAL"),  # o fim do trecho da carta no vídeo (o exemplar mostra início e fim)
    39: lambda con: _add_column(con, "sets", "printed_size", "INTEGER"),  # o "235/261" do rodapé (o próximo sync de Magic preenche)
    38: lambda con: _add_column(con, "trade_items", "received_copy", "INTEGER REFERENCES collection(id) ON DELETE SET NULL"),
    37: lambda con: con.execute("INSERT OR IGNORE INTO copy_lists(collection_id, list_id, pin)"
                                " SELECT id, list_pin, 1 FROM collection WHERE list_pin IS NOT NULL"),  # a tabela nasce pelo SCHEMA
    36: lambda con: _add_column(con, "collection", "list_pin", "INTEGER REFERENCES lists(id) ON DELETE SET NULL"),  # fixar o exemplar numa lista
    35: lambda con: None,  # a mídia dos exemplares (copy_media) nasce pelo SCHEMA
    34: lambda con: (_add_column(con, "collection", "condition", "TEXT"), _add_column(con, "collection", "condition_by", "TEXT"),
                     _add_column(con, "trade_items", "condition", "TEXT")),  # o estado de conservação de cada exemplar
    33: lambda con: _add_column(con, "collection", "crop", "TEXT"),  # o recorte vem do scan (`collection.backfill_crops` preenche as cópias de antes)
    32: lambda con: con.execute("CREATE TABLE IF NOT EXISTS run_lists (run_id INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,"
                                " list_id INTEGER NOT NULL REFERENCES lists(id) ON DELETE CASCADE, card_id TEXT NOT NULL,"
                                " qty INTEGER NOT NULL, PRIMARY KEY (run_id, list_id, card_id))"),  # o que cada pipeline pôs nas listas
    31: lambda con: con.execute("CREATE TABLE IF NOT EXISTS list_side (list_id INTEGER NOT NULL REFERENCES lists(id) ON DELETE CASCADE,"
                                " card_id TEXT NOT NULL, qty INTEGER NOT NULL DEFAULT 1, PRIMARY KEY (list_id, card_id))"),  # o sideboard dos decks de Magic
    30: lambda con: (_add_column(con, "lists", "tradable", "INTEGER NOT NULL DEFAULT 0"), con.execute("UPDATE lists SET tradable = 1")),  # as de hoje ficam livres para troca
    29: lambda con: (_add_column(con, "users", "last_seen", "TEXT"), _add_column(con, "users", "name_edited", "INTEGER NOT NULL DEFAULT 0"),
                     con.execute("UPDATE users SET last_seen = last_login WHERE last_seen IS NULL")),
    28: lambda con: con.execute("UPDATE users SET public = 1"),  # o perfil passa a nascer público, e os de hoje também
    43: lambda con: _social(con),  # seguir, o feed e os rankings (as tabelas nascem pelo SCHEMA)
    44: lambda con: con.execute("UPDATE users SET ranked = 1"),  # aparecer nos rankings passa a vir ligado (pedido do dono)
    45: lambda con: None,  # os comentários do feed (comments) nascem pelo SCHEMA
    46: lambda con: _card_finishes(con),
    47: lambda con: None,  # os lugares das cartas (storages, storage_copies) nascem pelo SCHEMA
    48: lambda con: (_add_column(con, "lists", "format", "TEXT"), _add_column(con, "lists", "featured", "TEXT")),  # o Coconut
    49: lambda con: None,  # o bichinho (pets, pet_events, pet_battles) nasce pelo SCHEMA
    50: lambda con: _add_column(con, "pets", "place", "TEXT NOT NULL DEFAULT 'rancho'"),  # os lugares do bichinho
    51: lambda con: None,  # o baú de equipamentos (pet_gear) nasce pelo SCHEMA
    52: lambda con: None,  # a defesa dos lugares (pet_defense, pet_assists) nasce pelo SCHEMA
    53: lambda con: _pulls(con),  # o gacha: a reserva (pets.stash) e as pipelines que já viraram monstrinho
    54: lambda con: None,  # o visual comprado (pet_looks) nasce pelo SCHEMA
    55: lambda con: None,  # os chefões de evento (pet_bosses, pet_boss_hits) nascem pelo SCHEMA
    56: lambda con: None,  # os itens do rancho (pet_decor) nascem pelo SCHEMA
    57: lambda con: (_add_column(con, "pet_gear", "effect", "TEXT"),  # o efeito gravado e o refino da forja; pet_mats nasce pelo SCHEMA
                     _add_column(con, "pet_gear", "refine", "INTEGER NOT NULL DEFAULT 0")),
    58: lambda con: _add_column(con, "pet_bosses", "peak", "REAL"),  # o covil (pet_lairs) nasce pelo SCHEMA
    59: lambda con: _add_column(con, "pet_defense", "season", "INTEGER NOT NULL DEFAULT 0"),  # as temporadas (pet_seasons nasce pelo SCHEMA)
    60: lambda con: None,  # a caixa de sugestões (ideas, idea_votes) nasce pelo SCHEMA
    61: lambda con: _purse(con),  # o bolso é da conta (pet_purse nasce pelo SCHEMA)
    62: lambda con: None,  # o fluxo da economia (pet_flow nasce pelo SCHEMA)
    63: lambda con: _lair_call(con),  # o covil vira o chamado do chefão (sugestão #14): os graus novos
    64: lambda con: (_add_column(con, "pet_bosses", "phase_n", "INTEGER"), _add_column(con, "pet_bosses", "phase_at", "REAL")),  # as fases da Carta Primeira
    65: lambda con: None,  # os baús do lugar (pet_chests nasce pelo SCHEMA)
    67: lambda con: _add_column(con, "pet_bosses", "sync_v", "INTEGER NOT NULL DEFAULT 0"),
    66: lambda con: None,  # versão reservada para as métricas do bichinho
    68: lambda con: None,  # as métricas do bichinho (pet_stats, pet_fights nascem pelo SCHEMA)
    69: lambda con: _add_column(con, "pet_defense", "milestones", "TEXT NOT NULL DEFAULT '[]'"),
    70: _pet_talent_tree,
    71: _pet_talent_tree,
    72: _pet_talent_tree,
    73: lambda con: None,  # a Reunião dos Filhos (pet_reunion nasce pelo SCHEMA)
    74: lambda con: (_add_column(con, "pet_reunion", "seen", "TEXT"),
                     _add_column(con, "pet_reunion", "legend", "INTEGER NOT NULL DEFAULT 0")),  # a presença nas quedas e o lendário
    75: lambda con: None,  # os ovos guardados e a chocadeira do rancho (pet_eggs nasce pelo SCHEMA)
    76: _pet_talent_tree,  # o refazer completo grátis (pettalents.TREE_VERSION 4)
    77: _equal_gear,  # os seis tipos de item com peso igual (petgear.WEIGHT) e o covil aberto até perto do muro
    78: lambda con: None,  # os tokens de acesso (api_tokens nasce pelo SCHEMA)
    79: lambda con: _add_column(con, "pet_events", "via", "TEXT"),  # a linha do diário que veio de uma ação por token
    80: lambda con: _add_column(con, "pet_events", "data", "TEXT"),  # os números do boletim da hora (petreport)
    81: _unique_gems,  # a pedra do lendário manda na ressonância: a de cada único vira o elemento da lore dele
    82: lambda con: None,  # a luta ao vivo (pet_live nasce pelo SCHEMA)
    83: lambda con: None,  # o chat (pet_chat nasce pelo SCHEMA)
    84: lambda con: _add_column(con, "pet_chat", "speaker", "TEXT"),
    85: lambda con: _add_column(con, "pet_reunion", "combat", "TEXT"),
    86: lambda con: _add_column(con, "pet_gear", "quality", "TEXT"),  # a qualidade dos atributos do lendário (NULL: 50 em todos)
    87: lambda con: None,  # as sessões manuais de chefão (pet_sessions nasce pelo SCHEMA)
    88: _pet_restage,  # as fases mais longas: os vivos voltam à fase do nível deles
    89: _lair_step,  # o degrau do covil de 50 para 10 níveis: o grau guardado vira o do mesmo nível
    90: lambda con: None,  # as métricas do equilíbrio (pet_rounds e pet_snapshots nascem pelo SCHEMA)
    91: lambda con: (_add_column(con, "pet_bosses", "heads", "TEXT"), _add_column(con, "pet_eggs", "warm", "INTEGER"),
                     _add_column(con, "pet_reunion", "queen_egg", "INTEGER NOT NULL DEFAULT 0")),  # a Rainha na Reunião (a fase 2)
    92: lambda con: _add_column(con, "pet_sessions", "queen", "INTEGER NOT NULL DEFAULT 1"),
    93: lambda con: _add_column(con, "pet_bosses", "open_at", "REAL"),  # a cabeça nova da Rainha: quando ela cansou
    94: _respec_potions,  # o refazer da árvore vira o Elixir do esquecimento: um na conta de quem guardava um grátis
    95: lambda con: None,  # as tabelas da Ruptura nascem pelo SCHEMA
    96: lambda con: None,  # pet_moments (a resposta única de cada Momento Formador) nasce pelo SCHEMA
    97: lambda con: _add_column(con, "pet_gear", "fails", "TEXT"),  # a garantia do refino; pet_forge nasce pelo SCHEMA
}
OWNED = ("runs", "collection", "sealed", "jobs", "lists", "storages")  # tabelas com dono (user_id)


def _lair_call(con: sqlite3.Connection) -> None:
    """O covil como o chefão de evento (23/11/2026, a sugestão #14): o chefão chamado é uma linha de `pet_bosses` com a conta,
    o grau e a hora. Os graus mudaram de nível (o I era o 20 e o X o 650; agora o I é o 600, de 50 em 50, sem fim): cada
    conta guarda o grau novo mais alto que não passa do nível que já tinha vencido (o X de antes vira o II), e a semana recomeça."""
    for col in ("owner", "tier"):
        _add_column(con, "pet_bosses", col, "INTEGER")
    for col in ("t0", "t1"):
        _add_column(con, "pet_bosses", col, "REAL")
    old = (0, 20, 50, 90, 140, 200, 270, 350, 440, 540, 650)
    if con.execute("SELECT 1 FROM sqlite_master WHERE name = 'pet_lairs'").fetchone():
        for r in con.execute("SELECT user_id, boss, best FROM pet_lairs").fetchall():
            lv = old[min(max(r[2], 0), 10)]
            best = 0 if lv < 600 else 1 + (lv - 600) // 50
            con.execute("UPDATE pet_lairs SET best = ?, won = '[]', week = NULL WHERE user_id = ? AND boss = ?", (best, r[0], r[1]))


def _purse(con: sqlite3.Connection) -> None:
    """O bolso passou a ser da conta: as moedas e as comidas de todos os bichinhos da conta (a reserva, os moradores, o
    salão) se somam uma vez no ativo, ou no bolso da conta se não há ativo. Os outros ficam sem bolso."""
    import json
    rows: dict[int, list] = {}
    for r in con.execute("SELECT id, user_id, state, retired_at, stash FROM pets ORDER BY id").fetchall():
        rows.setdefault(r["user_id"], []).append(r)
    for uid, pets in rows.items():
        coins, items, target = 0, {}, None
        for r in pets:
            st = json.loads(r["state"])
            coins += int(st.get("coins") or 0)
            for k, n in (st.get("items") or {}).items():
                items[k] = items.get(k, 0) + n
            if r["retired_at"] is None and r["stash"] is None:
                target = r["id"]
        for r in pets:
            st = json.loads(r["state"])
            if r["id"] == target:
                st["coins"], st["items"] = coins, {k: n for k, n in items.items() if n}
            else:
                st["coins"], st["items"] = 0, {}
            con.execute("UPDATE pets SET state = ? WHERE id = ?", (json.dumps(st), r["id"]))
        if target is None and (coins or items):
            con.execute("INSERT OR REPLACE INTO pet_purse(user_id, coins, items) VALUES (?, ?, ?)",
                        (uid, coins, json.dumps({k: n for k, n in items.items() if n})))


def _pulls(con: sqlite3.Connection) -> None:
    """O gacha chegou: a coluna da reserva e, para cada bichinho que já nasceu de uma pipeline, a pipeline gasta (as
    cartas dela não ficam travadas, porque ninguém as escolheu)."""
    _add_column(con, "pets", "stash", "TEXT")
    con.execute("INSERT OR IGNORE INTO pet_pulls(run_id, user_id, pet_id, at) SELECT run_id, user_id, id, born_at FROM pets"
                " WHERE run_id IS NOT NULL")


def _social(con: sqlite3.Connection) -> None:
    """Seguir, o feed e os rankings: a chave de aparecer nos rankings e os cards do que já aconteceu."""
    from . import feed

    _add_column(con, "users", "ranked", "INTEGER NOT NULL DEFAULT 0")
    feed.backfill(con)


def _list_modes(con: sqlite3.Connection) -> None:
    """A lista viva ou fechada, compartilhada ou exclusiva, e a ordem delas. A que já seguia um filtro fica viva; todas
    continuam compartilhadas (como eram), na ordem em que foram criadas."""
    _add_column(con, "lists", "live", "INTEGER NOT NULL DEFAULT 0")
    _add_column(con, "lists", "exclusive", "INTEGER NOT NULL DEFAULT 0")
    _add_column(con, "lists", "position", "INTEGER")
    con.execute("UPDATE lists SET live = 1 WHERE rule IS NOT NULL")
    con.execute("UPDATE lists SET position = id WHERE position IS NULL")


def _close_live_lists(con: sqlite3.Connection) -> None:
    """A lista viva sai, por enquanto, e a lista passa a ter a visibilidade da conta. A viva vira fechada com as
    cartas de agora (as que o filtro pegava ficam, à mão), e a privada passa a aparecer para quem vê a coleção."""
    from . import lists  # lists usa o db: aqui dentro, sem import circular
    for lst in con.execute("SELECT * FROM lists WHERE rule IS NOT NULL").fetchall():
        now = lists.members(con, lst)
        con.execute("DELETE FROM list_cards WHERE list_id = ?", (lst["id"],))
        con.executemany("INSERT INTO list_cards(list_id, card_id, qty) VALUES (?, ?, ?)",
                        [(lst["id"], cid, qty) for cid, qty in now.items()])
    con.execute("UPDATE lists SET rule = NULL, live = 0, public = 1")


def _collection_edits(con: sqlite3.Connection) -> None:
    """A coleção editável: a cópia de uma pipeline guarda a carta do scan e se foi corrigida na coleção (a tabela
    `collection_out` nasce pelo SCHEMA)."""
    _add_column(con, "collection", "scan_uid", "TEXT")
    _add_column(con, "collection", "edited_at", "TEXT")


def now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def upsert_set(con: sqlite3.Connection, s: dict) -> None:
    """Um set de qualquer jogo; o que a fonte não informa desta vez (sigla, nome em português...) fica como estava."""
    con.execute(
        "INSERT INTO sets(code, id, name, released_at, game, booster, name_pt, abbr, symbol, card_count, printed_size)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(code) DO UPDATE SET id=excluded.id, name=excluded.name,"
        " released_at=COALESCE(excluded.released_at, released_at), game=excluded.game,"
        " booster=COALESCE(excluded.booster, booster), name_pt=COALESCE(excluded.name_pt, name_pt),"
        " abbr=COALESCE(excluded.abbr, abbr), symbol=COALESCE(excluded.symbol, symbol),"
        " card_count=COALESCE(excluded.card_count, card_count), printed_size=COALESCE(excluded.printed_size, printed_size)",
        (s["code"], s["id"], s["name"], s.get("released_at"), s.get("game", "lorcana"),
         None if s.get("booster") is None else int(s["booster"]), s.get("name_pt"), s.get("abbr"), s.get("symbol"),
         s.get("card_count"), s.get("printed_size")),
    )


CARD_COLUMNS = ("id", "game", "set_code", "number", "sort_number", "name", "name_pt", "version", "rarity", "ink", "type",
                "cost", "image_small", "image_normal", "image_large", "image_pt", "tcgplayer_url", "usd", "usd_foil", "raw", "finish")
KEEP_IF_MISSING = ("name_pt", "image_pt", "finish")  # uma atualização só de preços não traz a impressão em português


def upsert_card_rows(con: sqlite3.Connection, rows: list[dict], fetched_at: str) -> None:
    """Cartas já no formato da tabela (as fontes de Magic e Pokémon montam assim), com o preço do dia no histórico."""
    day = fetched_at[:10]
    names = ", ".join(CARD_COLUMNS)
    updates = ", ".join(f"{c}=COALESCE(excluded.{c}, {c})" if c in KEEP_IF_MISSING else f"{c}=excluded.{c}"
                        for c in CARD_COLUMNS[1:])
    sql = (f"INSERT INTO cards({names}, prices_updated_at) VALUES ({', '.join('?' * (len(CARD_COLUMNS) + 1))})"
           f" ON CONFLICT(id) DO UPDATE SET {updates}, prices_updated_at=excluded.prices_updated_at")
    for r in rows:
        r = {**r, "finish": finish_of(r)}
        con.execute(sql, [r.get(c) for c in CARD_COLUMNS] + [fetched_at])
        con.execute("INSERT OR REPLACE INTO price_history(card_id, day, usd, usd_foil) VALUES (?, ?, ?, ?)",
                    (r["id"], day, r.get("usd"), r.get("usd_foil")))


def lorcast_row(c: dict) -> dict:
    """Uma carta do Lorcast no formato da tabela."""
    prices = c.get("prices") or {}
    images = (c.get("image_uris") or {}).get("digital") or {}
    number = str(c["collector_number"])
    m = re.match(r"\d+", number)
    return {
        "id": c["id"], "game": "lorcana", "set_code": c["set"]["code"], "number": number,
        "sort_number": int(m.group()) if m else None, "name": c["name"], "version": c.get("version"),
        "rarity": c.get("rarity"), "ink": c.get("ink") or "/".join(c.get("inks") or []) or None,
        "type": " · ".join(c.get("type") or []), "cost": c.get("cost"), "image_small": images.get("small"),
        "image_normal": images.get("normal"), "image_large": images.get("large"),
        "tcgplayer_url": (c.get("purchase_uris") or {}).get("tcgplayer"),
        "usd": prices.get("usd"), "usd_foil": prices.get("usd_foil"), "raw": json.dumps(c),
    }


def upsert_cards(con: sqlite3.Connection, cards: list[dict], fetched_at: str) -> None:
    """Cartas do Lorcast (Lorcana)."""
    upsert_card_rows(con, [lorcast_row(c) for c in cards], fetched_at)


FINISHES = ("both", "foil", "normal", "holo")


def finish_of(card) -> str | None:
    """Os acabamentos que a impressão tem, pelo que a fonte do catálogo informa: "foil" (só sai foil; no Pokémon, só reverse
    holo), "normal" (nunca sai foil), "holo" (Pokémon que só sai holo: o brilho é da carta, e ela não tem reverse) ou "both".
    O Lorcana não informa: só a raridade que sai apenas foil (`Game.foil_only`); o resto tem as duas. Sem informação, None."""
    from .games import get as game_of

    keys = card.keys()
    if "rarity" in keys and card["rarity"] in game_of(card["game"]).foil_only:
        return "foil"
    raw = json.loads(card["raw"]) if "raw" in keys and card["raw"] else {}
    if card["game"] == "magic":  # o Scryfall: nonfoil, foil e etched (o etched é foil)
        kinds = set(raw.get("finishes") or [])
        if not kinds:
            return None
        return ("both" if len(kinds) > 1 else "normal") if "nonfoil" in kinds else "foil"
    if card["game"] == "pokemon":  # o TCGdex: normal, holo e reverse (o "foil" do Pokémon é o reverse holo)
        kinds = raw.get("variants")
        if not kinds:
            return None
        if kinds.get("reverse"):
            return "both" if kinds.get("normal") or kinds.get("holo") else "foil"
        return "holo" if kinds.get("holo") and not kinds.get("normal") else "normal"
    return "both"


def finish(card) -> str | None:
    """O acabamento da impressão (a coluna; a carta montada à mão, sem ela, pela mesma conta)."""
    keys = card.keys()
    if "finish" in keys and card["finish"] is not None:
        return card["finish"]
    return finish_of(card) if {"game", "rarity"} <= set(keys) else None


def always_foil(card) -> bool:
    return finish(card) == "foil"


def never_foil(card) -> bool:
    return finish(card) in ("normal", "holo")


def valid_foil(card, foil: bool) -> bool:
    """O acabamento que a impressão pode ter: a que só existe foil é foil, a que nunca é foil não é, e as outras ficam."""
    return True if always_foil(card) else False if never_foil(card) else bool(foil)


def foil_reason(card) -> str:
    """Por que a carta que só sai foil entrou foil: a raridade (Lorcana) ou o catálogo (a impressão só existe assim)."""
    from .games import get as game_of

    return "raridade" if card["rarity"] in game_of(card["game"]).foil_only else "catálogo"


def card(con: sqlite3.Connection, card_id: str) -> sqlite3.Row | None:
    return con.execute("SELECT * FROM cards WHERE id = ?", (card_id,)).fetchone()


def cards_in_set(con: sqlite3.Connection, set_code: str) -> list[sqlite3.Row]:
    return con.execute(
        "SELECT * FROM cards WHERE set_code = ? ORDER BY sort_number, number", (set_code,)
    ).fetchall()


def resolve_card(con: sqlite3.Connection, ref: str) -> sqlite3.Row:
    """Acha uma carta por `SET/NUM` (ex.: `1/169`), id do Lorcast ou nome (`Scar - Fiery Usurper`)."""
    ref = ref.strip()
    if ref.startswith("crd_"):
        row = card(con, ref)
        if row:
            return row
    m = re.fullmatch(r"([A-Za-z0-9.-]+?)\s*/\s*(\w+)", ref) or re.fullmatch(r"([A-Za-z0-9]+)\s*-\s*(\w+)", ref)
    if m:
        code, number = m.groups()
        for candidate in (code, f"mtg-{code.lower()}", f"pkm-{code}"):  # o código como o jogo escreve (FRA, sv01)
            row = con.execute("SELECT * FROM cards WHERE set_code = ? COLLATE NOCASE AND (number = ? OR"
                              " ltrim(number, '0') = ltrim(?, '0'))", (candidate, number, number)).fetchone()
            if row:
                return row
    name, _, version = (p.strip() for p in ref.partition(" - "))
    rows = con.execute(
        "SELECT * FROM cards WHERE name LIKE ? AND (? = '' OR version LIKE ?) ORDER BY set_code, sort_number",
        (f"%{name}%", version, f"%{version}%"),
    ).fetchall()
    if len(rows) == 1:
        return rows[0]
    if not rows:
        raise SystemExit(f"Nenhuma carta encontrada para {ref!r}.")
    options = "\n".join(f"  {r['set_code']}/{r['number']}  {display_name(r)}" for r in rows[:15])
    raise SystemExit(f"{ref!r} é ambíguo; use SET/NÚMERO. Candidatas:\n{options}")


def search_cards(con: sqlite3.Connection, query: str, game: str, limit: int = 40) -> list[sqlite3.Row]:
    """Cartas do catálogo de um jogo por nome (em inglês ou português), subtítulo ou `SET/NÚMERO`."""
    query = query.strip()
    m = re.fullmatch(r"([A-Za-z0-9.-]+?)\s*[/-]\s*(\w+)", query)
    if m:
        code, number = m.groups()
        rows = con.execute(
            "SELECT * FROM cards WHERE game = ? AND set_code COLLATE NOCASE IN (?, ?, ?)"
            " AND (number = ? OR ltrim(number, '0') = ltrim(?, '0')) ORDER BY set_code LIMIT ?",
            (game, code, f"mtg-{code.lower()}", f"pkm-{code}", number, number, limit)).fetchall()
        if rows:
            return rows
    words = query.split()
    if not words:
        return []
    where = " AND ".join("(name LIKE ? OR name_pt LIKE ? OR version LIKE ?)" for _ in words)
    return con.execute(
        f"SELECT * FROM cards WHERE game = ? AND {where} ORDER BY name, version, set_code, sort_number LIMIT ?",
        (game, *[f"%{w}%" for w in words for _ in range(3)], limit)).fetchall()


def display_name(row: sqlite3.Row | dict) -> str:
    return f"{row['name']} - {row['version']}" if row["version"] else row["name"]


def price_series(con: sqlite3.Connection, card_id: str, foil: bool) -> list[dict]:
    """O preço de mercado da carta em cada dia em que os preços foram coletados, com o de agora no fim (o dia de hoje
    fica com o atual). Sem o preço do acabamento, vale o do outro, como em `price_on`."""
    cols = ("usd_foil", "usd") if foil else ("usd", "usd_foil")
    out = {r["day"]: r[cols[0]] if r[cols[0]] is not None else r[cols[1]] for r in con.execute(
        "SELECT day, usd, usd_foil FROM price_history WHERE card_id = ? AND COALESCE(usd, usd_foil) IS NOT NULL"
        " ORDER BY day", (card_id,))}
    current = card(con, card_id)
    if current is not None and price_usd(current, foil) is not None:
        out[now()[:10]] = price_usd(current, foil)
    return [{"day": d, "usd": v} for d, v in sorted(out.items())]


def price_on(con: sqlite3.Connection, card_id: str, foil: bool, day: str) -> float | None:
    """Preço de mercado num dia: o último conhecido até ele; senão o primeiro depois; senão o atual."""
    cols = ("usd_foil", "usd") if foil else ("usd", "usd_foil")
    queries = (
        "SELECT usd, usd_foil FROM price_history WHERE card_id = ? AND day <= ?"
        " AND COALESCE(usd, usd_foil) IS NOT NULL ORDER BY day DESC LIMIT 1",
        "SELECT usd, usd_foil FROM price_history WHERE card_id = ? AND day > ?"
        " AND COALESCE(usd, usd_foil) IS NOT NULL ORDER BY day LIMIT 1",
    )
    for q in queries:
        row = con.execute(q, (card_id, day)).fetchone()
        if row:
            return row[cols[0]] if row[cols[0]] is not None else row[cols[1]]
    current = card(con, card_id)
    return price_usd(current, foil) if current else None


# O estado de conservação, na escala do TCGplayer (de onde vem o preço de mercado, que é o da carta quase nova), e quanto
# do mercado o exemplar vale nele. Os fatores são uma estimativa: o exemplar sem estado vale como NM, então nenhum valor
# muda até a pessoa dizer o estado.
CONDITIONS = {"NM": 1.0, "LP": 0.85, "MP": 0.70, "HP": 0.50, "DMG": 0.35}
CONDITION_LABELS = {"NM": "Quase nova", "LP": "Pouco usada", "MP": "Usada", "HP": "Muito usada", "DMG": "Danificada"}


def condition_factor(condition: str | None) -> float:
    return CONDITIONS.get(condition or "NM", 1.0)


def price_usd(row: sqlite3.Row | dict, foil: bool) -> float | None:
    """Preço de mercado; foil sem cotação própria cai no preço normal (e vice-versa)."""
    if foil:
        return row["usd_foil"] if row["usd_foil"] is not None else row["usd"]
    return row["usd"] if row["usd"] is not None else row["usd_foil"]


def record_value(con: sqlite3.Connection, user_id: int | None = None) -> None:
    """Grava o valor da coleção de hoje pelos preços atuais, por jogo (um ponto por dia: a última gravação do dia vale).

    Chamado quando os preços mudam (atualizar preços, sincronizar: aí sem `user_id`, para todos) e quando a coleção
    de alguém muda (pipeline registrada ou excluída, carta avulsa, selado), para o último ponto do gráfico ser o
    valor que as Estatísticas mostram. Um jogo que a pessoa nunca usou não ganha pontos zerados."""
    from . import feed
    from .games import GAMES

    users = [user_id] if user_id is not None else [r[0] for r in con.execute("SELECT id FROM users")]
    for uid in users:
        for game in GAMES:
            cards_usd, sealed, n = collection_value(con, uid, game)
            if not n and sealed is None and con.execute("SELECT 1 FROM user_values WHERE user_id = ? AND game = ?",
                                                        (uid, game)).fetchone() is None:
                continue
            with con:
                con.execute("INSERT INTO user_values(user_id, game, day, cards_usd, sealed_usd, cards, recorded_at)"
                            " VALUES (?, ?, ?, ?, ?, ?, ?) ON CONFLICT(user_id, game, day) DO UPDATE SET"
                            " cards_usd = excluded.cards_usd, sealed_usd = excluded.sealed_usd, cards = excluded.cards,"
                            " recorded_at = excluded.recorded_at", (uid, game, now()[:10], cards_usd, sealed, n, now()))
            feed.value_milestones(con, uid, game)  # passou de um número redondo: um card no feed
    if user_id is not None:  # a coleção mudou (não só os preços): as listas podem ter avançado
        feed.check_lists(con, user_id)


def _sealed_origin(con: sqlite3.Connection) -> None:
    """Selados de antes: o valor de registro é o preço de mercado que eles tinham."""
    _add_column(con, "sealed", "registered_usd", "REAL")
    _add_column(con, "sealed", "run_id", "INTEGER REFERENCES runs(id) ON DELETE CASCADE")
    con.execute("UPDATE sealed SET registered_usd = usd WHERE registered_usd IS NULL")


def collection_value(con: sqlite3.Connection, user_id: int, game: str = "lorcana") -> tuple[float, float | None, int]:
    """(cartas pelo preço de mercado atual, no estado de cada exemplar; selados ou None; quantas cartas) da coleção do
    usuário num jogo."""
    rows = con.execute("SELECT c.foil, c.condition, k.usd, k.usd_foil FROM collection c JOIN cards k ON k.id = c.card_id"
                       " WHERE c.user_id = ? AND k.game = ?", (user_id, game)).fetchall()
    sealed = con.execute("SELECT SUM((x.qty - x.opened) * x.usd) FROM sealed x JOIN sets s ON s.code = x.set_code"
                         " WHERE x.usd IS NOT NULL AND x.qty > x.opened AND x.user_id = ? AND s.game = ?",
                         (user_id, game)).fetchone()[0]
    return sum((price_usd(r, bool(r["foil"])) or 0) * condition_factor(r["condition"]) for r in rows), sealed, len(rows)


def _card_finishes(con: sqlite3.Connection) -> None:
    """Os acabamentos de cada impressão, tirados do que a fonte já tinha trazido (`raw`)."""
    _add_column(con, "cards", "finish", "TEXT")
    rows = con.execute("SELECT id, game, rarity, raw FROM cards").fetchall()
    con.executemany("UPDATE cards SET finish = ? WHERE id = ?", [(finish_of(r), r["id"]) for r in rows])


def _games(con: sqlite3.Connection) -> None:
    """Magic e Pokémon: sets, cartas e pipelines ganham o jogo (o que já existe é Lorcana), a cópia ganha o idioma e
    o histórico de valor passa a ser por jogo."""
    for table, column, ddl in (
        ("sets", "game", "TEXT NOT NULL DEFAULT 'lorcana'"), ("sets", "booster", "INTEGER"), ("sets", "name_pt", "TEXT"),
        ("sets", "abbr", "TEXT"), ("sets", "symbol", "TEXT"), ("sets", "card_count", "INTEGER"),
        ("cards", "game", "TEXT NOT NULL DEFAULT 'lorcana'"), ("cards", "name_pt", "TEXT"), ("cards", "image_pt", "TEXT"),
        ("collection", "lang", "TEXT"), ("runs", "game", "TEXT NOT NULL DEFAULT 'lorcana'"),
    ):
        _add_column(con, table, column, ddl)
    con.execute("UPDATE sets SET booster = (code GLOB '[0-9]*' AND code NOT GLOB '*[^0-9]*'), abbr = code"
                " WHERE game = 'lorcana' AND booster IS NULL")
    if "game" not in {r[1] for r in con.execute("PRAGMA table_info(user_values)")}:
        con.execute("ALTER TABLE user_values RENAME TO user_values_old")
        con.execute("""CREATE TABLE user_values (
            user_id INTEGER NOT NULL, game TEXT NOT NULL DEFAULT 'lorcana', day TEXT NOT NULL, cards_usd REAL NOT NULL,
            sealed_usd REAL, cards INTEGER NOT NULL, recorded_at TEXT NOT NULL, PRIMARY KEY (user_id, game, day))""")
        con.execute("INSERT INTO user_values(user_id, game, day, cards_usd, sealed_usd, cards, recorded_at)"
                    " SELECT user_id, 'lorcana', day, cards_usd, sealed_usd, cards, recorded_at FROM user_values_old")
        con.execute("DROP TABLE user_values_old")


def _accounts(con: sqlite3.Connection) -> None:
    """Contas: cada tabela de dados ganha o dono (os dados de antes ficam com o administrador quando ele existir) e
    o histórico de valor passa a ser por usuário."""
    for table in OWNED:
        _add_column(con, table, "user_id", "INTEGER")
    tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    if "value_history" in tables:
        con.execute("INSERT OR IGNORE INTO user_values(user_id, day, cards_usd, sealed_usd, cards, recorded_at)"
                    " SELECT 0, day, cards_usd, sealed_usd, cards, recorded_at FROM value_history")
        con.execute("DROP TABLE value_history")


def _value_history(con: sqlite3.Connection) -> None:
    """Os dias de antes do gráfico: o valor das cartas que já estavam na coleção pelo preço de cada dia guardado."""
    rows = con.execute("SELECT card_id, foil, added_at FROM collection").fetchall()
    for (day,) in con.execute("SELECT DISTINCT day FROM price_history WHERE day <= ? ORDER BY day", (now()[:10],)).fetchall():
        owned = [r for r in rows if (r["added_at"] or "")[:10] <= day]
        if owned:  # user_id 0: de antes das contas (fica com o administrador)
            con.execute("INSERT OR IGNORE INTO user_values(user_id, day, cards_usd, cards, recorded_at) VALUES (0, ?, ?, ?, ?)",
                        (day, sum(price_on(con, r["card_id"], bool(r["foil"]), day) or 0 for r in owned), len(owned), now()))


def _plans(con: sqlite3.Connection) -> None:
    """Planos: cada conta tem um (grátis, por padrão), e a pipeline guarda quando entrou na fila (o limite do dia conta
    por ela); as de antes já estavam na fila quando foram criadas."""
    _add_column(con, "users", "plan", "TEXT NOT NULL DEFAULT 'free'")
    _add_column(con, "runs", "released_at", "TEXT")
    if "created_at" in {r[1] for r in con.execute("PRAGMA table_info(runs)")}:
        con.execute("UPDATE runs SET released_at = created_at WHERE released_at IS NULL AND status != 'held'")


def _profiles(con: sqlite3.Connection) -> None:
    """Perfis: cada conta ganha um endereço (o primeiro nome, nunca o e-mail) e começa privada."""
    from .auth import make_handle

    _add_column(con, "users", "handle", "TEXT")
    _add_column(con, "users", "public", "INTEGER NOT NULL DEFAULT 0")
    for uid, name in con.execute("SELECT id, name FROM users WHERE handle IS NULL ORDER BY id").fetchall():
        con.execute("UPDATE users SET handle = ? WHERE id = ?", (make_handle(con, name), uid))
