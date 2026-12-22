"""A arena: o lugar do mapa onde as lutas acontecem, em tempo real, como a defesa dos lugares.

- **Quem luta:** quem desafia vai para a arena, e quem foi desafiado é chamado para lá. Os outros bichinhos acordados que
  estão na arena (das contas que quem desafiou pode ver) entram também, até `MAX`: é todo mundo contra todo mundo.
- **As alianças mudam a cada luta** (`pacts`, 19/11/2026, o dono: "quero duelos dinâmicos"): cada dupla tira a sorte, e
  a chance sai da personalidade (o carinhoso se junta, o valente prefere sozinho), do laço, dos rivais e da última luta
  (quem se aliou da última vez quase nunca repete). A aliança é de dois, só com três ou mais na areia, e o filhote luta
  sozinho. Quem desafiou e quem foi desafiado nunca ficam juntos.
- **Até sobrar um** (`last`): quando só sobram aliados, a aliança se desfaz e o pau come. Na arena contínua, enquanto
  quem cai ainda volta, os times se refazem (`regroup`, 01/12/2026): nunca fica só um time em pé. No fim do tempo, a areia
  fecha (`CLOSE`): ela aperta todos para o meio e machuca um pouco a cada segundo, até sobrar um, o campeão.
- **O campo:** a areia é um plano de `FIELD` (100 de largura, 30 de fundo, na mesma medida do caminho da defesa). Cada um
  começa num ponto em volta e anda; a luta corre em passos de `DT` segundos, até `TIME`.
- **A rede decide o jeito** (`STANCES`), de `DECIDE` em `DECIDE` segundos, com o que ele sente na hora: o rival, a
  vantagem, a dor das feridas e o parceiro por perto. Avançar: chega perto e bate. Guardar: o escudo segura metade do
  golpe (o poder passa), ele cola no parceiro ou recua devagar, bate na metade do ritmo e junta garra; a guarda cansa.
  Cercar: fica na ponta do alcance e solta o poder um golpe antes. Recuar (a hesitação): foge do mais perto, não bate e
  recupera o fôlego, juntando garra devagar. Ninguém é saco de pancada (24/11/2026, o dono): a rede quieta não é medo,
  ele vai para a briga; e quem recua, no primeiro golpe que leva, decide de novo na hora e revida por `STUNG` segundos.
  O humor que dispara mexe nas forças daquele trecho, como na defesa
  (`petbrain.drive`): foco dá crítico, alerta dá ritmo, curioso dá alcance, frustrado bate mais forte e erra mais...
- **As forças são as da defesa** (`petdefense.kit`): o equipamento soma nas forças, os talentos, as escolhas únicas e o
  efeito único dos itens mudam o golpe, o ritmo, o alcance, o crítico, o poder e o efeito do elemento, e as vidas a mais
  da casa viram vida na arena. O poder dos itens, que na defesa cresce como os monstrinhos, aqui entra em escala de
  logaritmo (`GEAR_K`): o item melhor ajuda, sem decidir sozinho.
- **Sem teto duro** (30/11/2026, o dono: "se for preciso balanceio em arena evitar tetos, usar talentos pra balancear"; a
  análise em `docs/bichinho-arena-tetos.md`, seção 12): a guarda e os espinhos não param num máximo, e o que a Ficha mostra
  é o que vale. O ritmo, o alcance e os passos vão pelo foco e pelas faixas desde 10/12/2026 (`petpower.focus_k`,
  `RATE_BANDS`, `REACH_BANDS`), com um teto que ninguém alcança. A escala da luta é o **Poder dos itens**, e não o nível: a
  vida da arena cresce `1 ÷ POWER_HP` por ponto dele, nas faixas de `LIFE_BANDS` (inteiro até 100, menos depois). O poder
  acompanha uma fração dessa escala (`POWER_SCALE`). A areia cabe o maior
  alcance da luta (`ZOOM`). O equilíbrio entre as builds mora nos talentos (as contrapartidas). A única exceção é o
  tempo do preso e do atordoado (`CAPS`): ficar parado não é jogo.
- **O golpe** é o do elemento, de longe (o alcance vem da destreza), com o efeito pequeno dele (`petpower.BASIC`). A
  velocidade dá o ritmo, os passos e a esquiva; o ritmo acima de um golpe por passo dá vários golpes no mesmo passo. A
  defesa segura conforme o tamanho do golpe que chega (`REL_ARMOR`): o golpe grande fura mais.
- **O poder** custa garra (`petpower.garra`): cada golpe dá uma, e o preço sai dos talentos e das escolhas (8, e 6 na
  trilha do arcano). A inteligência deixa o poder mais forte, não mais frequente. Ele estoura em volta do alvo,
  atravessa a guarda e deixa o efeito grande do elemento; cada golpe que os talentos adiantam deixa o poder `FREQ_K`
  mais fraco (o arcano solta muitos, cada um mais fraco). O parceiro com o poder pela metade que alcança o ponto às vezes
  solta junto (`petpower.COMBO_CHANCE`): o combo do par, mais forte com o laço, e o laço cresce.
- **Os efeitos, em segundos:** queimando, perde vida; molhado, anda e bate mais devagar; preso, não anda e a guarda não
  segura; atordoado, para; marcado, leva mais; rachado, defende menos; a Onda empurra e tira garra; o Ímã puxa todos
  para o meio. O preso e o atordoado têm tempo máximo; o que os talentos esticam além dele vira lentidão (`TRIP`), e o
  mesmo controle repetido logo depois dura a metade (`DR_K`).
- **Quem vence:** o último em pé (a luta de antes de 19/11/2026 parava no lado que sobrava; no fim do tempo, o lado
  com mais vida somada, e no empate o de quem foi desafiado; o treino ainda para assim).

A luta é determinística (a semente de cada um e o número da luta): a página reprisa o que o servidor guardou.
"""

from __future__ import annotations

import math
import random
from collections import Counter

from . import pet, petbehavior, petbrain, petdefense, petlean, petmetrics, petmind, petmoments, petpower, petskills, petsupport, pettalents

ARENA = "arena"
MAX = 6  # quantos lutam juntos
FIELD = (100.0, 30.0)  # a areia: a largura e o fundo
DT = .2  # o passo da luta, em segundos
TIME = 60.0  # o tempo máximo
DECIDE = 1.6  # de quanto em quanto tempo a rede escolhe o jeito (um múltiplo do passo)
BRAIN_MS = 100  # quanto a rede roda em cada escolha
STUNG = 2 * DECIDE  # depois de levar um golpe de alguém, tanto tempo sem recuar: ele revida (24/11/2026, o dono: "não pode ficar parado como saco de pancada")
STANCES = ("ataca", "defende", "especial", "hesita")  # avançar, guardar, cercar e recuar (os motores da luta, `petbrain.FIGHT`)
# as forças na arena (medidas em `scripts/arena_balance.py`)
HP0, HP_VIDA = 150.0, 2.32  # a vida: a base e a vida. A defesa não soma mais (a sugestão #53, 10/12/2026): ela já segura o
# golpe (`through`), e somando também na vida cada ponto valia mais que o anterior (dobrar duas vezes dava 2,6 vezes a vida que
# aguenta). A vida por ponto foi de 2 para 2,32, a que deixa a mediana dos bichinhos de nível 30+ igual
LIFE_K = .015  # cada vida a mais da casa (talentos, escolhas, itens) vale tanto de vida (a vida mesmo vem do `hp` das escolhas de tanque)
DMG0, DMG_F = 10.0, .2  # o golpe: a base e a força
SPL0, SPL_I = 10.0, .28  # o poder: a base e a inteligência
RATE0, RATE_V = .8, 250.0  # o ritmo (golpes por segundo): cresce com a velocidade pelo foco, nas faixas (`petpower.rate`)
REACH0, REACH_D = 14.0, 22.0  # o alcance: a base e a destreza pelo foco, nas faixas da areia (`petpower.reach`)
SPEED0, SPEED_V = 7.0, 30.0  # os passos por segundo, com a velocidade pelo foco
ARMOR, POWER_ARMOR = .45, .85  # o quanto da defesa segura o golpe (o poder sente menos)
REL_ARMOR = 5.0  # a defesa contra o tamanho do golpe: segura `a ÷ (a + REL_ARMOR × golpe)`, com `a = ARMOR × defesa` (a do
# Path of Exile): o golpe grande fura mais, e o tanque não fica imortal quando a defesa cresce
GEAR_K = .02  # o poder dos itens: tanto a mais no golpe e no poder por potência de dez
POWER_HP = 15.0  # a escala da luta: a vida da arena cresce 1 ÷ POWER_HP por ponto de Poder dos itens (o número da Ficha)
# as faixas da escala (10/12/2026, o dono: "talvez devêssemos aplicar menos poder do item a vida"): hoje sem dobra, cada ponto
# vale inteiro. Medido com os bichinhos de verdade (`scripts/bichinho_curvas.py vida`): inteiro até 30 e um terço depois leva a
# vida dos do meio de 51 para 27 s, mas a mesma conta leva o duelo do topo de 23 para 7 s, porque lá quem derruba são as
# forças, não os itens. O evento, a Reunião e a Rainha nivelam os itens (Poder de 14 a 17), e a defesa usa outra
# vida: nenhuma forma acima de 20 mexe neles
LIFE_BANDS = ((1e6, 1.0),)
POWER_SCALE = .1  # e o poder cresce com a mesma escala, elevada a esta fração (30/11/2026): sem ela, o arcano de Poder 900
# tirava 2% da vida de quem ele antes derrubava; com 0,1 o jokenpô volta no nível 300 (o arcano vence o tanque); 0,15 já
# virava o golpe contra o arcano no nível 90 (docs/bichinho-arena-tetos.md, seção 12.2)
HIT_K = .18  # a chance de acertar: destreza de quem bate ÷ (destreza + HIT_K × velocidade de quem leva); iguais, 85%
ZOOM = 45.0  # a areia: o maior alcance da luta vale tanto dela (o alcance e os passos de todos se medem nessa areia)
SLOW_TOP = .95  # a lentidão mais forte: a de 100% é ficar preso, que é outro efeito
CRIT_D = 500.0  # a destreza que vale um ponto de crítico
FX_DEEP = .35  # o efeito mais longo (Eco, Fogo vivo, Persistência...) também pega mais forte: a raiz do quanto ele estica
GUARD = .5  # o que a guarda deixa passar do golpe
GUARD_RATE = .5  # o ritmo de quem está guardando
GUARD_CHARGE, BACK_CHARGE = 1.5, 2.5  # a garra que junta guardando e recuando: um ponto a cada tantos segundos
GUARD_TIRES = 1  # escolhas seguidas de guarda antes de cansar
BACK_RATE = .8  # andando de costas (fugindo do alcance de quem chega), bate mais devagar
FAR_MISS = .3  # da metade do alcance até a ponta, a chance de acertar cai até tanto
REACH_SOFT = .5  # o alcance a mais dos talentos e das escolhas vale menos que na defesa (senão quem alcança longe nunca é alcançado)
AURA0 = .05  # a lentidão em volta dele: a base, que os talentos multiplicam (Pele de pedra, Guarda, Titã, Montanha)
PAIN_CHARGE = .12  # cada tanto da vida perdido vira um ponto de garra
EDGE = {1: 1.08, -1: .93, 0: 1.0}  # o elemento na arena: forte e fraco pesam menos que contra os monstrinhos (entre bichinhos, o resto também conta)
SPICE = .25  # o tempero do arcano na arena: a fração do efeito do segundo elemento no poder (na defesa, `petpower.SPICE`)
SPICE_EL = {"brasa": .05}  # o segundo elemento que pesa demais na luta de dois entra com menos (medido em `arena_balance.py tempero`)
SPICE_CHAIN = .25  # o salto que veio do tempero (o raio de segundo) bate com tanto do salto de quem é do raio
BURN_K = .4  # o fogo entre bichinhos queima menos que nos monstrinhos
STUN_K = .5  # e atordoa por menos tempo
ROOT_RATE = .3  # preso, bate mais devagar
SOLO_CHAIN = .5  # o raio sem vizinho para saltar estala de novo no mesmo alvo, com esta fração
STAR_CRIT, STAR_K = .1, 1.5  # o sem elemento, sem efeito nenhum: o golpe brilha mais vezes (crítico) e a Estrela estoura mais forte
CRIT0, CRIT_K = .05, 2.0  # o crítico: a chance de base (mais a destreza) e quanto ele multiplica
LUCK = (.85, 1.15)  # a sorte no dano do golpe: tanto para menos e para mais (a mesma contra o chefão, `petreunion.fight`)
CHILL_TIME, BLEED_TIME = 2.0, 3.0  # quanto dura o gelo em quem bate e a ferida da Sangria
TAUNT_REACH = 1.5  # a Provocação chama quem está até tanto do alcance dele
# o empilhamento: na arena, o que multiplica (o golpe, o poder, a vida, o ritmo) vale pela potência SOFT (somar cinco
# talentos de golpe não pode dar 3,5 vezes o golpe). O pedra-papel-tesoura: os espinhos devolvem só o golpe comum (o
# tanque vence o golpe), a guarda segura menos do poder (o arcano vence o tanque) e o golpe mata o arcano antes de o
# poder girar
SOFT, SOFT_POWER = .7, .65  # o poder tem mais de onde multiplicar (as escolhas de arcano): pesa menos cada um
POWER_GUARD = .55  # a guarda segura tanto do poder (ele passa pela guarda)
FREQ_K = .85  # cada golpe que os talentos adiantam o poder (Foco, Arcano, Ampulheta, Oráculo) deixa o poder tanto
PAIN = .9  # o quanto as feridas viram dor na rede
CAPS = {"stun": 2.0, "root": 3.0}  # a exceção da regra sem teto: o máximo do atordoado e do preso (ficar parado não é jogo)
TRIP, TRIP_VULN = .6, .5  # o que os talentos esticam além do máximo vira lentidão desse tanto, e o enroscado leva tanto a mais,
# pelo resto do tempo (o dono, 30/11/2026: "desde que quem invista em talento pra isso tenha vantagem sobre quem não invista")
DR_K, DR_WIN = .5, 4.0  # o retorno decrescente: preso (ou atordoado) de novo até DR_WIN segundos depois, dura DR_K do anterior
CHAIN_REACH, CHAIN_K = 18.0, .6  # a Corrente salta até esta distância, com esta fração do estouro
SEP = 7.0  # a distância mínima entre dois (ninguém fica em cima do outro)
CIRCLE = .55  # o quanto ele rodeia o alvo enquanto troca golpes (o lado muda a cada escolha da rede)
AURA = .6  # a lentidão em volta dele vale até esta fração do alcance
MATE_NEAR = 25.0  # o parceiro que conta como perto (o vínculo na rede)
SPOTS = ((12.0, 15.0), (88.0, 15.0), (50.0, 3.0), (50.0, 27.0), (28.0, 27.0), (72.0, 3.0))  # onde cada um começa
# as alianças (`pacts`): a chance de cada dupla se juntar, de 0 a 1, antes do peso da fase (`pet.will`)
PACT0 = .35  # a base
PACT_CARE, PACT_BRAVE = .35, .35  # a média do carinhoso de cada um puxa para cima; a do valente, para baixo
PACT_BOND = .12  # cada nível de laço
PACT_RIVAL = .4  # um dos dois guarda o outro como rival
PACT_GRUDGE = .15  # cada inimigo em comum (os dois perderam mais do que ganharam dele) puxa a dupla para o mesmo lado
GRUDGE_MAX = 1.5  # o máximo de inimigos em comum que contam
GRUDGE_FOCUS = .1  # a chance de ir no rival a cada escolha, sem dívida; a dívida cheia leva a 1 (o foco no rival era sempre: o campeão de nível 60 caía em 1%)
GRUDGE_FULL = 5  # a dívida (derrotas a mais que vitórias) que vale o inimigo inteiro
PACT_AGAIN = .45  # os dois se aliaram na última luta de algum deles: quase nunca repete
CLOSE = 20.0  # depois do tempo, a areia fecha em tantos segundos
CLOSE_HURT = .04  # e machuca tanto da vida de cada um por segundo, crescendo até o dobro
CLOSE_MIN = 6.0  # o que sobra da areia fechada: a meia largura e o meio fundo


V2 = petpower.V2  # o protótipo da revisão dos talentos (docs/bichinho-talentos-v2.md): vazio, a luta de hoje


def resist(f: dict, g: dict) -> float:
    """O protótipo: o poder no bichinho do mesmo elemento de quem soltou pega menos (o protegido da defesa, na dose da arena)."""
    k = V2.get("resist")
    return k if k and f["element"] and f["element"] == g["element"] else 1.0


def shooter(f: dict) -> bool:
    """O Atirador (a pedra do golpe, a árvore v2) escolhe o alvo: o mais frágil ao alcance, sem cair na Provocação (a não ser a do
    tanque investido, `taunt_calls`). A posição na ponta do alcance e os 30% a menos colado saíram (o dono, 16/12/2026). A régua
    desliga a escolha com `V2["atirador_alvo"] = 0`; sem a pedra, nada muda."""
    return bool(f.get("atirador")) and bool(V2.get("atirador_alvo", 1.0))


def recoils(f: dict) -> bool:
    """O Atirador recua sem perder o ritmo (o "de longe" do golpe; o dono o devolveu em 16/12/2026: no duelo do 400 ele valia 6
    pontos contra o tanque). A régua desliga com `V2["atirador_recuo"] = 0`."""
    return bool(f.get("atirador")) and bool(V2.get("atirador_recuo", 1.0))


def taunt_calls(me: dict, g: dict) -> bool:
    """A Provocação de `g` chama `me`: sempre, a não ser o Atirador, que só cai na Provocação no grau V (`petskills.TAUNT_SHOOTER`, o
    dono, 16/12/2026: o tanque investido puxa até o golpe que escolhe o alvo). A régua troca o limite com `V2["provoca_atirador"]`."""
    if not shooter(me):
        return True
    need = V2.get("provoca_atirador", petskills.TAUNT_SHOOTER)
    return bool(need) and g["taunt"] >= need


def shell_back(f: dict) -> float:
    """A dose da Carapaça que devolve (`back`: a fração do que cada um pôs na casca que volta para ele, onde estiver; o dono,
    16/12/2026). Zero: ela estoura em volta, no raio, com `k`. A régua troca a dose com `V2["casca_volta"]`."""
    sk = f.get("skill") or {}
    return float(V2.get("casca_volta", sk.get("back", 0.0)))


def _fresh_skill(f: dict) -> None:
    """O estado da habilidade de cada vida (`petskills`; sem ela, nada): a recarga, o modo, a sequência no alvo e a casca."""
    f.update(sk_ready=0.0, sk_mode=None, sk_until=0.0, sk_hits=0, sk_tgt=None, sk_sure=False, sk_crit=False, shell=None, surplus=0.0)


def power_scale(rating: float) -> float:
    """A escala da luta pelo Poder dos itens (o número da Ficha): `1 ÷ POWER_HP` por ponto, nas faixas de `LIFE_BANDS`."""
    return 1 + petpower.band(rating, LIFE_BANDS, 1) / POWER_HP


def fighter(row, state: dict, items, now: float, place: str = ARENA, ctx: str | None = None) -> dict:
    """O bichinho na arena, pelo lutador único (`petfighter.arena`, o motor único desde 14/12/2026): o que cada força vira aqui,
    com o kit da defesa (o equipamento, os talentos, as escolhas únicas, os efeitos dos itens, a condição e o tempo do lugar).
    O humor entra depois, a cada escolha da rede. O treino com o treinador (`spar`) usa a mesma conta no campo. A conta mora
    no lutador: aqui só o campo de luta (a areia)."""
    from . import petfighter  # o petfighter importa este módulo
    return petfighter.arena(row, state, items, now, place, ctx)


def through(armor: float, power: bool, size: float) -> float:
    """O quanto de um golpe de tamanho `size` passa por `armor` de defesa: ela segura `a ÷ (a + REL_ARMOR × golpe)`, então
    o golpe grande fura mais e nenhuma defesa segura tudo; o poder sente menos a defesa (`POWER_ARMOR`)."""
    a = ARMOR * armor * (POWER_ARMOR if power else 1.0)
    return 1 - a / (a + REL_ARMOR * max(1.0, size)) if a > 0 else 1.0


def hit_chance(dex: float, vel: float) -> float:
    """A chance de acertar: a destreza de quem bate contra a velocidade de quem leva (iguais, 85%), sem chegar a 0 nem a 100%."""
    return max(1.0, dex) / (max(1.0, dex) + HIT_K * max(1.0, vel))


def aim(dex: float, vel: float, dist: float, reach: float, slow: float = 0.0, held: bool = False, miss: float = 0.0) -> float:
    """A chance de acertar o golpe, a regra da arena e dos chefões (o pacote 1 do motor único, 15/12/2026): a destreza de quem
    bate contra a velocidade de quem leva (`hit_chance`), um pouco mais em quem está lento, menos de longe (da metade do alcance
    até a ponta, até `FAR_MISS` ÷ 2) e menos com o humor frustrado (`miss`); quem está preso ou tonto (`held`) não se esquiva."""
    far = max(0.0, dist / reach - .5) * FAR_MISS
    chance = min(1.0, max(0.0, hit_chance(dex, vel) + .1 * slow - far)) * (1 - miss)
    return max(chance, .95) if held else chance


def edge(f: dict, g: dict) -> float:
    """O quanto o elemento de `f` multiplica o golpe dele em `g` na arena: forte, fraco, e um pouco mais com o segundo
    elemento."""
    k = EDGE[pet.edge(f["element"], g["element"])]
    return k + (.05 if f.get("element2") and pet.edge(f["element2"], g["element"]) > 0 else 0.0)


def owed(state: dict, foe_id: int) -> float:
    """O quanto `state` está devendo a `foe_id`, de 0 a 1: as derrotas a mais que as vitórias contra ele (a revanche,
    `pet.revenge_open`), cheio com `GRUDGE_FULL`."""
    g = (state.get("rivals") or {}).get(str(foe_id))
    return pet._clamp(((g.get("lost", 0) - g.get("won", 0)) / GRUDGE_FULL) if g else 0.0, 0, 1)


def common_foes(f: dict, g: dict, fighters: list[dict]) -> float:
    """O inimigo em comum de `f` e `g` na areia: quem os dois perderam para (o campeão que ninguém aguenta sozinho)."""
    ids = (f["row"]["id"], g["row"]["id"])
    return min(GRUDGE_MAX, sum(min(owed(f["state"], h["row"]["id"]), owed(g["state"], h["row"]["id"]))
                               for h in fighters if h["row"]["id"] not in ids))


def _allied(state: dict, other_id: int) -> bool:
    """Se `state` se aliou com `other_id` na última luta (o `pact` guarda os aliados; antes era um só)."""
    last = state.get("pact")
    return other_id in last if isinstance(last, list) else last == other_id


def pact_chance(f: dict, g: dict, foes: float = 0.0) -> float:
    """A chance de `f` e `g` se aliarem nesta luta: a personalidade, o laço, os rivais, a última aliança de cada um e o
    inimigo em comum (`foes`, de `common_foes`), vezes o quanto a personalidade age na fase dos dois (o filhote nunca
    se alia)."""
    a, b = f["state"], g["state"]
    pa, pb = pet.personality(f["row"]["seed"], a), pet.personality(g["row"]["seed"], b)
    tie = (a.get("bonds") or {}).get(str(g["row"]["id"])) or (b.get("bonds") or {}).get(str(f["row"]["id"])) or {}
    rival = str(g["row"]["id"]) in (a.get("rivals") or {}) or str(f["row"]["id"]) in (b.get("rivals") or {})
    again = _allied(a, g["row"]["id"]) or _allied(b, f["row"]["id"])
    p = PACT0 + PACT_CARE * (pa["carinhoso"] + pb["carinhoso"]) / 2 - PACT_BRAVE * (pa["valente"] + pb["valente"]) / 2 \
        + PACT_BOND * pet.bond_level(tie.get("combos", 0)) - PACT_RIVAL * rival - PACT_AGAIN * again + PACT_GRUDGE * foes
    return round(pet._clamp(p, 0, 1) * min(pet.will(a), pet.will(b)), 3)


def pacts(fighters: list[dict], salt: int, apart: tuple[int, int] | None = (0, 1)) -> list[int]:
    """O lado de cada um nesta luta: cada um começa sozinho, as duplas tiram a sorte numa ordem sorteada (`pact_chance`,
    com o inimigo em comum) e quem ficou de fora pode entrar numa aliança que já existe (a média da chance com cada
    aliado). A aliança não tem tamanho máximo (o dono, 24/11/2026: "é a rede e a relação que faz"): só sempre sobram dois
    lados. Com menos de três não há aliança, e `apart` (quem desafiou e quem foi desafiado) nunca fica junto. A sorte vem
    das sementes e do número da luta: a mesma luta sai igual na reprise."""
    n = len(fighters)
    side = list(range(n))
    if n < 3:
        return side
    rng = random.Random(f"{':'.join(str(f['row']['seed']) for f in fighters)}:{salt}:pacto")
    foes = {(i, j): common_foes(fighters[i], fighters[j], fighters) for i in range(n) for j in range(i + 1, n)}
    chance = lambda i, j: pact_chance(fighters[i], fighters[j], foes[(min(i, j), max(i, j))])  # noqa: E731
    pairs = [(i, j) for i in range(n) for j in range(i + 1, n) if (i, j) != apart]
    rng.shuffle(pairs)
    taken: set[int] = set()
    for i, j in pairs:
        if len(set(side)) > 2 and i not in taken and j not in taken and rng.random() < chance(i, j):
            side[j] = i
            taken |= {i, j}
    free = [i for i in range(n) if i not in taken]
    rng.shuffle(free)
    for i in free:  # quem ficou de fora olha cada aliança: entra se a sorte e o grupo deixarem
        for lead in sorted({side[j] for j in taken}):
            members = [j for j in range(n) if side[j] == lead]
            if len(set(side)) <= 2 or (apart and i in apart and any(m in apart for m in members)):
                continue
            if rng.random() < sum(chance(i, m) for m in members) / len(members):
                side[i] = lead
                taken.add(i)
                break
    return side


def allies(side: list[int]) -> list[list[int]]:
    """As alianças (os lados com mais de um)."""
    groups: dict[int, list[int]] = {}
    for i, s in enumerate(side):
        groups.setdefault(s, []).append(i)
    return [g for g in groups.values() if len(g) > 1]


def brawl(fighters: list[dict], side: list[int], now: float, salt: int, limit: float = TIME, last: bool = False,
          hunt: bool = True, respawn: float | None = None, inputs: tuple | list = ()) -> tuple[list[int], dict]:
    """A luta de todos contra todos, em tempo real, até `limit` segundos. Devolve quem venceu e a reprise: o caminho de
    cada um, os jeitos que a rede escolheu, cada golpe, cada poder, cada combo, os efeitos e quem caiu. Com `last`, vai até
    sobrar um (a aliança se desfaz quando só sobram aliados, e a areia fecha depois do tempo); sem ele, para no lado que
    sobra (o treino). Com `hunt`, o primeiro e o segundo (quem desafiou e quem foi desafiado) se procuram; sem ele (a
    rodada da arena), ninguém tem alvo marcado e cada um começa num ponto sorteado. O treino (`spar`) marca o lutador que
    faz o que o treino manda: `puppet` (sem a rede: avança sempre), `still` (não sai do lugar) e `passive` (não bate).
    Com `respawn` (a arena contínua, 23/11/2026), quem cai antes do tempo volta depois de tantos segundos, com a vida cheia,
    num ponto sorteado da areia (`ups` na reprise); depois do tempo, a areia fecha e ninguém volta. Enquanto há volta,
    quando todos os que estão em pé são do mesmo time, os times se refazem na hora (`regroup`), com os caídos junto.
    Cada mudança de lado fica em `breaks`: [tempo, quem, o lado novo de cada um].

    A arena ao vivo (05/12/2026): o lutador com `join` chega nesse segundo (num ponto sorteado só para ele) e `inputs` traz
    quem vai embora, `(t, "sai", i)`. Até o segundo de cada um, a luta sai igual à de sem ele: quem chega depois não entra no
    sorteio do começo, no tamanho da areia nem na troca dos times, e fica fora da luta (sem cair) até chegar."""
    base = [f for f in fighters if not f.get("join")] or fighters  # quem está na areia no começo
    rng = random.Random(f"{':'.join(str(f['row']['seed']) for f in base)}:{salt}:arena")
    combo_rng = random.Random(f"{':'.join(str(f['row']['seed']) for f in base)}:{salt}:combo")  # à parte, para não mexer nos outros sorteios
    n = len(fighters)
    W, H = FIELD
    side = list(side)
    zoom = max(1.0, max(f["reach"] for f in base) / ZOOM)  # a areia cabe o maior alcance da luta: o número de ninguém muda
    support = petsupport.Support(fighters)
    spots = list(SPOTS)
    if not hunt:
        rng.shuffle(spots)
    for i, f in enumerate(fighters):
        if f.get("aid_reserve"):
            full = f.setdefault("unreserved_hp", f["hp_max"])
            f["hp_max"] = support.reserve(i, full)
        x, y = f.get("spot") or spots[i % len(spots)]
        _fresh_skill(f)
        f.update(splash0=f["splash"], hp=f["hp_max"], x=x, y=y, st={}, charge=f["every"] // 2, cd=0.0 if f.get("join") else rng.uniform(.3, .8), back=False, stance="ataca",
                 guards=0, target=None, mood={}, next=DT * i, hit_at=-STUNG - 1, hit_by=None, lean=petlean.knobs(f["state"]),
                 friends=petmoments.friends(f["state"]),
                 dealt_sum=0.0, taken_sum=0.0, seg=None, acct={}, acct_e={}, instinct=petmind.instinct(f["state"], f["row"]["seed"]), habits=petmind.habits(f["state"]), sit_v={}, moves=[],
                 trace={}, seen={}, keys=[[0.0, round(x, 1), round(y, 1)]], vx=0.0, vy=0.0,
                 breath=0.0, pain=0.0, combos={}, down=None, out=False)
        if f.get("join"):  # ainda não chegou: fora da luta, sem contar como queda
            f.update(hp=0.0, down=-1e9, out=True, keys=[])
    events = sorted([(f["join"], "entra", i) for i, f in enumerate(fighters) if f.get("join")] + [tuple(e) for e in inputs], key=lambda e: e[0])
    joins: list[list] = []  # [tempo, quem]: quem chegou no meio (a arena ao vivo)
    leaves: list[list] = []  # [tempo, quem]: quem foi embora no meio
    talent_memory: list[dict] = [{} for _ in fighters]
    shots: list[list] = []
    powers: list[list] = []
    combos: list[list] = []
    marks: list[list] = []
    stance_log: list[list] = []
    downs: list[list] = []
    ups: list[list] = []  # [tempo, quem]: quem voltou (a arena contínua)
    breaks: list[list] = []  # [tempo, quem]: a aliança que se desfez
    charge_tracks: list[list[list]] = [[] for _ in fighters]
    skills: list[list] = []  # as habilidades (`petskills`, desligado no jogo): [tempo, quem, a habilidade, quantos pegou] (a Carapaça
    # que estoura leva também o quanto segurou)
    meteors: list[list] = []  # o Meteoro chamado: [quando cai, quem, x, y]
    open_modes: dict[int, list] = {}  # o modo aberto de cada um (a linha dele em `skills`): ganha a hora em que acabou, para o desenho
    t, decision = 0.0, 0
    end = limit + (CLOSE if last else 0.0)

    def closing() -> float:
        """O quanto a areia já fechou: 0 até o tempo, 1 no fim."""
        return min(1.0, max(0.0, (t - limit) / CLOSE)) if last else 0.0

    def alive() -> list[int]:
        return [i for i in range(n) if fighters[i]["hp"] > 0]

    def foes_of(i: int) -> list[int]:
        return [j for j in alive() if side[j] != side[i]]

    def dist(a: dict, b: dict) -> float:
        return math.hypot(a["x"] - b["x"], a["y"] - b["y"])

    def on(f: dict, kind: str) -> float:
        """O efeito que ainda vale: o tanto dele (preso e atordoado, 1; nada, 0)."""
        v = f["st"].get(kind)
        if not v or t >= v[0]:
            return 0.0
        return 1.0 if kind in ("root", "stun") else v[1]

    def md(f: dict, key: str) -> float:
        return f["mood"].get(key, 0.0)

    def reach(f: dict) -> float:
        """O alcance na areia desta luta (`zoom`)."""
        return f["reach"] * (1 + md(f, "reach")) / zoom

    def every(f: dict) -> int:
        return max(1, f["every"] - round(md(f, "power")))

    def full(f: dict) -> float:
        """O máximo de garra que apanhar, guardar e recuar enchem: o preço do poder, ou o da habilidade que guarda mais."""
        return petskills.ceiling(f, every(f))

    def keep_charge(i: int, before: float | None = None) -> None:
        f = fighters[i]
        petpower.record_charge(charge_tracks[i], t, f["charge"], every(f), before)

    def mates(i: int) -> list[int]:
        return [j for j in alive() if i != j and side[i] == side[j]]

    def near_mates(i: int) -> list[int]:
        radius = support.reach(i)
        return [j for j in mates(i) if dist(fighters[i], fighters[j]) <= radius]

    def relay(i: int, j: int) -> None:
        interval = min(max(0.0, fighters[j]["cd"]), 1 / max(.2, fighters[i]["rate"]))
        fighters[j]["cd"] -= interval
        fighters[i]["cd"] += interval

    def cleanse(j: int, apply: bool) -> float:
        statuses = fighters[j]["st"]
        effects = {key: (statuses[key][0] - t) * on(fighters[j], key)
                   for key in ("burn", "bleed") if on(fighters[j], key)}
        if not effects:
            return 0.0
        strongest = max(effects, key=effects.get)
        if apply:
            statuses.pop(strongest)
        return effects[strongest]

    def support_basic(i: int) -> bool:
        hp = [f["hp"] for f in fighters]
        spent = support.basic(i, t, near_mates(i), hp, [f["hp_max"] for f in fighters],
                              fighters[i]["dmg"], cleanse, relay)
        if spent:
            for j, after in enumerate(hp):
                if after > fighters[j]["hp"]:
                    amount = after - fighters[j]["hp"]
                    fighters[j]["hp"] = after
                    shots.append([round(t, 1), i, j, -round(amount, 1), 7])
        return spent

    def support_damage(j: int, damage: float, element=None) -> float:
        hp = [f["hp"] for f in fighters]
        members = mates(j)
        close = [i for i in members if dist(fighters[i], fighters[j]) <= support.reach(i)]
        damage = support.incoming(j, t, damage, element, close, hp, members=members)
        for i, after in enumerate(hp):
            before = fighters[i]["hp"]
            if after != before:
                fighters[i]["hp"] = after
                shots.append([round(t, 1), -1, i, round(before - after, 1), 9 if before > after else 7])
        return damage

    def gain_for(i: int, gain: float) -> float:
        if support.holding(i, t):
            return 0.0
        if not fighters[i].get("aid_share"):
            return gain
        charge = [f["charge"] for f in fighters]
        eligible = [j for j in near_mates(i) if not support.holding(j, t)]
        kept = support.share(i, gain, eligible, charge, [every(f) for f in fighters])
        for j, value in enumerate(charge):
            if fighters[j]["charge"] != value:
                fighters[j]["charge"] = value
                keep_charge(j)
        return kept

    def pending_returns(i: int) -> list[int]:
        if respawn is None or t >= limit:
            return []
        return sorted((j for j, f in enumerate(fighters) if j != i and side[j] == side[i] and
                       f["down"] is not None and not f["out"] and not f.get("called")),
                      key=lambda j: -fighters[j]["down"])

    def cast_aid(i: int) -> bool:
        down = pending_returns(i) if fighters[i].get("aid_call") else []

        def advance(j: int, fraction: float) -> None:
            f = fighters[j]
            remaining = max(0.0, f["down"] + respawn - t)
            f["return_at"] = t + remaining * (1 - fraction)
            f["called"] = True

        f = fighters[i]
        return support.cast(i, t, near_mates(i), f["splash"] * petpower.POWER_K, f["element"], down, advance)

    def mark(f: dict, kind: str, secs: float, value: float = 0.0, src: int = -1) -> None:
        """Um efeito num lutador: vale o mais longo e o mais forte. O preso e o atordoado são a exceção da regra sem teto:
        o tempo para em `CAPS`, o que os talentos esticam além dele vira lentidão (`TRIP`), e o mesmo controle repetido até
        `DR_WIN` segundos depois do fim dura `DR_K` do anterior."""
        if kind in CAPS:
            calm = f["st"].get("calm_" + kind)
            if calm and t < calm[0]:
                secs *= DR_K ** calm[1]
            if secs > CAPS[kind]:
                mark(f, "slow", secs, TRIP)
                if TRIP_VULN:
                    mark(f, "vuln", secs, TRIP_VULN)
                secs = CAPS[kind]
        old = f["st"].get(kind)
        until = max(t + secs, old[0] if old and t < old[0] else 0.0)
        if kind == "bleed" and old and t < old[0] and old[1] > value:
            src = old[2]
        f["st"][kind] = [until, max(value, old[1] if old and t < old[0] else 0.0), src]
        if kind in CAPS:
            calm = f["st"].get("calm_" + kind)
            f["st"]["calm_" + kind] = [until + DR_WIN, calm[1] + 1 if calm and t < calm[0] else 1, -1]
        index = fighters.index(f)
        if kind in ("root", "stun") and f["hp"] > 0:
            pettalents.control_recovery(talent_memory[index], True, f["hp"], f.get("recover_control", 0.0))
        marks.append([round(t, 1), round(until, 1), kind, index])

    def mitigate(f: dict, power: bool, size: float) -> float:
        """O quanto do golpe passa pela defesa de `f` (`through`): rachada, vale menos, e o poder sente menos."""
        return through(f["armor"] * (on(f, "crack") or 1.0), power, size)

    def hurt(i: int, j: int, dmg: float, kind: int, element=None) -> float:
        """O dano em `j`: a marca aumenta, e a guarda segura o golpe comum (presa, não segura; o poder e o combo passam)."""
        g = fighters[j]
        dmg *= 1 + on(g, "vuln")
        if kind in (0, 1, 6) and g["stance"] == "defende" and not on(g, "root") and not on(g, "stun"):
            dmg *= GUARD
            kind = 8 if kind != 6 else kind
        guard = g["guard"] * (POWER_GUARD if kind in (2, 5) else 1.0) + (g["tguard"][1] if g.get("tguard") and t < g["tguard"][0] else 0.0)
        if kind == 1 and 0 <= i != j and fighters[i].get("pierce"):  # o crítico que atravessa: a guarda também segura menos
            guard *= 1 - min(1.0, fighters[i]["pierce"])
        if kind == 2:
            guard = power_guard(g)
            if 0 <= i != j and fighters[i].get("spell_pierce"):  # a Fresta Arcana: o poder atravessa parte da guarda
                guard *= 1 - min(1.0, fighters[i]["spell_pierce"])
        elif kind in (0, 1, 6, 8):
            guard -= .5 * g.get("spell_guard", 0.0)
        dmg = max(1.0, dmg * (1 - guard))
        if g.get("shell") and t < g["shell"][0] and g["shell"][2] < g["shell"][1]:  # a Carapaça segura até o teto dela
            held = min(dmg, g["shell"][1] - g["shell"][2])
            g["shell"][2] += held
            if shell_back(g) and 0 <= i != j:  # o estouro volta em quem bateu, na parte de cada um (o H9)
                g["shell_by"][i] = g["shell_by"].get(i, 0.0) + held
            dmg -= held
            if dmg <= 0:
                return 0.0
        if support.active:
            if element is None and kind in (2, 6) and i >= 0:
                element = "raio" if kind == 6 else fighters[i]["element"]
            dmg = support_damage(j, dmg, element)
            if dmg <= 0:
                return 0.0
        g["hp"] = g["hp_max"] if g.get("endless") else max(0.0, g["hp"] - dmg)  # o treinador (`endless`) não cai: a vida volta cheia
        g["taken_sum"] = g.get("taken_sum", 0.0) + dmg  # a conta do trecho de cada decisão (`petmind`: o crédito por jogada)
        if 0 <= i != j:
            fighters[i]["dealt_sum"] = fighters[i].get("dealt_sum", 0.0) + dmg
        if kind in (0, 1, 2, 6, 8) and g["hp"] > 0:
            pettalents.ready_riposte(talent_memory[j], g, dmg, g["hp_max"])
        g["pain"] += dmg / g["hp_max"]
        if 0 <= i != j and side[i] != side[j]:  # apanhou de alguém: quem estava recuando decide de novo já no próximo passo
            g["hit_at"], g["hit_by"] = t, i
            if g["stance"] == "hesita":
                g["next"] = min(g["next"], t + DT)
        if 0 <= i != j and kind != 9:
            f = fighters[i]
            if g["thorns"] and f["hp"] > 0 and kind in (0, 1, 6, 8):  # os Espinhos: devolve uma parte do golpe comum a quem bateu (o poder vem de longe)
                back = dmg * g["thorns"] * (1 - min(1.0, f.get("pierce", 0.0)) if kind == 1 else 1.0)  # o crítico que atravessa (o lendário, a Ponta da Lança) passa pelos espinhos
                if support.active:
                    back = support_damage(i, back)
                f["hp"] = max(0.0, f["hp"] - back)
                shots.append([round(t, 1), j, i, round(back, 1), 9])
            if g.get("reflect") and f["hp"] > 0 and kind == 2:  # o reflexo: os espinhos do poder (uma parte volta a quem soltou)
                back = dmg * g["reflect"]
                if support.active:
                    back = support_damage(i, back)
                f["hp"] = max(0.0, f["hp"] - back)
                shots.append([round(t, 1), j, i, round(back, 1), 9])
            if g["chill"] and kind in (0, 1, 8):  # a Pele gelada: quem bate de perto no golpe comum fica lento
                mark(f, "slow", CHILL_TIME, g["chill"])
            if f["lifesteal"] and f["hp"] > 0:  # o roubo de vida (as relíquias): cura com o dano
                heal(i, dmg * f["lifesteal"])
        if g["pain"] >= PAIN_CHARGE and not (support.active and support.holding(j, t)):  # apanhar enche a garra: quem está perdendo solta o poder antes
            g["pain"] -= PAIN_CHARGE
            gain = gain_for(j, 1.0) if support.active else 1
            g["charge"] = min(full(g), g["charge"] + gain)
            keep_charge(j)
        shots.append([round(t, 1), i, j, round(dmg, 1), kind])
        return dmg

    def heal(i: int, amount: float) -> None:
        """A vida que volta (a regeneração, o roubo de vida): a reprise mostra de segundo em segundo, como dano negativo."""
        f = fighters[i]
        before = f["hp"]
        f["hp"] = min(f["hp_max"], f["hp"] + amount)
        f["healed"] = f.get("healed", 0.0) + f["hp"] - before

    def affect(src: int, j: int, fx: dict, base: float, k: float, deep: float = 1.0) -> None:
        """O efeito do elemento em `j`. `k` estica o tempo (o elemento forte dura mais; o poder, mais ainda) e `deep`
        deixa mais forte (os talentos e os itens que esticam o efeito)."""
        g, f = fighters[j], fighters[src]
        if "burn" in fx:
            mark(g, "burn", fx["burn"][0] * k, base * fx["burn"][1] * BURN_K * deep, src)
        if "slow" in fx:
            mark(g, "slow", fx["slow"][0] * k, min(SLOW_TOP, fx["slow"][1] * deep))
        if "root" in fx:
            mark(g, "root", fx["root"] * k)
        if "stun" in fx:
            mark(g, "stun", fx["stun"] * k * STUN_K)
        if "vuln" in fx:
            mark(g, "vuln", fx["vuln"][0] * k, fx["vuln"][1] * deep)
        if "crack" in fx:
            mark(g, "crack", fx["crack"][0] * k, max(0.0, 1 - (1 - fx["crack"][1]) * deep))
        if "push" in fx:  # a água empurra para longe de quem soltou e tira garra
            d, before = dist(f, g) or 1.0, (g["x"], g["y"])
            g["x"] += (g["x"] - f["x"]) / d * fx["push"] * min(1.5, k)
            g["y"] += (g["y"] - f["y"]) / d * fx["push"] * min(1.5, k) * .5
            g["charge"] = max(0, g["charge"] - 1)
            keep_charge(j)
            keep(g, jump=before)
            marks.append([round(t, 1), round(t + .4, 1), "push", j])

    def keep(f: dict, jump: tuple[float, float] | None = None) -> None:
        """Dentro da areia; com `jump` (o ponto de antes do empurrão ou do puxão), o caminho guarda o salto."""
        k = closing()
        hw, hh = W / 2 - 3 - (W / 2 - 3 - CLOSE_MIN) * k, H / 2 - (H / 2 - CLOSE_MIN / 2) * k
        f["x"], f["y"] = min(W / 2 + hw, max(W / 2 - hw, f["x"])), min(H / 2 + hh, max(H / 2 - hh, f["y"]))
        if jump:
            f["keys"].append([round(t, 1), round(jump[0], 1), round(jump[1], 1)])
            f["keys"].append([round(t + .1, 1), round(f["x"], 1), round(f["y"], 1)])

    def chain(i: int, start: int, hops: int, dmg: float, done: list[int]) -> list[int]:
        """O raio que salta: do alvo para o inimigo mais perto que ainda não levou, até `hops` vezes."""
        at, back = start, 0
        for _ in range(hops):
            near = [j for j in foes_of(i) if j not in done and dist(fighters[j], fighters[at]) <= CHAIN_REACH]
            if not near:  # ninguém mais perto: o raio cai de novo no alvo (uma vez)
                if back or fighters[start]["hp"] <= 0:
                    break
                back = 1
                hurt(i, start, dmg * mitigate(fighters[start], True, dmg) * SOLO_CHAIN, 2)
                continue
            at = min(near, key=lambda j: (dist(fighters[j], fighters[at]), j))
            done.append(at)
            hurt(i, at, dmg * mitigate(fighters[at], True, dmg), 2)
        return done

    def fire(i: int, target: int) -> list[int]:
        """O poder de `i` no ponto do alvo: o estouro em volta (passa pela guarda), o efeito grande do elemento e a
        Corrente que salta. Devolve quem levou."""
        f, tx, ty = fighters[i], fighters[target]["x"], fighters[target]["y"]
        fx = petpower.spiced(f["element"], f["element2"], f["spice"])  # o tempero do arcano: o efeito do segundo elemento junto
        second = f["element2"] if f["spice"] and fx != petpower.power(f["element"])["fx"] else None
        hit = [j for j in foes_of(i) if math.hypot(fighters[j]["x"] - tx, fighters[j]["y"] - ty) <= petpower.POWER_RADIUS * f["radius"]]
        star = STAR_K if not petpower.power(f["element"])["fx"] else 1.0
        echo = 1.5 if f["echo"] and rng.random() < f["echo"] else 1.0  # o Eco arcano: o poder se repete pela metade
        focus = pettalents.spell_multiplier(talent_memory[i], f, target)
        focus *= pettalents.ranged(f.get("far_spell", 0.0), dist(f, fighters[target]), reach(f))  # o poder de longe (o lendário)
        restore = f.get("spell_heal", 0.0)
        spill = 0.0
        extra = petskills.take_surplus(f, True) * f.get("splash0", f["splash"])  # a sobra da garra (o I12): poderes inteiros a mais neste estouro
        for j in hit:
            g = fighters[j]
            size = (f["splash"] + extra) * petpower.POWER_K * star * echo
            if f.get("spell_crit") and rng.random() < petpower.crit(f["crit"], 100 * f.get("crit_band", 0.0)) * f["spell_crit"]:  # o poder que acerta crítico (o lendário)
                size *= CRIT_K + f["critdmg"]
            dmg = size * edge(f, g) * mitigate(g, True, size) * resist(f, g)
            if j == target:
                before = g["hp"]
                dealt = hurt(i, j, dmg * focus * (1 - restore), 2)
                spill = max(0.0, dealt - before) * f.get("overflow_spell", 0.0)
                if restore:
                    heal(i, min(before, dealt) * restore / (1 - restore))
            else:
                hurt(i, j, dmg * V2.get("aoe_k", 1.0), 2)  # o protótipo: os vizinhos do alvo levam tanto do estouro
        extra = f.get("spread", 0.0) * V2.get("vastidao_alvo", petskills.SPREAD_ON)  # a Vastidão: os alvos a mais, perto do alvo
        if extra:
            n = int(extra) + (rng.random() < extra % 1)
            near = sorted((k for k in foes_of(i) if k not in hit and fighters[k]["hp"] > 0
                           and dist(fighters[k], fighters[target]) <= reach(f)), key=lambda k: (dist(fighters[k], fighters[target]), k))[:n]
            for k in near:
                g = fighters[k]
                size = f["splash"] * petpower.POWER_K * star * echo * petskills.SPREAD_K
                hurt(i, k, size * edge(f, g) * mitigate(g, True, size) * resist(f, g), 2)
                hit.append(k)
        if spill:
            others = [j for j in hit if j != target and fighters[j]["hp"] > 0]
            if others:
                hurt(i, min(others, key=lambda j: (dist(fighters[j], fighters[target]), j)), spill, 2)
        hops = fx.pop("chain", 0)
        if hops:  # a Corrente a mais dos talentos só vale para quem é do raio (como na defesa)
            own = "chain" in petpower.power(f["element"])["fx"]
            hit = chain(i, target, hops + (f["chain_add"] if own else 0), f["splash"] * CHAIN_K * (1 if own else SPICE_CHAIN), list(hit))
        for j in hit:
            affect(i, j, fx, f["splash"], edge(f, fighters[j]) * petpower.POWER_LONG * f["fx_k"], f["fx_k"] ** FX_DEEP)
        powers.append([round(t, 1), i, round(tx, 1), round(ty, 1), f["element"] or "neutro", hit, second, f["spice"] if second else 0.0])
        return hit

    def together(group: list[int], target: int) -> None:
        """O combo: o estouro maior, com a soma de quem soltou, mais forte com o laço, e o efeito do par."""
        els = [fighters[j]["element"] for j in group]
        other = next((e for e in els[1:] if e != els[0]), els[1])
        c = petpower.combo(els[0], other)
        fx = dict(c["fx"])
        tie = max((fighters[a]["bonds"].get(fighters[b]["row"]["id"], 0) for a in group for b in group if a != b), default=0)
        total = sum(fighters[j]["splash"] for j in group)
        boom = total * petpower.COMBO_K * (1 + fx.pop("bonus", 0.0)) * (1 + pet.BOND_K * tie)
        tx, ty = fighters[target]["x"], fighters[target]["y"]
        hit = [j for j in foes_of(group[0]) if math.hypot(fighters[j]["x"] - tx, fighters[j]["y"] - ty) <= petpower.COMBO_RADIUS]
        for j in hit:
            hurt(group[0], j, boom * mitigate(fighters[j], True, boom), 5, tuple(els))
        hops = fx.pop("chain", 0)
        if hops:
            hit = chain(group[0], target, hops, total * CHAIN_K * .5, list(hit))
        pull = fx.pop("pull", False)
        for j in hit:
            affect(group[0], j, fx, total * .5, 1.0)
            if pull:  # o Ímã junta todos no ponto
                g = fighters[j]
                before = (g["x"], g["y"])
                g["x"], g["y"] = tx + (g["x"] - tx) * .2, ty + (g["y"] - ty) * .2
                keep(g, jump=before)
        for a in group:  # o laço cresce com o combo
            for b in group:
                if a != b:
                    other_id = fighters[b]["row"]["id"]
                    fighters[a]["combos"][other_id] = fighters[a]["combos"].get(other_id, 0) + 1
        combos.append([round(t, 1), group, round(tx, 1), round(ty, 1), c["key"], tie, round(boom), hit])

    def power(i: int, target: int) -> None:
        """O poder sai; os parceiros com o poder pela metade que alcançam o ponto às vezes soltam junto (o combo, em
        `petpower.COMBO_CHANCE` das vezes; quando o sorteio falha, eles guardam a garra)."""
        ready = [j for j in alive() if j != i and side[j] == side[i] and not on(fighters[j], "stun")
                 and not (support.active and (support.aid_due(j) or support.holding(j, t) or
                                             (fighters[j].get("aid_call") and pending_returns(j))))
                 and petdefense.half(fighters[j]["charge"], every(fighters[j]), every(fighters[i]))
                 and petskills.joins_combo(fighters[j], t)  # quem segura o poder (a Fúria, o Avatar, o Meteoro) não solta junto (G6)
                 and dist(fighters[j], fighters[target]) <= reach(fighters[j]) + petpower.JOIN_REACH]
        if support.active and cast_aid(i):
            before = fighters[i]["charge"]
            fighters[i]["charge"] = max(0.0, before - every(fighters[i]))
            fighters[i]["cd"] = max(fighters[i]["cd"], .6)
            keep_charge(i, before)
            return
        group = [i] + (ready if ready and combo_rng.random() < petpower.COMBO_CHANCE else [])
        for j in group:
            # quem soltou guarda a sobra do golpe (a garra no ritmo do centro é fracionada); quem soltou junto zera
            before = fighters[j]["charge"]
            fighters[j]["charge"] = max(0.0, fighters[j]["charge"] - every(fighters[j])) if j == i else 0
            keep_charge(j, before)
            fighters[j]["cd"] = max(fighters[j]["cd"], .6)
            if support.active and j != i:
                cast_aid(j)  # o parceiro também gastou um poder e adianta sua próxima bolha
            g = fighters[j]
            if g.get("sk_mode") == "leque" and t < g["sk_until"]:  # o Leque: o poder sai em vários, cada um mais fraco
                sk = g["skill"]
                others = sorted((k for k in foes_of(j) if k != target and dist(g, fighters[k]) <= reach(g) * 1.3),
                                key=lambda k: (dist(g, fighters[k]), k))[:sk["targets"] - 1]
                keep_s = g["splash"]
                g["splash"] = keep_s * sk["k"]
                for k in [target] + others:
                    fire(j, k)
                g["splash"] = keep_s
                skills.append([round(t, 1), j, "leque", 1 + len(others)])
                continue
            fire(j, target)
        if len(group) >= 2:
            together(group, target)

    def strike(i: int, j: int) -> None:
        """O golpe de todo dia: acerta ou erra (a destreza contra a velocidade, e o humor frustrado), o crítico, o golpe
        duplo, o efeito pequeno do elemento e a faísca do Raio."""
        f, g = fighters[i], fighters[j]
        if support.active and (f.get("aid_heal") or f.get("aid_cleanse")) and support_basic(i):
            return
        # de longe erra mais, e preso ou tonto não se esquiva (`aim`, a mesma regra contra o chefão)
        sure = f.get("sk_sure")
        chance = 1.0 if sure else aim(f["dex"], g["vel"], dist(f, g), reach(f), on(g, "slow"), bool(on(g, "root") or on(g, "stun")), md(f, "miss"))
        if rng.random() >= chance:
            shots.append([round(t, 1), i, j, 0, 3])
            talent_memory[i].pop("streak", None)
            f["sk_hits"] = 0  # a esquiva quebra a sequência da Fúria
            return
        if f.get("skill"):
            f["sk_hits"], f["sk_tgt"] = (f["sk_hits"] + 1, j) if f["sk_tgt"] == j else (1, j)
        crit = sure or f.get("sk_crit") or rng.random() < petpower.crit(f["crit"] + md(f, "crit"), 100 * f.get("crit_band", 0.0))
        f["sk_crit"] = False
        pierce = min(1.0, f.get("pierce", 0.0)) if crit else 0.0  # o crítico que atravessa (o lendário, a Ponta da Lança): a defesa segura menos
        base = edge(f, g) * (through(g["armor"] * (on(g, "crack") or 1.0) * (1 - pierce), False, f["dmg"]) if pierce else mitigate(g, False, f["dmg"]))
        dmg = f["dmg"] * (1 + md(f, "dmg")) * base * rng.uniform(*LUCK) * (CRIT_K + f["critdmg"] if crit else 1)
        if sure:  # o Tiro certeiro
            dmg *= f["skill"]["k"]
            f["sk_sure"] = False
            skills.append([round(t, 1), i, "tiro", 1])
        elif f["sk_mode"] == "furia" and t < f["sk_until"]:  # a Fúria: a garra vira golpe mais forte
            dmg *= f["skill"]["k"]
        if support.active:
            dmg = support.hit(i, j, t, dmg, mates(i))
        standing = g["hp"] > 0
        hurt(i, j, dmg + talent_memory[i].pop("riposte", 0.0) * base, 1 if crit else 0)
        if standing and g["hp"] <= 0 and V2.get("execucao_abate") and "execucao" in f["talents"]:  # a variante de teste do A3: o abate
            f["charge"] = min(full(f), f["charge"] + V2["execucao_abate"] * every(f))  # devolve a garra de um tanto do poder e a
            keep_charge(i)  # recarga da habilidade (a Execução, a pedra do golpe)
            f["sk_ready"] = min(f.get("sk_ready", 0.0), t)
        if f["sk_mode"] == "ferrao" and t < f["sk_until"] and g["hp"] > 0:  # o Ferrão (a candidata): a fração da vida máxima de quem leva
            hurt(i, j, f["skill"]["pct"] * g["hp_max"], 11)
        if f["disrupt"] and g["charge"] > 0 and rng.random() < f["disrupt"]:  # o Golpe firme quebra a concentração: tira garra (o poder atrasa)
            g["charge"] = max(0.0, g["charge"] - 1)  # a garra fracionada (o ritmo do centro) não fica negativa
            keep_charge(j)
            marks.append([round(t, 1), round(t + .4, 1), "disrupt", j])
        if g["hp"] > 0:
            cut = pettalents.bleed_cut(g["st"].get("bleed"), t, i, f.get("bleed_cashout", 0.0)) if crit else 0.0
            if cut:
                cut *= 1 + on(g, "vuln")
                if support.active:
                    cut = support_damage(j, cut)
                g["hp"] = max(0.0, g["hp"] - cut)
                shots.append([round(t, 1), i, j, round(cut, 1), 4])
            elif f["bleed"]:
                mark(g, "bleed", BLEED_TIME, dmg * f["bleed"] / BLEED_TIME, i)
        double = f["double"] + pettalents.streak(talent_memory[i], j, f.get("hunt_streak", 0.0))
        if double and g["hp"] > 0 and rng.random() < double:
            hurt(i, j, dmg, 1 if crit else 0)
            talent_memory[i].pop("streak", None)
        hit = petpower.basic(f["element"])
        chance = max(hit.get("chance", 1.0), f["basic_chance"])
        if hit["fx"] and (chance >= 1 or rng.random() < chance):
            fx = dict(hit["fx"])
            if fx.pop("chain", 0):  # a faísca pula para o vizinho; sem vizinho, estala de novo no mesmo
                near = sorted((k for k in foes_of(i) if k != j and dist(fighters[k], g) <= CHAIN_REACH / 2), key=lambda k: (dist(fighters[k], g), k))
                for k in near[:1 + f["chain_add"] // 2] or ([j] if g["hp"] > 0 else []):
                    hurt(i, k, dmg * petpower.BASIC_CHAIN * (1 if k != j else SOLO_CHAIN), 6)
            affect(i, j, fx, dmg, edge(f, g) * f["fx_k"], f["fx_k"] ** FX_DEEP)

    def occasion(i: int, target: int) -> float:
        """A ocasião (o sentido da rede, `petskills`): a hora certa da habilidade dele, lida no campo."""
        me, foe = fighters[i], fighters[target]
        sk = me["skill"]
        sense, r = petskills.SKILLS[sk["key"]]["sense"], reach(me)
        foes = foes_of(i)
        if sense == "sequencia":  # a Fúria: os acertos seguidos no alvo
            return min(1.0, me["sk_hits"] / max(1, sk["hits"])) if me["sk_tgt"] == target else 0.0
        if sense == "alvo_esquivo":  # o Tiro: o alvo que ele erra, e o ferido
            return min(1.0, 1.5 * (1 - aim(me["dex"], foe["vel"], dist(me, foe), r)) + (.4 if foe["hp"] < .4 * foe["hp_max"] else 0.0))
        if sense == "colado":  # a Cambalhota: alguém perto demais
            return 1.0 if any(dist(me, fighters[j]) < .45 * r for j in foes) else 0.0
        if sense == "espalhados":  # o Leque: dois ou mais no alcance, longe um do outro
            near = [j for j in foes if dist(me, fighters[j]) <= r * 1.3]
            return min(1.0, .5 * (len(near) - 1))
        if sense == "juntos":  # o Meteoro: os inimigos juntos perto do alvo
            close = [j for j in foes if j != target and dist(fighters[j], foe) <= petpower.POWER_RADIUS * me["radius"] * sk["radius"]]
            return min(1.0, .45 * len(close))
        if sense == "no_alcance":  # o Avatar: inimigos ao alcance
            return min(1.0, .35 * sum(dist(me, fighters[j]) <= r for j in foes))
        if sense == "longe":  # a Investida: o alvo fora do alcance, ou um amigo apanhando
            loose = [j for j in foes if fighters[j]["target"] in mates(i)]
            return min(1.0, (.9 if dist(me, foe) > r else 0.0) + .4 * len(loose))
        if sense == "amigo_apanhando":  # o Brado
            loose = [j for j in foes if fighters[j]["target"] in mates(i)]
            return min(1.0, .5 * len(loose) + (.5 if dist(me, foe) > r else 0.0))
        if sense == "vida_grande":  # o Ferrão (a candidata): o alvo com mais vida que ele
            return min(1.0, max(0.0, foe["hp_max"] / me["hp_max"] - .6))
        if sense == "apanhando":  # a Carapaça: quem está nele, e a vida que já foi
            on_me = sum(fighters[j]["target"] == i for j in foes)
            return min(1.0, .35 * on_me + (1 - me["hp"] / me["hp_max"]) * .8)
        return 0.0

    def skill_ready(i: int, j: int) -> bool:
        f = fighters[i]
        sk = f.get("skill")
        if not sk or f["stance"] != "especial" or t < f["sk_ready"] or f["charge"] < sk["garra"] or f["sk_mode"] and t < f["sk_until"]:
            return False
        if sk["key"] == "furia":
            return f["sk_tgt"] == j and f["sk_hits"] >= sk["hits"] and f["charge"] >= sk["spend"]
        return True

    def use_skill(i: int, j: int) -> bool:
        """A habilidade sai (a garra dela e a recarga); devolve se ela tomou o lugar do golpe deste passo."""
        f, g = fighters[i], fighters[j]
        sk = f["skill"]
        key = sk["key"]
        before = f["charge"]
        f["charge"] -= sk["garra"]
        keep_charge(i, before)
        f["sk_ready"] = t + sk["cd"]
        if key in petskills.MODES:  # os modos
            f["sk_mode"], f["sk_until"] = key, t + sk["dur"]
            open_modes[i] = [round(t, 1), i, key, 0]
            skills.append(open_modes[i])
            marks.append([round(t, 1), round(t + sk["dur"], 1), key, i])
            return False
        if key == "tiro":  # mira e atira: o próximo golpe não erra e crita
            f["sk_sure"] = True
            f["cd"] = max(f["cd"], sk["aim"])
            return True
        if key == "cambalhota":  # salta para longe do mais perto
            near = min(foes_of(i), key=lambda k: dist(f, fighters[k]))
            d = dist(f, fighters[near]) or 1.0
            before = (f["x"], f["y"])
            jump = sk["jump"] / zoom
            f["x"] += (f["x"] - fighters[near]["x"]) / d * jump
            f["y"] += (f["y"] - fighters[near]["y"]) / d * jump * .5
            keep(f, jump=before)
            f["sk_crit"] = True
            skills.append([round(t, 1), i, key, 1])
            return True
        if key == "meteoro":  # cai depois, no ponto
            meteors.append([t + sk["delay"], i, g["x"], g["y"]])
            marks.append([round(t, 1), round(t + sk["delay"], 1), "meteoro", j])
            return True
        if key == "investida":  # vira pedra, salta até o alvo e atordoa em volta
            before = (f["x"], f["y"])
            d = dist(f, g) or 1.0
            f["x"], f["y"] = g["x"] - (g["x"] - f["x"]) / d * SEP, g["y"] - (g["y"] - f["y"]) / d * SEP
            keep(f, jump=before)
            f["tguard"] = (t + sk["guard_dur"], sk["guard"])
            hit = [k for k in foes_of(i) if dist(fighters[k], g) <= sk["radius"]]
            for k in hit:
                hurt(i, k, f["dmg"] * sk["k"] * mitigate(fighters[k], False, f["dmg"]), 0)
                mark(fighters[k], "stun", sk["stun"])
            skills.append([round(t, 1), i, key, len(hit)])
            return True
        if key == "brado":  # puxa, chama e guarda
            pulled = [k for k in foes_of(i) if dist(fighters[k], f) <= sk["reach"]]
            for k in pulled:
                h = fighters[k]
                before = (h["x"], h["y"])
                h["x"], h["y"] = f["x"] + (h["x"] - f["x"]) * .35, f["y"] + (h["y"] - f["y"]) * .35
                keep(h, jump=before)
                h.update(target=i, aid_taunt=(t + sk["taunt"], i))
            f["tguard"] = (t + sk["taunt"], sk["guard"])
            skills.append([round(t, 1), i, key, len(pulled)])
            return True
        if key == "carapaca":  # a casca: segura e estoura depois
            f["shell"] = [t + sk["dur"], sk["cap"] * f["hp_max"], 0.0]
            f["shell_by"] = {}  # quem bateu na casca, e quanto (só a variante de teste do H9 lê)
            skills.append([round(t, 1), i, key, 0])
            return True
        return False

    def skill_tick() -> None:
        """O que a habilidade faz com o tempo: o Meteoro que cai, a Carapaça que estoura, o modo que acaba."""
        for m in [m for m in meteors if t >= m[0]]:
            meteors.remove(m)
            i = m[1]
            f = fighters[i]
            if f["hp"] <= 0 and f["down"] is not None:
                continue
            sk = f["skill"]
            hit = [j for j in foes_of(i) if math.hypot(fighters[j]["x"] - m[2], fighters[j]["y"] - m[3]) <= petpower.POWER_RADIUS * f["radius"] * sk["radius"]]
            size = f["splash"] * petpower.POWER_K * (sk["k"] + petskills.take_surplus(f))  # a sobra da garra: o Meteoro maior (o I12)
            for j in hit:
                hurt(i, j, size * edge(f, fighters[j]) * mitigate(fighters[j], True, size) * resist(f, fighters[j]), 2)
            fx = petpower.power(f["element"])["fx"]
            for j in hit:
                affect(i, j, dict(fx), f["splash"], edge(f, fighters[j]) * petpower.POWER_LONG * f["fx_k"], f["fx_k"] ** FX_DEEP)
            powers.append([round(t, 1), i, round(m[2], 1), round(m[3], 1), f["element"] or "neutro", hit, None, 0.0])
            skills.append([round(t, 1), i, "meteoro", len(hit)])
        for i in alive():
            f = fighters[i]
            sh = f.get("shell")
            if sh and (t >= sh[0] or sh[2] >= sh[1]):  # a Carapaça estoura com o que segurou
                f["shell"] = None
                if shell_back(f):  # o H9 (a rodada 3): cada um que bateu leva de volta a parte dele, onde estiver (em volta, com o raio
                    # 12, o estouro não pegava ninguém em 81% das vezes: quem bate fica a 18–24)
                    by = f.pop("shell_by", {})
                    hit = [j for j in foes_of(i) if by.get(j)]
                    for j in hit:
                        hurt(i, j, by[j] * shell_back(f), 9)
                else:
                    hit = [j for j in foes_of(i) if dist(fighters[j], f) <= f["skill"]["radius"]]
                    for j in hit:
                        hurt(i, j, sh[2] * f["skill"]["k"], 9)
                skills.append([round(t, 1), i, "carapaca", len(hit), round(sh[2])])  # e o quanto ela segurou (o H9: o estouro de verdade)
            if f["sk_mode"] == "furia" and (f["charge"] < f["skill"]["spend"] or f["sk_tgt"] != f["target"]):
                f["sk_until"] = min(f["sk_until"], t)  # acabou a garra ou trocou de alvo: a fúria acaba
                for m in reversed(marks):  # e a reprise mostra o fim de verdade, não o previsto (G2)
                    if m[3] == i and m[2] == "furia":
                        m[1] = min(m[1], round(t, 1))
                        break
            if f["sk_mode"] and t >= f["sk_until"]:
                f["sk_mode"] = None
                if (row := open_modes.pop(i, None)) is not None:
                    row.append(round(f["sk_until"], 1))

    def pick(i: int) -> int | None:
        """O alvo: o que o parceiro acaba de acertar com o poder (para o combo); senão quem desafiou e quem foi desafiado
        se procuram, e os outros vão no rival, se ele está, ou no mais perto e mais ferido."""
        me, foes = fighters[i], foes_of(i)
        if not foes:
            return None
        forced = me.get("aid_taunt")
        if forced and forced[0] > t and forced[1] in foes:
            return forced[1]
        lean = me["lean"]["target"]  # o jeito dele (`petlean`): em quem ele vai antes da regra de sempre
        if "attacker" in lean and me["hit_by"] in foes and t - me["hit_at"] <= 2 * STUNG:  # o Esquentado corre atrás de quem o acertou
            return me["hit_by"]
        friends = me["friends"]  # as Paixões de Amizade (`petmoments.friends`): o amigo apanhando o chama, perto ou longe
        if friends:
            pals = [j for j in alive() if j != i and fighters[j]["row"]["name"] in friends]
            threat = [j for j in foes if fighters[j].get("target") in pals]
            if threat:
                return min(threat, key=lambda j: (dist(me, fighters[j]), j))
        if "cover" in lean:  # cobre o parceiro: vai em quem está batendo nele
            near = [j for j in alive() if j != i and side[j] == side[i] and dist(me, fighters[j]) <= MATE_NEAR]
            threat = [j for j in foes if fighters[j].get("target") in near]
            if threat:
                return min(threat, key=lambda j: (dist(me, fighters[j]), j))
        if "sticky" in lean and me.get("target") in foes:  # o Teimoso não troca de alvo
            return me["target"]
        if shooter(me):  # o Atirador vai no mais frágil ao alcance (a vida, a guarda e os espinhos): o detector, 15/12/2026
            called = [j for j in foes if fighters[j]["taunt"] and taunt_calls(me, fighters[j])  # a Provocação do grau V chama até
                      and dist(me, fighters[j]) <= reach(me) * V2.get("provoca_alcance", petskills.TAUNT_SHOOTER_REACH)]  # ele, colado
            if called:
                return min(called, key=lambda j: (dist(me, fighters[j]), j))
            close = [j for j in foes if dist(me, fighters[j]) <= reach(me) * 1.5] or foes
            return min(close, key=lambda j: (fighters[j]["hp"] * (1 + fighters[j]["guard"] + fighters[j]["thorns"]), j))
        recent = {p[1]: p[5] for p in powers if p[0] >= t - 2.0}  # quem soltou o poder agora há pouco e em quem
        focus = [] if "no_mate" in me["lean"]["rules"] else [j for j in foes if any(side[w] == side[i] and j in hit for w, hit in recent.items() if w != i)]
        rivals = me["state"].get("rivals") or {}
        taunt = [j for j in foes if fighters[j]["taunt"] and dist(me, fighters[j]) <= reach(me) * TAUNT_REACH  # a Provocação chama quem está perto
                 and taunt_calls(me, fighters[j])]  # o Atirador (a pedra do golpe) só cai na Provocação do grau V
        chosen = focus or taunt or [j for j in foes if hunt and (i, j) in ((0, 1), (1, 0))]
        if not chosen:  # o rancor: quanto mais ele deve ao rival, mais vezes vai nele (a dívida é a de `owed`)
            chosen = [j for j in foes if str(fighters[j]["row"]["id"]) in rivals
                      and rng.random() < GRUDGE_FOCUS + (1 - GRUDGE_FOCUS) * owed(me["state"], fighters[j]["row"]["id"])]
        if chosen:
            return min(chosen, key=lambda j: (dist(me, fighters[j]), j))
        hurt_k = 90 if "wounded" in lean else 30  # o Oportunista pesa mais o ferido
        return min(foes, key=lambda j: (dist(me, fighters[j]) + hurt_k * fighters[j]["hp"] / fighters[j]["hp_max"], j))

    context = "arena" if last else "desafio" if hunt else "treino_luta"
    if any(f.get("puppet") for f in fighters):
        context = "treino_luta"

    def decide(i: int) -> None:
        """A rede escolhe o jeito para o próximo trecho, com o que ele sente agora; o humor que dispara mexe nas forças."""
        nonlocal decision
        me = fighters[i]
        target = pick(i)
        me["target"] = target
        if target is None or me.get("puppet"):
            return
        foe = fighters[target]
        ahead = .5 + (me["hp"] / me["hp_max"] - foe["hp"] / foe["hp_max"]) / 2 + .1 * pet.edge(me["element"], foe["element"])
        rivals = me["state"].get("rivals") or {}
        rival = 1.0 if hunt and (i, target) in ((0, 1), (1, 0)) else .6 + .4 * owed(me["state"], foe["row"]["id"]) if str(foe["row"]["id"]) in rivals else .6
        base = pet.senses(me["state"], now)
        mate = any(dist(me, fighters[j]) <= MATE_NEAR for j in alive() if j != i and side[j] == side[i])
        felt = pet.senses(me["state"], now, rival=rival, vantagem=pet._clamp(ahead, 0, 1),
                          dor=max(base["dor"], (1 - me["hp"] / me["hp_max"]) * PAIN), vinculo=1.0 if mate else base["vinculo"])
        gap = foe.get("rating", 0.0) - me.get("rating", 0.0)
        on = petlean.situation(t, len(alive()), mate, str(foe["row"]["id"]) in rivals, gap, me["hp"] / me["hp_max"],
                               foe["hp"] / foe["hp_max"], ahead, t - me["hit_at"] <= 2 * STUNG)
        felt = petlean.felt(me["lean"], felt, on)  # o jeito dele muda o que ele sente
        if me.get("skill"):
            felt["ocasiao"] = occasion(i, target)
        decision += 1
        activity = pet._brain(me["row"], me["state"], felt, (salt * 4096 + decision * 8 + i) & 0x7FFFFFFF, ms=BRAIN_MS, where=context, group=petbrain.FIGHT)
        net = activity.winner(petbrain.FIGHT)
        move = net or "hesita"
        chosen_trace = petbrain.trace(activity, move)
        me["trace"] = petbrain.merge(me["trace"], chosen_trace)
        me["mood"] = petbrain.drive(activity)["mods"]
        keep_charge(i)
        why = "rede"  # o porquê de o jeito que vale não ser o da rede (`petbehavior.REASONS`)
        rules = me["lean"]["rules"]  # as regras que o jeito dele dobra (`petlean`): o porquê vira `jeito`
        if net and me["lean"]["nudge"]:  # a inclinação: numa situação certa, a chance de trocar a escolha da rede
            leaned = petlean.nudge(me["lean"], move, on, rng.random)
            if leaned and leaned != move:
                move, why = leaned, "jeito"
        if net is None:  # a rede quieta não é medo: na arena, quem não escolheu nada vai para a briga
            if ("alone_hesitates" in rules and not mate) or ("equal_hesitates" in rules and abs(gap) <= petlean.EQUAL):
                move, why = "hesita", "jeito"  # o Leal sozinho e o Desacreditado contra quem tem a força dele hesitam
            else:
                move, why = "ataca", "quieta"
        if move == "hesita" and t - me["hit_at"] <= STUNG * (2 if "long_revenge" in rules else 1):  # apanhou agora há pouco: revida
            if "no_revenge" in rules:
                pass  # o Sangue-frio não revida: a escolha da rede vale
            else:
                move, why = "ataca", "revida" if t - me["hit_at"] <= STUNG else "jeito"
        mode = (me.get("decide") or V2.get("decide", "rede")) if me.get("skill") else "rede"  # a régua: um lutador pode decidir de outro jeito
        if mode == "acaso":  # a régua: a moeda no lugar da rede, com a mesma frequência
            move = "especial" if rng.random() < V2.get("p_especial", .25) else ("ataca" if move == "especial" else move)
        elif mode == "sempre":
            move = "especial"
        elif mode == "nunca" and move == "especial":
            move = "ataca"
        if move == "especial" and not me.get("skill") and me["charge"] < every(me) // 2:  # ainda sem garra para cercar: avança
            move, why = "ataca", "sem_garra"
        elif move == "especial" and not me.get("skill") and "full_charge" in rules and me["charge"] < every(me):  # o Paciente espera a garra cheia
            move, why = "defende", "jeito"
        if move == "defende" and me["guards"] >= GUARD_TIRES:  # a guarda cansa: ninguém passa a luta atrás do escudo
            move, why = "ataca", "guarda_cansou"
        if why == "rede":  # o crédito por jogada (`petmind`): o trecho desta decisão vale pelo que ela causou
            petmind.segment(me, t, move, chosen_trace, mate)
        else:
            petmind.drop(me, t)
        key = petbehavior.seen_key(context, net, move, why, mate)  # a decisão, contada (a leitura do comportamento)
        me["seen"][key] = me["seen"].get(key, 0) + 1
        me["guards"] = me["guards"] + 1 if move == "defende" else 0
        if move != me["stance"] or not stance_log or not any(s[1] == i for s in stance_log):
            stance_log.append([round(t, 1), i, move])
        petmetrics.note(me["row"]["user_id"], "rede", f"aplica:{context}:{move}")
        me["stance"] = move
        me["strafe"] = 1 if rng.random() < .5 else -1  # para que lado ele rodeia nesse trecho

    def walk(i: int) -> None:
        """Um passo: o jeito diz para onde (a distância do alvo, o parceiro, a fuga), e a lentidão e o chão decidem quanto."""
        me = fighters[i]
        if me["target"] is not None and fighters[me["target"]]["hp"] <= 0:  # o alvo caiu: outro
            me["target"] = pick(i)
        if me["target"] is None or on(me, "stun") or on(me, "root") or me.get("still"):
            me["vx"] = me["vy"] = 0.0
            me["back"] = False
            return
        foe, r = fighters[me["target"]], reach(me)
        d = dist(me, foe) or .01
        ux, uy = (foe["x"] - me["x"]) / d, (foe["y"] - me["y"]) / d  # para o alvo
        go, side_k = 0.0, CIRCLE  # para a frente (negativo: para trás) e o quanto rodeia
        stance = me["stance"]
        if stance in ("ataca", "especial"):
            theirs = reach(foe)
            if r > theirs + 2:  # alcança mais longe: fica fora do alcance dele e bate de lá (quem é mais rápido decide)
                want = min(r * .92, theirs + (r - theirs) * .6)
                go = 1.0 if d > want else -.75 if d < want - 1.5 else 0.0  # de costas anda mais devagar
            else:
                want = r * (.8 if stance == "ataca" else .95)
                go = 1.0 if d > want else -.6 if d < want * .55 else 0.0
                if theirs > r + 2 and d > r:  # o outro alcança mais longe: corre direto, sem rodear
                    side_k = 0.0
        elif stance == "defende":
            partners = mates(i)
            mate = min(partners, key=lambda j: dist(me, fighters[j])) if partners else None
            if mate is not None and dist(me, fighters[mate]) > 14:  # cola no parceiro
                m = fighters[mate]
                dm = dist(me, m)
                ux, uy, go, side_k = (m["x"] - me["x"]) / dm, (m["y"] - me["y"]) / dm, .6, 0.0
            else:
                go = -.6 if d < r * .9 else 0.0
        else:  # recua: foge do mais perto
            near = min(foes_of(i), key=lambda j: dist(me, fighters[j]))
            n_ = fighters[near]
            dn = dist(me, n_) or .01
            ux, uy, go, side_k = (n_["x"] - me["x"]) / dn, (n_["y"] - me["y"]) / dn, -.8, .2
        if me.get("aid_step") and support.active:
            ally = me.get("rescue_target")
            if ally not in mates(i):
                ally = None
            if ally is None:
                near = [j for j in mates(i) if support.reach(i) < dist(me, fighters[j]) <= support.rescue_reach(i)]
                ally = support.step(i, t, near, [f["hp"] for f in fighters], [f["hp_max"] for f in fighters])
            me["rescue_target"] = ally
            if ally is not None:
                partner = fighters[ally]
                distance = dist(me, partner)
                if distance > SEP + 1:
                    ux, uy = (partner["x"] - me["x"]) / distance, (partner["y"] - me["y"]) / distance
                    go, side_k = 1.0, 0.0
                else:
                    me["rescue_target"] = None
                    if me.get("aid_front"):
                        assailants = [j for j in foes_of(i) if fighters[j]["target"] == ally]
                        if assailants:
                            attacker = min(assailants, key=lambda j: dist(fighters[j], partner))
                            fighters[attacker].update(target=i, aid_taunt=(t + 2.0, i))
        vx = ux * go + -uy * side_k * me.get("strafe", 1)
        vy = uy * go + ux * side_k * me.get("strafe", 1)
        norm = math.hypot(vx, vy)
        speed = me["speed"] / zoom * (1 - on(me, "slow")) * (1 - aura(i))
        if norm > 1:
            vx, vy = vx / norm, vy / norm
        nx, ny = me["x"] + vx * speed * DT, me["y"] + vy * speed * DT
        if (nx <= 3 or nx >= W - 3) and stance == "hesita":  # encurralado na beirada: desliza pela parede
            ny += (1 if me["y"] < H / 2 else -1) * speed * DT * .7
        me["x"], me["y"] = nx, ny
        keep(me)
        turned = abs(vx - me["vx"]) + abs(vy - me["vy"]) > .25
        me["vx"], me["vy"], me["back"] = vx, vy, go < 0 and stance in ("ataca", "especial") and not recoils(me)  # o Atirador recua sem perder o ritmo
        if turned or t - me["keys"][-1][0] >= 1.0:
            me["keys"].append([round(t, 1), round(me["x"], 1), round(me["y"], 1)])

    def aura(i: int) -> float:
        """A lentidão em volta de quem está perto (a defesa, a Pele de pedra, a Guarda): anda e bate mais devagar."""
        me = fighters[i]
        return min(SLOW_TOP, max((fighters[j]["slow"] + md(fighters[j], "slow") for j in foes_of(i)
                            if dist(me, fighters[j]) <= reach(fighters[j]) * AURA), default=0.0))

    def apart() -> None:
        """Ninguém fica em cima do outro: quem está perto demais se afasta um pouco."""
        live = alive()
        for a in live:
            for b in live:
                if a < b:
                    f, g = fighters[a], fighters[b]
                    d = dist(f, g)
                    if d < SEP:
                        k = (SEP - d) / 2 / (d or 1.0)
                        dx, dy = (f["x"] - g["x"]) * k if d else .5, (f["y"] - g["y"]) * k
                        a_k, b_k = (0, 2) if f.get("still") else (2, 0) if g.get("still") else (1, 1)  # quem não sai do lugar não é empurrado
                        f["x"] += dx * a_k
                        f["y"] += dy * a_k
                        g["x"] -= dx * b_k
                        g["y"] -= dy * b_k
                        keep(f)
                        keep(g)

    def regroup(live: list[int]) -> tuple[list[int], list[int]]:
        """Os times de novo (01/12/2026, o dono: "não deveria ficar em nenhum momento todos do mesmo time vivos e nenhum
        de outro time, nesse momento acontece uma nova formulação de times"): os que estão em pé tiram a aliança entre si
        (`pacts`, então sempre sobram dois lados entre eles) e os caídos também, para quando voltarem. Os lados novos não
        repetem nenhum de antes. Devolve todos e o lado novo de cada um."""
        base, moved, new = max(side) + 1, [], []
        for group in (live, [i for i in range(n) if i not in live and not fighters[i]["out"]]):  # quem não está na areia fica de fora
            if not group:
                continue
            sub = pacts([fighters[i] for i in group], salt * 1024 + len(breaks) + 1, None)
            moved += group
            new += [base + s for s in sub]
            base += len(group)
        return moved, new

    for i, f in enumerate(fighters):
        if not f["out"]:
            keep_charge(i)
    while t < end:
        if support.active:
            support.tick(t)
        while events and events[0][0] <= t + 1e-6:  # quem chega e quem vai embora neste segundo
            e = events.pop(0)
            f = fighters[e[2]]
            if e[1] == "entra" and f["out"]:
                jr = random.Random(f"{salt}:{f['row']['seed']}:{e[0]}:entra")  # o ponto de quem chega, à parte do sorteio da luta
                x, y = jr.choice(SPOTS)
                f.update(hp=f["hp_max"], x=x, y=y, st={}, down=None, out=False, charge=f["every"] // 2, cd=jr.uniform(.3, .8), back=False,
                         stance="ataca", target=None, next=t)
                talent_memory[e[2]].clear()
                _fresh_skill(f)
                f["keys"].append([round(t, 1), round(x, 1), round(y, 1)])
                joins.append([round(t, 1), e[2]])
                keep_charge(e[2])
            elif e[1] == "sai" and not f["out"]:
                f.update(hp=0.0, down=-1e9, out=True, target=None)
                if support.active:
                    support.reset_life(e[2])
                f["keys"].append([round(t, 1), round(f["x"], 1), round(f["y"], 1)])
                leaves.append([round(t, 1), e[2]])
        if respawn is not None and t < limit:  # quem caiu volta, inteiro, num ponto sorteado (depois do tempo, não volta mais)
            for i, f in enumerate(fighters):
                if f["hp"] <= 0 and f["down"] is not None and not f["out"] and t >= f.get("return_at", f["down"] + respawn) - 1e-6:
                    x, y = rng.choice(SPOTS)
                    f.update(hp=f["hp_max"], x=x, y=y, st={}, down=None, charge=f["every"] // 2, cd=rng.uniform(.3, .8), back=False,
                             stance="ataca", target=None, next=t, breath=0.0, pain=0.0)
                    talent_memory[i].clear()
                    _fresh_skill(f)
                    if support.active:
                        f.pop("return_at", None)
                        f.pop("called", None)
                        support.reset_life(i)
                    f["keys"].append([round(t, 1), round(x, 1), round(y, 1)])
                    ups.append([round(t, 1), i])
                    keep_charge(i)
        for i in alive():  # o fogo queima e a guarda e a fuga juntam garra
            f = fighters[i]
            if t >= limit and last:  # a areia fechada machuca, cada vez mais
                sand = f["hp_max"] * CLOSE_HURT * (1 + closing()) * DT
                f["hp"] = max(0.0, f["hp"] - sand)
                f["sand"] = f.get("sand", 0.0) + sand
                if f["hp"] <= 0 or round(t / DT) % 5 == 0:
                    shots.append([round(t, 1), -1, i, round(f["sand"], 1), 10])
                    f["sand"] = 0.0
            burn = on(f, "burn") + on(f, "bleed")  # o fogo e a ferida da Sangria
            if burn:
                dmg = burn * DT * (1 + on(f, "vuln"))
                if support.active:
                    dmg = sum(support_damage(i, on(f, effect) * DT * (1 + on(f, "vuln")),
                                             "brasa" if effect == "burn" else None)
                              for effect in ("burn", "bleed") if on(f, effect))
                f["hp"] = max(0.0, f["hp"] - dmg)
                f["burned"] = f.get("burned", 0.0) + dmg
            if f.get("burned") and (f["hp"] <= 0 or round(t / DT) % 5 == 0):
                src = (f["st"].get("burn") if on(f, "burn") else None) or f["st"].get("bleed") or [0, 0, -1]
                shots.append([round(t, 1), src[2], i, round(f["burned"], 1), 4])
                f["burned"] = 0.0
            if f["regen"] and f["hp"] > 0:  # o Vigor, o Colosso: as feridas fecham devagar
                heal(i, f["hp_max"] * f["regen"] * DT)
            if f["hp"] > 0 and f.get("recover_control"):
                restored = pettalents.control_recovery(talent_memory[i], bool(on(f, "stun") or on(f, "root")), f["hp"], f["recover_control"])
                if restored:
                    heal(i, restored)
            if f.get("healed", 0.0) >= 1 and round(t / DT) % 5 == 0:
                shots.append([round(t, 1), -1, i, -round(f["healed"], 1), 7])
                f["healed"] = 0.0
            if support.active and support.holding(i, t):
                continue
            if f["stance"] == "defende" and not on(f, "stun"):
                f["breath"] += DT / GUARD_CHARGE
            elif f["stance"] == "hesita":
                f["breath"] += DT / BACK_CHARGE
            if f["breath"] >= 1:
                f["breath"] -= 1
                gift = gain_for(i, 1.0) if support.active else 1
                f["charge"] = min(full(f), f["charge"] + gift)
                keep_charge(i)
        if petskills.garra_model() == 1:  # o poder sai pela garra, sem esperar o golpe: a garra cheia (a dor, o fôlego) solta o
            for i in alive():  # poder no alvo ao alcance, a não ser quem segura o poder, quem junta para o Meteoro ou quem não luta
                f = fighters[i]
                j = f["target"]
                if (f["charge"] >= every(f) and f["cd"] <= 0 and j is not None and fighters[j]["hp"] > 0 and f["stance"] != "hesita"
                        and not on(f, "stun") and not petskills.holds_power(f, t) and not f.get("passive")
                        and dist(f, fighters[j]) <= reach(f) and not (support.active and support.holding(i, t))):
                    power(i, j)
        if meteors or any(f.get("skill") for f in fighters):
            skill_tick()
        for i in alive():
            if t >= fighters[i]["next"] - 1e-6:  # o relógio anda em somas de 0,2: sem a folga, a escolha escorrega um passo
                fighters[i]["next"] = t + DECIDE
                decide(i)
        for i in alive():
            walk(i)
        apart()
        if t >= limit and last:  # a areia aperta todos para o meio
            for i in alive():
                f = fighters[i]
                x, y = f["x"], f["y"]
                keep(f)
                if (x, y) != (f["x"], f["y"]):
                    f["keys"].append([round(t, 1), round(f["x"], 1), round(f["y"], 1)])
        ready = alive()
        rng.shuffle(ready)  # a ordem de cada passo é sorteada, e quem cai neste passo ainda solta o golpe que já saía
        for i in ready:  # bater
            f = fighters[i]
            f["cd"] -= DT
            if f["cd"] > 0:
                continue
            # pronto, mas sem bater (andando fora do alcance, recuando, atordoado): o golpe fica pronto e não se acumula. Antes, o
            # tempo seguia descendo e, no primeiro alcance, o laço dos vários golpes no mesmo passo soltava de uma vez todos os
            # golpes da caminhada: o de 19 golpes/s chegava com uns 100 e derrubava o outro num décimo de segundo (10/12/2026, o
            # relato do dono: "o primeiro que chega no range do outro evapora o outro"; a régua é `bichinho_curvas.py duelo`)
            if f.get("sk_sure") and on(f, "stun"):  # atordoado enquanto mira: perde o Tiro certeiro
                f["sk_sure"] = False
            if f["stance"] == "hesita" or on(f, "stun") or f["target"] is None or f.get("passive") or f.get("rescue_target") is not None:
                f["cd"] = 0.0
                continue
            r = reach(f)
            near = [j for j in foes_of(i) if dist(f, fighters[j]) <= r]
            if not near:
                f["cd"] = 0.0
                continue
            j = f["target"] if f["target"] in near else min(near, key=lambda k: (dist(f, fighters[k]), k))
            rate = f["rate"] * (1 + md(f, "rate")) * (1 - on(f, "slow") / 2) * (1 - aura(i) / 2) * (1 - ROOT_RATE * on(f, "root")) \
                * (GUARD_RATE if f["stance"] == "defende" else 1.0) * (BACK_RATE if f["back"] else 1.0) \
                * (f["skill"]["rate"] if f.get("sk_mode") == "furia" and t < f["sk_until"] else 1.0)
            step = 1 / max(.2, rate)  # o ritmo acima de um golpe por passo dá vários golpes no mesmo passo (sem teto)
            f["cd"] += step
            many = 1
            while f["cd"] <= 0:
                f["cd"] += step
                many += 1
            for _ in range(many):
                if fighters[j]["hp"] <= 0 or f["hp"] <= 0:
                    break
                gain = f.get("gain", 1.0)
                f["charge"] += gain_for(i, gain) if support.active else gain  # no ritmo do centro (`petpower.GARRA_CENTRO`); o treinador, um por golpe
                model = petskills.garra_model()  # o modelo da garra da v2 (o I12): o teto de todos, em poderes
                if model:
                    top = full(f) if model == 1 else max(float(every(f)), petskills.ceiling(f, every(f)) if petskills.holds_power(f, t) else 0.0)
                    if f["charge"] > top:  # o que passa do teto vira a sobra do próximo estouro (o I12); o resto se perde (a régua mede)
                        f["lost"] = f.get("lost", 0.0) + petskills.overflow(f, top, every(f))
                sk = f.get("skill")
                if sk and skill_ready(i, j) and use_skill(i, j):  # a habilidade (`petskills`) toma o lugar do golpe
                    continue
                f["charge"] = petskills.capped(f, t, every(f))  # enquanto o poder espera, a garra não passa do máximo (o contrato, G3)
                mode = f["sk_mode"] if sk and t < f["sk_until"] else None  # o modo vale desde o golpe que o abriu (G8)
                if mode == "furia":  # a Fúria: cada golpe gasta a garra e o poder não sai
                    before = f["charge"]
                    f["charge"] = max(0.0, f["charge"] - sk["spend"])
                    keep_charge(i, before)
                    strike(i, j)
                elif mode == "avatar":  # o Avatar: o golpe vira um pequeno estouro, e o poder espera
                    keep_charge(i)
                    keep_s, keep_r = f["splash"], f["radius"]
                    k, floor = sk["k"], V2.get("avatar_garra", sk.get("floor", 0.0))  # o H6 (a rodada 3): o estouro leva ao menos a garra
                    if floor:  # que o golpe encheria (com o Foco V, um poder por golpe: sem isso o Avatar trocava um poder por 45%)
                        k = max(k, floor * f.get("gain", 1.0) / every(f))
                    f["splash"], f["radius"] = keep_s * k, keep_r * sk["radius"]
                    fire(i, j)
                    f["splash"], f["radius"] = keep_s, keep_r
                elif petskills.saving(f, t) and f["charge"] >= every(f):
                    keep_charge(i)  # guardando a garra para o Meteoro: o golpe sai, o poder espera
                    strike(i, j)
                elif f["charge"] >= every(f) or (not sk and f["stance"] == "especial" and f["charge"] >= every(f) - 1):
                    power(i, j)
                    if model == 1 and f["charge"] >= every(f) and fighters[j]["hp"] > 0:  # o poder sai pela garra: a garra que
                        power(i, j)  # ainda tem um poder solta o segundo no mesmo golpe (o teto é de dois)
                else:
                    keep_charge(i)
                    strike(i, j)
        for i in range(n):  # quem caiu
            f = fighters[i]
            if f.get("endless"):  # o treinador não cai nem com o fogo e os espinhos: a rodada vai até o fim (a sugestão #52 da caixa)
                f["hp"] = f["hp_max"]
            if f["hp"] <= 0 and f["down"] is None:
                if support.active:
                    support.reset_life(i)
                    f.pop("rescue_target", None)
                    f.pop("aid_taunt", None)
                f["down"] = round(t, 1)
                f["keys"].append([round(t, 1), round(f["x"], 1), round(f["y"], 1)])
                downs.append([round(t, 1), i])
        t += DT
        live = alive()
        can_return = respawn is not None and t < limit
        if len({side[i] for i in live}) > 1 or (can_return and len(live) < 2):  # ainda tem briga, ou quem caiu vai voltar
            continue
        if can_return:  # só um time em pé, com volta: os times se refazem na hora (`regroup`)
            moved, new = regroup(live)
        elif not last or len(live) <= 1:
            break
        else:  # só sobraram aliados e a areia fechou: cada um por si
            moved, new = live, [n + i for i in live]
        breaks.append([round(t, 1), moved, new])
        for i, s in zip(moved, new):
            side[i] = s
        if support.active:
            support.reset_alliances()
            for f in fighters:
                f.pop("aid_taunt", None)
                f.pop("rescue_target", None)
        for i in live:
            fighters[i]["target"] = pick(i)
            fighters[i]["next"] = t
    for f in fighters:
        if f["down"] is None:
            f["keys"].append([round(t, 1), round(f["x"], 1), round(f["y"], 1)])
        petmind.close(f, t)  # o último trecho de cada um
    left = alive()
    replay = {"time": round(t, 1), "field": list(FIELD), "tracks": [f["keys"] for f in fighters], "stances": stance_log, "shots": shots,
              "powers": powers, "combos": combos, "fx": marks, "downs": downs, "ups": ups, "breaks": breaks, "close": limit if last else None,
              "joins": joins, "leaves": leaves, "charge": charge_tracks, **({"skills": skills} if skills else {}),
              "hp": [round(f["hp"]) for f in fighters], "hp_max": [f["hp_max"] for f in fighters]}
    if support.active:
        replay.update(support=support.events, support_credit=support.credit)
    if last:  # o campeão: o último em pé; caíram juntos, quem caiu por último (no empate, a sorte); no fim, a mais vida
        if not left:
            final = max(f["down"] for f in fighters)
            return [rng.choice([i for i in range(n) if fighters[i]["down"] == final])], replay
        return [max(left, key=lambda i: (fighters[i]["hp"] / fighters[i]["hp_max"], -i))], replay
    if not left:
        return [1], replay
    score: dict[int, float] = {}
    for i in left:
        score[side[i]] = score.get(side[i], 0.0) + fighters[i]["hp"] / fighters[i]["hp_max"]
    best = max(score.values())
    win = min((s for s, v in score.items() if v == best), key=lambda s: (s != side[1], s))  # no empate, vence o lado de quem foi desafiado
    return [i for i in range(n) if side[i] == win], replay


COMBAT_HIT = {0: "golpe", 1: "critico", 2: "poder", 4: "fogo", 5: "combo", 6: "salto", 8: "guardado", 9: "espinhos", 10: "areia"}


def combat(replay: dict, n: int) -> list[dict]:
    """O que cada um fez e sofreu numa luta, para calibrar (25/11/2026, o dono): o dano dado e recebido por tipo de golpe, a
    cura, os erros, os poderes e os combos soltos, o tempo de cada efeito sofrido, o tempo vivo, as quedas e quanto
    tempo a rede o deixou em cada jeito (`STANCES`). Sai da reprise, então fica no placar mesmo quando ela sai."""
    out = [{"dealt": Counter(), "taken": Counter(), "healed": 0.0, "miss": 0, "powers": 0, "combos": 0,
            "cc_taken": Counter(), "stance": Counter(), "alive": 0.0, "downs": 0} for _ in range(n)]
    for t, i, j, dmg, kind, *_ in replay.get("shots", []):
        if kind == 3:
            if 0 <= i < n:
                out[i]["miss"] += 1
        elif kind == 7:
            if 0 <= j < n:
                out[j]["healed"] -= dmg  # a cura vem como dano negativo
        elif 0 <= j < n:
            label = COMBAT_HIT.get(kind, str(kind))
            out[j]["taken"][label] += dmg
            if 0 <= i < n and i != j:
                out[i]["dealt"][label] += dmg
    for p in replay.get("powers", []):
        if 0 <= p[1] < n:
            out[p[1]]["powers"] += 1
    for c in replay.get("combos", []):
        for i in c[1]:
            if 0 <= i < n:
                out[i]["combos"] += 1
    for start, end, kind, target in replay.get("fx", []):
        if 0 <= target < n:
            out[target]["cc_taken"][kind] += max(0.0, min(end, replay["time"]) - start)
    end = replay.get("time", 0.0)
    stances = sorted(replay.get("stances", []), key=lambda s: s[0])
    for i in range(n):
        mine = [s for s in stances if s[1] == i]
        for a, b in zip(mine, mine[1:] + [[end, i, None]]):
            out[i]["stance"][a[2]] += max(0.0, b[0] - a[0])
        joined = [t for t, j in replay.get("joins", []) if j == i]  # quem chegou no meio vive desde que chegou, e quem saiu, até sair
        life = sorted([(t, 1) for t, j in replay.get("downs", []) if j == i] + [(t, 0) for t, j in replay.get("ups", []) if j == i]
                      + [(t, 0) for t in joined] + [(t, 2) for t, j in replay.get("leaves", []) if j == i])
        since, alive = (None if joined else 0.0), 0.0
        for t, down in life:
            if down and since is not None:
                alive += t - since
                since = None
                out[i]["downs"] += down == 1
            elif not down:
                since = t
        out[i]["alive"] = alive + (end - since if since is not None else 0.0)
    r = lambda c: {k: round(v, 1) for k, v in sorted(c.items()) if v}  # noqa: E731
    return [{"dealt": r(o["dealt"]), "dealt_total": round(sum(o["dealt"].values()), 1), "taken": r(o["taken"]),
             "taken_total": round(sum(o["taken"].values()), 1), "healed": round(o["healed"], 1), "miss": o["miss"], "powers": o["powers"],
             "combos": o["combos"], "cc_taken": r(o["cc_taken"]), "stance": r(o["stance"]),
             "alive": round(o["alive"], 1), "downs": o["downs"],
             **({"support": round(replay["support_credit"][i], 1)} if replay.get("support_credit") else {})} for i, o in enumerate(out)]


# --- o treino com o treinador (19/11/2026, pedido do dono): validar o ataque ou a defesa ------------------------------
# No campo de treino, o treinador segura o saco de pancadas (o ataque: ele não bate nem anda, e a pessoa vê o dano que sai)
# ou parte para cima (a defesa: ele bate e solta o poder, o bichinho só se defende, e a pessoa vê o que ele segura). A luta
# é a da arena (`brawl`), com as regras de lá (`ctx` "pvp") e o tempo do campo. O treinador é do tamanho do bichinho: em
# cada força, a média das forças dele, sem talentos, sem equipamento e sem elemento. O treino não gasta nem rende nada: é
# só a medida (a rede não aprende, a energia não cai)
# --- os pontos da arena contínua (23/11/2026, a sugestão #11 da caixa, a ideia do dono: "matou um é ponto, ajudou é ponto,
# tava no time de quem matou é ponto (não a mesma quantia), foi o último a ficar vivo mais ponto") -----------------------
# O abate é o último golpe antes da queda; a ajuda, ter batido nele nos `HELP` segundos antes (e, desde 23/11, ter soltado
# junto um combo que o acertou nesse tempo: o estouro fica no nome de quem soltou primeiro); o time, estar na aliança de
# quem derrubou; o último, o último em pé quando a areia fecha. Medidos em `scripts/bichinho_arena.py --pontos`
POINTS = {"abate": 3, "ajuda": 2, "time": 1, "ultimo": 3}
HELP = 10.0


def score(replay: dict, side: list[int], champ: int | None) -> list[dict[str, int]]:
    """As ações de cada um numa luta (o abate, a ajuda, o time e o último em pé) e os pontos (`pontos`)."""
    out = [dict.fromkeys(POINTS, 0) for _ in side]
    hits: dict[int, list] = {}
    for s in replay["shots"]:
        if s[1] >= 0 and s[1] != s[2] and s[3] > 0:
            hits.setdefault(s[2], []).append(s)
    sides = list(side)
    breaks = iter(replay.get("breaks", ()))
    split = next(breaks, None)
    for t, down in replay["downs"]:
        while split is not None and split[0] <= t:  # o lado novo (a reprise de antes de 01/12/2026 não traz: cada um por si)
            for k, i in enumerate(split[1]):
                sides[i] = split[2][k] if len(split) > 2 else len(side) + i
            split = next(breaks, None)
        got = [s for s in hits.get(down, []) if s[0] <= t]
        if not got:
            continue
        killer = got[-1][1]
        out[killer]["abate"] += 1
        helped = {s[1] for s in got if s[0] >= t - HELP}
        for c in replay.get("combos", []):  # o combo fica no nome de quem soltou primeiro: quem soltou junto também ajudou
            if t - HELP <= c[0] <= t and down in c[7]:
                helped.update(c[1])
        for who in helped - {killer, down}:
            out[who]["ajuda"] += 1
        for j, sd in enumerate(sides):
            if j not in (killer, down) and sd == sides[killer]:
                out[j]["time"] += 1
    if champ is not None:
        out[champ]["ultimo"] += 1
    for c in out:
        c["pontos"] = sum(POINTS[k] * c[k] for k in POINTS)
    return out


SPAR = {"ataque": "o ataque", "defesa": "a defesa"}
SPAR_TIME = 30.0  # quanto dura a rodada
SPAR_HP = 1_000_000  # a vida do treinador, só a escala da dor: com `endless`, ela volta cheia a cada golpe e ele nunca cai
SPAR_SEED = 0x7E1A0  # a semente do treinador
SPAR_SPOTS = ((22.0, 15.0), (70.0, 15.0))  # onde cada um começa: o bichinho à esquerda e o treinador à direita
HIT_KINDS, POWER_KINDS, DOT_KINDS = (0, 1, 6, 8), (2, 5), (4,)  # o golpe (o comum, o crítico, a faísca e o guardado), o poder e o efeito que fica


def power_secs(f: dict) -> float:
    """De quantos em quantos segundos o poder sai batendo sem parar: a garra no ritmo do centro (`petpower.GARRA_CENTRO`),
    no máximo um poder por golpe. É o número da Ficha (a velocidade não o acelera: ela fica com o golpe)."""
    hits = max(1.0, f["every"] / max(f.get("gain", 1.0), 1e-9))
    return round(hits / max(f["rate"], 1e-9), 1)


def sheet(f: dict) -> dict:
    """A ficha de relance de quem vai lutar (a escolha do lutador da Arena, 23/11/2026): a vida, o golpe, o ritmo, o dano
    por segundo do golpe (com o crítico, antes da defesa de quem leva), o poder e de quantos em quantos golpes ele sai, o
    crítico, o alcance, as duas forças mais altas (com os itens) e o arquétipo. A mesma conta da luta (`fighter`)."""
    rate, crit = f["rate"], petpower.crit(f["crit"])
    top = sorted(f["stats"].items(), key=lambda kv: (-kv[1], kv[0]))[:2]
    return {"hp": f["hp_max"], "dmg": round(f["dmg"], 1), "rate": round(rate, 2),
            "dps": round(f["dmg"] * rate * (1 + crit * (CRIT_K + f["critdmg"] - 1)), 1),
            "power": round(f["splash"]), "every": f["every"], "power_s": power_secs(f), "crit": round(crit, 3),
            "reach": round(f["reach"], 1), "top": [[k, round(v)] for k, v in top], "rating": f["rating"],
            "lean": petpower.lean(f["talents"])}


def coach_stat(state: dict) -> int:
    """A força do treinador: a média das forças do bichinho, sem o equipamento."""
    return round(sum(state["stats"].values()) / len(state["stats"]))


def coach(state: dict, now: float, place: str) -> dict:
    """O treinador (o Professor Apito): em cada força, a média das forças do bichinho (`coach_stat`), sem talentos, sem itens e sem
    elemento; filhote para a rede (a personalidade não age) e bem cuidado (a condição não tira nada)."""
    st = pet._fresh(dict.fromkeys(pet.STATS, coach_stat(state)), now, SPAR_SEED)
    st.update(food=80.0, joy=80.0, health=100.0)
    row = {"id": 0, "user_id": 0, "name": "Professor Apito", "element": "neutro", "seed": SPAR_SEED}  # a lore: docs/bichinho-lore/personagens/professor-apito.md
    f = fighter(row, st, [], now, place, "pvp")
    f.update(hp_max=SPAR_HP, puppet=True, endless=True)
    return f


def tally(replay: dict, mode: str, upto: float) -> dict:
    """O que o treino mediu até `upto` segundos. No ataque, o que o bichinho (0) fez no treinador (1); na defesa, o que o
    treinador fez nele, mais o que ele devolveu (os espinhos), o que curou e a vida que sobrou."""
    by, to = (0, 1) if mode == "ataque" else (1, 0)
    t = max(DT, min(upto, replay["time"]))
    shots = [s for s in replay["shots"] if s[0] <= upto]
    dealt = [s for s in shots if s[1] == by and s[2] == to]

    def total(kinds: tuple[int, ...]) -> float:
        return sum(s[3] for s in dealt if s[4] in kinds)

    hits = [s for s in dealt if s[4] in (0, 1, 8)]
    misses = sum(s[4] == 3 for s in dealt)
    damage = total(HIT_KINDS + POWER_KINDS + DOT_KINDS)
    out = {"t": round(min(upto, replay["time"]), 1), "dano": round(damage), "dps": round(damage / t, 1),
           "golpe": round(total(HIT_KINDS)), "arcano": round(total(POWER_KINDS)), "efeito": round(total(DOT_KINDS)),
           "golpes": len(hits) + misses, "acertos": len(hits), "erros": misses, "criticos": sum(s[4] == 1 for s in dealt),
           "guardados": sum(s[4] == 8 for s in dealt), "maior": round(max((s[3] for s in dealt if s[4] in HIT_KINDS + POWER_KINDS), default=0)),
           "poderes": sum(p[1] == by and p[0] <= upto for p in replay["powers"]),
           "efeitos": sum(m[3] == to and m[0] <= upto and m[2] not in ("push", "disrupt") for m in replay["fx"])}
    out["ritmo"] = round(out["golpes"] / t, 2)
    out["por_golpe"] = round(out["golpe"] / out["acertos"]) if out["acertos"] else None  # o dano médio de cada golpe que acertou
    out["por_poder"] = round(out["arcano"] / out["poderes"]) if out["poderes"] else None  # e de cada poder (os alvos somados)
    casts = [p[0] for p in replay["powers"] if p[1] == by and p[0] <= upto]
    out["recarga"] = round((casts[-1] - casts[0]) / (len(casts) - 1), 1) if len(casts) > 1 and casts[-1] > casts[0] else None  # os segundos entre um poder e o outro
    out["precisao"] = round(out["acertos"] / out["golpes"], 3) if out["golpes"] else None
    out["crit_pct"] = round(out["criticos"] / out["acertos"], 3) if out["acertos"] else None
    if mode == "defesa":
        lost = sum(s[3] for s in shots if s[2] == 0 and s[4] != 9)  # o que ele perdeu e o que voltou (a cura é o dano negativo)
        down = next((d[0] for d in replay["downs"] if d[1] == 0 and d[0] <= upto), None)
        out.update(devolvido=round(sum(s[3] for s in shots if s[1] == 0 and s[2] == 1 and s[4] == 9)),
                   curado=round(-sum(s[3] for s in shots if s[2] == 0 and s[4] == 7)),
                   vida=0 if down is not None else max(0, min(replay["hp_max"][0], round(replay["hp_max"][0] - lost))),
                   caiu=down, esquiva_pct=round(misses / out["golpes"], 3) if out["golpes"] else None)
    return out


def power_guard(fighter: dict) -> float:
    """A guarda que vale contra o poder direto, incluindo Guarda Arcana."""
    return fighter["guard"] * POWER_GUARD + fighter.get("spell_guard", 0.0)


def spar_sheet(me: dict, them: dict, mode: str) -> dict:
    """O que cada força vira contra o treinador, sem lutar: no ataque, o crítico, o ritmo, o alcance e quanto do golpe passa
    pela defesa dele; na defesa, quanto ela segura do golpe e do poder, a esquiva, os espinhos, a cura e a vida. É o que
    a rodada mostra no fim e o que a Ficha mostra antes (`build`): a mesma conta."""
    if mode == "defesa":  # contra o golpe e o poder do treinador
        return {"hold": round(1 - through(me["armor"], False, them["dmg"]) * (1 - me["guard"]), 3),  # o golpe: a defesa e a Casca
                "hold_power": round(1 - through(me["armor"], True, them["splash"] * petpower.POWER_K) * (1 - power_guard(me)), 3),
                "dodge": round(1 - hit_chance(them["dex"], me["vel"]), 3), "thorns": me["thorns"],
                "regen": round(me["regen"] * me["hp_max"], 1), "hp": me["hp_max"], "guard_stance": GUARD}
    return {"crit": round(petpower.crit(me["crit"]), 3), "crit_k": round(CRIT_K + me["critdmg"], 2), "rate": round(me["rate"], 2),
            "every": me["every"], "power_s": power_secs(me), "reach": round(me["reach"], 1), "hit": round(hit_chance(me["dex"], them["vel"]), 3),
            "through": round(through(them["armor"], False, me["dmg"]), 3)}


def build(row, state: dict, items, now: float, place: str = "campo") -> dict:
    """Os números da build para a Ficha (a sugestão #3 da caixa): o ataque e a defesa contra o treinador, sem gastar uma
    rodada. Sai da mesma conta de `spar` (`fighter` e `spar_sheet`), no mesmo lugar, então bate com o que a rodada mostra.
    Em `raw_crit`, o crítico bruto, e em `crit_cost`, quanto bruto custa o próximo ponto (as faixas, `petpower.crit`)."""
    me, them = fighter(row, state, items, now, place, "pvp"), coach(state, now, place)
    atk = spar_sheet(me, them, "ataque")
    return {"ataque": atk | {"raw_crit": round(me["crit"], 3), "crit_cost": petpower.crit_cost(me["crit"]), "dps": sheet(me)["dps"], "power": round(me["splash"]), "dmg": round(me["dmg"], 1),
                             "bleed": me["bleed"], "echo": me["echo"], "double": me["double"], "disrupt": me["disrupt"]},
            "defesa": spar_sheet(me, them, "defesa") | {"lifesteal": me["lifesteal"]}}


# o valor de verdade de cada talento (a entrega 1 da revisão dos talentos, 15/12/2026, o dono: "sim, publicar já"): o texto do
# talento diz o que ele promete; a Ficha diz o que muda na luta, depois das faixas e da potência da arena. Os números que contam
# são os da Ficha (`build`), a mesma conta da rodada com o treinador
TALENT_SHEET = {"ataque": ("dps", "dmg", "rate", "crit", "crit_k", "power", "power_s", "reach", "hit", "through", "double", "bleed",
                           "echo", "disrupt"),
                "defesa": ("hold", "hold_power", "dodge", "hp", "thorns", "regen", "lifesteal")}
TALENT_SHARES = {"crit", "hit", "through", "double", "bleed", "echo", "disrupt", "hold", "hold_power", "dodge", "thorns", "lifesteal"}  # de 0 a 1


def _sheet_numbers(b: dict) -> dict:
    return {k: b[part][k] for part, keys in TALENT_SHEET.items() for k in keys if b[part].get(k) is not None}


def _moved(before: dict, after: dict) -> dict:
    """O que mudou de uma Ficha para a outra, `[antes, depois]`: a fração que anda um décimo de ponto, o número que anda mais de
    0,3%. O resto é arredondamento."""
    out = {}
    for k, a in before.items():
        b = after.get(k, a)
        if k in TALENT_SHARES:
            if abs(b - a) >= .001:
                out[k] = [a, b]
        elif abs(b - a) > .003 * max(abs(a), abs(b), 1e-9):
            out[k] = [a, b]
    return out


def talent_values(row, state: dict, items, now: float, nature: str | None, place: str = "campo") -> dict:
    """O valor de verdade de cada talento da árvore do bichinho: a Ficha (`build`) sem os graus dele e com eles (`now`, o que
    ele rende hoje) e com o próximo grau (`next`). O talento sem `now` nem `next` não mexe nos números da Ficha: ele age na
    luta (a área, os efeitos, a Provocação, a ajuda aos aliados). `base` leva o crítico bruto e quanto o próximo ponto custa
    (as faixas, `petpower.crit_cost`), para a página explicar por que um talento de crítico rende pouco."""
    talents = list(state.get("talents") or [])
    base = build(row, state, items, now, place)
    numbers = _sheet_numbers(base)
    out = {}
    for key, spec in petpower.TALENTS.items():
        if spec.get("build") not in pettalents.BRANCHES or spec.get("element", nature) != nature:
            continue
        rank = min(5, talents.count(key))
        entry: dict = {"rank": rank}
        if rank:
            without = _sheet_numbers(build(row, state | {"talents": [k for k in talents if k != key]}, items, now, place))
            entry["now"] = _moved(without, numbers)
        if rank < 5:
            entry["next"] = _moved(numbers, _sheet_numbers(build(row, state | {"talents": talents + [key]}, items, now, place)))
        out[key] = entry
    atk = base["ataque"]
    return {"base": {"raw_crit": atk["raw_crit"], "crit": atk["crit"], "crit_cost": atk["crit_cost"]}, "talents": out}


def spar(row, state: dict, items, now: float, mode: str, salt: int, place: str = "campo") -> dict:
    """A rodada com o treinador: a reprise, a medida de segundo em segundo (`meter`, para a página contar junto com a
    luta), a medida do fim e a ficha (o que cada força vira contra ele: o crítico, o ritmo, o quanto a defesa segura)."""
    me, them = fighter(row, state, items, now, place, "pvp"), coach(state, now, place)
    if mode == "ataque":
        them.update(still=True, passive=True)
    else:
        me["passive"] = True
    me["spot"], them["spot"] = SPAR_SPOTS
    _, replay = brawl([me, them], [0, 1], now, salt, SPAR_TIME)
    marks = [float(s) for s in range(1, int(replay["time"]) + 1)]
    if not marks or marks[-1] < replay["time"]:
        marks.append(replay["time"])
    meter = [tally(replay, mode, s) for s in marks]
    sheet = spar_sheet(me, them, mode)
    return {"mode": mode, "limit": SPAR_TIME, "replay": replay, "meter": meter, "total": meter[-1], "sheet": sheet, "coach": coach_stat(state),
            "cond": round(petdefense.kit(row, state, items, now, place)["cond"], 2)}
